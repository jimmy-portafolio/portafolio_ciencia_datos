test_that("detección de intención", {
  expect_equal(detectar_intencion("¿Qué cambió en la portada desde la última actualización?"), "que_cambio")
  expect_equal(detectar_intencion("Resume esta noticia: https://eldeber.com.bo/pais/x_1793000001"), "resumir_url")
  expect_equal(detectar_intencion("¿Qué está en tendencia hoy?"), "tendencias")
  expect_equal(detectar_intencion("Dame una cronología del caso maletas"), "cronologia")
  expect_equal(detectar_intencion("¿Cuáles son los temas más repetidos?"), "temas")
  expect_equal(detectar_intencion("¿Qué noticias hay sobre deportes?"), "seccion")
  expect_equal(detectar_intencion("Busca noticias sobre inflación en Bolivia"), "busqueda")   # Bolivia NO es sección aquí
  expect_equal(detectar_intencion("noticias sobre economía y el dólar paralelo"), "busqueda")
})

test_that("seguimiento: ordinales y 'más detalles' apuntan a la fuente del turno anterior", {
  mem <- list(pregunta = "x", urls = c("u1", "u2", "u3"))
  expect_equal(resolver_seguimiento("dame más detalles de la segunda", mem), "u2")
  expect_equal(resolver_seguimiento("amplía la última", mem), "u3")
  expect_equal(resolver_seguimiento("más detalles", mem), "u1")
  expect_null(resolver_seguimiento("dame más detalles", NULL))
  expect_null(resolver_seguimiento("¿qué pasa con el dólar?", mem))
  expect_null(resolver_seguimiento("la octava", mem))
})

test_that("verificación de cifras: detecta números ausentes en las fuentes", {
  ctx <- "FECHA: 14/11/2026\n[1] La minería aportó el 58% de las regalías, unos 1.200 millones."
  expect_length(cifras_sin_respaldo("Aportó el 58% [1] y 1,200 millones.", ctx), 0)
  expect_equal(cifras_sin_respaldo("Aportó el 73% [1].", ctx), "73")
  expect_length(cifras_sin_respaldo("Según la fuente [1] y [2].", ctx), 0)   # índices de cita no cuentan
})

test_that("formatear_fuentes incluye título, URL, fecha y consulta", {
  n <- data.frame(titulo = "Nota [rara]", url = "https://eldeber.com.bo/a/b_1793000001", seccion = "Economía",
                  fecha_ref = fmt_ts(Sys.time()), stringsAsFactors = FALSE)
  f <- formatear_fuentes(n)
  expect_match(f, "https://eldeber.com.bo/a/b_1793000001", fixed = TRUE)
  expect_match(f, "consultado el"); expect_match(f, "HOY")
  expect_false(grepl("\\[rara\\]", f))          # corchetes escapados para no romper el enlace markdown
})

test_that("responder_pregunta: base vacía, abstención, búsqueda con fuentes y seguimiento", {
  bd_temporal()
  expect_match(responder_pregunta("¿Qué pasó hoy?")$markdown, "Actualizar", fixed = TRUE)
  sembrar_corpus()
  r0 <- responder_pregunta("Mundial de curling en Marte")
  expect_equal(r0$markdown, MENSAJE_SIN_INFO)
  r1 <- responder_pregunta("importación de gas natural")
  expect_match(r1$markdown, "Fuentes", fixed = TRUE); expect_match(r1$markdown, "https://eldeber.com.bo", fixed = TRUE)
  expect_gt(length(r1$memoria$urls), 0)
  r2 <- responder_pregunta("dame más detalles de la primera", memoria = r1$memoria)
  expect_equal(r2$intencion, "detalle"); expect_equal(nrow(r2$fuentes), 1)
  expect_equal(r2$fuentes$url, r1$memoria$urls[1])
})

test_that("pregunta con solo una sección lista las últimas notas de esa sección", {
  bd_temporal(); co <- sembrar_corpus()
  r <- responder_pregunta("¿Qué noticias hay sobre deportes?")
  expect_equal(r$intencion, "seccion")
  expect_true(all(r$fuentes$seccion == "Deportes"))
})

test_that("las preguntas se guardan sin datos personales y se pueden depurar", {
  bd_temporal(); sembrar_corpus()
  responder_pregunta("importación de gas natural")
  con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
  expect_setequal(names(DBI::dbGetQuery(con, "SELECT * FROM preguntas")), c("id", "pregunta", "respuesta", "fecha_consulta", "fuentes_utilizadas"))
})

