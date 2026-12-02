# =============================================================================
# base_datos.R — Persistencia en SQLite (DBI + RSQLite)
# Tablas: noticias, cambios, preguntas, embeddings, portadas, extracciones
# =============================================================================

ahora_iso <- function() format(Sys.time(), "%Y-%m-%d %H:%M:%S", tz = ZONA_HORARIA)

db_conectar <- function() {
  dir.create(dirname(RUTA_BD), showWarnings = FALSE, recursive = TRUE)
  con <- DBI::dbConnect(RSQLite::SQLite(), RUTA_BD)
  # WAL permite que la app lea mientras el proceso de actualización escribe
  DBI::dbGetQuery(con, "PRAGMA journal_mode = WAL;")
  DBI::dbGetQuery(con, "PRAGMA busy_timeout = 20000;")
  con
}

db_inicializar <- function() {
  con <- db_conectar()
  on.exit(DBI::dbDisconnect(con), add = TRUE)
  sentencias <- c(
    "CREATE TABLE IF NOT EXISTS noticias (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       titulo TEXT NOT NULL,
       titulo_listado TEXT,
       url TEXT NOT NULL UNIQUE,
       seccion TEXT,
       autor TEXT,
       fecha_publicacion TEXT,
       fecha_modificacion TEXT,
       fecha_extraccion TEXT NOT NULL,
       fecha_ultima_vista TEXT,
       resumen TEXT,
       contenido TEXT,
       etiquetas TEXT,
       imagen TEXT,
       hash_contenido TEXT,
       tema TEXT,
       en_portada INTEGER DEFAULT 0,
       estado TEXT DEFAULT 'activo'
     );",
    "CREATE TABLE IF NOT EXISTS cambios (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       noticia_id INTEGER,
       tipo_cambio TEXT NOT NULL,
       fecha_deteccion TEXT NOT NULL,
       detalle TEXT,
       FOREIGN KEY (noticia_id) REFERENCES noticias(id)
     );",
    "CREATE TABLE IF NOT EXISTS preguntas (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       pregunta TEXT, respuesta TEXT, fecha_consulta TEXT, fuentes_utilizadas TEXT
     );",
    "CREATE TABLE IF NOT EXISTS embeddings (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       noticia_id INTEGER NOT NULL, vector TEXT NOT NULL, modelo TEXT, fecha TEXT,
       FOREIGN KEY (noticia_id) REFERENCES noticias(id)
     );",
    "CREATE TABLE IF NOT EXISTS portadas (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       fecha_extraccion TEXT NOT NULL, seccion TEXT NOT NULL,
       posicion INTEGER, url TEXT, titulo TEXT
     );",
    "CREATE TABLE IF NOT EXISTS extracciones (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       fecha_inicio TEXT, fecha_fin TEXT, estado TEXT,
       n_encontradas INTEGER, n_nuevas INTEGER, n_actualizadas INTEGER, mensaje TEXT
     );",
    "CREATE INDEX IF NOT EXISTS idx_noticias_fecha ON noticias(fecha_publicacion);",
    "CREATE INDEX IF NOT EXISTS idx_noticias_seccion ON noticias(seccion);",
    "CREATE INDEX IF NOT EXISTS idx_cambios_fecha ON cambios(fecha_deteccion);",
    "CREATE INDEX IF NOT EXISTS idx_portadas_fecha ON portadas(seccion, fecha_extraccion);"
  )
  for (s in sentencias) DBI::dbExecute(con, s)
  db_migrar(con)
  invisible(TRUE)
}

# Migraciones: permiten abrir una base creada con la v1.0 sin perder datos.
db_migrar <- function(con) {
  cols <- DBI::dbGetQuery(con, "PRAGMA table_info(noticias)")$name
  if (!"lastmod_sitemap" %in% cols)
    DBI::dbExecute(con, "ALTER TABLE noticias ADD COLUMN lastmod_sitemap TEXT")
  if (!"fuente_fecha" %in% cols)   # de dónde salió la fecha: sitemap | meta | texto | id_url
    DBI::dbExecute(con, "ALTER TABLE noticias ADD COLUMN fuente_fecha TEXT")
  invisible(TRUE)
}

# ---- Lectura ----------------------------------------------------------------

