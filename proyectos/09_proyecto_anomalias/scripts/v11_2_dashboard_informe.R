# =============================================================================
# scripts/v11_2_dashboard_informe.R
# v11.2 — Capturas de pantalla del dashboard dentro del informe final
# =============================================================================
# Qué hace: 1) (opcional) toma capturas de seis pestañas del dashboard con Playwright
#              (scripts/v11_2_capturas_dashboard.py) y las guarda en outputs/figuras/v11_2_dashboard_*.png;
#           2) regenera informe_final.docx/.html, que ahora trae esas capturas en la sección
#              «Dashboard interactivo» (dentro de Resultados);
#           3) repite las comprobaciones de la v11 y v11.1, registra la v11.2 y vuelve a generar el informe.
# Las capturas solo se toman si se define V11_2_CAPTURAR=si (necesita python con playwright, Chrome y
# Linux o macOS); si no, se usan los PNG ya guardados.
# La v11 y la v11.1 no se tocan: esta versión guarda su propia copia de informe_final.Rmd.
# Requiere v11 y v11.1 ya ejecutadas.
# =============================================================================

source(here::here("R", "00_config.R"),       encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),  encoding = "UTF-8")
source(here::here("R", "utils_dashboard.R"), encoding = "UTF-8")
for (p in c("rmarkdown", "knitr")) if (!requireNamespace(p, quietly = TRUE)) stop("Falta el paquete '", p, "'.")
if (!rmarkdown::pandoc_available()) stop("No se encontró pandoc.")
stopifnot(version_registrada("v11"), version_registrada("v11.1"))

RUTA_INFORME <- here::here("informe")
RMD          <- file.path(RUTA_INFORME, "informe_final.Rmd")
stopifnot(file.exists(RMD))

# ---- 1. Capturas del dashboard ------------------------------------------------
NOMBRES_CAPTURAS <- c("resumen", "mahalanobis", "contextuales", "consenso", "validacion", "bitacora")
png_capturas <- file.path(RUTAS$figuras, paste0("v11_2_dashboard_", NOMBRES_CAPTURAS, ".png"))
if (identical(Sys.getenv("V11_2_CAPTURAR"), "si")) {
  puerto <- 8765
  pid <- system(sprintf("Rscript -e 'shiny::runApp(\"%s\", port=%d, launch.browser=FALSE)' > /dev/null 2>&1 & echo $!",
                        here::here("dashboard"), puerto), intern = TRUE)
  on.exit(try(system(paste("kill", pid), ignore.stdout = TRUE, ignore.stderr = TRUE), silent = TRUE), add = TRUE)
  Sys.sleep(12)
  st <- system2("python3", c(here::here("scripts", "v11_2_capturas_dashboard.py"), sprintf("http://127.0.0.1:%d", puerto), RUTAS$figuras))
  if (st != 0) stop("No se pudieron tomar las capturas del dashboard (¿playwright y Chrome instalados?).")
  try(system(paste("kill", pid), ignore.stdout = TRUE, ignore.stderr = TRUE), silent = TRUE)
}
stopifnot(all(file.exists(png_capturas)))
message("Capturas del dashboard: ", sum(file.exists(png_capturas)), " de ", length(NOMBRES_CAPTURAS))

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
if (any(problemas_informe > 0)) stop("El informe tiene errores; no se registra v11.2.")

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
n_capturas_en_informe <- lengths(regmatches(txt_word, gregexpr("Dashboard: pestaña", quitar_anexo(txt_word))))
stopifnot(n_capturas_en_informe == length(NOMBRES_CAPTURAS))
stopifnot(length(campo) == 1, n_entradas_indice >= length(ESTRUCTURA) - 1, grepl("Resumen ejecutivo", campo), grepl("Anexo F", campo))

n_figuras <- lengths(regmatches(xml_word, gregexpr("<w:drawing>", xml_word)))
n_tablas  <- lengths(regmatches(xml_word, gregexpr("<w:tbl>", xml_word)))
tam_docx_mb <- round(file.size(archivos[1]) / 1e6, 2)

