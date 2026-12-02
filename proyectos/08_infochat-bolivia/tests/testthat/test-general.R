# v1.4: el chat también conversa (preguntas cotidianas) cuando hay IA, y recuerda lo dicho. Modelos FALSOS.
# Doble con la firma REAL de ellmer: chat_async(..., tool_mode) NO acepta `echo`; lo que reciba lo toma como texto
chat_real <- function(respuesta = "ok", visto = NULL) {
  e <- new.env(); e$prompts <- character()
  list(env = e,
       chat = function(prompt, echo = NULL) { e$prompts <- c(e$prompts, prompt); if (is.function(respuesta)) respuesta(prompt) else respuesta },
       chat_async = function(..., tool_mode = "concurrent") {
         a <- list(...)
         if (!is.null(names(a)) && any(nzchar(names(a)))) return(promises::promise_reject("argumento nombrado inesperado en chat_async"))
         e$prompts <- c(e$prompts, a[[1]])
         promises::promise_resolve(if (is.function(respuesta)) respuesta(a[[1]]) else respuesta)
       })
}

test_that("llm_responder_async no pasa argumentos extra a chat_async (antes 'echo' se mezclaba con el mensaje)", {
  ch <- chat_real("Hola Jimmy")
  con_llm_falso(ch, expect_equal(esperar(llm_responder_async("hola")), "Hola Jimmy"))
})

test_that("las preguntas cotidianas ya no disparan listados de noticias", {
  for (q in c("Explícame paso a paso cómo hacer arroz", "¿Qué pasa si mezclo agua con aceite?", "¿Cuáles son los principales ríos de Bolivia?",
              "Dame una receta de una hora", "¿Qué libros recientes recomiendas?", "¿Qué hay de nuevo en el iPhone?"))
    expect_equal(detectar_intencion(q), "busqueda", info = q)
  expect_equal(detectar_intencion("¿Qué noticias son las más recientes?"), "recientes")
  expect_equal(detectar_intencion("¿Qué pasó hoy en Bolivia?"), "recientes")
  expect_equal(detectar_intencion("¿Cuáles son las noticias más importantes del día?"), "importantes")
  expect_equal(detectar_intencion("Dame un resumen de las últimas 10 noticias"), "resumen_n")
  expect_equal(detectar_intencion("¿Qué hay de nuevo en las noticias?"), "nuevo")
})

test_that("con IA: 'hola me llamo Jimmy' y 'qué es la fotosíntesis' se contestan como conversación, sin fuentes", {
  bd_temporal(); sembrar_corpus()
  ch <- chat_real(function(p) if (grepl("Jimmy", p) && grepl("llamo", p)) "¡Hola, Jimmy! Mucho gusto." else "Es el proceso por el que las plantas fabrican su alimento con luz.")
  con_llm_falso(ch, {
    p <- preparar_respuesta("hola me llamo Jimmy")
    expect_equal(p$modo, "general"); expect_null(p$listo)
    r <- finalizar_respuesta(p, esperar(llm_responder_async(p$prompt, system_prompt = SYSTEM_PROMPT_GENERAL)))
    expect_match(r$markdown, "Jimmy", fixed = TRUE); expect_null(r$fuentes); expect_equal(r$intencion, "general")
    expect_false(grepl("Fuentes", r$markdown, fixed = TRUE)); expect_match(r$markdown, "no proviene de El Deber")
    # segundo turno: recuerda el nombre
    p2 <- preparar_respuesta("¿cómo me llamo?", memoria = r$memoria)
    expect_equal(p2$modo, "general"); expect_match(p2$prompt, "Jimmy", fixed = TRUE)
    p3 <- preparar_respuesta("¿Qué es la fotosíntesis?")
    expect_equal(p3$modo, "general")
  })
})

test_that("los saludos simples siguen siendo instantáneos, y los que traen más contenido van al modelo", {
  expect_equal(tipo_charla("¡Hola!", con_llm = TRUE), "saludo")
  expect_null(tipo_charla("hola, me llamo Jimmy", con_llm = TRUE))
  expect_null(tipo_charla("ayúdame con mi tarea", con_llm = TRUE))
  expect_equal(tipo_charla("ayúdame con mi tarea", con_llm = FALSE), "ayuda")
  expect_match(respuesta_charla("ayuda", con_llm = TRUE), "cualquier pregunta")
})

test_that("las preguntas de NOTICIAS sin evidencia siguen respondiendo exactamente MENSAJE_SIN_INFO (aun con IA)", {
  bd_temporal(); sembrar_corpus()
  con_llm_falso(chat_real("no debería usarse"), {
    p <- preparar_respuesta("¿Qué noticias hay sobre la fotosíntesis de los cactus?")
    expect_false(is.null(p$listo)); expect_equal(p$listo$markdown, MENSAJE_SIN_INFO)
  })
})

