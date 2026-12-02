# =============================================================================
# ARCHIVO:   scripts/versiones/v0.6.0_evaluacion.R
# VERSIÓN:   0.6.0  (Etapa 6: evaluación)
# FECHA:     2026-11-27
# OBJETIVO:  Medir qué tan bien pronostican los 9 modelos de la v0.5.0 con datos que
#            NO vieron al ajustarse, usando origen móvil (rolling origin), y decidir
#            con una regla declarada de antemano si algún modelo supera al Naive.
#
# QUÉ HACE (resumen):
#   1. Carga la serie y los 9 modelos guardados por la v0.5.0 (ajustados con el entrenamiento).
#   2. VALIDACIÓN: cada día de la validación es un origen; cada modelo (parámetros fijos
#      del entrenamiento, información actualizada hasta ese día) pronostica hasta
#      HORIZONTE_PRONOSTICO días y se compara con lo realmente ocurrido.
#   3. Métricas por horizonte: ME, MAE, MSE, RMSE, MASE, MAPE y sMAPE; cociente frente al
#      Naive; prueba de Diebold-Mariano; cobertura y ancho de los intervalos del 95 %.
#   4. Selección con la regla fijada en configuracion/parametros_modelos.R (antes de ver
#      resultados): puntaje = media geométrica del RMSE relativo al Naive.
#   5. PRUEBA (una sola vez): los modelos se reajustan con entrenamiento + validación
#      (misma especificación) y se evalúan igual, para confirmar o no lo visto en validación.
#   6. Tablas, 7 gráficos y 28 pruebas de funcionamiento.
#
# QUÉ NO HACE: no cambia la especificación de ningún modelo, no usa la PRUEBA para elegir
#              ni ajustar nada, no genera el pronóstico final (v0.7.0), no modifica datos y
#              no atribuye causas. Los pronósticos son estadísticos y tienen incertidumbre.
#
# FUNCIONALIDADES INCORPORADAS: evaluación completa (11 tablas, 7 gráficos).
# CORRECCIONES RESPECTO A v0.5.0: ninguna.
#
# ARCHIVOS QUE USA:    configuracion/config.R, configuracion/parametros_modelos.R,
#                      datos/procesados/serie_temporal.csv,
#                      resultados/modelos/v0.5.0_modelos_entrenamiento.rds  (ejecutar antes v0.5.0)
# ARCHIVOS QUE GENERA: resultados/tablas/v0.6.0_*.csv, resultados/graficos/v0.6.0_*.png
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
VERSION_SCRIPT <- "0.6.0"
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
message("== Evaluación v", VERSION_SCRIPT, " iniciada: ", format(inicio_ejecucion), " ==")

