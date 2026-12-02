# =============================================================================
# programador_tareas.R — Ciclo de actualización y programación (Windows)
#
# La extracción corre en un PROCESO APARTE (Rscript) para no congelar la app
# Shiny: con pausas de 2-5 s entre solicitudes, un ciclo completo puede durar
# varios minutos. Hay tres formas de dispararlo:
#   1) Botón "Actualizar noticias"            -> lanzar_actualizacion_bg()
#   2) Temporizador dentro de la app          -> toca_actualizar()
#   3) Programador de tareas de Windows       -> crear_tarea_windows()
# =============================================================================

# ---- Bloqueo para evitar dos ciclos simultáneos ------------------------------
adquirir_lock <- function() {
  if (file.exists(RUTA_LOCK) &&
      difftime(Sys.time(), file.mtime(RUTA_LOCK), units = "mins") < 30) return(FALSE)
  writeLines(as.character(Sys.getpid()), RUTA_LOCK)
  TRUE
}
liberar_lock <- function() if (file.exists(RUTA_LOCK)) unlink(RUTA_LOCK)
hay_actualizacion_en_curso <- function() {
  file.exists(RUTA_LOCK) && difftime(Sys.time(), file.mtime(RUTA_LOCK), units = "mins") < 30
}

# ---- Planificación (lógica pura, sin red: se puede probar con datos de juguete) ----
# Decide QUÉ descargar en este ciclo:
#   * nuevos   : URLs vistas (sitemap/listados) que aún no están en la base; primero las de portada.
#   * revisar  : notas guardadas cuyo `lastmod` del sitemap es MÁS NUEVO que el que guardamos
#                (El Deber las modificó) -> se vuelven a descargar y se compara el hash.
#   * sellar   : notas de la v1.0 sin `lastmod` guardado: solo se anota la fecha, sin descargar.
#   * por_tiempo: respaldo para notas recientes que NO aparecen en el sitemap (revisión rotativa).
planificar_ciclo <- function(todos, sitemap, registro, en_portada = character(),
                             max_nuevos = MAX_ARTICULOS_NUEVOS_POR_CICLO,
                             max_revisiones = MAX_REVISIONES_CONTENIDO_POR_CICLO,
                             horas_revision = HORAS_REVISION_CONTENIDO, ahora = Sys.time()) {
  nuevos <- todos[!todos$url %in% registro$url, , drop = FALSE]
  if (nrow(nuevos)) {
    nuevos <- nuevos[order(!nuevos$url %in% en_portada), , drop = FALSE]   # portada primero (estable)
    nuevos <- utils::head(nuevos, max_nuevos)
  }
  vacio <- registro[0, , drop = FALSE]
  revisar <- sellar <- por_tiempo <- vacio
  if (nrow(sitemap) && nrow(registro)) {
    m <- merge(registro, sitemap[, c("url", "lastmod")], by = "url", suffixes = c("", "_sm"))
    m <- m[!is.na(m$lastmod), , drop = FALSE]
    sin_sello <- is.na(m$lastmod_sitemap)
    sellar    <- m[sin_sello, , drop = FALSE]
    # Cadenas "AAAA-MM-DD HH:MM:SS": la comparación de texto equivale a la de fechas
    revisar   <- m[!sin_sello & m$lastmod > m$lastmod_sitemap, , drop = FALSE]
    revisar   <- utils::head(revisar[order(revisar$lastmod), , drop = FALSE], max_revisiones)
  }
  if (nrow(registro)) {
    limite <- fmt_ts(ahora - horas_revision * 3600)
    cand <- registro[registro$url %in% todos$url & !is.na(registro$fecha_publicacion) &
                     registro$fecha_publicacion >= limite &
                     !registro$url %in% c(nuevos$url, revisar$url, sellar$url) &
                     !registro$url %in% sitemap$url, , drop = FALSE]
    por_tiempo <- utils::head(cand[order(cand$fecha_ultima_vista), , drop = FALSE],
                              max(0L, max_revisiones - nrow(revisar)))
  }
  list(nuevos = nuevos, revisar = revisar, sellar = sellar, por_tiempo = por_tiempo)
}

