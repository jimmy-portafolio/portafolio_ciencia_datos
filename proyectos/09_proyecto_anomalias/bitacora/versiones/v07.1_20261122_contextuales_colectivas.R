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
