# =============================================================================
# scraper_eldeber.R — Extracción responsable de noticias de El Deber
#
# Principios: (1) respetar robots.txt, (2) pausas aleatorias entre solicitudes,
# (3) identificarse con un User-Agent propio, (4) guardar solo lo necesario,
# (5) usar RSS/sitemap si existen. Dominios permitidos: ver config.R.
# =============================================================================

.http <- new.env(parent = emptyenv())
.http$ultima <- 0
.http$retraso <- list()

# ---- Utilidades de URL --------------------------------------------------------

host_de <- function(url) {
  h <- tolower(sub("^https?://([^/:?#]+).*$", "\\1", url))
  sub("^www\\.", "", h)
}

url_permitida <- function(url) host_de(url) %in% DOMINIOS_PERMITIDOS

normalizar_url <- function(url) {
  url <- sub("#.*$", "", url)
  url <- sub("\\?.*$", "", url)
  url <- sub("^http://", "https://", url)
  url <- sub("^(https://)www\\.", "\\1", url)
  sub("/$", "", url)
}

# Las notas de El Deber terminan en _<número>, p. ej. .../tema_1793272278
RE_ARTICULO <- "_[0-9]{6,}$"

primer_segmento <- function(url) {
  ruta <- sub("^https?://[^/]+/?", "", url)
  sub("/.*$", "", ruta)
}

es_url_articulo <- function(url) {
  url_permitida(url) & grepl(RE_ARTICULO, url) & !(primer_segmento(url) %in% SEGMENTOS_EXCLUIDOS)
}

seccion_desde_url <- function(url) {
  vapply(url, function(u) {
    if (host_de(u) == "diez.bo") return("Deportes")
    seg <- primer_segmento(u)
    if (seg %in% names(MAPA_SECCIONES)) return(unname(MAPA_SECCIONES[seg]))
    if (!nzchar(seg)) return("General")
    tools::toTitleCase(gsub("-", " ", seg))
  }, character(1), USE.NAMES = FALSE)
}

# Respaldo: en El Deber las notas recientes usan como ID la marca de tiempo Unix de
# creación (p. ej. _1793272278). Solo se usa si no hay ninguna fecha en la página.
fecha_desde_id <- function(url) {
  id <- sub(".*_([0-9]+)$", "\\1", url)
  if (!grepl("^1[5-9][0-9]{8}$", id)) return(as.POSIXct(NA))
  as.POSIXct(as.numeric(id), origin = "1970-01-01", tz = ZONA_HORARIA)
}

# ---- Cortesía HTTP --------------------------------------------------------------

robots_permite <- function(url) {
  isTRUE(tryCatch(
    robotstxt::paths_allowed(paths = url, bot = "*", warn = FALSE, verbose = FALSE),
    error = function(e) { message("No se pudo verificar robots.txt (se omite): ", url); FALSE }
  ))
}

# Retraso mínimo declarado (Crawl-delay) usando polite::bow, una vez por dominio
retraso_dominio <- function(url) {
  h <- host_de(url)
  if (is.null(.http$retraso[[h]])) {
    .http$retraso[[h]] <- tryCatch(
      polite::bow(paste0("https://", h), user_agent = USER_AGENT,
                  delay = PAUSA_MIN_SEG, verbose = FALSE)$delay,
      error = function(e) PAUSA_MIN_SEG)
  }
  .http$retraso[[h]]
}

pausa_cortes <- function(url) {
  espera <- max(stats::runif(1, PAUSA_MIN_SEG, PAUSA_MAX_SEG), retraso_dominio(url))
  falta  <- espera - (as.numeric(Sys.time()) - .http$ultima)
  if (falta > 0) Sys.sleep(falta)
  .http$ultima <- as.numeric(Sys.time())
}

descargar_respuesta <- function(url) {
  if (!url_permitida(url)) { message("Dominio no permitido: ", url); return(NULL) }
  if (!robots_permite(url)) { message("robots.txt no permite: ", url); return(NULL) }
  pausa_cortes(url)
  tryCatch(
    httr2::request(url) |>
      httr2::req_user_agent(USER_AGENT) |>
      httr2::req_headers(`Accept-Language` = "es-BO,es;q=0.9") |>
      httr2::req_timeout(30) |>
      httr2::req_retry(max_tries = 3, backoff = function(i) 5 * i) |>
      httr2::req_perform(),
    error = function(e) { message("Error HTTP en ", url, ": ", conditionMessage(e)); NULL })
}

