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
