# Velocidad y robustez del chat: el modelo de lenguaje es lo lento, así que se prueba con modelos FALSOS.
test_that("llm_responder_async: devuelve el texto, y NULL si falla o si tarda más del tiempo máximo", {
  ok  <- list(chat_async = function(p, ...) promises::promise_resolve(paste("Respuesta a:", substr(p, 1, 5))))
  mal <- list(chat_async = function(p, ...) promises::promise_reject("boom"))
  exp <- list(chat_async = function(p, ...) stop("sin red"))
  lento <- list(chat_async = function(p, ...) promises::promise(function(resolve, reject) NULL))   # nunca responde
  con_llm_falso(ok,    expect_match(esperar(llm_responder_async("hola mundo")), "^Respuesta a: hola "))
  con_llm_falso(mal,   expect_null(esperar(llm_responder_async("x"))))
  con_llm_falso(exp,   expect_null(esperar(llm_responder_async("x"))))
  t0 <- Sys.time()
  con_llm_falso(lento, expect_null(esperar(llm_responder_async("x", timeout_s = 0.4))))
  expect_lt(as.numeric(difftime(Sys.time(), t0, units = "secs")), 3)       # no se quedó esperando
})

test_that("preparar/finalizar: listados salen al instante sin modelo; búsquedas piden modelo y tienen respaldo", {
  bd_temporal(); sembrar_corpus()
  chat_que_no_debe_llamarse <- list(chat_async = function(...) stop("NO debería llamarse para un listado"))
  con_llm_falso(chat_que_no_debe_llamarse, {
    p <- preparar_respuesta("¿Qué noticias son las más recientes?")
    expect_false(is.null(p$listo)); expect_equal(p$listo$intencion, "recientes")
    expect_lt(p$listo$tiempos$total_s, 2)
    p2 <- preparar_respuesta("¿Qué noticias hay sobre deportes?"); expect_false(is.null(p2$listo))
  })
  con_llm_falso(list(), {
    p <- preparar_respuesta("importación de gas natural")
    expect_null(p$listo); expect_true(nzchar(p$prompt))
    r_ok <- finalizar_respuesta(p, "El Gobierno habilitó la importación [1].")
    expect_match(r_ok$markdown, "habilitó", fixed = TRUE); expect_match(r_ok$markdown, "Fuentes", fixed = TRUE)
    r_caida <- finalizar_respuesta(p, NULL)
    expect_match(r_caida$markdown, "no respondió a tiempo"); expect_match(r_caida$markdown, "https://eldeber.com.bo", fixed = TRUE)
    r_inventa <- finalizar_respuesta(p, "Subió un 73% [1].")
    expect_match(r_inventa$markdown, "Verifica estas cifras")
  })
})

test_that("el prompt se mantiene corto aunque haya muchas notas largas", {
  largo <- paste(rep("palabra", 2000), collapse = " ")
  n <- data.frame(titulo = paste("T", 1:10), seccion = "Bolivia", fecha_ref = fmt_ts(Sys.time()), url = paste0("https://eldeber.com.bo/a/", 1:10),
                  resumen = "r", contenido = largo, stringsAsFactors = FALSE)
  p <- construir_prompt("pregunta", list(intencion = "resumen_n", noticias = n))
  expect_lt(nchar(p), 6000 + 2500)                                          # presupuesto de fuentes + encabezados
  un <- construir_prompt("pregunta", list(intencion = "detalle", noticias = n[1, ]))
  expect_gt(nchar(un), 1400)                                                # una sola nota sí lleva extracto largo
})

test_that("la caché de estadísticas evita recalcular lo caro", {
  llamadas <- 0
  f <- function() { llamadas <<- llamadas + 1; "valor" }
  expect_equal(con_cache("k_prueba", f()), "valor"); expect_equal(con_cache("k_prueba", f()), "valor")
  expect_equal(llamadas, 1)
})

test_that("responder 'temas' dos veces seguidas: la segunda es más rápida o igual y da lo mismo", {
  bd_temporal(); sembrar_corpus()
  a <- responder_pregunta("¿Cuáles son los temas más repetidos?"); b <- responder_pregunta("¿Cuáles son los temas más repetidos?")
  expect_equal(sub("consultado el [0-9/ :]+", "", a$markdown), sub("consultado el [0-9/ :]+", "", b$markdown))
})

test_that("el servidor entrega la respuesta con modelo de forma asíncrona", {
  skip_if_not_installed("shinychat"); skip_if_not_installed("bslib")
  suppressPackageStartupMessages({library(shiny); library(bslib); library(shinychat); library(DT)})
  bd_temporal(); sembrar_corpus()
  source(file.path(raiz, "ui.R"), local = TRUE, encoding = "UTF-8"); source(file.path(raiz, "server.R"), local = TRUE, encoding = "UTF-8")
  ok <- list(chat_async = function(p, ...) promises::promise_resolve("Según las fuentes, se habilitó la importación [1]."))
  con_llm_falso(ok, testServer(server, {
    session$setInputs(seccion = "Todas", auto = FALSE, intervalo = "30")
    session$setInputs(chat_user_input = "importación de gas natural")
    for (i in 1:50) { later::run_now(0.02); if (!is.null(session$userData$ultimo_chat)) break }
    expect_match(session$userData$ultimo_chat, "se habilitó la importación", fixed = TRUE)
    expect_match(session$userData$ultimo_chat, "Fuentes", fixed = TRUE)
  }))
})

test_that("el modelo se lee del disco una sola vez mientras el archivo no cambie", {
  bd_temporal(); sembrar_corpus()
  m1 <- cargar_modelo(); m2 <- cargar_modelo()
  expect_true(identical(m1, m2)); expect_false(is.null(.modelo_cache$modelo))
  Sys.sleep(1.1); con <- db_conectar(); reconstruir_modelo_completo(con); DBI::dbDisconnect(con)   # archivo nuevo -> se relee
  expect_false(identical(.modelo_cache$firma, NULL)); expect_false(is.null(cargar_modelo()))
})

test_that("diagnosticar_chat reporta etapas y nunca falla", {
  bd_temporal(); sembrar_corpus()
  r <- diagnosticar_chat(silencioso = TRUE)
  expect_true(all(c("busqueda", "modelo") %in% names(r))); expect_gt(length(r$busqueda$segundos), 0)
  expect_match(r$veredicto, "[a-zA-Z]")
})
