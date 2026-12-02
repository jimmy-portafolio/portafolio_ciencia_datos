# =============================================================================
# scripts/00_verificar_entorno.R  —  Revisa que la instalación de R sirva para el proyecto
# =============================================================================
# Qué hace : 1) muestra la versión de R, el sistema y la carpeta del proyecto;
#            2) comprueba que estén instalados los paquetes que usa el proyecto
#               (y los instala si faltan, salvo que se pida lo contrario);
#            3) DIBUJA un gráfico de prueba por cada tipo de gráfico que usa el proyecto
#               (barras, histogramas, mapas de calor, leyendas, facetas...) para detectar
#               incompatibilidades de ggplot2 ANTES de ejecutar los scripts largos;
#            4) comprueba pandoc (informes) y plotly/DT/shiny (dashboard);
#            5) guarda el resultado en outputs/tablas/entorno_verificacion.csv.
# Cómo se usa: source(here::here("scripts", "00_verificar_entorno.R"))
#            (00_ejecutar_todo.R ya lo ejecuta al comenzar).
# Opciones : INSTALAR_FALTANTES <- FALSE   antes de ejecutar, para no instalar nada.
# Resultado: devuelve (invisible) una lista con $ok (TRUE si se puede ejecutar el
#            análisis), $ok_informe (pandoc) y $ok_dashboard (shiny, plotly, DT).
# =============================================================================

source(here::here("R", "00_config.R"),      encoding = "UTF-8")
source(here::here("R", "utils_graficos.R"), encoding = "UTF-8")   # incluye la compatibilidad de la barra de color

if (!exists("INSTALAR_FALTANTES")) INSTALAR_FALTANTES <- TRUE

filas <- list()
anotar <- function(grupo, prueba, estado, detalle = "") {
  filas[[length(filas) + 1]] <<- data.frame(grupo = grupo, prueba = prueba, estado = estado,
                                            detalle = detalle, stringsAsFactors = FALSE)
  if (estado != "ok") message(sprintf("  [%s] %s - %s %s", estado, grupo, prueba, detalle))
}

# ---- 1. Sistema ---------------------------------------------------------------
message("\n== Entorno ==")
message(R.version.string, " | ", Sys.info()[["sysname"]], " ", Sys.info()[["release"]])
message("Carpeta del proyecto: ", here::here())
anotar("sistema", "R", "ok", R.version.string)
if (getRversion() < "4.1.0") anotar("sistema", "versión de R", "aviso", "se recomienda R 4.1 o superior")
if (!file.exists(RUTAS$raw)) anotar("datos", "data/raw/dataset_limpio.csv", "ERROR", "no se encontró el dataset") else
  anotar("datos", "data/raw/dataset_limpio.csv", "ok", "")

# ---- 2. Paquetes ----------------------------------------------------------------
# necesario: sin él no corre el análisis; opcional: el proyecto tiene plan B (pacman, outliers);
# informe: pandoc/Word; dashboard: Shiny
PAQ <- data.frame(
  paquete = c("here", "readr", "dplyr", "tidyr", "ggplot2", "scales", "stringr", "cluster", "MASS",
              "mclust", "dbscan", "robustbase", "tibble",
              "pacman", "outliers",
              "rmarkdown", "knitr", "commonmark",
              "shiny", "bslib", "plotly", "DT"),
  grupo   = c(rep("necesario", 13), rep("opcional", 2), rep("informe", 3), rep("dashboard", 4)),
  stringsAsFactors = FALSE)
faltan <- PAQ$paquete[!vapply(PAQ$paquete, requireNamespace, logical(1), quietly = TRUE)]
if (length(faltan) && INSTALAR_FALTANTES) {
  message("Instalando paquetes que faltan: ", paste(faltan, collapse = ", "))
  try(install.packages(faltan), silent = TRUE)
  faltan <- PAQ$paquete[!vapply(PAQ$paquete, requireNamespace, logical(1), quietly = TRUE)]
}
for (i in seq_len(nrow(PAQ))) {
  p <- PAQ$paquete[i]
  if (p %in% faltan) anotar(paste0("paquete (", PAQ$grupo[i], ")"), p, if (PAQ$grupo[i] == "necesario") "ERROR" else "aviso", "no instalado")
  else anotar(paste0("paquete (", PAQ$grupo[i], ")"), p, "ok", as.character(utils::packageVersion(p)))
}

