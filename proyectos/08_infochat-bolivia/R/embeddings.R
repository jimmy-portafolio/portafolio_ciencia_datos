# =============================================================================
# embeddings.R — Representación vectorial y búsqueda semántica (text2vec)  [v1.1]
#
# Recuperación HÍBRIDA, local y reproducible (sin API ni internet):
#   * BM25   : coincidencia léxica con saturación y normalización por longitud.
#              Usa el vocabulario COMPLETO, así los nombres propios que aparecen en una
#              sola nota ("Fundamax") sí se encuentran (en la v1.0 se descartaban).
#   * LSA    : TF-IDF + SVD (text2vec) -> captura relaciones entre términos (sinónimos).
#   * Palabras clave: fracción de términos de la pregunta presentes en título/etiquetas.
# Luego: bono suave de actualidad (solo ordena, no decide relevancia) y MMR (variedad).
# Mejora futura: embeddings neuronales (Ollama + ragnar) como cuarta señal.
# =============================================================================

VERSION_MODELO <- 2L

normalizar_filas <- function(m) {
  n <- sqrt(rowSums(m^2)); n[n == 0] <- 1
  m / n
}

# Texto "de etiquetas" por nota: título, resumen, etiquetas, sección y tema (se usa en `kw`)
tokens_metadatos <- function(df) {
  texto_a_tokens(paste(df$titulo, dplyr::coalesce(df$resumen, ""), dplyr::coalesce(df$etiquetas, ""),
                       dplyr::coalesce(df$seccion, ""), dplyr::coalesce(df$tema, "")), stem = TRUE)
}

# ---- Entrenamiento -------------------------------------------------------------
construir_modelo_embeddings <- function(df, n_dim = EMB_DIMENSIONES) {
  if (is.null(df) || nrow(df) < 5) return(NULL)
  doc  <- preparar_documento(df$titulo, df$resumen, df$contenido, df$etiquetas, df$seccion, df$tema)
  docs <- texto_a_tokens(doc, stem = TRUE)
  names(docs) <- df$id
  ids <- as.character(df$id)

  it    <- text2vec::itoken(docs, ids = ids, progressbar = FALSE)
  vocab <- text2vec::create_vocabulary(it)
  # BM25: vocabulario completo (idf se encarga de las palabras comunes; solo se quitan las ubicuas)
  vocab_full <- text2vec::prune_vocabulary(vocab, term_count_min = 1, doc_proportion_max = 0.85)
  if (nrow(vocab_full) < 10) return(NULL)
  tf <- text2vec::create_dtm(it, text2vec::vocab_vectorizer(vocab_full))      # conteos
  tf <- methods::as(tf, "CsparseMatrix")
  rownames(tf) <- ids

  N     <- nrow(tf)
  df_t  <- Matrix::colSums(tf > 0)
  idf_b <- log(1 + (N - df_t + 0.5) / (df_t + 0.5))
  doclen <- Matrix::rowSums(tf)

  # TF-IDF + LSA sobre términos que aparecen >= 2 veces (menos ruido para la SVD)
  keep <- colnames(tf)[Matrix::colSums(tf) >= 2]
  tfidf <- NULL; lsa <- NULL; emb <- NULL; dtm <- NULL
  if (length(keep) >= 10) {
    tfidf <- text2vec::TfIdf$new()
    dtm_tfidf <- tfidf$fit_transform(tf[, keep, drop = FALSE])
    dtm <- text2vec::normalize(dtm_tfidf, "l2")
    k <- min(n_dim, nrow(dtm_tfidf) - 1, ncol(dtm_tfidf) - 1)
    if (k >= 2) {
      lsa <- text2vec::LSA$new(n_topics = k)
      emb <- normalizar_filas(as.matrix(lsa$fit_transform(dtm_tfidf)))
      rownames(emb) <- ids
    }
  }
  kw <- tokens_metadatos(df); names(kw) <- ids

  modelo <- list(version = VERSION_MODELO, tf = tf, idf_bm25 = idf_b, doclen = doclen,
                 avgdl = mean(doclen), N = N, keep = keep, tfidf = tfidf, lsa = lsa,
                 emb = emb, dtm = dtm, kw_tokens = kw, ids = as.integer(df$id), fecha = ahora_iso())
  saveRDS(modelo, RUTA_MODELO)
  modelo
}

