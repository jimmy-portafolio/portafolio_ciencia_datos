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
