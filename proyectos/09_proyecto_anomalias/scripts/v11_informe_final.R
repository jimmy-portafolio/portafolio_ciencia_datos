# =============================================================================
# scripts/v11_informe_final.R
# v11 — Informe final en Word con la estructura pedida, curvas ROC/PR, análisis de
#       falsos positivos y negativos, y todo el código en el Anexo
# =============================================================================
# Qué hace:
#   1. CALCULA lo que faltaba para el informe (no cambia ningún resultado anterior):
#        - curvas ROC y de precisión-exhaustividad de cada método (2 % de anomalías
#          sintéticas, 5 repeticiones con las mismas semillas que la v08);
#        - análisis de falsos positivos y falsos negativos (por presupuesto de alertas,
#          por tipo de anomalía y frente a los votos de las filas reales).
#      Comprueba que reproduce las cifras de la v08 antes de seguir.
#   2. GENERA informe/informe_final.docx y .html desde informe/informe_final.Rmd
#      (estructura de 50 secciones pedida, gráficos del proyecto en su sección y el código
#      completo en el Anexo).
#   3. COMPRUEBA el informe, REGISTRA la versión v11 en la bitácora y vuelve a generar
#      el informe para que incluya la propia v11.
# Requiere v01 a v10 ya ejecutadas. NINGUNA fila se elimina.
# =============================================================================

source(here::here("R", "00_config.R"),        encoding = "UTF-8")
source(here::here("R", "utils_metodos.R"),    encoding = "UTF-8")
source(here::here("R", "utils_graficos.R"),   encoding = "UTF-8")
source(here::here("R", "utils_bitacora.R"),   encoding = "UTF-8")
source(here::here("R", "utils_dashboard.R"),  encoding = "UTF-8")
cargar_paquetes(c("mclust", "dbscan", "cluster"))
stopifnot(requireNamespace("MASS", quietly = TRUE))
for (p in c("rmarkdown", "knitr")) {
  if (!requireNamespace(p, quietly = TRUE)) stop("Falta el paquete '", p, "'. Instálalo con install.packages(\"", p, "\").")
}
if (!rmarkdown::pandoc_available()) stop("No se encontró pandoc. RStudio lo incluye.")

# ---- Parámetros (los mismos que la v08, para reproducir sus cifras) ----------
TASA_ROC        <- 0.02                       # tasa de anomalías inyectadas que se muestra en las curvas
N_REPETICIONES  <- 5
SEMILLAS        <- SEMILLA + seq_len(N_REPETICIONES) - 1   # 123, ..., 127
PCT_ALERTA      <- 0.05                       # presupuesto de alertas de la v08
PRESUPUESTOS    <- c(0.01, 0.02, 0.03, 0.05, 0.07, 0.10, 0.15, 0.20)
METODOS         <- c("uni", "mv", "gmm", "lof", "ctx", "col")
TODOS           <- c(METODOS, "consenso")
NOMBRES_METODOS <- c(uni = "Univariado (máx. |z|)", mv = "Mahalanobis", gmm = "GMM", lof = "LOF (Gower)",
                     ctx = "Contextual (residuo)", col = "Colectiva (perfil Si/No)", consenso = "Consenso (promedio)")
TIPOS           <- c("A_global", "B_contextual", "C_colectiva")
leer_tabla <- function(f) as.data.frame(readr::read_csv(file.path(RUTAS$tablas, f), show_col_types = FALSE))
guardar_tabla <- function(tabla, nombre) readr::write_csv(tabla, file.path(RUTAS$tablas, nombre))

