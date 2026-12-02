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
