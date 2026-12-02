# =============================================================================
# R/utils_metodos.R  —  Funciones de los métodos de detección
# =============================================================================
# Requiere haber cargado antes R/00_config.R.
# v03: métodos univariados (Tukey, z-score, z robusto, percentil, Grubbs).
# Las versiones v04 a v07 añadirán Mahalanobis, GMM, LOF y reglas contextuales.
# =============================================================================

# ---- Métodos univariados (v03) ----------------------------------------------

# Límites de Tukey: [Q1 - k*IQR, Q3 + k*IQR].
#   x          : vector numérico a evaluar
#   k          : 1.5 (atípico leve) o 3 (atípico extremo)
#   referencia : datos con los que se calculan Q1 y Q3 (por defecto, el propio x).
#                Sirve para calcular los cuartiles sin un valor repetido (p. ej. sin el 55).
# Usa quantile() tipo 7, el método por defecto de R.
limites_tukey <- function(x, k = 1.5, referencia = x) {
  q   <- quantile(referencia, c(0.25, 0.75), names = FALSE)
  iqr <- q[2] - q[1]
  c(inferior = q[1] - k * iqr, superior = q[2] + k * iqr)
}

# Aplica un método univariado y devuelve la marca (TRUE = atípico) y sus límites.
#   tipo      : "tukey" | "z" | "z_robusto" | "percentil_sup"
#   parametro : k de Tukey, umbral de |z|, umbral del z robusto o percentil (0 a 1)
#   referencia: solo para "tukey" (ver limites_tukey)
# Devuelve list(marca, lim_inf, lim_sup). Si el método no se puede calcular
# (p. ej. z robusto con MAD = 0) la marca es NA para todas las filas.
metodo_univariado <- function(x, tipo, parametro, referencia = x) {
  lim <- switch(
    tipo,
    tukey = unname(limites_tukey(x, parametro, referencia)),
    z     = mean(x) + c(-1, 1) * parametro * sd(x),                 # |z| > k  <=>  fuera de media +- k*sd
    z_robusto = {
      mediana <- median(x)
      mad_b   <- median(abs(x - mediana))                            # MAD sin escalar
      if (mad_b == 0) c(NA_real_, NA_real_)                          # con MAD = 0 el z robusto no existe
      else mediana + c(-1, 1) * parametro * mad_b / 0.6745          # |0.6745 (x - mediana) / MAD| > k
    },
    percentil_sup = c(-Inf, quantile(x, parametro, names = FALSE)),
    stop("Tipo de método desconocido: ", tipo)
  )
  marca <- if (anyNA(lim)) rep(NA, length(x)) else x < lim[1] | x > lim[2]
  list(marca = marca, lim_inf = lim[1], lim_sup = lim[2])
}

# ---- Test de Grubbs (implementado en R base) ---------------------------------
# Contrasta H0: "no hay atípicos" frente a "el valor más alejado de la media es
# atípico" (bilateral, un solo valor). Supone datos aproximadamente normales.
# Estadístico: G = max|x - media| / s. Valor p a partir de la distribución t:
#   t^2 = n (n - 2) G^2 / ((n - 1)^2 - n G^2) ;  p = min(1, 2 n P(T_{n-2} > t))
# (corrección de Bonferroni por elegir el valor más extremo entre n).
grubbs_una_vez <- function(x) {
  n  <- length(x)
  m  <- mean(x)
  s  <- sd(x)
  i  <- which.max(abs(x - m))
  G  <- abs(x[i] - m) / s
  t2 <- n * (n - 2) * G^2 / ((n - 1)^2 - n * G^2)
  p  <- min(1, 2 * n * pt(sqrt(t2), df = n - 2, lower.tail = FALSE))
  list(estadistico = G, p_valor = p, indice = i, valor = x[i])
}

# Grubbs repetido: quita el valor más extremo mientras el test lo declare atípico.
#   alpha    : nivel de significación
#   max_iter : tope de repeticiones (si lo alcanza, `convergio` = FALSE)
# Devuelve list(n_marcados, indices, convergio); `indices` son posiciones en el x original.
grubbs_iterativo <- function(x, alpha = 0.05, max_iter = 100) {
  idx <- seq_along(x)
  marcados <- integer(0)
  convergio <- TRUE
  for (i in seq_len(max_iter)) {
    if (length(x) < 10) break
    g <- grubbs_una_vez(x)
    if (g$p_valor >= alpha) break          # ya no hay atípicos según el test
    marcados <- c(marcados, idx[g$indice])
    x   <- x[-g$indice]
    idx <- idx[-g$indice]
    if (i == max_iter) convergio <- FALSE  # se agotaron las repeticiones
  }
  list(n_marcados = length(marcados), indices = marcados, convergio = convergio)
}