# -----------------------------------------------------------------------------
# 1. Curvas ROC y PR, y falsos positivos / negativos
# -----------------------------------------------------------------------------
# Curva ROC y PR de una puntuación: se evalúa en cada valor distinto de la puntuación
# (los empates se tratan juntos, como hace auc_roc()).
curvas_una <- function(score, y) {
  o <- order(score, decreasing = TRUE); s <- score[o]; yy <- y[o]
  fin <- which(!duplicated(s, fromLast = TRUE))               # último elemento de cada grupo de empates
  tp <- cumsum(yy)[fin]; fp <- cumsum(1 - yy)[fin]
  list(fpr = c(0, fp / sum(y == 0)), tpr = c(0, tp / sum(y == 1)),
       recall = c(0, tp / sum(y == 1)), precision = c(1, tp / (tp + fp)))
}
GRILLA <- seq(0, 1, by = 0.005)
roc_en_grilla <- function(cv) stats::approx(cv$fpr, cv$tpr, xout = GRILLA, ties = max, rule = 2)$y
pr_en_grilla <- function(cv) {                                # precisión interpolada: máximo de precisión con exhaustividad >= r
  pi <- rev(cummax(rev(cv$precision)))
  stats::approx(cv$recall, pi, xout = GRILLA, ties = max, rule = 2, f = 1, method = "constant")$y
}

datos <- readRDS(file.path(RUTAS$processed, "datos_preparados.rds"))
cons  <- as.data.frame(readr::read_csv(here::here("outputs", "anomalias_consenso.csv"), show_col_types = FALSE))
cons  <- cons[match(as.character(datos$id_boleta), as.character(cons$id_boleta)), ]    # mismo orden que los datos (el archivo viene ordenado por rango)
stopifnot(!anyNA(cons$n_votos), all(as.character(cons$id_boleta) == as.character(datos$id_boleta)))
n <- nrow(datos)

roc_g <- pr_g <- list(); auc_rep <- list(); presup <- list(); tipo_fn <- list(); fp_votos <- list()
for (rep in seq_len(N_REPETICIONES)) {
  inj <- inyectar_anomalias(datos, TASA_ROC, semilla = SEMILLAS[rep])
  p <- puntuaciones_metodos(inj$datos); p$consenso <- rowMeans(p[METODOS])
  y <- inj$y; k <- sum(y == 1)
  for (m in TODOS) {
    cv <- curvas_una(p[[m]], y)
    roc_g[[length(roc_g) + 1]] <- data.frame(metodo = m, repeticion = rep, fpr = GRILLA, tpr = roc_en_grilla(cv))
    pr_g[[length(pr_g) + 1]]   <- data.frame(metodo = m, repeticion = rep, recall = GRILLA, precision = pr_en_grilla(cv))
    auc_rep[[length(auc_rep) + 1]] <- data.frame(metodo = m, repeticion = rep, roc_auc = auc_roc(p[[m]], y),
                                                 pr_auc = auc_pr(p[[m]], y), prevalencia = k / length(y))
    for (pc in PRESUPUESTOS) {
      mc <- metricas_corte(p[[m]], y, pc)
      presup[[length(presup) + 1]] <- data.frame(metodo = m, repeticion = rep, presupuesto = pc, t(mc), row.names = NULL)
    }
    flag <- p[[m]] > stats::quantile(p[[m]], 1 - PCT_ALERTA, type = 7)
    for (tp_ in TIPOS)
      tipo_fn[[length(tipo_fn) + 1]] <- data.frame(metodo = m, repeticion = rep, tipo = tp_, inyectadas = sum(inj$tipo == tp_),
                                                   encontradas = sum(flag & inj$tipo == tp_), perdidas = sum(!flag & inj$tipo == tp_))
    # Falsos positivos: filas REALES marcadas. Como las sintéticas se añaden al final, la fila i (<= n) es la fila i real.
    fp_idx <- which(flag & y == 0)
    votos_fp <- cons$n_votos[fp_idx]
    fp_votos[[length(fp_votos) + 1]] <- data.frame(metodo = m, repeticion = rep, fp = length(fp_idx),
                                                   fp_alta = sum(votos_fp >= 3), fp_media = sum(votos_fp == 2),
                                                   fp_baja = sum(votos_fp == 1), fp_ninguna = sum(votos_fp == 0))
  }
  message(sprintf("v11: repetición %d de %d lista", rep, N_REPETICIONES))
}
auc_rep <- do.call(rbind, auc_rep); presup <- do.call(rbind, presup)
tipo_fn <- do.call(rbind, tipo_fn); fp_votos <- do.call(rbind, fp_votos)

