# =============================================================================
# ARCHIVO:     configuracion/config.R
# PROYECTO:    Análisis, modelado y pronóstico de series de tiempo del
#              dólar oficial y paralelo en Bolivia
# VERSIÓN:     0.2.0 (Etapa 2: limpieza). Cambios: parámetros de serie confirmados y 3 parámetros nuevos (sección 4)
# FECHA:       2026-11-27
# OBJETIVO:    Centralizar TODOS los parámetros del proyecto. Si necesita
#              cambiar algo (rutas, porcentajes, horizonte, umbrales), se
#              cambia aquí y nada más.
#
# CÓMO SE USA: los scripts de scripts/versiones/ hacen source() de este archivo.
#              Usted normalmente NO lo ejecuta directamente.
#
# CONVENCIÓN DE COMENTARIOS:
#   # CONFIGURACIÓN DEL USUARIO        -> sección donde usted puede cambiar cosas
#   # MODIFICAR AQUÍ                   -> parámetro concreto que puede cambiar
#   # NO MODIFICAR SI NO ES NECESARIO  -> parte técnica; mejor no tocarla
# =============================================================================


# -----------------------------------------------------------------------------
# 1. UBICACIÓN DEL PROYECTO                      # NO MODIFICAR SI NO ES NECESARIO
# -----------------------------------------------------------------------------
# Busca hacia arriba, desde la carpeta de trabajo actual, la carpeta que
# contiene "configuracion/config.R". Así el proyecto funciona aunque lo mueva
# a otra carpeta o a otra computadora Windows.
encontrar_raiz_proyecto <- function() {
  carpeta <- normalizePath(getwd(), winslash = "/", mustWork = TRUE)
  repeat {
    if (file.exists(file.path(carpeta, "configuracion", "config.R"))) {
      return(carpeta)
    }
    carpeta_padre <- dirname(carpeta)
    if (identical(carpeta_padre, carpeta)) {
      stop(
        "No se encontró la carpeta del proyecto.\n",
        "Solución: en RStudio use File > Open Project... y abra el archivo\n",
        "'Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj'. Luego ejecute el script otra vez.",
        call. = FALSE
      )
    }
    carpeta <- carpeta_padre
  }
}

DIR_PROYECTO <- encontrar_raiz_proyecto()


# -----------------------------------------------------------------------------
# 2. IDENTIFICACIÓN DEL PROYECTO                 # CONFIGURACIÓN DEL USUARIO
# -----------------------------------------------------------------------------
NOMBRE_PROYECTO   <- "Análisis, modelado y pronóstico de series de tiempo del dólar oficial y paralelo en Bolivia"  # MODIFICAR AQUÍ
VERSION_PROYECTO <- "1.0.0"
FECHA_ANALISIS    <- as.character(Sys.Date())                  # NO MODIFICAR SI NO ES NECESARIO


# -----------------------------------------------------------------------------
# 3. DATASET                                     # CONFIGURACIÓN DEL USUARIO
# -----------------------------------------------------------------------------
# Nombre del CSV original (debe estar en datos/originales/).
ARCHIVO_CSV <- "dolar-blue-bolivia-historico.csv"             # MODIFICAR AQUÍ

# Ruta completa al CSV. Se construye con file.path() para que funcione en Windows.
RUTA_CSV <- file.path(DIR_PROYECTO, "datos", "originales", ARCHIVO_CSV)

# Nombres de las columnas EN EL ARCHIVO ORIGINAL (no se modifican) y su nombre
# en ESPAÑOL, que es el que usará todo el proyecto (tablas, gráficos, dashboard).
# El archivo original NUNCA se altera: el cambio de nombre se hace al leerlo.
# MODIFICAR AQUÍ si prefiere otros nombres en español.
COLUMNAS_ORIGINAL_A_ESPANOL <- c(
  "datetime"      = "fecha_hora",
  "official_buy"  = "oficial_compra",
  "official_sell" = "oficial_venta",
  "blue_buy"      = "paralelo_compra",
  "blue_sell"     = "paralelo_venta"
)

# Nombres en español (se derivan de arriba; NO MODIFICAR SI NO ES NECESARIO)
COL_FECHA          <- unname(COLUMNAS_ORIGINAL_A_ESPANOL["datetime"])
VARIABLES_NUMERICAS <- unname(COLUMNAS_ORIGINAL_A_ESPANOL[c("official_buy", "official_sell",
                                                            "blue_buy", "blue_sell")])
VARIABLES_OFICIAL   <- c("oficial_compra", "oficial_venta")
VARIABLES_PARALELO  <- c("paralelo_compra", "paralelo_venta")

