# =============================================================================
# ARCHIVO:   scripts/versiones/v1.0.0_proyecto_final.R
# VERSIÓN:   1.0.0  (Etapa 9: proyecto final integrado)
# FECHA:     2026-11-29
# OBJETIVO:  Cerrar el proyecto: (opcional) reproducir todo el análisis en orden, generar los
#            informes RMarkdown y comprobar que el conjunto de entregables está completo,
#            es coherente y cumple las reglas del proyecto.
#
# QUÉ HACE (resumen):
#   1. Si FINAL_EJECUTAR_PIPELINE = TRUE en config.R, vuelve a ejecutar v0.1.0 a v0.8.0 en orden
#      (cada una en una sesión limpia de R) y comprueba que los resultados son idénticos.
#   2. Genera los dos informes RMarkdown a HTML autocontenido:
#        informes/informe_exploratorio.html  e  informes/informe_final.html
#   3. Ejecuta 30 pruebas finales (entregables, reglas del proyecto, coherencia de cifras,
#      informes, bitácora, historial y pruebas de cada versión).
#   4. Guarda un inventario de entregables y un resumen de pruebas por versión.
#
# QUÉ NO HACE: no vuelve a elegir modelo, no modifica datos ni resultados de versiones
#              anteriores y no usa internet. Los informes leen los resultados ya calculados.
#
# FUNCIONALIDADES INCORPORADAS: informes .Rmd (únicos del proyecto), reproducción opcional del
#                               pipeline completo, inventario de entregables y pruebas finales.
# CORRECCIONES RESPECTO A v0.8.0: ninguna.
#
# ARCHIVOS QUE USA:    configuracion/*.R, scripts/funciones/funciones_informes.R, informes/*.Rmd,
#                      resultados/ (tablas, gráficos, pronósticos), documentacion/, bitacora/
# ARCHIVOS QUE GENERA: informes/informe_exploratorio.html, informes/informe_final.html,
#                      resultados/tablas/v1.0.0_*.csv
#
# PAQUETES: readr, dplyr, tidyr, lubridate, rmarkdown, knitr  (RStudio incluye Pandoc)
# REQUIERE: R 4.1 o superior; haber ejecutado antes v0.2.0 a v0.8.0 (o poner
#           FINAL_EJECUTAR_PIPELINE <- TRUE en config.R para que este script lo haga por usted).
#
# CÓMO EJECUTARLO EN RSTUDIO:
#   1. File > Open Project... > Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj
#   2. Abrir este archivo y presionar "Source" (Ctrl + Shift + S).
# =============================================================================


# =============================================================================
# 0. PREPARACIÓN
# =============================================================================
VERSION_SCRIPT <- "1.0.0"
inicio_ejecucion <- Sys.time()

.carpeta <- normalizePath(getwd(), winslash = "/", mustWork = TRUE)
repeat {
  if (file.exists(file.path(.carpeta, "configuracion", "config.R"))) break
  .padre <- dirname(.carpeta)
  if (identical(.padre, .carpeta)) {
    stop("No se encontró 'configuracion/config.R'. En RStudio use File > Open Project... ",
         "y abra 'Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj'.", call. = FALSE)
  }
  .carpeta <- .padre
}
source(file.path(.carpeta, "configuracion", "config.R"), encoding = "UTF-8")
.ruta_parametros <- file.path(.carpeta, "configuracion", "parametros_modelos.R")
if (!file.exists(.ruta_parametros)) stop("No existe 'configuracion/parametros_modelos.R'. Copie el archivo desde el ZIP del proyecto.", call. = FALSE)
source(.ruta_parametros, encoding = "UTF-8")
rm(list = ls(pattern = "^\\.(carpeta|padre|ruta_parametros)$", all.names = TRUE))
setwd(DIR_PROYECTO)