descargar_html <- function(url) {
  resp <- descargar_respuesta(url)
  if (is.null(resp)) return(NULL)
  tryCatch(httr2::resp_body_html(resp, check_type = FALSE, encoding = "UTF-8"),
           error = function(e) { message("HTML ilegible: ", url); NULL })
}

# ---- RSS / sitemap (se prefieren si el sitio los ofrece) ------------------------

descubrir_feeds <- function(html, url_base) {
  if (is.null(html)) return(character(0))
  href <- rvest::html_attr(rvest::html_elements(html, "link[rel='alternate'][type*='xml']"), "href")
  href <- href[!is.na(href)]
  if (!length(href)) return(character(0))
  unique(xml2::url_absolute(href, url_base))
}

leer_rss <- function(url_feed) {
  resp <- descargar_respuesta(url_feed)
  vacio <- tibble::tibble(titulo = character(), url = character(), fecha = character())
  if (is.null(resp)) return(vacio)
  doc <- tryCatch(xml2::read_xml(httr2::resp_body_string(resp)), error = function(e) NULL)
  if (is.null(doc)) return(vacio)
  items <- xml2::xml_find_all(doc, "//item")
  if (!length(items)) return(vacio)
  tibble::tibble(
    titulo = xml2::xml_text(xml2::xml_find_first(items, "title")),
    url    = normalizar_url(xml2::xml_text(xml2::xml_find_first(items, "link"))),
    fecha  = xml2::xml_text(xml2::xml_find_first(items, "pubDate"))
  )
}

# Sitemap de noticias de Google News (https://eldeber.com.bo/sitemap-news.xml):
# 1 sola solicitud entrega ~60 notas recientes con URL, fecha de publicación (UTC),
# última modificación, título y palabras clave. Es la fuente preferida (más estable que el HTML).
sitemap_vacio <- function() {
  tibble::tibble(url = character(), titulo = character(), fecha_publicacion = character(),
                 lastmod = character(), etiquetas = character(), seccion = character())
}

utc_a_local <- function(x) {
  vapply(x, function(z) {
    if (is.na(z) || !nzchar(z)) return(NA_character_)
    f <- suppressWarnings(lubridate::ymd_hms(z, quiet = TRUE))   # "Z" => UTC
    if (is.na(f)) NA_character_ else fmt_fecha(lubridate::with_tz(f, ZONA_HORARIA))
  }, character(1), USE.NAMES = FALSE)
}

parsear_sitemap_noticias <- function(xml_texto) {
  doc <- tryCatch(xml2::read_xml(xml_texto), error = function(e) NULL)
  if (is.null(doc)) return(sitemap_vacio())
  # xml_ns_strip() solo quita el namespace por defecto, NO el prefijo "news:" -> se busca por
  # nombre local, que funciona con cualquier prefijo (error hallado por las pruebas).
  filas <- xml2::xml_find_all(doc, "//*[local-name()='url']")
  if (!length(filas)) return(sitemap_vacio())
  hijo <- function(nombre) sprintf("*[local-name()='%s']", nombre)
  rutas <- c(loc = hijo("loc"), lastmod = hijo("lastmod"),
             "news/title" = paste0(hijo("news"), "/", hijo("title")),
             "news/publication_date" = paste0(hijo("news"), "/", hijo("publication_date")),
             "news/keywords" = paste0(hijo("news"), "/", hijo("keywords")))
  txt <- function(ruta) xml2::xml_text(xml2::xml_find_first(filas, rutas[[ruta]]))
  out <- tibble::tibble(
    url = normalizar_url(txt("loc")), titulo = stringr::str_squish(txt("news/title")),
    fecha_publicacion = utc_a_local(txt("news/publication_date")),
    lastmod = utc_a_local(txt("lastmod")),
    etiquetas = vapply(strsplit(ifelse(is.na(txt("news/keywords")), "", txt("news/keywords")), ","),
                       function(k) paste(unique(trimws(k[nzchar(trimws(k))])), collapse = "; "), character(1)))
  out <- out[!is.na(out$url) & es_url_articulo(out$url), ]
  out <- out[!duplicated(out$url), ]
  if (!nrow(out)) return(sitemap_vacio())
  out$seccion <- seccion_desde_url(out$url)
  out
}

