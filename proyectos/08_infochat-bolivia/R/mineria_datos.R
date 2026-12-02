# =============================================================================
# mineria_datos.R — Minería de texto: frecuencias, temas, entidades, clustering,
# resumen estadístico y gráficos
# =============================================================================

# ---- Clasificación temática basada en léxico (reglas + sección como prior) -----
# Los patrones están en minúsculas y sin tildes (se aplican sobre texto normalizado).
LEXICON_TEMAS <- list(
  "Política" = c("gobierno", "president", "ministr", "asamblea", "senad", "diputad", "legislativ",
                 "eleccion", "partido politic", "decreto", "alcald", "gobernacion", "oposicion",
                 "congreso", "constitucional", "candidat", "interpel", "concejo", "concejal", "politic"),
  "Economía" = c("econom", "inflacion", "dolar", "banco", "bancari", "precio", "gas natural", "hidrocarbur",
                 "combustible", "impuesto", "importacion", "exportacion", "inversion", "empresa",
                 "mercado", "produccion", "pib", "deuda", "credito", "minera", "mineria", "regalias",
                 "comercio", "industria", "energia", "financ"),
  "Deportes" = c("futbol", "torneo", "liga", "gol", "equipo", "campeon", "seleccion", "jugador",
                 "entrenador", "tenis", "clasico", "copa", "estadio", "club", "libertadores",
                 "sudamericana", "balon", "mundial", "atleta", "partido de"),
  "Seguridad" = c("polic", "aprehen", "detencion", "fiscal", "asesin", "crimen", "narcotraf", "droga",
                  "robo", "sicari", "juez", "jueza", "carcel", "delito", "investigacion", "allanamiento",
                  "homicidio", "secuestro", "extorsion", "penal", "malversacion", "corrupcion"),
  "Sociedad" = c("salud", "educacion", "maestr", "colegio", "universidad", "familia", "ninez", "mujer",
                 "cultur", "carnaval", "clima", "lluvia", "sequia", "incendio", "transporte", "vivienda",
                 "hospital", "social", "comunidad", "turismo", "teatro", "musica"),
  "Internacional" = c("israel", "brasil", "argentina", "chile", "peru", "estados unidos", "eeuu", "trump",
                      "china", "rusia", "ucrania", "europa", "francia", "espana", "mexico", "onu",
                      "guerra", "otan", "venezuela", "colombia", "paraguay", "ecuador", "internacional")
)
PRIOR_SECCION <- c("Deportes" = "Deportes", "Economía" = "Economía", "Mundo" = "Internacional")

clasificar_tema <- function(titulo, resumen = "", contenido = "", seccion = "") {
  texto <- normalizar_texto(paste(titulo, titulo, resumen, substr(contenido %||% "", 1, 1500)))
  puntajes <- vapply(LEXICON_TEMAS, function(stems) {
    sum(stringr::str_count(texto, paste0("\\b(", paste(stems, collapse = "|"), ")")))
  }, numeric(1))
  if (!is.na(seccion) && seccion %in% names(PRIOR_SECCION))
    puntajes[PRIOR_SECCION[[seccion]]] <- puntajes[PRIOR_SECCION[[seccion]]] + 3
  if (all(puntajes == 0)) return("Sociedad")
  names(which.max(puntajes))
}

# ---- Frecuencia de palabras (tidytext) ----------------------------------------
frecuencia_palabras <- function(df, n = 20) {
  if (is.null(df) || !nrow(df)) return(tibble::tibble(palabra = character(), n = integer()))
  textos <- tibble::tibble(
    id = df$id,
    texto = paste(df$titulo, dplyr::coalesce(df$resumen, ""), substr(dplyr::coalesce(df$contenido, ""), 1, 3000)))
  sw <- tibble::tibble(palabra = unique(c(stopwords_es(), "aquí", "allí", "ello")))
  textos |>
    tidytext::unnest_tokens(palabra, texto) |>
    dplyr::filter(nchar(palabra) >= 4, !grepl("[0-9]", palabra)) |>
    dplyr::anti_join(sw, by = "palabra") |>
    dplyr::count(palabra, sort = TRUE) |>
    dplyr::slice_head(n = n)
}

