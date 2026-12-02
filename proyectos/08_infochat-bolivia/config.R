# =============================================================================
# config.R — Parámetros globales de InfoChat Bolivia
# Proyecto académico de Minería de Datos. Fuente de información: El Deber.
# =============================================================================

APP_NOMBRE   <- "InfoChat Bolivia"
APP_VERSION <- "1.4.4"
ZONA_HORARIA <- "America/La_Paz"

# --- Rutas (relativas a la carpeta del proyecto) -----------------------------
RUTA_BD       <- file.path("data", "infochat_bolivia.sqlite")
DIR_RESPALDOS <- file.path("data", "respaldos")
DIR_GRAFICOS  <- file.path("output", "graficos")
DIR_REPORTES  <- file.path("output", "reportes")
RUTA_MODELO   <- file.path("data", "modelo_embeddings.rds")
RUTA_LOCK     <- file.path("data", "actualizando.lock")
RUTA_LOG      <- file.path("data", "actualizacion.log")

# --- Scraping responsable ----------------------------------------------------
# IMPORTANTE: pon aquí tu correo real; así el sitio puede contactarte si hace falta.
USER_AGENT <- "InfoChatBolivia/1.0 (proyecto academico de Mineria de Datos; contacto: tu_correo@ejemplo.com)"
PAUSA_MIN_SEG <- 2          # pausa mínima aleatoria entre solicitudes
PAUSA_MAX_SEG <- 5          # pausa máxima aleatoria entre solicitudes
MAX_ARTICULOS_NUEVOS_POR_CICLO     <- 40  # tope de artículos descargados por ciclo
MAX_REVISIONES_CONTENIDO_POR_CICLO <- 8   # artículos recientes que se re-revisan por ciclo
HORAS_REVISION_CONTENIDO <- 24            # solo se re-revisan artículos de las últimas N horas
INTERVALO_ACTUALIZACION_MIN <- 30         # 15 o 30 minutos

# Fuente estructurada PRIMARIA: El Deber publica un sitemap de noticias (listado en su robots.txt)
# con URL, fecha de publicación (UTC), última modificación, título y palabras clave por nota.
# Se usa antes que el HTML; la portada se sigue leyendo solo para conocer el ORDEN de destacados.
USAR_SITEMAP_NOTICIAS <- TRUE
URL_SITEMAP_NOTICIAS  <- "https://eldeber.com.bo/sitemap-news.xml"

# Solo se consultan estos dominios (El Deber publica deportes en diez.bo)
DOMINIOS_PERMITIDOS <- c("eldeber.com.bo", "diez.bo")

# Secciones monitoreadas. OJO: https://eldeber.com.bo/bolivia está desactualizada
# (sus últimas notas son antiguas); la sección viva de noticias nacionales es /pais.
SECCIONES_MONITOREADAS <- c(
  "Portada"    = "https://eldeber.com.bo/",
  "Bolivia"    = "https://eldeber.com.bo/pais",
  "Santa Cruz" = "https://eldeber.com.bo/santa-cruz",
  "Economía"   = "https://eldeber.com.bo/economia",
  "Deportes"   = "https://eldeber.com.bo/deportes",
  "Mundo"      = "https://eldeber.com.bo/mundo"
)
SECCIONES_SELECTOR <- c("Todas", "Bolivia", "Economía", "Deportes", "Santa Cruz", "Mundo")

# Primer segmento de la URL -> sección normalizada
MAPA_SECCIONES <- c(
  "pais" = "Bolivia", "bolivia" = "Bolivia", "la-paz" = "Bolivia",
  "cochabamba" = "Bolivia", "oruro" = "Bolivia", "potosi" = "Bolivia",
  "santa-cruz" = "Santa Cruz",
  "economia" = "Economía", "dinero" = "Economía", "sostenibilidad-y-negocios" = "Economía",
  "mundo" = "Mundo", "bbc" = "Mundo",
  "opinion" = "Opinión",
  "sociales" = "Sociales", "para-ellas" = "Cultura y sociedad",
  "cultura-y-entretenimiento" = "Cultura y sociedad",
  "salud-y-bienestar" = "Salud", "educacion-y-sociedad" = "Sociedad",
  "tecnologia" = "Tecnología", "ciencia" = "Ciencia", "medio-ambiente" = "Medio ambiente"
)

# Segmentos que NO son noticias (contenido de marca, cuentas de usuario, etc.)
SEGMENTOS_EXCLUIDOS <- c("te-puede-interesar", "clasificados", "login", "logout",
                         "mi-perfil", "autor", "tag", "galerias", "eldeberradio")

# --- Minería de texto y recuperación (RAG) ----------------------------------
EMB_DIMENSIONES   <- 60     # dimensiones del espacio semántico (LSA)
TOP_K_CONTEXTO    <- 6      # noticias que se envían al modelo como contexto
UMBRAL_RELEVANCIA <- 0.12   # similitud mínima para considerar una noticia relevante
CHARS_POR_FUENTE  <- 1500   # extracto máximo de cada noticia enviado al modelo (una sola nota: resumir/detalle)
MENSAJE_SIN_INFO  <- "No encontré información suficiente en El Deber para responder esa pregunta."

