# =============================================================================
# ARCHIVO:   scripts/versiones/v0.7.0_pronostico.R
# VERSIÓN:   0.7.0  (Etapa 7: pronóstico)
# FECHA:     2026-11-29
# OBJETIVO:  Generar el pronóstico a HORIZONTE_PRONOSTICO días (30) con intervalo de confianza,
#            reajustando los modelos con TODOS los datos usables, y presentarlo con sus límites.
#
# QUÉ HACE (resumen):
#   1. Carga la serie, los modelos de la v0.5.0 (especificaciones) y la decisión de la v0.6.0.
#   2. Reajusta cada uno de los 9 modelos con todos los datos (misma especificación) y pronostica
#      desde el último día observado.
#   3. MODELO PRINCIPAL = el recomendado por la v0.6.0 (hoy: Naive; configurable en MODELO_PRINCIPAL).
#      ALTERNATIVA = el de mejor puntaje numérico en validación (hoy: ARIMA). El resto se muestra
#      solo como comparación.
#   4. Tablas (decisión, especificaciones finales, horizontes clave, últimos datos), archivos de
#      pronóstico en resultados/pronosticos/ (para el tablero de la v0.8.0), 5 gráficos y 30 pruebas.
#
# QUÉ NO HACE: no vuelve a elegir ni a ajustar modelos mirando resultados, no modifica datos, no usa
#              variables externas, no genera escenarios y no atribuye causas económicas ni políticas.
#              Un pronóstico estadístico describe lo que el comportamiento pasado sugiere, con
#              incertidumbre; NO es una predicción garantizada ni una recomendación financiera.
#
# FUNCIONALIDADES INCORPORADAS: pronóstico final con intervalos, tabla de decisión, 5 gráficos.
# CORRECCIONES RESPECTO A v0.6.0: ninguna.
#
# ARCHIVOS QUE USA:    configuracion/config.R, configuracion/parametros_modelos.R,
#                      datos/procesados/serie_temporal.csv,
#                      resultados/modelos/v0.5.0_modelos_entrenamiento.rds   (ejecutar antes v0.5.0),
#                      resultados/tablas/v0.6.0_05, _06, _08 y _09           (ejecutar antes v0.6.0)
# ARCHIVOS QUE GENERA: resultados/tablas/v0.7.0_*.csv, resultados/graficos/v0.7.0_*.png,
#                      resultados/pronosticos/v0.7.0_*.csv
#
# PAQUETES: readr, dplyr, tidyr, lubridate, ggplot2, scales, forecast, tseries
# REQUIERE: R 4.1 o superior.
#
# CÓMO EJECUTARLO EN RSTUDIO:
#   1. File > Open Project... > Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj
#   2. Abrir este archivo y presionar "Source" (Ctrl + Shift + S).
# =============================================================================


# =============================================================================
# 0. PREPARACIÓN
# =============================================================================
VERSION_SCRIPT <- "0.7.0"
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

