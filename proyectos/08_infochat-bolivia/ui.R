# =============================================================================
# ui.R - Interfaz tipo portal de noticias + chat flotante (bslib, shinychat, DT)
#   * Modo claro/oscuro (botón en la barra; por defecto sigue la preferencia del sistema)
#   * Chat siempre disponible (botón flotante abajo a la derecha, atajo "/")
#   * Estilos en www/estilos.css y comportamiento en www/chat_flotante.js
# =============================================================================
EJEMPLOS_PREGUNTAS <- c(
  "¿Qué pasó hoy en Bolivia?",
  "¿Cuáles son las noticias más importantes del día?",
  "¿Qué noticias hay sobre economía?",
  "¿Qué noticias hay sobre Santa Cruz?",
  "¿Qué noticias hay sobre deportes?",
  "Dame un resumen de las últimas 10 noticias",
  "¿Qué está en tendencia hoy?",
  "¿Qué cambió en la portada desde la última actualización?"
)
# Ejemplos de conversación general: solo se muestran si hay IA
EJEMPLOS_GENERALES <- c("Explícame qué es la inflación", "Dame ideas para estudiar mejor")

SALUDO_INICIAL <- paste0(
  "👋 **Hola, soy InfoChat Bolivia.** ",
  if (llm_configurado() && isTRUE(CHAT_GENERAL)) "Puedo **conversar y responder cualquier pregunta** (estudios, cultura, consejos, tareas…) y también contarte las noticias de " else "Puedes preguntarme lo que quieras sobre las noticias de ",
  "[El Deber](https://eldeber.com.bo/): *qué pasó hoy, qué hay de economía, deportes o Santa Cruz, qué cambió ",
  "en la portada…* También puedes **pegar un enlace** de El Deber y te lo resumo.\n\n",
  "En las noticias siempre te indico de dónde sale cada dato; si no tengo información suficiente, te lo digo.\n\n",
  "_Proyecto académico de Minería de Datos. No es un servicio oficial de El Deber._")

# Tema: fondo crema suave (claro) y gris azulado (oscuro), nunca blanco ni negro puros
tema_app <- bs_theme(
  version = 5, primary = "#0B6E4F", bg = "#F5F3EE", fg = "#1E2430",
  base_font = "system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', sans-serif") |>
  bs_add_variables("body-bg-dark" = "#14171C", "body-color-dark" = "#D8DDE4",
                   "body-secondary-color-dark" = "#A3ACB9", .where = "declarations") |>
  bs_add_rules('[data-bs-theme="dark"] { --bs-primary: #3DBE92; --bs-primary-rgb: 61,190,146; --bs-link-color: #6FD3B0; --bs-link-hover-color: #9BE5CB; }')

chat_flotante_ui <- function() {
  div(id = "chat-widget", class = "chat-widget",
    tags$button(id = "chat-fab", class = "chat-fab", type = "button",
                `aria-label` = "Abrir el chat de InfoChat Bolivia", `aria-expanded` = "false", `aria-controls` = "chat-panel",
                span(class = "fab-icono", HTML("&#128172;")), span(class = "fab-texto", "Pregúntale a InfoChat")),
    div(id = "chat-burbuja", class = "chat-burbuja", HTML("¿Qué pasó hoy en Bolivia? <strong>Pregúntame</strong> 👋")),
    div(id = "chat-panel", class = "chat-panel", role = "dialog", `aria-label` = "Chat de InfoChat Bolivia",
      div(class = "chat-cabecera",
        div(class = "chat-avatar", HTML("&#129302;")),
        div(class = "chat-titulo", strong("InfoChat Bolivia"), tags$small(if (llm_configurado()) "Asistente con IA · conversa y noticias de El Deber" else "Búsqueda en las noticias de El Deber")),
        actionButton("chat_nuevo", icon("rotate-left"), class = "btn-cab", title = "Nueva conversación", `aria-label` = "Nueva conversación"),
        tags$button(id = "chat-cerrar", type = "button", class = "btn-cab", title = "Cerrar (Esc)", `aria-label` = "Cerrar el chat", icon("xmark"))),
      div(class = "chat-sugerencias",
        lapply(c(EJEMPLOS_PREGUNTAS, if (llm_configurado() && isTRUE(CHAT_GENERAL)) EJEMPLOS_GENERALES), function(q)
          tags$button(type = "button", class = "chip", `data-accion` = "preguntar", `data-texto` = q, q))),
      div(class = "chat-cuerpo",
        chat_ui("chat", messages = SALUDO_INICIAL, placeholder = if (llm_configurado() && isTRUE(CHAT_GENERAL)) "Escribe tu pregunta o tema…" else "Escribe tu pregunta sobre las noticias…",
                width = "100%", height = "100%", fill = FALSE)),
      div(id = "chat-pensando", class = "chat-pensando", role = "status", `aria-live` = "polite", hidden = NA,
          span(class = "puntos", span(), span(), span()), if (identical(LLM_PROVEEDOR, "ollama")) "Pensando… (con Ollama, la primera respuesta puede tardar un poco)" else "Pensando…"),
      div(class = "chat-aviso", "Proyecto académico · Basado en notas de El Deber · Puede equivocarse: verifica en la fuente.")))
}

