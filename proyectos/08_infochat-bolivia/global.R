# =============================================================================
# global.R - Carga de librerias, configuracion y modulos (se ejecuta una vez)
# =============================================================================
INFOCHAT_CARGADO <- TRUE

suppressPackageStartupMessages({
  library(shiny); library(bslib); library(shinychat); library(DT)
  library(dplyr); library(tidyr); library(stringr); library(lubridate); library(purrr)
  library(rvest); library(xml2); library(httr2); library(polite)
  library(tidytext); library(text2vec)
  library(DBI); library(RSQLite)
  library(ggplot2)
})
# ellmer, processx, digest, jsonlite, SnowballC, stringi, robotstxt, stopwords:
# se usan con el prefijo paquete:: dentro de los modulos.

source("config.R", encoding = "UTF-8")
for (archivo in list.files("R", pattern = "\\.R$", full.names = TRUE)) {
  source(archivo, encoding = "UTF-8")
}

Sys.setenv(TZ = ZONA_HORARIA)
for (d in c("data", DIR_RESPALDOS, DIR_GRAFICOS, DIR_REPORTES)) dir.create(d, showWarnings = FALSE, recursive = TRUE)
db_inicializar()
