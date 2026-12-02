# Carga los módulos del proyecto SIN tocar la base real: todas las rutas apuntan a una carpeta temporal.
raiz <- normalizePath(file.path(testthat::test_path(), "..", ".."), winslash = "/")
if (nzchar(Sys.getenv("INFOCHAT_FAKELIB"))) .libPaths(c(Sys.getenv("INFOCHAT_FAKELIB"), .libPaths()))
suppressPackageStartupMessages({library(dplyr); library(stringr); library(Matrix)})
source(file.path(raiz, "config.R"), encoding = "UTF-8")
for (a in list.files(file.path(raiz, "R"), pattern = "\\.R$", full.names = TRUE)) source(a, encoding = "UTF-8")
source(file.path(raiz, "tests", "corpus_prueba.R"), encoding = "UTF-8")
Sys.setenv(TZ = ZONA_HORARIA)

# Sin modelo de lenguaje: la respuesta es extractiva y determinista
assign("LLM_PROVEEDOR", "ninguno", envir = globalenv())

# Base temporal nueva (devuelve la ruta). Los módulos leen RUTA_BD del entorno global.
bd_temporal <- function() {
  dir.create(td <- tempfile("infochat_"))
  assign("RUTA_BD", file.path(td, "t.sqlite"), envir = globalenv())
  assign("RUTA_MODELO", file.path(td, "m.rds"), envir = globalenv())
  assign("DIR_RESPALDOS", file.path(td, "resp"), envir = globalenv())
  assign("RUTA_LOCK", file.path(td, "act.lock"), envir = globalenv())
  assign("RUTA_LOG", file.path(td, "act.log"), envir = globalenv())
  db_inicializar()
  td
}

# Nota de juguete con todos los campos que espera db_insertar_noticia()
nota_prueba <- function(url = "https://eldeber.com.bo/economia/nota-uno_1793000001", titulo = "Titular de prueba sobre el gas",
                        contenido = "Texto de la nota de prueba sobre gas natural y exportaciones.",
                        horas = 1, lastmod = NA_character_, seccion = "Economía", etiquetas = "gas; energía") {
  data.frame(titulo = titulo, titulo_listado = titulo, url = url, seccion = seccion, autor = NA_character_,
             fecha_publicacion = fmt_ts(Sys.time() - horas * 3600), fecha_modificacion = NA_character_,
             lastmod_sitemap = lastmod, fuente_fecha = "sitemap", fecha_extraccion = ahora_iso(),
             resumen = "Resumen de prueba", contenido = contenido, etiquetas = etiquetas, imagen = NA_character_,
             hash_contenido = hash_contenido(titulo, contenido), tema = "Economía", en_portada = FALSE,
             stringsAsFactors = FALSE)
}

# Siembra el corpus sintético en la base temporal
sembrar_corpus <- function() {
  co <- crear_corpus_prueba()
  con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
  for (i in seq_len(nrow(co))) {
    a <- nota_prueba(url = sprintf("https://eldeber.com.bo/%s/nota-%02d_17930%05d", "economia", i, i),
                     titulo = co$titulo[i], contenido = co$contenido[i], horas = co$horas[i],
                     seccion = co$seccion[i], etiquetas = co$etiquetas[i])
    a$resumen <- co$resumen[i]; a$tema <- co$tema[i]
    db_insertar_noticia(con, a)
  }
  reconstruir_modelo_completo(con)
  invisible(co)
}
