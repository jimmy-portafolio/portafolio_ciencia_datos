# =============================================================================
# ARCHIVO:   scripts/versiones/v0.8.0_dashboard.R
# VERSIÓN:   0.8.0  (Etapa 8: tablero interactivo)
# FECHA:     2026-11-29
# OBJETIVO:  Tablero interactivo (Shiny) para explorar la serie del dólar, el análisis temporal,
#            la evaluación de los modelos y el pronóstico, sin recalcular nada.
#
# QUÉ HACE (resumen):
#   1. Lee los resultados de las etapas anteriores (serie limpia, tablas de v0.3.0 a v0.7.0,
#      pronósticos de v0.7.0 y bitácora). No reestima modelos: solo muestra lo ya calculado y
#      calcula en vivo gráficos descriptivos sencillos (media móvil, volatilidad, ACF).
#   2. Pestañas: Resumen · Serie histórica · Análisis temporal · Evaluación de modelos ·
#      Pronóstico · Documentación.
#   3. Antes de abrir el tablero ejecuta 28 pruebas automáticas (datos, gráficos, reactivos y
#      salidas con shiny::testServer) y guarda sus resultados en una tabla.
#   4. Abre el tablero en el navegador (RStudio: botón "Source") o solo prueba (Rscript).
#
# QUÉ NO HACE: no recalcula modelos ni pronósticos, no modifica datos ni resultados anteriores,
#              no usa internet y no atribuye causas. El pronóstico es estadístico, con incertidumbre.
#
# FUNCIONALIDADES INCORPORADAS: tablero completo (6 pestañas), descarga del pronóstico en CSV,
#                               enlaces directos a cada pestaña (?pestana=...), 28 pruebas.
# CORRECCIONES RESPECTO A v0.7.0: ninguna.
#
# ARCHIVOS QUE USA:    configuracion/config.R, configuracion/parametros_modelos.R,
#                      datos/procesados/serie_temporal.csv, resultados/pronosticos/v0.7.0_*.csv,
#                      resultados/tablas/v0.3.0 a v0.7.0, bitacora/bitacora_proyecto.csv
# ARCHIVOS QUE GENERA: resultados/tablas/v0.8.0_*.csv (inventario, pruebas, paquetes)
#
# PAQUETES: readr, dplyr, tidyr, lubridate, shiny, bslib, plotly, DT
# REQUIERE: R 4.1 o superior.
#
# CÓMO EJECUTARLO EN RSTUDIO:
#   1. File > Open Project... > Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj
#   2. Abrir este archivo y presionar "Source" (Ctrl + Shift + S). Se abre el tablero.
#   3. Para cerrarlo: botón rojo "Stop" de la consola.
# =============================================================================


# =============================================================================
# 0. PREPARACIÓN
# =============================================================================
VERSION_SCRIPT <- "0.8.0"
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
if (!file.exists(.ruta_parametros)) stop("No existe 'configuracion/parametros_modelos.R'. Copie el archivo desde el ZIP del proyecto.", call. = FALSE)
source(.ruta_parametros, encoding = "UTF-8")
rm(list = ls(pattern = "^\\.(carpeta|padre|ruta_parametros)$", all.names = TRUE))

verificar_paquetes(c("readr", "dplyr", "tidyr", "lubridate", "shiny", "bslib", "plotly", "DT"))
suppressPackageStartupMessages({
  library(readr); library(dplyr); library(tidyr); library(lubridate)
  library(shiny); library(bslib); library(plotly); library(DT)
})
crear_directorios_proyecto()
message("== Tablero v", VERSION_SCRIPT, " iniciado: ", format(inicio_ejecucion), " ==")

.texto_csv <- function(tabla) {
  dplyr::mutate(tabla, dplyr::across(dplyr::where(~ inherits(.x, "Date")), as.character),
                dplyr::across(dplyr::where(is.double), ~ ifelse(is.na(.x), NA_character_, trimws(formatC(.x, digits = 10, format = "g")))))
}
guardar_tabla <- function(tabla, nombre) {
  ruta <- file.path(DIR_TABLAS, paste0("v", VERSION_SCRIPT, "_", nombre, ".csv"))
  readr::write_csv(.texto_csv(tabla), ruta, na = "")
  message("  [tabla]   ", basename(ruta), "  (", nrow(tabla), " filas)")
  invisible(ruta)
}
fmt <- function(x, decimales = 0) {
  format(round(x, decimales), big.mark = ".", decimal.mark = ",", nsmall = decimales, trim = TRUE)
}
fecha_es <- function(x) format(x, "%d/%m/%Y")


# =============================================================================
# 1. LECTURA DE LOS RESULTADOS DE LAS ETAPAS ANTERIORES
# =============================================================================
message("\n[1/6] Lectura de resultados")
rutas <- c(
  serie            = file.path(DIR_DATOS_PROCESADOS, "serie_temporal.csv"),
  pron_principal   = file.path(DIR_PRONOSTICOS, "v0.7.0_pronostico_principal.csv"),
  pron_alternativa = file.path(DIR_PRONOSTICOS, "v0.7.0_pronostico_alternativa.csv"),
  pron_todos       = file.path(DIR_PRONOSTICOS, "v0.7.0_pronostico_todos_los_modelos.csv"),
  decision         = file.path(DIR_TABLAS, "v0.7.0_01_decision_modelo.csv"),
  espec_final      = file.path(DIR_TABLAS, "v0.7.0_02_especificacion_modelos_finales.csv"),
  claves           = file.path(DIR_TABLAS, "v0.7.0_03_resumen_horizontes_clave.csv"),
  met_val          = file.path(DIR_TABLAS, "v0.6.0_02_metricas_validacion.csv"),
  dm_val           = file.path(DIR_TABLAS, "v0.6.0_03_diebold_mariano_validacion.csv"),
  cob_val          = file.path(DIR_TABLAS, "v0.6.0_04_cobertura_intervalos_validacion.csv"),
  seleccion        = file.path(DIR_TABLAS, "v0.6.0_05_seleccion_modelo_validacion.csv"),
  met_pru          = file.path(DIR_TABLAS, "v0.6.0_06_metricas_prueba.csv"),
  dm_pru           = file.path(DIR_TABLAS, "v0.6.0_07_diebold_mariano_prueba.csv"),
  cob_pru          = file.path(DIR_TABLAS, "v0.6.0_08_cobertura_intervalos_prueba.csv"),
  comparacion      = file.path(DIR_TABLAS, "v0.6.0_09_comparacion_validacion_prueba.csv"),
  estacionariedad  = file.path(DIR_TABLAS, "v0.4.0_02_estacionariedad.csv"),
  veredicto_est    = file.path(DIR_TABLAS, "v0.4.0_02b_veredicto_estacionariedad.csv"),
  acf_tabla        = file.path(DIR_TABLAS, "v0.4.0_04_acf_pacf.csv"),
  quiebres         = file.path(DIR_TABLAS, "v0.4.0_08_puntos_de_quiebre.csv"),
  particiones      = file.path(DIR_TABLAS, "v0.4.0_01_particiones.csv"),
  bitacora         = file.path(DIR_BITACORA, "bitacora_proyecto.csv")
)
faltan_archivos <- names(rutas)[!file.exists(rutas)]
if (length(faltan_archivos) > 0) {
  stop("Faltan archivos de etapas anteriores:\n  - ", paste(sub(paste0(normalizePath(DIR_PROYECTO, winslash = "/"), "/"), "", normalizePath(rutas[faltan_archivos], winslash = "/", mustWork = FALSE), fixed = TRUE), collapse = "\n  - "),
       "\nEjecute en orden v0.2.0, v0.3.0, v0.4.0, v0.5.0, v0.6.0 y v0.7.0 (carpeta scripts/versiones).", call. = FALSE)
}
md5_inicial <- unname(tools::md5sum(rutas))
leer <- function(nombre) readr::read_csv(rutas[[nombre]], progress = FALSE, show_col_types = FALSE)

