# =============================================================================
# scripts/v11_1_indice_estatico.R
# v11.1 — Corrección de la v11: índice del Word con la lista de secciones ya escrita
# =============================================================================
# Problema de la v11: el índice del Word es un campo que solo se llena al actualizarlo
# en Word; en cualquier otro visor (vista previa, celular, LibreOffice) salía vacío.
# Corrección: informe_final.Rmd ahora escribe dentro del campo la lista de secciones
# (leída de los propios títulos del Rmd, sin números de página). Word sigue
# actualizándolo al abrir, con páginas.
# La v11 no se toca (su .Rmd y su script quedan como estaban); esta versión guarda su
# propia copia de informe_final.Rmd.
# Qué hace: 1) regenera informe_final.docx/.html, 2) repite las comprobaciones de la v11
# (errores de R, estructura pedida, código completo en el Anexo F, índice con entradas),
# 3) registra la v11.1 y vuelve a generar el informe para que la incluya.
# Requiere v11 ya ejecutada.
# =============================================================================

source(here::here("R", "00_config.R"),       encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),  encoding = "UTF-8")
source(here::here("R", "utils_dashboard.R"), encoding = "UTF-8")
for (p in c("rmarkdown", "knitr")) if (!requireNamespace(p, quietly = TRUE)) stop("Falta el paquete '", p, "'.")
if (!rmarkdown::pandoc_available()) stop("No se encontró pandoc.")
stopifnot(version_registrada("v11"))

RUTA_INFORME <- here::here("informe")
RMD          <- file.path(RUTA_INFORME, "informe_final.Rmd")
stopifnot(file.exists(RMD))

generar_informe <- function() {
  salidas <- c(word_document = "informe_final.docx", html_document = "informe_final.html")
  tmp <- tempfile("informe_final_"); dir.create(tmp)
  for (formato in names(salidas)) {
    rmarkdown::render(RMD, output_format = formato, output_file = salidas[[formato]], output_dir = RUTA_INFORME,
                      intermediates_dir = tmp, knit_root_dir = RUTA_INFORME, envir = new.env(), quiet = TRUE)
  }
  file.path(RUTA_INFORME, salidas)
}
archivos <- generar_informe()

# ---- Comprobaciones (las de la v11 más la del índice) ------------------------
leer_xml <- function(ruta) {
  d <- tempfile("docx_"); dir.create(d); utils::unzip(ruta, exdir = d)
  paste(readLines(file.path(d, "word", "document.xml"), warn = FALSE, encoding = "UTF-8"), collapse = "")
}
xml_word <- leer_xml(archivos[1]); txt_word <- gsub("<[^>]+>", " ", xml_word)
html_raw <- paste(readLines(archivos[2], warn = FALSE, encoding = "UTF-8"), collapse = " ")
txt_html <- gsub("<[^>]+>", " ", html_raw)
buscar <- function(txt, patron) lengths(regmatches(txt, gregexpr(patron, txt, perl = TRUE)))
quitar_anexo <- function(x) sub("Anexo F\\. Código fuente completo.*$", "", x)
problemas_informe <- c(errores_r_word = buscar(quitar_anexo(txt_word), "## Error|Error in |Error:"),
                       errores_r_html = buscar(quitar_anexo(txt_html), "## Error|Error in |Error:"),
                       codigo_sin_evaluar = buscar(quitar_anexo(txt_word), "`r "),
                       valores_NA_texto = buscar(quitar_anexo(txt_word), "\\bNaN\\b|\\bNA %"))
print(problemas_informe)
if (any(problemas_informe > 0)) stop("El informe tiene errores; no se registra v11.1.")

ESTRUCTURA <- c("Resumen ejecutivo", "Introducción", "Planteamiento del problema", "Justificación del proyecto", "Objetivo general",
  "Objetivos específicos", "Preguntas de investigación", "Alcance del proyecto", "Limitaciones", "Antecedentes y trabajos relacionados",
  "Marco teórico", "Definición de anomalía", "Tipos de anomalías: puntuales, contextuales y colectivas",
  "Revisión de técnicas de detección de anomalías", "Descripción del dominio o contexto del problema", "Descripción del conjunto de datos",
  "Fuentes de datos", "Diccionario de variables", "Recolección y extracción de datos", "Limpieza y preprocesamiento de datos",
  "Tratamiento de valores faltantes y atípicos", "Normalización o estandarización de variables", "Análisis exploratorio de datos (EDA)",
  "Selección de variables relevantes", "Ingeniería de características", "Definición de la variable objetivo o criterio de anomalía",
  "Metodología de detección de anomalías", "Métodos estadísticos utilizados", "Métodos basados en distancia o densidad",
  "Métodos basados en agrupamiento", "Métodos basados en aprendizaje automático", "Métodos basados en series temporales",
  "Selección del algoritmo o modelo", "Parámetros y configuración del modelo", "Entrenamiento del modelo", "Validación y evaluación del modelo",
  "Métricas de evaluación", "Matriz de confusión", "Precisión, exhaustividad y F1-score", "Curva ROC y AUC", "Resultados",
  "Visualizaciones de anomalías detectadas", "Interpretación de resultados", "Discusión de hallazgos",
  "Análisis de falsos positivos y falsos negativos", "Comparación de modelos o métodos", "Conclusiones", "Recomendaciones",
  "Propuestas de implementación", "Trabajo futuro", "Referencias bibliográficas", "Anexos")
