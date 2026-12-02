# =============================================================================
# ARCHIVO:   scripts/versiones/v0.3.0_exploracion.R
# VERSIÓN:   0.3.0  (Etapa 3: análisis exploratorio de datos, EDA)
# FECHA:     2026-11-27
# OBJETIVO:  Describir la serie diaria con tablas y gráficos: evolución, tendencia
#            aparente, variabilidad, brecha oficial-paralelo, compra vs venta,
#            cambios porcentuales, promedios, distribuciones, correlaciones y
#            periodos de alta y baja volatilidad.
#
# QUÉ HACE (resumen):
#   1. Lee la serie diaria creada por la v0.2.0 (datos/procesados/serie_temporal.csv)
#      y usa solo los días con usar_en_modelo = TRUE (continuos, sin huecos).
#   2. Calcula cambios porcentuales diarios y la desviación móvil de esos cambios.
#   3. Genera 13 tablas y 14 gráficos descriptivos.
#   4. Ejecuta pruebas de funcionamiento (incluye verificar que la serie NO cambió).
#
# QUÉ NO HACE: no modifica datos, no elimina atípicos, no ajusta modelos, no
#              contrasta hipótesis y NO afirma causas económicas o políticas.
#              Las correlaciones son DESCRIPTIVAS: no demuestran causalidad.
#
# FUNCIONALIDADES INCORPORADAS: EDA completo (tablas + gráficos + correlación
#   cruzada + episodios de volatilidad).
# CORRECCIONES RESPECTO A v0.2.0: ninguna (la v0.2.0 no cambia). Solo se AGREGAN
#   parámetros a configuracion/config.R (sección 6b).
#
# ARCHIVOS QUE USA:    configuracion/config.R, datos/procesados/serie_temporal.csv
#                      (se obtiene ejecutando antes v0.2.0_limpieza.R)
# ARCHIVOS QUE GENERA: resultados/tablas/v0.3.0_*.csv, resultados/graficos/v0.3.0_*.png
#
# PAQUETES: readr, dplyr, tidyr, lubridate, ggplot2, scales
# REQUIERE: R 4.1 o superior.
#
# CÓMO EJECUTARLO EN RSTUDIO:
#   1. File > Open Project... > Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj
#   2. Abrir este archivo y presionar "Source" (Ctrl + Shift + S).
# =============================================================================


# =============================================================================
# 0. PREPARACIÓN
# =============================================================================
VERSION_SCRIPT <- "0.3.0"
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
rm(list = ls(pattern = "^\\.(carpeta|padre)$", all.names = TRUE))