test_that("con IA y noticias con evidencia: responde con fuentes; si el modelo se abstiene en algo NO periodístico, conversa", {
  bd_temporal(); sembrar_corpus()
  n_antes <- { con <- db_conectar(); on.exit(DBI::dbDisconnect(con)); DBI::dbGetQuery(con, "SELECT COUNT(*) n FROM preguntas")$n }
  ch <- chat_real(function(p) if (grepl("FUENTES:", p, fixed = TRUE)) MENSAJE_SIN_INFO else "Respuesta general de prueba.")
  con_llm_falso(ch, {
    r <- responder_pregunta("importación de gas natural")   # el modelo se abstiene y no pedía noticias -> conversa, sin fuentes
    expect_equal(r$intencion, "general"); expect_null(r$fuentes)
    ch2 <- chat_real(function(p) if (grepl("FUENTES:", p, fixed = TRUE)) "Según las fuentes, el Gobierno habilitó la importación [1]." else "x")
    con_llm_falso(ch2, { r2 <- responder_pregunta("importación de gas natural"); expect_match(r2$markdown, "Fuentes", fixed = TRUE) })
  })
  # sin modelo: una pregunta general mantiene el comportamiento anterior
  r0 <- responder_pregunta("¿Qué es la fotosíntesis?"); expect_equal(r0$markdown, MENSAJE_SIN_INFO)
})

test_that("si el modelo no responde, el aviso nombra el proveedor real y el motivo (no siempre habla de Ollama)", {
  g <- globalenv(); o <- list(p = g$LLM_PROVEEDOR, m = g$LLM_MODELO); on.exit({assign("LLM_PROVEEDOR", o$p, envir = g); assign("LLM_MODELO", o$m, envir = g)})
  prep <- list(modo = "general", pregunta = "hola", memoria = NULL, t0 = Sys.time(), busqueda_s = 0, prompt = "x")
  assign("LLM_PROVEEDOR", "ollama", envir = g); assign("LLM_MODELO", "llama3.1", envir = g)
  r <- finalizar_respuesta(prep, NULL)
  expect_match(r$markdown, "no respondió"); expect_match(r$markdown, "Ollama")
  assign("LLM_PROVEEDOR", "google", envir = g); assign("LLM_MODELO", "gemini-2.5-flash", envir = g)
  registrar_error_llm("HTTP 404 Not Found. models/gemini-2.5-flash is no longer available. key=AIzaSyA1234567890abcdefgh")
  r2 <- finalizar_respuesta(prep, NULL)
  expect_match(r2$markdown, "google · gemini-2.5-flash", fixed = TRUE)
  expect_match(r2$markdown, "no longer available", fixed = TRUE)           # motivo real
  expect_false(grepl("ollama pull", r2$markdown, fixed = TRUE))            # no manda a instalar Ollama
  expect_false(grepl("AIzaSyA1234567890", r2$markdown, fixed = TRUE))      # la clave nunca se muestra
})

test_that("la memoria conserva solo los últimos turnos y recorta mensajes largos; no se guarda en la base", {
  m <- NULL
  for (i in 1:10) m <- memoria_con_turno(m, paste("pregunta", i), paste(rep("palabra", 300), collapse = " "))
  expect_lte(length(m$historial), HISTORIAL_TURNOS)
  expect_true(all(nchar(vapply(m$historial, `[[`, "", "texto")) <= HISTORIAL_CHARS + 1))
  bd_temporal(); sembrar_corpus()
  ch <- chat_real("Claro, Jimmy.")
  con_llm_falso(ch, {
    p <- preparar_respuesta("me llamo Jimmy y vivo en Cochabamba")
    finalizar_respuesta(p, "Claro, Jimmy.")
    con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
    expect_equal(DBI::dbGetQuery(con, "SELECT COUNT(*) n FROM preguntas WHERE pregunta LIKE '%Jimmy%'")$n, 0)
  })
})

test_that("diagnóstico de la IA: filtra modelos de chat de Google y corre sin IA configurada", {
  ms <- list(list(name = "models/gemini-3.8-flash", supportedGenerationMethods = list("generateContent", "countTokens")),
             list(name = "models/gemini-embedding-001", supportedGenerationMethods = list("embedContent")),
             list(name = "models/gemini-3.5-flash-lite", supportedGenerationMethods = list("generateContent")),
             list(name = "models/gemini-3.8-flash-tts", supportedGenerationMethods = list("generateContent")),
             list(name = "models/imagen-4", supportedGenerationMethods = list("predict")))
  expect_equal(elegir_modelos_chat(ms), c("gemini-3.5-flash-lite", "gemini-3.8-flash"))
  expect_equal(elegir_modelos_chat(NULL), character())
  r <- diagnosticar_llm(silencioso = TRUE)        # LLM_PROVEEDOR = "ninguno" en las pruebas
  expect_false(isTRUE(r$respondio)); expect_null(r$disponibles)
  # el aviso «con Ollama» solo se muestra si de verdad se usa Ollama
  expect_match(paste(readLines(file.path(raiz, "ui.R"), encoding = "UTF-8"), collapse = " "), 'identical\\(LLM_PROVEEDOR, "ollama"\\)\\) "Pensando')
})