# Paquetes compilados para una versión de R más nueva que la instalada: causa típica de errores raros
if (requireNamespace("ggplot2", quietly = TRUE)) {
  built <- tryCatch(as.character(utils::packageDescription("ggplot2")$Built), error = function(e) "")
  v_built <- sub("^R ([0-9.]+);.*", "\\1", built)
  if (nzchar(v_built) && grepl("^[0-9.]+$", v_built) && numeric_version(v_built) > getRversion())
    anotar("sistema", "ggplot2 compilado para R más nuevo", "aviso",
           paste0("ggplot2 se compiló con R ", v_built, " y usted tiene R ", getRversion(),
                  ". Si hay errores de gráficos, actualice R."))
}

# ---- 3. Pruebas de dibujo (una por cada tipo de gráfico del proyecto) -----------
message("\n== Pruebas de dibujo de gráficos ==")
if (requireNamespace("ggplot2", quietly = TRUE)) {
  gg <- ggplot2::ggplot; aes <- ggplot2::aes
  set.seed(1)
  d  <- data.frame(x = rnorm(60), y = rnorm(60), g = rep(c("a", "b", "c"), 20), z = runif(60),
                   k = factor(rep(1:3, 20)), n = rpois(60, 3))
  dd <- data.frame(a = rep(c("u", "v", "w"), each = 3), b = rep(c("p", "q", "r"), 3), v = seq(-1, 1, length.out = 9))
  tema <- tema_proyecto()
  pruebas <- list(
    "histograma"              = gg(d, aes(x)) + ggplot2::geom_histogram(bins = 10, fill = "grey40") + tema,
    "barras (geom_bar)"       = gg(d, aes(g)) + ggplot2::geom_bar() + tema,
    "columnas (geom_col)"     = gg(dd, aes(a, v)) + ggplot2::geom_col() + ggplot2::coord_flip() + tema,
    "líneas + puntos"         = gg(d, aes(x, y)) + ggplot2::geom_line() + ggplot2::geom_point() + tema,
    "jitter + boxplot"        = gg(d, aes(g, y)) + ggplot2::geom_boxplot() + ggplot2::geom_jitter(width = .1) + tema,
    "errorbar"                = gg(dd, aes(a, v, ymin = v - .1, ymax = v + .1)) + ggplot2::geom_errorbar(width = .2) + tema,
    "texto + líneas guía"     = gg(d, aes(x, y, label = g)) + ggplot2::geom_text() + ggplot2::geom_vline(xintercept = 0) +
                                   ggplot2::geom_hline(yintercept = 0) + ggplot2::geom_abline() + tema,
    "conteo (tamaño)"         = gg(d, aes(g, n)) + ggplot2::geom_count() + ggplot2::scale_size_area(max_size = 8, name = "Filas") + tema,
    "facet_wrap"              = gg(d, aes(x)) + ggplot2::geom_histogram(bins = 8) + ggplot2::facet_wrap(~ g, scales = "free") + tema,
    "facet_grid"              = gg(d, aes(x, y)) + ggplot2::geom_point() + ggplot2::facet_grid(g ~ k) + tema,
    "colores manuales + leyenda" = gg(d, aes(x, y, color = g)) + ggplot2::geom_point() +
                                   ggplot2::scale_color_manual(values = c(a = "#1f77b4", b = "#d62728", c = "grey50")) + tema,
    "relleno manual + leyenda"   = gg(d, aes(g, fill = k)) + ggplot2::geom_bar() +
                                   ggplot2::scale_fill_manual(values = c("#1f77b4", "#d62728", "grey50")) + tema,
    "paleta brewer"           = gg(d, aes(x, y, color = g)) + ggplot2::geom_point() + ggplot2::scale_color_brewer(palette = "Set1") + tema,
    "linetype y size manual"  = gg(d, aes(x, y, linetype = g, size = k)) + ggplot2::geom_line() +
                                   ggplot2::scale_linetype_manual(values = c(1, 2, 3)) + ggplot2::scale_size_manual(values = c(.5, 1, 1.5)) + tema,
    "ejes logarítmicos"       = gg(d, aes(exp(x), exp(y))) + ggplot2::geom_point() + ggplot2::scale_x_log10() + ggplot2::scale_y_log10() + tema,
    "etiquetas con scales"    = gg(d, aes(exp(x) * 1000, y)) + ggplot2::geom_point() +
                                   ggplot2::scale_x_continuous(labels = scales::label_number(big.mark = ".", decimal.mark = ",")) + tema,
    "QQ plot"                 = gg(d, aes(sample = x)) + ggplot2::stat_qq() + ggplot2::stat_qq_line() + ggplot2::coord_equal() + tema,
    "mapa de calor (barra de color)"      = gg(dd, aes(a, b, fill = v)) + ggplot2::geom_tile(color = "white") +
                                   ggplot2::scale_fill_gradient(low = "white", high = "#1f77b4", limits = c(-1, 1), name = "Jaccard") + tema,
    "mapa de calor divergente + texto"    = gg(dd, aes(a, b, fill = v)) + ggplot2::geom_tile() + ggplot2::geom_text(aes(label = sprintf("%.2f", v))) +
                                   ggplot2::scale_fill_gradient2(low = "#2c7fb8", mid = "white", high = "#e67e22", midpoint = 0, limits = c(-1, 1)) +
                                   ggplot2::theme(axis.text.x = ggplot2::element_text(angle = 45, hjust = 1)) + tema,
    "guía de leyenda explícita" = gg(d, aes(x, y, color = g)) + ggplot2::geom_point() +
                                   ggplot2::guides(color = ggplot2::guide_legend(title = "Grupo")) + tema
  )
  n_fallan <- 0
  for (nm in names(pruebas)) {
    r <- tryCatch({
      f <- tempfile(fileext = ".png")
      suppressWarnings(ggplot2::ggsave(f, pruebas[[nm]], width = 4, height = 3, dpi = 60))
      if (!file.exists(f) || file.size(f) < 500) stop("el archivo PNG salió vacío")
      unlink(f); NULL
    }, error = function(e) conditionMessage(e))
    if (is.null(r)) anotar("dibujo", nm, "ok", "") else { n_fallan <- n_fallan + 1; anotar("dibujo", nm, "ERROR", r) }
  }
  dibujo_ok <- n_fallan == 0
  if (dibujo_ok) message("Los ", length(pruebas), " tipos de gráfico se dibujan bien.") else
    message(n_fallan, " de ", length(pruebas), " tipos de gráfico fallan. Actualice R y reinstale ggplot2, scales y S7.")
} else dibujo_ok <- FALSE
modo_barra <- if (exists("guide_colourbar", envir = globalenv(), inherits = FALSE)) "alternativa por pasos (compatibilidad activa)" else "barra original"
anotar("dibujo", "barra de color continua", "ok", modo_barra)
message("Barra de color: ", modo_barra)

