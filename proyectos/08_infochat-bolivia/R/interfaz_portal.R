# =============================================================================
# interfaz_portal.R - Piezas de HTML del portal de noticias (tarjetas, portada,
# lector) y tema de gráficos claro/oscuro. Son funciones puras: reciben datos y
# devuelven HTML, por eso se pueden probar sin abrir la app.
# =============================================================================

# Texto "hace 5 min" / "hace 3 h" / "ayer" / "12/11"
hace_tiempo <- function(f, ahora = Sys.time()) {
  if (length(f) != 1 || is.na(f)) return("fecha desconocida")
  t <- as.POSIXct(f, tz = ZONA_HORARIA)
  if (is.na(t)) return("fecha desconocida")
  m <- as.numeric(difftime(ahora, t, units = "mins"))
  if (m < 1)    return("ahora mismo")
  if (m < 60)   return(sprintf("hace %d min", floor(m)))
  if (m < 1440) return(sprintf("hace %d h", floor(m / 60)))
  if (m < 2880) return("ayer")
  format(t, "%d/%m/%Y", tz = ZONA_HORARIA)
}

# "Santa Cruz" -> "santa-cruz" (clase CSS para el color de cada sección)
slug_seccion <- function(x) {
  x <- ifelse(is.na(x) | !nzchar(x), "otras", x)
  gsub("[^a-z]+", "-", normalizar_texto(x))
}

url_segura <- function(u) length(u) == 1 && !is.na(u) && grepl("^https?://", u)

insignia_seccion <- function(sec) {
  htmltools::span(class = paste("insignia-sec", paste0("sec-", slug_seccion(sec))), ifelse(is.na(sec), "Otras", sec))
}

# Botones de acción: un único manejador de clics en www/chat_flotante.js los atiende
boton_accion <- function(texto, accion, url = NULL, texto_chat = NULL, clase = "btn-outline-primary", icono = NULL) {
  htmltools::tags$button(type = "button", class = paste("btn btn-sm", clase),
                         `data-accion` = accion, `data-url` = url, `data-texto` = texto_chat,
                         if (!is.null(icono)) shiny::icon(icono), texto)
}
boton_preguntar <- function(url, titulo = NULL) {
  boton_accion("Preguntar", "preguntar", texto_chat = paste("Resume esta noticia:", url),
               clase = "btn-outline-primary", icono = "comments")
}

# Imagen con degradado de respaldo (si la imagen no carga, se ve el degradado de la sección)
bloque_imagen <- function(d, clase = "nt-img") {
  img <- if (isTRUE(MOSTRAR_IMAGENES) && url_segura(d$imagen))
    htmltools::tags$img(src = d$imagen, alt = "", loading = "lazy", referrerpolicy = "no-referrer",
                        onerror = "this.style.display='none'")
  htmltools::div(class = paste(clase, paste0("sec-", slug_seccion(d$seccion))), img)
}

tarjeta_noticia <- function(d) {
  con_img <- isTRUE(MOSTRAR_IMAGENES) && url_segura(d$imagen)
  htmltools::tags$article(class = "nt-card",
    if (con_img) bloque_imagen(d),
    htmltools::div(class = "nt-body",
      htmltools::div(class = "nt-etiquetas", insignia_seccion(d$seccion),
                     if (!is.na(d$tema) && nzchar(d$tema)) htmltools::span(class = "nt-tema", d$tema)),
      htmltools::h3(class = "nt-titulo", htmltools::tags$a(href = d$url, target = "_blank", rel = "noopener", d$titulo)),
      htmltools::p(class = "nt-resumen", recortar_texto(d$resumen %||% "", 150)),
      htmltools::div(class = "nt-meta", shiny::icon("clock"), hace_tiempo(d$fecha_ref),
                     if (!is.na(d$autor) && nzchar(d$autor)) htmltools::span(class = "nt-autor", "· ", d$autor)),
      htmltools::div(class = "nt-acciones",
        boton_accion("Leer", "leer", url = d$url, clase = "btn-primary"),
        boton_preguntar(d$url))))
}

hero_noticia <- function(d) {
  htmltools::tags$article(class = "hero",
    bloque_imagen(d, "hero-img"),
    htmltools::div(class = "hero-texto",
      htmltools::div(class = "nt-etiquetas", insignia_seccion(d$seccion),
                     htmltools::span(class = "nt-tema", hace_tiempo(d$fecha_ref))),
      htmltools::h2(class = "hero-titulo", htmltools::tags$a(href = d$url, target = "_blank", rel = "noopener", d$titulo)),
      htmltools::p(class = "hero-resumen", recortar_texto(d$resumen %||% "", 260)),
      htmltools::div(class = "nt-acciones",
        boton_accion("Leer aquí", "leer", url = d$url, clase = "btn-primary"),
        boton_preguntar(d$url))))
}

lista_ultimas <- function(df, n = 7) {
  df <- utils::head(df, n)
  if (!nrow(df)) return(NULL)
  htmltools::tags$aside(class = "ultimas",
    htmltools::h3(shiny::icon("bolt"), "Lo último"),
    htmltools::tags$ol(lapply(seq_len(nrow(df)), function(i)
      htmltools::tags$li(
        htmltools::span(class = "ul-hora", hace_tiempo(df$fecha_ref[i])),
        htmltools::tags$a(href = df$url[i], target = "_blank", rel = "noopener", df$titulo[i])))))
}