# Etiquetas legibles para gráficos y tablas
ETIQUETAS_VARIABLES <- c(
  oficial_compra  = "Oficial - compra",
  oficial_venta   = "Oficial - venta",
  paralelo_compra = "Paralelo - compra",
  paralelo_venta  = "Paralelo - venta"
)

# Unidad de las cotizaciones.
# NOTA: la unidad es una INFERENCIA (los valores 6,86 / 6,96 coinciden con el tipo
# de cambio oficial histórico de Bolivia). Confirmar con la fuente del dataset.
UNIDAD_COTIZACION <- "Bs por USD"                              # MODIFICAR AQUÍ

# Zona horaria con la que se interpretan las fechas del CSV.
# El archivo NO documenta su zona horaria. Se usa "UTC" (sin cambios de horario)
# como supuesto neutro y explícito. Bolivia es "America/La_Paz" (UTC-4).
ZONA_HORARIA_DATOS <- "UTC"                                    # MODIFICAR AQUÍ


# -----------------------------------------------------------------------------
# 4. SERIE DE TIEMPO (confirmada en v0.2.0)      # CONFIGURACIÓN DEL USUARIO
# -----------------------------------------------------------------------------
# Decisiones tomadas en la limpieza (v0.2.0), con su evidencia en
# documentacion/informe_limpieza.md. Si las cambia, vuelva a ejecutar v0.2.0.
VARIABLE_OBJETIVO    <- "paralelo_punto_medio"  # Alternativas: "paralelo_compra", "paralelo_venta"  # MODIFICAR AQUÍ
FRECUENCIA_SERIE     <- "diaria"                # Opciones: "diaria" (serie principal)               # MODIFICAR AQUÍ
METODO_AGREGACION    <- "mediana"               # Opciones: "media", "mediana", "ultimo"             # MODIFICAR AQUÍ

# Zona horaria usada para decidir a qué DÍA pertenece cada registro.
# Por defecto es la misma de los datos. Ejemplo: "America/La_Paz" cortaría los
# días a las 00:00 hora de Bolivia (UTC-4) si los datos estuvieran en UTC.
ZONA_HORARIA_AGREGACION <- ZONA_HORARIA_DATOS                                                           # MODIFICAR AQUÍ

# Un día es "completo" si tiene registros en al menos este número de horas
# distintas (de 24). El primer y el último día del archivo, si no cubren las 24
# horas, se consideran parciales y no se usan para modelar.
MIN_HORAS_DIA_COMPLETO    <- 20                                                                         # MODIFICAR AQUÍ

# Un día con más de este número de registros marcados como sospechosos se marca
# "dia_revisar" (no se elimina; se estudia en el análisis de sensibilidad).
MAX_REGISTROS_MARCADOS_DIA <- 4                                                                         # MODIFICAR AQUÍ


# -----------------------------------------------------------------------------
# 5. PARTICIÓN TEMPORAL Y PRONÓSTICO (se usa desde v0.5.0)  # CONFIGURACIÓN DEL USUARIO
# -----------------------------------------------------------------------------
# La división SIEMPRE respeta el orden cronológico (nunca aleatoria).
PORC_ENTRENAMIENTO <- 0.70                      # MODIFICAR AQUÍ
PORC_VALIDACION    <- 0.15                      # MODIFICAR AQUÍ
PORC_PRUEBA        <- 0.15                      # MODIFICAR AQUÍ

if (abs(PORC_ENTRENAMIENTO + PORC_VALIDACION + PORC_PRUEBA - 1) > 1e-9) {
  stop("Los porcentajes de entrenamiento, validación y prueba deben sumar 1 (100 %). ",
       "Revise la sección 5 de configuracion/config.R", call. = FALSE)
}

HORIZONTE_PRONOSTICO <- 30                      # MODIFICAR AQUÍ (en unidades de la frecuencia: 30 = 30 días si es diaria)
NIVEL_CONFIANZA      <- 0.95                    # MODIFICAR AQUÍ (0.95 = intervalos del 95 %)
SEMILLA_ALEATORIA    <- 2026                    # MODIFICAR AQUÍ (solo se usa si un procedimiento lo requiere)


