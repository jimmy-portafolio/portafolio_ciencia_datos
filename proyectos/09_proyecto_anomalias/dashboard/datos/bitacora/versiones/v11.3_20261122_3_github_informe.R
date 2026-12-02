# =============================================================================
# scripts/v11_3_github_informe.R
# v11.3 — Anexo G del informe con el repositorio de GitHub
# =============================================================================
# Qué hace: 1) regenera informe_final.docx/.html, que ahora trae el Anexo G (repositorio de GitHub: dirección,
#              cómo descargar el código, cómo subir el proyecto y qué revisar antes de publicarlo);
#           2) repite las comprobaciones de las versiones anteriores, registra la v11.3 y vuelve a generar el informe.
# Además se añadió .gitignore y una sección de GitHub en el README.
# La dirección real del repositorio no se conoce: queda como [Completar: ...] en el parámetro `repositorio` del
# encabezado de informe_final.Rmd (hay que escribirla y volver a generar el informe).
# La v11, v11.1 y v11.2 no se tocan: esta versión guarda su propia copia de informe_final.Rmd.
# Requiere v11, v11.1 y v11.2 ya ejecutadas.
# =============================================================================

source(here::here("R", "00_config.R"),       encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),  encoding = "UTF-8")
source(here::here("R", "utils_dashboard.R"), encoding = "UTF-8")
for (p in c("rmarkdown", "knitr")) if (!requireNamespace(p, quietly = TRUE)) stop("Falta el paquete '", p, "'.")
if (!rmarkdown::pandoc_available()) stop("No se encontró pandoc.")
stopifnot(version_registrada("v11"), version_registrada("v11.1"), version_registrada("v11.2"))

RUTA_INFORME <- here::here("informe")
RMD          <- file.path(RUTA_INFORME, "informe_final.Rmd")
stopifnot(file.exists(RMD))

# ---- 2. Informe ---------------------------------------------------------------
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
# Se corta en la ÚLTIMA aparición del título del Anexo F (la primera está en el índice, y cortaría el informe en la página 2)
quitar_anexo <- function(x) sub("^(.*)Anexo F\\. Código fuente completo.*$", "\\1", x)
problemas_informe <- c(errores_r_word = buscar(quitar_anexo(txt_word), "## Error|Error in |Error:"),
                       errores_r_html = buscar(quitar_anexo(txt_html), "## Error|Error in |Error:"),
                       codigo_sin_evaluar = buscar(quitar_anexo(txt_word), "`r "),
                       valores_NA_texto = buscar(quitar_anexo(txt_word), "\\bNaN\\b|\\bNA %"))
print(problemas_informe)
if (any(problemas_informe > 0)) stop("El informe tiene errores; no se registra v11.3.")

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

archivos_codigo <- c(list.files(here::here("R"), pattern = "\\.R$", full.names = TRUE), list.files(here::here("scripts"), pattern = "\\.(R|py)$", full.names = TRUE),
                     here::here("dashboard", "app.R"), here::here("ejecutar_dashboard.R"), file.path(RUTA_INFORME, "crear_plantilla_final.py"))
n_lineas_esperadas <- sum(vapply(archivos_codigo, function(f) length(readLines(f, warn = FALSE, encoding = "UTF-8")), integer(1)))
m <- regmatches(txt_html, regexpr("reproduce [0-9.]+ líneas de código", txt_html))
n_lineas_anexo <- as.integer(gsub("\\.", "", sub("reproduce ([0-9.]+) líneas.*", "\\1", m)))
stopifnot(length(n_lineas_anexo) == 1, n_lineas_anexo == n_lineas_esperadas)

# El índice ya trae la lista de secciones: se cuentan las entradas escritas dentro del campo TOC
campo <- regmatches(xml_word, regexpr("TOC \\\\o.*?fldCharType=\"end\"", xml_word))
n_entradas_indice <- lengths(regmatches(campo, gregexpr("<w:p>", campo)))
message("Entradas escritas en el índice: ", n_entradas_indice, "; código en el Anexo F: ", n_lineas_anexo, " líneas")
stopifnot(grepl("Anexo G. Repositorio del código en GitHub", quitar_anexo(txt_word), fixed = TRUE) || grepl("Anexo G. Repositorio del código en GitHub", txt_word, fixed = TRUE),
          grepl("git clone", txt_word, fixed = TRUE), grepl("git push", txt_word, fixed = TRUE))