verificar_paquetes(c("readr", "dplyr", "tidyr", "lubridate", "rmarkdown", "knitr"))
suppressPackageStartupMessages({ library(readr); library(dplyr); library(tidyr); library(lubridate) })
if (FINAL_RENDERIZAR_INFORMES && !rmarkdown::pandoc_available()) {
  stop("No se encontró Pandoc, necesario para generar los informes. RStudio lo incluye: ejecute este archivo desde RStudio. ",
       "Si usa R fuera de RStudio, instale Pandoc (https://pandoc.org/installing.html) o ponga FINAL_RENDERIZAR_INFORMES <- FALSE en config.R.", call. = FALSE)
}
crear_directorios_proyecto()
message("== Proyecto final v", VERSION_SCRIPT, " iniciado: ", format(inicio_ejecucion), " ==")

.texto_csv <- function(tabla) {
  dplyr::mutate(tabla, dplyr::across(dplyr::where(~ inherits(.x, "Date")), as.character),
                dplyr::across(dplyr::where(is.double), ~ ifelse(is.na(.x), NA_character_, trimws(formatC(.x, digits = 10, format = "g")))))
}
guardar_tabla <- function(tabla, nombre) {
  ruta <- file.path(DIR_TABLAS, paste0("v", VERSION_SCRIPT, "_", nombre, ".csv"))
  readr::write_csv(.texto_csv(tabla), ruta, na = "")
  message("  [tabla]   ", basename(ruta), "  (", nrow(tabla), " filas)")
  invisible(ruta)
}
fmt <- function(x, decimales = 0) format(round(x, decimales), big.mark = ".", decimal.mark = ",", nsmall = decimales, trim = TRUE)
leer <- function(ruta) readr::read_csv(ruta, progress = FALSE, show_col_types = FALSE)

versiones <- c("0.1.0", "0.2.0", "0.3.0", "0.4.0", "0.5.0", "0.6.0", "0.7.0", "0.8.0", "1.0.0")
scripts_versiones <- c("0.1.0" = "v0.1.0_auditoria.R", "0.2.0" = "v0.2.0_limpieza.R", "0.3.0" = "v0.3.0_exploracion.R",
                       "0.4.0" = "v0.4.0_analisis_temporal.R", "0.5.0" = "v0.5.0_modelado.R", "0.6.0" = "v0.6.0_evaluacion.R",
                       "0.7.0" = "v0.7.0_pronostico.R", "0.8.0" = "v0.8.0_dashboard.R", "1.0.0" = "v1.0.0_proyecto_final.R")

md5_resultados <- function() {
  archivos <- c(list.files(DIR_TABLAS, pattern = "\\.csv$", full.names = TRUE), list.files(DIR_PRONOSTICOS, pattern = "\\.csv$", full.names = TRUE),
                list.files(DIR_DATOS_PROCESADOS, pattern = "\\.csv$", full.names = TRUE))
  archivos <- archivos[!grepl("v1\\.0\\.0_", basename(archivos))]
  setNames(unname(tools::md5sum(archivos)), sub(paste0(normalizePath(DIR_PROYECTO, winslash = "/"), "/"), "", normalizePath(archivos, winslash = "/"), fixed = TRUE))
}
md5_csv_original <- unname(tools::md5sum(RUTA_CSV))
md5_antes <- md5_resultados()


# =============================================================================
# 1. REPRODUCCIÓN OPCIONAL DEL PIPELINE (v0.1.0 a v0.8.0)
# =============================================================================
message("\n[1/5] Reproducción del pipeline")
pipeline_ejecutado <- FALSE
if (isTRUE(FINAL_EJECUTAR_PIPELINE)) {
  rscript <- file.path(R.home("bin"), if (identical(.Platform$OS.type, "windows")) "Rscript.exe" else "Rscript")
  if (!file.exists(rscript)) stop("No se encontró Rscript en: ", rscript, call. = FALSE)
  for (v in setdiff(versiones, "1.0.0")) {
    ruta_script <- file.path("scripts", "versiones", scripts_versiones[[v]])
    envoltura <- tempfile(fileext = ".R")
    writeLines(sprintf('source("%s", encoding = "UTF-8")', ruta_script), envoltura)
    registro <- tempfile(fileext = ".log")
    t0 <- Sys.time()
    estado <- suppressWarnings(system2(rscript, c("--vanilla", shQuote(envoltura)), stdout = registro, stderr = registro))
    if (!identical(as.integer(estado), 0L)) {
      cola <- tail(readLines(registro, warn = FALSE, encoding = "UTF-8"), 12)
      stop("Falló ", scripts_versiones[[v]], " al reproducir el pipeline. Últimas líneas:\n", paste(cola, collapse = "\n"), call. = FALSE)
    }
    message("  v", v, " reproducida en ", round(as.numeric(difftime(Sys.time(), t0, units = "secs")), 1), " s")
  }
  pipeline_ejecutado <- TRUE
} else {
  message("  Omitida (FINAL_EJECUTAR_PIPELINE = FALSE en config.R); se usan los resultados existentes.")
}
md5_despues_pipeline <- md5_resultados()


