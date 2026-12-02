# =============================================================================
# dashboard/app.R  —  Dashboard de detección de anomalías (v09)
# =============================================================================
# Cómo se abre:
#   * Desde RStudio: abre este archivo y pulsa "Run App".
#   * Desde la consola, en la raíz del proyecto:  shiny::runApp("dashboard")
#
# No recalcula nada pesado: lee dashboard/datos/dashboard.rds, que genera
# scripts/v09_dashboard.R con los resultados de v01 a v08. Los gráficos
# interactivos solo cambian de umbral, variable o filtro sobre esas tablas.
# =============================================================================

library(shiny)
library(bslib)
library(plotly)
library(DT)

# Las tablas no se estiran para llenar la tarjeta (evita que se corten o se superpongan)
DTOutput <- function(outputId) DT::DTOutput(outputId, fill = FALSE)

# ---- Datos ------------------------------------------------------------------
RUTA_DATOS <- "datos"
dash <- readRDS(file.path(RUTA_DATOS, "dashboard.rds"))
D    <- dash$datos
TB   <- dash$tablas

COL_NOR <- "#1f77b4"   # normal
COL_ANO <- "#d62728"   # anomalía

NUM_ETIQ <- c(pago = "Pago mensual (Bs)", megas = "Megas", dias_int = "Días de internet por semana",
              dias_redes = "Días de redes por semana")
NOM_CRIT <- c(univariado = "Univariado", mahalanobis = "Mahalanobis", gmm = "GMM", lof = "LOF",
              contextual = "Contextual", coherencia = "Coherencia", colectiva = "Colectiva")
NOM_MET  <- c(uni = "Univariado (máx. |z|)", mv = "Mahalanobis", gmm = "GMM", lof = "LOF (Gower)",
              ctx = "Contextual (residuo)", col = "Colectiva (perfil Si/No)", consenso = "Consenso (promedio)",
              consenso_2_votos = "Consenso (2 votos)")
NOM_TIPO <- c(A_global = "A. Global", B_contextual = "B. Contextual", C_colectiva = "C. Colectiva")

# ---- Funciones de ayuda -----------------------------------------------------
fmt <- function(x, d = 0) formatC(x, format = "f", digits = d, big.mark = ".", decimal.mark = ",")

ES <- list(search = "Buscar:", lengthMenu = "Mostrar _MENU_ filas", info = "_START_ a _END_ de _TOTAL_ filas",
           infoEmpty = "Sin filas", zeroRecords = "Sin resultados",
           paginate = list(previous = "Anterior", `next` = "Siguiente"))

tabla_dt <- function(df, filas = 8, ...) {
  datatable(df, rownames = FALSE, class = "compact stripe hover",
            fillContainer = FALSE, options = list(pageLength = filas, scrollX = TRUE, language = ES, dom = "tip"), ...)
}

etiqueta_fila <- function(df) {
  sprintf("id %s<br>pago %s · megas %s<br>días internet %s · días redes %s",
          df$id_boleta, df$pago, df$megas, df$dias_int, df$dias_redes)
}

# Dispersión con dos trazas: normales (azul) y marcadas (rojo)
dispersion <- function(df, x, y, marca, log_x = FALSE, log_y = FALSE, xlab = x, ylab = y,
                       nombre_marca = "Marcadas") {
  marca <- !is.na(marca) & marca
  n0 <- df[!marca, ]; n1 <- df[marca, ]
  p <- plot_ly()
  p <- add_markers(p, x = n0[[x]], y = n0[[y]], text = etiqueta_fila(n0), hoverinfo = "text",
                   name = "Normales", marker = list(color = COL_NOR, opacity = 0.35, size = 5))
  if (nrow(n1) > 0) {
    p <- add_markers(p, x = n1[[x]], y = n1[[y]], text = etiqueta_fila(n1), hoverinfo = "text",
                     name = paste0(nombre_marca, " (", fmt(nrow(n1)), ")"),
                     marker = list(color = COL_ANO, opacity = 0.85, size = 7))
  }
  layout(p, xaxis = list(title = xlab, type = if (log_x) "log" else "linear"),
         yaxis = list(title = ylab, type = if (log_y) "log" else "linear"),
         legend = list(orientation = "h", y = -0.2), margin = list(t = 10))
}

# Histograma de todas las filas con las marcadas superpuestas en rojo
histograma <- function(x, marca, xlab, linea = NULL, log_y = FALSE) {
  ok <- is.finite(x); x <- x[ok]; marca <- !is.na(marca[ok]) & marca[ok]
  br <- pretty(range(x), 40)
  bins <- list(start = min(br), end = max(br), size = diff(br)[1])
  p <- add_histogram(plot_ly(), x = x, xbins = bins, name = "Todas", marker = list(color = COL_NOR))
  if (any(marca)) p <- add_histogram(p, x = x[marca], xbins = bins, name = paste0("Marcadas (", fmt(sum(marca)), ")"), marker = list(color = COL_ANO))
  p <- layout(p, barmode = "overlay", xaxis = list(title = xlab),
              yaxis = list(title = "Filas", type = if (log_y) "log" else "linear"),
              legend = list(orientation = "h", y = -0.2), margin = list(t = 10))
  if (!is.null(linea)) {
    p <- layout(p, shapes = list(list(type = "line", x0 = linea, x1 = linea, y0 = 0, y1 = 1, yref = "paper",
                                      line = list(color = "black", dash = "dash"))))
  }
  p
}

barras <- function(x, y, color = COL_NOR, xlab = NULL, ylab = NULL, texto = NULL) {
  plot_ly(x = x, y = y, type = "bar", marker = list(color = color), text = texto, textposition = "outside",
          hoverinfo = "x+y") |>
    layout(xaxis = list(title = xlab), yaxis = list(title = ylab), margin = list(t = 10))
}

nota <- function(...) tags$p(class = "text-muted small mb-1", ...)

# ---- Bitácora: lectura de BITACORA.md por versión ---------------------------
BIT <- read.csv(file.path(RUTA_DATOS, "bitacora", "bitacora.csv"), stringsAsFactors = FALSE, encoding = "UTF-8")

