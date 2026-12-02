# =============================================================================
# actualizar_noticias.R - Ciclo de extraccion de El Deber (sin interfaz Shiny)
# Se ejecuta: (a) desde la app (boton / temporizador), (b) a mano:
#   Rscript actualizar_noticias.R      (c) con el Programador de tareas de Windows
# NOTA: este archivo es ASCII a proposito (Rscript en Windows y las tildes).
# =============================================================================

# Ubicar la carpeta del proyecto aunque se ejecute desde otro directorio
args <- commandArgs(trailingOnly = FALSE)
f <- sub("^--file=", "", args[grep("^--file=", args)])
if (length(f) == 1) setwd(dirname(normalizePath(f, winslash = "/")))

suppressPackageStartupMessages({
  library(dplyr); library(stringr); library(purrr); library(lubridate)
  library(rvest); library(xml2); library(httr2); library(polite)
  library(DBI); library(RSQLite); library(tidytext); library(text2vec)
  library(ggplot2)
})
source("config.R", encoding = "UTF-8")
for (a in list.files("R", pattern = "\\.R$", full.names = TRUE)) source(a, encoding = "UTF-8")

Sys.setenv(TZ = ZONA_HORARIA)
message("=== Actualizacion ", format(Sys.time(), "%Y-%m-%d %H:%M:%S"), " ===")
ejecutar_ciclo_actualizacion()