# ---- Ciclo completo de actualización -----------------------------------------
ejecutar_ciclo_actualizacion <- function(secciones = SECCIONES_MONITOREADAS, reconstruir_modelo = TRUE) {
  if (!adquirir_lock()) { message("Ya hay una actualización en curso."); return(invisible(FALSE)) }
  on.exit(liberar_lock(), add = TRUE)
  db_inicializar()
  con <- db_conectar(); on.exit(DBI::dbDisconnect(con), add = TRUE)
  id_ext <- db_iniciar_extraccion(con)
  fecha_ciclo <- ahora_iso()
  n_nuevas <- 0L; n_act <- 0L; n_enc <- 0L; errores <- character()

  tryCatch({
    # 1) Fuente preferida: sitemap de noticias (1 sola solicitud, fechas y etiquetas fiables)
    sitemap <- sitemap_vacio()
    if (isTRUE(USAR_SITEMAP_NOTICIAS)) {
      sitemap <- tryCatch(leer_sitemap_noticias(), error = function(e) sitemap_vacio())
      message("Sitemap de noticias: ", nrow(sitemap), " notas.")
    }

    # 2) Listados HTML de portada y secciones (orden de portada, snapshots) + feeds RSS
    listados <- list()
    for (nm in names(secciones)) {
      url <- secciones[[nm]]
      message("[", nm, "] ", url)
      html <- descargar_html(url)
      if (is.null(html)) { errores <- c(errores, nm); next }
      lst <- extraer_listado(html, url, nm)
      if (nm == "Portada") {
        feeds <- descubrir_feeds(html, url)
        if (length(feeds)) message("Feeds RSS detectados: ", paste(feeds, collapse = ", "))
        for (f in utils::head(feeds, 2)) {
          rss <- leer_rss(f)
          rss <- rss[es_url_articulo(rss$url), ]
          rss <- rss[!rss$url %in% lst$url, ]
          if (nrow(rss)) lst <- dplyr::bind_rows(lst, tibble::tibble(
            posicion = nrow(lst) + seq_len(nrow(rss)), url = rss$url, titulo = rss$titulo,
            seccion = seccion_desde_url(rss$url), origen = "RSS"))
        }
      }
      db_guardar_snapshot(con, lst, nm, fecha_ciclo)
      listados[[nm]] <- lst
    }
    # Unión: listados HTML + sitemap (el sitemap aporta notas que el HTML no muestra)
    sm_como_listado <- if (nrow(sitemap)) tibble::tibble(
      posicion = NA_integer_, url = sitemap$url, titulo = sitemap$titulo,
      seccion = sitemap$seccion, origen = "Sitemap") else listado_vacio()
    todos <- dplyr::bind_rows(c(unname(listados), list(sm_como_listado)))   # lista plana de tibbles
    if (!nrow(todos)) stop("No se obtuvo ningún listado (¿sin conexión o bloqueado por robots.txt?).")
    todos <- todos[!duplicated(todos$url), ]
    n_enc <- nrow(todos)
    en_portada <- listados[["Portada"]]$url %||% character()

    # 3) Qué descargar (lógica pura, probada en tests/)
    registro <- db_noticias_por_url(con)
    plan <- planificar_ciclo(todos, sitemap, registro, en_portada)
    pista_de <- function(u) { i <- match(u, sitemap$url); if (is.na(i)) NULL else sitemap[i, ] }

    for (i in seq_len(nrow(plan$nuevos))) {
      u <- plan$nuevos$url[i]
      art <- extraer_articulo(u, plan$nuevos$titulo[i], u %in% en_portada, pista = pista_de(u))
      if (is.null(art)) next
      if (identical(guardar_articulo(con, art), "nueva")) n_nuevas <- n_nuevas + 1L
    }

    # 4) Notas de la v1.0 sin sello de modificación: solo se anota (cero descargas)
    for (i in seq_len(nrow(plan$sellar)))
      db_actualizar_lastmod(con, plan$sellar$id[i], plan$sellar$lastmod[i])

    # 5) Titulares que cambiaron en los listados (sin descargar nada más)
    registro <- db_noticias_por_url(con)
    detectar_titulares_modificados(con, todos[!is.na(todos$titulo) & todos$origen != "Sitemap", ], registro)

    # 6) Re-descargar notas que El Deber modificó (lastmod nuevo) o, sin sitemap, revisión rotativa
    revisables <- dplyr::bind_rows(plan$revisar, plan$por_tiempo)
    for (i in seq_len(nrow(revisables))) {
      u <- revisables$url[i]
      art <- extraer_articulo(u, revisables$titulo_listado[i], pista = pista_de(u))
      if (is.null(art)) next
      r <- guardar_articulo(con, art, existente = revisables[i, ])
      if (r == "actualizada") n_act <- n_act + 1L
      else if (!is.na(revisables$lastmod[i] %||% NA)) db_actualizar_lastmod(con, revisables$id[i], revisables$lastmod[i])
    }

    # 7) Estado de portada, cambios de posición y retención de datos
    db_tocar_vistas(con, todos$url)
    db_marcar_portada(con, en_portada)
    registrar_cambios_portada(con)
    db_depurar(con)

    # 8) Modelo semántico y respaldo
    if (reconstruir_modelo && (n_nuevas > 0 || n_act > 0 || is.null(cargar_modelo())))
      reconstruir_modelo_completo(con)
    db_respaldar(con)

    msg <- if (length(errores)) paste("Secciones con error:", paste(errores, collapse = ", ")) else NA_character_
    db_finalizar_extraccion(con, id_ext, "ok", n_enc, n_nuevas, n_act, msg)
    message(sprintf("Listo: %d notas vistas, %d nuevas, %d actualizadas.", n_enc, n_nuevas, n_act))
  }, error = function(e) {
    db_finalizar_extraccion(con, id_ext, "error", n_enc, n_nuevas, n_act, conditionMessage(e))
    message("ERROR en el ciclo: ", conditionMessage(e))
  })
  invisible(TRUE)
}