leer_sitemap_noticias <- function(url = URL_SITEMAP_NOTICIAS) {
  resp <- descargar_respuesta(url)               # respeta robots.txt y pausas como todo lo demás
  if (is.null(resp)) return(sitemap_vacio())
  parsear_sitemap_noticias(httr2::resp_body_string(resp))
}

# ---- Listado de una sección o de la portada -------------------------------------

listado_vacio <- function() {
  tibble::tibble(posicion = integer(), url = character(), titulo = character(),
                 seccion = character(), origen = character())
}

# Los titulares de El Deber son enlaces dentro de (o que contienen) un h1/h2/h3.
extraer_listado <- function(html, url_base, origen) {
  nodos <- xml2::xml_find_all(html, paste0(
    "//a[@href and (ancestor::h1 or ancestor::h2 or ancestor::h3 or ",
    ".//h1 or .//h2 or .//h3)]"))
  if (!length(nodos)) return(listado_vacio())
  href   <- xml2::url_absolute(rvest::html_attr(nodos, "href"), url_base)
  titulo <- stringr::str_squish(rvest::html_text2(nodos))
  out <- tibble::tibble(url = normalizar_url(href), titulo = titulo, origen = origen)
  out <- out[es_url_articulo(out$url) & nchar(out$titulo) >= 15, ]
  out <- out[!duplicated(out$url), ]
  if (!nrow(out)) return(listado_vacio())
  out$posicion <- seq_len(nrow(out))
  out$seccion  <- seccion_desde_url(out$url)
  out[, c("posicion", "url", "titulo", "seccion", "origen")]
}

# ---- Fechas ---------------------------------------------------------------------

MESES_ES <- c(enero = 1, febrero = 2, marzo = 3, abril = 4, mayo = 5, junio = 6, julio = 7,
              agosto = 8, septiembre = 9, setiembre = 9, octubre = 10, noviembre = 11, diciembre = 12)

# "Jueves, 29 de octubre de 2026 a las 07:11"
parse_fecha_es <- function(x) {
  m <- stringr::str_match(tolower(x), "(\\d{1,2}) de ([a-z\u00e1\u00e9\u00ed\u00f3\u00fa]+) de (\\d{4})(?:\\s+a las\\s+(\\d{1,2}):(\\d{2}))?")
  if (is.na(m[1, 1]) || is.na(MESES_ES[m[1, 3]])) return(as.POSIXct(NA))
  h  <- ifelse(is.na(m[1, 5]), 0, as.integer(m[1, 5]))
  mi <- ifelse(is.na(m[1, 6]), 0, as.integer(m[1, 6]))
  ISOdatetime(as.integer(m[1, 4]), MESES_ES[[m[1, 3]]], as.integer(m[1, 2]), h, mi, 0, tz = ZONA_HORARIA)
}

parse_fecha_iso <- function(x) {
  if (is.null(x) || is.na(x) || !nzchar(x)) return(as.POSIXct(NA))
  suppressWarnings(lubridate::ymd_hms(x, tz = ZONA_HORARIA, quiet = TRUE))[1]
}

fmt_fecha <- function(x) {
  if (length(x) == 0 || is.na(x)) return(NA_character_)
  format(lubridate::with_tz(x, ZONA_HORARIA), "%Y-%m-%d %H:%M:%S", tz = ZONA_HORARIA)
}

# ---- Metadatos y cuerpo de una nota ---------------------------------------------

meta_contenido <- function(html, clave) {
  nodo <- rvest::html_element(html, sprintf("meta[property='%s'], meta[name='%s']", clave, clave))
  v <- rvest::html_attr(nodo, "content")
  if (is.na(v) || !nzchar(trimws(v))) NA_character_ else trimws(v)
}

leer_jsonld <- function(html) {
  bloques <- rvest::html_text(rvest::html_elements(html, "script[type='application/ld+json']"))
  for (b in bloques) {
    j <- tryCatch(jsonlite::fromJSON(b, simplifyVector = FALSE), error = function(e) NULL)
    if (is.null(j)) next
    cand <- if (!is.null(j[["@graph"]])) j[["@graph"]] else if (is.null(names(j))) j else list(j)
    for (x in cand) {
      if (is.list(x) && any(grepl("Article", unlist(x[["@type"]])))) return(x)
    }
  }
  NULL
}