encabezados <- regmatches(html_raw, gregexpr("<h[1-3][ >].*?</h[1-3]>", html_raw, perl = TRUE))[[1]]
encabezados <- gsub("\\s+", " ", trimws(gsub("^[0-9.]+\\s*", "", trimws(gsub("<[^>]+>", " ", encabezados)))))
pos <- vapply(ESTRUCTURA, function(h) { i <- which(encabezados == h); if (length(i)) i[1] else NA_integer_ }, integer(1))
if (anyNA(pos) || is.unsorted(pos)) stop("La estructura del informe no coincide con la pedida: ", paste(ESTRUCTURA[is.na(pos)], collapse = ", "))

archivos_codigo <- c(list.files(here::here("R"), pattern = "\\.R$", full.names = TRUE), list.files(here::here("scripts"), pattern = "\\.R$", full.names = TRUE),
                     here::here("dashboard", "app.R"), here::here("ejecutar_dashboard.R"), file.path(RUTA_INFORME, "crear_plantilla_final.py"))
n_lineas_esperadas <- sum(vapply(archivos_codigo, function(f) length(readLines(f, warn = FALSE, encoding = "UTF-8")), integer(1)))
m <- regmatches(txt_html, regexpr("reproduce [0-9.]+ líneas de código", txt_html))
n_lineas_anexo <- as.integer(gsub("\\.", "", sub("reproduce ([0-9.]+) líneas.*", "\\1", m)))
stopifnot(length(n_lineas_anexo) == 1, n_lineas_anexo == n_lineas_esperadas)

# El índice ya trae la lista de secciones: se cuentan las entradas escritas dentro del campo TOC
campo <- regmatches(xml_word, regexpr("TOC \\\\o.*?fldCharType=\"end\"", xml_word))
n_entradas_indice <- lengths(regmatches(campo, gregexpr("<w:p>", campo)))
message("Entradas escritas en el índice: ", n_entradas_indice, "; código en el Anexo F: ", n_lineas_anexo, " líneas")
stopifnot(length(campo) == 1, n_entradas_indice >= length(ESTRUCTURA) - 1, grepl("Resumen ejecutivo", campo), grepl("Anexo F", campo))

n_figuras <- lengths(regmatches(xml_word, gregexpr("<w:drawing>", xml_word)))
n_tablas  <- lengths(regmatches(xml_word, gregexpr("<w:tbl>", xml_word)))
tam_docx_mb <- round(file.size(archivos[1]) / 1e6, 2)

# ---- Copia inmutable y registro ----------------------------------------------
destino <- file.path(RUTAS$versiones, "v11.1_informe_final.Rmd")
if (!file.exists(destino)) { file.copy(RMD, destino, overwrite = FALSE); Sys.chmod(destino, mode = "0444") }
stopifnot(identical(unname(tools::md5sum(destino)), unname(tools::md5sum(RMD))))

if (!version_registrada("v11.1")) {
  registrar_version(
    version  = "v11.1",
    titulo   = "Corrección de v11: índice del Word con la lista de secciones escrita",
    script   = "scripts/v11_1_indice_estatico.R",
    objetivo = "Evitar que el índice del informe final salga vacío cuando el Word se abre en un visor que no actualiza campos.",
    cambios  = c(
      "Modificado: informe/informe_final.Rmd (el campo de índice ahora trae la lista de secciones, leída de los títulos del propio Rmd; se añadió v11.1 a la tabla de versiones y el script de esta versión al Anexo F)",
      "Añadido: scripts/v11_1_indice_estatico.R y bitacora/versiones/v11.1_informe_final.Rmd (copia inmutable con md5 en los parámetros)",
      "Regenerados: informe/informe_final.docx y .html",
      "Sin cambios: v11 (su script y su .Rmd siguen guardados tal como se registraron)"
    ),
    decisiones = c(
      "La v11 no se modificó: corregir una versión registrada se hace con una versión nueva (v11.1).",
      "El índice trae la lista de secciones sin números de página; el campo sigue marcado para actualizarse al abrir en Word, que lo reemplaza por el índice con páginas.",
      "Las entradas se leen de los títulos del propio informe_final.Rmd, así no pueden quedar desfasadas respecto al documento."
    ),
    parametros = list(semilla = SEMILLA, informe_rmd_md5 = unname(tools::md5sum(RMD))),
    resultados = list(entradas_indice = n_entradas_indice, secciones_pedidas_presentes = sum(!is.na(pos)), figuras_en_word = n_figuras,
                      tablas_en_word = n_tablas, lineas_codigo_anexo = n_lineas_anexo, tamano_docx_mb = tam_docx_mb,
                      errores_r_en_informe = unname(problemas_informe["errores_r_word"] + problemas_informe["errores_r_html"])),
    problemas = c(
      "El índice con números de página solo aparece al actualizar el campo en Word; el de respaldo no los trae.",
      "00_ejecutar_todo.R no incluye la v11 ni la v11.1 (para no romper las copias inmutables de la v10)."
    ),
    siguiente = "Proyecto completo. Pendiente de quien lo entrega: completar materia, docente y fuente de los datos, verificar las referencias y confirmar el significado de 55 en megas."
  )
} else message("La versión v11.1 ya estaba registrada: se omite el registro.")

invisible(generar_informe())
sincronizar_bitacora_dashboard()
invisible(verificar_bitacora())
message("Informe final regenerado: informe/informe_final.docx y .html.")
