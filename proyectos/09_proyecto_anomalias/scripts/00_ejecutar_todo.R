# =============================================================================
# scripts/00_ejecutar_todo.R  —  Corre el proyecto completo en orden
# =============================================================================
# Qué hace : 1) revisa el entorno (scripts/00_verificar_entorno.R: paquetes, pandoc y una
#               prueba de dibujo de cada tipo de gráfico);
#            2) ejecuta, en orden de versión, los scripts vNN_*.R de scripts/:
#               v01 a v09 (datos, métodos, consenso y dashboard) y v11.4 (informe final y
#               compatibilidad);
#            3) al final verifica la integridad de la bitácora (md5 de cada versión).
# La v10 (informe de 10 secciones) y las v11 a v11.3 (pasos previos del informe final) no se
#   repiten: ya están completas y registradas, sus resultados siguen en informe/, y la v10 compara
#   este mismo archivo con la copia que guardó, por lo que fallaría al haberlo mejorado. La v11.4
#   regenera el informe final con todo incluido. Pueden ejecutarse a mano, una por una.
# Si una versión ya estaba registrada, el script la recalcula pero no la vuelve a
#   registrar (las versiones registradas no se sobrescriben).
# Si un script falla, se detiene y dice cuál fue (no sigue con datos a medias).
# Cómo usarlo: abrir proyecto_anomalias.Rproj y ejecutar
#            source("scripts/00_ejecutar_todo.R")
# Opcional : antes de ejecutar, SALTAR <- c("v09", "v11.4") omite esas versiones
#            (se omiten solas si falta shiny/plotly/DT o pandoc).
# =============================================================================

source(here::here("R", "00_config.R"),      encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"), encoding = "UTF-8")

if (!exists("SALTAR"))               SALTAR <- character(0)

# ---- 1. Revisión del entorno --------------------------------------------------
entorno <- source(here::here("scripts", "00_verificar_entorno.R"), encoding = "UTF-8", local = new.env())$value
if (!isTRUE(entorno$ok)) {
  stop("El entorno no está listo para ejecutar el análisis. Revise los [ERROR] de arriba ",
       "(detalle en outputs/tablas/entorno_verificacion.csv).", call. = FALSE)
}
if (!isTRUE(entorno$ok_dashboard)) SALTAR <- union(SALTAR, "v09")
if (!isTRUE(entorno$ok_informe))   SALTAR <- union(SALTAR, "v11.4")

# ---- 2. Scripts de versión, en orden de versión ---------------------------------
# Nombre del archivo -> versión:  v02_xxx.R -> "v02";  v11_informe_final.R -> "v11";  v11_4_xxx.R -> "v11.4"
version_de <- function(ruta) {
  b <- basename(ruta)
  sub_v <- regmatches(b, regexec("^v([0-9]{2})_([0-9])_", b))[[1]]
  if (length(sub_v) == 3) paste0("v", sub_v[2], ".", sub_v[3]) else sub("^(v[0-9]{2}).*", "\\1", b)
}
orden_de <- function(v) as.numeric(sub("^v", "", v))   # "v11.4" -> 11.4 ; "v11" -> 11

scripts_versiones <- list.files(RUTAS$scripts, pattern = "^v[0-9]{2}.*\\.R$", full.names = TRUE)
versiones <- vapply(scripts_versiones, version_de, character(1))
scripts_versiones <- scripts_versiones[order(orden_de(versiones))]
versiones <- versiones[match(scripts_versiones, names(versiones))]
historicas <- c("v10", "v11", "v11.1", "v11.2", "v11.3")   # completas y registradas (ver arriba)
saltar_ahora <- union(SALTAR, historicas)
ejecutar <- !(versiones %in% saltar_ahora)
if (any(!ejecutar)) message("Se omiten: ", paste(versiones[!ejecutar], collapse = ", "))
scripts_versiones <- scripts_versiones[ejecutar]; versiones <- versiones[ejecutar]

inicio <- Sys.time()
tiempos <- data.frame(version = character(0), script = character(0), segundos = numeric(0))
for (i in seq_along(scripts_versiones)) {
  ruta <- scripts_versiones[i]
  message("\n>>> Ejecutando ", basename(ruta))
  t0 <- Sys.time()
  tryCatch(
    source(ruta, encoding = "UTF-8", local = new.env()),   # cada script en su propio entorno
    error = function(e) stop("Falló ", basename(ruta), ": ", conditionMessage(e), call. = FALSE)
  )
  tiempos <- rbind(tiempos, data.frame(version = versiones[i], script = basename(ruta),
                                       segundos = round(as.numeric(difftime(Sys.time(), t0, units = "secs")), 1)))
}

# ---- 3. Verificación final ------------------------------------------------------
message("\n>>> Verificando la bitácora")
ok <- verificar_bitacora()
if (!ok) warning("Algún script guardado en bitacora/versiones/ no coincide con su md5 registrado.")

message("\n>>> Resumen de la ejecución")
print(tiempos, row.names = FALSE)
message("Tiempo total: ", round(as.numeric(difftime(Sys.time(), inicio, units = "mins")), 1), " minutos. ",
        "Resultado final: outputs/anomalias_consenso.csv. Informe: informe/informe_final.docx. ",
        "Dashboard: shiny::runApp(\"dashboard\").")
