# =============================================================================
# ARCHIVO:   scripts/versiones/v0.5.0_modelado.R
# VERSIÓN:   0.5.0  (Etapa 5: modelado)
# FECHA:     2026-11-27
# OBJETIVO:  Ajustar, SOLO con el conjunto de entrenamiento, los modelos de
#            pronóstico del proyecto para el punto medio del paralelo:
#            Naive, Seasonal Naive, media móvil, ETS, ARIMA y SARIMA, y revisar
#            si sus residuos se comportan como se espera.
#
# QUÉ HACE (resumen):
#   1. Lee serie_temporal.csv (v0.2.0) y reproduce la partición cronológica 70/15/15.
#   2. Ajusta las referencias simples: Naive, Seasonal Naive y medias móviles.
#   3. ETS: prueba 6 especificaciones en Bs (error aditivo/multiplicativo; sin tendencia,
#      con tendencia o con tendencia amortiguada) y 3 en logaritmo (el paquete solo
#      admite error aditivo con transformación); elige por AICc.
#   4. ARIMA: recorre una rejilla (p, q hasta 3; con y sin deriva; d según v0.4.0)
#      en Bs y en logaritmo; elige por AICc. SARIMA: añade parte estacional semanal
#      al mejor ARIMA como CONTRASTE (la v0.4.0 no halló estacionalidad en el nivel).
#   5. Tablas de parámetros, ajuste dentro de la muestra y diagnóstico de residuos
#      (Ljung-Box, Ljung-Box de los cuadrados, Jarque-Bera).
#   6. Prueba de humo del pronóstico (h = HORIZONTE_PRONOSTICO) de cada modelo.
#   7. Guarda los modelos en resultados/modelos/ y hace pruebas de funcionamiento.
#
# QUÉ NO HACE: NO evalúa el pronóstico (no usa validación ni prueba: eso es la
#              v0.6.0), NO genera el pronóstico final (v0.7.0), NO modifica datos y
#              NO atribuye causas. El AICc solo compara modelos de la misma familia
#              y escala sobre los mismos datos; no es una medida de acierto futuro.
#              Las métricas "dentro de la muestra" son informativas, no para elegir.
#
# FUNCIONALIDADES INCORPORADAS: modelado completo con 9 modelos (9 tablas de
#   resultados, 7 gráficos, archivo .rds con los modelos).
# CORRECCIONES RESPECTO A v0.4.0: ninguna.
#
# ARCHIVOS QUE USA:    configuracion/config.R, configuracion/parametros_modelos.R,
#                      datos/procesados/serie_temporal.csv
# ARCHIVOS QUE GENERA: resultados/tablas/v0.5.0_*.csv, resultados/graficos/v0.5.0_*.png,
#                      resultados/modelos/v0.5.0_modelos_entrenamiento.rds
#
# PAQUETES: readr, dplyr, tidyr, lubridate, ggplot2, scales, tseries, forecast
# REQUIERE: R 4.1 o superior.
#
# CÓMO EJECUTARLO EN RSTUDIO:
#   1. File > Open Project... > Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj
#   2. Abrir este archivo y presionar "Source" (Ctrl + Shift + S).
# =============================================================================


# =============================================================================
# 0. PREPARACIÓN
# =============================================================================
VERSION_SCRIPT <- "0.5.0"
inicio_ejecucion <- Sys.time()

.carpeta <- normalizePath(getwd(), winslash = "/", mustWork = TRUE)
repeat {
  if (file.exists(file.path(.carpeta, "configuracion", "config.R"))) break
  .padre <- dirname(.carpeta)
  if (identical(.padre, .carpeta)) {
    stop("No se encontró 'configuracion/config.R'. En RStudio use File > Open Project... ",
         "y abra 'Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj'.", call. = FALSE)
  }
  .carpeta <- .padre
}
source(file.path(.carpeta, "configuracion", "config.R"), encoding = "UTF-8")
.ruta_parametros <- file.path(.carpeta, "configuracion", "parametros_modelos.R")
if (!file.exists(.ruta_parametros)) {
  stop("No existe 'configuracion/parametros_modelos.R'. Copie el archivo desde el ZIP del proyecto.", call. = FALSE)
}
source(.ruta_parametros, encoding = "UTF-8")
rm(list = ls(pattern = "^\\.(carpeta|padre|ruta_parametros)$", all.names = TRUE))

