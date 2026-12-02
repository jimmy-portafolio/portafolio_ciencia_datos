# =============================================================================
# R/00_config.R  —  Configuración global del proyecto de detección de anomalías
# =============================================================================
# Qué hace : define la semilla, las rutas, los paquetes, los nombres de columnas,
#            los colores y los umbrales por defecto (los del apunte de clase).
# Cómo se usa: al inicio de cada script de scripts/ se escribe
#            source(here::here("R", "00_config.R"), encoding = "UTF-8")
# Importante: abre siempre el proyecto con el archivo proyecto_anomalias.Rproj
#            para que here::here() encuentre la carpeta raíz.
# =============================================================================

# ---- 1. Paquete 'here' (rutas relativas a la raíz del proyecto) -------------
# Si no hay un repositorio de CRAN elegido (pasa en sesiones sin interfaz), se fija uno
# para que install.packages() no se detenga a preguntar.
if (isTRUE(getOption("repos")[["CRAN"]] %in% c("@CRAN@", NA)) || is.null(getOption("repos")[["CRAN"]])) {
  options(repos = c(CRAN = "https://cloud.r-project.org"))
}
if (!requireNamespace("here", quietly = TRUE)) install.packages("here")

# ---- 2. Semilla única de todo el proyecto (reproducibilidad) ----------------
SEMILLA <- 123
set.seed(SEMILLA)

# ---- 3. Zona horaria usada en la bitácora -----------------------------------
ZONA_HORARIA <- "America/La_Paz"

# ---- 4. Rutas (todas relativas a la raíz del proyecto) ----------------------
RUTAS <- list(
  raw        = here::here("data", "raw", "dataset_limpio.csv"),  # original, solo lectura
  processed  = here::here("data", "processed"),
  tablas     = here::here("outputs", "tablas"),
  figuras    = here::here("outputs", "figuras"),
  modelos    = here::here("outputs", "modelos"),
  scripts    = here::here("scripts"),
  bitacora   = here::here("bitacora"),
  versiones  = here::here("bitacora", "versiones")
)

# Crea las carpetas de salida si no existen (nunca toca data/raw)
for (carpeta in c("processed", "tablas", "figuras", "modelos", "versiones")) {
  dir.create(RUTAS[[carpeta]], recursive = TRUE, showWarnings = FALSE)
}

# ---- 5. Carga de paquetes ---------------------------------------------------
# Usa pacman::p_load() (instala lo que falte y carga). Si pacman no se puede
# instalar, cae a install.packages() + library() para que el proyecto no se rompa.
cargar_paquetes <- function(paquetes) {
  hay_pacman <- requireNamespace("pacman", quietly = TRUE) ||
    tryCatch({
      install.packages("pacman", quiet = TRUE)
      requireNamespace("pacman", quietly = TRUE)
    }, error = function(e) FALSE, warning = function(w) FALSE)

  if (hay_pacman) {
    pacman::p_load(char = paquetes)
  } else {
    faltan <- paquetes[!vapply(paquetes, requireNamespace, logical(1), quietly = TRUE)]
    if (length(faltan) > 0) install.packages(faltan)
    invisible(lapply(paquetes, library, character.only = TRUE))
  }
  invisible(paquetes)
}

# Paquetes de la fase v01. Cada fase posterior añade los suyos en su propio script.
PAQUETES_BASE <- c("readr", "dplyr", "tidyr", "ggplot2", "scales", "stringr")
cargar_paquetes(PAQUETES_BASE)

# ---- 6. Columnas del dataset ------------------------------------------------
# Se mantienen los nombres originales del CSV; el nombre corto (izquierda) se
# usará en el código de las fases siguientes.
COL_ID <- "id_boleta"

COLS_NUM <- c(
  pago       = "q038_paga_mes_promedio_servicio_internet",
  megas      = "q039_megas_consume_promedio_cantidad",
  dias_int   = "q043_promedio_dias_semana_utiliza_internet",
  dias_redes = "q102_promedio_dias_semana_utiliza_redes"
)

COLS_BIN <- c(
  tram_info    = "q050_recabar_informacion_requisitos_formularios_tramites",
  tram_comp    = "q054_realizar_tramites_completamente_traves_internet",
  curso        = "q069_realizado_curso_diplomado_maestria_internet",
  compra       = "q077_realizado_compra_traves_internet",
  venta        = "q086_vez_vendido_algo_ofertandolo_internet",
  banco_saldo  = "q095_consulta_movimientos_saldos_cuenta_banco",
  banco_transf = "q096_transferencia_cuentas_bancarias",
  banco_pagos  = "q097_pagos_servicios_productos_traves_cuenta",
  redes        = "q099_utiliza_redes_sociales_internet",
  correo       = "q125_utiliza_correo_electronico"
)

# ---- 7. Umbrales por defecto (los del apunte de clase) ----------------------
UMBRALES <- list(
  tukey_leve    = 1.5,   # Q1 - 1.5*IQR  /  Q3 + 1.5*IQR  (atípico leve)
  tukey_extremo = 3,     # Q1 - 3*IQR    /  Q3 + 3*IQR     (atípico extremo)
  z             = 2,     # |z| > 2 (apunte)
  z_fuerte      = 3,     # |z| > 3 (comparación)
  lof           = 1.5,   # LOF > 1.5 (apunte)
  minPts        = 10,    # vecinos por defecto en LOF (apunte)
  pct_gmm       = 0.05   # percentil 5 % en GMM (apunte)
)

# ---- 8. Colores fijos del proyecto (como en el apunte) ----------------------
COLOR_NORMAL   <- "#1f77b4"  # azul
COLOR_ANOMALIA <- "#d62728"  # rojo
