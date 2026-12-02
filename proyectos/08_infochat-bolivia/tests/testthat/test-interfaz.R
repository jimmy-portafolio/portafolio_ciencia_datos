test_that("hace_tiempo da textos naturales", {
  ahora <- as.POSIXct("2026-11-15 12:00:00", tz = ZONA_HORARIA)
  expect_equal(hace_tiempo("2026-11-15 11:59:40", ahora), "ahora mismo")
  expect_equal(hace_tiempo("2026-11-15 11:30:00", ahora), "hace 30 min")
  expect_equal(hace_tiempo("2026-11-15 07:00:00", ahora), "hace 5 h")
  expect_equal(hace_tiempo("2026-11-14 09:00:00", ahora), "ayer")
  expect_equal(hace_tiempo("2026-11-01 09:00:00", ahora), "01/11/2026")
  expect_equal(hace_tiempo(NA), "fecha desconocida")
})

test_that("slug de sección sirve como clase CSS", {
  expect_equal(slug_seccion("Santa Cruz"), "santa-cruz"); expect_equal(slug_seccion("Economía"), "economia")
  expect_equal(slug_seccion(NA), "otras")
})

test_that("las tarjetas escapan HTML, solo enlazan http(s) y no cargan imágenes si se desactiva", {
  d <- data.frame(titulo = "<script>alert(1)</script> Nota", url = "https://eldeber.com.bo/a/b_1793000001", seccion = "Deportes",
                  autor = "Ana <b>", tema = "Deportes", resumen = "Resumen", fecha_ref = fmt_ts(Sys.time()),
                  imagen = "https://eldeber.com.bo/img.jpg", stringsAsFactors = FALSE)
  html <- as.character(tarjeta_noticia(d))
  expect_false(grepl("<script>", html, fixed = TRUE)); expect_match(html, "&lt;script&gt;", fixed = TRUE)
  expect_match(html, "<img", fixed = TRUE); expect_match(html, 'loading="lazy"', fixed = TRUE)
  expect_match(html, 'data-accion="leer"', fixed = TRUE); expect_match(html, 'data-accion="preguntar"', fixed = TRUE)
  old <- MOSTRAR_IMAGENES; assign("MOSTRAR_IMAGENES", FALSE, envir = globalenv()); on.exit(assign("MOSTRAR_IMAGENES", old, envir = globalenv()))
  expect_false(grepl("<img", as.character(tarjeta_noticia(d)), fixed = TRUE))
  d$imagen <- "javascript:alert(1)"; assign("MOSTRAR_IMAGENES", TRUE, envir = globalenv())
  expect_false(grepl("<img", as.character(tarjeta_noticia(d)), fixed = TRUE))
})

test_that("el lector muestra solo un extracto corto y el enlace a la nota original", {
  largo <- paste(rep("palabra", 400), collapse = " ")
  d <- data.frame(titulo = "T", url = "https://eldeber.com.bo/a/b_1793000001", seccion = "Bolivia", autor = NA, tema = "Política",
                  resumen = "R", contenido = largo, fecha_ref = fmt_ts(Sys.time()), imagen = NA, stringsAsFactors = FALSE)
  html <- as.character(modal_lectura(d))
  expect_lt(nchar(html), 3500)
  expect_match(html, "https://eldeber.com.bo/a/b_1793000001", fixed = TRUE)
  expect_match(html, "extracto")
})

test_that("la búsqueda del portal ignora tildes y mayúsculas y exige todas las palabras", {
  df <- data.frame(titulo = c("Gas natural para termoeléctricas", "Fútbol: gana Oriente"), resumen = c("Importación", "Partido"),
                   etiquetas = NA, tema = c("Economía", "Deportes"), seccion = c("Economía", "Deportes"), stringsAsFactors = FALSE)
  expect_equal(nrow(filtrar_busqueda(df, "GAS termoelectricas")), 1)
  expect_equal(nrow(filtrar_busqueda(df, "gas futbol")), 0)
  expect_equal(nrow(filtrar_busqueda(df, "")), 2)
})

test_that("el portal ordena primero lo de portada y luego lo más reciente", {
  df <- data.frame(titulo = c("a", "b", "c"), fecha_ref = c("2026-11-15 10:00:00", "2026-11-15 08:00:00", "2026-11-15 09:00:00"),
                   en_portada = c(0, 1, 0), stringsAsFactors = FALSE)
  expect_equal(ordenar_portal(df)$titulo, c("b", "a", "c"))
})

test_that("el tema de gráficos cambia con el modo", {
  expect_false(identical(tema_grafico("dark")$text$colour, tema_grafico("light")$text$colour))
})

test_that("los archivos web existen y el JS usa manejadores con un argumento", {
  expect_true(file.exists(file.path(raiz, "www", "estilos.css")))
  js <- readLines(file.path(raiz, "www", "chat_flotante.js"), warn = FALSE, encoding = "UTF-8")
  expect_false(any(grepl("addCustomMessageHandler\\('[a-z_]+', function \\(\\)", js)))
})
