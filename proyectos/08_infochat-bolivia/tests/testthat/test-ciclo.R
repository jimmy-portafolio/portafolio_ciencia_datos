# Ciclo completo de actualización con la red SIMULADA (sustituimos las funciones que descargan).
con_red_simulada <- function(sitemap, paginas, articulos, codigo) {
  g <- globalenv()
  orig <- list(leer_sitemap_noticias = g$leer_sitemap_noticias, descargar_html = g$descargar_html,
               extraer_articulo = g$extraer_articulo, descubrir_feeds = g$descubrir_feeds,
               reconstruir_modelo_completo = g$reconstruir_modelo_completo, db_respaldar = g$db_respaldar)
  on.exit(for (n in names(orig)) assign(n, orig[[n]], envir = g), add = TRUE)
  llamadas <- new.env(); llamadas$articulos <- character()
  assign("leer_sitemap_noticias", function(...) sitemap, envir = g)
  assign("descargar_html", function(url) if (url %in% names(paginas)) xml2::read_html(paginas[[url]]) else NULL, envir = g)
  assign("descubrir_feeds", function(...) character(), envir = g)
  assign("reconstruir_modelo_completo", function(...) invisible(NULL), envir = g)
  assign("db_respaldar", function(...) invisible(NULL), envir = g)
  assign("extraer_articulo", function(url, titulo_listado = NA, en_portada = FALSE, pista = NULL) {
    llamadas$articulos <- c(llamadas$articulos, url)
    a <- articulos[[url]]; if (is.null(a)) return(NULL)
    a$en_portada <- en_portada
    a$lastmod_sitemap <- if (!is.null(pista)) pista$lastmod else NA_character_
    a
  }, envir = g)
  force(codigo); llamadas
}

U1 <- "https://eldeber.com.bo/economia/uno_1793000001"; U2 <- "https://eldeber.com.bo/economia/dos_1793000002"
portada <- sprintf('<html><body><h2><a href="%s">Titular uno de la portada de hoy</a></h2><h2><a href="%s">Titular dos de la portada de hoy</a></h2></body></html>', U1, U2)
sm <- function(lm1) tibble::tibble(url = c(U1, U2), titulo = c("Titular uno de la portada de hoy", "Titular dos de la portada de hoy"),
                                   fecha_publicacion = NA_character_, lastmod = c(lm1, "2026-11-14 09:00:00"),
                                   etiquetas = c("gas", "dólar"), seccion = "Economía")
SECC <- c("Portada" = "https://eldeber.com.bo/")

test_that("ciclo: descarga lo nuevo, no repite lo conocido, re-descarga lo modificado y registra cambios", {
  bd_temporal()
  arts <- list(nota_prueba(U1, "Titular uno de la portada de hoy", "Contenido original uno."),
               nota_prueba(U2, "Titular dos de la portada de hoy", "Contenido original dos."))
  names(arts) <- c(U1, U2)
  for (i in 1:2) arts[[i]]$lastmod_sitemap <- NA

  # Ciclo 1: base vacía -> 2 notas nuevas
  ll <- con_red_simulada(sm("2026-11-14 08:00:00"), list("https://eldeber.com.bo/" = portada), arts,
                         ejecutar_ciclo_actualizacion(SECC, reconstruir_modelo = FALSE))
  expect_setequal(ll$articulos, c(U1, U2))
  con <- db_conectar(); reg <- db_noticias_por_url(con); DBI::dbDisconnect(con)
  expect_equal(nrow(reg), 2); expect_equal(reg$lastmod_sitemap[reg$url == U1], "2026-11-14 08:00:00")

  # Ciclo 2: nada cambió -> cero descargas
  ll <- con_red_simulada(sm("2026-11-14 08:00:00"), list("https://eldeber.com.bo/" = portada), arts,
                         ejecutar_ciclo_actualizacion(SECC, reconstruir_modelo = FALSE))
  expect_length(ll$articulos, 0)

  # Ciclo 3: El Deber modifica U1 (lastmod nuevo y texto distinto) -> solo U1 se re-descarga y se detecta el cambio
  arts[[U1]] <- nota_prueba(U1, "Titular uno de la portada de hoy", "Contenido CORREGIDO de la nota uno.")
  arts[[U1]]$lastmod_sitemap <- NA
  ll <- con_red_simulada(sm("2026-11-14 11:00:00"), list("https://eldeber.com.bo/" = portada), arts,
                         ejecutar_ciclo_actualizacion(SECC, reconstruir_modelo = FALSE))
  expect_equal(ll$articulos, U1)
  con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
  expect_true("contenido_actualizado" %in% DBI::dbGetQuery(con, "SELECT tipo_cambio FROM cambios")$tipo_cambio)
  expect_match(DBI::dbGetQuery(con, "SELECT contenido FROM noticias WHERE url = ?", params = list(U1))$contenido, "CORREGIDO")
  ext <- DBI::dbGetQuery(con, "SELECT estado FROM extracciones ORDER BY id DESC LIMIT 1")$estado
  expect_equal(ext, "ok")
})

test_that("ciclo: si el sitemap falla, el HTML de la portada basta; si todo falla, queda registrado el error", {
  bd_temporal()
  arts <- list(nota_prueba(U1, "Titular uno de la portada de hoy")); names(arts) <- U1
  ll <- con_red_simulada(sitemap_vacio(), list("https://eldeber.com.bo/" = portada), arts,
                         ejecutar_ciclo_actualizacion(SECC, reconstruir_modelo = FALSE))
  expect_true(U1 %in% ll$articulos)
  con_red_simulada(sitemap_vacio(), list(), list(), ejecutar_ciclo_actualizacion(SECC, reconstruir_modelo = FALSE))
  con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
  expect_equal(DBI::dbGetQuery(con, "SELECT estado FROM extracciones ORDER BY id DESC LIMIT 1")$estado, "error")
  expect_false(file.exists(RUTA_LOCK))     # el bloqueo siempre se libera
})
