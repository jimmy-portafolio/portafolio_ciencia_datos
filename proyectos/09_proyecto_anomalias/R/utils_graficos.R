# =============================================================================
# R/utils_graficos.R  —  Funciones de gráficos reutilizables
# =============================================================================
# Requiere haber cargado antes R/00_config.R (usa RUTAS y los colores).

# Tema común para todos los gráficos estáticos del proyecto
tema_proyecto <- function(base_size = 12) {
  ggplot2::theme_minimal(base_size = base_size) +
    ggplot2::theme(
      plot.title       = ggplot2::element_text(face = "bold"),
      plot.subtitle    = ggplot2::element_text(color = "grey30"),
      panel.grid.minor = ggplot2::element_blank()
    )
}

# Guarda un gráfico de ggplot2 en outputs/figuras/ y avisa dónde quedó.
#   grafico : objeto ggplot
#   nombre  : nombre del archivo, p. ej. "v01_pago_histograma.png"
#   ancho, alto : en pulgadas
# Devuelve (invisible) la ruta del archivo.
guardar_figura <- function(grafico, nombre, ancho = 8, alto = 5, dpi = 150) {
  ruta <- file.path(RUTAS$figuras, nombre)
  guardar <- function(g) ggplot2::ggsave(ruta, plot = g, width = ancho, height = alto, dpi = dpi,
                                         bg = "white")
  intento <- tryCatch({ guardar(grafico); NULL }, error = function(e) e)
  if (!is.null(intento)) {
    # Plan B: algunas instalaciones de ggplot2 fallan al dibujar leyendas. Se vuelve a
    # intentar sin leyenda para no detener todo el proyecto, y se avisa con claridad.
    aviso <- conditionMessage(intento)
    intento2 <- tryCatch({ guardar(grafico + ggplot2::theme(legend.position = "none")); NULL },
                         error = function(e) e)
    if (!is.null(intento2)) {
      stop("No se pudo guardar la figura ", nombre, ": ", aviso,
           "\nEjecute source(here::here(\"scripts\", \"00_verificar_entorno.R\")) para diagnosticar ",
           "la instalación de ggplot2.", call. = FALSE)
    }
    warning("La figura ", nombre, " se guardó SIN leyenda porque ggplot2 falló al dibujarla (", aviso,
            "). Ejecute scripts/00_verificar_entorno.R.", call. = FALSE)
  }
  message("Figura guardada: ", ruta)
  invisible(ruta)
}

# -----------------------------------------------------------------------------
# Compatibilidad: barra de color continua (guide_colourbar)
# -----------------------------------------------------------------------------
# En algunas instalaciones (se vio con ggplot2 4.0.4 compilado para una versión
# de R más nueva que la instalada) la barra de color continua falla al dibujarse
# con el error:  no applicable method for `@` applied to an object of class "NULL"
# Eso rompe los mapas de calor (geom_tile + scale_fill_gradient*) de v02, v05,
# v06, v07 y v08. Los datos y los cálculos NO se ven afectados: solo el dibujo
# de la leyenda.
#
# Qué hace este bloque: prueba si la barra de color se dibuja. Si funciona (lo
# normal) no cambia nada. Si falla, busca una leyenda alternativa que sí
# funcione (escala por pasos) y la instala como "guide_colourbar" en el entorno
# global; ggplot2 la usa en lugar de la barra para todas las escalas continuas.
# Para probar la ruta alternativa aunque la barra funcione:
#   options(anomalias.forzar_barra_pasos = TRUE)  antes de cargar este archivo.

.dibuja_ok <- function(guia = NULL) {
  d <- data.frame(x = 1:3, y = 1:3, z = c(0.1, 0.5, 0.9))
  g <- ggplot2::ggplot(d, ggplot2::aes(x = x, y = y, fill = z)) + ggplot2::geom_tile()
  if (!is.null(guia)) g <- g + ggplot2::guides(fill = guia)
  !inherits(try(suppressWarnings(ggplot2::ggplotGrob(g)), silent = TRUE), "try-error")
}

.activar_compat_barra_color <- function() {
  forzar <- isTRUE(getOption("anomalias.forzar_barra_pasos", FALSE))
  genv   <- globalenv()
  # Quita un parche anterior para evaluar la barra original
  for (nm in c("guide_colourbar", "guide_colorbar")) {
    if (exists(nm, envir = genv, inherits = FALSE)) rm(list = nm, envir = genv)
  }
  if (!forzar && .dibuja_ok()) return(invisible("barra de color original"))

  candidatas <- list(
    "escala por pasos (continua)" = function(...) ggplot2::guide_coloursteps(even.steps = FALSE, ...),
    "escala por pasos"            = function(...) ggplot2::guide_coloursteps(...),
    "leyenda de valores"          = function(...) ggplot2::guide_legend(...)
  )
  for (nombre in names(candidatas)) {
    f <- candidatas[[nombre]]
    if (!.dibuja_ok(f())) next
    assign("guide_colourbar", f, envir = genv)
    assign("guide_colorbar",  f, envir = genv)
    if (.dibuja_ok()) {             # prueba extremo a extremo: sin indicar guía
      message("Aviso: la barra de color de ggplot2 falla en esta instalación; ",
              "los mapas de calor usarán: ", nombre, ". (Los resultados no cambian.)")
      return(invisible(nombre))
    }
    rm(list = c("guide_colourbar", "guide_colorbar"), envir = genv)
  }
  warning("La barra de color de ggplot2 falla y ninguna alternativa funcionó. ",
          "Actualice R y reinstale ggplot2/scales/S7.", call. = FALSE)
  invisible(NA_character_)
}
.activar_compat_barra_color()
