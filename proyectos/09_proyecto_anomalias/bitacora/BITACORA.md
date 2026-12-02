# Bitácora del proyecto: detección de anomalías en R

Cada sección es una versión inmutable del proyecto. El script de cada
versión está guardado en `bitacora/versiones/` y se incluye completo
al final de su entrada. Las correcciones se registran como versiones nuevas.

## v01 — Configuración, carga y diagnóstico
- Fecha y hora: 2026-11-22 11:28 (America/La_Paz)
- Script: bitacora/versiones/v01_20261122_carga_diagnostico.R  (md5: 4615d80a905d2c2ac297695dbda999de)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Crear la estructura del proyecto, cargar dataset_limpio.csv y diagnosticar su calidad, verificando con código los hallazgos previos.
- Cambios respecto a la versión inicial (líneas añadidas: 300, eliminadas: 0):
  - Añadido: estructura de carpetas, proyecto_anomalias.Rproj y archivo .here
  - Añadido: R/00_config.R (semilla, rutas, paquetes, columnas, umbrales del apunte, colores)
  - Añadido: R/utils_bitacora.R con registrar_version(), verificar_bitacora(), leer_bitacora()
  - Añadido: R/utils_graficos.R (tema y guardado de figuras); utils_preproceso.R y utils_metodos.R como reservas
  - Añadido: scripts/v01_carga_diagnostico.R (carga, diagnóstico, 28 verificaciones, 3 figuras, 7 tablas)
- Decisiones y justificación:
  - data/raw/dataset_limpio.csv queda de solo lectura: nunca se modifica el original.
  - id_boleta se lee como entero, las 4 numéricas como decimal y el resto como texto, para validar que las binarias solo tengan Si/No antes de recodificar (v02).
  - Los atípicos de Tukey se calculan con quantile() tipo 7 (el de R por defecto). Se comprobó que boxplot.stats() (que usa bisagras) da el mismo conteo de atípicos leves en las 4 variables numéricas (94, 1048, 0 y 0).
  - No se elimina ninguna fila: en esta fase solo se diagnostica.
- Parámetros:
  - semilla: 123
  - zona_horaria: America/La_Paz
  - tukey: 1.5, 3.0
  - z: 2
  - lof: 1.5
  - minPts: 10
  - pct_gmm: 0.05
- Resultados clave:
  - filas: 5032
  - columnas: 15
  - perdidos: 0
  - id_unico: TRUE
  - filas_duplicadas: 1974
  - perfiles_unicos: 3058
  - pct_megas_55: 54.3
  - tukey_megas_leve_y_extremo: 1048
  - tukey_megas_extremo: 1035
  - hallazgos_coinciden: 28/28
- Problemas encontrados y solución:
  - pacman no estaba instalado ni se pudo instalar en este entorno; cargar_paquetes() usó install.packages() + library() como alternativa.
- Próximo paso: v02: exploración y preparación (Si/No a factor y 0/1, log1p, estandarización, perfiles únicos, escenarios E1, E2 y E3).
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v01_carga_diagnostico.R
# v01 — Configuración, carga y diagnóstico de calidad de datos
# =============================================================================
# Qué hace:
#   1. Carga el CSV original (solo lectura) y valida su estructura.
#   2. Diagnostica la calidad: tipos, perdidos, id_boleta, rangos, duplicados y
#      valores repetidos.
#   3. COMPRUEBA CON CÓDIGO los hallazgos que se anotaron al diseñar el proyecto
#      (no se dan por ciertos hasta verificarlos).
#   4. Guarda tablas y figuras en outputs/ y registra la versión en la bitácora.
# Cómo ejecutarlo: abre proyecto_anomalias.Rproj y corre este script completo.
# =============================================================================

source(here::here("R", "00_config.R"),      encoding = "UTF-8")
source(here::here("R", "utils_graficos.R"), encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"), encoding = "UTF-8")

# -----------------------------------------------------------------------------
# 1. Carga del dataset original (nunca se modifica data/raw)
# -----------------------------------------------------------------------------
# id_boleta como entero, las 4 variables numéricas como decimal y todo lo demás
# como texto (así se puede validar que las binarias solo contengan "Si" o "No"
# ANTES de recodificarlas en v02).
tipos <- do.call(readr::cols, c(
  list(.default = readr::col_character(), id_boleta = readr::col_integer()),
  setNames(rep(list(readr::col_double()), length(COLS_NUM)), unname(COLS_NUM))
))

# read_csv() reconoce y elimina el BOM de UTF-8 que trae este archivo
datos <- readr::read_csv(RUTAS$raw, col_types = tipos, show_col_types = FALSE)

stopifnot(nrow(readr::problems(datos)) == 0)                       # sin problemas de lectura
stopifnot(all(c(COL_ID, COLS_NUM, COLS_BIN) %in% names(datos)))    # están todas las columnas
message("Dataset cargado: ", nrow(datos), " filas x ", ncol(datos), " columnas")

# -----------------------------------------------------------------------------
# 2. Diagnóstico de calidad
# -----------------------------------------------------------------------------

# 2.1 Tipos, perdidos y valores únicos por columna
calidad_columnas <- dplyr::tibble(
  columna    = names(datos),
  tipo       = vapply(datos, function(x) class(x)[1], character(1)),
  n_perdidos = unname(colSums(is.na(datos))),
  n_vacios   = unname(vapply(datos, function(x) if (is.character(x)) sum(x == "", na.rm = TRUE) else 0L, integer(1))),
  n_unicos   = unname(vapply(datos, dplyr::n_distinct, integer(1)))
)

# 2.2 Identificador de la boleta
id <- datos[[COL_ID]]
diagnostico_id <- dplyr::tibble(
  id_unico    = !anyDuplicated(id),     # TRUE si no hay ids repetidos
  id_min      = min(id),
  id_max      = max(id),
  id_ordenado = !is.unsorted(id),       # TRUE si ya viene ordenado
  n_saltos    = sum(diff(id) > 1L)      # cuántas veces la numeración se salta números
)

# 2.3 Resumen de las 4 variables numéricas
resumir_numerica <- function(alias) {
  x    <- datos[[COLS_NUM[[alias]]]]
  moda <- as.numeric(names(sort(table(x), decreasing = TRUE))[1])
  dplyr::tibble(
    alias      = alias,
    variable   = COLS_NUM[[alias]],
    n          = length(x),
    minimo     = min(x),
    q1         = quantile(x, 0.25, names = FALSE),   # quantile() tipo 7 (el de R por defecto)
    mediana    = median(x),
    q3         = quantile(x, 0.75, names = FALSE),
    maximo     = max(x),
    media      = mean(x),
    desv_est   = sd(x),
    iqr        = IQR(x),
    mad_bruto  = median(abs(x - median(x))),          # MAD sin escalar: si es 0, el z robusto no existe
    moda       = moda,
    pct_moda   = round(100 * mean(x == moda), 2)
  )
}
resumen_numericas <- dplyr::bind_rows(lapply(names(COLS_NUM), resumir_numerica))

# 2.4 Resumen de las 10 variables Si/No (se valida que solo existan "Si" y "No")
resumir_binaria <- function(alias) {
  x <- datos[[COLS_BIN[[alias]]]]
  dplyr::tibble(
    alias       = alias,
    variable    = COLS_BIN[[alias]],
    valores     = paste(sort(unique(x)), collapse = "/"),
    n_si        = sum(x == "Si"),
    pct_si      = round(100 * mean(x == "Si"), 1),
    solo_si_no  = all(x %in% c("Si", "No"))
  )
}
resumen_binarias <- dplyr::bind_rows(lapply(names(COLS_BIN), resumir_binaria))
stopifnot(all(resumen_binarias$solo_si_no))

# 2.5 Duplicados: filas idénticas si se ignora id_boleta
perfiles       <- datos[setdiff(names(datos), COL_ID)]
n_dup_filas    <- sum(duplicated(perfiles))                    # filas que repiten a una anterior
n_perfiles_uni <- nrow(dplyr::distinct(perfiles))              # perfiles distintos
frec_perfiles  <- dplyr::count(perfiles, dplyr::across(dplyr::everything()), sort = TRUE)
max_repeticion <- frec_perfiles$n[1]                           # cuántas veces se repite el perfil más común

diagnostico_duplicados <- dplyr::tibble(
  filas_totales      = nrow(datos),
  filas_duplicadas   = n_dup_filas,
  perfiles_unicos    = n_perfiles_uni,
  pct_duplicadas     = round(100 * n_dup_filas / nrow(datos), 1),
  max_repeticion     = max_repeticion
)

# 2.6 Valores muy repetidos en pago y megas (posibles códigos o valores por defecto)
top_valores <- function(alias, n = 8) {
  x <- datos[[COLS_NUM[[alias]]]]
  t <- head(sort(table(x), decreasing = TRUE), n)
  dplyr::tibble(alias = alias, valor = as.numeric(names(t)), n = as.integer(t),
                pct = round(100 * as.integer(t) / length(x), 2))
}
valores_repetidos <- dplyr::bind_rows(top_valores("megas"), top_valores("pago"))

# -----------------------------------------------------------------------------
# 3. Verificación con código de los hallazgos anotados al diseñar el proyecto
# -----------------------------------------------------------------------------
# Se trabaja con nombres cortos (alias) para que las fórmulas sean legibles.
corto <- c(COLS_NUM, COLS_BIN)
d <- datos
names(d)[match(corto, names(d))] <- names(corto)

conteo_tukey <- function(x, k) {            # atípicos fuera de [Q1 - k*IQR, Q3 + k*IQR]
  q <- quantile(x, c(0.25, 0.75), names = FALSE)
  i <- q[2] - q[1]
  sum(x < q[1] - k * i | x > q[2] + k * i)
}
conteo_z <- function(x, umbral) sum(abs((x - mean(x)) / sd(x)) > umbral)

hallazgo <- function(descripcion, esperado, obtenido, tolerancia = 0) {
  dplyr::tibble(hallazgo = descripcion, esperado = esperado, obtenido = obtenido,
                coincide = abs(esperado - obtenido) <= tolerancia + 1e-9)
}

hallazgos <- dplyr::bind_rows(
  hallazgo("Filas del dataset", 5032, nrow(d)),
  hallazgo("Columnas del dataset", 15, ncol(d)),
  hallazgo("Valores perdidos (total)", 0, sum(is.na(d))),
  hallazgo("id_boleta: saltos en la numeración", 88, sum(diff(d$id_boleta) > 1)),
  hallazgo("q039 = 55 (filas)", 2731, sum(d$megas == 55)),
  hallazgo("q039 = 55 (% de filas)", 54.3, round(100 * mean(d$megas == 55), 1), 0.05),
  hallazgo("q039 <= 60 (% de filas)", 79, round(100 * mean(d$megas <= 60)), 0.5),
  hallazgo("q039: atípicos Tukey 1.5*IQR (leves + extremos)", 1048, conteo_tukey(d$megas, 1.5)),
  hallazgo("q039: atípicos Tukey 3*IQR (extremos)", 1035, conteo_tukey(d$megas, 3)),
  hallazgo("q039: MAD sin escalar", 0, median(abs(d$megas - median(d$megas)))),
  hallazgo("q038: atípicos Tukey 1.5*IQR", 94, conteo_tukey(d$pago, 1.5)),
  hallazgo("q038: atípicos Tukey 3*IQR", 7, conteo_tukey(d$pago, 3)),
  hallazgo("q038: |z| > 2", 195, conteo_z(d$pago, 2)),
  hallazgo("q043: atípicos Tukey 1.5*IQR", 0, conteo_tukey(d$dias_int, 1.5)),
  hallazgo("q102: atípicos Tukey 1.5*IQR", 0, conteo_tukey(d$dias_redes, 1.5)),
  hallazgo("q102: |z| > 2", 287, conteo_z(d$dias_redes, 2)),
  hallazgo("Filas duplicadas (sin id_boleta)", 1974, n_dup_filas),
  hallazgo("Perfiles únicos (sin id_boleta)", 3058, n_perfiles_uni),
  hallazgo("Incoherencia: días de redes > días de internet", 946, sum(d$dias_redes > d$dias_int)),
  hallazgo("Incoherencia: trámite completo en línea sin buscar información", 111,
           sum(d$tram_comp == "Si" & d$tram_info == "No")),
  hallazgo("Incoherencia: transferencia sin consultar saldos", 62,
           sum(d$banco_transf == "Si" & d$banco_saldo == "No")),
  hallazgo("Incoherencia: paga desde cuenta sin consultar saldos ni transferir", 70,
           sum(d$banco_pagos == "Si" & d$banco_saldo == "No" & d$banco_transf == "No")),
  hallazgo("Coherente: sin redes (q099 = No) pero con días de redes > 0", 0,
           sum(d$redes == "No" & d$dias_redes > 0)),
  hallazgo("Coherente: con redes (q099 = Si) pero 0 días de redes", 0,
           sum(d$redes == "Si" & d$dias_redes == 0)),
  hallazgo("Spearman q043 con q102", 0.65, round(cor(d$dias_int, d$dias_redes, method = "spearman"), 2), 0.005),
  hallazgo("Spearman q038 con q039", 0.24, round(cor(d$pago, d$megas, method = "spearman"), 2), 0.005),
  hallazgo("Filas con pago > 200 y megas = 55", 7, sum(d$pago > 200 & d$megas == 55)),
  hallazgo("Filas con megas >= 2000", 132, sum(d$megas >= 2000))
)

n_coinciden <- sum(hallazgos$coincide)
message("Hallazgos verificados: ", n_coinciden, " de ", nrow(hallazgos), " coinciden con lo anotado")
if (n_coinciden < nrow(hallazgos)) {
  warning("Hay hallazgos que NO coinciden. Revisa outputs/tablas/v01_hallazgos_verificados.csv")
  print(hallazgos[!hallazgos$coincide, ])
}

# -----------------------------------------------------------------------------
# 4. Figuras de apoyo (azul = normal; aquí aún no se marca ninguna anomalía)
# -----------------------------------------------------------------------------
pct_55 <- round(100 * mean(d$megas == 55), 1)

g_megas <- valores_repetidos %>%
  dplyr::filter(alias == "megas") %>%
  ggplot2::ggplot(ggplot2::aes(x = stats::reorder(factor(valor), -n), y = n)) +
  ggplot2::geom_col(fill = COLOR_NORMAL) +
  ggplot2::geom_text(ggplot2::aes(label = paste0(pct, " %")), vjust = -0.3, size = 3.5) +
  ggplot2::labs(
    title    = "q039 (megas): los valores más repetidos",
    subtitle = sprintf("El valor 55 concentra el %.1f %% de las filas", pct_55),
    x = "Megas promedio (valor declarado)", y = "Número de filas"
  ) +
  tema_proyecto()
guardar_figura(g_megas, "v01_megas_valores_repetidos.png")

g_pago <- ggplot2::ggplot(d, ggplot2::aes(x = pago)) +
  ggplot2::geom_histogram(binwidth = 10, fill = COLOR_NORMAL, color = "white") +
  ggplot2::labs(
    title    = "q038: pago mensual promedio por internet",
    subtitle = "Histograma con intervalos de 10",
    x = "Pago mensual", y = "Número de filas"
  ) +
  tema_proyecto()
guardar_figura(g_pago, "v01_pago_histograma.png")

g_bin <- ggplot2::ggplot(resumen_binarias,
                         ggplot2::aes(x = stats::reorder(alias, pct_si), y = pct_si)) +
  ggplot2::geom_col(fill = COLOR_NORMAL) +
  ggplot2::geom_text(ggplot2::aes(label = paste0(pct_si, " %")), hjust = -0.1, size = 3.5) +
  ggplot2::coord_flip(ylim = c(0, 105)) +
  ggplot2::labs(
    title = "Porcentaje de respuestas \"Si\" por variable",
    x = NULL, y = "% de filas con \"Si\""
  ) +
  tema_proyecto()
guardar_figura(g_bin, "v01_binarias_pct_si.png")

# -----------------------------------------------------------------------------
# 5. Guardar tablas de salida
# -----------------------------------------------------------------------------
guardar_tabla <- function(tabla, nombre) {
  readr::write_csv(tabla, file.path(RUTAS$tablas, nombre))
}
guardar_tabla(calidad_columnas,        "v01_calidad_columnas.csv")
guardar_tabla(diagnostico_id,          "v01_diagnostico_id.csv")
guardar_tabla(resumen_numericas,       "v01_resumen_numericas.csv")
guardar_tabla(resumen_binarias,        "v01_resumen_binarias.csv")
guardar_tabla(diagnostico_duplicados,  "v01_diagnostico_duplicados.csv")
guardar_tabla(valores_repetidos,       "v01_valores_repetidos.csv")
guardar_tabla(hallazgos,               "v01_hallazgos_verificados.csv")

# -----------------------------------------------------------------------------
# 6. Resumen en consola
# -----------------------------------------------------------------------------
cat("\n=========== DIAGNÓSTICO v01 ===========\n")
cat("Filas x columnas      :", nrow(datos), "x", ncol(datos), "\n")
cat("Valores perdidos      :", sum(is.na(datos)), "\n")
cat("id_boleta único       :", diagnostico_id$id_unico,
    "| rango", diagnostico_id$id_min, "a", diagnostico_id$id_max,
    "| saltos:", diagnostico_id$n_saltos, "\n")
cat("Filas duplicadas      :", n_dup_filas, "(", diagnostico_duplicados$pct_duplicadas,
    "%) | perfiles únicos:", n_perfiles_uni, "\n")
cat("q039 igual a 55       :", pct_55, "% de las filas\n")
cat("Hallazgos verificados :", n_coinciden, "de", nrow(hallazgos), "\n")
print(as.data.frame(resumen_numericas[, c("alias", "minimo", "q1", "mediana", "q3", "maximo", "mad_bruto", "pct_moda")]))

# -----------------------------------------------------------------------------
# 7. Registro de la versión en la bitácora
# -----------------------------------------------------------------------------
# Si pacman no está disponible, se anota como problema (y cómo se resolvió)
problema_pacman <- if (requireNamespace("pacman", quietly = TRUE)) {
  "Ninguno relevante en esta ejecución."
} else {
  "pacman no estaba instalado ni se pudo instalar en este entorno; cargar_paquetes() usó install.packages() + library() como alternativa."
}

if (!version_registrada("v01")) {
  registrar_version(
    version  = "v01",
    titulo   = "Configuración, carga y diagnóstico",
    script   = "scripts/v01_carga_diagnostico.R",
    objetivo = "Crear la estructura del proyecto, cargar dataset_limpio.csv y diagnosticar su calidad, verificando con código los hallazgos previos.",
    cambios  = c(
      "Añadido: estructura de carpetas, proyecto_anomalias.Rproj y archivo .here",
      "Añadido: R/00_config.R (semilla, rutas, paquetes, columnas, umbrales del apunte, colores)",
      "Añadido: R/utils_bitacora.R con registrar_version(), verificar_bitacora(), leer_bitacora()",
      "Añadido: R/utils_graficos.R (tema y guardado de figuras); utils_preproceso.R y utils_metodos.R como reservas",
      "Añadido: scripts/v01_carga_diagnostico.R (carga, diagnóstico, 28 verificaciones, 3 figuras, 7 tablas)"
    ),
    decisiones = c(
      "data/raw/dataset_limpio.csv queda de solo lectura: nunca se modifica el original.",
      "id_boleta se lee como entero, las 4 numéricas como decimal y el resto como texto, para validar que las binarias solo tengan Si/No antes de recodificar (v02).",
      "Los atípicos de Tukey se calculan con quantile() tipo 7 (el de R por defecto). Se comprobó que boxplot.stats() (que usa bisagras) da el mismo conteo de atípicos leves en las 4 variables numéricas (94, 1048, 0 y 0).",
      "No se elimina ninguna fila: en esta fase solo se diagnostica."
    ),
    parametros = list(semilla = SEMILLA, zona_horaria = ZONA_HORARIA,
                      tukey = c(UMBRALES$tukey_leve, UMBRALES$tukey_extremo),
                      z = UMBRALES$z, lof = UMBRALES$lof, minPts = UMBRALES$minPts,
                      pct_gmm = UMBRALES$pct_gmm),
    resultados = list(
      filas = nrow(datos), columnas = ncol(datos), perdidos = sum(is.na(datos)),
      id_unico = diagnostico_id$id_unico, filas_duplicadas = n_dup_filas,
      perfiles_unicos = n_perfiles_uni, pct_megas_55 = pct_55,
      tukey_megas_leve_y_extremo = conteo_tukey(d$megas, 1.5),
      tukey_megas_extremo = conteo_tukey(d$megas, 3),
      hallazgos_coinciden = sprintf("%d/%d", n_coinciden, nrow(hallazgos))
    ),
    problemas = problema_pacman,
    siguiente = "v02: exploración y preparación (Si/No a factor y 0/1, log1p, estandarización, perfiles únicos, escenarios E1, E2 y E3)."
  )
} else {
  message("La versión v01 ya estaba registrada: se omite el registro (los resultados sí se recalcularon).")
}
````

---

## v02 — Exploración y preparación
- Fecha y hora: 2026-11-22 11:51 (America/La_Paz)
- Script: bitacora/versiones/v02_20261122_exploracion_preparacion.R  (md5: 6de0d53651660ff8b9b5ba45b69b763b)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Recodificar, transformar y estandarizar los datos, explorar distribuciones y correlaciones, y construir los escenarios E1, E2 y E3 con sus perfiles únicos.
- Cambios respecto a v01 (líneas añadidas: 352, eliminadas: 234):
  - Añadido: scripts/v02_exploracion_preparacion.R (recodificación, log1p, EDA, perfiles únicos, escenarios, diccionario)
  - Modificado: R/utils_preproceso.R, que pasa de reserva a tener leer_datos_crudos(), renombrar_alias(), asimetria(), crear_perfiles_unicos() y calcular_gower()
  - Añadido: data/processed/ con datos_preparados (.rds y .csv), escenarios.rds y diccionario_variables.csv
  - Añadido: 6 figuras y 8 tablas v02_* en outputs/
- Decisiones y justificación:
  - Las binarias se guardan como factor (No, Si) y como 0/1; no se elimina ninguna fila y el 55 de q039 se marca (megas_es_55), no se borra. No hubo respuesta sobre su significado: se asume 'posible valor por defecto' hasta que se confirme.
  - log1p solo en pago y megas (las dos con asimetría alta); los días (0 a 7) no se transforman.
  - La estandarización usa las 5 032 filas (no los perfiles únicos), para que la media y la desviación representen a la muestra real.
  - CORRECCIÓN a lo propuesto antes: LOF necesita perfiles únicos (los duplicados dan distancia 0), pero GMM no. Por eso cada escenario guarda la matriz completa (X_completa) y la de perfiles únicos (X_unica) con su frecuencia. GMM usará la completa en v05; LOF usará la única en v06.
  - E1 tiene sus propios perfiles únicos (se definen con las 4 numéricas); E2 y E3 comparten los de las 14 variables.
  - PCA de las binarias con variables estandarizadas (cada una pesa igual) y puntuaciones sin re-estandarizar, para conservar el peso relativo de cada componente.
  - La matriz de Gower no se guarda (31 MB): se recalcula con calcular_gower() en v06 (tarda unos 1 s).
- Parámetros:
  - semilla: 123
  - varianza_pca: 0.9
  - transformacion: log1p en pago y megas
  - estandarizacion: (x - media) / desv. est. sobre las 5 032 filas
  - pca: prcomp(center = TRUE, scale. = TRUE)
  - gower: cluster::daisy(metric = 'gower')
- Resultados clave:
  - filas: 5032
  - asimetria_pago: 1.17 -> -0.43
  - asimetria_megas: 3.70 -> 2.12
  - perfiles_unicos_E1: 1834
  - perfiles_unicos_E2_E3: 3058
  - componentes_pca: 8
  - varianza_pca_acumulada: 92
  - dimensiones_E1_E2_E3: 4/12/14
  - filas_en_perfiles_repetidos_E2: 2716
  - gower_segundos: 1.2
  - gower_distancia_minima: 0.00013
  - megas_igual_55: 2731
- Problemas encontrados y solución:
  - El PCA de las 10 binarias necesita 8 componentes para el 90 % (solo baja de 10 a 8): hay poca redundancia entre ellas. E2 queda con 12 dimensiones; como el apunte advierte que GMM sufre en alta dimensión, en v05 se compararán modelos de covarianza restringida.
  - Con solo 4 variables numéricas, E1 tiene muchas filas repetidas (ver pct_filas_repetidas en v02_escenarios_resumen.csv): los LOF de E1 se calcularán sobre perfiles únicos y se informará la frecuencia de cada perfil.
- Próximo paso: v03: atípicos univariados (boxplot, Tukey 1,5 y 3, z-score, Grubbs), con el tratamiento especial de q039.
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v02_exploracion_preparacion.R
# v02 — Exploración y preparación de datos
# =============================================================================
# Qué hace:
#   1. Recodifica las 10 variables Si/No a factor (No/Si) y a 0/1.
#   2. Aplica log1p a q038 (pago) y q039 (megas) y mide cuánto baja la asimetría.
#   3. Explora distribuciones y correlaciones (Spearman) con figuras.
#   4. Agrupa filas idénticas en "perfiles únicos" (con su frecuencia).
#   5. Construye los tres escenarios de modelado:
#        E1: 4 variables numéricas (log1p en pago y megas) estandarizadas.
#        E2: E1 + las 10 binarias reducidas con PCA hasta explicar el 90 %.
#        E3: las 14 variables sin transformar a matriz, para distancia de Gower
#            (se usará solo con LOF en v06).
#   6. Guarda los datos preparados, los escenarios y un diccionario de variables
#      en data/processed/, y registra la versión en la bitácora.
# Requiere haber corrido antes v01 (usa su tabla de duplicados como control cruzado).
# Cómo ejecutarlo: abre proyecto_anomalias.Rproj y corre este script completo.
# =============================================================================

source(here::here("R", "00_config.R"),        encoding = "UTF-8")
source(here::here("R", "utils_preproceso.R"), encoding = "UTF-8")
source(here::here("R", "utils_graficos.R"),   encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),   encoding = "UTF-8")

# El paquete 'cluster' (distancia de Gower) viene incluido con R; si faltara, se instala
if (!requireNamespace("cluster", quietly = TRUE)) install.packages("cluster")

# ---- Parámetros de esta fase -------------------------------------------------
VARIANZA_PCA <- 0.90   # varianza que deben explicar las componentes de las binarias (E2)

# -----------------------------------------------------------------------------
# 1. Carga y recodificación
# -----------------------------------------------------------------------------
datos_crudos <- leer_datos_crudos()
d <- renombrar_alias(datos_crudos)          # id_boleta + nombres cortos (pago, megas, ...)

alias_num <- names(COLS_NUM)
alias_bin <- names(COLS_BIN)
stopifnot(all(vapply(d[alias_bin], function(x) all(x %in% c("Si", "No")), logical(1))))

# Binarias como factor (No < Si) y como entero 0/1 (sufijo _01)
d_factor <- as.data.frame(lapply(d[alias_bin], function(x) factor(x, levels = c("No", "Si"))))
d01      <- as.data.frame(lapply(d[alias_bin], function(x) as.integer(x == "Si")))
names(d01) <- paste0(alias_bin, "_01")

# Transformación logarítmica (log1p = log(1 + x), definida también para 0)
pago_log  <- log1p(d$pago)
megas_log <- log1p(d$megas)

# -----------------------------------------------------------------------------
# 2. Asimetría antes y después de log1p
# -----------------------------------------------------------------------------
tabla_asimetria <- dplyr::tibble(
  variable           = alias_num,
  asimetria_original = round(c(asimetria(d$pago), asimetria(d$megas),
                               asimetria(d$dias_int), asimetria(d$dias_redes)), 3),
  asimetria_log1p    = round(c(asimetria(pago_log), asimetria(megas_log), NA, NA), 3),
  se_aplica_log1p    = c(TRUE, TRUE, FALSE, FALSE)   # días 0-7: no se transforman
)

# -----------------------------------------------------------------------------
# 3. Correlaciones (Spearman) entre las 14 variables
# -----------------------------------------------------------------------------
M <- cbind(as.matrix(d[alias_num]), as.matrix(d01))
colnames(M) <- c(alias_num, alias_bin)
cor_sp <- cor(M, method = "spearman")

cor_largo <- as.data.frame(as.table(cor_sp))
names(cor_largo) <- c("var1", "var2", "rho")
cor_largo$var1 <- factor(cor_largo$var1, levels = colnames(M))
cor_largo$var2 <- factor(cor_largo$var2, levels = rev(colnames(M)))

# -----------------------------------------------------------------------------
# 4. Dataset preparado (sin eliminar ninguna fila)
# -----------------------------------------------------------------------------
datos_prep <- dplyr::bind_cols(
  d[COL_ID],
  d[alias_num],
  dplyr::tibble(pago_log = pago_log, megas_log = megas_log),
  d_factor,
  d01,
  dplyr::tibble(megas_es_55 = d$megas == 55)   # se MARCA, no se elimina (posible valor por defecto)
)

# -----------------------------------------------------------------------------
# 5. Escenarios
# -----------------------------------------------------------------------------

# ---- E1: 4 numéricas, log1p en pago y megas, estandarizadas ----
# La estandarización usa las 5 032 filas (media y desviación de toda la muestra)
X1_cruda <- cbind(pago_log = pago_log, megas_log = megas_log,
                  dias_int = d$dias_int, dias_redes = d$dias_redes)
X1 <- scale(X1_cruda)
centro_E1 <- attr(X1, "scaled:center")
escala_E1 <- attr(X1, "scaled:scale")
attr(X1, "scaled:center") <- NULL
attr(X1, "scaled:scale")  <- NULL

p1 <- crear_perfiles_unicos(d[alias_num], X1)     # perfil = combinación de las 4 numéricas

# ---- E2: E1 + PCA de las 10 binarias (hasta VARIANZA_PCA) ----
# PCA con variables estandarizadas (scale. = TRUE): cada binaria pesa igual.
# Las puntuaciones de las componentes NO se re-estandarizan, para que cada
# componente conserve su peso relativo (la 1.ª pesa más que la 8.ª).
pca       <- prcomp(as.matrix(d01), center = TRUE, scale. = TRUE)
var_exp   <- pca$sdev^2 / sum(pca$sdev^2)
var_acum  <- cumsum(var_exp)
k_pca     <- which(var_acum >= VARIANZA_PCA)[1]
X2        <- cbind(X1, pca$x[, seq_len(k_pca), drop = FALSE])

p2 <- crear_perfiles_unicos(d[c(alias_num, alias_bin)], X2)   # perfil = las 14 variables

# ---- E3: 14 variables para distancia de Gower (solo LOF, en v06) ----
# Numéricas con log1p en pago y megas; Si/No como factor. Todas pesan igual.
df_gower <- data.frame(pago = pago_log, megas = megas_log,
                       dias_int = d$dias_int, dias_redes = d$dias_redes, d_factor)
df_gower_unico <- df_gower[p2$filas_primera, ]     # mismos perfiles únicos que E2
rownames(df_gower_unico) <- NULL

# Se calcula una vez para comprobar que funciona; NO se guarda (pesa ~31 MB)
t_gower <- system.time(g <- calcular_gower(df_gower_unico))[["elapsed"]]
gower_min    <- min(g)
gower_mediana <- median(g)
rm(g)

# ---- Resumen de escenarios ----
resumen_escenarios <- dplyr::tibble(
  escenario = c("E1", "E2", "E3"),
  descripcion = c(
    "4 numéricas (log1p en pago y megas) estandarizadas",
    sprintf("E1 + %d componentes PCA de las 10 binarias (%.1f %% de varianza)", k_pca, 100 * var_acum[k_pca]),
    "14 variables con distancia de Gower (solo LOF)"
  ),
  n_filas           = nrow(d),
  n_perfiles_unicos = c(length(p1$frecuencia), length(p2$frecuencia), length(p2$frecuencia)),
  n_dimensiones     = c(ncol(X1), ncol(X2), ncol(df_gower))
) %>%
  dplyr::mutate(pct_filas_repetidas = round(100 * (n_filas - n_perfiles_unicos) / n_filas, 1))

# -----------------------------------------------------------------------------
# 6. Controles de calidad (si algo falla, el script se detiene)
# -----------------------------------------------------------------------------
stopifnot(
  sum(p1$frecuencia) == nrow(d),                 # las frecuencias suman todas las filas
  sum(p2$frecuencia) == nrow(d),
  !anyNA(X1), !anyNA(X2), !anyNA(df_gower),      # sin perdidos
  all(abs(colMeans(X1)) < 1e-8),                 # E1 centrada
  all(abs(apply(X1, 2, sd) - 1) < 1e-8),         # E1 con desviación 1
  nrow(datos_prep) == nrow(datos_crudos),        # no se eliminó ninguna fila
  gower_min > 0                                  # los perfiles únicos están realmente separados
)

# Control cruzado con v01: los perfiles únicos deben ser los mismos que contó v01
ruta_v01 <- file.path(RUTAS$tablas, "v01_diagnostico_duplicados.csv")
if (file.exists(ruta_v01)) {
  perfiles_v01 <- readr::read_csv(ruta_v01, show_col_types = FALSE)$perfiles_unicos
  stopifnot(length(p2$frecuencia) == perfiles_v01)
  message("Control cruzado con v01: ", perfiles_v01, " perfiles únicos (coincide)")
}

# -----------------------------------------------------------------------------
# 7. Frecuencia de perfiles (E2)
# -----------------------------------------------------------------------------
clases_frec <- cut(p2$frecuencia, breaks = c(0, 1, 2, 3, 5, 10, Inf),
                   labels = c("1", "2", "3", "4-5", "6-10", "más de 10"))
tabla_frecuencia <- dplyr::tibble(clase = clases_frec, frecuencia = p2$frecuencia) %>%
  dplyr::group_by(clase) %>%
  dplyr::summarise(n_perfiles = dplyr::n(), n_filas = sum(frecuencia), .groups = "drop") %>%
  dplyr::mutate(pct_filas = round(100 * n_filas / nrow(d), 1))

filas_en_repetidos <- sum(p2$frecuencia[p2$frecuencia > 1])

perfiles_top <- dplyr::bind_cols(
  d[p2$filas_primera, c(alias_num, alias_bin)],
  dplyr::tibble(frecuencia = p2$frecuencia)
) %>%
  dplyr::arrange(dplyr::desc(frecuencia)) %>%
  dplyr::slice_head(n = 10)

# -----------------------------------------------------------------------------
# 8. Dataset preparado final: añade el perfil de cada fila
# -----------------------------------------------------------------------------
datos_prep <- dplyr::bind_cols(
  datos_prep,
  dplyr::tibble(
    id_perfil_E1   = p1$id_perfil,
    frec_perfil_E1 = p1$frecuencia[p1$id_perfil],
    id_perfil_E2   = p2$id_perfil,
    frec_perfil_E2 = p2$frecuencia[p2$id_perfil]
  )
)

# -----------------------------------------------------------------------------
# 9. Figuras (azul = normal; en esta fase aún no se marca ninguna anomalía)
# -----------------------------------------------------------------------------

# 9.1 Distribuciones de las variables continuas, originales vs log1p
largo_cont <- tidyr::pivot_longer(datos_prep[c("pago", "pago_log", "megas", "megas_log")],
                                  dplyr::everything(), names_to = "variable", values_to = "valor")
largo_cont$variable <- factor(largo_cont$variable,
  levels = c("pago", "pago_log", "megas", "megas_log"),
  labels = c("q038 pago (original)", "q038 pago (log1p)",
             "q039 megas (original)", "q039 megas (log1p)"))
g_cont <- ggplot2::ggplot(largo_cont, ggplot2::aes(x = valor)) +
  ggplot2::geom_histogram(bins = 40, fill = COLOR_NORMAL, color = "white") +
  ggplot2::facet_wrap(~ variable, scales = "free", ncol = 2) +
  ggplot2::labs(title = "Pago y megas: antes y después de log1p",
                subtitle = sprintf("Asimetría de pago: %.2f -> %.2f | megas: %.2f -> %.2f",
                                   tabla_asimetria$asimetria_original[1], tabla_asimetria$asimetria_log1p[1],
                                   tabla_asimetria$asimetria_original[2], tabla_asimetria$asimetria_log1p[2]),
                x = NULL, y = "Número de filas") +
  tema_proyecto()
guardar_figura(g_cont, "v02_distribuciones_continuas.png", ancho = 9, alto = 6)

# 9.2 Días de uso (discretas 0-7)
largo_dias <- tidyr::pivot_longer(datos_prep[c("dias_int", "dias_redes")],
                                  dplyr::everything(), names_to = "variable", values_to = "valor")
largo_dias$variable <- factor(largo_dias$variable, levels = c("dias_int", "dias_redes"),
  labels = c("q043 días de internet por semana", "q102 días de redes por semana"))
g_dias <- ggplot2::ggplot(largo_dias, ggplot2::aes(x = valor)) +
  ggplot2::geom_bar(fill = COLOR_NORMAL) +
  ggplot2::scale_x_continuous(breaks = 0:7) +
  ggplot2::facet_wrap(~ variable, ncol = 2) +
  ggplot2::labs(title = "Días de uso por semana", x = "Días", y = "Número de filas") +
  tema_proyecto()
guardar_figura(g_dias, "v02_distribuciones_dias.png", ancho = 9, alto = 4)

# 9.3 Mapa de correlaciones de Spearman (14 x 14)
g_cor <- ggplot2::ggplot(cor_largo, ggplot2::aes(x = var1, y = var2, fill = rho)) +
  ggplot2::geom_tile(color = "white") +
  ggplot2::geom_text(ggplot2::aes(label = sprintf("%.2f", rho)), size = 2.6) +
  ggplot2::scale_fill_gradient2(low = "#2c7fb8", mid = "white", high = "#e67e22",
                                midpoint = 0, limits = c(-1, 1), name = "Spearman") +
  ggplot2::labs(title = "Correlaciones de Spearman entre las 14 variables",
                subtitle = "Las binarias se usan como 0/1", x = NULL, y = NULL) +
  tema_proyecto(base_size = 11) +
  ggplot2::theme(axis.text.x = ggplot2::element_text(angle = 45, hjust = 1))
guardar_figura(g_cor, "v02_correlaciones_spearman.png", ancho = 10, alto = 8)

# 9.4 Pago frente a megas (escala logarítmica; el tamaño indica cuántas filas coinciden)
g_pm <- ggplot2::ggplot(datos_prep, ggplot2::aes(x = pago, y = megas)) +
  ggplot2::geom_count(color = COLOR_NORMAL, alpha = 0.6) +
  ggplot2::scale_x_log10() + ggplot2::scale_y_log10() +
  ggplot2::scale_size_area(max_size = 12, name = "Filas") +
  ggplot2::labs(title = "Pago mensual frente a megas consumidas",
                subtitle = "Ejes en escala logarítmica; el tamaño del punto = número de filas iguales",
                x = "q038 pago mensual", y = "q039 megas") +
  tema_proyecto()
guardar_figura(g_pm, "v02_dispersion_pago_megas.png", ancho = 8, alto = 6)

# 9.5 Días de internet frente a días de redes (la diagonal marca igualdad)
n_sobre_diag <- sum(d$dias_redes > d$dias_int)
g_dd <- ggplot2::ggplot(datos_prep, ggplot2::aes(x = dias_int, y = dias_redes)) +
  ggplot2::geom_count(color = COLOR_NORMAL, alpha = 0.6) +
  ggplot2::geom_abline(slope = 1, intercept = 0, linetype = "dashed") +
  ggplot2::scale_size_area(max_size = 12, name = "Filas") +
  ggplot2::scale_x_continuous(breaks = 0:7) + ggplot2::scale_y_continuous(breaks = 0:7) +
  ggplot2::labs(title = "Días de internet frente a días de redes",
                subtitle = sprintf("%d filas (%.1f %%) quedan sobre la diagonal: más días de redes que de internet",
                                   n_sobre_diag, 100 * n_sobre_diag / nrow(d)),
                x = "q043 días de internet", y = "q102 días de redes") +
  tema_proyecto()
guardar_figura(g_dd, "v02_dispersion_dias.png", ancho = 7, alto = 6)

# 9.6 Cuántas filas pertenecen a perfiles repetidos (E2)
g_frec <- ggplot2::ggplot(tabla_frecuencia, ggplot2::aes(x = clase, y = n_filas)) +
  ggplot2::geom_col(fill = COLOR_NORMAL) +
  ggplot2::geom_text(ggplot2::aes(label = paste0(n_perfiles, " perfiles")), vjust = -0.4, size = 3.5) +
  ggplot2::scale_y_continuous(expand = ggplot2::expansion(mult = c(0, 0.12))) +
  ggplot2::labs(title = "Filas según cuántas veces se repite su perfil (14 variables)",
                subtitle = sprintf("%d de %d filas (%.1f %%) pertenecen a un perfil que aparece más de una vez",
                                   filas_en_repetidos, nrow(d), 100 * filas_en_repetidos / nrow(d)),
                x = "Veces que aparece el perfil", y = "Número de filas") +
  tema_proyecto()
guardar_figura(g_frec, "v02_frecuencia_perfiles.png", ancho = 8, alto = 5)

# -----------------------------------------------------------------------------
# 10. Diccionario de variables
# -----------------------------------------------------------------------------
desc_num <- c(pago = "Pago mensual promedio por el servicio de internet",
              megas = "Megas que consume en promedio",
              dias_int = "Días por semana que usa internet",
              dias_redes = "Días por semana que usa redes sociales")
desc_bin <- c(tram_info = "Busca información de trámites en internet",
              tram_comp = "Completa trámites totalmente por internet",
              curso = "Ha hecho cursos, diplomados o maestrías por internet",
              compra = "Ha comprado por internet",
              venta = "Ha vendido ofreciendo por internet",
              banco_saldo = "Consulta saldos o movimientos del banco",
              banco_transf = "Hace transferencias bancarias",
              banco_pagos = "Paga servicios o productos desde su cuenta",
              redes = "Usa redes sociales",
              correo = "Usa correo electrónico")

fila_dic <- function(nombre, tipo, origen, transformacion, descripcion) {
  dplyr::tibble(nombre = nombre, tipo = tipo, origen = origen,
                transformacion = transformacion, descripcion = descripcion)
}
diccionario <- dplyr::bind_rows(
  fila_dic(COL_ID, "entero", COL_ID, "ninguna", "Identificador de la boleta (no se usa en los modelos)"),
  dplyr::bind_rows(lapply(alias_num, function(a)
    fila_dic(a, "numérica", COLS_NUM[[a]], "ninguna (valor original)", desc_num[[a]]))),
  fila_dic("pago_log", "numérica", COLS_NUM[["pago"]], "log1p(pago)", "Pago mensual en escala logarítmica"),
  fila_dic("megas_log", "numérica", COLS_NUM[["megas"]], "log1p(megas)", "Megas en escala logarítmica"),
  dplyr::bind_rows(lapply(alias_bin, function(a)
    fila_dic(a, "factor (No, Si)", COLS_BIN[[a]], "texto a factor", desc_bin[[a]]))),
  dplyr::bind_rows(lapply(alias_bin, function(a)
    fila_dic(paste0(a, "_01"), "entero 0/1", COLS_BIN[[a]], "Si = 1, No = 0", paste0(desc_bin[[a]], " (0/1)")))),
  fila_dic("megas_es_55", "lógico", COLS_NUM[["megas"]], "megas == 55",
           "Marca las filas con 55 megas (posible valor por defecto). Se marca, no se elimina"),
  fila_dic("id_perfil_E1", "entero", "4 numéricas", "agrupar filas idénticas", "Número del perfil único de la fila en E1"),
  fila_dic("frec_perfil_E1", "entero", "4 numéricas", "conteo", "Cuántas filas comparten el perfil en E1"),
  fila_dic("id_perfil_E2", "entero", "14 variables", "agrupar filas idénticas", "Número del perfil único de la fila en E2 y E3"),
  fila_dic("frec_perfil_E2", "entero", "14 variables", "conteo", "Cuántas filas comparten el perfil en E2 y E3"),
  # Columnas de las matrices de los escenarios (están en escenarios.rds, no en datos_preparados)
  dplyr::bind_rows(lapply(colnames(X1), function(v)
    fila_dic(paste0("E1/E2: ", v), "numérica estandarizada", "ver pago, megas, dias_int, dias_redes",
             "(log1p si aplica) y (x - media) / desv. est.", "Columna de la matriz E1 (también primeras 4 de E2)"))),
  dplyr::bind_rows(lapply(seq_len(k_pca), function(i)
    fila_dic(paste0("E2: PC", i), "puntuación PCA", "10 binarias 0/1",
             "PCA con variables estandarizadas", sprintf("Componente %d de las binarias (%.1f %% de su varianza)", i, 100 * var_exp[i]))))
)

# Tablas de apoyo del PCA y del escalado
tabla_pca_var <- dplyr::tibble(componente = paste0("PC", seq_along(var_exp)),
                               varianza = round(pca$sdev^2, 3), pct = round(100 * var_exp, 1),
                               pct_acumulado = round(100 * var_acum, 1),
                               incluida_en_E2 = seq_along(var_exp) <= k_pca)
tabla_pca_cargas <- dplyr::bind_cols(dplyr::tibble(variable = rownames(pca$rotation)),
                                     dplyr::as_tibble(round(pca$rotation[, seq_len(k_pca), drop = FALSE], 3)))
tabla_escalado <- dplyr::tibble(variable = colnames(X1), centro = unname(centro_E1), escala = unname(escala_E1))

# -----------------------------------------------------------------------------
# 11. Guardado
# -----------------------------------------------------------------------------
dir.create(RUTAS$processed, recursive = TRUE, showWarnings = FALSE)

saveRDS(datos_prep, file.path(RUTAS$processed, "datos_preparados.rds"))
readr::write_csv(datos_prep, file.path(RUTAS$processed, "datos_preparados.csv"))
readr::write_csv(diccionario, file.path(RUTAS$processed, "diccionario_variables.csv"))

escenarios <- list(
  E1 = list(descripcion = resumen_escenarios$descripcion[1],
            variables = colnames(X1), X_completa = X1, X_unica = p1$X_unica,
            frecuencia = p1$frecuencia, id_perfil = p1$id_perfil,
            centro = centro_E1, escala = escala_E1),
  E2 = list(descripcion = resumen_escenarios$descripcion[2],
            variables = colnames(X2), X_completa = X2, X_unica = p2$X_unica,
            frecuencia = p2$frecuencia, id_perfil = p2$id_perfil,
            pca = list(rotation = pca$rotation[, seq_len(k_pca), drop = FALSE], centro = pca$center,
                       escala = pca$scale, k = k_pca, var_acumulada = var_acum)),
  E3 = list(descripcion = resumen_escenarios$descripcion[3],
            df_completo = df_gower, df_unico = df_gower_unico,
            frecuencia = p2$frecuencia, id_perfil = p2$id_perfil,
            nota = "Distancia: calcular_gower(df_unico). No se guarda en disco (31 MB)."),
  meta = list(semilla = SEMILLA, version = "v02", varianza_pca = VARIANZA_PCA)
)
saveRDS(escenarios, file.path(RUTAS$processed, "escenarios.rds"))

guardar_tabla <- function(tabla, nombre) readr::write_csv(tabla, file.path(RUTAS$tablas, nombre))
guardar_tabla(tabla_asimetria,                   "v02_asimetria_log1p.csv")
guardar_tabla(as.data.frame(cor_sp) %>% tibble::rownames_to_column("variable"),
                                                  "v02_correlaciones_spearman.csv")
guardar_tabla(tabla_pca_var,                     "v02_pca_binarias_varianza.csv")
guardar_tabla(tabla_pca_cargas,                  "v02_pca_binarias_cargas.csv")
guardar_tabla(tabla_escalado,                    "v02_parametros_escalado_E1.csv")
guardar_tabla(resumen_escenarios,                "v02_escenarios_resumen.csv")
guardar_tabla(tabla_frecuencia,                  "v02_frecuencia_perfiles.csv")
guardar_tabla(perfiles_top,                      "v02_perfiles_mas_frecuentes.csv")

# -----------------------------------------------------------------------------
# 12. Resumen en consola
# -----------------------------------------------------------------------------
cat("\n=========== PREPARACIÓN v02 ===========\n")
print(as.data.frame(tabla_asimetria))
cat("\nEscenarios:\n"); print(as.data.frame(resumen_escenarios[, c("escenario", "n_perfiles_unicos", "n_dimensiones", "pct_filas_repetidas")]))
cat(sprintf("\nPCA de binarias: %d componentes explican %.1f %% (de 10 posibles)\n", k_pca, 100 * var_acum[k_pca]))
cat(sprintf("Filas en perfiles repetidos (E2): %d de %d (%.1f %%)\n", filas_en_repetidos, nrow(d), 100 * filas_en_repetidos / nrow(d)))
cat(sprintf("Gower (3 058 perfiles): %.1f s | distancia mínima %.5f | mediana %.3f\n", t_gower, gower_min, gower_mediana))
cat("Correlación más alta (sin la diagonal):\n")
cor_sin_diag <- cor_sp; diag(cor_sin_diag) <- NA
idx <- which(abs(cor_sin_diag) == max(abs(cor_sin_diag), na.rm = TRUE), arr.ind = TRUE)[1, ]
cat(sprintf("  %s con %s: %.2f\n", rownames(cor_sp)[idx[1]], colnames(cor_sp)[idx[2]], cor_sp[idx[1], idx[2]]))

# -----------------------------------------------------------------------------
# 13. Registro de la versión en la bitácora
# -----------------------------------------------------------------------------
if (!version_registrada("v02")) {
  registrar_version(
    version  = "v02",
    titulo   = "Exploración y preparación",
    script   = "scripts/v02_exploracion_preparacion.R",
    objetivo = "Recodificar, transformar y estandarizar los datos, explorar distribuciones y correlaciones, y construir los escenarios E1, E2 y E3 con sus perfiles únicos.",
    cambios  = c(
      "Añadido: scripts/v02_exploracion_preparacion.R (recodificación, log1p, EDA, perfiles únicos, escenarios, diccionario)",
      "Modificado: R/utils_preproceso.R, que pasa de reserva a tener leer_datos_crudos(), renombrar_alias(), asimetria(), crear_perfiles_unicos() y calcular_gower()",
      "Añadido: data/processed/ con datos_preparados (.rds y .csv), escenarios.rds y diccionario_variables.csv",
      "Añadido: 6 figuras y 8 tablas v02_* en outputs/"
    ),
    decisiones = c(
      "Las binarias se guardan como factor (No, Si) y como 0/1; no se elimina ninguna fila y el 55 de q039 se marca (megas_es_55), no se borra. No hubo respuesta sobre su significado: se asume 'posible valor por defecto' hasta que se confirme.",
      "log1p solo en pago y megas (las dos con asimetría alta); los días (0 a 7) no se transforman.",
      "La estandarización usa las 5 032 filas (no los perfiles únicos), para que la media y la desviación representen a la muestra real.",
      "CORRECCIÓN a lo propuesto antes: LOF necesita perfiles únicos (los duplicados dan distancia 0), pero GMM no. Por eso cada escenario guarda la matriz completa (X_completa) y la de perfiles únicos (X_unica) con su frecuencia. GMM usará la completa en v05; LOF usará la única en v06.",
      "E1 tiene sus propios perfiles únicos (se definen con las 4 numéricas); E2 y E3 comparten los de las 14 variables.",
      "PCA de las binarias con variables estandarizadas (cada una pesa igual) y puntuaciones sin re-estandarizar, para conservar el peso relativo de cada componente.",
      "La matriz de Gower no se guarda (31 MB): se recalcula con calcular_gower() en v06 (tarda unos 1 s)."
    ),
    parametros = list(semilla = SEMILLA, varianza_pca = VARIANZA_PCA, transformacion = "log1p en pago y megas",
                      estandarizacion = "(x - media) / desv. est. sobre las 5 032 filas",
                      pca = "prcomp(center = TRUE, scale. = TRUE)", gower = "cluster::daisy(metric = 'gower')"),
    resultados = list(
      filas = nrow(d),
      asimetria_pago = sprintf("%.2f -> %.2f", tabla_asimetria$asimetria_original[1], tabla_asimetria$asimetria_log1p[1]),
      asimetria_megas = sprintf("%.2f -> %.2f", tabla_asimetria$asimetria_original[2], tabla_asimetria$asimetria_log1p[2]),
      perfiles_unicos_E1 = length(p1$frecuencia),
      perfiles_unicos_E2_E3 = length(p2$frecuencia),
      componentes_pca = k_pca, varianza_pca_acumulada = round(100 * var_acum[k_pca], 1),
      dimensiones_E1_E2_E3 = paste(ncol(X1), ncol(X2), ncol(df_gower), sep = "/"),
      filas_en_perfiles_repetidos_E2 = filas_en_repetidos,
      gower_segundos = round(t_gower, 1), gower_distancia_minima = signif(gower_min, 3),
      megas_igual_55 = sum(d$megas == 55)
    ),
    problemas = c(
      sprintf("El PCA de las 10 binarias necesita %d componentes para el %d %% (solo baja de 10 a %d): hay poca redundancia entre ellas. E2 queda con %d dimensiones; como el apunte advierte que GMM sufre en alta dimensión, en v05 se compararán modelos de covarianza restringida.",
              k_pca, round(100 * VARIANZA_PCA), k_pca, ncol(X2)),
      "Con solo 4 variables numéricas, E1 tiene muchas filas repetidas (ver pct_filas_repetidas en v02_escenarios_resumen.csv): los LOF de E1 se calcularán sobre perfiles únicos y se informará la frecuencia de cada perfil."
    ),
    siguiente = "v03: atípicos univariados (boxplot, Tukey 1,5 y 3, z-score, Grubbs), con el tratamiento especial de q039."
  )
} else {
  message("La versión v02 ya estaba registrada: se omite el registro (los resultados sí se recalcularon).")
}
````

---

## v03 — Atípicos univariados
- Fecha y hora: 2026-11-22 14:09 (America/La_Paz)
- Script: bitacora/versiones/v03_20261122_univariados.R  (md5: 7c3f94df7f87d4ce94d246f383ba0c06)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Aplicar los métodos univariados del apunte (boxplot, Tukey, z-score, Grubbs) a las 4 variables numéricas, resolver el caso degenerado de q039 y definir un método recomendado por variable.
- Cambios respecto a v02 (líneas añadidas: 286, eliminadas: 338):
  - Añadido: scripts/v03_univariados.R (33 combinaciones variable-método, Grubbs, normalidad, 4 figuras, 7 tablas)
  - Modificado: R/utils_metodos.R, que pasa de reserva a tener limites_tukey(), metodo_univariado(), grubbs_una_vez() y grubbs_iterativo()
  - Añadido: outputs/tablas/v03_marcas_univariadas.csv, con una columna lógica por variable y método más las marcas recomendadas
  - Modificado: R/utils_bitacora.R, el formato de números muy pequeños (valores p) ahora usa notación científica en vez de una larga fila de ceros
- Decisiones y justificación:
  - Ninguna fila se elimina: solo se marca (en línea con el apunte: investigar el origen antes de corregir o quitar).
  - El valor 55 de q039 se trata como posible código (sigue sin confirmarse su significado): se añade un Tukey con cuartiles calculados sin ese valor, y percentiles 95 y 99 como alternativas.
  - Método recomendado: pago = Tukey 1,5 en escala original o en log1p; megas = Tukey 1,5 sin el 55; días = ninguno.
  - Los z-score |z| > 2 de dias_redes son las filas con 0 días (no usan redes), por lo que no se consideran anomalías.
  - Grubbs se implementó en R base (la fórmula es cerrada, con la distribución t) porque el paquete 'outliers' no se pudo instalar en el entorno de pruebas; no se contrastó con outliers::grubbs.test().
  - Dixon no se aplica: sus tablas críticas cubren de 3 a 30 datos y aquí n = 5 032.
  - Tukey usa quantile() tipo 7; se comprobó que boxplot.stats() da el mismo conteo en las 4 variables.
- Parámetros:
  - semilla: 123
  - tukey: 1.5, 3
  - z: 2, 3
  - z_robusto: 3.5
  - percentiles_sup: 0.95, 0.99
  - alfa_grubbs: 0.05
  - max_iter_grubbs: 100
  - moda_megas: 55
- Resultados clave:
  - pago_tukey_1_5: 94
  - pago_tukey_3: 7
  - pago_tukey_1_5_log: 20
  - pago_z2: 195
  - megas_tukey_1_5: 1048
  - megas_tukey_sin_55: 273
  - megas_p95: 236
  - megas_p99: 49
  - dias_redes_z2: 287
  - dias_tukey: 0
  - boxplot_stats_igual_tukey: TRUE
  - filas_atipicas_recomendado: 364
  - grubbs_p_megas: 2.26e-22
  - grubbs_p_megas_log: 0.297
  - normal_al_5pct_alguna: FALSE
- Problemas encontrados y solución:
  - Tukey estándar sobre q039 marca 1048 filas (20.8 %) porque el IQR es 5; resuelto con las alternativas (sin el 55: 273 filas; percentil 99: 49 filas).
  - El z robusto con MAD no se puede calcular para q039 porque el MAD es 0; queda como no definido.
  - Grubbs depende de la escala: en q039 original p = 2.26e-22 y en log1p p = 0.297. Con datos no normales (Shapiro rechaza en las 6 variables) no es una prueba fiable.
  - El Grubbs iterativo alcanzó el tope de 100 repeticiones sin converger en: megas.
- Próximo paso: v04: atípicos multivariados con distancia de Mahalanobis robusta y corte por chi-cuadrado.
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v03_univariados.R
# v03 — Valores atípicos univariados (apunte, tema a)
# =============================================================================
# Qué hace:
#   1. Aplica a cada variable numérica: boxplot.stats(), Tukey (1,5 y 3 por IQR),
#      z-score (|z| > 2 y > 3) y z robusto con MAD, en escala original y,
#      para pago y megas, también en escala log1p.
#   2. Resuelve el caso degenerado de q039 (el 55 concentra más de la mitad de
#      las filas): percentiles 95 y 99, y Tukey calculado sin el valor 55.
#   3. Muestra el test de Grubbs (implementado en R base) como ilustración,
#      comprueba el supuesto de normalidad y explica por qué Dixon no aplica.
#   4. Define un método recomendado por variable y guarda una tabla con una
#      columna lógica por variable y método, más los conteos.
# Requiere haber corrido antes v02 (usa data/processed/datos_preparados.rds).
# NINGUNA fila se elimina: solo se marca.
# =============================================================================

source(here::here("R", "00_config.R"),        encoding = "UTF-8")
source(here::here("R", "utils_metodos.R"),    encoding = "UTF-8")
source(here::here("R", "utils_graficos.R"),   encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),   encoding = "UTF-8")

# ---- Parámetros de esta fase -------------------------------------------------
ALFA_GRUBBS     <- 0.05   # nivel de significación del test de Grubbs
MAX_ITER_GRUBBS <- 100    # tope de repeticiones del Grubbs iterativo
REVISAR_PAGO_ALTO  <- 250 # umbrales de la lista de casos para revisión manual
REVISAR_MEGAS_ALTO <- 3000

# -----------------------------------------------------------------------------
# 1. Datos preparados en v02
# -----------------------------------------------------------------------------
datos <- readRDS(file.path(RUTAS$processed, "datos_preparados.rds"))
n <- nrow(datos)
alias_num <- names(COLS_NUM)                                   # pago, megas, dias_int, dias_redes
moda_megas <- as.numeric(names(which.max(table(datos$megas))))  # valor más repetido de q039 (55)
message("Datos preparados: ", n, " filas | moda de megas = ", moda_megas)

# -----------------------------------------------------------------------------
# 2. Catálogo de métodos a aplicar (una fila = un método sobre una variable)
# -----------------------------------------------------------------------------
metodos_base <- data.frame(
  base      = c("tukey_1_5", "tukey_3", "z_2", "z_3", "z_robusto"),
  tipo      = c("tukey", "tukey", "z", "z", "z_robusto"),
  parametro = c(UMBRALES$tukey_leve, UMBRALES$tukey_extremo, UMBRALES$z, UMBRALES$z_fuerte, 3.5),
  descripcion = c("Tukey 1,5·IQR (atípico leve o extremo)", "Tukey 3·IQR (atípico extremo)",
                  "|z| > 2", "|z| > 3", "z robusto con MAD, |z| > 3,5"),
  stringsAsFactors = FALSE
)

fila_catalogo <- function(variable, columna, escala, metodo, tipo, parametro, descripcion, referencia = "toda") {
  data.frame(variable = variable, columna = columna, escala = escala, metodo = metodo,
             tipo = tipo, parametro = parametro, descripcion = descripcion,
             referencia = referencia, stringsAsFactors = FALSE)
}

catalogo <- do.call(rbind, c(
  # (a) Las 4 variables en escala original: los 5 métodos base
  lapply(alias_num, function(v) do.call(rbind, lapply(seq_len(nrow(metodos_base)), function(i)
    fila_catalogo(v, v, "original", metodos_base$base[i], metodos_base$tipo[i],
                  metodos_base$parametro[i], metodos_base$descripcion[i])))),
  # (b) pago y megas en escala log1p (sin z robusto: con megas el MAD sigue siendo 0)
  lapply(c("pago", "megas"), function(v) do.call(rbind, lapply(1:4, function(i)
    fila_catalogo(v, paste0(v, "_log"), "log1p", paste0(metodos_base$base[i], "_log"),
                  metodos_base$tipo[i], metodos_base$parametro[i],
                  paste0(metodos_base$descripcion[i], " sobre log1p"))))),
  # (c) Percentiles superiores (pago y megas)
  lapply(c("pago", "megas"), function(v) rbind(
    fila_catalogo(v, v, "original", "p95_sup", "percentil_sup", 0.95, "Valor por encima del percentil 95"),
    fila_catalogo(v, v, "original", "p99_sup", "percentil_sup", 0.99, "Valor por encima del percentil 99"))),
  # (d) Tukey de megas calculado SIN el valor repetido (55): trata el 55 como código
  list(fila_catalogo("megas", "megas", "original", "tukey_1_5_sin_moda", "tukey", UMBRALES$tukey_leve,
                     sprintf("Tukey 1,5·IQR con cuartiles calculados sin el valor %g", moda_megas),
                     referencia = "sin_moda"))
))

# -----------------------------------------------------------------------------
# 3. Aplicación de todos los métodos
# -----------------------------------------------------------------------------
marcas_lista <- list()
conteos_lista <- list()

for (i in seq_len(nrow(catalogo))) {
  f <- catalogo[i, ]
  x <- datos[[f$columna]]
  referencia <- if (f$referencia == "sin_moda") x[datos$megas != moda_megas] else x
  res <- metodo_univariado(x, f$tipo, f$parametro, referencia = referencia)

  nombre_col <- paste0(f$variable, "__", f$metodo)
  marcas_lista[[nombre_col]] <- res$marca

  definido <- !anyNA(res$marca)
  conteos_lista[[i]] <- dplyr::tibble(
    variable = f$variable, escala = f$escala, metodo = f$metodo, descripcion = f$descripcion,
    n_marcadas  = if (definido) sum(res$marca) else NA_integer_,
    pct_marcadas = if (definido) round(100 * sum(res$marca) / n, 2) else NA_real_,
    n_bajo      = if (definido) sum(x < res$lim_inf) else NA_integer_,
    n_alto      = if (definido) sum(x > res$lim_sup) else NA_integer_,
    limite_inferior = round(res$lim_inf, 4), limite_superior = round(res$lim_sup, 4),
    nota = if (definido) "" else "No definido: el MAD es 0 (más de la mitad de los valores son iguales)"
  )
}
marcas   <- dplyr::bind_cols(datos["id_boleta"], dplyr::as_tibble(marcas_lista))
conteos  <- dplyr::bind_rows(conteos_lista)

# Ayudantes para consultar la tabla de conteos
n_metodo   <- function(variable, metodo) conteos$n_marcadas[conteos$variable == variable & conteos$metodo == metodo]
lim_metodo <- function(variable, metodo, lado) conteos[[lado]][conteos$variable == variable & conteos$metodo == metodo]

# Comparación con boxplot.stats() (usa bisagras en vez de quantile): debe coincidir con Tukey 1,5
comparacion_boxplot <- dplyr::bind_rows(lapply(alias_num, function(v) {
  dplyr::tibble(variable = v,
                n_boxplot_stats = length(boxplot.stats(datos[[v]])$out),
                n_tukey_1_5     = sum(marcas[[paste0(v, "__tukey_1_5")]]))
})) %>% dplyr::mutate(coinciden = n_boxplot_stats == n_tukey_1_5)

# -----------------------------------------------------------------------------
# 4. Método recomendado por variable (marca "rec")
# -----------------------------------------------------------------------------
# pago : Tukey 1,5 en escala original (pagos altos) O en log1p (pagos muy bajos).
# megas: Tukey 1,5 con cuartiles sin el 55 (el Tukey normal marca ~1 de cada 5 filas por el pico).
# días : ninguno. Tukey no marca nada; |z| > 2 en dias_redes solo marca a quienes no usan redes.
rec <- dplyr::tibble(
  pago_rec       = marcas$pago__tukey_1_5 | marcas$pago__tukey_1_5_log,
  megas_rec      = marcas$megas__tukey_1_5_sin_moda,
  dias_int_rec   = rep(FALSE, n),
  dias_redes_rec = rep(FALSE, n)
)
rec$n_vars_atipicas_univ <- rowSums(rec[c("pago_rec", "megas_rec", "dias_int_rec", "dias_redes_rec")])
rec$atipico_univ         <- rec$n_vars_atipicas_univ > 0

# Comprobación: las filas que |z| > 2 marca en dias_redes ¿son las que no usan redes?
z2_dias_redes <- marcas$dias_redes__z_2
z2_son_sin_redes <- all(datos$dias_redes[z2_dias_redes] == 0) && all(datos$redes[z2_dias_redes] == "No")

metodo_recomendado <- dplyr::tibble(
  variable = c("pago", "megas", "dias_int", "dias_redes"),
  metodo_recomendado = c("Tukey 1,5 (escala original o log1p)", "Tukey 1,5 con cuartiles sin el 55",
                         "Ninguno", "Ninguno"),
  n_marcadas = c(sum(rec$pago_rec), sum(rec$megas_rec), 0L, 0L),
  justificacion = c(
    "Tukey en escala original marca pagos altos; en log1p marca pagos muy bajos. Son filas distintas y ambas se revisan.",
    sprintf("El Tukey normal tiene un IQR de %g y marca como atípico todo lo que pase de %s; sin el %g el límite superior sube a %.0f.",
            IQR(datos$megas), formatC(lim_metodo("megas", "tukey_1_5", "limite_superior"), format = "f", digits = 1, decimal.mark = ","),
            moda_megas, lim_metodo("megas", "tukey_1_5_sin_moda", "limite_superior")),
    "Variable discreta de 1 a 7: Tukey y z no marcan ninguna fila.",
    "|z| > 2 solo marca a quienes declaran 0 días porque no usan redes (q099 = No): no es una anomalía."
  )
)

# -----------------------------------------------------------------------------
# 5. Grubbs, normalidad y Dixon
# -----------------------------------------------------------------------------
vars_grubbs <- c("pago", "pago_log", "megas", "megas_log", "dias_int", "dias_redes")

set.seed(SEMILLA)   # shapiro.test() admite como máximo 5 000 datos: se usa una muestra aleatoria
tabla_grubbs <- dplyr::bind_rows(lapply(vars_grubbs, function(v) {
  x   <- datos[[v]]
  g1  <- grubbs_una_vez(x)
  gi  <- grubbs_iterativo(x, alpha = ALFA_GRUBBS, max_iter = MAX_ITER_GRUBBS)
  sw  <- shapiro.test(sample(x, min(5000, length(x))))
  dplyr::tibble(
    variable = v, n = length(x),
    G = round(g1$estadistico, 3), p_valor_grubbs = signif(g1$p_valor, 3),
    valor_mas_extremo = round(g1$valor, 4), id_boleta_extremo = datos$id_boleta[g1$indice],
    rechaza_h0 = g1$p_valor < ALFA_GRUBBS,
    n_marcados_iterativo = gi$n_marcados, iterativo_convergio = gi$convergio,
    p_valor_shapiro_muestra_5000 = signif(sw$p.value, 3), normal_al_5pct = sw$p.value >= 0.05
  )
}))

# Dixon: el test usa tablas de valores críticos que solo existen para muestras de 3 a 30 datos.
# Con n = 5 032 no se puede aplicar; se documenta en lugar de forzarlo.
nota_dixon <- sprintf("Dixon (tablas para 3 a 30 datos) no se aplica: n = %d.", n)

# -----------------------------------------------------------------------------
# 6. Efecto de los atípicos sobre la media (idea del apunte) y casos para revisar
# -----------------------------------------------------------------------------
efecto_media <- dplyr::bind_rows(lapply(c("pago", "megas"), function(v) {
  x <- datos[[v]]; r <- rec[[paste0(v, "_rec")]]
  dplyr::tibble(variable = v, n_marcadas = sum(r),
                media_con_todas = round(mean(x), 2), media_sin_marcadas = round(mean(x[!r]), 2),
                cambio_pct_media = round(100 * (mean(x[!r]) - mean(x)) / mean(x), 1),
                mediana_con_todas = median(x), mediana_sin_marcadas = median(x[!r]))
}))

casos_revision <- dplyr::bind_rows(
  datos %>% dplyr::filter(pago >= REVISAR_PAGO_ALTO)            %>% dplyr::mutate(motivo = sprintf("pago >= %d", REVISAR_PAGO_ALTO)),
  datos[marcas$pago__tukey_1_5_log, ]                           %>% dplyr::mutate(motivo = "pago muy bajo (Tukey 1,5 en log1p)"),
  datos %>% dplyr::filter(megas >= REVISAR_MEGAS_ALTO)          %>% dplyr::mutate(motivo = sprintf("megas >= %d", REVISAR_MEGAS_ALTO)),
  datos %>% dplyr::filter(pago > 200, megas == moda_megas)      %>% dplyr::mutate(motivo = sprintf("pago > 200 con solo %g megas", moda_megas))
) %>%
  dplyr::select(id_boleta, pago, megas, dias_int, dias_redes, motivo) %>%
  dplyr::arrange(motivo, id_boleta)

# -----------------------------------------------------------------------------
# 7. Figuras (azul = normal; rojo = marcada por el método recomendado)
# -----------------------------------------------------------------------------

# 7.1 Boxplots con las filas marcadas en rojo
largo_box <- dplyr::bind_rows(
  dplyr::tibble(variable = "q038 pago", valor = datos$pago,       marcada = rec$pago_rec),
  dplyr::tibble(variable = "q039 megas (log1p)", valor = datos$megas_log, marcada = rec$megas_rec),
  dplyr::tibble(variable = "q043 días de internet", valor = datos$dias_int,   marcada = rec$dias_int_rec),
  dplyr::tibble(variable = "q102 días de redes",    valor = datos$dias_redes, marcada = rec$dias_redes_rec)
)
largo_box$variable <- factor(largo_box$variable, levels = unique(largo_box$variable))
g_box <- ggplot2::ggplot(largo_box, ggplot2::aes(x = valor, y = "")) +
  ggplot2::geom_boxplot(outlier.shape = NA, width = 0.5, fill = "grey95") +
  ggplot2::geom_jitter(ggplot2::aes(color = marcada), height = 0.22, alpha = 0.35, size = 0.8) +
  ggplot2::scale_color_manual(values = c(`FALSE` = COLOR_NORMAL, `TRUE` = COLOR_ANOMALIA),
                              labels = c("Normal", "Marcada (método recomendado)"), name = NULL) +
  ggplot2::facet_wrap(~ variable, scales = "free_x", ncol = 2) +
  ggplot2::labs(title = "Boxplots con las filas marcadas por el método recomendado",
                subtitle = "Rojo = marcada. Días: ningún método marca filas",
                x = NULL, y = NULL) +
  tema_proyecto() +
  ggplot2::theme(legend.position = "bottom", axis.text.y = ggplot2::element_blank())
guardar_figura(g_box, "v03_boxplots_marcados.png", ancho = 10, alto = 6)

# 7.2 Cuántas filas marca cada método
datos_conteo <- conteos[!is.na(conteos$n_marcadas), ]
datos_conteo$variable <- factor(datos_conteo$variable, levels = alias_num)
datos_conteo$etiqueta <- ifelse(datos_conteo$escala == "log1p", datos_conteo$descripcion,
                                paste0(datos_conteo$descripcion, " (original)"))
# Orden de las barras dentro de cada variable (la etiqueta se repite entre variables)
datos_conteo <- datos_conteo[order(datos_conteo$variable, datos_conteo$n_marcadas), ]
datos_conteo$clave <- factor(paste0(datos_conteo$variable, "|", datos_conteo$etiqueta),
                             levels = unique(paste0(datos_conteo$variable, "|", datos_conteo$etiqueta)))
g_conteo <- ggplot2::ggplot(datos_conteo, ggplot2::aes(x = clave, y = n_marcadas)) +
  ggplot2::geom_col(fill = COLOR_NORMAL) +
  ggplot2::geom_text(ggplot2::aes(label = n_marcadas), hjust = -0.15, size = 3) +
  ggplot2::scale_x_discrete(labels = function(x) sub("^[^|]*\\|", "", x)) +
  ggplot2::scale_y_continuous(expand = ggplot2::expansion(mult = c(0, 0.15))) +
  ggplot2::coord_flip() +
  ggplot2::facet_grid(variable ~ ., scales = "free_y", space = "free_y") +
  ggplot2::labs(title = "Filas marcadas por método y variable",
                subtitle = sprintf("Con q039, el Tukey estándar marca %d filas; sin el %g, %d; con el percentil 99, %d",
                                   n_metodo("megas", "tukey_1_5"), moda_megas,
                                   n_metodo("megas", "tukey_1_5_sin_moda"), n_metodo("megas", "p99_sup")),
                x = NULL, y = "Número de filas marcadas") +
  tema_proyecto(base_size = 10)
guardar_figura(g_conteo, "v03_conteos_por_metodo.png", ancho = 10, alto = 9)

# 7.3 q039: dónde cae cada umbral
lim_megas <- function(metodo, lado) lim_metodo("megas", metodo, lado)
umbrales_megas <- dplyr::tibble(
  umbral = c(sprintf("Tukey 1,5 estándar (%.1f)", lim_megas("tukey_1_5", "limite_superior")),
             sprintf("Tukey 1,5 sin el %g (%.0f)", moda_megas, lim_megas("tukey_1_5_sin_moda", "limite_superior")),
             sprintf("Percentil 95 (%.0f)", lim_megas("p95_sup", "limite_superior")),
             sprintf("Percentil 99 (%.0f)", lim_megas("p99_sup", "limite_superior"))),
  valor  = c(lim_megas("tukey_1_5", "limite_superior"), lim_megas("tukey_1_5_sin_moda", "limite_superior"),
             lim_megas("p95_sup", "limite_superior"), lim_megas("p99_sup", "limite_superior"))
)
g_umbrales <- ggplot2::ggplot(datos, ggplot2::aes(x = megas)) +
  ggplot2::geom_histogram(bins = 50, fill = COLOR_NORMAL, color = "white") +
  ggplot2::geom_vline(data = umbrales_megas, ggplot2::aes(xintercept = valor, linetype = umbral), linewidth = 0.8) +
  ggplot2::scale_x_log10(breaks = c(20, 55, 100, 500, 1000, 2000, 5000)) +
  ggplot2::labs(title = "q039 (megas): dónde cae el límite superior según cada método",
                subtitle = sprintf("El %g concentra más de la mitad de las filas; por eso el IQR es 5 y el Tukey estándar se desborda", moda_megas),
                x = "Megas (escala logarítmica)", y = "Número de filas", linetype = "Límite superior") +
  ggplot2::guides(linetype = ggplot2::guide_legend(keywidth = grid::unit(3, "lines"))) +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom", legend.direction = "vertical")
guardar_figura(g_umbrales, "v03_megas_umbrales.png", ancho = 9, alto = 6)

# 7.4 Gráficos Q-Q: ¿se parecen a una normal? (supuesto de Grubbs)
largo_qq <- dplyr::bind_rows(
  dplyr::tibble(variable = "q038 pago", valor = datos$pago),
  dplyr::tibble(variable = "q038 pago (log1p)", valor = datos$pago_log),
  dplyr::tibble(variable = "q039 megas", valor = datos$megas),
  dplyr::tibble(variable = "q039 megas (log1p)", valor = datos$megas_log)
)
largo_qq$variable <- factor(largo_qq$variable, levels = unique(largo_qq$variable))
g_qq <- ggplot2::ggplot(largo_qq, ggplot2::aes(sample = valor)) +
  ggplot2::stat_qq(color = COLOR_NORMAL, alpha = 0.4, size = 0.8) +
  ggplot2::stat_qq_line(color = "black") +
  ggplot2::facet_wrap(~ variable, scales = "free", ncol = 2) +
  ggplot2::labs(title = "Gráficos Q-Q frente a la normal",
                subtitle = "Los puntos deberían seguir la recta; no lo hacen, así que Grubbs es solo ilustrativo",
                x = "Cuantiles teóricos", y = "Cuantiles de los datos") +
  tema_proyecto()
guardar_figura(g_qq, "v03_qq_normalidad.png", ancho = 9, alto = 7)

# -----------------------------------------------------------------------------
# 8. Guardado de tablas
# -----------------------------------------------------------------------------
marcas_final <- dplyr::bind_cols(marcas, rec)
guardar_tabla <- function(tabla, nombre) readr::write_csv(tabla, file.path(RUTAS$tablas, nombre))
guardar_tabla(marcas_final,        "v03_marcas_univariadas.csv")
guardar_tabla(conteos,             "v03_conteos_por_metodo.csv")
guardar_tabla(metodo_recomendado,  "v03_metodo_recomendado.csv")
guardar_tabla(comparacion_boxplot, "v03_boxplot_stats_vs_tukey.csv")
# Los valores p se guardan con 3 cifras significativas (sin 17 decimales)
guardar_tabla(dplyr::mutate(tabla_grubbs,
                            p_valor_grubbs = sprintf("%.3g", p_valor_grubbs),
                            p_valor_shapiro_muestra_5000 = sprintf("%.3g", p_valor_shapiro_muestra_5000)),
                                   "v03_grubbs_normalidad.csv")
guardar_tabla(efecto_media,        "v03_efecto_en_media.csv")
guardar_tabla(casos_revision,      "v03_casos_para_revision.csv")

# -----------------------------------------------------------------------------
# 9. Resumen en consola
# -----------------------------------------------------------------------------
cat("\n=========== ATÍPICOS UNIVARIADOS v03 ===========\n")
print(as.data.frame(conteos[!is.na(conteos$n_marcadas), c("variable", "metodo", "n_marcadas", "n_bajo", "n_alto")]), row.names = FALSE)
cat("\nMétodos no definidos:", paste(conteos$variable[is.na(conteos$n_marcadas)], conteos$metodo[is.na(conteos$n_marcadas)], collapse = "; "), "\n")
cat("\nboxplot.stats() = Tukey 1,5 en todas las variables:", all(comparacion_boxplot$coinciden), "\n")
cat("\nMétodo recomendado:\n"); print(as.data.frame(metodo_recomendado[, c("variable", "n_marcadas")]), row.names = FALSE)
cat(sprintf("\nFilas con al menos una variable atípica (recomendado): %d (%.1f %%)\n", sum(rec$atipico_univ), 100 * mean(rec$atipico_univ)))
cat("\nGrubbs y normalidad:\n"); print(as.data.frame(tabla_grubbs[, c("variable", "p_valor_grubbs", "n_marcados_iterativo", "iterativo_convergio", "normal_al_5pct")]), row.names = FALSE)
cat("\n", nota_dixon, "\n")
cat("\nEfecto en la media:\n"); print(as.data.frame(efecto_media), row.names = FALSE)
cat("\nz > 2 en dias_redes son quienes no usan redes:", z2_son_sin_redes, "\n")
cat("Casos para revisión manual:", nrow(casos_revision), "filas en", dplyr::n_distinct(casos_revision$motivo), "grupos\n")

# -----------------------------------------------------------------------------
# 10. Registro de la versión en la bitácora
# -----------------------------------------------------------------------------
cuenta <- n_metodo
grubbs_fila <- function(v) tabla_grubbs[tabla_grubbs$variable == v, ]
no_convergieron <- tabla_grubbs$variable[!tabla_grubbs$iterativo_convergio]

if (!version_registrada("v03")) {
  registrar_version(
    version  = "v03",
    titulo   = "Atípicos univariados",
    script   = "scripts/v03_univariados.R",
    objetivo = "Aplicar los métodos univariados del apunte (boxplot, Tukey, z-score, Grubbs) a las 4 variables numéricas, resolver el caso degenerado de q039 y definir un método recomendado por variable.",
    cambios  = c(
      "Añadido: scripts/v03_univariados.R (33 combinaciones variable-método, Grubbs, normalidad, 4 figuras, 7 tablas)",
      "Modificado: R/utils_metodos.R, que pasa de reserva a tener limites_tukey(), metodo_univariado(), grubbs_una_vez() y grubbs_iterativo()",
      "Añadido: outputs/tablas/v03_marcas_univariadas.csv, con una columna lógica por variable y método más las marcas recomendadas",
      "Modificado: R/utils_bitacora.R, el formato de números muy pequeños (valores p) ahora usa notación científica en vez de una larga fila de ceros"
    ),
    decisiones = c(
      "Ninguna fila se elimina: solo se marca (en línea con el apunte: investigar el origen antes de corregir o quitar).",
      sprintf("El valor %g de q039 se trata como posible código (sigue sin confirmarse su significado): se añade un Tukey con cuartiles calculados sin ese valor, y percentiles 95 y 99 como alternativas.", moda_megas),
      "Método recomendado: pago = Tukey 1,5 en escala original o en log1p; megas = Tukey 1,5 sin el 55; días = ninguno.",
      "Los z-score |z| > 2 de dias_redes son las filas con 0 días (no usan redes), por lo que no se consideran anomalías.",
      "Grubbs se implementó en R base (la fórmula es cerrada, con la distribución t) porque el paquete 'outliers' no se pudo instalar en el entorno de pruebas; no se contrastó con outliers::grubbs.test().",
      "Dixon no se aplica: sus tablas críticas cubren de 3 a 30 datos y aquí n = 5 032.",
      "Tukey usa quantile() tipo 7; se comprobó que boxplot.stats() da el mismo conteo en las 4 variables."
    ),
    parametros = list(semilla = SEMILLA, tukey = c(UMBRALES$tukey_leve, UMBRALES$tukey_extremo),
                      z = c(UMBRALES$z, UMBRALES$z_fuerte), z_robusto = 3.5, percentiles_sup = c(0.95, 0.99),
                      alfa_grubbs = ALFA_GRUBBS, max_iter_grubbs = MAX_ITER_GRUBBS, moda_megas = moda_megas),
    resultados = list(
      pago_tukey_1_5 = cuenta("pago", "tukey_1_5"), pago_tukey_3 = cuenta("pago", "tukey_3"),
      pago_tukey_1_5_log = cuenta("pago", "tukey_1_5_log"), pago_z2 = cuenta("pago", "z_2"),
      megas_tukey_1_5 = cuenta("megas", "tukey_1_5"), megas_tukey_sin_55 = cuenta("megas", "tukey_1_5_sin_moda"),
      megas_p95 = cuenta("megas", "p95_sup"), megas_p99 = cuenta("megas", "p99_sup"),
      dias_redes_z2 = cuenta("dias_redes", "z_2"), dias_tukey = cuenta("dias_int", "tukey_1_5") + cuenta("dias_redes", "tukey_1_5"),
      boxplot_stats_igual_tukey = all(comparacion_boxplot$coinciden),
      filas_atipicas_recomendado = sum(rec$atipico_univ),
      grubbs_p_megas = grubbs_fila("megas")$p_valor_grubbs, grubbs_p_megas_log = grubbs_fila("megas_log")$p_valor_grubbs,
      normal_al_5pct_alguna = any(tabla_grubbs$normal_al_5pct)
    ),
    problemas = c(
      sprintf("Tukey estándar sobre q039 marca %d filas (%.1f %%) porque el IQR es 5; resuelto con las alternativas (sin el 55: %d filas; percentil 99: %d filas).",
              cuenta("megas", "tukey_1_5"), 100 * cuenta("megas", "tukey_1_5") / n, cuenta("megas", "tukey_1_5_sin_moda"), cuenta("megas", "p99_sup")),
      "El z robusto con MAD no se puede calcular para q039 porque el MAD es 0; queda como no definido.",
      sprintf("Grubbs depende de la escala: en q039 original p = %s y en log1p p = %s. Con datos no normales (Shapiro rechaza en las 6 variables) no es una prueba fiable.",
              format(grubbs_fila("megas")$p_valor_grubbs), format(grubbs_fila("megas_log")$p_valor_grubbs)),
      if (length(no_convergieron) > 0) sprintf("El Grubbs iterativo alcanzó el tope de %d repeticiones sin converger en: %s.", MAX_ITER_GRUBBS, paste(no_convergieron, collapse = ", ")) else "El Grubbs iterativo convergió en todas las variables."
    ),
    siguiente = "v04: atípicos multivariados con distancia de Mahalanobis robusta y corte por chi-cuadrado."
  )
} else {
  message("La versión v03 ya estaba registrada: se omite el registro (los resultados sí se recalcularon).")
}
````

---

## v04 — Atípicos multivariados (Mahalanobis)
- Fecha y hora: 2026-11-22 14:17 (America/La_Paz)
- Script: bitacora/versiones/v04_20261122_multivariado.R  (md5: 5d52ebeacc0587b435f03eca49d08d35)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Detectar filas atípicas por la combinación de variables con la distancia de Mahalanobis (clásica y robusta MCD) en los escenarios E1 y E2, comprobar si el corte chi-cuadrado del apunte es creíble con estos datos y definir un corte empírico.
- Cambios respecto a v03 (líneas añadidas: 303, eliminadas: 293):
  - Añadido: scripts/v04_multivariado.R (distancias clásica y robusta en E1, E1 sin megas y E2, sensibilidad a alpha, 4 figuras, 8 tablas)
  - Modificado: R/utils_metodos.R, con mahalanobis_clasica(), mahalanobis_robusta() y jaccard_logico()
  - Añadido: outputs/tablas/v04_marcas_multivariadas.csv, con distancias, puntuaciones 0-1 y marcas por fila (se usará en el consenso)
  - Añadido: outputs/modelos/v04_mcd.rds, con centro y covarianza robustos
- Decisiones y justificación:
  - Ninguna fila se elimina: solo se marca.
  - MCD con alpha = 0.75 en E1 y E1 sin megas, y alpha = 0.9 en E2: con alpha = 0,5 el MCD queda singular porque el 54.3 % de las filas tiene el mismo valor de megas (55); con alpha = 0,75 en E2 queda singular (aviso de robustbase, ver v04_sensibilidad_mcd.csv).
  - El corte chi-cuadrado del apunte se calcula y se informa, pero NO se usa como criterio principal: con MCD válido marca entre 10.6 % y 31.2 % de las filas (se esperaría 2.5 %). Los datos no son normales multivariados (megas con una masa en 55 y días discretos de 1 a 7).
  - El MCD con las 4 variables se degenera: la varianza robusta de megas_log es 0.002301 veces la clásica, así que la distancia robusta solo mide si megas se aleja de 55 (distancias de hasta 8651). Por eso el criterio recomendado es la distancia clásica en E1.
  - Criterio recomendado: top 5 % (percentil 95) de la distancia clásica en E1; el top 1 % se usa como nivel extremo. La distancia robusta sin megas (3 variables) queda como complemento, no como criterio.
  - Las puntuaciones continuas (percentil de la distancia) quedan guardadas para el consenso de v08.
- Parámetros:
  - semilla: 123
  - alfa_mcd_E1: 0.75
  - alfa_mcd_E2: 0.9
  - alfas_prueba: 0.5, 0.6, 0.75, 0.9
  - p_chi: 0.975, 0.999
  - percentiles: 0.95, 0.99
  - nsamp_mcd: 500
  - dim_E1: 4
  - dim_E1_sin_megas: 3
  - dim_E2: 12
- Resultados clave:
  - clasica_E1_chi0975: 240
  - clasica_E1_chi0999: 32
  - robusta_E1_chi0975: 1261
  - robusta_E1_chi0999: 1118
  - robusta_E1_sin_megas_chi0975: 789
  - clasica_E2_chi0975: 718
  - robusta_E2_chi0975: 1568
  - esperado_chi0975_si_normal: 126
  - mcd_E1_alpha05_valido: FALSE
  - mcd_E2_alpha075_valido: FALSE
  - razon_varianza_robusta_megas: 0.002301
  - spearman_clasica_robusta_E1: 0.79
  - spearman_clasica_robusta_sin_megas: 0.782
  - jaccard_top5_clasica_robusta_sin_megas: 0.349
  - filas_marcadas_recomendado: 252
  - filas_extremas_top1: 51
  - marcadas_tambien_univariadas: 148
  - marcadas_solo_en_conjunto: 104
- Problemas encontrados y solución:
  - El MCD no se puede calcular con alpha = 0,5 en E1: más de la mitad de las filas comparte el valor 55 en q039 y robustbase avisa de ajuste exacto (varianza cero).
  - Con megas incluida, el MCD válido (alpha 0,6 a 0,9) produce distancias enormes porque su varianza en megas es casi cero; deja de ser un detector multivariado.
  - Con el corte chi-cuadrado teórico el MCD marca demasiadas filas y su número cambia mucho según alpha (ver v04_sensibilidad_mcd.csv): el supuesto de normalidad no se cumple.
  - El MCD sin megas marca sobre todo filas con pocos días de uso (variables discretas con tope en 7), que no son necesariamente anomalías.
  - Se probó también el MCD regularizado (MRCD, paquete rrcov) en una exploración previa y dio distancias degeneradas (todas las filas sobre el corte); no se usó ni se investigó más.
  - Las variables de días y las componentes de las variables Si/No son discretas, así que hay empates en la distancia y el corte por percentil puede marcar un número distinto del 5 % nominal.
- Próximo paso: v05: mezclas gaussianas (GMM con mclust), selección de componentes por BIC y criterio del apunte (5.º percentil de la probabilidad máxima y densidad).
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v04_multivariado.R
# v04 — Valores atípicos multivariados: distancia de Mahalanobis (clásica y robusta)
# =============================================================================
# Qué hace:
#   1. Calcula la distancia de Mahalanobis al cuadrado con media/covarianza
#      clásicas y con el estimador robusto MCD, en dos escenarios:
#        E1 = 4 variables numéricas estandarizadas (pago y megas en log1p)
#        E2 = E1 + 8 componentes principales de las 10 variables Si/No (12 dim.)
#   2. Aplica el corte teórico del apunte (chi-cuadrado, p = 0,975 y 0,999) y
#      comprueba si ese corte es creíble con estos datos.
#   3. Estudia la sensibilidad del MCD al parámetro alpha (cuántas filas usa).
#   4. Como el corte chi-cuadrado resulta poco fiable aquí (ver bitácora), define
#      un corte empírico por percentil (top 5 % y top 1 %). Con estos datos el
#      MCD con megas se degenera (la varianza robusta de megas casi desaparece por
#      el valor repetido 55), así que se recomienda la distancia clásica en E1 y se
#      añade un MCD sin megas como complemento robusto.
#   5. Explica por qué se marca cada fila (variable que más se aleja) y cuántas
#      de las filas marcadas ya eran visibles en v03 (univariado).
# Requiere haber corrido antes v02 (escenarios) y v03 (marcas univariadas).
# NINGUNA fila se elimina: solo se marca.
# =============================================================================

source(here::here("R", "00_config.R"),        encoding = "UTF-8")
source(here::here("R", "utils_metodos.R"),    encoding = "UTF-8")
source(here::here("R", "utils_graficos.R"),   encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),   encoding = "UTF-8")
cargar_paquetes(c("robustbase"))

# ---- Parámetros de esta fase -------------------------------------------------
ALFA_MCD_E1  <- 0.75               # fracción de filas que usa el MCD en E1
ALFA_MCD_E2  <- 0.90               # idem en E2 (con 0,75 el MCD queda singular)
ALFAS_PRUEBA <- c(0.5, 0.6, 0.75, 0.9)   # para el estudio de sensibilidad
P_CHI_LEVE   <- 0.975              # corte chi-cuadrado "sospechoso"
P_CHI_EXTREMO <- 0.999             # corte chi-cuadrado "extremo"
PCT_MV_REC   <- 0.95               # percentil del corte empírico recomendado (top 5 %)
PCT_MV_EXT   <- 0.99               # percentil del corte empírico extremo (top 1 %)
N_CASOS_TOP  <- 20

# -----------------------------------------------------------------------------
# 1. Datos
# -----------------------------------------------------------------------------
datos <- readRDS(file.path(RUTAS$processed, "datos_preparados.rds"))
esc   <- readRDS(file.path(RUTAS$processed, "escenarios.rds"))
marcas_uni <- readr::read_csv(file.path(RUTAS$tablas, "v03_marcas_univariadas.csv"),
                              show_col_types = FALSE)
stopifnot(all(as.character(marcas_uni$id_boleta) == as.character(datos$id_boleta)))
n <- nrow(datos)
X1 <- esc$E1$X_completa; p1 <- ncol(X1)
X1s <- X1[, c("pago_log", "dias_int", "dias_redes")]; p1s <- ncol(X1s)   # E1 sin megas
X2 <- esc$E2$X_completa; p2 <- ncol(X2)
message("Filas: ", n, " | E1: ", p1, " variables | E2: ", p2, " variables")

# -----------------------------------------------------------------------------
# 2. Distancias clásicas y robustas
# -----------------------------------------------------------------------------
d2_cla_E1 <- mahalanobis_clasica(X1)
d2_cla_E2 <- mahalanobis_clasica(X2)
rob_E1 <- mahalanobis_robusta(X1, alpha = ALFA_MCD_E1)
rob_E2 <- mahalanobis_robusta(X2, alpha = ALFA_MCD_E2)
d2_cla_E1s <- mahalanobis_clasica(X1s)
rob_E1s <- mahalanobis_robusta(X1s, alpha = ALFA_MCD_E1)
stopifnot(rob_E1$valido, rob_E2$valido, rob_E1s$valido)   # si no, el script se detiene y no registra nada
d2_rob_E1 <- rob_E1$d2
d2_rob_E2 <- rob_E2$d2
d2_rob_E1s <- rob_E1s$d2
message("MCD E1 (alpha ", ALFA_MCD_E1, ") usó ", rob_E1$h, " filas | MCD E2 (alpha ", ALFA_MCD_E2, ") usó ", rob_E2$h)

corte_chi <- function(p, df) stats::qchisq(p, df)
n_sobre <- function(d2, df, p) sum(d2 > corte_chi(p, df))

# -----------------------------------------------------------------------------
# 3. Sensibilidad del MCD a alpha (¿es estable el corte chi-cuadrado?)
# -----------------------------------------------------------------------------
sens <- do.call(rbind, lapply(c("E1", "E1_sin_megas", "E2"), function(e) {
  X <- switch(e, E1 = X1, E1_sin_megas = X1s, E2 = X2)
  p <- ncol(X)
  do.call(rbind, lapply(ALFAS_PRUEBA, function(a) {
    r <- mahalanobis_robusta(X, alpha = a)
    data.frame(
      escenario = e, dimension = p, alpha = a, filas_usadas_mcd = r$h,
      mcd_valido = r$valido,
      n_sobre_chi_0975 = n_sobre(r$d2, p, P_CHI_LEVE),
      n_sobre_chi_0999 = n_sobre(r$d2, p, P_CHI_EXTREMO),
      pct_sobre_chi_0975 = round(100 * n_sobre(r$d2, p, P_CHI_LEVE) / n, 1),
      mediana_d2_sobre_mediana_chi2 = round(stats::median(r$d2) / stats::qchisq(0.5, p), 2),
      aviso = ifelse(is.na(r$aviso), "", r$aviso),
      stringsAsFactors = FALSE)
  }))
}))
rownames(sens) <- NULL
print(sens[, c("escenario", "alpha", "filas_usadas_mcd", "mcd_valido", "n_sobre_chi_0975", "n_sobre_chi_0999")])

# Cuántas filas "esperaría" el corte si los datos fueran normales multivariados:
esperado_0975 <- round(n * (1 - P_CHI_LEVE)); esperado_0999 <- round(n * (1 - P_CHI_EXTREMO))

# -----------------------------------------------------------------------------
# 4. Cortes y marcas
# -----------------------------------------------------------------------------
corte_emp <- function(d2, p) as.numeric(stats::quantile(d2, p, type = 7))
marcar <- function(d2, corte) d2 > corte

cortes <- data.frame(
  metodo = c("clasica_E1", "robusta_E1", "clasica_E2", "robusta_E2", "clasica_E1_sin_megas", "robusta_E1_sin_megas"),
  dimension = c(p1, p1, p2, p2, p1s, p1s),
  d2 = I(list(d2_cla_E1, d2_rob_E1, d2_cla_E2, d2_rob_E2, d2_cla_E1s, d2_rob_E1s)),
  stringsAsFactors = FALSE)

resumen_conteos <- do.call(rbind, lapply(seq_len(nrow(cortes)), function(i) {
  d2 <- cortes$d2[[i]]; p <- cortes$dimension[i]
  data.frame(
    metodo = cortes$metodo[i], dimension = p,
    n_chi_0975 = n_sobre(d2, p, P_CHI_LEVE), n_chi_0999 = n_sobre(d2, p, P_CHI_EXTREMO),
    n_esperado_0975_si_normal = esperado_0975, n_esperado_0999_si_normal = esperado_0999,
    n_percentil_95 = sum(marcar(d2, corte_emp(d2, PCT_MV_REC))),
    n_percentil_99 = sum(marcar(d2, corte_emp(d2, PCT_MV_EXT))),
    corte_percentil_95 = round(corte_emp(d2, PCT_MV_REC), 3),
    corte_percentil_99 = round(corte_emp(d2, PCT_MV_EXT), 3),
    stringsAsFactors = FALSE)
}))
print(resumen_conteos)

# Recomendada: distancia CLÁSICA en E1 (4 variables), top 5 %; extrema: top 1 %
marca_rec_E1  <- marcar(d2_cla_E1, corte_emp(d2_cla_E1, PCT_MV_REC))
marca_ext_E1  <- marcar(d2_cla_E1, corte_emp(d2_cla_E1, PCT_MV_EXT))
marca_cla_E1_chi <- d2_cla_E1 > corte_chi(P_CHI_EXTREMO, p1)
marca_rob_E1_p95 <- marcar(d2_rob_E1, corte_emp(d2_rob_E1, PCT_MV_REC))     # degenerada (ver comentarios)
marca_rob_E1_p99 <- marcar(d2_rob_E1, corte_emp(d2_rob_E1, PCT_MV_EXT))
marca_cla_E2_p95 <- marcar(d2_cla_E2, corte_emp(d2_cla_E2, PCT_MV_REC))
marca_rob_E2_p95 <- marcar(d2_rob_E2, corte_emp(d2_rob_E2, PCT_MV_REC))
marca_rob_E1s_p95 <- marcar(d2_rob_E1s, corte_emp(d2_rob_E1s, PCT_MV_REC))  # robusta sin megas
marca_rob_E1s_p99 <- marcar(d2_rob_E1s, corte_emp(d2_rob_E1s, PCT_MV_EXT))

# Puntuaciones continuas 0-1 (percentil de la distancia): se usarán en el consenso (v08)
puntuacion_mv      <- rank(d2_cla_E1,  ties.method = "average") / n   # recomendada
puntuacion_mv_rob3 <- rank(d2_rob_E1s, ties.method = "average") / n   # robusta sin megas

# ¿Por qué falla el MCD con megas? Varianza robusta frente a la clásica (todas valen 1 al estandarizar)
tabla_varianza <- data.frame(
  variable = colnames(X1),
  varianza_clasica = round(diag(stats::cov(X1)), 4),
  varianza_robusta_mcd_E1 = round(diag(rob_E1$covarianza), 6),
  stringsAsFactors = FALSE)
tabla_varianza$razon_robusta_sobre_clasica <- round(tabla_varianza$varianza_robusta_mcd_E1 / tabla_varianza$varianza_clasica, 6)
print(tabla_varianza)

# -----------------------------------------------------------------------------
# 5. Comparaciones: clásica vs robusta y E1 vs E2
# -----------------------------------------------------------------------------
comparacion <- data.frame(
  comparacion = c("Clásica vs robusta con megas (E1), correlación de Spearman",
                  "Clásica vs robusta (E2), correlación de Spearman",
                  "Clásica E1 vs robusta sin megas, correlación de Spearman",
                  "Top 5 %: clásica E1 vs robusta con megas (E1), Jaccard",
                  "Top 5 %: clásica E1 vs robusta sin megas, Jaccard",
                  "Top 5 %: clásica E1 vs clásica E2, Jaccard",
                  "Top 1 %: clásica E1 vs robusta sin megas, Jaccard"),
  valor = round(c(
    stats::cor(d2_cla_E1, d2_rob_E1, method = "spearman"),
    stats::cor(d2_cla_E2, d2_rob_E2, method = "spearman"),
    stats::cor(d2_cla_E1, d2_rob_E1s, method = "spearman"),
    jaccard_logico(marca_rec_E1, marca_rob_E1_p95),
    jaccard_logico(marca_rec_E1, marca_rob_E1s_p95),
    jaccard_logico(marca_rec_E1, marca_cla_E2_p95),
    jaccard_logico(marca_ext_E1, marca_rob_E1s_p99)), 3),
  stringsAsFactors = FALSE)
print(comparacion)

# -----------------------------------------------------------------------------
# 6. ¿Por qué se marca cada fila? Variable que más se aleja del centro (E1, distancia clásica)
# -----------------------------------------------------------------------------
z_cla_E1 <- sweep(X1, 2, colMeans(X1), "-") / rep(apply(X1, 2, stats::sd), each = n)
variable_principal <- colnames(X1)[max.col(abs(z_cla_E1), ties.method = "first")]
variable_principal[!marca_rec_E1] <- NA_character_
tabla_variable_principal <- as.data.frame(table(variable_principal, useNA = "no"), stringsAsFactors = FALSE)
names(tabla_variable_principal) <- c("variable_principal", "n_filas_marcadas")
tabla_variable_principal$pct <- round(100 * tabla_variable_principal$n_filas_marcadas / sum(marca_rec_E1), 1)
print(tabla_variable_principal)

# Cruce con v03: ¿las filas multivariadas ya eran atípicas por una sola variable?
atipico_univ <- marcas_uni$atipico_univ
cruce <- data.frame(
  grupo = c("Marcadas en multivariado (top 5 % clásico E1)", "  ... y también atípicas univariadas (v03)",
            "  ... solo vistas en conjunto (no univariadas)", "Atípicas univariadas (v03) no marcadas en multivariado"),
  n_filas = c(sum(marca_rec_E1), sum(marca_rec_E1 & atipico_univ), sum(marca_rec_E1 & !atipico_univ),
              sum(!marca_rec_E1 & atipico_univ)),
  stringsAsFactors = FALSE)
cruce$pct_de_marcadas_mv <- c(100, round(100 * cruce$n_filas[2:3] / cruce$n_filas[1], 1), NA)
print(cruce)

# -----------------------------------------------------------------------------
# 7. Tabla de marcas por fila y casos más extremos
# -----------------------------------------------------------------------------
marcas_mv <- data.frame(
  id_boleta = datos$id_boleta,
  d2_clasica_E1 = round(d2_cla_E1, 4), d2_robusta_E1 = round(d2_rob_E1, 4),
  d2_clasica_E2 = round(d2_cla_E2, 4), d2_robusta_E2 = round(d2_rob_E2, 4),
  d2_robusta_E1_sin_megas = round(d2_rob_E1s, 4),
  puntuacion_mv = round(puntuacion_mv, 5), puntuacion_mv_rob3 = round(puntuacion_mv_rob3, 5),
  mv_clasica_E1_chi0999 = marca_cla_E1_chi,
  mv_clasica_E1_p95 = marca_rec_E1, mv_clasica_E1_p99 = marca_ext_E1,
  mv_robusta_E1_p95 = marca_rob_E1_p95, mv_robusta_E1_p99 = marca_rob_E1_p99,
  mv_clasica_E2_p95 = marca_cla_E2_p95, mv_robusta_E2_p95 = marca_rob_E2_p95,
  mv_robusta_E1_sin_megas_p95 = marca_rob_E1s_p95, mv_robusta_E1_sin_megas_p99 = marca_rob_E1s_p99,
  mv_recomendado = marca_rec_E1,
  variable_principal = variable_principal,
  stringsAsFactors = FALSE)

orden_top <- order(d2_cla_E1, decreasing = TRUE)[seq_len(N_CASOS_TOP)]
casos_top <- data.frame(
  posicion = seq_len(N_CASOS_TOP), id_boleta = datos$id_boleta[orden_top],
  pago = datos$pago[orden_top], megas = datos$megas[orden_top],
  dias_int = datos$dias_int[orden_top], dias_redes = datos$dias_redes[orden_top],
  d2_clasica_E1 = round(d2_cla_E1[orden_top], 2),
  d2_robusta_E1_sin_megas = round(d2_rob_E1s[orden_top], 2),
  variable_principal = colnames(X1)[max.col(abs(z_cla_E1[orden_top, , drop = FALSE]), ties.method = "first")],
  atipico_univariado_v03 = atipico_univ[orden_top],
  stringsAsFactors = FALSE)
print(casos_top)

# -----------------------------------------------------------------------------
# 8. Figuras
# -----------------------------------------------------------------------------
# 8.1 Histograma de la distancia vs densidad chi-cuadrado teórica
datos_hist <- rbind(
  data.frame(tipo = sprintf("Clásica, 4 variables (%d g.l.)", p1), df = p1, d2 = d2_cla_E1),
  data.frame(tipo = sprintf("Robusta MCD sin megas, 3 variables (%d g.l.)", p1s), df = p1s, d2 = d2_rob_E1s))
LIM_X <- 30
curva <- do.call(rbind, lapply(unique(datos_hist$tipo), function(t) {
  g <- datos_hist$df[datos_hist$tipo == t][1]
  data.frame(tipo = t, d2 = seq(0.01, LIM_X, length.out = 400),
             dens = stats::dchisq(seq(0.01, LIM_X, length.out = 400), df = g), corte = qchisq(P_CHI_LEVE, g))
}))
g_hist <- ggplot2::ggplot(datos_hist[datos_hist$d2 <= LIM_X, ], ggplot2::aes(x = d2)) +
  ggplot2::geom_histogram(ggplot2::aes(y = ggplot2::after_stat(density)), bins = 60,
                          fill = COLOR_NORMAL, alpha = 0.75) +
  ggplot2::geom_line(data = curva, ggplot2::aes(y = dens), color = COLOR_ANOMALIA, linewidth = 0.9) +
  ggplot2::geom_vline(data = unique(curva[, c("tipo", "corte")]), ggplot2::aes(xintercept = corte), linetype = "dashed") +
  ggplot2::facet_wrap(~ tipo, ncol = 1) +
  ggplot2::labs(
    title = "La distancia de Mahalanobis no sigue la chi-cuadrado teórica",
    subtitle = sprintf("Roja: chi-cuadrado teórica | punteada: corte p = %s.\nSe muestran distancias hasta %d (el resto se omite).",
                       P_CHI_LEVE, LIM_X),
    x = "Distancia de Mahalanobis al cuadrado", y = "Densidad") +
  tema_proyecto()
guardar_figura(g_hist, "v04_distancia_vs_chi2.png", ancho = 8, alto = 7)

# 8.2 Clásica vs robusta con megas (raíz de la distancia, ejes logarítmicos)
datos_dd <- data.frame(clasica = sqrt(d2_cla_E1), robusta = sqrt(d2_rob_E1),
                       grupo = ifelse(marca_ext_E1, "Top 1 % clásico",
                                      ifelse(marca_rec_E1, "Top 5 % clásico", "Resto")))
datos_dd$grupo <- factor(datos_dd$grupo, levels = c("Resto", "Top 5 % clásico", "Top 1 % clásico"))
g_dd <- ggplot2::ggplot(datos_dd[order(datos_dd$grupo), ], ggplot2::aes(x = clasica, y = robusta, color = grupo)) +
  ggplot2::geom_point(alpha = 0.45, size = 1.1) +
  ggplot2::geom_vline(xintercept = sqrt(corte_chi(P_CHI_LEVE, p1)), linetype = "dashed", color = "grey40") +
  ggplot2::geom_hline(yintercept = sqrt(corte_chi(P_CHI_LEVE, p1)), linetype = "dashed", color = "grey40") +
  ggplot2::scale_color_manual(values = c("Resto" = COLOR_NORMAL, "Top 5 % clásico" = "#ff9896", "Top 1 % clásico" = COLOR_ANOMALIA), name = NULL) +
  ggplot2::scale_x_continuous(trans = "log2") + ggplot2::scale_y_continuous(trans = "log2") +
  ggplot2::labs(
    title = "Distancia clásica frente a robusta con megas (E1)",
    subtitle = "Punteadas: corte chi-cuadrado 0,975.\nLa distancia robusta llega a miles porque la varianza robusta de megas casi es cero.",
    x = "Raíz de la distancia clásica (escala log2)", y = "Raíz de la distancia robusta (escala log2)") +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_dd, "v04_clasica_vs_robusta.png", ancho = 7.5, alto = 6)

# 8.3 pago frente a megas, con las filas marcadas
datos_pm <- data.frame(pago = datos$pago, megas = datos$megas,
                       marcada = ifelse(marca_rec_E1, "Marcada (top 5 % clásico)", "No marcada"))
g_pm <- ggplot2::ggplot(datos_pm[order(datos_pm$marcada, decreasing = TRUE), ],
                        ggplot2::aes(x = megas, y = pago, color = marcada)) +
  ggplot2::geom_point(alpha = 0.4, size = 1.2) +
  ggplot2::scale_x_continuous(trans = "log10", labels = scales::label_number(big.mark = ".", decimal.mark = ",")) +
  ggplot2::scale_y_continuous(trans = "log10") +
  ggplot2::scale_color_manual(values = c("No marcada" = COLOR_NORMAL, "Marcada (top 5 % clásico)" = COLOR_ANOMALIA), name = NULL) +
  ggplot2::labs(title = "Filas marcadas por Mahalanobis en el plano pago-megas",
                subtitle = "Escalas logarítmicas. Solo se ven 2 de las 4 variables: las demás también influyen en la marca.",
                x = "Megas consumidos (q039, escala log10)", y = "Pago mensual (q038, escala log10)") +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_pm, "v04_pago_vs_megas_marcadas.png", ancho = 8, alto = 6)

# 8.4 Sensibilidad a alpha
sens$etiqueta_valido <- ifelse(sens$mcd_valido, "MCD válido", "MCD con aviso (singular)")
esperado_por_escenario <- unique(sens[, c("escenario")])
g_sens <- ggplot2::ggplot(sens, ggplot2::aes(x = factor(alpha), y = n_sobre_chi_0975, fill = etiqueta_valido)) +
  ggplot2::geom_col() +
  ggplot2::geom_text(ggplot2::aes(label = n_sobre_chi_0975), vjust = -0.4, size = 3.2) +
  ggplot2::geom_hline(yintercept = esperado_0975, linetype = "dashed") +
  ggplot2::facet_wrap(~ escenario) +
  ggplot2::scale_fill_manual(values = c("MCD válido" = COLOR_NORMAL, "MCD con aviso (singular)" = "grey60"), name = NULL) +
  ggplot2::scale_y_continuous(expand = ggplot2::expansion(mult = c(0, 0.12))) +
  ggplot2::labs(title = "El número de filas sobre el corte chi-cuadrado cambia mucho con alpha",
                subtitle = sprintf("Línea punteada: %d filas, lo que se esperaría con datos normales.\nFilas con distancia robusta > chi-cuadrado p = %s.",
                                   esperado_0975, P_CHI_LEVE),
                x = "alpha del MCD (fracción de filas usada)", y = "Filas sobre el corte") +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_sens, "v04_sensibilidad_alpha.png", ancho = 9, alto = 5)

# -----------------------------------------------------------------------------
# 9. Tablas
# -----------------------------------------------------------------------------
guardar_tabla <- function(tabla, nombre) readr::write_csv(tabla, file.path(RUTAS$tablas, nombre))
guardar_tabla(marcas_mv,                "v04_marcas_multivariadas.csv")
guardar_tabla(sens,                     "v04_sensibilidad_mcd.csv")
guardar_tabla(resumen_conteos,          "v04_resumen_conteos.csv")
guardar_tabla(comparacion,              "v04_comparacion_metodos.csv")
guardar_tabla(tabla_variable_principal, "v04_variable_principal.csv")
guardar_tabla(cruce,                    "v04_cruce_con_univariado.csv")
guardar_tabla(casos_top,                "v04_casos_mas_extremos.csv")
guardar_tabla(tabla_varianza,           "v04_varianza_robusta_vs_clasica.csv")
saveRDS(list(centro_E1 = rob_E1$centro, cov_E1 = rob_E1$covarianza, h_E1 = rob_E1$h,
             centro_E2 = rob_E2$centro, cov_E2 = rob_E2$covarianza, h_E2 = rob_E2$h,
             alfa_E1 = ALFA_MCD_E1, alfa_E2 = ALFA_MCD_E2),
        file.path(RUTAS$modelos, "v04_mcd.rds"))

# -----------------------------------------------------------------------------
# 10. Resumen en consola y registro en la bitácora
# -----------------------------------------------------------------------------
fila <- function(m) resumen_conteos[resumen_conteos$metodo == m, ]
sv <- function(e, a) sens[sens$escenario == e & sens$alpha == a, ]
message("\nFilas marcadas (top 5 % clásico E1): ", sum(marca_rec_E1), " | también univariadas: ",
        sum(marca_rec_E1 & atipico_univ), " | solo en conjunto: ", sum(marca_rec_E1 & !atipico_univ))

if (!version_registrada("v04")) {
  registrar_version(
    version  = "v04",
    titulo   = "Atípicos multivariados (Mahalanobis)",
    script   = "scripts/v04_multivariado.R",
    objetivo = "Detectar filas atípicas por la combinación de variables con la distancia de Mahalanobis (clásica y robusta MCD) en los escenarios E1 y E2, comprobar si el corte chi-cuadrado del apunte es creíble con estos datos y definir un corte empírico.",
    cambios  = c(
      "Añadido: scripts/v04_multivariado.R (distancias clásica y robusta en E1, E1 sin megas y E2, sensibilidad a alpha, 4 figuras, 8 tablas)",
      "Modificado: R/utils_metodos.R, con mahalanobis_clasica(), mahalanobis_robusta() y jaccard_logico()",
      "Añadido: outputs/tablas/v04_marcas_multivariadas.csv, con distancias, puntuaciones 0-1 y marcas por fila (se usará en el consenso)",
      "Añadido: outputs/modelos/v04_mcd.rds, con centro y covarianza robustos"
    ),
    decisiones = c(
      "Ninguna fila se elimina: solo se marca.",
      sprintf("MCD con alpha = %g en E1 y E1 sin megas, y alpha = %g en E2: con alpha = 0,5 el MCD queda singular porque el %.1f %% de las filas tiene el mismo valor de megas (55); con alpha = 0,75 en E2 queda singular (aviso de robustbase, ver v04_sensibilidad_mcd.csv).",
              ALFA_MCD_E1, ALFA_MCD_E2, 100 * mean(datos$megas == 55)),
      sprintf("El corte chi-cuadrado del apunte se calcula y se informa, pero NO se usa como criterio principal: con MCD válido marca entre %.1f %% y %.1f %% de las filas (se esperaría %.1f %%). Los datos no son normales multivariados (megas con una masa en 55 y días discretos de 1 a 7).",
              min(sens$pct_sobre_chi_0975[sens$mcd_valido]), max(sens$pct_sobre_chi_0975[sens$mcd_valido]), 100 * (1 - P_CHI_LEVE)),
      sprintf("El MCD con las 4 variables se degenera: la varianza robusta de megas_log es %g veces la clásica, así que la distancia robusta solo mide si megas se aleja de 55 (distancias de hasta %.0f). Por eso el criterio recomendado es la distancia clásica en E1.",
              tabla_varianza$razon_robusta_sobre_clasica[tabla_varianza$variable == "megas_log"], max(d2_rob_E1)),
      sprintf("Criterio recomendado: top 5 %% (percentil %g) de la distancia clásica en E1; el top 1 %% se usa como nivel extremo. La distancia robusta sin megas (3 variables) queda como complemento, no como criterio.", 100 * PCT_MV_REC),
      "Las puntuaciones continuas (percentil de la distancia) quedan guardadas para el consenso de v08."
    ),
    parametros = list(semilla = SEMILLA, alfa_mcd_E1 = ALFA_MCD_E1, alfa_mcd_E2 = ALFA_MCD_E2,
                      alfas_prueba = ALFAS_PRUEBA, p_chi = c(P_CHI_LEVE, P_CHI_EXTREMO),
                      percentiles = c(PCT_MV_REC, PCT_MV_EXT), nsamp_mcd = 500,
                      dim_E1 = p1, dim_E1_sin_megas = p1s, dim_E2 = p2),
    resultados = list(
      clasica_E1_chi0975 = fila("clasica_E1")$n_chi_0975, clasica_E1_chi0999 = fila("clasica_E1")$n_chi_0999,
      robusta_E1_chi0975 = fila("robusta_E1")$n_chi_0975, robusta_E1_chi0999 = fila("robusta_E1")$n_chi_0999,
      robusta_E1_sin_megas_chi0975 = fila("robusta_E1_sin_megas")$n_chi_0975,
      clasica_E2_chi0975 = fila("clasica_E2")$n_chi_0975, robusta_E2_chi0975 = fila("robusta_E2")$n_chi_0975,
      esperado_chi0975_si_normal = esperado_0975,
      mcd_E1_alpha05_valido = sv("E1", 0.5)$mcd_valido, mcd_E2_alpha075_valido = sv("E2", 0.75)$mcd_valido,
      razon_varianza_robusta_megas = tabla_varianza$razon_robusta_sobre_clasica[tabla_varianza$variable == "megas_log"],
      spearman_clasica_robusta_E1 = comparacion$valor[1], spearman_clasica_robusta_sin_megas = comparacion$valor[3],
      jaccard_top5_clasica_robusta_sin_megas = comparacion$valor[5],
      filas_marcadas_recomendado = sum(marca_rec_E1), filas_extremas_top1 = sum(marca_ext_E1),
      marcadas_tambien_univariadas = sum(marca_rec_E1 & atipico_univ),
      marcadas_solo_en_conjunto = sum(marca_rec_E1 & !atipico_univ)
    ),
    problemas = c(
      "El MCD no se puede calcular con alpha = 0,5 en E1: más de la mitad de las filas comparte el valor 55 en q039 y robustbase avisa de ajuste exacto (varianza cero).",
      "Con megas incluida, el MCD válido (alpha 0,6 a 0,9) produce distancias enormes porque su varianza en megas es casi cero; deja de ser un detector multivariado.",
      "Con el corte chi-cuadrado teórico el MCD marca demasiadas filas y su número cambia mucho según alpha (ver v04_sensibilidad_mcd.csv): el supuesto de normalidad no se cumple.",
      "El MCD sin megas marca sobre todo filas con pocos días de uso (variables discretas con tope en 7), que no son necesariamente anomalías.",
      "Se probó también el MCD regularizado (MRCD, paquete rrcov) en una exploración previa y dio distancias degeneradas (todas las filas sobre el corte); no se usó ni se investigó más.",
      "Las variables de días y las componentes de las variables Si/No son discretas, así que hay empates en la distancia y el corte por percentil puede marcar un número distinto del 5 % nominal."
    ),
    siguiente = "v05: mezclas gaussianas (GMM con mclust), selección de componentes por BIC y criterio del apunte (5.º percentil de la probabilidad máxima y densidad)."
  )
} else {
  message("La versión v04 ya estaba registrada: se omite el registro (los resultados sí se recalcularon).")
}
````

---

## v05 — Mezclas gaussianas (GMM)
- Fecha y hora: 2026-11-22 14:48 (America/La_Paz)
- Script: bitacora/versiones/v05_20261122_gmm.R  (md5: c089bebfe4d74f43c7af388ec209b268)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Ajustar mezclas gaussianas con mclust a la matriz completa (E1 y E2), elegir el número de componentes, aplicar los criterios del apunte (probabilidad posterior máxima y densidad baja) y medir la estabilidad de las marcas.
- Cambios respecto a v04 (líneas añadidas: 232, eliminadas: 290):
  - Añadido: scripts/v05_gmm.R (curva BIC, ajuste final, estabilidad al cambiar G, 5 figuras, 8 tablas)
  - Modificado: R/utils_metodos.R, con curva_bic_gmm(), elegir_G_codo() y ajustar_gmm_fijo()
  - Añadido: outputs/tablas/v05_marcas_gmm.csv, con grupo, probabilidad, log-densidad, puntuación 0-1 y marcas por fila
  - Añadido: outputs/modelos/v05_gmm.rds, con los modelos mclust finales
- Decisiones y justificación:
  - Ninguna fila se elimina: solo se marca.
  - El GMM usa la matriz completa (todas las filas), no los perfiles únicos: la frecuencia de cada perfil es información que la mezcla debe modelar.
  - Se usa el prior conjugado de mclust (priorControl()): sin él, con G hasta 20 el BIC mejora hasta componentes con varianza casi cero que se pegan a los valores repetidos.
  - G se elige con una regla del codo (menor G tal que añadir otro grupo mejora el BIC menos de 5 %), porque el BIC máximo cae en el límite del rango (G = 9 en E1, G = 4 en E2). Resultado: G = 3 en E1 y G = 4 en E2.
  - Criterio GMM recomendado: E1, el 5 % de filas con menor log-densidad. El percentil 5 de la probabilidad máxima se calcula y se informa, pero no se recomienda si no discrimina (percentil 5 = 0.986 en E1, 1.000 en E2).
  - La puntuación continua (percentil de -log densidad) queda guardada para el consenso de v08.
- Parámetros:
  - semilla: 123
  - G_rango: 1, 9
  - umbral_codo: 0.05
  - G_E1: 3
  - G_E2: 4
  - G_sensibilidad: 2, 3, 5, 9
  - pct_densidad: 0.05, 0.01
  - pct_pmax: 0.05
  - modelo_E1: VVV
  - modelo_E2: VVV
- Resultados clave:
  - G_E1: 3
  - modelo_E1: VVV
  - G_mejor_bic_E1: 9
  - retrocesos_bic_E1: 1
  - G_E2: 4
  - modelo_E2: VVV
  - G_mejor_bic_E2: 4
  - retrocesos_bic_E2: 1
  - dif_max_log_densidad_vs_densityMclust: 5.55e-17
  - E1_densidad_p5: 252
  - E1_densidad_p1: 51
  - E1_p5_prob_max: 0.9857
  - E1_pmax_bajo_p5: 251
  - E2_densidad_p5: 252
  - E2_p5_prob_max: 0.9997
  - jaccard_G3_vs_G5: 0.585
  - jaccard_G3_vs_G9: 0.457
  - jaccard_G2_vs_G3: 0.37
  - gmm_tambien_univariadas: 92
  - gmm_tambien_mahalanobis: 119
  - gmm_solo: 123
  - jaccard_gmm_mahalanobis: 0.309
  - jaccard_gmm_univariado: 0.176
- Problemas encontrados y solución:
  - El BIC no tiene un máximo interior: con G hasta 20 y sin prior sigue mejorando hasta soluciones degeneradas (probado en una exploración previa, no guardado), señal de que los valores repetidos (megas = 55, días de 1 a 7) no se ajustan bien a gaussianas.
  - La curva BIC con prior retrocede 1 vez/veces en E1 y 1 en E2 al subir G; en E2 el BIC pasa de -336 (G = 4) a -48693 (G = 5). La elección de G por el codo es una convención, no un óptimo.
  - Las filas marcadas cambian con G: el Jaccard entre G = 3 y G = 5 es 0.58, y entre G = 3 y G = 9 es 0.46.
  - El criterio de probabilidad posterior máxima no discrimina cuando los grupos están bien separados (casi todas las filas con probabilidad cercana a 1); el corte del percentil 5 marca diferencias mínimas.
  - E2 incluye componentes principales de variables Si/No (discretas); la mezcla gaussiana es una aproximación débil ahí, por lo que E2 se informa pero E1 es el escenario recomendado.
- Próximo paso: v06: LOF (dbscan) sobre perfiles únicos, con varios minPts, umbrales y escenarios E1, E2 y E3 (Gower).
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v05_gmm.R
# v05 — Mezclas gaussianas (GMM) con mclust (apunte, tema de modelos de mezcla)
# =============================================================================
# Qué hace:
#   1. Ajusta mezclas gaussianas a la matriz completa (todas las filas, sin
#      colapsar perfiles repetidos) en E1 (4 variables) y E2 (12 dimensiones).
#   2. Estudia el BIC para G = 1..9 componentes y elige G con una regla del codo
#      (el BIC no tiene un máximo claro: sigue subiendo con más componentes).
#   3. Aplica los dos criterios del apunte:
#        a) probabilidad posterior máxima baja (por debajo del percentil 5);
#        b) densidad baja bajo la mezcla (percentiles 5 y 1 de la log-densidad).
#   4. Mide la estabilidad de las filas marcadas al cambiar G (2, 3, 5, 9).
#   5. Describe los grupos y cruza las marcas con v03 (univariado) y v04 (Mahalanobis).
# Requiere v02, v03 y v04. NINGUNA fila se elimina: solo se marca.
# =============================================================================

source(here::here("R", "00_config.R"),        encoding = "UTF-8")
source(here::here("R", "utils_metodos.R"),    encoding = "UTF-8")
source(here::here("R", "utils_graficos.R"),   encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),   encoding = "UTF-8")
cargar_paquetes(c("mclust"))

# ---- Parámetros de esta fase -------------------------------------------------
G_RANGO         <- 1:9           # rango de componentes del apunte
UMBRAL_CODO     <- 0.05          # regla del codo: mejora relativa mínima del BIC para añadir un grupo
G_SENSIBILIDAD  <- c(2, 3, 5, 9) # valores de G para el estudio de estabilidad
PCT_DENS_REC    <- 0.05          # percentil de la log-densidad que se marca (recomendado)
PCT_DENS_EXT    <- 0.01          # nivel extremo
PCT_PMAX        <- 0.05          # percentil de la probabilidad posterior máxima (apunte)
PMAX_MIN_INFORMATIVO <- 0.95     # si el percentil 5 de pmax supera esto, el criterio no discrimina

# -----------------------------------------------------------------------------
# 1. Datos
# -----------------------------------------------------------------------------
datos <- readRDS(file.path(RUTAS$processed, "datos_preparados.rds"))
esc   <- readRDS(file.path(RUTAS$processed, "escenarios.rds"))
marcas_uni <- readr::read_csv(file.path(RUTAS$tablas, "v03_marcas_univariadas.csv"), show_col_types = FALSE)
marcas_mv  <- readr::read_csv(file.path(RUTAS$tablas, "v04_marcas_multivariadas.csv"), show_col_types = FALSE)
stopifnot(all(as.character(marcas_uni$id_boleta) == as.character(datos$id_boleta)),
          all(as.character(marcas_mv$id_boleta)  == as.character(datos$id_boleta)))
n <- nrow(datos)
X1 <- esc$E1$X_completa
X2 <- esc$E2$X_completa
message("Filas: ", n, " | E1: ", ncol(X1), " variables | E2: ", ncol(X2), " dimensiones")

# -----------------------------------------------------------------------------
# 2. Curva BIC y elección de G (regla del codo)
# -----------------------------------------------------------------------------
curva_E1 <- curva_bic_gmm(X1, G = G_RANGO)
curva_E2 <- curva_bic_gmm(X2, G = G_RANGO)
G_E1 <- elegir_G_codo(curva_E1$tabla, UMBRAL_CODO)
G_E2 <- elegir_G_codo(curva_E2$tabla, UMBRAL_CODO)
G_mejor_bic_E1 <- curva_E1$tabla$G[which.max(curva_E1$tabla$bic)]
G_mejor_bic_E2 <- curva_E2$tabla$G[which.max(curva_E2$tabla$bic)]
message("G por codo: E1 = ", G_E1, " | E2 = ", G_E2, " (el BIC máximo cae en G = ", G_mejor_bic_E1, " y ", G_mejor_bic_E2, ")")
print(curva_E1$tabla); print(curva_E2$tabla)

# Cuántas veces el BIC "retrocede" al subir G (señal de curva irregular)
retrocesos <- function(tabla) sum(diff(tabla$bic) < 0)
retro_E1 <- retrocesos(curva_E1$tabla); retro_E2 <- retrocesos(curva_E2$tabla)

# -----------------------------------------------------------------------------
# 3. Ajuste final y marcas
# -----------------------------------------------------------------------------
gmm_E1 <- ajustar_gmm_fijo(X1, G_E1)
gmm_E2 <- ajustar_gmm_fijo(X2, G_E2)
message("E1: modelo ", gmm_E1$modelo, ", G = ", gmm_E1$G, " | E2: modelo ", gmm_E2$modelo, ", G = ", gmm_E2$G)

# Comprobación: la log-densidad calculada aquí coincide con la de densityMclust() del apunte
set.seed(SEMILLA)
dens_apunte <- mclust::densityMclust(X1, G = G_E1, modelNames = gmm_E1$modelo,
                                     prior = mclust::priorControl(), plot = FALSE, verbose = FALSE)
dif_densidad <- max(abs(log(dens_apunte$density) - gmm_E1$log_densidad))
message("Diferencia máxima con densityMclust() en log-densidad: ", format(dif_densidad, digits = 3))

marcar_menor <- function(x, pct) x < stats::quantile(x, pct, type = 7)

marcas_gmm_de <- function(g) {
  p5_pmax <- as.numeric(stats::quantile(g$pmax, PCT_PMAX, type = 7))
  list(
    dens_p5 = marcar_menor(g$log_densidad, PCT_DENS_REC),
    dens_p1 = marcar_menor(g$log_densidad, PCT_DENS_EXT),
    pmax_p5 = marcar_menor(g$pmax, PCT_PMAX),
    p5_pmax = p5_pmax,
    pmax_informativo = p5_pmax < PMAX_MIN_INFORMATIVO)
}
mk1 <- marcas_gmm_de(gmm_E1)
mk2 <- marcas_gmm_de(gmm_E2)

resumen_gmm <- data.frame(
  escenario = c("E1", "E2"), dimension = c(ncol(X1), ncol(X2)),
  G_codo = c(G_E1, G_E2), G_mejor_bic = c(G_mejor_bic_E1, G_mejor_bic_E2),
  modelo = c(gmm_E1$modelo, gmm_E2$modelo),
  bic = round(c(gmm_E1$bic, gmm_E2$bic), 1), log_verosimilitud = round(c(gmm_E1$loglik, gmm_E2$loglik), 1),
  retrocesos_bic = c(retro_E1, retro_E2),
  n_densidad_p5 = c(sum(mk1$dens_p5), sum(mk2$dens_p5)), n_densidad_p1 = c(sum(mk1$dens_p1), sum(mk2$dens_p1)),
  p5_prob_posterior_max = round(c(mk1$p5_pmax, mk2$p5_pmax), 4),
  n_pmax_bajo_p5 = c(sum(mk1$pmax_p5), sum(mk2$pmax_p5)),
  pmax_informativo = c(mk1$pmax_informativo, mk2$pmax_informativo),
  stringsAsFactors = FALSE)
print(resumen_gmm)

# -----------------------------------------------------------------------------
# 4. Estabilidad al cambiar G (E1)
# -----------------------------------------------------------------------------
fits_sens <- lapply(G_SENSIBILIDAD, function(g) ajustar_gmm_fijo(X1, g))
names(fits_sens) <- paste0("G", G_SENSIBILIDAD)
marcas_sens <- lapply(fits_sens, function(f) marcar_menor(f$log_densidad, PCT_DENS_REC))
estabilidad <- do.call(rbind, lapply(names(marcas_sens), function(a) do.call(rbind, lapply(names(marcas_sens), function(b)
  data.frame(G_a = a, G_b = b, jaccard = round(jaccard_logico(marcas_sens[[a]], marcas_sens[[b]]), 3))))))
sens_resumen <- data.frame(
  G = G_SENSIBILIDAD, modelo = vapply(fits_sens, function(f) f$modelo, character(1)),
  n_densidad_p5 = vapply(marcas_sens, sum, numeric(1)),
  p5_prob_posterior_max = round(vapply(fits_sens, function(f) as.numeric(stats::quantile(f$pmax, PCT_PMAX)), numeric(1)), 4),
  n_tambien_univariadas = vapply(marcas_sens, function(m) sum(m & marcas_uni$atipico_univ), numeric(1)),
  n_tambien_mahalanobis = vapply(marcas_sens, function(m) sum(m & marcas_mv$mv_recomendado), numeric(1)),
  row.names = NULL, stringsAsFactors = FALSE)
print(sens_resumen)
jac_G <- function(a, b) estabilidad$jaccard[estabilidad$G_a == a & estabilidad$G_b == b]

# -----------------------------------------------------------------------------
# 5. Descripción de los grupos (E1, en unidades originales) y cruces
# -----------------------------------------------------------------------------
clase1 <- gmm_E1$clase
perfil_grupos <- do.call(rbind, lapply(sort(unique(clase1)), function(k) {
  i <- clase1 == k
  data.frame(grupo = k, n_filas = sum(i), pct_filas = round(100 * mean(i), 1),
             pago_medio = round(mean(datos$pago[i]), 1), megas_mediana = stats::median(datos$megas[i]),
             pct_megas_55 = round(100 * mean(datos$megas[i] == 55), 1),
             dias_int_medio = round(mean(datos$dias_int[i]), 2), dias_redes_medio = round(mean(datos$dias_redes[i]), 2),
             n_marcadas_densidad_p5 = sum(mk1$dens_p5[i]), pct_marcadas_dentro = round(100 * mean(mk1$dens_p5[i]), 1))
}))
print(perfil_grupos)

atipico_univ <- marcas_uni$atipico_univ
mv_rec <- marcas_mv$mv_recomendado
rec <- mk1$dens_p5     # criterio GMM recomendado: E1, 5 % de menor densidad
cruce <- data.frame(
  grupo = c("Marcadas por GMM (E1, 5 % de menor densidad)", "  ... y atípicas univariadas (v03)",
            "  ... y marcadas por Mahalanobis (v04)", "  ... marcadas solo por GMM (ni v03 ni v04)",
            "Marcadas por v03 o v04 que GMM no marca"),
  n_filas = c(sum(rec), sum(rec & atipico_univ), sum(rec & mv_rec), sum(rec & !atipico_univ & !mv_rec),
              sum(!rec & (atipico_univ | mv_rec))),
  stringsAsFactors = FALSE)
cruce$pct_de_marcadas_gmm <- c(100, round(100 * cruce$n_filas[2:4] / cruce$n_filas[1], 1), NA)
print(cruce)

jaccard_gmm_mv  <- jaccard_logico(rec, mv_rec)
jaccard_gmm_uni <- jaccard_logico(rec, atipico_univ)

# Puntuación continua 0-1 (percentil de -log densidad): mayor = más anómalo. Para el consenso (v08).
puntuacion_gmm <- rank(-gmm_E1$log_densidad, ties.method = "average") / n

# -----------------------------------------------------------------------------
# 6. Tabla de marcas por fila y casos más extremos
# -----------------------------------------------------------------------------
marcas_gmm <- data.frame(
  id_boleta = datos$id_boleta,
  grupo_E1 = gmm_E1$clase, prob_max_E1 = round(gmm_E1$pmax, 5), log_densidad_E1 = round(gmm_E1$log_densidad, 4),
  grupo_E2 = gmm_E2$clase, prob_max_E2 = round(gmm_E2$pmax, 5), log_densidad_E2 = round(gmm_E2$log_densidad, 4),
  puntuacion_gmm = round(puntuacion_gmm, 5),
  gmm_E1_dens_p5 = mk1$dens_p5, gmm_E1_dens_p1 = mk1$dens_p1, gmm_E1_pmax_p5 = mk1$pmax_p5,
  gmm_E2_dens_p5 = mk2$dens_p5, gmm_E2_dens_p1 = mk2$dens_p1, gmm_E2_pmax_p5 = mk2$pmax_p5,
  gmm_recomendado = rec,
  stringsAsFactors = FALSE)

N_TOP <- 20
orden_top <- order(gmm_E1$log_densidad)[seq_len(N_TOP)]
casos_top <- data.frame(
  posicion = seq_len(N_TOP), id_boleta = datos$id_boleta[orden_top],
  pago = datos$pago[orden_top], megas = datos$megas[orden_top],
  dias_int = datos$dias_int[orden_top], dias_redes = datos$dias_redes[orden_top],
  grupo_E1 = clase1[orden_top], log_densidad_E1 = round(gmm_E1$log_densidad[orden_top], 2),
  atipico_univariado_v03 = atipico_univ[orden_top], mahalanobis_v04 = mv_rec[orden_top])
print(casos_top)

# -----------------------------------------------------------------------------
# 7. Figuras
# -----------------------------------------------------------------------------
# 7.1 Curvas BIC
curvas <- rbind(cbind(escenario = "E1 (4 variables)", curva_E1$tabla, codo = curva_E1$tabla$G == G_E1),
                cbind(escenario = "E2 (12 dimensiones)", curva_E2$tabla, codo = curva_E2$tabla$G == G_E2))
g_bic <- ggplot2::ggplot(curvas, ggplot2::aes(x = G, y = bic)) +
  ggplot2::geom_line(color = "grey50") +
  ggplot2::geom_point(ggplot2::aes(color = codo, size = codo)) +
  ggplot2::scale_color_manual(values = c("FALSE" = COLOR_NORMAL, "TRUE" = COLOR_ANOMALIA), labels = c("Otros G", "G elegido (codo)"), name = NULL) +
  ggplot2::scale_size_manual(values = c("FALSE" = 2, "TRUE" = 4), guide = "none") +
  ggplot2::scale_x_continuous(breaks = G_RANGO) +
  ggplot2::facet_wrap(~ escenario, scales = "free_y") +
  ggplot2::labs(title = "La curva BIC es irregular y no da un máximo claro",
                subtitle = sprintf("Mejor modelo por G, con prior de mclust. Regla del codo: mejora menor al %d %%.", round(100 * UMBRAL_CODO)),
                x = "Número de componentes (G)", y = "BIC (mayor es mejor)") +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_bic, "v05_curva_bic.png", ancho = 9, alto = 5)

# 7.2 Distribución de la log-densidad con los cortes
dat_ld <- data.frame(log_densidad = gmm_E1$log_densidad)
corte5 <- stats::quantile(gmm_E1$log_densidad, PCT_DENS_REC); corte1 <- stats::quantile(gmm_E1$log_densidad, PCT_DENS_EXT)
g_ld <- ggplot2::ggplot(dat_ld, ggplot2::aes(x = log_densidad)) +
  ggplot2::geom_histogram(bins = 70, fill = COLOR_NORMAL, alpha = 0.8) +
  ggplot2::geom_vline(xintercept = corte5, color = COLOR_ANOMALIA, linetype = "dashed") +
  ggplot2::geom_vline(xintercept = corte1, color = COLOR_ANOMALIA) +
  ggplot2::labs(title = sprintf("Log-densidad de cada fila bajo la mezcla (E1, G = %d)", G_E1),
                subtitle = "Línea punteada roja: percentil 5. Línea roja continua: percentil 1. Las filas a la izquierda son las más raras.",
                x = "Log-densidad", y = "Número de filas") +
  tema_proyecto()
guardar_figura(g_ld, "v05_log_densidad.png", ancho = 8, alto = 5)

# 7.3 Grupos y marcas en el plano pago-megas
dat_pm <- data.frame(pago = datos$pago, megas = datos$megas, grupo = factor(clase1),
                     marcada = ifelse(rec, "Marcada por GMM", "No marcada"))
g_pm <- ggplot2::ggplot(dat_pm, ggplot2::aes(x = megas, y = pago)) +
  ggplot2::geom_point(ggplot2::aes(color = grupo), alpha = 0.35, size = 1.2) +
  ggplot2::geom_point(data = dat_pm[dat_pm$marcada == "Marcada por GMM", ], shape = 1, size = 2.6, color = COLOR_ANOMALIA, stroke = 0.7) +
  ggplot2::scale_x_continuous(trans = "log10", labels = scales::label_number(big.mark = ".", decimal.mark = ",")) +
  ggplot2::scale_y_continuous(trans = "log10") +
  ggplot2::labs(title = sprintf("Grupos de la mezcla gaussiana (E1, G = %d) en el plano pago-megas", G_E1),
                subtitle = "Color: grupo asignado. Círculos rojos: filas con la densidad más baja (5 %).",
                x = "Megas consumidos (q039, escala log10)", y = "Pago mensual (q038, escala log10)", color = "Grupo") +
  tema_proyecto()
guardar_figura(g_pm, "v05_grupos_pago_megas.png", ancho = 8.5, alto = 6)

# 7.4 Estabilidad al cambiar G
g_est <- ggplot2::ggplot(estabilidad, ggplot2::aes(x = G_a, y = G_b, fill = jaccard)) +
  ggplot2::geom_tile(color = "white") +
  ggplot2::geom_text(ggplot2::aes(label = sprintf("%.2f", jaccard)), size = 4) +
  ggplot2::scale_fill_gradient(low = "white", high = COLOR_NORMAL, limits = c(0, 1), name = "Jaccard") +
  ggplot2::labs(title = "Estabilidad de las marcas al cambiar G",
                subtitle = "Índice de Jaccard entre los conjuntos del 5 % de menor densidad (E1). 1 = mismas filas.",
                x = NULL, y = NULL) +
  tema_proyecto()
guardar_figura(g_est, "v05_estabilidad_G.png", ancho = 6.5, alto = 5)

# 7.5 Probabilidad posterior máxima
dat_pm2 <- rbind(data.frame(escenario = "E1", pmax = gmm_E1$pmax, corte = mk1$p5_pmax),
                 data.frame(escenario = "E2", pmax = gmm_E2$pmax, corte = mk2$p5_pmax))
g_pmax <- ggplot2::ggplot(dat_pm2, ggplot2::aes(x = pmax)) +
  ggplot2::geom_histogram(bins = 50, fill = COLOR_NORMAL, alpha = 0.8) +
  ggplot2::geom_vline(ggplot2::aes(xintercept = corte), color = COLOR_ANOMALIA, linetype = "dashed") +
  ggplot2::facet_wrap(~ escenario, scales = "free_y") +
  ggplot2::labs(title = "Probabilidad posterior máxima de pertenecer a un grupo",
                subtitle = "Línea punteada: percentil 5. Si casi todas las filas están en 1, el criterio no discrimina.",
                x = "Probabilidad posterior máxima", y = "Número de filas") +
  tema_proyecto()
guardar_figura(g_pmax, "v05_prob_posterior_max.png", ancho = 9, alto = 4.5)

# -----------------------------------------------------------------------------
# 8. Tablas
# -----------------------------------------------------------------------------
guardar_tabla <- function(tabla, nombre) readr::write_csv(tabla, file.path(RUTAS$tablas, nombre))
guardar_tabla(marcas_gmm,                                   "v05_marcas_gmm.csv")
guardar_tabla(rbind(cbind(escenario = "E1", curva_E1$tabla), cbind(escenario = "E2", curva_E2$tabla)), "v05_curva_bic.csv")
guardar_tabla(resumen_gmm,                                  "v05_resumen_gmm.csv")
guardar_tabla(sens_resumen,                                 "v05_sensibilidad_G.csv")
guardar_tabla(estabilidad,                                  "v05_estabilidad_jaccard.csv")
guardar_tabla(perfil_grupos,                                "v05_perfil_grupos_E1.csv")
guardar_tabla(cruce,                                        "v05_cruce_con_v03_v04.csv")
guardar_tabla(casos_top,                                    "v05_casos_mas_extremos.csv")
saveRDS(list(E1 = gmm_E1$ajuste, E2 = gmm_E2$ajuste), file.path(RUTAS$modelos, "v05_gmm.rds"))

# -----------------------------------------------------------------------------
# 9. Resumen y registro en la bitácora
# -----------------------------------------------------------------------------
message("\nGMM E1 (G = ", G_E1, "): ", sum(rec), " filas marcadas | también v03: ", sum(rec & atipico_univ),
        " | también v04: ", sum(rec & mv_rec), " | solo GMM: ", sum(rec & !atipico_univ & !mv_rec))

if (!version_registrada("v05")) {
  registrar_version(
    version  = "v05",
    titulo   = "Mezclas gaussianas (GMM)",
    script   = "scripts/v05_gmm.R",
    objetivo = "Ajustar mezclas gaussianas con mclust a la matriz completa (E1 y E2), elegir el número de componentes, aplicar los criterios del apunte (probabilidad posterior máxima y densidad baja) y medir la estabilidad de las marcas.",
    cambios  = c(
      "Añadido: scripts/v05_gmm.R (curva BIC, ajuste final, estabilidad al cambiar G, 5 figuras, 8 tablas)",
      "Modificado: R/utils_metodos.R, con curva_bic_gmm(), elegir_G_codo() y ajustar_gmm_fijo()",
      "Añadido: outputs/tablas/v05_marcas_gmm.csv, con grupo, probabilidad, log-densidad, puntuación 0-1 y marcas por fila",
      "Añadido: outputs/modelos/v05_gmm.rds, con los modelos mclust finales"
    ),
    decisiones = c(
      "Ninguna fila se elimina: solo se marca.",
      "El GMM usa la matriz completa (todas las filas), no los perfiles únicos: la frecuencia de cada perfil es información que la mezcla debe modelar.",
      "Se usa el prior conjugado de mclust (priorControl()): sin él, con G hasta 20 el BIC mejora hasta componentes con varianza casi cero que se pegan a los valores repetidos.",
      sprintf("G se elige con una regla del codo (menor G tal que añadir otro grupo mejora el BIC menos de %d %%), porque el BIC máximo cae en el límite del rango (G = %d en E1, G = %d en E2). Resultado: G = %d en E1 y G = %d en E2.",
              round(100 * UMBRAL_CODO), G_mejor_bic_E1, G_mejor_bic_E2, G_E1, G_E2),
      sprintf("Criterio GMM recomendado: E1, el %g %% de filas con menor log-densidad. El percentil 5 de la probabilidad máxima se calcula y se informa, pero no se recomienda si no discrimina (percentil 5 = %.3f en E1, %.3f en E2).",
              100 * PCT_DENS_REC, mk1$p5_pmax, mk2$p5_pmax),
      "La puntuación continua (percentil de -log densidad) queda guardada para el consenso de v08."
    ),
    parametros = list(semilla = SEMILLA, G_rango = range(G_RANGO), umbral_codo = UMBRAL_CODO,
                      G_E1 = G_E1, G_E2 = G_E2, G_sensibilidad = G_SENSIBILIDAD,
                      pct_densidad = c(PCT_DENS_REC, PCT_DENS_EXT), pct_pmax = PCT_PMAX,
                      modelo_E1 = gmm_E1$modelo, modelo_E2 = gmm_E2$modelo),
    resultados = list(
      G_E1 = G_E1, modelo_E1 = gmm_E1$modelo, G_mejor_bic_E1 = G_mejor_bic_E1, retrocesos_bic_E1 = retro_E1,
      G_E2 = G_E2, modelo_E2 = gmm_E2$modelo, G_mejor_bic_E2 = G_mejor_bic_E2, retrocesos_bic_E2 = retro_E2,
      dif_max_log_densidad_vs_densityMclust = signif(dif_densidad, 3),
      E1_densidad_p5 = sum(mk1$dens_p5), E1_densidad_p1 = sum(mk1$dens_p1),
      E1_p5_prob_max = round(mk1$p5_pmax, 4), E1_pmax_bajo_p5 = sum(mk1$pmax_p5),
      E2_densidad_p5 = sum(mk2$dens_p5), E2_p5_prob_max = round(mk2$p5_pmax, 4),
      jaccard_G3_vs_G5 = jac_G("G3", "G5"), jaccard_G3_vs_G9 = jac_G("G3", "G9"), jaccard_G2_vs_G3 = jac_G("G2", "G3"),
      gmm_tambien_univariadas = sum(rec & atipico_univ), gmm_tambien_mahalanobis = sum(rec & mv_rec),
      gmm_solo = sum(rec & !atipico_univ & !mv_rec),
      jaccard_gmm_mahalanobis = round(jaccard_gmm_mv, 3), jaccard_gmm_univariado = round(jaccard_gmm_uni, 3)
    ),
    problemas = c(
      "El BIC no tiene un máximo interior: con G hasta 20 y sin prior sigue mejorando hasta soluciones degeneradas (probado en una exploración previa, no guardado), señal de que los valores repetidos (megas = 55, días de 1 a 7) no se ajustan bien a gaussianas.",
      sprintf("La curva BIC con prior retrocede %d vez/veces en E1 y %d en E2 al subir G; en E2 el BIC pasa de %.0f (G = 4) a %.0f (G = 5). La elección de G por el codo es una convención, no un óptimo.",
              retro_E1, retro_E2, curva_E2$tabla$bic[curva_E2$tabla$G == 4], curva_E2$tabla$bic[curva_E2$tabla$G == 5]),
      sprintf("Las filas marcadas cambian con G: el Jaccard entre G = 3 y G = 5 es %.2f, y entre G = 3 y G = 9 es %.2f.", jac_G("G3", "G5"), jac_G("G3", "G9")),
      if (!mk1$pmax_informativo || !mk2$pmax_informativo) "El criterio de probabilidad posterior máxima no discrimina cuando los grupos están bien separados (casi todas las filas con probabilidad cercana a 1); el corte del percentil 5 marca diferencias mínimas." else "El criterio de probabilidad posterior máxima discrimina en ambos escenarios.",
      "E2 incluye componentes principales de variables Si/No (discretas); la mezcla gaussiana es una aproximación débil ahí, por lo que E2 se informa pero E1 es el escenario recomendado."
    ),
    siguiente = "v06: LOF (dbscan) sobre perfiles únicos, con varios minPts, umbrales y escenarios E1, E2 y E3 (Gower)."
  )
} else {
  message("La versión v05 ya estaba registrada: se omite el registro (los resultados sí se recalcularon).")
}
````

---

## v06 — LOF (factor de atipicidad local)
- Fecha y hora: 2026-11-22 15:10 (America/La_Paz)
- Script: bitacora/versiones/v06_20261122_lof.R  (md5: 1b43a9d4039afdadbd71d1e53adb3b8f)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Detectar anomalías por densidad local con LOF (dbscan) sobre perfiles únicos en E1, E2 y E3 (Gower), con varios minPts y cortes (1,5 y percentiles 95/99), y medir la sensibilidad y el parecido con los métodos anteriores.
- Cambios respecto a v05 (líneas añadidas: 262, eliminadas: 221):
  - Añadido: scripts/v06_lof.R (LOF en 3 escenarios x 5 valores de minPts, kNNdist, estabilidad, comprobación con jitter, 5 figuras, 10 tablas)
  - Modificado: R/utils_metodos.R, con lof_por_filas()
  - Añadido: outputs/tablas/v06_marcas_lof.csv (LOF y marcas por fila) y v06_lof_todos_los_minpts.csv (los 15 LOF por fila)
- Decisiones y justificación:
  - Ninguna fila se elimina: solo se marca.
  - LOF se calcula sobre perfiles únicos y el valor se copia a las filas que representa el perfil. Con filas duplicadas dbscan::lof() no puede medir distancias de alcance nulas; la frecuencia de cada perfil se guarda por separado.
  - minPts recomendado = 30: es el valor con mayor Jaccard medio del 5 % superior frente a los demás minPts probados (5, 10, 20, 30, 50) en el escenario E3.
  - Escenario recomendado = E3 (14 variables con Gower): es el único que trata las variables Si/No como categóricas, en vez de resumirlas con componentes principales.
  - Criterio recomendado: 5 % superior de LOF (percentil 95, calculado sobre las filas). El corte fijo LOF > 1,5 del apunte se informa, pero marca 586 filas (11.6 %) en E3 con minPts = 30.
  - La puntuación continua (percentil de LOF) queda guardada para el consenso de v08.
- Parámetros:
  - semilla: 123
  - minPts: 5, 10, 20, 30, 50
  - minPts_recomendado: 30
  - umbral_lof: 1.5
  - percentiles: 0.95, 0.99
  - escenario_recomendado: E3
  - sd_jitter: 0.001
  - perfiles_unicos: 1834, 3058, 3058
- Resultados clave:
  - minPts_recomendado: 30
  - E1_filas_gt15: 33
  - E2_filas_gt15: 148
  - E3_filas_gt15: 586
  - E3_pct_gt15: 11.6
  - E3_lof_max: 6.3
  - E3_filas_p95: 250
  - E3_filas_p99: 50
  - jaccard_medio_minpts_E3: 0.36
  - jaccard_E1_vs_E3: 0.033
  - jaccard_E2_vs_E3: 0.181
  - spearman_unicos_vs_jitter: 0.287
  - jaccard_unicos_vs_jitter: 0.029
  - lof_tambien_univariadas: 26
  - lof_tambien_mahalanobis: 10
  - lof_tambien_gmm: 9
  - lof_solo: 221
  - jaccard_lof_univariado: 0.044
  - jaccard_lof_mahalanobis: 0.02
  - jaccard_lof_gmm: 0.018
  - lof_infinito_con_duplicados: 448
- Problemas encontrados y solución:
  - Sobre las 5 032 filas con duplicados, dbscan::lof() devuelve LOF infinito en 448 filas (E1, minPts = 30); por eso se trabaja con perfiles únicos.
  - Con perfiles únicos, un perfil muy repetido pesa lo mismo que uno raro al medir la densidad. Con jitter (ruido de desviación 0.001) los resultados cambian mucho: Spearman 0.29, Jaccard del 5 % superior 0.03, LOF máximo 271 y 795 filas con LOF > 1,5 (frente a 33 con perfiles únicos). El jitter crea picos de densidad artificiales, así que no se usó.
  - El corte LOF > 1,5 marca muchas filas en E3 (11.6 % con minPts = 30), así que se usa el percentil como criterio recomendado.
  - En Gower cada una de las 14 variables pesa igual, así que 10 de 14 son Si/No. Las filas marcadas por LOF en E3 se distinguen sobre todo en ellas: curso = Si en 19.6 % (resto 4.0 %), venta = Si 22.4 % (resto 6.0 %), banco_pagos = Si 19.6 % (resto 7.8 %); en cambio la mediana de megas es 55 (resto 55) y el pago medio 69.6 (resto 73.0).
  - LOF coincide poco con los métodos anteriores (Jaccard con v03 0.04, v04 0.02, v05 0.02): detecta otro tipo de rareza, la combinación de variables Si/No, no valores numéricos extremos.
  - La estabilidad frente a minPts es baja: el Jaccard medio del 5 % superior con los demás minPts es 0.36 en E3 (el mejor minPts) y 0.49 en E1 (mejor minPts).
  - La distancia de Gower de E3 no se guarda en disco (31 MB); se recalcula en cada ejecución (alrededor de 1 segundo).
- Próximo paso: v07: anomalías contextuales y colectivas (residuos de un modelo para log(pago), reglas de coherencia, perfiles Si/No raros).
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v06_lof.R
# v06 — LOF (Local Outlier Factor) con dbscan (apunte, anomalías por densidad local)
# =============================================================================
# Qué hace:
#   1. Calcula LOF sobre PERFILES ÚNICOS (las filas idénticas se agrupan; su
#      frecuencia se guarda) en tres escenarios:
#        E1 = 4 variables numéricas estandarizadas (distancia euclídea)
#        E2 = E1 + 8 componentes principales de las variables Si/No (euclídea)
#        E3 = las 14 variables con distancia de Gower (mezcla numéricas y Si/No)
#   2. Prueba minPts = 5, 10, 20, 30, 50 y dos tipos de corte: LOF > 1,5 (apunte)
#      y percentiles 95 y 99 de LOF (calculados sobre las filas).
#   3. Mide la sensibilidad: correlación de Spearman y Jaccard entre valores de
#      minPts, y dibuja la distancia al k-ésimo vecino (kNNdist).
#   4. Comprueba la decisión de usar perfiles únicos frente a duplicar filas
#      con un ruido mínimo (jitter) en E1.
#   5. Cruza las marcas con v03, v04 y v05.
# Requiere v02 a v05. NINGUNA fila se elimina: solo se marca.
# =============================================================================

source(here::here("R", "00_config.R"),        encoding = "UTF-8")
source(here::here("R", "utils_metodos.R"),    encoding = "UTF-8")
source(here::here("R", "utils_preproceso.R"), encoding = "UTF-8")
source(here::here("R", "utils_graficos.R"),   encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),   encoding = "UTF-8")
cargar_paquetes(c("dbscan", "cluster"))

# ---- Parámetros de esta fase -------------------------------------------------
MINPTS_LISTA   <- c(5, 10, 20, 30, 50)
UMBRAL_LOF     <- UMBRALES$lof           # 1,5 (apunte)
PCT_LOF_REC    <- 0.95
PCT_LOF_EXT    <- 0.99
ESCENARIO_REC  <- "E3"                   # escenario recomendado (ver decisiones)
SD_JITTER      <- 1e-3                   # ruido para la comprobación de duplicados (E1, unidades estandarizadas)
N_TOP          <- 20

# -----------------------------------------------------------------------------
# 1. Datos y escenarios
# -----------------------------------------------------------------------------
datos <- readRDS(file.path(RUTAS$processed, "datos_preparados.rds"))
esc   <- readRDS(file.path(RUTAS$processed, "escenarios.rds"))
marcas_uni <- readr::read_csv(file.path(RUTAS$tablas, "v03_marcas_univariadas.csv"), show_col_types = FALSE)
marcas_mv  <- readr::read_csv(file.path(RUTAS$tablas, "v04_marcas_multivariadas.csv"), show_col_types = FALSE)
marcas_gmm <- readr::read_csv(file.path(RUTAS$tablas, "v05_marcas_gmm.csv"), show_col_types = FALSE)
for (m in list(marcas_uni, marcas_mv, marcas_gmm)) stopifnot(all(as.character(m$id_boleta) == as.character(datos$id_boleta)))
n <- nrow(datos)

D_E3 <- calcular_gower(esc$E3$df_unico)      # distancia de Gower entre perfiles únicos (no se guarda en disco)

entradas <- list(
  E1 = list(x = esc$E1$X_unica, id = esc$E1$id_perfil, frec = esc$E1$frecuencia, descripcion = "4 numéricas (euclídea)"),
  E2 = list(x = esc$E2$X_unica, id = esc$E2$id_perfil, frec = esc$E2$frecuencia, descripcion = "12 dimensiones (euclídea)"),
  E3 = list(x = D_E3,           id = esc$E3$id_perfil, frec = esc$E3$frecuencia, descripcion = "14 variables (Gower)"))

# Comprobación: cada perfil único reproduce exactamente las filas que representa (E1)
stopifnot(all(esc$E1$X_unica[esc$E1$id_perfil, ] == esc$E1$X_completa))
stopifnot(sum(esc$E1$frecuencia) == n, sum(esc$E2$frecuencia) == n, sum(esc$E3$frecuencia) == n)
message("Perfiles únicos: E1 = ", nrow(esc$E1$X_unica), " | E2 = ", nrow(esc$E2$X_unica), " | E3 = ", nrow(esc$E3$df_unico))

# -----------------------------------------------------------------------------
# 2. LOF para todas las combinaciones escenario x minPts
# -----------------------------------------------------------------------------
lof_filas <- list()    # lof_filas[["E1"]][["k10"]] = vector de n valores
lof_perfil <- list()
for (e in names(entradas)) {
  lof_filas[[e]] <- list(); lof_perfil[[e]] <- list()
  for (k in MINPTS_LISTA) {
    lp <- dbscan::lof(entradas[[e]]$x, minPts = k)
    stopifnot(all(is.finite(lp)))
    lof_perfil[[e]][[paste0("k", k)]] <- lp
    lof_filas[[e]][[paste0("k", k)]]  <- lp[entradas[[e]]$id]
  }
}

# Conteos (en filas) con cada corte
cortes_filas <- function(l) {
  c(gt15 = sum(l > UMBRAL_LOF), p95 = sum(l > stats::quantile(l, PCT_LOF_REC, type = 7)),
    p99 = sum(l > stats::quantile(l, PCT_LOF_EXT, type = 7)))
}
resumen <- do.call(rbind, lapply(names(entradas), function(e) do.call(rbind, lapply(MINPTS_LISTA, function(k) {
  l <- lof_filas[[e]][[paste0("k", k)]]; lp <- lof_perfil[[e]][[paste0("k", k)]]; cf <- cortes_filas(l)
  data.frame(escenario = e, minPts = k, n_perfiles = length(lp),
             lof_max = round(max(l), 2), lof_mediana = round(stats::median(l), 3),
             perfiles_lof_gt_1_5 = sum(lp > UMBRAL_LOF), filas_lof_gt_1_5 = unname(cf["gt15"]),
             pct_filas_lof_gt_1_5 = round(100 * cf["gt15"] / n, 1),
             filas_p95 = unname(cf["p95"]), filas_p99 = unname(cf["p99"]),
             corte_p95 = round(stats::quantile(l, PCT_LOF_REC), 3), corte_p99 = round(stats::quantile(l, PCT_LOF_EXT), 3),
             stringsAsFactors = FALSE, row.names = NULL)
}))))
print(resumen[, c("escenario", "minPts", "lof_max", "perfiles_lof_gt_1_5", "filas_lof_gt_1_5", "pct_filas_lof_gt_1_5", "filas_p95", "filas_p99")])

# -----------------------------------------------------------------------------
# 3. Sensibilidad a minPts: Spearman y Jaccard del 5 % superior
# -----------------------------------------------------------------------------
top5 <- function(l) l > stats::quantile(l, PCT_LOF_REC, type = 7)
estab <- do.call(rbind, lapply(names(entradas), function(e) {
  nombres <- paste0("k", MINPTS_LISTA)
  do.call(rbind, lapply(nombres, function(a) do.call(rbind, lapply(nombres, function(b) {
    la <- lof_filas[[e]][[a]]; lb <- lof_filas[[e]][[b]]
    data.frame(escenario = e, minPts_a = as.integer(sub("k", "", a)), minPts_b = as.integer(sub("k", "", b)),
               spearman = round(stats::cor(la, lb, method = "spearman"), 3),
               jaccard_top5 = round(jaccard_logico(top5(la), top5(lb)), 3), stringsAsFactors = FALSE)
  }))))
}))

# minPts más "central": mayor Jaccard medio con los demás valores (por escenario)
central <- do.call(rbind, lapply(names(entradas), function(e) {
  s <- estab[estab$escenario == e & estab$minPts_a != estab$minPts_b, ]
  agg <- stats::aggregate(jaccard_top5 ~ minPts_a, data = s, FUN = mean)
  data.frame(escenario = e, minPts = agg$minPts_a, jaccard_medio_con_otros = round(agg$jaccard_top5, 3))
}))
MINPTS_REC <- central$minPts[central$escenario == ESCENARIO_REC][which.max(central$jaccard_medio_con_otros[central$escenario == ESCENARIO_REC])]
message("minPts recomendado (más estable en ", ESCENARIO_REC, "): ", MINPTS_REC)
print(central)
print(estab[estab$escenario == ESCENARIO_REC & estab$minPts_a == 5, ])

# -----------------------------------------------------------------------------
# 4. Comprobación: perfiles únicos frente a filas duplicadas con jitter (E1)
# -----------------------------------------------------------------------------
set.seed(SEMILLA)
X1j <- esc$E1$X_completa + matrix(stats::rnorm(length(esc$E1$X_completa), 0, SD_JITTER), nrow = n)
lof_jitter <- dbscan::lof(X1j, minPts = MINPTS_REC)
lof_unicos_E1 <- lof_filas$E1[[paste0("k", MINPTS_REC)]]
comp_jitter <- data.frame(
  comparacion = c("Spearman entre LOF por perfiles únicos y LOF con jitter (E1)",
                  "Jaccard del 5 % superior: perfiles únicos frente a jitter (E1)",
                  "Filas con LOF > 1,5: perfiles únicos (E1)", "Filas con LOF > 1,5: con jitter (E1)",
                  "LOF máximo: perfiles únicos (E1)", "LOF máximo: con jitter (E1)"),
  valor = round(c(stats::cor(lof_unicos_E1, lof_jitter, method = "spearman"),
                  jaccard_logico(top5(lof_unicos_E1), top5(lof_jitter)),
                  sum(lof_unicos_E1 > UMBRAL_LOF), sum(lof_jitter > UMBRAL_LOF),
                  max(lof_unicos_E1), max(lof_jitter)), 3),
  stringsAsFactors = FALSE)
print(comp_jitter)
# ¿Qué hace dbscan::lof() con las filas idénticas sin jitter? (justifica el uso de perfiles únicos)
n_inf_duplicados <- sum(is.infinite(suppressWarnings(dbscan::lof(esc$E1$X_completa, minPts = MINPTS_REC))))
message("LOF sobre las 5 032 filas con duplicados (E1, minPts = ", MINPTS_REC, "): ", n_inf_duplicados, " filas con LOF infinito")

# -----------------------------------------------------------------------------
# 5. Marcas del escenario recomendado y cruces
# -----------------------------------------------------------------------------
kk <- paste0("k", MINPTS_REC)
lof_rec <- lof_filas[[ESCENARIO_REC]][[kk]]
corte95 <- stats::quantile(lof_rec, PCT_LOF_REC, type = 7); corte99 <- stats::quantile(lof_rec, PCT_LOF_EXT, type = 7)
marca_rec <- lof_rec > corte95            # recomendada: 5 % superior de LOF
marca_ext <- lof_rec > corte99
marca_gt15 <- lof_rec > UMBRAL_LOF
atipico_univ <- marcas_uni$atipico_univ; mv_rec <- marcas_mv$mv_recomendado; gmm_rec <- marcas_gmm$gmm_recomendado

cruce <- data.frame(
  grupo = c(sprintf("Marcadas por LOF (%s, minPts = %d, 5 %% superior)", ESCENARIO_REC, MINPTS_REC),
            "  ... y atípicas univariadas (v03)", "  ... y marcadas por Mahalanobis (v04)", "  ... y marcadas por GMM (v05)",
            "  ... marcadas solo por LOF (ninguno de v03, v04, v05)", "Marcadas por v03, v04 o v05 que LOF no marca"),
  n_filas = c(sum(marca_rec), sum(marca_rec & atipico_univ), sum(marca_rec & mv_rec), sum(marca_rec & gmm_rec),
              sum(marca_rec & !atipico_univ & !mv_rec & !gmm_rec), sum(!marca_rec & (atipico_univ | mv_rec | gmm_rec))),
  stringsAsFactors = FALSE)
cruce$pct_de_marcadas_lof <- c(100, round(100 * cruce$n_filas[2:5] / cruce$n_filas[1], 1), NA)
print(cruce)
jaccard_lof <- c(univariado = jaccard_logico(marca_rec, atipico_univ), mahalanobis = jaccard_logico(marca_rec, mv_rec),
                 gmm = jaccard_logico(marca_rec, gmm_rec))

# ¿Se parecen los escenarios entre sí?
lof_E1_rec <- lof_filas$E1[[kk]]; lof_E2_rec <- lof_filas$E2[[kk]]
acuerdo_esc <- data.frame(
  comparacion = c("Spearman E1 vs E3", "Spearman E2 vs E3", "Jaccard 5 % superior E1 vs E3", "Jaccard 5 % superior E2 vs E3"),
  valor = round(c(stats::cor(lof_E1_rec, lof_rec, method = "spearman"), stats::cor(lof_E2_rec, lof_rec, method = "spearman"),
                  jaccard_logico(top5(lof_E1_rec), marca_rec), jaccard_logico(top5(lof_E2_rec), marca_rec)), 3),
  stringsAsFactors = FALSE)
print(acuerdo_esc)

# Qué tienen de particular las filas marcadas (E3): variables Si/No y numéricas
cols_bin_alias <- names(COLS_BIN)
perfil_marcadas <- data.frame(
  variable = c("pago (media)", "megas (mediana)", "dias_int (media)", "dias_redes (media)",
               paste0(cols_bin_alias, " = Si (%)")),
  marcadas = c(mean(datos$pago[marca_rec]), stats::median(datos$megas[marca_rec]), mean(datos$dias_int[marca_rec]), mean(datos$dias_redes[marca_rec]),
               vapply(cols_bin_alias, function(v) 100 * mean(datos[[v]][marca_rec] == "Si"), numeric(1))),
  resto = c(mean(datos$pago[!marca_rec]), stats::median(datos$megas[!marca_rec]), mean(datos$dias_int[!marca_rec]), mean(datos$dias_redes[!marca_rec]),
            vapply(cols_bin_alias, function(v) 100 * mean(datos[[v]][!marca_rec] == "Si"), numeric(1))),
  stringsAsFactors = FALSE)
perfil_marcadas$marcadas <- round(perfil_marcadas$marcadas, 1); perfil_marcadas$resto <- round(perfil_marcadas$resto, 1)
print(perfil_marcadas)

# Puntuación continua 0-1 (percentil de LOF): para el consenso (v08)
puntuacion_lof <- rank(lof_rec, ties.method = "average") / n

# -----------------------------------------------------------------------------
# 6. Tablas por fila y casos más extremos
# -----------------------------------------------------------------------------
marcas_lof <- data.frame(
  id_boleta = datos$id_boleta,
  lof_E1 = round(lof_E1_rec, 4), lof_E2 = round(lof_E2_rec, 4), lof_E3 = round(lof_rec, 4),
  frecuencia_perfil_E3 = entradas$E3$frec[entradas$E3$id],
  puntuacion_lof = round(puntuacion_lof, 5),
  lof_E3_gt_1_5 = marca_gt15, lof_E3_p95 = marca_rec, lof_E3_p99 = marca_ext,
  lof_E1_gt_1_5 = lof_E1_rec > UMBRAL_LOF, lof_E1_p95 = top5(lof_E1_rec),
  lof_E2_gt_1_5 = lof_E2_rec > UMBRAL_LOF, lof_E2_p95 = top5(lof_E2_rec),
  lof_recomendado = marca_rec, minPts = MINPTS_REC,
  stringsAsFactors = FALSE)

todos <- data.frame(id_boleta = datos$id_boleta)
for (e in names(entradas)) for (k in MINPTS_LISTA) todos[[paste0("lof_", e, "_k", k)]] <- round(lof_filas[[e]][[paste0("k", k)]], 4)

orden_top <- order(lof_rec, decreasing = TRUE)[seq_len(N_TOP)]
casos_top <- data.frame(
  posicion = seq_len(N_TOP), id_boleta = datos$id_boleta[orden_top],
  pago = datos$pago[orden_top], megas = datos$megas[orden_top],
  dias_int = datos$dias_int[orden_top], dias_redes = datos$dias_redes[orden_top],
  lof_E3 = round(lof_rec[orden_top], 2), frecuencia_perfil = entradas$E3$frec[entradas$E3$id][orden_top],
  atipico_univariado_v03 = atipico_univ[orden_top], mahalanobis_v04 = mv_rec[orden_top], gmm_v05 = gmm_rec[orden_top])
print(casos_top)

# -----------------------------------------------------------------------------
# 7. Figuras
# -----------------------------------------------------------------------------
# 7.1 Distancia al k-ésimo vecino (E1, perfiles únicos), una línea por minPts
kd <- do.call(rbind, lapply(MINPTS_LISTA, function(k) {
  d <- sort(dbscan::kNNdist(esc$E1$X_unica, k = k))
  data.frame(minPts = factor(k), posicion = seq_along(d), distancia = d)
}))
g_kd <- ggplot2::ggplot(kd, ggplot2::aes(x = posicion, y = distancia, color = minPts)) +
  ggplot2::geom_line(linewidth = 0.8) +
  ggplot2::scale_color_brewer(palette = "Blues", direction = 1, name = "minPts") +
  ggplot2::labs(title = "Distancia al k-ésimo vecino más cercano (E1, perfiles únicos)",
                subtitle = "Perfiles ordenados de menor a mayor distancia. El codo final señala a los perfiles más aislados.",
                x = "Perfil (ordenado)", y = "Distancia al k-ésimo vecino") +
  tema_proyecto()
guardar_figura(g_kd, "v06_kdist_E1.png", ancho = 8, alto = 5)

# 7.2 Conteos con LOF > 1,5 según minPts y escenario
g_cont <- ggplot2::ggplot(resumen, ggplot2::aes(x = factor(minPts), y = filas_lof_gt_1_5, fill = escenario)) +
  ggplot2::geom_col(position = "dodge") +
  ggplot2::geom_text(ggplot2::aes(label = filas_lof_gt_1_5), position = ggplot2::position_dodge(width = 0.9), vjust = -0.3, size = 3) +
  ggplot2::scale_fill_manual(values = c(E1 = COLOR_NORMAL, E2 = "#9ecae1", E3 = COLOR_ANOMALIA), name = "Escenario") +
  ggplot2::scale_y_continuous(expand = ggplot2::expansion(mult = c(0, 0.1))) +
  ggplot2::labs(title = "Filas con LOF > 1,5 según minPts y escenario",
                subtitle = "El corte fijo 1,5 marca un número de filas que depende mucho del escenario.",
                x = "minPts", y = "Filas marcadas") +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_cont, "v06_conteos_minpts.png", ancho = 8.5, alto = 5)

# 7.3 Estabilidad entre minPts (Jaccard del 5 % superior)
g_est <- ggplot2::ggplot(estab, ggplot2::aes(x = factor(minPts_a), y = factor(minPts_b), fill = jaccard_top5)) +
  ggplot2::geom_tile(color = "white") +
  ggplot2::geom_text(ggplot2::aes(label = sprintf("%.2f", jaccard_top5)), size = 3) +
  ggplot2::scale_fill_gradient(low = "white", high = COLOR_NORMAL, limits = c(0, 1), name = "Jaccard") +
  ggplot2::facet_wrap(~ escenario) +
  ggplot2::labs(title = "Estabilidad del 5 % superior de LOF al cambiar minPts",
                subtitle = "Índice de Jaccard entre conjuntos de filas marcadas. 1 = mismas filas.",
                x = "minPts", y = "minPts") +
  tema_proyecto()
guardar_figura(g_est, "v06_estabilidad_minpts.png", ancho = 10, alto = 4.5)

# 7.4 Distribución de LOF (E3, minPts recomendado)
g_h <- ggplot2::ggplot(data.frame(lof = lof_rec), ggplot2::aes(x = lof)) +
  ggplot2::geom_histogram(bins = 70, fill = COLOR_NORMAL, alpha = 0.8) +
  ggplot2::geom_vline(xintercept = UMBRAL_LOF, linetype = "dotted") +
  ggplot2::geom_vline(xintercept = corte95, color = COLOR_ANOMALIA, linetype = "dashed") +
  ggplot2::geom_vline(xintercept = corte99, color = COLOR_ANOMALIA) +
  ggplot2::labs(title = sprintf("Distribución de LOF (%s, minPts = %d)", ESCENARIO_REC, MINPTS_REC),
                subtitle = "Punteada negra: 1,5 (apunte). Roja punteada: percentil 95. Roja continua: percentil 99.",
                x = "LOF", y = "Número de filas") +
  tema_proyecto()
guardar_figura(g_h, "v06_lof_histograma.png", ancho = 8, alto = 5)

# 7.5 Plano pago-megas con las filas marcadas
dat_pm <- data.frame(pago = datos$pago, megas = datos$megas,
                     marcada = ifelse(marca_rec, "Marcada por LOF (5 % superior)", "No marcada"))
g_pm <- ggplot2::ggplot(dat_pm[order(dat_pm$marcada, decreasing = TRUE), ], ggplot2::aes(x = megas, y = pago, color = marcada)) +
  ggplot2::geom_point(alpha = 0.4, size = 1.2) +
  ggplot2::scale_x_continuous(trans = "log10", labels = scales::label_number(big.mark = ".", decimal.mark = ",")) +
  ggplot2::scale_y_continuous(trans = "log10") +
  ggplot2::scale_color_manual(values = c("No marcada" = COLOR_NORMAL, "Marcada por LOF (5 % superior)" = COLOR_ANOMALIA), name = NULL) +
  ggplot2::labs(title = sprintf("Filas marcadas por LOF (%s) en el plano pago-megas", ESCENARIO_REC),
                subtitle = "LOF en E3 usa las 14 variables: las marcas pueden deberse a las variables Si/No que este gráfico no muestra.",
                x = "Megas consumidos (q039, escala log10)", y = "Pago mensual (q038, escala log10)") +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_pm, "v06_pago_vs_megas_marcadas.png", ancho = 8, alto = 6)

# -----------------------------------------------------------------------------
# 8. Tablas
# -----------------------------------------------------------------------------
guardar_tabla <- function(tabla, nombre) readr::write_csv(tabla, file.path(RUTAS$tablas, nombre))
guardar_tabla(marcas_lof,       "v06_marcas_lof.csv")
guardar_tabla(todos,            "v06_lof_todos_los_minpts.csv")
guardar_tabla(resumen,          "v06_resumen_conteos.csv")
guardar_tabla(estab,            "v06_estabilidad_minpts.csv")
guardar_tabla(central,          "v06_minpts_mas_estable.csv")
guardar_tabla(comp_jitter,      "v06_unicos_vs_jitter_E1.csv")
guardar_tabla(acuerdo_esc,      "v06_acuerdo_entre_escenarios.csv")
guardar_tabla(cruce,            "v06_cruce_con_v03_v04_v05.csv")
guardar_tabla(perfil_marcadas,  "v06_perfil_filas_marcadas.csv")
guardar_tabla(casos_top,        "v06_casos_mas_extremos.csv")

# -----------------------------------------------------------------------------
# 9. Resumen y registro en la bitácora
# -----------------------------------------------------------------------------
fr <- function(e, k) resumen[resumen$escenario == e & resumen$minPts == k, ]
message("\nLOF ", ESCENARIO_REC, " (minPts = ", MINPTS_REC, "): ", sum(marca_rec), " filas en el 5 % superior | también v03: ", sum(marca_rec & atipico_univ),
        " | v04: ", sum(marca_rec & mv_rec), " | v05: ", sum(marca_rec & gmm_rec), " | solo LOF: ", sum(marca_rec & !atipico_univ & !mv_rec & !gmm_rec))

if (!version_registrada("v06")) {
  registrar_version(
    version  = "v06",
    titulo   = "LOF (factor de atipicidad local)",
    script   = "scripts/v06_lof.R",
    objetivo = "Detectar anomalías por densidad local con LOF (dbscan) sobre perfiles únicos en E1, E2 y E3 (Gower), con varios minPts y cortes (1,5 y percentiles 95/99), y medir la sensibilidad y el parecido con los métodos anteriores.",
    cambios  = c(
      "Añadido: scripts/v06_lof.R (LOF en 3 escenarios x 5 valores de minPts, kNNdist, estabilidad, comprobación con jitter, 5 figuras, 10 tablas)",
      "Modificado: R/utils_metodos.R, con lof_por_filas()",
      "Añadido: outputs/tablas/v06_marcas_lof.csv (LOF y marcas por fila) y v06_lof_todos_los_minpts.csv (los 15 LOF por fila)"
    ),
    decisiones = c(
      "Ninguna fila se elimina: solo se marca.",
      "LOF se calcula sobre perfiles únicos y el valor se copia a las filas que representa el perfil. Con filas duplicadas dbscan::lof() no puede medir distancias de alcance nulas; la frecuencia de cada perfil se guarda por separado.",
      sprintf("minPts recomendado = %d: es el valor con mayor Jaccard medio del 5 %% superior frente a los demás minPts probados (%s) en el escenario %s.",
              MINPTS_REC, paste(MINPTS_LISTA, collapse = ", "), ESCENARIO_REC),
      sprintf("Escenario recomendado = %s (14 variables con Gower): es el único que trata las variables Si/No como categóricas, en vez de resumirlas con componentes principales.", ESCENARIO_REC),
      sprintf("Criterio recomendado: 5 %% superior de LOF (percentil %g, calculado sobre las filas). El corte fijo LOF > 1,5 del apunte se informa, pero marca %d filas (%.1f %%) en %s con minPts = %d.",
              100 * PCT_LOF_REC, fr(ESCENARIO_REC, MINPTS_REC)$filas_lof_gt_1_5, fr(ESCENARIO_REC, MINPTS_REC)$pct_filas_lof_gt_1_5, ESCENARIO_REC, MINPTS_REC),
      "La puntuación continua (percentil de LOF) queda guardada para el consenso de v08."
    ),
    parametros = list(semilla = SEMILLA, minPts = MINPTS_LISTA, minPts_recomendado = MINPTS_REC,
                      umbral_lof = UMBRAL_LOF, percentiles = c(PCT_LOF_REC, PCT_LOF_EXT),
                      escenario_recomendado = ESCENARIO_REC, sd_jitter = SD_JITTER,
                      perfiles_unicos = c(E1 = nrow(esc$E1$X_unica), E2 = nrow(esc$E2$X_unica), E3 = nrow(esc$E3$df_unico))),
    resultados = list(
      minPts_recomendado = MINPTS_REC,
      E1_filas_gt15 = fr("E1", MINPTS_REC)$filas_lof_gt_1_5, E2_filas_gt15 = fr("E2", MINPTS_REC)$filas_lof_gt_1_5,
      E3_filas_gt15 = fr("E3", MINPTS_REC)$filas_lof_gt_1_5, E3_pct_gt15 = fr("E3", MINPTS_REC)$pct_filas_lof_gt_1_5,
      E3_lof_max = fr("E3", MINPTS_REC)$lof_max, E3_filas_p95 = sum(marca_rec), E3_filas_p99 = sum(marca_ext),
      jaccard_medio_minpts_E3 = central$jaccard_medio_con_otros[central$escenario == "E3" & central$minPts == MINPTS_REC],
      jaccard_E1_vs_E3 = acuerdo_esc$valor[3], jaccard_E2_vs_E3 = acuerdo_esc$valor[4],
      spearman_unicos_vs_jitter = comp_jitter$valor[1], jaccard_unicos_vs_jitter = comp_jitter$valor[2],
      lof_tambien_univariadas = sum(marca_rec & atipico_univ), lof_tambien_mahalanobis = sum(marca_rec & mv_rec),
      lof_tambien_gmm = sum(marca_rec & gmm_rec), lof_solo = sum(marca_rec & !atipico_univ & !mv_rec & !gmm_rec),
      jaccard_lof_univariado = round(jaccard_lof["univariado"], 3), jaccard_lof_mahalanobis = round(jaccard_lof["mahalanobis"], 3),
      jaccard_lof_gmm = round(jaccard_lof["gmm"], 3), lof_infinito_con_duplicados = n_inf_duplicados
    ),
    problemas = c(
      sprintf("Sobre las 5 032 filas con duplicados, dbscan::lof() devuelve LOF infinito en %d filas (E1, minPts = %d); por eso se trabaja con perfiles únicos.", n_inf_duplicados, MINPTS_REC),
      sprintf("Con perfiles únicos, un perfil muy repetido pesa lo mismo que uno raro al medir la densidad. Con jitter (ruido de desviación %g) los resultados cambian mucho: Spearman %.2f, Jaccard del 5 %% superior %.2f, LOF máximo %.0f y %d filas con LOF > 1,5 (frente a %d con perfiles únicos). El jitter crea picos de densidad artificiales, así que no se usó.",
              SD_JITTER, comp_jitter$valor[1], comp_jitter$valor[2], comp_jitter$valor[6], round(comp_jitter$valor[4]), round(comp_jitter$valor[3])),
      sprintf("El corte LOF > 1,5 marca muchas filas en E3 (%.1f %% con minPts = %d), así que se usa el percentil como criterio recomendado.", fr("E3", MINPTS_REC)$pct_filas_lof_gt_1_5, MINPTS_REC),
      sprintf("En Gower cada una de las 14 variables pesa igual, así que 10 de 14 son Si/No. Las filas marcadas por LOF en E3 se distinguen sobre todo en ellas: curso = Si en %.1f %% (resto %.1f %%), venta = Si %.1f %% (resto %.1f %%), banco_pagos = Si %.1f %% (resto %.1f %%); en cambio la mediana de megas es %g (resto %g) y el pago medio %.1f (resto %.1f).",
              perfil_marcadas$marcadas[perfil_marcadas$variable == "curso = Si (%)"], perfil_marcadas$resto[perfil_marcadas$variable == "curso = Si (%)"],
              perfil_marcadas$marcadas[perfil_marcadas$variable == "venta = Si (%)"], perfil_marcadas$resto[perfil_marcadas$variable == "venta = Si (%)"],
              perfil_marcadas$marcadas[perfil_marcadas$variable == "banco_pagos = Si (%)"], perfil_marcadas$resto[perfil_marcadas$variable == "banco_pagos = Si (%)"],
              perfil_marcadas$marcadas[perfil_marcadas$variable == "megas (mediana)"], perfil_marcadas$resto[perfil_marcadas$variable == "megas (mediana)"],
              perfil_marcadas$marcadas[perfil_marcadas$variable == "pago (media)"], perfil_marcadas$resto[perfil_marcadas$variable == "pago (media)"]),
      sprintf("LOF coincide poco con los métodos anteriores (Jaccard con v03 %.2f, v04 %.2f, v05 %.2f): detecta otro tipo de rareza, la combinación de variables Si/No, no valores numéricos extremos.",
              jaccard_lof["univariado"], jaccard_lof["mahalanobis"], jaccard_lof["gmm"]),
      sprintf("La estabilidad frente a minPts es baja: el Jaccard medio del 5 %% superior con los demás minPts es %.2f en E3 (el mejor minPts) y %.2f en E1 (mejor minPts).",
              max(central$jaccard_medio_con_otros[central$escenario == "E3"]), max(central$jaccard_medio_con_otros[central$escenario == "E1"])),
      "La distancia de Gower de E3 no se guarda en disco (31 MB); se recalcula en cada ejecución (alrededor de 1 segundo)."
    ),
    siguiente = "v07: anomalías contextuales y colectivas (residuos de un modelo para log(pago), reglas de coherencia, perfiles Si/No raros)."
  )
} else {
  message("La versión v06 ya estaba registrada: se omite el registro (los resultados sí se recalcularon).")
}
````

---

## v07 — Anomalías contextuales y colectivas
- Fecha y hora: 2026-11-22 15:18 (America/La_Paz)
- Script: bitacora/versiones/v07_20261122_contextuales_colectivas.R  (md5: 54e3c5b5d870f5ec72c4b3d7f748faf5)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Detectar anomalías que dependen del contexto (residuos de un modelo de log(pago)), incoherencias entre variables (4 reglas) y configuraciones raras que aparecen en pocas filas (perfiles Si/No raros, ruido y grupos pequeños de DBSCAN), y cruzarlas con v03 a v06.
- Cambios respecto a v06 (líneas añadidas: 269, eliminadas: 275):
  - Añadido: scripts/v07_contextuales_colectivas.R (modelo de residuos, 4 reglas, perfiles Si/No, DBSCAN con Gower, 6 figuras, 10 tablas)
  - Añadido: outputs/tablas/v07_marcas_contextuales_colectivas.csv (marcas y puntuaciones por fila para el consenso)
  - Añadido: outputs/modelos/v07_modelos_log_pago.rds
- Decisiones y justificación:
  - Ninguna fila se elimina: solo se marca.
  - Modelo de contexto: log(pago) ~ log(megas) + indicador de megas = 55 + dias_int + dias_redes + 10 variables Si/No. Se marca |residuo| > 3; el criterio recomendado es el modelo robusto (MASS::rlm, escala robusta), porque el lineal se deja arrastrar por los propios atípicos.
  - R1 (más días de redes que de internet) se informa aparte de las reglas fuertes porque afecta al 18.8 % de las filas: es una inconsistencia sistemática, no una anomalía. Se usa su versión fuerte (brecha de 3 días o más).
  - DBSCAN con eps = 0.08 (percentil 90 de la distancia al 5.º vecino) y minPts = 5, ponderando cada perfil único por su frecuencia; un grupo con menos del 1 % de las filas se considera pequeño.
  - Un perfil Si/No que aparece 2 vez/veces o menos se considera raro; las filas con perfil poco común (5 veces o menos) se informan pero no se marcan.
  - Se guardan dos puntuaciones continuas (residuo robusto absoluto y rareza del perfil Si/No) para el consenso de v08.
- Parámetros:
  - semilla: 123
  - umbral_residuo: 3
  - brecha_redes_fuerte: 3
  - dias_int_bajo: 2
  - k_tukey_precio: 3
  - frec_rara: 2
  - frec_poco_comun: 5
  - dbscan_eps: 0.08
  - dbscan_minPts: 5
  - pct_grupo_pequeno: 0.01
- Resultados clave:
  - r2_modelo_lineal: 0.181
  - residuos_lm_r3: 25
  - residuos_rlm_r3: 37
  - rlm_pago_mayor_al_esperado: 4
  - rlm_pago_menor_al_esperado: 33
  - R1: 946
  - R1_pct: 18.8
  - R1_fuerte: 292
  - R2: 0
  - R3: 88
  - R4: 3
  - coherencia_fuerte_union: 354
  - perfiles_si_no_distintos: 227
  - perfiles_si_no_raros_filas: 168
  - perfiles_si_no_poco_comunes_filas: 349
  - dbscan_eps: 0.08
  - dbscan_grupos: 5
  - dbscan_ruido_filas: 168
  - dbscan_grupo_pequeno_filas: 15
  - contextual_solo: 5
  - coherencia_solo: 246
  - perfil_raro_solo: 121
  - dbscan_solo: 128
  - filas_con_alguna_marca: 609
- Problemas encontrados y solución:
  - El modelo de log(pago) explica poco (R2 = 0.18): casi todo lo que marca ya era visible por otros métodos (32 de 37 filas contextuales estaban marcadas en v03 a v06; las 5 restantes son exclusivas de este método).
  - R1 afecta al 18.8 % de las filas, todas con redes = Si. La causa no está confirmada (¿definiciones distintas de q043 y q102?, ¿error de captura?). No se corrige; hay que confirmarlo con la fuente.
  - R2 (contradicción entre redes y dias_redes) no marca ninguna fila: las dos variables son coherentes entre sí.
  - Las reglas R3 y R4 usan umbrales elegidos por criterio (2 días de internet; Tukey 3 sobre el precio por mega), no definidos en el apunte.
  - DBSCAN depende mucho de eps: con valores de 0,10 o más casi todo queda en un único grupo y casi no hay ruido (ver v07_dbscan_sensibilidad.csv).
  - Perfil Si/No raro y ruido de DBSCAN suman la misma cantidad de filas por casualidad (168 y 168) pero solo comparten 102: no son el mismo conjunto.
  - Un perfil Si/No raro no es un error: puede ser una combinación legítima poco común; se marca para revisión, no para corrección.
- Próximo paso: v08: consenso entre métodos (promedio de rangos), validación con anomalías sintéticas inyectadas y archivo anomalias_consenso.csv.
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v07_contextuales_colectivas.R
# v07 — Anomalías contextuales y colectivas (apunte, tipos de anomalías)
# =============================================================================
# Qué hace:
#   A. CONTEXTUALES: un valor es raro dado su contexto aunque no lo sea solo.
#      Se ajusta un modelo de log(pago) en función del resto de variables y se
#      marcan las filas con residuo estandarizado |r| > 3 (modelo lineal y
#      modelo robusto con MASS::rlm).
#   B. REGLAS DE COHERENCIA: cuatro reglas lógicas entre variables
#      (p. ej. más días en redes sociales que días de internet).
#   C. COLECTIVAS: configuraciones raras que aparecen en pocas filas:
#      perfiles Si/No poco frecuentes y grupos pequeños o ruido de DBSCAN
#      (con distancia de Gower, ponderando cada perfil por su frecuencia).
#   D. Cruce con v03 a v06.
# Requiere v02 a v06. NINGUNA fila se elimina: solo se marca.
# =============================================================================

source(here::here("R", "00_config.R"),        encoding = "UTF-8")
source(here::here("R", "utils_metodos.R"),    encoding = "UTF-8")
source(here::here("R", "utils_preproceso.R"), encoding = "UTF-8")
source(here::here("R", "utils_graficos.R"),   encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),   encoding = "UTF-8")
cargar_paquetes(c("dbscan", "cluster"))
stopifnot(requireNamespace("MASS", quietly = TRUE))

# ---- Parámetros de esta fase -------------------------------------------------
UMBRAL_RESIDUO   <- 3        # |residuo estandarizado| > 3
UMBRALES_RESIDUO <- c(2, 2.5, 3)
BRECHA_REDES_FUERTE <- 3     # R1 fuerte: más días en redes que en internet por 3 o más
DIAS_INT_BAJO    <- 2        # R3: banco en línea con 2 o menos días de internet
K_TUKEY_PRECIO   <- 3        # R4: Tukey 3 sobre log10(pago / megas)
FREC_RARA        <- 2        # perfil Si/No raro: aparece en 2 filas o menos
FREC_POCO_COMUN  <- 5        # perfil Si/No poco común: 5 filas o menos
DB_MINPTS        <- 5        # DBSCAN: filas mínimas de un grupo (con pesos por frecuencia)
DB_PCT_EPS       <- 0.90     # eps = percentil 90 de la distancia al 5.º vecino (perfiles únicos)
DB_EPS_PRUEBA    <- c(0.04, 0.06, 0.08, 0.10)
DB_MINPTS_PRUEBA <- c(5, 10, 20)
PCT_GRUPO_PEQUENO <- 0.01    # grupo DBSCAN con menos del 1 % de las filas = pequeño
N_TOP            <- 20

# -----------------------------------------------------------------------------
# 1. Datos
# -----------------------------------------------------------------------------
datos <- readRDS(file.path(RUTAS$processed, "datos_preparados.rds"))
esc   <- readRDS(file.path(RUTAS$processed, "escenarios.rds"))
leer <- function(f) readr::read_csv(file.path(RUTAS$tablas, f), show_col_types = FALSE)
marcas_uni <- leer("v03_marcas_univariadas.csv"); marcas_mv <- leer("v04_marcas_multivariadas.csv")
marcas_gmm <- leer("v05_marcas_gmm.csv");          marcas_lof <- leer("v06_marcas_lof.csv")
for (m in list(marcas_uni, marcas_mv, marcas_gmm, marcas_lof)) stopifnot(all(as.character(m$id_boleta) == as.character(datos$id_boleta)))
n <- nrow(datos)
bin_alias <- names(COLS_BIN)
es_si <- sapply(bin_alias, function(v) datos[[v]] == "Si")       # matriz lógica n x 10
colnames(es_si) <- bin_alias

# -----------------------------------------------------------------------------
# A. CONTEXTUALES: residuos de un modelo para log(pago)
# -----------------------------------------------------------------------------
datos$log_pago  <- log(datos$pago)
datos$log_megas <- log(datos$megas)
datos$megas_es_55_int <- as.integer(datos$megas == 55)
formula_modelo <- stats::as.formula(paste("log_pago ~ log_megas + megas_es_55_int + dias_int + dias_redes +",
                                          paste(paste0(bin_alias, "_01"), collapse = " + ")))
ajuste_lm  <- stats::lm(formula_modelo, data = datos)
r_lm       <- stats::rstudent(ajuste_lm)                          # residuos estudentizados (excluyendo la propia fila)
ajuste_rlm <- MASS::rlm(formula_modelo, data = datos, maxit = 100)
r_rlm      <- stats::resid(ajuste_rlm) / ajuste_rlm$s             # residuos escalados con la escala robusta
r2_lm <- summary(ajuste_lm)$r.squared
message("Modelo log(pago): R2 = ", round(r2_lm, 3), " | filas con |r| > 3: lm = ", sum(abs(r_lm) > 3), ", rlm = ", sum(abs(r_rlm) > 3))

coef_modelo <- data.frame(
  termino = names(stats::coef(ajuste_lm)),
  coef_lm = round(stats::coef(ajuste_lm), 4), p_valor_lm = signif(summary(ajuste_lm)$coefficients[, 4], 3),
  coef_rlm = round(stats::coef(ajuste_rlm), 4), row.names = NULL, stringsAsFactors = FALSE)

conteo_residuos <- do.call(rbind, lapply(UMBRALES_RESIDUO, function(u)
  data.frame(umbral = u, filas_lm = sum(abs(r_lm) > u), filas_rlm = sum(abs(r_rlm) > u),
             rlm_pago_mayor_al_esperado = sum(r_rlm > u), rlm_pago_menor_al_esperado = sum(r_rlm < -u))))
print(conteo_residuos)

ctx_lm  <- abs(r_lm)  > UMBRAL_RESIDUO
ctx_rlm <- abs(r_rlm) > UMBRAL_RESIDUO       # recomendado (robusto frente a los propios atípicos)

# -----------------------------------------------------------------------------
# B. REGLAS DE COHERENCIA
# -----------------------------------------------------------------------------
R1  <- datos$dias_redes > datos$dias_int
R1f <- (datos$dias_redes - datos$dias_int) >= BRECHA_REDES_FUERTE
R2  <- (datos$redes == "Si" & datos$dias_redes == 0) | (datos$redes == "No" & datos$dias_redes > 0)
R3  <- (es_si[, "banco_saldo"] | es_si[, "banco_transf"] | es_si[, "banco_pagos"]) & datos$dias_int <= DIAS_INT_BAJO
log_precio <- log10(datos$pago / datos$megas)
lim_precio <- limites_tukey(log_precio, k = K_TUKEY_PRECIO)
R4  <- log_precio < lim_precio[1] | log_precio > lim_precio[2]
coherencia_fuerte <- R1f | R2 | R3 | R4

reglas <- data.frame(
  regla = c("R1", "R1 fuerte", "R2", "R3", "R4", "Alguna (R1 fuerte, R2, R3 o R4)"),
  descripcion = c("Más días de redes sociales que de internet (dias_redes > dias_int)",
                  sprintf("R1 con una brecha de %d días o más", BRECHA_REDES_FUERTE),
                  "Contradicción entre redes (Si/No) y dias_redes (Si con 0 días, o No con más de 0 días)",
                  sprintf("Banca en línea (saldo, transferencias o pagos) con %d o menos días de internet", DIAS_INT_BAJO),
                  sprintf("Precio por mega extremo: log10(pago / megas) fuera de Tukey %g (%.2f a %.2f)", K_TUKEY_PRECIO, lim_precio[1], lim_precio[2]),
                  "Unión de las reglas fuertes"),
  filas = c(sum(R1), sum(R1f), sum(R2), sum(R3), sum(R4), sum(coherencia_fuerte)),
  stringsAsFactors = FALSE)
reglas$pct_filas <- round(100 * reglas$filas / n, 1)
print(reglas)
# Con redes = No, dias_redes vale 0 en todas las filas; R1 solo puede darse con redes = Si
R1_solo_redes_si <- all(datos$redes[R1] == "Si")

# -----------------------------------------------------------------------------
# C. COLECTIVAS
# -----------------------------------------------------------------------------
# C1. Perfiles Si/No poco frecuentes (10 variables binarias)
clave_bin <- do.call(paste0, lapply(bin_alias, function(v) as.integer(es_si[, v])))
frec_bin  <- as.integer(table(clave_bin)[clave_bin])
perfil_raro  <- frec_bin <= FREC_RARA
perfil_poco  <- frec_bin <= FREC_POCO_COMUN
n_perfiles_bin <- length(unique(clave_bin))
n_usos <- rowSums(es_si)

# C2. DBSCAN con distancia de Gower sobre perfiles únicos, ponderando por frecuencia
D_E3 <- calcular_gower(esc$E3$df_unico)
frec_E3 <- esc$E3$frecuencia; id_E3 <- esc$E3$id_perfil
EPS_DB <- round(as.numeric(stats::quantile(dbscan::kNNdist(D_E3, k = DB_MINPTS), DB_PCT_EPS)), 2)
db_resumen <- function(eps, mp) {
  r <- dbscan::dbscan(D_E3, eps = eps, minPts = mp, weights = frec_E3)
  cl <- r$cluster; tam <- tapply(frec_E3, cl, sum); tam <- tam[names(tam) != "0"]
  data.frame(eps = eps, minPts = mp, n_grupos = length(tam), filas_ruido = sum(frec_E3[cl == 0]),
             filas_en_grupos_pequenos = sum(tam[tam < PCT_GRUPO_PEQUENO * n]), n_grupos_pequenos = sum(tam < PCT_GRUPO_PEQUENO * n),
             tamano_grupo_mayor = if (length(tam)) max(tam) else 0L)
}
db_sens <- do.call(rbind, lapply(DB_MINPTS_PRUEBA, function(mp) do.call(rbind, lapply(DB_EPS_PRUEBA, function(e) db_resumen(e, mp)))))
print(db_sens)
db <- dbscan::dbscan(D_E3, eps = EPS_DB, minPts = DB_MINPTS, weights = frec_E3)
tam_grupos <- tapply(frec_E3, db$cluster, sum)
grupo_perfil <- db$cluster
grupo_fila <- grupo_perfil[id_E3]
tam_grupo_fila <- ifelse(grupo_fila == 0, NA_real_, as.numeric(tam_grupos[as.character(grupo_fila)]))
db_ruido <- grupo_fila == 0
db_pequeno <- !db_ruido & tam_grupo_fila < PCT_GRUPO_PEQUENO * n
db_colectiva <- db_ruido | db_pequeno
message("DBSCAN (eps = ", EPS_DB, ", minPts = ", DB_MINPTS, "): ", length(setdiff(unique(grupo_perfil), 0)), " grupos | ruido: ", sum(db_ruido),
        " filas | en grupos pequeños: ", sum(db_pequeno), " filas")

colectivas <- data.frame(
  criterio = c(sprintf("Perfil Si/No que aparece %d vez/veces o menos", FREC_RARA), sprintf("Perfil Si/No que aparece %d veces o menos", FREC_POCO_COMUN),
               sprintf("DBSCAN (Gower, eps = %.2f, minPts = %d): ruido", EPS_DB, DB_MINPTS), "DBSCAN: grupos con menos del 1 % de las filas",
               "DBSCAN: ruido o grupo pequeño"),
  filas = c(sum(perfil_raro), sum(perfil_poco), sum(db_ruido), sum(db_pequeno), sum(db_colectiva)),
  stringsAsFactors = FALSE)
colectivas$pct_filas <- round(100 * colectivas$filas / n, 1)
print(colectivas)

# Tabla de frecuencias de los perfiles Si/No: cuántos perfiles y cuántas filas por tramo de frecuencia
tramos <- cut(frec_bin, c(0, 1, 2, 5, 10, 50, 100, Inf), labels = c("1", "2", "3-5", "6-10", "11-50", "51-100", "más de 100"))
perfiles_bin_tabla <- do.call(rbind, lapply(levels(tramos), function(t) {
  i <- tramos == t
  data.frame(frecuencia_del_perfil = t, n_perfiles = length(unique(clave_bin[i])), n_filas = sum(i), pct_filas = round(100 * sum(i) / n, 1))
}))
print(perfiles_bin_tabla)

# Descripción de los perfiles más raros (nombres de las actividades con Si)
describir <- function(i) { v <- bin_alias[es_si[i, ]]; if (length(v)) paste(v, collapse = " + ") else "ninguna actividad" }

# -----------------------------------------------------------------------------
# D. Cruce con métodos anteriores y resumen por tipo
# -----------------------------------------------------------------------------
previos <- marcas_uni$atipico_univ | marcas_mv$mv_recomendado | marcas_gmm$gmm_recomendado | marcas_lof$lof_recomendado
tipos <- list(
  "Contextual (residuo robusto |r| > 3)" = ctx_rlm,
  "Coherencia: alguna regla fuerte" = coherencia_fuerte,
  "Coherencia: R1 (cualquier brecha)" = R1,
  "Colectiva: perfil Si/No raro" = perfil_raro,
  "Colectiva: DBSCAN ruido o grupo pequeño" = db_colectiva)
cruce <- do.call(rbind, lapply(names(tipos), function(nm) {
  m <- tipos[[nm]]
  data.frame(tipo = nm, n_filas = sum(m), tambien_v03 = sum(m & marcas_uni$atipico_univ), tambien_v04 = sum(m & marcas_mv$mv_recomendado),
             tambien_v05 = sum(m & marcas_gmm$gmm_recomendado), tambien_v06 = sum(m & marcas_lof$lof_recomendado),
             solo_este_tipo = sum(m & !previos), pct_solo_este_tipo = round(100 * sum(m & !previos) / max(sum(m), 1), 1), stringsAsFactors = FALSE)
}))
print(cruce)

# Puntuaciones continuas 0-1 para el consenso (v08): residuo robusto absoluto y rareza del perfil Si/No
puntuacion_ctx <- rank(abs(r_rlm), ties.method = "average") / n
puntuacion_col <- rank(-frec_bin, ties.method = "average") / n

# -----------------------------------------------------------------------------
# E. Tablas por fila y casos
# -----------------------------------------------------------------------------
marcas_cc <- data.frame(
  id_boleta = datos$id_boleta,
  residuo_lm = round(r_lm, 4), residuo_rlm = round(r_rlm, 4), pago_esperado_rlm = round(exp(stats::fitted(ajuste_rlm)), 2),
  ctx_lm_r3 = ctx_lm, ctx_rlm_r3 = ctx_rlm,
  regla_R1 = R1, regla_R1_fuerte = R1f, regla_R2 = R2, regla_R3 = R3, regla_R4 = R4, coherencia_fuerte = coherencia_fuerte,
  frecuencia_perfil_si_no = frec_bin, n_actividades_si = n_usos, perfil_si_no_raro = perfil_raro, perfil_si_no_poco_comun = perfil_poco,
  grupo_dbscan = grupo_fila, dbscan_ruido = db_ruido, dbscan_grupo_pequeno = db_pequeno,
  puntuacion_ctx = round(puntuacion_ctx, 5), puntuacion_colectiva = round(puntuacion_col, 5),
  ctx_col_recomendado = ctx_rlm | coherencia_fuerte | perfil_raro | db_colectiva,
  stringsAsFactors = FALSE)
message("Filas con alguna marca contextual/colectiva: ", sum(marcas_cc$ctx_col_recomendado), " (", round(100 * mean(marcas_cc$ctx_col_recomendado), 1), " %)")

orden_ctx <- order(abs(r_rlm), decreasing = TRUE)[seq_len(N_TOP)]
casos_ctx <- data.frame(posicion = seq_len(N_TOP), id_boleta = datos$id_boleta[orden_ctx], pago = datos$pago[orden_ctx], pago_esperado = round(exp(stats::fitted(ajuste_rlm))[orden_ctx], 1),
                        megas = datos$megas[orden_ctx], dias_int = datos$dias_int[orden_ctx], dias_redes = datos$dias_redes[orden_ctx],
                        residuo_rlm = round(r_rlm[orden_ctx], 2), coherencia_fuerte = coherencia_fuerte[orden_ctx],
                        perfil_si_no_raro = perfil_raro[orden_ctx], atipico_previo_v03_a_v06 = previos[orden_ctx])
print(casos_ctx)

idx_raros <- which(perfil_raro & !duplicated(clave_bin))
idx_raros <- idx_raros[order(-n_usos[idx_raros])][seq_len(min(N_TOP, length(idx_raros)))]
perfiles_raros <- data.frame(n_actividades_si = n_usos[idx_raros], frecuencia = frec_bin[idx_raros],
                             actividades_con_si = vapply(idx_raros, describir, character(1)), stringsAsFactors = FALSE)
print(head(perfiles_raros, 10))

# -----------------------------------------------------------------------------
# F. Figuras
# -----------------------------------------------------------------------------
# F1. Residuos frente a valores ajustados (modelo robusto)
dat_r <- data.frame(ajustado = stats::fitted(ajuste_rlm), residuo = r_rlm, marcada = ifelse(ctx_rlm, "|r| > 3", "Dentro de ±3"))
g_res <- ggplot2::ggplot(dat_r, ggplot2::aes(x = ajustado, y = residuo, color = marcada)) +
  ggplot2::geom_point(alpha = 0.45, size = 1.1) +
  ggplot2::geom_hline(yintercept = c(-UMBRAL_RESIDUO, UMBRAL_RESIDUO), linetype = "dashed") +
  ggplot2::scale_color_manual(values = c("Dentro de ±3" = COLOR_NORMAL, "|r| > 3" = COLOR_ANOMALIA), name = NULL) +
  ggplot2::labs(title = "Residuos del modelo robusto de log(pago)",
                subtitle = sprintf("Residuo escalado con la escala robusta.\nEl modelo lineal tiene R2 = %.2f: el contexto explica poco del pago.", r2_lm),
                x = "log(pago) ajustado", y = "Residuo escalado") +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_res, "v07_residuos_robustos.png", ancho = 8, alto = 5.5)

# F2. Días de internet frente a días de redes (R1)
dat_dd <- as.data.frame(table(dias_int = datos$dias_int, dias_redes = datos$dias_redes), stringsAsFactors = FALSE)
dat_dd$dias_int <- as.integer(dat_dd$dias_int); dat_dd$dias_redes <- as.integer(dat_dd$dias_redes)
dat_dd$viola <- dat_dd$dias_redes > dat_dd$dias_int
g_dd <- ggplot2::ggplot(dat_dd[dat_dd$Freq > 0, ], ggplot2::aes(x = dias_int, y = dias_redes, fill = viola)) +
  ggplot2::geom_tile(color = "white") +
  ggplot2::geom_text(ggplot2::aes(label = Freq), size = 3) +
  ggplot2::scale_fill_manual(values = c("FALSE" = "#c6dbef", "TRUE" = "#fcbba1"), labels = c("Coherente", "Más días de redes que de internet"), name = NULL) +
  ggplot2::scale_x_continuous(breaks = 1:7) + ggplot2::scale_y_continuous(breaks = 0:7) +
  ggplot2::labs(title = "Días de internet frente a días de redes sociales (R1)",
                subtitle = sprintf("%d filas (%.1f %%) tienen más días de redes que de internet.", sum(R1), 100 * mean(R1)),
                x = "Días a la semana que usa internet (q043)", y = "Días a la semana que usa redes (q102)") +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_dd, "v07_dias_internet_vs_redes.png", ancho = 7.5, alto = 6)

# F3. Filas por regla de coherencia
g_reg <- ggplot2::ggplot(reglas, ggplot2::aes(x = stats::reorder(regla, filas), y = filas)) +
  ggplot2::geom_col(fill = COLOR_NORMAL) +
  ggplot2::geom_text(ggplot2::aes(label = sprintf("%d (%.1f %%)", filas, pct_filas)), hjust = -0.1, size = 3.3) +
  ggplot2::coord_flip() + ggplot2::scale_y_continuous(expand = ggplot2::expansion(mult = c(0, 0.25))) +
  ggplot2::labs(title = "Filas que incumplen cada regla de coherencia", x = NULL, y = "Filas") + tema_proyecto()
guardar_figura(g_reg, "v07_reglas_coherencia.png", ancho = 8.5, alto = 4.5)

# F4. Frecuencia de los perfiles Si/No
perfiles_bin_tabla$frecuencia_del_perfil <- factor(perfiles_bin_tabla$frecuencia_del_perfil, levels = perfiles_bin_tabla$frecuencia_del_perfil)
g_pb <- ggplot2::ggplot(perfiles_bin_tabla, ggplot2::aes(x = frecuencia_del_perfil, y = n_filas)) +
  ggplot2::geom_col(fill = COLOR_NORMAL) +
  ggplot2::geom_text(ggplot2::aes(label = sprintf("%d filas\n%d perfiles", n_filas, n_perfiles)), vjust = -0.2, size = 3) +
  ggplot2::scale_y_continuous(expand = ggplot2::expansion(mult = c(0, 0.2))) +
  ggplot2::labs(title = sprintf("Filas según cuántas veces se repite su perfil Si/No (%d perfiles distintos)", n_perfiles_bin),
                subtitle = "Los perfiles que aparecen una o dos veces son los candidatos a anomalía colectiva.",
                x = "Veces que aparece el perfil", y = "Filas") + tema_proyecto()
guardar_figura(g_pb, "v07_perfiles_si_no.png", ancho = 8.5, alto = 5)

# F5. Sensibilidad de DBSCAN
g_db <- ggplot2::ggplot(db_sens, ggplot2::aes(x = factor(eps), y = filas_ruido, fill = factor(minPts))) +
  ggplot2::geom_col(position = "dodge") +
  ggplot2::geom_text(ggplot2::aes(label = filas_ruido), position = ggplot2::position_dodge(width = 0.9), vjust = -0.3, size = 3) +
  ggplot2::scale_fill_brewer(palette = "Blues", name = "minPts") +
  ggplot2::scale_y_continuous(expand = ggplot2::expansion(mult = c(0, 0.12))) +
  ggplot2::labs(title = "Filas que DBSCAN deja como ruido según eps y minPts", subtitle = "Distancia de Gower (E3), perfiles ponderados por su frecuencia.",
                x = "eps (distancia de Gower)", y = "Filas de ruido") + tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_db, "v07_dbscan_sensibilidad.png", ancho = 8.5, alto = 5)

# F6. Plano pago-megas con las filas contextuales
dat_pm <- data.frame(pago = datos$pago, megas = datos$megas, marca = ifelse(ctx_rlm, "Contextual |r| > 3", "No marcada"))
g_pm <- ggplot2::ggplot(dat_pm[order(dat_pm$marca, decreasing = TRUE), ], ggplot2::aes(x = megas, y = pago, color = marca)) +
  ggplot2::geom_point(alpha = 0.4, size = 1.2) +
  ggplot2::scale_x_continuous(trans = "log10", labels = scales::label_number(big.mark = ".", decimal.mark = ",")) +
  ggplot2::scale_y_continuous(trans = "log10") +
  ggplot2::scale_color_manual(values = c("No marcada" = COLOR_NORMAL, "Contextual |r| > 3" = COLOR_ANOMALIA), name = NULL) +
  ggplot2::labs(title = "Filas con pago inesperado dado su contexto", x = "Megas consumidos (q039, escala log10)", y = "Pago mensual (q038, escala log10)") +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_pm, "v07_pago_vs_megas_contextuales.png", ancho = 8, alto = 6)

# -----------------------------------------------------------------------------
# G. Tablas y registro
# -----------------------------------------------------------------------------
guardar_tabla <- function(tabla, nombre) readr::write_csv(tabla, file.path(RUTAS$tablas, nombre))
guardar_tabla(marcas_cc,           "v07_marcas_contextuales_colectivas.csv")
guardar_tabla(coef_modelo,         "v07_modelo_coeficientes.csv")
guardar_tabla(conteo_residuos,     "v07_conteo_residuos.csv")
guardar_tabla(reglas,              "v07_reglas_coherencia.csv")
guardar_tabla(colectivas,          "v07_colectivas_conteos.csv")
guardar_tabla(perfiles_bin_tabla,  "v07_frecuencia_perfiles_si_no.csv")
guardar_tabla(perfiles_raros,      "v07_perfiles_si_no_raros.csv")
guardar_tabla(db_sens,             "v07_dbscan_sensibilidad.csv")
guardar_tabla(cruce,               "v07_cruce_con_v03_a_v06.csv")
guardar_tabla(casos_ctx,           "v07_casos_contextuales_extremos.csv")
saveRDS(list(rlm = ajuste_rlm, lm = ajuste_lm), file.path(RUTAS$modelos, "v07_modelos_log_pago.rds"))

rg <- function(r) reglas$filas[reglas$regla == r]
cr <- function(t, col) cruce[[col]][cruce$tipo == t]
message("\nResumen listo. Contextuales (rlm): ", sum(ctx_rlm), " | coherencia fuerte: ", sum(coherencia_fuerte), " | perfil raro: ", sum(perfil_raro), " | DBSCAN: ", sum(db_colectiva))

if (!version_registrada("v07")) {
  registrar_version(
    version  = "v07",
    titulo   = "Anomalías contextuales y colectivas",
    script   = "scripts/v07_contextuales_colectivas.R",
    objetivo = "Detectar anomalías que dependen del contexto (residuos de un modelo de log(pago)), incoherencias entre variables (4 reglas) y configuraciones raras que aparecen en pocas filas (perfiles Si/No raros, ruido y grupos pequeños de DBSCAN), y cruzarlas con v03 a v06.",
    cambios  = c(
      "Añadido: scripts/v07_contextuales_colectivas.R (modelo de residuos, 4 reglas, perfiles Si/No, DBSCAN con Gower, 6 figuras, 10 tablas)",
      "Añadido: outputs/tablas/v07_marcas_contextuales_colectivas.csv (marcas y puntuaciones por fila para el consenso)",
      "Añadido: outputs/modelos/v07_modelos_log_pago.rds"
    ),
    decisiones = c(
      "Ninguna fila se elimina: solo se marca.",
      sprintf("Modelo de contexto: log(pago) ~ log(megas) + indicador de megas = 55 + dias_int + dias_redes + 10 variables Si/No. Se marca |residuo| > %g; el criterio recomendado es el modelo robusto (MASS::rlm, escala robusta), porque el lineal se deja arrastrar por los propios atípicos.", UMBRAL_RESIDUO),
      sprintf("R1 (más días de redes que de internet) se informa aparte de las reglas fuertes porque afecta al %.1f %% de las filas: es una inconsistencia sistemática, no una anomalía. Se usa su versión fuerte (brecha de %d días o más).", 100 * mean(R1), BRECHA_REDES_FUERTE),
      sprintf("DBSCAN con eps = %.2f (percentil %g de la distancia al %d.º vecino) y minPts = %d, ponderando cada perfil único por su frecuencia; un grupo con menos del %g %% de las filas se considera pequeño.", EPS_DB, 100 * DB_PCT_EPS, DB_MINPTS, DB_MINPTS, 100 * PCT_GRUPO_PEQUENO),
      sprintf("Un perfil Si/No que aparece %d vez/veces o menos se considera raro; las filas con perfil poco común (%d veces o menos) se informan pero no se marcan.", FREC_RARA, FREC_POCO_COMUN),
      "Se guardan dos puntuaciones continuas (residuo robusto absoluto y rareza del perfil Si/No) para el consenso de v08."
    ),
    parametros = list(semilla = SEMILLA, umbral_residuo = UMBRAL_RESIDUO, brecha_redes_fuerte = BRECHA_REDES_FUERTE, dias_int_bajo = DIAS_INT_BAJO,
                      k_tukey_precio = K_TUKEY_PRECIO, frec_rara = FREC_RARA, frec_poco_comun = FREC_POCO_COMUN,
                      dbscan_eps = EPS_DB, dbscan_minPts = DB_MINPTS, pct_grupo_pequeno = PCT_GRUPO_PEQUENO),
    resultados = list(
      r2_modelo_lineal = round(r2_lm, 3),
      residuos_lm_r3 = sum(ctx_lm), residuos_rlm_r3 = sum(ctx_rlm),
      rlm_pago_mayor_al_esperado = sum(r_rlm > UMBRAL_RESIDUO), rlm_pago_menor_al_esperado = sum(r_rlm < -UMBRAL_RESIDUO),
      R1 = rg("R1"), R1_pct = reglas$pct_filas[1], R1_fuerte = rg("R1 fuerte"), R2 = rg("R2"), R3 = rg("R3"), R4 = rg("R4"),
      coherencia_fuerte_union = sum(coherencia_fuerte),
      perfiles_si_no_distintos = n_perfiles_bin, perfiles_si_no_raros_filas = sum(perfil_raro), perfiles_si_no_poco_comunes_filas = sum(perfil_poco),
      dbscan_eps = EPS_DB, dbscan_grupos = length(setdiff(unique(grupo_perfil), 0)), dbscan_ruido_filas = sum(db_ruido), dbscan_grupo_pequeno_filas = sum(db_pequeno),
      contextual_solo = cr("Contextual (residuo robusto |r| > 3)", "solo_este_tipo"),
      coherencia_solo = cr("Coherencia: alguna regla fuerte", "solo_este_tipo"),
      perfil_raro_solo = cr("Colectiva: perfil Si/No raro", "solo_este_tipo"),
      dbscan_solo = cr("Colectiva: DBSCAN ruido o grupo pequeño", "solo_este_tipo"),
      filas_con_alguna_marca = sum(marcas_cc$ctx_col_recomendado)
    ),
    problemas = c(
      sprintf("El modelo de log(pago) explica poco (R2 = %.2f): casi todo lo que marca ya era visible por otros métodos (%d de %d filas contextuales estaban marcadas en v03 a v06; las %d restantes son exclusivas de este método).",
              r2_lm, sum(ctx_rlm & previos), sum(ctx_rlm), sum(ctx_rlm & !previos)),
      if (R1_solo_redes_si) sprintf("R1 afecta al %.1f %% de las filas, todas con redes = Si. La causa no está confirmada (¿definiciones distintas de q043 y q102?, ¿error de captura?). No se corrige; hay que confirmarlo con la fuente.", 100 * mean(R1)) else "R1 afecta a filas con redes = Si y redes = No.",
      sprintf("R2 (contradicción entre redes y dias_redes) no marca ninguna fila: %s", if (sum(R2) == 0) "las dos variables son coherentes entre sí." else "revisar esas filas."),
      "Las reglas R3 y R4 usan umbrales elegidos por criterio (2 días de internet; Tukey 3 sobre el precio por mega), no definidos en el apunte.",
      "DBSCAN depende mucho de eps: con valores de 0,10 o más casi todo queda en un único grupo y casi no hay ruido (ver v07_dbscan_sensibilidad.csv).",
      sprintf("Perfil Si/No raro y ruido de DBSCAN suman la misma cantidad de filas por casualidad (%d y %d) pero solo comparten %d: no son el mismo conjunto.", sum(perfil_raro), sum(db_ruido), sum(perfil_raro & db_ruido)),
      "Un perfil Si/No raro no es un error: puede ser una combinación legítima poco común; se marca para revisión, no para corrección."
    ),
    siguiente = "v08: consenso entre métodos (promedio de rangos), validación con anomalías sintéticas inyectadas y archivo anomalias_consenso.csv."
  )
} else {
  message("La versión v07 ya estaba registrada: se omite el registro (los resultados sí se recalcularon).")
}
````

---

## v07.1 — Corrección: tamaño del archivo de modelos de v07
- Fecha y hora: 2026-11-22 15:20 (America/La_Paz)
- Script: bitacora/versiones/v07.1_20261122_contextuales_colectivas.R  (md5: 24af35171e222a261e0ce0dbb1780b02)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Corregir un defecto de v07: outputs/modelos/v07_modelos_log_pago.rds pesaba 33 MB porque guardaba los objetos lm y rlm completos, que arrastran el entorno de la sesión (incluida la matriz de distancias de Gower).
- Cambios respecto a v07 (líneas añadidas: 25, eliminadas: 1):
  - Modificado: scripts/v07_contextuales_colectivas.R, el archivo .rds ahora guarda solo coeficientes, escala robusta, R2 y fórmula
  - Resultado: el archivo pasa de 33 MB a 0.00 MB
- Decisiones y justificación:
  - Los cálculos, marcas y tablas de v07 no cambian: solo cambia lo que se guarda en el archivo de modelos. Se registra como v07.1 porque las versiones ya registradas no se modifican.
- Parámetros:
  - semilla: 123
- Resultados clave:
  - tamano_rds_mb: 0
  - filas_con_alguna_marca: 609
  - residuos_rlm_r3: 37
- Problemas encontrados y solución:
  - Defecto detectado al comprimir el proyecto (el zip pasó de 3,7 MB a 38 MB). No afecta a ningún resultado.
- Próximo paso: v08: consenso entre métodos (promedio de rangos), validación con anomalías sintéticas inyectadas y archivo anomalias_consenso.csv.
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v07_contextuales_colectivas.R
# v07 — Anomalías contextuales y colectivas (apunte, tipos de anomalías)
# =============================================================================
# Qué hace:
#   A. CONTEXTUALES: un valor es raro dado su contexto aunque no lo sea solo.
#      Se ajusta un modelo de log(pago) en función del resto de variables y se
#      marcan las filas con residuo estandarizado |r| > 3 (modelo lineal y
#      modelo robusto con MASS::rlm).
#   B. REGLAS DE COHERENCIA: cuatro reglas lógicas entre variables
#      (p. ej. más días en redes sociales que días de internet).
#   C. COLECTIVAS: configuraciones raras que aparecen en pocas filas:
#      perfiles Si/No poco frecuentes y grupos pequeños o ruido de DBSCAN
#      (con distancia de Gower, ponderando cada perfil por su frecuencia).
#   D. Cruce con v03 a v06.
# Requiere v02 a v06. NINGUNA fila se elimina: solo se marca.
# =============================================================================

source(here::here("R", "00_config.R"),        encoding = "UTF-8")
source(here::here("R", "utils_metodos.R"),    encoding = "UTF-8")
source(here::here("R", "utils_preproceso.R"), encoding = "UTF-8")
source(here::here("R", "utils_graficos.R"),   encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),   encoding = "UTF-8")
cargar_paquetes(c("dbscan", "cluster"))
stopifnot(requireNamespace("MASS", quietly = TRUE))

# ---- Parámetros de esta fase -------------------------------------------------
UMBRAL_RESIDUO   <- 3        # |residuo estandarizado| > 3
UMBRALES_RESIDUO <- c(2, 2.5, 3)
BRECHA_REDES_FUERTE <- 3     # R1 fuerte: más días en redes que en internet por 3 o más
DIAS_INT_BAJO    <- 2        # R3: banco en línea con 2 o menos días de internet
K_TUKEY_PRECIO   <- 3        # R4: Tukey 3 sobre log10(pago / megas)
FREC_RARA        <- 2        # perfil Si/No raro: aparece en 2 filas o menos
FREC_POCO_COMUN  <- 5        # perfil Si/No poco común: 5 filas o menos
DB_MINPTS        <- 5        # DBSCAN: filas mínimas de un grupo (con pesos por frecuencia)
DB_PCT_EPS       <- 0.90     # eps = percentil 90 de la distancia al 5.º vecino (perfiles únicos)
DB_EPS_PRUEBA    <- c(0.04, 0.06, 0.08, 0.10)
DB_MINPTS_PRUEBA <- c(5, 10, 20)
PCT_GRUPO_PEQUENO <- 0.01    # grupo DBSCAN con menos del 1 % de las filas = pequeño
N_TOP            <- 20

# -----------------------------------------------------------------------------
# 1. Datos
# -----------------------------------------------------------------------------
datos <- readRDS(file.path(RUTAS$processed, "datos_preparados.rds"))
esc   <- readRDS(file.path(RUTAS$processed, "escenarios.rds"))
leer <- function(f) readr::read_csv(file.path(RUTAS$tablas, f), show_col_types = FALSE)
marcas_uni <- leer("v03_marcas_univariadas.csv"); marcas_mv <- leer("v04_marcas_multivariadas.csv")
marcas_gmm <- leer("v05_marcas_gmm.csv");          marcas_lof <- leer("v06_marcas_lof.csv")
for (m in list(marcas_uni, marcas_mv, marcas_gmm, marcas_lof)) stopifnot(all(as.character(m$id_boleta) == as.character(datos$id_boleta)))
n <- nrow(datos)
bin_alias <- names(COLS_BIN)
es_si <- sapply(bin_alias, function(v) datos[[v]] == "Si")       # matriz lógica n x 10
colnames(es_si) <- bin_alias

# -----------------------------------------------------------------------------
# A. CONTEXTUALES: residuos de un modelo para log(pago)
# -----------------------------------------------------------------------------
datos$log_pago  <- log(datos$pago)
datos$log_megas <- log(datos$megas)
datos$megas_es_55_int <- as.integer(datos$megas == 55)
formula_modelo <- stats::as.formula(paste("log_pago ~ log_megas + megas_es_55_int + dias_int + dias_redes +",
                                          paste(paste0(bin_alias, "_01"), collapse = " + ")))
ajuste_lm  <- stats::lm(formula_modelo, data = datos)
r_lm       <- stats::rstudent(ajuste_lm)                          # residuos estudentizados (excluyendo la propia fila)
ajuste_rlm <- MASS::rlm(formula_modelo, data = datos, maxit = 100)
r_rlm      <- stats::resid(ajuste_rlm) / ajuste_rlm$s             # residuos escalados con la escala robusta
r2_lm <- summary(ajuste_lm)$r.squared
message("Modelo log(pago): R2 = ", round(r2_lm, 3), " | filas con |r| > 3: lm = ", sum(abs(r_lm) > 3), ", rlm = ", sum(abs(r_rlm) > 3))

coef_modelo <- data.frame(
  termino = names(stats::coef(ajuste_lm)),
  coef_lm = round(stats::coef(ajuste_lm), 4), p_valor_lm = signif(summary(ajuste_lm)$coefficients[, 4], 3),
  coef_rlm = round(stats::coef(ajuste_rlm), 4), row.names = NULL, stringsAsFactors = FALSE)

conteo_residuos <- do.call(rbind, lapply(UMBRALES_RESIDUO, function(u)
  data.frame(umbral = u, filas_lm = sum(abs(r_lm) > u), filas_rlm = sum(abs(r_rlm) > u),
             rlm_pago_mayor_al_esperado = sum(r_rlm > u), rlm_pago_menor_al_esperado = sum(r_rlm < -u))))
print(conteo_residuos)

ctx_lm  <- abs(r_lm)  > UMBRAL_RESIDUO
ctx_rlm <- abs(r_rlm) > UMBRAL_RESIDUO       # recomendado (robusto frente a los propios atípicos)

# -----------------------------------------------------------------------------
# B. REGLAS DE COHERENCIA
# -----------------------------------------------------------------------------
R1  <- datos$dias_redes > datos$dias_int
R1f <- (datos$dias_redes - datos$dias_int) >= BRECHA_REDES_FUERTE
R2  <- (datos$redes == "Si" & datos$dias_redes == 0) | (datos$redes == "No" & datos$dias_redes > 0)
R3  <- (es_si[, "banco_saldo"] | es_si[, "banco_transf"] | es_si[, "banco_pagos"]) & datos$dias_int <= DIAS_INT_BAJO
log_precio <- log10(datos$pago / datos$megas)
lim_precio <- limites_tukey(log_precio, k = K_TUKEY_PRECIO)
R4  <- log_precio < lim_precio[1] | log_precio > lim_precio[2]
coherencia_fuerte <- R1f | R2 | R3 | R4

reglas <- data.frame(
  regla = c("R1", "R1 fuerte", "R2", "R3", "R4", "Alguna (R1 fuerte, R2, R3 o R4)"),
  descripcion = c("Más días de redes sociales que de internet (dias_redes > dias_int)",
                  sprintf("R1 con una brecha de %d días o más", BRECHA_REDES_FUERTE),
                  "Contradicción entre redes (Si/No) y dias_redes (Si con 0 días, o No con más de 0 días)",
                  sprintf("Banca en línea (saldo, transferencias o pagos) con %d o menos días de internet", DIAS_INT_BAJO),
                  sprintf("Precio por mega extremo: log10(pago / megas) fuera de Tukey %g (%.2f a %.2f)", K_TUKEY_PRECIO, lim_precio[1], lim_precio[2]),
                  "Unión de las reglas fuertes"),
  filas = c(sum(R1), sum(R1f), sum(R2), sum(R3), sum(R4), sum(coherencia_fuerte)),
  stringsAsFactors = FALSE)
reglas$pct_filas <- round(100 * reglas$filas / n, 1)
print(reglas)
# Con redes = No, dias_redes vale 0 en todas las filas; R1 solo puede darse con redes = Si
R1_solo_redes_si <- all(datos$redes[R1] == "Si")

# -----------------------------------------------------------------------------
# C. COLECTIVAS
# -----------------------------------------------------------------------------
# C1. Perfiles Si/No poco frecuentes (10 variables binarias)
clave_bin <- do.call(paste0, lapply(bin_alias, function(v) as.integer(es_si[, v])))
frec_bin  <- as.integer(table(clave_bin)[clave_bin])
perfil_raro  <- frec_bin <= FREC_RARA
perfil_poco  <- frec_bin <= FREC_POCO_COMUN
n_perfiles_bin <- length(unique(clave_bin))
n_usos <- rowSums(es_si)

# C2. DBSCAN con distancia de Gower sobre perfiles únicos, ponderando por frecuencia
D_E3 <- calcular_gower(esc$E3$df_unico)
frec_E3 <- esc$E3$frecuencia; id_E3 <- esc$E3$id_perfil
EPS_DB <- round(as.numeric(stats::quantile(dbscan::kNNdist(D_E3, k = DB_MINPTS), DB_PCT_EPS)), 2)
db_resumen <- function(eps, mp) {
  r <- dbscan::dbscan(D_E3, eps = eps, minPts = mp, weights = frec_E3)
  cl <- r$cluster; tam <- tapply(frec_E3, cl, sum); tam <- tam[names(tam) != "0"]
  data.frame(eps = eps, minPts = mp, n_grupos = length(tam), filas_ruido = sum(frec_E3[cl == 0]),
             filas_en_grupos_pequenos = sum(tam[tam < PCT_GRUPO_PEQUENO * n]), n_grupos_pequenos = sum(tam < PCT_GRUPO_PEQUENO * n),
             tamano_grupo_mayor = if (length(tam)) max(tam) else 0L)
}
db_sens <- do.call(rbind, lapply(DB_MINPTS_PRUEBA, function(mp) do.call(rbind, lapply(DB_EPS_PRUEBA, function(e) db_resumen(e, mp)))))
print(db_sens)
db <- dbscan::dbscan(D_E3, eps = EPS_DB, minPts = DB_MINPTS, weights = frec_E3)
tam_grupos <- tapply(frec_E3, db$cluster, sum)
grupo_perfil <- db$cluster
grupo_fila <- grupo_perfil[id_E3]
tam_grupo_fila <- ifelse(grupo_fila == 0, NA_real_, as.numeric(tam_grupos[as.character(grupo_fila)]))
db_ruido <- grupo_fila == 0
db_pequeno <- !db_ruido & tam_grupo_fila < PCT_GRUPO_PEQUENO * n
db_colectiva <- db_ruido | db_pequeno
message("DBSCAN (eps = ", EPS_DB, ", minPts = ", DB_MINPTS, "): ", length(setdiff(unique(grupo_perfil), 0)), " grupos | ruido: ", sum(db_ruido),
        " filas | en grupos pequeños: ", sum(db_pequeno), " filas")

colectivas <- data.frame(
  criterio = c(sprintf("Perfil Si/No que aparece %d vez/veces o menos", FREC_RARA), sprintf("Perfil Si/No que aparece %d veces o menos", FREC_POCO_COMUN),
               sprintf("DBSCAN (Gower, eps = %.2f, minPts = %d): ruido", EPS_DB, DB_MINPTS), "DBSCAN: grupos con menos del 1 % de las filas",
               "DBSCAN: ruido o grupo pequeño"),
  filas = c(sum(perfil_raro), sum(perfil_poco), sum(db_ruido), sum(db_pequeno), sum(db_colectiva)),
  stringsAsFactors = FALSE)
colectivas$pct_filas <- round(100 * colectivas$filas / n, 1)
print(colectivas)

# Tabla de frecuencias de los perfiles Si/No: cuántos perfiles y cuántas filas por tramo de frecuencia
tramos <- cut(frec_bin, c(0, 1, 2, 5, 10, 50, 100, Inf), labels = c("1", "2", "3-5", "6-10", "11-50", "51-100", "más de 100"))
perfiles_bin_tabla <- do.call(rbind, lapply(levels(tramos), function(t) {
  i <- tramos == t
  data.frame(frecuencia_del_perfil = t, n_perfiles = length(unique(clave_bin[i])), n_filas = sum(i), pct_filas = round(100 * sum(i) / n, 1))
}))
print(perfiles_bin_tabla)

# Descripción de los perfiles más raros (nombres de las actividades con Si)
describir <- function(i) { v <- bin_alias[es_si[i, ]]; if (length(v)) paste(v, collapse = " + ") else "ninguna actividad" }

# -----------------------------------------------------------------------------
# D. Cruce con métodos anteriores y resumen por tipo
# -----------------------------------------------------------------------------
previos <- marcas_uni$atipico_univ | marcas_mv$mv_recomendado | marcas_gmm$gmm_recomendado | marcas_lof$lof_recomendado
tipos <- list(
  "Contextual (residuo robusto |r| > 3)" = ctx_rlm,
  "Coherencia: alguna regla fuerte" = coherencia_fuerte,
  "Coherencia: R1 (cualquier brecha)" = R1,
  "Colectiva: perfil Si/No raro" = perfil_raro,
  "Colectiva: DBSCAN ruido o grupo pequeño" = db_colectiva)
cruce <- do.call(rbind, lapply(names(tipos), function(nm) {
  m <- tipos[[nm]]
  data.frame(tipo = nm, n_filas = sum(m), tambien_v03 = sum(m & marcas_uni$atipico_univ), tambien_v04 = sum(m & marcas_mv$mv_recomendado),
             tambien_v05 = sum(m & marcas_gmm$gmm_recomendado), tambien_v06 = sum(m & marcas_lof$lof_recomendado),
             solo_este_tipo = sum(m & !previos), pct_solo_este_tipo = round(100 * sum(m & !previos) / max(sum(m), 1), 1), stringsAsFactors = FALSE)
}))
print(cruce)

# Puntuaciones continuas 0-1 para el consenso (v08): residuo robusto absoluto y rareza del perfil Si/No
puntuacion_ctx <- rank(abs(r_rlm), ties.method = "average") / n
puntuacion_col <- rank(-frec_bin, ties.method = "average") / n

# -----------------------------------------------------------------------------
# E. Tablas por fila y casos
# -----------------------------------------------------------------------------
marcas_cc <- data.frame(
  id_boleta = datos$id_boleta,
  residuo_lm = round(r_lm, 4), residuo_rlm = round(r_rlm, 4), pago_esperado_rlm = round(exp(stats::fitted(ajuste_rlm)), 2),
  ctx_lm_r3 = ctx_lm, ctx_rlm_r3 = ctx_rlm,
  regla_R1 = R1, regla_R1_fuerte = R1f, regla_R2 = R2, regla_R3 = R3, regla_R4 = R4, coherencia_fuerte = coherencia_fuerte,
  frecuencia_perfil_si_no = frec_bin, n_actividades_si = n_usos, perfil_si_no_raro = perfil_raro, perfil_si_no_poco_comun = perfil_poco,
  grupo_dbscan = grupo_fila, dbscan_ruido = db_ruido, dbscan_grupo_pequeno = db_pequeno,
  puntuacion_ctx = round(puntuacion_ctx, 5), puntuacion_colectiva = round(puntuacion_col, 5),
  ctx_col_recomendado = ctx_rlm | coherencia_fuerte | perfil_raro | db_colectiva,
  stringsAsFactors = FALSE)
message("Filas con alguna marca contextual/colectiva: ", sum(marcas_cc$ctx_col_recomendado), " (", round(100 * mean(marcas_cc$ctx_col_recomendado), 1), " %)")

orden_ctx <- order(abs(r_rlm), decreasing = TRUE)[seq_len(N_TOP)]
casos_ctx <- data.frame(posicion = seq_len(N_TOP), id_boleta = datos$id_boleta[orden_ctx], pago = datos$pago[orden_ctx], pago_esperado = round(exp(stats::fitted(ajuste_rlm))[orden_ctx], 1),
                        megas = datos$megas[orden_ctx], dias_int = datos$dias_int[orden_ctx], dias_redes = datos$dias_redes[orden_ctx],
                        residuo_rlm = round(r_rlm[orden_ctx], 2), coherencia_fuerte = coherencia_fuerte[orden_ctx],
                        perfil_si_no_raro = perfil_raro[orden_ctx], atipico_previo_v03_a_v06 = previos[orden_ctx])
print(casos_ctx)

idx_raros <- which(perfil_raro & !duplicated(clave_bin))
idx_raros <- idx_raros[order(-n_usos[idx_raros])][seq_len(min(N_TOP, length(idx_raros)))]
perfiles_raros <- data.frame(n_actividades_si = n_usos[idx_raros], frecuencia = frec_bin[idx_raros],
                             actividades_con_si = vapply(idx_raros, describir, character(1)), stringsAsFactors = FALSE)
print(head(perfiles_raros, 10))

# -----------------------------------------------------------------------------
# F. Figuras
# -----------------------------------------------------------------------------
# F1. Residuos frente a valores ajustados (modelo robusto)
dat_r <- data.frame(ajustado = stats::fitted(ajuste_rlm), residuo = r_rlm, marcada = ifelse(ctx_rlm, "|r| > 3", "Dentro de ±3"))
g_res <- ggplot2::ggplot(dat_r, ggplot2::aes(x = ajustado, y = residuo, color = marcada)) +
  ggplot2::geom_point(alpha = 0.45, size = 1.1) +
  ggplot2::geom_hline(yintercept = c(-UMBRAL_RESIDUO, UMBRAL_RESIDUO), linetype = "dashed") +
  ggplot2::scale_color_manual(values = c("Dentro de ±3" = COLOR_NORMAL, "|r| > 3" = COLOR_ANOMALIA), name = NULL) +
  ggplot2::labs(title = "Residuos del modelo robusto de log(pago)",
                subtitle = sprintf("Residuo escalado con la escala robusta.\nEl modelo lineal tiene R2 = %.2f: el contexto explica poco del pago.", r2_lm),
                x = "log(pago) ajustado", y = "Residuo escalado") +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_res, "v07_residuos_robustos.png", ancho = 8, alto = 5.5)

# F2. Días de internet frente a días de redes (R1)
dat_dd <- as.data.frame(table(dias_int = datos$dias_int, dias_redes = datos$dias_redes), stringsAsFactors = FALSE)
dat_dd$dias_int <- as.integer(dat_dd$dias_int); dat_dd$dias_redes <- as.integer(dat_dd$dias_redes)
dat_dd$viola <- dat_dd$dias_redes > dat_dd$dias_int
g_dd <- ggplot2::ggplot(dat_dd[dat_dd$Freq > 0, ], ggplot2::aes(x = dias_int, y = dias_redes, fill = viola)) +
  ggplot2::geom_tile(color = "white") +
  ggplot2::geom_text(ggplot2::aes(label = Freq), size = 3) +
  ggplot2::scale_fill_manual(values = c("FALSE" = "#c6dbef", "TRUE" = "#fcbba1"), labels = c("Coherente", "Más días de redes que de internet"), name = NULL) +
  ggplot2::scale_x_continuous(breaks = 1:7) + ggplot2::scale_y_continuous(breaks = 0:7) +
  ggplot2::labs(title = "Días de internet frente a días de redes sociales (R1)",
                subtitle = sprintf("%d filas (%.1f %%) tienen más días de redes que de internet.", sum(R1), 100 * mean(R1)),
                x = "Días a la semana que usa internet (q043)", y = "Días a la semana que usa redes (q102)") +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_dd, "v07_dias_internet_vs_redes.png", ancho = 7.5, alto = 6)

# F3. Filas por regla de coherencia
g_reg <- ggplot2::ggplot(reglas, ggplot2::aes(x = stats::reorder(regla, filas), y = filas)) +
  ggplot2::geom_col(fill = COLOR_NORMAL) +
  ggplot2::geom_text(ggplot2::aes(label = sprintf("%d (%.1f %%)", filas, pct_filas)), hjust = -0.1, size = 3.3) +
  ggplot2::coord_flip() + ggplot2::scale_y_continuous(expand = ggplot2::expansion(mult = c(0, 0.25))) +
  ggplot2::labs(title = "Filas que incumplen cada regla de coherencia", x = NULL, y = "Filas") + tema_proyecto()
guardar_figura(g_reg, "v07_reglas_coherencia.png", ancho = 8.5, alto = 4.5)

# F4. Frecuencia de los perfiles Si/No
perfiles_bin_tabla$frecuencia_del_perfil <- factor(perfiles_bin_tabla$frecuencia_del_perfil, levels = perfiles_bin_tabla$frecuencia_del_perfil)
g_pb <- ggplot2::ggplot(perfiles_bin_tabla, ggplot2::aes(x = frecuencia_del_perfil, y = n_filas)) +
  ggplot2::geom_col(fill = COLOR_NORMAL) +
  ggplot2::geom_text(ggplot2::aes(label = sprintf("%d filas\n%d perfiles", n_filas, n_perfiles)), vjust = -0.2, size = 3) +
  ggplot2::scale_y_continuous(expand = ggplot2::expansion(mult = c(0, 0.2))) +
  ggplot2::labs(title = sprintf("Filas según cuántas veces se repite su perfil Si/No (%d perfiles distintos)", n_perfiles_bin),
                subtitle = "Los perfiles que aparecen una o dos veces son los candidatos a anomalía colectiva.",
                x = "Veces que aparece el perfil", y = "Filas") + tema_proyecto()
guardar_figura(g_pb, "v07_perfiles_si_no.png", ancho = 8.5, alto = 5)

# F5. Sensibilidad de DBSCAN
g_db <- ggplot2::ggplot(db_sens, ggplot2::aes(x = factor(eps), y = filas_ruido, fill = factor(minPts))) +
  ggplot2::geom_col(position = "dodge") +
  ggplot2::geom_text(ggplot2::aes(label = filas_ruido), position = ggplot2::position_dodge(width = 0.9), vjust = -0.3, size = 3) +
  ggplot2::scale_fill_brewer(palette = "Blues", name = "minPts") +
  ggplot2::scale_y_continuous(expand = ggplot2::expansion(mult = c(0, 0.12))) +
  ggplot2::labs(title = "Filas que DBSCAN deja como ruido según eps y minPts", subtitle = "Distancia de Gower (E3), perfiles ponderados por su frecuencia.",
                x = "eps (distancia de Gower)", y = "Filas de ruido") + tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_db, "v07_dbscan_sensibilidad.png", ancho = 8.5, alto = 5)

# F6. Plano pago-megas con las filas contextuales
dat_pm <- data.frame(pago = datos$pago, megas = datos$megas, marca = ifelse(ctx_rlm, "Contextual |r| > 3", "No marcada"))
g_pm <- ggplot2::ggplot(dat_pm[order(dat_pm$marca, decreasing = TRUE), ], ggplot2::aes(x = megas, y = pago, color = marca)) +
  ggplot2::geom_point(alpha = 0.4, size = 1.2) +
  ggplot2::scale_x_continuous(trans = "log10", labels = scales::label_number(big.mark = ".", decimal.mark = ",")) +
  ggplot2::scale_y_continuous(trans = "log10") +
  ggplot2::scale_color_manual(values = c("No marcada" = COLOR_NORMAL, "Contextual |r| > 3" = COLOR_ANOMALIA), name = NULL) +
  ggplot2::labs(title = "Filas con pago inesperado dado su contexto", x = "Megas consumidos (q039, escala log10)", y = "Pago mensual (q038, escala log10)") +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_pm, "v07_pago_vs_megas_contextuales.png", ancho = 8, alto = 6)

# -----------------------------------------------------------------------------
# G. Tablas y registro
# -----------------------------------------------------------------------------
guardar_tabla <- function(tabla, nombre) readr::write_csv(tabla, file.path(RUTAS$tablas, nombre))
guardar_tabla(marcas_cc,           "v07_marcas_contextuales_colectivas.csv")
guardar_tabla(coef_modelo,         "v07_modelo_coeficientes.csv")
guardar_tabla(conteo_residuos,     "v07_conteo_residuos.csv")
guardar_tabla(reglas,              "v07_reglas_coherencia.csv")
guardar_tabla(colectivas,          "v07_colectivas_conteos.csv")
guardar_tabla(perfiles_bin_tabla,  "v07_frecuencia_perfiles_si_no.csv")
guardar_tabla(perfiles_raros,      "v07_perfiles_si_no_raros.csv")
guardar_tabla(db_sens,             "v07_dbscan_sensibilidad.csv")
guardar_tabla(cruce,               "v07_cruce_con_v03_a_v06.csv")
guardar_tabla(casos_ctx,           "v07_casos_contextuales_extremos.csv")
# Se guardan solo los coeficientes y las escalas, no los objetos lm/rlm completos: esos objetos
# arrastran el entorno de R de la sesión y el archivo pesaba 33 MB (corrección v07.1).
saveRDS(list(coeficientes = coef_modelo, escala_rlm = ajuste_rlm$s, r2_lm = r2_lm, formula = deparse(formula_modelo)),
        file.path(RUTAS$modelos, "v07_modelos_log_pago.rds"))

rg <- function(r) reglas$filas[reglas$regla == r]
cr <- function(t, col) cruce[[col]][cruce$tipo == t]
message("\nResumen listo. Contextuales (rlm): ", sum(ctx_rlm), " | coherencia fuerte: ", sum(coherencia_fuerte), " | perfil raro: ", sum(perfil_raro), " | DBSCAN: ", sum(db_colectiva))

if (!version_registrada("v07")) {
  registrar_version(
    version  = "v07",
    titulo   = "Anomalías contextuales y colectivas",
    script   = "scripts/v07_contextuales_colectivas.R",
    objetivo = "Detectar anomalías que dependen del contexto (residuos de un modelo de log(pago)), incoherencias entre variables (4 reglas) y configuraciones raras que aparecen en pocas filas (perfiles Si/No raros, ruido y grupos pequeños de DBSCAN), y cruzarlas con v03 a v06.",
    cambios  = c(
      "Añadido: scripts/v07_contextuales_colectivas.R (modelo de residuos, 4 reglas, perfiles Si/No, DBSCAN con Gower, 6 figuras, 10 tablas)",
      "Añadido: outputs/tablas/v07_marcas_contextuales_colectivas.csv (marcas y puntuaciones por fila para el consenso)",
      "Añadido: outputs/modelos/v07_modelos_log_pago.rds"
    ),
    decisiones = c(
      "Ninguna fila se elimina: solo se marca.",
      sprintf("Modelo de contexto: log(pago) ~ log(megas) + indicador de megas = 55 + dias_int + dias_redes + 10 variables Si/No. Se marca |residuo| > %g; el criterio recomendado es el modelo robusto (MASS::rlm, escala robusta), porque el lineal se deja arrastrar por los propios atípicos.", UMBRAL_RESIDUO),
      sprintf("R1 (más días de redes que de internet) se informa aparte de las reglas fuertes porque afecta al %.1f %% de las filas: es una inconsistencia sistemática, no una anomalía. Se usa su versión fuerte (brecha de %d días o más).", 100 * mean(R1), BRECHA_REDES_FUERTE),
      sprintf("DBSCAN con eps = %.2f (percentil %g de la distancia al %d.º vecino) y minPts = %d, ponderando cada perfil único por su frecuencia; un grupo con menos del %g %% de las filas se considera pequeño.", EPS_DB, 100 * DB_PCT_EPS, DB_MINPTS, DB_MINPTS, 100 * PCT_GRUPO_PEQUENO),
      sprintf("Un perfil Si/No que aparece %d vez/veces o menos se considera raro; las filas con perfil poco común (%d veces o menos) se informan pero no se marcan.", FREC_RARA, FREC_POCO_COMUN),
      "Se guardan dos puntuaciones continuas (residuo robusto absoluto y rareza del perfil Si/No) para el consenso de v08."
    ),
    parametros = list(semilla = SEMILLA, umbral_residuo = UMBRAL_RESIDUO, brecha_redes_fuerte = BRECHA_REDES_FUERTE, dias_int_bajo = DIAS_INT_BAJO,
                      k_tukey_precio = K_TUKEY_PRECIO, frec_rara = FREC_RARA, frec_poco_comun = FREC_POCO_COMUN,
                      dbscan_eps = EPS_DB, dbscan_minPts = DB_MINPTS, pct_grupo_pequeno = PCT_GRUPO_PEQUENO),
    resultados = list(
      r2_modelo_lineal = round(r2_lm, 3),
      residuos_lm_r3 = sum(ctx_lm), residuos_rlm_r3 = sum(ctx_rlm),
      rlm_pago_mayor_al_esperado = sum(r_rlm > UMBRAL_RESIDUO), rlm_pago_menor_al_esperado = sum(r_rlm < -UMBRAL_RESIDUO),
      R1 = rg("R1"), R1_pct = reglas$pct_filas[1], R1_fuerte = rg("R1 fuerte"), R2 = rg("R2"), R3 = rg("R3"), R4 = rg("R4"),
      coherencia_fuerte_union = sum(coherencia_fuerte),
      perfiles_si_no_distintos = n_perfiles_bin, perfiles_si_no_raros_filas = sum(perfil_raro), perfiles_si_no_poco_comunes_filas = sum(perfil_poco),
      dbscan_eps = EPS_DB, dbscan_grupos = length(setdiff(unique(grupo_perfil), 0)), dbscan_ruido_filas = sum(db_ruido), dbscan_grupo_pequeno_filas = sum(db_pequeno),
      contextual_solo = cr("Contextual (residuo robusto |r| > 3)", "solo_este_tipo"),
      coherencia_solo = cr("Coherencia: alguna regla fuerte", "solo_este_tipo"),
      perfil_raro_solo = cr("Colectiva: perfil Si/No raro", "solo_este_tipo"),
      dbscan_solo = cr("Colectiva: DBSCAN ruido o grupo pequeño", "solo_este_tipo"),
      filas_con_alguna_marca = sum(marcas_cc$ctx_col_recomendado)
    ),
    problemas = c(
      sprintf("El modelo de log(pago) explica poco (R2 = %.2f): casi todo lo que marca ya era visible por otros métodos (%d de %d filas contextuales estaban marcadas en v03 a v06; las %d restantes son exclusivas de este método).",
              r2_lm, sum(ctx_rlm & previos), sum(ctx_rlm), sum(ctx_rlm & !previos)),
      if (R1_solo_redes_si) sprintf("R1 afecta al %.1f %% de las filas, todas con redes = Si. La causa no está confirmada (¿definiciones distintas de q043 y q102?, ¿error de captura?). No se corrige; hay que confirmarlo con la fuente.", 100 * mean(R1)) else "R1 afecta a filas con redes = Si y redes = No.",
      sprintf("R2 (contradicción entre redes y dias_redes) no marca ninguna fila: %s", if (sum(R2) == 0) "las dos variables son coherentes entre sí." else "revisar esas filas."),
      "Las reglas R3 y R4 usan umbrales elegidos por criterio (2 días de internet; Tukey 3 sobre el precio por mega), no definidos en el apunte.",
      "DBSCAN depende mucho de eps: con valores de 0,10 o más casi todo queda en un único grupo y casi no hay ruido (ver v07_dbscan_sensibilidad.csv).",
      sprintf("Perfil Si/No raro y ruido de DBSCAN suman la misma cantidad de filas por casualidad (%d y %d) pero solo comparten %d: no son el mismo conjunto.", sum(perfil_raro), sum(db_ruido), sum(perfil_raro & db_ruido)),
      "Un perfil Si/No raro no es un error: puede ser una combinación legítima poco común; se marca para revisión, no para corrección."
    ),
    siguiente = "v08: consenso entre métodos (promedio de rangos), validación con anomalías sintéticas inyectadas y archivo anomalias_consenso.csv."
  )
} else {
  message("La versión v07 ya estaba registrada: se omite el registro (los resultados sí se recalcularon).")
}

# -----------------------------------------------------------------------------
# Corrección v07.1: tamaño del archivo de modelos
# -----------------------------------------------------------------------------
if (!version_registrada("v07.1")) {
  tam_mb <- round(file.size(file.path(RUTAS$modelos, "v07_modelos_log_pago.rds")) / 1024^2, 2)
  registrar_version(
    version  = "v07.1",
    titulo   = "Corrección: tamaño del archivo de modelos de v07",
    script   = "scripts/v07_contextuales_colectivas.R",
    objetivo = "Corregir un defecto de v07: outputs/modelos/v07_modelos_log_pago.rds pesaba 33 MB porque guardaba los objetos lm y rlm completos, que arrastran el entorno de la sesión (incluida la matriz de distancias de Gower).",
    cambios  = c(
      "Modificado: scripts/v07_contextuales_colectivas.R, el archivo .rds ahora guarda solo coeficientes, escala robusta, R2 y fórmula",
      sprintf("Resultado: el archivo pasa de 33 MB a %.2f MB", tam_mb)
    ),
    decisiones = "Los cálculos, marcas y tablas de v07 no cambian: solo cambia lo que se guarda en el archivo de modelos. Se registra como v07.1 porque las versiones ya registradas no se modifican.",
    parametros = list(semilla = SEMILLA),
    resultados = list(tamano_rds_mb = tam_mb, filas_con_alguna_marca = sum(marcas_cc$ctx_col_recomendado), residuos_rlm_r3 = sum(ctx_rlm)),
    problemas = "Defecto detectado al comprimir el proyecto (el zip pasó de 3,7 MB a 38 MB). No afecta a ningún resultado.",
    siguiente = "v08: consenso entre métodos (promedio de rangos), validación con anomalías sintéticas inyectadas y archivo anomalias_consenso.csv."
  )
}
````

---

## v08 — Consenso entre métodos y validación
- Fecha y hora: 2026-11-22 16:58 (America/La_Paz)
- Script: bitacora/versiones/v08_20261122_consenso_validacion.R  (md5: 9e70d2b97631a99e91439529a4f6ee5d)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Combinar los métodos de v03 a v07 en una puntuación de consenso y un nivel de confianza por votos, validarlos inyectando anomalías sintéticas de tres tipos, y describir con una regresión logística qué caracteriza a las filas marcadas.
- Cambios respecto a v07.1 (líneas añadidas: 294, eliminadas: 300):
  - Añadido: scripts/v08_consenso_validacion.R (consenso, validación con 3 tasas x 5 repeticiones, regresión sobre pseudo-etiquetas, 5 figuras, 12 tablas)
  - Modificado: R/utils_metodos.R, con puntuaciones_metodos(), auc_roc(), auc_pr(), metricas_corte() e inyectar_anomalias()
  - Añadido: outputs/anomalias_consenso.csv, con las puntuaciones, los 7 votos, el nivel de confianza y los métodos que marcan cada fila (5 032 filas)
- Decisiones y justificación:
  - Ninguna fila se elimina: solo se marca.
  - Puntuación de consenso = promedio de los percentiles de 6 métodos (univariado, Mahalanobis, GMM, LOF, contextual, colectiva). La coherencia entra solo como voto, no como puntuación continua. Se usa el promedio de percentiles porque las puntuaciones originales tienen escalas distintas.
  - El univariado se resume aquí como el máximo |z| de las 4 variables estandarizadas, porque v03 solo produjo marcas, no una puntuación continua; los votos sí usan las marcas recomendadas de v03.
  - Nivel de confianza por votos de 7 criterios: alta con 3 o más, media con 2, baja con 1, ninguna con 0.
  - Las puntuaciones de la validación se calculan con la misma función que usa el consenso real; se comprobó que reproduce las de v04 a v07 (diferencia máxima por debajo de 1e-4, que es el redondeo guardado).
  - Validación: se añaden filas sintéticas (no se modifican las reales) de 3 tipos repartidos por igual: A global (pago y megas muy altos), B contextual (pago bajo con megas altos) y C colectiva (8 a 10 actividades Si/No en Si). Tasas de 1, 2 y 5 % con 5 repeticiones.
  - En la validación cada método marca su 5 % superior (presupuesto de alertas fijo). El consenso por votos usa 2 o más métodos de 6 en su 5 % superior.
  - No se usó caret (no instalado): la regresión sobre pseudo-etiquetas usa glm() de base R con validación cruzada manual de 5 pliegues.
- Parámetros:
  - semilla: 123
  - tasas_inyeccion: 0.01, 0.02, 0.05
  - repeticiones: 5
  - semillas: 123, 124, 125, 126, 127
  - presupuesto_alertas: 0.05
  - votos_alta: 3
  - G_gmm: 3
  - minPts_lof: 30
- Resultados clave:
  - confianza_alta: 136
  - confianza_media: 190
  - confianza_baja: 905
  - confianza_ninguna: 3801
  - filas_con_algun_voto: 1231
  - jaccard_medio_entre_criterios: 0.084
  - spearman_puntuacion_votos: 0.544
  - top5_puntuacion_con_3_o_mas_votos: 85
  - pr_auc_consenso_2pct: 0.231
  - pr_auc_mejor_individual_2pct: 0.263
  - mejor_metodo_individual_2pct: mv
  - f1_consenso_2pct: 0.299
  - f1_consenso_2_votos_2pct: 0.337
  - exhaustividad_consenso_A: 0.641
  - exhaustividad_consenso_B: 0.841
  - exhaustividad_consenso_C: 0.097
  - mejor_metodo_tipo_A: uni (1)
  - mejor_metodo_tipo_B: ctx (1)
  - mejor_metodo_tipo_C: col (0.43)
  - auc_cv_regresion_pseudoetiquetas: 0.871
- Problemas encontrados y solución:
  - No hay etiquetas reales de anomalías: toda la validación es sintética o por consenso, y mide qué tan bien se encuentran anomalías que yo mismo diseñé, no anomalías reales.
  - Las filas reales pueden contener anomalías verdaderas, que en la validación cuentan como falsos positivos: la precisión medida es un mínimo, no el valor real.
  - Los tres tipos de anomalía sintética son una elección propia; con otros diseños los resultados por método cambiarían.
  - La regresión logística sobre las pseudo-etiquetas es circular (la etiqueta sale de las mismas variables): describe a las filas marcadas, no valida la detección.
  - El univariado de la validación (máximo |z|) no es idéntico al criterio de v03 usado en los votos reales; los votos reales usan las marcas recomendadas de v03.
  - La validación se hizo con G = 3 y minPts = 30 fijos (los valores elegidos en v05 y v06) y sin recalcular DBSCAN ni las reglas de coherencia.
  - LOF con distancia de Gower rinde casi como el azar en la validación sintética (PR-AUC al 2 %: 0.041; exhaustividad en el 5 % superior: A 0.07, B 0.08, C 0.00). Se revisó que no es un error de inyección: las filas inyectadas sí quedan por encima de la mediana de LOF, pero Gower reparte el peso entre 14 variables (las 4 numéricas pesan poco) y las filas reales más raras ya tienen LOF más alto que las inyectadas. Esto indica que LOF-Gower detecta otro tipo de rareza (la de v06), no que sea inútil.
  - Cada método se especializa en un tipo: el univariado y Mahalanobis encuentran las globales (A), el contextual y GMM las contextuales (B) y solo la regla colectiva encuentra parte de las colectivas (C). El consenso por promedio diluye a los especialistas; el de 2 votos conserva mejor su exhaustividad.
- Próximo paso: v09: dashboard Shiny con pestañas (resumen, datos, univariados, multivariado, GMM, LOF, contextuales, consenso, validación, bitácora, metodología).
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v08_consenso_validacion.R
# v08 — Consenso entre métodos y validación
# =============================================================================
# Qué hace:
#   1. CONSENSO sobre los datos reales:
#        - puntuación de consenso = promedio de los percentiles de 6 métodos
#          (univariado, Mahalanobis, GMM, LOF, contextual, colectiva);
#        - votos = cuántos de los 7 criterios recomendados en v03 a v07 marcan la fila
#          (univariado, Mahalanobis, GMM, LOF, contextual, coherencia, colectiva);
#        - nivel de confianza: alta (3 o más votos), media (2), baja (1), ninguna (0).
#   2. VALIDACIÓN por inyección de anomalías sintéticas (1 %, 2 % y 5 %, 5 repeticiones):
#        se añaden filas anómalas de 3 tipos (global, contextual, colectiva), se vuelven a
#        calcular los 6 métodos y se mide cuántas anomalías inyectadas encuentra cada uno
#        (ROC-AUC, PR-AUC, R-precisión, precisión/exhaustividad/F1 y matriz de confusión).
#   3. Regresión logística sobre las etiquetas del consenso (con la advertencia de circularidad).
#   4. Guarda outputs/anomalias_consenso.csv.
# Requiere v02 a v07. NINGUNA fila se elimina: solo se marca.
# =============================================================================

source(here::here("R", "00_config.R"),        encoding = "UTF-8")
source(here::here("R", "utils_metodos.R"),    encoding = "UTF-8")
source(here::here("R", "utils_graficos.R"),   encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),   encoding = "UTF-8")
cargar_paquetes(c("mclust", "dbscan", "cluster"))
stopifnot(requireNamespace("MASS", quietly = TRUE))

# ---- Parámetros de esta fase -------------------------------------------------
TASAS_INYECCION <- c(0.01, 0.02, 0.05)
N_REPETICIONES  <- 5
SEMILLAS        <- SEMILLA + seq_len(N_REPETICIONES) - 1     # 123, 124, ...
PCT_ALERTA      <- 0.05      # presupuesto de alertas: se marca el 5 % superior de cada puntuación
VOTOS_ALTA      <- 3
METODOS         <- c("uni", "mv", "gmm", "lof", "ctx", "col")
NOMBRES_METODOS <- c(uni = "Univariado (máx. |z|)", mv = "Mahalanobis", gmm = "GMM", lof = "LOF (Gower)",
                     ctx = "Contextual (residuo)", col = "Colectiva (perfil Si/No)", consenso = "Consenso (promedio)")
PCT_TOP_CONSENSO <- 0.05
N_TOP <- 25

# -----------------------------------------------------------------------------
# 1. Datos y marcas de v03 a v07
# -----------------------------------------------------------------------------
datos <- readRDS(file.path(RUTAS$processed, "datos_preparados.rds"))
leer <- function(f) readr::read_csv(file.path(RUTAS$tablas, f), show_col_types = FALSE)
m_uni <- leer("v03_marcas_univariadas.csv"); m_mv <- leer("v04_marcas_multivariadas.csv")
m_gmm <- leer("v05_marcas_gmm.csv");         m_lof <- leer("v06_marcas_lof.csv")
m_cc  <- leer("v07_marcas_contextuales_colectivas.csv")
for (m in list(m_uni, m_mv, m_gmm, m_lof, m_cc)) stopifnot(all(as.character(m$id_boleta) == as.character(datos$id_boleta)))
n <- nrow(datos)
bin_alias <- names(COLS_BIN)

# -----------------------------------------------------------------------------
# 2. Puntuaciones de los 6 métodos sobre los datos reales
# -----------------------------------------------------------------------------
punt <- puntuaciones_metodos(datos)
# Comprobación: la función reproduce las puntuaciones guardadas en v04 a v07 (diferencia solo por redondeo a 5 decimales)
dif <- c(mv  = max(abs(punt$mv  - m_mv$puntuacion_mv)),  gmm = max(abs(punt$gmm - m_gmm$puntuacion_gmm)),
         lof = max(abs(punt$lof - m_lof$puntuacion_lof)), ctx = max(abs(punt$ctx - m_cc$puntuacion_ctx)),
         col = max(abs(punt$col - m_cc$puntuacion_colectiva)))
stopifnot(all(dif < 1e-4))
message("Reproducción de las puntuaciones de v04 a v07: diferencia máxima ", format(max(dif), digits = 3))
verificacion <- data.frame(metodo = names(dif), version_origen = c("v04", "v05", "v06", "v07", "v07"),
                           diferencia_maxima = signif(as.numeric(dif), 3),
                           spearman = c(stats::cor(punt$mv, m_mv$puntuacion_mv, method = "spearman"), stats::cor(punt$gmm, m_gmm$puntuacion_gmm, method = "spearman"),
                                        stats::cor(punt$lof, m_lof$puntuacion_lof, method = "spearman"), stats::cor(punt$ctx, m_cc$puntuacion_ctx, method = "spearman"),
                                        stats::cor(punt$col, m_cc$puntuacion_colectiva, method = "spearman")))
verificacion$spearman <- round(verificacion$spearman, 4)

score_consenso <- rowMeans(punt[METODOS])
rango_consenso <- rank(-score_consenso, ties.method = "min")

# -----------------------------------------------------------------------------
# 3. Votos de los 7 criterios recomendados
# -----------------------------------------------------------------------------
votos <- data.frame(
  voto_univariado   = m_uni$atipico_univ,
  voto_mahalanobis  = m_mv$mv_recomendado,
  voto_gmm          = m_gmm$gmm_recomendado,
  voto_lof          = m_lof$lof_recomendado,
  voto_contextual   = m_cc$ctx_rlm_r3,
  voto_coherencia   = m_cc$coherencia_fuerte,
  voto_colectiva    = m_cc$perfil_si_no_raro | m_cc$dbscan_ruido | m_cc$dbscan_grupo_pequeno)
votos <- as.data.frame(lapply(votos, as.logical))
n_votos <- rowSums(votos)
nivel <- ifelse(n_votos >= VOTOS_ALTA, "alta", ifelse(n_votos == 2, "media", ifelse(n_votos == 1, "baja", "ninguna")))
nivel <- factor(nivel, levels = c("alta", "media", "baja", "ninguna"))
etiq_voto <- c(voto_univariado = "univariado", voto_mahalanobis = "Mahalanobis", voto_gmm = "GMM", voto_lof = "LOF",
               voto_contextual = "contextual", voto_coherencia = "coherencia", voto_colectiva = "colectiva")
metodos_que_marcan <- apply(as.matrix(votos), 1, function(v) if (any(v)) paste(etiq_voto[names(v)[v]], collapse = " + ") else "")

tabla_niveles <- data.frame(nivel = levels(nivel), n_filas = as.integer(table(nivel)), stringsAsFactors = FALSE)
tabla_niveles$pct_filas <- round(100 * tabla_niveles$n_filas / n, 1)
tabla_votos <- data.frame(n_votos = 0:7, n_filas = as.integer(table(factor(n_votos, levels = 0:7))))
tabla_votos$pct_filas <- round(100 * tabla_votos$n_filas / n, 1)
print(tabla_votos); print(tabla_niveles)

votos_por_metodo <- data.frame(criterio = unname(etiq_voto), n_filas = colSums(votos), pct_filas = round(100 * colMeans(votos), 1), row.names = NULL)
print(votos_por_metodo)

# Acuerdo entre criterios (Jaccard)
nv <- names(votos)
acuerdo <- do.call(rbind, lapply(nv, function(a) do.call(rbind, lapply(nv, function(b)
  data.frame(criterio_a = etiq_voto[a], criterio_b = etiq_voto[b], jaccard = round(jaccard_logico(votos[[a]], votos[[b]]), 3))))))
acuerdo_sin_diag <- acuerdo$jaccard[acuerdo$criterio_a != acuerdo$criterio_b]
message("Jaccard medio entre criterios: ", round(mean(acuerdo_sin_diag), 3))

# Relación entre la puntuación de consenso y los votos
spearman_score_votos <- stats::cor(score_consenso, n_votos, method = "spearman")
top5_score <- score_consenso > stats::quantile(score_consenso, 1 - PCT_TOP_CONSENSO, type = 7)
cruce_score_votos <- data.frame(
  grupo = c("Top 5 % por puntuación de consenso", "  ... con 3 o más votos", "  ... con 2 votos", "  ... con 0 o 1 voto",
            "Filas con 3 o más votos fuera del top 5 %"),
  n_filas = c(sum(top5_score), sum(top5_score & n_votos >= 3), sum(top5_score & n_votos == 2), sum(top5_score & n_votos <= 1),
              sum(!top5_score & n_votos >= 3)))
print(cruce_score_votos)

# -----------------------------------------------------------------------------
# 4. Tabla de consenso (entregable)
# -----------------------------------------------------------------------------
actividades_si <- apply(sapply(bin_alias, function(v) datos[[v]] == "Si"), 1, function(f) if (any(f)) paste(bin_alias[f], collapse = " + ") else "ninguna")
consenso <- data.frame(
  id_boleta = datos$id_boleta, pago = datos$pago, megas = datos$megas, dias_int = datos$dias_int, dias_redes = datos$dias_redes,
  actividades_si = actividades_si,
  punt_univariado = round(punt$uni, 5), punt_mahalanobis = round(punt$mv, 5), punt_gmm = round(punt$gmm, 5),
  punt_lof = round(punt$lof, 5), punt_contextual = round(punt$ctx, 5), punt_colectiva = round(punt$col, 5),
  score_consenso = round(score_consenso, 5), rango_consenso = rango_consenso,
  votos, n_votos = n_votos, nivel_confianza = as.character(nivel), metodos_que_marcan = metodos_que_marcan,
  stringsAsFactors = FALSE)
consenso <- consenso[order(consenso$rango_consenso), ]
orden_top <- consenso[seq_len(N_TOP), c("rango_consenso", "id_boleta", "pago", "megas", "dias_int", "dias_redes", "score_consenso", "n_votos", "metodos_que_marcan")]
print(orden_top)

# -----------------------------------------------------------------------------
# 5. Validación por inyección de anomalías sintéticas
# -----------------------------------------------------------------------------
corridas <- list(); por_tipo <- list(); confusion_ref <- NULL
for (tasa in TASAS_INYECCION) for (rep in seq_len(N_REPETICIONES)) {
  inj <- inyectar_anomalias(datos, tasa, semilla = SEMILLAS[rep])
  p <- puntuaciones_metodos(inj$datos)
  p$consenso <- rowMeans(p[METODOS])
  y <- inj$y
  # votos de la validación: cuántos de los 6 métodos ponen la fila en su 5 % superior
  top_k <- sapply(METODOS, function(m) p[[m]] > stats::quantile(p[[m]], 1 - PCT_ALERTA, type = 7))
  votos_val <- rowSums(top_k)
  p$votos_top5 <- votos_val
  for (m in c(METODOS, "consenso")) {
    mc <- metricas_corte(p[[m]], y, PCT_ALERTA)
    corridas[[length(corridas) + 1]] <- data.frame(
      tasa = tasa, repeticion = rep, semilla = SEMILLAS[rep], metodo = m, n_inyectadas = sum(y == 1),
      roc_auc = auc_roc(p[[m]], y), pr_auc = auc_pr(p[[m]], y), r_precision = mc["r_precision"],
      precision_5pct = mc["precision"], exhaustividad_5pct = mc["exhaustividad"], f1_5pct = mc["f1"],
      tp = mc["tp"], fp = mc["fp"], fn = mc["fn"], tn = mc["tn"], row.names = NULL)
    flag <- p[[m]] > stats::quantile(p[[m]], 1 - PCT_ALERTA, type = 7)
    for (tp_ in c("A_global", "B_contextual", "C_colectiva"))
      por_tipo[[length(por_tipo) + 1]] <- data.frame(tasa = tasa, repeticion = rep, metodo = m, tipo = tp_,
                                                     exhaustividad = mean(flag[inj$tipo == tp_]))
  }
  # Consenso por votos (2 o más de 6 métodos en su top 5 %)
  flag_v <- votos_val >= 2
  tpv <- sum(flag_v & y == 1); fpv <- sum(flag_v & y == 0); fnv <- sum(!flag_v & y == 1)
  precv <- if (tpv + fpv > 0) tpv / (tpv + fpv) else NA_real_; recv <- tpv / (tpv + fnv)
  corridas[[length(corridas) + 1]] <- data.frame(
    tasa = tasa, repeticion = rep, semilla = SEMILLAS[rep], metodo = "consenso_2_votos", n_inyectadas = sum(y == 1),
    roc_auc = NA_real_, pr_auc = NA_real_, r_precision = NA_real_, precision_5pct = precv, exhaustividad_5pct = recv,
    f1_5pct = if (!is.na(precv) && precv + recv > 0) 2 * precv * recv / (precv + recv) else 0,
    tp = tpv, fp = fpv, fn = fnv, tn = sum(!flag_v & y == 0), row.names = NULL)
  for (tp_ in c("A_global", "B_contextual", "C_colectiva"))
    por_tipo[[length(por_tipo) + 1]] <- data.frame(tasa = tasa, repeticion = rep, metodo = "consenso_2_votos", tipo = tp_,
                                                   exhaustividad = mean(flag_v[inj$tipo == tp_]))
  message(sprintf("Validación: tasa %.0f %%, repetición %d lista", 100 * tasa, rep))
}
corridas <- do.call(rbind, corridas); por_tipo <- do.call(rbind, por_tipo)

resumen_val <- stats::aggregate(cbind(roc_auc, pr_auc, r_precision, precision_5pct, exhaustividad_5pct, f1_5pct) ~ tasa + metodo, data = corridas,
                                FUN = function(x) mean(x, na.rm = TRUE), na.action = stats::na.pass)
sd_val <- stats::aggregate(cbind(pr_auc, f1_5pct) ~ tasa + metodo, data = corridas, FUN = function(x) stats::sd(x, na.rm = TRUE), na.action = stats::na.pass)
names(sd_val)[3:4] <- c("pr_auc_sd", "f1_5pct_sd")
resumen_val <- merge(resumen_val, sd_val, by = c("tasa", "metodo"))
resumen_val[, sapply(resumen_val, is.numeric)] <- lapply(resumen_val[, sapply(resumen_val, is.numeric)], round, 3)
resumen_val <- resumen_val[order(resumen_val$tasa, -resumen_val$pr_auc), ]
print(resumen_val[, c("tasa", "metodo", "roc_auc", "pr_auc", "r_precision", "precision_5pct", "exhaustividad_5pct", "f1_5pct")])

resumen_tipo <- stats::aggregate(exhaustividad ~ tasa + metodo + tipo, data = por_tipo, FUN = mean)
resumen_tipo$exhaustividad <- round(resumen_tipo$exhaustividad, 3)
print(stats::reshape(resumen_tipo[resumen_tipo$tasa == 0.02, c("metodo", "tipo", "exhaustividad")], idvar = "metodo", timevar = "tipo", direction = "wide"))

# Matriz de confusión media (tasa 2 %) del consenso por puntuación (top 5 %) y por votos
conf_media <- do.call(rbind, lapply(c("consenso", "consenso_2_votos"), function(m) {
  s <- corridas[corridas$tasa == 0.02 & corridas$metodo == m, ]
  data.frame(metodo = m, VP = mean(s$tp), FP = mean(s$fp), FN = mean(s$fn), VN = mean(s$tn))
}))
conf_media[, -1] <- round(conf_media[, -1], 1)
print(conf_media)

mejor_metodo_pr <- function(t) { s <- resumen_val[resumen_val$tasa == t & resumen_val$metodo %in% METODOS, ]; s$metodo[which.max(s$pr_auc)] }
pr_de <- function(t, m) resumen_val$pr_auc[resumen_val$tasa == t & resumen_val$metodo == m]
f1_de <- function(t, m) resumen_val$f1_5pct[resumen_val$tasa == t & resumen_val$metodo == m]
rec_tipo <- function(m, tp_) resumen_tipo$exhaustividad[resumen_tipo$tasa == 0.02 & resumen_tipo$metodo == m & resumen_tipo$tipo == tp_]
mejor_por_tipo <- sapply(c("A_global", "B_contextual", "C_colectiva"), function(tp_) {
  s <- resumen_tipo[resumen_tipo$tasa == 0.02 & resumen_tipo$tipo == tp_ & resumen_tipo$metodo %in% METODOS, ]
  paste0(s$metodo[which.max(s$exhaustividad)], " (", s$exhaustividad[which.max(s$exhaustividad)], ")")
})
print(mejor_por_tipo)

# -----------------------------------------------------------------------------
# 6. Regresión logística sobre las etiquetas del consenso (pseudo-etiquetas)
# -----------------------------------------------------------------------------
# AVISO: la etiqueta sale de las mismas variables que se usan para explicarla (circularidad).
# Sirve para ver QUÉ variables caracterizan a las filas marcadas, no para medir la calidad de la detección.
# No se usó el paquete caret (no está instalado en este entorno): se usa glm() de base R y validación cruzada manual.
y_pseudo <- as.integer(n_votos >= 2)
dfm <- data.frame(y = y_pseudo, pago_log = log1p(datos$pago), megas_log = log1p(datos$megas), dias_int = datos$dias_int, dias_redes = datos$dias_redes,
                  sapply(bin_alias, function(v) as.integer(datos[[v]] == "Si")))
set.seed(SEMILLA)
pliegue <- sample(rep(1:5, length.out = n))
pred_cv <- numeric(n)
for (k in 1:5) {
  ajuste_k <- suppressWarnings(stats::glm(y ~ ., data = dfm[pliegue != k, ], family = stats::binomial()))
  pred_cv[pliegue == k] <- stats::predict(ajuste_k, newdata = dfm[pliegue == k, ], type = "response")
}
auc_cv <- auc_roc(pred_cv, y_pseudo)
ajuste_glm <- suppressWarnings(stats::glm(y ~ ., data = dfm, family = stats::binomial()))
cf <- summary(ajuste_glm)$coefficients
tabla_glm <- data.frame(variable = rownames(cf), coeficiente = round(cf[, 1], 3), razon_de_momios = round(exp(cf[, 1]), 3),
                        p_valor = signif(cf[, 4], 3), row.names = NULL, stringsAsFactors = FALSE)
tabla_glm <- tabla_glm[order(tabla_glm$p_valor), ]
print(tabla_glm); message("AUC con validación cruzada (5 pliegues) de la regresión sobre pseudo-etiquetas: ", round(auc_cv, 3))

# -----------------------------------------------------------------------------
# 7. Figuras
# -----------------------------------------------------------------------------
# 7.1 Distribución de votos
g_votos <- ggplot2::ggplot(tabla_votos, ggplot2::aes(x = factor(n_votos), y = n_filas, fill = n_votos >= VOTOS_ALTA)) +
  ggplot2::geom_col() +
  ggplot2::geom_text(ggplot2::aes(label = sprintf("%d (%.1f %%)", n_filas, pct_filas)), vjust = -0.3, size = 3.2) +
  ggplot2::scale_fill_manual(values = c("FALSE" = COLOR_NORMAL, "TRUE" = COLOR_ANOMALIA), guide = "none") +
  ggplot2::scale_y_continuous(expand = ggplot2::expansion(mult = c(0, 0.12))) +
  ggplot2::labs(title = "Cuántos criterios marcan cada fila", subtitle = sprintf("Rojo: %d o más votos (confianza alta).", VOTOS_ALTA),
                x = "Número de criterios que marcan la fila (de 7)", y = "Filas") + tema_proyecto()
guardar_figura(g_votos, "v08_distribucion_votos.png", ancho = 8, alto = 5)

# 7.2 Acuerdo entre criterios
g_ac <- ggplot2::ggplot(acuerdo, ggplot2::aes(x = criterio_a, y = criterio_b, fill = jaccard)) +
  ggplot2::geom_tile(color = "white") + ggplot2::geom_text(ggplot2::aes(label = sprintf("%.2f", jaccard)), size = 3) +
  ggplot2::scale_fill_gradient(low = "white", high = COLOR_NORMAL, limits = c(0, 1), name = "Jaccard") +
  ggplot2::labs(title = "Acuerdo entre criterios (índice de Jaccard)", subtitle = "Valores bajos: cada método encuentra filas distintas.", x = NULL, y = NULL) +
  tema_proyecto() + ggplot2::theme(axis.text.x = ggplot2::element_text(angle = 30, hjust = 1))
guardar_figura(g_ac, "v08_acuerdo_criterios.png", ancho = 8, alto = 6)

# 7.3 PR-AUC por método y tasa de inyección
dat_pr <- resumen_val[resumen_val$metodo %in% c(METODOS, "consenso"), ]
dat_pr$metodo_nombre <- factor(NOMBRES_METODOS[dat_pr$metodo], levels = NOMBRES_METODOS)
dat_pr$tasa_txt <- factor(sprintf("%g %% inyectado", 100 * dat_pr$tasa), levels = sprintf("%g %% inyectado", 100 * TASAS_INYECCION))
g_pr <- ggplot2::ggplot(dat_pr, ggplot2::aes(x = metodo_nombre, y = pr_auc, fill = metodo == "consenso")) +
  ggplot2::geom_col() +
  ggplot2::geom_errorbar(ggplot2::aes(ymin = pmax(pr_auc - pr_auc_sd, 0), ymax = pr_auc + pr_auc_sd), width = 0.3) +
  ggplot2::facet_wrap(~ tasa_txt) +
  ggplot2::scale_fill_manual(values = c("FALSE" = COLOR_NORMAL, "TRUE" = COLOR_ANOMALIA), guide = "none") +
  ggplot2::labs(title = "Qué tan bien encuentra cada método las anomalías inyectadas (PR-AUC)",
                subtitle = sprintf("Media y desviación de %d repeticiones. Con más anomalías inyectadas, la PR-AUC base sube.", N_REPETICIONES),
                x = NULL, y = "PR-AUC (área bajo precisión-exhaustividad)") +
  tema_proyecto() + ggplot2::theme(axis.text.x = ggplot2::element_text(angle = 40, hjust = 1))
guardar_figura(g_pr, "v08_validacion_pr_auc.png", ancho = 10, alto = 6)

# 7.4 Exhaustividad por tipo de anomalía inyectada (tasa 2 %)
dat_t <- resumen_tipo[resumen_tipo$tasa == 0.02 & resumen_tipo$metodo %in% c(METODOS, "consenso", "consenso_2_votos"), ]
etiq_t <- c(NOMBRES_METODOS, consenso_2_votos = "Consenso (2 votos)")
dat_t$metodo_nombre <- factor(etiq_t[dat_t$metodo], levels = etiq_t)
dat_t$tipo_nombre <- c(A_global = "A. Global (pago y megas altos)", B_contextual = "B. Contextual (pago bajo, megas altos)", C_colectiva = "C. Colectiva (perfil Si/No raro)")[dat_t$tipo]
g_t <- ggplot2::ggplot(dat_t, ggplot2::aes(x = metodo_nombre, y = exhaustividad, fill = metodo_nombre)) +
  ggplot2::geom_col(show.legend = FALSE) +
  ggplot2::geom_text(ggplot2::aes(label = sprintf("%.2f", exhaustividad)), vjust = -0.3, size = 3) +
  ggplot2::facet_wrap(~ tipo_nombre, ncol = 1) +
  ggplot2::scale_fill_manual(values = c(rep(COLOR_NORMAL, 6), COLOR_ANOMALIA, "#ff9896")) +
  ggplot2::scale_y_continuous(limits = c(0, 1.1), expand = ggplot2::expansion(mult = c(0, 0))) +
  ggplot2::labs(title = "Qué fracción de cada tipo de anomalía encuentra cada método",
                subtitle = "Se marca el 5 % superior de cada puntuación. Inyección del 2 %, promedio de las repeticiones.",
                x = NULL, y = "Exhaustividad") +
  tema_proyecto() + ggplot2::theme(axis.text.x = ggplot2::element_text(angle = 30, hjust = 1))
guardar_figura(g_t, "v08_exhaustividad_por_tipo.png", ancho = 9, alto = 9)

# 7.5 Matriz de confusión del consenso (tasa 2 %, media de las repeticiones)
conf_l <- do.call(rbind, lapply(seq_len(nrow(conf_media)), function(i) {
  data.frame(metodo = if (conf_media$metodo[i] == "consenso") "Consenso por puntuación (top 5 %)" else "Consenso por votos (2 o más)",
             real = rep(c("Anomalía inyectada", "Fila real"), each = 2), predicho = rep(c("Marcada", "No marcada"), 2),
             n = c(conf_media$VP[i], conf_media$FN[i], conf_media$FP[i], conf_media$VN[i]))
}))
g_cf <- ggplot2::ggplot(conf_l, ggplot2::aes(x = predicho, y = real, fill = log10(n + 1))) +
  ggplot2::geom_tile(color = "white") + ggplot2::geom_text(ggplot2::aes(label = sprintf("%.1f", n)), size = 4.5) +
  ggplot2::facet_wrap(~ metodo) + ggplot2::scale_fill_gradient(low = "white", high = COLOR_NORMAL, guide = "none") +
  ggplot2::labs(title = "Matriz de confusión del consenso (inyección del 2 %, media de las repeticiones)",
                subtitle = "Las 'filas reales' pueden incluir anomalías verdaderas, así que los falsos positivos se sobrestiman.", x = NULL, y = NULL) +
  tema_proyecto()
guardar_figura(g_cf, "v08_matriz_confusion.png", ancho = 9, alto = 4.5)

# -----------------------------------------------------------------------------
# 8. Tablas y archivo de consenso
# -----------------------------------------------------------------------------
guardar_tabla <- function(tabla, nombre) readr::write_csv(tabla, file.path(RUTAS$tablas, nombre))
readr::write_csv(consenso, file.path(dirname(RUTAS$tablas), "anomalias_consenso.csv"))
guardar_tabla(tabla_niveles,     "v08_niveles_de_confianza.csv")
guardar_tabla(tabla_votos,       "v08_distribucion_votos.csv")
guardar_tabla(votos_por_metodo,  "v08_filas_por_criterio.csv")
guardar_tabla(acuerdo,           "v08_acuerdo_jaccard.csv")
guardar_tabla(cruce_score_votos, "v08_puntuacion_vs_votos.csv")
guardar_tabla(orden_top,         "v08_casos_mas_extremos.csv")
guardar_tabla(verificacion,      "v08_verificacion_reproduccion.csv")
guardar_tabla(corridas,          "v08_validacion_corridas.csv")
guardar_tabla(resumen_val,       "v08_validacion_resumen.csv")
guardar_tabla(resumen_tipo,      "v08_validacion_por_tipo.csv")
guardar_tabla(conf_media,        "v08_matriz_confusion_media.csv")
guardar_tabla(tabla_glm,         "v08_regresion_pseudoetiquetas.csv")

# -----------------------------------------------------------------------------
# 9. Registro en la bitácora
# -----------------------------------------------------------------------------
nv_ <- function(k) tabla_niveles$n_filas[tabla_niveles$nivel == k]
message("\nConsenso: ", nv_("alta"), " filas de confianza alta | ", nv_("media"), " media | ", nv_("baja"), " baja | ", nv_("ninguna"), " ninguna")

if (!version_registrada("v08")) {
  registrar_version(
    version  = "v08",
    titulo   = "Consenso entre métodos y validación",
    script   = "scripts/v08_consenso_validacion.R",
    objetivo = "Combinar los métodos de v03 a v07 en una puntuación de consenso y un nivel de confianza por votos, validarlos inyectando anomalías sintéticas de tres tipos, y describir con una regresión logística qué caracteriza a las filas marcadas.",
    cambios  = c(
      "Añadido: scripts/v08_consenso_validacion.R (consenso, validación con 3 tasas x 5 repeticiones, regresión sobre pseudo-etiquetas, 5 figuras, 12 tablas)",
      "Modificado: R/utils_metodos.R, con puntuaciones_metodos(), auc_roc(), auc_pr(), metricas_corte() e inyectar_anomalias()",
      "Añadido: outputs/anomalias_consenso.csv, con las puntuaciones, los 7 votos, el nivel de confianza y los métodos que marcan cada fila (5 032 filas)"
    ),
    decisiones = c(
      "Ninguna fila se elimina: solo se marca.",
      "Puntuación de consenso = promedio de los percentiles de 6 métodos (univariado, Mahalanobis, GMM, LOF, contextual, colectiva). La coherencia entra solo como voto, no como puntuación continua. Se usa el promedio de percentiles porque las puntuaciones originales tienen escalas distintas.",
      "El univariado se resume aquí como el máximo |z| de las 4 variables estandarizadas, porque v03 solo produjo marcas, no una puntuación continua; los votos sí usan las marcas recomendadas de v03.",
      sprintf("Nivel de confianza por votos de 7 criterios: alta con %d o más, media con 2, baja con 1, ninguna con 0.", VOTOS_ALTA),
      "Las puntuaciones de la validación se calculan con la misma función que usa el consenso real; se comprobó que reproduce las de v04 a v07 (diferencia máxima por debajo de 1e-4, que es el redondeo guardado).",
      "Validación: se añaden filas sintéticas (no se modifican las reales) de 3 tipos repartidos por igual: A global (pago y megas muy altos), B contextual (pago bajo con megas altos) y C colectiva (8 a 10 actividades Si/No en Si). Tasas de 1, 2 y 5 % con 5 repeticiones.",
      "En la validación cada método marca su 5 % superior (presupuesto de alertas fijo). El consenso por votos usa 2 o más métodos de 6 en su 5 % superior.",
      "No se usó caret (no instalado): la regresión sobre pseudo-etiquetas usa glm() de base R con validación cruzada manual de 5 pliegues."
    ),
    parametros = list(semilla = SEMILLA, tasas_inyeccion = TASAS_INYECCION, repeticiones = N_REPETICIONES, semillas = SEMILLAS,
                      presupuesto_alertas = PCT_ALERTA, votos_alta = VOTOS_ALTA, G_gmm = 3, minPts_lof = 30),
    resultados = list(
      confianza_alta = nv_("alta"), confianza_media = nv_("media"), confianza_baja = nv_("baja"), confianza_ninguna = nv_("ninguna"),
      filas_con_algun_voto = sum(n_votos >= 1), jaccard_medio_entre_criterios = round(mean(acuerdo_sin_diag), 3),
      spearman_puntuacion_votos = round(spearman_score_votos, 3),
      top5_puntuacion_con_3_o_mas_votos = cruce_score_votos$n_filas[2],
      pr_auc_consenso_2pct = pr_de(0.02, "consenso"), pr_auc_mejor_individual_2pct = max(sapply(METODOS, function(m) pr_de(0.02, m))),
      mejor_metodo_individual_2pct = mejor_metodo_pr(0.02),
      f1_consenso_2pct = f1_de(0.02, "consenso"), f1_consenso_2_votos_2pct = f1_de(0.02, "consenso_2_votos"),
      exhaustividad_consenso_A = rec_tipo("consenso", "A_global"), exhaustividad_consenso_B = rec_tipo("consenso", "B_contextual"),
      exhaustividad_consenso_C = rec_tipo("consenso", "C_colectiva"),
      mejor_metodo_tipo_A = mejor_por_tipo[["A_global"]], mejor_metodo_tipo_B = mejor_por_tipo[["B_contextual"]], mejor_metodo_tipo_C = mejor_por_tipo[["C_colectiva"]],
      auc_cv_regresion_pseudoetiquetas = round(auc_cv, 3)
    ),
    problemas = c(
      "No hay etiquetas reales de anomalías: toda la validación es sintética o por consenso, y mide qué tan bien se encuentran anomalías que yo mismo diseñé, no anomalías reales.",
      "Las filas reales pueden contener anomalías verdaderas, que en la validación cuentan como falsos positivos: la precisión medida es un mínimo, no el valor real.",
      "Los tres tipos de anomalía sintética son una elección propia; con otros diseños los resultados por método cambiarían.",
      "La regresión logística sobre las pseudo-etiquetas es circular (la etiqueta sale de las mismas variables): describe a las filas marcadas, no valida la detección.",
      sprintf("El univariado de la validación (máximo |z|) no es idéntico al criterio de v03 usado en los votos reales; los votos reales usan las marcas recomendadas de v03."),
      "La validación se hizo con G = 3 y minPts = 30 fijos (los valores elegidos en v05 y v06) y sin recalcular DBSCAN ni las reglas de coherencia.",
      sprintf("LOF con distancia de Gower rinde casi como el azar en la validación sintética (PR-AUC al 2 %%: %.3f; exhaustividad en el 5 %% superior: A %.2f, B %.2f, C %.2f). Se revisó que no es un error de inyección: las filas inyectadas sí quedan por encima de la mediana de LOF, pero Gower reparte el peso entre 14 variables (las 4 numéricas pesan poco) y las filas reales más raras ya tienen LOF más alto que las inyectadas. Esto indica que LOF-Gower detecta otro tipo de rareza (la de v06), no que sea inútil.",
              pr_de(0.02, "lof"), rec_tipo("lof", "A_global"), rec_tipo("lof", "B_contextual"), rec_tipo("lof", "C_colectiva")),
      "Cada método se especializa en un tipo: el univariado y Mahalanobis encuentran las globales (A), el contextual y GMM las contextuales (B) y solo la regla colectiva encuentra parte de las colectivas (C). El consenso por promedio diluye a los especialistas; el de 2 votos conserva mejor su exhaustividad."
    ),
    siguiente = "v09: dashboard Shiny con pestañas (resumen, datos, univariados, multivariado, GMM, LOF, contextuales, consenso, validación, bitácora, metodología)."
  )
} else {
  message("La versión v08 ya estaba registrada: se omite el registro (los resultados sí se recalcularon).")
}
````

---

## v09 — Dashboard interactivo (Shiny)
- Fecha y hora: 2026-11-22 17:16 (America/La_Paz)
- Script: bitacora/versiones/v09_20261122_dashboard.R  (md5: 5f3bdb06cdba3f523c2c8e191a47ea4c)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Reunir en un dashboard interactivo los resultados de v01 a v08: calidad de datos, cada método de detección, el consenso, la validación y la bitácora con el script de cada versión.
- Cambios respecto a v08 (líneas añadidas: 124, eliminadas: 318):
  - Añadido: dashboard/app.R (aplicación Shiny con 11 pestañas) y dashboard/datos/dashboard.rds (datos y tablas precalculados)
  - Añadido: R/utils_dashboard.R (preparar_datos_dashboard, copiar_figuras_dashboard, sincronizar_bitacora_dashboard)
  - Añadido: scripts/v09_dashboard.R (prepara el dashboard, lo prueba y lo registra) y ejecutar_dashboard.R (lanzador)
  - Añadido: bitacora/versiones/v09_app_dashboard.R (copia inmutable de app.R, con md5 en los parámetros)
- Decisiones y justificación:
  - El dashboard no recalcula modelos: lee resultados ya guardados. Solo cambian umbrales, filtros y variables sobre esas tablas, y por eso abre rápido.
  - La carpeta dashboard/ es autosuficiente (datos, figuras y bitácora dentro), así se puede copiar o publicar sin el resto del proyecto.
  - Pestañas: Resumen, Datos, Univariados, Mahalanobis, Mezclas gaussianas, LOF, Contextuales y colectivas, Consenso, Validación, Bitácora y Metodología.
  - Controles interactivos solo donde cambian algo útil: umbral de LOF, percentil de GMM, umbral del residuo contextual y votos mínimos y criterios del consenso (con descarga en CSV).
  - La pestaña Bitácora muestra la ficha de cada versión, comprueba el md5 del script y permite descargar el script, bitacora.csv y BITACORA.md.
  - Se usa bslib y plotly en lugar de shinydashboard: es más actual y se instala con apt/CRAN sin dependencias raras.
  - Se probó con una prueba automática de todas las salidas y, aparte, con capturas de cada pestaña en un navegador sin pantalla.
- Parámetros:
  - semilla: 123
  - paquetes: shiny, bslib, plotly, DT, commonmark
  - app_md5: eef047eef7826ad1fe41d9664f16d7a3
  - pestanas: 11
  - lineas_app: 644
- Resultados clave:
  - pestanas: 11
  - filas_datos: 5032
  - columnas_datos: 143
  - tablas_resumen: 64
  - figuras_copiadas: 38
  - tamano_rds_mb: 0.3
  - salidas_probadas: 53
  - casos_limite_probados: 7
  - fallos_en_prueba: 0
  - version_shiny: 1.8.0
  - version_bslib: 0.6.1
  - version_plotly: 4.10.4
- Problemas encontrados y solución:
  - Tablas dentro de tarjetas: al principio se cortaban o se superponían con la nota inferior; se corrigió con fillContainer = FALSE en las tablas y fill = FALSE en las filas de tarjetas.
  - Escala de color de LOF: la paleta 'YlOrRd' de plotly salía invertida; se definió la escala a mano (amarillo claro a rojo oscuro).
  - Texto de las barras de PR-AUC tapaba las barras de error; se quitaron las etiquetas y el valor aparece al pasar el cursor.
  - La prueba automática comprueba que las salidas se calculan sin error, no que cada gráfico sea correcto: el aspecto se revisó con capturas, no con un usuario real.
  - No probé el dashboard en el navegador de tu computadora ni en Windows; las capturas se hicieron en Linux con Chrome sin pantalla.
  - La pestaña Contextuales y colectivas añade un pequeño desplazamiento aleatorio solo para dibujar (días de internet vs redes); los datos no cambian.
- Próximo paso: v10: informe.Rmd (Word/HTML, APA 7, 10 secciones CRISP-DM), README y 00_ejecutar_todo.R final.
- Código completo de esta versión:

````r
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
````

---

## v10 — Informe final, README y ejecución completa
- Fecha y hora: 2026-11-22 17:33 (America/La_Paz)
- Script: bitacora/versiones/v10_20261122_informe.R  (md5: 055afb589c256eb218aaa873c31813fe)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Cerrar el proyecto con un informe en Word y HTML (estructura CRISP-DM de 10 secciones y formato APA 7), un README y un script que ejecute todo en orden y verifique la bitácora.
- Cambios respecto a v09 (líneas añadidas: 103, eliminadas: 119):
  - Añadido: informe/informe.Rmd (informe de 10 secciones; todas las cifras se leen de outputs/tablas/ y de la bitácora) y informe/plantilla_apa.docx (estilos tipo APA 7)
  - Añadido: informe/informe_anomalias.docx e informe/informe_anomalias.html (generados por este script)
  - Añadido: README.md (guía de uso, estructura, versiones, cómo leer el resultado y límites)
  - Modificado: scripts/00_ejecutar_todo.R (se detiene indicando qué script falló, mide tiempos y permite omitir versiones con SALTAR)
  - Añadido: scripts/v10_informe.R y bitacora/versiones/v10_informe.Rmd y v10_ejecutar_todo.R (copias inmutables, con md5 en los parámetros)
- Decisiones y justificación:
  - Las cifras del informe no se escriben a mano: se leen de las tablas y de la bitácora, así que el informe se actualiza al volver a ejecutar el proyecto.
  - Estructura de 10 secciones: resumen ejecutivo con portada, introducción, marco teórico, datos, metodología, desarrollo, resultados, discusión, conclusiones y recomendaciones, y bibliografía con anexos (control de versiones, estructura, reproducción, entorno y glosario).
  - Formato tipo APA 7 en Word: Times New Roman 12, interlineado 1,5 (APA pide doble; se usó 1,5 por la cantidad de tablas), tablas y figuras numeradas con título en cursiva y nota debajo, referencias con sangría francesa.
  - El informe se genera en Word (para entregar) y en HTML (para leer en pantalla). El índice de Word es un campo que se actualiza al abrir el archivo.
  - Los campos de materia y docente de la portada quedan como [Completar: ...] en los parámetros del informe, porque no se conocen.
  - El script detiene el registro si el informe tiene errores de R o código en línea sin evaluar.
  - Las referencias se escribieron de memoria y deben verificarse (autores, años, páginas y DOI) antes de entregar el informe.
- Parámetros:
  - semilla: 123
  - informe_rmd_md5: 05a3b80bb7964cf458f8d73bb955a59b
  - readme_md5: d2477ffe610c4c681e3439f319c15d09
  - ejecutar_todo_md5: 8142b1841d000454b1f54eab1f854858
  - formatos: docx, html
  - lineas_rmd: 550
- Resultados clave:
  - palabras_word_aprox: 5042
  - figuras_en_word: 10
  - tablas_en_word: 10
  - tamano_docx_mb: 0.91
  - tamano_html_mb: 3.43
  - errores_r_en_informe: 0
  - codigo_sin_evaluar: 0
  - version_rmarkdown: 2.25
  - version_pandoc: 3.1.3
- Problemas encontrados y solución:
  - Los encabezados de las tablas de Word se partían en dos líneas (por ejemplo «Versi» y «ón»); se fijaron los anchos de columna desde R y se usó --columns=20 en pandoc.
  - Pandoc pone el índice antes de la portada; se insertó el índice como campo de Word en la página 2. Word pide actualizar los campos al abrir el archivo.
  - La revisión visual se hizo convirtiendo el Word a PDF con LibreOffice, no abriéndolo en Word; el aspecto en Word puede variar un poco.
  - Las referencias bibliográficas están escritas de memoria: hay que comprobarlas.
  - La referencia del apunte de clase y los campos de materia y docente están como [Completar: ...] porque se desconocen.
  - Las 10 secciones siguen la estructura pedida; la sección «comprensión del negocio» de CRISP-DM se cubre en la introducción, no como fase con script propio.
- Próximo paso: Proyecto completo. Pendiente de quien lo entrega: completar materia y docente, verificar las referencias, confirmar el significado de 55 en megas y revisar las filas de confianza alta.
- Código completo de esta versión:

````r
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
````

---

## v11 — Informe final con la estructura pedida, curvas ROC/PR y código en anexo
- Fecha y hora: 2026-11-22 18:19 (America/La_Paz)
- Script: bitacora/versiones/v11_20261122_informe_final.R  (md5: 1172479846ad1a64122e64400f1f980d)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Entregar un único documento Word con la estructura de secciones pedida (portada, índice, resumen ejecutivo, ..., referencias y anexos), con los gráficos del proyecto en la sección que corresponde, curvas ROC y de precisión-exhaustividad, análisis de falsos positivos y negativos, y todo el código del proyecto en el anexo.
- Cambios respecto a v10 (líneas añadidas: 265, eliminadas: 79):
  - Añadido: informe/informe_final.Rmd (52 secciones en el orden pedido; cifras leídas de outputs/tablas/ y de la bitácora) e informe/informe_final.docx y .html (generados por este script)
  - Añadido: informe/crear_plantilla_final.py y plantilla_final.docx (estilos APA 7, estilo de código monoespaciado y número de página)
  - Añadido: curvas ROC y de precisión-exhaustividad (outputs/figuras/v11_curva_roc.png, v11_curva_pr.png), v11_fp_fn_presupuesto.png y las tablas outputs/tablas/v11_*.csv (AUC, falsos positivos/negativos por presupuesto, por tipo y frente a los votos de las filas reales)
  - Añadido: Anexo F del informe con el código completo (R/, scripts/, dashboard/app.R, ejecutar_dashboard.R y la plantilla)
  - Sin cambios: informe/informe.Rmd, informe_anomalias.docx/.html (v10) y scripts/00_ejecutar_todo.R, para que las copias inmutables de la v10 sigan coincidiendo
- Decisiones y justificación:
  - Las curvas se calculan con las mismas semillas (123 a 127) y la misma inyección de la v08 (tasa de 2 %); el script comprueba que la ROC-AUC y la PR-AUC reproducen las de la v08 (diferencia máxima inferior a 1e-6) antes de continuar.
  - Las curvas de cada método son el promedio de 5 repeticiones (ROC: promedio vertical sobre una grilla de tasa de falsos positivos; PR: precisión interpolada sobre una grilla de exhaustividad).
  - Para saber cuántos falsos positivos son anomalías reales se cruzó cada fila real marcada en la validación con su nivel de confianza (votos) en los datos reales; es una aproximación, porque los votos se calcularon sin las filas sintéticas.
  - Las secciones que no aplican se dicen sin rodeos: series temporales (no hay fecha), variable objetivo (no existe), entrenamiento (métodos no supervisados, sin partición), y los métodos de aprendizaje automático se limitan a regresión robusta, mezclas gaussianas y regresión logística sobre las etiquetas del consenso.
  - Las propuestas de implementación y el trabajo futuro se presentan como propuestas, no como trabajo hecho.
  - No se modificó 00_ejecutar_todo.R (la v10 comprueba su huella md5), así que este script se ejecuta aparte; requiere v01 a v10 ya ejecutadas.
  - El código se copia al informe leyendo los archivos del proyecto al generarlo; el informe no reproduce su propio .Rmd.
  - Los campos de materia, docente y fuente de los datos quedan como [Completar: ...] porque no se conocen.
- Parámetros:
  - semilla: 123
  - tasa_curvas: 0.02
  - repeticiones: 5
  - semillas: 123, 124, 125, 126, 127
  - presupuestos: 0.01, 0.02, 0.03, 0.05, 0.07, 0.1, 0.15, 0.2
  - informe_rmd_md5: 3e607c1c4a291201d5bcb4cb2080b7d9
  - plantilla_py_md5: 7d8abad5cb527b498841d330f63c8487
  - readme_md5: ccd503eb4cf0b7a29ca428fb5a1dcf2c
- Resultados clave:
  - secciones_pedidas_presentes: 52
  - secciones_pedidas: 52
  - palabras_word_sin_codigo: 11104
  - figuras_en_word: 36
  - tablas_en_word: 25
  - lineas_codigo_anexo: 5147
  - tamano_docx_mb: 3.29
  - tamano_html_mb: 7.06
  - roc_auc_consenso: 0.854
  - roc_auc_mahalanobis: 0.826
  - pr_auc_mahalanobis: 0.263
  - pr_auc_consenso: 0.231
  - fp_consenso_5pct: 203.4
  - fn_consenso_5pct: 47.4
  - pct_fp_mahalanobis_con_confianza_alta: 54.8
  - errores_r_en_informe: 0
  - version_rmarkdown: 2.25
  - version_pandoc: 3.1.3
- Problemas encontrados y solución:
  - El índice de Word es un campo: hay que abrirlo en Word y elegir «Actualizar campo» (Word lo pide al abrir) para que aparezca con sus páginas.
  - La revisión visual se hizo convirtiendo el Word a PDF con LibreOffice, no abriéndolo en Word; el aspecto en Word puede variar un poco.
  - Las referencias bibliográficas están escritas de memoria: hay que verificarlas (autores, años, páginas y DOI).
  - Materia, docente, fuente de los datos y antecedentes locales están como [Completar: ...] porque se desconocen.
  - Las curvas ROC y PR miden la capacidad de encontrar anomalías sintéticas diseñadas por el autor, no anomalías reales.
  - La precisión medida es un mínimo: parte de los falsos positivos son filas reales raras (por ejemplo, 55 % de los de Mahalanobis tienen confianza alta en los datos reales).
  - El documento tiene unas 130 páginas, de las cuales casi 80 son el código del Anexo F.
  - 00_ejecutar_todo.R no incluye la v11 (para no romper las copias inmutables de la v10): se ejecuta con scripts/v11_informe_final.R.
- Próximo paso: Proyecto completo. Pendiente de quien lo entrega: completar materia, docente y fuente de los datos, verificar las referencias, actualizar el índice en Word y confirmar el significado de 55 en megas.
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v11_informe_final.R
# v11 — Informe final en Word con la estructura pedida, curvas ROC/PR, análisis de
#       falsos positivos y negativos, y todo el código en el Anexo
# =============================================================================
# Qué hace:
#   1. CALCULA lo que faltaba para el informe (no cambia ningún resultado anterior):
#        - curvas ROC y de precisión-exhaustividad de cada método (2 % de anomalías
#          sintéticas, 5 repeticiones con las mismas semillas que la v08);
#        - análisis de falsos positivos y falsos negativos (por presupuesto de alertas,
#          por tipo de anomalía y frente a los votos de las filas reales).
#      Comprueba que reproduce las cifras de la v08 antes de seguir.
#   2. GENERA informe/informe_final.docx y .html desde informe/informe_final.Rmd
#      (estructura de 50 secciones pedida, gráficos del proyecto en su sección y el código
#      completo en el Anexo).
#   3. COMPRUEBA el informe, REGISTRA la versión v11 en la bitácora y vuelve a generar
#      el informe para que incluya la propia v11.
# Requiere v01 a v10 ya ejecutadas. NINGUNA fila se elimina.
# =============================================================================

source(here::here("R", "00_config.R"),        encoding = "UTF-8")
source(here::here("R", "utils_metodos.R"),    encoding = "UTF-8")
source(here::here("R", "utils_graficos.R"),   encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),   encoding = "UTF-8")
source(here::here("R", "utils_dashboard.R"),  encoding = "UTF-8")
cargar_paquetes(c("mclust", "dbscan", "cluster"))
stopifnot(requireNamespace("MASS", quietly = TRUE))
for (p in c("rmarkdown", "knitr")) {
  if (!requireNamespace(p, quietly = TRUE)) stop("Falta el paquete '", p, "'. Instálalo con install.packages(\"", p, "\").")
}
if (!rmarkdown::pandoc_available()) stop("No se encontró pandoc. RStudio lo incluye.")

# ---- Parámetros (los mismos que la v08, para reproducir sus cifras) ----------
TASA_ROC        <- 0.02                       # tasa de anomalías inyectadas que se muestra en las curvas
N_REPETICIONES  <- 5
SEMILLAS        <- SEMILLA + seq_len(N_REPETICIONES) - 1   # 123, ..., 127
PCT_ALERTA      <- 0.05                       # presupuesto de alertas de la v08
PRESUPUESTOS    <- c(0.01, 0.02, 0.03, 0.05, 0.07, 0.10, 0.15, 0.20)
METODOS         <- c("uni", "mv", "gmm", "lof", "ctx", "col")
TODOS           <- c(METODOS, "consenso")
NOMBRES_METODOS <- c(uni = "Univariado (máx. |z|)", mv = "Mahalanobis", gmm = "GMM", lof = "LOF (Gower)",
                     ctx = "Contextual (residuo)", col = "Colectiva (perfil Si/No)", consenso = "Consenso (promedio)")
TIPOS           <- c("A_global", "B_contextual", "C_colectiva")
leer_tabla <- function(f) as.data.frame(readr::read_csv(file.path(RUTAS$tablas, f), show_col_types = FALSE))
guardar_tabla <- function(tabla, nombre) readr::write_csv(tabla, file.path(RUTAS$tablas, nombre))

# -----------------------------------------------------------------------------
# 1. Curvas ROC y PR, y falsos positivos / negativos
# -----------------------------------------------------------------------------
# Curva ROC y PR de una puntuación: se evalúa en cada valor distinto de la puntuación
# (los empates se tratan juntos, como hace auc_roc()).
curvas_una <- function(score, y) {
  o <- order(score, decreasing = TRUE); s <- score[o]; yy <- y[o]
  fin <- which(!duplicated(s, fromLast = TRUE))               # último elemento de cada grupo de empates
  tp <- cumsum(yy)[fin]; fp <- cumsum(1 - yy)[fin]
  list(fpr = c(0, fp / sum(y == 0)), tpr = c(0, tp / sum(y == 1)),
       recall = c(0, tp / sum(y == 1)), precision = c(1, tp / (tp + fp)))
}
GRILLA <- seq(0, 1, by = 0.005)
roc_en_grilla <- function(cv) stats::approx(cv$fpr, cv$tpr, xout = GRILLA, ties = max, rule = 2)$y
pr_en_grilla <- function(cv) {                                # precisión interpolada: máximo de precisión con exhaustividad >= r
  pi <- rev(cummax(rev(cv$precision)))
  stats::approx(cv$recall, pi, xout = GRILLA, ties = max, rule = 2, f = 1, method = "constant")$y
}

datos <- readRDS(file.path(RUTAS$processed, "datos_preparados.rds"))
cons  <- as.data.frame(readr::read_csv(here::here("outputs", "anomalias_consenso.csv"), show_col_types = FALSE))
cons  <- cons[match(as.character(datos$id_boleta), as.character(cons$id_boleta)), ]    # mismo orden que los datos (el archivo viene ordenado por rango)
stopifnot(!anyNA(cons$n_votos), all(as.character(cons$id_boleta) == as.character(datos$id_boleta)))
n <- nrow(datos)

roc_g <- pr_g <- list(); auc_rep <- list(); presup <- list(); tipo_fn <- list(); fp_votos <- list()
for (rep in seq_len(N_REPETICIONES)) {
  inj <- inyectar_anomalias(datos, TASA_ROC, semilla = SEMILLAS[rep])
  p <- puntuaciones_metodos(inj$datos); p$consenso <- rowMeans(p[METODOS])
  y <- inj$y; k <- sum(y == 1)
  for (m in TODOS) {
    cv <- curvas_una(p[[m]], y)
    roc_g[[length(roc_g) + 1]] <- data.frame(metodo = m, repeticion = rep, fpr = GRILLA, tpr = roc_en_grilla(cv))
    pr_g[[length(pr_g) + 1]]   <- data.frame(metodo = m, repeticion = rep, recall = GRILLA, precision = pr_en_grilla(cv))
    auc_rep[[length(auc_rep) + 1]] <- data.frame(metodo = m, repeticion = rep, roc_auc = auc_roc(p[[m]], y),
                                                 pr_auc = auc_pr(p[[m]], y), prevalencia = k / length(y))
    for (pc in PRESUPUESTOS) {
      mc <- metricas_corte(p[[m]], y, pc)
      presup[[length(presup) + 1]] <- data.frame(metodo = m, repeticion = rep, presupuesto = pc, t(mc), row.names = NULL)
    }
    flag <- p[[m]] > stats::quantile(p[[m]], 1 - PCT_ALERTA, type = 7)
    for (tp_ in TIPOS)
      tipo_fn[[length(tipo_fn) + 1]] <- data.frame(metodo = m, repeticion = rep, tipo = tp_, inyectadas = sum(inj$tipo == tp_),
                                                   encontradas = sum(flag & inj$tipo == tp_), perdidas = sum(!flag & inj$tipo == tp_))
    # Falsos positivos: filas REALES marcadas. Como las sintéticas se añaden al final, la fila i (<= n) es la fila i real.
    fp_idx <- which(flag & y == 0)
    votos_fp <- cons$n_votos[fp_idx]
    fp_votos[[length(fp_votos) + 1]] <- data.frame(metodo = m, repeticion = rep, fp = length(fp_idx),
                                                   fp_alta = sum(votos_fp >= 3), fp_media = sum(votos_fp == 2),
                                                   fp_baja = sum(votos_fp == 1), fp_ninguna = sum(votos_fp == 0))
  }
  message(sprintf("v11: repetición %d de %d lista", rep, N_REPETICIONES))
}
auc_rep <- do.call(rbind, auc_rep); presup <- do.call(rbind, presup)
tipo_fn <- do.call(rbind, tipo_fn); fp_votos <- do.call(rbind, fp_votos)

# ---- Comprobación: se reproducen las cifras de la v08 -------------------------
v08 <- leer_tabla("v08_validacion_corridas.csv")
v08 <- v08[abs(v08$tasa - TASA_ROC) < 1e-9 & v08$metodo %in% TODOS, ]
cmp <- merge(auc_rep, v08[, c("metodo", "repeticion", "roc_auc", "pr_auc")], by = c("metodo", "repeticion"), suffixes = c("", "_v08"))
stopifnot(nrow(cmp) == length(TODOS) * N_REPETICIONES,
          max(abs(cmp$roc_auc - cmp$roc_auc_v08)) < 1e-6, max(abs(cmp$pr_auc - cmp$pr_auc_v08)) < 1e-6)
message("Comprobado: ROC-AUC y PR-AUC coinciden con la v08 (diferencia máxima ",
        signif(max(abs(cmp$roc_auc - cmp$roc_auc_v08), abs(cmp$pr_auc - cmp$pr_auc_v08)), 2), ").")

# ---- Tablas ------------------------------------------------------------------
media_sd <- function(x) c(media = mean(x), sd = stats::sd(x))
t_auc <- do.call(rbind, lapply(TODOS, function(m) {
  s <- auc_rep[auc_rep$metodo == m, ]
  data.frame(metodo = m, roc_auc = mean(s$roc_auc), roc_auc_sd = stats::sd(s$roc_auc),
             pr_auc = mean(s$pr_auc), pr_auc_sd = stats::sd(s$pr_auc), prevalencia = mean(s$prevalencia))
}))
t_auc <- t_auc[order(-t_auc$pr_auc), ]
guardar_tabla(t_auc, "v11_curvas_auc.csv")

curva_roc <- stats::aggregate(tpr ~ metodo + fpr, data = do.call(rbind, roc_g), FUN = mean)
curva_pr  <- stats::aggregate(precision ~ metodo + recall, data = do.call(rbind, pr_g), FUN = mean)
guardar_tabla(curva_roc, "v11_curva_roc_datos.csv"); guardar_tabla(curva_pr, "v11_curva_pr_datos.csv")

presup_med <- stats::aggregate(cbind(tp, fp, fn, tn, precision, exhaustividad, f1) ~ metodo + presupuesto, data = presup,
                               FUN = mean, na.action = stats::na.pass)
presup_med$tasa_fp <- presup_med$fp / (presup_med$fp + presup_med$tn)      # falsos positivos / filas reales
presup_med$tasa_fn <- presup_med$fn / (presup_med$tp + presup_med$fn)      # falsos negativos / anomalías inyectadas
guardar_tabla(presup_med, "v11_fpfn_por_presupuesto.csv")

fpfn5 <- presup_med[abs(presup_med$presupuesto - PCT_ALERTA) < 1e-9, ]
fpfn5 <- fpfn5[match(TODOS, fpfn5$metodo), ]
guardar_tabla(fpfn5, "v11_fpfn_5pct.csv")

fn_tipo <- stats::aggregate(cbind(inyectadas, encontradas, perdidas) ~ metodo + tipo, data = tipo_fn, FUN = mean)
guardar_tabla(fn_tipo, "v11_falsos_negativos_por_tipo.csv")

fp_med <- stats::aggregate(cbind(fp, fp_alta, fp_media, fp_baja, fp_ninguna) ~ metodo, data = fp_votos, FUN = mean)
fp_med <- fp_med[match(TODOS, fp_med$metodo), ]
fp_med$pct_alta  <- 100 * fp_med$fp_alta / fp_med$fp
fp_med$pct_media <- 100 * fp_med$fp_media / fp_med$fp
fp_med$pct_resto <- 100 * (fp_med$fp_baja + fp_med$fp_ninguna) / fp_med$fp
fp_med$pct_alta_base <- 100 * mean(cons$n_votos >= 3)                       # porcentaje de filas reales con confianza alta
fp_med$pct_media_base <- 100 * mean(cons$n_votos == 2)
guardar_tabla(fp_med, "v11_falsos_positivos_vs_votos.csv")

# ---- Figuras -----------------------------------------------------------------
PALETA <- c(uni = "#E69F00", mv = "#0072B2", gmm = "#009E73", lof = "#CC79A7", ctx = "#56B4E9", col = "#8C564B", consenso = "#000000")
TIPO_LINEA <- c(uni = "solid", mv = "solid", gmm = "solid", lof = "solid", ctx = "solid", col = "solid", consenso = "dashed")
etq <- function(df) { df$metodo <- factor(df$metodo, levels = TODOS, labels = unname(NOMBRES_METODOS[TODOS])); df }
col_n <- stats::setNames(unname(PALETA[TODOS]), unname(NOMBRES_METODOS[TODOS]))
lt_n  <- stats::setNames(unname(TIPO_LINEA[TODOS]), unname(NOMBRES_METODOS[TODOS]))
prev <- mean(auc_rep$prevalencia)

g_roc <- ggplot2::ggplot(etq(curva_roc), ggplot2::aes(fpr, tpr, color = metodo, linetype = metodo)) +
  ggplot2::geom_abline(slope = 1, intercept = 0, color = "grey60", linetype = "dotted") +
  ggplot2::geom_line(linewidth = 0.9) +
  ggplot2::scale_color_manual(values = col_n) + ggplot2::scale_linetype_manual(values = lt_n) +
  ggplot2::scale_x_continuous(labels = scales::percent_format(accuracy = 1)) + ggplot2::scale_y_continuous(labels = scales::percent_format(accuracy = 1)) +
  ggplot2::coord_equal() +
  ggplot2::labs(title = "Curva ROC por método", subtitle = "2 % de anomalías sintéticas; media de 5 repeticiones",
                x = "Tasa de falsos positivos (filas reales marcadas)", y = "Tasa de verdaderos positivos (anomalías encontradas)", color = NULL, linetype = NULL) +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_roc, "v11_curva_roc.png", 7.5, 7)

g_pr <- ggplot2::ggplot(etq(curva_pr), ggplot2::aes(recall, precision, color = metodo, linetype = metodo)) +
  ggplot2::geom_hline(yintercept = prev, color = "grey60", linetype = "dotted") +
  ggplot2::geom_line(linewidth = 0.9) +
  ggplot2::scale_color_manual(values = col_n) + ggplot2::scale_linetype_manual(values = lt_n) +
  ggplot2::scale_x_continuous(labels = scales::percent_format(accuracy = 1)) + ggplot2::scale_y_continuous(labels = scales::percent_format(accuracy = 1), limits = c(0, 1)) +
  ggplot2::labs(title = "Curva de precisión-exhaustividad por método", subtitle = "2 % de anomalías sintéticas; la línea punteada es el azar (2 %)",
                x = "Exhaustividad (anomalías encontradas)", y = "Precisión (marcadas que son anomalías)", color = NULL, linetype = NULL) +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_pr, "v11_curva_pr.png", 8, 6)

pp <- rbind(data.frame(presup_med[c("metodo", "presupuesto")], valor = presup_med$tasa_fn, medida = "Falsos negativos: anomalías no encontradas"),
            data.frame(presup_med[c("metodo", "presupuesto")], valor = presup_med$precision, medida = "Precisión: marcadas que sí son anomalías"))
g_pp <- ggplot2::ggplot(etq(pp), ggplot2::aes(presupuesto, valor, color = metodo, linetype = metodo)) +
  ggplot2::geom_line(linewidth = 0.9) + ggplot2::geom_point(size = 1.4) +
  ggplot2::facet_wrap(~ medida, nrow = 1) +
  ggplot2::scale_color_manual(values = col_n) + ggplot2::scale_linetype_manual(values = lt_n) +
  ggplot2::scale_x_continuous(labels = scales::percent_format(accuracy = 1)) + ggplot2::scale_y_continuous(labels = scales::percent_format(accuracy = 1), limits = c(0, 1)) +
  ggplot2::labs(title = "Falsos negativos y precisión según el presupuesto de alertas",
                subtitle = "Porcentaje de filas que cada método marca (2 % de anomalías sintéticas)",
                x = "Presupuesto de alertas (% de filas marcadas)", y = NULL, color = NULL, linetype = NULL) +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_pp, "v11_fp_fn_presupuesto.png", 10, 5.2)

message("Curvas y análisis de falsos positivos/negativos guardados.")

# -----------------------------------------------------------------------------
# 2. Generar el informe final en Word y en HTML
# -----------------------------------------------------------------------------
RUTA_INFORME <- here::here("informe")
RMD          <- file.path(RUTA_INFORME, "informe_final.Rmd")
PLANTILLA    <- file.path(RUTA_INFORME, "plantilla_final.docx")
PY_PLANTILLA <- file.path(RUTA_INFORME, "crear_plantilla_final.py")
stopifnot(file.exists(RMD), file.exists(PLANTILLA), file.exists(PY_PLANTILLA))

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
message("Informe generado: ", paste(basename(archivos), collapse = " y "))

# -----------------------------------------------------------------------------
# 3. Comprobaciones del informe
# -----------------------------------------------------------------------------
leer_xml <- function(ruta) {
  d <- tempfile("docx_"); dir.create(d); utils::unzip(ruta, exdir = d)
  paste(readLines(file.path(d, "word", "document.xml"), warn = FALSE, encoding = "UTF-8"), collapse = "")
}
xml_word <- leer_xml(archivos[1])
txt_word <- gsub("<[^>]+>", " ", xml_word)
html_raw <- paste(readLines(archivos[2], warn = FALSE, encoding = "UTF-8"), collapse = " ")
txt_html <- gsub("<[^>]+>", " ", html_raw)
buscar <- function(txt, patron) lengths(regmatches(txt, gregexpr(patron, txt, perl = TRUE)))

# 3.1 Errores de R, código sin evaluar y NA en el texto (se excluye el Anexo F, que es código)
cuerpo_word <- sub("Anexo F\\. Código fuente completo.*$", "", txt_word)
problemas_informe <- c(
  errores_r_word     = buscar(cuerpo_word, "## Error|Error in |Error:"),
  errores_r_html     = buscar(sub("Anexo F\\. Código fuente completo.*$", "", txt_html), "## Error|Error in |Error:"),
  codigo_sin_evaluar = buscar(cuerpo_word, "`r "),
  valores_NA_texto   = buscar(cuerpo_word, "\\bNaN\\b|\\bNA %")
)
print(problemas_informe)
if (any(problemas_informe > 0)) stop("El informe contiene errores, código sin evaluar o NA/NaN en el texto; no se registra v11.")

# 3.2 La estructura pedida está completa y en el mismo orden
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
encabezados <- trimws(gsub("^[0-9.]+\\s*", "", trimws(gsub("<[^>]+>", " ", encabezados))))
encabezados <- gsub("\\s+", " ", encabezados)
pos <- vapply(ESTRUCTURA, function(h) { i <- which(encabezados == h); if (length(i)) i[1] else NA_integer_ }, integer(1))
faltan <- ESTRUCTURA[is.na(pos)]
fuera_de_orden <- !anyNA(pos) && is.unsorted(pos)
message("Estructura pedida: ", sum(!is.na(pos)), " de ", length(ESTRUCTURA), " secciones presentes",
        if (length(faltan)) paste0("; faltan: ", paste(faltan, collapse = ", ")), if (fuera_de_orden) "; ¡fuera de orden!")
if (length(faltan) || fuera_de_orden) stop("La estructura del informe no coincide con la pedida; no se registra v11.")
if (!grepl("Portada|UNIVERSIDAD MAYOR DE SAN ANDR", txt_word) || !grepl("Índice", txt_word)) stop("Faltan la portada o el índice.")

# 3.3 El anexo reproduce todo el código del proyecto
archivos_codigo <- c(list.files(here::here("R"), pattern = "\\.R$", full.names = TRUE), list.files(here::here("scripts"), pattern = "\\.R$", full.names = TRUE),
                     here::here("dashboard", "app.R"), here::here("ejecutar_dashboard.R"), PY_PLANTILLA)
n_lineas_esperadas <- sum(vapply(archivos_codigo, function(f) length(readLines(f, warn = FALSE, encoding = "UTF-8")), integer(1)))
m <- regmatches(txt_html, regexpr("reproduce [0-9.]+ líneas de código", txt_html))
n_lineas_anexo <- as.integer(gsub("\\.", "", sub("reproduce ([0-9.]+) líneas.*", "\\1", m)))
message("Código en el Anexo F: ", n_lineas_anexo, " líneas (esperadas: ", n_lineas_esperadas, ")")
stopifnot(length(n_lineas_anexo) == 1, n_lineas_anexo == n_lineas_esperadas)

n_palabras <- length(strsplit(gsub("\\s+", " ", cuerpo_word), " ", fixed = TRUE)[[1]])
n_figuras  <- lengths(regmatches(xml_word, gregexpr("<w:drawing>", xml_word)))
n_tablas   <- lengths(regmatches(xml_word, gregexpr("<w:tbl>", xml_word)))
tam_docx_mb <- round(file.size(archivos[1]) / 1e6, 2); tam_html_mb <- round(file.size(archivos[2]) / 1e6, 2)
message("Word: ", n_palabras, " palabras (sin el anexo de código), ", n_figuras, " figuras, ", n_tablas, " tablas, ", tam_docx_mb, " MB.")

# -----------------------------------------------------------------------------
# 4. Copias inmutables y registro en la bitácora
# -----------------------------------------------------------------------------
copiar_inmutable <- function(origen, destino_nombre) {
  destino <- file.path(RUTAS$versiones, destino_nombre)
  if (!file.exists(destino)) { file.copy(origen, destino, overwrite = FALSE); Sys.chmod(destino, mode = "0444") }
  stopifnot(identical(unname(tools::md5sum(destino)), unname(tools::md5sum(origen))))
}
copiar_inmutable(RMD, "v11_informe_final.Rmd")
copiar_inmutable(PY_PLANTILLA, "v11_crear_plantilla_final.py")
md5_rmd <- unname(tools::md5sum(RMD)); md5_py <- unname(tools::md5sum(PY_PLANTILLA))
md5_readme <- unname(tools::md5sum(here::here("README.md")))

if (!version_registrada("v11")) {
  registrar_version(
    version  = "v11",
    titulo   = "Informe final con la estructura pedida, curvas ROC/PR y código en anexo",
    script   = "scripts/v11_informe_final.R",
    objetivo = "Entregar un único documento Word con la estructura de secciones pedida (portada, índice, resumen ejecutivo, ..., referencias y anexos), con los gráficos del proyecto en la sección que corresponde, curvas ROC y de precisión-exhaustividad, análisis de falsos positivos y negativos, y todo el código del proyecto en el anexo.",
    cambios  = c(
      "Añadido: informe/informe_final.Rmd (52 secciones en el orden pedido; cifras leídas de outputs/tablas/ y de la bitácora) e informe/informe_final.docx y .html (generados por este script)",
      "Añadido: informe/crear_plantilla_final.py y plantilla_final.docx (estilos APA 7, estilo de código monoespaciado y número de página)",
      "Añadido: curvas ROC y de precisión-exhaustividad (outputs/figuras/v11_curva_roc.png, v11_curva_pr.png), v11_fp_fn_presupuesto.png y las tablas outputs/tablas/v11_*.csv (AUC, falsos positivos/negativos por presupuesto, por tipo y frente a los votos de las filas reales)",
      "Añadido: Anexo F del informe con el código completo (R/, scripts/, dashboard/app.R, ejecutar_dashboard.R y la plantilla)",
      "Sin cambios: informe/informe.Rmd, informe_anomalias.docx/.html (v10) y scripts/00_ejecutar_todo.R, para que las copias inmutables de la v10 sigan coincidiendo"
    ),
    decisiones = c(
      "Las curvas se calculan con las mismas semillas (123 a 127) y la misma inyección de la v08 (tasa de 2 %); el script comprueba que la ROC-AUC y la PR-AUC reproducen las de la v08 (diferencia máxima inferior a 1e-6) antes de continuar.",
      "Las curvas de cada método son el promedio de 5 repeticiones (ROC: promedio vertical sobre una grilla de tasa de falsos positivos; PR: precisión interpolada sobre una grilla de exhaustividad).",
      "Para saber cuántos falsos positivos son anomalías reales se cruzó cada fila real marcada en la validación con su nivel de confianza (votos) en los datos reales; es una aproximación, porque los votos se calcularon sin las filas sintéticas.",
      "Las secciones que no aplican se dicen sin rodeos: series temporales (no hay fecha), variable objetivo (no existe), entrenamiento (métodos no supervisados, sin partición), y los métodos de aprendizaje automático se limitan a regresión robusta, mezclas gaussianas y regresión logística sobre las etiquetas del consenso.",
      "Las propuestas de implementación y el trabajo futuro se presentan como propuestas, no como trabajo hecho.",
      "No se modificó 00_ejecutar_todo.R (la v10 comprueba su huella md5), así que este script se ejecuta aparte; requiere v01 a v10 ya ejecutadas.",
      "El código se copia al informe leyendo los archivos del proyecto al generarlo; el informe no reproduce su propio .Rmd.",
      "Los campos de materia, docente y fuente de los datos quedan como [Completar: ...] porque no se conocen."
    ),
    parametros = list(semilla = SEMILLA, tasa_curvas = TASA_ROC, repeticiones = N_REPETICIONES, semillas = paste(SEMILLAS, collapse = ", "),
                      presupuestos = paste(PRESUPUESTOS, collapse = ", "), informe_rmd_md5 = md5_rmd, plantilla_py_md5 = md5_py, readme_md5 = md5_readme),
    resultados = list(
      secciones_pedidas_presentes = sum(!is.na(pos)), secciones_pedidas = length(ESTRUCTURA),
      palabras_word_sin_codigo = n_palabras, figuras_en_word = n_figuras, tablas_en_word = n_tablas, lineas_codigo_anexo = n_lineas_anexo,
      tamano_docx_mb = tam_docx_mb, tamano_html_mb = tam_html_mb,
      roc_auc_consenso = round(t_auc$roc_auc[t_auc$metodo == "consenso"], 3), roc_auc_mahalanobis = round(t_auc$roc_auc[t_auc$metodo == "mv"], 3),
      pr_auc_mahalanobis = round(t_auc$pr_auc[t_auc$metodo == "mv"], 3), pr_auc_consenso = round(t_auc$pr_auc[t_auc$metodo == "consenso"], 3),
      fp_consenso_5pct = round(fpfn5$fp[fpfn5$metodo == "consenso"], 1), fn_consenso_5pct = round(fpfn5$fn[fpfn5$metodo == "consenso"], 1),
      pct_fp_mahalanobis_con_confianza_alta = round(fp_med$pct_alta[fp_med$metodo == "mv"], 1),
      errores_r_en_informe = unname(problemas_informe["errores_r_word"] + problemas_informe["errores_r_html"]),
      version_rmarkdown = as.character(packageVersion("rmarkdown")), version_pandoc = as.character(rmarkdown::pandoc_version())
    ),
    problemas = c(
      "El índice de Word es un campo: hay que abrirlo en Word y elegir «Actualizar campo» (Word lo pide al abrir) para que aparezca con sus páginas.",
      "La revisión visual se hizo convirtiendo el Word a PDF con LibreOffice, no abriéndolo en Word; el aspecto en Word puede variar un poco.",
      "Las referencias bibliográficas están escritas de memoria: hay que verificarlas (autores, años, páginas y DOI).",
      "Materia, docente, fuente de los datos y antecedentes locales están como [Completar: ...] porque se desconocen.",
      "Las curvas ROC y PR miden la capacidad de encontrar anomalías sintéticas diseñadas por el autor, no anomalías reales.",
      "La precisión medida es un mínimo: parte de los falsos positivos son filas reales raras (por ejemplo, 55 % de los de Mahalanobis tienen confianza alta en los datos reales).",
      "El documento tiene unas 130 páginas, de las cuales casi 80 son el código del Anexo F.",
      "00_ejecutar_todo.R no incluye la v11 (para no romper las copias inmutables de la v10): se ejecuta con scripts/v11_informe_final.R."
    ),
    siguiente = "Proyecto completo. Pendiente de quien lo entrega: completar materia, docente y fuente de los datos, verificar las referencias, actualizar el índice en Word y confirmar el significado de 55 en megas."
  )
} else {
  message("La versión v11 ya estaba registrada: se omite el registro (el informe sí se regeneró).")
}

# -----------------------------------------------------------------------------
# 5. Regenerar el informe con v11 incluida en la bitácora y actualizar el dashboard
# -----------------------------------------------------------------------------
invisible(generar_informe())
sincronizar_bitacora_dashboard()
invisible(verificar_bitacora())
message("Informe final: informe/informe_final.docx y .html. Bitácora sincronizada en el dashboard.")
````

---

## v11.1 — Corrección de v11: índice del Word con la lista de secciones escrita
- Fecha y hora: 2026-11-22 18:21 (America/La_Paz)
- Script: bitacora/versiones/v11.1_20261122_1_indice_estatico.R  (md5: 5a53fa4ae44711f8ae9e8e7c6f8dd21e)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Evitar que el índice del informe final salga vacío cuando el Word se abre en un visor que no actualiza campos.
- Cambios respecto a v11 (líneas añadidas: 64, eliminadas: 267):
  - Modificado: informe/informe_final.Rmd (el campo de índice ahora trae la lista de secciones, leída de los títulos del propio Rmd; se añadió v11.1 a la tabla de versiones y el script de esta versión al Anexo F)
  - Añadido: scripts/v11_1_indice_estatico.R y bitacora/versiones/v11.1_informe_final.Rmd (copia inmutable con md5 en los parámetros)
  - Regenerados: informe/informe_final.docx y .html
  - Sin cambios: v11 (su script y su .Rmd siguen guardados tal como se registraron)
- Decisiones y justificación:
  - La v11 no se modificó: corregir una versión registrada se hace con una versión nueva (v11.1).
  - El índice trae la lista de secciones sin números de página; el campo sigue marcado para actualizarse al abrir en Word, que lo reemplaza por el índice con páginas.
  - Las entradas se leen de los títulos del propio informe_final.Rmd, así no pueden quedar desfasadas respecto al documento.
- Parámetros:
  - semilla: 123
  - informe_rmd_md5: 63fd8377720f18dfbe814d490ff600e0
- Resultados clave:
  - entradas_indice: 57
  - secciones_pedidas_presentes: 52
  - figuras_en_word: 36
  - tablas_en_word: 25
  - lineas_codigo_anexo: 5277
  - tamano_docx_mb: 3.3
  - errores_r_en_informe: 0
- Problemas encontrados y solución:
  - El índice con números de página solo aparece al actualizar el campo en Word; el de respaldo no los trae.
  - 00_ejecutar_todo.R no incluye la v11 ni la v11.1 (para no romper las copias inmutables de la v10).
- Próximo paso: Proyecto completo. Pendiente de quien lo entrega: completar materia, docente y fuente de los datos, verificar las referencias y confirmar el significado de 55 en megas.
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v11_1_indice_estatico.R
# v11.1 — Corrección de la v11: índice del Word con la lista de secciones ya escrita
# =============================================================================
# Problema de la v11: el índice del Word es un campo que solo se llena al actualizarlo
# en Word; en cualquier otro visor (vista previa, celular, LibreOffice) salía vacío.
# Corrección: informe_final.Rmd ahora escribe dentro del campo la lista de secciones
# (leída de los propios títulos del Rmd, sin números de página). Word sigue
# actualizándolo al abrir, con páginas.
# La v11 no se toca (su .Rmd y su script quedan como estaban); esta versión guarda su
# propia copia de informe_final.Rmd.
# Qué hace: 1) regenera informe_final.docx/.html, 2) repite las comprobaciones de la v11
# (errores de R, estructura pedida, código completo en el Anexo F, índice con entradas),
# 3) registra la v11.1 y vuelve a generar el informe para que la incluya.
# Requiere v11 ya ejecutada.
# =============================================================================

source(here::here("R", "00_config.R"),       encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),  encoding = "UTF-8")
source(here::here("R", "utils_dashboard.R"), encoding = "UTF-8")
for (p in c("rmarkdown", "knitr")) if (!requireNamespace(p, quietly = TRUE)) stop("Falta el paquete '", p, "'.")
if (!rmarkdown::pandoc_available()) stop("No se encontró pandoc.")
stopifnot(version_registrada("v11"))

RUTA_INFORME <- here::here("informe")
RMD          <- file.path(RUTA_INFORME, "informe_final.Rmd")
stopifnot(file.exists(RMD))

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
quitar_anexo <- function(x) sub("Anexo F\\. Código fuente completo.*$", "", x)
problemas_informe <- c(errores_r_word = buscar(quitar_anexo(txt_word), "## Error|Error in |Error:"),
                       errores_r_html = buscar(quitar_anexo(txt_html), "## Error|Error in |Error:"),
                       codigo_sin_evaluar = buscar(quitar_anexo(txt_word), "`r "),
                       valores_NA_texto = buscar(quitar_anexo(txt_word), "\\bNaN\\b|\\bNA %"))
print(problemas_informe)
if (any(problemas_informe > 0)) stop("El informe tiene errores; no se registra v11.1.")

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

archivos_codigo <- c(list.files(here::here("R"), pattern = "\\.R$", full.names = TRUE), list.files(here::here("scripts"), pattern = "\\.R$", full.names = TRUE),
                     here::here("dashboard", "app.R"), here::here("ejecutar_dashboard.R"), file.path(RUTA_INFORME, "crear_plantilla_final.py"))
n_lineas_esperadas <- sum(vapply(archivos_codigo, function(f) length(readLines(f, warn = FALSE, encoding = "UTF-8")), integer(1)))
m <- regmatches(txt_html, regexpr("reproduce [0-9.]+ líneas de código", txt_html))
n_lineas_anexo <- as.integer(gsub("\\.", "", sub("reproduce ([0-9.]+) líneas.*", "\\1", m)))
stopifnot(length(n_lineas_anexo) == 1, n_lineas_anexo == n_lineas_esperadas)

# El índice ya trae la lista de secciones: se cuentan las entradas escritas dentro del campo TOC
campo <- regmatches(xml_word, regexpr("TOC \\\\o.*?fldCharType=\"end\"", xml_word))
n_entradas_indice <- lengths(regmatches(campo, gregexpr("<w:p>", campo)))
message("Entradas escritas en el índice: ", n_entradas_indice, "; código en el Anexo F: ", n_lineas_anexo, " líneas")
stopifnot(length(campo) == 1, n_entradas_indice >= length(ESTRUCTURA) - 1, grepl("Resumen ejecutivo", campo), grepl("Anexo F", campo))

n_figuras <- lengths(regmatches(xml_word, gregexpr("<w:drawing>", xml_word)))
n_tablas  <- lengths(regmatches(xml_word, gregexpr("<w:tbl>", xml_word)))
tam_docx_mb <- round(file.size(archivos[1]) / 1e6, 2)

# ---- Copia inmutable y registro ----------------------------------------------
destino <- file.path(RUTAS$versiones, "v11.1_informe_final.Rmd")
if (!file.exists(destino)) { file.copy(RMD, destino, overwrite = FALSE); Sys.chmod(destino, mode = "0444") }
stopifnot(identical(unname(tools::md5sum(destino)), unname(tools::md5sum(RMD))))

if (!version_registrada("v11.1")) {
  registrar_version(
    version  = "v11.1",
    titulo   = "Corrección de v11: índice del Word con la lista de secciones escrita",
    script   = "scripts/v11_1_indice_estatico.R",
    objetivo = "Evitar que el índice del informe final salga vacío cuando el Word se abre en un visor que no actualiza campos.",
    cambios  = c(
      "Modificado: informe/informe_final.Rmd (el campo de índice ahora trae la lista de secciones, leída de los títulos del propio Rmd; se añadió v11.1 a la tabla de versiones y el script de esta versión al Anexo F)",
      "Añadido: scripts/v11_1_indice_estatico.R y bitacora/versiones/v11.1_informe_final.Rmd (copia inmutable con md5 en los parámetros)",
      "Regenerados: informe/informe_final.docx y .html",
      "Sin cambios: v11 (su script y su .Rmd siguen guardados tal como se registraron)"
    ),
    decisiones = c(
      "La v11 no se modificó: corregir una versión registrada se hace con una versión nueva (v11.1).",
      "El índice trae la lista de secciones sin números de página; el campo sigue marcado para actualizarse al abrir en Word, que lo reemplaza por el índice con páginas.",
      "Las entradas se leen de los títulos del propio informe_final.Rmd, así no pueden quedar desfasadas respecto al documento."
    ),
    parametros = list(semilla = SEMILLA, informe_rmd_md5 = unname(tools::md5sum(RMD))),
    resultados = list(entradas_indice = n_entradas_indice, secciones_pedidas_presentes = sum(!is.na(pos)), figuras_en_word = n_figuras,
                      tablas_en_word = n_tablas, lineas_codigo_anexo = n_lineas_anexo, tamano_docx_mb = tam_docx_mb,
                      errores_r_en_informe = unname(problemas_informe["errores_r_word"] + problemas_informe["errores_r_html"])),
    problemas = c(
      "El índice con números de página solo aparece al actualizar el campo en Word; el de respaldo no los trae.",
      "00_ejecutar_todo.R no incluye la v11 ni la v11.1 (para no romper las copias inmutables de la v10)."
    ),
    siguiente = "Proyecto completo. Pendiente de quien lo entrega: completar materia, docente y fuente de los datos, verificar las referencias y confirmar el significado de 55 en megas."
  )
} else message("La versión v11.1 ya estaba registrada: se omite el registro.")

invisible(generar_informe())
sincronizar_bitacora_dashboard()
invisible(verificar_bitacora())
message("Informe final regenerado: informe/informe_final.docx y .html.")
````

---

## v11.2 — Capturas de pantalla del dashboard en el informe final
- Fecha y hora: 2026-11-22 19:05 (America/La_Paz)
- Script: bitacora/versiones/v11.2_20261122_2_dashboard_informe.R  (md5: 44f92b2de4c9474ada80cbb9101964b8)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Mostrar en el informe final el dashboard del proyecto con capturas de seis de sus pestañas, en la sección de resultados.
- Cambios respecto a v11.1 (líneas añadidas: 56, eliminadas: 36):
  - Añadido: scripts/v11_2_capturas_dashboard.py (Playwright) y las capturas outputs/figuras/v11_2_dashboard_*.png (resumen, mahalanobis, contextuales, consenso, validacion, bitacora)
  - Modificado: informe/informe_final.Rmd (nueva subsección «Dashboard interactivo» dentro de Resultados, con 6 figuras; los dos scripts nuevos se añadieron al Anexo F)
  - Añadido: scripts/v11_2_dashboard_informe.R y bitacora/versiones/v11.2_informe_final.Rmd (copia inmutable con md5 en los parámetros)
  - Regenerados: informe/informe_final.docx y .html
  - Sin cambios: v11 y v11.1 (sus scripts y .Rmd siguen guardados tal como se registraron)
- Decisiones y justificación:
  - Las capturas se toman con la configuración inicial del dashboard (umbrales por defecto), para que coincidan con las cifras del informe.
  - Se capturan seis pestañas (Resumen, Mahalanobis, Contextuales y colectivas, Consenso, Validación y Bitácora); las demás se pueden explorar en el dashboard.
  - La v11 y la v11.1 no se modificaron: agregar capturas es un cambio nuevo, y se registra como versión nueva.
- Parámetros:
  - semilla: 123
  - informe_rmd_md5: 42584131c16afc015bf4ead25a5b3f7e
  - ventana: 1400x900
  - pestanas: resumen, mahalanobis, contextuales, consenso, validacion, bitacora
- Resultados clave:
  - capturas: 6
  - capturas_en_word: 6
  - figuras_en_word: 42
  - tablas_en_word: 25
  - lineas_codigo_anexo: 5450
  - tamano_docx_mb: 4.3
  - secciones_pedidas_presentes: 52
  - errores_r_en_informe: 0
- Problemas encontrados y solución:
  - Error detectado en la v11 y la v11.1: la comprobación de errores de R cortaba el texto en la primera aparición de «Anexo F» (que desde la v11.1 está en el índice), así que revisaba solo las 2 primeras páginas. Se corrigió aquí (se corta en la última aparición) y se volvió a revisar el informe completo.
  - Las capturas son imágenes fijas de la ventana inicial: no muestran el comportamiento interactivo (deslizadores, filtros, descargas).
  - Tomarlas de nuevo requiere python con playwright y Chrome (probado en Linux); en Windows hay que abrir el dashboard y capturar a mano.
  - Si el dashboard cambia, las capturas quedan desactualizadas hasta repetir el script con V11_2_CAPTURAR=si.
- Próximo paso: Proyecto completo. Pendiente de quien lo entrega: completar materia, docente y fuente de los datos, verificar las referencias y confirmar el significado de 55 en megas.
- Código completo de esta versión:

````r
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
````

---

## v11.3 — Anexo G del informe: repositorio de GitHub
- Fecha y hora: 2026-11-22 19:22 (America/La_Paz)
- Script: bitacora/versiones/v11.3_20261122_3_github_informe.R  (md5: 8ed0188529e7e8e47e821b8b8f942319)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Agregar al informe final un apartado de GitHub para que el código del proyecto se pueda obtener de un repositorio, con las instrucciones para descargarlo y para subirlo.
- Cambios respecto a v11.2 (líneas añadidas: 39, eliminadas: 53):
  - Modificado: informe/informe_final.Rmd (parámetro `repositorio`, nuevo Anexo G, referencias al repositorio en el resumen, la introducción de los anexos y las propuestas de implementación)
  - Añadido: .gitignore (excluye temporales de RStudio, .zip y cachés) y la sección «Subir el proyecto a GitHub» en README.md
  - Añadido: scripts/v11_3_github_informe.R y bitacora/versiones/v11.3_informe_final.Rmd (copia inmutable con md5 en los parámetros)
  - Regenerados: informe/informe_final.docx y .html
  - Sin cambios: v11, v11.1 y v11.2 (sus scripts y .Rmd siguen guardados tal como se registraron)
- Decisiones y justificación:
  - La dirección del repositorio queda como [Completar: ...] en el parámetro `repositorio`, porque no existe un repositorio ni hay una cuenta de GitHub vinculada a la sesión; no se inventa una dirección.
  - El anexo explica con comandos Git cómo crear y subir el repositorio, y advierte que GitHub pide un token de acceso personal o GitHub Desktop, no la contraseña de la cuenta.
  - Se advierte que el repositorio incluye data/raw/dataset_limpio.csv y que, al no documentarse el origen de los datos, hay que confirmar que se pueden publicar (o usar un repositorio privado).
  - Se mantiene la letra F para el código y se añade la G, para no cambiar las referencias al Anexo F ya usadas en el informe y en las comprobaciones.
- Parámetros:
  - semilla: 123
  - informe_rmd_md5: 4bc7f506d3d834a41005c14417846dd8
  - readme_md5: 7538ed0684a72b93cf3c7803fe6d4fa9
  - gitignore_md5: dc64df7eaba7ddaea799bbd242ff4365
- Resultados clave:
  - figuras_en_word: 42
  - tablas_en_word: 26
  - lineas_codigo_anexo: 5586
  - tamano_docx_mb: 4.31
  - secciones_pedidas_presentes: 52
  - direccion_repositorio_pendiente: TRUE
  - errores_r_en_informe: 0
- Problemas encontrados y solución:
  - No se creó el repositorio: la sesión no tiene una cuenta de GitHub vinculada. Hay que crearlo, subir el proyecto con los pasos del Anexo G y escribir su dirección en el parámetro `repositorio` de informe_final.Rmd (y volver a generar el informe).
  - Falta confirmar si el dataset se puede publicar.
  - Los comandos de Git del anexo no se probaron contra GitHub.
- Próximo paso: Proyecto completo. Pendiente de quien lo entrega: crear el repositorio y poner su dirección en el informe, completar materia, docente y fuente de los datos, y verificar las referencias.
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v11_3_github_informe.R
# v11.3 — Anexo G del informe con el repositorio de GitHub
# =============================================================================
# Qué hace: 1) regenera informe_final.docx/.html, que ahora trae el Anexo G (repositorio de GitHub: dirección,
#              cómo descargar el código, cómo subir el proyecto y qué revisar antes de publicarlo);
#           2) repite las comprobaciones de las versiones anteriores, registra la v11.3 y vuelve a generar el informe.
# Además se añadió .gitignore y una sección de GitHub en el README.
# La dirección real del repositorio no se conoce: queda como [Completar: ...] en el parámetro `repositorio` del
# encabezado de informe_final.Rmd (hay que escribirla y volver a generar el informe).
# La v11, v11.1 y v11.2 no se tocan: esta versión guarda su propia copia de informe_final.Rmd.
# Requiere v11, v11.1 y v11.2 ya ejecutadas.
# =============================================================================

source(here::here("R", "00_config.R"),       encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),  encoding = "UTF-8")
source(here::here("R", "utils_dashboard.R"), encoding = "UTF-8")
for (p in c("rmarkdown", "knitr")) if (!requireNamespace(p, quietly = TRUE)) stop("Falta el paquete '", p, "'.")
if (!rmarkdown::pandoc_available()) stop("No se encontró pandoc.")
stopifnot(version_registrada("v11"), version_registrada("v11.1"), version_registrada("v11.2"))

RUTA_INFORME <- here::here("informe")
RMD          <- file.path(RUTA_INFORME, "informe_final.Rmd")
stopifnot(file.exists(RMD))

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
if (any(problemas_informe > 0)) stop("El informe tiene errores; no se registra v11.3.")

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
stopifnot(grepl("Anexo G. Repositorio del código en GitHub", quitar_anexo(txt_word), fixed = TRUE) || grepl("Anexo G. Repositorio del código en GitHub", txt_word, fixed = TRUE),
          grepl("git clone", txt_word, fixed = TRUE), grepl("git push", txt_word, fixed = TRUE))
n_repo_pendiente <- lengths(regmatches(txt_word, gregexpr("Completar: URL del repositorio", txt_word)))
stopifnot(length(campo) == 1, n_entradas_indice >= length(ESTRUCTURA) - 1, grepl("Resumen ejecutivo", campo), grepl("Anexo F", campo))

n_figuras <- lengths(regmatches(xml_word, gregexpr("<w:drawing>", xml_word)))
n_tablas  <- lengths(regmatches(xml_word, gregexpr("<w:tbl>", xml_word)))
tam_docx_mb <- round(file.size(archivos[1]) / 1e6, 2)

# ---- Copia inmutable y registro ----------------------------------------------
destino <- file.path(RUTAS$versiones, "v11.3_informe_final.Rmd")
if (!file.exists(destino)) { file.copy(RMD, destino, overwrite = FALSE); Sys.chmod(destino, mode = "0444") }
stopifnot(identical(unname(tools::md5sum(destino)), unname(tools::md5sum(RMD))))

if (!version_registrada("v11.3")) {
  registrar_version(
    version  = "v11.3",
    titulo   = "Anexo G del informe: repositorio de GitHub",
    script   = "scripts/v11_3_github_informe.R",
    objetivo = "Agregar al informe final un apartado de GitHub para que el código del proyecto se pueda obtener de un repositorio, con las instrucciones para descargarlo y para subirlo.",
    cambios  = c(
      "Modificado: informe/informe_final.Rmd (parámetro `repositorio`, nuevo Anexo G, referencias al repositorio en el resumen, la introducción de los anexos y las propuestas de implementación)",
      "Añadido: .gitignore (excluye temporales de RStudio, .zip y cachés) y la sección «Subir el proyecto a GitHub» en README.md",
      "Añadido: scripts/v11_3_github_informe.R y bitacora/versiones/v11.3_informe_final.Rmd (copia inmutable con md5 en los parámetros)",
      "Regenerados: informe/informe_final.docx y .html",
      "Sin cambios: v11, v11.1 y v11.2 (sus scripts y .Rmd siguen guardados tal como se registraron)"
    ),
    decisiones = c(
      "La dirección del repositorio queda como [Completar: ...] en el parámetro `repositorio`, porque no existe un repositorio ni hay una cuenta de GitHub vinculada a la sesión; no se inventa una dirección.",
      "El anexo explica con comandos Git cómo crear y subir el repositorio, y advierte que GitHub pide un token de acceso personal o GitHub Desktop, no la contraseña de la cuenta.",
      "Se advierte que el repositorio incluye data/raw/dataset_limpio.csv y que, al no documentarse el origen de los datos, hay que confirmar que se pueden publicar (o usar un repositorio privado).",
      "Se mantiene la letra F para el código y se añade la G, para no cambiar las referencias al Anexo F ya usadas en el informe y en las comprobaciones."
    ),
    parametros = list(semilla = SEMILLA, informe_rmd_md5 = unname(tools::md5sum(RMD)), readme_md5 = unname(tools::md5sum(here::here("README.md"))),
                      gitignore_md5 = unname(tools::md5sum(here::here(".gitignore")))),
    resultados = list(figuras_en_word = n_figuras, tablas_en_word = n_tablas, lineas_codigo_anexo = n_lineas_anexo, tamano_docx_mb = tam_docx_mb,
                      secciones_pedidas_presentes = sum(!is.na(pos)), direccion_repositorio_pendiente = n_repo_pendiente > 0,
                      errores_r_en_informe = unname(problemas_informe["errores_r_word"] + problemas_informe["errores_r_html"])),
    problemas = c(
      "No se creó el repositorio: la sesión no tiene una cuenta de GitHub vinculada. Hay que crearlo, subir el proyecto con los pasos del Anexo G y escribir su dirección en el parámetro `repositorio` de informe_final.Rmd (y volver a generar el informe).",
      "Falta confirmar si el dataset se puede publicar.",
      "Los comandos de Git del anexo no se probaron contra GitHub."
    ),
    siguiente = "Proyecto completo. Pendiente de quien lo entrega: crear el repositorio y poner su dirección en el informe, completar materia, docente y fuente de los datos, y verificar las referencias."
  )
} else message("La versión v11.3 ya estaba registrada: se omite el registro.")

invisible(generar_informe())
sincronizar_bitacora_dashboard()
invisible(verificar_bitacora())
message("Informe final con Anexo G regenerado: informe/informe_final.docx y .html.")
````

---

## v11.4 — Compatibilidad con ggplot2 4.x, verificación de entorno y ejecución completa ordenada
- Fecha y hora: 2026-12-01 15:30 (America/La_Paz)
- Script: bitacora/versiones/v11.4_20261201_4_compatibilidad.R  (md5: 703affc2aa0413942520cffc54d00ac8)
- Entorno: R version 4.3.3 (2024-02-29)
- Objetivo: Evitar que el proyecto se detenga en otras instalaciones de R: la barra de color continua de ggplot2 4.0.4 (compilado para R 4.6.2) fallaba al dibujarse en R 4.6.1 y detenía v02; además se corrigió el orden de ejecución de las versiones y se agregó una verificación previa del entorno.
- Cambios respecto a v11.3 (líneas añadidas: 59, eliminadas: 37):
  - Modificado: R/utils_graficos.R (si la barra de color falla, se instala una leyenda por pasos equivalente en todos los mapas de calor; guardar_figura() reintenta sin leyenda y avisa si ggplot2 falla al dibujar)
  - Modificado: R/00_config.R (fija el repositorio de CRAN si no hay uno elegido, para que install.packages() no se detenga a preguntar)
  - Añadido: scripts/00_verificar_entorno.R (versión de R, paquetes, pandoc, plotly y una prueba de dibujo de 20 tipos de gráfico; escribe outputs/tablas/entorno_verificacion.csv)
  - Modificado: scripts/00_ejecutar_todo.R (revisa el entorno al empezar, ordena las versiones por número —antes v11_1 corría antes que v11—, omite solo los pasos que no se pueden ejecutar y omite v10–v11.3, ya completas, porque la v11.4 regenera el informe final)
  - Modificado: informe/informe_final.Rmd (nota de compatibilidad en el Anexo D, cómo reproducir, lista de scripts del Anexo F, fecha), README.md y .gitignore
  - Añadido: scripts/v11_4_compatibilidad.R y bitacora/versiones/v11.4_informe_final.Rmd (copia inmutable con md5 en los parámetros)
  - Regenerados: informe/informe_final.docx y .html
  - Sin cambios: los scripts v01–v11.3 y sus copias en la bitácora; los resultados de los cálculos
- Decisiones y justificación:
  - La compatibilidad vive en R/ y no en los scripts de cada versión, porque estos están registrados con su md5 y editarlos habría obligado a crear versiones nuevas sin necesidad.
  - Si la barra de color falla, se usa una leyenda por pasos (guide_coloursteps) solo para el dibujo; los valores, los cálculos y las tablas son los mismos. En una instalación sana no cambia nada.
  - Si una figura no se puede dibujar con leyenda, se guarda sin leyenda y se avisa, en lugar de detener todo el proyecto; si tampoco así se puede, se detiene con un mensaje que indica cómo diagnosticar.
  - 00_ejecutar_todo.R deja de repetir v10 y v11–v11.3: la v10 compara 00_ejecutar_todo.R con la copia que guardó (fallaría al mejorarlo), los .Rmd inmutables de v11–v11.3 ya no coinciden con el informe actual, y la v11.4 regenera el informe final con todo incluido.
- Parámetros:
  - semilla: 123
  - informe_rmd_md5: d30a3a82ff4d36b34484786f3b03bfd3
  - utils_graficos_md5: 37ad06ba37e9413f2f4e7c1e8bfb7083
  - verificar_entorno_md5: ca631c7cefc09d7eff762ae996ce7596
  - ejecutar_todo_md5: 4380e4f02e2654dc1e9ce72df2de7654
  - ggplot2: 3.4.4
  - r: 4.3.3
- Resultados clave:
  - figuras_en_word: 42
  - tablas_en_word: 26
  - lineas_codigo_anexo: 6010
  - tamano_docx_mb: 4.32
  - secciones_pedidas_presentes: 52
  - pruebas_de_dibujo: 21
  - barra_de_color: barra original
  - errores_r_en_informe: 0
- Problemas encontrados y solución:
  - El fallo original (ggplot2 4.0.4 sobre R 4.6.1) no se pudo reproducir en el entorno de desarrollo, que tiene ggplot2 3.4.4 y no puede instalar otra versión; se diagnosticó con las salidas del equipo donde ocurrió (todas las variantes de la barra fallaban salvo guide_coloursteps). La ruta alternativa se probó forzándola (options(anomalias.forzar_barra_pasos = TRUE)) en la ejecución completa.
  - La causa de fondo probable es un ggplot2 compilado para R 4.6.2 usado con R 4.6.1; la solución definitiva es actualizar R y reinstalar ggplot2, scales y S7.
  - Falta confirmar si el dataset se puede publicar, poner la dirección del repositorio y completar materia, docente y fuente de datos en el encabezado de informe_final.Rmd.
- Próximo paso: Proyecto completo. Pendiente de quien lo entrega: actualizar R/ggplot2 si quiere la barra de color original, crear el repositorio y poner su dirección en el informe, completar materia, docente y fuente de los datos, y verificar las referencias.
- Código completo de esta versión:

````r
# =============================================================================
# scripts/v11_4_compatibilidad.R
# v11.4 — Compatibilidad con ggplot2 4.x, verificación de entorno y ejecución completa ordenada
# =============================================================================
# Por qué existe: al ejecutar el proyecto en otra computadora (R 4.6.1 con ggplot2 4.0.4, compilado para R 4.6.2)
#   la barra de color continua no se podía dibujar y se detenía v02. Además, 00_ejecutar_todo.R ordenaba mal los
#   scripts v11.x (v11_1 antes que v11).
# Qué hace : 1) comprueba el entorno (scripts/00_verificar_entorno.R) y que la compatibilidad esté instalada;
#            2) regenera informe_final.docx/.html (con la nota de compatibilidad en el Anexo D y los scripts nuevos en el Anexo F);
#            3) repite las comprobaciones de las versiones anteriores, registra la v11.4 y vuelve a generar el informe.
# Cambios fuera de este script: R/utils_graficos.R (leyenda alternativa si la barra de color falla y plan B al guardar
#   figuras), R/00_config.R (repositorio CRAN por defecto), scripts/00_verificar_entorno.R (nuevo) y
#   scripts/00_ejecutar_todo.R (orden correcto, revisión de entorno, v11–v11.3 reemplazadas por esta versión).
# Los scripts v01–v11.3 NO se tocan: sus copias en la bitácora siguen con su md5.
# Requiere v11, v11.1, v11.2 y v11.3 ya registradas.
# =============================================================================

source(here::here("R", "00_config.R"),       encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),  encoding = "UTF-8")
source(here::here("R", "utils_dashboard.R"), encoding = "UTF-8")
for (p in c("rmarkdown", "knitr")) if (!requireNamespace(p, quietly = TRUE)) stop("Falta el paquete '", p, "'.")
if (!rmarkdown::pandoc_available()) stop("No se encontró pandoc.")
stopifnot(version_registrada("v11"), version_registrada("v11.1"), version_registrada("v11.2"), version_registrada("v11.3"))

# ---- 1. Entorno y compatibilidad ----------------------------------------------
entorno <- source(here::here("scripts", "00_verificar_entorno.R"), encoding = "UTF-8", local = new.env())$value
if (!isTRUE(entorno$ok)) stop("El entorno no pasó la verificación; no se registra v11.4.")
n_pruebas_dibujo <- sum(entorno$detalle$grupo == "dibujo")
modo_barra <- if (exists("guide_colourbar", envir = globalenv(), inherits = FALSE)) "alternativa por pasos" else "barra original"
txt_graficos <- paste(readLines(here::here("R", "utils_graficos.R"), warn = FALSE, encoding = "UTF-8"), collapse = "\n")
stopifnot(grepl(".activar_compat_barra_color", txt_graficos, fixed = TRUE), grepl("SIN leyenda", txt_graficos, fixed = TRUE))
orden_ok <- local({   # el ejecutor debe ordenar v11 antes que v11.1 (y todo antes que v11.4)
  e <- new.env(); txt <- readLines(here::here("scripts", "00_ejecutar_todo.R"), warn = FALSE, encoding = "UTF-8")
  any(grepl("orden_de", txt, fixed = TRUE)) && any(grepl("historicas", txt, fixed = TRUE))
})
stopifnot(orden_ok)

RUTA_INFORME <- here::here("informe")
RMD          <- file.path(RUTA_INFORME, "informe_final.Rmd")
stopifnot(file.exists(RMD))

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
if (any(problemas_informe > 0)) stop("El informe tiene errores; no se registra v11.4.")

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
stopifnot(grepl("Anexo G. Repositorio del código en GitHub", txt_word, fixed = TRUE), grepl("git clone", txt_word, fixed = TRUE),
          grepl("Compatibilidad entre instalaciones (v11.4)", txt_word, fixed = TRUE),
          grepl("00_verificar_entorno.R", txt_word, fixed = TRUE))
n_repo_pendiente <- lengths(regmatches(txt_word, gregexpr("Completar: URL del repositorio", txt_word)))
stopifnot(length(campo) == 1, n_entradas_indice >= length(ESTRUCTURA) - 1, grepl("Resumen ejecutivo", campo), grepl("Anexo F", campo))

n_figuras <- lengths(regmatches(xml_word, gregexpr("<w:drawing>", xml_word)))
n_tablas  <- lengths(regmatches(xml_word, gregexpr("<w:tbl>", xml_word)))
tam_docx_mb <- round(file.size(archivos[1]) / 1e6, 2)

# ---- Copia inmutable y registro ----------------------------------------------
destino <- file.path(RUTAS$versiones, "v11.4_informe_final.Rmd")
if (!file.exists(destino)) { file.copy(RMD, destino, overwrite = FALSE); Sys.chmod(destino, mode = "0444") }
stopifnot(identical(unname(tools::md5sum(destino)), unname(tools::md5sum(RMD))))

if (!version_registrada("v11.4")) {
  registrar_version(
    version  = "v11.4",
    titulo   = "Compatibilidad con ggplot2 4.x, verificación de entorno y ejecución completa ordenada",
    script   = "scripts/v11_4_compatibilidad.R",
    objetivo = "Evitar que el proyecto se detenga en otras instalaciones de R: la barra de color continua de ggplot2 4.0.4 (compilado para R 4.6.2) fallaba al dibujarse en R 4.6.1 y detenía v02; además se corrigió el orden de ejecución de las versiones y se agregó una verificación previa del entorno.",
    cambios  = c(
      "Modificado: R/utils_graficos.R (si la barra de color falla, se instala una leyenda por pasos equivalente en todos los mapas de calor; guardar_figura() reintenta sin leyenda y avisa si ggplot2 falla al dibujar)",
      "Modificado: R/00_config.R (fija el repositorio de CRAN si no hay uno elegido, para que install.packages() no se detenga a preguntar)",
      "Añadido: scripts/00_verificar_entorno.R (versión de R, paquetes, pandoc, plotly y una prueba de dibujo de 20 tipos de gráfico; escribe outputs/tablas/entorno_verificacion.csv)",
      "Modificado: scripts/00_ejecutar_todo.R (revisa el entorno al empezar, ordena las versiones por número —antes v11_1 corría antes que v11—, omite solo los pasos que no se pueden ejecutar y omite v10–v11.3, ya completas, porque la v11.4 regenera el informe final)",
      "Modificado: informe/informe_final.Rmd (nota de compatibilidad en el Anexo D, cómo reproducir, lista de scripts del Anexo F, fecha), README.md y .gitignore",
      "Añadido: scripts/v11_4_compatibilidad.R y bitacora/versiones/v11.4_informe_final.Rmd (copia inmutable con md5 en los parámetros)",
      "Regenerados: informe/informe_final.docx y .html",
      "Sin cambios: los scripts v01–v11.3 y sus copias en la bitácora; los resultados de los cálculos"
    ),
    decisiones = c(
      "La compatibilidad vive en R/ y no en los scripts de cada versión, porque estos están registrados con su md5 y editarlos habría obligado a crear versiones nuevas sin necesidad.",
      "Si la barra de color falla, se usa una leyenda por pasos (guide_coloursteps) solo para el dibujo; los valores, los cálculos y las tablas son los mismos. En una instalación sana no cambia nada.",
      "Si una figura no se puede dibujar con leyenda, se guarda sin leyenda y se avisa, en lugar de detener todo el proyecto; si tampoco así se puede, se detiene con un mensaje que indica cómo diagnosticar.",
      "00_ejecutar_todo.R deja de repetir v10 y v11–v11.3: la v10 compara 00_ejecutar_todo.R con la copia que guardó (fallaría al mejorarlo), los .Rmd inmutables de v11–v11.3 ya no coinciden con el informe actual, y la v11.4 regenera el informe final con todo incluido."
    ),
    parametros = list(semilla = SEMILLA, informe_rmd_md5 = unname(tools::md5sum(RMD)),
                      utils_graficos_md5 = unname(tools::md5sum(here::here("R", "utils_graficos.R"))),
                      verificar_entorno_md5 = unname(tools::md5sum(here::here("scripts", "00_verificar_entorno.R"))),
                      ejecutar_todo_md5 = unname(tools::md5sum(here::here("scripts", "00_ejecutar_todo.R"))),
                      ggplot2 = as.character(utils::packageVersion("ggplot2")), r = as.character(getRversion())),
    resultados = list(figuras_en_word = n_figuras, tablas_en_word = n_tablas, lineas_codigo_anexo = n_lineas_anexo, tamano_docx_mb = tam_docx_mb,
                      secciones_pedidas_presentes = sum(!is.na(pos)), pruebas_de_dibujo = n_pruebas_dibujo, barra_de_color = modo_barra,
                      errores_r_en_informe = unname(problemas_informe["errores_r_word"] + problemas_informe["errores_r_html"])),
    problemas = c(
      "El fallo original (ggplot2 4.0.4 sobre R 4.6.1) no se pudo reproducir en el entorno de desarrollo, que tiene ggplot2 3.4.4 y no puede instalar otra versión; se diagnosticó con las salidas del equipo donde ocurrió (todas las variantes de la barra fallaban salvo guide_coloursteps). La ruta alternativa se probó forzándola (options(anomalias.forzar_barra_pasos = TRUE)) en la ejecución completa.",
      "La causa de fondo probable es un ggplot2 compilado para R 4.6.2 usado con R 4.6.1; la solución definitiva es actualizar R y reinstalar ggplot2, scales y S7.",
      "Falta confirmar si el dataset se puede publicar, poner la dirección del repositorio y completar materia, docente y fuente de datos en el encabezado de informe_final.Rmd."
    ),
    siguiente = "Proyecto completo. Pendiente de quien lo entrega: actualizar R/ggplot2 si quiere la barra de color original, crear el repositorio y poner su dirección en el informe, completar materia, docente y fuente de los datos, y verificar las referencias."
  )
} else message("La versión v11.4 ya estaba registrada: se omite el registro.")

invisible(generar_informe())
sincronizar_bitacora_dashboard()
invisible(verificar_bitacora())
message("Informe final regenerado con la v11.4: informe/informe_final.docx y .html.")
````

---

