# =============================================================================
# R/utils_bitacora.R  —  Bitácora de versiones con el script de cada versión
# =============================================================================
# Qué hace : guarda una copia INMUTABLE del script de cada versión, y registra
#            la versión en bitacora/bitacora.csv (metadatos, lo lee el dashboard)
#            y en bitacora/BITACORA.md (entrada completa con el código).
# Requiere : haber cargado antes R/00_config.R (usa RUTAS, ZONA_HORARIA).
#
# Funciones principales
#   registrar_version()  -> cierra y registra una versión
#   verificar_bitacora() -> comprueba que los md5 guardados coinciden con los archivos
#   leer_bitacora()      -> devuelve la tabla de versiones (la usa el dashboard)
#   version_registrada() -> TRUE/FALSE
# =============================================================================

# ---- Rutas internas ---------------------------------------------------------
.ruta_csv_bitacora <- function() file.path(RUTAS$bitacora, "bitacora.csv")
.ruta_md_bitacora  <- function() file.path(RUTAS$bitacora, "BITACORA.md")

# ---- Lectura de la bitácora -------------------------------------------------
# Devuelve un data.frame (vacío si todavía no hay versiones).
leer_bitacora <- function() {
  ruta <- .ruta_csv_bitacora()
  if (!file.exists(ruta)) return(NULL)
  readr::read_csv(
    ruta, show_col_types = FALSE,
    col_types = readr::cols(
      version = "c", fecha_hora = "c", titulo = "c", archivo = "c", md5 = "c",
      n_lineas = "i", lineas_anadidas = "i", lineas_eliminadas = "i",
      n_cambios = "i", resumen_resultados = "c", zona = "c"
    )
  )
}

version_registrada <- function(version) {
  bit <- leer_bitacora()
  !is.null(bit) && nrow(bit) > 0 && version %in% bit$version
}

# ---- Ayudantes de formato (internos) ---------------------------------------
.valor_a_texto <- function(x) {
  if (is.null(x) || length(x) == 0) return("(vacío)")
  if (is.numeric(x)) {
    # Los números muy pequeños (p. ej. un valor p de 2.26e-22) se muestran en notación científica
    txt <- vapply(x, function(v) {
      if (is.finite(v) && v != 0 && abs(v) < 1e-4) format(v, digits = 3, scientific = TRUE)
      else format(v, trim = TRUE, scientific = FALSE)
    }, character(1))
  } else {
    txt <- format(x, trim = TRUE, scientific = FALSE)
  }
  paste(txt, collapse = ", ")
}

.lista_a_md <- function(lista) {
  if (is.null(lista) || length(lista) == 0) return("  - (ninguno)")
  paste0("  - ", names(lista), ": ", vapply(lista, .valor_a_texto, character(1)))
}

.vector_a_md <- function(v) {
  if (is.null(v) || length(v) == 0) return("  - (ninguno)")
  paste0("  - ", v)
}

# Compara dos vectores de líneas de código y cuenta líneas añadidas y eliminadas.
# Es un conteo por multiconjunto (no usa el orden), suficiente para la bitácora.
.contar_diferencias <- function(antes, despues) {
  t_antes   <- table(antes)
  t_despues <- table(despues)
  claves    <- union(names(t_antes), names(t_despues))
  a <- as.integer(t_antes[claves]);   a[is.na(a)] <- 0L
  d <- as.integer(t_despues[claves]); d[is.na(d)] <- 0L
  list(anadidas = sum(pmax(d - a, 0L)), eliminadas = sum(pmax(a - d, 0L)))
}

