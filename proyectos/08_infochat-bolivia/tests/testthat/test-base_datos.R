test_that("una base de la v1.0 se migra sin perder datos", {
  td <- bd_temporal()
  con <- db_conectar()
  DBI::dbExecute(con, "ALTER TABLE noticias DROP COLUMN lastmod_sitemap")
  DBI::dbExecute(con, "ALTER TABLE noticias DROP COLUMN fuente_fecha")
  DBI::dbDisconnect(con)
  # Insert estilo v1.0 (sin las columnas nuevas)
  con <- db_conectar()
  DBI::dbExecute(con, "INSERT INTO noticias (titulo, url, fecha_extraccion, estado) VALUES ('Vieja','https://eldeber.com.bo/pais/v_1793000009','2026-11-01 10:00:00','activo')")
  DBI::dbDisconnect(con)
  db_inicializar()                                   # aplica db_migrar
  con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
  cols <- DBI::dbGetQuery(con, "PRAGMA table_info(noticias)")$name
  expect_true(all(c("lastmod_sitemap", "fuente_fecha") %in% cols))
  expect_equal(nrow(db_noticias_por_url(con)), 1)
})

test_that("db_depurar borra solo preguntas y portadas vencidas", {
  bd_temporal(); con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
  viejo <- format(Sys.time() - 400 * 86400, "%Y-%m-%d %H:%M:%S"); hoy <- ahora_iso()
  DBI::dbExecute(con, "INSERT INTO preguntas (pregunta, respuesta, fecha_consulta, fuentes_utilizadas) VALUES ('a','b',?,''),('c','d',?,'')", params = list(viejo, hoy))
  DBI::dbExecute(con, "INSERT INTO portadas (fecha_extraccion, seccion, posicion, url, titulo) VALUES (?,'Portada',1,'u','t'),(?,'Portada',1,'u','t')", params = list(viejo, hoy))
  r <- db_depurar(con)
  expect_equal(unname(r["preguntas"]), 1); expect_equal(unname(r["portadas"]), 1)
  expect_equal(DBI::dbGetQuery(con, "SELECT COUNT(*) n FROM preguntas")$n, 1)
})

test_that("db_leer_noticias filtra por sección y devuelve fecha_ref", {
  bd_temporal(); con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
  db_insertar_noticia(con, nota_prueba())
  db_insertar_noticia(con, nota_prueba(url = "https://eldeber.com.bo/deportes/x_1793000002", seccion = "Deportes", titulo = "Fútbol de prueba"))
  expect_equal(nrow(db_leer_noticias(con, "Deportes")), 1)
  expect_true("fecha_ref" %in% names(db_leer_noticias(con)))
})
