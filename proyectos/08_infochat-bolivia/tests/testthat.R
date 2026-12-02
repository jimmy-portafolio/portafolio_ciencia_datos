# Ejecutar todas las pruebas:  Rscript tests/testthat.R   (desde la carpeta del proyecto)
# Las pruebas NO usan internet: trabajan con HTML/XML de juguete y una base temporal.
library(testthat)
args <- commandArgs(trailingOnly = FALSE)
f <- sub("^--file=", "", args[grep("^--file=", args)])
if (length(f) == 1) setwd(file.path(dirname(normalizePath(f, winslash = "/")), ".."))
test_dir("tests/testthat", reporter = "summary", stop_on_failure = TRUE)