# ---- Función principal ------------------------------------------------------
# Argumentos
#   version    "v03"  (o "v03.1" para una corrección posterior)
#   titulo     "Valores atípicos univariados"
#   script     ruta del script de trabajo, p. ej. "scripts/v03_univariados.R"
#   objetivo   texto breve
#   cambios    vector: "Añadido: ...", "Modificado: ...", "Eliminado: ..."
#   decisiones vector: decisión + justificación
#   parametros lista nombrada: list(semilla = 123, minPts = 10, G = 3)
#   resultados lista nombrada: list(n_tukey_q038 = 94, n_lof = 120)
#   problemas  qué falló y cómo se resolvió (opcional)
#   siguiente  próximo paso (opcional)
# Devuelve (invisible) la fila registrada en bitacora.csv.
registrar_version <- function(version, titulo, script, objetivo, cambios,
                              decisiones, parametros, resultados,
                              problemas = NULL, siguiente = NULL) {

  # 1. Validaciones (antes de escribir nada) ----------------------------------
  if (!is.character(version) || length(version) != 1 ||
      !grepl("^v[0-9]{2}(\\.[0-9]+)?$", version)) {
    stop("'version' debe tener la forma \"v03\" o \"v03.1\".")
  }
  ruta_script <- if (file.exists(script)) script else here::here(script)
  if (!file.exists(ruta_script)) stop("No existe el script: ", script)
  if (version_registrada(version)) {
    stop("La versión ", version, " ya está registrada. Las versiones no se ",
         "sobrescriben: registra la corrección como una versión nueva ",
         "(por ejemplo ", version, ".1).")
  }

  # 2. Copia inmutable del script + huella md5 --------------------------------
  ahora      <- as.POSIXct(Sys.time(), tz = ZONA_HORARIA)
  fecha_txt  <- format(ahora, "%Y-%m-%d %H:%M", tz = ZONA_HORARIA)
  sello      <- format(ahora, "%Y%m%d", tz = ZONA_HORARIA)
  base       <- sub("^v[0-9]{2}(\\.[0-9]+)?_", "", basename(ruta_script))
  archivo    <- sprintf("%s_%s_%s", version, sello, base)
  destino    <- file.path(RUTAS$versiones, archivo)
  dir.create(RUTAS$versiones, recursive = TRUE, showWarnings = FALSE)
  if (file.exists(destino)) stop("Ya existe ", destino, ": una versión no se sobrescribe.")

  if (!file.copy(ruta_script, destino, overwrite = FALSE)) {
    stop("No se pudo copiar el script a ", destino)
  }
  md5_copia  <- unname(tools::md5sum(destino))
  md5_origen <- unname(tools::md5sum(ruta_script))
  if (!identical(md5_copia, md5_origen)) {
    file.remove(destino)
    stop("La copia no coincide con el original (md5). No se registró la versión.")
  }
  Sys.chmod(destino, mode = "0444")  # solo lectura (en Windows no tiene efecto)

  # 3. Qué cambió respecto a la versión anterior -------------------------------
  codigo <- readLines(destino, warn = FALSE, encoding = "UTF-8")
  bit    <- leer_bitacora()
  anadidas <- length(codigo); eliminadas <- 0L; previa <- NA_character_
  if (!is.null(bit) && nrow(bit) > 0) {
    ultima    <- bit[nrow(bit), ]
    ruta_prev <- file.path(RUTAS$versiones, ultima$archivo)
    if (file.exists(ruta_prev)) {
      dif        <- .contar_diferencias(readLines(ruta_prev, warn = FALSE, encoding = "UTF-8"), codigo)
      anadidas   <- dif$anadidas
      eliminadas <- dif$eliminadas
      previa     <- ultima$version
    }
  }

  # 4. Fila en bitacora.csv ----------------------------------------------------
  resumen <- if (length(resultados) > 0) {
    paste(names(resultados), vapply(resultados, .valor_a_texto, character(1)),
          sep = "=", collapse = "; ")
  } else ""
  fila <- data.frame(
    version = version, fecha_hora = fecha_txt, titulo = titulo, archivo = archivo,
    md5 = md5_copia, n_lineas = length(codigo), lineas_anadidas = anadidas,
    lineas_eliminadas = eliminadas, n_cambios = length(cambios),
    resumen_resultados = resumen, zona = ZONA_HORARIA,
    stringsAsFactors = FALSE
  )
  tabla <- if (is.null(bit)) fila else rbind(as.data.frame(bit), fila)
  readr::write_csv(tabla, .ruta_csv_bitacora())

  # 5. Entrada completa en BITACORA.md (con el código de la versión) ----------
  ruta_md <- .ruta_md_bitacora()
  if (!file.exists(ruta_md)) {
    writeLines(c(
      "# Bitácora del proyecto: detección de anomalías en R", "",
      "Cada sección es una versión inmutable del proyecto. El script de cada",
      "versión está guardado en `bitacora/versiones/` y se incluye completo",
      "al final de su entrada. Las correcciones se registran como versiones nuevas.", ""
    ), ruta_md, useBytes = TRUE)
  }
  entrada <- c(
    sprintf("## %s — %s", version, titulo),
    sprintf("- Fecha y hora: %s (%s)", fecha_txt, ZONA_HORARIA),
    sprintf("- Script: bitacora/versiones/%s  (md5: %s)", archivo, md5_copia),
    sprintf("- Entorno: %s", R.version.string),
    sprintf("- Objetivo: %s", objetivo),
    sprintf("- Cambios respecto a %s (líneas añadidas: %d, eliminadas: %d):",
            ifelse(is.na(previa), "la versión inicial", previa), anadidas, eliminadas),
    .vector_a_md(cambios),
    "- Decisiones y justificación:", .vector_a_md(decisiones),
    "- Parámetros:", .lista_a_md(parametros),
    "- Resultados clave:", .lista_a_md(resultados),
    "- Problemas encontrados y solución:", .vector_a_md(problemas),
    sprintf("- Próximo paso: %s", ifelse(is.null(siguiente), "(sin definir)", siguiente)),
    "- Código completo de esta versión:", "",
    "````r", codigo, "````", "", "---", ""
  )
  con <- file(ruta_md, open = "a", encoding = "UTF-8")
  writeLines(entrada, con)
  close(con)

  # 6. Información de sesión (paquetes y versiones) ----------------------------
  writeLines(capture.output(sessionInfo()),
             file.path(RUTAS$versiones, sprintf("%s_sessioninfo.txt", version)))

  # 7. Resumen en consola ------------------------------------------------------
  message("\n=== Versión registrada: ", version, " — ", titulo, " ===")
  message("Copia inmutable : bitacora/versiones/", archivo)
  message("md5             : ", md5_copia)
  message("Líneas          : ", length(codigo), " (+", anadidas, " / -", eliminadas, ")")
  message("Resultados      : ", resumen)

  invisible(fila)
}

# ---- Verificación de integridad --------------------------------------------
# Comprueba, para cada versión de bitacora.csv, que el archivo existe y que su
# md5 sigue siendo el registrado. Devuelve TRUE si todo coincide.
verificar_bitacora <- function(verbose = TRUE) {
  bit <- leer_bitacora()
  if (is.null(bit) || nrow(bit) == 0) {
    if (verbose) message("La bitácora está vacía.")
    return(invisible(TRUE))
  }
  rutas   <- file.path(RUTAS$versiones, bit$archivo)
  existe  <- file.exists(rutas)
  md5_act <- ifelse(existe, unname(tools::md5sum(rutas)), NA_character_)
  ok      <- existe & !is.na(md5_act) & md5_act == bit$md5
  if (verbose) {
    print(data.frame(version = bit$version, existe = existe, md5_coincide = ok))
    md  <- .ruta_md_bitacora()
    n_md <- if (file.exists(md)) sum(grepl("^## v[0-9]{2}", readLines(md, warn = FALSE, encoding = "UTF-8"))) else 0L
    message("Versiones en CSV: ", nrow(bit), " | secciones en BITACORA.md: ", n_md)
  }
  invisible(all(ok))
}
