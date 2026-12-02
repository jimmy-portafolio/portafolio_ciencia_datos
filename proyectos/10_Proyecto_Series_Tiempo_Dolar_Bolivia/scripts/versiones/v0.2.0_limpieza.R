# =============================================================================
# ARCHIVO:   scripts/versiones/v0.2.0_limpieza.R
# VERSIÓN:   0.2.0  (Etapa 2: limpieza y preparación de los datos)
# FECHA:     2026-11-27
# OBJETIVO:  Producir un dataset procesado y una serie de tiempo regular,
#            documentando cada decisión. El CSV original NO se modifica.
#
# QUÉ HACE (resumen):
#   1. Lee el CSV original (encabezados en español) y verifica el orden.
#   2. Convierte a NA (dato ausente) el registro con cotización paralela = 0.
#   3. Marca (sin eliminar) huecos, divergencias compra/venta y atípicos locales.
#   4. Crea variables derivadas justificadas: punto medio, diferencia, brecha,
#      régimen del oficial y periodo del orden compra/venta.
#   5. Compara frecuencias (15 min / horaria / diaria) y métodos de agregación
#      (media / mediana / último valor) con números.
#   6. Construye la serie diaria principal y una serie horaria de sensibilidad.
#   7. Ejecuta pruebas de funcionamiento y registra cada modificación.
#
# QUÉ NO HACE: no elimina filas, no rellena huecos, no inventa observaciones,
#              no borra atípicos.
#
# FUNCIONALIDADES INCORPORADAS: limpieza, banderas de calidad, variables
#   derivadas, comparación de frecuencias y agregaciones, series procesadas.
#   (Conserva la lectura y la conversión de la v0.1.0; no la llama: es independiente.)
# CORRECCIONES RESPECTO A v0.1.0: ninguna (v0.1.0 no cambia).
#
# ARCHIVOS QUE USA:
#   configuracion/config.R
#   datos/originales/dolar-blue-bolivia-historico.csv
# ARCHIVOS QUE GENERA:
#   datos/procesados/datos_limpios.csv      (todos los registros, con banderas)
#   datos/procesados/serie_temporal.csv     (serie DIARIA principal)
#   datos/procesados/serie_horaria.csv      (serie horaria, solo sensibilidad)
#   resultados/tablas/v0.2.0_*.csv          (decisiones, comparaciones, pruebas)
#   resultados/graficos/v0.2.0_*.png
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
VERSION_SCRIPT <- "0.2.0"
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
message("== Limpieza v", VERSION_SCRIPT, " iniciada: ", format(inicio_ejecucion), " ==")