autor_jsonld <- function(x) {
  a <- x$author
  if (is.null(a)) return(NA_character_)
  if (is.character(a)) return(a[1])
  nombres <- if (!is.null(a$name)) a$name else unlist(lapply(a, function(z) if (is.list(z)) z$name else z))
  if (length(nombres)) paste(unique(nombres), collapse = ", ") else NA_character_
}

# Condiciones XPath para ignorar menús, publicidad, "más noticias", etc.
.XP_EXCLUIR <- paste0(
  "not(ancestor::aside) and not(ancestor::nav) and not(ancestor::footer) and ",
  "not(ancestor::header) and not(ancestor::figure) and not(ancestor::form) and ",
  "not(ancestor::*[contains(@class,'share') or contains(@class,'compart') or ",
  "contains(@class,'publicidad') or contains(@class,'banner') or contains(@class,'relacionad') or ",
  "contains(@class,'related') or contains(@class,'newsletter') or contains(@class,'comment')])")

.RE_BASURA <- "^(Compartir|M\u00e1s noticias|Lea tambi\u00e9n|Te puede interesar|Suscr\u00edbete|S\u00edguenos|Foto:|FOTO|Fuente:|Las m\u00e1s le\u00eddas|\u00daltimas noticias)"

extraer_cuerpo <- function(html) {
  contenedores <- c("//*[@itemprop='articleBody']", "//article", "//main", "//body")
  for (cont in contenedores) {
    ps <- xml2::xml_find_all(html, sprintf("%s//p[%s]", cont, .XP_EXCLUIR))
    if (!length(ps)) next
    txt <- stringr::str_squish(rvest::html_text2(ps))
    # proporción de texto que es enlace: descarta listas de "más noticias"
    prop_enlace <- vapply(seq_along(ps), function(i) {
      a <- xml2::xml_find_all(ps[[i]], ".//a")
      if (!length(a) || !nzchar(txt[i])) return(0)
      sum(nchar(stringr::str_squish(rvest::html_text2(a)))) / max(nchar(txt[i]), 1)
    }, numeric(1))
    ok <- nchar(txt) >= 30 & prop_enlace < 0.8 & !grepl(.RE_BASURA, txt)
    txt <- unique(txt[ok])
    cuerpo <- paste(txt, collapse = "\n\n")
    if (nchar(cuerpo) >= 300) return(substr(cuerpo, 1, 20000))
  }
  ""
}

