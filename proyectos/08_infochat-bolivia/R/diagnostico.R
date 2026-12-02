# =============================================================================
# diagnostico.R - ¿Por qué tarda o falla el chat? Mide cada etapa y dice dónde está el problema.
# Uso (en la Consola de RStudio, con el proyecto abierto):
#   diagnosticar_chat()   # tiempos de búsqueda y del modelo
#   diagnosticar_llm()    # ¿se leyó el .Renviron? ¿la clave y el modelo sirven? (lista los modelos de Google)
# =============================================================================

# Nombres de modelos de Google que sirven para chat (generateContent), sin el prefijo "models/".
elegir_modelos_chat <- function(modelos) {
  if (is.null(modelos) || !length(modelos)) return(character())
  ok <- vapply(modelos, function(m) "generateContent" %in% unlist(m$supportedGenerationMethods), logical(1))
  nombres <- sub("^models/", "", vapply(modelos[ok], function(m) as.character(m$name), character(1)))
  sort(unique(nombres[grepl("gemini", nombres) & !grepl("image|tts|live|embedding|audio|robotics|computer-use|native", nombres)]))
}

# Pregunta a Google qué modelos puede usar TU clave. Devuelve un vector (o NULL, con el motivo en attr "error").
modelos_google_disponibles <- function(clave) {
  r <- tryCatch(
    httr2::request("https://generativelanguage.googleapis.com/v1beta/models") |>
      httr2::req_url_query(pageSize = 200) |>
      httr2::req_headers(`x-goog-api-key` = clave) |>
      httr2::req_timeout(20) |> httr2::req_error(is_error = function(resp) FALSE) |> httr2::req_perform(),
    error = function(e) e)
  if (inherits(r, "error")) return(structure(NULL, error = conditionMessage(r)))
  if (httr2::resp_status(r) >= 400)
    return(structure(NULL, error = paste0("HTTP ", httr2::resp_status(r), ": ", substr(httr2::resp_body_string(r), 1, 200))))
  elegir_modelos_chat(httr2::resp_body_json(r)$models)
}

