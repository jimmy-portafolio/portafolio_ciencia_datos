# =============================================================================
# ARCHIVO:   configuracion/parametros_modelos.R
# VERSIÓN:   0.6.0
# OBJETIVO:  Parámetros de los modelos de pronóstico (v0.5.0) y de su evaluación (v0.6.0).
#            Los parámetros generales (partición, horizonte, nivel de confianza,
#            semilla) siguen en configuracion/config.R, sección 5.
#
# Cómo se usa: los scripts de modelado lo cargan DESPUÉS de config.R con
#   source(file.path(DIR_PROYECTO, "configuracion", "parametros_modelos.R"), encoding = "UTF-8")
# Etiquetas: # MODIFICAR AQUÍ = puede cambiarlo; # NO MODIFICAR SI NO ES NECESARIO.
# =============================================================================

VERSION_PARAMETROS_MODELOS <- "0.7.0"                    # NO MODIFICAR SI NO ES NECESARIO

# --- Estacionalidad ------------------------------------------------------------
# Período estacional para Seasonal Naive y SARIMA (7 = semanal, datos diarios).
# La v0.4.0 mostró fuerza estacional ≈ 0,015 en el nivel: estos modelos se ajustan
# como CONTRASTE, no porque haya evidencia de estacionalidad en el nivel.
PERIODO_ESTACIONAL <- 7                                  # MODIFICAR AQUÍ

# --- Referencias simples -----------------------------------------------------------
# Media móvil: el pronóstico es el promedio de los últimos k días (k configurable).
VENTANAS_MEDIA_MOVIL <- c(7, 30)                         # MODIFICAR AQUÍ

# --- ARIMA / SARIMA ----------------------------------------------------------------
# Número de diferenciaciones: la v0.4.0 sugirió d = 1 (ADF y KPSS coinciden).
D_DIFERENCIAS      <- 1                                  # MODIFICAR AQUÍ
ORDEN_MAX_P        <- 3                                  # MODIFICAR AQUÍ (orden autorregresivo máximo)
ORDEN_MAX_Q        <- 3                                  # MODIFICAR AQUÍ (orden de media móvil máximo)
PROBAR_CON_DERIVA  <- c(FALSE, TRUE)                     # MODIFICAR AQUÍ (con d = 1: ¿incluir tendencia lineal?)
ORDEN_ESTACIONAL_MAX <- 1                                # MODIFICAR AQUÍ (P y Q estacionales máximos para el SARIMA)

# --- Transformación ------------------------------------------------------------------
# TRUE: además de los modelos en Bs, se ajustan variantes en logaritmo (lambda = 0).
# La decisión final entre escalas se toma por desempeño en validación (v0.6.0),
# NO por AICc (el AICc no es comparable entre escalas).
AJUSTAR_VARIANTES_LOGARITMO <- TRUE                      # MODIFICAR AQUÍ

# --- Selección ------------------------------------------------------------------------
# Dentro de una misma familia y escala se elige el menor AICc (criterio de información
# de Akaike corregido para muestras finitas). No es una prueba de desempeño futuro.
CRITERIO_SELECCION <- "aicc"                             # NO MODIFICAR SI NO ES NECESARIO

# Regla de parsimonia: entre los modelos cuyo AICc está a no más de este valor del mejor
# (diferencias menores a 2 se consideran "casi equivalentes"), se elige el de menos
# parámetros. Con 0 se elige siempre el de menor AICc.
UMBRAL_DELTA_AICC_PARSIMONIA <- 2                        # MODIFICAR AQUÍ

