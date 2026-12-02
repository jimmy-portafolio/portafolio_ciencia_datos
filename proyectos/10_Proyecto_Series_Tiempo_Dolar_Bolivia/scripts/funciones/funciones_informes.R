# =============================================================================
# ARCHIVO:   scripts/funciones/funciones_informes.R
# VERSIÓN:   1.0.0
# OBJETIVO:  Funciones que comparten los dos informes RMarkdown (informe_exploratorio.Rmd
#            e informe_final.Rmd): leer tablas de resultados, dar formato a números en español
#            e insertar gráficos y textos ya verificados.
# USO:       Los informes lo cargan con source(); no se ejecuta solo.
# =============================================================================

leer_tabla <- function(nombre) {
  ruta <- file.path(DIR_TABLAS, paste0(nombre, ".csv"))
  if (!file.exists(ruta)) stop("Falta la tabla '", nombre, ".csv'. Ejecute antes las versiones anteriores (ver manual_ejecucion.md).", call. = FALSE)
  readr::read_csv(ruta, progress = FALSE, show_col_types = FALSE)
}

leer_pronostico <- function(nombre) {
  ruta <- file.path(DIR_PRONOSTICOS, paste0(nombre, ".csv"))
  if (!file.exists(ruta)) stop("Falta el pronóstico '", nombre, ".csv'. Ejecute antes v0.7.0_pronostico.R.", call. = FALSE)
  readr::read_csv(ruta, progress = FALSE, show_col_types = FALSE)
}

# Números con coma decimal y punto de miles (formato de Bolivia)
num <- function(x, d = 2) format(round(x, d), big.mark = ".", decimal.mark = ",", nsmall = d, trim = TRUE)
pct <- function(x, d = 1) paste0(num(100 * x, d), " %")
fecha_es <- function(x) format(as.Date(x), "%d/%m/%Y")

# Tabla con formato (números con coma decimal)
tabla <- function(df, digitos = 3, ...) {
  df <- dplyr::mutate(df, dplyr::across(dplyr::where(~ inherits(.x, "Date")), fecha_es))
  knitr::kable(df, digits = digitos, format.args = list(decimal.mark = ",", big.mark = "."), ...)
}

# Inserta un gráfico generado por una versión anterior (ruta relativa a la carpeta informes/)
imagen <- function(archivo, ancho = "100%") {
  ruta <- file.path(DIR_GRAFICOS, archivo)
  if (!file.exists(ruta)) stop("Falta el gráfico '", archivo, "'. Ejecute antes la versión que lo genera.", call. = FALSE)
  cat(sprintf("\n\n![](../resultados/graficos/%s){width=%s}\n\n", archivo, ancho))
}

# Lee un informe en Markdown de documentacion/ y devuelve sus líneas
leer_md <- function(archivo) {
  ruta <- file.path(DIR_DOCUMENTACION, archivo)
  if (!file.exists(ruta)) stop("Falta '", archivo, "' en documentacion/.", call. = FALSE)
  readLines(ruta, encoding = "UTF-8", warn = FALSE)
}

# Devuelve las líneas de una sección "## n. ..." (sin el título) hasta la siguiente sección "## "
seccion_md <- function(lineas, prefijo) {
  ini <- grep(paste0("^## ", prefijo), lineas)
  if (length(ini) != 1) stop("No se encontró la sección '", prefijo, "' en el informe.", call. = FALSE)
  resto <- lineas[(ini + 1):length(lineas)]
  fin <- grep("^## ", resto)
  if (length(fin) > 0) resto <- resto[seq_len(fin[1] - 1)]
  resto
}

# Imprime la interpretación de cada gráfico ("### Gráfico NN — ... (`archivo.png`)") y
# coloca la imagen justo después del título. Los textos son los verificados en cada etapa.
graficos_con_texto <- function(lineas_seccion, nivel = "###") {
  idx <- grep("^### ", lineas_seccion)
  for (k in seq_along(idx)) {
    fin <- if (k < length(idx)) idx[k + 1] - 1 else length(lineas_seccion)
    bloque <- lineas_seccion[idx[k]:fin]
    titulo <- bloque[1]
    cat("\n\n", sub("^### ", paste0(nivel, " "), titulo), "\n", sep = "")
    arch <- regmatches(titulo, regexpr("[A-Za-z0-9_.]+\\.png", titulo))
    if (length(arch) == 1) imagen(arch)
    cuerpo <- bloque[-1]
    cuerpo <- cuerpo[!grepl("^---\\s*$", cuerpo)]
    cat(paste(cuerpo, collapse = "\n"), "\n")
  }
}