# --- Funciones auxiliares ------------------------------------------------------
guardar_tabla <- function(tabla, nombre) {
  ruta <- file.path(DIR_TABLAS, paste0("v", VERSION_SCRIPT, "_", nombre, ".csv"))
  tabla <- dplyr::mutate(tabla, dplyr::across(dplyr::where(~ inherits(.x, "Date")), as.character),
                         dplyr::across(dplyr::where(is.double), ~ ifelse(is.na(.x), NA_character_, trimws(formatC(.x, digits = 10, format = "g")))))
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
media_geometrica <- function(x) exp(mean(log(x)))


# =============================================================================
# 1. LECTURA, PARTICIÓN Y CARGA DE LOS MODELOS DE LA v0.5.0
# =============================================================================
message("\n[1/10] Lectura, partición y carga de modelos")
ruta_serie <- file.path(DIR_DATOS_PROCESADOS, "serie_temporal.csv")
if (!file.exists(ruta_serie)) {
  stop("No existe 'datos/procesados/serie_temporal.csv'.\n",
       "Ejecute primero scripts/versiones/v0.2.0_limpieza.R", call. = FALSE)
}
ruta_modelos <- file.path(DIR_MODELOS, "v0.5.0_modelos_entrenamiento.rds")
if (!file.exists(ruta_modelos)) {
  stop("No existe 'resultados/modelos/v0.5.0_modelos_entrenamiento.rds'.\n",
       "Ejecute primero scripts/versiones/v0.5.0_modelado.R", call. = FALSE)
}
md5_serie_inicial   <- unname(tools::md5sum(ruta_serie))
md5_modelos_inicial <- unname(tools::md5sum(ruta_modelos))
serie_completa <- readr::read_csv(
  ruta_serie, progress = FALSE,
  col_types = cols(.default = col_double(), fecha = col_date(),
                   dia_completo = col_logical(), dia_revisar = col_logical(), usar_en_modelo = col_logical(),
                   regimen_oficial = col_character(), periodo_orden_paralelo = col_character()))
faltan <- setdiff(c("fecha", "paralelo_punto_medio", "usar_en_modelo", "regimen_oficial"), names(serie_completa))
if (length(faltan) > 0) stop("A serie_temporal.csv le faltan columnas: ", paste(faltan, collapse = ", "),
                             ". Vuelva a ejecutar v0.2.0_limpieza.R", call. = FALSE)
serie <- serie_completa |> filter(usar_en_modelo) |> arrange(fecha)
n_dias <- nrow(serie)
if (!all(as.numeric(diff(serie$fecha)) == 1)) stop("Los días usables no son consecutivos; la evaluación requiere una serie regular.", call. = FALSE)
if (anyNA(serie$paralelo_punto_medio)) stop("Hay valores ausentes en 'paralelo_punto_medio' dentro de los días usables.", call. = FALSE)

n_ent     <- round(n_dias * PORC_ENTRENAMIENTO)
n_val_fin <- round(n_dias * (PORC_ENTRENAMIENTO + PORC_VALIDACION))
n_val <- n_val_fin - n_ent; n_pru <- n_dias - n_val_fin
fechas <- serie$fecha
x_all  <- serie$paralelo_punto_medio
x_ent  <- x_all[seq_len(n_ent)]
H_MAX  <- HORIZONTE_PRONOSTICO
if (any(HORIZONTES_EVALUACION > H_MAX)) stop("HORIZONTES_EVALUACION no puede superar HORIZONTE_PRONOSTICO (", H_MAX, "). Revise parametros_modelos.R", call. = FALSE)
if (n_val <= H_MAX || n_pru <= H_MAX) stop("La validación y la prueba deben tener más días que el horizonte (", H_MAX, ").", call. = FALSE)

modelos_guardados <- readRDS(ruta_modelos)
modelos <- modelos_guardados$modelos
etiqueta_modelo <- modelos_guardados$etiquetas
orden_modelos <- names(modelos)
if (!identical(as.integer(modelos_guardados$n_entrenamiento), as.integer(n_ent)) ||
    !isTRUE(all.equal(as.numeric(modelos$naive$y), x_ent))) {
  stop("Los modelos guardados por la v0.5.0 no corresponden a la partición actual. ",
       "Vuelva a ejecutar scripts/versiones/v0.5.0_modelado.R", call. = FALSE)
}
escala_mase <- mean(abs(diff(x_ent)))      # error medio absoluto del Naive un día adelante en el ENTRENAMIENTO
alfa <- 1 - NIVEL_CONFIANZA
message("  Entrenamiento ", n_ent, " | validación ", n_val, " (", format(fechas[n_ent + 1]), " a ", format(fechas[n_val_fin]),
        ") | prueba ", n_pru, " (", format(fechas[n_val_fin + 1]), " a ", format(fechas[n_dias]), ")")
message("  Modelos cargados: ", length(modelos), " | horizonte máximo ", H_MAX, " días | horizontes clave: ",
        paste(HORIZONTES_EVALUACION, collapse = ", "))


# =============================================================================
# 2. PRONÓSTICO CON ORIGEN MÓVIL
# =============================================================================
message("\n[2/10] Funciones de pronóstico y reajuste")
# Un "origen" es el último día cuyo dato ya se conoce. Cada modelo usa los parámetros
# que tiene (NO se vuelven a estimar en cada origen), pero su estado se actualiza con la
# información observada hasta ese día. Es la forma realista de usar un modelo ya elegido.
pronosticar_origen <- function(esp, y_hist, H, nivel = NIVEL_CONFIANZA) {
  pct <- nivel * 100
  yt <- stats::ts(y_hist, frequency = PERIODO_ESTACIONAL)
  if (identical(esp$tipo, "media_movil")) {
    k <- esp$k; ma <- as.numeric(stats::filter(y_hist, rep(1 / k, k), sides = 1))
    punto <- rep(mean(utils::tail(y_hist, k)), H); a <- (1 - nivel) / 2
    lim <- vapply(seq_len(H), function(j) {
      idx <- which(!is.na(ma)); idx <- idx[idx + j <= length(y_hist)]
      stats::quantile(y_hist[idx + j] - ma[idx], c(a, 1 - a), names = FALSE)
    }, numeric(2))
    return(data.frame(h = seq_len(H), punto = punto, inf = punto + lim[1, ], sup = punto + lim[2, ]))
  }
  f <- switch(esp$tipo,
    naive  = forecast::naive(yt, h = H, level = pct),
    snaive = forecast::snaive(yt, h = H, level = pct),
    arima  = , sarima = forecast::forecast(forecast::Arima(yt, model = esp$ajuste, lambda = esp$ajuste$lambda), h = H, level = pct),
    ets    = forecast::forecast(suppressMessages(forecast::ets(yt, model = esp$ajuste, use.initial.values = TRUE,
                                                               lambda = esp$ajuste$lambda)), h = H, level = pct))
  data.frame(h = seq_len(H), punto = as.numeric(f$mean), inf = as.numeric(f$lower[, 1]), sup = as.numeric(f$upper[, 1]))
}

# Reajusta cada modelo con la MISMA especificación sobre una serie más larga (para la PRUEBA)
ajustar_arima <- function(y, p, q, deriva, lambda, P = 0, Q = 0) {
  ajustes <- lapply(c("CSS-ML", "ML"), function(metodo) {
    tryCatch(suppressWarnings(
      forecast::Arima(y, order = c(p, D_DIFERENCIAS, q),
                      seasonal = if (P + Q > 0) list(order = c(P, 0, Q), period = PERIODO_ESTACIONAL) else c(0, 0, 0),
                      include.constant = deriva, lambda = lambda, method = metodo)),
      error = function(e) NULL)
  })
  ajustes <- Filter(Negate(is.null), ajustes)
  if (length(ajustes) == 0) stop("No se pudo reajustar un ARIMA con los datos de entrenamiento + validación.", call. = FALSE)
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

evaluar_ventana <- function(especificaciones, x, ini, fin, H) {
  # origen t = índice del último día conocido; objetivos t + 1 ... min(t + H, fin)
  origenes <- ini:(fin - 1)
  filas <- vector("list", length(origenes) * length(especificaciones)); k <- 0
  for (t in origenes) {
    Ht <- min(H, fin - t)
    for (id in names(especificaciones)) {
      p <- pronosticar_origen(especificaciones[[id]], x[seq_len(t)], Ht)
      k <- k + 1
      filas[[k]] <- data.frame(modelo = id, origen = t, h = p$h, objetivo = t + p$h, real = x[t + p$h],
                               punto = p$punto, inf = p$inf, sup = p$sup, stringsAsFactors = FALSE)
    }
  }
  bind_rows(filas) |> mutate(error = real - punto)
}

# Métricas por modelo y horizonte
calcular_metricas <- function(pred) {
  pred |> group_by(modelo, h) |>
    summarise(n = n(), ME = mean(error), MAE = mean(abs(error)), MSE = mean(error^2), RMSE = sqrt(mean(error^2)),
              MASE = mean(abs(error)) / escala_mase, MAPE_pct = mean(abs(error) / real) * 100,
              sMAPE_pct = mean(200 * abs(error) / (abs(real) + abs(punto))), .groups = "drop") |>
    group_by(h) |>
    mutate(RMSE_relativo_naive = RMSE / RMSE[modelo == "naive"], MAE_relativo_naive = MAE / MAE[modelo == "naive"]) |>
    ungroup()
}
# Diebold-Mariano frente al Naive (error cuadrático; varianza ajustada al horizonte)
calcular_dm <- function(pred, horizontes) {
  bind_rows(lapply(setdiff(unique(pred$modelo), "naive"), function(id) {
    bind_rows(lapply(horizontes, function(hh) {
      a <- pred |> filter(modelo == "naive", h == hh) |> arrange(origen)
      b <- pred |> filter(modelo == id, h == hh) |> arrange(origen)
      r <- tryCatch(suppressWarnings(forecast::dm.test(a$error, b$error, alternative = "two.sided", h = hh, power = 2)), error = function(e) NULL)
      tibble(modelo = id, h = hh, n = nrow(b),
             ECM_modelo = mean(b$error^2), ECM_naive = mean(a$error^2),
             estadistico_dm = if (is.null(r)) NA_real_ else unname(r$statistic),
             p_valor = if (is.null(r)) NA_real_ else r$p.value)
    }))
  })) |>
    mutate(mejor_que_naive = ECM_modelo < ECM_naive - 1e-12,
           idéntico = abs(ECM_modelo - ECM_naive) < 1e-12 & is.na(p_valor),
           resultado = case_when(idéntico ~ "Idéntico al Naive (mismo pronóstico)",
                                 is.na(p_valor) ~ "No calculable",
                                 p_valor < NIVEL_SIGNIFICANCIA & mejor_que_naive ~ "Mejor que el Naive (significativo)",
                                 p_valor < NIVEL_SIGNIFICANCIA ~ "Peor que el Naive (significativo)",
                                 TRUE ~ "Sin diferencia significativa"))
}
# Cobertura y ancho de los intervalos
calcular_cobertura <- function(pred) {
  pred |> mutate(dentro = real >= inf & real <= sup, ancho = sup - inf,
                 puntaje_intervalo = ancho + (2 / alfa) * pmax(inf - real, 0) + (2 / alfa) * pmax(real - sup, 0))
}
resumen_cobertura <- function(pred_cob, por_h = TRUE) {
  g <- if (por_h) group_by(pred_cob, modelo, h) else group_by(pred_cob, modelo)
  g |> summarise(n = n(), cobertura = mean(dentro), ancho_medio_bs = mean(ancho), puntaje_intervalo_medio = mean(puntaje_intervalo), .groups = "drop")
}


# =============================================================================
# 3. VALIDACIÓN: ORIGEN MÓVIL CON LOS MODELOS DEL ENTRENAMIENTO
# =============================================================================
message("\n[3/10] Evaluación en validación (origen móvil)")
pred_val <- evaluar_ventana(modelos, x_all, ini = n_ent, fin = n_val_fin, H = H_MAX)
message("  Pronósticos evaluados en validación: ", nrow(pred_val), " (", length(unique(pred_val$origen)), " orígenes × ", length(modelos), " modelos)")

tabla_esquema <- bind_rows(lapply(list(validacion = list(n_ent, n_val_fin), prueba = list(n_val_fin, n_dias)), function(w) {
  tibble(horizonte = HORIZONTES_EVALUACION, orígenes_con_ese_horizonte = (w[[2]] - w[[1]]) - HORIZONTES_EVALUACION + 1,
         primer_origen = fechas[w[[1]]], ultimo_origen = fechas[w[[2]] - HORIZONTES_EVALUACION],
         primer_objetivo = fechas[w[[1]] + HORIZONTES_EVALUACION], ultimo_objetivo = fechas[w[[2]]])
}), .id = "particion")
tabla_esquema <- tabla_esquema |>
  mutate(modelos = ifelse(particion == "validacion", "Parámetros fijos del entrenamiento", "Reajustados con entrenamiento + validación"),
         nota = "Los orígenes consecutivos comparten información: los errores a un mismo horizonte están correlacionados") |>
  rename(n_origenes = `orígenes_con_ese_horizonte`)
guardar_tabla(tabla_esquema, "01_esquema_evaluacion")


# =============================================================================
# 4. MÉTRICAS, DIEBOLD-MARIANO Y COBERTURA EN VALIDACIÓN
# =============================================================================
message("\n[4/10] Métricas, Diebold-Mariano y cobertura en validación")
met_val <- calcular_metricas(pred_val)
tabla_met_val <- met_val |> mutate(etiqueta = unname(etiqueta_modelo[modelo]), horizonte_clave = h %in% HORIZONTES_EVALUACION, .after = modelo) |>
  arrange(match(modelo, orden_modelos), h) |> redondear()
guardar_tabla(tabla_met_val, "02_metricas_validacion")

dm_val <- calcular_dm(pred_val, HORIZONTES_EVALUACION)
guardar_tabla(dm_val |> select(-idéntico) |> mutate(etiqueta = unname(etiqueta_modelo[modelo]), .after = modelo) |> redondear(), "03_diebold_mariano_validacion")

cob_val_det <- calcular_cobertura(pred_val)
cob_val <- resumen_cobertura(cob_val_det) |> mutate(etiqueta = unname(etiqueta_modelo[modelo]), .after = modelo,
                                                    cobertura_nominal = NIVEL_CONFIANZA)
cob_val_global <- resumen_cobertura(cob_val_det, por_h = FALSE) |> mutate(h = NA_integer_)
guardar_tabla(bind_rows(cob_val |> mutate(alcance = "por horizonte"), cob_val_global |> mutate(etiqueta = unname(etiqueta_modelo[modelo]), cobertura_nominal = NIVEL_CONFIANZA, alcance = "todos los horizontes")) |>
                arrange(alcance != "por horizonte", match(modelo, orden_modelos), h) |> select(alcance, modelo, etiqueta, h, n, cobertura, cobertura_nominal, ancho_medio_bs, puntaje_intervalo_medio) |>
                redondear(), "04_cobertura_intervalos_validacion")


# =============================================================================
# 5. SELECCIÓN DEL MODELO (regla declarada en parametros_modelos.R)
# =============================================================================
message("\n[5/10] Selección con la regla declarada")
puntaje_modelos <- function(met, dm) {
  met |> filter(h %in% HORIZONTES_EVALUACION) |> group_by(modelo) |>
    summarise(puntaje = media_geometrica(RMSE_relativo_naive), .groups = "drop") |>
    left_join(dm |> group_by(modelo) |>
                summarise(horizontes_significativos = sum(resultado == "Mejor que el Naive (significativo)"), .groups = "drop"), by = "modelo") |>
    mutate(horizontes_significativos = ifelse(modelo == "naive", NA_integer_, horizontes_significativos))
}
sel <- puntaje_modelos(met_val, dm_val) |>
  mutate(etiqueta = unname(etiqueta_modelo[modelo]), .after = modelo) |>
  arrange(puntaje) |> mutate(posicion = row_number(), .before = 1)
modelo_seleccionado <- sel$modelo[1]
mejora_respaldada <- modelo_seleccionado != "naive" &&
  isTRUE(sel$horizontes_significativos[1] >= UMBRAL_HORIZONTES_SIGNIFICATIVOS) && sel$puntaje[1] < 1
modelo_recomendado <- if (mejora_respaldada) modelo_seleccionado else "naive"
sel <- sel |> mutate(seleccionado = modelo == modelo_seleccionado,
                     supera_al_naive_numericamente = puntaje < 1,
                     recomendado = modelo == modelo_recomendado)
guardar_tabla(redondear(sel), "05_seleccion_modelo_validacion")
message("  Mejor puntaje en validación: ", etiqueta_modelo[modelo_seleccionado], " (", fmt(sel$puntaje[1], 4), ")",
        " | mejora respaldada: ", ifelse(mejora_respaldada, "sí", "no"), " | recomendado: ", etiqueta_modelo[modelo_recomendado])


# =============================================================================
# 6. PRUEBA: REAJUSTE CON ENTRENAMIENTO + VALIDACIÓN Y EVALUACIÓN ÚNICA
# =============================================================================
message("\n[6/10] Evaluación en prueba (una sola vez)")
modelos_prueba <- reajustar_modelos(modelos, x_all[seq_len(n_val_fin)])
pred_pru <- evaluar_ventana(modelos_prueba, x_all, ini = n_val_fin, fin = n_dias, H = H_MAX)
message("  Pronósticos evaluados en prueba: ", nrow(pred_pru), " (", length(unique(pred_pru$origen)), " orígenes × ", length(modelos_prueba), " modelos)")

met_pru <- calcular_metricas(pred_pru)
guardar_tabla(met_pru |> mutate(etiqueta = unname(etiqueta_modelo[modelo]), horizonte_clave = h %in% HORIZONTES_EVALUACION, .after = modelo) |>
                arrange(match(modelo, orden_modelos), h) |> redondear(), "06_metricas_prueba")
dm_pru <- calcular_dm(pred_pru, HORIZONTES_EVALUACION)
guardar_tabla(dm_pru |> select(-idéntico) |> mutate(etiqueta = unname(etiqueta_modelo[modelo]), .after = modelo) |> redondear(), "07_diebold_mariano_prueba")
cob_pru_det <- calcular_cobertura(pred_pru)
cob_pru <- resumen_cobertura(cob_pru_det) |> mutate(etiqueta = unname(etiqueta_modelo[modelo]), .after = modelo, cobertura_nominal = NIVEL_CONFIANZA)
cob_pru_global <- resumen_cobertura(cob_pru_det, por_h = FALSE) |> mutate(h = NA_integer_)
guardar_tabla(bind_rows(cob_pru |> mutate(alcance = "por horizonte"), cob_pru_global |> mutate(etiqueta = unname(etiqueta_modelo[modelo]), cobertura_nominal = NIVEL_CONFIANZA, alcance = "todos los horizontes")) |>
                arrange(alcance != "por horizonte", match(modelo, orden_modelos), h) |> select(alcance, modelo, etiqueta, h, n, cobertura, cobertura_nominal, ancho_medio_bs, puntaje_intervalo_medio) |>
                redondear(), "08_cobertura_intervalos_prueba")

sel_pru <- puntaje_modelos(met_pru, dm_pru) |> rename(puntaje_prueba = puntaje, horizontes_significativos_prueba = horizontes_significativos)
comparacion <- sel |> select(modelo, etiqueta, posicion_validacion = posicion, puntaje_validacion = puntaje, horizontes_significativos_validacion = horizontes_significativos) |>
  left_join(sel_pru, by = "modelo") |>
  mutate(posicion_prueba = rank(puntaje_prueba, ties.method = "min"),
         supera_naive_validacion = puntaje_validacion < 1, supera_naive_prueba = puntaje_prueba < 1,
         se_confirma = ifelse(modelo == "naive", NA, supera_naive_validacion == supera_naive_prueba),
         recomendado = modelo == modelo_recomendado) |>
  arrange(posicion_validacion)
guardar_tabla(redondear(comparacion), "09_comparacion_validacion_prueba")
conf_recomendado <- if (modelo_recomendado == "naive") NA else (comparacion$puntaje_prueba[comparacion$modelo == modelo_recomendado] < 1)
message("  Mejor modelo en prueba: ", etiqueta_modelo[comparacion$modelo[which.min(comparacion$puntaje_prueba)]],
        " | recomendado (de validación) en prueba: ", ifelse(is.na(conf_recomendado), "no aplica (Naive)", ifelse(conf_recomendado, "supera al Naive", "NO supera al Naive")))


# =============================================================================
# 7. PRONÓSTICOS EVALUADOS (para el tablero) Y ERRORES
# =============================================================================
message("\n[7/10] Detalle de pronósticos evaluados")
detalle <- bind_rows(pred_val |> mutate(particion = "validacion"), pred_pru |> mutate(particion = "prueba")) |>
  filter(h %in% HORIZONTES_EVALUACION) |>
  transmute(particion, modelo, etiqueta = unname(etiqueta_modelo[modelo]), horizonte = h,
            fecha_origen = fechas[origen], fecha_objetivo = fechas[objetivo], real, punto, inferior = inf, superior = sup,
            error, dentro_intervalo = real >= inf & real <= sup) |>
  arrange(particion, match(modelo, orden_modelos), horizonte, fecha_origen) |> redondear()
guardar_tabla(detalle, "10_pronosticos_evaluados")


# =============================================================================
# 8. GRÁFICOS
# =============================================================================
message("\n[8/10] Gráficos")
pie_base <- paste0("Fuente: dolar-blue-bolivia-historico.csv, serie diaria (mediana de cada día). ",
                   "Unidad: ", UNIDAD_COTIZACION, ". Zona horaria supuesta: ", ZONA_HORARIA_DATOS, ".")
etiquetas_orden <- unname(etiqueta_modelo[orden_modelos])
paleta <- setNames(c("#555555", "#B7B7B7", "#E69F00", "#F0C987", "#009E73", "#8FD1B7", "#0072B2", "#7FB8DA", "#CC79A7"), etiquetas_orden)
rotulo_part <- c(validacion = "Validación (parámetros del entrenamiento)", prueba = "Prueba (modelos reajustados con entrenamiento + validación)")
a_etiq <- function(d) d |> mutate(modelo_et = factor(unname(etiqueta_modelo[modelo]), levels = etiquetas_orden))

# 01 RMSE por horizonte
d01 <- bind_rows(met_val |> mutate(particion = "validacion"), met_pru |> mutate(particion = "prueba")) |> a_etiq() |>
  mutate(particion = factor(rotulo_part[particion], levels = unname(rotulo_part)))
g01 <- ggplot(d01, aes(h, RMSE, color = modelo_et, linetype = modelo == "naive", linewidth = modelo == "naive")) +
  geom_line() + facet_wrap(~ particion, ncol = 1, scales = "free_y") +
  scale_color_manual(values = paleta, name = NULL) +
  scale_linetype_manual(values = c("FALSE" = "solid", "TRUE" = "dashed"), guide = "none") +
  scale_linewidth_manual(values = c("FALSE" = 0.8, "TRUE" = 1.3), guide = "none") +
  scale_x_continuous(breaks = c(1, 7, 14, 21, 30)) +
  labs(title = "Error de pronóstico (RMSE) según cuántos días adelante se pronostica",
       subtitle = envolver("Origen móvil: cada día de la partición es un origen. Menor = mejor. El Naive va en línea discontinua gruesa", 110),
       x = "Horizonte (días hacia adelante)", y = paste0("RMSE (", UNIDAD_COTIZACION, ")"),
       caption = paste0(envolver("Los errores a distintos horizontes se calculan con orígenes que se solapan, por lo que no son independientes."), "\n", pie_base)) +
  guides(color = guide_legend(nrow = 2)) + tema_proyecto()
guardar_grafico(g01, "01_rmse_por_horizonte", alto = 8)

# 02 RMSE relativo al Naive con significancia
d02 <- bind_rows(met_val |> mutate(particion = "validacion") |> left_join(dm_val |> select(modelo, h, resultado), by = c("modelo", "h")),
                 met_pru |> mutate(particion = "prueba") |> left_join(dm_pru |> select(modelo, h, resultado), by = c("modelo", "h"))) |>
  filter(h %in% HORIZONTES_EVALUACION, modelo != "naive") |> a_etiq() |>
  mutate(particion = factor(rotulo_part[particion], levels = unname(rotulo_part)),
         marca = case_when(resultado == "Mejor que el Naive (significativo)" ~ "*", resultado == "Peor que el Naive (significativo)" ~ "†", TRUE ~ ""),
         texto = paste0(fmt(RMSE_relativo_naive, 2), marca), horizonte = factor(h),
         relleno = pmin(pmax(log2(RMSE_relativo_naive), -1), 2))
g02 <- ggplot(d02, aes(horizonte, forcats::fct_rev(modelo_et), fill = relleno)) +
  geom_tile(color = "white", linewidth = 0.8) + geom_text(aes(label = texto), size = 3.4) +
  facet_wrap(~ particion, ncol = 1) +
  scale_fill_gradient2(low = "#27AE60", mid = "white", high = "#C0392B", midpoint = 0, limits = c(-1, 2),
                       breaks = c(-1, 0, 1, 2), labels = c("0,5×", "1×", "2×", "4×"), name = "RMSE frente al Naive") +
  labs(title = "¿Algún modelo pronostica mejor que el Naive?",
       subtitle = envolver("RMSE del modelo dividido por el del Naive. Menos de 1 = mejor que el Naive. * mejora significativa; † peor significativo (Diebold-Mariano, 5 %)", 95),
       x = "Horizonte (días hacia adelante)", y = NULL,
       caption = paste0(envolver("Sin marca = diferencia no significativa. El color satura en 0,5 y 4 veces el Naive."), "\n", pie_base)) +
  tema_proyecto() + theme(legend.position = "right")
guardar_grafico(g02, "02_rmse_relativo_al_naive", alto = 9)

# 03 Cobertura
d03 <- bind_rows(cob_val |> mutate(particion = "validacion"), cob_pru |> mutate(particion = "prueba")) |>
  filter(h %in% HORIZONTES_EVALUACION) |> a_etiq() |>
  mutate(particion = factor(rotulo_part[particion], levels = unname(rotulo_part)), horizonte = factor(paste0("h = ", h), levels = paste0("h = ", HORIZONTES_EVALUACION)))
g03 <- ggplot(d03, aes(cobertura, forcats::fct_rev(modelo_et), color = horizonte)) +
  geom_vline(xintercept = NIVEL_CONFIANZA, linetype = "dashed", color = "grey30") +
  geom_point(size = 2.8, alpha = 0.9, position = position_dodge(width = 0.6)) + facet_wrap(~ particion, ncol = 1) +
  scale_x_continuous(labels = percent_format(accuracy = 1), limits = c(0.90, 1.002), breaks = seq(0.90, 1, 0.02)) +
  scale_color_manual(values = c("#1B4F72", "#2E86C1", "#E59866", "#B03A2E"), name = NULL) +
  labs(title = paste0("Cobertura de los intervalos del ", NIVEL_CONFIANZA * 100, " %: ¿cuántas veces cayó lo real adentro?"),
       subtitle = envolver("La línea discontinua es la cobertura prometida. A la izquierda = intervalos demasiado angostos (promesa incumplida)", 110),
       x = "Proporción de pronósticos cuyo valor real cayó dentro del intervalo", y = NULL,
       caption = paste0(envolver("El eje empieza en 90 %: ninguna cobertura baja de ese valor. Con orígenes solapados, la cobertura medida tiene un margen de error amplio; úsese como orientación."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g03, "03_cobertura_de_intervalos", alto = 8)

# 04 Ancho de intervalo
d04 <- bind_rows(cob_val |> mutate(particion = "validacion"), cob_pru |> mutate(particion = "prueba")) |> a_etiq() |>
  mutate(particion = factor(rotulo_part[particion], levels = unname(rotulo_part)))
g04 <- ggplot(d04, aes(h, ancho_medio_bs, color = modelo_et)) +
  geom_line(linewidth = 0.8) + facet_wrap(~ particion, ncol = 1) +
  scale_color_manual(values = paleta, name = NULL) + scale_x_continuous(breaks = c(1, 7, 14, 21, 30)) +
  labs(title = "Ancho medio de los intervalos de predicción según el horizonte",
       subtitle = "Un intervalo más ancho es más seguro pero menos informativo; debe leerse junto con la cobertura",
       x = "Horizonte (días hacia adelante)", y = paste0("Ancho medio del intervalo (", UNIDAD_COTIZACION, ")"),
       caption = pie_base) +
  guides(color = guide_legend(nrow = 2)) + tema_proyecto()
guardar_grafico(g04, "04_ancho_de_intervalos", alto = 8)

# 05 Pronósticos de ejemplo
origenes_ej <- c(validacion = n_ent, prueba = n_val_fin)
d05 <- bind_rows(lapply(names(origenes_ej), function(pn) {
  t <- origenes_ej[[pn]]
  ids <- c("naive", "ets", "arima")
  bind_rows(lapply(ids, function(id) {
    p <- (if (pn == "validacion") pred_val else pred_pru) |> filter(modelo == id, origen == t)
    tibble(particion = pn, modelo = id, fecha = fechas[p$objetivo], punto = p$punto, inf = p$inf, sup = p$sup)
  }))
})) |> a_etiq() |> mutate(particion = factor(rotulo_part[particion], levels = unname(rotulo_part)))
d05_real <- bind_rows(lapply(names(origenes_ej), function(pn) {
  t <- origenes_ej[[pn]]; idx <- (t - 29):(t + H_MAX)
  tibble(particion = pn, fecha = fechas[idx], real = x_all[idx], futuro = idx > t)
})) |> mutate(particion = factor(rotulo_part[particion], levels = unname(rotulo_part)))
fechas_origen <- tibble(particion = factor(rotulo_part, levels = unname(rotulo_part)), fecha = fechas[unname(origenes_ej)])
g05 <- ggplot() +
  geom_ribbon(data = filter(d05, modelo == "arima"), aes(fecha, ymin = inf, ymax = sup), fill = "#0072B2", alpha = 0.18) +
  geom_line(data = d05_real, aes(fecha, real), color = "grey15", linewidth = 1.1) +
  geom_line(data = d05, aes(fecha, punto, color = modelo_et), linewidth = 0.9, linetype = "dashed") +
  geom_vline(data = fechas_origen, aes(xintercept = fecha), color = "grey40", linetype = "dotted") +
  facet_wrap(~ particion, ncol = 1, scales = "free") +
  scale_color_manual(values = paleta[c("Naive", "ETS", "ARIMA")], name = "Pronóstico (puntual)") +
  scale_y_continuous(labels = function(x) fmt(x, 1)) +
  labs(title = paste0("Ejemplo: pronóstico a ", H_MAX, " días desde el primer origen de cada partición"),
       subtitle = envolver("Línea oscura = lo ocurrido; discontinuas = pronósticos; banda azul = intervalo del 95 % del ARIMA; línea punteada vertical = origen", 110),
       x = "Fecha", y = paste0("Punto medio del paralelo (", UNIDAD_COTIZACION, ")"),
       caption = paste0(envolver("Es un solo origen: sirve para entender el método, no para juzgar el desempeño (eso lo hacen las métricas con todos los orígenes)."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g05, "05_pronosticos_de_ejemplo", alto = 8)

# 06 Errores a un día
d06 <- bind_rows(pred_val |> mutate(particion = "validacion"), pred_pru |> mutate(particion = "prueba")) |>
  filter(h == 1) |> a_etiq() |> mutate(particion = factor(rotulo_part[particion], levels = unname(rotulo_part)))
lim06 <- quantile(d06$error, c(0.005, 0.995));
g06 <- ggplot(d06, aes(forcats::fct_rev(modelo_et), error, fill = modelo_et)) +
  geom_hline(yintercept = 0, color = "grey35") +
  geom_boxplot(outlier.alpha = 0.35, outlier.size = 1) + coord_flip(ylim = lim06) +
  facet_wrap(~ particion, ncol = 1) +
  scale_fill_manual(values = paleta, guide = "none") +
  labs(title = "Errores de pronóstico a un día (real − pronóstico)",
       subtitle = envolver("Caja = 50 % central; línea = mediana; puntos = días fuera de 1,5 veces el rango de la caja. Cerca de 0 y estrecho = mejor", 110),
       x = NULL, y = paste0("Error (", UNIDAD_COTIZACION, ")"),
       caption = paste0(envolver("El eje se recorta en los percentiles 0,5 y 99,5 de los errores para que se vea la caja; hay algunos errores mayores fuera del recuadro."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g06, "06_errores_a_un_dia", alto = 8)

# 07 Validación vs prueba
d07 <- comparacion |> select(modelo, etiqueta, Validación = puntaje_validacion, Prueba = puntaje_prueba) |>
  pivot_longer(c(Validación, Prueba), names_to = "particion", values_to = "puntaje") |> filter(modelo != "naive") |>
  mutate(etiqueta = factor(etiqueta, levels = rev(etiquetas_orden)))
g07 <- ggplot(d07, aes(puntaje, etiqueta)) +
  geom_vline(xintercept = 1, linetype = "dashed", color = "grey30") +
  geom_line(aes(group = etiqueta), color = "grey60", linewidth = 1) +
  geom_point(aes(color = particion), size = 3.4) +
  scale_color_manual(values = c("Validación" = "#1B4F72", "Prueba" = "#C0392B"), name = NULL) +
  scale_x_continuous(trans = "log2", breaks = c(0.9, 1, 1.25, 1.5, 1.75), labels = function(x) paste0(fmt(x, 2), "×")) +
  labs(title = "Puntaje de cada modelo en validación y en prueba (media geométrica del RMSE relativo al Naive)",
       subtitle = envolver("1× = igual que el Naive; a la izquierda = mejor que el Naive. Si los dos puntos están a un mismo lado, el resultado se confirma", 110),
       x = "Puntaje (escala logarítmica)", y = NULL,
       caption = paste0(envolver(paste0("El Naive vale 1× por definición y no se muestra. Los puntajes usan los horizontes: ", paste(HORIZONTES_EVALUACION, collapse = ", "), " días.")), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g07, "07_validacion_frente_a_prueba", alto = 6.5)


# =============================================================================
# 9. PRUEBAS DE FUNCIONAMIENTO
# =============================================================================
message("\n[9/10] Pruebas de funcionamiento")
md5_serie_final   <- unname(tools::md5sum(ruta_serie))
md5_modelos_final <- unname(tools::md5sum(ruta_modelos))
n_mod <- length(modelos)
filas_esperadas <- function(ini, fin, H) sum(pmin(H, fin - (ini:(fin - 1)))) * n_mod
nv <- pred_val |> filter(modelo == "naive", h == 1); nm <- met_val |> filter(modelo == "naive", h == 1)
sn_h <- 9; sn <- pred_val |> filter(modelo == "naive_estacional", h == sn_h)
ma7 <- pred_val |> filter(modelo == "media_movil_7", h == 1)
cob_h7 <- cob_val_det |> filter(modelo == "arima", h == 7)
arima_o1 <- pred_val |> filter(modelo == "arima", origen == n_ent, h == 1)
ref_arima_o1 <- forecast::forecast(modelos$arima$ajuste, h = 1, level = NIVEL_CONFIANZA * 100)$mean[1]
ref_ets_o1 <- forecast::forecast(modelos$ets$ajuste, h = 1, level = NIVEL_CONFIANZA * 100)$mean[1]
ets_o1 <- pred_val |> filter(modelo == "ets", origen == n_ent, h == 1)
n_ok_dm <- function(d) all(is.na(d$p_valor) | (d$p_valor >= 0 & d$p_valor <= 1))
graficos_esperados <- 7

pruebas <- tribble(
  ~prueba, ~resultado,
  "serie_temporal.csv y los modelos de la v0.5.0 NO fueron modificados por este script (MD5 igual al inicial)", identical(md5_serie_inicial, md5_serie_final) && identical(md5_modelos_inicial, md5_modelos_final),
  "Las tres particiones suman el total de días y están en orden cronológico", (n_ent + n_val + n_pru) == n_dias && !is.unsorted(fechas),
  "Los modelos guardados se ajustaron con exactamente los días de entrenamiento", isTRUE(all.equal(as.numeric(modelos$arima$ajuste$x), x_ent)) && length(modelos$naive$y) == n_ent,
  "Validación: todo origen es de la validación (o su frontera) y todo objetivo cae dentro de la validación", min(pred_val$origen) == n_ent && max(pred_val$objetivo) == n_val_fin && all(pred_val$objetivo > pred_val$origen) && max(pred_val$origen) < n_val_fin,
  "Prueba: ningún origen ni objetivo cae antes de la prueba y todos los objetivos están dentro de ella", min(pred_pru$origen) == n_val_fin && min(pred_pru$objetivo) > n_val_fin && max(pred_pru$objetivo) == n_dias,
  "Cantidad de pronósticos esperada por partición (todos los modelos, todos los orígenes y horizontes)", nrow(pred_val) == filas_esperadas(n_ent, n_val_fin, H_MAX) && nrow(pred_pru) == filas_esperadas(n_val_fin, n_dias, H_MAX),
  "Cada modelo tiene la misma cantidad de orígenes en cada horizonte (comparación justa)", all(table(pred_val$modelo, pred_val$h)[, "7"] == n_val - 7 + 1) && all(table(pred_pru$modelo, pred_pru$h)[, "30"] == n_pru - 30 + 1),
  "El 'real' de cada pronóstico coincide con la serie observada en la fecha objetivo", all(pred_val$real == x_all[pred_val$objetivo]) && all(pred_pru$real == x_all[pred_pru$objetivo]),
  "Naive: el pronóstico a cualquier horizonte es el último valor conocido en el origen", all(pred_val$punto[pred_val$modelo == "naive"] == x_all[pred_val$origen[pred_val$modelo == "naive"]]),
  "Naive estacional: el pronóstico repite el valor del mismo día de la semana más reciente conocido", all(abs(sn$punto - x_all[sn$origen + sn_h - PERIODO_ESTACIONAL * ceiling(sn_h / PERIODO_ESTACIONAL)]) < 1e-12),
  "Media móvil de 7 días: el pronóstico es el promedio de los últimos 7 días conocidos en el origen", all(abs(ma7$punto - vapply(ma7$origen, function(t) mean(x_all[(t - 6):t]), numeric(1))) < 1e-12),
  "RMSE del Naive a 1 día en validación coincide con la fórmula calculada a mano", abs(nm$RMSE - sqrt(mean((x_all[(n_ent + 1):n_val_fin] - x_all[n_ent:(n_val_fin - 1)])^2))) < 1e-9,
  "MASE del Naive a 1 día = MAE / error medio absoluto del Naive en el entrenamiento", abs(nm$MASE - mean(abs(x_all[(n_ent + 1):n_val_fin] - x_all[n_ent:(n_val_fin - 1)])) / mean(abs(diff(x_ent)))) < 1e-9,
  "RMSE al cuadrado = MSE, MAE <= RMSE y MASE y sMAPE no son negativos", all(abs(met_val$RMSE^2 - met_val$MSE) < 1e-9) && all(met_val$MAE <= met_val$RMSE + 1e-12) && all(met_val$MASE >= 0 & met_val$sMAPE_pct >= 0) && all(met_pru$MAE <= met_pru$RMSE + 1e-12),
  "El RMSE relativo del Naive vale 1 en todos los horizontes", all(abs(met_val$RMSE_relativo_naive[met_val$modelo == "naive"] - 1) < 1e-12) && all(abs(met_pru$RMSE_relativo_naive[met_pru$modelo == "naive"] - 1) < 1e-12),
  "Diebold-Mariano: p-valores entre 0 y 1 y hay una fila por modelo (sin Naive) y horizonte clave", n_ok_dm(dm_val) && n_ok_dm(dm_pru) && nrow(dm_val) == (n_mod - 1) * length(HORIZONTES_EVALUACION) && all(dm_val$resultado != "No calculable") && all(dm_pru$resultado != "No calculable"),
  "Los intervalos son coherentes: límite inferior <= pronóstico <= límite superior en todos los pronósticos", all(pred_val$inf <= pred_val$punto + 1e-9 & pred_val$punto <= pred_val$sup + 1e-9) && all(pred_pru$inf <= pred_pru$punto + 1e-9 & pred_pru$punto <= pred_pru$sup + 1e-9),
  "No hay valores ausentes ni infinitos en los pronósticos", !anyNA(pred_val[, c("punto", "inf", "sup", "error")]) && !anyNA(pred_pru[, c("punto", "inf", "sup", "error")]) && all(is.finite(pred_val$punto)) && all(is.finite(pred_pru$punto)),
  "Cobertura: entre 0 y 1 y coincide con un conteo manual (ARIMA, 7 días, validación)", all(cob_val$cobertura >= 0 & cob_val$cobertura <= 1) && abs(filter(cob_val, modelo == "arima", h == 7)$cobertura - mean(cob_h7$real >= cob_h7$inf & cob_h7$real <= cob_h7$sup)) < 1e-12,
  "Primer origen de validación: el ARIMA y el ETS pronostican igual que el modelo guardado en la v0.5.0", abs(arima_o1$punto - ref_arima_o1) < 1e-8 && abs(ets_o1$punto - ref_ets_o1) < 1e-6,
  "Reajuste para la prueba: cada modelo usó exactamente entrenamiento + validación y conserva su especificación", all(vapply(modelos_prueba, function(m) is.null(m$n_usado) || m$n_usado == n_val_fin, logical(1))) &&
    identical(modelos_prueba$arima$ajuste$arma[c(1, 2, 6)], modelos$arima$ajuste$arma[c(1, 2, 6)]) && identical(modelos_prueba$sarima$ajuste$arma[c(3, 4, 5)], modelos$sarima$ajuste$arma[c(3, 4, 5)]) &&
    identical(modelos_prueba$ets$ajuste$components, modelos$ets$ajuste$components) && identical(modelos_prueba$ets_log$ajuste$components, modelos$ets_log$ajuste$components),
  "Selección: el seleccionado tiene el menor puntaje y el recomendado cumple la regla declarada", modelo_seleccionado == sel$modelo[which.min(sel$puntaje)] && sel$modelo[1] == modelo_seleccionado &&
    (modelo_recomendado == "naive" || (mejora_respaldada && modelo_recomendado == modelo_seleccionado)) && sum(sel$recomendado) == 1,
  "El puntaje del Naive vale 1 y todos los modelos tienen puntaje positivo", abs(sel$puntaje[sel$modelo == "naive"] - 1) < 1e-12 && all(sel$puntaje > 0) && nrow(sel) == n_mod,
  "El puntaje recalculado a mano para un modelo coincide con la tabla", abs(sel$puntaje[sel$modelo == "arima"] - exp(mean(log(vapply(HORIZONTES_EVALUACION, function(hh) filter(met_val, modelo == "arima", h == hh)$RMSE / filter(met_val, modelo == "naive", h == hh)$RMSE, numeric(1)))))) < 1e-9,
  "La tabla de detalle tiene un pronóstico por modelo, origen y horizonte clave de ambas particiones", nrow(detalle) == sum(pred_val$h %in% HORIZONTES_EVALUACION) + sum(pred_pru$h %in% HORIZONTES_EVALUACION),
  "Los horizontes clave están dentro del rango 1 a HORIZONTE_PRONOSTICO", all(HORIZONTES_EVALUACION >= 1 & HORIZONTES_EVALUACION <= H_MAX),
  "Se generaron los 7 gráficos y existen en disco", length(.graficos_guardados) == graficos_esperados && all(file.exists(.graficos_guardados)),
  "Los encabezados de la serie diaria están en español", all(c("fecha", "oficial_venta", "paralelo_punto_medio") %in% names(serie_completa)),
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
# 10. RESUMEN FINAL
# =============================================================================
duracion <- round(as.numeric(difftime(Sys.time(), inicio_ejecucion, units = "secs")), 1)
message("\n[10/10] Cierre")
message("\n==================== RESUMEN DE LA EVALUACIÓN v", VERSION_SCRIPT, " ====================")
message("Validación (", n_val, " días) y prueba (", n_pru, " días), origen móvil, horizontes clave: ", paste(HORIZONTES_EVALUACION, collapse = ", "))
message("Puntaje en validación (RMSE relativo al Naive; menor = mejor):")
for (i in seq_len(nrow(sel))) message("  ", formatC(sel$etiqueta[i], width = -22), fmt(sel$puntaje[i], 3),
                                      ifelse(sel$modelo[i] == modelo_seleccionado, "  <- mejor", ""))
message("Mejora respaldada estadísticamente: ", ifelse(mejora_respaldada, "sí", "no"), " | modelo recomendado: ", etiqueta_modelo[modelo_recomendado])
message("En la prueba, el mejor puntaje fue de: ", etiqueta_modelo[comparacion$modelo[which.min(comparacion$puntaje_prueba)]],
        " (", fmt(min(comparacion$puntaje_prueba), 3), ")")
message("Pruebas de funcionamiento: ", sum(pruebas$resultado), " de ", nrow(pruebas), " correctas")
message("Tiempo de ejecución: ", duracion, " segundos.")
message("=====================================================================")