# ---- Comprobación: se reproducen las cifras de la v08 -------------------------
v08 <- leer_tabla("v08_validacion_corridas.csv")
v08 <- v08[abs(v08$tasa - TASA_ROC) < 1e-9 & v08$metodo %in% TODOS, ]
cmp <- merge(auc_rep, v08[, c("metodo", "repeticion", "roc_auc", "pr_auc")], by = c("metodo", "repeticion"), suffixes = c("", "_v08"))
stopifnot(nrow(cmp) == length(TODOS) * N_REPETICIONES,
          max(abs(cmp$roc_auc - cmp$roc_auc_v08)) < 1e-6, max(abs(cmp$pr_auc - cmp$pr_auc_v08)) < 1e-6)
message("Comprobado: ROC-AUC y PR-AUC coinciden con la v08 (diferencia máxima ",
        signif(max(abs(cmp$roc_auc - cmp$roc_auc_v08), abs(cmp$pr_auc - cmp$pr_auc_v08)), 2), ").")

# ---- Tablas ------------------------------------------------------------------
media_sd <- function(x) c(media = mean(x), sd = stats::sd(x))
t_auc <- do.call(rbind, lapply(TODOS, function(m) {
  s <- auc_rep[auc_rep$metodo == m, ]
  data.frame(metodo = m, roc_auc = mean(s$roc_auc), roc_auc_sd = stats::sd(s$roc_auc),
             pr_auc = mean(s$pr_auc), pr_auc_sd = stats::sd(s$pr_auc), prevalencia = mean(s$prevalencia))
}))
t_auc <- t_auc[order(-t_auc$pr_auc), ]
guardar_tabla(t_auc, "v11_curvas_auc.csv")

curva_roc <- stats::aggregate(tpr ~ metodo + fpr, data = do.call(rbind, roc_g), FUN = mean)
curva_pr  <- stats::aggregate(precision ~ metodo + recall, data = do.call(rbind, pr_g), FUN = mean)
guardar_tabla(curva_roc, "v11_curva_roc_datos.csv"); guardar_tabla(curva_pr, "v11_curva_pr_datos.csv")

presup_med <- stats::aggregate(cbind(tp, fp, fn, tn, precision, exhaustividad, f1) ~ metodo + presupuesto, data = presup,
                               FUN = mean, na.action = stats::na.pass)
presup_med$tasa_fp <- presup_med$fp / (presup_med$fp + presup_med$tn)      # falsos positivos / filas reales
presup_med$tasa_fn <- presup_med$fn / (presup_med$tp + presup_med$fn)      # falsos negativos / anomalías inyectadas
guardar_tabla(presup_med, "v11_fpfn_por_presupuesto.csv")

fpfn5 <- presup_med[abs(presup_med$presupuesto - PCT_ALERTA) < 1e-9, ]
fpfn5 <- fpfn5[match(TODOS, fpfn5$metodo), ]
guardar_tabla(fpfn5, "v11_fpfn_5pct.csv")

fn_tipo <- stats::aggregate(cbind(inyectadas, encontradas, perdidas) ~ metodo + tipo, data = tipo_fn, FUN = mean)
guardar_tabla(fn_tipo, "v11_falsos_negativos_por_tipo.csv")

fp_med <- stats::aggregate(cbind(fp, fp_alta, fp_media, fp_baja, fp_ninguna) ~ metodo, data = fp_votos, FUN = mean)
fp_med <- fp_med[match(TODOS, fp_med$metodo), ]
fp_med$pct_alta  <- 100 * fp_med$fp_alta / fp_med$fp
fp_med$pct_media <- 100 * fp_med$fp_media / fp_med$fp
fp_med$pct_resto <- 100 * (fp_med$fp_baja + fp_med$fp_ninguna) / fp_med$fp
fp_med$pct_alta_base <- 100 * mean(cons$n_votos >= 3)                       # porcentaje de filas reales con confianza alta
fp_med$pct_media_base <- 100 * mean(cons$n_votos == 2)
guardar_tabla(fp_med, "v11_falsos_positivos_vs_votos.csv")