# ---- Entidades (heurística): personas, instituciones, lugares, fechas ----------
LUGARES <- c("Bolivia", "La Paz", "Santa Cruz", "Cochabamba", "Oruro", "Potosí", "Sucre", "Tarija",
             "Beni", "Pando", "El Alto", "Trinidad", "Cobija", "Montero", "Warnes", "Palmasola",
             "Chile", "Perú", "Brasil", "Argentina", "Paraguay", "Colombia", "Ecuador", "Venezuela",
             "Estados Unidos", "EEUU", "México", "España", "Francia", "Israel", "China", "Rusia", "Ucrania")
PALABRAS_INSTITUCION <- c("Ministerio", "Gobierno", "Fiscalía", "Policía", "Asamblea", "Concejo",
                          "Alcaldía", "Gobernación", "Tribunal", "Senado", "Cámara", "Banco", "Universidad",
                          "Federación", "Comité", "Defensoría", "Contraloría", "Aduana", "Embajada")

detectar_entidades <- function(texto) {
  vacio <- tibble::tibble(tipo = character(), entidad = character())
  if (is.na(texto) || !nzchar(texto)) return(vacio)
  fechas <- stringr::str_extract_all(texto, "\\d{1,2} de [a-z\u00e1\u00e9\u00ed\u00f3\u00fa]+ de \\d{4}")[[1]]
  siglas <- stringr::str_extract_all(texto, "\\b[A-Z\u00c1\u00c9\u00cd\u00d3\u00da]{3,6}\\b")[[1]]
  siglas <- setdiff(siglas, c("EEUU", "BBC", "FOTO", "AFP", "EFE"))
  secuencias <- stringr::str_extract_all(
    texto, "\\b[A-Z\u00c1\u00c9\u00cd\u00d3\u00da\u00d1][a-z\u00e1\u00e9\u00ed\u00f3\u00fa\u00f1]+(?:\\s+(?:de la|del|de)?\\s*[A-Z\u00c1\u00c9\u00cd\u00d3\u00da\u00d1][a-z\u00e1\u00e9\u00ed\u00f3\u00fa\u00f1]+){0,3}")[[1]]
  # quita palabras funcionales que solo están en mayúscula por inicio de oración
  funcionales <- "En|El|La|Los|Las|Un|Una|Seg\u00fan|Para|Por|Con|Ante|Tras|Sin|Desde|Hasta|Entre|Sobre|Pero|Adem\u00e1s|Este|Esta|Estos|Estas|Mientras|Cuando|Como"
  secuencias <- trimws(secuencias)
  for (k in 1:2) secuencias <- trimws(sub(paste0("^(", funcionales, ")\\s+"), "", secuencias))
  secuencias <- trimws(sub(paste0("\\s+(", funcionales, ")$"), "", secuencias))
  secuencias <- secuencias[nzchar(secuencias)]
  lugares <- secuencias[secuencias %in% LUGARES]
  inst <- secuencias[grepl(paste0("^(", paste(PALABRAS_INSTITUCION, collapse = "|"), ")"), secuencias)]
  personas <- setdiff(secuencias, c(lugares, inst))
  personas <- personas[lengths(strsplit(personas, "\\s+")) >= 2 &
                       !grepl(paste0("^(", paste(c(PALABRAS_INSTITUCION, "El", "La", "Los", "Las", "Este", "Esta"), collapse = "|"), ")\\b"), personas)]
  dplyr::bind_rows(
    tibble::tibble(tipo = "Persona", entidad = personas),
    tibble::tibble(tipo = "Institución", entidad = c(inst, siglas)),
    tibble::tibble(tipo = "Lugar", entidad = lugares),
    tibble::tibble(tipo = "Fecha", entidad = fechas))
}

