# =============================================================================
# limpieza_texto.R — Normalización, tokenización, stopwords y stemming (español)
# =============================================================================

# Palabras muy comunes en notas periodísticas que no aportan al análisis temático
STOPWORDS_NOTICIAS <- c(
  "dijo", "señaló", "afirmó", "indicó", "explicó", "según", "tras", "hoy", "ayer", "mañana",
  "años", "año", "país", "bolivia", "boliviano", "boliviana", "deber", "el deber", "además",
  "sobre", "entre", "puede", "pueden", "será", "serán", "ser", "han", "fue", "fueron",
  "este", "esta", "esto", "también", "luego", "ahora", "cada", "todos", "todas", "parte",
  "durante", "hasta", "desde", "través", "mismo", "misma", "así", "aunque", "dos", "tres"
)

stopwords_es <- function() {
  base <- tryCatch(stopwords::stopwords("es", source = "snowball"),
                   error = function(e) character(0))
  if (!length(base)) base <- tryCatch(tm::stopwords("spanish"), error = function(e) character(0))
  unique(c(base, STOPWORDS_NOTICIAS))
}

# Minúsculas, sin tildes, sin puntuación ni números sueltos, sin espacios extra.
# Se usa para BUSCAR (coincidencias robustas); para MOSTRAR se conserva el texto original.
normalizar_texto <- function(x) {
  x <- as.character(x)
  x[is.na(x)] <- ""
  x <- stringi::stri_trans_general(tolower(x), "Latin-ASCII")
  x <- gsub("https?://\\S+", " ", x)
  x <- gsub("[^a-z0-9 ]", " ", x)
  x <- gsub("\\b[0-9]+\\b", " ", x)
  trimws(gsub("\\s+", " ", x))
}

# Tokeniza, quita stopwords y (opcionalmente) aplica stemming de Snowball en español
texto_a_tokens <- function(x, stem = TRUE, min_chars = 3) {
  norm <- normalizar_texto(x)
  tokens <- strsplit(norm, " ", fixed = TRUE)
  sw <- unique(normalizar_texto(stopwords_es()))
  sw <- unlist(strsplit(sw, " ", fixed = TRUE))
  lapply(tokens, function(t) {
    t <- t[nchar(t) >= min_chars & !(t %in% sw)]
    if (stem && length(t)) t <- SnowballC::wordStem(t, language = "spanish")
  unique(t)
  })
}

# Palabras típicas de una PREGUNTA que no sirven para buscar ("busca noticias sobre...")
STOPWORDS_CONSULTA <- c("busca", "buscar", "busco", "noticias", "noticia", "informacion", "dame",
                        "dime", "quiero", "saber", "cuales", "cual", "articulos", "resumen", "resume",
                        "resumir", "muestrame", "mostrar", "hubo", "paso", "pasa", "pasando", "ultimas",
                        "ultimos", "reciente", "recientes", "hay", "novedades", "novedad", "nuevo",
                        "nuevas", "nuevos", "sabe", "saben", "cuentame", "detalles", "detalle",
                        "ocurrio", "ocurre", "sucedio", "sucede", "hablame", "dijo")

# Expansión de consulta con sinónimos del dominio noticioso: si la pregunta contiene la frase
# (sin tildes), se agregan términos que el periodismo usa para lo mismo. Compensa que la
# búsqueda es léxica (BM25) y no entiende significado; se amplía editando esta lista.
SINONIMOS_CONSULTA <- list(
  "costo de vida"                 = "precios inflacion canasta",
  "caro|caros|encarece|carestia"  = "precios inflacion",
  "gasolina|diesel|carburante"    = "combustible",
  "luz|electricidad|electrico"    = "energia termoelectricas",
  "huelga|paro|movilizacion"      = "paro huelga bloqueo",
  "droga|cocaina|narco"           = "narcotrafico",
  "dolares|divisas|tipo de cambio"= "dolar divisas cambio",
  "plata|dinero|fondos"           = "dinero fondos recursos",
  "sueldo|salario|salarios"       = "salarios sueldos",
  "colegio|escuela|profesores"    = "educacion maestros",
  "quema|quemas|fuego"            = "incendio incendios quemas"
)

expandir_consulta <- function(texto) {
  n <- normalizar_texto(texto)
  extra <- unlist(lapply(names(SINONIMOS_CONSULTA), function(pat)
    if (grepl(paste0("\\b(", pat, ")\\b"), n)) SINONIMOS_CONSULTA[[pat]]))
  if (length(extra)) paste(texto, paste(extra, collapse = " ")) else texto
}

# Un solo vector de tokens (para una consulta)
tokens_consulta <- function(x, stem = TRUE, expandir = TRUE) {
  if (expandir) x <- expandir_consulta(x)
  t <- texto_a_tokens(x, stem = FALSE)[[1]]
  t <- t[!t %in% STOPWORDS_CONSULTA]
  if (stem && length(t)) t <- SnowballC::wordStem(t, language = "spanish")
  unique(t)
}

# Documento "listo para modelar": el título y el resumen pesan más que el cuerpo.
# Se agregan sección, tema y etiquetas para que consultas como "deportes" o
# "Santa Cruz" encuentren notas de esas categorías aunque no repitan la palabra.
preparar_documento <- function(titulo, resumen, contenido, etiquetas = "", seccion = "", tema = "") {
  titulo    <- ifelse(is.na(titulo), "", titulo)
  resumen   <- ifelse(is.na(resumen), "", resumen)
  contenido <- ifelse(is.na(contenido), "", substr(contenido, 1, 5000))
  etiquetas <- ifelse(is.na(etiquetas), "", etiquetas)
  seccion   <- ifelse(is.na(seccion), "", seccion)
  tema      <- ifelse(is.na(tema), "", tema)
  paste(titulo, titulo, titulo, resumen, resumen, etiquetas, etiquetas, seccion, tema, contenido)
}

# Corta un texto en una longitud máxima sin romper palabras
recortar_texto <- function(x, n = 300) {
  x <- ifelse(is.na(x), "", x)
  largo <- nchar(x)
  ifelse(largo <= n, x, paste0(sub("\\s+\\S*$", "", substr(x, 1, n)), "…"))
}