# El modelo se guarda en memoria y solo se vuelve a leer del disco si el archivo cambió
# (antes se leía en cada pregunta: ~0,1 s con 3000 notas, más en equipos lentos).
.modelo_cache <- new.env()
cargar_modelo <- function() {
  if (!file.exists(RUTA_MODELO)) return(NULL)
  info <- file.info(RUTA_MODELO); firma <- paste(RUTA_MODELO, info$mtime, info$size)
  if (identical(.modelo_cache$firma, firma) && !is.null(.modelo_cache$modelo)) return(.modelo_cache$modelo)
  m <- tryCatch(readRDS(RUTA_MODELO), error = function(e) NULL)
  if (is.null(m) || !identical(m$version, VERSION_MODELO)) return(NULL)   # modelo de la v1.0: reconstruir
  .modelo_cache$firma <- firma; .modelo_cache$modelo <- m
  m
}

# Reentrena y persiste (RDS para consultas rápidas + tabla `embeddings` para documentación)
reconstruir_modelo_completo <- function(con) {
  df <- db_leer_noticias(con)
  modelo <- construir_modelo_embeddings(df)
  if (!is.null(modelo) && !is.null(modelo$emb)) db_guardar_embeddings(con, modelo$ids, modelo$emb)
  invisible(modelo)
}

# ---- Señales de relevancia -----------------------------------------------------
# BM25 normalizado a [0,1] (= puntaje / máximo posible de la pregunta) y COBERTURA:
# fracción de la "masa de rareza" (idf) de la pregunta que la nota contiene. Los términos de la
# pregunta que NO existen en el corpus cuentan con el idf máximo y como no encontrados: así
# "Mundial de curling en Marte" no obtiene puntaje alto por una palabra suelta ("mundial").
puntaje_bm25 <- function(tokens_q, modelo, filas, k1 = 1.2, b = 0.75) {
  tq <- unique(tokens_q); vacio <- list(bm25 = rep(0, length(filas)), cobertura = rep(0, length(filas)))
  if (!length(tq) || !length(filas)) return(vacio)
  en <- intersect(tq, colnames(modelo$tf))
  idf_desconocido <- log(1 + (modelo$N + 0.5) / 0.5)
  n_desc <- length(tq) - length(en)
  masa_idf <- sum(modelo$idf_bm25[en]) + n_desc * idf_desconocido
  if (!length(en) || masa_idf <= 0) return(vacio)
  tfm   <- as.matrix(modelo$tf[filas, en, drop = FALSE])
  norma <- k1 * (1 - b + b * modelo$doclen[filas] / modelo$avgdl)
  sat   <- tfm * (k1 + 1) / (tfm + norma)
  list(bm25 = pmin(as.numeric(sat %*% modelo$idf_bm25[en]) / (masa_idf * (k1 + 1)), 1),
       cobertura = as.numeric((tfm > 0) %*% modelo$idf_bm25[en]) / masa_idf)
}

# Vectoriza la pregunta en el espacio TF-IDF/LSA del modelo
vectorizar_consulta <- function(tokens, modelo) {
  if (is.null(modelo$tfidf) || !length(tokens)) return(NULL)
  idx <- match(tokens, modelo$keep)
  idx <- idx[!is.na(idx)]
  if (!length(idx)) return(NULL)
  cnt <- as.numeric(table(factor(idx, levels = sort(unique(idx)))))
  q <- Matrix::sparseMatrix(i = rep(1L, length(unique(idx))), j = sort(unique(idx)), x = cnt,
                            dims = c(1L, length(modelo$keep)),
                            dimnames = list("q", modelo$keep))
  tf <- modelo$tfidf$transform(q)
  list(tfidf = text2vec::normalize(tf, "l2"),
       lsa = if (!is.null(modelo$lsa)) normalizar_filas(as.matrix(modelo$lsa$transform(tf))) else NULL)
}

# Fracción de términos de la pregunta presentes en título/resumen/etiquetas/sección/tema
puntaje_palabras_clave <- function(tokens_q, df, modelo = NULL) {
  tq <- unique(tokens_q)
  if (!length(tq)) return(rep(0, nrow(df)))
  tt <- if (!is.null(modelo$kw_tokens)) unname(modelo$kw_tokens[as.character(df$id)]) else vector("list", nrow(df))
  falta <- vapply(tt, is.null, logical(1))
  if (any(falta)) tt[falta] <- tokens_metadatos(df[falta, , drop = FALSE])   # notas aún no incluidas en el modelo
  vapply(tt, function(t) mean(tq %in% t), numeric(1))
}