# ---- Lanzar el ciclo en segundo plano (desde la app Shiny) --------------------
lanzar_actualizacion_bg <- function(forzar = FALSE) {
  if (hay_actualizacion_en_curso()) return(NULL)
  if (forzar && minutos_desde_ultimo_lanzamiento() < 1) return(NULL)      # evita el doble clic
  .bg$ultimo <- Sys.time()
  rscript <- file.path(R.home("bin"), if (.Platform$OS.type == "windows") "Rscript.exe" else "Rscript")
  processx::process$new(rscript, "actualizar_noticias.R",
                        stdout = RUTA_LOG, stderr = "2>&1", cleanup = FALSE)
}

# ¿Pasó el intervalo desde la última actualización exitosa?
# Último lanzamiento de una actualización desde ESTE proceso (la app). Sirve para no relanzar en bucle:
# si el proceso hijo muere pronto (paquete faltante, sin internet, error) no hay fila "ok" en la base,
# y sin este control la app lo volvería a lanzar cada pocos segundos.
.bg <- new.env(); .bg$ultimo <- NULL
minutos_desde_ultimo_lanzamiento <- function()
  if (is.null(.bg$ultimo)) Inf else as.numeric(difftime(Sys.time(), .bg$ultimo, units = "mins"))

toca_actualizar <- function(intervalo_min = INTERVALO_ACTUALIZACION_MIN) {
  if (hay_actualizacion_en_curso()) return(FALSE)
  if (minutos_desde_ultimo_lanzamiento() < max(intervalo_min, 5)) return(FALSE)   # reintentar solo tras el intervalo
  con <- db_conectar(); on.exit(DBI::dbDisconnect(con), add = TRUE)
  ult <- db_ultima_actualizacion(con)
  if (is.na(ult)) return(TRUE)
  as.numeric(difftime(Sys.time(), as.POSIXct(ult, tz = ZONA_HORARIA), units = "mins")) >= intervalo_min
}

# ---- Programador de tareas de Windows (schtasks) ------------------------------
# Ejecuta actualizar_noticias.R cada N minutos aunque la app esté cerrada.
crear_tarea_windows <- function(intervalo_min = INTERVALO_ACTUALIZACION_MIN, nombre = "InfoChatBolivia_Actualizar") {
  stopifnot(.Platform$OS.type == "windows")
  rscript <- normalizePath(file.path(R.home("bin"), "Rscript.exe"), winslash = "\\")
  script  <- normalizePath("actualizar_noticias.R", winslash = "\\")
  tr <- sprintf('"%s" "%s"', rscript, script)
  out <- system2("schtasks", c("/Create", "/SC", "MINUTE", "/MO", intervalo_min, "/TN", nombre,
                               "/TR", shQuote(tr, type = "cmd"), "/F"), stdout = TRUE, stderr = TRUE)
  message(paste(out, collapse = "\n"))
  message("Para borrarla: schtasks /Delete /TN ", nombre, " /F")
  invisible(out)
}
