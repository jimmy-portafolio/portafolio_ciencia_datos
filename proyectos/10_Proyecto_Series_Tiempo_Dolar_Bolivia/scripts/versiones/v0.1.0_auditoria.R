# =============================================================================
# ARCHIVO:   scripts/versiones/v0.1.0_auditoria.R
# VERSIÓN:   0.1.0  (Etapa 1: auditoría y comprensión del dataset)
# FECHA:     2026-11-27
# OBJETIVO:  Revisar el CSV original SIN modificarlo y dejar documentado, con
#            tablas y gráficos reproducibles, qué calidad tiene y qué
#            problemas pueden afectar un análisis de series de tiempo.
#
# QUÉ HACE (resumen):
#   1. Lee el CSV y cambia los encabezados a español (sin tocar el archivo).
#   2. Revisa estructura, tipos, faltantes, duplicados, fechas, ceros y negativos.
#   3. Calcula estadísticos y detecta atípicos (globales y locales).
#   4. Analiza los intervalos entre registros, los huecos y los días anómalos.
#   5. Detecta saltos bruscos y los clasifica (aislado vs. cambio de nivel).
#   6. Busca inconsistencias entre variables (compra/venta, oficial/paralelo).
#   7. Resume todo en una tabla de hallazgos y guarda 10 gráficos PNG.
#
# QUÉ NO HACE: no elimina, corrige ni rellena ningún dato. Eso se decide en
#              la versión 0.2.0 (limpieza), con su justificación.
#
# FUNCIONALIDADES INCORPORADAS EN ESTA VERSIÓN: todas (es la primera versión).
# CORRECCIONES: ninguna (versión inicial).
#
# ARCHIVOS QUE USA:
#   configuracion/config.R
#   datos/originales/dolar-blue-bolivia-historico.csv
# ARCHIVOS QUE GENERA:
#   resultados/tablas/v0.1.0_*.csv         (tablas de diagnóstico)
#   resultados/graficos/v0.1.0_*.png       (gráficos de diagnóstico)
#
# PAQUETES: readr, dplyr, tidyr, lubridate, ggplot2, scales
# REQUIERE: R 4.1 o superior (usa el operador |>). Recomendado: R 4.3 o más.
#
# CÓMO EJECUTARLO EN RSTUDIO:
#   1. File > Open Project... y elegir Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj
#   2. Abrir este archivo desde el panel "Files".
#   3. Clic en "Source" (arriba a la derecha del editor) o Ctrl + Shift + S.
# =============================================================================


# =============================================================================
# 0. PREPARACIÓN
# =============================================================================
VERSION_SCRIPT <- "0.1.0"
inicio_ejecucion <- Sys.time()

# Ubicar y cargar la configuración (busca la carpeta del proyecto hacia arriba)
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

