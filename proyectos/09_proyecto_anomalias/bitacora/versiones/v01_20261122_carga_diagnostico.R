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