test_that("charla básica: saludos, gracias y ayuda se responden sin buscar noticias", {
  expect_equal(tipo_charla("¡Hola!"), "saludo"); expect_equal(tipo_charla("Buenas tardes"), "saludo")
  expect_equal(tipo_charla("muchas gracias"), "gracias"); expect_equal(tipo_charla("¿Qué puedes hacer?"), "ayuda")
  expect_equal(tipo_charla("chau"), "despedida")
  expect_null(tipo_charla("hola, qué noticias hay sobre el dólar paralelo en Santa Cruz hoy"))   # pregunta larga: se busca
  expect_null(tipo_charla("holanda campeón"))                                                    # "hola" no es prefijo de palabra
  bd_temporal()                                                                                    # incluso con la base vacía
  r <- responder_pregunta("hola"); expect_equal(r$intencion, "charla"); expect_match(r$markdown, "InfoChat")
})

test_that("sin clave válida no se intenta llamar al modelo (modo sin IA)", {
  g <- globalenv(); old <- g$LLM_PROVEEDOR; on.exit({assign("LLM_PROVEEDOR", old, envir = g)})
  clave_old <- Sys.getenv("ANTHROPIC_API_KEY"); on.exit(Sys.setenv(ANTHROPIC_API_KEY = clave_old), add = TRUE)
  assign("LLM_PROVEEDOR", "anthropic", envir = g)
  Sys.setenv(ANTHROPIC_API_KEY = ""); expect_false(llm_configurado()); expect_null(crear_chat_llm())
  Sys.setenv(ANTHROPIC_API_KEY = "pon_tu_clave_aqui"); expect_false(llm_configurado())
  Sys.setenv(ANTHROPIC_API_KEY = "sk-ant-ejemplo"); expect_true(llm_configurado())
  assign("LLM_PROVEEDOR", "ollama", envir = g); expect_true(llm_configurado())
  assign("LLM_PROVEEDOR", "inventado", envir = g); expect_false(llm_configurado())
})

test_that("nota abierta en el portal: 'esos 11 viajes' se resuelve sobre ESA nota, no sobre una búsqueda", {
  mem <- list(nota_abierta = "https://eldeber.com.bo/pais/viajes_1793000009")
  u <- "https://eldeber.com.bo/pais/viajes_1793000009"
  expect_equal(resolver_seguimiento("quiero una lista de esos 11 viajes", mem), u)
  expect_equal(resolver_seguimiento("resume esta nota", mem), u)
  expect_equal(resolver_seguimiento("¿qué dice el artículo sobre Uruguay?", mem), u)
  expect_null(resolver_seguimiento("¿qué pasa con el dólar?", mem))             # sin referencia clara: búsqueda normal
  expect_null(resolver_seguimiento("dame las 10 noticias de hoy", mem))         # "noticias" plural: no es la nota abierta
  expect_null(resolver_seguimiento("quiero una lista de esos 11 viajes", NULL)) # sin nota abierta ni memoria
  # con ordinal gana la memoria del turno anterior
  mem2 <- list(nota_abierta = u, urls = c("a", "b"))
  expect_equal(resolver_seguimiento("dame más detalles de la segunda", mem2), "b")
})

test_that("el prompt de la nota abierta lleva el texto de la nota y pide respetar el formato (lista)", {
  bd_temporal(); con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
  u <- "https://eldeber.com.bo/pais/viajes_1793000009"
  db_insertar_noticia(con, nota_prueba(url = u, titulo = "Paz suma 11 viajes al exterior",
    contenido = paste("El presidente viajó a Brasil, Argentina, Perú y Uruguay.", strrep("Detalle del viaje. ", 30))))
  fake <- list(chat_async = function(...) NULL)
  con_llm_falso(fake, {
    prep <- preparar_respuesta("quiero una lista de esos 11 viajes", memoria = list(nota_abierta = u))
    expect_null(prep$listo)
    expect_equal(prep$ctx$intencion, "detalle")
    expect_equal(prep$ctx$noticias$url, u)
    expect_match(prep$prompt, "Brasil, Argentina", fixed = TRUE)
    expect_match(prep$prompt, "quiero una lista de esos 11 viajes", fixed = TRUE)
    expect_match(prep$prompt, "entrégala numerada", fixed = TRUE)
  })
  expect_match(SYSTEM_PROMPT, "Respeta el formato", fixed = TRUE)
})
