reg_prueba <- function(...) {
  bd_temporal(); con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
  for (a in list(...)) db_insertar_noticia(con, a)
  db_noticias_por_url(con)
}
todos_de <- function(urls) tibble::tibble(posicion = NA_integer_, url = urls, titulo = paste("T", urls), seccion = "Economía", origen = "Sitemap")
sm_de <- function(urls, lastmod) tibble::tibble(url = urls, titulo = "t", fecha_publicacion = NA_character_, lastmod = lastmod, etiquetas = "", seccion = "Economía")

test_that("notas nuevas: primero las de portada y con tope", {
  reg <- reg_prueba()
  todos <- todos_de(c("https://eldeber.com.bo/a/n1_1793000001", "https://eldeber.com.bo/a/n2_1793000002", "https://eldeber.com.bo/a/n3_1793000003"))
  p <- planificar_ciclo(todos, sm_de(character(), character()), reg, en_portada = todos$url[3], max_nuevos = 2)
  expect_equal(p$nuevos$url, todos$url[c(3, 1)])
})

test_that("solo se vuelve a descargar lo que el sitemap marca como modificado", {
  u1 <- "https://eldeber.com.bo/economia/uno_1793000001"; u2 <- "https://eldeber.com.bo/economia/dos_1793000002"
  u3 <- "https://eldeber.com.bo/economia/tres_1793000003"
  reg <- reg_prueba(nota_prueba(u1, lastmod = "2026-11-14 10:00:00"), nota_prueba(u2, lastmod = "2026-11-14 10:00:00"),
                    nota_prueba(u3, lastmod = NA_character_))                 # u3 viene de la v1.0
  sm <- sm_de(c(u1, u2, u3), c("2026-11-14 12:00:00", "2026-11-14 10:00:00", "2026-11-14 12:00:00"))
  p <- planificar_ciclo(todos_de(c(u1, u2, u3)), sm, reg)
  expect_equal(p$revisar$url, u1)          # modificada
  expect_equal(p$sellar$url, u3)           # sin sello: se anota, no se descarga
  expect_equal(nrow(p$nuevos), 0)
  expect_false(u2 %in% c(p$revisar$url, p$sellar$url, p$por_tiempo$url))
})

test_that("las notas fuera del sitemap se revisan por rotación solo si son recientes", {
  ur <- "https://eldeber.com.bo/economia/reciente_1793000001"; uv <- "https://eldeber.com.bo/economia/vieja_1793000002"
  reg <- reg_prueba(nota_prueba(ur, horas = 2), nota_prueba(uv, horas = 100))
  p <- planificar_ciclo(todos_de(c(ur, uv)), sm_de(character(), character()), reg)
  expect_equal(p$por_tiempo$url, ur)
})
