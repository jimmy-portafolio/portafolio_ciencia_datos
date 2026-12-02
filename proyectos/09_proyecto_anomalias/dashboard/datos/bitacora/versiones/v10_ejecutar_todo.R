# =============================================================================
# scripts/00_ejecutar_todo.R  —  Corre el proyecto completo en orden
# =============================================================================
# Qué hace : ejecuta, en orden numérico, todos los scripts vNN_*.R de scripts/
#            (v01 a v10: datos, métodos, consenso, dashboard e informe) y al
#            final verifica la integridad de la bitácora (md5 de cada versión).
# Si una versión ya estaba registrada, el script la recalcula pero no la vuelve
# a registrar (las versiones registradas no se sobrescriben).
# Si un script falla, se detiene y dice cuál fue (no sigue con datos a medias).
# Cómo usarlo: abrir proyecto_anomalias.Rproj y ejecutar
#            source("scripts/00_ejecutar_todo.R")
# Opcional : antes de ejecutar, SALTAR <- c("v09", "v10") omite esas versiones
#            (por ejemplo, si no tienes instalados shiny o pandoc).
# =============================================================================

source(here::here("R", "00_config.R"),      encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"), encoding = "UTF-8")

if (!exists("SALTAR")) SALTAR <- character(0)

scripts_versiones <- sort(list.files(RUTAS$scripts, pattern = "^v[0-9]{2}.*\\.R$", full.names = TRUE))
version_de <- function(ruta) sub("^(v[0-9]{2}).*", "\\1", basename(ruta))
scripts_versiones <- scripts_versiones[!(version_de(scripts_versiones) %in% SALTAR)]

inicio <- Sys.time()
tiempos <- data.frame(script = character(0), segundos = numeric(0))
for (ruta in scripts_versiones) {
  message("\n>>> Ejecutando ", basename(ruta))
  t0 <- Sys.time()
  tryCatch(
    source(ruta, encoding = "UTF-8", local = new.env()),   # cada script en su propio entorno
    error = function(e) stop("Falló ", basename(ruta), ": ", conditionMessage(e), call. = FALSE)
  )
  tiempos <- rbind(tiempos, data.frame(script = basename(ruta), segundos = round(as.numeric(difftime(Sys.time(), t0, units = "secs")), 1)))
}

message("\n>>> Verificando la bitácora")
ok <- verificar_bitacora()
if (!ok) warning("Algún script guardado en bitacora/versiones/ no coincide con su md5 registrado.")

message("\n>>> Resumen de la ejecución")
print(tiempos, row.names = FALSE)
message("Tiempo total: ", round(as.numeric(difftime(Sys.time(), inicio, units = "mins")), 1), " minutos. ",
        "Resultado final: outputs/anomalias_consenso.csv. Dashboard: shiny::runApp(\"dashboard\").")