# ---- Copia inmutable y registro ----------------------------------------------
destino <- file.path(RUTAS$versiones, "v11.2_informe_final.Rmd")
if (!file.exists(destino)) { file.copy(RMD, destino, overwrite = FALSE); Sys.chmod(destino, mode = "0444") }
stopifnot(identical(unname(tools::md5sum(destino)), unname(tools::md5sum(RMD))))

if (!version_registrada("v11.2")) {
  registrar_version(
    version  = "v11.2",
    titulo   = "Capturas de pantalla del dashboard en el informe final",
    script   = "scripts/v11_2_dashboard_informe.R",
    objetivo = "Mostrar en el informe final el dashboard del proyecto con capturas de seis de sus pestañas, en la sección de resultados.",
    cambios  = c(
      "Añadido: scripts/v11_2_capturas_dashboard.py (Playwright) y las capturas outputs/figuras/v11_2_dashboard_*.png (resumen, mahalanobis, contextuales, consenso, validacion, bitacora)",
      "Modificado: informe/informe_final.Rmd (nueva subsección «Dashboard interactivo» dentro de Resultados, con 6 figuras; los dos scripts nuevos se añadieron al Anexo F)",
      "Añadido: scripts/v11_2_dashboard_informe.R y bitacora/versiones/v11.2_informe_final.Rmd (copia inmutable con md5 en los parámetros)",
      "Regenerados: informe/informe_final.docx y .html",
      "Sin cambios: v11 y v11.1 (sus scripts y .Rmd siguen guardados tal como se registraron)"
    ),
    decisiones = c(
      "Las capturas se toman con la configuración inicial del dashboard (umbrales por defecto), para que coincidan con las cifras del informe.",
      "Se capturan seis pestañas (Resumen, Mahalanobis, Contextuales y colectivas, Consenso, Validación y Bitácora); las demás se pueden explorar en el dashboard.",
      "La v11 y la v11.1 no se modificaron: agregar capturas es un cambio nuevo, y se registra como versión nueva."
    ),
    parametros = list(semilla = SEMILLA, informe_rmd_md5 = unname(tools::md5sum(RMD)), ventana = "1400x900", pestanas = paste(NOMBRES_CAPTURAS, collapse = ", ")),
    resultados = list(capturas = length(png_capturas), capturas_en_word = n_capturas_en_informe, figuras_en_word = n_figuras, tablas_en_word = n_tablas,
                      lineas_codigo_anexo = n_lineas_anexo, tamano_docx_mb = tam_docx_mb, secciones_pedidas_presentes = sum(!is.na(pos)),
                      errores_r_en_informe = unname(problemas_informe["errores_r_word"] + problemas_informe["errores_r_html"])),
    problemas = c(
      "Error detectado en la v11 y la v11.1: la comprobación de errores de R cortaba el texto en la primera aparición de «Anexo F» (que desde la v11.1 está en el índice), así que revisaba solo las 2 primeras páginas. Se corrigió aquí (se corta en la última aparición) y se volvió a revisar el informe completo.",
      "Las capturas son imágenes fijas de la ventana inicial: no muestran el comportamiento interactivo (deslizadores, filtros, descargas).",
      "Tomarlas de nuevo requiere python con playwright y Chrome (probado en Linux); en Windows hay que abrir el dashboard y capturar a mano.",
      "Si el dashboard cambia, las capturas quedan desactualizadas hasta repetir el script con V11_2_CAPTURAR=si."
    ),
    siguiente = "Proyecto completo. Pendiente de quien lo entrega: completar materia, docente y fuente de los datos, verificar las referencias y confirmar el significado de 55 en megas."
  )
} else message("La versión v11.2 ya estaba registrada: se omite el registro.")

invisible(generar_informe())
sincronizar_bitacora_dashboard()
invisible(verificar_bitacora())
message("Informe final con capturas regenerado: informe/informe_final.docx y .html.")