verificar_paquetes(c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales"))
suppressPackageStartupMessages({
  library(readr); library(dplyr); library(tidyr)
  library(lubridate); library(ggplot2); library(scales)
})
crear_directorios_proyecto()
message("== Exploración v", VERSION_SCRIPT, " iniciada: ", format(inicio_ejecucion), " ==")

# --- Funciones auxiliares ------------------------------------------------------
guardar_tabla <- function(tabla, nombre) {
  ruta <- file.path(DIR_TABLAS, paste0("v", VERSION_SCRIPT, "_", nombre, ".csv"))
  tabla <- dplyr::mutate(tabla, dplyr::across(dplyr::where(~ inherits(.x, "Date")), as.character))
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

# Asimetría y curtosis (exceso) con corrección de muestra pequeña (G1 y G2).
# Una distribución normal tiene asimetría 0 y curtosis en exceso 0.
asimetria <- function(x) {
  x <- x[!is.na(x)]; n <- length(x)
  if (n < 3 || sd(x) == 0) return(NA_real_)
  z <- (x - mean(x)) / sd(x)
  n / ((n - 1) * (n - 2)) * sum(z^3)
}
curtosis_exceso <- function(x) {
  x <- x[!is.na(x)]; n <- length(x)
  if (n < 4 || sd(x) == 0) return(NA_real_)
  z <- (x - mean(x)) / sd(x)
  n * (n + 1) / ((n - 1) * (n - 2) * (n - 3)) * sum(z^4) - 3 * (n - 1)^2 / ((n - 2) * (n - 3))
}
# Desviación estándar móvil CENTRADA (ventana de k días; en los bordes la ventana
# se acorta; se exige un mínimo de k %/% 2 valores válidos).
sd_movil_centrada <- function(x, k) {
  n <- length(x); h <- k %/% 2; salida <- rep(NA_real_, n)
  for (i in seq_len(n)) {
    v <- x[max(1, i - h):min(n, i + h)]; v <- v[!is.na(v)]
    if (length(v) >= h) salida[i] <- sd(v)
  }
  salida
}
# Media móvil centrada con ventana IMPAR k (solo ventanas completas y sin NA).
media_movil_centrada <- function(x, k) {
  n <- length(x); h <- (k - 1) %/% 2; salida <- rep(NA_real_, n)
  for (i in seq_len(n)) {
    if (i - h >= 1 && i + h <= n) {
      v <- x[(i - h):(i + h)]
      if (!anyNA(v)) salida[i] <- mean(v)
    }
  }
  salida
}
# Rachas consecutivas de TRUE que duran al menos min_dias.
episodios_de <- function(condicion, tipo, min_dias) {
  condicion[is.na(condicion)] <- FALSE
  r <- rle(condicion)
  fin <- cumsum(r$lengths); ini <- fin - r$lengths + 1L
  k <- which(r$values & r$lengths >= min_dias)
  tibble(tipo = rep(tipo, length(k)), pos_ini = ini[k], pos_fin = fin[k], dias = r$lengths[k])
}
# Correlaciones de todos los pares (incluida la diagonal), Pearson y Spearman.
correlaciones_largas <- function(datos, variables, alcance) {
  expand.grid(variable_a = variables, variable_b = variables, stringsAsFactors = FALSE) |>
    as_tibble() |>
    rowwise() |>
    mutate(alcance = alcance,
           n_pares = sum(complete.cases(datos[[variable_a]], datos[[variable_b]])),
           pearson  = suppressWarnings(cor(datos[[variable_a]], datos[[variable_b]], use = "pairwise.complete.obs")),
           spearman = suppressWarnings(cor(datos[[variable_a]], datos[[variable_b]], use = "pairwise.complete.obs",
                                           method = "spearman"))) |>
    ungroup() |>
    select(alcance, variable_a, variable_b, n_pares, pearson, spearman)
}
estadisticos_resumen <- function(x) {
  x <- x[!is.na(x)]
  tibble(n = length(x), media = mean(x), mediana = median(x), desv_estandar = sd(x),
         minimo = min(x), p01 = unname(quantile(x, 0.01)), p25 = unname(quantile(x, 0.25)),
         p75 = unname(quantile(x, 0.75)), p99 = unname(quantile(x, 0.99)), maximo = max(x),
         asimetria = asimetria(x), curtosis_exceso = curtosis_exceso(x))
}
envolver <- function(texto, ancho = 120) paste(strwrap(texto, width = ancho), collapse = "\n")
dias_semana_es <- c("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


# =============================================================================
# 1. LECTURA DE LA SERIE DIARIA (resultado de la v0.2.0)
# =============================================================================
message("\n[1/9] Lectura de la serie diaria")
ruta_serie <- file.path(DIR_DATOS_PROCESADOS, "serie_temporal.csv")
if (!file.exists(ruta_serie)) {
  stop("No existe 'datos/procesados/serie_temporal.csv'.\n",
       "Ejecute primero scripts/versiones/v0.2.0_limpieza.R (y antes v0.1.0 si lo desea).", call. = FALSE)
}
md5_serie_inicial <- unname(tools::md5sum(ruta_serie))

serie_completa <- readr::read_csv(
  ruta_serie, progress = FALSE,
  col_types = cols(.default = col_double(), fecha = col_date(),
                   dia_completo = col_logical(), dia_revisar = col_logical(), usar_en_modelo = col_logical(),
                   regimen_oficial = col_character(), periodo_orden_paralelo = col_character()))

VARIABLES_EDA <- c("oficial_compra", "oficial_venta", "paralelo_compra", "paralelo_venta", "paralelo_punto_medio")
ETIQUETAS_EDA <- c(ETIQUETAS_VARIABLES, paralelo_punto_medio = "Paralelo - punto medio")
faltan <- setdiff(c("fecha", VARIABLES_EDA, "brecha_pct", "dia_revisar", "usar_en_modelo",
                    "regimen_oficial", "periodo_orden_paralelo"), names(serie_completa))
if (length(faltan) > 0) stop("A serie_temporal.csv le faltan columnas: ", paste(faltan, collapse = ", "),
                             ". Vuelva a ejecutar v0.2.0_limpieza.R", call. = FALSE)

serie <- serie_completa |> filter(usar_en_modelo) |> arrange(fecha)
n_dias <- nrow(serie)
contiguos <- all(as.numeric(diff(serie$fecha)) == 1)
if (!contiguos) warning("Los días usables no son consecutivos: los cambios % se calculan solo entre días consecutivos.")
message("  Días en la serie diaria: ", nrow(serie_completa), " | usables: ", n_dias,
        " (", format(min(serie$fecha)), " a ", format(max(serie$fecha)), ")")

# Cambios porcentuales diarios: (valor_hoy / valor_ayer - 1) * 100, solo entre días consecutivos
cambio_pct <- function(x, fecha) {
  anterior <- dplyr::lag(x); consecutivo <- c(FALSE, as.numeric(diff(fecha)) == 1)
  ifelse(consecutivo & !is.na(anterior) & anterior != 0, (x / anterior - 1) * 100, NA_real_)
}
for (v in VARIABLES_EDA) serie[[paste0("cambio_pct_", v)]] <- cambio_pct(serie[[v]], serie$fecha)
serie <- serie |>
  mutate(brecha_bs = paralelo_punto_medio - oficial_venta,
         diferencia_paralelo = paralelo_venta - paralelo_compra,
         diferencia_oficial = oficial_venta - oficial_compra,
         dia_previo_revisar = dplyr::lag(dia_revisar, default = FALSE),
         sd_movil = sd_movil_centrada(cambio_pct_paralelo_punto_medio, VENTANA_VOLATILIDAD_DIAS),
         trimestre = paste0(year(fecha), "-T", quarter(fecha)),
         mes = floor_date(fecha, "month"),
         semana = floor_date(fecha, "week", week_start = 1),
         dia_semana = factor(dias_semana_es[wday(fecha, week_start = 1)], levels = dias_semana_es))

fecha_oficial_variable <- min(serie$fecha[serie$regimen_oficial == "variable"], na.rm = TRUE)
fecha_cambio_orden     <- min(serie$fecha[serie$periodo_orden_paralelo == "despues_del_cambio"], na.rm = TRUE)
serie_variable <- serie |> filter(regimen_oficial == "variable")


# =============================================================================
# 2. TABLAS DESCRIPTIVAS: HITOS, TENDENCIA Y RESUMEN POR PERIODOS
# =============================================================================
message("\n[2/9] Hitos, tendencia y periodos")
indice_dia <- as.numeric(serie$fecha - min(serie$fecha))
tabla_hitos <- bind_rows(lapply(VARIABLES_EDA, function(v) {
  x <- serie[[v]]
  ajuste <- lm(x ~ indice_dia)
  tibble(variable = v, etiqueta = ETIQUETAS_EDA[[v]],
         fecha_inicio = min(serie$fecha), valor_inicio = x[1],
         fecha_fin = max(serie$fecha), valor_fin = x[n_dias],
         cambio_absoluto_bs = x[n_dias] - x[1], cambio_porcentual = (x[n_dias] / x[1] - 1) * 100,
         maximo = max(x, na.rm = TRUE), fecha_maximo = serie$fecha[which.max(x)],
         minimo = min(x, na.rm = TRUE), fecha_minimo = serie$fecha[which.min(x)],
         media = mean(x, na.rm = TRUE), mediana = median(x, na.rm = TRUE), desv_estandar = sd(x, na.rm = TRUE),
         coef_variacion_pct = sd(x, na.rm = TRUE) / mean(x, na.rm = TRUE) * 100,
         pendiente_lineal_bs_por_dia = unname(coef(ajuste)[2]),
         r2_lineal = summary(ajuste)$r.squared)
})) |> redondear()
guardar_tabla(tabla_hitos, "01_hitos_y_tendencia")

tabla_trimestral <- serie |>
  group_by(trimestre) |>
  summarise(fecha_inicio = min(fecha), fecha_fin = max(fecha), n_dias = n(),
            oficial_venta_media = mean(oficial_venta), paralelo_pm_media = mean(paralelo_punto_medio),
            paralelo_pm_min = min(paralelo_punto_medio), paralelo_pm_max = max(paralelo_punto_medio),
            paralelo_pm_desv = sd(paralelo_punto_medio), brecha_pct_media = mean(brecha_pct, na.rm = TRUE),
            dias_a_revisar = sum(dia_revisar), .groups = "drop") |>
  mutate(trimestre_parcial = n_dias < 80) |> redondear()
guardar_tabla(tabla_trimestral, "02_resumen_trimestral")

tabla_mensual <- serie |>
  group_by(mes) |>
  summarise(n_dias = n(), oficial_venta_media = mean(oficial_venta),
            paralelo_pm_media = mean(paralelo_punto_medio), paralelo_pm_min = min(paralelo_punto_medio),
            paralelo_pm_max = max(paralelo_punto_medio), brecha_pct_media = mean(brecha_pct, na.rm = TRUE),
            dias_a_revisar = sum(dia_revisar), .groups = "drop") |>
  mutate(dias_del_mes = days_in_month(mes), mes_parcial = n_dias < dias_del_mes) |>
  mutate(mes = format(mes, "%Y-%m")) |> redondear()
guardar_tabla(tabla_mensual, "03_promedios_mensuales")

tabla_semanal <- serie |>
  group_by(semana) |>
  summarise(n_dias = n(), oficial_venta_media = mean(oficial_venta),
            paralelo_pm_media = mean(paralelo_punto_medio), brecha_pct_media = mean(brecha_pct, na.rm = TRUE),
            dias_a_revisar = sum(dia_revisar), .groups = "drop") |>
  mutate(semana_parcial = n_dias < 7) |> redondear()
guardar_tabla(tabla_semanal, "04_promedios_semanales")


# =============================================================================
# 3. CAMBIOS PORCENTUALES DIARIOS
# =============================================================================
message("\n[3/9] Cambios porcentuales diarios")
tabla_variaciones <- bind_rows(lapply(VARIABLES_EDA, function(v) {
  col <- serie[[paste0("cambio_pct_", v)]]
  grupos <- c("todos", sort(unique(serie$regimen_oficial)))
  bind_rows(lapply(grupos, function(g) {
    x <- if (g == "todos") col else col[serie$regimen_oficial == g]
    bind_cols(tibble(variable = v, regimen_oficial = g), estadisticos_resumen(x))
  }))
})) |> redondear()
guardar_tabla(tabla_variaciones, "05_estadisticos_variaciones")

mayores_de <- function(v, n = 10) {
  serie |>
    transmute(variable = v, fecha, valor = .data[[v]], cambio_pct = .data[[paste0("cambio_pct_", v)]],
              dia_revisar, dia_previo_revisar) |>
    filter(!is.na(cambio_pct)) |> arrange(desc(abs(cambio_pct))) |> slice_head(n = n) |>
    mutate(posicion = row_number(), .before = 1)
}
tabla_mayores <- bind_rows(mayores_de("paralelo_punto_medio"), mayores_de("oficial_venta")) |> redondear()
guardar_tabla(tabla_mayores, "06_mayores_cambios")


# =============================================================================
# 4. COMPRA VS VENTA Y BRECHA OFICIAL-PARALELO
# =============================================================================
message("\n[4/9] Compra vs venta y brecha")
resumen_dif <- function(x) tibble(n_dias = length(x), media = mean(x), mediana = median(x),
                                  desv_estandar = sd(x), minimo = min(x), maximo = max(x))
tabla_diferencias <- bind_rows(
  serie |> group_by(grupo = periodo_orden_paralelo) |> reframe(resumen_dif(diferencia_paralelo)) |>
    mutate(mercado = "paralelo (venta - compra)", agrupado_por = "periodo_orden_paralelo", .before = 1),
  serie |> group_by(grupo = regimen_oficial) |> reframe(resumen_dif(diferencia_oficial)) |>
    mutate(mercado = "oficial (venta - compra)", agrupado_por = "regimen_oficial", .before = 1)
) |> redondear()
guardar_tabla(tabla_diferencias, "07_diferencia_compra_venta")

tabla_brecha <- bind_rows(
  serie |> group_by(grupo = regimen_oficial) |>
    reframe(bind_cols(tibble(medida = "brecha_pct"), estadisticos_resumen(brecha_pct))),
  serie |> group_by(grupo = regimen_oficial) |>
    reframe(bind_cols(tibble(medida = "brecha_bs"), estadisticos_resumen(brecha_bs)))
) |> mutate(agrupado_por = "regimen_oficial", .before = 1) |> redondear()
guardar_tabla(tabla_brecha, "08_brecha_por_regimen")


# =============================================================================
# 5. CORRELACIONES (descriptivas, NO causales)
# =============================================================================
message("\n[5/9] Correlaciones")
vars_cambio <- paste0("cambio_pct_", VARIABLES_EDA)
cambios_variable <- serie_variable
tabla_correlaciones <- bind_rows(
  correlaciones_largas(serie, VARIABLES_EDA[1:4], "A. Niveles, todos los días"),
  correlaciones_largas(serie_variable, VARIABLES_EDA[1:4], "B. Niveles, solo oficial variable"),
  correlaciones_largas(serie_variable, vars_cambio, "C. Cambios % diarios, solo oficial variable"),
  correlaciones_largas(serie, vars_cambio[c(3, 4, 5)], "D. Cambios % diarios del paralelo, todos los días")
) |>
  mutate(variable_a = sub("^cambio_pct_", "", variable_a), variable_b = sub("^cambio_pct_", "", variable_b)) |>
  redondear()
guardar_tabla(tabla_correlaciones, "09_correlaciones")

# Correlación cruzada: oficial_venta[t + k] contra paralelo_punto_medio[t], en cambios %.
# k > 0: el oficial de k días DESPUÉS se compara con el paralelo de hoy. Es descriptivo.
o <- serie_variable$cambio_pct_oficial_venta; p <- serie_variable$cambio_pct_paralelo_punto_medio
n_ccf <- length(o)
rezagos <- seq(-REZAGO_MAX_CORRELACION_CRUZADA, REZAGO_MAX_CORRELACION_CRUZADA)
banda_ccf <- 1.96 / sqrt(n_ccf)
correlacion_en_rezago <- function(k) {
  if (k >= 0) cor(o[(1 + k):n_ccf], p[1:(n_ccf - k)], use = "complete.obs")
  else        cor(o[1:(n_ccf + k)], p[(1 - k):n_ccf], use = "complete.obs")
}
tabla_ccf <- tibble(rezago_dias = rezagos, correlacion = vapply(rezagos, correlacion_en_rezago, numeric(1)),
                    banda_95 = banda_ccf, n_dias = n_ccf) |>
  mutate(fuera_de_banda = abs(correlacion) > banda_95) |> redondear()
guardar_tabla(tabla_ccf, "10_correlacion_cruzada")


# =============================================================================
# 6. VOLATILIDAD: EPISODIOS Y RESUMEN MENSUAL
# =============================================================================
message("\n[6/9] Volatilidad")
umbral_alto   <- unname(quantile(serie$sd_movil, PERCENTIL_VOLATILIDAD_ALTA, na.rm = TRUE))
umbral_estable <- unname(quantile(serie$sd_movil, PERCENTIL_ESTABILIDAD, na.rm = TRUE))
ep <- bind_rows(
  episodios_de(serie$sd_movil >= umbral_alto,    "alta volatilidad",   MIN_DIAS_EPISODIO),
  episodios_de(serie$sd_movil <= umbral_estable, "estabilidad",        MIN_DIAS_EPISODIO)
) |> arrange(pos_ini)
tabla_episodios <- ep |>
  rowwise() |>
  mutate(fecha_inicio = serie$fecha[pos_ini], fecha_fin = serie$fecha[pos_fin],
         sd_movil_media = mean(serie$sd_movil[pos_ini:pos_fin]),
         pm_minimo = min(serie$paralelo_punto_medio[pos_ini:pos_fin]),
         pm_maximo = max(serie$paralelo_punto_medio[pos_ini:pos_fin]),
         dias_a_revisar = sum(serie$dia_revisar[pos_ini:pos_fin]),
         umbral_usado = ifelse(tipo == "alta volatilidad", umbral_alto, umbral_estable)) |>
  ungroup() |> select(tipo, fecha_inicio, fecha_fin, dias, sd_movil_media, pm_minimo, pm_maximo,
                      dias_a_revisar, umbral_usado) |> redondear()
guardar_tabla(tabla_episodios, "11_episodios_volatilidad")

tabla_vol_mensual <- serie |>
  group_by(mes) |>
  summarise(n_dias_con_cambio = sum(!is.na(cambio_pct_paralelo_punto_medio)),
            desv_cambios_pct = sd(cambio_pct_paralelo_punto_medio, na.rm = TRUE),
            media_abs_cambios_pct = mean(abs(cambio_pct_paralelo_punto_medio), na.rm = TRUE),
            max_abs_cambio_pct = max(abs(cambio_pct_paralelo_punto_medio), na.rm = TRUE),
            dias_a_revisar = sum(dia_revisar), .groups = "drop") |>
  mutate(mes = format(mes, "%Y-%m")) |> redondear()
guardar_tabla(tabla_vol_mensual, "12_volatilidad_mensual")

tabla_dia_semana <- serie |>
  filter(!is.na(cambio_pct_paralelo_punto_medio)) |>
  group_by(dia_semana) |>
  summarise(n_dias = n(), cambio_medio_pct = mean(cambio_pct_paralelo_punto_medio),
            cambio_abs_medio_pct = mean(abs(cambio_pct_paralelo_punto_medio)),
            cambio_abs_mediano_pct = median(abs(cambio_pct_paralelo_punto_medio)),
            desv_cambios_pct = sd(cambio_pct_paralelo_punto_medio), .groups = "drop") |>
  mutate(dia_semana = as.character(dia_semana)) |> redondear()
guardar_tabla(tabla_dia_semana, "13_cambio_por_dia_de_semana")


# =============================================================================
# 7. GRÁFICOS
# =============================================================================
message("\n[7/9] Gráficos")
pie_base <- paste0("Fuente: dolar-blue-bolivia-historico.csv, serie diaria (mediana de cada día). ",
                   "Unidad: ", UNIDAD_COTIZACION, ". Zona horaria supuesta: ", ZONA_HORARIA_DATOS, ".")
escala_fecha <- scale_x_date(date_breaks = "3 months", date_labels = "%Y-%m", expand = expansion(mult = 0.01))
giro_x <- theme(axis.text.x = element_text(angle = 45, hjust = 1))
lineas_hitos <- list(
  geom_vline(xintercept = fecha_oficial_variable, linetype = "dashed", color = "grey35"),
  geom_vline(xintercept = fecha_cambio_orden, linetype = "dotted", color = "grey35"))
texto_hitos <- paste0("Línea discontinua: primer día con oficial variable (", format(fecha_oficial_variable),
                      "). Línea punteada: primer día con el nuevo orden compra/venta del paralelo (",
                      format(fecha_cambio_orden), ").")

# --- 01 Serie histórica ---------------------------------------------------------
largo_niveles <- serie |> select(fecha, all_of(VARIABLES_EDA[1:4])) |>
  pivot_longer(-fecha, names_to = "variable", values_to = "valor") |>
  mutate(variable = factor(variable, levels = VARIABLES_EDA[1:4]))
g01 <- ggplot(largo_niveles, aes(fecha, valor, color = variable)) +
  geom_line(linewidth = 0.7) + lineas_hitos +
  scale_color_manual(values = COLORES_VARIABLES, labels = ETIQUETAS_VARIABLES, name = NULL) +
  escala_fecha + scale_y_continuous(labels = label_number(decimal.mark = ",")) +
  labs(title = "Evolución diaria del dólar oficial y paralelo en Bolivia",
       subtitle = "Compra y venta de ambos mercados; mediana diaria", x = "Fecha (año-mes)",
       y = paste0("Cotización (", UNIDAD_COTIZACION, ")"), caption = paste0(texto_hitos, "\n", pie_base)) +
  tema_proyecto() + giro_x
guardar_grafico(g01, "01_serie_historica")

# --- 02 Brecha -------------------------------------------------------------------
largo_brecha <- serie |> select(fecha, brecha_bs, brecha_pct) |>
  pivot_longer(-fecha, names_to = "medida", values_to = "valor") |>
  mutate(medida = factor(medida, levels = c("brecha_bs", "brecha_pct"),
                         labels = c("Brecha en Bs (punto medio paralelo - venta oficial)",
                                    "Brecha en % (respecto a la venta oficial)")))
g02 <- ggplot(largo_brecha, aes(fecha, valor)) +
  geom_hline(yintercept = 0, color = "grey50") + geom_line(color = COLORES_VARIABLES[["paralelo_compra"]], linewidth = 0.6) +
  lineas_hitos + facet_wrap(~ medida, ncol = 1, scales = "free_y") + escala_fecha +
  labs(title = "Brecha entre el dólar paralelo y el oficial",
       subtitle = "Positiva = el paralelo cotiza por encima de la venta oficial", x = "Fecha (año-mes)",
       y = "Brecha (Bs por USD, o % según el panel)", caption = paste0(texto_hitos, "\n", pie_base)) +
  tema_proyecto() + giro_x
guardar_grafico(g02, "02_brecha_paralelo_oficial")

# --- 03 Compra vs venta ----------------------------------------------------------
largo_dif <- bind_rows(
  serie |> transmute(fecha, mercado = "Paralelo (venta - compra)", valor = diferencia_paralelo),
  serie |> transmute(fecha, mercado = "Oficial (venta - compra)", valor = diferencia_oficial))
g03 <- ggplot(largo_dif, aes(fecha, valor)) +
  geom_hline(yintercept = 0, color = "grey50") +
  geom_line(color = COLORES_VARIABLES[["paralelo_venta"]], linewidth = 0.6) +
  lineas_hitos + facet_wrap(~ mercado, ncol = 1, scales = "free_y") + escala_fecha +
  labs(title = "Diferencia entre la venta y la compra de cada mercado",
       subtitle = "Valores negativos = la 'venta' registrada está por debajo de la 'compra'", x = "Fecha (año-mes)",
       y = paste0("Venta - compra (", UNIDAD_COTIZACION, ")"), caption = paste0(texto_hitos, "\n", pie_base)) +
  tema_proyecto() + giro_x
guardar_grafico(g03, "03_compra_vs_venta")

# --- 04 Cambios porcentuales diarios ----------------------------------------------
largo_cambios <- bind_rows(
  serie |> transmute(fecha, panel = "Paralelo - punto medio", cambio = cambio_pct_paralelo_punto_medio, dia_revisar),
  serie |> transmute(fecha, panel = "Oficial - venta", cambio = cambio_pct_oficial_venta, dia_revisar)) |>
  filter(!is.na(cambio)) |>
  mutate(estado = ifelse(dia_revisar, "Día marcado 'a revisar'", "Día normal"))
g04 <- ggplot(largo_cambios, aes(fecha, cambio)) +
  geom_hline(yintercept = 0, color = "grey50") +
  geom_col(aes(fill = estado), width = 1) + facet_wrap(~ panel, ncol = 1, scales = "free_y") +
  scale_fill_manual(values = c("Día normal" = "#34495E", "Día marcado 'a revisar'" = "#C0392B"), name = NULL) +
  escala_fecha +
  labs(title = "Cambio porcentual diario de la cotización",
       subtitle = "Cada barra compara un día con el día anterior", x = "Fecha (año-mes)",
       y = "Cambio respecto al día anterior (%)", caption = pie_base) +
  tema_proyecto() + giro_x
guardar_grafico(g04, "04_cambios_porcentuales_diarios")

# --- 05 Histograma de cambios %, con curva normal de referencia ------------------
x05 <- serie$cambio_pct_paralelo_punto_medio; x05 <- x05[!is.na(x05)]
curva <- tibble(x = seq(min(x05), max(x05), length.out = 400)) |>
  mutate(densidad = dnorm(x, mean(x05), sd(x05)) * length(x05) * 0.5)
g05 <- ggplot(tibble(x = x05), aes(x)) +
  geom_histogram(binwidth = 0.5, fill = "#5D6D7E", color = "white") +
  geom_line(data = curva, aes(x, densidad, linetype = "Curva normal con la misma media y desviación"),
            color = "#C0392B", linewidth = 0.9) +
  scale_linetype_manual(values = "solid", name = NULL) +
  labs(title = "Distribución de los cambios porcentuales diarios del paralelo (punto medio)",
       subtitle = paste0("Curtosis en exceso = ", fmt(curtosis_exceso(x05), 1),
                         " (la normal vale 0); asimetría = ", fmt(asimetria(x05), 2)),
       x = "Cambio respecto al día anterior (%)", y = "Número de días", caption = pie_base) +
  tema_proyecto()
guardar_grafico(g05, "05_histograma_cambios_porcentuales")

# --- 06 Promedios diarios, semanales y mensuales ------------------------------------
sem <- tabla_semanal |> filter(!semana_parcial) |> transmute(fecha = semana + 3, valor = paralelo_pm_media, serie = "Promedio semanal (semanas completas)")
mens <- serie |> group_by(mes) |> summarise(n = n(), valor = mean(paralelo_punto_medio), .groups = "drop") |>
  filter(n == days_in_month(mes)) |> transmute(fecha = mes + days_in_month(mes) / 2, valor, serie = "Promedio mensual (meses completos)")
diario <- serie |> transmute(fecha, valor = paralelo_punto_medio, serie = "Valor diario")
g06 <- ggplot(mapping = aes(fecha, valor, color = serie)) +
  geom_line(data = diario, linewidth = 0.4, alpha = 0.7) +
  geom_line(data = sem, linewidth = 0.9) +
  geom_line(data = mens, linewidth = 1.2) + geom_point(data = mens, size = 2) +
  scale_color_manual(values = c("Valor diario" = "grey60", "Promedio semanal (semanas completas)" = "#2E86C1",
                                "Promedio mensual (meses completos)" = "#C0392B"), name = NULL) +
  escala_fecha +
  labs(title = "Paralelo (punto medio): valor diario, promedio semanal y promedio mensual",
       subtitle = "Promediar suaviza las oscilaciones de corto plazo; las semanas y meses incompletos no se dibujan",
       x = "Fecha (año-mes)", y = paste0("Cotización (", UNIDAD_COTIZACION, ")"), caption = pie_base) +
  tema_proyecto() + giro_x
guardar_grafico(g06, "06_promedios_diario_semanal_mensual")

# --- 07 Histogramas de los niveles -----------------------------------------------------
g07 <- ggplot(largo_niveles, aes(valor, fill = variable)) +
  geom_histogram(bins = 40, color = "white") +
  facet_wrap(~ variable, scales = "free", labeller = labeller(variable = ETIQUETAS_VARIABLES)) +
  scale_fill_manual(values = COLORES_VARIABLES, labels = ETIQUETAS_VARIABLES, name = NULL, guide = "none") +
  labs(title = "Distribución de las cotizaciones diarias", subtitle = "Número de días en que la cotización cayó en cada rango",
       x = paste0("Cotización (", UNIDAD_COTIZACION, ")"), y = "Número de días", caption = pie_base) +
  tema_proyecto()
guardar_grafico(g07, "07_histogramas_niveles")

# --- 08 Boxplots de las variables ------------------------------------------------------------
g08 <- ggplot(largo_niveles, aes(variable, valor, fill = variable)) +
  geom_boxplot(outlier.alpha = 0.4) +
  scale_x_discrete(labels = ETIQUETAS_VARIABLES) +
  scale_fill_manual(values = COLORES_VARIABLES, labels = ETIQUETAS_VARIABLES, name = NULL, guide = "none") +
  labs(title = "Comparación de la dispersión de las cuatro cotizaciones",
       subtitle = "Caja = 50 % central de los días; línea = mediana; puntos = días fuera de 1,5 veces el rango de la caja",
       x = "Variable", y = paste0("Cotización (", UNIDAD_COTIZACION, ")"),
       caption = paste0(envolver(paste0("En el oficial, la caja es una línea porque el valor fue fijo casi todo el periodo; los puntos son los días desde que dejó de ser fijo (",
                                        format(fecha_oficial_variable), "), no errores.")), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g08, "08_boxplots_variables")

# --- 09 Boxplots por trimestre ------------------------------------------------------------------
g09 <- serie |>
  ggplot(aes(trimestre, paralelo_punto_medio)) +
  geom_boxplot(fill = "#E59866", outlier.alpha = 0.5) +
  labs(title = "Paralelo (punto medio) por trimestre",
       subtitle = "Cada caja resume los días del trimestre; el primero y el último pueden ser parciales",
       x = "Trimestre (año-T número)", y = paste0("Cotización (", UNIDAD_COTIZACION, ")"), caption = pie_base) +
  tema_proyecto() + giro_x
guardar_grafico(g09, "09_boxplots_por_trimestre")

# --- 10 Matrices de correlación --------------------------------------------------------------------
etiq_corr <- c(ETIQUETAS_EDA, setNames(ETIQUETAS_EDA, names(ETIQUETAS_EDA)))
datos10 <- tabla_correlaciones |>
  mutate(variable_a = factor(variable_a, levels = VARIABLES_EDA), variable_b = factor(variable_b, levels = rev(VARIABLES_EDA)),
         texto = ifelse(is.na(pearson), "s/d", sub("\\.", ",", sprintf("%.2f", pearson))))
g10 <- ggplot(datos10, aes(variable_a, variable_b, fill = pearson)) +
  geom_tile(color = "white") + geom_text(aes(label = texto), size = 3.3) +
  facet_wrap(~ alcance, scales = "free", ncol = 2) +
  scale_x_discrete(labels = function(x) sub("paralelo_", "par.", sub("oficial_", "ofi.", x))) +
  scale_y_discrete(labels = function(x) sub("paralelo_", "par.", sub("oficial_", "ofi.", x))) +
  scale_fill_gradient2(low = "#2471A3", mid = "white", high = "#C0392B", midpoint = 0, limits = c(-1, 1),
                       na.value = "grey85", name = "Correlación de Pearson") +
  labs(title = "Correlaciones entre cotizaciones: depende de qué se compare",
       subtitle = "s/d = no definida. Correlación describe movimiento conjunto; no demuestra causa",
       x = NULL, y = NULL, caption = pie_base) +
  tema_proyecto() + theme(axis.text.x = element_text(angle = 30, hjust = 1))
guardar_grafico(g10, "10_matrices_de_correlacion", ancho = 12, alto = 8)

# --- 11 Correlación cruzada ------------------------------------------------------------------------------
g11 <- ggplot(tabla_ccf, aes(rezago_dias, correlacion, fill = fuera_de_banda)) +
  geom_col() + geom_hline(yintercept = 0, color = "grey40") +
  geom_hline(yintercept = c(-banda_ccf, banda_ccf), linetype = "dashed", color = "grey35") +
  scale_fill_manual(values = c("FALSE" = "#AEB6BF", "TRUE" = "#C0392B"), labels = c("FALSE" = "No", "TRUE" = "Sí"),
                    name = "¿Fuera de la banda de ±1,96/√n?") +
  scale_x_continuous(breaks = rezagos) +
  labs(title = "Correlación cruzada: cambio % del oficial vs cambio % del paralelo",
       subtitle = paste0("Solo días con oficial variable (n = ", n_ccf, "). Rezago k: oficial del día t+k contra paralelo del día t"),
       x = "Rezago k (días)", y = "Correlación de Pearson",
       caption = paste0(envolver("Líneas discontinuas: banda aproximada del 95 % si no hubiera relación. Con 15 rezagos, alguna barra puede salir de la banda por azar."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g11, "11_correlacion_cruzada")

# --- 12 Volatilidad móvil y episodios ------------------------------------------------------------------------
rect_ep <- tabla_episodios |> mutate(fecha_inicio = as.Date(fecha_inicio), fecha_fin = as.Date(fecha_fin))
g12 <- ggplot(serie, aes(fecha, sd_movil)) +
  geom_rect(data = rect_ep, aes(xmin = fecha_inicio, xmax = fecha_fin + 1, ymin = -Inf, ymax = Inf, fill = tipo),
            inherit.aes = FALSE, alpha = 0.25) +
  geom_line(color = "#2C3E50", linewidth = 0.7) +
  geom_hline(yintercept = c(umbral_estable, umbral_alto), linetype = "dashed", color = "grey35") +
  scale_fill_manual(values = c("alta volatilidad" = "#E74C3C", "estabilidad" = "#27AE60"), name = "Episodio") +
  escala_fecha +
  labs(title = "Volatilidad móvil del paralelo (punto medio)",
       subtitle = paste0("Desviación estándar de los cambios % diarios en ventanas centradas de ", VENTANA_VOLATILIDAD_DIAS, " días"),
       x = "Fecha (año-mes)", y = "Desviación estándar móvil (puntos porcentuales)",
       caption = paste0(envolver(paste0("Líneas discontinuas: percentiles ", PERCENTIL_ESTABILIDAD * 100, " y ", PERCENTIL_VOLATILIDAD_ALTA * 100,
                        " de la propia serie (", fmt(umbral_estable, 2), " y ", fmt(umbral_alto, 2), "). Episodio = racha de al menos ",
                        MIN_DIAS_EPISODIO, " días. En los extremos de la serie la ventana se acorta.")), "\n", pie_base)) +
  tema_proyecto() + giro_x
guardar_grafico(g12, "12_volatilidad_movil_y_episodios")

# --- 13 Tendencia: medias móviles y extremos --------------------------------------------------------------------------
serie <- serie |> mutate(mm31 = media_movil_centrada(paralelo_punto_medio, 31), mm91 = media_movil_centrada(paralelo_punto_medio, 91))
extremos <- tibble(fecha = c(serie$fecha[which.max(serie$paralelo_punto_medio)], serie$fecha[which.min(serie$paralelo_punto_medio)]),
                   valor = c(max(serie$paralelo_punto_medio), min(serie$paralelo_punto_medio)),
                   etiqueta = c("Máximo", "Mínimo")) |>
  mutate(etiqueta = paste0(etiqueta, ": ", fmt(valor, 2), " (", format(fecha), ")"))
g13 <- ggplot(serie, aes(fecha)) +
  geom_line(aes(y = paralelo_punto_medio, color = "Valor diario"), linewidth = 0.4, alpha = 0.7) +
  geom_line(aes(y = mm31, color = "Media móvil de 31 días"), linewidth = 1, na.rm = TRUE) +
  geom_line(aes(y = mm91, color = "Media móvil de 91 días"), linewidth = 1.2, na.rm = TRUE) +
  geom_point(data = extremos, aes(y = valor), size = 3, color = "black") +
  geom_text(data = extremos, aes(y = valor, label = etiqueta), vjust = c(-1, 2), hjust = 0.5, size = 3.3, check_overlap = TRUE) +
  scale_color_manual(values = c("Valor diario" = "grey60", "Media móvil de 31 días" = "#2E86C1", "Media móvil de 91 días" = "#C0392B"), name = NULL) +
  escala_fecha +
  labs(title = "Tendencia aparente del paralelo (punto medio)",
       subtitle = "Medias móviles centradas (solo donde la ventana está completa) y valores extremos",
       x = "Fecha (año-mes)", y = paste0("Cotización (", UNIDAD_COTIZACION, ")"), caption = pie_base) +
  tema_proyecto() + giro_x
guardar_grafico(g13, "13_tendencia_medias_moviles")

# --- 14 Cambio por día de la semana --------------------------------------------------------------------------------------------
g14 <- ggplot(tabla_dia_semana, aes(factor(dia_semana, levels = dias_semana_es))) +
  geom_col(aes(y = cambio_abs_medio_pct, fill = "Promedio"), width = 0.8) +
  geom_point(aes(y = cambio_abs_mediano_pct, shape = "Mediana"), size = 3.5, color = "#C0392B") +
  geom_text(aes(y = cambio_abs_medio_pct, label = paste0("n = ", n_dias)), vjust = -0.4, size = 3.3) +
  scale_fill_manual(values = c("Promedio" = "#5D6D7E"), name = NULL) +
  scale_shape_manual(values = c("Mediana" = 18), name = NULL) +
  labs(title = "Tamaño del cambio diario del paralelo según el día de la semana",
       subtitle = "Valor absoluto del cambio % respecto al día anterior (descriptivo; no es una prueba de estacionalidad)",
       x = "Día de la semana", y = "Cambio absoluto (%)", caption = pie_base) +
  tema_proyecto() + scale_y_continuous(expand = expansion(mult = c(0, 0.12)))
guardar_grafico(g14, "14_cambio_por_dia_de_semana")


# =============================================================================
# 8. PRUEBAS DE FUNCIONAMIENTO
# =============================================================================
message("\n[8/9] Pruebas de funcionamiento")
md5_serie_final <- unname(tools::md5sum(ruta_serie))
matriz_de <- function(alc) {
  t <- tabla_correlaciones |> filter(alcance == alc)
  v <- unique(t$variable_a)
  m <- matrix(NA_real_, length(v), length(v), dimnames = list(v, v))
  for (i in seq_len(nrow(t))) m[t$variable_a[i], t$variable_b[i]] <- t$pearson[i]
  m
}
matrices <- lapply(unique(tabla_correlaciones$alcance), matriz_de)
simetricas <- all(vapply(matrices, function(m) isTRUE(all.equal(m, t(m))), logical(1)))
diag_uno   <- all(vapply(matrices, function(m) all(abs(diag(m) - 1) < 1e-3), logical(1)))
cambio_pm_manual <- (serie$paralelo_punto_medio[-1] / serie$paralelo_punto_medio[-n_dias] - 1) * 100
ep_orden <- tabla_episodios |> arrange(fecha_inicio)
sin_solape <- nrow(ep_orden) < 2 || all(as.Date(ep_orden$fecha_inicio[-1]) > as.Date(ep_orden$fecha_fin[-nrow(ep_orden)]))
graficos_esperados <- 14

pruebas <- tribble(
  ~prueba, ~resultado,
  "serie_temporal.csv NO fue modificada por este script (MD5 igual al inicial)", identical(md5_serie_inicial, md5_serie_final),
  "La serie usable es continua: todos los días consecutivos", contiguos,
  "Hay datos usables suficientes (al menos 100 días)", n_dias >= 100,
  "Primer cambio % es NA y no hay NA en los demás cambios del paralelo", is.na(serie$cambio_pct_paralelo_punto_medio[1]) && !anyNA(serie$cambio_pct_paralelo_punto_medio[-1]),
  "Cambio % del punto medio coincide con un cálculo independiente (diff/anterior)", isTRUE(all.equal(serie$cambio_pct_paralelo_punto_medio[-1], cambio_pm_manual)),
  "Los cuatro encabezados de cotización están en español y presentes", all(VARIABLES_NUMERICAS %in% names(serie_completa)),
  "Hitos: máximo y mínimo del paralelo coinciden con los datos", tabla_hitos$maximo[tabla_hitos$variable == "paralelo_punto_medio"] == round(max(serie$paralelo_punto_medio), 4) &&
    tabla_hitos$minimo[tabla_hitos$variable == "paralelo_punto_medio"] == round(min(serie$paralelo_punto_medio), 4),
  "Promedios mensuales: la suma de días coincide con el total de días usables", sum(tabla_mensual$n_dias) == n_dias,
  "Promedios semanales: la suma de días coincide con el total de días usables", sum(tabla_semanal$n_dias) == n_dias,
  "Resumen trimestral: la suma de días coincide con el total de días usables", sum(tabla_trimestral$n_dias) == n_dias,
  "Estadísticos de variaciones: n del régimen variable = días con oficial variable (menos NA)", {
    n_tab <- tabla_variaciones$n[tabla_variaciones$variable == "paralelo_punto_medio" & tabla_variaciones$regimen_oficial == "variable"]
    n_tab == sum(!is.na(serie$cambio_pct_paralelo_punto_medio[serie$regimen_oficial == "variable"])) },
  "Matrices de correlación simétricas", simetricas,
  "Matrices de correlación con diagonal igual a 1", diag_uno,
  "Todas las correlaciones están entre -1 y 1", all(abs(tabla_correlaciones$pearson) <= 1.0001, na.rm = TRUE) && all(abs(tabla_correlaciones$spearman) <= 1.0001, na.rm = TRUE),
  "Correlación cruzada con rezago 0 = correlación del alcance C (oficial vs paralelo)", {
    c_c <- tabla_correlaciones |> filter(startsWith(alcance, "C."), variable_a == "oficial_venta", variable_b == "paralelo_punto_medio") |> pull(pearson)
    abs(tabla_ccf$correlacion[tabla_ccf$rezago_dias == 0] - c_c) < 1e-3 },
  "Correlación cruzada con el número esperado de rezagos", nrow(tabla_ccf) == 2 * REZAGO_MAX_CORRELACION_CRUZADA + 1,
  "Umbral de alta volatilidad es mayor o igual al de estabilidad", umbral_alto >= umbral_estable,
  "Episodios de volatilidad: duran al menos el mínimo configurado", all(tabla_episodios$dias >= MIN_DIAS_EPISODIO),
  "Episodios de volatilidad: no se solapan", sin_solape,
  "Episodios de volatilidad: duración coincide con fechas de inicio y fin", all(as.numeric(as.Date(tabla_episodios$fecha_fin) - as.Date(tabla_episodios$fecha_inicio)) + 1 == tabla_episodios$dias),
  "Cambio por día de semana: suma de n = cambios disponibles", sum(tabla_dia_semana$n_dias) == sum(!is.na(serie$cambio_pct_paralelo_punto_medio)),
  "Se generaron los 14 gráficos y existen en disco", length(.graficos_guardados) == graficos_esperados && all(file.exists(.graficos_guardados)),
  "Versión del proyecto en config.R es igual o posterior a la del script", numeric_version(VERSION_PROYECTO) >= numeric_version(VERSION_SCRIPT)
) |> mutate(estado = ifelse(resultado, "CORRECTO", "FALLÓ"))
guardar_tabla(pruebas |> select(prueba, estado), "99_pruebas_de_funcionamiento")

paquetes_usados <- c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales")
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
message("\n==================== RESUMEN DE LA EXPLORACIÓN v", VERSION_SCRIPT, " ====================")
message("Días analizados: ", n_dias, " (", format(min(serie$fecha)), " a ", format(max(serie$fecha)), ")")
message("Cambio % diario del paralelo: desv. estándar ", fmt(sd(serie$cambio_pct_paralelo_punto_medio, na.rm = TRUE), 3),
        " | curtosis en exceso ", fmt(curtosis_exceso(serie$cambio_pct_paralelo_punto_medio), 2))
message("Episodios de volatilidad: ", sum(tabla_episodios$tipo == "alta volatilidad"), " de alta y ",
        sum(tabla_episodios$tipo == "estabilidad"), " de estabilidad (umbrales ", fmt(umbral_estable, 3), " y ", fmt(umbral_alto, 3), ")")
message("Pruebas de funcionamiento: ", sum(pruebas$resultado), " de ", nrow(pruebas), " correctas")
message("Tiempo de ejecución: ", duracion, " segundos.")
message("=====================================================================")
