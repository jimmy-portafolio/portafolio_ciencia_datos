# =============================================================================
# R/utils_dashboard.R  —  Funciones para preparar el dashboard (v09)
# =============================================================================
# Qué hace : prepara la carpeta dashboard/ para que sea autosuficiente:
#            un solo archivo de datos (.rds), las figuras y la bitácora.
# Por qué  : así el dashboard se puede abrir sin recalcular nada y se puede
#            copiar o publicar como una carpeta independiente.
# =============================================================================

# Carpeta de la app (relativa a la raíz del proyecto)
RUTA_DASH <- here::here("dashboard")

# ---- 1. Datos del dashboard -------------------------------------------------
# Une en una sola tabla ancha los datos preparados y las marcas de v03 a v08.
# Las tablas pequeñas (resúmenes) se guardan tal cual en una lista.
preparar_datos_dashboard <- function() {
  dir.create(file.path(RUTA_DASH, "datos"), recursive = TRUE, showWarnings = FALSE)

  prep <- readRDS(file.path(RUTAS$processed, "datos_preparados.rds"))
  base <- as.data.frame(prep)
  columnas_base <- c("id_boleta", "pago", "megas", "dias_int", "dias_redes", "pago_log", "megas_log",
                     names(COLS_BIN), "megas_es_55")
  base <- base[, columnas_base]
  base$actividades_si <- rowSums(as.data.frame(lapply(base[, names(COLS_BIN)], function(x) x == "Si")))

  leer <- function(nombre) as.data.frame(readr::read_csv(file.path(RUTAS$tablas, nombre), show_col_types = FALSE))
  unir <- function(izq, der) {
    stopifnot(!anyDuplicated(der$id_boleta))
    merge(izq, der, by = "id_boleta", all.x = TRUE, sort = FALSE)
  }

  d <- base
  d <- unir(d, leer("v03_marcas_univariadas.csv"))
  d <- unir(d, leer("v04_marcas_multivariadas.csv"))
  d <- unir(d, leer("v05_marcas_gmm.csv"))
  d <- unir(d, leer("v06_marcas_lof.csv"))
  d <- unir(d, leer("v07_marcas_contextuales_colectivas.csv"))
  cons <- as.data.frame(readr::read_csv(file.path(dirname(RUTAS$tablas), "anomalias_consenso.csv"), show_col_types = FALSE))
  cons <- cons[, c("id_boleta", grep("^(punt_|voto_)", names(cons), value = TRUE),
                   "score_consenso", "rango_consenso", "n_votos", "nivel_confianza", "metodos_que_marcan")]
  d <- unir(d, cons)
  d <- d[order(d$id_boleta), ]
  rownames(d) <- NULL
  stopifnot(nrow(d) == nrow(base), !anyNA(d$nivel_confianza))
  d$nivel_confianza <- factor(d$nivel_confianza, levels = c("alta", "media", "baja", "ninguna"))

  # Todas las tablas de outputs/tablas (los resúmenes, no las marcas fila a fila)
  archivos <- list.files(RUTAS$tablas, pattern = "\\.csv$")
  archivos <- archivos[!grepl("marcas|lof_todos_los_minpts", archivos)]
  tablas <- lapply(archivos, leer)
  names(tablas) <- sub("\\.csv$", "", archivos)

  salida <- list(datos = d, tablas = tablas, columnas_numericas = names(COLS_NUM),
                 columnas_binarias = names(COLS_BIN), generado = format(Sys.time(), "%Y-%m-%d %H:%M", tz = ZONA_HORARIA))
  saveRDS(salida, file.path(RUTA_DASH, "datos", "dashboard.rds"), compress = "xz")
  invisible(salida)
}

# ---- 2. Figuras estáticas de cada versión -----------------------------------
copiar_figuras_dashboard <- function() {
  destino <- file.path(RUTA_DASH, "www", "figuras")
  dir.create(destino, recursive = TRUE, showWarnings = FALSE)
  figs <- list.files(RUTAS$figuras, pattern = "\\.png$", full.names = TRUE)
  file.copy(figs, destino, overwrite = TRUE)
  invisible(length(figs))
}

# ---- 3. Bitácora dentro del dashboard ---------------------------------------
# Copia bitacora.csv, BITACORA.md y los scripts de cada versión. Se vuelve a
# llamar después de registrar una versión nueva para que el dashboard la vea.
sincronizar_bitacora_dashboard <- function() {
  destino <- file.path(RUTA_DASH, "datos", "bitacora")
  unlink(destino, recursive = TRUE)
  dir.create(file.path(destino, "versiones"), recursive = TRUE, showWarnings = FALSE)
  file.copy(file.path(RUTAS$bitacora, c("bitacora.csv", "BITACORA.md")), destino, overwrite = TRUE)
  vers <- list.files(RUTAS$versiones, full.names = TRUE)
  file.copy(vers, file.path(destino, "versiones"), overwrite = TRUE)
  invisible(length(vers))
}