# -----------------------------------------------------------------------------
# 6. UMBRALES DE LA AUDITORÍA (v0.1.0)           # CONFIGURACIÓN DEL USUARIO
# -----------------------------------------------------------------------------
# Estos umbrales NO borran ni corrigen datos: solo definen qué se marca como
# "digno de revisión" en las tablas de diagnóstico.
INTERVALO_ESPERADO_MIN   <- 15    # Minutos entre registros que se espera ver          # MODIFICAR AQUÍ
TOLERANCIA_INTERVALO_MIN <- 1     # Se considera "regular" si está dentro de ±1 min    # MODIFICAR AQUÍ
UMBRAL_HUECO_MIN         <- 30    # Un intervalo >= 30 min se registra como "hueco"    # MODIFICAR AQUÍ
UMBRAL_SALTO_PORC        <- 5     # Cambio >= 5 % entre registros consecutivos         # MODIFICAR AQUÍ
UMBRAL_DESVIO_LOCAL_PORC <- 3     # Desvío >= 3 % respecto a la mediana móvil local    # MODIFICAR AQUÍ
VENTANA_MEDIANA_MOVIL    <- 97    # Nº impar de registros (97 ≈ 1 día a 15 min)        # MODIFICAR AQUÍ
UMBRAL_DIVERGENCIA_BS    <- 0.5   # |venta - compra| paralelo mayor a esto se marca    # MODIFICAR AQUÍ
OBS_PARA_REVERSION       <- 4     # Registros siguientes para decidir si un salto se revierte  # MODIFICAR AQUÍ
REGISTROS_DIA_ESPERADOS  <- 96    # 24 h x 4 registros por hora                        # MODIFICAR AQUÍ


# -----------------------------------------------------------------------------
# 6b. PARÁMETROS DEL ANÁLISIS EXPLORATORIO (v0.3.0)   # CONFIGURACIÓN DEL USUARIO
# -----------------------------------------------------------------------------
# Solo describen la serie; no modifican ni eliminan datos.
VENTANA_VOLATILIDAD_DIAS       <- 30    # Ventana (días) de la desviación móvil de los cambios %   # MODIFICAR AQUÍ
PERCENTIL_VOLATILIDAD_ALTA     <- 0.90  # Volatilidad >= este percentil = episodio "alta"        # MODIFICAR AQUÍ
PERCENTIL_ESTABILIDAD          <- 0.25  # Volatilidad <= este percentil = episodio "estable"     # MODIFICAR AQUÍ
MIN_DIAS_EPISODIO              <- 7     # Un episodio debe durar al menos estos días             # MODIFICAR AQUÍ
REZAGO_MAX_CORRELACION_CRUZADA <- 7     # Rezagos (días) de la correlación cruzada: -7 ... +7    # MODIFICAR AQUÍ


# -----------------------------------------------------------------------------
# 6c. PARÁMETROS DEL ANÁLISIS TEMPORAL (v0.4.0)       # CONFIGURACIÓN DEL USUARIO
# -----------------------------------------------------------------------------
# Las pruebas estadísticas que orientan la elección de modelos se calculan, por
# defecto, SOLO con el conjunto de entrenamiento, para no usar información de
# validación ni de prueba (evita "fuga de información").
NIVEL_SIGNIFICANCIA              <- 0.05                # MODIFICAR AQUÍ (0.05 = 5 %)
BASE_INFERENCIA                  <- "entrenamiento"     # MODIFICAR AQUÍ ("entrenamiento" o "completa")
REZAGO_MAX_ACF                   <- 40                  # MODIFICAR AQUÍ (rezagos de ACF/PACF, en días)
REZAGOS_LJUNG_BOX                <- c(7, 14, 30)        # MODIFICAR AQUÍ (rezagos de la prueba de Ljung-Box)
PERIODOS_ESTACIONALES_CANDIDATOS <- c(7, 30)            # MODIFICAR AQUÍ (7 = semanal, 30 = aprox. mensual)
MAX_PUNTOS_QUIEBRE               <- 5                   # MODIFICAR AQUÍ (máximo de quiebres de nivel a buscar)
TAMANO_MIN_SEGMENTO_QUIEBRE      <- 0.15                # MODIFICAR AQUÍ (fracción mínima de la serie por segmento)

if (!BASE_INFERENCIA %in% c("entrenamiento", "completa")) {
  stop("BASE_INFERENCIA debe ser 'entrenamiento' o 'completa'. Revise la sección 6c de configuracion/config.R", call. = FALSE)
}


# -----------------------------------------------------------------------------
# 7. DIRECTORIOS DE RESULTADOS                   # NO MODIFICAR SI NO ES NECESARIO
# -----------------------------------------------------------------------------
DIR_DATOS_ORIGINALES <- file.path(DIR_PROYECTO, "datos", "originales")
DIR_DATOS_PROCESADOS <- file.path(DIR_PROYECTO, "datos", "procesados")
DIR_RESULTADOS       <- file.path(DIR_PROYECTO, "resultados")
DIR_GRAFICOS         <- file.path(DIR_RESULTADOS, "graficos")
DIR_TABLAS           <- file.path(DIR_RESULTADOS, "tablas")
DIR_MODELOS          <- file.path(DIR_RESULTADOS, "modelos")
DIR_PRONOSTICOS      <- file.path(DIR_RESULTADOS, "pronosticos")
DIR_BITACORA         <- file.path(DIR_PROYECTO, "bitacora")
DIR_DOCUMENTACION    <- file.path(DIR_PROYECTO, "documentacion")


