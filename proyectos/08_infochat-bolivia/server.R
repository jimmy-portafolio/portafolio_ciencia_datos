# =============================================================================
# server.R - Logica del servidor Shiny
# =============================================================================
server <- function(input, output, session) {

  session$onFlushed(function() calentar_motor(), once = TRUE)   # la primera pregunta no paga la carga inicial
  rv <- reactiveValues(proc = NULL, memoria = NULL, nota_abierta = NULL)   # memoria y nota abierta: solo en RAM

  # ---- Datos reactivos: se refrescan solos cuando termina una extraccion ----
  con_temp <- function(f) { con <- db_conectar(); on.exit(DBI::dbDisconnect(con)); f(con) }
  firma <- function() con_temp(db_firma_estado)

  noticias_all <- reactivePoll(4000, session, firma, function() con_temp(function(con) db_leer_noticias(con, limite = 2000)))
  cambios_all  <- reactivePoll(4000, session, firma, function() con_temp(function(con) db_leer_cambios(con, limite = 300)))
  ultima       <- reactivePoll(4000, session, firma, function() con_temp(db_ultima_actualizacion))
  modelo       <- reactive({ noticias_all(); cargar_modelo() })

  filtradas <- reactive({
    d <- noticias_all()
    if (!is.null(input$seccion) && input$seccion != "Todas") d <- d[d$seccion == input$seccion, ]
    d
  })

  # Los ajustes viven dentro de una ventana emergente: hasta que se abre por primera vez
  # sus entradas valen NULL, así que se usan los valores por defecto del proyecto.
  auto_activo  <- reactive(if (is.null(input$auto)) TRUE else isTRUE(input$auto))
  intervalo_min <- reactive(if (is.null(input$intervalo)) INTERVALO_ACTUALIZACION_MIN else as.numeric(input$intervalo))
  modo <- reactive(if (identical(input$modo, "dark")) "dark" else "light")

  # ---- Estado de la actualizacion -------------------------------------------
  output$estado_actualizacion <- renderUI({
    invalidateLater(3000, session)
    u <- ultima()
    txt <- if (is.na(u)) "aún no hay datos" else
      paste0(format(as.POSIXct(u, tz = ZONA_HORARIA), "%d/%m/%Y %H:%M"), " (", hace_tiempo(u), ")")
    div(class = "estado-act", icon("clock"), span("Última actualización: ", strong(txt)),
        if (hay_actualizacion_en_curso())
          span(class = "text-primary", icon("spinner", class = "fa-spin"), " Buscando noticias nuevas…"))
  })

  lanzar <- function(forzar = FALSE) {
    # isolate: leer rv$proc aquí NO debe hacer que quien llame se vuelva a ejecutar cuando cambie
    if (!is.null(isolate(rv$proc)) && isolate(rv$proc$is_alive())) return(invisible())
    p <- lanzar_actualizacion_bg(forzar = forzar)
    if (is.null(p)) showNotification(if (forzar) "Ya hay una actualización en curso (o acabas de lanzar una)." else "Ya hay una actualización en curso.", type = "warning")
    else { rv$proc <- p; showNotification("Actualizando noticias en segundo plano…", duration = 5) }
  }
  observeEvent(input$btn_actualizar, lanzar(forzar = TRUE))

  # Actualizacion automatica: revisa cada minuto si ya toca (15 o 30 min). Solo depende del reloj y de
  # los ajustes; si una actualización falla, toca_actualizar() espera al siguiente intervalo.
  observe({
    invalidateLater(60 * 1000, session)
    if (auto_activo() && toca_actualizar(intervalo_min())) lanzar()
  })

  # Aviso al terminar: distingue éxito de fallo (antes siempre decía "terminada")
  observe({
    invalidateLater(3000, session)
    p <- isolate(rv$proc)
    if (!is.null(p) && !p$is_alive()) {
      rv$proc <- NULL
      estado <- tryCatch({ con <- db_conectar(); on.exit(DBI::dbDisconnect(con))
        DBI::dbGetQuery(con, "SELECT estado, mensaje FROM extracciones ORDER BY id DESC LIMIT 1") }, error = function(e) NULL)
      fallo <- (!is.null(p$get_exit_status) && !isTRUE(p$get_exit_status() == 0L)) || (!is.null(estado) && nrow(estado) && estado$estado[1] == "error")
      if (fallo) showNotification(paste0("La actualización no pudo completarse. Detalles en data/actualizacion.log",
                                         if (!is.null(estado) && nrow(estado) && !is.na(estado$mensaje[1])) paste0(" (", substr(estado$mensaje[1], 1, 120), ")") else ""),
                                  type = "error", duration = 15)
      else showNotification("Actualización terminada.", type = "message")
    }
  })

  # ---- Chat --------------------------------------------------------------------
  observeEvent(input$chat_user_input, {
    texto <- input$chat_user_input; seccion <- input$seccion; memoria <- rv$memoria
    # La nota que tienes abierta en el portal es contexto del chat ("resume esta nota", "esos 11 viajes")
    if (!is.null(rv$nota_abierta)) { memoria <- memoria %||% list(); memoria$nota_abierta <- rv$nota_abierta }
    # Indicador "Pensando…" DENTRO del chat (antes era una notificación que tapaba el pie del chat)
    session$sendCustomMessage("pensando", list(on = TRUE))
    entregar <- function(res) {
      session$sendCustomMessage("pensando", list(on = FALSE))
      if (!is.null(res$memoria)) { res$memoria$nota_abierta <- NULL; rv$memoria <- res$memoria }
      # Si la respuesta ya no trata de esa nota (la persona pasó a otro tema), se olvida la nota abierta
      if (!identical(res$intencion, "detalle")) rv$nota_abierta <- NULL
      chat_append("chat", res$markdown, session = session)
    }
    fallo <- function(e) entregar(list(markdown = paste0("Ocurrió un error al responder: ", conditionMessage(e))))
    # Fase 1 (rápida): entender la pregunta y recuperar notas. Si no hace falta modelo, sale al instante.
    prep <- tryCatch(preparar_respuesta(texto, seccion, memoria), error = function(e) list(listo = list(markdown = paste0("Ocurrió un error al responder: ", conditionMessage(e)))))
    if (!is.null(prep$listo)) return(entregar(prep$listo))
    # Fase 2 (lenta): el modelo redacta SIN bloquear la app; si falla o tarda, se entrega la respuesta sin IA.
    sp <- if (identical(prep$modo, "general")) SYSTEM_PROMPT_GENERAL else SYSTEM_PROMPT
    p <- promises::then(llm_responder_async(prep$prompt, system_prompt = sp),
      onFulfilled = function(txt) {
        res <- finalizar_respuesta(prep, txt)
        # El modelo dijo "no encontré" pero la pregunta no pedía noticias (p. ej. "¿qué es el PIB?"): conversa
        if (isTRUE(res$sin_info) && isTRUE(prep$general_ok)) {
          g <- prep_conversacion_de_respaldo(prep)
          promises::then(llm_responder_async(g$prompt, system_prompt = SYSTEM_PROMPT_GENERAL),
                         onFulfilled = function(t2) entregar(finalizar_respuesta(g, t2)))
        } else entregar(res)
      },
      onRejected = function(e) entregar(finalizar_respuesta(prep, NULL)))
    promises::catch(p, fallo)
    invisible(NULL)
  })

  # Botones "Preguntar", sugerencias y chips: el JS abre el chat y manda el texto aquí
  observeEvent(input$enviar_chat, {
    req(nzchar(input$enviar_chat))
    update_chat_user_input("chat", value = input$enviar_chat, submit = TRUE)
  })
  observeEvent(input$chat_nuevo, {
    rv$memoria <- NULL; rv$nota_abierta <- NULL
    chat_append("chat", "🔄 *Nueva conversación.* Ya no recuerdo lo anterior; ¿qué quieres saber?")
  })

  # ---- Noticias ---------------------------------------------------------------
  buscar_deb <- debounce(reactive(input$buscar %||% ""), 350)
  n_mostrar <- reactiveVal(NOTICIAS_POR_PAGINA)
  observeEvent(list(input$seccion, buscar_deb()), n_mostrar(NOTICIAS_POR_PAGINA), ignoreInit = TRUE)
  observeEvent(input$mas, n_mostrar(n_mostrar() + NOTICIAS_POR_PAGINA))
  observeEvent(input$btn_actualizar_vacio, lanzar(forzar = TRUE))

  observeEvent(input$leer_url, {
    d <- noticias_all(); fila <- d[d$url == input$leer_url, , drop = FALSE]
    if (nrow(fila)) { rv$nota_abierta <- fila$url[1]; showModal(modal_lectura(fila[1, ])) }
  })

  output$portal <- renderUI({
    todas <- noticias_all()
    if (!nrow(todas)) return(div(class = "vacio",
      h4("Aún no hay noticias guardadas"),
      p("La primera vez hay que descargarlas de El Deber. Tarda unos minutos (se esperan 2–5 segundos entre solicitudes)."),
      actionButton("btn_actualizar_vacio", tagList(icon("rotate"), "Descargar noticias ahora"), class = "btn-primary")))

    q <- buscar_deb()
    d <- ordenar_portal(filtrar_busqueda(filtradas(), q))
    if (!nrow(d)) return(div(class = "vacio",
      h4(if (nzchar(trimws(q))) paste0("Sin resultados para «", trimws(q), "»") else "No hay noticias en esta sección todavía"),
      if (nzchar(trimws(q))) tagList(p("Prueba con otras palabras o pregúntale al asistente, que busca por significado."),
        boton_accion(paste0("Preguntar al chat: ", trimws(q)), "preguntar", texto_chat = trimws(q), clase = "btn-primary", icono = "comments"))))

    busca <- nzchar(trimws(q))
    tt <- if (busca) NULL else tendencias_etiquetas(todas, horas = 24)
    resto <- if (busca) d else d[-1, , drop = FALSE]
    mostrar <- utils::head(resto, n_mostrar())
    recientes <- utils::head(d[order(d$fecha_ref, decreasing = TRUE), , drop = FALSE], 8)

    tagList(
      chips_tendencias(tt),
      if (busca) p(class = "text-muted", sprintf("%d resultado%s para «%s»", nrow(d), if (nrow(d) == 1) "" else "s", trimws(q))),
      if (!busca) div(class = "portada-grid", hero_noticia(d[1, ]), lista_ultimas(recientes[recientes$url != d$url[1], ], 7)),
      if (nrow(mostrar)) div(class = "rejilla", lapply(seq_len(nrow(mostrar)), function(i) tarjeta_noticia(mostrar[i, ]))),
      if (nrow(resto) > nrow(mostrar))
        div(class = "mas", actionButton("mas", sprintf("Ver más noticias (%d)", nrow(resto) - nrow(mostrar)), class = "btn-outline-primary")))
  })

  output$tabla_noticias <- renderDT({
    d <- filtradas()
    validate(need(nrow(d) > 0, "Sin noticias para mostrar."))
    tabla <- data.frame(
      Fecha = substr(d$fecha_ref, 1, 16), Sección = d$seccion, Tema = d$tema,
      Noticia = sprintf('<a href="%s" target="_blank" rel="noopener">%s</a>', d$url, htmltools::htmlEscape(d$titulo)),
      Autor = d$autor, check.names = FALSE)
    datatable(tabla, escape = FALSE, rownames = FALSE, filter = "top",
              options = list(pageLength = 15, order = list(list(0, "desc")),
                             language = DT_ES))
  })

  # ---- Analisis -----------------------------------------------------------------
  output$g_secciones <- renderPlot(grafico_noticias_por_seccion(filtradas()) + tema_grafico(modo()), bg = "transparent")
  output$g_palabras  <- renderPlot(grafico_palabras_frecuentes(filtradas()) + tema_grafico(modo()), bg = "transparent")
  output$g_dias      <- renderPlot(grafico_nuevas_por_dia(filtradas()) + tema_grafico(modo()), bg = "transparent")
  output$g_temas     <- renderPlot(grafico_temas(filtradas()) + tema_grafico(modo()), bg = "transparent")

  output$t_personas <- renderTable(top_entidades(utils::head(filtradas(), 150), "Persona", 10), colnames = TRUE)
  output$t_instituciones <- renderTable(top_entidades(utils::head(filtradas(), 150), "Institución", 10), colnames = TRUE)

  output$t_tendencias <- renderDT({
    tt <- tendencias_etiquetas(noticias_all(), horas = 24)
    validate(need(nrow(tt) > 0, "Aún no hay suficientes notas con etiquetas para detectar tendencias."))
    names(tt) <- c("Palabra clave", "Notas (24 h)", "Notas (antes)", "Razón")
    datatable(tt, rownames = FALSE, options = list(dom = "t", pageLength = 10, language = DT_ES))
  })

  output$t_clusters <- renderDT({
    cl <- etiquetar_clusters(agrupar_noticias(modelo()), noticias_all())
    validate(need(!is.null(cl), "Se necesitan al menos 6 noticias para agrupar."))
    names(cl) <- c("Grupo", "Notas", "Palabras clave", "Ejemplo")
    datatable(cl, rownames = FALSE, options = list(dom = "t", pageLength = 10, language = DT_ES))
  })

  # ---- Cambios ------------------------------------------------------------------
  output$tabla_cambios <- renderDT({
    d <- cambios_all()
    validate(need(nrow(d) > 0, "Aún no se han detectado cambios."))
    tabla <- data.frame(
      Detección = substr(d$fecha_deteccion, 1, 16),
      Tipo = unname(ETIQUETA_CAMBIO[d$tipo_cambio]),
      Noticia = ifelse(is.na(d$url), "", sprintf('<a href="%s" target="_blank" rel="noopener">%s</a>', d$url, htmltools::htmlEscape(d$titulo))),
      Detalle = d$detalle, check.names = FALSE)
    datatable(tabla, escape = FALSE, rownames = FALSE, filter = "top", options = list(pageLength = 15, language = DT_ES))
  })
}