# ---- Figuras -----------------------------------------------------------------
PALETA <- c(uni = "#E69F00", mv = "#0072B2", gmm = "#009E73", lof = "#CC79A7", ctx = "#56B4E9", col = "#8C564B", consenso = "#000000")
TIPO_LINEA <- c(uni = "solid", mv = "solid", gmm = "solid", lof = "solid", ctx = "solid", col = "solid", consenso = "dashed")
etq <- function(df) { df$metodo <- factor(df$metodo, levels = TODOS, labels = unname(NOMBRES_METODOS[TODOS])); df }
col_n <- stats::setNames(unname(PALETA[TODOS]), unname(NOMBRES_METODOS[TODOS]))
lt_n  <- stats::setNames(unname(TIPO_LINEA[TODOS]), unname(NOMBRES_METODOS[TODOS]))
prev <- mean(auc_rep$prevalencia)

g_roc <- ggplot2::ggplot(etq(curva_roc), ggplot2::aes(fpr, tpr, color = metodo, linetype = metodo)) +
  ggplot2::geom_abline(slope = 1, intercept = 0, color = "grey60", linetype = "dotted") +
  ggplot2::geom_line(linewidth = 0.9) +
  ggplot2::scale_color_manual(values = col_n) + ggplot2::scale_linetype_manual(values = lt_n) +
  ggplot2::scale_x_continuous(labels = scales::percent_format(accuracy = 1)) + ggplot2::scale_y_continuous(labels = scales::percent_format(accuracy = 1)) +
  ggplot2::coord_equal() +
  ggplot2::labs(title = "Curva ROC por método", subtitle = "2 % de anomalías sintéticas; media de 5 repeticiones",
                x = "Tasa de falsos positivos (filas reales marcadas)", y = "Tasa de verdaderos positivos (anomalías encontradas)", color = NULL, linetype = NULL) +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_roc, "v11_curva_roc.png", 7.5, 7)

g_pr <- ggplot2::ggplot(etq(curva_pr), ggplot2::aes(recall, precision, color = metodo, linetype = metodo)) +
  ggplot2::geom_hline(yintercept = prev, color = "grey60", linetype = "dotted") +
  ggplot2::geom_line(linewidth = 0.9) +
  ggplot2::scale_color_manual(values = col_n) + ggplot2::scale_linetype_manual(values = lt_n) +
  ggplot2::scale_x_continuous(labels = scales::percent_format(accuracy = 1)) + ggplot2::scale_y_continuous(labels = scales::percent_format(accuracy = 1), limits = c(0, 1)) +
  ggplot2::labs(title = "Curva de precisión-exhaustividad por método", subtitle = "2 % de anomalías sintéticas; la línea punteada es el azar (2 %)",
                x = "Exhaustividad (anomalías encontradas)", y = "Precisión (marcadas que son anomalías)", color = NULL, linetype = NULL) +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_pr, "v11_curva_pr.png", 8, 6)

pp <- rbind(data.frame(presup_med[c("metodo", "presupuesto")], valor = presup_med$tasa_fn, medida = "Falsos negativos: anomalías no encontradas"),
            data.frame(presup_med[c("metodo", "presupuesto")], valor = presup_med$precision, medida = "Precisión: marcadas que sí son anomalías"))
g_pp <- ggplot2::ggplot(etq(pp), ggplot2::aes(presupuesto, valor, color = metodo, linetype = metodo)) +
  ggplot2::geom_line(linewidth = 0.9) + ggplot2::geom_point(size = 1.4) +
  ggplot2::facet_wrap(~ medida, nrow = 1) +
  ggplot2::scale_color_manual(values = col_n) + ggplot2::scale_linetype_manual(values = lt_n) +
  ggplot2::scale_x_continuous(labels = scales::percent_format(accuracy = 1)) + ggplot2::scale_y_continuous(labels = scales::percent_format(accuracy = 1), limits = c(0, 1)) +
  ggplot2::labs(title = "Falsos negativos y precisión según el presupuesto de alertas",
                subtitle = "Porcentaje de filas que cada método marca (2 % de anomalías sintéticas)",
                x = "Presupuesto de alertas (% de filas marcadas)", y = NULL, color = NULL, linetype = NULL) +
  tema_proyecto() + ggplot2::theme(legend.position = "bottom")