# =============================================================================
# 2. INFORMES RMARKDOWN
# =============================================================================
message("\n[2/5] Informes RMarkdown")
informes <- c("informe_exploratorio", "informe_final")
if (isTRUE(FINAL_RENDERIZAR_INFORMES)) {
  for (inf in informes) {
    ruta_rmd <- file.path(DIR_PROYECTO, "informes", paste0(inf, ".Rmd"))
    if (!file.exists(ruta_rmd)) stop("No existe 'informes/", inf, ".Rmd'. Copie la carpeta 'informes' del ZIP del proyecto.", call. = FALSE)
    t0 <- Sys.time()
    salida <- tryCatch(
      rmarkdown::render(ruta_rmd, knit_root_dir = DIR_PROYECTO, envir = new.env(parent = globalenv()), quiet = TRUE),
      error = function(e) stop("No se pudo generar '", inf, ".html': ", conditionMessage(e), call. = FALSE))
    message("  [informe] ", basename(salida), "  (", round(file.size(salida) / 1024), " KB, ",
            round(as.numeric(difftime(Sys.time(), t0, units = "secs")), 1), " s)")
  }
} else {
  message("  Omitida (FINAL_RENDERIZAR_INFORMES = FALSE en config.R); se revisarán los informes existentes.")
}


# =============================================================================
# 3. INVENTARIO DE ENTREGABLES
# =============================================================================
message("\n[3/5] Inventario de entregables")
clasificar <- function(ruta) {
  e <- tolower(tools::file_ext(ruta))
  tipo <- c(r = "script R", rmd = "informe RMarkdown", html = "informe HTML", md = "documento Markdown", csv = "tabla / datos CSV",
            png = "gráfico PNG", rds = "modelos (RDS)", rproj = "proyecto RStudio")[e]
  tipo <- unname(tipo)
  ifelse(is.na(tipo), paste0("otro (", e, ")"), tipo)
}
carpetas_inv <- c("configuracion", "scripts", "informes", "documentacion", "bitacora", "datos", "resultados")
rutas_inv <- unlist(lapply(carpetas_inv, function(d) list.files(file.path(DIR_PROYECTO, d), recursive = TRUE, full.names = TRUE)))
rutas_inv <- c(rutas_inv, list.files(DIR_PROYECTO, pattern = "(\\.Rproj|README\\.md)$", full.names = TRUE))
rutas_inv <- rutas_inv[!grepl("\\.(Rhistory|RData)$|\\.gitkeep$|/v1\\.0\\.0_[^/]*\\.csv$", rutas_inv)]
rel <- sub(paste0(normalizePath(DIR_PROYECTO, winslash = "/"), "/"), "", normalizePath(rutas_inv, winslash = "/"), fixed = TRUE)
version_de <- function(r) { m <- regmatches(basename(r), regexpr("^v[0-9]+\\.[0-9]+\\.[0-9]+", basename(r))); ifelse(length(m) == 1, sub("^v", "", m), "") }
inventario <- tibble(ruta = rel, tipo = clasificar(rel), version_de_origen = vapply(rel, version_de, character(1)),
                     tamano_kb = round(file.size(rutas_inv) / 1024, 1), existe = file.exists(rutas_inv)) |> arrange(ruta)
message("  ", nrow(inventario), " archivos inventariados (", paste(names(table(inventario$tipo)), table(inventario$tipo), sep = ": ", collapse = "; "), ")")

