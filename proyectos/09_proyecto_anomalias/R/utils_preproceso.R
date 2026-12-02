# =============================================================================
# R/utils_preproceso.R  —  Funciones de preparación de datos
# =============================================================================
# Requiere haber cargado antes R/00_config.R (usa RUTAS, COLS_NUM, COLS_BIN...).
# Se introdujo en la versión v02.
# =============================================================================

# Lee el CSV original con los tipos correctos (id entero, numéricas decimales,
# el resto texto). Nunca modifica el archivo de data/raw.
# Devuelve un tibble con los nombres ORIGINALES de columna.
leer_datos_crudos <- function(ruta = RUTAS$raw) {
  tipos <- do.call(readr::cols, c(
    list(.default = readr::col_character(), id_boleta = readr::col_integer()),
    setNames(rep(list(readr::col_double()), length(COLS_NUM)), unname(COLS_NUM))
  ))
  readr::read_csv(ruta, col_types = tipos, show_col_types = FALSE)
}

# Cambia los nombres largos del CSV por los nombres cortos (alias) definidos en
# 00_config.R. Devuelve un tibble con: id_boleta + alias de numéricas + alias de binarias.
renombrar_alias <- function(datos) {
  corto <- c(COLS_NUM, COLS_BIN)                       # nombres largos con alias como nombre
  out   <- datos[, c(COL_ID, unname(corto))]
  names(out) <- c(COL_ID, names(corto))
  out
}

# Asimetría (coeficiente de Fisher-Pearson): 0 = simétrica; > 0 = cola larga a la derecha.
asimetria <- function(x) mean((x - mean(x))^3) / sd(x)^3

# Agrupa las filas idénticas en "perfiles únicos".
#   df_crudo : data.frame con las columnas ORIGINALES que definen el perfil (n filas)
#   X        : matriz del escenario, ya transformada y estandarizada (n filas)
# Devuelve una lista:
#   X_unica    : matriz con una fila por perfil (en orden de primera aparición)
#   frecuencia : cuántas filas originales tiene cada perfil
#   id_perfil  : para cada fila original, el número de su perfil (índice en X_unica)
crear_perfiles_unicos <- function(df_crudo, X) {
  clave     <- do.call(paste, c(unname(as.list(df_crudo)), sep = "|"))
  id_perfil <- match(clave, unique(clave))
  primera   <- !duplicated(clave)
  X_unica   <- X[primera, , drop = FALSE]
  rownames(X_unica) <- NULL
  frecuencia <- as.integer(table(factor(id_perfil, levels = seq_len(sum(primera)))))
  list(X_unica = X_unica, frecuencia = frecuencia, id_perfil = id_perfil,
       filas_primera = which(primera))
}

# Distancia de Gower entre filas de un data.frame con variables numéricas y
# factores (todas pesan igual). La usará LOF en el escenario E3 (v06).
#   df : data.frame (numéricas como numeric, Si/No como factor)
# Devuelve un objeto 'dist'. Con n filas ocupa ~ n^2/2 números (3 058 filas = 31 MB),
# por eso NO se guarda en disco: se recalcula cuando se necesita (tarda ~1 s).
calcular_gower <- function(df) {
  cluster::daisy(df, metric = "gower")
}
