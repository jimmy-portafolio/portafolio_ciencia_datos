# Regresión: una actualización que falla NO debe relanzarse en bucle (gastaba CPU, llenaba la pantalla
# de avisos y golpeaba el sitio de El Deber cada pocos segundos).
skip_if_not_installed("shinychat"); skip_if_not_installed("bslib")
suppressPackageStartupMessages({library(shiny); library(bslib); library(shinychat); library(DT)})

proceso_muerto <- function(codigo = 1L) list(is_alive = function() FALSE, get_exit_status = function() codigo)

test_that("si la actualización automática falla, no se relanza en bucle", {
  bd_temporal(); sembrar_corpus()
  .bg$ultimo <- NULL
  llamadas <- 0; g <- globalenv(); orig <- g$lanzar_actualizacion_bg
  on.exit(assign("lanzar_actualizacion_bg", orig, envir = g), add = TRUE)
  assign("lanzar_actualizacion_bg", function(forzar = FALSE) { llamadas <<- llamadas + 1; .bg$ultimo <- Sys.time(); proceso_muerto() }, envir = g)
  source(file.path(raiz, "ui.R"), local = TRUE, encoding = "UTF-8"); source(file.path(raiz, "server.R"), local = TRUE, encoding = "UTF-8")
  con <- db_conectar(); DBI::dbExecute(con, "DELETE FROM extracciones"); DBI::dbDisconnect(con)   # nunca hubo actualización OK
  testServer(server, {
    session$setInputs(seccion = "Todas", auto = TRUE, intervalo = "15")
    for (i in 1:12) { session$elapse(5000); later::run_now(0.01) }      # 60 s simulados
    expect_equal(llamadas, 1)
  })
})

test_that("toca_actualizar respeta el tiempo de espera tras un intento y el candado", {
  bd_temporal(); .bg$ultimo <- NULL
  expect_true(toca_actualizar(15))                         # base sin actualizaciones: toca
  .bg$ultimo <- Sys.time() - 60 * 3; expect_false(toca_actualizar(15))   # intento hace 3 min: esperar
  .bg$ultimo <- Sys.time() - 60 * 16; expect_true(toca_actualizar(15))   # pasó el intervalo: reintentar
  .bg$ultimo <- NULL
  writeLines("x", RUTA_LOCK); expect_false(toca_actualizar(15))          # hay una en curso
})

test_that("el botón manual tiene un enfriamiento corto para evitar doble clic", {
  bd_temporal(); .bg$ultimo <- Sys.time() - 20
  expect_null(lanzar_actualizacion_bg(forzar = TRUE))
})
