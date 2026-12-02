test_that("guardar_articulo distingue nueva / sin cambios / actualizada y registra el cambio", {
  bd_temporal(); con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
  a <- nota_prueba()
  expect_equal(guardar_articulo(con, a), "nueva")
  ex <- db_noticias_por_url(con)
  expect_equal(guardar_articulo(con, a, existente = ex), "sin_cambios")
  b <- nota_prueba(contenido = "Texto distinto, la nota fue corregida por el medio.")
  expect_equal(guardar_articulo(con, b, existente = ex), "actualizada")
  tipos <- DBI::dbGetQuery(con, "SELECT tipo_cambio FROM cambios")$tipo_cambio
  expect_setequal(tipos, c("noticia_nueva", "contenido_actualizado"))
})

test_that("el hash ignora mayúsculas, tildes y espacios pero detecta cambios reales", {
  expect_equal(hash_contenido("Gás  Natural", "Texto A"), hash_contenido("gas natural", "texto   a"))
  expect_false(identical(hash_contenido("Gas", "Texto A"), hash_contenido("Gas", "Texto B")))
})

test_that("comparar_portadas detecta lo que entra, sale, sube y baja", {
  bd_temporal(); con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
  mk <- function(urls) data.frame(posicion = seq_along(urls), url = urls, titulo = paste("T", urls))
  db_guardar_snapshot(con, mk(c("a", "b", "c", "d", "e", "f")), "Portada", "2026-11-14 09:00:00")
  db_guardar_snapshot(con, mk(c("f", "a", "x", "b", "c", "d")), "Portada", "2026-11-14 09:30:00")
  r <- comparar_portadas(con, top = 6)
  expect_equal(r$entran$url, "x"); expect_equal(r$salen$url, "e")
  expect_equal(r$suben$url, "f")            # de 6 a 1
})

test_that("un titular modificado en el listado se registra una sola vez", {
  bd_temporal(); con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
  guardar_articulo(con, nota_prueba())
  reg <- db_noticias_por_url(con)
  l <- data.frame(url = reg$url, titulo = "Titular de prueba sobre el gas, ahora ampliado")
  expect_equal(detectar_titulares_modificados(con, l, reg), 1L)
  expect_equal(detectar_titulares_modificados(con, l, db_noticias_por_url(con)), 0L)
})
