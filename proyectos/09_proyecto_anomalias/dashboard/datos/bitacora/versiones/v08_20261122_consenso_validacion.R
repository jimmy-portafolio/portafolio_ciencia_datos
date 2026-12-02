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