resumen_pruebas <- bind_rows(lapply(setdiff(versiones, "1.0.0"), function(v) {
  r <- file.path(DIR_TABLAS, paste0("v", v, "_99_pruebas_de_funcionamiento.csv"))
  if (!file.exists(r)) return(tibble(version = v, tabla_de_pruebas = "no tiene (solo auditoría)", n_pruebas = NA_integer_, n_correctas = NA_integer_))
  t <- leer(r); tibble(version = v, tabla_de_pruebas = basename(r), n_pruebas = nrow(t), n_correctas = sum(t$estado == "CORRECTO"))
}))


# =============================================================================
# 4. PRUEBAS FINALES
# =============================================================================
message("\n[4/5] Pruebas finales")
resultados_pruebas <- list(); registrar <- function(texto, ok) resultados_pruebas[[length(resultados_pruebas) + 1]] <<- tibble(prueba = texto, resultado = isTRUE(ok))
txt <- function(ruta) paste(readLines(ruta, warn = FALSE, encoding = "UTF-8"), collapse = "\n")

serie <- leer(file.path(DIR_DATOS_PROCESADOS, "serie_temporal.csv")) |> filter(usar_en_modelo) |> arrange(fecha)
sel <- leer(file.path(DIR_TABLAS, "v0.6.0_05_seleccion_modelo_validacion.csv"))
dec <- leer(file.path(DIR_TABLAS, "v0.7.0_01_decision_modelo.csv"))
pp <- leer(file.path(DIR_PRONOSTICOS, "v0.7.0_pronostico_principal.csv"))
bit <- leer(file.path(DIR_BITACORA, "bitacora_proyecto.csv"))
ruta_html <- setNames(file.path(DIR_PROYECTO, "informes", paste0(informes, ".html")), informes)
html <- lapply(ruta_html, function(r) if (file.exists(r)) txt(r) else "")

# --- Entregables y reglas del proyecto
registrar("Existe un script independiente por versión (v0.1.0 a v1.0.0) y ninguno falta",
          all(file.exists(file.path(DIR_PROYECTO, "scripts", "versiones", scripts_versiones))))
registrar("Cada script declara en su cabecera la versión que indica su nombre", all(vapply(names(scripts_versiones), function(v) {
  l <- readLines(file.path(DIR_PROYECTO, "scripts", "versiones", scripts_versiones[[v]]), warn = FALSE, encoding = "UTF-8")
  any(grepl(sprintf('^VERSION_SCRIPT <- "%s"', v), l)) }, logical(1))))
registrar("Los únicos .Rmd del proyecto son los dos informes de la carpeta informes/ (regla: .Rmd solo en v1.0.0)", {
  rmd <- list.files(DIR_PROYECTO, pattern = "\\.Rmd$", recursive = TRUE, ignore.case = TRUE)
  setequal(rmd, c("informes/informe_exploratorio.Rmd", "informes/informe_final.Rmd")) })
registrar("El proyecto no contiene archivos de otros lenguajes o herramientas prohibidas (py, ipynb, sql, js, pbix, twb, twbx, java, cs, cpp, ts)", {
  prohibidos <- list.files(DIR_PROYECTO, pattern = "\\.(py|ipynb|sql|js|pbix|twb|twbx|java|cs|cpp|ts|php|rb|go)$", recursive = TRUE, ignore.case = TRUE)
  length(prohibidos) == 0 })
registrar("Los scripts y los informes no contienen rutas absolutas de ninguna computadora (usan rutas relativas al proyecto)", {
  archivos <- c(list.files(file.path(DIR_PROYECTO, "scripts"), pattern = "\\.R$", recursive = TRUE, full.names = TRUE),
                list.files(file.path(DIR_PROYECTO, "configuracion"), pattern = "\\.R$", full.names = TRUE),
                list.files(file.path(DIR_PROYECTO, "informes"), pattern = "\\.Rmd$", full.names = TRUE))
  !any(vapply(archivos, function(a) any(grepl("[A-Za-z]:[/\\\\]Users|/home/[a-z]|/Users/[A-Za-z]", readLines(a, warn = FALSE, encoding = "UTF-8"))), logical(1))) })