guardar_figura(g_pp, "v11_fp_fn_presupuesto.png", 10, 5.2)

message("Curvas y análisis de falsos positivos/negativos guardados.")

# -----------------------------------------------------------------------------
# 2. Generar el informe final en Word y en HTML
# -----------------------------------------------------------------------------
RUTA_INFORME <- here::here("informe")
RMD          <- file.path(RUTA_INFORME, "informe_final.Rmd")
PLANTILLA    <- file.path(RUTA_INFORME, "plantilla_final.docx")
PY_PLANTILLA <- file.path(RUTA_INFORME, "crear_plantilla_final.py")
stopifnot(file.exists(RMD), file.exists(PLANTILLA), file.exists(PY_PLANTILLA))

generar_informe <- function() {
  salidas <- c(word_document = "informe_final.docx", html_document = "informe_final.html")
  tmp <- tempfile("informe_final_"); dir.create(tmp)
  for (formato in names(salidas)) {
    rmarkdown::render(RMD, output_format = formato, output_file = salidas[[formato]], output_dir = RUTA_INFORME,
                      intermediates_dir = tmp, knit_root_dir = RUTA_INFORME, envir = new.env(), quiet = TRUE)
  }
  file.path(RUTA_INFORME, salidas)
}
archivos <- generar_informe()
message("Informe generado: ", paste(basename(archivos), collapse = " y "))

# -----------------------------------------------------------------------------
# 3. Comprobaciones del informe
# -----------------------------------------------------------------------------
leer_xml <- function(ruta) {
  d <- tempfile("docx_"); dir.create(d); utils::unzip(ruta, exdir = d)
  paste(readLines(file.path(d, "word", "document.xml"), warn = FALSE, encoding = "UTF-8"), collapse = "")
}
xml_word <- leer_xml(archivos[1])
txt_word <- gsub("<[^>]+>", " ", xml_word)
html_raw <- paste(readLines(archivos[2], warn = FALSE, encoding = "UTF-8"), collapse = " ")
txt_html <- gsub("<[^>]+>", " ", html_raw)
buscar <- function(txt, patron) lengths(regmatches(txt, gregexpr(patron, txt, perl = TRUE)))

# 3.1 Errores de R, código sin evaluar y NA en el texto (se excluye el Anexo F, que es código)
cuerpo_word <- sub("Anexo F\\. Código fuente completo.*$", "", txt_word)
problemas_informe <- c(
  errores_r_word     = buscar(cuerpo_word, "## Error|Error in |Error:"),
  errores_r_html     = buscar(sub("Anexo F\\. Código fuente completo.*$", "", txt_html), "## Error|Error in |Error:"),
  codigo_sin_evaluar = buscar(cuerpo_word, "`r "),
  valores_NA_texto   = buscar(cuerpo_word, "\\bNaN\\b|\\bNA %")
)
print(problemas_informe)
if (any(problemas_informe > 0)) stop("El informe contiene errores, código sin evaluar o NA/NaN en el texto; no se registra v11.")

