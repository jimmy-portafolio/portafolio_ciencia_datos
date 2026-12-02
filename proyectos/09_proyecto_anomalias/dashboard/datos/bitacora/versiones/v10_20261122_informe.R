# =============================================================================
# scripts/v10_informe.R  —  Informe final (Word y HTML), README y cierre
# =============================================================================
# Qué hace : 1) genera informe/informe_anomalias.docx y .html desde informe.Rmd,
#            2) comprueba que los informes no tengan errores ni restos de código,
#            3) registra la versión v10 (con copia inmutable de informe.Rmd y de
#               00_ejecutar_todo.R),
#            4) vuelve a generar el informe para que incluya la propia v10 en la
#               bitácora, y sincroniza la bitácora dentro del dashboard.
# Requisitos: rmarkdown, knitr y pandoc (RStudio lo incluye).
# =============================================================================

source(here::here("R", "00_config.R"), encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"), encoding = "UTF-8")
source(here::here("R", "utils_dashboard.R"), encoding = "UTF-8")

# -----------------------------------------------------------------------------
# 0. Requisitos
# -----------------------------------------------------------------------------
for (p in c("rmarkdown", "knitr")) {
  if (!requireNamespace(p, quietly = TRUE)) stop("Falta el paquete '", p, "'. Instálalo con install.packages(\"", p, "\").")
}
if (!rmarkdown::pandoc_available()) stop("No se encontró pandoc. RStudio lo incluye; si usas R sin RStudio, instálalo desde pandoc.org.")

RUTA_INFORME <- here::here("informe")
RMD          <- file.path(RUTA_INFORME, "informe.Rmd")
PLANTILLA    <- file.path(RUTA_INFORME, "plantilla_apa.docx")
stopifnot(file.exists(RMD), file.exists(PLANTILLA))

# -----------------------------------------------------------------------------
# 1. Generar el informe en Word y en HTML
# -----------------------------------------------------------------------------
generar_informe <- function() {
  salidas <- c(word_document = "informe_anomalias.docx", html_document = "informe_anomalias.html")
  tmp <- tempfile("informe_"); dir.create(tmp)
  for (formato in names(salidas)) {
    rmarkdown::render(RMD, output_format = formato, output_file = salidas[[formato]], output_dir = RUTA_INFORME,
                      intermediates_dir = tmp, knit_root_dir = RUTA_INFORME, envir = new.env(), quiet = TRUE)
  }
  file.path(RUTA_INFORME, salidas)
}
archivos <- generar_informe()
message("Informe generado: ", paste(basename(archivos), collapse = " y "))

# -----------------------------------------------------------------------------
# 2. Comprobaciones del informe
# -----------------------------------------------------------------------------
# Un informe mal generado deja marcas visibles: errores de R, código en línea sin
# evaluar o valores NA/NaN dentro del texto.
texto_docx <- function(ruta) {
  d <- tempfile("docx_"); dir.create(d); utils::unzip(ruta, exdir = d)
  x <- paste(readLines(file.path(d, "word", "document.xml"), warn = FALSE, encoding = "UTF-8"), collapse = "")
  gsub("<[^>]+>", " ", x)
}
txt_word <- texto_docx(archivos[1])
txt_html <- gsub("<[^>]+>", " ", paste(readLines(archivos[2], warn = FALSE, encoding = "UTF-8"), collapse = " "))
buscar <- function(txt, patron) lengths(regmatches(txt, gregexpr(patron, txt, perl = TRUE)))
problemas_informe <- c(
  errores_r_word   = buscar(txt_word, "## Error|Error in |Error:"),
  errores_r_html   = buscar(txt_html, "## Error|Error in |Error:"),
  codigo_sin_evaluar = buscar(txt_word, "`r "),
  valores_NA_texto = buscar(txt_word, "\\bNaN\\b|\\bNA %|\\bNA\\b(?! *[a-z])")
)
# Los «—» de las tablas son celdas vacías a propósito (knitr.kable.NA); no cuentan como problema.
print(problemas_informe)
if (any(problemas_informe[c("errores_r_word", "errores_r_html", "codigo_sin_evaluar")] > 0)) {
  stop("El informe contiene errores o código sin evaluar; no se registra v10.")
}

n_palabras  <- length(strsplit(gsub("\\s+", " ", txt_word), " ", fixed = TRUE)[[1]])
d_tmp <- tempfile("docx2_"); dir.create(d_tmp); utils::unzip(archivos[1], exdir = d_tmp)
xml_doc <- paste(readLines(file.path(d_tmp, "word", "document.xml"), warn = FALSE, encoding = "UTF-8"), collapse = "")
n_figuras <- lengths(regmatches(xml_doc, gregexpr("<w:drawing>", xml_doc)))
n_tablas  <- lengths(regmatches(xml_doc, gregexpr("<w:tbl>", xml_doc)))
tam_docx_mb <- round(file.size(archivos[1]) / 1e6, 2)
tam_html_mb <- round(file.size(archivos[2]) / 1e6, 2)
md5_rmd <- unname(tools::md5sum(RMD))
md5_readme <- unname(tools::md5sum(here::here("README.md")))
md5_todo <- unname(tools::md5sum(here::here("scripts", "00_ejecutar_todo.R")))
n_lineas_rmd <- length(readLines(RMD, warn = FALSE, encoding = "UTF-8"))
message("Word: ", n_palabras, " palabras aprox., ", n_figuras, " figuras, ", n_tablas, " tablas, ", tam_docx_mb, " MB.")

# Copias inmutables de informe.Rmd y de 00_ejecutar_todo.R (forman parte de esta versión)
copiar_inmutable <- function(origen, destino_nombre) {
  destino <- file.path(RUTAS$versiones, destino_nombre)
  if (!file.exists(destino)) { file.copy(origen, destino, overwrite = FALSE); Sys.chmod(destino, mode = "0444") }
  stopifnot(identical(unname(tools::md5sum(destino)), unname(tools::md5sum(origen))))
}
copiar_inmutable(RMD, "v10_informe.Rmd")
copiar_inmutable(here::here("scripts", "00_ejecutar_todo.R"), "v10_ejecutar_todo.R")

# -----------------------------------------------------------------------------
# 3. Registro en la bitácora
# -----------------------------------------------------------------------------
if (!version_registrada("v10")) {
  registrar_version(
    version  = "v10",
    titulo   = "Informe final, README y ejecución completa",
    script   = "scripts/v10_informe.R",
    objetivo = "Cerrar el proyecto con un informe en Word y HTML (estructura CRISP-DM de 10 secciones y formato APA 7), un README y un script que ejecute todo en orden y verifique la bitácora.",
    cambios  = c(
      "Añadido: informe/informe.Rmd (informe de 10 secciones; todas las cifras se leen de outputs/tablas/ y de la bitácora) y informe/plantilla_apa.docx (estilos tipo APA 7)",
      "Añadido: informe/informe_anomalias.docx e informe/informe_anomalias.html (generados por este script)",
      "Añadido: README.md (guía de uso, estructura, versiones, cómo leer el resultado y límites)",
      "Modificado: scripts/00_ejecutar_todo.R (se detiene indicando qué script falló, mide tiempos y permite omitir versiones con SALTAR)",
      "Añadido: scripts/v10_informe.R y bitacora/versiones/v10_informe.Rmd y v10_ejecutar_todo.R (copias inmutables, con md5 en los parámetros)"
    ),
    decisiones = c(
      "Las cifras del informe no se escriben a mano: se leen de las tablas y de la bitácora, así que el informe se actualiza al volver a ejecutar el proyecto.",
      "Estructura de 10 secciones: resumen ejecutivo con portada, introducción, marco teórico, datos, metodología, desarrollo, resultados, discusión, conclusiones y recomendaciones, y bibliografía con anexos (control de versiones, estructura, reproducción, entorno y glosario).",
      "Formato tipo APA 7 en Word: Times New Roman 12, interlineado 1,5 (APA pide doble; se usó 1,5 por la cantidad de tablas), tablas y figuras numeradas con título en cursiva y nota debajo, referencias con sangría francesa.",
      "El informe se genera en Word (para entregar) y en HTML (para leer en pantalla). El índice de Word es un campo que se actualiza al abrir el archivo.",
      "Los campos de materia y docente de la portada quedan como [Completar: ...] en los parámetros del informe, porque no se conocen.",
      "El script detiene el registro si el informe tiene errores de R o código en línea sin evaluar.",
      "Las referencias se escribieron de memoria y deben verificarse (autores, años, páginas y DOI) antes de entregar el informe."
    ),
    parametros = list(semilla = SEMILLA, informe_rmd_md5 = md5_rmd, readme_md5 = md5_readme, ejecutar_todo_md5 = md5_todo,
                      formatos = "docx, html", lineas_rmd = n_lineas_rmd),
    resultados = list(
      palabras_word_aprox = n_palabras, figuras_en_word = n_figuras, tablas_en_word = n_tablas,
      tamano_docx_mb = tam_docx_mb, tamano_html_mb = tam_html_mb,
      errores_r_en_informe = unname(problemas_informe["errores_r_word"] + problemas_informe["errores_r_html"]),
      codigo_sin_evaluar = unname(problemas_informe["codigo_sin_evaluar"]),
      version_rmarkdown = as.character(packageVersion("rmarkdown")), version_pandoc = as.character(rmarkdown::pandoc_version())
    ),
    problemas = c(
      "Los encabezados de las tablas de Word se partían en dos líneas (por ejemplo «Versi» y «ón»); se fijaron los anchos de columna desde R y se usó --columns=20 en pandoc.",
      "Pandoc pone el índice antes de la portada; se insertó el índice como campo de Word en la página 2. Word pide actualizar los campos al abrir el archivo.",
      "La revisión visual se hizo convirtiendo el Word a PDF con LibreOffice, no abriéndolo en Word; el aspecto en Word puede variar un poco.",
      "Las referencias bibliográficas están escritas de memoria: hay que comprobarlas.",
      "La referencia del apunte de clase y los campos de materia y docente están como [Completar: ...] porque se desconocen.",
      "Las 10 secciones siguen la estructura pedida; la sección «comprensión del negocio» de CRISP-DM se cubre en la introducción, no como fase con script propio."
    ),
    siguiente = "Proyecto completo. Pendiente de quien lo entrega: completar materia y docente, verificar las referencias, confirmar el significado de 55 en megas y revisar las filas de confianza alta."
  )
} else {
  message("La versión v10 ya estaba registrada: se omite el registro (el informe sí se regeneró).")
}

# -----------------------------------------------------------------------------
# 4. Regenerar el informe con v10 incluida en la bitácora y actualizar el dashboard
# -----------------------------------------------------------------------------
invisible(generar_informe())
sincronizar_bitacora_dashboard()
message("Informe final: informe/informe_anomalias.docx y .html. Bitácora sincronizada en el dashboard.")