# --- Funciones auxiliares ------------------------------------------------------
formatear_fechas <- function(tabla) {
  dplyr::mutate(tabla, dplyr::across(dplyr::where(~ inherits(.x, "POSIXct")),
                                     ~ format(.x, "%Y-%m-%d %H:%M:%S")))
}
guardar_tabla <- function(tabla, nombre) {
  ruta <- file.path(DIR_TABLAS, paste0("v", VERSION_SCRIPT, "_", nombre, ".csv"))
  readr::write_csv(formatear_fechas(tabla), ruta, na = "")
  message("  [tabla]   ", basename(ruta), "  (", nrow(tabla), " filas)")
  invisible(ruta)
}
guardar_procesado <- function(tabla, nombre_archivo) {
  ruta <- file.path(DIR_DATOS_PROCESADOS, nombre_archivo)
  readr::write_csv(formatear_fechas(tabla), ruta, na = "")
  message("  [datos]   ", nombre_archivo, "  (", fmt(nrow(tabla)), " filas, ", ncol(tabla), " columnas)")
  invisible(ruta)
}
guardar_grafico <- function(grafico, nombre) {
  ruta <- file.path(DIR_GRAFICOS, paste0("v", VERSION_SCRIPT, "_", nombre, ".png"))
  ggplot2::ggsave(ruta, plot = grafico, width = GRAFICO_ANCHO_PULGADAS,
                  height = GRAFICO_ALTO_PULGADAS, dpi = GRAFICO_RESOLUCION_DPI, bg = "white")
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
ultimo_valido <- function(x) { x <- x[!is.na(x)]; if (length(x) == 0) NA_real_ else x[length(x)] }
media_segura   <- function(x) { x <- x[!is.na(x)]; if (length(x) == 0) NA_real_ else mean(x) }
mediana_segura <- function(x) { x <- x[!is.na(x)]; if (length(x) == 0) NA_real_ else median(x) }

# Registro de modificaciones: cada decisión queda documentada con sus 5 datos
.modificaciones <- list()
registrar_modificacion <- function(problema, decision, justificacion, registros_afectados, resultado) {
  .modificaciones[[length(.modificaciones) + 1]] <<- tibble(
    id = sprintf("M%02d", length(.modificaciones) + 1),
    problema_encontrado = problema, decision_tomada = decision,
    justificacion_estadistica = justificacion,
    registros_afectados = registros_afectados, resultado_despues = resultado)
}


# =============================================================================
# 1. LECTURA, CONVERSIÓN Y ORDEN CRONOLÓGICO
# =============================================================================
message("\n[1/8] Lectura y verificación del orden")
ruta_csv <- obtener_ruta_csv()
md5_inicial <- unname(tools::md5sum(ruta_csv))

crudo <- readr::read_csv(ruta_csv, col_types = readr::cols(.default = readr::col_character()), progress = FALSE)
if (!all(names(COLUMNAS_ORIGINAL_A_ESPANOL) %in% names(crudo))) {
  stop("El CSV no tiene las columnas esperadas: ", paste(names(COLUMNAS_ORIGINAL_A_ESPANOL), collapse = ", "),
       ".\nRevise COLUMNAS_ORIGINAL_A_ESPANOL en configuracion/config.R", call. = FALSE)
}
crudo <- crudo[, names(COLUMNAS_ORIGINAL_A_ESPANOL)]
names(crudo) <- unname(COLUMNAS_ORIGINAL_A_ESPANOL)

datos <- crudo |>
  mutate(fila_original = row_number() + 1L,
         fecha_hora = lubridate::ymd_hms(.data[[COL_FECHA]], tz = ZONA_HORARIA_DATOS, quiet = TRUE),
         across(all_of(VARIABLES_NUMERICAS), ~ suppressWarnings(as.numeric(.x)))) |>
  select(fila_original, fecha_hora, all_of(VARIABLES_NUMERICAS))

n_filas_original <- nrow(datos)
n_fecha_invalida <- sum(is.na(datos$fecha_hora))
if (n_fecha_invalida > 0) stop("Hay ", n_fecha_invalida, " fechas no convertibles; revise el CSV.", call. = FALSE)

n_desordenados <- sum(diff(as.numeric(datos$fecha_hora)) < 0)
if (n_desordenados > 0) datos <- datos |> arrange(fecha_hora, fila_original)   # orden estable
n_duplicados_fecha <- sum(duplicated(datos$fecha_hora))

registrar_modificacion(
  "Orden cronológico y fechas duplicadas",
  "Verificar y, solo si hiciera falta, ordenar por fecha-hora (orden estable). No se elimina nada.",
  "Los modelos de series de tiempo exigen un orden temporal estricto; una fecha duplicada obligaría a elegir un valor.",
  n_desordenados + n_duplicados_fecha,
  paste0("Retrocesos de tiempo: ", n_desordenados, "; fechas duplicadas: ", n_duplicados_fecha, ". No fue necesaria ninguna acción."))
message("  Filas: ", fmt(n_filas_original), " | retrocesos: ", n_desordenados, " | fechas duplicadas: ", n_duplicados_fecha)


# =============================================================================
# 2. CEROS: DATO AUSENTE, NO UN VALOR
# =============================================================================
# Un cero no es una cotización posible. Se convierte a NA (ausente) SOLO en la
# copia procesada; la fila se conserva y queda marcada.
message("\n[2/8] Tratamiento de ceros")
datos <- datos |>
  mutate(marca_cero_a_na = if_any(all_of(VARIABLES_NUMERICAS), ~ .x <= 0))
n_celdas_cero <- sum(datos[VARIABLES_NUMERICAS] <= 0, na.rm = TRUE)
n_filas_cero  <- sum(datos$marca_cero_a_na)
datos <- datos |> mutate(across(all_of(VARIABLES_NUMERICAS), ~ ifelse(.x <= 0, NA_real_, .x)))

registrar_modificacion(
  "Cotizaciones iguales a cero (la ausencia de dato no debe confundirse con un valor de cero)",
  "Convertir a NA las celdas con valor <= 0 solo en el dataset procesado; conservar la fila y marcarla (marca_cero_a_na). No imputar un valor.",
  "Un cero está a ~10 Bs de sus registros vecinos (que valen ≈ 9,9): sería una caída del 100 % en un instante, imposible para una cotización. Imputar inventaría un dato; NA respeta lo que realmente se sabe.",
  n_filas_cero,
  paste0(n_celdas_cero, " celdas pasaron de 0 a NA en ", n_filas_cero, " fila(s). Ahora no quedan ceros ni negativos en el dataset procesado."))
message("  Celdas 0 -> NA: ", n_celdas_cero, " en ", n_filas_cero, " fila(s)")


# =============================================================================
# 3. CONTINUIDAD TEMPORAL Y BANDERAS DE CALIDAD (no se elimina nada)
# =============================================================================
message("\n[3/8] Continuidad y banderas de calidad")

datos <- datos |>
  mutate(intervalo_previo_min = as.numeric(difftime(fecha_hora, lag(fecha_hora), units = "mins")),
         marca_hueco = !is.na(intervalo_previo_min) & intervalo_previo_min >= UMBRAL_HUECO_MIN)
n_huecos <- sum(datos$marca_hueco)
registrar_modificacion(
  "Frecuencia no perfectamente regular y huecos temporales",
  paste0("NO rellenar. Marcar con marca_hueco los registros que llegan tras un intervalo >= ", UMBRAL_HUECO_MIN, " min."),
  "Rellenar un hueco crearía observaciones que no existen y sesgaría la autocorrelación; marcarlo permite excluirlo o estudiarlo después.",
  n_huecos, paste0(n_huecos, " registros marcados; el original conserva todas las filas."))

# Divergencia entre compra y venta del paralelo
datos <- datos |>
  mutate(diferencia_paralelo_venta_menos_compra = paralelo_venta - paralelo_compra,
         marca_divergencia = !is.na(diferencia_paralelo_venta_menos_compra) &
                              abs(diferencia_paralelo_venta_menos_compra) >= UMBRAL_DIVERGENCIA_BS)

# Atípicos locales: desvío respecto a la mediana móvil
if (VENTANA_MEDIANA_MOVIL %% 2 == 0) stop("VENTANA_MEDIANA_MOVIL debe ser impar (config.R).", call. = FALSE)
desvio_local <- function(x) {
  x_relleno <- tidyr::fill(tibble(x = x), x, .direction = "downup")$x   # relleno SOLO para calcular la mediana móvil
  mediana_local <- stats::runmed(x_relleno, k = VENTANA_MEDIANA_MOVIL, endrule = "median")
  (x - mediana_local) / mediana_local * 100
}
datos <- datos |>
  mutate(marca_atipico_local_compra = !is.na(paralelo_compra) & abs(desvio_local(paralelo_compra)) >= UMBRAL_DESVIO_LOCAL_PORC,
         marca_atipico_local_venta  = !is.na(paralelo_venta)  & abs(desvio_local(paralelo_venta))  >= UMBRAL_DESVIO_LOCAL_PORC,
         marca_revisar = marca_divergencia | marca_atipico_local_compra | marca_atipico_local_venta)
n_div <- sum(datos$marca_divergencia); n_atip <- sum(datos$marca_atipico_local_compra | datos$marca_atipico_local_venta)
n_rev <- sum(datos$marca_revisar)

registrar_modificacion(
  "Valores atípicos y divergencias entre compra y venta del paralelo (¿error de registro o variación real?)",
  paste0("NO eliminar. Marcar: marca_divergencia (|venta - compra| >= ", UMBRAL_DIVERGENCIA_BS, " Bs), marca_atipico_local_* (desvío >= ",
         UMBRAL_DESVIO_LOCAL_PORC, " % de la mediana móvil de ", VENTANA_MEDIANA_MOVIL, " registros) y marca_revisar (cualquiera de ellas)."),
  "Sin una fuente externa no se puede afirmar que un valor sea error. Marcar conserva la información y permite el análisis de sensibilidad (con y sin marcados) en las etapas de modelado.",
  n_rev,
  paste0(n_rev, " registros con marca_revisar (divergencias: ", n_div, "; atípicos locales: ", n_atip, "). Ninguno fue eliminado ni modificado."))
message("  Huecos: ", n_huecos, " | divergencias: ", n_div, " | atípicos locales: ", n_atip, " | a revisar: ", n_rev)


# =============================================================================
# 4. VARIABLES DERIVADAS Y EVENTOS ESTRUCTURALES
# =============================================================================
message("\n[4/8] Variables derivadas y eventos estructurales")

datos <- datos |>
  mutate(paralelo_punto_medio = (paralelo_compra + paralelo_venta) / 2,
         brecha_pct = (paralelo_punto_medio / oficial_venta - 1) * 100)

# Evento 1: primer cambio del dólar oficial (fin del valor constante)
fila_cambio_oficial <- which(datos$oficial_venta != datos$oficial_venta[1] | datos$oficial_compra != datos$oficial_compra[1])[1]
fecha_cambio_oficial <- datos$fecha_hora[fila_cambio_oficial]

# Evento 2: cambio de orden compra/venta del paralelo (mismo criterio que la v0.1.0)
.diario <- datos |>
  mutate(fecha_dia = as.Date(fecha_hora, tz = ZONA_HORARIA_DATOS)) |>
  filter(!is.na(paralelo_compra), !is.na(paralelo_venta)) |>
  group_by(fecha_dia) |>
  summarise(prop = mean(paralelo_compra > paralelo_venta), .groups = "drop")
ultimo_dia_invertido <- max(.diario$fecha_dia[.diario$prop >= 0.5])
filas_dia <- which(as.Date(datos$fecha_hora, tz = ZONA_HORARIA_DATOS) == ultimo_dia_invertido &
                     datos$paralelo_compra > datos$paralelo_venta)
fila_ultimo_invertido <- max(filas_dia)
fecha_cambio_orden <- datos$fecha_hora[fila_ultimo_invertido + 1]

datos <- datos |>
  mutate(regimen_oficial = ifelse(row_number() < fila_cambio_oficial, "fijo", "variable"),
         periodo_orden_paralelo = ifelse(row_number() <= fila_ultimo_invertido, "antes_del_cambio", "despues_del_cambio"))

tabla_eventos <- tibble(
  evento = c("Fin del valor constante del dólar oficial", "Cambio permanente del orden compra/venta del paralelo"),
  fecha_hora = c(fecha_cambio_oficial, fecha_cambio_orden),
  fila_original = datos$fila_original[c(fila_cambio_oficial, fila_ultimo_invertido + 1)],
  detalle = c(paste0("oficial_venta pasa de ", datos$oficial_venta[fila_cambio_oficial - 1], " a ", datos$oficial_venta[fila_cambio_oficial]),
              paste0("último registro con compra > venta: ", format(datos$fecha_hora[fila_ultimo_invertido], "%Y-%m-%d %H:%M:%S"),
                     " (", datos$paralelo_compra[fila_ultimo_invertido], "/", datos$paralelo_venta[fila_ultimo_invertido], ")")))
guardar_tabla(tabla_eventos, "05_eventos_estructurales")

registrar_modificacion(
  "Se necesita una variable de paralelo que no dependa del orden compra/venta, y marcar los dos cambios de régimen",
  "Crear paralelo_punto_medio = (compra + venta) / 2; diferencia_paralelo_venta_menos_compra; brecha_pct = (punto medio / oficial_venta - 1) x 100; regimen_oficial (fijo/variable) y periodo_orden_paralelo (antes/despues_del_cambio). NO se intercambian etiquetas de compra y venta.",
  "El punto medio es invariante a que las columnas se hayan invertido (la diferencia es de centavos), por lo que no se contamina con el cambio del 29/04/2026. Intercambiar etiquetas sin confirmar el significado en la fuente sería una suposición.",
  n_filas_original,
  paste0("5 columnas nuevas. Evento oficial: ", format(fecha_cambio_oficial, "%Y-%m-%d %H:%M:%S"),
         ". Evento orden: ", format(fecha_cambio_orden, "%Y-%m-%d %H:%M:%S"), "."))

# Guardar dataset de registros limpio
datos_limpios <- datos |>
  select(fila_original, fecha_hora, oficial_compra, oficial_venta, paralelo_compra, paralelo_venta,
         paralelo_punto_medio, diferencia_paralelo_venta_menos_compra, brecha_pct, intervalo_previo_min,
         marca_cero_a_na, marca_hueco, marca_divergencia, marca_atipico_local_compra, marca_atipico_local_venta,
         marca_revisar, regimen_oficial, periodo_orden_paralelo)
guardar_procesado(datos_limpios |> mutate(across(c(paralelo_punto_medio, diferencia_paralelo_venta_menos_compra,
                                                   brecha_pct, intervalo_previo_min), ~ round(.x, 4))),
                  "datos_limpios.csv")


# =============================================================================
# 5. COMPARACIÓN DE FRECUENCIAS
# =============================================================================
# Se mide cuántas "celdas" de una cuadrícula regular quedarían vacías (sin
# ningún registro) o con más de un registro, para cada frecuencia candidata.
message("\n[5/8] Comparación de frecuencias")

diagnosticar_frecuencia <- function(nombre, unidad_lubridate, minutos_por_celda) {
  celda <- lubridate::floor_date(datos$fecha_hora, unidad_lubridate)
  cuadricula <- seq(min(celda), max(celda), by = paste(minutos_por_celda, "min"))
  # Cuenta registros por celda comparando instantes numéricos (evita errores de formato de fecha)
  conteo <- tabulate(match(as.numeric(celda), as.numeric(cuadricula)), nbins = length(cuadricula))
  tibble(frecuencia = nombre, celdas_esperadas = length(cuadricula), celdas_vacias = sum(conteo == 0),
         pct_celdas_vacias = round(100 * mean(conteo == 0), 2),
         celdas_con_mas_de_un_registro = sum(conteo > 1),
         registros_por_celda_mediana = median(conteo[conteo > 0]))
}
tabla_frecuencias <- bind_rows(
  diagnosticar_frecuencia("Intradía (15 min)", "15 minutes", 15),
  diagnosticar_frecuencia("Horaria", "hour", 60),
  diagnosticar_frecuencia("Diaria", "day", 1440)
) |>
  mutate(lectura = c(
    "No es regular: hay celdas vacías y celdas con varios registros (mayo 2025). Requeriría descartar o inventar datos para regularizarla.",
    "Casi regular: muy pocas horas vacías; sirve como análisis de sensibilidad y de volatilidad. Las horas vacías NO se rellenan (quedan NA).",
    "Regular sin ningún día vacío y sin imputar. Es la serie principal."))
guardar_tabla(tabla_frecuencias, "02_comparacion_frecuencias")

registrar_modificacion(
  "Frecuencia de la serie principal (intradía, horaria o diaria)",
  "Serie principal DIARIA; serie horaria como sensibilidad; no se usa la intradía como serie principal.",
  paste0("Celdas vacías: intradía ", tabla_frecuencias$pct_celdas_vacias[1], " % (con ", fmt(tabla_frecuencias$celdas_con_mas_de_un_registro[1]),
         " celdas con más de un registro), horaria ", tabla_frecuencias$pct_celdas_vacias[2], " %, diaria ", tabla_frecuencias$pct_celdas_vacias[3],
         " %. La diaria es la única totalmente regular sin imputar, y es insensible a los cambios de cadencia (7,5 / 15 / 30 min)."),
  n_filas_original, "Serie diaria regular; frecuencia horaria disponible solo como sensibilidad.")


# =============================================================================
# 6. COMPARACIÓN DE MÉTODOS DE AGREGACIÓN Y CONSTRUCCIÓN DE SERIES
# =============================================================================
message("\n[6/8] Agregación y series")

datos <- datos |>
  mutate(dia = as.Date(lubridate::with_tz(fecha_hora, ZONA_HORARIA_AGREGACION), tz = ZONA_HORARIA_AGREGACION),
         hora = lubridate::floor_date(fecha_hora, "hour"))

# Agrega una variable con las tres funciones
agregar_tres <- function(d, clave, variable) {
  d |> group_by(.data[[clave]]) |>
    summarise(media = media_segura(.data[[variable]]), mediana = mediana_segura(.data[[variable]]),
              ultimo = ultimo_valido(.data[[variable]]), .groups = "drop")
}

# Comparación de métodos para una unidad (día u hora)
comparar_agregaciones <- function(clave, nombre_unidad) {
  base  <- agregar_tres(datos, clave, "paralelo_punto_medio")
  limpio <- agregar_tres(filter(datos, !marca_divergencia), clave, "paralelo_punto_medio")
  n_marc <- datos |> filter(marca_divergencia) |> count(.data[[clave]], name = "n_marcados")
  m <- base |> left_join(limpio, by = clave, suffix = c("", "_sin_marcados")) |> left_join(n_marc, by = clave) |>
    mutate(n_marcados = coalesce(n_marcados, 0L))
  rmse <- function(a, b, filtro) sqrt(mean((a[filtro] - b[filtro])^2, na.rm = TRUE))
  pocos <- m$n_marcados >= 1 & m$n_marcados <= MAX_REGISTROS_MARCADOS_DIA
  muchos <- m$n_marcados > MAX_REGISTROS_MARCADOS_DIA
  bind_rows(lapply(c("media", "mediana", "ultimo"), function(met) {
    serie <- m[[met]]; sin <- m[[paste0(met, "_sin_marcados")]]
    tibble(unidad = nombre_unidad, metodo = met,
           ruido_sd_de_cambios = round(sd(diff(serie), na.rm = TRUE), 4),
           dif_tipica_vs_mediana = round(median(abs(serie - m$mediana), na.rm = TRUE), 4),
           dif_max_vs_mediana = round(max(abs(serie - m$mediana), na.rm = TRUE), 4),
           n_unidades_con_pocos_marcados = sum(pocos), rmse_sensibilidad_pocos_marcados = round(rmse(serie, sin, pocos), 4),
           n_unidades_con_muchos_marcados = sum(muchos), rmse_sensibilidad_muchos_marcados = round(rmse(serie, sin, muchos), 4))
  }))
}
tabla_agregaciones <- bind_rows(comparar_agregaciones("dia", "diaria"), comparar_agregaciones("hora", "horaria"))
guardar_tabla(tabla_agregaciones, "03_comparacion_agregaciones")

# Comprobación: ¿el método inventa valores que nunca existieron? (importante en el oficial)
oficial_dia <- agregar_tres(datos, "dia", "oficial_venta")
n_dias_oficial_distinto <- sum(oficial_dia$mediana != oficial_dia$ultimo, na.rm = TRUE)
n_mediana_oficial_no_observada <- sum(!(oficial_dia$mediana %in% unique(datos$oficial_venta)))

met <- tabla_agregaciones |> filter(unidad == "diaria")
registrar_modificacion(
  "Método de agregación al pasar de ~15 min a un valor por día (media, mediana o último valor)",
  paste0("Principal: ", METODO_AGREGACION, ". Se conservan también la media y el último valor como columnas de sensibilidad en serie_temporal.csv."),
  paste0("Ruido día a día (desv. est. de los cambios): media ", met$ruido_sd_de_cambios[met$metodo == "media"], ", mediana ",
         met$ruido_sd_de_cambios[met$metodo == "mediana"], ", último ", met$ruido_sd_de_cambios[met$metodo == "ultimo"],
         ". Con pocos registros anómalos (<= ", MAX_REGISTROS_MARCADOS_DIA, " por día) el RMSE de sensibilidad es: media ",
         met$rmse_sensibilidad_pocos_marcados[met$metodo == "media"], ", mediana ", met$rmse_sensibilidad_pocos_marcados[met$metodo == "mediana"],
         ", último ", met$rmse_sensibilidad_pocos_marcados[met$metodo == "ultimo"],
         ". Con anomalías largas (> ", MAX_REGISTROS_MARCADOS_DIA, " registros) ningún método es inmune (media ",
         met$rmse_sensibilidad_muchos_marcados[met$metodo == "media"], ", mediana ", met$rmse_sensibilidad_muchos_marcados[met$metodo == "mediana"],
         "): esos días se marcan como dia_revisar."),
  n_filas_original,
  paste0("En el oficial la mediana diaria coincide con el último valor en ", sum(oficial_dia$mediana == oficial_dia$ultimo, na.rm = TRUE),
         " de ", nrow(oficial_dia), " días y no inventa valores (", n_mediana_oficial_no_observada, " valores no observados)."))

# --- Serie DIARIA principal ---
cobertura_dia <- datos |>
  group_by(dia) |>
  summarise(n_registros = n(),
            horas_con_registro = n_distinct(lubridate::hour(lubridate::with_tz(fecha_hora, ZONA_HORARIA_AGREGACION))),
            n_registros_marcados = sum(marca_revisar), n_cero_a_na = sum(marca_cero_a_na),
            regimen_oficial = case_when(all(regimen_oficial == "fijo") ~ "fijo", all(regimen_oficial == "variable") ~ "variable", TRUE ~ "mixto"),
            periodo_orden_paralelo = case_when(all(periodo_orden_paralelo == "antes_del_cambio") ~ "antes_del_cambio",
                                               all(periodo_orden_paralelo == "despues_del_cambio") ~ "despues_del_cambio", TRUE ~ "mixto"),
            .groups = "drop")
dias_extremos <- c(min(cobertura_dia$dia), max(cobertura_dia$dia))
cobertura_dia <- cobertura_dia |>
  mutate(dia_completo = horas_con_registro >= MIN_HORAS_DIA_COMPLETO & !(dia %in% dias_extremos & horas_con_registro < 24),
         dia_revisar = n_registros_marcados > MAX_REGISTROS_MARCADOS_DIA)

funcion_agreg <- switch(METODO_AGREGACION, media = media_segura, mediana = mediana_segura, ultimo = ultimo_valido,
                        stop("METODO_AGREGACION debe ser 'media', 'mediana' o 'ultimo' (config.R)", call. = FALSE))
principal <- datos |>
  group_by(dia) |>
  summarise(across(c(oficial_compra, oficial_venta, paralelo_compra, paralelo_venta, paralelo_punto_medio), funcion_agreg),
            .groups = "drop")
alternativas <- datos |>
  group_by(dia) |>
  summarise(paralelo_punto_medio_media = media_segura(paralelo_punto_medio),
            paralelo_punto_medio_ultimo = ultimo_valido(paralelo_punto_medio), .groups = "drop")

serie_temporal <- principal |>
  left_join(alternativas, by = "dia") |>
  left_join(cobertura_dia, by = "dia") |>
  mutate(brecha_pct = (paralelo_punto_medio / oficial_venta - 1) * 100,
         usar_en_modelo = dia_completo) |>
  rename(fecha = dia) |>
  select(fecha, oficial_compra, oficial_venta, paralelo_compra, paralelo_venta, paralelo_punto_medio,
         paralelo_punto_medio_media, paralelo_punto_medio_ultimo, brecha_pct, n_registros, horas_con_registro,
         n_registros_marcados, n_cero_a_na, dia_completo, dia_revisar, usar_en_modelo, regimen_oficial, periodo_orden_paralelo)

n_dias <- nrow(serie_temporal); n_dias_incompletos <- sum(!serie_temporal$dia_completo); n_dias_revisar <- sum(serie_temporal$dia_revisar)
dias_calendario <- seq(min(serie_temporal$fecha), max(serie_temporal$fecha), by = "day")
n_dias_faltantes <- length(setdiff(as.numeric(dias_calendario), as.numeric(serie_temporal$fecha)))

registrar_modificacion(
  "Primer y último día del archivo son parciales; algunos días tienen menos de 24 horas cubiertas",
  paste0("Se conservan en serie_temporal.csv pero con dia_completo = FALSE (menos de ", MIN_HORAS_DIA_COMPLETO,
         " horas con registro, o primer/último día sin las 24 horas); usar_en_modelo = dia_completo."),
  "Una mediana calculada con solo unas horas del día no es comparable con la de un día completo y sesgaría el primer o último punto de la serie.",
  n_dias_incompletos,
  paste0(n_dias, " días en la serie; ", n_dias_incompletos, " no se usarán en el modelado; ", n_dias_faltantes, " días calendario faltantes; ",
         n_dias_revisar, " días marcados dia_revisar."))

guardar_procesado(serie_temporal |>
                    mutate(across(c(oficial_compra, oficial_venta, paralelo_compra, paralelo_venta, paralelo_punto_medio,
                                    paralelo_punto_medio_media, paralelo_punto_medio_ultimo, brecha_pct), ~ round(.x, 4))),
                  "serie_temporal.csv")

# --- Serie HORARIA (solo sensibilidad). Las horas sin registro quedan NA ---
cuadricula_hora <- tibble(hora = seq(min(datos$hora), max(datos$hora), by = "hour"))
serie_horaria <- datos |>
  group_by(hora) |>
  summarise(across(c(oficial_compra, oficial_venta, paralelo_compra, paralelo_venta, paralelo_punto_medio), mediana_segura),
            n_registros = n(), .groups = "drop") |>
  right_join(cuadricula_hora, by = "hora") |> arrange(hora) |>
  mutate(n_registros = coalesce(n_registros, 0L), hora_sin_registros = n_registros == 0L)
guardar_procesado(serie_horaria |> mutate(across(c(oficial_compra, oficial_venta, paralelo_compra, paralelo_venta,
                                                    paralelo_punto_medio), ~ round(.x, 4))), "serie_horaria.csv")

# Resumen estadístico de la serie principal (solo días usables)
tabla_resumen_serie <- serie_temporal |>
  filter(usar_en_modelo) |>
  pivot_longer(c(oficial_compra, oficial_venta, paralelo_compra, paralelo_venta, paralelo_punto_medio),
               names_to = "variable", values_to = "valor") |>
  group_by(variable) |>
  summarise(n_dias = sum(!is.na(valor)), n_na = sum(is.na(valor)), minimo = min(valor, na.rm = TRUE),
            p25 = quantile(valor, .25, na.rm = TRUE), mediana = median(valor, na.rm = TRUE), media = mean(valor, na.rm = TRUE),
            p75 = quantile(valor, .75, na.rm = TRUE), maximo = max(valor, na.rm = TRUE), desvio_estandar = sd(valor, na.rm = TRUE),
            .groups = "drop") |>
  mutate(across(where(is.double), ~ round(.x, 4)))
guardar_tabla(tabla_resumen_serie, "04_resumen_serie_diaria")


# =============================================================================
# 7. GRÁFICOS
# =============================================================================
message("\n[7/8] Gráficos")
et_y <- paste0("Cotización (", UNIDAD_COTIZACION, ")")

# G1. Celdas vacías por frecuencia
g1 <- ggplot(tabla_frecuencias |> mutate(frecuencia = factor(frecuencia, levels = frecuencia)),
             aes(frecuencia, pct_celdas_vacias, fill = frecuencia)) +
  geom_col(show.legend = FALSE, width = 0.6) +
  geom_text(aes(label = paste0(pct_celdas_vacias, " %")), vjust = -0.4) +
  scale_fill_manual(values = c("#B03A2E", "#D68910", "#1B4F72")) +
  scale_y_continuous(expand = expansion(mult = c(0, 0.15))) +
  labs(title = "Celdas sin ningún registro según la frecuencia elegida",
       subtitle = "Una serie regular necesita un dato en cada celda; menos celdas vacías = menos datos que inventar",
       x = "Frecuencia", y = "Celdas vacías (% de la cuadrícula)",
       caption = paste0("En la cuadrícula de 15 min, ", fmt(tabla_frecuencias$celdas_con_mas_de_un_registro[1]),
                        " celdas contienen más de un registro (mayo 2025): regularizarla obligaría a descartar datos.")) +
  tema_proyecto()
guardar_grafico(g1, "01_celdas_vacias_por_frecuencia")

# G2. Diferencia diaria entre métodos de agregación y la mediana
dif_metodos <- agregar_tres(datos, "dia", "paralelo_punto_medio") |>
  transmute(dia, `Media - mediana` = media - mediana, `Último valor - mediana` = ultimo - mediana) |>
  pivot_longer(-dia, names_to = "comparacion", values_to = "diferencia")
g2 <- ggplot(dif_metodos, aes(dia, diferencia, color = comparacion)) +
  geom_hline(yintercept = 0, color = "grey50") +
  geom_point(size = 0.7, alpha = 0.6) +
  scale_color_manual(values = c("Media - mediana" = "#1B4F72", "Último valor - mediana" = "#B03A2E"), name = "Comparación") +
  scale_x_date(date_breaks = "3 months", date_labels = "%Y-%m") +
  labs(title = "¿Cuánto cambia la serie diaria según el método de agregación?",
       subtitle = "Punto medio del paralelo. Casi todas las diferencias son pequeñas; el último valor es el más variable",
       x = "Fecha (año-mes)", y = paste0("Diferencia (", UNIDAD_COTIZACION, ")")) +
  tema_proyecto() + theme(axis.text.x = element_text(angle = 45, hjust = 1))
guardar_grafico(g2, "02_diferencia_entre_metodos_de_agregacion")

# G3. Un caso concreto: un pico en una sola columna (24/04/2025)
dia_caso <- as.Date("2025-04-24")
if (dia_caso %in% datos$dia) {
  caso <- datos |> filter(dia == dia_caso)
  agg_caso <- agregar_tres(datos |> filter(dia == dia_caso), "dia", "paralelo_punto_medio") |>
    pivot_longer(-dia, names_to = "metodo", values_to = "valor")
  g3 <- ggplot() +
    geom_line(data = caso, aes(fecha_hora, paralelo_punto_medio), color = "grey55") +
    geom_point(data = caso, aes(fecha_hora, paralelo_punto_medio), color = "grey55", size = 1) +
    geom_hline(data = agg_caso, aes(yintercept = valor, color = metodo), linewidth = 0.9) +
    scale_color_manual(values = c(media = "#1B4F72", mediana = "#229954", ultimo = "#B03A2E"),
                       labels = c(media = "Media del día", mediana = "Mediana del día", ultimo = "Último valor"), name = "Valor diario") +
    labs(title = "Ejemplo: un día con un pico aislado (24/04/2025)",
         subtitle = "Gris: registros del punto medio. Los tres métodos dan valores distintos el mismo día: la media sube por el pico, la mediana refleja el nivel central y el último valor depende del cierre",
         x = paste0("Hora (", ZONA_HORARIA_DATOS, ")"), y = et_y) +
    tema_proyecto()
  guardar_grafico(g3, "03_ejemplo_dia_con_pico")
}

# G4. Serie diaria final
g4_datos <- serie_temporal |>
  select(fecha, `Paralelo - punto medio` = paralelo_punto_medio, `Oficial - venta` = oficial_venta) |>
  pivot_longer(-fecha, names_to = "serie", values_to = "valor")
g4 <- ggplot(g4_datos, aes(fecha, valor, color = serie)) +
  geom_line(linewidth = 0.6, na.rm = TRUE) +
  geom_point(data = serie_temporal |> filter(dia_revisar) |> transmute(fecha, valor = paralelo_punto_medio, marca = "Día a revisar"),
             aes(fecha, valor, shape = marca), inherit.aes = FALSE, color = "black", size = 2) +
  geom_vline(xintercept = as.Date(fecha_cambio_oficial), linetype = "dotted", color = "#1B4F72") +
  geom_vline(xintercept = as.Date(fecha_cambio_orden), linetype = "dotted", color = "#B03A2E") +
  scale_color_manual(values = c("Paralelo - punto medio" = "#B03A2E", "Oficial - venta" = "#1B4F72"), name = "Serie") +
  scale_shape_manual(values = c("Día a revisar" = 1), name = NULL) +
  scale_x_date(date_breaks = "3 months", date_labels = "%Y-%m") +
  labs(title = "Serie diaria procesada (mediana de cada día)",
       subtitle = paste0(n_dias, " días sin ningún día calendario faltante; círculos: días con anomalías largas que se estudiarán en la sensibilidad"),
       x = "Fecha (año-mes)", y = et_y,
       caption = "Líneas punteadas: fin del valor constante del oficial (azul) y cambio de orden compra/venta del paralelo (rojo).") +
  tema_proyecto() + theme(axis.text.x = element_text(angle = 45, hjust = 1))
guardar_grafico(g4, "04_serie_diaria_procesada")


# =============================================================================
# 8. PRUEBAS DE FUNCIONAMIENTO, REGISTRO DE MODIFICACIONES Y CIERRE
# =============================================================================
message("\n[8/8] Pruebas y registro")
md5_final <- unname(tools::md5sum(ruta_csv))
leidos_limpios <- readr::read_csv(file.path(DIR_DATOS_PROCESADOS, "datos_limpios.csv"), show_col_types = FALSE, progress = FALSE)
leida_serie    <- readr::read_csv(file.path(DIR_DATOS_PROCESADOS, "serie_temporal.csv"), show_col_types = FALSE, progress = FALSE)

pruebas <- tribble(
  ~prueba, ~resultado,
  "El CSV original no cambió durante la ejecución (MD5 inicial = final)", md5_inicial == md5_final,
  "No se perdió ninguna fila: el dataset limpio tiene las mismas filas que el original", nrow(leidos_limpios) == n_filas_original,
  "Los datos limpios están en orden cronológico estricto", all(diff(as.numeric(datos_limpios$fecha_hora)) > 0),
  "Sin fechas duplicadas", !anyDuplicated(datos_limpios$fecha_hora),
  "Los únicos NA nuevos son las celdas que valían cero", sum(is.na(datos_limpios[VARIABLES_NUMERICAS])) == n_celdas_cero,
  "No quedan ceros ni negativos en las 4 cotizaciones", all(datos_limpios[VARIABLES_NUMERICAS] > 0, na.rm = TRUE),
  "El punto medio está entre la compra y la venta del paralelo (donde existe)",
  all(datos_limpios$paralelo_punto_medio >= pmin(datos_limpios$paralelo_compra, datos_limpios$paralelo_venta) - 1e-9 &
      datos_limpios$paralelo_punto_medio <= pmax(datos_limpios$paralelo_compra, datos_limpios$paralelo_venta) + 1e-9, na.rm = TRUE),
  "La serie diaria no tiene días calendario faltantes", n_dias_faltantes == 0,
  "Los registros por día suman el total de filas", sum(serie_temporal$n_registros) == n_filas_original,
  "La serie diaria usable no tiene NA en el punto medio", !anyNA(serie_temporal$paralelo_punto_medio[serie_temporal$usar_en_modelo]),
  "La mediana diaria del oficial no inventa valores no observados", n_mediana_oficial_no_observada == 0,
  "La serie_temporal.csv guardada coincide en número de días con la calculada", nrow(leida_serie) == n_dias,
  "Las banderas marcan sin eliminar: filas marcadas <= filas totales", n_rev <= n_filas_original,
  "Comparación de frecuencias coherente: celdas vacías diarias = días calendario faltantes",
  tabla_frecuencias$celdas_vacias[3] == n_dias_faltantes,
  "Comparación de frecuencias coherente: los registros caben en celdas (ninguna frecuencia con 100 % vacías)",
  all(tabla_frecuencias$pct_celdas_vacias < 100),
  "Los 4 encabezados de cotización están en español", all(VARIABLES_NUMERICAS %in% names(datos_limpios))
) |> mutate(estado = ifelse(resultado, "CORRECTO", "FALLÓ"))
guardar_tabla(pruebas |> select(prueba, estado), "99_pruebas_de_funcionamiento")
guardar_tabla(bind_rows(.modificaciones), "01_registro_de_modificaciones")

paquetes_usados <- c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales")
guardar_tabla(tibble(componente = c("R", paquetes_usados),
                     version = c(paste(R.version$major, R.version$minor, sep = "."),
                                 vapply(paquetes_usados, function(p) as.character(utils::packageVersion(p)), character(1)))),
              "98_paquetes_y_versiones")

if (any(!pruebas$resultado)) {
  stop("Fallaron ", sum(!pruebas$resultado), " prueba(s): ", paste(pruebas$prueba[!pruebas$resultado], collapse = " | "), call. = FALSE)
}

duracion <- round(as.numeric(difftime(Sys.time(), inicio_ejecucion, units = "secs")), 1)
message("\n==================== RESUMEN DE LA LIMPIEZA v", VERSION_SCRIPT, " ====================")
message("Filas originales: ", fmt(n_filas_original), " | Filas limpias: ", fmt(nrow(datos_limpios)), " (ninguna eliminada)")
message("Celdas 0 -> NA: ", n_celdas_cero, " | Registros a revisar (marcados): ", fmt(n_rev), " | Huecos marcados: ", n_huecos)
message("Serie diaria: ", n_dias, " días (", n_dias - n_dias_incompletos, " usables, ", n_dias_incompletos, " parciales, ", n_dias_revisar, " a revisar)")
message("Pruebas de funcionamiento: ", sum(pruebas$resultado), " de ", nrow(pruebas), " correctas")
message("El CSV original NO fue modificado (MD5: ", md5_final, ").")
message("Tiempo de ejecución: ", duracion, " segundos.")
message("=====================================================================")