# =============================================================================
# v04 — Distancia de Mahalanobis (multivariado)
# =============================================================================

# Distancia de Mahalanobis al cuadrado con media y covarianza clásicas.
# Devuelve un vector con una distancia por fila de X.
mahalanobis_clasica <- function(X) {
  X <- as.matrix(X)
  stats::mahalanobis(X, colMeans(X), stats::cov(X))
}

# Distancia de Mahalanobis al cuadrado con el estimador robusto MCD
# (Minimum Covariance Determinant, paquete robustbase).
#   alpha : fracción de filas que usa el MCD (entre 0,5 y 1). Más alto = menos robusto.
# Devuelve una lista con:
#   d2      : distancias al cuadrado (NA si el MCD no se pudo calcular)
#   h       : número de filas que usó el MCD (0 si falló)
#   valido  : TRUE si el MCD terminó sin avisos de singularidad
#   aviso   : texto del aviso de robustbase (NA si no hubo)
#   centro, covarianza : estimaciones robustas
mahalanobis_robusta <- function(X, alpha = 0.75, nsamp = 500, semilla = SEMILLA) {
  X <- as.matrix(X)
  aviso <- NA_character_
  set.seed(semilla)
  r <- withCallingHandlers(
    robustbase::covMcd(X, alpha = alpha, nsamp = nsamp),
    warning = function(w) {
      aviso <<- substr(gsub("\\s+", " ", conditionMessage(w)), 1, 120)
      invokeRestart("muffleWarning")
    })
  h <- length(r$best)
  d2 <- tryCatch(stats::mahalanobis(X, r$center, r$cov), error = function(e) rep(NA_real_, nrow(X)))
  list(d2 = d2, h = h, valido = (h > 0 && is.na(aviso)), aviso = aviso,
       centro = r$center, covarianza = r$cov)
}

# Índice de Jaccard entre dos vectores lógicos (coincidencia de dos marcas)
jaccard_logico <- function(a, b) {
  u <- sum(a | b)
  if (u == 0) return(NA_real_)
  sum(a & b) / u
}

# =============================================================================
# v05 — Mezclas gaussianas (GMM) con mclust
# =============================================================================

# Ajusta mclust para G = 1..G_max usando el prior conjugado de mclust (priorControl()),
# que evita componentes con varianza cero cuando hay valores repetidos.
# Devuelve una lista con:
#   tabla : una fila por G con el mejor BIC, el modelo que lo logra y la mejora relativa
#           respecto al G anterior ((BIC_G - BIC_{G-1}) / |BIC_{G-1}|)
#   ajuste: el objeto Mclust con el mejor BIC global (suele ser el G más alto)
curva_bic_gmm <- function(X, G = 1:9, semilla = SEMILLA) {
  set.seed(semilla)
  m <- mclust::Mclust(X, G = G, prior = mclust::priorControl(), verbose = FALSE)
  mejor_bic <- apply(m$BIC, 1, max, na.rm = TRUE)
  mejor_modelo <- apply(m$BIC, 1, function(r) names(which.max(r)))
  tabla <- data.frame(G = as.integer(rownames(m$BIC)), bic = as.numeric(mejor_bic),
                      modelo = as.character(mejor_modelo), stringsAsFactors = FALSE)
  tabla$mejora_rel_vs_anterior <- c(NA, diff(tabla$bic) / abs(tabla$bic[-nrow(tabla)]))
  list(tabla = tabla, ajuste = m)
}

# Regla del codo: el menor G tal que pasar a G + 1 mejora el BIC menos que `umbral`
# (en proporción del BIC anterior). Si ningún G cumple, devuelve el mayor G probado.
elegir_G_codo <- function(tabla, umbral = 0.05) {
  mejora_siguiente <- c(tabla$mejora_rel_vs_anterior[-1], NA)   # mejora de pasar de G a G + 1
  idx <- which(!is.na(mejora_siguiente) & mejora_siguiente < umbral)
  if (length(idx) == 0) return(max(tabla$G))
  tabla$G[min(idx)]
}