# MMR (Maximal Marginal Relevance): elige k fuentes relevantes pero no casi idénticas.
seleccionar_mmr <- function(df, modelo, k, lambda = MMR_LAMBDA) {
  n <- nrow(df)
  if (n <= k || lambda >= 1 || is.null(modelo)) return(utils::head(df, k))
  M <- if (!is.null(modelo$emb)) modelo$emb else modelo$dtm
  pos <- match(as.character(df$id), rownames(M))
  if (anyNA(pos)) return(utils::head(df, k))
  S <- as.matrix(tcrossprod(M[pos, , drop = FALSE]))
  rel <- df$puntaje / max(df$puntaje, 1e-9)
  elegidos <- 1L                                  # la más relevante siempre entra
  while (length(elegidos) < k) {
    resto <- setdiff(seq_len(n), elegidos)
    mmr <- vapply(resto, function(i) lambda * rel[i] - (1 - lambda) * max(S[i, elegidos]), numeric(1))
    elegidos <- c(elegidos, resto[which.max(mmr)])
  }
  df[elegidos, , drop = FALSE]
}

# ---- Búsqueda híbrida ------------------------------------------------------------
# `df` = candidatas (ya filtradas por sección/fecha). Devuelve hasta k filas con columnas:
# relevancia (puntaje de decisión), puntaje (para ordenar), bm25, lsa, kw.
# `umbral`: relevancia mínima (NULL = no filtrar).
buscar_similares <- function(consulta, df, modelo = cargar_modelo(), k = TOP_K_CONTEXTO,
                             metodo = RECUPERADOR, umbral = UMBRAL_RELEVANCIA, mmr = TRUE, recencia = TRUE) {
  if (is.null(df) || !nrow(df)) return(df)
  tokens <- tokens_consulta(consulta, stem = TRUE)
  n <- nrow(df)
  kw <- puntaje_palabras_clave(tokens, df, modelo)
  s_bm25 <- rep(0, n); s_cob <- rep(0, n); s_tfidf <- rep(0, n); s_lsa <- rep(0, n)

  if (!is.null(modelo) && length(tokens)) {
    pos <- match(as.character(df$id), rownames(modelo$tf)); ok <- !is.na(pos)
    if (any(ok)) {
      pb <- puntaje_bm25(tokens, modelo, pos[ok]); s_bm25[ok] <- pb$bm25; s_cob[ok] <- pb$cobertura
      q <- tryCatch(vectorizar_consulta(tokens, modelo), error = function(e) NULL)
      if (!is.null(q) && !is.null(modelo$dtm)) {
        s_tfidf[ok] <- as.numeric(Matrix::tcrossprod(modelo$dtm[pos[ok], , drop = FALSE], q$tfidf))
        if (!is.null(q$lsa) && !is.null(modelo$emb))
          s_lsa[ok] <- as.numeric(modelo$emb[pos[ok], , drop = FALSE] %*% t(q$lsa))
      }
    }
  }
  s_lsa <- pmax(s_lsa, 0)
  df$bm25 <- s_bm25; df$cobertura <- s_cob; df$lsa <- s_lsa; df$kw <- kw
  df$relevancia <- if (is.null(modelo)) kw else if (identical(metodo, "tfidf")) {
    0.5 * s_tfidf + 0.3 * s_lsa + 0.2 * kw                       # método de la v1.0
  } else {
    PESO_BM25 * s_bm25 + PESO_LSA * s_lsa + PESO_PALABRAS * kw   # método v1.1
  }
  # Bono de actualidad: solo reordena (hasta +15 %); no convierte una nota irrelevante en relevante
  edad_h <- pmax(as.numeric(difftime(Sys.time(), as.POSIXct(df$fecha_ref, tz = ZONA_HORARIA), units = "hours")), 0)
  bono <- if (recencia && !identical(metodo, "tfidf")) 0.85 + 0.15 * 0.5^(edad_h / RECENCIA_VIDA_MEDIA_H) else 1
  df$puntaje <- df$relevancia * ifelse(is.na(bono), 1, bono)

  if (!is.null(umbral)) {
    pasa <- df$relevancia >= umbral
    # Puerta de cobertura (solo v1.1): la nota debe contener buena parte de lo que se pregunta
    if (!is.null(modelo) && !identical(metodo, "tfidf") && length(tokens) >= 2) pasa <- pasa & df$cobertura >= COBERTURA_MINIMA
    df <- df[pasa, , drop = FALSE]
  }
  if (!nrow(df)) return(df)
  df <- df[order(-df$puntaje, -xtfrm(df$fecha_ref)), ]
  if (mmr && !identical(metodo, "tfidf")) {
    df <- seleccionar_mmr(utils::head(df, max(3 * k, 12)), modelo, k)
  }
  utils::head(df, k)
}