# Recuperación: "bm25" (recomendado, v1.1) o "tfidf" (método de la v1.0, solo para comparar)
RECUPERADOR            <- "bm25"
PESO_BM25 <- 0.40; PESO_LSA <- 0.30; PESO_PALABRAS <- 0.30   # suman 1
COBERTURA_MINIMA      <- 0.34   # fracción mínima (ponderada por rareza) de los términos de la pregunta que debe contener la nota
RECENCIA_VIDA_MEDIA_H  <- 72     # una nota pierde la mitad del "bono" de actualidad cada 72 h
MMR_LAMBDA             <- 0.75   # 1 = solo relevancia; menos = más variedad entre las fuentes
MAX_TURNOS_MEMORIA     <- 1      # memoria conversacional (preguntas de seguimiento)

# --- Privacidad --------------------------------------------------------------
# Se guarda solo el texto de la pregunta y la respuesta (sin IP ni identificadores).
# Pon FALSE para no guardar el historial de preguntas.
GUARDAR_HISTORIAL_PREGUNTAS <- TRUE
RETENCION_PREGUNTAS_DIAS    <- 30   # las preguntas se borran solas pasado este plazo
RETENCION_PORTADAS_DIAS     <- 14   # las instantáneas de portada crecen rápido: se depuran

# --- Modelo de lenguaje (ellmer) --------------------------------------------
# Se configura en el archivo .Renviron (ver .Renviron.example):
#   INFOCHAT_LLM = anthropic | openai | google | ollama | ninguno
#   INFOCHAT_MODELO = (opcional) nombre del modelo; vacío = el predeterminado de ellmer
LLM_PROVEEDOR <- tolower(Sys.getenv("INFOCHAT_LLM", "anthropic"))
LLM_MODELO    <- Sys.getenv("INFOCHAT_MODELO", "")
# Modelo de respaldo (opcional): si el principal responde «saturado» (503) o «límite» (429), se reintenta solo
# y el último reintento usa este modelo. Ejemplo para Google:  INFOCHAT_MODELO_RESPALDO=gemini-3.5-flash-lite
LLM_MODELO_RESPALDO <- Sys.getenv("INFOCHAT_MODELO_RESPALDO", "")
REINTENTOS_LLM      <- 2    # veces que se reintenta ante errores TEMPORALES (503, 429, saturación)
ESPERA_REINTENTO_S  <- 2    # segundos de espera antes del reintento 1 (2 s) y del 2 (4 s)
# Ollama exige indicar un modelo: si no lo pusiste, se usa llama3.1
if (LLM_PROVEEDOR == "ollama" && !nzchar(LLM_MODELO)) LLM_MODELO <- "llama3.1"

# ---- Conversación general (v1.4) ----------------------------------------------
# Con IA activa, el chat responde TAMBIÉN preguntas cotidianas (conocimiento general, tareas, consejos)
# además de las noticias de El Deber. Pon FALSE para que solo hable de noticias.
CHAT_GENERAL        <- !identical(tolower(Sys.getenv("INFOCHAT_GENERAL", "1")), "0")
HISTORIAL_TURNOS    <- 6      # cuántos mensajes previos recuerda en la conversación (solo en memoria, nunca en disco)
HISTORIAL_CHARS     <- 500    # máximo de caracteres que se recuerdan de cada mensaje


# ---- Interfaz tipo portal (v1.2) ---------------------------------------------
# Las imágenes se cargan directamente desde el servidor de El Deber (no se copian ni se guardan).
# Si prefieres no hacer ninguna solicitud de imágenes a su servidor, pon FALSE.
MOSTRAR_IMAGENES   <- TRUE
# Del cuerpo de la nota solo se muestra un extracto corto; la nota completa está en El Deber.
EXTRACTO_MAX_CHARS <- 600
NOTICIAS_POR_PAGINA <- 12


# ---- Velocidad del chat (v1.3) -----------------------------------------------
# Lo que más tarda es el modelo de lenguaje, y su tiempo crece con el tamaño del prompt.
# 1) Preguntas de "listado" (recientes, por sección, portada, cambios) se responden al instante,
#    sin modelo: la lista ya es la respuesta y trae sus fuentes. Quita una intención de esta lista
#    si prefieres que el modelo también las redacte (más lento).
INTENCIONES_SIN_LLM   <- c("recientes", "ultima_hora", "seccion", "importantes", "nuevo", "que_cambio")
# 2) Extracto enviado al modelo por noticia según el tipo de pregunta (menos texto = respuesta más rápida)
CHARS_FUENTE_LISTADO  <- 300
CHARS_FUENTE_BUSQUEDA <- 900
# Ollama solo usa 2048 tokens de contexto por defecto (≈ 6000 caracteres en total, contando instrucciones y
# respuesta): si el prompt es mayor, Ollama recorta el INICIO y el modelo pierde las reglas. Por eso 3500 allí.
PRESUPUESTO_PROMPT_CHARS <- if (LLM_PROVEEDOR == "ollama") 3500 else 6000   # tope de caracteres de fuentes en un prompt
# 3) Si el modelo no responde en este tiempo, se muestra la respuesta sin IA (con las mismas fuentes)
LLM_TIMEOUT_S <- as.numeric(Sys.getenv("INFOCHAT_TIMEOUT", "40"))
options(ellmer_timeout_s = LLM_TIMEOUT_S)   # tiempo máximo de la conexión (si tu ellmer lo soporta)
# Para medir: INFOCHAT_DEBUG=1 en .Renviron imprime en la consola cuánto tarda cada etapa
DEBUG_TIEMPOS <- identical(Sys.getenv("INFOCHAT_DEBUG"), "1")