# Ajusta un GMM con G componentes fijo (prior de mclust) y devuelve lo necesario para marcar anomalías:
#   clase, pmax (probabilidad posterior máxima), log_densidad de cada fila bajo la mezcla
ajustar_gmm_fijo <- function(X, G, semilla = SEMILLA) {
  set.seed(semilla)
  m <- mclust::Mclust(X, G = G, prior = mclust::priorControl(), verbose = FALSE)
  ld <- mclust::dens(data = X, modelName = m$modelName, parameters = m$parameters, logarithm = TRUE)
  list(modelo = m$modelName, G = m$G, bic = m$bic, loglik = m$loglik,
       clase = m$classification, pmax = apply(m$z, 1, max), log_densidad = ld,
       proporciones = m$parameters$pro, ajuste = m)
}

# =============================================================================
# v06 — LOF (Local Outlier Factor) con dbscan
# =============================================================================

# LOF de cada PERFIL ÚNICO (matriz o dist) y traslado a las filas originales.
#   x_unico   : matriz de perfiles únicos, o un objeto dist (p. ej. Gower)
#   id_perfil : para cada fila original, el número de fila de su perfil en x_unico
#   minPts    : vecinos que usa LOF
# Devuelve un vector con una puntuación LOF por fila original.
lof_por_filas <- function(x_unico, id_perfil, minPts) {
  lof_perfil <- dbscan::lof(x_unico, minPts = minPts)
  lof_perfil[id_perfil]
}

# =============================================================================
# v08 — Consenso y validación
# =============================================================================

# Recalcula, para cualquier tabla con las 14 variables originales, la puntuación 0-1 de cada método
# (percentil de la medida de rareza; 1 = más raro), con las mismas definiciones de v04 a v07.
#   d : data.frame con pago, megas, dias_int, dias_redes y las 10 variables Si/No como factor (No/Si)
# Devuelve un data.frame con una fila por fila de d y las columnas:
#   uni (máximo |z| de las 4 numéricas), mv (Mahalanobis clásica E1), gmm (-log densidad, G = 3),
#   lof (LOF de Gower con minPts = 30), ctx (|residuo| robusto de log(pago)), col (rareza del perfil Si/No)
puntuaciones_metodos <- function(d, G_gmm = 3, minPts_lof = 30, semilla = SEMILLA) {
  n <- nrow(d); alias_bin <- names(COLS_BIN)
  es_si <- sapply(alias_bin, function(v) d[[v]] == "Si")
  # --- E1: 4 numéricas estandarizadas (log1p en pago y megas)
  X <- scale(cbind(pago_log = log1p(d$pago), megas_log = log1p(d$megas), dias_int = d$dias_int, dias_redes = d$dias_redes))
  X <- matrix(as.numeric(X), nrow = n)
  # --- Univariado y Mahalanobis clásica
  uni <- rank(apply(abs(X), 1, max), ties.method = "average") / n
  mv  <- rank(mahalanobis_clasica(X), ties.method = "average") / n
  # --- GMM (E1, prior de mclust), densidad baja = más raro
  set.seed(semilla)
  m <- mclust::Mclust(X, G = G_gmm, modelNames = "VVV", prior = mclust::priorControl(), verbose = FALSE)
  ld <- mclust::dens(data = X, modelName = m$modelName, parameters = m$parameters, logarithm = TRUE)
  gmm <- rank(-ld, ties.method = "average") / n
  # --- LOF con Gower sobre perfiles únicos (14 variables originales)
  df_g <- data.frame(pago = log1p(d$pago), megas = log1p(d$megas), dias_int = d$dias_int, dias_redes = d$dias_redes,
                     d[alias_bin])
  clave <- do.call(paste, c(unname(as.list(d[c("pago", "megas", "dias_int", "dias_redes", alias_bin)])), sep = "|"))
  id_perfil <- match(clave, unique(clave))
  df_unico <- df_g[!duplicated(clave), , drop = FALSE]
  lof <- rank(dbscan::lof(cluster::daisy(df_unico, metric = "gower"), minPts = minPts_lof)[id_perfil], ties.method = "average") / n
  # --- Contextual: residuo robusto de log(pago)
  dm <- data.frame(log_pago = log(d$pago), log_megas = log(d$megas), megas_es_55 = as.integer(d$megas == 55),
                   dias_int = d$dias_int, dias_redes = d$dias_redes, es_si * 1L)
  names(dm)[-(1:5)] <- paste0(alias_bin, "_01")
  f <- stats::as.formula(paste("log_pago ~", paste(setdiff(names(dm), "log_pago"), collapse = " + ")))
  rr <- MASS::rlm(f, data = dm, maxit = 100)
  ctx <- rank(abs(stats::resid(rr) / rr$s), ties.method = "average") / n
  # --- Colectiva: rareza del perfil Si/No
  clave_bin <- do.call(paste0, lapply(alias_bin, function(v) as.integer(es_si[, v])))
  col <- rank(-as.integer(table(clave_bin)[clave_bin]), ties.method = "average") / n
  data.frame(uni = uni, mv = mv, gmm = gmm, lof = lof, ctx = ctx, col = col)
}

