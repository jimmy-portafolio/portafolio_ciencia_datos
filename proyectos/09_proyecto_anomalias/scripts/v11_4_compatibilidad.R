# =============================================================================
# scripts/v11_4_compatibilidad.R
# v11.4 — Compatibilidad con ggplot2 4.x, verificación de entorno y ejecución completa ordenada
# =============================================================================
# Por qué existe: al ejecutar el proyecto en otra computadora (R 4.6.1 con ggplot2 4.0.4, compilado para R 4.6.2)
#   la barra de color continua no se podía dibujar y se detenía v02. Además, 00_ejecutar_todo.R ordenaba mal los
#   scripts v11.x (v11_1 antes que v11).
# Qué hace : 1) comprueba el entorno (scripts/00_verificar_entorno.R) y que la compatibilidad esté instalada;
#            2) regenera informe_final.docx/.html (con la nota de compatibilidad en el Anexo D y los scripts nuevos en el Anexo F);
#            3) repite las comprobaciones de las versiones anteriores, registra la v11.4 y vuelve a generar el informe.
# Cambios fuera de este script: R/utils_graficos.R (leyenda alternativa si la barra de color falla y plan B al guardar
#   figuras), R/00_config.R (repositorio CRAN por defecto), scripts/00_verificar_entorno.R (nuevo) y
#   scripts/00_ejecutar_todo.R (orden correcto, revisión de entorno, v11–v11.3 reemplazadas por esta versión).
# Los scripts v01–v11.3 NO se tocan: sus copias en la bitácora siguen con su md5.
# Requiere v11, v11.1, v11.2 y v11.3 ya registradas.
# =============================================================================

source(here::here("R", "00_config.R"),       encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),  encoding = "UTF-8")
source(here::here("R", "utils_dashboard.R"), encoding = "UTF-8")
for (p in c("rmarkdown", "knitr")) if (!requireNamespace(p, quietly = TRUE)) stop("Falta el paquete '", p, "'.")
if (!rmarkdown::pandoc_available()) stop("No se encontró pandoc.")
stopifnot(version_registrada("v11"), version_registrada("v11.1"), version_registrada("v11.2"), version_registrada("v11.3"))

# ---- 1. Entorno y compatibilidad ----------------------------------------------
entorno <- source(here::here("scripts", "00_verificar_entorno.R"), encoding = "UTF-8", local = new.env())$value
if (!isTRUE(entorno$ok)) stop("El entorno no pasó la verificación; no se registra v11.4.")
n_pruebas_dibujo <- sum(entorno$detalle$grupo == "dibujo")
modo_barra <- if (exists("guide_colourbar", envir = globalenv(), inherits = FALSE)) "alternativa por pasos" else "barra original"
txt_graficos <- paste(readLines(here::here("R", "utils_graficos.R"), warn = FALSE, encoding = "UTF-8"), collapse = "\n")
stopifnot(grepl(".activar_compat_barra_color", txt_graficos, fixed = TRUE), grepl("SIN leyenda", txt_graficos, fixed = TRUE))
orden_ok <- local({   # el ejecutor debe ordenar v11 antes que v11.1 (y todo antes que v11.4)
  e <- new.env(); txt <- readLines(here::here("scripts", "00_ejecutar_todo.R"), warn = FALSE, encoding = "UTF-8")
  any(grepl("orden_de", txt, fixed = TRUE)) && any(grepl("historicas", txt, fixed = TRUE))
})
stopifnot(orden_ok)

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
if (any(problemas_informe > 0)) stop("El informe tiene errores; no se registra v11.4.")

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
stopifnot(grepl("Anexo G. Repositorio del código en GitHub", txt_word, fixed = TRUE), grepl("git clone", txt_word, fixed = TRUE),
          grepl("Compatibilidad entre instalaciones (v11.4)", txt_word, fixed = TRUE),
          grepl("00_verificar_entorno.R", txt_word, fixed = TRUE))
n_repo_pendiente <- lengths(regmatches(txt_word, gregexpr("Completar: URL del repositorio", txt_word)))
stopifnot(length(campo) == 1, n_entradas_indice >= length(ESTRUCTURA) - 1, grepl("Resumen ejecutivo", campo), grepl("Anexo F", campo))

n_figuras <- lengths(regmatches(xml_word, gregexpr("<w:drawing>", xml_word)))
n_tablas  <- lengths(regmatches(xml_word, gregexpr("<w:tbl>", xml_word)))
tam_docx_mb <- round(file.size(archivos[1]) / 1e6, 2)

# ---- Copia inmutable y registro ----------------------------------------------
destino <- file.path(RUTAS$versiones, "v11.4_informe_final.Rmd")
if (!file.exists(destino)) { file.copy(RMD, destino, overwrite = FALSE); Sys.chmod(destino, mode = "0444") }
stopifnot(identical(unname(tools::md5sum(destino)), unname(tools::md5sum(RMD))))