diagnosticar_llm <- function(silencioso = FALSE) {
  say <- function(...) if (!silencioso) cat(..., "\n", sep = "")
  say("== Diagnóstico de la IA de ", APP_NOMBRE, " ==")
  env_ok <- nzchar(Sys.getenv("INFOCHAT_LLM"))
  say("1) ¿Se leyó el archivo .Renviron? ", if (env_ok) "sí" else
      "NO: INFOCHAT_LLM está vacío. Abre el proyecto con infochat-bolivia.Rproj, comprueba que el archivo se llame exactamente .Renviron (sin .txt) y reinicia R (Session > Restart R).")
  say("2) Proveedor: ", LLM_PROVEEDOR, " | Modelo: ", if (nzchar(LLM_MODELO)) LLM_MODELO else "(el predeterminado de ellmer)",
      " | Tiempo máximo: ", LLM_TIMEOUT_S, " s | Carpeta de trabajo: ", getwd())
  clave_var <- switch(LLM_PROVEEDOR, anthropic = "ANTHROPIC_API_KEY", openai = "OPENAI_API_KEY",
                      google = if (nzchar(Sys.getenv("GOOGLE_API_KEY"))) "GOOGLE_API_KEY" else "GEMINI_API_KEY", NA_character_)
  clave <- if (is.na(clave_var)) "" else Sys.getenv(clave_var)
  if (!is.na(clave_var))
    say("3) Clave (", clave_var, "): ", if (nzchar(clave)) paste0("presente (", nchar(clave), " caracteres, empieza con «", substr(clave, 1, 3), "»)") else "NO ENCONTRADA: revisa que la línea no tenga # al inicio ni espacios.")
  disponibles <- NULL
  if (identical(LLM_PROVEEDOR, "google") && nzchar(clave)) {
    disponibles <- modelos_google_disponibles(clave)
    if (is.null(disponibles)) say("4) No pude consultar los modelos de Google: ", attr(disponibles, "error"))
    else {
      say("4) Modelos de chat que tu clave puede usar: ", paste(disponibles, collapse = ", "))
      if (nzchar(LLM_MODELO) && !LLM_MODELO %in% disponibles)
        say("   >>> Tu INFOCHAT_MODELO (", LLM_MODELO, ") NO está en esa lista. Cámbialo por uno de ella (prefiere uno «flash») y reinicia R.")
    }
  }
  respondio <- NA
  if (llm_configurado()) {
    say("5) Probando el modelo con una pregunta mínima…")
    t0 <- Sys.time(); txt <- llm_responder("Responde solo con la palabra: listo")
    respondio <- !is.null(txt)
    say("   ", if (respondio) paste0("RESPONDIÓ: «", substr(trimws(txt), 1, 60), "»") else paste0("NO respondió. Motivo: ", ultimo_error_llm() %||% "desconocido"),
        " (", round(as.numeric(difftime(Sys.time(), t0, units = "secs")), 1), " s)")
  } else say("5) No hay IA configurada (falta el proveedor o la clave): el chat responde sin IA.")
  invisible(list(env_ok = env_ok, proveedor = LLM_PROVEEDOR, modelo = LLM_MODELO, disponibles = disponibles, respondio = respondio))
}
diagnosticar_chat <- function(silencioso = FALSE) {
  say <- function(...) if (!silencioso) cat(..., "\n", sep = "")
  say("== Diagnóstico del chat de ", APP_NOMBRE, " ==")
  con <- db_conectar(); n <- DBI::dbGetQuery(con, "SELECT COUNT(*) n FROM noticias")$n; DBI::dbDisconnect(con)
  say("Noticias guardadas: ", n, " | Modelo de búsqueda: ", if (is.null(cargar_modelo())) "NO (se reconstruye al actualizar)" else "sí",
      " | IA: ", if (llm_configurado()) paste0(LLM_PROVEEDOR, if (nzchar(LLM_MODELO)) paste0(" / ", LLM_MODELO)) else "no configurada (respuestas sin IA)")

  # 1) Búsqueda (la parte local): debe tardar menos de ~1 s
  preguntas <- c("¿Qué noticias son las más recientes?", "Busca noticias sobre inflación en Bolivia", "¿Cuáles son los temas más repetidos?")
  seg <- vapply(preguntas, function(q) as.numeric(system.time(try(preparar_respuesta(q), silent = TRUE))[["elapsed"]]), numeric(1))
  busqueda <- data.frame(pregunta = preguntas, segundos = round(seg, 2), row.names = NULL)
  if (!silencioso) print(busqueda, row.names = FALSE)

  # 2) Modelo de lenguaje (lo que suele tardar): una pregunta mínima
  modelo <- list(configurado = llm_configurado(), segundos = NA_real_, respondio = NA)
  if (modelo$configurado) {
    say("Probando el modelo con una pregunta mínima (máx. ", LLM_TIMEOUT_S, " s)…")
    t0 <- Sys.time(); txt <- tryCatch(llm_responder("Responde solo con la palabra: listo"), error = function(e) NULL)
    modelo$segundos <- round(as.numeric(difftime(Sys.time(), t0, units = "secs")), 1); modelo$respondio <- !is.null(txt)
    say("Modelo: ", if (isTRUE(modelo$respondio)) "respondió" else "NO respondió (clave, red o servidor)", " en ", modelo$segundos, " s")
  }

  veredicto <- if (max(seg) > 2) {
    "La BÚSQUEDA local es lenta (> 2 s): cierra otros programas, reduce RETENCION de datos o avisa para revisar."
  } else if (!modelo$configurado) {
    "Todo local va rápido. No hay IA configurada: las respuestas son inmediatas pero sin redacción (ver README, paso 6)."
  } else if (!isTRUE(modelo$respondio)) {
    paste0("El modelo de IA no responde (", ultimo_error_llm() %||% "motivo desconocido", "). Ejecuta diagnosticar_llm() para revisar la clave y el modelo.")
  } else if (modelo$segundos > 8) {
    "El cuello de botella es el MODELO de IA. Usa uno más pequeño/rápido (README, «Si el chat tarda») o baja LLM_TIMEOUT_S."
  } else "Todo está rápido."
  say("\nVeredicto: ", veredicto)
  invisible(list(busqueda = busqueda, modelo = modelo, veredicto = veredicto))
}