# Área bajo la curva ROC (Mann-Whitney) y precisión promedio (área bajo la curva precisión-exhaustividad)
auc_roc <- function(score, y) {
  r <- rank(score, ties.method = "average"); n1 <- sum(y == 1); n0 <- sum(y == 0)
  (sum(r[y == 1]) - n1 * (n1 + 1) / 2) / (n1 * n0)
}
auc_pr <- function(score, y) {
  o <- order(score, decreasing = TRUE); yy <- y[o]
  prec <- cumsum(yy) / seq_along(yy)
  sum(prec[yy == 1]) / sum(yy)
}
# Métricas al marcar el top `pct` de las filas, y R-precisión (precisión con k = número de anomalías reales)
metricas_corte <- function(score, y, pct = 0.05) {
  flag <- score > stats::quantile(score, 1 - pct, type = 7)
  tp <- sum(flag & y == 1); fp <- sum(flag & y == 0); fn <- sum(!flag & y == 1); tn <- sum(!flag & y == 0)
  prec <- if (tp + fp > 0) tp / (tp + fp) else NA_real_; rec <- tp / (tp + fn)
  f1 <- if (!is.na(prec) && prec + rec > 0) 2 * prec * rec / (prec + rec) else 0
  k <- sum(y == 1); r_prec <- sum(y[order(score, decreasing = TRUE)[seq_len(k)]] == 1) / k
  c(tp = tp, fp = fp, fn = fn, tn = tn, precision = prec, exhaustividad = rec, f1 = f1, r_precision = r_prec)
}

# Inyecta anomalías sintéticas (filas nuevas añadidas al final) de tres tipos repartidos por igual:
#   A "global":      pago y megas muy altos (entre 1 y 2,5 veces su percentil 99)
#   B "contextual":  pago bajo con megas altos (cada valor es plausible, la combinación no)
#   C "colectiva":   8 a 10 actividades Si/No en Si (perfil raro) con números típicos
# Devuelve list(datos = tabla ampliada, y = vector 0/1, tipo = tipo por fila).
inyectar_anomalias <- function(d, tasa, semilla) {
  set.seed(semilla)
  n <- nrow(d); k <- max(3, round(tasa * n)); alias_bin <- names(COLS_BIN)
  base <- d[sample.int(n, k), , drop = FALSE]
  tipo <- rep(c("A_global", "B_contextual", "C_colectiva"), length.out = k)
  q <- function(x, p) as.numeric(stats::quantile(x, p))
  for (i in seq_len(k)) {
    if (tipo[i] == "A_global") {
      base$pago[i]  <- round(q(d$pago, 0.99)  * stats::runif(1, 1, 2.5))
      base$megas[i] <- round(q(d$megas, 0.99) * stats::runif(1, 1, 2.5))
    } else if (tipo[i] == "B_contextual") {
      base$pago[i]  <- sample(d$pago[d$pago <= q(d$pago, 0.10)], 1)
      base$megas[i] <- sample(d$megas[d$megas >= q(d$megas, 0.90)], 1)
    } else {
      n_si <- sample(8:10, 1); si <- sample(alias_bin, n_si)
      for (v in alias_bin) base[[v]][i] <- factor(if (v %in% si) "Si" else "No", levels = c("No", "Si"))
    }
  }
  list(datos = rbind(d, base), y = c(rep(0L, n), rep(1L, k)), tipo = c(rep("real", n), tipo))
}