ui <- page_navbar(
  title = tagList(span(class = "me-1", HTML("&#128240;")), APP_NOMBRE),
  id = "nav", theme = tema_app, lang = "es", window_title = APP_NOMBRE, fillable = FALSE,
  header = tags$head(
    tags$meta(name = "viewport", content = "width=device-width, initial-scale=1"),
    tags$link(rel = "stylesheet", href = "estilos.css"),
    tags$script(src = "chat_flotante.js")),
  footer = chat_flotante_ui(),

  nav_panel("Portada", icon = icon("newspaper"), value = "portada",
    div(class = "portal",
      div(class = "portal-barra",
        div(class = "pastillas",
            radioButtons("seccion", NULL, choices = SECCIONES_SELECTOR, selected = "Todas", inline = TRUE)),
        div(class = "portal-herramientas",
            textInput("buscar", NULL, placeholder = "Buscar en las noticias…"),
            actionButton("btn_actualizar", tagList(icon("rotate"), "Actualizar"), class = "btn-primary",
                         title = "Buscar noticias nuevas ahora"),
            popover(actionButton("btn_ajustes", icon("gear"), class = "btn-outline-secondary", `aria-label` = "Ajustes de actualización"),
                    checkboxInput("auto", "Actualizar automáticamente", TRUE),
                    selectInput("intervalo", "Revisar cada", choices = c("15 minutos" = 15, "30 minutos" = 30),
                                selected = INTERVALO_ACTUALIZACION_MIN),
                    title = "Actualización automática"))),
      uiOutput("estado_actualizacion"),
      uiOutput("portal"),
      div(class = "pie-portal",
        "Proyecto académico de Minería de Datos. Las noticias pertenecen a ",
        tags$a(href = "https://eldeber.com.bo/", target = "_blank", rel = "noopener", "El Deber"),
        ": aquí solo se muestran titular, resumen y un extracto corto con enlace a la nota original. ",
        "No es un servicio oficial del medio. Las preguntas se guardan de forma anónima (sin IP ni usuario)."))),

  nav_panel("Tabla", icon = icon("table-list"), div(class = "portal", DTOutput("tabla_noticias"))),

  nav_panel("Análisis", icon = icon("chart-column"),
    div(class = "portal",
      layout_column_wrap(width = "420px",
        card(plotOutput("g_secciones", height = 300)), card(plotOutput("g_palabras", height = 300)),
        card(plotOutput("g_dias", height = 300)),      card(plotOutput("g_temas", height = 300))),
      layout_column_wrap(width = "420px",
        card(card_header("Personas más mencionadas"), tableOutput("t_personas")),
        card(card_header("Instituciones más mencionadas"), tableOutput("t_instituciones"))),
      card(card_header("Tendencias: palabras clave que suben en las últimas 24 h"), DTOutput("t_tendencias")),
      card(card_header("Grupos de noticias similares (K-Means sobre embeddings)"), DTOutput("t_clusters")))),

  nav_panel("Cambios", icon = icon("clock-rotate-left"), div(class = "portal", DTOutput("tabla_cambios"))),

  nav_spacer(),
  nav_item(input_dark_mode(id = "modo"))
)
