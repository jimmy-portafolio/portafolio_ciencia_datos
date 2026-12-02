SITEMAP <- '<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">
 <url><loc>https://eldeber.com.bo/economia/nota-a_1793000001</loc><lastmod>2026-11-14T15:30:00Z</lastmod>
  <news:news><news:publication_date>2026-11-14T13:00:00Z</news:publication_date><news:title>  Titular   con espacios </news:title>
  <news:keywords>gas, energía, gas, </news:keywords></news:news></url>
 <url><loc>https://eldeber.com.bo/login</loc><lastmod>2026-11-14T15:30:00Z</lastmod>
  <news:news><news:publication_date>2026-11-14T13:00:00Z</news:publication_date><news:title>No es noticia</news:title></news:news></url>
 <url><loc>https://eldeber.com.bo/economia/nota-a_1793000001</loc><lastmod>2026-11-14T15:30:00Z</lastmod>
  <news:news><news:publication_date>2026-11-14T13:00:00Z</news:publication_date><news:title>Duplicada</news:title></news:news></url>
</urlset>'

test_that("el sitemap se parsea, filtra, deduplica y convierte de UTC a hora de La Paz", {
  sm <- parsear_sitemap_noticias(SITEMAP)
  expect_equal(nrow(sm), 1)                                       # /login excluido, duplicado fuera
  expect_equal(sm$titulo, "Titular con espacios")
  expect_equal(sm$fecha_publicacion, "2026-11-14 09:00:00")       # UTC-4
  expect_equal(sm$lastmod, "2026-11-14 11:30:00")
  expect_equal(sm$etiquetas, "gas; energía")
  expect_equal(sm$seccion, "Economía")
})

test_that("un XML inválido o vacío no rompe el ciclo", {
  expect_equal(nrow(parsear_sitemap_noticias("esto no es xml")), 0)
  expect_equal(nrow(parsear_sitemap_noticias('<urlset></urlset>')), 0)
})

test_that("es_url_articulo acepta notas y rechaza menús, otros dominios y cuentas", {
  expect_true(es_url_articulo("https://eldeber.com.bo/economia/algo-pasa_1793000001"))
  expect_false(es_url_articulo("https://eldeber.com.bo/economia"))
  expect_false(es_url_articulo("https://otrositio.com/economia/algo_1793000001"))
  expect_false(es_url_articulo("https://eldeber.com.bo/autor/juan_1793000001"))
})

test_that("la fecha de respaldo sale del ID de la URL y no inventa fechas", {
  f <- fecha_desde_id("https://eldeber.com.bo/pais/x_1793272278")
  expect_equal(format(f, "%Y", tz = "UTC"), "2026")
  expect_true(is.na(fecha_desde_id("https://eldeber.com.bo/pais/x_123")))
})

test_that("extraer_listado toma enlaces de titulares y descarta los cortos", {
  html <- xml2::read_html('<html><body>
    <h2><a href="/economia/primera-nota-larga-aqui_1793000001">Primera nota con titular largo</a></h2>
    <h3><a href="/deportes/corto_1793000002">Corto</a></h3>
    <h2><a href="/economia/primera-nota-larga-aqui_1793000001">Primera nota con titular largo</a></h2>
    <p><a href="/economia/sin-encabezado_1793000003">Enlace suelto sin h2 ni nada</a></p></body></html>')
  l <- extraer_listado(html, "https://eldeber.com.bo/", "Portada")
  expect_equal(nrow(l), 1); expect_equal(l$posicion, 1L)
})