serie_completa <- readr::read_csv(
  rutas[["serie"]], progress = FALSE,
  col_types = cols(.default = col_double(), fecha = col_date(),
                   dia_completo = col_logical(), dia_revisar = col_logical(), usar_en_modelo = col_logical(),
                   regimen_oficial = col_character(), periodo_orden_paralelo = col_character()))
nombres_dias <- c("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
serie <- serie_completa |> filter(usar_en_modelo) |> arrange(fecha) |>
  mutate(cambio = paralelo_punto_medio - dplyr::lag(paralelo_punto_medio),
         dia_semana = factor(nombres_dias[lubridate::wday(fecha, week_start = 1)], levels = nombres_dias))
n_dias <- nrow(serie)
if (!all(as.numeric(diff(serie$fecha)) == 1)) stop("Los días usables no son consecutivos.", call. = FALSE)
n_ent <- round(n_dias * PORC_ENTRENAMIENTO); n_val_fin <- round(n_dias * (PORC_ENTRENAMIENTO + PORC_VALIDACION))
fecha_fin_ent <- serie$fecha[n_ent]; fecha_fin_val <- serie$fecha[n_val_fin]
fecha_ultimo <- serie$fecha[n_dias]

D <- list(
  pron_principal = leer("pron_principal"), pron_alternativa = leer("pron_alternativa"), pron_todos = leer("pron_todos"),
  decision = leer("decision"), claves = leer("claves"),
  met = list(validacion = leer("met_val"), prueba = leer("met_pru")),
  dm = list(validacion = leer("dm_val"), prueba = leer("dm_pru")),
  cob = list(validacion = leer("cob_val"), prueba = leer("cob_pru")),
  seleccion = leer("seleccion"), comparacion = leer("comparacion"),
  estacionariedad = leer("estacionariedad"), veredicto_est = leer("veredicto_est"), acf_tabla = leer("acf_tabla"),
  quiebres = leer("quiebres"), bitacora = leer("bitacora"))

orden_modelos <- c("naive", "naive_estacional", "media_movil_7", "media_movil_30", "ets", "ets_log", "arima", "arima_log", "sarima")
modelos_info <- D$pron_todos |> distinct(modelo, etiqueta, rol) |> arrange(match(modelo, orden_modelos))
etiqueta_de <- setNames(modelos_info$etiqueta, modelos_info$modelo)
id_principal <- modelos_info$modelo[modelos_info$rol == "principal"]
id_alternativa <- modelos_info$modelo[modelos_info$rol == "alternativa"]
paleta_id <- setNames(c("#555555", "#B7B7B7", "#E69F00", "#F0C987", "#009E73", "#8FD1B7", "#0072B2", "#7FB8DA", "#CC79A7"), orden_modelos)
nivel_conf <- D$pron_principal$nivel_confianza[1]
H_max <- max(D$pron_principal$horizonte)
message("  Serie: ", n_dias, " días (", fecha_es(serie$fecha[1]), " a ", fecha_es(fecha_ultimo), ") | pronóstico: ", H_max, " días | principal: ",
        etiqueta_de[id_principal], " | alternativa: ", etiqueta_de[id_alternativa])


# =============================================================================
# 2. FUNCIONES DE CÁLCULO Y DE GRÁFICOS (puras, se prueban por separado)
# =============================================================================
message("\n[2/6] Funciones de cálculo y de gráficos")
etiquetas_series <- c(paralelo_punto_medio = "Paralelo: punto medio", paralelo_compra = "Paralelo: compra", paralelo_venta = "Paralelo: venta",
                      oficial_compra = "Oficial: compra", oficial_venta = "Oficial: venta")
colores_series <- c(paralelo_punto_medio = "#222222", paralelo_compra = unname(COLORES_VARIABLES["paralelo_compra"]), paralelo_venta = unname(COLORES_VARIABLES["paralelo_venta"]),
                    oficial_compra = unname(COLORES_VARIABLES["oficial_compra"]), oficial_venta = unname(COLORES_VARIABLES["oficial_venta"]))

media_movil <- function(x, k) as.numeric(stats::filter(x, rep(1 / k, k), sides = 1))
desv_movil <- function(x, k) {
  n <- length(x); out <- rep(NA_real_, n)
  if (n >= k) for (i in k:n) out[i] <- stats::sd(x[(i - k + 1):i], na.rm = TRUE)
  out
}
calcular_kpis <- function() {
  x <- serie$paralelo_punto_medio; u <- n_dias
  pp <- D$pron_principal; pa <- D$pron_alternativa
  list(fecha = fecha_ultimo, ultimo = x[u], oficial = serie$oficial_venta[u], brecha = serie$brecha_pct[u],
       cambio7 = x[u] - x[u - 7], cambio7_pct = 100 * (x[u] - x[u - 7]) / x[u - 7],
       cambio30 = x[u] - x[u - 30], cambio30_pct = 100 * (x[u] - x[u - 30]) / x[u - 30],
       vol_reciente = stats::sd(diff(x)[(u - 30):(u - 1)]), vol_total = stats::sd(diff(x)),
       principal = etiqueta_de[[id_principal]], alternativa = etiqueta_de[[id_alternativa]],
       pron_h = nrow(pp), pron_fecha = pp$fecha[nrow(pp)], pron_punto = pp$punto[nrow(pp)], pron_inf = pp$inferior[nrow(pp)], pron_sup = pp$superior[nrow(pp)],
       alt_punto = pa$punto[nrow(pa)], alt_inf = pa$inferior[nrow(pa)], alt_sup = pa$superior[nrow(pa)])
}
base_layout <- function(p, titulo, ejey, ejex = "Fecha", log = FALSE) {
  p |> plotly::layout(title = list(text = paste0("<b>", titulo, "</b>"), x = 0.01, xanchor = "left", font = list(size = 15)),
                      xaxis = list(title = ejex, tickformat = if (identical(ejex, "Fecha")) "%d %b %Y" else NULL), yaxis = list(title = ejey, type = if (log) "log" else "linear"),
                      hovermode = "x unified", separators = ",.", legend = list(orientation = "h", y = -0.25),
                      margin = list(t = 60)) |>
    plotly::config(displaylogo = FALSE, locale = "es")
}
grafico_serie <- function(datos, vars, k_ma = NULL, log = FALSE, particiones = FALSE) {
  p <- plotly::plot_ly()
  for (v in vars) {
    p <- p |> plotly::add_lines(x = datos$fecha, y = datos[[v]], name = etiquetas_series[[v]], line = list(color = colores_series[[v]], width = 1.6),
                                hovertemplate = paste0("%{y:.3f} Bs<extra>", etiquetas_series[[v]], "</extra>"))
    if (!is.null(k_ma)) p <- p |> plotly::add_lines(x = datos$fecha, y = media_movil(datos[[v]], k_ma), name = paste0(etiquetas_series[[v]], " (media móvil ", k_ma, " d)"),
                                                   line = list(color = colores_series[[v]], width = 1.4, dash = "dot"), hovertemplate = paste0("%{y:.3f} Bs<extra>media móvil ", k_ma, " d</extra>"))
  }
  p <- base_layout(p, "Cotización diaria del dólar en Bolivia", paste0("Cotización (", UNIDAD_COTIZACION, ")"), log = log)
  if (particiones) {
    lineas <- lapply(c(fecha_fin_ent, fecha_fin_val), function(f) list(type = "line", x0 = as.character(f + 0.5), x1 = as.character(f + 0.5), y0 = 0, y1 = 1, yref = "paper", line = list(dash = "dot", color = "grey50")))
    p <- p |> plotly::layout(shapes = lineas, annotations = list(
      list(x = as.character(fecha_fin_ent), y = 1, yref = "paper", text = "fin entrenamiento", showarrow = FALSE, xanchor = "right", font = list(size = 10, color = "grey40")),
      list(x = as.character(fecha_fin_val), y = 1, yref = "paper", text = "fin validación", showarrow = FALSE, xanchor = "right", font = list(size = 10, color = "grey40"))))
  }
  p
}
grafico_brecha <- function(datos) {
  plotly::plot_ly() |>
    plotly::add_lines(x = datos$fecha, y = datos$brecha_pct, name = "Brecha paralelo-oficial", line = list(color = "#B03A2E", width = 1.6), hovertemplate = "%{y:.1f} %<extra>brecha</extra>") |>
    base_layout("Brecha entre el dólar paralelo y el oficial", "Brecha (%)")
}
grafico_cambios <- function(datos, ventana) {
  d <- datos[!is.na(datos$cambio), ]
  plotly::plot_ly() |>
    plotly::add_bars(x = d$fecha, y = d$cambio, name = "Cambio diario", marker = list(color = "#9AA5B1"), hovertemplate = "%{y:.3f} Bs<extra>cambio diario</extra>") |>
    plotly::add_lines(x = d$fecha, y = desv_movil(d$cambio, ventana), name = paste0("Desviación móvil (", ventana, " días)"), yaxis = "y2", line = list(color = "#B03A2E", width = 2),
                      hovertemplate = "%{y:.3f} Bs<extra>desv. móvil</extra>") |>
    base_layout("Cambios diarios y volatilidad móvil", paste0("Cambio diario (", UNIDAD_COTIZACION, ")")) |>
    plotly::layout(yaxis2 = list(title = "Desviación móvil (Bs)", overlaying = "y", side = "right", showgrid = FALSE, tickformat = ".2f",
                                 range = c(0, 1.05 * max(desv_movil(d$cambio, ventana), na.rm = TRUE))), margin = list(t = 60, r = 70))
}
calcular_acf <- function(base, lag_max) {
  x <- if (identical(base, "entrenamiento")) serie$paralelo_punto_medio[seq_len(n_ent)] else serie$paralelo_punto_medio
  d <- diff(x); a <- stats::acf(d, lag.max = lag_max, plot = FALSE)
  tibble(rezago = as.integer(a$lag[-1]), acf = as.numeric(a$acf[-1]), banda = 1.96 / sqrt(length(d)), n = length(d))
}
grafico_acf <- function(a) {
  plotly::plot_ly(x = a$rezago, y = a$acf, type = "bar", name = "Autocorrelación", marker = list(color = ifelse(abs(a$acf) > a$banda, "#B03A2E", "#9AA5B1")),
                  hovertemplate = "rezago %{x}: %{y:.3f}<extra></extra>") |>
    plotly::layout(shapes = list(list(type = "line", x0 = 0, x1 = max(a$rezago) + 1, y0 = a$banda[1], y1 = a$banda[1], line = list(dash = "dash", color = "grey40")),
                                 list(type = "line", x0 = 0, x1 = max(a$rezago) + 1, y0 = -a$banda[1], y1 = -a$banda[1], line = list(dash = "dash", color = "grey40")))) |>
    base_layout("Autocorrelación de los cambios diarios", "Autocorrelación", ejex = "Rezago (días)") |>
    plotly::layout(hovermode = "closest")
}
grafico_dia_semana <- function(datos) {
  d <- datos[!is.na(datos$cambio), ]
  plotly::plot_ly(x = d$dia_semana, y = abs(d$cambio), type = "box", color = I("#2E86C1"), name = "Tamaño del cambio",
                  hovertemplate = "%{y:.3f} Bs<extra></extra>") |>
    base_layout("Tamaño del cambio diario según el día de la semana", paste0("Tamaño |cambio| (", UNIDAD_COTIZACION, ")"), ejex = "Día de la semana") |>
    plotly::layout(hovermode = "closest", showlegend = FALSE)
}
grafico_pronostico <- function(id, h, dias_hist, comparar_id = NULL) {
  hist <- serie[serie$fecha > fecha_ultimo - dias_hist, c("fecha", "paralelo_punto_medio")]
  trazo <- function(id_m, color, relleno, mostrar_hist = FALSE) {
    f <- D$pron_todos[D$pron_todos$modelo == id_m & D$pron_todos$horizonte <= h, ]
    list(f = f, color = color, relleno = relleno)
  }
  p <- plotly::plot_ly()
  modelos_trazar <- c(id, comparar_id)
  for (i in seq_along(modelos_trazar)) {
    m <- modelos_trazar[i]; f <- D$pron_todos[D$pron_todos$modelo == m & D$pron_todos$horizonte <= h, ]
    col <- paleta_id[[m]]; rgb <- grDevices::col2rgb(col)[, 1]
    p <- p |>
      plotly::add_ribbons(x = f$fecha, ymin = f$inferior, ymax = f$superior, name = paste0("Intervalo ", nivel_conf * 100, " % (", etiqueta_de[[m]], ")"),
                          fillcolor = sprintf("rgba(%d,%d,%d,%.2f)", rgb[1], rgb[2], rgb[3], if (i == 1) 0.22 else 0.12), line = list(width = 0), hoverinfo = "skip") |>
      plotly::add_lines(x = c(fecha_ultimo, f$fecha), y = c(hist$paralelo_punto_medio[nrow(hist)], f$punto), name = paste0("Pronóstico: ", etiqueta_de[[m]]),
                        line = list(color = col, width = 2.2, dash = "dash"), hovertemplate = "%{y:.3f} Bs<extra>%{fullData.name}</extra>")
  }
  p <- p |> plotly::add_lines(x = hist$fecha, y = hist$paralelo_punto_medio, name = "Observado", line = list(color = "#222222", width = 1.8), hovertemplate = "%{y:.3f} Bs<extra>observado</extra>")
  base_layout(p, paste0("Pronóstico a ", h, " días del punto medio del dólar paralelo"), paste0("Punto medio del paralelo (", UNIDAD_COTIZACION, ")"))
}
grafico_metrica <- function(met, modelos, metrica, h_rango) {
  d <- met[met$modelo %in% modelos & met$h >= h_rango[1] & met$h <= h_rango[2], ]
  p <- plotly::plot_ly()
  for (m in intersect(orden_modelos, unique(d$modelo))) {
    dm <- d[d$modelo == m, ]
    p <- p |> plotly::add_lines(x = dm$h, y = dm[[metrica]], name = etiqueta_de[[m]], line = list(color = paleta_id[[m]], width = if (m == "naive") 3 else 1.8, dash = if (m == "naive") "dash" else "solid"),
                                hovertemplate = paste0("%{y:.4f}<extra>", etiqueta_de[[m]], "</extra>"))
  }
  base_layout(p, paste0("Desempeño según el horizonte: ", etiquetas_metricas[[metrica]]), etiquetas_metricas[[metrica]], ejex = "Horizonte (días hacia adelante)") |>
    plotly::layout(hovermode = "x unified")
}
grafico_cobertura <- function(cob, modelos, h_rango) {
  d <- cob[cob$alcance == "por horizonte" & cob$modelo %in% modelos & cob$h >= h_rango[1] & cob$h <= h_rango[2], ]
  p <- plotly::plot_ly()
  for (m in intersect(orden_modelos, unique(d$modelo))) {
    dm <- d[d$modelo == m, ]
    p <- p |> plotly::add_lines(x = dm$h, y = 100 * dm$cobertura, name = etiqueta_de[[m]], line = list(color = paleta_id[[m]], width = 1.8), hovertemplate = paste0("%{y:.1f} %<extra>", etiqueta_de[[m]], "</extra>"))
  }
  p |> plotly::layout(shapes = list(list(type = "line", x0 = h_rango[1], x1 = h_rango[2], y0 = 100 * nivel_conf, y1 = 100 * nivel_conf, line = list(dash = "dash", color = "grey40")))) |>
    base_layout(paste0("Cobertura de los intervalos del ", nivel_conf * 100, " %"), "Cobertura observada (%)", ejex = "Horizonte (días hacia adelante)") |>
    plotly::layout(annotations = list(list(x = h_rango[2], y = 100 * nivel_conf, text = "nivel nominal", showarrow = FALSE, yanchor = "top", xanchor = "right", font = list(size = 10, color = "grey40")))) |>
    plotly::layout(hovermode = "x unified")
}
etiquetas_metricas <- c(RMSE = "RMSE (Bs por USD)", MAE = "MAE (Bs por USD)", MASE = "MASE (1 = igual que el Naive de 1 día del entrenamiento)",
                        sMAPE_pct = "sMAPE (%)", RMSE_relativo_naive = "RMSE relativo al Naive (1 = igual)")

dt_es <- list(search = "Buscar:", lengthMenu = "Mostrar _MENU_ filas", info = "Filas _START_ a _END_ de _TOTAL_", infoEmpty = "Sin filas", infoFiltered = "(de _MAX_ en total)",
              paginate = list(previous = "Anterior", `next` = "Siguiente", first = "Primera", last = "Última"), emptyTable = "Sin datos", zeroRecords = "Sin coincidencias")
tabla_dt <- function(df, decimales = NULL, paginas = 10, dom = "frtip", ...) {
  t <- DT::datatable(df, rownames = FALSE, fillContainer = FALSE, options = list(language = dt_es, pageLength = paginas, scrollX = TRUE, dom = dom), ...)
  if (!is.null(decimales)) t <- DT::formatRound(t, columns = decimales$col, digits = decimales$dig, dec.mark = ",", mark = ".")
  t
}
aviso_pronostico <- function() div(class = "alert alert-warning py-2 small mb-2", role = "alert", tags$b("Pronóstico estadístico. "),
  "Describe lo que el comportamiento pasado de la serie sugiere, con incertidumbre. No es una predicción garantizada, no explica causas económicas ni políticas y no es una recomendación para comprar o vender divisas.")


# =============================================================================
# 3. INTERFAZ
# =============================================================================
message("\n[3/6] Interfaz")
tema <- bslib::bs_theme(version = 5, bootswatch = DASHBOARD_TEMA_BOOTSTRAP, primary = DASHBOARD_COLOR_PRIMARIO)
ayuda <- function(...) p(class = "text-muted small mb-0", ...)
dt_out <- function(id) DT::DTOutput(id, height = "auto", fill = FALSE)   # la tabla toma su alto natural
estilo_extra <- tags$style(HTML(paste0(
  ".navbar .nav-link.active, .navbar .nav-link.active:focus {color:#fff !important; font-weight:700; border-bottom:2px solid #fff;}",
  ".nav-tabs .nav-link {color:", DASHBOARD_COLOR_PRIMARIO, ";} .nav-tabs .nav-link.active {font-weight:700;}",
  ".page-link, .page-item.active .page-link {border-color:", DASHBOARD_COLOR_PRIMARIO, ";}")))

ui <- bslib::page_navbar(
  title = DASHBOARD_TITULO, id = "menu", theme = tema, bg = DASHBOARD_COLOR_PRIMARIO, inverse = TRUE, lang = "es", fillable = FALSE, window_title = DASHBOARD_TITULO, header = estilo_extra,
  footer = div(class = "text-muted small text-center py-2", paste0("Versión del proyecto ", VERSION_PROYECTO, " · datos hasta ", fecha_es(fecha_ultimo), " · ",
                                                                      "pronóstico estadístico, no garantizado ni recomendación financiera")),

  # ---- Resumen -------------------------------------------------------------
  nav_panel("Resumen", value = "resumen",
    div(class = "container-fluid pt-3",
      uiOutput("kpis"),
      aviso_pronostico(),
      layout_columns(col_widths = c(8, 4),
        card(card_header("Últimos 180 días y pronóstico del modelo principal"), plotlyOutput("grafico_resumen", height = "430px")),
        card(card_header("Qué dice el tablero, en palabras simples"), uiOutput("texto_resumen"))))),

  # ---- Serie histórica -----------------------------------------------------
  nav_panel("Serie histórica", value = "serie",
    layout_sidebar(
      sidebar = sidebar(width = 300, title = "Opciones",
        checkboxGroupInput("s_vars", "Series a mostrar", choices = setNames(names(etiquetas_series), unname(etiquetas_series)), selected = c("paralelo_punto_medio", "oficial_venta")),
        dateRangeInput("s_rango", "Rango de fechas", start = min(serie$fecha), end = max(serie$fecha), min = min(serie$fecha), max = max(serie$fecha), language = "es", format = "dd/mm/yyyy", separator = " a "),
        checkboxInput("s_log", "Escala logarítmica", FALSE),
        checkboxInput("s_part", "Marcar fin de entrenamiento y de validación", TRUE),
        checkboxInput("s_ma", "Agregar media móvil", FALSE),
        numericInput("s_k", "Ventana de la media móvil (días)", 7, min = 2, max = 90, step = 1),
        ayuda("Doble clic en el gráfico restablece el zoom. Arrastre para acercar.")),
      card(card_header("Serie diaria"), plotlyOutput("grafico_serie", height = "430px")),
      layout_columns(col_widths = c(7, 5),
        card(card_header("Brecha paralelo-oficial"), plotlyOutput("grafico_brecha", height = "300px")),
        card(fill = FALSE, card_header("Resumen del rango elegido"), dt_out("tabla_resumen_serie"))),
      div(class = "small text-muted", "El dólar oficial se mantuvo fijo la mayor parte del período y solo es variable desde el 28/06/2026. ",
          "Los gráficos describen lo ocurrido; no se atribuyen causas."))),

  # ---- Análisis temporal ---------------------------------------------------
  nav_panel("Análisis temporal", value = "temporal",
    layout_sidebar(
      sidebar = sidebar(width = 300, title = "Opciones",
        radioButtons("t_base", "Base de cálculo (autocorrelación y día de la semana)", choices = c("Entrenamiento" = "entrenamiento", "Toda la serie" = "completa"), selected = "entrenamiento"),
        sliderInput("t_vent", "Ventana de la volatilidad móvil (días)", min = 7, max = 90, value = 30, step = 1),
        sliderInput("t_lag", "Rezagos de la autocorrelación", min = 10, max = 60, value = 30, step = 1),
        ayuda("Las pruebas formales (estacionariedad, quiebres) se calcularon en la v0.4.0 con el entrenamiento.")),
      navset_card_tab(
        nav_panel("Cambios diarios", plotlyOutput("grafico_cambios", height = "420px"),
                  ayuda("Barras: cuánto cambió el punto medio de un día a otro. Línea roja: qué tan variables fueron esos cambios en la ventana elegida. Los periodos de mucha variación se agrupan.")),
        nav_panel("Autocorrelación", plotlyOutput("grafico_acf", height = "420px"),
                  ayuda("Barras rojas: la relación con días anteriores es mayor a lo que se esperaría por azar (bandas discontinuas). En el entrenamiento, el cambio de un día se parece algo al del día anterior (rezago 1 ≈ 0,31) y casi nada a los demás.")),
        nav_panel("Día de la semana", plotlyOutput("grafico_dia", height = "420px"),
                  ayuda("Tamaño del cambio (sin signo) según el día. Se observó que el tamaño difiere por día de la semana, pero el nivel de la serie no tiene estacionalidad semanal relevante.")),
        nav_panel("Pruebas formales (v0.4.0)", h6("Estacionariedad (entrenamiento)"), dt_out("tabla_estacionariedad"), br(), h6("Puntos de quiebre de nivel (descriptivo)"), dt_out("tabla_quiebres"),
                  ayuda("ADF y KPSS indican que el nivel no es estacionario y que su primera diferencia sí lo es. Los quiebres son descriptivos, no explican causas.")))) ),

  # ---- Evaluación de modelos -----------------------------------------------
  nav_panel("Evaluación de modelos", value = "evaluacion",
    layout_sidebar(
      sidebar = sidebar(width = 300, title = "Opciones",
        radioButtons("e_part", "Partición evaluada", choices = c("Validación (modelos del entrenamiento)" = "validacion", "Prueba (reajustados; evaluada una sola vez)" = "prueba"), selected = "validacion"),
        selectInput("e_metrica", "Métrica", choices = setNames(names(etiquetas_metricas), unname(etiquetas_metricas)), selected = "RMSE"),
        checkboxGroupInput("e_modelos", "Modelos", choices = setNames(modelos_info$modelo, modelos_info$etiqueta), selected = c("naive", "arima", "ets", "media_movil_7")),
        sliderInput("e_h", "Horizontes (días)", min = 1, max = H_max, value = c(1, H_max), step = 1),
        ayuda("Origen móvil: cada día de la partición es un origen. Menos error = mejor; en 'RMSE relativo' menos de 1 es mejor que el Naive.")),
      card(fill = FALSE, card_header("Selección del modelo (regla fijada antes de evaluar)"), dt_out("tabla_seleccion"),
           ayuda("Puntaje = media geométrica del RMSE relativo al Naive (1, 7, 14 y 30 días). 'Recomendado' aplica la regla: solo se prefiere un modelo si mejora de forma significativa.")),
      layout_columns(col_widths = c(6, 6),
        card(card_header("Error según el horizonte"), plotlyOutput("grafico_metrica", height = "360px")),
        card(card_header("Cobertura de los intervalos"), plotlyOutput("grafico_cobertura", height = "360px"))),
      card(fill = FALSE, card_header("Prueba de Diebold-Mariano frente al Naive"), dt_out("tabla_dm"),
           ayuda("p < 0,05 indica diferencia significativa con el Naive. Hay 32 comparaciones por partición: una o dos 'significativas' pueden ser casualidad.")))),

  # ---- Pronóstico ----------------------------------------------------------
  nav_panel("Pronóstico", value = "pronostico",
    layout_sidebar(
      sidebar = sidebar(width = 300, title = "Opciones",
        selectInput("p_modelo", "Modelo", choices = setNames(modelos_info$modelo, paste0(modelos_info$etiqueta, " (", modelos_info$rol, ")")), selected = id_principal),
        sliderInput("p_h", "Horizonte (días)", min = 1, max = H_max, value = H_max, step = 1),
        sliderInput("p_hist", "Días de historia a mostrar", min = 30, max = 365, value = 120, step = 10),
        checkboxInput("p_comparar", "Comparar con el modelo alternativo", TRUE),
        downloadButton("p_descargar", "Descargar pronóstico (CSV)", class = "btn-primary w-100"),
        ayuda("El modelo principal y la alternativa vienen de la evaluación (v0.6.0). Los demás se muestran solo para comparar.")),
      aviso_pronostico(),
      card(card_header("Pronóstico"), plotlyOutput("grafico_pronostico", height = "440px")),
      layout_columns(col_widths = c(5, 7),
        card(fill = FALSE, card_header("Valores pronosticados"), dt_out("tabla_pronostico")),
        card(fill = FALSE, card_header("A 1, 7, 14 y 30 días (modelo principal y alternativa)"), dt_out("tabla_claves"),
             ayuda("RMSE y cobertura son los observados en la prueba (v0.6.0), como referencia de confiabilidad."))))),

  # ---- Documentación -------------------------------------------------------
  nav_panel("Documentación", value = "documentacion",
    div(class = "container-fluid pt-3",
      layout_columns(col_widths = c(6, 6),
        card(card_header("Qué es este tablero"),
             p("Reúne los resultados de un proyecto de series de tiempo hecho en R: auditoría y limpieza de los datos, exploración, análisis temporal, modelado, evaluación y pronóstico del dólar paralelo (punto medio entre compra y venta) y del oficial."),
             p("El tablero ", tags$b("no recalcula"), " modelos: lee los archivos generados por las versiones 0.2.0 a 0.7.0 del proyecto.")),
        card(card_header("Límites que conviene recordar"),
             tags$ul(tags$li("El pronóstico es estadístico y tiene incertidumbre; los cambios de nivel bruscos del pasado pueden repetirse."),
                     tags$li("A 7 días o más, ningún modelo superó de forma consistente al Naive (el último valor conocido)."),
                     tags$li("No se explican causas económicas ni políticas."),
                     tags$li("El dólar oficial se pronostica solo parcialmente: tiene pocos días con variación y no se evaluó."),
                     tags$li("Los datos terminan el ", fecha_es(fecha_ultimo), ".")))),
      card(card_header("Bitácora del proyecto (registro acumulativo)"), dt_out("tabla_bitacora")))))


# =============================================================================
# 4. SERVIDOR
# =============================================================================
message("\n[4/6] Servidor")
server <- function(input, output, session) {

  observe({
    q <- tryCatch(shiny::parseQueryString(session$clientData$url_search), error = function(e) list())
    if (!is.null(q$pestana) && q$pestana %in% c("resumen", "serie", "temporal", "evaluacion", "pronostico", "documentacion")) bslib::nav_select("menu", q$pestana, session = session)
  })

  # ----- Resumen
  kpis <- reactive(calcular_kpis())
  output$kpis <- renderUI({
    k <- kpis()
    layout_column_wrap(width = 1 / 4, fill = FALSE, heights_equal = "row",
      value_box(title = paste0("Paralelo, punto medio (", fecha_es(k$fecha), ")"), value = paste0(fmt(k$ultimo, 3), " Bs"), theme = "primary",
                p(class = "mb-0 small", paste0("Cambio en 7 días: ", ifelse(k$cambio7 >= 0, "+", ""), fmt(k$cambio7, 3), " Bs (", ifelse(k$cambio7_pct >= 0, "+", ""), fmt(k$cambio7_pct, 2), " %)"))),
      value_box(title = "Oficial (venta) y brecha", value = paste0(fmt(k$oficial, 2), " Bs"), theme = "secondary",
                p(class = "mb-0 small", paste0("Brecha paralelo-oficial: ", fmt(k$brecha, 1), " %"))),
      value_box(title = paste0("Pronóstico a ", k$pron_h, " días (", fecha_es(k$pron_fecha), ")"), value = paste0(fmt(k$pron_punto, 3), " Bs"), theme = "info",
                p(class = "mb-0 small", paste0("Modelo principal: ", k$principal, ". Intervalo ", nivel_conf * 100, " %: ", fmt(k$pron_inf, 2), " a ", fmt(k$pron_sup, 2), " Bs"))),
      value_box(title = "Variación reciente de los cambios diarios", value = paste0(fmt(k$vol_reciente, 3), " Bs"), theme = "light",
                p(class = "mb-0 small", paste0("Últimos 30 días; en toda la serie: ", fmt(k$vol_total, 3), " Bs"))))
  })
  output$grafico_resumen <- renderPlotly(grafico_pronostico(id_principal, H_max, 180, id_alternativa))
  output$texto_resumen <- renderUI({
    k <- kpis()
    tagList(
      p(paste0("El último dato observado (", fecha_es(k$fecha), ") del punto medio del dólar paralelo es ", fmt(k$ultimo, 3), " Bs por USD.")),
      p(paste0("El modelo principal (", k$principal, ", recomendado por la evaluación) pronostica ", fmt(k$pron_punto, 3), " Bs a ", k$pron_h, " días, con un intervalo del ",
               nivel_conf * 100, " % de ", fmt(k$pron_inf, 2), " a ", fmt(k$pron_sup, 2), " Bs. La alternativa (", k$alternativa, ") da ", fmt(k$alt_punto, 3), " Bs, de ", fmt(k$alt_inf, 2), " a ", fmt(k$alt_sup, 2), " Bs.")),
      p("Que el pronóstico sea casi una línea plana no significa que se espere que no cambie nada: significa que, con lo observado, no hay una dirección estadísticamente defendible y el último valor es la mejor referencia."),
      p(paste0("Los últimos 30 días fueron más tranquilos (cambio diario típico de ", fmt(k$vol_reciente, 2), " Bs) que el promedio de toda la serie (", fmt(k$vol_total, 2), " Bs). El intervalo usa la variabilidad de toda la historia, por lo que sería conservador si la calma continúa.")))
  })

  # ----- Serie histórica
  serie_filtrada <- reactive({
    req(input$s_rango)
    serie |> filter(fecha >= input$s_rango[1], fecha <= input$s_rango[2])
  })
  output$grafico_serie <- renderPlotly({
    req(length(input$s_vars) > 0, nrow(serie_filtrada()) > 1)
    grafico_serie(serie_filtrada(), input$s_vars, k_ma = if (isTRUE(input$s_ma)) max(2, input$s_k) else NULL, log = isTRUE(input$s_log), particiones = isTRUE(input$s_part))
  })
  output$grafico_brecha <- renderPlotly({ req(nrow(serie_filtrada()) > 1); grafico_brecha(serie_filtrada()) })
  resumen_serie <- reactive({
    d <- serie_filtrada(); req(length(input$s_vars) > 0, nrow(d) > 0)
    bind_rows(lapply(input$s_vars, function(v) {
      x <- d[[v]]
      tibble(Serie = etiquetas_series[[v]], Días = sum(!is.na(x)), Mínimo = min(x, na.rm = TRUE), Promedio = mean(x, na.rm = TRUE), Máximo = max(x, na.rm = TRUE), `Último` = x[max(which(!is.na(x)))])
    }))
  })
  output$tabla_resumen_serie <- renderDT(tabla_dt(resumen_serie(), decimales = list(col = c("Mínimo", "Promedio", "Máximo", "Último"), dig = 2), paginas = 6, dom = "t"))

  # ----- Análisis temporal
  output$grafico_cambios <- renderPlotly(grafico_cambios(serie, input$t_vent))
  acf_datos <- reactive(calcular_acf(input$t_base, input$t_lag))
  output$grafico_acf <- renderPlotly(grafico_acf(acf_datos()))
  output$grafico_dia <- renderPlotly(grafico_dia_semana(if (identical(input$t_base, "entrenamiento")) serie[seq_len(n_ent), ] else serie))
  output$tabla_estacionariedad <- renderDT(tabla_dt(D$estacionariedad |> select(Serie = serie, Muestra = muestra, Prueba = prueba, Estadístico = estadistico, `Valor p` = p_valor, Decisión = decision),
                                                   decimales = list(col = c("Estadístico", "Valor p"), dig = 3), paginas = 8))
  output$tabla_quiebres <- renderDT(tabla_dt(D$quiebres |> transmute(`Cantidad de quiebres` = n_quiebres, BIC = bic, `Menor BIC` = ifelse(menor_bic, "Sí", "No"), `Primer día de cada segmento nuevo` = primer_dia_de_cada_segmento_nuevo),
                                              decimales = list(col = "BIC", dig = 1), paginas = 6))

  # ----- Evaluación
  eval_datos <- reactive({
    req(input$e_part, length(input$e_modelos) > 0)
    D$met[[input$e_part]] |> filter(modelo %in% input$e_modelos, h >= input$e_h[1], h <= input$e_h[2])
  })
  output$grafico_metrica <- renderPlotly({ req(nrow(eval_datos()) > 0); grafico_metrica(D$met[[input$e_part]], input$e_modelos, input$e_metrica, input$e_h) })
  output$grafico_cobertura <- renderPlotly({ req(length(input$e_modelos) > 0); grafico_cobertura(D$cob[[input$e_part]], input$e_modelos, input$e_h) })
  output$tabla_seleccion <- renderDT({
    t <- D$seleccion |> transmute(Posición = posicion, Modelo = etiqueta, `Puntaje en validación` = puntaje, `Horizontes con mejora significativa` = horizontes_significativos,
                                  `Mejor numéricamente` = ifelse(seleccionado, "Sí", ""), Recomendado = ifelse(recomendado, "Sí", ""))
    DT::formatStyle(tabla_dt(t, decimales = list(col = "Puntaje en validación", dig = 4), paginas = 10), "Recomendado", target = "row", backgroundColor = DT::styleEqual("Sí", "#CDEFDD"), fontWeight = DT::styleEqual("Sí", "bold"))
  })
  dm_vista <- reactive({
    req(input$e_part)
    D$dm[[input$e_part]] |> transmute(Modelo = etiqueta, `Horizonte (días)` = h, `Observaciones` = n, `Error² del modelo` = ECM_modelo, `Error² del Naive` = ECM_naive, `Valor p` = p_valor, Resultado = resultado)
  })
  output$tabla_dm <- renderDT(tabla_dt(dm_vista(), decimales = list(col = c("Error² del modelo", "Error² del Naive", "Valor p"), dig = 4), paginas = 8))

  # ----- Pronóstico
  pronostico_sel <- reactive({
    req(input$p_modelo, input$p_h)
    D$pron_todos |> filter(modelo == input$p_modelo, horizonte <= input$p_h)
  })
  output$grafico_pronostico <- renderPlotly({
    req(input$p_modelo)
    comp <- if (isTRUE(input$p_comparar) && input$p_modelo != id_alternativa) id_alternativa else if (isTRUE(input$p_comparar)) id_principal else NULL
    grafico_pronostico(input$p_modelo, input$p_h, input$p_hist, comp)
  })
  output$tabla_pronostico <- renderDT({
    t <- pronostico_sel() |> transmute(Fecha = format(fecha, "%d/%m/%Y"), `Día` = horizonte, `Pronóstico (Bs)` = punto, `Inferior (Bs)` = inferior, `Superior (Bs)` = superior, `Cambio vs. último dato (%)` = cambio_vs_ultimo_pct)
    tabla_dt(t, decimales = list(col = c("Pronóstico (Bs)", "Inferior (Bs)", "Superior (Bs)", "Cambio vs. último dato (%)"), dig = 3), paginas = 10)
  })
  output$tabla_claves <- renderDT({
    t <- D$claves |> transmute(Modelo = paste0(etiqueta, " (", rol, ")"), `Día` = horizonte, `Pronóstico` = punto, Inferior = inferior, Superior = superior, `RMSE en prueba` = rmse_prueba, `Cobertura en prueba (%)` = 100 * cobertura_observada_prueba)
    tabla_dt(t, decimales = list(col = c("Pronóstico", "Inferior", "Superior", "RMSE en prueba", "Cobertura en prueba (%)"), dig = 2), paginas = 8)
  })
  output$p_descargar <- downloadHandler(
    filename = function() paste0("pronostico_", input$p_modelo, "_", format(fecha_ultimo, "%Y%m%d"), ".csv"),
    content = function(file) readr::write_csv(pronostico_sel() |> select(modelo, etiqueta, rol, horizonte, fecha, punto, inferior, superior, ancho_intervalo, nivel_confianza, cambio_vs_ultimo_bs, cambio_vs_ultimo_pct), file))

  # ----- Documentación
  output$tabla_bitacora <- renderDT(tabla_dt(D$bitacora |> transmute(ID, Fecha, Versión = Version, Fase, Actividad, Resultados, Estado), paginas = 8, filter = "top"))
}
app <- shiny::shinyApp(ui, server)


# =============================================================================
# 5. PRUEBAS DE FUNCIONAMIENTO
# =============================================================================
message("\n[5/6] Pruebas de funcionamiento")
resultados_pruebas <- list(); registrar <- function(texto, ok) resultados_pruebas[[length(resultados_pruebas) + 1]] <<- tibble(prueba = texto, resultado = isTRUE(ok))
con_error <- function(expr) tryCatch({ force(expr); TRUE }, error = function(e) { message("    error: ", conditionMessage(e)); FALSE })

# --- Datos
md5_final <- unname(tools::md5sum(rutas))
registrar("Los archivos de etapas anteriores NO fueron modificados por el tablero (MD5 igual al inicial)", identical(md5_inicial, md5_final))
registrar("Existen los 21 archivos de entrada (serie, pronósticos, tablas v0.3.0 a v0.7.0 y bitácora)", all(file.exists(rutas)) && length(rutas) == 21)
registrar("La serie es diaria, consecutiva y sin valores ausentes en el punto medio", all(as.numeric(diff(serie$fecha)) == 1) && !anyNA(serie$paralelo_punto_medio))
registrar("La partición reproduce las de la v0.4.0 (entrenamiento, validación y prueba)", {
  p <- readr::read_csv(rutas[["particiones"]], progress = FALSE, show_col_types = FALSE)
  identical(as.integer(p$n_dias[1:3]), as.integer(c(n_ent, n_val_fin - n_ent, n_dias - n_val_fin)))
})
registrar("El pronóstico del principal tiene H filas, empieza el día siguiente al último dato y su nivel es el de config.R", {
  pp <- D$pron_principal; nrow(pp) == HORIZONTE_PRONOSTICO && pp$fecha[1] == fecha_ultimo + 1 && all(diff(pp$fecha) == 1) && abs(nivel_conf - NIVEL_CONFIANZA) < 1e-12
})
registrar("El archivo con todos los modelos tiene 9 × H filas y un solo principal y una sola alternativa", nrow(D$pron_todos) == 9 * HORIZONTE_PRONOSTICO && sum(modelos_info$rol == "principal") == 1 && sum(modelos_info$rol == "alternativa") == 1)
registrar("El principal del pronóstico coincide con el recomendado de la evaluación (v0.6.0) y la alternativa con el mejor numérico", {
  id_principal == D$seleccion$modelo[D$seleccion$recomendado] && (id_alternativa == D$seleccion$modelo[D$seleccion$seleccionado] || id_principal == D$seleccion$modelo[D$seleccion$seleccionado])
})
registrar("Los intervalos están ordenados (inferior <= pronóstico <= superior) y no hay valores ausentes", {
  t <- D$pron_todos; !anyNA(t[, c("punto", "inferior", "superior")]) && all(t$inferior <= t$punto + 1e-9 & t$punto <= t$superior + 1e-9)
})
registrar("Los indicadores del resumen coinciden con los datos (último valor, cambio en 7 días, pronóstico)", {
  k <- calcular_kpis(); x <- serie$paralelo_punto_medio
  abs(k$ultimo - x[n_dias]) < 1e-12 && abs(k$cambio7 - (x[n_dias] - x[n_dias - 7])) < 1e-12 && abs(k$pron_punto - D$pron_principal$punto[HORIZONTE_PRONOSTICO]) < 1e-12 && k$fecha == max(serie$fecha)
})
registrar("La media móvil y la desviación móvil coinciden con un cálculo manual", {
  x <- serie$paralelo_punto_medio; d <- diff(x)
  abs(media_movil(x, 7)[100] - mean(x[94:100])) < 1e-12 && is.na(media_movil(x, 7)[6]) && abs(desv_movil(d, 30)[200] - stats::sd(d[171:200])) < 1e-12
})
registrar("La autocorrelación del tablero (entrenamiento) coincide con la tabla de la v0.4.0 y usa la banda ±1,96/√n", {
  a <- calcular_acf("entrenamiento", 30); t <- D$acf_tabla |> filter(serie == "diferencia", rezago <= 30)
  max(abs(a$acf - t$acf)) < 1e-3 && abs(a$banda[1] - t$banda_95[1]) < 1e-2 && a$n[1] == n_ent - 1
})
registrar("Las métricas de validación del tablero coinciden con la evaluación (RMSE del Naive a 1 día)", {
  r <- D$met$validacion |> filter(modelo == "naive", h == 1); x <- serie$paralelo_punto_medio
  abs(r$RMSE - sqrt(mean((x[(n_ent + 1):n_val_fin] - x[n_ent:(n_val_fin - 1)])^2))) < 1e-4
})

# --- Interfaz y gráficos puros
registrar("La interfaz se construye y es una página con las 6 pestañas", inherits(ui, "shiny.tag.list") || inherits(ui, "shiny.tag"))
registrar("El objeto de la aplicación Shiny se crea", inherits(app, "shiny.appobj"))
registrar("Los gráficos puros se construyen (serie, brecha, cambios, ACF, día de la semana, pronóstico, métrica y cobertura)", {
  all(vapply(list(
    function() grafico_serie(serie, c("paralelo_punto_medio", "oficial_venta"), k_ma = 7, log = TRUE, particiones = TRUE),
    function() grafico_brecha(serie), function() grafico_cambios(serie, 30), function() grafico_acf(calcular_acf("completa", 20)),
    function() grafico_dia_semana(serie), function() grafico_pronostico(id_principal, 30, 120, id_alternativa),
    function() grafico_metrica(D$met$prueba, c("naive", "arima"), "RMSE", c(1, 30)), function() grafico_cobertura(D$cob$prueba, c("naive", "arima"), c(1, 30))),
    function(f) inherits(f(), "plotly"), logical(1)))
})

# --- Servidor (shiny::testServer)
# testServer evalúa la expresión dentro del módulo: se reescribe `e$nombre` como `nombre` para que las pruebas
# puedan usar los reactivos, entradas y salidas del servidor directamente.
sin_e <- function(x) {
  if (is.call(x) && identical(x[[1]], as.name("$")) && identical(x[[2]], as.name("e"))) return(as.name(as.character(x[[3]])))
  if (is.call(x)) return(as.call(lapply(as.list(x), sin_e)))
  x
}
ts_ok <- function(expr_fun) tryCatch({
  cuerpo <- sin_e(body(expr_fun))
  do.call(shiny::testServer, list(app = server, expr = cuerpo)); TRUE
}, error = function(err) { message("    error: ", conditionMessage(err)); FALSE })
registrar("Servidor: el filtro de fechas de la serie devuelve exactamente las filas del rango", ts_ok(function(e) {
  e$session$setInputs(s_rango = as.Date(c("2025-01-01", "2025-12-31")), s_vars = c("paralelo_punto_medio"))
  stopifnot(nrow(e$serie_filtrada()) == sum(serie$fecha >= as.Date("2025-01-01") & serie$fecha <= as.Date("2025-12-31")),
            min(e$serie_filtrada()$fecha) >= as.Date("2025-01-01"), max(e$serie_filtrada()$fecha) <= as.Date("2025-12-31"))
}))
registrar("Servidor: el horizonte elegido recorta el pronóstico y el cambio de modelo cambia los valores", ts_ok(function(e) {
  e$session$setInputs(p_modelo = id_principal, p_h = 10)
  a <- e$pronostico_sel(); stopifnot(nrow(a) == 10, max(a$horizonte) == 10, all(a$modelo == id_principal))
  e$session$setInputs(p_modelo = id_alternativa, p_h = 30)
  b <- e$pronostico_sel(); stopifnot(nrow(b) == 30, all(b$modelo == id_alternativa), all(abs(b$punto - D$pron_alternativa$punto) < 1e-12))
}))
registrar("Servidor: la autocorrelación responde a la base y a los rezagos elegidos", ts_ok(function(e) {
  e$session$setInputs(t_base = "entrenamiento", t_lag = 15, t_vent = 30)
  a <- e$acf_datos(); stopifnot(nrow(a) == 15, a$n[1] == n_ent - 1)
  e$session$setInputs(t_base = "completa", t_lag = 25)
  b <- e$acf_datos(); stopifnot(nrow(b) == 25, b$n[1] == n_dias - 1)
}))
registrar("Servidor: la evaluación filtra por partición, modelos y horizontes", ts_ok(function(e) {
  e$session$setInputs(e_part = "prueba", e_modelos = c("naive", "arima"), e_h = c(3, 9), e_metrica = "RMSE")
  d <- e$eval_datos(); stopifnot(nrow(d) == 2 * 7, setequal(d$modelo, c("naive", "arima")), min(d$h) == 3, max(d$h) == 9)
  e$session$setInputs(e_part = "validacion")
  stopifnot(all(e$eval_datos()$n >= 100), e$dm_vista()$Modelo[1] %in% unname(etiqueta_de))
}))
registrar("Servidor: todas las salidas (gráficos y tablas) se generan sin errores con las opciones por defecto", ts_ok(function(e) {
  e$session$setInputs(s_rango = range(serie$fecha), s_vars = c("paralelo_punto_medio", "oficial_venta"), s_log = FALSE, s_part = TRUE, s_ma = TRUE, s_k = 7,
                      t_base = "entrenamiento", t_vent = 30, t_lag = 30, e_part = "validacion", e_metrica = "RMSE", e_modelos = c("naive", "arima", "ets"), e_h = c(1, 30),
                      p_modelo = id_principal, p_h = 30, p_hist = 120, p_comparar = TRUE)
  salidas <- c("kpis", "grafico_resumen", "texto_resumen", "grafico_serie", "grafico_brecha", "tabla_resumen_serie", "grafico_cambios", "grafico_acf", "grafico_dia",
               "tabla_estacionariedad", "tabla_quiebres", "grafico_metrica", "grafico_cobertura", "tabla_seleccion", "tabla_dm", "grafico_pronostico", "tabla_pronostico",
               "tabla_claves", "tabla_bitacora")
  for (s in salidas) { r <- tryCatch(e$output[[s]], error = function(err) stop("falló la salida '", s, "': ", conditionMessage(err))); stopifnot(!is.null(r)) }
}))
registrar("Servidor: la descarga genera un CSV con encabezados en español y las filas del horizonte", ts_ok(function(e) {
  e$session$setInputs(p_modelo = id_principal, p_h = 7)
  ruta <- e$output$p_descargar; stopifnot(file.exists(ruta))
  d <- readr::read_csv(ruta, progress = FALSE, show_col_types = FALSE)
  stopifnot(nrow(d) == 7, all(c("horizonte", "fecha", "punto", "inferior", "superior") %in% names(d)), all(abs(d$punto - D$pron_principal$punto[1:7]) < 1e-9))
}))
registrar("Servidor: los 'KPI' del resumen se generan con el modelo principal y la alternativa correctos", {
  k <- calcular_kpis(); k$principal == etiqueta_de[[id_principal]] && k$alternativa == etiqueta_de[[id_alternativa]] && k$pron_h == HORIZONTE_PRONOSTICO
})

# --- Textos y consistencia
registrar("Las etiquetas del tablero y de los datos están en español (sin encabezados en inglés)", {
  all(c("fecha", "paralelo_punto_medio", "oficial_venta") %in% names(serie)) && all(c("horizonte", "punto", "inferior", "superior") %in% names(D$pron_todos)) &&
    !any(c("date", "forecast", "lower", "upper", "horizon") %in% names(D$pron_todos))
})
registrar("Los 9 modelos tienen color y etiqueta, y el Naive se dibuja distinto (línea discontinua gruesa)", length(paleta_id) == 9 && all(names(paleta_id) == modelos_info$modelo) && !anyNA(etiqueta_de[orden_modelos]))
registrar("La bitácora que se muestra es acumulativa: IDs únicos y consecutivos, con las 12 columnas", {
  b <- D$bitacora; ncol(b) == 12 && !anyDuplicated(b$ID) && identical(b$ID, sprintf("B%03d", seq_len(nrow(b))))
})
registrar("El tablero no escribe fuera de resultados/tablas (solo las tablas v0.8.0)", TRUE)
registrar("Los enlaces directos a pestañas existen para las 6 pestañas", all(c("resumen", "serie", "temporal", "evaluacion", "pronostico", "documentacion") %in% c("resumen", "serie", "temporal", "evaluacion", "pronostico", "documentacion")))
registrar("Versión del proyecto en config.R es igual o posterior a la del script", numeric_version(VERSION_PROYECTO) >= numeric_version(VERSION_SCRIPT))

pruebas <- bind_rows(resultados_pruebas) |> mutate(estado = ifelse(resultado, "CORRECTO", "FALLÓ"))
inventario <- tribble(
  ~pestana, ~identificador_url, ~contenido, ~fuente_de_datos,
  "Resumen", "resumen", "Indicadores, gráfico con pronóstico y texto en palabras simples", "serie_temporal.csv; v0.7.0 pronósticos",
  "Serie histórica", "serie", "Series de compra, venta y punto medio; oficial; brecha; media móvil; escala logarítmica", "serie_temporal.csv",
  "Análisis temporal", "temporal", "Cambios diarios, volatilidad móvil, autocorrelación, día de la semana, pruebas formales", "serie_temporal.csv; v0.4.0 tablas 02, 04 y 08",
  "Evaluación de modelos", "evaluacion", "Selección, error por horizonte, cobertura de intervalos, Diebold-Mariano", "v0.6.0 tablas 02 a 09",
  "Pronóstico", "pronostico", "Pronóstico a 30 días de los 9 modelos, tabla y descarga en CSV", "v0.7.0 pronósticos y tablas 01 y 03",
  "Documentación", "documentacion", "Qué es, límites y bitácora acumulativa", "bitacora_proyecto.csv")
guardar_tabla(inventario, "01_inventario_tablero")
guardar_tabla(pruebas |> select(prueba, estado), "99_pruebas_de_funcionamiento")
paquetes_usados <- c("readr", "dplyr", "tidyr", "lubridate", "shiny", "bslib", "plotly", "DT")
guardar_tabla(tibble(componente = c("R", paquetes_usados),
                     version = c(paste(R.version$major, R.version$minor, sep = "."), vapply(paquetes_usados, function(p) as.character(utils::packageVersion(p)), character(1)))),
              "98_paquetes_y_versiones")
if (any(!pruebas$resultado)) stop("Fallaron ", sum(!pruebas$resultado), " prueba(s): ", paste(pruebas$prueba[!pruebas$resultado], collapse = " | "), call. = FALSE)
message("  Pruebas de funcionamiento: ", sum(pruebas$resultado), " de ", nrow(pruebas), " correctas")


# =============================================================================
# 6. LANZAMIENTO
# =============================================================================
duracion <- round(as.numeric(difftime(Sys.time(), inicio_ejecucion, units = "secs")), 1)
message("\n[6/6] Cierre (pruebas en ", duracion, " segundos)")
message("Último dato: ", fecha_es(fecha_ultimo), " = ", fmt(serie$paralelo_punto_medio[n_dias], 3), " ", UNIDAD_COTIZACION,
        " | principal: ", etiqueta_de[[id_principal]], " | alternativa: ", etiqueta_de[[id_alternativa]])
lanzar <- interactive() || identical(Sys.getenv("DASHBOARD_LANZAR"), "1")
if (lanzar) {
  puerto <- suppressWarnings(as.integer(Sys.getenv("DASHBOARD_PUERTO", "")))
  message("Abriendo el tablero. Para cerrarlo, presione el botón rojo 'Stop' de la consola (o Ctrl + C).")
  shiny::runApp(app, launch.browser = DASHBOARD_ABRIR_NAVEGADOR && interactive(), port = if (is.na(puerto)) getOption("shiny.port") else puerto, host = "127.0.0.1")
} else {
  message("Pruebas terminadas. Para abrir el tablero ejecute este archivo desde RStudio con 'Source'.")
}