# fecha_ref = fecha de publicación; si no se pudo leer, la fecha de extracción
db_leer_noticias <- function(con, seccion = NULL, desde = NULL, hasta = NULL, limite = NULL,
                             con_contenido = TRUE) {
  cols <- if (con_contenido) "*" else
    "id, titulo, titulo_listado, url, seccion, autor, fecha_publicacion, fecha_modificacion,
     fecha_extraccion, fecha_ultima_vista, resumen, etiquetas, imagen, hash_contenido, tema,
     en_portada, estado, lastmod_sitemap"
  sql <- paste0("SELECT ", cols, ", COALESCE(fecha_publicacion, fecha_extraccion) AS fecha_ref
          FROM noticias WHERE estado = 'activo'")
  params <- list()
  if (!is.null(seccion) && !seccion %in% c("Todas", "")) {
    sql <- paste(sql, "AND seccion = ?"); params <- c(params, list(seccion))
  }
  if (!is.null(desde)) {
    sql <- paste(sql, "AND COALESCE(fecha_publicacion, fecha_extraccion) >= ?")
    params <- c(params, list(desde))
  }
  if (!is.null(hasta)) {
    sql <- paste(sql, "AND COALESCE(fecha_publicacion, fecha_extraccion) <= ?")
    params <- c(params, list(hasta))
  }
  sql <- paste(sql, "ORDER BY fecha_ref DESC")
  if (!is.null(limite)) sql <- paste(sql, "LIMIT", as.integer(limite))
  DBI::dbGetQuery(con, sql, params = if (length(params)) params else NULL)
}

db_noticias_por_url <- function(con) {
  DBI::dbGetQuery(con, "SELECT id, url, titulo, titulo_listado, hash_contenido,
                         fecha_publicacion, fecha_ultima_vista, lastmod_sitemap FROM noticias")
}

db_leer_cambios <- function(con, desde = NULL, limite = 200) {
  sql <- "SELECT c.id, c.fecha_deteccion, c.tipo_cambio, c.detalle, n.titulo, n.url, n.seccion
          FROM cambios c LEFT JOIN noticias n ON n.id = c.noticia_id"
  params <- NULL
  if (!is.null(desde)) { sql <- paste(sql, "WHERE c.fecha_deteccion >= ?"); params <- list(desde) }
  sql <- paste(sql, "ORDER BY c.fecha_deteccion DESC, c.id DESC LIMIT", as.integer(limite))
  DBI::dbGetQuery(con, sql, params = params)
}

db_ultima_actualizacion <- function(con) {
  r <- DBI::dbGetQuery(con, "SELECT MAX(fecha_fin) AS f FROM extracciones WHERE estado = 'ok'")$f
  if (length(r) == 0 || is.na(r)) NA_character_ else r
}

# Firma barata del estado: cambia cada vez que termina una extracción
db_firma_estado <- function(con) {
  DBI::dbGetQuery(con, "SELECT COALESCE(MAX(id),0) || '|' || COALESCE(MAX(fecha_fin),'') AS f
                        FROM extracciones")$f
}

# ---- Escritura --------------------------------------------------------------

db_registrar_cambio <- function(con, noticia_id, tipo, detalle = NA_character_) {
  DBI::dbExecute(con, "INSERT INTO cambios (noticia_id, tipo_cambio, fecha_deteccion, detalle)
                       VALUES (?, ?, ?, ?)",
                 params = list(noticia_id, tipo, ahora_iso(), detalle))
}

db_insertar_noticia <- function(con, a) {
  DBI::dbExecute(con, "INSERT INTO noticias
      (titulo, titulo_listado, url, seccion, autor, fecha_publicacion, fecha_modificacion,
       fecha_extraccion, fecha_ultima_vista, resumen, contenido, etiquetas, imagen,
       hash_contenido, tema, en_portada, lastmod_sitemap, fuente_fecha, estado)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'activo')",
    params = list(a$titulo, a$titulo_listado, a$url, a$seccion, a$autor, a$fecha_publicacion,
                  a$fecha_modificacion, a$fecha_extraccion, a$fecha_extraccion, a$resumen,
                  a$contenido, a$etiquetas, a$imagen, a$hash_contenido, a$tema,
                  as.integer(isTRUE(a$en_portada)), a$lastmod_sitemap %||% NA_character_,
                  a$fuente_fecha %||% NA_character_))
  DBI::dbGetQuery(con, "SELECT last_insert_rowid() AS id")$id
}

# Marca que ya revisamos la versión del sitemap (evita volver a descargar la misma nota)
db_actualizar_lastmod <- function(con, id, lastmod) {
  DBI::dbExecute(con, "UPDATE noticias SET lastmod_sitemap = ?, fecha_ultima_vista = ? WHERE id = ?",
                 params = list(lastmod, ahora_iso(), id))
}

db_actualizar_contenido <- function(con, id, a) {
  DBI::dbExecute(con, "UPDATE noticias SET titulo=?, resumen=?, contenido=?, etiquetas=?,
      hash_contenido=?, fecha_modificacion=?, tema=?, lastmod_sitemap=?, fecha_ultima_vista=? WHERE id=?",
    params = list(a$titulo, a$resumen, a$contenido, a$etiquetas, a$hash_contenido,
                  a$fecha_modificacion, a$tema, a$lastmod_sitemap %||% NA_character_, ahora_iso(), id))
}

db_guardar_snapshot <- function(con, listado, seccion, fecha) {
  if (!nrow(listado)) return(invisible(0))
  df <- data.frame(fecha_extraccion = fecha, seccion = seccion,
                   posicion = listado$posicion, url = listado$url, titulo = listado$titulo)
  DBI::dbWriteTable(con, "portadas", df, append = TRUE)
}

# Devuelve los N snapshots más recientes de una sección (lista de data frames)
db_ultimos_snapshots <- function(con, seccion = "Portada", n = 2) {
  fechas <- DBI::dbGetQuery(con, "SELECT DISTINCT fecha_extraccion FROM portadas
      WHERE seccion = ? ORDER BY fecha_extraccion DESC LIMIT ?", params = list(seccion, n))$fecha_extraccion
  lapply(stats::setNames(fechas, fechas), function(f)
    DBI::dbGetQuery(con, "SELECT posicion, url, titulo FROM portadas
        WHERE seccion = ? AND fecha_extraccion = ? ORDER BY posicion", params = list(seccion, f)))
}

db_marcar_portada <- function(con, urls_portada) {
  DBI::dbExecute(con, "UPDATE noticias SET en_portada = 0")
  for (u in urls_portada) DBI::dbExecute(con, "UPDATE noticias SET en_portada = 1 WHERE url = ?", params = list(u))
}

db_tocar_vistas <- function(con, urls) {
  ahora <- ahora_iso()
  for (u in urls) DBI::dbExecute(con, "UPDATE noticias SET fecha_ultima_vista = ? WHERE url = ?",
                                 params = list(ahora, u))
}

db_iniciar_extraccion <- function(con) {
  DBI::dbExecute(con, "INSERT INTO extracciones (fecha_inicio, estado) VALUES (?, 'en_curso')",
                 params = list(ahora_iso()))
  DBI::dbGetQuery(con, "SELECT last_insert_rowid() AS id")$id
}

db_finalizar_extraccion <- function(con, id, estado, n_enc, n_nuevas, n_act, mensaje = NA_character_) {
  DBI::dbExecute(con, "UPDATE extracciones SET fecha_fin=?, estado=?, n_encontradas=?,
      n_nuevas=?, n_actualizadas=?, mensaje=? WHERE id=?",
    params = list(ahora_iso(), estado, n_enc, n_nuevas, n_act, mensaje, id))
}

db_guardar_pregunta <- function(con, pregunta, respuesta, fuentes) {
  if (!isTRUE(GUARDAR_HISTORIAL_PREGUNTAS)) return(invisible(FALSE))
  DBI::dbExecute(con, "INSERT INTO preguntas (pregunta, respuesta, fecha_consulta, fuentes_utilizadas)
                       VALUES (?,?,?,?)", params = list(pregunta, respuesta, ahora_iso(), fuentes))
}

db_guardar_embeddings <- function(con, ids, matriz, modelo = "tfidf+lsa") {
  DBI::dbExecute(con, "DELETE FROM embeddings")
  if (is.null(matriz) || !length(ids)) return(invisible(0))
  vec <- apply(matriz, 1, function(v) paste(signif(v, 6), collapse = ","))
  df <- data.frame(noticia_id = as.integer(ids), vector = unname(vec),
                   modelo = modelo, fecha = ahora_iso())
  DBI::dbWriteTable(con, "embeddings", df, append = TRUE)
}

# Retención: borra preguntas antiguas (privacidad) e instantáneas de portada viejas (tamaño)
db_depurar <- function(con) {
  lim <- function(d) format(Sys.time() - d * 86400, "%Y-%m-%d %H:%M:%S", tz = ZONA_HORARIA)
  p <- DBI::dbExecute(con, "DELETE FROM preguntas WHERE fecha_consulta < ?", params = list(lim(RETENCION_PREGUNTAS_DIAS)))
  q <- DBI::dbExecute(con, "DELETE FROM portadas WHERE fecha_extraccion < ?", params = list(lim(RETENCION_PORTADAS_DIAS)))
  invisible(c(preguntas = p, portadas = q))
}

# Copia de seguridad consistente (VACUUM INTO) — una por día
db_respaldar <- function(con) {
  dir.create(DIR_RESPALDOS, showWarnings = FALSE, recursive = TRUE)
  destino <- file.path(DIR_RESPALDOS, paste0("infochat_", format(Sys.Date(), "%Y%m%d"), ".sqlite"))
  if (file.exists(destino)) return(invisible(destino))
  tryCatch({
    DBI::dbExecute(con, sprintf("VACUUM INTO '%s'", gsub("'", "''", normalizePath(destino, winslash = "/", mustWork = FALSE))))
    destino
  }, error = function(e) { message("No se pudo respaldar: ", conditionMessage(e)); NULL })
}