n_repo_pendiente <- lengths(regmatches(txt_word, gregexpr("Completar: URL del repositorio", txt_word)))
stopifnot(length(campo) == 1, n_entradas_indice >= length(ESTRUCTURA) - 1, grepl("Resumen ejecutivo", campo), grepl("Anexo F", campo))

n_figuras <- lengths(regmatches(xml_word, gregexpr("<w:drawing>", xml_word)))
n_tablas  <- lengths(regmatches(xml_word, gregexpr("<w:tbl>", xml_word)))
tam_docx_mb <- round(file.size(archivos[1]) / 1e6, 2)

# ---- Copia inmutable y registro ----------------------------------------------
destino <- file.path(RUTAS$versiones, "v11.3_informe_final.Rmd")
if (!file.exists(destino)) { file.copy(RMD, destino, overwrite = FALSE); Sys.chmod(destino, mode = "0444") }
stopifnot(identical(unname(tools::md5sum(destino)), unname(tools::md5sum(RMD))))

if (!version_registrada("v11.3")) {
  registrar_version(
    version  = "v11.3",
    titulo   = "Anexo G del informe: repositorio de GitHub",
    script   = "scripts/v11_3_github_informe.R",
    objetivo = "Agregar al informe final un apartado de GitHub para que el código del proyecto se pueda obtener de un repositorio, con las instrucciones para descargarlo y para subirlo.",
    cambios  = c(
      "Modificado: informe/informe_final.Rmd (parámetro `repositorio`, nuevo Anexo G, referencias al repositorio en el resumen, la introducción de los anexos y las propuestas de implementación)",
      "Añadido: .gitignore (excluye temporales de RStudio, .zip y cachés) y la sección «Subir el proyecto a GitHub» en README.md",
      "Añadido: scripts/v11_3_github_informe.R y bitacora/versiones/v11.3_informe_final.Rmd (copia inmutable con md5 en los parámetros)",
      "Regenerados: informe/informe_final.docx y .html",
      "Sin cambios: v11, v11.1 y v11.2 (sus scripts y .Rmd siguen guardados tal como se registraron)"
    ),
    decisiones = c(
      "La dirección del repositorio queda como [Completar: ...] en el parámetro `repositorio`, porque no existe un repositorio ni hay una cuenta de GitHub vinculada a la sesión; no se inventa una dirección.",
      "El anexo explica con comandos Git cómo crear y subir el repositorio, y advierte que GitHub pide un token de acceso personal o GitHub Desktop, no la contraseña de la cuenta.",
      "Se advierte que el repositorio incluye data/raw/dataset_limpio.csv y que, al no documentarse el origen de los datos, hay que confirmar que se pueden publicar (o usar un repositorio privado).",
      "Se mantiene la letra F para el código y se añade la G, para no cambiar las referencias al Anexo F ya usadas en el informe y en las comprobaciones."
    ),
    parametros = list(semilla = SEMILLA, informe_rmd_md5 = unname(tools::md5sum(RMD)), readme_md5 = unname(tools::md5sum(here::here("README.md"))),
                      gitignore_md5 = unname(tools::md5sum(here::here(".gitignore")))),
    resultados = list(figuras_en_word = n_figuras, tablas_en_word = n_tablas, lineas_codigo_anexo = n_lineas_anexo, tamano_docx_mb = tam_docx_mb,
                      secciones_pedidas_presentes = sum(!is.na(pos)), direccion_repositorio_pendiente = n_repo_pendiente > 0,
                      errores_r_en_informe = unname(problemas_informe["errores_r_word"] + problemas_informe["errores_r_html"])),
    problemas = c(
      "No se creó el repositorio: la sesión no tiene una cuenta de GitHub vinculada. Hay que crearlo, subir el proyecto con los pasos del Anexo G y escribir su dirección en el parámetro `repositorio` de informe_final.Rmd (y volver a generar el informe).",
      "Falta confirmar si el dataset se puede publicar.",
      "Los comandos de Git del anexo no se probaron contra GitHub."
    ),
    siguiente = "Proyecto completo. Pendiente de quien lo entrega: crear el repositorio y poner su dirección en el informe, completar materia, docente y fuente de los datos, y verificar las referencias."
  )
} else message("La versión v11.3 ya estaba registrada: se omite el registro.")

invisible(generar_informe())
sincronizar_bitacora_dashboard()
invisible(verificar_bitacora())
message("Informe final con Anexo G regenerado: informe/informe_final.docx y .html.")