secciones_bitacora <- function() {
  lineas <- readLines(file.path(RUTA_DATOS, "bitacora", "BITACORA.md"), warn = FALSE, encoding = "UTF-8")
  en_codigo <- FALSE; res <- list(); actual <- NULL
  for (l in lineas) {
    if (!en_codigo && grepl("^## v[0-9]{2}", l)) {
      actual <- sub("^## (v[0-9]{2}(\\.[0-9]+)?).*", "\\1", l); res[[actual]] <- l; next
    }
    if (grepl("^````", l)) en_codigo <- !en_codigo
    if (!is.null(actual)) res[[actual]] <- c(res[[actual]], l)
  }
  res
}
SEC_BIT <- secciones_bitacora()

# ---- Interfaz ---------------------------------------------------------------
tema <- bs_theme(version = 5, primary = COL_NOR, danger = COL_ANO, base_font = font_collection("Segoe UI", "Helvetica", "Arial", "sans-serif"))

ui <- page_navbar(
  title = "Detección de anomalías",
  theme = tema, fillable = FALSE, lang = "es",
  header = tags$style(HTML("
    .bslib-value-box .value-box-value { font-size: 1.8rem; }
    pre.codigo { max-height: 560px; overflow: auto; font-size: 0.78rem; background: #f6f8fa; padding: 10px; border-radius: 6px; }
    .navbar-nav .nav-link { padding-left: .6rem; padding-right: .6rem; }")),

  # ---- 1. Resumen ----
  nav_panel("Resumen",
    layout_columns(fill = FALSE, col_widths = c(3, 3, 3, 3),
      value_box("Filas analizadas", fmt(nrow(D)), p("Ninguna se elimina: solo se marcan"), theme = "primary"),
      value_box("Confianza alta (3 o más votos)", fmt(sum(D$nivel_confianza == "alta")),
                p(fmt(100 * mean(D$nivel_confianza == "alta"), 1), " % de las filas"), theme = "danger"),
      value_box("Confianza media (2 votos)", fmt(sum(D$nivel_confianza == "media")),
                p(fmt(100 * mean(D$nivel_confianza == "media"), 1), " % de las filas"), theme = "warning"),
      value_box("Marcadas por algún criterio", fmt(sum(D$n_votos >= 1)),
                p(fmt(100 * mean(D$n_votos >= 1), 1), " % de las filas"), theme = "secondary")
    ),
    layout_columns(fill = FALSE, col_widths = c(5, 7),
      card(card_header("Filas por nivel de confianza"), plotlyOutput("res_niveles", height = "300px"),
           nota("Nivel = cuántos de los 7 criterios marcan la fila. Es una prioridad de revisión, no un veredicto.")),
      card(card_header("Las 15 filas más extremas según el consenso"), DTOutput("res_top"))
    ),
    card(card_header("Cómo leer este dashboard"),
         tags$ul(
           tags$li("Cada pestaña corresponde a una fase del proyecto (v03 a v08). Los umbrales y filtros se pueden mover sin recalcular modelos."),
           tags$li("Rojo = marcada como atípica; azul = normal. Una marca es un motivo para revisar la fila, no para borrarla."),
           tags$li("No hay etiquetas reales de anomalías en el dataset: la validación usa anomalías sintéticas que yo diseñé (pestaña Validación)."),
           tags$li("El 54,3 % de las filas tiene 55 megas. No sé qué significa ese valor (¿código por defecto?); por eso se marca pero no se borra."),
           tags$li("La pestaña Bitácora muestra y permite descargar el script exacto de cada versión.")))
  ),

  # ---- 2. Datos y calidad ----
  nav_panel("Datos",
    layout_sidebar(
      sidebar = sidebar(width = 280,
        selectInput("dat_var", "Variable numérica", choices = setNames(names(NUM_ETIQ), NUM_ETIQ)),
        checkboxInput("dat_log", "Escala logarítmica en el eje de filas", FALSE),
        nota("Mira cómo se concentran los valores: los picos son valores repetidos, no atípicos por sí solos.")),
      layout_columns(fill = FALSE, col_widths = c(7, 5),
        card(card_header("Distribución"), plotlyOutput("dat_hist", height = "320px")),
        card(card_header("Porcentaje de «Sí» en las 10 actividades"), plotlyOutput("dat_bin", height = "320px"))),
      layout_columns(fill = FALSE, col_widths = c(7, 5),
        card(card_header("Resumen de las variables numéricas"), DTOutput("dat_resumen")),
        card(card_header("Valores que más se repiten"), DTOutput("dat_repetidos"))),
      card(card_header("Calidad por columna (v01)"), DTOutput("dat_calidad"))
    )),

  # ---- 3. Univariados ----
  nav_panel("Univariados",
    layout_sidebar(
      sidebar = sidebar(width = 280,
        selectInput("uni_var", "Variable", choices = setNames(names(NUM_ETIQ), NUM_ETIQ)),
        selectInput("uni_met", "Método", choices = c("Tukey 1,5·IQR" = "tukey_1_5", "Tukey 3·IQR" = "tukey_3",
                                                    "z con |z| > 2" = "z_2", "z con |z| > 3" = "z_3", "z robusto (mediana y MAD)" = "z_robusto")),
        radioButtons("uni_esc", "Escala", choices = c("Original" = "orig", "log(1 + x)" = "log")),
        nota("En la escala log(1 + x) solo están disponibles pago y megas. El z robusto de megas no se puede calcular porque la MAD es 0 (más de la mitad vale 55).")),
      uiOutput("uni_resumen"),
      layout_columns(fill = FALSE, col_widths = c(7, 5),
        card(card_header("Valores marcados sobre la distribución"), plotlyOutput("uni_hist", height = "320px")),
        card(card_header("Conteos de v03 para esta variable"), DTOutput("uni_conteos"))),
      layout_columns(fill = FALSE, col_widths = c(6, 6),
        card(card_header("Método recomendado por variable"), DTOutput("uni_recom")),
        card(card_header("Prueba de Grubbs y normalidad"), DTOutput("uni_grubbs")))
    )),

  # ---- 4. Multivariado ----
  nav_panel("Mahalanobis",
    layout_sidebar(
      sidebar = sidebar(width = 300,
        selectInput("mv_marca", "Criterio de marca",
                    choices = c("Recomendado (clásica, E1, percentil 95)" = "mv_recomendado",
                                "Clásica E1, χ² con p = 0,999" = "mv_clasica_E1_chi0999",
                                "Clásica E1, percentil 95" = "mv_clasica_E1_p95", "Clásica E1, percentil 99" = "mv_clasica_E1_p99",
                                "Robusta E1, percentil 95" = "mv_robusta_E1_p95", "Robusta E1, percentil 99" = "mv_robusta_E1_p99",
                                "Clásica E2, percentil 95" = "mv_clasica_E2_p95", "Robusta E2, percentil 95" = "mv_robusta_E2_p95",
                                "Robusta E1 sin megas, percentil 95" = "mv_robusta_E1_sin_megas_p95",
                                "Robusta E1 sin megas, percentil 99" = "mv_robusta_E1_sin_megas_p99")),
        selectInput("mv_ejes", "Ejes del gráfico", choices = c("Pago vs megas" = "pm", "Días internet vs días redes" = "dd", "Pago vs días internet" = "pd")),
        checkboxInput("mv_log", "Escala logarítmica", TRUE),
        nota("E1 = 4 variables numéricas estandarizadas (pago y megas en log(1 + x)). E2 = E1 más 8 componentes de las binarias. La robusta (MCD) se vuelve inestable por el 55 repetido de megas.")),
      layout_columns(fill = FALSE, col_widths = c(6, 6),
        card(card_header(textOutput("mv_titulo")), plotlyOutput("mv_disp", height = "360px")),
        card(card_header("Distancia de Mahalanobis² frente a la χ² teórica (E1 clásica)"), plotlyOutput("mv_qq", height = "360px"))),
      layout_columns(fill = FALSE, col_widths = c(6, 6),
        card(card_header("Sensibilidad de la MCD (v04)"), DTOutput("mv_sens")),
        card(card_header("Comparaciones entre variantes (v04)"), DTOutput("mv_comp")))
    )),

  # ---- 5. GMM ----
  nav_panel("Mezclas gaussianas",
    layout_sidebar(
      sidebar = sidebar(width = 280,
        selectInput("gmm_esc", "Escenario del BIC", choices = c("E1", "E2")),
        sliderInput("gmm_pct", "Marcar el X % de filas con menor densidad", min = 1, max = 10, value = 5, step = 0.5),
        nota("Con el 5 % se reproduce la marca recomendada de v05 (E1, G = 3). La densidad baja indica que la fila queda lejos de los grupos.")),
      layout_columns(fill = FALSE, col_widths = c(6, 6),
        card(card_header("Curva BIC según el número de grupos G"), plotlyOutput("gmm_bic", height = "320px")),
        card(card_header("Grupos encontrados (E1, G = 3)"), plotlyOutput("gmm_grupos", height = "320px"))),
      layout_columns(fill = FALSE, col_widths = c(6, 6),
        card(card_header("Log-densidad y umbral elegido"), plotlyOutput("gmm_dens", height = "320px"), textOutput("gmm_conteo")),
        card(card_header("Perfil de cada grupo (v05)"), DTOutput("gmm_perfil"))),
      card(card_header("Resumen y estabilidad (v05)"), DTOutput("gmm_resumen"))
    )),

  # ---- 6. LOF ----
  nav_panel("LOF",
    layout_sidebar(
      sidebar = sidebar(width = 280,
        selectInput("lof_esc", "Escenario", choices = c("E3: 14 variables con distancia de Gower" = "lof_E3",
                                                        "E1: 4 variables numéricas" = "lof_E1", "E2: E1 + componentes binarias" = "lof_E2")),
        sliderInput("lof_umbral", "Marcar filas con LOF mayor que", min = 1, max = 3, value = 1.5, step = 0.05),
        nota("LOF cerca de 1: la fila está en una zona tan densa como sus vecinas. Mucho mayor que 1: está más aislada. En la validación sintética LOF con Gower rindió poco (pestaña Validación).")),
      layout_columns(fill = FALSE, col_widths = c(6, 6),
        card(card_header("Distribución del LOF"), plotlyOutput("lof_hist", height = "320px"), textOutput("lof_conteo")),
        card(card_header("Pago vs megas según el LOF"), plotlyOutput("lof_disp", height = "320px"))),
      layout_columns(fill = FALSE, col_widths = c(6, 6),
        card(card_header("Estabilidad entre valores de minPts (v06)"), DTOutput("lof_estab")),
        card(card_header("Cómo son las filas marcadas (v06)"), DTOutput("lof_perfil")))
    )),

  # ---- 7. Contextuales y colectivas ----
  nav_panel("Contextuales y colectivas",
    navset_card_tab(
      nav_panel("Contextuales (residuo de pago)",
        layout_sidebar(
          sidebar = sidebar(width = 280,
            sliderInput("ctx_u", "Marcar si |residuo robusto| >", min = 1, max = 6, value = 3, step = 0.25),
            nota("Modelo robusto: log(pago) según megas, días y actividades. Un residuo grande es un pago raro dado el contexto de esa fila.")),
          layout_columns(fill = FALSE, col_widths = c(6, 6),
            card(card_header("Pago vs megas"), plotlyOutput("ctx_disp", height = "340px")),
            card(card_header("Residuos robustos"), plotlyOutput("ctx_hist", height = "340px"), textOutput("ctx_conteo"))),
          card(card_header("Filas con mayor residuo (v07)"), DTOutput("ctx_top")))),
      nav_panel("Reglas de coherencia",
        layout_sidebar(
          sidebar = sidebar(width = 280,
            selectInput("coh_regla", "Regla", choices = c("R1: más días de redes que de internet" = "regla_R1", "R1 fuerte (brecha de 3 días o más)" = "regla_R1_fuerte",
                                                          "R2" = "regla_R2", "R3" = "regla_R3", "R4" = "regla_R4", "Coherencia fuerte (reglas combinadas)" = "coherencia_fuerte")),
            nota("Se añade un pequeño desplazamiento aleatorio solo para ver los puntos apilados; los datos no cambian.")),
          layout_columns(fill = FALSE, col_widths = c(6, 6),
            card(card_header("Días de internet vs días de redes"), plotlyOutput("coh_disp", height = "340px")),
            card(card_header("Descripción de las reglas (v07)"), DTOutput("coh_tabla"))))),
      nav_panel("Colectivas (perfiles Si/No)",
        layout_columns(fill = FALSE, col_widths = c(6, 6),
          card(card_header("Número de actividades con «Sí» y perfiles raros"), plotlyOutput("col_act", height = "340px")),
          card(card_header("Perfiles Si/No poco frecuentes (v07)"), DTOutput("col_perfiles"))),
        layout_columns(fill = FALSE, col_widths = c(6, 6),
          card(card_header("Conteos colectivos (v07)"), DTOutput("col_conteos")),
          card(card_header("Sensibilidad de DBSCAN (v07)"), DTOutput("col_dbscan"))))
    )),

  # ---- 8. Consenso ----
  nav_panel("Consenso",
    layout_sidebar(
      sidebar = sidebar(width = 300,
        checkboxGroupInput("con_crit", "Criterios que cuentan como voto", choices = setNames(paste0("voto_", names(NOM_CRIT)), NOM_CRIT),
                           selected = paste0("voto_", names(NOM_CRIT))),
        sliderInput("con_min", "Votos mínimos para marcar", min = 1, max = 7, value = 3, step = 1),
        downloadButton("con_descarga", "Descargar filas marcadas (CSV)"),
        nota("Con los 7 criterios y 3 votos se obtiene la confianza alta. Si quitas criterios, el máximo de votos baja.")),
      uiOutput("con_cajas"),
      layout_columns(fill = FALSE, col_widths = c(6, 6),
        card(card_header("Filas marcadas con la regla elegida"), plotlyOutput("con_disp", height = "340px")),
        card(card_header("Cuántos criterios marcan cada fila"), plotlyOutput("con_votos", height = "340px"))),
      layout_columns(fill = FALSE, col_widths = c(6, 6),
        card(card_header("Acuerdo entre criterios (Jaccard)"), plotlyOutput("con_jac", height = "380px"),
             nota("0 = no comparten ninguna fila; 1 = marcan exactamente las mismas. Los valores bajos indican que cada método encuentra filas distintas.")),
        card(card_header("Filas que marca cada criterio"), plotlyOutput("con_crit_bar", height = "380px"))),
      card(card_header("Filas marcadas (ordenadas por puntuación de consenso)"), DTOutput("con_tabla"))
    )),

  # ---- 9. Validación ----
  nav_panel("Validación",
    layout_sidebar(
      sidebar = sidebar(width = 280,
        selectInput("val_tasa", "Anomalías inyectadas (% de las filas)", choices = c("1 %" = 0.01, "2 %" = 0.02, "5 %" = 0.05), selected = 0.02),
        selectInput("val_metrica", "Métrica", choices = c("PR-AUC" = "pr_auc", "ROC-AUC" = "roc_auc", "F1 (5 % superior)" = "f1_5pct",
                                                          "Exhaustividad (5 % superior)" = "exhaustividad_5pct", "Precisión (5 % superior)" = "precision_5pct")),
        nota("Se añaden filas sintéticas de 3 tipos (global, contextual y colectiva) y se mide cuántas encuentra cada método. 5 repeticiones por tasa.")),
      card(class = "border-warning", card_header("Lee esto antes de interpretar"),
           tags$ul(class = "mb-0 small",
             tags$li("Las anomalías sintéticas son un diseño mío; con otros diseños los resultados cambiarían."),
             tags$li("Las filas reales pueden contener anomalías verdaderas, que aquí cuentan como falsos positivos: la precisión es un mínimo."),
             tags$li("LOF con Gower rinde casi como el azar: detecta otro tipo de rareza, no necesariamente es inútil."))),
      layout_columns(fill = FALSE, col_widths = c(6, 6),
        card(card_header("Resultado por método"), plotlyOutput("val_barras", height = "360px")),
        card(card_header("Qué fracción de cada tipo encuentra cada método"), plotlyOutput("val_tipo", height = "360px"))),
      layout_columns(fill = FALSE, col_widths = c(5, 7),
        card(card_header("Matriz de confusión media (2 % inyectado)"), DTOutput("val_conf")),
        card(card_header("Regresión logística sobre las filas marcadas por el consenso"), DTOutput("val_glm"),
             nota("Es circular (la marca sale de las mismas variables): describe a las filas marcadas, no valida la detección.")))
    )),

  # ---- 10. Bitácora ----
  nav_panel("Bitácora",
    layout_columns(fill = FALSE, col_widths = c(12),
      card(card_header("Versiones registradas"), DTOutput("bit_tabla"),
           nota("Cada versión es inmutable: su script se guarda con una huella md5 y las correcciones se registran como versión nueva (por ejemplo v07.1)."),
           div(downloadButton("bit_csv", "bitacora.csv"), downloadButton("bit_md", "BITACORA.md (con todos los scripts)")))),
    card(card_header("Detalle de una versión"),
         selectInput("bit_ver", "Versión", choices = BIT$version, selected = BIT$version[nrow(BIT)], width = "280px"),
         uiOutput("bit_integridad"),
         navset_tab(
           nav_panel("Ficha", uiOutput("bit_ficha")),
           nav_panel("Script de esta versión", downloadButton("bit_script", "Descargar este script"), uiOutput("bit_codigo")),
           nav_panel("app.R del dashboard", uiOutput("bit_app"))))),

  # ---- 11. Metodología ----
  nav_panel("Metodología",
    accordion(open = FALSE,
      accordion_panel("Datos y escenarios",
        p("Base de 5.032 boletas con un identificador, 4 variables numéricas (pago mensual, megas, días de internet y días de redes) y 10 actividades Sí/No. No hay valores perdidos."),
        tags$ul(
          tags$li("E1: las 4 numéricas estandarizadas, con log(1 + x) en pago y megas."),
          tags$li("E2: E1 más 8 componentes principales de las 10 binarias."),
          tags$li("E3: las 14 variables originales, comparadas con la distancia de Gower."),
          tags$li("Muchas filas son idénticas, así que LOF y DBSCAN trabajan sobre perfiles únicos (ponderados por su frecuencia cuando hace falta).")),
        p("Un valor, 55 megas, aparece en el 54,3 % de las filas. Se desconoce su significado; se marca y nunca se elimina.")),
      accordion_panel("Univariado (v03)",
        p("Reglas de Tukey (1,5 y 3 veces el IQR), puntuación z (|z| > 2 y > 3), z robusto con mediana y MAD, y prueba de Grubbs. Se usan en la escala original y con log(1 + x). Sirven para encontrar valores extremos de una sola variable; no ven combinaciones raras.")),
      accordion_panel("Mahalanobis (v04)",
        p("Distancia al centro teniendo en cuenta la correlación entre variables, comparada con la χ². Se probó la versión clásica y la robusta (MCD). La MCD se degenera por el 55 repetido de megas, por eso la marca recomendada es la clásica.")),
      accordion_panel("Mezclas gaussianas (v05)",
        p("Modelo de mezcla ajustado con mclust. El número de grupos se elige con la regla del codo sobre el BIC. Se marcan las filas con menor log-densidad (las que quedan lejos de todos los grupos).")),
      accordion_panel("LOF (v06)",
        p("Factor de densidad local: compara la densidad de una fila con la de sus vecinas. Se aplicó con distancia de Gower sobre perfiles únicos y minPts = 30, elegido por estabilidad entre valores.")),
      accordion_panel("Contextuales y colectivas (v07)",
        p("Contextual: regresión robusta de log(pago) sobre megas, días y actividades; un residuo grande es un pago raro para ese contexto. Coherencia: reglas lógicas, como más días de redes que de internet. Colectiva: perfiles Si/No poco frecuentes y grupos pequeños o ruido con DBSCAN ponderado por frecuencia.")),
      accordion_panel("Consenso y validación (v08)",
        p("La puntuación de consenso es el promedio de los percentiles de 6 métodos. El nivel de confianza cuenta los votos de 7 criterios (alta: 3 o más; media: 2; baja: 1; ninguna: 0)."),
        p("La validación inyecta filas sintéticas de tres tipos (global, contextual y colectiva) en tasas de 1, 2 y 5 % con 5 repeticiones y mide PR-AUC, ROC-AUC, precisión, exhaustividad y F1 al marcar el 5 % superior de cada puntuación.")),
      accordion_panel("Límites del análisis",
        tags$ul(
          tags$li("No hay etiquetas reales de anomalías: todo se valida con anomalías sintéticas o con acuerdo entre métodos."),
          tags$li("Una anomalía puede ser un dato válido pero raro (por ejemplo, un plan de internet muy grande)."),
          tags$li("Ninguna fila se elimina: la decisión final es de quien conoce el contexto de los datos."),
          tags$li("El significado del 55 en megas sigue sin confirmar."))),
      accordion_panel("Cómo reproducir",
        p("Abre proyecto_anomalias.Rproj y ejecuta scripts/00_ejecutar_todo.R: corre todas las versiones en orden y verifica la bitácora. Para abrir este dashboard: shiny::runApp(\"dashboard\")."))
    ))
)

# ---- Servidor ---------------------------------------------------------------
server <- function(input, output, session) {

  # ---- Resumen ----
  output$res_niveles <- renderPlotly({
    t <- table(D$nivel_confianza)
    barras(names(t), as.integer(t), color = c(COL_ANO, "#ff7f0e", "#aec7e8", COL_NOR), xlab = "Nivel de confianza", ylab = "Filas",
           texto = fmt(as.integer(t)))
  })
  output$res_top <- renderDT({
    top <- D[order(D$rango_consenso), ][1:15, c("rango_consenso", "id_boleta", "pago", "megas", "dias_int", "dias_redes", "n_votos", "metodos_que_marcan")]
    tabla_dt(top, filas = 5)
  })

  # ---- Datos ----
  output$dat_hist <- renderPlotly({
    plot_ly(x = D[[input$dat_var]], type = "histogram", marker = list(color = COL_NOR)) |>
      layout(xaxis = list(title = NUM_ETIQ[[input$dat_var]]),
             yaxis = list(title = "Filas", type = if (input$dat_log) "log" else "linear"), margin = list(t = 10))
  })
  output$dat_bin <- renderPlotly({
    pct <- sapply(dash$columnas_binarias, function(v) 100 * mean(D[[v]] == "Si"))
    pct <- sort(pct)
    plot_ly(x = round(pct, 1), y = names(pct), type = "bar", orientation = "h", marker = list(color = COL_NOR), hoverinfo = "x+y") |>
      layout(xaxis = list(title = "% de «Sí»"), yaxis = list(title = "", categoryorder = "array", categoryarray = names(pct)),
             margin = list(t = 10))
  })
  output$dat_resumen <- renderDT({
    t <- TB$v01_resumen_numericas
    tabla_dt(t[, c("alias", "minimo", "q1", "mediana", "q3", "maximo", "media", "desv_est", "moda", "pct_moda")] |>
               transform(media = round(media, 1), desv_est = round(desv_est, 1)), filas = 4)
  })
  output$dat_repetidos <- renderDT(tabla_dt(TB$v01_valores_repetidos, filas = 6))
  output$dat_calidad <- renderDT(tabla_dt(TB$v01_calidad_columnas, filas = 8))

  # ---- Univariados ----
  uni_col <- reactive({
    v <- input$uni_var; esc <- input$uni_esc
    validate(need(esc == "orig" || v %in% c("pago", "megas"), "La escala log(1 + x) solo existe para pago y megas."))
    nm <- paste0(v, "__", input$uni_met, if (esc == "log") "_log" else "")
    validate(need(nm %in% names(D), "Este método no está disponible en esa escala."))
    nm
  })
  output$uni_resumen <- renderUI({
    nm <- uni_col(); x <- D[[nm]]
    n_na <- sum(is.na(x))
    layout_columns(fill = FALSE, col_widths = c(4, 4, 4),
      value_box("Filas marcadas", fmt(sum(x, na.rm = TRUE)), p(fmt(100 * mean(x, na.rm = TRUE), 2), " % de las filas"), theme = "danger"),
      value_box("Filas no evaluables", fmt(n_na), p(if (n_na > 0) "El método no se pudo calcular (MAD = 0)" else "Todas se evaluaron"), theme = "secondary"),
      value_box("Variable", NUM_ETIQ[[input$uni_var]], p(nm), theme = "primary"))
  })
  output$uni_hist <- renderPlotly({
    nm <- uni_col(); v <- D[[input$uni_var]]
    if (input$uni_esc == "log") v <- log1p(v)
    histograma(v, D[[nm]], if (input$uni_esc == "log") paste0("log(1 + ", input$uni_var, ")") else NUM_ETIQ[[input$uni_var]], log_y = TRUE)
  })
  output$uni_conteos <- renderDT({
    t <- TB$v03_conteos_por_metodo
    tabla_dt(t[t$variable == input$uni_var, c("escala", "metodo", "n_marcadas", "pct_marcadas", "limite_inferior", "limite_superior")], filas = 8)
  })
  output$uni_recom <- renderDT({
    t <- TB$v03_metodo_recomendado
    t$justificacion <- ifelse(nchar(t$justificacion) > 90, paste0(substr(t$justificacion, 1, 90), "…"), t$justificacion)
    tabla_dt(t, filas = 4)
  })
  output$uni_grubbs <- renderDT(tabla_dt(TB$v03_grubbs_normalidad, filas = 4))

  # ---- Multivariado ----
  ejes_mv <- reactive(switch(input$mv_ejes, pm = c("pago", "megas"), dd = c("dias_int", "dias_redes"), pd = c("pago", "dias_int")))
  output$mv_titulo <- renderText({
    paste0("Filas marcadas: ", fmt(sum(D[[input$mv_marca]], na.rm = TRUE)), " (NA = método no válido)")
  })
  output$mv_disp <- renderPlotly({
    e <- ejes_mv(); log_ok <- input$mv_log && input$mv_ejes != "dd"
    dispersion(D, e[1], e[2], D[[input$mv_marca]], log_x = log_ok, log_y = log_ok, xlab = NUM_ETIQ[[e[1]]], ylab = NUM_ETIQ[[e[2]]])
  })
  output$mv_qq <- renderPlotly({
    d2 <- sort(D$d2_clasica_E1); n <- length(d2)
    teo <- qchisq((seq_len(n) - 0.5) / n, df = 4)
    plot_ly(x = teo, y = d2, type = "scatter", mode = "markers", marker = list(color = COL_NOR, size = 4, opacity = 0.5),
            name = "Filas", hoverinfo = "x+y") |>
      add_lines(x = range(teo), y = range(teo), line = list(color = COL_ANO, dash = "dash"), name = "Si fuera normal") |>
      layout(xaxis = list(title = "Cuantil teórico χ² (4 g.l.)"), yaxis = list(title = "Distancia² observada"),
             legend = list(orientation = "h", y = -0.2), margin = list(t = 10))
  })
  output$mv_sens <- renderDT({
    t <- TB$v04_sensibilidad_mcd
    tabla_dt(t[, c("escenario", "alpha", "mcd_valido", "n_sobre_chi_0975", "n_sobre_chi_0999", "etiqueta_valido")], filas = 6)
  })
  output$mv_comp <- renderDT(tabla_dt(TB$v04_comparacion_metodos, filas = 6))

  # ---- GMM ----
  output$gmm_bic <- renderPlotly({
    b <- TB$v05_curva_bic; b <- b[b$escenario == input$gmm_esc, ]
    plot_ly(b, x = ~G, y = ~bic, type = "scatter", mode = "lines+markers", color = I(COL_NOR), text = ~paste0("modelo ", modelo), hoverinfo = "x+y+text") |>
      layout(xaxis = list(title = "Número de grupos G", dtick = 1), yaxis = list(title = "BIC (mayor es mejor)"), margin = list(t = 10))
  })
  output$gmm_grupos <- renderPlotly({
    g <- factor(D$grupo_E1); cols <- c("#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b")
    p <- plot_ly()
    for (i in seq_along(levels(g))) {
      s <- D[g == levels(g)[i], ]
      p <- add_markers(p, x = s$pago, y = s$megas, text = etiqueta_fila(s), hoverinfo = "text", name = paste("Grupo", levels(g)[i]),
                       marker = list(color = cols[i], opacity = 0.4, size = 5))
    }
    layout(p, xaxis = list(title = "Pago mensual (Bs)", type = "log"), yaxis = list(title = "Megas", type = "log"),
           legend = list(orientation = "h", y = -0.2), margin = list(t = 10))
  })
  gmm_umbral <- reactive(quantile(D$log_densidad_E1, input$gmm_pct / 100, na.rm = TRUE))
  output$gmm_dens <- renderPlotly({
    histograma(D$log_densidad_E1, D$log_densidad_E1 <= gmm_umbral(), "Log-densidad bajo el modelo (E1)", linea = gmm_umbral())
  })
  output$gmm_conteo <- renderText(paste0("Con el ", input$gmm_pct, " %: ", fmt(sum(D$log_densidad_E1 <= gmm_umbral(), na.rm = TRUE)), " filas marcadas (umbral = ", fmt(gmm_umbral(), 2), ")."))
  output$gmm_perfil <- renderDT(tabla_dt(TB$v05_perfil_grupos_E1, filas = 4))
  output$gmm_resumen <- renderDT(tabla_dt(TB$v05_resumen_gmm, filas = 4))

  # ---- LOF ----
  output$lof_hist <- renderPlotly({
    x <- D[[input$lof_esc]]
    histograma(x, x > input$lof_umbral, "LOF", linea = input$lof_umbral, log_y = TRUE)
  })
  output$lof_conteo <- renderText({
    x <- D[[input$lof_esc]]
    paste0("LOF > ", input$lof_umbral, ": ", fmt(sum(x > input$lof_umbral, na.rm = TRUE)), " filas (", fmt(100 * mean(x > input$lof_umbral, na.rm = TRUE), 1), " %).")
  })
  output$lof_disp <- renderPlotly({
    x <- D[[input$lof_esc]]
    plot_ly(x = D$pago, y = D$megas, type = "scatter", mode = "markers", text = paste0(etiqueta_fila(D), "<br>LOF ", round(x, 2)), hoverinfo = "text",
            marker = list(color = x, colorscale = list(c(0, "#ffffb2"), c(0.5, "#fd8d3c"), c(1, "#bd0026")), cmin = 1, cmax = 2.5, size = 6, opacity = 0.6, showscale = TRUE, colorbar = list(title = "LOF"))) |>
      layout(xaxis = list(title = "Pago mensual (Bs)", type = "log"), yaxis = list(title = "Megas", type = "log"), margin = list(t = 10))
  })
  output$lof_estab <- renderDT({
    t <- TB$v06_estabilidad_minpts; t <- t[t$minPts_a != t$minPts_b, ]
    tabla_dt(t, filas = 6)
  })
  output$lof_perfil <- renderDT(tabla_dt(TB$v06_perfil_filas_marcadas, filas = 6))

  # ---- Contextuales ----
  ctx_marca <- reactive(abs(D$residuo_rlm) > input$ctx_u)
  output$ctx_disp <- renderPlotly(dispersion(D, "pago", "megas", ctx_marca(), log_x = TRUE, log_y = TRUE, xlab = "Pago mensual (Bs)", ylab = "Megas"))
  output$ctx_hist <- renderPlotly({
    r <- D$residuo_rlm
    p <- histograma(r, ctx_marca(), "Residuo robusto de log(pago)")
    layout(p, shapes = list(list(type = "line", x0 = -input$ctx_u, x1 = -input$ctx_u, y0 = 0, y1 = 1, yref = "paper", line = list(color = "black", dash = "dash")),
                            list(type = "line", x0 = input$ctx_u, x1 = input$ctx_u, y0 = 0, y1 = 1, yref = "paper", line = list(color = "black", dash = "dash"))))
  })
  output$ctx_conteo <- renderText(paste0("|residuo| > ", input$ctx_u, ": ", fmt(sum(ctx_marca(), na.rm = TRUE)), " filas."))
  output$ctx_top <- renderDT(tabla_dt(TB$v07_casos_contextuales_extremos, filas = 6))

  # ---- Coherencia ----
  output$coh_disp <- renderPlotly({
    set.seed(1)
    d <- D; d$dias_int_j <- d$dias_int + runif(nrow(d), -0.18, 0.18); d$dias_redes_j <- d$dias_redes + runif(nrow(d), -0.18, 0.18)
    dispersion(d, "dias_int_j", "dias_redes_j", d[[input$coh_regla]], xlab = "Días de internet por semana", ylab = "Días de redes por semana")
  })
  output$coh_tabla <- renderDT(tabla_dt(TB$v07_reglas_coherencia, filas = 8))

  # ---- Colectivas ----
  output$col_act <- renderPlotly({
    t <- as.data.frame(table(actividades = D$n_actividades_si, raro = ifelse(D$perfil_si_no_raro, "Perfil raro", "Perfil habitual")))
    plot_ly(t, x = ~actividades, y = ~Freq, color = ~raro, colors = c("Perfil habitual" = COL_NOR, "Perfil raro" = COL_ANO), type = "bar") |>
      layout(barmode = "stack", xaxis = list(title = "Actividades con «Sí» (de 10)"), yaxis = list(title = "Filas", type = "log"),
             legend = list(orientation = "h", y = -0.2), margin = list(t = 10))
  })
  output$col_perfiles <- renderDT(tabla_dt(TB$v07_perfiles_si_no_raros, filas = 6))
  output$col_conteos <- renderDT(tabla_dt(TB$v07_colectivas_conteos, filas = 6))
  output$col_dbscan <- renderDT(tabla_dt(TB$v07_dbscan_sensibilidad, filas = 6))

  # ---- Consenso ----
  con_votos <- reactive({
    validate(need(length(input$con_crit) > 0, "Elige al menos un criterio."))
    rowSums(D[, input$con_crit, drop = FALSE])
  })
  con_marca <- reactive(con_votos() >= input$con_min)
  observeEvent(input$con_crit, {
    mx <- max(1, length(input$con_crit))
    updateSliderInput(session, "con_min", max = mx, value = min(input$con_min, mx))
  }, ignoreNULL = FALSE)
  output$con_cajas <- renderUI({
    m <- con_marca()
    layout_columns(fill = FALSE, col_widths = c(4, 4, 4),
      value_box("Filas marcadas", fmt(sum(m)), p(fmt(100 * mean(m), 1), " % de las filas"), theme = "danger"),
      value_box("Regla", paste0(input$con_min, " o más votos"), p("de ", length(input$con_crit), " criterios elegidos"), theme = "primary"),
      value_box("Filas sin ningún voto", fmt(sum(con_votos() == 0)), p("No marcadas por ningún criterio elegido"), theme = "secondary"))
  })
  output$con_disp <- renderPlotly(dispersion(D, "pago", "megas", con_marca(), log_x = TRUE, log_y = TRUE, xlab = "Pago mensual (Bs)", ylab = "Megas"))
  output$con_votos <- renderPlotly({
    t <- table(factor(con_votos(), levels = 0:max(1, length(input$con_crit))))
    barras(names(t), as.integer(t), color = ifelse(as.integer(names(t)) >= input$con_min, COL_ANO, COL_NOR), xlab = "Criterios que marcan la fila", ylab = "Filas (escala log)",
           texto = fmt(as.integer(t))) |> layout(yaxis = list(type = "log", title = "Filas (escala log)"))
  })
  output$con_jac <- renderPlotly({
    a <- TB$v08_acuerdo_jaccard; nn <- unique(a$criterio_a)
    m <- matrix(a$jaccard, nrow = length(nn), byrow = TRUE, dimnames = list(nn, nn))
    plot_ly(x = nn, y = nn, z = m, type = "heatmap", colorscale = list(c(0, "white"), c(1, COL_NOR)), zmin = 0, zmax = 1,
            text = round(m, 2), texttemplate = "%{text}", hovertemplate = "%{y} y %{x}: %{z:.2f}<extra></extra>") |>
      layout(yaxis = list(autorange = "reversed"), margin = list(t = 10))
  })
  output$con_crit_bar <- renderPlotly({
    t <- TB$v08_filas_por_criterio
    barras(t$criterio, t$n_filas, xlab = NULL, ylab = "Filas marcadas", texto = paste0(fmt(t$n_filas), " (", fmt(t$pct_filas, 1), " %)"))
  })
  con_tabla_datos <- reactive({
    s <- D[con_marca(), c("rango_consenso", "id_boleta", "pago", "megas", "dias_int", "dias_redes", "score_consenso", "n_votos", "nivel_confianza", "metodos_que_marcan")]
    s$votos_elegidos <- con_votos()[con_marca()]
    s[order(s$rango_consenso), ]
  })
  output$con_tabla <- renderDT(tabla_dt(con_tabla_datos(), filas = 10))
  output$con_descarga <- downloadHandler(
    filename = function() "filas_marcadas_consenso.csv",
    content = function(file) write.csv(con_tabla_datos(), file, row.names = FALSE, fileEncoding = "UTF-8"))

  # ---- Validación ----
  output$val_barras <- renderPlotly({
    v <- TB$v08_validacion_resumen; v <- v[abs(v$tasa - as.numeric(input$val_tasa)) < 1e-9, ]
    y <- v[[input$val_metrica]]
    sd <- if (input$val_metrica == "pr_auc") v$pr_auc_sd else if (input$val_metrica == "f1_5pct") v$f1_5pct_sd else NULL
    nm <- ifelse(v$metodo %in% names(NOM_MET), NOM_MET[v$metodo], v$metodo)
    o <- order(y, decreasing = TRUE)
    p <- plot_ly(x = factor(nm[o], levels = nm[o]), y = y[o], type = "bar", marker = list(color = ifelse(grepl("^consenso", v$metodo[o]), COL_ANO, COL_NOR)),
                 error_y = if (!is.null(sd)) list(type = "data", array = sd[o], color = "black") else NULL,
                 hovertemplate = "%{x}<br>%{y:.3f}<extra></extra>")
    layout(p, xaxis = list(title = "", tickangle = -35), yaxis = list(title = input$val_metrica), margin = list(t = 10, b = 110))
  })
  output$val_tipo <- renderPlotly({
    v <- TB$v08_validacion_por_tipo; v <- v[abs(v$tasa - as.numeric(input$val_tasa)) < 1e-9, ]
    v$metodo_n <- factor(ifelse(v$metodo %in% names(NOM_MET), NOM_MET[v$metodo], v$metodo), levels = unname(NOM_MET))
    v$tipo_n <- NOM_TIPO[v$tipo]
    plot_ly(v, x = ~metodo_n, y = ~exhaustividad, color = ~tipo_n, colors = c("#1f77b4", "#ff7f0e", "#2ca02c"), type = "bar") |>
      layout(barmode = "group", xaxis = list(title = "", tickangle = -35), yaxis = list(title = "Exhaustividad (5 % superior)", range = c(0, 1.05)),
             legend = list(orientation = "h", y = 1.12), margin = list(t = 10, b = 110))
  })
  output$val_conf <- renderDT({
    t <- TB$v08_matriz_confusion_media
    t$metodo <- ifelse(t$metodo %in% names(NOM_MET), NOM_MET[t$metodo], t$metodo)
    names(t) <- c("Método", "Verdaderos positivos", "Falsos positivos", "Falsos negativos", "Verdaderos negativos")
    tabla_dt(t, filas = 4)
  })
  output$val_glm <- renderDT({
    t <- TB$v08_regresion_pseudoetiquetas
    t$p_valor <- formatC(t$p_valor, format = "g", digits = 3)
    tabla_dt(t, filas = 8)
  })

  # ---- Bitácora ----
  output$bit_tabla <- renderDT({
    t <- BIT[, c("version", "fecha_hora", "titulo", "n_lineas", "lineas_anadidas", "lineas_eliminadas", "n_cambios", "md5")]
    tabla_dt(t, filas = 12)
  })
  fila_bit <- reactive(BIT[BIT$version == input$bit_ver, ])
  ruta_script <- reactive(file.path(RUTA_DATOS, "bitacora", "versiones", fila_bit()$archivo))
  output$bit_integridad <- renderUI({
    f <- fila_bit(); ok <- file.exists(ruta_script()) && identical(unname(tools::md5sum(ruta_script())), f$md5)
    div(class = if (ok) "text-success small" else "text-danger small",
        if (ok) paste0("✔ El script coincide con la huella md5 registrada (", f$md5, ").") else "✘ El script no coincide con su md5: la versión fue modificada.")
  })
  output$bit_ficha <- renderUI({
    s <- SEC_BIT[[input$bit_ver]]
    validate(need(!is.null(s), "No se encontró la ficha en BITACORA.md."))
    fin <- grep("^- Código completo de esta versión", s)[1]
    if (!is.na(fin)) s <- s[seq_len(fin - 1)]
    s <- s[-1]
    HTML(commonmark::markdown_html(paste(s, collapse = "\n")))
  })
  output$bit_codigo <- renderUI({
    validate(need(file.exists(ruta_script()), "No se encontró el script de esta versión."))
    tags$pre(class = "codigo", tags$code(paste(readLines(ruta_script(), warn = FALSE, encoding = "UTF-8"), collapse = "\n")))
  })
  output$bit_app <- renderUI({
    ruta <- file.path(RUTA_DATOS, "bitacora", "versiones", paste0(input$bit_ver, "_app_dashboard.R"))
    if (!file.exists(ruta)) return(p(class = "text-muted", "Esta versión no incluye código del dashboard (la app nace en v09)."))
    tagList(downloadButton("bit_app_desc", "Descargar app.R de esta versión"),
            tags$pre(class = "codigo", tags$code(paste(readLines(ruta, warn = FALSE, encoding = "UTF-8"), collapse = "\n"))))
  })
  output$bit_app_desc <- downloadHandler(
    filename = function() paste0(input$bit_ver, "_app_dashboard.R"),
    content = function(file) file.copy(file.path(RUTA_DATOS, "bitacora", "versiones", paste0(input$bit_ver, "_app_dashboard.R")), file, overwrite = TRUE))
  output$bit_script <- downloadHandler(filename = function() fila_bit()$archivo, content = function(file) file.copy(ruta_script(), file, overwrite = TRUE))
  output$bit_csv <- downloadHandler(filename = function() "bitacora.csv", content = function(file) file.copy(file.path(RUTA_DATOS, "bitacora", "bitacora.csv"), file, overwrite = TRUE))
  output$bit_md  <- downloadHandler(filename = function() "BITACORA.md", content = function(file) file.copy(file.path(RUTA_DATOS, "bitacora", "BITACORA.md"), file, overwrite = TRUE))
}

shinyApp(ui, server)