# 3.2 La estructura pedida está completa y en el mismo orden
ESTRUCTURA <- c("Resumen ejecutivo", "Introducción", "Planteamiento del problema", "Justificación del proyecto", "Objetivo general",
  "Objetivos específicos", "Preguntas de investigación", "Alcance del proyecto", "Limitaciones", "Antecedentes y trabajos relacionados",
  "Marco teórico", "Definición de anomalía", "Tipos de anomalías: puntuales, contextuales y colectivas",
  "Revisión de técnicas de detección de anomalías", "Descripción del dominio o contexto del problema", "Descripción del conjunto de datos",
  "Fuentes de datos", "Diccionario de variables", "Recolección y extracción de datos", "Limpieza y preprocesamiento de datos",
  "Tratamiento de valores faltantes y atípicos", "Normalización o estandarización de variables", "Análisis exploratorio de datos (EDA)",
  "Selección de variables relevantes", "Ingeniería de características", "Definición de la variable objetivo o criterio de anomalía",
  "Metodología de detección de anomalías", "Métodos estadísticos utilizados", "Métodos basados en distancia o densidad",
  "Métodos basados en agrupamiento", "Métodos basados en aprendizaje automático", "Métodos basados en series temporales",
  "Selección del algoritmo o modelo", "Parámetros y configuración del modelo", "Entrenamiento del modelo", "Validación y evaluación del modelo",
  "Métricas de evaluación", "Matriz de confusión", "Precisión, exhaustividad y F1-score", "Curva ROC y AUC", "Resultados",
  "Visualizaciones de anomalías detectadas", "Interpretación de resultados", "Discusión de hallazgos",
  "Análisis de falsos positivos y falsos negativos", "Comparación de modelos o métodos", "Conclusiones", "Recomendaciones",
  "Propuestas de implementación", "Trabajo futuro", "Referencias bibliográficas", "Anexos")
encabezados <- regmatches(html_raw, gregexpr("<h[1-3][ >].*?</h[1-3]>", html_raw, perl = TRUE))[[1]]
encabezados <- trimws(gsub("^[0-9.]+\\s*", "", trimws(gsub("<[^>]+>", " ", encabezados))))
encabezados <- gsub("\\s+", " ", encabezados)
pos <- vapply(ESTRUCTURA, function(h) { i <- which(encabezados == h); if (length(i)) i[1] else NA_integer_ }, integer(1))
faltan <- ESTRUCTURA[is.na(pos)]
fuera_de_orden <- !anyNA(pos) && is.unsorted(pos)
message("Estructura pedida: ", sum(!is.na(pos)), " de ", length(ESTRUCTURA), " secciones presentes",
        if (length(faltan)) paste0("; faltan: ", paste(faltan, collapse = ", ")), if (fuera_de_orden) "; ¡fuera de orden!")
if (length(faltan) || fuera_de_orden) stop("La estructura del informe no coincide con la pedida; no se registra v11.")
if (!grepl("Portada|UNIVERSIDAD MAYOR DE SAN ANDR", txt_word) || !grepl("Índice", txt_word)) stop("Faltan la portada o el índice.")

# 3.3 El anexo reproduce todo el código del proyecto
archivos_codigo <- c(list.files(here::here("R"), pattern = "\\.R$", full.names = TRUE), list.files(here::here("scripts"), pattern = "\\.R$", full.names = TRUE),
                     here::here("dashboard", "app.R"), here::here("ejecutar_dashboard.R"), PY_PLANTILLA)
n_lineas_esperadas <- sum(vapply(archivos_codigo, function(f) length(readLines(f, warn = FALSE, encoding = "UTF-8")), integer(1)))
m <- regmatches(txt_html, regexpr("reproduce [0-9.]+ líneas de código", txt_html))
n_lineas_anexo <- as.integer(gsub("\\.", "", sub("reproduce ([0-9.]+) líneas.*", "\\1", m)))
message("Código en el Anexo F: ", n_lineas_anexo, " líneas (esperadas: ", n_lineas_esperadas, ")")
stopifnot(length(n_lineas_anexo) == 1, n_lineas_anexo == n_lineas_esperadas)

n_palabras <- length(strsplit(gsub("\\s+", " ", cuerpo_word), " ", fixed = TRUE)[[1]])
n_figuras  <- lengths(regmatches(xml_word, gregexpr("<w:drawing>", xml_word)))
n_tablas   <- lengths(regmatches(xml_word, gregexpr("<w:tbl>", xml_word)))
tam_docx_mb <- round(file.size(archivos[1]) / 1e6, 2); tam_html_mb <- round(file.size(archivos[2]) / 1e6, 2)
message("Word: ", n_palabras, " palabras (sin el anexo de código), ", n_figuras, " figuras, ", n_tablas, " tablas, ", tam_docx_mb, " MB.")