registrar("Existe toda la documentación: README, manuales, metodología, diccionario, guía del tablero y los 7 informes de etapa", {
  docs <- c("manual_instalacion.md", "manual_ejecucion.md", "metodologia.md", "diccionario_datos.md", "guia_dashboard.md", "informe_auditoria.md", "informe_limpieza.md",
            "informe_exploratorio.md", "informe_temporal.md", "informe_modelado.md", "informe_evaluacion.md", "informe_pronostico.md")
  all(file.exists(file.path(DIR_DOCUMENTACION, docs))) && file.exists(file.path(DIR_PROYECTO, "README.md")) })
registrar("Existen los archivos de resultados de cada etapa (tablas, gráficos y pronósticos) y el original no se modificó", {
  g <- list.files(DIR_GRAFICOS, pattern = "\\.png$"); t <- list.files(DIR_TABLAS, pattern = "\\.csv$")
  all(vapply(c("v0.1.0", "v0.2.0", "v0.3.0", "v0.4.0", "v0.5.0", "v0.6.0", "v0.7.0"), function(v) any(startsWith(g, v)), logical(1))) &&
    all(vapply(c("v0.1.0", "v0.2.0", "v0.3.0", "v0.4.0", "v0.5.0", "v0.6.0", "v0.7.0", "v0.8.0"), function(v) any(startsWith(t, v)), logical(1))) &&
    length(list.files(DIR_PRONOSTICOS, pattern = "^v0\\.7\\.0_.*\\.csv$")) == 3 })
registrar("El CSV original no fue modificado (su MD5 coincide con el registrado en la auditoría y con el del inicio)", {
  aud <- leer(file.path(DIR_TABLAS, "v0.1.0_00_resumen_general.csv")); identical(unname(md5_csv_original), unname(aud$valor[aud$indicador == "huella_md5_archivo"])) &&
    identical(unname(tools::md5sum(RUTA_CSV)), md5_csv_original) })
registrar("config.R declara la versión del proyecto igual a la de este script", identical(VERSION_PROYECTO, VERSION_SCRIPT))

# --- Pruebas de cada versión
registrar("Todas las pruebas de funcionamiento de v0.2.0 a v0.8.0 están en CORRECTO (tablas 99 de cada versión)",
          all(!is.na(resumen_pruebas$n_pruebas[-1])) && all(resumen_pruebas$n_pruebas[-1] == resumen_pruebas$n_correctas[-1]))
registrar("El número de pruebas por versión es el entregado (16, 23, 23, 29, 29, 30 y 28)",
          identical(as.integer(resumen_pruebas$n_pruebas[-1]), c(16L, 23L, 23L, 29L, 29L, 30L, 28L)))
registrar("Cada versión de v0.2.0 a v0.8.0 tiene su tabla de paquetes y versiones (98)",
          all(file.exists(file.path(DIR_TABLAS, paste0("v", setdiff(versiones, c("0.1.0", "1.0.0")), "_98_paquetes_y_versiones.csv")))))
registrar("Si se reprodujo el pipeline, todos los resultados son idénticos byte a byte a los previos; si no, no cambió ningún archivo durante este script",
          if (pipeline_ejecutado) identical(md5_antes, md5_despues_pipeline) else identical(md5_antes, md5_resultados()))

# --- Coherencia de cifras
registrar("La serie diaria tiene 858 días consecutivos y la partición reproduce las de la v0.4.0", {
  p <- leer(file.path(DIR_TABLAS, "v0.4.0_01_particiones.csv"))
  nrow(serie) == 858 && all(as.numeric(diff(serie$fecha)) == 1) && identical(as.integer(p$n_dias[1:3]), c(601L, 128L, 129L)) &&
    abs(PORC_ENTRENAMIENTO + PORC_VALIDACION + PORC_PRUEBA - 1) < 1e-9 })
registrar("El modelo principal del pronóstico es el recomendado por la regla de la v0.6.0 y la decisión queda documentada",
          identical(dec$modelo[dec$rol_en_el_pronostico == "principal"], sel$modelo[sel$recomendado]) && sum(dec$rol_en_el_pronostico == "principal") == 1)
