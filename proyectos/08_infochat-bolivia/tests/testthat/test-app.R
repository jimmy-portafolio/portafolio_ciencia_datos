# Prueba de humo de la app Shiny (server.R) con testServer: no abre navegador ni usa red.
skip_if_not_installed("shinychat"); skip_if_not_installed("bslib"); skip_if_not_installed("DT")
suppressPackageStartupMessages({library(shiny); library(bslib); library(shinychat); library(DT)})

test_that("la interfaz se construye y el servidor responde una pregunta con fuentes", {
  bd_temporal(); sembrar_corpus()
  source(file.path(raiz, "ui.R"), local = TRUE, encoding = "UTF-8")   # define `ui`
  expect_s3_class(ui, "shiny.tag.list")
  source(file.path(raiz, "server.R"), local = TRUE, encoding = "UTF-8")  # define `server`
  testServer(server, {
    session$setInputs(seccion = "Todas", auto = FALSE, intervalo = "30")
    session$setInputs(chat_user_input = "importación de gas natural")
    expect_match(session$userData$ultimo_chat, "Fuentes", fixed = TRUE)
    expect_gt(length(rv$memoria$urls), 0)
    # seguimiento usando la memoria guardada en la sesión
    session$setInputs(chat_user_input = "dame más detalles de la primera")
    expect_match(session$userData$ultimo_chat, rv$memoria$urls[1], fixed = TRUE)
    # los datos reactivos y tablas se calculan sin error
    expect_gt(nrow(noticias_all()), 20)
    html <- as.character(output$portal$html)
    expect_match(html, "hero", fixed = TRUE); expect_match(html, "nt-card", fixed = TRUE)
    expect_match(as.character(output$estado_actualizacion$html), "Última actualización", fixed = TRUE)
    expect_no_error(output$tabla_noticias)
    expect_no_error(tendencias_etiquetas(noticias_all()))
    expect_error(output$tabla_cambios, "Aún no se han detectado cambios")   # sin cambios aún: mensaje amable, no fallo
  })
})
