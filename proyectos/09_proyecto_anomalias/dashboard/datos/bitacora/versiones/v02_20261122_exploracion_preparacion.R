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