# -----------------------------------------------------------------------------
# 4. Copias inmutables y registro en la bitácora
# -----------------------------------------------------------------------------
copiar_inmutable <- function(origen, destino_nombre) {
  destino <- file.path(RUTAS$versiones, destino_nombre)
  if (!file.exists(destino)) { file.copy(origen, destino, overwrite = FALSE); Sys.chmod(destino, mode = "0444") }
  stopifnot(identical(unname(tools::md5sum(destino)), unname(tools::md5sum(origen))))
}
copiar_inmutable(RMD, "v11_informe_final.Rmd")
copiar_inmutable(PY_PLANTILLA, "v11_crear_plantilla_final.py")
md5_rmd <- unname(tools::md5sum(RMD)); md5_py <- unname(tools::md5sum(PY_PLANTILLA))
md5_readme <- unname(tools::md5sum(here::here("README.md")))

if (!version_registrada("v11")) {
  registrar_version(
    version  = "v11",
    titulo   = "Informe final con la estructura pedida, curvas ROC/PR y código en anexo",
    script   = "scripts/v11_informe_final.R",
    objetivo = "Entregar un único documento Word con la estructura de secciones pedida (portada, índice, resumen ejecutivo, ..., referencias y anexos), con los gráficos del proyecto en la sección que corresponde, curvas ROC y de precisión-exhaustividad, análisis de falsos positivos y negativos, y todo el código del proyecto en el anexo.",
    cambios  = c(
      "Añadido: informe/informe_final.Rmd (52 secciones en el orden pedido; cifras leídas de outputs/tablas/ y de la bitácora) e informe/informe_final.docx y .html (generados por este script)",
      "Añadido: informe/crear_plantilla_final.py y plantilla_final.docx (estilos APA 7, estilo de código monoespaciado y número de página)",
      "Añadido: curvas ROC y de precisión-exhaustividad (outputs/figuras/v11_curva_roc.png, v11_curva_pr.png), v11_fp_fn_presupuesto.png y las tablas outputs/tablas/v11_*.csv (AUC, falsos positivos/negativos por presupuesto, por tipo y frente a los votos de las filas reales)",
      "Añadido: Anexo F del informe con el código completo (R/, scripts/, dashboard/app.R, ejecutar_dashboard.R y la plantilla)",
      "Sin cambios: informe/informe.Rmd, informe_anomalias.docx/.html (v10) y scripts/00_ejecutar_todo.R, para que las copias inmutables de la v10 sigan coincidiendo"
    ),
    decisiones = c(
      "Las curvas se calculan con las mismas semillas (123 a 127) y la misma inyección de la v08 (tasa de 2 %); el script comprueba que la ROC-AUC y la PR-AUC reproducen las de la v08 (diferencia máxima inferior a 1e-6) antes de continuar.",
      "Las curvas de cada método son el promedio de 5 repeticiones (ROC: promedio vertical sobre una grilla de tasa de falsos positivos; PR: precisión interpolada sobre una grilla de exhaustividad).",
      "Para saber cuántos falsos positivos son anomalías reales se cruzó cada fila real marcada en la validación con su nivel de confianza (votos) en los datos reales; es una aproximación, porque los votos se calcularon sin las filas sintéticas.",
      "Las secciones que no aplican se dicen sin rodeos: series temporales (no hay fecha), variable objetivo (no existe), entrenamiento (métodos no supervisados, sin partición), y los métodos de aprendizaje automático se limitan a regresión robusta, mezclas gaussianas y regresión logística sobre las etiquetas del consenso.",
      "Las propuestas de implementación y el trabajo futuro se presentan como propuestas, no como trabajo hecho.",
      "No se modificó 00_ejecutar_todo.R (la v10 comprueba su huella md5), así que este script se ejecuta aparte; requiere v01 a v10 ya ejecutadas.",
      "El código se copia al informe leyendo los archivos del proyecto al generarlo; el informe no reproduce su propio .Rmd.",
      "Los campos de materia, docente y fuente de los datos quedan como [Completar: ...] porque no se conocen."
    ),
    parametros = list(semilla = SEMILLA, tasa_curvas = TASA_ROC, repeticiones = N_REPETICIONES, semillas = paste(SEMILLAS, collapse = ", "),
                      presupuestos = paste(PRESUPUESTOS, collapse = ", "), informe_rmd_md5 = md5_rmd, plantilla_py_md5 = md5_py, readme_md5 = md5_readme),
    resultados = list(
      secciones_pedidas_presentes = sum(!is.na(pos)), secciones_pedidas = length(ESTRUCTURA),
      palabras_word_sin_codigo = n_palabras, figuras_en_word = n_figuras, tablas_en_word = n_tablas, lineas_codigo_anexo = n_lineas_anexo,
      tamano_docx_mb = tam_docx_mb, tamano_html_mb = tam_html_mb,
      roc_auc_consenso = round(t_auc$roc_auc[t_auc$metodo == "consenso"], 3), roc_auc_mahalanobis = round(t_auc$roc_auc[t_auc$metodo == "mv"], 3),
      pr_auc_mahalanobis = round(t_auc$pr_auc[t_auc$metodo == "mv"], 3), pr_auc_consenso = round(t_auc$pr_auc[t_auc$metodo == "consenso"], 3),
      fp_consenso_5pct = round(fpfn5$fp[fpfn5$metodo == "consenso"], 1), fn_consenso_5pct = round(fpfn5$fn[fpfn5$metodo == "consenso"], 1),
      pct_fp_mahalanobis_con_confianza_alta = round(fp_med$pct_alta[fp_med$metodo == "mv"], 1),
      errores_r_en_informe = unname(problemas_informe["errores_r_word"] + problemas_informe["errores_r_html"]),
      version_rmarkdown = as.character(packageVersion("rmarkdown")), version_pandoc = as.character(rmarkdown::pandoc_version())
    ),
    problemas = c(
      "El índice de Word es un campo: hay que abrirlo en Word y elegir «Actualizar campo» (Word lo pide al abrir) para que aparezca con sus páginas.",
      "La revisión visual se hizo convirtiendo el Word a PDF con LibreOffice, no abriéndolo en Word; el aspecto en Word puede variar un poco.",
      "Las referencias bibliográficas están escritas de memoria: hay que verificarlas (autores, años, páginas y DOI).",
      "Materia, docente, fuente de los datos y antecedentes locales están como [Completar: ...] porque se desconocen.",
      "Las curvas ROC y PR miden la capacidad de encontrar anomalías sintéticas diseñadas por el autor, no anomalías reales.",
      "La precisión medida es un mínimo: parte de los falsos positivos son filas reales raras (por ejemplo, 55 % de los de Mahalanobis tienen confianza alta en los datos reales).",
      "El documento tiene unas 130 páginas, de las cuales casi 80 son el código del Anexo F.",
      "00_ejecutar_todo.R no incluye la v11 (para no romper las copias inmutables de la v10): se ejecuta con scripts/v11_informe_final.R."
    ),
    siguiente = "Proyecto completo. Pendiente de quien lo entrega: completar materia, docente y fuente de los datos, verificar las referencias, actualizar el índice en Word y confirmar el significado de 55 en megas."
  )
} else {
  message("La versión v11 ya estaba registrada: se omite el registro (el informe sí se regeneró).")
}

# -----------------------------------------------------------------------------
# 5. Regenerar el informe con v11 incluida en la bitácora y actualizar el dashboard
# -----------------------------------------------------------------------------
invisible(generar_informe())
sincronizar_bitacora_dashboard()
invisible(verificar_bitacora())
message("Informe final: informe/informe_final.docx y .html. Bitácora sincronizada en el dashboard.")