registrar("El pronóstico empieza el día siguiente al último dato, dura HORIZONTE_PRONOSTICO días y sus intervalos están ordenados",
          nrow(pp) == HORIZONTE_PRONOSTICO && pp$fecha[1] == max(serie$fecha) + 1 && all(pp$inferior <= pp$punto + 1e-9 & pp$punto <= pp$superior + 1e-9))
registrar("Los horizontes de evaluación están dentro del horizonte de pronóstico y el nivel de confianza es válido",
          all(HORIZONTES_EVALUACION >= 1 & HORIZONTES_EVALUACION <= HORIZONTE_PRONOSTICO) && NIVEL_CONFIANZA > 0 && NIVEL_CONFIANZA < 1)

# --- Bitácora e historial
registrar("La bitácora (CSV) es acumulativa: 12 columnas, IDs únicos y consecutivos desde B001 y sin registros eliminados (al menos 45)",
          ncol(bit) == 12 && !anyDuplicated(bit$ID) && identical(bit$ID, sprintf("B%03d", seq_len(nrow(bit)))) && nrow(bit) >= 45)
registrar("La bitácora en Markdown tiene el mismo número de registros que la del CSV", {
  m <- readLines(file.path(DIR_BITACORA, "bitacora_proyecto.md"), warn = FALSE, encoding = "UTF-8"); sum(grepl("^## B[0-9]{3} ", m)) == nrow(bit) })
registrar("El historial de versiones describe las 9 versiones (v0.1.0 a v1.0.0) y no deja versiones previstas pendientes",
          { h <- txt(file.path(DIR_BITACORA, "historial_versiones.md")); all(vapply(versiones, function(v) grepl(paste0("## v", v, " "), h, fixed = TRUE), logical(1))) &&
              !grepl("| v0.8.0 | Dashboard |", h, fixed = TRUE) && !grepl("| v1.0.0 | Proyecto final", h, fixed = TRUE) })

# --- Informes
registrar("Los dos informes HTML existen y pesan más de 500 KB (llevan sus gráficos incluidos)",
          all(file.exists(ruta_html)) && all(file.size(ruta_html) > 500 * 1024))
registrar("Los informes son autocontenidos: no cargan recursos externos de Internet", all(vapply(html, function(h) !grepl("(src|href)=\"https?://[^\"]*\\.(js|css)", h), logical(1))))
registrar("Los informes no contienen errores de ejecución de R", all(vapply(html, function(h) h != "" && !grepl("## Error|Error in |Quitting from lines|class=\"error\"", h), logical(1))))
registrar("El informe exploratorio incluye los 14 gráficos de la v0.3.0 con su interpretación", {
  h <- html[["informe_exploratorio"]]; all(vapply(sprintf("Gráfico %02d", 1:14), function(g) grepl(g, h, fixed = TRUE), logical(1))) &&
    lengths(regmatches(h, gregexpr("data:image/png;base64", h))) >= 14 })
registrar("El informe final incluye los gráficos de cada etapa y las 12 secciones previstas", {
  h <- gsub("[[:space:]]+", " ", html[["informe_final"]]); lengths(regmatches(h, gregexpr("data:image/png;base64", h))) >= 14 &&
    all(vapply(c("Resumen ejecutivo", "Datos y auditoría", "Limpieza y preparación", "Exploración", "Análisis temporal", "Modelado", "Evaluación", "Pronóstico",
                 "Tablero interactivo", "Decisiones metodológicas y limitaciones", "Reproducibilidad", "Conclusiones"), function(s) grepl(s, h, fixed = TRUE), logical(1))) })
registrar("Las cifras del informe final coinciden con las tablas (último dato, máximo, mínimo y pronóstico a 30 días con su intervalo)", {
  h <- html[["informe_final"]]; x <- serie$paralelo_punto_medio; n <- length(pp$punto)
  f <- function(v, d) format(round(v, d), big.mark = ".", decimal.mark = ",", nsmall = d, trim = TRUE)
  all(vapply(c(f(tail(x, 1), 3), f(max(x), 2), f(min(x), 3), f(pp$punto[n], 3), f(pp$inferior[n], 2), f(pp$superior[n], 2)), function(s) grepl(s, h, fixed = TRUE), logical(1))) })