top_entidades <- function(df, tipo = "Persona", n = 10) {
  if (is.null(df) || !nrow(df)) return(tibble::tibble(entidad = character(), n = integer()))
  ents <- dplyr::bind_rows(lapply(seq_len(nrow(df)), function(i) {
    e <- detectar_entidades(paste(df$titulo[i], df$resumen[i], substr(df$contenido[i] %||% "", 1, 3000), sep = " . "))
    dplyr::distinct(e)   # una mención por nota
  }))
  ents |> dplyr::filter(tipo == !!tipo) |> dplyr::count(entidad, sort = TRUE) |> dplyr::slice_head(n = n)
}

# ---- Clustering de noticias similares (K-Means sobre embeddings) --------------
# Alternativa: dbscan::dbscan(emb, eps = 0.6, minPts = 3) para detectar ruido.
agrupar_noticias <- function(modelo, k = NULL) {
  emb <- modelo$emb
  if (is.null(emb) || nrow(emb) < 6) return(NULL)
  k <- k %||% max(2, min(8, floor(nrow(emb) / 6)))
  set.seed(123)
  km <- stats::kmeans(emb, centers = k, nstart = 10, iter.max = 50)
  tibble::tibble(id = as.integer(rownames(emb)), cluster = unname(km$cluster))
}

etiquetar_clusters <- function(clusters, df, n_palabras = 3) {
  if (is.null(clusters)) return(NULL)
  d <- merge(clusters, df, by = "id")
  dplyr::bind_rows(lapply(split(d, d$cluster), function(g) {
    tibble::tibble(cluster = g$cluster[1], n_noticias = nrow(g),
                   palabras_clave = paste(frecuencia_palabras(g, n_palabras)$palabra, collapse = ", "),
                   ejemplo = g$titulo[1])
  }))
}

# ---- Resumen estadístico ------------------------------------------------------
resumen_estadistico <- function(df) {
  if (is.null(df) || !nrow(df)) return(list(por_seccion = NULL, palabras = NULL, temas = NULL, por_dia = NULL))
  df$dia <- as.Date(substr(df$fecha_ref, 1, 10))
  list(
    por_seccion = dplyr::count(df, seccion, sort = TRUE),
    palabras    = frecuencia_palabras(df, 20),
    temas       = dplyr::count(df, tema, sort = TRUE),
    por_dia     = dplyr::count(df, dia))
}

# ---- Gráficos (ggplot2) -------------------------------------------------------
# Tendencias: etiquetas (palabras clave del sitemap) que están MÁS presentes en las últimas
# `horas` que en el resto de la semana. Razón suavizada (+1) para no premiar rarezas de 1 nota.
tendencias_etiquetas <- function(df, horas = 24, n = 10, min_recientes = 2, ahora = Sys.time()) {
  vacio <- tibble::tibble(etiqueta = character(), recientes = integer(), previas = integer(), razon = numeric())
  if (is.null(df) || !nrow(df) || !"etiquetas" %in% names(df)) return(vacio)
  f <- as.POSIXct(df$fecha_ref, tz = ZONA_HORARIA)
  reciente <- !is.na(f) & difftime(ahora, f, units = "hours") <= horas
  separar <- function(x) lapply(strsplit(ifelse(is.na(x), "", x), "\\s*[;,]\\s*"), function(k) unique(k[nzchar(k)]))
  et <- separar(df$etiquetas)
  largo <- data.frame(etiqueta = unlist(et), reciente = rep(reciente, lengths(et)), stringsAsFactors = FALSE)
  if (!nrow(largo)) return(vacio)
  largo$clave <- normalizar_texto(largo$etiqueta)
  largo <- largo[nchar(largo$clave) >= 3, ]
  if (!nrow(largo)) return(vacio)
  n_rec <- max(sum(reciente), 1); n_pre <- max(sum(!reciente), 1)
  agg <- do.call(rbind, lapply(split(largo, largo$clave), function(g)
    data.frame(etiqueta = names(sort(table(g$etiqueta), decreasing = TRUE))[1],
               recientes = sum(g$reciente), previas = sum(!g$reciente), stringsAsFactors = FALSE)))
  agg$razon <- ((agg$recientes + 1) / (n_rec + 1)) / ((agg$previas + 1) / (n_pre + 1))
  agg <- agg[agg$recientes >= min_recientes, ]
  if (!nrow(agg)) return(vacio)
  agg <- agg[order(-agg$razon, -agg$recientes), ]
  agg <- utils::head(agg, n); agg$razon <- round(agg$razon, 2); rownames(agg) <- NULL
  tibble::as_tibble(agg)
}

