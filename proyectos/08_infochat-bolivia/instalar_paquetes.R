# =============================================================================
# instalar_paquetes.R - Ejecutar UNA VEZ (Windows / RStudio): source("instalar_paquetes.R")
# =============================================================================
paquetes <- c(
  # Aplicacion web y chat
  "shiny", "bslib", "shinychat", "DT", "ellmer",
  # Scraping responsable
  "rvest", "xml2", "httr2", "polite", "robotstxt", "jsonlite",
  # Datos
  "dplyr", "tidyr", "stringr", "stringi", "lubridate", "purrr", "tibble", "digest",
  # Mineria de texto y embeddings
  "tidytext", "SnowballC", "stopwords", "text2vec", "Matrix", "tm", "igraph",
  # Base de datos
  "DBI", "RSQLite",
  # Graficos y procesos en segundo plano
  "ggplot2", "processx",
  # Pruebas (opcional)
  "testthat"
)
faltan <- setdiff(paquetes, rownames(installed.packages()))
if (length(faltan)) {
  message("Instalando: ", paste(faltan, collapse = ", "))
  install.packages(faltan)   # en Windows se descargan binarios: no se necesita Rtools
} else message("Todos los paquetes ya estan instalados.")
cat("\nVersion de R:", R.version.string, "\n")
if (getRversion() < "4.2.0") warning("Se recomienda R >= 4.2 (ellmer, shinychat y el pipe nativo |>).")