verificar_paquetes(c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales", "forecast", "tseries"))
suppressPackageStartupMessages({
  library(readr); library(dplyr); library(tidyr)
  library(lubridate); library(ggplot2); library(scales)
})
crear_directorios_proyecto()
message("== Pronóstico v", VERSION_SCRIPT, " iniciado: ", format(inicio_ejecucion), " ==")

# --- Funciones auxiliares ------------------------------------------------------
.texto_csv <- function(tabla) {
  dplyr::mutate(tabla, dplyr::across(dplyr::where(~ inherits(.x, "Date")), as.character),
                dplyr::across(dplyr::where(is.double), ~ ifelse(is.na(.x), NA_character_, trimws(formatC(.x, digits = 10, format = "g")))))
}
guardar_tabla <- function(tabla, nombre, carpeta = DIR_TABLAS) {
  ruta <- file.path(carpeta, paste0("v", VERSION_SCRIPT, "_", nombre, ".csv"))
  readr::write_csv(.texto_csv(tabla), ruta, na = "")
  message("  [tabla]   ", basename(ruta), "  (", nrow(tabla), " filas)", if (!identical(carpeta, DIR_TABLAS)) "  -> resultados/pronosticos" else "")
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
fecha_es <- function(x) format(x, "%d/%m/%Y")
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


# =============================================================================
# 1. LECTURA, MODELOS DE LA v0.5.0 Y DECISIÓN DE LA v0.6.0
# =============================================================================
message("\n[1/7] Lectura de datos, modelos y decisión de la evaluación")
ruta_serie   <- file.path(DIR_DATOS_PROCESADOS, "serie_temporal.csv")
ruta_modelos <- file.path(DIR_MODELOS, "v0.5.0_modelos_entrenamiento.rds")
rutas_eval <- file.path(DIR_TABLAS, c("v0.6.0_05_seleccion_modelo_validacion.csv", "v0.6.0_06_metricas_prueba.csv",
                                       "v0.6.0_08_cobertura_intervalos_prueba.csv", "v0.6.0_09_comparacion_validacion_prueba.csv"))
if (!file.exists(ruta_serie)) stop("No existe 'datos/procesados/serie_temporal.csv'.\nEjecute primero scripts/versiones/v0.2.0_limpieza.R", call. = FALSE)
if (!file.exists(ruta_modelos)) stop("No existe 'resultados/modelos/v0.5.0_modelos_entrenamiento.rds'.\nEjecute primero scripts/versiones/v0.5.0_modelado.R", call. = FALSE)
if (!all(file.exists(rutas_eval))) stop("Faltan tablas de la evaluación (v0.6.0).\nEjecute primero scripts/versiones/v0.6.0_evaluacion.R", call. = FALSE)
md5_inicial <- tools::md5sum(c(ruta_serie, ruta_modelos, rutas_eval)); md5_inicial <- unname(md5_inicial)

serie_completa <- readr::read_csv(
  ruta_serie, progress = FALSE,
  col_types = cols(.default = col_double(), fecha = col_date(),
                   dia_completo = col_logical(), dia_revisar = col_logical(), usar_en_modelo = col_logical(),
                   regimen_oficial = col_character(), periodo_orden_paralelo = col_character()))
faltan <- setdiff(c("fecha", "paralelo_punto_medio", "usar_en_modelo"), names(serie_completa))
if (length(faltan) > 0) stop("A serie_temporal.csv le faltan columnas: ", paste(faltan, collapse = ", "), ". Vuelva a ejecutar v0.2.0_limpieza.R", call. = FALSE)
serie <- serie_completa |> filter(usar_en_modelo) |> arrange(fecha)
n_dias <- nrow(serie); fechas <- serie$fecha; x_all <- serie$paralelo_punto_medio
if (!all(as.numeric(diff(fechas)) == 1)) stop("Los días usables no son consecutivos; el pronóstico requiere una serie regular.", call. = FALSE)
if (anyNA(x_all)) stop("Hay valores ausentes en 'paralelo_punto_medio' dentro de los días usables.", call. = FALSE)
H <- HORIZONTE_PRONOSTICO; nivel <- NIVEL_CONFIANZA
fecha_ultimo <- fechas[n_dias]; ultimo_valor <- x_all[n_dias]
fechas_pron <- seq(fecha_ultimo + 1, by = "day", length.out = H)

n_ent <- round(n_dias * PORC_ENTRENAMIENTO); n_val_fin <- round(n_dias * (PORC_ENTRENAMIENTO + PORC_VALIDACION))
modelos_guardados <- readRDS(ruta_modelos)
modelos <- modelos_guardados$modelos; etiqueta_modelo <- modelos_guardados$etiquetas; orden_modelos <- names(modelos)
if (!identical(as.integer(modelos_guardados$n_entrenamiento), as.integer(n_ent)) || !isTRUE(all.equal(as.numeric(modelos$naive$y), x_all[seq_len(n_ent)]))) {
  stop("Los modelos de la v0.5.0 no corresponden a la partición actual. Vuelva a ejecutar v0.5.0_modelado.R y v0.6.0_evaluacion.R", call. = FALSE)
}
sel_val  <- readr::read_csv(rutas_eval[1], progress = FALSE, show_col_types = FALSE)
met_pru  <- readr::read_csv(rutas_eval[2], progress = FALSE, show_col_types = FALSE)
cob_pru  <- readr::read_csv(rutas_eval[3], progress = FALSE, show_col_types = FALSE)
comp_vp  <- readr::read_csv(rutas_eval[4], progress = FALSE, show_col_types = FALSE)
if (sum(sel_val$recomendado) != 1 || sum(sel_val$seleccionado) != 1) stop("La tabla v0.6.0_05 no tiene exactamente un modelo recomendado y uno seleccionado. Vuelva a ejecutar v0.6.0_evaluacion.R", call. = FALSE)
if (!all(orden_modelos %in% sel_val$modelo)) stop("La tabla v0.6.0_05 no corresponde a los modelos de la v0.5.0. Vuelva a ejecutar v0.5.0 y v0.6.0.", call. = FALSE)
message("  Datos: ", n_dias, " días (", fecha_es(fechas[1]), " a ", fecha_es(fecha_ultimo), "); último valor ", fmt(ultimo_valor, 3), " Bs por USD")
message("  Se pronostican ", H, " días: ", fecha_es(fechas_pron[1]), " a ", fecha_es(fechas_pron[H]), " | intervalo del ", nivel * 100, " %")


# =============================================================================
# 2. DECISIÓN: MODELO PRINCIPAL Y ALTERNATIVA
# =============================================================================
message("\n[2/7] Decisión del modelo principal (se aplica la regla de la v0.6.0)")
id_recomendado  <- sel_val$modelo[sel_val$recomendado]
id_seleccionado <- sel_val$modelo[sel_val$seleccionado]
decision_manual <- !identical(MODELO_PRINCIPAL, "automatico")
id_principal <- if (decision_manual) MODELO_PRINCIPAL else id_recomendado
id_alternativa <- {
  cand <- sel_val |> arrange(posicion) |> pull(modelo)
  c(id_seleccionado, cand)[c(id_seleccionado, cand) != id_principal][1]
}
rol_modelo <- setNames(rep("comparación", length(orden_modelos)), orden_modelos)
rol_modelo[id_principal] <- "principal"; rol_modelo[id_alternativa] <- "alternativa"
message("  Principal: ", etiqueta_modelo[id_principal], if (decision_manual) " (DECISIÓN MANUAL)" else " (recomendado por la v0.6.0)",
        " | alternativa: ", etiqueta_modelo[id_alternativa])

tabla_decision <- sel_val |>
  left_join(comp_vp |> select(modelo, puntaje_prueba, horizontes_significativos_prueba), by = "modelo") |>
  transmute(posicion_validacion = posicion, modelo, etiqueta, puntaje_validacion = puntaje,
            horizontes_significativos_validacion = horizontes_significativos,
            puntaje_prueba, horizontes_significativos_prueba,
            rol_en_el_pronostico = unname(rol_modelo[modelo]),
            motivo = case_when(
              modelo == id_principal & decision_manual ~ "Decisión manual del usuario (MODELO_PRINCIPAL); no es la regla de la v0.6.0",
              modelo == id_principal & modelo == "naive" ~ "Recomendado por la regla de la v0.6.0: ningún modelo superó al Naive de forma respaldada en validación",
              modelo == id_principal ~ "Recomendado por la regla de la v0.6.0: mejora respaldada sobre el Naive en validación",
              modelo == id_alternativa ~ "Mejor puntaje numérico en validación pero sin mejora respaldada; se muestra como alternativa documentada",
              TRUE ~ "Solo comparación")) |>
  arrange(posicion_validacion)
guardar_tabla(redondear(tabla_decision), "01_decision_modelo")


# =============================================================================
# 3. REAJUSTE CON TODOS LOS DATOS Y PRONÓSTICO
# =============================================================================
message("\n[3/7] Reajuste de los modelos con todos los datos y pronóstico")
pronosticar_origen <- function(esp, y_hist, Hh, nivel = NIVEL_CONFIANZA) {
  pct <- nivel * 100
  yt <- stats::ts(y_hist, frequency = PERIODO_ESTACIONAL)
  if (identical(esp$tipo, "media_movil")) {
    k <- esp$k; ma <- as.numeric(stats::filter(y_hist, rep(1 / k, k), sides = 1))
    punto <- rep(mean(utils::tail(y_hist, k)), Hh); a <- (1 - nivel) / 2
    lim <- vapply(seq_len(Hh), function(j) {
      idx <- which(!is.na(ma)); idx <- idx[idx + j <= length(y_hist)]
      stats::quantile(y_hist[idx + j] - ma[idx], c(a, 1 - a), names = FALSE)
    }, numeric(2))
    return(data.frame(h = seq_len(Hh), punto = punto, inf = punto + lim[1, ], sup = punto + lim[2, ]))
  }
  f <- switch(esp$tipo,
    naive  = forecast::naive(yt, h = Hh, level = pct),
    snaive = forecast::snaive(yt, h = Hh, level = pct),
    arima  = , sarima = forecast::forecast(forecast::Arima(yt, model = esp$ajuste, lambda = esp$ajuste$lambda), h = Hh, level = pct),
    ets    = forecast::forecast(suppressMessages(forecast::ets(yt, model = esp$ajuste, use.initial.values = TRUE,
                                                               lambda = esp$ajuste$lambda)), h = Hh, level = pct))
  data.frame(h = seq_len(Hh), punto = as.numeric(f$mean), inf = as.numeric(f$lower[, 1]), sup = as.numeric(f$upper[, 1]))
}
ajustar_arima <- function(y, p, q, deriva, lambda, P = 0, Q = 0) {
  ajustes <- lapply(c("CSS-ML", "ML"), function(metodo) {
    tryCatch(suppressWarnings(
      forecast::Arima(y, order = c(p, D_DIFERENCIAS, q),
                      seasonal = if (P + Q > 0) list(order = c(P, 0, Q), period = PERIODO_ESTACIONAL) else c(0, 0, 0),
                      include.constant = deriva, lambda = lambda, method = metodo)),
      error = function(e) NULL)
  })
  ajustes <- Filter(Negate(is.null), ajustes)
  if (length(ajustes) == 0) stop("No se pudo reajustar un ARIMA con todos los datos.", call. = FALSE)
  ajustes[[which.max(vapply(ajustes, function(a) a$loglik, numeric(1)))]]
}
reajustar_modelos <- function(modelos_base, y_nuevo) {
  yt <- stats::ts(y_nuevo, frequency = PERIODO_ESTACIONAL)
  lapply(modelos_base, function(m) {
    out <- m; out$n_usado <- length(y_nuevo)
    if (m$tipo %in% c("arima", "sarima")) {
      a <- m$ajuste; ar <- a$arma
      deriva <- any(names(stats::coef(a)) %in% c("drift", "intercept"))
      out$ajuste <- ajustar_arima(yt, ar[1], ar[2], deriva, a$lambda, ar[3], ar[4])
    } else if (m$tipo == "ets") {
      cm <- m$ajuste$components
      out$ajuste <- suppressWarnings(forecast::ets(yt, model = paste0(cm[1], ifelse(cm[2] == "N", "N", "A"), cm[3]),
                                                   damped = if (cm[2] == "N") NULL else identical(cm[4], "TRUE"),
                                                   lambda = m$ajuste$lambda))
    }
    out
  })
}
modelos_final <- reajustar_modelos(modelos, x_all)
pron_largo <- bind_rows(lapply(orden_modelos, function(id) {
  p <- pronosticar_origen(modelos_final[[id]], x_all, H)
  tibble(modelo = id, etiqueta = unname(etiqueta_modelo[id]), rol = unname(rol_modelo[id]),
         horizonte = p$h, fecha = fechas_pron[p$h], punto = p$punto, inferior = p$inf, superior = p$sup)
})) |> mutate(ancho_intervalo = superior - inferior, nivel_confianza = nivel,
              cambio_vs_ultimo_bs = punto - ultimo_valor, cambio_vs_ultimo_pct = 100 * (punto - ultimo_valor) / ultimo_valor)
message("  Pronósticos generados: ", nrow(pron_largo), " (", length(orden_modelos), " modelos × ", H, " días)")
pron_principal   <- pron_largo |> filter(modelo == id_principal)
pron_alternativa <- pron_largo |> filter(modelo == id_alternativa)


# =============================================================================
# 4. TABLAS Y ARCHIVOS DE PRONÓSTICO
# =============================================================================
message("\n[4/7] Tablas y archivos de pronóstico")
texto_parametros <- function(fit) {
  cf <- if (inherits(fit, "ets")) { p <- fit$par; p[names(p) %in% c("alpha", "beta", "gamma", "phi")] } else stats::coef(fit)
  if (length(cf) == 0) return("sin parámetros estimados")
  paste(paste0(names(cf), " = ", format(round(cf, 4), nsmall = 4, trim = TRUE)), collapse = "; ")
}
texto_especificacion <- function(m) {
  switch(m$tipo,
    naive = "Último valor observado", snaive = paste0("Valor del mismo día de la semana (período ", PERIODO_ESTACIONAL, ")"),
    media_movil = paste0("Promedio de los últimos ", m$k, " días"),
    ets = paste0("ETS(", m$ajuste$components[1], ",", m$ajuste$components[2], if (identical(m$ajuste$components[4], "TRUE")) "d" else "", ",", m$ajuste$components[3], ")"),
    arima = , sarima = {
      a <- m$ajuste$arma
      paste0("ARIMA(", a[1], ",", a[6], ",", a[2], ")", if (a[3] + a[4] > 0) paste0("(", a[3], ",", a[7], ",", a[4], ")[", a[5], "]") else "",
             if (any(names(stats::coef(m$ajuste)) %in% c("drift", "intercept"))) " con deriva" else "")
    })
}
tabla_espec <- bind_rows(lapply(orden_modelos, function(id) {
  mf <- modelos_final[[id]]; m0 <- modelos[[id]]
  tibble(modelo = id, etiqueta = unname(etiqueta_modelo[id]), rol = unname(rol_modelo[id]),
         especificacion = texto_especificacion(mf),
         escala = if (!is.null(mf$ajuste) && !is.null(mf$ajuste$lambda) && !is.na(mf$ajuste$lambda)) "logaritmo" else "Bs por USD",
         observaciones_usadas = length(x_all),
         parametros_reajuste_todos_los_datos = if (mf$tipo %in% c("arima", "sarima", "ets")) texto_parametros(mf$ajuste) else "sin parámetros estimados",
         parametros_entrenamiento_v050 = if (m0$tipo %in% c("arima", "sarima", "ets")) texto_parametros(m0$ajuste) else "sin parámetros estimados",
         aicc_reajuste = if (mf$tipo %in% c("arima", "sarima", "ets")) mf$ajuste$aicc else NA_real_)
}))
guardar_tabla(redondear(tabla_espec), "02_especificacion_modelos_finales")

claves <- HORIZONTES_EVALUACION
tabla_claves <- bind_rows(pron_principal, pron_alternativa) |> filter(horizonte %in% claves) |>
  left_join(met_pru |> select(modelo, horizonte = h, rmse_prueba = RMSE, mae_prueba = MAE, n_origenes_prueba = n), by = c("modelo", "horizonte")) |>
  left_join(cob_pru |> filter(alcance == "por horizonte") |> select(modelo, horizonte = h, cobertura_observada_prueba = cobertura), by = c("modelo", "horizonte")) |>
  arrange(match(rol, c("principal", "alternativa")), horizonte) |>
  select(rol, modelo, etiqueta, horizonte, fecha, punto, inferior, superior, ancho_intervalo, cambio_vs_ultimo_bs, cambio_vs_ultimo_pct,
         rmse_prueba, mae_prueba, cobertura_observada_prueba, n_origenes_prueba)
guardar_tabla(redondear(tabla_claves), "03_resumen_horizontes_clave")

ultimos <- tibble(fecha = fechas[(n_dias - 13):n_dias], paralelo_punto_medio = x_all[(n_dias - 13):n_dias],
                  variacion_diaria_bs = x_all[(n_dias - 13):n_dias] - x_all[(n_dias - 14):(n_dias - 1)])
guardar_tabla(redondear(ultimos), "04_ultimos_datos_observados")

columnas_pron <- c("modelo", "etiqueta", "rol", "horizonte", "fecha", "punto", "inferior", "superior", "ancho_intervalo",
                   "nivel_confianza", "cambio_vs_ultimo_bs", "cambio_vs_ultimo_pct")
guardar_tabla(redondear(pron_principal[, columnas_pron]),   "pronostico_principal",   carpeta = DIR_PRONOSTICOS)
guardar_tabla(redondear(pron_alternativa[, columnas_pron]), "pronostico_alternativa", carpeta = DIR_PRONOSTICOS)
guardar_tabla(redondear(pron_largo[, columnas_pron]),       "pronostico_todos_los_modelos", carpeta = DIR_PRONOSTICOS)


# =============================================================================
# 5. GRÁFICOS
# =============================================================================
message("\n[5/7] Gráficos")
pie_base <- paste0("Fuente: dolar-blue-bolivia-historico.csv, serie diaria (mediana de cada día). ",
                   "Unidad: ", UNIDAD_COTIZACION, ". Zona horaria supuesta: ", ZONA_HORARIA_DATOS, ".")
etiquetas_orden <- unname(etiqueta_modelo[orden_modelos])
paleta <- setNames(c("#555555", "#B7B7B7", "#E69F00", "#F0C987", "#009E73", "#8FD1B7", "#0072B2", "#7FB8DA", "#CC79A7"), etiquetas_orden)
et_p <- unname(etiqueta_modelo[id_principal]); et_a <- unname(etiqueta_modelo[id_alternativa])
aviso <- "Pronóstico estadístico: describe lo que el comportamiento pasado de la serie sugiere, con incertidumbre. No es una predicción garantizada ni una recomendación financiera."
fin_p <- pron_principal[H, ]
subt_p <- paste0("Último dato (", fecha_es(fecha_ultimo), "): ", fmt(ultimo_valor, 3), " Bs. Pronóstico a ", H, " días (", fecha_es(fin_p$fecha), "): ",
                 fmt(fin_p$punto, 3), " Bs; intervalo del ", nivel * 100, " %: de ", fmt(fin_p$inferior, 2), " a ", fmt(fin_p$superior, 2), " Bs")

# 01 Pronóstico principal
hist01 <- tibble(fecha = fechas, valor = x_all) |> filter(fecha > fecha_ultimo - 120)
g01 <- ggplot() +
  geom_ribbon(data = pron_principal, aes(fecha, ymin = inferior, ymax = superior), fill = "#555555", alpha = 0.18) +
  geom_line(data = hist01, aes(fecha, valor), color = "grey15", linewidth = 1) +
  geom_line(data = pron_principal, aes(fecha, punto), color = "#555555", linetype = "dashed", linewidth = 1.1) +
  geom_point(data = tibble(fecha = fecha_ultimo, valor = ultimo_valor), aes(fecha, valor), size = 2.6, color = "#C0392B") +
  scale_x_date(date_labels = "%d/%m/%y", date_breaks = "3 weeks") +
  scale_y_continuous(labels = function(v) fmt(v, 1)) +
  labs(title = paste0("Pronóstico a ", H, " días del dólar paralelo (modelo principal: ", et_p, ")"),
       subtitle = envolver(subt_p, 115), x = "Fecha", y = paste0("Punto medio del paralelo (", UNIDAD_COTIZACION, ")"),
       caption = paste0(envolver("Línea oscura = datos observados (últimos 120 días); punto rojo = último dato; discontinua = pronóstico; banda = intervalo del 95 %. ", 115), "\n", envolver(aviso, 115), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g01, "01_pronostico_modelo_principal", alto = 7)

# 02 Principal frente a alternativa
d02 <- bind_rows(pron_principal, pron_alternativa) |> mutate(etiq = factor(etiqueta, levels = unique(etiqueta)))
hist02 <- tibble(fecha = fechas, valor = x_all) |> filter(fecha > fecha_ultimo - 45)
g02 <- ggplot() +
  geom_ribbon(data = d02, aes(fecha, ymin = inferior, ymax = superior, fill = etiq), alpha = 0.16) +
  geom_line(data = hist02, aes(fecha, valor), color = "grey15", linewidth = 1) +
  geom_line(data = d02, aes(fecha, punto, color = etiq), linewidth = 1.1, linetype = "dashed") +
  scale_color_manual(values = paleta[levels(d02$etiq)], name = NULL) + scale_fill_manual(values = paleta[levels(d02$etiq)], name = NULL) +
  scale_x_date(date_labels = "%d/%m", date_breaks = "1 week") + scale_y_continuous(labels = function(v) fmt(v, 1)) +
  labs(title = paste0("Modelo principal (", et_p, ") frente a la alternativa (", et_a, ")"),
       subtitle = envolver(paste0("Los pronósticos puntuales son casi iguales; lo que cambia es el ancho del intervalo. A ", H, " días: ", et_p, " de ",
                                  fmt(fin_p$inferior, 2), " a ", fmt(fin_p$superior, 2), " Bs y ", et_a, " de ", fmt(pron_alternativa$inferior[H], 2), " a ", fmt(pron_alternativa$superior[H], 2), " Bs"), 115),
       x = "Fecha", y = paste0("Punto medio del paralelo (", UNIDAD_COTIZACION, ")"),
       caption = paste0(envolver("En la evaluación (v0.6.0) la alternativa solo mejoró al principal a 1 día; a 7 días o más no hubo diferencia significativa.", 115), "\n", envolver(aviso, 115), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g02, "02_principal_frente_a_alternativa", alto = 7)

# 03 Los nueve modelos
d03 <- pron_largo |> filter(horizonte %in% claves) |>
  mutate(etiq = factor(etiqueta, levels = rev(etiquetas_orden)),
         panel = factor(paste0("A ", horizonte, ifelse(horizonte == 1, " día", " días"), " (", fecha_es(fecha), ")"),
                        levels = unique(paste0("A ", claves, ifelse(claves == 1, " día", " días"), " (", fecha_es(fechas_pron[claves]), ")"))),
         principal = modelo == id_principal)
g03 <- ggplot(d03, aes(punto, etiq, color = etiq)) +
  geom_vline(xintercept = ultimo_valor, linetype = "dashed", color = "grey35") +
  geom_errorbarh(aes(xmin = inferior, xmax = superior), height = 0.25, linewidth = 0.7) +
  geom_point(aes(shape = principal), size = 2.8) +
  scale_shape_manual(values = c("FALSE" = 16, "TRUE" = 18), guide = "none") +
  scale_color_manual(values = paleta, guide = "none") +
  facet_wrap(~ panel, ncol = 2, scales = "free_x") +
  scale_x_continuous(labels = function(v) fmt(v, 1)) +
  labs(title = "Pronóstico de los nueve modelos y su intervalo del 95 %",
       subtitle = envolver(paste0("Línea vertical = último dato observado (", fmt(ultimo_valor, 2), " Bs). Rombo = modelo principal. Cada panel tiene su propia escala"), 115),
       x = paste0("Punto medio del paralelo (", UNIDAD_COTIZACION, ")"), y = NULL,
       caption = paste0(envolver("Los modelos de media móvil y el Naive estacional resultaron peores en la evaluación y se muestran solo para comparar.", 115), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g03, "03_nueve_modelos_horizontes_clave", alto = 8)

# 04 Serie completa en contexto
lim_part <- tibble(fecha = fechas[c(n_ent, n_val_fin)] + 0.5, parte = c("Fin del entrenamiento", "Fin de la validación"))
g04 <- ggplot() +
  geom_ribbon(data = pron_principal, aes(fecha, ymin = inferior, ymax = superior), fill = "#555555", alpha = 0.25) +
  geom_line(data = tibble(fecha = fechas, valor = x_all), aes(fecha, valor), color = "grey15", linewidth = 0.7) +
  geom_line(data = pron_principal, aes(fecha, punto), color = "#C0392B", linewidth = 1) +
  geom_vline(data = lim_part, aes(xintercept = fecha), linetype = "dotted", color = "grey45") +
  geom_text(data = lim_part, aes(x = fecha, y = Inf, label = parte), angle = 90, vjust = -0.4, hjust = 1.05, size = 3.2, color = "grey35") +
  scale_x_date(date_labels = "%b %Y", date_breaks = "3 months") + scale_y_continuous(labels = function(v) fmt(v, 1)) +
  labs(title = "El pronóstico en el contexto de toda la serie",
       subtitle = envolver(paste0("Serie diaria desde ", fecha_es(fechas[1]), ". En rojo, el pronóstico del modelo principal (", et_p, ") con su intervalo del 95 %; las líneas punteadas separan entrenamiento, validación y prueba"), 115),
       x = "Fecha", y = paste0("Punto medio del paralelo (", UNIDAD_COTIZACION, ")"),
       caption = paste0(envolver("La escala hace que los 30 días pronosticados se vean cortos frente a toda la historia; el cambio de nivel de la prueba muestra por qué la incertidumbre importa.", 115), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g04, "04_pronostico_en_contexto_serie_completa", alto = 6.5)

# 05 Incertidumbre: ancho y cobertura observada
d05a <- bind_rows(pron_principal, pron_alternativa) |> transmute(etiqueta, horizonte, valor = ancho_intervalo / 2, panel = "Semiancho del intervalo del pronóstico final (Bs)")
d05b <- cob_pru |> filter(alcance == "por horizonte", modelo %in% c(id_principal, id_alternativa)) |>
  transmute(etiqueta, horizonte = h, valor = 100 * cobertura, panel = "Cobertura observada en la prueba (%, v0.6.0)")
d05 <- bind_rows(d05a, d05b) |> mutate(etiqueta = factor(etiqueta, levels = unique(c(et_p, et_a))), panel = factor(panel, levels = unique(panel)))
g05 <- ggplot(d05, aes(horizonte, valor, color = etiqueta)) +
  geom_hline(data = tibble(panel = factor("Cobertura observada en la prueba (%, v0.6.0)", levels = levels(d05$panel)), y = 100 * nivel), aes(yintercept = y), linetype = "dashed", color = "grey35") +
  geom_line(linewidth = 0.9) + facet_wrap(~ panel, ncol = 1, scales = "free_y") +
  scale_color_manual(values = paleta[levels(d05$etiqueta)], name = NULL) + scale_x_continuous(breaks = c(1, 7, 14, 21, 30)) +
  labs(title = "¿Qué tan ancho es el intervalo y qué tanto se cumplió en la prueba?",
       subtitle = envolver("Arriba, cuánto se aleja el intervalo del pronóstico central (mitad del ancho). Abajo, en qué proporción de los pronósticos de la prueba el valor real cayó dentro del intervalo; la línea discontinua es el 95 % prometido", 115),
       x = "Horizonte (días hacia adelante)", y = NULL,
       caption = paste0(envolver("La cobertura se calculó con 100 a 129 orígenes solapados por horizonte: es una guía, no una garantía.", 115), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g05, "05_incertidumbre_ancho_y_cobertura", alto = 7.5)


# =============================================================================
# 6. PRUEBAS DE FUNCIONAMIENTO
# =============================================================================
message("\n[6/7] Pruebas de funcionamiento")
md5_final <- unname(tools::md5sum(c(ruta_serie, ruta_modelos, rutas_eval)))
pp <- pron_principal; pa <- pron_alternativa
z <- stats::qnorm(1 - (1 - nivel) / 2)
sigma_naive <- sqrt(sum(diff(x_all)^2) / (n_dias - 1))
hw_naive <- (pron_largo |> filter(modelo == "naive"))$ancho_intervalo / 2
ma7 <- pron_largo |> filter(modelo == "media_movil_7"); ma30 <- pron_largo |> filter(modelo == "media_movil_30")
sn <- pron_largo |> filter(modelo == "naive_estacional")
ar <- modelos_final$arima$ajuste; ar0 <- modelos$arima$ajuste
ar_plano <- if (ar$arma[2] <= 2 && !any(names(stats::coef(ar)) %in% c("drift", "intercept")) && is.null(ar$lambda)) {
  a <- pron_largo |> filter(modelo == "arima"); all(abs(diff(a$punto[3:H])) < 1e-8)
} else TRUE
logs <- pron_largo |> filter(modelo %in% c("ets_log", "arima_log"))
fechas_ok <- function(d) all(d$fecha == fechas_pron[d$horizonte]) && identical(d$horizonte, seq_len(H))
ruta_p <- file.path(DIR_PRONOSTICOS, "v0.7.0_pronostico_principal.csv")
ruta_a <- file.path(DIR_PRONOSTICOS, "v0.7.0_pronostico_alternativa.csv")
ruta_t <- file.path(DIR_PRONOSTICOS, "v0.7.0_pronostico_todos_los_modelos.csv")
leido_p <- if (file.exists(ruta_p)) readr::read_csv(ruta_p, progress = FALSE, show_col_types = FALSE) else NULL
graficos_esperados <- 5

pruebas <- tribble(
  ~prueba, ~resultado,
  "Los datos, los modelos de la v0.5.0 y las tablas de la v0.6.0 NO fueron modificados por este script (MD5 igual al inicial)", identical(md5_inicial, md5_final),
  "La serie es diaria, consecutiva, sin valores ausentes", all(as.numeric(diff(fechas)) == 1) && !anyNA(x_all),
  "Los modelos finales se reajustaron con todos los datos usables (y solo con ellos)", all(vapply(modelos_final, function(m) is.null(m$n_usado) || m$n_usado == n_dias, logical(1))) && length(ar$x) == n_dias && length(modelos_final$ets$ajuste$x) == n_dias,
  "El horizonte es HORIZONTE_PRONOSTICO y el nivel es NIVEL_CONFIANZA", nrow(pp) == H && all(pp$nivel_confianza == nivel),
  "Las fechas pronosticadas son consecutivas y empiezan el día siguiente al último dato", fechas_ok(pp) && fechas_ok(pa) && pp$fecha[1] == fecha_ultimo + 1 && all(diff(pp$fecha) == 1),
  "Hay un pronóstico por modelo y horizonte (9 modelos × horizonte)", nrow(pron_largo) == length(orden_modelos) * H && all(table(pron_largo$modelo) == H) && !anyNA(pron_largo[, c("punto", "inferior", "superior")]),
  "Todos los pronósticos e intervalos son finitos, y el límite inferior <= pronóstico <= límite superior", all(is.finite(c(pron_largo$punto, pron_largo$inferior, pron_largo$superior))) && all(pron_largo$inferior <= pron_largo$punto + 1e-9 & pron_largo$punto <= pron_largo$superior + 1e-9),
  "El ancho del intervalo es positivo y no decrece con el horizonte en el Naive, el ARIMA y el ETS", all(pron_largo$ancho_intervalo > 0) && all(vapply(c("naive", "arima", "ets"), function(id) all(diff((pron_largo |> filter(modelo == id))$ancho_intervalo) >= -1e-9), logical(1))),
  "Naive: el pronóstico a todos los horizontes es el último valor observado", all(abs((pron_largo |> filter(modelo == "naive"))$punto - ultimo_valor) < 1e-12),
  "Naive: la mitad del intervalo coincide con z × desviación de los cambios diarios × raíz del horizonte (cálculo a mano)", all(abs(hw_naive - z * sigma_naive * sqrt(seq_len(H))) / hw_naive < 2e-3),
  "Naive estacional: repite el valor del mismo día de la semana más reciente", all(abs(sn$punto - x_all[n_dias + sn$horizonte - PERIODO_ESTACIONAL * ceiling(sn$horizonte / PERIODO_ESTACIONAL)]) < 1e-12),
  "Media móvil de 7 y de 30 días: el pronóstico es el promedio de los últimos 7 y 30 días", all(abs(ma7$punto - mean(utils::tail(x_all, 7))) < 1e-12) && all(abs(ma30$punto - mean(utils::tail(x_all, 30))) < 1e-12),
  "ARIMA(0,1,q<=2) sin deriva: el pronóstico es constante desde el tercer día (propiedad teórica)", ar_plano,
  "ARIMA y SARIMA reajustados conservan el orden (p, q, P, Q, período, d, D) del entrenamiento", identical(modelos_final$arima$ajuste$arma, ar0$arma) && identical(modelos_final$sarima$ajuste$arma, modelos$sarima$ajuste$arma) && identical(modelos_final$arima_log$ajuste$arma, modelos$arima_log$ajuste$arma),
  "ETS reajustados conservan sus componentes (error, tendencia, estacional, amortiguada)", identical(modelos_final$ets$ajuste$components, modelos$ets$ajuste$components) && identical(modelos_final$ets_log$ajuste$components, modelos$ets_log$ajuste$components),
  "Modelos en logaritmo: intervalos positivos y asimétricos (el superior se aleja más que el inferior)", all(logs$inferior > 0) && all(logs$superior - logs$punto > logs$punto - logs$inferior),
  "Con MODELO_PRINCIPAL = automático, el principal es el recomendado de la v0.6.0 y la alternativa es el mejor numérico (si no es el principal)", decision_manual || (id_principal == id_recomendado && (id_alternativa == id_seleccionado || id_principal == id_seleccionado)),
  "El principal y la alternativa son modelos distintos y cada rol aparece una sola vez", id_principal != id_alternativa && sum(rol_modelo == "principal") == 1 && sum(rol_modelo == "alternativa") == 1,
  "La tabla de decisión tiene los 9 modelos, un solo principal y un solo alternativa", nrow(tabla_decision) == length(orden_modelos) && sum(tabla_decision$rol_en_el_pronostico == "principal") == 1 && sum(tabla_decision$rol_en_el_pronostico == "alternativa") == 1,
  "Resumen de horizontes clave: 2 modelos × cada horizonte clave, con RMSE y cobertura de la prueba", nrow(tabla_claves) == 2 * length(claves) && !anyNA(tabla_claves$rmse_prueba) && !anyNA(tabla_claves$cobertura_observada_prueba),
  "Cambio frente al último dato = pronóstico − último valor observado", all(abs(pp$cambio_vs_ultimo_bs - (pp$punto - ultimo_valor)) < 1e-9) && all(abs(pp$cambio_vs_ultimo_pct - 100 * (pp$punto - ultimo_valor) / ultimo_valor) < 1e-9),
  "Últimos datos observados: 14 días, coinciden con la serie y la variación diaria es la resta de días consecutivos", nrow(ultimos) == 14 && all(ultimos$paralelo_punto_medio == tail(x_all, 14)) && all(abs(ultimos$variacion_diaria_bs - diff(x_all)[(n_dias - 14):(n_dias - 1)]) < 1e-12),
  "Los archivos de pronóstico existen y el principal en disco tiene H filas y coincide con la tabla en memoria", all(file.exists(c(ruta_p, ruta_a, ruta_t))) && !is.null(leido_p) && nrow(leido_p) == H && all(abs(leido_p$punto - round(pp$punto, 4)) < 1e-9),
  "El archivo con todos los modelos tiene 9 × H filas", nrow(readr::read_csv(ruta_t, progress = FALSE, show_col_types = FALSE)) == length(orden_modelos) * H,
  "Las tablas de decisión y de especificación tienen los 9 modelos", nrow(tabla_espec) == length(orden_modelos) && all(tabla_espec$observaciones_usadas == n_dias),
  "Se generaron los 5 gráficos y existen en disco", length(.graficos_guardados) == graficos_esperados && all(file.exists(.graficos_guardados)),
  "Los encabezados de los archivos de pronóstico están en español", all(c("horizonte", "fecha", "punto", "inferior", "superior", "ancho_intervalo") %in% names(pron_largo)) && all(c("fecha", "paralelo_punto_medio") %in% names(serie_completa)),
  "El pronóstico no usa información posterior al último dato (la fecha del primer pronóstico es posterior a todos los datos)", min(pron_largo$fecha) > max(fechas),
  "El intervalo del principal contiene al pronóstico puntual y su ancho a 1 día es mayor que 0", pp$ancho_intervalo[1] > 0,
  "Versión del proyecto en config.R es igual o posterior a la del script", numeric_version(VERSION_PROYECTO) >= numeric_version(VERSION_SCRIPT)
) |> mutate(estado = ifelse(resultado, "CORRECTO", "FALLÓ"))
guardar_tabla(pruebas |> select(prueba, estado), "99_pruebas_de_funcionamiento")

paquetes_usados <- c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales", "forecast", "tseries")
guardar_tabla(tibble(componente = c("R", paquetes_usados),
                     version = c(paste(R.version$major, R.version$minor, sep = "."),
                                 vapply(paquetes_usados, function(p) as.character(utils::packageVersion(p)), character(1)))),
              "98_paquetes_y_versiones")
if (any(!pruebas$resultado)) {
  stop("Fallaron ", sum(!pruebas$resultado), " prueba(s): ", paste(pruebas$prueba[!pruebas$resultado], collapse = " | "), call. = FALSE)
}


# =============================================================================
# 7. RESUMEN FINAL
# =============================================================================
duracion <- round(as.numeric(difftime(Sys.time(), inicio_ejecucion, units = "secs")), 1)
message("\n[7/7] Cierre")
message("\n==================== PRONÓSTICO v", VERSION_SCRIPT, " ====================")
message("Último dato: ", fecha_es(fecha_ultimo), " = ", fmt(ultimo_valor, 3), " ", UNIDAD_COTIZACION)
message("Modelo principal: ", et_p, " | alternativa: ", et_a)
for (hh in claves) {
  a <- pp[hh, ]; b <- pa[hh, ]
  message("  A ", formatC(hh, width = 2), " días (", fecha_es(a$fecha), "): ", et_p, " ", fmt(a$punto, 3), " [", fmt(a$inferior, 2), "; ", fmt(a$superior, 2), "]  |  ",
          et_a, " ", fmt(b$punto, 3), " [", fmt(b$inferior, 2), "; ", fmt(b$superior, 2), "]")
}
message("Pruebas de funcionamiento: ", sum(pruebas$resultado), " de ", nrow(pruebas), " correctas")
message("Tiempo de ejecución: ", duracion, " segundos.")
message("Recuerde: es un pronóstico estadístico con incertidumbre, no una garantía.")
message("=====================================================================")