verificar_paquetes(c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales", "tseries", "forecast"))
suppressPackageStartupMessages({
  library(readr); library(dplyr); library(tidyr)
  library(lubridate); library(ggplot2); library(scales)
})
crear_directorios_proyecto()
message("== Modelado v", VERSION_SCRIPT, " iniciado: ", format(inicio_ejecucion), " ==")

# --- Funciones auxiliares ------------------------------------------------------
guardar_tabla <- function(tabla, nombre) {
  ruta <- file.path(DIR_TABLAS, paste0("v", VERSION_SCRIPT, "_", nombre, ".csv"))
  tabla <- dplyr::mutate(tabla, dplyr::across(dplyr::where(~ inherits(.x, "Date")), as.character),
                         dplyr::across(dplyr::where(is.double), ~ ifelse(is.na(.x), NA_character_, trimws(formatC(.x, digits = 10, format = "g")))))   # texto limpio: evita colas como 0.15310000000000001
  readr::write_csv(tabla, ruta, na = "")
  message("  [tabla]   ", basename(ruta), "  (", nrow(tabla), " filas)")
  invisible(ruta)
}
.graficos_guardados <- character(0)
guardar_grafico <- function(grafico, nombre, ancho = GRAFICO_ANCHO_PULGADAS, alto = GRAFICO_ALTO_PULGADAS) {
  ruta <- file.path(DIR_GRAFICOS, paste0("v", VERSION_SCRIPT, "_", nombre, ".png"))
  ggplot2::ggsave(ruta, plot = grafico, width = ancho, height = alto,
                  dpi = GRAFICO_RESOLUCION_DPI, bg = "white")
  .graficos_guardados <<- c(.graficos_guardados, ruta)
  message("  [gráfico] ", basename(ruta))
  invisible(ruta)
}
fmt <- function(x, decimales = 0) {
  format(round(x, decimales), big.mark = ".", decimal.mark = ",", nsmall = decimales, trim = TRUE)
}
tema_proyecto <- function() {
  theme_minimal(base_size = 12) +
    theme(plot.title = element_text(face = "bold", size = 14),
          plot.subtitle = element_text(color = "grey30"),
          plot.caption = element_text(color = "grey40", hjust = 0),
          legend.position = "bottom", panel.grid.minor = element_blank())
}
redondear <- function(tabla, decimales = 4) {
  dplyr::mutate(tabla, dplyr::across(dplyr::where(is.double), ~ round(.x, decimales)))
}
envolver <- function(texto, ancho = 120) paste(strwrap(texto, width = ancho), collapse = "\n")

# Asimetría y curtosis en exceso por momentos (las que usa Jarque-Bera; normal = 0)
momentos_forma <- function(x) {
  x <- x[!is.na(x)]; m2 <- mean((x - mean(x))^2)
  c(asimetria = mean((x - mean(x))^3) / m2^1.5, curtosis_exceso = mean((x - mean(x))^4) / m2^2 - 3)
}
# Regla de parsimonia: entre los modelos a no más de UMBRAL_DELTA_AICC_PARSIMONIA unidades de AICc del
# mejor, se elige el de menos parámetros (a igualdad, el de menor AICc). Con umbral 0 = menor AICc puro.
marcar_elegido <- function(d, n_par) {
  cand <- which(!is.na(d$delta_aicc) & d$delta_aicc <= UMBRAL_DELTA_AICC_PARSIMONIA + 1e-9)
  i <- cand[order(n_par[cand], d$aicc[cand])[1]]
  d$elegido <- seq_len(nrow(d)) == i
  d
}
lambda_de <- function(escala) if (identical(escala, "logaritmo")) 0 else NULL

# Referencias simples: se guardan como listas con lo mínimo para ajustarlas y pronosticar
fitted_naive  <- function(x)    c(NA_real_, x[-length(x)])
fitted_snaive <- function(x, m) c(rep(NA_real_, m), x[seq_len(length(x) - m)])
fitted_ma     <- function(x, k) {      # promedio de los k días ANTERIORES (un paso adelante)
  ma <- as.numeric(stats::filter(x, rep(1 / k, k), sides = 1))   # ma[i] = promedio de x[i-k+1 .. i]
  c(NA_real_, ma[-length(ma)])
}

# Pronóstico de cualquier modelo del proyecto: devuelve punto e intervalo (nivel NIVEL_CONFIANZA)
pronosticar_modelo <- function(modelo, h = HORIZONTE_PRONOSTICO, nivel = NIVEL_CONFIANZA) {
  pct <- nivel * 100
  if (identical(modelo$tipo, "media_movil")) {
    # La media móvil no es un modelo probabilístico: su intervalo se arma con los
    # errores REALES que habría tenido en el entrenamiento a h días (cuantiles empíricos).
    y <- as.numeric(modelo$y); k <- modelo$k; ma <- as.numeric(stats::filter(y, rep(1 / k, k), sides = 1))
    punto <- rep(mean(utils::tail(y, k)), h)
    alfa <- (1 - nivel) / 2
    lim <- vapply(seq_len(h), function(j) {
      idx <- which(!is.na(ma))
      idx <- idx[idx + j <= length(y)]
      e <- y[idx + j] - ma[idx]
      stats::quantile(e, c(alfa, 1 - alfa), names = FALSE)
    }, numeric(2))
    return(tibble(paso = seq_len(h), punto = punto, inferior = punto + lim[1, ], superior = punto + lim[2, ]))
  }
  f <- switch(modelo$tipo,
              naive  = forecast::naive(modelo$y, h = h, level = pct),
              snaive = forecast::snaive(modelo$y, h = h, level = pct),
              forecast::forecast(modelo$ajuste, h = h, level = pct))
  tibble(paso = seq_len(h), punto = as.numeric(f$mean),
         inferior = as.numeric(f$lower[, 1]), superior = as.numeric(f$upper[, 1]))
}
# Valores ajustados un paso adelante, en Bs, para cualquier modelo del proyecto
ajustados_modelo <- function(modelo, m = PERIODO_ESTACIONAL) {
  y <- as.numeric(modelo$y)
  switch(modelo$tipo,
         naive = fitted_naive(y), snaive = fitted_snaive(y, m), media_movil = fitted_ma(y, modelo$k),
         as.numeric(stats::fitted(modelo$ajuste)))
}
# Residuos de innovación (los que usan los diagnósticos); para las referencias simples, el error en Bs
residuos_modelo <- function(modelo) {
  y <- as.numeric(modelo$y)
  if (modelo$tipo %in% c("naive", "snaive", "media_movil")) y - ajustados_modelo(modelo)
  else as.numeric(stats::residuals(modelo$ajuste))
}
# Número de parámetros ARMA estimados (para los grados de libertad de Ljung-Box)
gl_arma <- function(modelo) {
  if (modelo$tipo %in% c("arima", "sarima")) sum(modelo$ajuste$arma[1:4]) else 0
}


# =============================================================================
# 1. LECTURA Y PARTICIÓN CRONOLÓGICA (misma regla que la v0.4.0)
# =============================================================================
message("\n[1/9] Lectura y partición cronológica")
ruta_serie <- file.path(DIR_DATOS_PROCESADOS, "serie_temporal.csv")
if (!file.exists(ruta_serie)) {
  stop("No existe 'datos/procesados/serie_temporal.csv'.\n",
       "Ejecute primero scripts/versiones/v0.2.0_limpieza.R", call. = FALSE)
}
md5_serie_inicial <- unname(tools::md5sum(ruta_serie))
serie_completa <- readr::read_csv(
  ruta_serie, progress = FALSE,
  col_types = cols(.default = col_double(), fecha = col_date(),
                   dia_completo = col_logical(), dia_revisar = col_logical(), usar_en_modelo = col_logical(),
                   regimen_oficial = col_character(), periodo_orden_paralelo = col_character()))
faltan <- setdiff(c("fecha", "paralelo_punto_medio", "dia_revisar", "usar_en_modelo"), names(serie_completa))
if (length(faltan) > 0) stop("A serie_temporal.csv le faltan columnas: ", paste(faltan, collapse = ", "),
                             ". Vuelva a ejecutar v0.2.0_limpieza.R", call. = FALSE)

serie <- serie_completa |> filter(usar_en_modelo) |> arrange(fecha)
n_dias <- nrow(serie)
contiguos <- all(as.numeric(diff(serie$fecha)) == 1)
if (!contiguos) stop("Los días usables no son consecutivos; los modelos requieren una serie regular.", call. = FALSE)
if (anyNA(serie$paralelo_punto_medio)) stop("Hay valores ausentes en 'paralelo_punto_medio' dentro de los días usables.", call. = FALSE)

n_ent     <- round(n_dias * PORC_ENTRENAMIENTO)
n_val_fin <- round(n_dias * (PORC_ENTRENAMIENTO + PORC_VALIDACION))
n_val <- n_val_fin - n_ent; n_pru <- n_dias - n_val_fin
serie$particion <- factor(c(rep("entrenamiento", n_ent), rep("validacion", n_val), rep("prueba", n_pru)),
                          levels = c("entrenamiento", "validacion", "prueba"))

entrenamiento <- serie[seq_len(n_ent), ]            # ÚNICOS datos que usan los modelos de este script
fechas_ent <- entrenamiento$fecha
x_ent <- entrenamiento$paralelo_punto_medio
y_ent <- stats::ts(x_ent, frequency = PERIODO_ESTACIONAL)
# Con 22/07/2024 (lunes) como primer día y período 7, la posición 1 del ciclo es el lunes.
VENTANA_CALENTAMIENTO <- max(c(VENTANAS_MEDIA_MOVIL, PERIODO_ESTACIONAL))
idx_comun <- (VENTANA_CALENTAMIENTO + 1):n_ent       # misma ventana de comparación para todos los modelos
message("  Días usables: ", n_dias, " | entrenamiento ", n_ent, " (", format(min(fechas_ent)), " a ",
        format(max(fechas_ent)), ") | validación ", n_val, " | prueba ", n_pru)
message("  Los modelos se ajustan solo con el entrenamiento; la ventana común de comparación empieza en el día ",
        VENTANA_CALENTAMIENTO + 1, " (", format(fechas_ent[VENTANA_CALENTAMIENTO + 1]), ").")

modelos <- list()       # aquí se guardan los 9 modelos
ficha   <- list()       # descripción de cada modelo (para la tabla de modelos)


# =============================================================================
# 2. REFERENCIAS SIMPLES: NAIVE, SEASONAL NAIVE, MEDIA MÓVIL
# =============================================================================
message("\n[2/9] Referencias simples")
modelos$naive              <- list(tipo = "naive",  y = y_ent, k = NA_integer_)
modelos$naive_estacional   <- list(tipo = "snaive", y = y_ent, k = NA_integer_)
for (k in VENTANAS_MEDIA_MOVIL) {
  modelos[[paste0("media_movil_", k)]] <- list(tipo = "media_movil", y = y_ent, k = k)
}
ficha$naive            <- list(familia = "Naive", escala = "Bs",
                               especificacion = "El pronóstico es el último valor observado",
                               nota = "Referencia obligatoria: todo modelo debe compararse con ella")
ficha$naive_estacional <- list(familia = "Seasonal Naive", escala = "Bs",
                               especificacion = paste0("El pronóstico repite el valor de hace ", PERIODO_ESTACIONAL, " días"),
                               nota = "Se incluye como contraste; la estacionalidad del nivel es casi nula (v0.4.0)")
for (k in VENTANAS_MEDIA_MOVIL) {
  ficha[[paste0("media_movil_", k)]] <- list(familia = "Media móvil", escala = "Bs",
                               especificacion = paste0("Promedio de los últimos ", k, " días (pronóstico plano)"),
                               nota = "Intervalos empíricos (errores reales del entrenamiento a cada horizonte)")
}
message("  Ajustados: naive, naive estacional (", PERIODO_ESTACIONAL, "), medias móviles de ",
        paste(VENTANAS_MEDIA_MOVIL, collapse = " y "), " días")


# =============================================================================
# 3. ETS (suavizamiento exponencial): 6 especificaciones en Bs y 3 en logaritmo
# =============================================================================
message("\n[3/9] ETS")
escalas <- if (AJUSTAR_VARIANTES_LOGARITMO) c("Bs", "logaritmo") else "Bs"
# Nota: forecast::ets solo admite error ADITIVO cuando se usa transformación (logaritmo).
espec_ets <- tidyr::expand_grid(escala = escalas, error = c("A", "M"), tendencia = c("N", "A", "Ad")) |>
  filter(!(escala == "logaritmo" & error == "M"))
ajustar_ets <- function(y, error, tendencia, escala) {
  tryCatch(suppressWarnings(
    forecast::ets(y, model = paste0(error, ifelse(tendencia == "N", "N", "A"), "N"),
                  damped = if (tendencia == "Ad") TRUE else if (tendencia == "A") FALSE else NULL,
                  lambda = lambda_de(escala))),
    error = function(e) NULL)
}
candidatos_ets <- list(); ajustes_ets <- list()
for (i in seq_len(nrow(espec_ets))) {
  esc <- espec_ets$escala[i]
  a <- ajustar_ets(y_ent, espec_ets$error[i], espec_ets$tendencia[i], esc)
  id <- paste(esc, espec_ets$error[i], espec_ets$tendencia[i], sep = "|")
  ajustes_ets[[id]] <- a
  candidatos_ets[[id]] <- tibble(
    escala = esc, error = espec_ets$error[i], tendencia = espec_ets$tendencia[i],
    especificacion = if (is.null(a)) NA_character_ else a$method,
    aicc = if (is.null(a)) NA_real_ else a$aicc,
    aic = if (is.null(a)) NA_real_ else a$aic,
    bic = if (is.null(a)) NA_real_ else a$bic,
    n_parametros = if (is.null(a)) NA_integer_ else length(a$par))
}
tabla_ets <- bind_rows(candidatos_ets) |>
  group_by(escala) |>
  mutate(mejor_aicc = !is.na(aicc) & aicc == min(aicc, na.rm = TRUE), delta_aicc = aicc - min(aicc, na.rm = TRUE)) |>
  group_modify(~ marcar_elegido(.x, .x$n_parametros)) |>
  ungroup() |> redondear()
for (esc in escalas) {
  fila <- tabla_ets |> filter(escala == esc, elegido) |> slice(1)
  id <- paste(esc, fila$error, fila$tendencia, sep = "|")
  nombre <- if (esc == "Bs") "ets" else "ets_log"
  modelos[[nombre]] <- list(tipo = "ets", y = y_ent, k = NA_integer_, ajuste = ajustes_ets[[id]])
  ficha[[nombre]] <- list(familia = "ETS", escala = esc, especificacion = ajustes_ets[[id]]$method,
                          nota = if (esc == "Bs") "Elegido entre 6 especificaciones (regla de parsimonia sobre el AICc)"
                                 else "Elegido entre 3 especificaciones (error aditivo) ajustadas sobre ln(x)")
  message("  ETS (", esc, "): ", ajustes_ets[[id]]$method, "  AICc = ", fmt(ajustes_ets[[id]]$aicc, 1))
}
guardar_tabla(tabla_ets |> select(escala, error, tendencia, especificacion, n_parametros, aicc, aic, bic, delta_aicc, mejor_aicc, elegido),
              "01_candidatos_ets")


# =============================================================================
# 4. ARIMA (rejilla) y SARIMA (contraste estacional)
# =============================================================================
message("\n[4/9] ARIMA y SARIMA")
# Se prueban dos métodos de estimación (CSS-ML y ML exacto) y se conserva el de mayor verosimilitud:
# con órdenes altos, el optimizador por defecto a veces se queda en un óptimo local.
ajustar_arima <- function(y, p, q, deriva, escala, P = 0, Q = 0) {
  ajustes <- lapply(c("CSS-ML", "ML"), function(metodo) {
    tryCatch(suppressWarnings(
      forecast::Arima(y, order = c(p, D_DIFERENCIAS, q),
                      seasonal = if (P + Q > 0) list(order = c(P, 0, Q), period = PERIODO_ESTACIONAL) else c(0, 0, 0),
                      include.constant = deriva,   # con d = 1 equivale a incluir deriva (tendencia lineal); con d = 0, una media
                      lambda = lambda_de(escala), method = metodo)),
      error = function(e) NULL)
  })
  ajustes <- Filter(Negate(is.null), ajustes)
  if (length(ajustes) == 0) return(NULL)
  ajustes[[which.max(vapply(ajustes, function(a) a$loglik, numeric(1)))]]
}
rejilla <- tidyr::expand_grid(escala = escalas, deriva = PROBAR_CON_DERIVA, p = 0:ORDEN_MAX_P, q = 0:ORDEN_MAX_Q)
ajustes_arima <- vector("list", nrow(rejilla))
filas <- vector("list", nrow(rejilla))
for (i in seq_len(nrow(rejilla))) {
  a <- ajustar_arima(y_ent, rejilla$p[i], rejilla$q[i], rejilla$deriva[i], rejilla$escala[i])
  ajustes_arima[[i]] <- a
  filas[[i]] <- tibble(aicc = if (is.null(a)) NA_real_ else a$aicc,
                       aic = if (is.null(a)) NA_real_ else a$aic,
                       bic = if (is.null(a)) NA_real_ else a$bic,
                       log_verosimilitud = if (is.null(a)) NA_real_ else a$loglik,
                       n_coeficientes = if (is.null(a)) NA_integer_ else length(stats::coef(a)))
}
tabla_arima <- bind_cols(rejilla, bind_rows(filas)) |>
  mutate(modelo = paste0("ARIMA(", p, ",", D_DIFERENCIAS, ",", q, ")", ifelse(deriva, " con deriva", ""))) |>
  group_by(escala) |>
  mutate(mejor_aicc = !is.na(aicc) & aicc == min(aicc, na.rm = TRUE), delta_aicc = aicc - min(aicc, na.rm = TRUE)) |>
  group_modify(~ marcar_elegido(.x, .x$n_coeficientes)) |>
  ungroup()
tabla_arima <- tabla_arima[order(match(tabla_arima$escala, escalas)), ]      # mismo orden que la rejilla
for (esc in escalas) {
  i <- which(rejilla$escala == esc & tabla_arima$elegido)
  nombre <- if (esc == "Bs") "arima" else "arima_log"
  modelos[[nombre]] <- list(tipo = "arima", y = y_ent, k = NA_integer_, ajuste = ajustes_arima[[i]])
  ficha[[nombre]] <- list(familia = "ARIMA", escala = esc,
                          especificacion = paste0(tabla_arima$modelo[i], if (esc != "Bs") " sobre ln(x)" else ""),
                          nota = paste0("Elegido entre ", sum(rejilla$escala == esc), " combinaciones: el más simple con ΔAICc ≤ ",
                                        UMBRAL_DELTA_AICC_PARSIMONIA, " (menor AICc: ", tabla_arima$modelo[which(rejilla$escala == esc & tabla_arima$mejor_aicc)], ")"))
  message("  ARIMA (", esc, "): ", tabla_arima$modelo[i], "  AICc = ", fmt(tabla_arima$aicc[i], 1))
}
guardar_tabla(tabla_arima |> mutate(d = D_DIFERENCIAS) |>
                select(escala, modelo, p, d, q, deriva, aicc, aic, bic, log_verosimilitud, n_coeficientes, delta_aicc, mejor_aicc, elegido) |>
                redondear(), "02_candidatos_arima")

# SARIMA: parte estacional (P, Q) sobre el mejor ARIMA en Bs. Es un CONTRASTE.
base <- modelos$arima$ajuste
p0 <- base$arma[1]; q0 <- base$arma[2]; deriva0 <- "drift" %in% names(stats::coef(base)) || "intercept" %in% names(stats::coef(base))
comb_est <- tidyr::expand_grid(P = 0:ORDEN_ESTACIONAL_MAX, Q = 0:ORDEN_ESTACIONAL_MAX)
ajustes_sarima <- lapply(seq_len(nrow(comb_est)), function(i) ajustar_arima(y_ent, p0, q0, deriva0, "Bs", comb_est$P[i], comb_est$Q[i]))
tabla_sarima <- comb_est |>
  mutate(modelo = paste0("SARIMA(", p0, ",", D_DIFERENCIAS, ",", q0, ")(", P, ",0,", Q, ")[", PERIODO_ESTACIONAL, "]",
                         ifelse(deriva0, " con deriva", "")),
         aicc = vapply(ajustes_sarima, function(a) if (is.null(a)) NA_real_ else a$aicc, numeric(1)),
         bic  = vapply(ajustes_sarima, function(a) if (is.null(a)) NA_real_ else a$bic, numeric(1)),
         log_verosimilitud = vapply(ajustes_sarima, function(a) if (is.null(a)) NA_real_ else a$loglik, numeric(1)),
         es_base_sin_estacional = (P == 0 & Q == 0),
         delta_aicc_vs_base = aicc - aicc[es_base_sin_estacional])
con_est <- which(!tabla_sarima$es_base_sin_estacional)
i_s <- con_est[which.min(tabla_sarima$aicc[con_est])]
tabla_sarima$elegido_como_sarima <- seq_len(nrow(tabla_sarima)) == i_s
modelos$sarima <- list(tipo = "sarima", y = y_ent, k = NA_integer_, ajuste = ajustes_sarima[[i_s]])
mejora_sarima <- tabla_sarima$delta_aicc_vs_base[i_s] < 0
ficha$sarima <- list(familia = "SARIMA", escala = "Bs", especificacion = tabla_sarima$modelo[i_s],
                     nota = if (mejora_sarima) "La parte estacional MEJORA el AICc frente al ARIMA base"
                            else "La parte estacional NO mejora el AICc frente al ARIMA base (contraste)")
message("  SARIMA (contraste): ", tabla_sarima$modelo[i_s], "  ΔAICc frente al ARIMA base = ",
        fmt(tabla_sarima$delta_aicc_vs_base[i_s], 2))
guardar_tabla(redondear(tabla_sarima), "03_contraste_sarima")


# =============================================================================
# 5. TABLAS DE MODELOS, PARÁMETROS, AJUSTE DENTRO DE LA MUESTRA Y RESIDUOS
# =============================================================================
message("\n[5/9] Tablas de modelos, parámetros, ajuste y residuos")
orden_modelos <- c("naive", "naive_estacional", paste0("media_movil_", VENTANAS_MEDIA_MOVIL), "ets", "ets_log",
                   "arima", "arima_log", "sarima")
modelos <- modelos[orden_modelos]
etiqueta_modelo <- c(naive = "Naive", naive_estacional = paste0("Naive estacional (", PERIODO_ESTACIONAL, ")"),
                     setNames(paste0("Media móvil ", VENTANAS_MEDIA_MOVIL, " d"), paste0("media_movil_", VENTANAS_MEDIA_MOVIL)),
                     ets = "ETS", ets_log = "ETS (log)", arima = "ARIMA", arima_log = "ARIMA (log)", sarima = "SARIMA")
etiqueta_modelo <- etiqueta_modelo[orden_modelos]

tabla_modelos <- bind_rows(lapply(orden_modelos, function(id) {
  m <- modelos[[id]]; f <- ficha[[id]]
  tibble(modelo = id, etiqueta = unname(etiqueta_modelo[id]), familia = f$familia, escala = f$escala,
         especificacion = f$especificacion,
         n_entrenamiento = length(m$y), aicc = if (!is.null(m$ajuste)) m$ajuste$aicc else NA_real_,
         nota = f$nota)
})) |> redondear()
guardar_tabla(tabla_modelos, "04_modelos_ajustados")

extraer_parametros <- function(id) {
  m <- modelos[[id]]
  if (m$tipo %in% c("arima", "sarima")) {
    cf <- stats::coef(m$ajuste); se <- sqrt(diag(m$ajuste$var.coef))
    tibble(modelo = id, parametro = names(cf), valor = as.numeric(cf), error_estandar = as.numeric(se[names(cf)]),
           z = valor / error_estandar) |>
      bind_rows(tibble(modelo = id, parametro = "sigma2", valor = m$ajuste$sigma2, error_estandar = NA_real_, z = NA_real_))
  } else if (m$tipo == "ets") {
    tibble(modelo = id, parametro = names(m$ajuste$par), valor = as.numeric(m$ajuste$par), error_estandar = NA_real_, z = NA_real_) |>
      bind_rows(tibble(modelo = id, parametro = "sigma2", valor = m$ajuste$sigma2, error_estandar = NA_real_, z = NA_real_))
  } else if (m$tipo == "media_movil") {
    tibble(modelo = id, parametro = "ventana_dias", valor = m$k, error_estandar = NA_real_, z = NA_real_)
  } else if (m$tipo == "snaive") {
    tibble(modelo = id, parametro = "periodo_dias", valor = PERIODO_ESTACIONAL, error_estandar = NA_real_, z = NA_real_)
  } else tibble(modelo = id, parametro = "ninguno", valor = NA_real_, error_estandar = NA_real_, z = NA_real_)
}
tabla_parametros <- bind_rows(lapply(orden_modelos, extraer_parametros)) |>
  mutate(significativo_5pct = ifelse(is.na(z), NA, abs(z) > 1.96)) |> redondear(5)
guardar_tabla(tabla_parametros, "05_parametros")

# Ajuste dentro de la muestra (un paso adelante) sobre la ventana común. NO sirve para elegir modelos.
ajustados <- lapply(modelos, ajustados_modelo)
err_bs <- lapply(ajustados, function(f) x_ent - f)
metricas_muestra <- function(e, x) c(n = length(e), ME = mean(e), MAE = mean(abs(e)), RMSE = sqrt(mean(e^2)),
                                      MAPE_pct = mean(abs(e) / x * 100))
tabla_ajuste <- bind_rows(lapply(orden_modelos, function(id) {
  v <- metricas_muestra(err_bs[[id]][idx_comun], x_ent[idx_comun])
  tibble(modelo = id, etiqueta = unname(etiqueta_modelo[id]), n_evaluado = v[["n"]], ME_bs = v[["ME"]],
         MAE_bs = v[["MAE"]], RMSE_bs = v[["RMSE"]], MAPE_pct = v[["MAPE_pct"]])
})) |>
  mutate(RMSE_relativo_a_naive = RMSE_bs / RMSE_bs[modelo == "naive"],
         dentro_de_muestra = "Sí: errores un paso adelante sobre datos ya vistos; no es evaluación de pronóstico") |>
  redondear()
guardar_tabla(tabla_ajuste, "06_ajuste_dentro_de_muestra")

# Diagnóstico de residuos
diag_lb <- function(res, fitdf, rezagos) {
  tibble(rezago = rezagos,
         lb_residuos = vapply(rezagos, function(l) unname(stats::Box.test(res, lag = l, type = "Ljung-Box", fitdf = min(fitdf, l - 1))$statistic), numeric(1)),
         p_residuos  = vapply(rezagos, function(l) stats::Box.test(res, lag = l, type = "Ljung-Box", fitdf = min(fitdf, l - 1))$p.value, numeric(1)),
         lb_cuadrados = vapply(rezagos, function(l) unname(stats::Box.test(res^2, lag = l, type = "Ljung-Box")$statistic), numeric(1)),
         p_cuadrados  = vapply(rezagos, function(l) stats::Box.test(res^2, lag = l, type = "Ljung-Box")$p.value, numeric(1)))
}
residuos <- lapply(modelos, residuos_modelo)
res_comunes <- lapply(residuos, function(r) r[idx_comun])
tabla_residuos <- bind_rows(lapply(orden_modelos, function(id) {
  diag_lb(res_comunes[[id]], gl_arma(modelos[[id]]), REZAGOS_LJUNG_BOX) |> mutate(modelo = id, .before = 1)
})) |>
  mutate(etiqueta = unname(etiqueta_modelo[modelo]),
         conclusion_residuos = ifelse(p_residuos < NIVEL_SIGNIFICANCIA, "Quedan autocorrelaciones en los residuos", "Sin autocorrelación detectable"),
         conclusion_cuadrados = ifelse(p_cuadrados < NIVEL_SIGNIFICANCIA, "La varianza de los residuos no es constante (agrupada)", "Sin agrupamiento de la varianza detectable")) |>
  relocate(etiqueta, .after = modelo)
guardar_tabla(redondear(tabla_residuos), "07_diagnostico_residuos")

tabla_normalidad_res <- bind_rows(lapply(orden_modelos, function(id) {
  r <- res_comunes[[id]]; mo <- momentos_forma(r); n <- length(r)
  jb <- n / 6 * (mo[["asimetria"]]^2 + mo[["curtosis_exceso"]]^2 / 4)
  tibble(modelo = id, etiqueta = unname(etiqueta_modelo[id]), n = n, asimetria = mo[["asimetria"]],
         curtosis_exceso = mo[["curtosis_exceso"]], jarque_bera = jb, p_valor = stats::pchisq(jb, 2, lower.tail = FALSE))
})) |>
  mutate(decision = ifelse(p_valor < NIVEL_SIGNIFICANCIA, "Rechaza la normalidad de los residuos", "No rechaza la normalidad")) |>
  redondear()
guardar_tabla(tabla_normalidad_res, "08_normalidad_residuos")


# =============================================================================
# 6. PRUEBA DE HUMO DEL PRONÓSTICO Y GUARDADO DE LOS MODELOS
# =============================================================================
message("\n[6/9] Prueba de humo del pronóstico y guardado")
# Solo comprueba que cada modelo PUEDE pronosticar h días con intervalos coherentes.
# No se compara con datos reales: eso se hace en la v0.6.0.
humo <- lapply(modelos, pronosticar_modelo)
tabla_humo <- bind_rows(lapply(orden_modelos, function(id) {
  f <- humo[[id]]
  tibble(modelo = id, etiqueta = unname(etiqueta_modelo[id]), horizonte_dias = nrow(f),
         punto_dia_1 = f$punto[1], punto_ultimo_dia = f$punto[nrow(f)],
         ancho_intervalo_dia_1 = f$superior[1] - f$inferior[1],
         ancho_intervalo_ultimo_dia = f$superior[nrow(f)] - f$inferior[nrow(f)],
         intervalos_coherentes = all(f$inferior <= f$punto & f$punto <= f$superior) && all(is.finite(c(f$punto, f$inferior, f$superior))))
})) |>
  mutate(nivel_confianza = NIVEL_CONFIANZA,
         nota = "Pronóstico desde el último día de entrenamiento; solo verifica que el modelo funciona (no es una evaluación)") |>
  redondear()
guardar_tabla(tabla_humo, "09_prueba_de_humo_pronostico")

ruta_modelos <- file.path(DIR_MODELOS, paste0("v", VERSION_SCRIPT, "_modelos_entrenamiento.rds"))
saveRDS(list(version = VERSION_SCRIPT, creado = Sys.time(), modelos = modelos, etiquetas = etiqueta_modelo,
             fechas_entrenamiento = fechas_ent, n_entrenamiento = n_ent, periodo_estacional = PERIODO_ESTACIONAL,
             horizonte = HORIZONTE_PRONOSTICO, nivel_confianza = NIVEL_CONFIANZA),
        ruta_modelos)
message("  [modelos] ", basename(ruta_modelos), "  (", length(modelos), " modelos)")


# =============================================================================
# 7. GRÁFICOS
# =============================================================================
message("\n[7/9] Gráficos")
pie_base <- paste0("Fuente: dolar-blue-bolivia-historico.csv, serie diaria (mediana de cada día). ",
                   "Unidad: ", UNIDAD_COTIZACION, ". Zona horaria supuesta: ", ZONA_HORARIA_DATOS, ".")
escala_fecha <- scale_x_date(date_breaks = "3 months", date_labels = "%Y-%m", expand = expansion(mult = 0.01))
giro_x <- theme(axis.text.x = element_text(angle = 45, hjust = 1))
paleta_modelos <- c("Naive" = "#7F8C8D", "ARIMA" = "#1B4F72", "ETS" = "#C0392B", "Observado" = "grey20")

# --- 01 Ajuste dentro de la muestra (ARIMA y ETS) ---------------------------------
n_zoom <- 90
datos_ajuste <- bind_rows(
  tibble(fecha = fechas_ent, serie = "Observado", valor = x_ent),
  tibble(fecha = fechas_ent, serie = "ARIMA", valor = ajustados$arima),
  tibble(fecha = fechas_ent, serie = "ETS", valor = ajustados$ets)) |>
  filter(!is.na(valor), fecha >= fechas_ent[VENTANA_CALENTAMIENTO + 1])
datos_ajuste <- bind_rows(
  datos_ajuste |> mutate(panel = "Entrenamiento completo"),
  datos_ajuste |> filter(fecha > fechas_ent[n_ent - n_zoom]) |> mutate(panel = paste0("Zoom: últimos ", n_zoom, " días del entrenamiento")))
datos_ajuste$panel <- factor(datos_ajuste$panel, levels = unique(datos_ajuste$panel))
g01 <- ggplot(datos_ajuste, aes(fecha, valor, color = serie, linewidth = serie)) +
  geom_line() +
  facet_wrap(~ panel, ncol = 1, scales = "free") +
  scale_color_manual(values = paleta_modelos, name = NULL, breaks = c("Observado", "ARIMA", "ETS")) +
  scale_linewidth_manual(values = c("Observado" = 1.1, "ARIMA" = 0.6, "ETS" = 0.6), guide = "none") +
  scale_x_date(date_labels = "%Y-%m-%d", expand = expansion(mult = 0.01)) +
  scale_y_continuous(labels = function(x) fmt(x, 1)) +
  labs(title = "Ajuste dentro de la muestra: ARIMA y ETS frente a lo observado",
       subtitle = paste0("Entrenamiento (", n_ent, " días). Cada punto ajustado usa solo el pasado: predice un día adelante"),
       x = "Fecha", y = paste0("Punto medio del paralelo (", UNIDAD_COTIZACION, ")"),
       caption = paste0(envolver("Ajustarse bien a datos ya vistos no garantiza buenos pronósticos: la evaluación con datos nuevos está en la v0.6.0."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g01, "01_ajuste_dentro_de_muestra", alto = 7.5)

# --- 02 Rejilla ARIMA (ΔAICc) ----------------------------------------------------------
datos_rej <- tabla_arima |>
  mutate(panel = paste0(ifelse(escala == "Bs", "En Bs", "En logaritmo"), " · ", ifelse(deriva, "con deriva", "sin deriva")),
         etiqueta_celda = fmt(delta_aicc, 1), relleno = pmin(delta_aicc, 20))
g02 <- ggplot(datos_rej, aes(factor(q), factor(p), fill = relleno)) +
  geom_tile(color = "white", linewidth = 0.8) +
  geom_tile(data = filter(datos_rej, elegido), fill = NA, color = "black", linewidth = 1.4) +
  geom_text(aes(label = etiqueta_celda), size = 3.1) +
  facet_wrap(~ panel, ncol = 2) +
  scale_fill_gradient(low = "#27AE60", high = "#FDEDEC", name = "ΔAICc (tope 20)", limits = c(0, 20)) +
  labs(title = paste0("Rejilla de ARIMA(p, ", D_DIFERENCIAS, ", q): diferencia de AICc frente al mejor"),
       subtitle = "Cada celda es un modelo; el borde negro marca el elegido por escala. Menor ΔAICc = mejor ajuste penalizado",
       x = "q (orden de media móvil)", y = "p (orden autorregresivo)",
       caption = paste0(envolver(paste0("Regla de parsimonia: entre los modelos con ΔAICc ≤ ", UMBRAL_DELTA_AICC_PARSIMONIA,
                                    " (casi equivalentes) se elige el de menos parámetros. El AICc no es comparable entre Bs y logaritmo; solo dentro de cada escala.")), "\n", pie_base)) +
  tema_proyecto() + theme(legend.position = "right")
guardar_grafico(g02, "02_rejilla_arima_aicc", alto = 7)

# --- 03 Candidatos ETS ------------------------------------------------------------------
datos_ets <- tabla_ets |>
  mutate(etiqueta_modelo_ets = especificacion, escala = ifelse(escala == "Bs", "En Bs", "En logaritmo")) |>
  filter(!is.na(aicc))
g03 <- ggplot(datos_ets, aes(reorder(etiqueta_modelo_ets, -delta_aicc), delta_aicc, fill = elegido)) +
  geom_col(width = 0.7) +
  geom_point(data = filter(datos_ets, elegido), color = "#C0392B", shape = 18, size = 5) +
  geom_text(aes(label = ifelse(elegido, paste0(fmt(delta_aicc, 1), "  (elegido)"), fmt(delta_aicc, 1))), hjust = -0.25, size = 3.3) +
  coord_flip() + facet_wrap(~ escala, scales = "free_y") +
  scale_fill_manual(values = c("FALSE" = "#7F8C8D", "TRUE" = "#C0392B"), guide = "none") +
  scale_y_continuous(expand = expansion(mult = c(0.02, 0.3))) +
  labs(title = "Candidatos de suavizamiento exponencial (ETS): diferencia de AICc",
       subtitle = "ETS(error, tendencia, estacionalidad). A = aditivo, M = multiplicativo, N = ninguna, Ad = amortiguada",
       x = NULL, y = "ΔAICc frente al mejor de la escala",
       caption = paste0(envolver("No se prueba estacionalidad en ETS porque la v0.4.0 no la encontró en el nivel."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g03, "03_candidatos_ets", alto = 5.5)

# --- 04 Contraste SARIMA -------------------------------------------------------------------
datos_sar <- tabla_sarima |>
  mutate(etiqueta = ifelse(es_base_sin_estacional, "Sin parte estacional\n(ARIMA base)", paste0("Estacional (", P, ",0,", Q, ")")),
         tipo = ifelse(es_base_sin_estacional, "ARIMA base", ifelse(elegido_como_sarima, "SARIMA elegido", "Otro SARIMA")))
g04 <- ggplot(datos_sar, aes(reorder(etiqueta, delta_aicc_vs_base), delta_aicc_vs_base, fill = tipo)) +
  geom_col(width = 0.65) +
  geom_hline(yintercept = 0, color = "grey30") +
  geom_text(aes(label = paste0(ifelse(delta_aicc_vs_base > 0, "+", ""), fmt(delta_aicc_vs_base, 2), "\n(AICc ", fmt(aicc, 1), ")")),
            vjust = -0.3, size = 3.4, lineheight = 0.95) +
  scale_fill_manual(values = c("ARIMA base" = "#1B4F72", "SARIMA elegido" = "#C0392B", "Otro SARIMA" = "#7F8C8D"), name = NULL) +
  scale_y_continuous(expand = expansion(mult = c(0.02, 0.25))) +
  labs(title = paste0("¿Mejora el AICc al agregar estacionalidad semanal (período ", PERIODO_ESTACIONAL, ")?"),
       subtitle = paste0("Diferencia de AICc frente al ARIMA base ", paste0("ARIMA(", p0, ",", D_DIFERENCIAS, ",", q0, ")"),
                         ". Hacia arriba = PEOR que el base; hacia abajo = mejor"),
       x = NULL, y = "ΔAICc frente al ARIMA base",
       caption = paste0(envolver("Contraste pedido por la metodología: SARIMA solo se justifica si hay evidencia de estacionalidad. Una diferencia de alrededor de 2 equivale a agregar un parámetro que no aporta."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g04, "04_contraste_sarima", alto = 5.5)

# --- 05 Residuos en el tiempo (ARIMA y ETS) ---------------------------------------------------
datos_res <- bind_rows(
  tibble(fecha = fechas_ent[idx_comun], modelo = "ARIMA", z = res_comunes$arima / stats::sd(res_comunes$arima)),
  tibble(fecha = fechas_ent[idx_comun], modelo = "ETS", z = res_comunes$ets / stats::sd(res_comunes$ets)))
g05 <- ggplot(datos_res, aes(fecha, z)) +
  geom_hline(yintercept = c(-2, 2), linetype = "dashed", color = "grey40") +
  geom_hline(yintercept = 0, color = "grey40") +
  geom_point(aes(color = abs(z) > 2), size = 1.2, alpha = 0.8) +
  facet_wrap(~ modelo, ncol = 1) +
  scale_color_manual(values = c("FALSE" = "#7F8C8D", "TRUE" = "#C0392B"), labels = c("FALSE" = "Dentro de ±2", "TRUE" = "Fuera de ±2"), name = NULL) +
  escala_fecha + giro_x +
  labs(title = "Residuos estandarizados en el tiempo (ARIMA y ETS)",
       subtitle = "Residuo dividido por su desviación estándar. Si el modelo captara todo, se verían sin patrón y con dispersión pareja",
       x = "Fecha", y = "Residuo estandarizado (sin unidad)",
       caption = paste0(envolver("Los residuos del ETS multiplicativo son relativos (proporción); los del ARIMA están en Bs. Por eso se estandarizan."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g05, "05_residuos_en_el_tiempo", alto = 7.5)

# --- 06 ACF de los residuos del ARIMA y de sus cuadrados ------------------------------------------
nlag_res <- 30
acf_de <- function(z, nombre) {
  a <- stats::acf(z, lag.max = nlag_res, plot = FALSE)
  tibble(panel = nombre, rezago = seq_len(nlag_res), acf = as.numeric(a$acf)[-1], banda = 1.96 / sqrt(length(z)))
}
datos_acf <- bind_rows(acf_de(res_comunes$arima, "Residuos del ARIMA (¿queda memoria?)"),
                       acf_de(res_comunes$arima^2, "Cuadrado de los residuos del ARIMA (¿varianza agrupada?)"))
datos_acf$panel <- factor(datos_acf$panel, levels = unique(datos_acf$panel))
g06 <- ggplot(datos_acf, aes(rezago, acf)) +
  geom_hline(yintercept = 0, color = "grey40") +
  geom_segment(aes(xend = rezago, yend = 0, color = abs(acf) > banda), linewidth = 1.1) +
  geom_point(aes(color = abs(acf) > banda), size = 1.6) +
  geom_hline(aes(yintercept = banda), linetype = "dashed", color = "grey35") +
  geom_hline(aes(yintercept = -banda), linetype = "dashed", color = "grey35") +
  facet_wrap(~ panel, ncol = 1) +
  scale_color_manual(values = c("FALSE" = "#7F8C8D", "TRUE" = "#C0392B"), labels = c("FALSE" = "Dentro de la banda", "TRUE" = "Fuera de la banda"), name = NULL) +
  scale_x_continuous(breaks = seq(0, nlag_res, by = 5)) +
  labs(title = paste0("Autocorrelación de los residuos del ", ficha$arima$especificacion),
       subtitle = "Arriba: memoria que el modelo no explicó. Abajo: si los residuos grandes se agrupan (volatilidad no constante)",
       x = "Rezago (días)", y = "Autocorrelación",
       caption = paste0(envolver("Banda discontinua: ±1,96/√n. Con 30 rezagos se esperan cerca de 1 o 2 cruces por azar."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g06, "06_acf_residuos_arima", alto = 7)

# --- 07 Ajuste dentro de la muestra de todos los modelos -------------------------------------------------
datos_rmse <- tabla_ajuste |>
  mutate(etiqueta = factor(etiqueta, levels = rev(unname(etiqueta_modelo))),
         tipo = ifelse(modelo == "naive", "Naive (referencia)", "Otros modelos"))
g07 <- ggplot(datos_rmse, aes(etiqueta, RMSE_bs, fill = tipo)) +
  geom_col(width = 0.7) +
  geom_text(aes(label = paste0(fmt(RMSE_bs, 3), " Bs")), hjust = -0.1, size = 3.3) +
  coord_flip() +
  scale_fill_manual(values = c("Naive (referencia)" = "#7F8C8D", "Otros modelos" = "#1B4F72"), name = NULL) +
  scale_y_continuous(expand = expansion(mult = c(0, 0.2))) +
  labs(title = "Error típico dentro de la muestra (RMSE, un día adelante)",
       subtitle = paste0("Mismos ", length(idx_comun), " días para todos los modelos (del ", format(fechas_ent[min(idx_comun)]), " al ",
                         format(fechas_ent[n_ent]), "). Menor = más cercano a lo observado"),
       x = NULL, y = paste0("RMSE (", UNIDAD_COTIZACION, ")"),
       caption = paste0(envolver("Es un ajuste sobre datos ya vistos, NO una evaluación de pronóstico: no sirve para elegir el mejor modelo. La evaluación honesta con validación y prueba es la v0.6.0."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g07, "07_ajuste_rmse_todos_los_modelos", alto = 6)


# =============================================================================
# 8. PRUEBAS DE FUNCIONAMIENTO
# =============================================================================
message("\n[8/9] Pruebas de funcionamiento")
md5_serie_final <- unname(tools::md5sum(ruta_serie))
lb_manual <- function(z, m) { n <- length(z); r <- as.numeric(stats::acf(z, lag.max = m, plot = FALSE)$acf)[-1]; n * (n + 2) * sum(r^2 / (n - seq_len(m))) }
ma_manual <- function(x, k) { f <- rep(NA_real_, length(x)); for (i in (k + 1):length(x)) f[i] <- mean(x[(i - k):(i - 1)]); f }
aicc_manual <- function(a) { k <- length(stats::coef(a)) + 1; a$aic + 2 * k * (k + 1) / (a$nobs - k - 1) }
grupo_min <- function(tabla, valor) all(tapply(tabla[[valor]], tabla$escala, function(v) sum(abs(v - min(v, na.rm = TRUE)) < 1e-9, na.rm = TRUE)) >= 1)
elegido_ok <- function(tabla, n_par) all(vapply(split(tabla, tabla$escala), function(d) {   # parsimonia: dentro del umbral y sin otro más simple
  np <- d[[n_par]]; cand <- !is.na(d$delta_aicc) & d$delta_aicc <= UMBRAL_DELTA_AICC_PARSIMONIA + 1e-9
  sum(d$elegido) == 1 && cand[d$elegido] && np[d$elegido] <= min(np[cand]) && sum(d$mejor_aicc) == 1 }, logical(1)))
modelos_leidos <- tryCatch(readRDS(ruta_modelos), error = function(e) NULL)
n_esperado_modelos <- 2 + length(VENTANAS_MEDIA_MOVIL) + 2 * length(escalas) + 1
sd_naive <- sqrt(mean((x_ent[idx_comun] - x_ent[idx_comun - 1])^2))
tabla_dif_escala <- vapply(c("arima_log", "ets_log"), function(id) {
  if (!id %in% names(modelos)) return(NA_real_)
  max(abs(ajustados[[id]][idx_comun] / x_ent[idx_comun] - 1)) }, numeric(1))
anchos_naive <- humo$naive$superior - humo$naive$inferior
anchos_arima <- humo$arima$superior - humo$arima$inferior
graficos_esperados <- 7

pruebas <- tribble(
  ~prueba, ~resultado,
  "serie_temporal.csv NO fue modificada por este script (MD5 igual al inicial)", identical(md5_serie_inicial, md5_serie_final),
  "La serie usable es continua y sin valores ausentes", contiguos && !anyNA(serie$paralelo_punto_medio),
  "Las tres particiones suman el total de días y están en orden cronológico", (n_ent + n_val + n_pru) == n_dias && !is.unsorted(serie$fecha) && all(diff(as.integer(serie$particion)) >= 0),
  "Las particiones respetan los porcentajes configurados (±1 día)", abs(n_ent - n_dias * PORC_ENTRENAMIENTO) <= 1 && abs(n_val - n_dias * PORC_VALIDACION) <= 1,
  "Los modelos se ajustaron SOLO con el entrenamiento (todas las series guardadas miden n_ent y terminan antes de la validación)",
    all(vapply(modelos, function(m) length(m$y) == n_ent, logical(1))) && max(fechas_ent) < min(serie$fecha[serie$particion != "entrenamiento"]),
  "ARIMA y SARIMA usaron exactamente las observaciones del entrenamiento", modelos$arima$ajuste$nobs <= n_ent && modelos$arima$ajuste$nobs >= n_ent - D_DIFERENCIAS && length(modelos$sarima$ajuste$x) == n_ent,
  "Se ajustaron todos los modelos esperados y cada uno tiene etiqueta y ficha", length(modelos) == n_esperado_modelos && all(orden_modelos %in% names(etiqueta_modelo)) && nrow(tabla_modelos) == n_esperado_modelos,
  "Naive: los valores ajustados son el día anterior (comprobado a mano)", isTRUE(all.equal(ajustados$naive[-1], x_ent[-n_ent])),
  "Naive estacional: los valores ajustados son los de hace PERIODO_ESTACIONAL días", isTRUE(all.equal(ajustados$naive_estacional[-seq_len(PERIODO_ESTACIONAL)], x_ent[seq_len(n_ent - PERIODO_ESTACIONAL)])),
  "Medias móviles: los ajustados coinciden con un cálculo a mano (bucle)", all(vapply(VENTANAS_MEDIA_MOVIL, function(k) isTRUE(all.equal(ajustados[[paste0("media_movil_", k)]], ma_manual(x_ent, k))), logical(1))),
  "Medias móviles: el pronóstico es el promedio de los últimos k días", all(vapply(VENTANAS_MEDIA_MOVIL, function(k) abs(humo[[paste0("media_movil_", k)]]$punto[1] - mean(utils::tail(x_ent, k))) < 1e-9, logical(1))),
  "Naive: el pronóstico es el último valor observado", abs(humo$naive$punto[1] - x_ent[n_ent]) < 1e-9,
  "RMSE dentro de la muestra del Naive coincide con la fórmula calculada a mano", abs(filter(tabla_ajuste, modelo == "naive")$RMSE_bs - round(sd_naive, 4)) < 1e-4,
  "Todos los modelos se comparan sobre la misma ventana de días", length(unique(tabla_ajuste$n_evaluado)) == 1 && tabla_ajuste$n_evaluado[1] == length(idx_comun),
  "ARIMA: la rejilla tiene una fila por combinación y todos los ajustes convergieron", nrow(tabla_arima) == length(escalas) * length(PROBAR_CON_DERIVA) * (ORDEN_MAX_P + 1) * (ORDEN_MAX_Q + 1) && !anyNA(tabla_arima$aicc),
  "ARIMA y ETS: un modelo elegido por escala, dentro del umbral de AICc y el más simple de ese grupo; hay un único menor AICc", elegido_ok(tabla_arima, "n_coeficientes") && elegido_ok(tabla_ets, "n_parametros"),
  "ΔAICc nunca es negativo y vale 0 para el mejor de cada escala", all(tabla_arima$delta_aicc >= -1e-9) && all(tabla_ets$delta_aicc[!is.na(tabla_ets$delta_aicc)] >= -1e-9) && grupo_min(tabla_arima, "delta_aicc"),
  "AICc del ARIMA elegido coincide con la fórmula calculada a mano", abs(modelos$arima$ajuste$aicc - aicc_manual(modelos$arima$ajuste)) < 1e-6,
  "SARIMA: incluye parte estacional con el período configurado", sum(modelos$sarima$ajuste$arma[c(3, 4)]) > 0 && modelos$sarima$ajuste$arma[5] == PERIODO_ESTACIONAL,
  "Los valores ajustados de las variantes en logaritmo están en Bs (cercanos a lo observado)", all(is.na(tabla_dif_escala) | tabla_dif_escala < 0.5),
  "Ljung-Box (rezago 7) de los residuos del ARIMA coincide con la fórmula calculada a mano", abs(filter(tabla_residuos, modelo == "arima", rezago == REZAGOS_LJUNG_BOX[1])$lb_residuos - lb_manual(res_comunes$arima, REZAGOS_LJUNG_BOX[1])) < 1e-3,
  "Jarque-Bera de los residuos del ARIMA coincide con tseries::jarque.bera.test", abs(filter(tabla_normalidad_res, modelo == "arima")$jarque_bera - round(unname(suppressWarnings(tseries::jarque.bera.test(res_comunes$arima)$statistic)), 4)) < 1e-3,
  "Tablas de residuos sin valores ausentes y con p-valores entre 0 y 1", !anyNA(tabla_residuos) && all(tabla_residuos$p_residuos >= 0 & tabla_residuos$p_residuos <= 1) && all(tabla_normalidad_res$p_valor >= 0 & tabla_normalidad_res$p_valor <= 1),
  "Prueba de humo: cada modelo pronostica el horizonte completo con intervalos coherentes", all(tabla_humo$horizonte_dias == HORIZONTE_PRONOSTICO) && all(tabla_humo$intervalos_coherentes),
  "Los pronósticos de las variantes en logaritmo son positivos", all(c(humo$arima_log$inferior, humo$ets_log$inferior) > 0),
  "El ancho del intervalo del Naive y del ARIMA no decrece con el horizonte", all(diff(anchos_naive) >= -1e-9) && all(diff(anchos_arima) >= -1e-9),
  "Los modelos se guardaron en disco y se pueden volver a leer", !is.null(modelos_leidos) && length(modelos_leidos$modelos) == n_esperado_modelos,
  "Se generaron los 7 gráficos y existen en disco", length(.graficos_guardados) == graficos_esperados && all(file.exists(.graficos_guardados)),
  "Versión del proyecto en config.R es igual o posterior a la del script", numeric_version(VERSION_PROYECTO) >= numeric_version(VERSION_SCRIPT)
) |> mutate(estado = ifelse(resultado, "CORRECTO", "FALLÓ"))
guardar_tabla(pruebas |> select(prueba, estado), "99_pruebas_de_funcionamiento")

paquetes_usados <- c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales", "tseries", "forecast")
guardar_tabla(tibble(componente = c("R", paquetes_usados),
                     version = c(paste(R.version$major, R.version$minor, sep = "."),
                                 vapply(paquetes_usados, function(p) as.character(utils::packageVersion(p)), character(1)))),
              "98_paquetes_y_versiones")

if (any(!pruebas$resultado)) {
  stop("Fallaron ", sum(!pruebas$resultado), " prueba(s): ", paste(pruebas$prueba[!pruebas$resultado], collapse = " | "), call. = FALSE)
}


# =============================================================================
# 9. RESUMEN FINAL
# =============================================================================
duracion <- round(as.numeric(difftime(Sys.time(), inicio_ejecucion, units = "secs")), 1)
message("\n[9/9] Cierre")
message("\n==================== RESUMEN DEL MODELADO v", VERSION_SCRIPT, " ====================")
message("Entrenamiento: ", n_ent, " días (", format(min(fechas_ent)), " a ", format(max(fechas_ent)), "); validación y prueba NO usadas")
for (id in orden_modelos) message("  ", formatC(etiqueta_modelo[id], width = -22), ficha[[id]]$especificacion)
message("SARIMA frente al ARIMA base: ΔAICc = ", fmt(tabla_sarima$delta_aicc_vs_base[i_s], 2),
        ifelse(mejora_sarima, " (mejora)", " (no mejora)"))
message("Pruebas de funcionamiento: ", sum(pruebas$resultado), " de ", nrow(pruebas), " correctas")
message("Tiempo de ejecución: ", duracion, " segundos.")
message("=====================================================================")