# ---- 4. Informe (pandoc) y dashboard ---------------------------------------------
ok_informe <- all(c("rmarkdown", "knitr") %in% setdiff(PAQ$paquete[PAQ$grupo == "informe"], faltan)) &&
  isTRUE(tryCatch(rmarkdown::pandoc_available(), error = function(e) FALSE))
if (ok_informe) anotar("informe", "pandoc + rmarkdown + knitr", "ok", as.character(tryCatch(rmarkdown::pandoc_version(), error = function(e) ""))) else
  anotar("informe", "pandoc + rmarkdown + knitr", "aviso", "faltan; los scripts v10 y v11.x (informes) se omitirán. RStudio trae pandoc incluido.")

ok_dashboard <- !any(PAQ$paquete[PAQ$grupo == "dashboard"] %in% faltan)
if (ok_dashboard) {
  r <- tryCatch({ suppressWarnings(plotly::plotly_build(plotly::plot_ly(x = 1:3, y = 1:3, type = "scatter", mode = "markers"))); NULL },
                error = function(e) conditionMessage(e))
  if (is.null(r)) anotar("dashboard", "plotly", "ok", "") else { ok_dashboard <- FALSE; anotar("dashboard", "plotly", "aviso", r) }
} else anotar("dashboard", "shiny, bslib, plotly, DT", "aviso", "faltan; el script v09 (dashboard) se omitirá")

# ---- 5. Resultado ---------------------------------------------------------------
res <- do.call(rbind, filas)
utils::write.csv(res, file.path(RUTAS$tablas, "entorno_verificacion.csv"), row.names = FALSE, fileEncoding = "UTF-8")
errores <- res[res$estado == "ERROR", ]
ok <- nrow(errores) == 0
message("\n== Resultado ==")
message("Análisis: ", if (ok) "LISTO" else "HAY ERRORES (ver arriba)",
        " | Informes: ", if (ok_informe) "listo" else "se omitirán",
        " | Dashboard: ", if (ok_dashboard) "listo" else "se omitirá",
        "  (detalle en outputs/tablas/entorno_verificacion.csv)")
invisible(list(ok = ok, ok_informe = ok_informe, ok_dashboard = ok_dashboard, detalle = res))