# -----------------------------------------------------------------------------
# 8. GRÁFICOS                                    # CONFIGURACIÓN DEL USUARIO
# -----------------------------------------------------------------------------
GRAFICO_ANCHO_PULGADAS <- 11     # MODIFICAR AQUÍ
GRAFICO_ALTO_PULGADAS  <- 6.5    # MODIFICAR AQUÍ
GRAFICO_RESOLUCION_DPI <- 150    # MODIFICAR AQUÍ

# Paleta fija y consistente en todo el proyecto (accesible)   # MODIFICAR AQUÍ
COLORES_VARIABLES <- c(
  oficial_compra  = "#1B4F72",
  oficial_venta   = "#5DADE2",
  paralelo_compra = "#B03A2E",
  paralelo_venta  = "#E59866"
)


# -----------------------------------------------------------------------------
# 9. DASHBOARD (se usa desde v0.8.0)             # CONFIGURACIÓN DEL USUARIO
# -----------------------------------------------------------------------------
DASHBOARD_TITULO          <- "Dashboard de Análisis y Pronóstico del Dólar en Bolivia"  # MODIFICAR AQUÍ
DASHBOARD_TEMA_BOOTSTRAP  <- "flatly"    # MODIFICAR AQUÍ (tema de bslib)
DASHBOARD_COLOR_PRIMARIO  <- "#1B4F72"   # MODIFICAR AQUÍ
DASHBOARD_ABRIR_NAVEGADOR <- TRUE        # MODIFICAR AQUÍ


# -----------------------------------------------------------------------------
# 9b. PROYECTO FINAL (se usa desde v1.0.0)       # CONFIGURACIÓN DEL USUARIO
# -----------------------------------------------------------------------------
FINAL_EJECUTAR_PIPELINE   <- FALSE   # MODIFICAR AQUÍ (TRUE = vuelve a ejecutar v0.1.0 a v0.8.0 en orden antes de armar el informe; tarda ~1 minuto)
FINAL_RENDERIZAR_INFORMES <- TRUE    # MODIFICAR AQUÍ (TRUE = genera los informes HTML desde los .Rmd)
FINAL_ABRIR_INFORMES      <- TRUE    # MODIFICAR AQUÍ (TRUE = abre el informe final en el navegador al terminar, solo en RStudio)


# -----------------------------------------------------------------------------
# 10. FUNCIONES DE APOYO DE LA CONFIGURACIÓN     # NO MODIFICAR SI NO ES NECESARIO
# -----------------------------------------------------------------------------

# Devuelve la ruta del CSV. Si el archivo no existe en la ubicación configurada,
# abre una ventana de Windows para que usted lo seleccione manualmente.
obtener_ruta_csv <- function(ruta = RUTA_CSV) {
  if (file.exists(ruta)) {
    return(ruta)
  }
  message("No se encontró el CSV en: ", ruta)
  if (interactive()) {
    message("Se abrirá una ventana para que seleccione el archivo '", ARCHIVO_CSV, "'.")
    ruta_elegida <- file.choose()
    return(normalizePath(ruta_elegida, winslash = "/", mustWork = TRUE))
  }
  stop("El CSV no existe en la ruta configurada y la sesión no es interactiva. ",
       "Copie el archivo a 'datos/originales/' o corrija ARCHIVO_CSV en config.R.",
       call. = FALSE)
}

# Crea las carpetas de resultados si todavía no existen (nunca borra nada).
crear_directorios_proyecto <- function() {
  carpetas <- c(DIR_DATOS_PROCESADOS, DIR_GRAFICOS, DIR_TABLAS, DIR_MODELOS,
                DIR_PRONOSTICOS, DIR_BITACORA, DIR_DOCUMENTACION)
  for (carpeta in carpetas) {
    if (!dir.exists(carpeta)) dir.create(carpeta, recursive = TRUE)
  }
  invisible(carpetas)
}

# Verifica que los paquetes necesarios estén instalados y explica cómo instalarlos.
verificar_paquetes <- function(paquetes) {
  faltan <- paquetes[!vapply(paquetes, requireNamespace, logical(1), quietly = TRUE)]
  if (length(faltan) > 0) {
    stop(
      "Faltan paquetes de R: ", paste(faltan, collapse = ", "), ".\n",
      "Solución: copie y ejecute en la CONSOLA de RStudio esta línea:\n",
      "install.packages(c(", paste0('"', faltan, '"', collapse = ", "), "))\n",
      "Luego ejecute el script otra vez.",
      call. = FALSE
    )
  }
  invisible(TRUE)
}

message("Configuración cargada. Proyecto en: ", DIR_PROYECTO)
