# =============================================================================
# deteccion_cambios.R — Noticias nuevas, titulares y contenidos modificados,
# y cambios en la portada (entran / salen / suben / bajan)
# =============================================================================

# Huella (SHA-256) del título + cuerpo normalizado: si cambia, la nota cambió.
hash_contenido <- function(titulo, contenido) {
  base <- paste(normalizar_texto(titulo), normalizar_texto(contenido))
  digest::digest(base, algo = "sha256", serialize = FALSE)
}

# Guarda una nota nueva o detecta qué cambió en una existente.
# Devuelve "nueva", "actualizada" o "sin_cambios".
guardar_articulo <- function(con, art, existente = NULL) {
  if (is.null(existente) || !nrow(existente)) {
    id <- db_insertar_noticia(con, art)
    db_registrar_cambio(con, id, "noticia_nueva",
                        paste0("Nueva nota en ", art$seccion, ": ", art$titulo))
    return("nueva")
  }
  if (identical(existente$hash_contenido, art$hash_contenido)) {
    return("sin_cambios")
  }
  detalle <- character()
  if (!identical(normalizar_texto(existente$titulo), normalizar_texto(art$titulo)))
    detalle <- c(detalle, sprintf("Título: «%s» → «%s»", existente$titulo, art$titulo))
  detalle <- c(detalle, "El texto de la nota fue modificado")
  db_actualizar_contenido(con, existente$id, art)
  db_registrar_cambio(con, existente$id, "contenido_actualizado", paste(detalle, collapse = " | "))
  "actualizada"
}

# Compara el titular visto hoy en el listado con el último titular visto.
detectar_titulares_modificados <- function(con, listado, registro) {
  n <- 0L
  m <- merge(listado[, c("url", "titulo")], registro[, c("id", "url", "titulo_listado")],
             by = "url", suffixes = c("_nuevo", "_previo"))
  for (i in seq_len(nrow(m))) {
    previo <- m$titulo_listado[i]
    if (!is.na(previo) && nzchar(previo) &&
        normalizar_texto(previo) != normalizar_texto(m$titulo[i])) {
      db_registrar_cambio(con, m$id[i], "titular_modificado",
                          sprintf("Antes: «%s» | Ahora: «%s»", previo, m$titulo[i]))
      DBI::dbExecute(con, "UPDATE noticias SET titulo_listado = ? WHERE id = ?",
                     params = list(m$titulo[i], m$id[i]))
      n <- n + 1L
    } else if (is.na(previo)) {
      DBI::dbExecute(con, "UPDATE noticias SET titulo_listado = ? WHERE id = ?",
                     params = list(m$titulo[i], m$id[i]))
    }
  }
  n
}

# Diferencias entre los dos últimos snapshots de la portada (o de una sección)
comparar_portadas <- function(con, seccion = "Portada", top = 15) {
  snaps <- db_ultimos_snapshots(con, seccion, 2)
  vacio <- list(entran = data.frame(), salen = data.frame(), suben = data.frame(),
                bajan = data.frame(), fecha_nueva = NA, fecha_previa = NA)
  if (length(snaps) < 2) return(vacio)
  nueva <- utils::head(snaps[[1]], top); previa <- utils::head(snaps[[2]], top)
  m <- merge(nueva, previa, by = "url", suffixes = c("_ahora", "_antes"))
  list(
    entran = nueva[!nueva$url %in% previa$url, ],
    salen  = previa[!previa$url %in% nueva$url, ],
    suben  = m[m$posicion_ahora < m$posicion_antes - 2, ],
    bajan  = m[m$posicion_ahora > m$posicion_antes + 2, ],
    fecha_nueva = names(snaps)[1], fecha_previa = names(snaps)[2])
}

# Registra en la tabla `cambios` lo que entró y salió de la portada
registrar_cambios_portada <- function(con) {
  cmp <- comparar_portadas(con, "Portada", top = 12)
  ids <- DBI::dbGetQuery(con, "SELECT id, url FROM noticias")
  id_de <- function(u) { r <- ids$id[match(u, ids$url)]; if (is.na(r)) NA_integer_ else r }
  for (i in seq_len(nrow(cmp$entran)))
    db_registrar_cambio(con, id_de(cmp$entran$url[i]), "portada_entra",
                        paste0("Entró a la portada (posición ", cmp$entran$posicion[i], ")"))
  for (i in seq_len(nrow(cmp$salen)))
    db_registrar_cambio(con, id_de(cmp$salen$url[i]), "portada_sale",
                        "Salió de las primeras posiciones de la portada")
  invisible(cmp)
}

ETIQUETA_CAMBIO <- c(noticia_nueva = "Nota nueva", titular_modificado = "Titular modificado",
                     contenido_actualizado = "Contenido actualizado",
                     portada_entra = "Entró a portada", portada_sale = "Salió de portada")