tema_infochat <- function() {
  ggplot2::theme_minimal(base_size = 13) +
    ggplot2::theme(plot.title = ggplot2::element_text(face = "bold"),
                   panel.grid.minor = ggplot2::element_blank())
}
COLOR_PRINCIPAL <- "#0B6E4F"

grafico_vacio <- function(msg = "Aún no hay datos suficientes") {
  ggplot2::ggplot() + ggplot2::annotate("text", x = 0, y = 0, label = msg, size = 5, colour = "grey40") +
    ggplot2::theme_void()
}

grafico_noticias_por_seccion <- function(df) {
  r <- resumen_estadistico(df)$por_seccion
  if (is.null(r)) return(grafico_vacio())
  ggplot2::ggplot(r, ggplot2::aes(x = stats::reorder(seccion, n), y = n)) +
    ggplot2::geom_col(fill = COLOR_PRINCIPAL) + ggplot2::coord_flip() +
    ggplot2::labs(title = "Noticias por sección", x = NULL, y = "Cantidad") + tema_infochat()
}

grafico_palabras_frecuentes <- function(df, n = 15) {
  r <- frecuencia_palabras(df, n)
  if (!nrow(r)) return(grafico_vacio())
  ggplot2::ggplot(r, ggplot2::aes(x = stats::reorder(palabra, n), y = n)) +
    ggplot2::geom_col(fill = "#D1495B") + ggplot2::coord_flip() +
    ggplot2::labs(title = "Palabras más frecuentes", x = NULL, y = "Frecuencia") + tema_infochat()
}

grafico_nuevas_por_dia <- function(df) {
  r <- resumen_estadistico(df)$por_dia
  if (is.null(r)) return(grafico_vacio())
  ggplot2::ggplot(r, ggplot2::aes(x = dia, y = n)) +
    ggplot2::geom_col(fill = "#2E4057") +
    ggplot2::labs(title = "Noticias publicadas por día", x = NULL, y = "Cantidad") + tema_infochat()
}

grafico_temas <- function(df) {
  r <- resumen_estadistico(df)$temas
  if (is.null(r)) return(grafico_vacio())
  ggplot2::ggplot(r, ggplot2::aes(x = stats::reorder(tema, n), y = n)) +
    ggplot2::geom_col(fill = "#EDAE49") + ggplot2::coord_flip() +
    ggplot2::labs(title = "Temas predominantes", x = NULL, y = "Cantidad") + tema_infochat()
}

# Guarda los 4 gráficos como PNG en output/graficos/
guardar_graficos <- function(df) {
  dir.create(DIR_GRAFICOS, showWarnings = FALSE, recursive = TRUE)
  g <- list(noticias_por_seccion = grafico_noticias_por_seccion(df),
            palabras_frecuentes  = grafico_palabras_frecuentes(df),
            nuevas_por_dia       = grafico_nuevas_por_dia(df),
            temas                = grafico_temas(df))
  for (nm in names(g))
    ggplot2::ggsave(file.path(DIR_GRAFICOS, paste0(nm, ".png")), g[[nm]], width = 8, height = 5, dpi = 150)
  invisible(names(g))
}
