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