test_that("error 503: se limpia el mensaje, se reintenta solo y el último reintento usa el modelo de respaldo", {
  g <- globalenv()
  o <- list(c = g$crear_chat_llm, l = g$llm_configurado, e = g$ESPERA_REINTENTO_S, r = g$LLM_MODELO_RESPALDO)
  on.exit({assign("crear_chat_llm", o$c, envir = g); assign("llm_configurado", o$l, envir = g)
           assign("ESPERA_REINTENTO_S", o$e, envir = g); assign("LLM_MODELO_RESPALDO", o$r, envir = g)})
  assign("llm_configurado", function() TRUE, envir = g); assign("ESPERA_REINTENTO_S", 0.05, envir = g)
  assign("LLM_MODELO_RESPALDO", "modelo-respaldo", envir = g)
  # 1) el mensaje llega sin códigos de color y sin la clave
  registrar_error_llm("\033[38;5;232mHTTP 503 Service Unavailable. \033[36mℹ\033[38;5;232m gemini is currently experiencing high demand [service_unavailable]\033[39m key=AIzaSyA1234567890abcdefgh")
  expect_false(grepl("\033", ultimo_error_llm(), fixed = TRUE)); expect_false(grepl("[38;5", ultimo_error_llm(), fixed = TRUE))
  expect_false(grepl("AIzaSyA1234567890", ultimo_error_llm(), fixed = TRUE)); expect_true(error_transitorio(ultimo_error_llm()))
  expect_false(error_transitorio("HTTP 404 Not Found")); expect_false(error_transitorio("HTTP 401 API key not valid"))
  # 2) falla 2 veces con 503 y a la tercera responde: debe usar el modelo de respaldo en el último intento
  usados <- character(); n <- 0
  assign("crear_chat_llm", function(system_prompt = NULL, modelo = NULL) {
    usados <<- c(usados, if (is.null(modelo)) "principal" else modelo)
    list(chat_async = function(p) { n <<- n + 1
      promises::promise(function(resolve, reject) if (n < 3) reject(simpleError("HTTP 503 Service Unavailable: high demand")) else resolve("ok respaldo")) },
      chat = function(p, ...) { n <<- n + 1; if (n < 3) stop("HTTP 503 Service Unavailable: high demand") else "ok respaldo" })
  }, envir = g)
  expect_equal(esperar(llm_responder_async("hola"), max_s = 10), "ok respaldo")
  expect_equal(usados, c("principal", "principal", "modelo-respaldo")); expect_null(ultimo_error_llm())
  # 3) sincrónico: igual
  usados <- character(); n <- 0
  expect_equal(llm_responder("hola"), "ok respaldo"); expect_equal(usados, c("principal", "principal", "modelo-respaldo"))
  # 4) un error NO temporal (clave mala) no se reintenta
  usados <- character()
  assign("crear_chat_llm", function(system_prompt = NULL, modelo = NULL) { usados <<- c(usados, "x")
    list(chat_async = function(p) promises::promise(function(resolve, reject) reject(simpleError("HTTP 401 API key not valid")))) }, envir = g)
  expect_null(esperar(llm_responder_async("hola"), max_s = 5)); expect_length(usados, 1)
  # 5) el aviso del chat explica que es temporal y NO manda a revisar la clave
  a <- list(LLM_PROVEEDOR = g$LLM_PROVEEDOR, LLM_MODELO = g$LLM_MODELO); on.exit({assign("LLM_PROVEEDOR", a$LLM_PROVEEDOR, envir = g); assign("LLM_MODELO", a$LLM_MODELO, envir = g)}, add = TRUE)
  assign("LLM_PROVEEDOR", "google", envir = g); assign("LLM_MODELO", "gemini-3.8-flash", envir = g); assign("LLM_MODELO_RESPALDO", "", envir = g)
  registrar_error_llm("HTTP 503 Service Unavailable. gemini-3.8-flash is currently experiencing high demand")
  m <- mensaje_modelo_sin_respuesta()
  expect_match(m, "temporal del servicio"); expect_match(m, "INFOCHAT_MODELO_RESPALDO", fixed = TRUE); expect_false(grepl("bien copiada", m, fixed = TRUE))
})