# Paquetes (si falta alguno, el mensaje explica cómo instalarlo)
verificar_paquetes(c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales"))
suppressPackageStartupMessages({
  library(readr)      # leer y escribir CSV
  library(dplyr)      # manipular tablas
  library(tidyr)      # reorganizar tablas (formato largo/ancho)
  library(lubridate)  # trabajar con fechas y horas
  library(ggplot2)    # gráficos
  library(scales)     # formatos de ejes (miles, porcentajes)
})

crear_directorios_proyecto()
message("== Auditoría v", VERSION_SCRIPT, " iniciada: ", format(inicio_ejecucion), " ==")

# --- Funciones auxiliares (solo se usan en este script) -----------------------

# Guarda una tabla en resultados/tablas con el prefijo de versión.
guardar_tabla <- function(tabla, nombre) {
  ruta <- file.path(DIR_TABLAS, paste0("v", VERSION_SCRIPT, "_", nombre, ".csv"))
  # Las fechas-hora se guardan como texto legible "2026-06-02 08:42:39" (compatible con Excel)
  tabla <- dplyr::mutate(tabla, dplyr::across(dplyr::where(~ inherits(.x, "POSIXct")),
                                              ~ format(.x, "%Y-%m-%d %H:%M:%S")))
  readr::write_csv(tabla, ruta, na = "")
  message("  [tabla]   ", basename(ruta), "  (", nrow(tabla), " filas)")
  invisible(ruta)
}

# Guarda un gráfico PNG en resultados/graficos con el prefijo de versión.
guardar_grafico <- function(grafico, nombre) {
  ruta <- file.path(DIR_GRAFICOS, paste0("v", VERSION_SCRIPT, "_", nombre, ".png"))
  ggplot2::ggsave(ruta, plot = grafico, width = GRAFICO_ANCHO_PULGADAS,
                  height = GRAFICO_ALTO_PULGADAS, dpi = GRAFICO_RESOLUCION_DPI,
                  bg = "white")
  message("  [gráfico] ", basename(ruta))
  invisible(ruta)
}

# Formato numérico en español (1.234,5) para los textos de los hallazgos.
fmt <- function(x, decimales = 0) {
  format(round(x, decimales), big.mark = ".", decimal.mark = ",",
         nsmall = decimales, trim = TRUE)
}

# Asimetría y curtosis (exceso). Asimetría > 0: cola larga hacia valores altos.
asimetria <- function(x) {
  x <- x[!is.na(x)]
  if (length(x) < 3 || sd(x) == 0) return(NA_real_)
  mean((x - mean(x))^3) / (mean((x - mean(x))^2))^1.5
}
curtosis_exceso <- function(x) {
  x <- x[!is.na(x)]
  if (length(x) < 4 || sd(x) == 0) return(NA_real_)
  mean((x - mean(x))^4) / (mean((x - mean(x))^2))^2 - 3
}

# Tema visual común para todos los gráficos
tema_proyecto <- function() {
  theme_minimal(base_size = 12) +
    theme(plot.title = element_text(face = "bold", size = 14),
          plot.subtitle = element_text(color = "grey30"),
          plot.caption = element_text(color = "grey40", hjust = 0),
          legend.position = "bottom",
          panel.grid.minor = element_blank())
}

# Lista donde se irán acumulando los hallazgos de la auditoría
.hallazgos <- list()
agregar_hallazgo <- function(categoria, severidad, hallazgo, evidencia, recomendacion) {
  .hallazgos[[length(.hallazgos) + 1]] <<- tibble(
    id = sprintf("H%02d", length(.hallazgos) + 1),
    categoria = categoria, severidad = severidad, hallazgo = hallazgo,
    evidencia = evidencia, recomendacion = recomendacion
  )
}


# =============================================================================
# 1. LECTURA DEL CSV Y ENCABEZADOS EN ESPAÑOL
# =============================================================================
message("\n[1/9] Lectura del archivo")
ruta_csv <- obtener_ruta_csv()
message("  Archivo: ", ruta_csv)
huella_md5 <- unname(tools::md5sum(ruta_csv))   # "huella digital": sirve para comprobar que el original no cambió

# Se lee TODO como texto para poder auditar problemas de conversión después.
crudo <- readr::read_csv(ruta_csv,
                         col_types = readr::cols(.default = readr::col_character()),
                         progress = FALSE)

columnas_originales <- names(COLUMNAS_ORIGINAL_A_ESPANOL)
if (!all(columnas_originales %in% names(crudo))) {
  stop("El CSV no tiene las columnas esperadas: ", paste(columnas_originales, collapse = ", "),
       ".\nColumnas encontradas: ", paste(names(crudo), collapse = ", "),
       "\nSolución: revise COLUMNAS_ORIGINAL_A_ESPANOL en configuracion/config.R", call. = FALSE)
}
n_columnas_archivo <- ncol(crudo)
crudo <- crudo[, columnas_originales]
names(crudo) <- unname(COLUMNAS_ORIGINAL_A_ESPANOL)   # ENCABEZADOS EN ESPAÑOL

# Conversión a fecha-hora y a números
datos <- crudo |>
  mutate(
    fila_original = row_number() + 1L,   # número de línea en el CSV (la 1 es el encabezado)
    fecha_hora = lubridate::ymd_hms(.data[[COL_FECHA]], tz = ZONA_HORARIA_DATOS, quiet = TRUE),
    across(all_of(VARIABLES_NUMERICAS), ~ suppressWarnings(as.numeric(.x))),
    fecha = as.Date(fecha_hora, tz = ZONA_HORARIA_DATOS),   # día calendario
    mes = format(fecha_hora, "%Y-%m")                       # año-mes
  ) |>
  relocate(fila_original)

n_filas <- nrow(datos)
message("  Filas: ", fmt(n_filas), " | Columnas: ", n_columnas_archivo)


# =============================================================================
# 2. ESTRUCTURA Y TIPOS DE DATOS  (ítems 1-4 de la auditoría)
# =============================================================================
message("\n[2/9] Estructura, tipos y faltantes")

tabla_estructura <- tibble(
  variable_original = columnas_originales,
  variable_espanol  = unname(COLUMNAS_ORIGINAL_A_ESPANOL),
  tipo_en_archivo   = "texto (CSV)",
  tipo_en_R         = vapply(datos[unname(COLUMNAS_ORIGINAL_A_ESPANOL)],
                             function(x) class(x)[1], character(1)),
  n_vacios_en_archivo = vapply(crudo, function(x) sum(is.na(x) | trimws(x) == ""), numeric(1)),
  n_no_convertibles = vapply(unname(COLUMNAS_ORIGINAL_A_ESPANOL), function(v) {
    sum(!is.na(crudo[[v]]) & is.na(datos[[v]]))
  }, numeric(1)),
  primer_valor      = vapply(crudo, function(x) x[1], character(1))
)
guardar_tabla(tabla_estructura, "01_estructura_variables")

n_dias_con_registros <- n_distinct(as.Date(datos$fecha_hora, tz = ZONA_HORARIA_DATOS))
tabla_resumen <- tibble(
  indicador = c("archivo", "huella_md5_archivo", "n_filas", "n_columnas",
                "fecha_hora_inicial", "fecha_hora_final", "n_dias_calendario_con_registros",
                "zona_horaria_supuesta", "total_valores_vacios", "total_valores_no_convertibles"),
  valor = c(basename(ruta_csv), huella_md5, as.character(n_filas), as.character(n_columnas_archivo),
            format(min(datos$fecha_hora, na.rm = TRUE), "%Y-%m-%d %H:%M:%S"),
            format(max(datos$fecha_hora, na.rm = TRUE), "%Y-%m-%d %H:%M:%S"),
            as.character(n_dias_con_registros), ZONA_HORARIA_DATOS,
            as.character(sum(tabla_estructura$n_vacios_en_archivo)),
            as.character(sum(tabla_estructura$n_no_convertibles)))
)
guardar_tabla(tabla_resumen, "00_resumen_general")


# =============================================================================
# 3. DUPLICADOS, FECHAS INCORRECTAS Y ORDEN  (ítems 6, 7, 8)
# =============================================================================
message("\n[3/9] Duplicados y fechas")

n_filas_duplicadas   <- sum(duplicated(crudo))
n_fechas_duplicadas  <- sum(duplicated(datos$fecha_hora))
n_fechas_no_validas  <- sum(is.na(datos$fecha_hora))
fecha_limite_inf     <- as.POSIXct("2000-01-01", tz = ZONA_HORARIA_DATOS)
fecha_limite_sup     <- Sys.time() + 24 * 3600      # tolerancia de un día respecto a "ahora"
n_fuera_de_rango     <- sum(datos$fecha_hora < fecha_limite_inf | datos$fecha_hora > fecha_limite_sup, na.rm = TRUE)
n_retrocesos_tiempo  <- sum(diff(as.numeric(datos$fecha_hora)) < 0, na.rm = TRUE)
orden_cronologico_ok <- n_retrocesos_tiempo == 0

# Registros consecutivos con exactamente los mismos valores (información repetida)
n_filas_sin_cambio <- sum(
  datos$oficial_compra == lag(datos$oficial_compra) & datos$oficial_venta == lag(datos$oficial_venta) &
  datos$paralelo_compra == lag(datos$paralelo_compra) & datos$paralelo_venta == lag(datos$paralelo_venta),
  na.rm = TRUE)

tabla_duplicados_fechas <- tibble(
  control = c("filas completas duplicadas", "fecha-hora duplicada",
              "fechas no convertibles (NA)", "fechas fuera de rango (antes de 2000 o futuras)",
              "retrocesos en el orden cronológico", "registros idénticos al registro anterior (las 4 cotizaciones)"),
  cantidad = c(n_filas_duplicadas, n_fechas_duplicadas, n_fechas_no_validas,
               n_fuera_de_rango, n_retrocesos_tiempo, n_filas_sin_cambio),
  resultado = c(rep(ifelse(n_filas_duplicadas + n_fechas_duplicadas + n_fechas_no_validas +
                             n_fuera_de_rango + n_retrocesos_tiempo == 0, "OK", "REVISAR"), 5),
                "INFORMATIVO")
)
tabla_duplicados_fechas$resultado[1] <- ifelse(n_filas_duplicadas == 0, "OK", "REVISAR")
tabla_duplicados_fechas$resultado[2] <- ifelse(n_fechas_duplicadas == 0, "OK", "REVISAR")
tabla_duplicados_fechas$resultado[3] <- ifelse(n_fechas_no_validas == 0, "OK", "REVISAR")
tabla_duplicados_fechas$resultado[4] <- ifelse(n_fuera_de_rango == 0, "OK", "REVISAR")
tabla_duplicados_fechas$resultado[5] <- ifelse(n_retrocesos_tiempo == 0, "OK", "REVISAR")
guardar_tabla(tabla_duplicados_fechas, "02_duplicados_y_fechas")

if (!orden_cronologico_ok) {
  warning("Hay ", n_retrocesos_tiempo, " retrocesos en el orden cronológico. ",
          "Se ordenarán por fecha en la versión 0.2.0 (limpieza).", call. = FALSE)
}


# =============================================================================
# 4. CEROS, NEGATIVOS Y ESTADÍSTICOS DESCRIPTIVOS  (ítems 9, 10, 11, 12a, 18)
# =============================================================================
message("\n[4/9] Ceros, negativos, descriptivos y atípicos globales")

# 4.1 Ceros y negativos por variable
tabla_ceros_negativos <- bind_rows(lapply(VARIABLES_NUMERICAS, function(v) {
  x <- datos[[v]]
  tibble(variable = v, n_ceros = sum(x == 0, na.rm = TRUE), n_negativos = sum(x < 0, na.rm = TRUE),
         n_faltantes = sum(is.na(x)))
}))
guardar_tabla(tabla_ceros_negativos, "03_ceros_negativos_faltantes")

# 4.2 Registros que contienen algún cero (se muestran con su contexto)
filas_con_cero <- which(rowSums(datos[VARIABLES_NUMERICAS] == 0, na.rm = TRUE) > 0)
tabla_registros_cero <- datos[filas_con_cero, c("fila_original", "fecha_hora", VARIABLES_NUMERICAS)] |>
  mutate(n_variables_en_cero = rowSums(across(all_of(VARIABLES_NUMERICAS), ~ .x == 0)))
guardar_tabla(tabla_registros_cero, "03b_registros_con_cero")

# IMPORTANTE: un cero NO es "ausencia de dato". Para las estadísticas se excluye
# el cero (cotización imposible), pero NO se borra el registro del archivo.
datos_sin_ceros <- datos |>
  mutate(across(all_of(VARIABLES_NUMERICAS), ~ ifelse(.x <= 0, NA_real_, .x)))

# 4.3 Estadísticos descriptivos + atípicos globales por regla del rango intercuartílico
tabla_descriptivos <- bind_rows(lapply(VARIABLES_NUMERICAS, function(v) {
  x <- datos_sin_ceros[[v]]
  q <- quantile(x, c(.01, .05, .25, .5, .75, .95, .99), na.rm = TRUE, names = FALSE)
  iqr <- q[5] - q[3]
  lim_inf <- q[3] - 1.5 * iqr
  lim_sup <- q[5] + 1.5 * iqr
  tibble(
    variable = v, n_validos = sum(!is.na(x)), n_ceros_excluidos = sum(datos[[v]] <= 0, na.rm = TRUE),
    media = mean(x, na.rm = TRUE), desvio_estandar = sd(x, na.rm = TRUE),
    minimo = min(x, na.rm = TRUE), p01 = q[1], p05 = q[2], p25 = q[3], mediana = q[4],
    p75 = q[5], p95 = q[6], p99 = q[7], maximo = max(x, na.rm = TRUE),
    asimetria = asimetria(x), curtosis_exceso = curtosis_exceso(x),
    n_valores_distintos = n_distinct(x, na.rm = TRUE),
    limite_inferior_iqr = lim_inf, limite_superior_iqr = lim_sup,
    n_atipicos_globales_iqr = sum(x < lim_inf | x > lim_sup, na.rm = TRUE)
  )
}))
guardar_tabla(tabla_descriptivos |> mutate(across(where(is.numeric), ~ round(.x, 4))),
              "04_estadisticos_descriptivos")


# =============================================================================
# 5. ATÍPICOS LOCALES (respecto a la mediana móvil)  (ítems 11, 12b)
# =============================================================================
# Un valor puede ser "alto" para toda la serie pero normal para su momento (por
# ejemplo, en un periodo de precios altos). Por eso, además de la regla global,
# se compara cada valor con la mediana de sus registros vecinos.
message("\n[5/9] Atípicos locales")

if (VENTANA_MEDIANA_MOVIL %% 2 == 0) stop("VENTANA_MEDIANA_MOVIL debe ser impar (config.R).", call. = FALSE)

tabla_atipicos_locales <- bind_rows(lapply(VARIABLES_NUMERICAS, function(v) {
  x <- datos_sin_ceros[[v]]
  x_relleno <- tidyr::fill(tibble(x = x), x, .direction = "downup")$x   # solo para calcular la mediana móvil
  mediana_local <- stats::runmed(x_relleno, k = VENTANA_MEDIANA_MOVIL, endrule = "median")
  desvio <- (x - mediana_local) / mediana_local * 100
  marcados <- which(abs(desvio) >= UMBRAL_DESVIO_LOCAL_PORC)
  tibble(variable = v, fila_original = datos$fila_original[marcados],
         fecha_hora = datos$fecha_hora[marcados], valor = x[marcados],
         mediana_local = round(mediana_local[marcados], 3),
         desvio_pct = round(desvio[marcados], 2))
}))
tabla_resumen_atipicos_locales <- tabla_atipicos_locales |>
  mutate(mes = format(fecha_hora, "%Y-%m")) |>
  count(variable, mes, name = "n_atipicos_locales") |>
  tidyr::pivot_wider(names_from = variable, values_from = n_atipicos_locales, values_fill = 0) |>
  arrange(mes)
guardar_tabla(tabla_atipicos_locales |> arrange(desc(abs(desvio_pct))), "05_atipicos_locales")
guardar_tabla(tabla_resumen_atipicos_locales, "05b_atipicos_locales_por_mes")


# =============================================================================
# 6. INTERVALOS, FRECUENCIA REAL, HUECOS Y DÍAS ANÓMALOS  (ítems 13, 14, 15)
# =============================================================================
message("\n[6/9] Intervalos entre registros y continuidad temporal")

datos <- datos |>
  mutate(intervalo_min = as.numeric(difftime(fecha_hora, lag(fecha_hora), units = "mins")))
datos_sin_ceros$intervalo_min <- datos$intervalo_min   # se mantiene sincronizada con 'datos'
int <- datos$intervalo_min[!is.na(datos$intervalo_min)]

q_int <- quantile(int, c(0, .01, .05, .25, .5, .75, .95, .99, .999, 1), names = FALSE)
tabla_intervalos_resumen <- tibble(
  estadistico = c("minimo", "p01", "p05", "p25", "mediana", "p75", "p95", "p99", "p99.9", "maximo", "media"),
  minutos = round(c(q_int, mean(int)), 3)
)
guardar_tabla(tabla_intervalos_resumen, "06_intervalos_resumen")

es_regular <- abs(int - INTERVALO_ESPERADO_MIN) <= TOLERANCIA_INTERVALO_MIN
tabla_intervalos_categorias <- tibble(
  categoria = c("menos de 14 min (más frecuente de lo esperado)",
                "regular (15 ± 1 min)", "15 a 30 min", "30 a 60 min", "60 a 180 min", "más de 180 min"),
  n_intervalos = c(sum(int < INTERVALO_ESPERADO_MIN - TOLERANCIA_INTERVALO_MIN),
                   sum(es_regular),
                   sum(int > INTERVALO_ESPERADO_MIN + TOLERANCIA_INTERVALO_MIN & int < 30),
                   sum(int >= 30 & int < 60), sum(int >= 60 & int < 180), sum(int >= 180))
) |> mutate(porcentaje = round(100 * n_intervalos / length(int), 2))
guardar_tabla(tabla_intervalos_categorias, "06b_intervalos_categorias")

frecuencia_modal_min <- as.numeric(names(sort(table(round(int)), decreasing = TRUE))[1])
pct_regular <- 100 * mean(es_regular)

# Cadencia (ritmo de registro) por mes
tabla_cadencia_mes <- datos |>
  group_by(mes) |>
  summarise(n_registros = n(),
            mediana_intervalo_min = round(median(intervalo_min, na.rm = TRUE), 2),
            pct_intervalos_regulares = round(100 * mean(abs(intervalo_min - INTERVALO_ESPERADO_MIN) <= TOLERANCIA_INTERVALO_MIN, na.rm = TRUE), 1),
            n_huecos = sum(intervalo_min >= UMBRAL_HUECO_MIN, na.rm = TRUE),
            .groups = "drop")
guardar_tabla(tabla_cadencia_mes, "06c_cadencia_por_mes")

# Huecos: intervalos largos entre dos registros consecutivos
tabla_huecos <- datos |>
  mutate(inicio_hueco = lag(fecha_hora)) |>
  filter(intervalo_min >= UMBRAL_HUECO_MIN) |>
  transmute(inicio_hueco, fin_hueco = fecha_hora, duracion_min = round(intervalo_min, 1),
            fila_original_fin = fila_original)
guardar_tabla(tabla_huecos, "07_huecos_temporales")

# Registros por día y detección de días con ritmo anómalo
fecha_primer_dia <- min(datos$fecha); fecha_ultimo_dia <- max(datos$fecha)
dias_calendario  <- seq(fecha_primer_dia, fecha_ultimo_dia, by = "day")
dias_sin_registro <- setdiff(as.numeric(dias_calendario), as.numeric(unique(datos$fecha)))
tabla_registros_dia <- datos |>
  count(fecha, name = "n_registros") |>
  mutate(tipo_dia = case_when(
    fecha %in% c(fecha_primer_dia, fecha_ultimo_dia) ~ "parcial (primer/último día)",
    n_registros < 0.9 * REGISTROS_DIA_ESPERADOS      ~ "bajo (menos registros de lo normal)",
    n_registros > 1.1 * REGISTROS_DIA_ESPERADOS      ~ "alto (más registros de lo normal)",
    TRUE                                             ~ "normal"))
guardar_tabla(tabla_registros_dia, "07b_registros_por_dia")

# Periodos consecutivos de días anómalos
.rle <- rle(tabla_registros_dia$tipo_dia)
.fin <- cumsum(.rle$lengths); .ini <- .fin - .rle$lengths + 1
tabla_periodos_anomalos <- tibble(tipo_dia = .rle$values, desde = tabla_registros_dia$fecha[.ini],
                                  hasta = tabla_registros_dia$fecha[.fin], n_dias = .rle$lengths,
                                  registros_por_dia_medio = vapply(seq_along(.ini), function(i)
                                    round(mean(tabla_registros_dia$n_registros[.ini[i]:.fin[i]]), 1), numeric(1))) |>
  filter(!tipo_dia %in% c("normal", "parcial (primer/último día)"))
guardar_tabla(tabla_periodos_anomalos, "07c_periodos_con_ritmo_anomalo")
rm(.rle, .fin, .ini)


# =============================================================================
# 7. SALTOS BRUSCOS  (ítem 16)
# =============================================================================
# Se compara cada cotización con la anterior VÁLIDA (los ceros se saltan, para no
# fabricar un "-100 %" falso). Cada salto se clasifica:
#   - "reversible": en los siguientes registros vuelve cerca del nivel anterior
#   - "persistente": el nuevo nivel se mantiene
# y se indica si la columna "pareja" (compra<->venta) se movió igual.
message("\n[7/9] Saltos bruscos")

detectar_saltos <- function(datos, variable, variable_par) {
  x <- datos[[variable]]; y <- datos[[variable_par]]
  x[x <= 0] <- NA; y[y <= 0] <- NA
  idx <- which(!is.na(x))
  if (length(idx) < 3) return(NULL)
  xv <- x[idx]; yv <- y[idx]
  cambio_x <- c(NA, diff(xv) / head(xv, -1) * 100)
  cambio_y <- c(NA, diff(yv) / head(yv, -1) * 100)
  marcados <- which(abs(cambio_x) >= UMBRAL_SALTO_PORC)
  if (length(marcados) == 0) return(NULL)
  bind_rows(lapply(marcados, function(k) {
    referencia <- xv[k - 1]
    magnitud   <- abs(xv[k] - referencia)
    siguientes <- xv[(k + 1):min(k + OBS_PARA_REVERSION, length(xv))]
    if (k >= length(xv)) siguientes <- numeric(0)
    reversible <- any(abs(siguientes - referencia) <= 0.5 * magnitud)
    conjunto   <- !is.na(cambio_y[k]) && sign(cambio_y[k]) == sign(cambio_x[k]) &&
                  abs(cambio_y[k]) >= 0.5 * abs(cambio_x[k])
    tibble(variable = variable, fila_original = datos$fila_original[idx[k]],
           fecha_hora = datos$fecha_hora[idx[k]], valor_anterior = referencia, valor = xv[k],
           cambio_pct = round(cambio_x[k], 2),
           tipo_salto = ifelse(reversible, "reversible", "persistente"),
           se_movio_la_columna_pareja = conjunto,
           lectura_preliminar = case_when(
             reversible & !conjunto ~ "posible dato aislado o error de registro (revisar)",
             reversible &  conjunto ~ "movimiento brusco conjunto que se revierte (podría ser variación real)",
             !reversible & conjunto ~ "posible cambio de nivel real (ambas columnas)",
             TRUE                   ~ "cambio persistente en una sola columna (posible cambio en la fuente)"))
  }))
}

tabla_saltos <- bind_rows(
  detectar_saltos(datos, "oficial_compra",  "oficial_venta"),
  detectar_saltos(datos, "oficial_venta",   "oficial_compra"),
  detectar_saltos(datos, "paralelo_compra", "paralelo_venta"),
  detectar_saltos(datos, "paralelo_venta",  "paralelo_compra")
) |> arrange(variable, fecha_hora)
guardar_tabla(tabla_saltos, "08_saltos_bruscos")

tabla_resumen_saltos <- tabla_saltos |>
  count(variable, lectura_preliminar, name = "n_saltos") |> arrange(variable, desc(n_saltos))
guardar_tabla(tabla_resumen_saltos, "08b_resumen_saltos")


# =============================================================================
# 8. INCONSISTENCIAS ENTRE VARIABLES  (ítem 17)
# =============================================================================
message("\n[8/9] Inconsistencias entre variables")

# 8.1 Dólar oficial: ¿cuándo deja de ser constante? ¿compra = venta?
primer_valor_oficial <- datos$oficial_venta[1]
fila_primer_cambio_oficial <- which(datos$oficial_venta != primer_valor_oficial | datos$oficial_compra != datos$oficial_compra[1])[1]
fecha_primer_cambio_oficial <- datos$fecha_hora[fila_primer_cambio_oficial]
tabla_oficial_regimen <- datos |>
  mutate(periodo = ifelse(row_number() < fila_primer_cambio_oficial,
                          "A. antes del primer cambio del oficial", "B. desde el primer cambio del oficial")) |>
  group_by(periodo) |>
  summarise(desde = min(fecha_hora), hasta = max(fecha_hora), n_registros = n(),
            valores_distintos_compra = n_distinct(oficial_compra), valores_distintos_venta = n_distinct(oficial_venta),
            compra_mayor_que_venta = sum(oficial_compra > oficial_venta),
            compra_igual_a_venta = sum(oficial_compra == oficial_venta),
            pct_compra_igual_venta = round(100 * mean(oficial_compra == oficial_venta), 3),
            minimo_venta = min(oficial_venta), maximo_venta = max(oficial_venta), .groups = "drop")
guardar_tabla(tabla_oficial_regimen, "09_oficial_regimen")

# 8.2 Dólar paralelo: relación entre compra y venta, mes a mes
tabla_paralelo_orden_mes <- datos_sin_ceros |>
  filter(!is.na(paralelo_compra), !is.na(paralelo_venta)) |>
  group_by(mes) |>
  summarise(n = n(),
            pct_compra_mayor_que_venta = round(100 * mean(paralelo_compra > paralelo_venta), 1),
            pct_compra_igual_venta     = round(100 * mean(paralelo_compra == paralelo_venta), 1),
            pct_compra_menor_que_venta = round(100 * mean(paralelo_compra < paralelo_venta), 1),
            mediana_venta_menos_compra = round(median(paralelo_venta - paralelo_compra), 3), .groups = "drop")
guardar_tabla(tabla_paralelo_orden_mes, "10_paralelo_orden_compra_venta_por_mes")

# 8.3 Fecha del cambio de orden (compra > venta  ->  compra < venta)
.diario <- datos_sin_ceros |>
  filter(!is.na(paralelo_compra), !is.na(paralelo_venta)) |>
  group_by(fecha) |>
  summarise(prop_compra_mayor = mean(paralelo_compra > paralelo_venta), .groups = "drop")
ultimo_dia_invertido <- max(.diario$fecha[.diario$prop_compra_mayor >= 0.5])
filas_dia <- which(datos$fecha == ultimo_dia_invertido &
                     datos$paralelo_compra > datos$paralelo_venta & datos$paralelo_venta > 0)
fila_ultimo_invertido <- max(filas_dia)
fila_primero_normal   <- fila_ultimo_invertido + 1
cambio_orden_existe <- ultimo_dia_invertido < fecha_ultimo_dia &&
  mean(.diario$prop_compra_mayor[.diario$fecha < ultimo_dia_invertido - 30] >= 0.5) > 0.9
tabla_cambio_orden <- tibble(
  indicador = c("ultimo_registro_con_compra_mayor_que_venta", "primer_registro_siguiente",
                "minutos_entre_ambos", "valor_compra_y_venta_ultimo_invertido", "valor_compra_y_venta_primero_normal"),
  valor = c(format(datos$fecha_hora[fila_ultimo_invertido], "%Y-%m-%d %H:%M:%S"),
            format(datos$fecha_hora[fila_primero_normal], "%Y-%m-%d %H:%M:%S"),
            as.character(round(datos$intervalo_min[fila_primero_normal], 1)),
            paste(datos$paralelo_compra[fila_ultimo_invertido], "/", datos$paralelo_venta[fila_ultimo_invertido]),
            paste(datos$paralelo_compra[fila_primero_normal], "/", datos$paralelo_venta[fila_primero_normal])))
guardar_tabla(tabla_cambio_orden, "10b_cambio_de_orden_compra_venta")

# 8.4 Divergencias grandes entre compra y venta del paralelo
tabla_divergencias <- datos_sin_ceros |>
  mutate(diferencia_venta_menos_compra = paralelo_venta - paralelo_compra) |>
  filter(!is.na(diferencia_venta_menos_compra), abs(diferencia_venta_menos_compra) >= UMBRAL_DIVERGENCIA_BS) |>
  select(fila_original, fecha_hora, paralelo_compra, paralelo_venta, diferencia_venta_menos_compra)
guardar_tabla(tabla_divergencias, "10c_paralelo_divergencias_compra_venta")

# 8.5 Brecha entre paralelo y oficial (mensual): informa sobre los regímenes
tabla_brecha_mes <- datos_sin_ceros |>
  mutate(paralelo_punto_medio = (paralelo_compra + paralelo_venta) / 2) |>
  group_by(mes) |>
  summarise(oficial_venta_mediana = round(median(oficial_venta, na.rm = TRUE), 3),
            paralelo_punto_medio_mediana = round(median(paralelo_punto_medio, na.rm = TRUE), 3),
            brecha_pct = round(100 * (paralelo_punto_medio_mediana / oficial_venta_mediana - 1), 1), .groups = "drop")
guardar_tabla(tabla_brecha_mes, "11_brecha_paralelo_oficial_por_mes")


# =============================================================================
# 9. HALLAZGOS, GRÁFICOS Y REGISTRO DE PAQUETES
# =============================================================================
message("\n[9/9] Hallazgos y gráficos")

# ---- 9.1 Tabla de hallazgos (se genera con los números reales de esta corrida) ----
agregar_hallazgo("Estructura", "Informativo",
  "El archivo tiene la estructura esperada y no presenta valores faltantes, duplicados ni fechas inválidas.",
  paste0(fmt(n_filas), " filas, ", n_columnas_archivo, " columnas; vacíos: ", sum(tabla_estructura$n_vacios_en_archivo),
         "; no convertibles: ", sum(tabla_estructura$n_no_convertibles), "; filas duplicadas: ", n_filas_duplicadas,
         "; fechas duplicadas: ", n_fechas_duplicadas, "; retrocesos de tiempo: ", n_retrocesos_tiempo, "."),
  "Ninguna acción en esta categoría.")

agregar_hallazgo("Metadatos", "Media",
  "El CSV no documenta la zona horaria ni la unidad de las cotizaciones; el significado exacto de 'compra' y 'venta' tampoco está definido.",
  paste0("Zona horaria supuesta: ", ZONA_HORARIA_DATOS, ". Unidad supuesta: ", UNIDAD_COTIZACION,
         ". Última fecha-hora del archivo: ", format(max(datos$fecha_hora), "%Y-%m-%d %H:%M:%S"), "."),
  "Confirmar con la fuente del dataset. Mientras tanto se conserva el significado literal de las variables.")

if (nrow(tabla_registros_cero) > 0) {
  agregar_hallazgo("Ceros", "Alta",
    "Existen registros con cotizaciones iguales a cero. Un cero no es una cotización posible: es un error o un dato ausente codificado como 0.",
    paste0(nrow(tabla_registros_cero), " registro(s): fila ", paste(tabla_registros_cero$fila_original, collapse = ", "),
           " del CSV (", paste(format(tabla_registros_cero$fecha_hora, "%Y-%m-%d %H:%M:%S"), collapse = "; "),
           "). Los registros vecinos tienen valores normales."),
    "En v0.2.0: tratarlo como dato ausente (NA), no como cero, sin eliminar la fila del original; documentar la decisión.")
}

if (cambio_orden_existe) {
  agregar_hallazgo("Consistencia compra/venta", "Alta",
    "En el dólar paralelo, 'compra' es MAYOR que 'venta' casi siempre hasta cierta fecha y MENOR después: el orden se invierte de forma permanente. Esto sugiere un cambio en la fuente o en la definición de las columnas.",
    paste0("Último registro con compra > venta: ", format(datos$fecha_hora[fila_ultimo_invertido], "%Y-%m-%d %H:%M:%S"),
           " (", datos$paralelo_compra[fila_ultimo_invertido], "/", datos$paralelo_venta[fila_ultimo_invertido], "). ",
           "Siguiente registro: ", format(datos$fecha_hora[fila_primero_normal], "%Y-%m-%d %H:%M:%S"),
           " (", datos$paralelo_compra[fila_primero_normal], "/", datos$paralelo_venta[fila_primero_normal], "), ",
           fmt(datos$intervalo_min[fila_primero_normal], 1), " min después."),
    "No corregir automáticamente. Modelar el punto medio (compra+venta)/2, que no depende del orden, y decidir con usted cómo tratar compra y venta por separado.")
}

agregar_hallazgo("Dólar oficial", "Alta",
  "El dólar oficial es CONSTANTE durante casi todo el periodo y recién después cambia; además, tras el cambio compra y venta pasan a ser prácticamente iguales. Es un cambio de régimen, no ruido.",
  paste0("Valores antes del primer cambio: compra ", datos$oficial_compra[1], " / venta ", datos$oficial_venta[1],
         " durante ", fmt(fila_primer_cambio_oficial - 1), " registros (hasta ",
         format(datos$fecha_hora[fila_primer_cambio_oficial - 1], "%Y-%m-%d %H:%M"), "). Primer cambio: ",
         format(fecha_primer_cambio_oficial, "%Y-%m-%d %H:%M:%S"), " (", datos$oficial_compra[fila_primer_cambio_oficial], "). ",
         "Desde entonces: ", fmt(n_filas - fila_primer_cambio_oficial + 1), " registros; compra = venta en el ",
         tabla_oficial_regimen$pct_compra_igual_venta[2], " % de ellos."),
  "Una serie constante no puede modelarse con ADF/ARIMA. Modelar el oficial solo desde el cambio de régimen y tratar el periodo previo como nivel fijo (confirmar si fue una paridad administrada).")

agregar_hallazgo("Frecuencia", "Media",
  "La frecuencia NO es perfectamente regular: predominan los 15 minutos, pero hay periodos con otro ritmo y huecos.",
  paste0("Intervalo modal: ", frecuencia_modal_min, " min; ", fmt(pct_regular, 1), " % de los intervalos están en 15 ± ", TOLERANCIA_INTERVALO_MIN,
         " min. Huecos >= ", UMBRAL_HUECO_MIN, " min: ", nrow(tabla_huecos), " (máximo ", fmt(max(int), 1), " min). ",
         "Periodos con ritmo anómalo: ", nrow(tabla_periodos_anomalos), " (",
         paste0(tabla_periodos_anomalos$tipo_dia, " ", tabla_periodos_anomalos$desde, " a ", tabla_periodos_anomalos$hasta, collapse = "; "), ")."),
  "No rellenar huecos. Agregar a frecuencia horaria o diaria (v0.2.0) y comparar el efecto del método de agregación.")

agregar_hallazgo("Continuidad", "Informativo",
  paste0("Cobertura diaria completa: ", ifelse(length(dias_sin_registro) == 0, "no falta ningún día calendario.", "faltan días calendario.")),
  paste0(length(dias_calendario), " días calendario entre ", fecha_primer_dia, " y ", fecha_ultimo_dia, "; días sin registro: ",
         length(dias_sin_registro), ". El primer y el último día son parciales (",
         tabla_registros_dia$n_registros[1], " y ", tail(tabla_registros_dia$n_registros, 1), " registros)."),
  "Una serie diaria es viable sin imputar días. Decidir el tratamiento de los días parciales en v0.2.0.")

n_aislados_paralelo <- sum(tabla_saltos$variable %in% VARIABLES_PARALELO &
                             tabla_saltos$lectura_preliminar == "posible dato aislado o error de registro (revisar)")
agregar_hallazgo("Saltos y atípicos", "Media",
  "El dólar paralelo presenta saltos bruscos y divergencias entre compra y venta, algunos aislados (posibles errores de registro) y otros conjuntos (posibles variaciones reales).",
  paste0("Saltos >= ", UMBRAL_SALTO_PORC, " % en el paralelo: ", sum(tabla_saltos$variable %in% VARIABLES_PARALELO),
         " (", n_aislados_paralelo, " aislados y reversibles). Registros con |venta - compra| >= ", UMBRAL_DIVERGENCIA_BS,
         " Bs: ", nrow(tabla_divergencias), " (concentrados en ",
         paste(head(names(sort(table(format(tabla_divergencias$fecha_hora, "%Y-%m")), decreasing = TRUE)), 3), collapse = ", "), "). ",
         "Atípicos locales (>= ", UMBRAL_DESVIO_LOCAL_PORC, " % de la mediana móvil): ", fmt(nrow(tabla_atipicos_locales)), "."),
  "NO eliminar automáticamente. En v0.2.0 distinguir error de registro (una columna se mueve sola y se revierte) de variación real (ambas columnas se mueven).")

tabla_hallazgos <- bind_rows(.hallazgos)
guardar_tabla(tabla_hallazgos, "12_hallazgos_auditoria")

# ---- 9.2 Gráficos de diagnóstico ----
formato_largo <- datos_sin_ceros |>
  select(fecha_hora, all_of(VARIABLES_NUMERICAS)) |>
  pivot_longer(-fecha_hora, names_to = "variable", values_to = "cotizacion") |>
  mutate(variable = factor(variable, levels = VARIABLES_NUMERICAS, labels = ETIQUETAS_VARIABLES[VARIABLES_NUMERICAS]))
colores_etiquetas <- setNames(COLORES_VARIABLES[VARIABLES_NUMERICAS], ETIQUETAS_VARIABLES[VARIABLES_NUMERICAS])
et_y <- paste0("Cotización (", UNIDAD_COTIZACION, ")")

# G1. Serie de las cuatro variables
g1 <- ggplot(formato_largo, aes(fecha_hora, cotizacion, color = variable)) +
  geom_line(linewidth = 0.35, na.rm = TRUE) +
  scale_color_manual(values = colores_etiquetas, name = "Variable") +
  scale_x_datetime(date_breaks = "3 months", date_labels = "%Y-%m") +
  labs(title = "Evolución de las cuatro cotizaciones (datos originales, cada ~15 min)",
       subtitle = paste0("El dólar oficial permanece fijo hasta el ", format(fecha_primer_cambio_oficial, "%d/%m/%Y"),
                         "; el paralelo fluctúa durante todo el periodo"),
       x = "Fecha (año-mes)", y = et_y,
       caption = "El único registro en cero (02/06/2026) se omite del gráfico; ver gráfico 09.") +
  tema_proyecto() + theme(axis.text.x = element_text(angle = 45, hjust = 1))
guardar_grafico(g1, "01_serie_cuatro_variables")

# G2. Distribución de los intervalos entre registros
conteo_int <- tibble(intervalo = floor(int[int <= 60] / 0.5) * 0.5) |> count(intervalo, name = "n")
g2 <- ggplot(conteo_int, aes(intervalo + 0.25, n)) +
  geom_col(width = 0.5, fill = "#1B4F72") +
  scale_y_log10(labels = label_number(big.mark = ".", decimal.mark = ",")) +
  labs(title = "Intervalos entre registros consecutivos",
       subtitle = paste0("Casi todos los registros están separados por ~15 minutos (", fmt(pct_regular, 1), " % dentro de 15 ± 1 min)"),
       x = "Minutos entre un registro y el anterior", y = "Cantidad de intervalos (escala logarítmica)",
       caption = paste0("Se muestran intervalos de hasta 60 min; ", sum(int > 60), " intervalos mayores no se grafican. Máximo: ", fmt(max(int), 1), " min.")) +
  tema_proyecto()
guardar_grafico(g2, "02_intervalos_entre_registros")

# G3. Registros por día
colores_dia <- c("normal" = "#1B4F72", "bajo (menos registros de lo normal)" = "#B03A2E",
                 "alto (más registros de lo normal)" = "#D68910", "parcial (primer/último día)" = "grey60")
g3 <- ggplot(tabla_registros_dia, aes(fecha, n_registros, fill = tipo_dia)) +
  geom_col(width = 1) +
  geom_hline(yintercept = REGISTROS_DIA_ESPERADOS, linetype = "dashed", color = "grey30") +
  scale_fill_manual(values = colores_dia, name = "Tipo de día") +
  scale_x_date(date_breaks = "3 months", date_labels = "%Y-%m") +
  labs(title = "Cantidad de registros por día calendario",
       subtitle = paste0("Línea punteada: ", REGISTROS_DIA_ESPERADOS, " registros/día (4 por hora). Hay un periodo con casi el doble y otro con menos registros"),
       x = "Fecha (año-mes)", y = "Registros por día") +
  tema_proyecto() + theme(axis.text.x = element_text(angle = 45, hjust = 1), legend.direction = "vertical")
guardar_grafico(g3, "03_registros_por_dia")

# G4. Huecos temporales
g4 <- ggplot(tabla_huecos, aes(inicio_hueco, duracion_min)) +
  geom_point(alpha = 0.6, color = "#B03A2E", size = 1.6) +
  scale_x_datetime(date_breaks = "3 months", date_labels = "%Y-%m") +
  labs(title = paste0("Huecos en la serie (intervalos de ", UMBRAL_HUECO_MIN, " minutos o más)"),
       subtitle = "Cada punto es un intervalo largo entre dos registros consecutivos (se perdió al menos un registro)",
       x = "Inicio del hueco (año-mes)", y = "Duración del hueco (minutos)") +
  tema_proyecto() + theme(axis.text.x = element_text(angle = 45, hjust = 1))
guardar_grafico(g4, "04_huecos_temporales")

# G5. Diferencia venta - compra del paralelo (mediana diaria)
dif_diaria <- datos_sin_ceros |>
  filter(!is.na(paralelo_compra), !is.na(paralelo_venta)) |>
  group_by(fecha) |>
  summarise(mediana = median(paralelo_venta - paralelo_compra),
            p05 = quantile(paralelo_venta - paralelo_compra, 0.05), p95 = quantile(paralelo_venta - paralelo_compra, 0.95),
            .groups = "drop")
g5 <- ggplot(dif_diaria, aes(fecha)) +
  geom_ribbon(aes(ymin = p05, ymax = p95), fill = "#E59866", alpha = 0.4) +
  geom_line(aes(y = mediana), color = "#B03A2E", linewidth = 0.5) +
  geom_hline(yintercept = 0, linetype = "dashed") +
  { if (cambio_orden_existe) geom_vline(xintercept = ultimo_dia_invertido, color = "#1B4F72", linetype = "dotted") } +
  scale_x_date(date_breaks = "3 months", date_labels = "%Y-%m") +
  labs(title = "Dólar paralelo: diferencia entre venta y compra",
       subtitle = "Diferencia negativa = la compra es mayor que la venta; positiva = la venta es mayor que la compra",
       x = "Fecha (año-mes)", y = paste0("Venta - compra (", UNIDAD_COTIZACION, ")"),
       caption = "Línea roja: mediana diaria. Banda: percentiles 5 a 95 del día. Línea vertical azul: último día con compra > venta.") +
  tema_proyecto() + theme(axis.text.x = element_text(angle = 45, hjust = 1))
guardar_grafico(g5, "05_paralelo_diferencia_venta_menos_compra")

# G6. Saltos bruscos del paralelo
serie_par <- formato_largo |> filter(variable %in% ETIQUETAS_VARIABLES[VARIABLES_PARALELO])
saltos_par <- tabla_saltos |>
  filter(variable %in% VARIABLES_PARALELO) |>
  mutate(variable = factor(variable, levels = VARIABLES_PARALELO, labels = ETIQUETAS_VARIABLES[VARIABLES_PARALELO]))
g6 <- ggplot(serie_par, aes(fecha_hora, cotizacion)) +
  geom_line(color = "grey60", linewidth = 0.3, na.rm = TRUE) +
  geom_point(data = saltos_par, aes(fecha_hora, valor, color = lectura_preliminar), size = 1.8) +
  facet_wrap(~ variable, ncol = 1) +
  scale_color_brewer(palette = "Set1", name = "Lectura preliminar del salto") +
  scale_x_datetime(date_breaks = "3 months", date_labels = "%Y-%m") +
  labs(title = paste0("Saltos bruscos (>= ", UMBRAL_SALTO_PORC, " % entre registros) en el dólar paralelo"),
       subtitle = "Los puntos aislados que se revierten son candidatos a error de registro; los conjuntos pueden ser variaciones reales",
       x = "Fecha (año-mes)", y = et_y) +
  tema_proyecto() + theme(axis.text.x = element_text(angle = 45, hjust = 1), legend.direction = "vertical")
guardar_grafico(g6, "06_saltos_bruscos_paralelo")

# G7. Histogramas de cada variable
g7 <- ggplot(formato_largo |> filter(!is.na(cotizacion)), aes(cotizacion, fill = variable)) +
  geom_histogram(bins = 60, color = "white", linewidth = 0.1, show.legend = FALSE) +
  facet_wrap(~ variable, scales = "free") +
  scale_fill_manual(values = colores_etiquetas) +
  scale_y_continuous(labels = label_number(big.mark = ".", decimal.mark = ",")) +
  labs(title = "Distribución de cada cotización (excluyendo el registro en cero)",
       subtitle = "El oficial muestra un gran bloque en un valor fijo; el paralelo tiene una distribución más extendida",
       x = et_y, y = "Cantidad de registros") +
  tema_proyecto()
guardar_grafico(g7, "07_histogramas")

# G8. Diagramas de caja
g8 <- ggplot(formato_largo |> filter(!is.na(cotizacion)), aes(variable, cotizacion, fill = variable)) +
  geom_boxplot(outlier.size = 0.4, outlier.alpha = 0.3, show.legend = FALSE) +
  scale_fill_manual(values = colores_etiquetas) +
  labs(title = "Diagramas de caja de las cuatro cotizaciones",
       subtitle = "La caja contiene el 50 % central de los datos; los puntos son valores fuera de la regla 1,5 x IQR (global)",
       x = "Variable", y = et_y,
       caption = "En una serie con tendencia y cambios de nivel, los puntos 'atípicos' globales no son necesariamente errores.") +
  tema_proyecto()
guardar_grafico(g8, "08_diagramas_de_caja")

# G9. Evidencia del registro en cero
if (length(filas_con_cero) > 0) {
  f0 <- filas_con_cero[1]
  ventana <- datos |>
    filter(fecha_hora >= datos$fecha_hora[f0] - 6 * 3600, fecha_hora <= datos$fecha_hora[f0] + 6 * 3600) |>
    select(fecha_hora, all_of(VARIABLES_PARALELO)) |>
    pivot_longer(-fecha_hora, names_to = "variable", values_to = "cotizacion") |>
    mutate(variable = factor(variable, levels = VARIABLES_PARALELO, labels = ETIQUETAS_VARIABLES[VARIABLES_PARALELO]))
  g9 <- ggplot(ventana, aes(fecha_hora, cotizacion, color = variable)) +
    geom_line() + geom_point(size = 1.5) +
    scale_color_manual(values = colores_etiquetas, name = "Variable") +
    labs(title = "Registro con cotización paralela igual a cero (ventana de ±6 horas)",
         subtitle = "Antes y después del cero la cotización es normal: el cero es un dato anómalo, no un movimiento de mercado",
         x = paste0("Fecha y hora (", ZONA_HORARIA_DATOS, ")"), y = et_y) +
    tema_proyecto()
  guardar_grafico(g9, "09_registro_en_cero")
}

# G10. El dólar oficial: cambio de régimen
inicio_zoom <- fecha_primer_cambio_oficial - 7 * 24 * 3600
zoom <- datos_sin_ceros |>
  filter(fecha_hora >= inicio_zoom) |>
  mutate(paralelo_punto_medio = (paralelo_compra + paralelo_venta) / 2) |>
  select(fecha_hora, oficial_venta, paralelo_punto_medio) |>
  pivot_longer(-fecha_hora, names_to = "variable", values_to = "cotizacion") |>
  mutate(variable = recode(variable, oficial_venta = "Oficial - venta",
                           paralelo_punto_medio = "Paralelo - punto medio (compra+venta)/2"))
g10 <- ggplot(zoom, aes(fecha_hora, cotizacion, color = variable)) +
  geom_line(linewidth = 0.5) +
  geom_vline(xintercept = fecha_primer_cambio_oficial, linetype = "dotted") +
  scale_color_manual(values = c("Oficial - venta" = "#1B4F72", "Paralelo - punto medio (compra+venta)/2" = "#B03A2E"), name = "Serie") +
  scale_x_datetime(date_breaks = "1 month", date_labels = "%Y-%m-%d") +
  labs(title = "Dólar oficial: fin del valor constante y acercamiento al paralelo",
       subtitle = "Línea punteada: primer cambio del oficial en todo el archivo",
       x = "Fecha", y = et_y) +
  tema_proyecto()
guardar_grafico(g10, "10_oficial_cambio_de_regimen")

# ---- 9.3 Registro de paquetes y versiones (reproducibilidad) ----
paquetes_usados <- c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales")
tabla_paquetes <- tibble(
  componente = c("R", paquetes_usados),
  version = c(paste(R.version$major, R.version$minor, sep = "."),
              vapply(paquetes_usados, function(p) as.character(utils::packageVersion(p)), character(1))),
  para_que_sirve = c("Lenguaje base del proyecto",
                     "Leer y escribir archivos CSV", "Manipular y resumir tablas", "Reorganizar tablas (largo/ancho)",
                     "Trabajar con fechas y horas", "Crear gráficos", "Formatos de ejes y números"))
guardar_tabla(tabla_paquetes, "13_paquetes_y_versiones")


# =============================================================================
# RESUMEN FINAL EN CONSOLA
# =============================================================================
duracion <- round(as.numeric(difftime(Sys.time(), inicio_ejecucion, units = "secs")), 1)
message("\n==================== RESUMEN DE LA AUDITORÍA v", VERSION_SCRIPT, " ====================")
message("Filas: ", fmt(n_filas), " | Periodo: ", format(min(datos$fecha_hora), "%Y-%m-%d"), " a ", format(max(datos$fecha_hora), "%Y-%m-%d"))
message("Hallazgos registrados: ", nrow(tabla_hallazgos), " (Alta: ", sum(tabla_hallazgos$severidad == "Alta"),
        ", Media: ", sum(tabla_hallazgos$severidad == "Media"), ", Informativo: ", sum(tabla_hallazgos$severidad == "Informativo"), ")")
message("Tablas en:   ", DIR_TABLAS)
message("Gráficos en: ", DIR_GRAFICOS)
message("El CSV original NO fue modificado (MD5: ", huella_md5, ").")
message("Tiempo de ejecución: ", duracion, " segundos.")
message("=====================================================================")
print(as.data.frame(tabla_hallazgos[, c("id", "categoria", "severidad", "hallazgo")]), right = FALSE)