# --- Evaluación (v0.6.0) -------------------------------------------------------------
# REGLA DE SELECCIÓN: fijada ANTES de calcular cualquier resultado de la evaluación.
#   1. Los modelos se comparan en VALIDACIÓN con origen móvil: cada día de la validación
#      es un origen; el modelo (con parámetros fijos del entrenamiento) pronostica
#      hasta HORIZONTE_PRONOSTICO días y se compara con lo que realmente ocurrió.
#   2. Puntaje = media geométrica, sobre los HORIZONTES_EVALUACION, del RMSE del modelo
#      dividido por el RMSE del Naive (menor = mejor; 1 = igual que el Naive).
#   3. Se SELECCIONA el modelo de menor puntaje. Su mejora sobre el Naive es "respaldada"
#      solo si, en al menos UMBRAL_HORIZONTES_SIGNIFICATIVOS horizontes, su RMSE es menor
#      que el del Naive Y la prueba de Diebold-Mariano da p < NIVEL_SIGNIFICANCIA.
#   4. Si el seleccionado es el propio Naive o su mejora no está respaldada, el modelo
#      RECOMENDADO es el Naive (se informa igualmente cuál fue el mejor numéricamente).
#   5. La PRUEBA se evalúa UNA sola vez, con los modelos reajustados con entrenamiento +
#      validación (misma especificación), para confirmar o no lo hallado en validación.
#      Nunca se usa para elegir ni para ajustar.
HORIZONTES_EVALUACION            <- c(1, 7, 14, 30)   # MODIFICAR AQUÍ (días; deben ser <= HORIZONTE_PRONOSTICO)
UMBRAL_HORIZONTES_SIGNIFICATIVOS <- 2                  # MODIFICAR AQUÍ

# --- Pronóstico final (v0.7.0) -------------------------------------------------------
# La v0.7.0 NO vuelve a elegir modelo: aplica la decisión de la v0.6.0.
#   "automatico" = modelo RECOMENDADO por la v0.6.0 (hoy: Naive). La ALTERNATIVA que se muestra
#   junto a él es el modelo con mejor puntaje numérico en validación (hoy: ARIMA).
#   También puede escribir el identificador de un modelo (naive, naive_estacional, media_movil_7,
#   media_movil_30, ets, ets_log, arima, arima_log, sarima) para forzarlo; en ese caso la tabla
#   de decisión lo marca como "decisión manual" y la bitácora debe registrarlo.
MODELO_PRINCIPAL <- "automatico"                         # MODIFICAR AQUÍ

# --- Validaciones ---------------------------------------------------------------------
if (!is.numeric(PERIODO_ESTACIONAL) || PERIODO_ESTACIONAL < 2) stop("PERIODO_ESTACIONAL debe ser un número >= 2. Revise parametros_modelos.R", call. = FALSE)
if (any(VENTANAS_MEDIA_MOVIL < 2)) stop("VENTANAS_MEDIA_MOVIL debe tener valores >= 2. Revise parametros_modelos.R", call. = FALSE)
if (!D_DIFERENCIAS %in% c(0, 1, 2)) stop("D_DIFERENCIAS debe ser 0, 1 o 2. Revise parametros_modelos.R", call. = FALSE)
if (UMBRAL_DELTA_AICC_PARSIMONIA < 0) stop("UMBRAL_DELTA_AICC_PARSIMONIA no puede ser negativo. Revise parametros_modelos.R", call. = FALSE)
if (ORDEN_MAX_P < 0 || ORDEN_MAX_Q < 0 || ORDEN_ESTACIONAL_MAX < 1) stop("Los órdenes máximos de ARIMA/SARIMA no son válidos. Revise parametros_modelos.R", call. = FALSE)
if (any(HORIZONTES_EVALUACION < 1) || any(HORIZONTES_EVALUACION != round(HORIZONTES_EVALUACION))) stop("HORIZONTES_EVALUACION debe tener días enteros >= 1. Revise parametros_modelos.R", call. = FALSE)
if (UMBRAL_HORIZONTES_SIGNIFICATIVOS < 1 || UMBRAL_HORIZONTES_SIGNIFICATIVOS > length(HORIZONTES_EVALUACION)) stop("UMBRAL_HORIZONTES_SIGNIFICATIVOS debe estar entre 1 y la cantidad de HORIZONTES_EVALUACION. Revise parametros_modelos.R", call. = FALSE)
if (!is.character(MODELO_PRINCIPAL) || length(MODELO_PRINCIPAL) != 1 ||
    !MODELO_PRINCIPAL %in% c("automatico", "naive", "naive_estacional", "media_movil_7", "media_movil_30", "ets", "ets_log", "arima", "arima_log", "sarima")) {
  stop("MODELO_PRINCIPAL debe ser \"automatico\" o el identificador de uno de los 9 modelos. Revise parametros_modelos.R", call. = FALSE)
}
