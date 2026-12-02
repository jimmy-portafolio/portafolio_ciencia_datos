# =============================================================================
# scripts/v09_dashboard.R  —  Dashboard interactivo (Shiny)
# =============================================================================
# Qué hace : 1) junta los resultados de v01 a v08 en dashboard/datos/dashboard.rds,
#            2) copia las figuras y la bitácora dentro de la carpeta dashboard/,
#            3) comprueba que todas las salidas de la app se calculan sin errores,
#            4) registra la versión v09 (con una copia del código de app.R).
# Cómo se abre el dashboard después:
#            shiny::runApp("dashboard")      (o ejecutar ejecutar_dashboard.R)
# Requisitos: shiny, bslib, plotly, DT, commonmark (el resto ya está en el proyecto).
# =============================================================================

source(here::here("R", "00_config.R"), encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"), encoding = "UTF-8")
source(here::here("R", "utils_dashboard.R"), encoding = "UTF-8")

# -----------------------------------------------------------------------------
# 0. Parámetros
# -----------------------------------------------------------------------------
PAQUETES_DASH <- c("shiny", "bslib", "plotly", "DT", "commonmark")
faltan <- PAQUETES_DASH[!vapply(PAQUETES_DASH, requireNamespace, logical(1), quietly = TRUE)]
if (length(faltan) > 0) {
  stop("Faltan paquetes para el dashboard: ", paste(faltan, collapse = ", "),
       ". Instálalos con install.packages(c(", paste0("\"", faltan, "\"", collapse = ", "), ")).")
}

# -----------------------------------------------------------------------------
# 1. Datos, figuras y lanzador
# -----------------------------------------------------------------------------
dash <- preparar_datos_dashboard()
n_fig <- copiar_figuras_dashboard()
message("Datos del dashboard: ", nrow(dash$datos), " filas x ", ncol(dash$datos), " columnas; ",
        length(dash$tablas), " tablas; ", n_fig, " figuras copiadas.")
sincronizar_bitacora_dashboard()   # se repite al final, cuando v09 ya esté registrada

writeLines(c(
  "# Abre el dashboard de detección de anomalías en el navegador.",
  "# Requiere: shiny, bslib, plotly, DT y commonmark.",
  "shiny::runApp(here::here(\"dashboard\"), launch.browser = TRUE)"
), here::here("ejecutar_dashboard.R"), useBytes = TRUE)

tam_rds_mb <- round(file.size(file.path(RUTA_DASH, "datos", "dashboard.rds")) / 1e6, 2)

# -----------------------------------------------------------------------------
# 2. Prueba automática de la app (sin navegador)
# -----------------------------------------------------------------------------
# Se ejecuta cada salida (gráficos, tablas, textos) con valores por defecto y con
# algunos casos límite. Una salida con error aparece en la lista 'fallos'.
probar_app <- function() {
  ant <- setwd(RUTA_DASH); on.exit(setwd(ant), add = TRUE)
  suppressPackageStartupMessages({ library(shiny); library(bslib); library(plotly); library(DT) })
  entorno <- new.env()
  app <- suppressMessages(source("app.R", local = entorno, encoding = "UTF-8")$value)
  servidor <- app$serverFuncSource()

  codigo <- readLines("app.R", warn = FALSE, encoding = "UTF-8")
  ids <- unique(sub(".*output\\$([A-Za-z0-9_]+) <-.*", "\\1", grep("^\\s*output\\$[A-Za-z0-9_]+ <-", codigo, value = TRUE)))
  ids <- setdiff(ids, c("con_descarga", "bit_csv", "bit_md", "bit_script", "bit_app_desc"))  # descargas: no son renders

  votos <- paste0("voto_", c("univariado", "mahalanobis", "gmm", "lof", "contextual", "coherencia", "colectiva"))
  por_defecto <- list(dat_var = "pago", dat_log = FALSE, uni_var = "pago", uni_met = "tukey_1_5", uni_esc = "orig",
                      mv_marca = "mv_recomendado", mv_ejes = "pm", mv_log = TRUE, gmm_esc = "E1", gmm_pct = 5,
                      lof_esc = "lof_E3", lof_umbral = 1.5, ctx_u = 3, coh_regla = "regla_R1", con_crit = votos,
                      con_min = 3, val_tasa = "0.02", val_metrica = "pr_auc", bit_ver = "v08")
  fallos <- character(0)
  evaluar <- function(expr, etiqueta, esperado_validacion = FALSE) {
    r <- tryCatch({ force(expr); "ok" }, error = function(e) conditionMessage(e))
    if (r != "ok" && !esperado_validacion) fallos <<- c(fallos, paste0(etiqueta, ": ", r))
    r
  }

  anotar <- function(mensaje) fallos <<- c(fallos, mensaje)
  testServer(servidor, {
    do.call(session$setInputs, por_defecto)
    for (id in ids) evaluar(output[[id]], id)

    # Casos límite: deben funcionar o avisar con un mensaje claro (validate)
    session$setInputs(uni_var = "megas", uni_met = "z_robusto")
    evaluar(output$uni_resumen, "megas + z robusto")
    session$setInputs(uni_var = "pago", uni_esc = "log", uni_met = "tukey_3")
    evaluar(output$uni_hist, "pago log tukey_3 (sin marcadas)")
    session$setInputs(uni_var = "dias_int", uni_esc = "log")
    r <- evaluar(output$uni_hist, "dias log", TRUE)
    if (!grepl("solo existe", r)) anotar("dias log: no avisó que la escala log no existe")
    session$setInputs(con_crit = c("voto_gmm", "voto_lof"), con_min = 2)
    evaluar({ output$con_cajas; output$con_tabla }, "consenso con 2 criterios")
    session$setInputs(con_crit = character(0))
    r <- evaluar(output$con_cajas, "consenso sin criterios", TRUE)
    if (!grepl("al menos un criterio", r)) anotar("consenso sin criterios: no avisó")
    session$setInputs(bit_ver = "v07.1")
    evaluar({ output$bit_ficha; output$bit_integridad }, "bitácora v07.1")
    session$setInputs(gmm_esc = "E2", val_tasa = "0.05", val_metrica = "f1_5pct", mv_marca = "mv_robusta_E1_p99", mv_ejes = "dd")
    evaluar({ output$gmm_bic; output$val_barras; output$val_tipo; output$mv_disp }, "otros controles")
  })
  list(n_salidas = length(ids), n_casos_limite = 7L, fallos = fallos)
}

prueba <- probar_app()
message("Prueba de la app: ", prueba$n_salidas, " salidas y ", prueba$n_casos_limite, " casos límite; fallos: ", length(prueba$fallos))
if (length(prueba$fallos) > 0) { print(prueba$fallos); stop("La prueba de la app encontró fallos; no se registra v09.") }

# -----------------------------------------------------------------------------
# 3. Datos para el registro
# -----------------------------------------------------------------------------
codigo_app <- readLines(file.path(RUTA_DASH, "app.R"), warn = FALSE, encoding = "UTF-8")
n_pestanas <- sum(grepl("^  nav_panel\\(\"", codigo_app))   # pestañas de primer nivel
n_lineas_app <- length(codigo_app)
md5_app <- unname(tools::md5sum(file.path(RUTA_DASH, "app.R")))

# Copia inmutable de app.R (el script de la versión es este archivo; la app es parte de la versión)
copia_app <- file.path(RUTAS$versiones, "v09_app_dashboard.R")
if (!file.exists(copia_app)) {
  file.copy(file.path(RUTA_DASH, "app.R"), copia_app, overwrite = FALSE)
  Sys.chmod(copia_app, mode = "0444")
}
stopifnot(identical(unname(tools::md5sum(copia_app)), md5_app))

# -----------------------------------------------------------------------------
# 4. Registro en la bitácora
# -----------------------------------------------------------------------------
if (!version_registrada("v09")) {
  registrar_version(
    version  = "v09",
    titulo   = "Dashboard interactivo (Shiny)",
    script   = "scripts/v09_dashboard.R",
    objetivo = "Reunir en un dashboard interactivo los resultados de v01 a v08: calidad de datos, cada método de detección, el consenso, la validación y la bitácora con el script de cada versión.",
    cambios  = c(
      "Añadido: dashboard/app.R (aplicación Shiny con 11 pestañas) y dashboard/datos/dashboard.rds (datos y tablas precalculados)",
      "Añadido: R/utils_dashboard.R (preparar_datos_dashboard, copiar_figuras_dashboard, sincronizar_bitacora_dashboard)",
      "Añadido: scripts/v09_dashboard.R (prepara el dashboard, lo prueba y lo registra) y ejecutar_dashboard.R (lanzador)",
      "Añadido: bitacora/versiones/v09_app_dashboard.R (copia inmutable de app.R, con md5 en los parámetros)"
    ),
    decisiones = c(
      "El dashboard no recalcula modelos: lee resultados ya guardados. Solo cambian umbrales, filtros y variables sobre esas tablas, y por eso abre rápido.",
      "La carpeta dashboard/ es autosuficiente (datos, figuras y bitácora dentro), así se puede copiar o publicar sin el resto del proyecto.",
      "Pestañas: Resumen, Datos, Univariados, Mahalanobis, Mezclas gaussianas, LOF, Contextuales y colectivas, Consenso, Validación, Bitácora y Metodología.",
      "Controles interactivos solo donde cambian algo útil: umbral de LOF, percentil de GMM, umbral del residuo contextual y votos mínimos y criterios del consenso (con descarga en CSV).",
      "La pestaña Bitácora muestra la ficha de cada versión, comprueba el md5 del script y permite descargar el script, bitacora.csv y BITACORA.md.",
      "Se usa bslib y plotly en lugar de shinydashboard: es más actual y se instala con apt/CRAN sin dependencias raras.",
      "Se probó con una prueba automática de todas las salidas y, aparte, con capturas de cada pestaña en un navegador sin pantalla."
    ),
    parametros = list(semilla = SEMILLA, paquetes = paste(PAQUETES_DASH, collapse = ", "),
                      app_md5 = md5_app, pestanas = n_pestanas, lineas_app = n_lineas_app),
    resultados = list(
      pestanas = n_pestanas, filas_datos = nrow(dash$datos), columnas_datos = ncol(dash$datos), tablas_resumen = length(dash$tablas),
      figuras_copiadas = n_fig, tamano_rds_mb = tam_rds_mb,
      salidas_probadas = prueba$n_salidas, casos_limite_probados = prueba$n_casos_limite, fallos_en_prueba = length(prueba$fallos),
      version_shiny = as.character(packageVersion("shiny")), version_bslib = as.character(packageVersion("bslib")),
      version_plotly = as.character(packageVersion("plotly"))
    ),
    problemas = c(
      "Tablas dentro de tarjetas: al principio se cortaban o se superponían con la nota inferior; se corrigió con fillContainer = FALSE en las tablas y fill = FALSE en las filas de tarjetas.",
      "Escala de color de LOF: la paleta 'YlOrRd' de plotly salía invertida; se definió la escala a mano (amarillo claro a rojo oscuro).",
      "Texto de las barras de PR-AUC tapaba las barras de error; se quitaron las etiquetas y el valor aparece al pasar el cursor.",
      "La prueba automática comprueba que las salidas se calculan sin error, no que cada gráfico sea correcto: el aspecto se revisó con capturas, no con un usuario real.",
      "No probé el dashboard en el navegador de tu computadora ni en Windows; las capturas se hicieron en Linux con Chrome sin pantalla.",
      "La pestaña Contextuales y colectivas añade un pequeño desplazamiento aleatorio solo para dibujar (días de internet vs redes); los datos no cambian."
    ),
    siguiente = "v10: informe.Rmd (Word/HTML, APA 7, 10 secciones CRISP-DM), README y 00_ejecutar_todo.R final."
  )
} else {
  message("La versión v09 ya estaba registrada: se omite el registro (el dashboard sí se regeneró).")
}

# Ahora que v09 está registrada, el dashboard muestra también su ficha y su script
sincronizar_bitacora_dashboard()
message("Bitácora sincronizada dentro de dashboard/. Para abrir el dashboard: shiny::runApp(\"dashboard\")")