chips_tendencias <- function(tt) {
  if (is.null(tt) || !nrow(tt)) return(NULL)
  htmltools::div(class = "tendencias", htmltools::span(class = "tendencias-t", shiny::icon("arrow-trend-up"), "En tendencia:"),
    lapply(utils::head(tt$etiqueta, 8), function(e)
      htmltools::tags$button(type = "button", class = "chip", `data-accion` = "buscar", `data-texto` = e, e)))
}

# Ventana de lectura: resumen + extracto corto + enlace a la nota original
modal_lectura <- function(d) {
  cuerpo <- d$contenido %||% ""
  extracto <- if (nzchar(cuerpo)) recortar_texto(cuerpo, EXTRACTO_MAX_CHARS) else ""
  shiny::modalDialog(
    title = d$titulo, size = "l", easyClose = TRUE,
    htmltools::div(class = "nt-etiquetas mb-2", insignia_seccion(d$seccion),
                   if (!is.na(d$tema) && nzchar(d$tema)) htmltools::span(class = "nt-tema", d$tema)),
    htmltools::p(class = "nt-meta", shiny::icon("clock"), fecha_legible(d$fecha_ref),
                 if (!is.na(d$autor) && nzchar(d$autor)) htmltools::span(" · ", d$autor)),
    if (isTRUE(MOSTRAR_IMAGENES) && url_segura(d$imagen)) bloque_imagen(d, "lector-img"),
    if (!is.na(d$resumen) && nzchar(d$resumen)) htmltools::p(class = "lector-resumen", d$resumen),
    if (nzchar(extracto)) htmltools::p(class = "lector-extracto", extracto),
    htmltools::p(class = "small text-muted",
                 "Esto es solo un extracto de estudio. La nota completa, con todo su contexto, está en El Deber."),
    footer = htmltools::tagList(
      htmltools::tags$a(class = "btn btn-primary", href = d$url, target = "_blank", rel = "noopener",
                        "Leer la nota completa en El Deber ", shiny::icon("arrow-up-right-from-square")),
      htmltools::tags$button(type = "button", class = "btn btn-outline-primary", `data-bs-dismiss` = "modal",
                             `data-accion` = "preguntar", `data-texto` = paste("Resume esta noticia:", d$url),
                             shiny::icon("comments"), "Preguntar al chat"),
      shiny::modalButton("Cerrar")))
}

# Búsqueda simple en el portal: todas las palabras deben aparecer (sin tildes ni mayúsculas)
filtrar_busqueda <- function(df, q) {
  q <- trimws(q %||% "")
  if (!nzchar(q) || !nrow(df)) return(df)
  palabras <- strsplit(normalizar_texto(q), "\\s+")[[1]]
  palabras <- palabras[nzchar(palabras)]
  if (!length(palabras)) return(df)
  texto <- normalizar_texto(paste(df$titulo, df$resumen, df$etiquetas, df$tema, df$seccion))
  ok <- Reduce(`&`, lapply(palabras, function(w) grepl(w, texto, fixed = TRUE)))
  df[ok, , drop = FALSE]
}

# Orden del portal: lo que está en portada primero, luego lo más reciente
ordenar_portal <- function(df) {
  if (!nrow(df)) return(df)
  ep <- if ("en_portada" %in% names(df)) as.integer(df$en_portada %in% c(TRUE, 1L)) else 0L
  df[order(-ep, -as.numeric(as.POSIXct(df$fecha_ref, tz = ZONA_HORARIA)), na.last = TRUE), , drop = FALSE]
}

# Tema de ggplot según el modo de la interfaz ("light" / "dark"); fondo transparente
tema_grafico <- function(modo = "light") {
  fg <- if (identical(modo, "dark")) "#D8DDE4" else "#1E2430"
  rejilla <- if (identical(modo, "dark")) "#2E3540" else "#DDDAD2"
  ggplot2::theme(
    text = ggplot2::element_text(colour = fg), axis.text = ggplot2::element_text(colour = fg),
    plot.title = ggplot2::element_text(colour = fg, face = "bold"),
    panel.grid.major = ggplot2::element_line(colour = rejilla), panel.grid.minor = ggplot2::element_blank(),
    plot.background = ggplot2::element_rect(fill = NA, colour = NA),
    panel.background = ggplot2::element_rect(fill = NA, colour = NA))
}

# Textos de las tablas DT en español, incluidos aquí (sin descargar nada de internet)
DT_ES <- list(search = "Buscar:", lengthMenu = "Mostrar _MENU_ filas", info = "Mostrando _START_ a _END_ de _TOTAL_",
              infoEmpty = "Sin resultados", infoFiltered = "(filtrado de _MAX_)", zeroRecords = "No se encontraron resultados",
              emptyTable = "Sin datos", paginate = list(first = "Primera", last = "Última", `next` = "Siguiente", previous = "Anterior"))