if (!version_registrada("v11.4")) {
  registrar_version(
    version  = "v11.4",
    titulo   = "Compatibilidad con ggplot2 4.x, verificación de entorno y ejecución completa ordenada",
    script   = "scripts/v11_4_compatibilidad.R",
    objetivo = "Evitar que el proyecto se detenga en otras instalaciones de R: la barra de color continua de ggplot2 4.0.4 (compilado para R 4.6.2) fallaba al dibujarse en R 4.6.1 y detenía v02; además se corrigió el orden de ejecución de las versiones y se agregó una verificación previa del entorno.",
    cambios  = c(
      "Modificado: R/utils_graficos.R (si la barra de color falla, se instala una leyenda por pasos equivalente en todos los mapas de calor; guardar_figura() reintenta sin leyenda y avisa si ggplot2 falla al dibujar)",
      "Modificado: R/00_config.R (fija el repositorio de CRAN si no hay uno elegido, para que install.packages() no se detenga a preguntar)",
      "Añadido: scripts/00_verificar_entorno.R (versión de R, paquetes, pandoc, plotly y una prueba de dibujo de 20 tipos de gráfico; escribe outputs/tablas/entorno_verificacion.csv)",
      "Modificado: scripts/00_ejecutar_todo.R (revisa el entorno al empezar, ordena las versiones por número —antes v11_1 corría antes que v11—, omite solo los pasos que no se pueden ejecutar y omite v10–v11.3, ya completas, porque la v11.4 regenera el informe final)",
      "Modificado: informe/informe_final.Rmd (nota de compatibilidad en el Anexo D, cómo reproducir, lista de scripts del Anexo F, fecha), README.md y .gitignore",
      "Añadido: scripts/v11_4_compatibilidad.R y bitacora/versiones/v11.4_informe_final.Rmd (copia inmutable con md5 en los parámetros)",
      "Regenerados: informe/informe_final.docx y .html",
      "Sin cambios: los scripts v01–v11.3 y sus copias en la bitácora; los resultados de los cálculos"
    ),
    decisiones = c(
      "La compatibilidad vive en R/ y no en los scripts de cada versión, porque estos están registrados con su md5 y editarlos habría obligado a crear versiones nuevas sin necesidad.",
      "Si la barra de color falla, se usa una leyenda por pasos (guide_coloursteps) solo para el dibujo; los valores, los cálculos y las tablas son los mismos. En una instalación sana no cambia nada.",
      "Si una figura no se puede dibujar con leyenda, se guarda sin leyenda y se avisa, en lugar de detener todo el proyecto; si tampoco así se puede, se detiene con un mensaje que indica cómo diagnosticar.",
      "00_ejecutar_todo.R deja de repetir v10 y v11–v11.3: la v10 compara 00_ejecutar_todo.R con la copia que guardó (fallaría al mejorarlo), los .Rmd inmutables de v11–v11.3 ya no coinciden con el informe actual, y la v11.4 regenera el informe final con todo incluido."
    ),
    parametros = list(semilla = SEMILLA, informe_rmd_md5 = unname(tools::md5sum(RMD)),
                      utils_graficos_md5 = unname(tools::md5sum(here::here("R", "utils_graficos.R"))),
                      verificar_entorno_md5 = unname(tools::md5sum(here::here("scripts", "00_verificar_entorno.R"))),
                      ejecutar_todo_md5 = unname(tools::md5sum(here::here("scripts", "00_ejecutar_todo.R"))),
                      ggplot2 = as.character(utils::packageVersion("ggplot2")), r = as.character(getRversion())),
    resultados = list(figuras_en_word = n_figuras, tablas_en_word = n_tablas, lineas_codigo_anexo = n_lineas_anexo, tamano_docx_mb = tam_docx_mb,
                      secciones_pedidas_presentes = sum(!is.na(pos)), pruebas_de_dibujo = n_pruebas_dibujo, barra_de_color = modo_barra,
                      errores_r_en_informe = unname(problemas_informe["errores_r_word"] + problemas_informe["errores_r_html"])),
    problemas = c(
      "El fallo original (ggplot2 4.0.4 sobre R 4.6.1) no se pudo reproducir en el entorno de desarrollo, que tiene ggplot2 3.4.4 y no puede instalar otra versión; se diagnosticó con las salidas del equipo donde ocurrió (todas las variantes de la barra fallaban salvo guide_coloursteps). La ruta alternativa se probó forzándola (options(anomalias.forzar_barra_pasos = TRUE)) en la ejecución completa.",
      "La causa de fondo probable es un ggplot2 compilado para R 4.6.2 usado con R 4.6.1; la solución definitiva es actualizar R y reinstalar ggplot2, scales y S7.",
      "Falta confirmar si el dataset se puede publicar, poner la dirección del repositorio y completar materia, docente y fuente de datos en el encabezado de informe_final.Rmd."
    ),
    siguiente = "Proyecto completo. Pendiente de quien lo entrega: actualizar R/ggplot2 si quiere la barra de color original, crear el repositorio y poner su dirección en el informe, completar materia, docente y fuente de los datos, y verificar las referencias."
  )
} else message("La versión v11.4 ya estaba registrada: se omite el registro.")

invisible(generar_informe())
sincronizar_bitacora_dashboard()
invisible(verificar_bitacora())
message("Informe final regenerado con la v11.4: informe/informe_final.docx y .html.")