# Descarga y estructura una nota. Devuelve un data frame de una fila (o NULL).
# `pista` (fila del sitemap o NULL): su fecha/etiquetas/lastmod son autoritativas.
extraer_articulo <- function(url, titulo_listado = NA_character_, en_portada = FALSE, pista = NULL) {
  html <- descargar_html(url)
  if (is.null(html)) return(NULL)
  ld <- leer_jsonld(html)

  titulo <- meta_contenido(html, "og:title")
  if (is.na(titulo) && !is.null(ld$headline)) titulo <- ld$headline
  if (is.na(titulo)) titulo <- stringr::str_squish(rvest::html_text2(rvest::html_element(html, "h1")))
  if (is.na(titulo) || !nzchar(titulo)) titulo <- titulo_listado
  titulo <- stringr::str_squish(titulo)

  resumen <- meta_contenido(html, "og:description")
  if (is.na(resumen)) resumen <- meta_contenido(html, "description")

  # Autor: JSON-LD -> <meta author> / twitter:data1 -> enlace /autor/ (se ignora "EL DEBER")
  autor <- autor_jsonld(ld %||% list())
  if (is.na(autor) || toupper(autor) == "EL DEBER") autor <- meta_contenido(html, "author")
  if (is.na(autor) || toupper(autor) == "EL DEBER") autor <- meta_contenido(html, "twitter:data1")
  if (is.na(autor) || toupper(autor) == "EL DEBER") {
    autor <- stringr::str_squish(rvest::html_text2(rvest::html_element(html, "a[href*='/autor/']")))
  }
  if (!is.na(autor)) autor <- stringr::str_squish(sub("^(?i)por\\s+", "", autor, perl = TRUE))
  if (is.na(autor) || !nzchar(autor) || toupper(autor) == "EL DEBER") autor <- NA_character_

  # Fecha de publicación (cascada, y se anota de dónde salió):
  # sitemap (autoritativa) -> meta/JSON-LD/<time> -> texto visible -> ID de la URL
  f <- as.POSIXct(NA); fuente_fecha <- NA_character_
  if (!is.null(pista) && !is.na(pista$fecha_publicacion)) {
    f <- as.POSIXct(pista$fecha_publicacion, tz = ZONA_HORARIA); fuente_fecha <- "sitemap"
  }
  intentos <- list(
    meta = function() parse_fecha_iso(meta_contenido(html, "article:published_time")),
    meta = function() if (!is.null(ld$datePublished)) parse_fecha_iso(ld$datePublished) else as.POSIXct(NA),
    meta = function() parse_fecha_iso(rvest::html_attr(rvest::html_element(html, "time[datetime]"), "datetime")),
    texto = function() {
      cuerpo_txt <- rvest::html_text2(rvest::html_element(html, "body"))
      cand <- stringr::str_extract(cuerpo_txt, "\\d{1,2} de [A-Za-z\u00e1\u00e9\u00ed\u00f3\u00fa]+ de \\d{4} a las \\d{1,2}:\\d{2}")
      if (is.na(cand)) as.POSIXct(NA) else parse_fecha_es(cand)
    },
    id_url = function() fecha_desde_id(url))
  for (nm in names(intentos)) {
    if (!is.na(f)) break
    v <- intentos[[nm]]()
    if (!is.na(v)) { f <- v; fuente_fecha <- nm }
  }

  fmod <- parse_fecha_iso(meta_contenido(html, "article:modified_time"))
  if (is.na(fmod) && !is.null(ld$dateModified)) fmod <- parse_fecha_iso(ld$dateModified)

  etiquetas <- rvest::html_text2(rvest::html_elements(html, "a[href*='/tag/']"))
  etiquetas <- unique(stringr::str_squish(etiquetas[nzchar(etiquetas)]))
  if (!length(etiquetas) && !is.null(ld$keywords)) etiquetas <- trimws(unlist(strsplit(paste(unlist(ld$keywords), collapse = ","), ",")))

  if (!is.null(pista) && !is.na(pista$etiquetas) && nzchar(pista$etiquetas)) {
    etiquetas <- unique(c(trimws(strsplit(pista$etiquetas, ";")[[1]]), etiquetas))   # palabras clave del medio primero
    etiquetas <- etiquetas[nzchar(etiquetas)]
  }
  contenido <- extraer_cuerpo(html)
  if (!nzchar(contenido) && !is.na(resumen)) contenido <- resumen

  data.frame(
    titulo = titulo, titulo_listado = titulo_listado, url = url,
    seccion = seccion_desde_url(url), autor = autor,
    fecha_publicacion = fmt_fecha(f), fecha_modificacion = fmt_fecha(fmod),
    lastmod_sitemap = if (!is.null(pista)) pista$lastmod else NA_character_, fuente_fecha = fuente_fecha,
    fecha_extraccion = ahora_iso(), resumen = resumen, contenido = contenido,
    etiquetas = paste(etiquetas, collapse = "; "),
    imagen = meta_contenido(html, "og:image"),
    hash_contenido = hash_contenido(titulo, contenido),
    tema = clasificar_tema(titulo, resumen, contenido, seccion_desde_url(url)),
    en_portada = en_portada, stringsAsFactors = FALSE)
}

`%||%` <- function(a, b) if (is.null(a)) b else a

# Herramienta de diagnóstico: úsala si El Deber cambia su HTML y el scraper falla.
diagnosticar_articulo <- function(url) {
  a <- extraer_articulo(url)
  if (is.null(a)) return(message("No se pudo descargar (¿robots.txt o red?)."))
  cat("Título   :", a$titulo, "\nSección  :", a$seccion, "\nAutor    :", a$autor,
      "\nPublicada:", a$fecha_publicacion, "\nEtiquetas:", a$etiquetas,
      "\nResumen  :", recortar_texto(a$resumen, 150),
      "\nCuerpo   :", nchar(a$contenido), "caracteres\n")
  invisible(a)
}