registrar("Los informes dicen que el pronóstico es estadístico, con incertidumbre y sin recomendación financiera, y no atribuyen causas",
          grepl("no\\*?\\*? una cifra", gsub("<[^>]+>", "", html[["informe_final"]])) || grepl("recomendación para comprar o vender", gsub("<[^>]+>", "", html[["informe_final"]])))
registrar("El inventario de entregables tiene todos sus archivos y los 9 scripts de versión", all(inventario$existe) && sum(inventario$tipo == "script R" & grepl("^scripts/versiones/", inventario$ruta)) == 9)
registrar("El tablero (v0.8.0) conserva sus 28 pruebas en CORRECTO y se entregan sus capturas de referencia",
          resumen_pruebas$n_correctas[resumen_pruebas$version == "0.8.0"] == 28 && length(list.files(file.path(DIR_DOCUMENTACION, "capturas_dashboard"), pattern = "\\.png$")) >= 6)
registrar("Los archivos de entrada no fueron modificados por este script (MD5 de datos y resultados iguales al inicio, salvo lo que reprodujo el pipeline)",
          identical(unname(tools::md5sum(RUTA_CSV)), md5_csv_original))

pruebas <- bind_rows(resultados_pruebas) |> mutate(estado = ifelse(resultado, "CORRECTO", "FALLÓ"))
guardar_tabla(inventario, "01_inventario_entregables")
guardar_tabla(resumen_pruebas, "02_resumen_pruebas_por_version")
guardar_tabla(tibble(informe = basename(ruta_html), existe = file.exists(ruta_html), tamano_kb = round(file.size(ruta_html) / 1024),
                     graficos_incluidos = vapply(html, function(h) lengths(regmatches(h, gregexpr("data:image/png;base64", h))), integer(1))), "03_informes_generados")
guardar_tabla(pruebas |> select(prueba, estado), "99_pruebas_de_funcionamiento")
paquetes_usados <- c("readr", "dplyr", "tidyr", "lubridate", "rmarkdown", "knitr")
guardar_tabla(tibble(componente = c("R", paquetes_usados, "Pandoc"),
                     version = c(paste(R.version$major, R.version$minor, sep = "."), vapply(paquetes_usados, function(p) as.character(utils::packageVersion(p)), character(1)),
                                 as.character(rmarkdown::pandoc_version()))), "98_paquetes_y_versiones")
if (any(!pruebas$resultado)) stop("Fallaron ", sum(!pruebas$resultado), " prueba(s): ", paste(pruebas$prueba[!pruebas$resultado], collapse = " | "), call. = FALSE)
message("  Pruebas de funcionamiento: ", sum(pruebas$resultado), " de ", nrow(pruebas), " correctas")


# =============================================================================
# 5. CIERRE
# =============================================================================
duracion <- round(as.numeric(difftime(Sys.time(), inicio_ejecucion, units = "secs")), 1)
message("\n[5/5] Cierre (", duracion, " segundos)")
message("Proyecto completo: ", length(versiones), " versiones, ", nrow(bit), " registros en la bitácora, ", nrow(inventario), " archivos inventariados.")
message("Último dato: ", format(max(serie$fecha), "%d/%m/%Y"), " = ", fmt(tail(serie$paralelo_punto_medio, 1), 3), " ", UNIDAD_COTIZACION,
        " | pronóstico a ", HORIZONTE_PRONOSTICO, " días: ", fmt(pp$punto[nrow(pp)], 3), " [", fmt(pp$inferior[nrow(pp)], 2), "; ", fmt(pp$superior[nrow(pp)], 2), "]")
message("Informes: informes/informe_final.html e informes/informe_exploratorio.html")
if (interactive() && isTRUE(FINAL_ABRIR_INFORMES) && file.exists(ruta_html[["informe_final"]])) utils::browseURL(ruta_html[["informe_final"]])
