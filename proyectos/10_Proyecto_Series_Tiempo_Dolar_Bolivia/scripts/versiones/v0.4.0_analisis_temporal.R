# =============================================================================
# ARCHIVO:   scripts/versiones/v0.4.0_analisis_temporal.R
# VERSIÓN:   0.4.0  (Etapa 4: análisis estadístico de la serie de tiempo)
# FECHA:     2026-11-27
# OBJETIVO:  Estudiar las propiedades temporales del punto medio del paralelo
#            para decidir con evidencia qué modelos tienen sentido en la Etapa 5:
#            estacionariedad, diferenciación, autocorrelación, estacionalidad,
#            cambios de nivel, variabilidad y normalidad de los cambios.
#
# QUÉ HACE (resumen):
#   1. Lee serie_temporal.csv (v0.2.0) y define la partición cronológica 70/15/15.
#   2. Pruebas de estacionariedad (ADF y KPSS) sobre el nivel, su primera
#      diferencia, el logaritmo y el retorno logarítmico.
#   3. Número de diferenciaciones sugerido (forecast::ndiffs).
#   4. ACF y PACF del nivel, de la diferencia y de su tamaño (volatilidad);
#      prueba de Ljung-Box (¿hay memoria?).
#   5. Descomposición STL y fuerza de la tendencia y de la estacionalidad.
#   6. Efecto del día de la semana (ANOVA y Kruskal-Wallis).
#   7. Puntos de quiebre en el nivel (strucchange), variabilidad según el nivel,
#      normalidad de los cambios (Jarque-Bera) y estabilidad entre particiones.
#   8. Pruebas de funcionamiento.
#
# QUÉ NO HACE: no ajusta modelos de pronóstico, no modifica datos y no atribuye
#              causas económicas o políticas. Las pruebas orientan decisiones; no
#              las toman por sí solas. Las pruebas inferenciales usan, por
#              defecto, SOLO el conjunto de entrenamiento (BASE_INFERENCIA).
#
# FUNCIONALIDADES INCORPORADAS: análisis temporal completo (11 tablas, 11 gráficos).
# CORRECCIONES RESPECTO A v0.3.0: ninguna en resultados. Solo la prueba interna de
#   versión de v0.3.0 ahora acepta un config.R posterior (antes exigía igualdad).
#
# ARCHIVOS QUE USA:    configuracion/config.R, datos/procesados/serie_temporal.csv
# ARCHIVOS QUE GENERA: resultados/tablas/v0.4.0_*.csv, resultados/graficos/v0.4.0_*.png
#
# PAQUETES: readr, dplyr, tidyr, lubridate, ggplot2, scales, tseries, forecast, strucchange
# REQUIERE: R 4.1 o superior.
#
# CÓMO EJECUTARLO EN RSTUDIO:
#   1. File > Open Project... > Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj
#   2. Abrir este archivo y presionar "Source" (Ctrl + Shift + S).
# =============================================================================


# =============================================================================
# 0. PREPARACIÓN
# =============================================================================
VERSION_SCRIPT <- "0.4.0"
inicio_ejecucion <- Sys.time()

.carpeta <- normalizePath(getwd(), winslash = "/", mustWork = TRUE)
repeat {
  if (file.exists(file.path(.carpeta, "configuracion", "config.R"))) break
  .padre <- dirname(.carpeta)
  if (identical(.padre, .carpeta)) {
    stop("No se encontró 'configuracion/config.R'. En RStudio use File > Open Project... ",
         "y abra 'Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj'.", call. = FALSE)
  }
  .carpeta <- .padre
}
source(file.path(.carpeta, "configuracion", "config.R"), encoding = "UTF-8")
rm(list = ls(pattern = "^\\.(carpeta|padre)$", all.names = TRUE))

verificar_paquetes(c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales",
                     "tseries", "forecast", "strucchange"))
suppressPackageStartupMessages({
  library(readr); library(dplyr); library(tidyr)
  library(lubridate); library(ggplot2); library(scales)
})
crear_directorios_proyecto()
message("== Análisis temporal v", VERSION_SCRIPT, " iniciado: ", format(inicio_ejecucion), " ==")

# --- Funciones auxiliares ------------------------------------------------------
guardar_tabla <- function(tabla, nombre) {
  ruta <- file.path(DIR_TABLAS, paste0("v", VERSION_SCRIPT, "_", nombre, ".csv"))
  tabla <- dplyr::mutate(tabla, dplyr::across(dplyr::where(~ inherits(.x, "Date")), as.character))
  readr::write_csv(tabla, ruta, na = "")
  message("  [tabla]   ", basename(ruta), "  (", nrow(tabla), " filas)")
  invisible(ruta)
}
.graficos_guardados <- character(0)
guardar_grafico <- function(grafico, nombre, ancho = GRAFICO_ANCHO_PULGADAS, alto = GRAFICO_ALTO_PULGADAS) {
  ruta <- file.path(DIR_GRAFICOS, paste0("v", VERSION_SCRIPT, "_", nombre, ".png"))
  ggplot2::ggsave(ruta, plot = grafico, width = ancho, height = alto,
                  dpi = GRAFICO_RESOLUCION_DPI, bg = "white")
  .graficos_guardados <<- c(.graficos_guardados, ruta)
  message("  [gráfico] ", basename(ruta))
  invisible(ruta)
}
fmt <- function(x, decimales = 0) {
  format(round(x, decimales), big.mark = ".", decimal.mark = ",", nsmall = decimales, trim = TRUE)
}
tema_proyecto <- function() {
  theme_minimal(base_size = 12) +
    theme(plot.title = element_text(face = "bold", size = 14),
          plot.subtitle = element_text(color = "grey30"),
          plot.caption = element_text(color = "grey40", hjust = 0),
          legend.position = "bottom", panel.grid.minor = element_blank())
}
redondear <- function(tabla, decimales = 4) {
  dplyr::mutate(tabla, dplyr::across(dplyr::where(is.double), ~ round(.x, decimales)))
}
envolver <- function(texto, ancho = 120) paste(strwrap(texto, width = ancho), collapse = "\n")
dias_semana_es <- c("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")

# Asimetría y curtosis en exceso por momentos (las que usa Jarque-Bera; normal = 0)
momentos_forma <- function(x) {
  x <- x[!is.na(x)]; m2 <- mean((x - mean(x))^2)
  c(asimetria = mean((x - mean(x))^3) / m2^1.5, curtosis_exceso = mean((x - mean(x))^4) / m2^2 - 3)
}
# Pruebas de estacionariedad con decisión explícita al nivel NIVEL_SIGNIFICANCIA
pruebas_estacionariedad <- function(z, serie, muestra) {
  adf <- suppressWarnings(tseries::adf.test(z))
  kl  <- suppressWarnings(tseries::kpss.test(z, null = "Level"))
  kt  <- suppressWarnings(tseries::kpss.test(z, null = "Trend"))
  tibble(serie = serie, muestra = muestra, n = length(z),
         prueba = c("ADF (con constante y tendencia)", "KPSS (nivel)", "KPSS (tendencia)"),
         hipotesis_nula = c("raíz unitaria (no estacionaria)", "estacionaria alrededor de un nivel",
                            "estacionaria alrededor de una tendencia"),
         estadistico = c(unname(adf$statistic), unname(kl$statistic), unname(kt$statistic)),
         rezagos = c(unname(adf$parameter), unname(kl$parameter), unname(kt$parameter)),
         p_valor = c(adf$p.value, kl$p.value, kt$p.value)) |>
    mutate(aviso_p = ifelse(p_valor <= 0.01, "p <= 0,01 (límite de la tabla)",
                            ifelse(p_valor >= 0.10, "p >= 0,10 (límite de la tabla)", "")),
           decision = case_when(
             startsWith(prueba, "ADF") & p_valor < NIVEL_SIGNIFICANCIA ~ "Rechaza la raíz unitaria",
             startsWith(prueba, "ADF") ~ "No rechaza la raíz unitaria",
             p_valor < NIVEL_SIGNIFICANCIA ~ "Rechaza la estacionariedad",
             TRUE ~ "No rechaza la estacionariedad"))
}
veredicto_estacionariedad <- function(tabla_pruebas) {
  tabla_pruebas |> group_by(serie, muestra, n) |>
    summarise(adf_rechaza = any(startsWith(prueba, "ADF") & decision == "Rechaza la raíz unitaria"),
              kpss_rechaza = any(prueba == "KPSS (tendencia)" & decision == "Rechaza la estacionariedad"),
              .groups = "drop") |>
    mutate(veredicto = case_when(
      !adf_rechaza &  kpss_rechaza ~ "No estacionaria (ADF y KPSS coinciden)",
       adf_rechaza & !kpss_rechaza ~ "Estacionaria (ADF y KPSS coinciden)",
      TRUE ~ "Pruebas discordantes: se requiere criterio adicional")) |>
    select(-adf_rechaza, -kpss_rechaza)
}
tabla_acf_pacf <- function(z, serie, nlag) {
  a <- stats::acf(z, lag.max = nlag, plot = FALSE); p <- stats::pacf(z, lag.max = nlag, plot = FALSE)
  tibble(serie = serie, rezago = seq_len(nlag), acf = as.numeric(a$acf)[-1], pacf = as.numeric(p$acf),
         banda_95 = 1.96 / sqrt(length(z))) |>
    mutate(acf_fuera = abs(acf) > banda_95, pacf_fuera = abs(pacf) > banda_95)
}
fuerza_stl <- function(z, periodo) {
  ajuste <- stats::stl(ts(z, frequency = periodo), s.window = "periodic", robust = TRUE)
  comp <- ajuste$time.series
  R <- comp[, "remainder"]; T_ <- comp[, "trend"]; S <- comp[, "seasonal"]
  list(ajuste = ajuste,
       fuerza_tendencia = max(0, 1 - var(R) / var(T_ + R)),
       fuerza_estacional = max(0, 1 - var(R) / var(S + R)))
}
grafico_acf <- function(tabla, titulo, subtitulo, medida = c("acf", "pacf"), etiqueta_serie) {
  medida <- match.arg(medida, several.ok = TRUE)
  largo <- bind_rows(lapply(medida, function(m) {
    tibble(rezago = tabla$rezago, valor = tabla[[m]], banda = tabla$banda_95,
           panel = ifelse(m == "acf", "Autocorrelación (ACF)", "Autocorrelación parcial (PACF)"))
  }))
  ggplot(largo, aes(rezago, valor)) +
    geom_hline(yintercept = 0, color = "grey40") +
    geom_segment(aes(xend = rezago, yend = 0, color = abs(valor) > banda), linewidth = 1.1) +
    geom_point(aes(color = abs(valor) > banda), size = 1.6) +
    geom_hline(aes(yintercept = banda), linetype = "dashed", color = "grey35") +
    geom_hline(aes(yintercept = -banda), linetype = "dashed", color = "grey35") +
    facet_wrap(~ panel, ncol = 1) +
    scale_color_manual(values = c("FALSE" = "#7F8C8D", "TRUE" = "#C0392B"),
                       labels = c("FALSE" = "Dentro de la banda", "TRUE" = "Fuera de la banda"), name = NULL) +
    scale_x_continuous(breaks = seq(0, max(tabla$rezago), by = 5)) +
    labs(title = titulo, subtitle = subtitulo, x = "Rezago (días)", y = "Correlación",
         caption = paste0(envolver(paste0("Banda discontinua: ±1,96/√n (≈95 % si no hubiera memoria). ",
                                          "Serie: ", etiqueta_serie, ".")), "\n", pie_base)) +
    tema_proyecto()
}


# =============================================================================
# 1. LECTURA Y PARTICIÓN CRONOLÓGICA
# =============================================================================
message("\n[1/9] Lectura y partición cronológica")
ruta_serie <- file.path(DIR_DATOS_PROCESADOS, "serie_temporal.csv")
if (!file.exists(ruta_serie)) {
  stop("No existe 'datos/procesados/serie_temporal.csv'.\n",
       "Ejecute primero scripts/versiones/v0.2.0_limpieza.R", call. = FALSE)
}
md5_serie_inicial <- unname(tools::md5sum(ruta_serie))
serie_completa <- readr::read_csv(
  ruta_serie, progress = FALSE,
  col_types = cols(.default = col_double(), fecha = col_date(),
                   dia_completo = col_logical(), dia_revisar = col_logical(), usar_en_modelo = col_logical(),
                   regimen_oficial = col_character(), periodo_orden_paralelo = col_character()))
faltan <- setdiff(c("fecha", "paralelo_punto_medio", "oficial_venta", "brecha_pct", "dia_revisar",
                    "usar_en_modelo", "regimen_oficial", "periodo_orden_paralelo"), names(serie_completa))
if (length(faltan) > 0) stop("A serie_temporal.csv le faltan columnas: ", paste(faltan, collapse = ", "),
                             ". Vuelva a ejecutar v0.2.0_limpieza.R", call. = FALSE)

serie <- serie_completa |> filter(usar_en_modelo) |> arrange(fecha)
n_dias <- nrow(serie)
contiguos <- all(as.numeric(diff(serie$fecha)) == 1)
if (!contiguos) stop("Los días usables no son consecutivos; las pruebas de series de tiempo requieren una serie regular.", call. = FALSE)

# Regla de partición: redondeo acumulado (la misma que se usó para documentar 601 / 128 / 129)
n_ent     <- round(n_dias * PORC_ENTRENAMIENTO)
n_val_fin <- round(n_dias * (PORC_ENTRENAMIENTO + PORC_VALIDACION))
serie$particion <- factor(c(rep("entrenamiento", n_ent), rep("validacion", n_val_fin - n_ent),
                            rep("prueba", n_dias - n_val_fin)),
                          levels = c("entrenamiento", "validacion", "prueba"))
n_val <- n_val_fin - n_ent; n_pru <- n_dias - n_val_fin

serie$diferencia <- c(NA_real_, diff(serie$paralelo_punto_medio))
serie$retorno_log_pct <- c(NA_real_, diff(log(serie$paralelo_punto_medio)) * 100)
serie_inf <- if (BASE_INFERENCIA == "entrenamiento") serie[seq_len(n_ent), ] else serie
etiqueta_muestra <- paste0(BASE_INFERENCIA, " (n = ", nrow(serie_inf), ")")
x_inf <- serie_inf$paralelo_punto_medio
d_inf <- diff(x_inf)                    # diferencia diaria en Bs
r_inf <- diff(log(x_inf)) * 100         # retorno logarítmico en %
fechas_dif_inf <- serie_inf$fecha[-1]
message("  Días usables: ", n_dias, " | entrenamiento ", n_ent, " | validación ", n_val, " | prueba ", n_pru)
message("  Pruebas inferenciales sobre: ", etiqueta_muestra)

fecha_oficial_variable <- min(serie$fecha[serie$regimen_oficial == "variable"], na.rm = TRUE)
fecha_cambio_orden     <- min(serie$fecha[serie$periodo_orden_paralelo == "despues_del_cambio"], na.rm = TRUE)

tabla_particiones <- serie |>
  group_by(particion) |>
  summarise(fecha_inicio = min(fecha), fecha_fin = max(fecha), n_dias = n(),
            nivel_medio = mean(paralelo_punto_medio), nivel_desv = sd(paralelo_punto_medio),
            nivel_min = min(paralelo_punto_medio), nivel_max = max(paralelo_punto_medio),
            cambio_medio_bs = mean(diferencia, na.rm = TRUE), cambio_desv_bs = sd(diferencia, na.rm = TRUE),
            cambio_abs_medio_bs = mean(abs(diferencia), na.rm = TRUE),
            dias_oficial_variable = sum(regimen_oficial == "variable"),
            dias_a_revisar = sum(dia_revisar), .groups = "drop") |>
  mutate(particion = as.character(particion)) |> redondear()
guardar_tabla(tabla_particiones, "01_particiones")


# =============================================================================
# 2. ESTACIONARIEDAD (ADF y KPSS)
# =============================================================================
message("\n[2/9] Estacionariedad")
tabla_estacionariedad <- bind_rows(
  pruebas_estacionariedad(x_inf, "nivel (paralelo punto medio)", etiqueta_muestra),
  pruebas_estacionariedad(d_inf, "primera diferencia (Bs)", etiqueta_muestra),
  pruebas_estacionariedad(log(x_inf), "logaritmo del nivel", etiqueta_muestra),
  pruebas_estacionariedad(r_inf, "retorno logarítmico (%)", etiqueta_muestra)
)
tabla_veredicto <- veredicto_estacionariedad(tabla_estacionariedad)
guardar_tabla(redondear(tabla_estacionariedad), "02_estacionariedad")
guardar_tabla(tabla_veredicto, "02b_veredicto_estacionariedad")

tabla_diferenciacion <- tibble(
  serie = "nivel (paralelo punto medio)", muestra = etiqueta_muestra,
  prueba = c("KPSS", "ADF"),
  d_sugerido = c(forecast::ndiffs(x_inf, test = "kpss", alpha = NIVEL_SIGNIFICANCIA),
                 forecast::ndiffs(x_inf, test = "adf",  alpha = NIVEL_SIGNIFICANCIA)))
guardar_tabla(tabla_diferenciacion, "03_diferenciacion_sugerida")


# =============================================================================
# 3. AUTOCORRELACIÓN (ACF, PACF) Y LJUNG-BOX
# =============================================================================
message("\n[3/9] Autocorrelación")
tabla_acf <- bind_rows(
  tabla_acf_pacf(x_inf, "nivel", REZAGO_MAX_ACF),
  tabla_acf_pacf(d_inf, "diferencia", REZAGO_MAX_ACF),
  tabla_acf_pacf(abs(d_inf), "tamaño de la diferencia |d|", REZAGO_MAX_ACF),
  tabla_acf_pacf(d_inf^2, "diferencia al cuadrado d²", REZAGO_MAX_ACF)) |> redondear()
guardar_tabla(tabla_acf, "04_acf_pacf")

lb <- function(z, serie) {
  bind_rows(lapply(REZAGOS_LJUNG_BOX, function(k) {
    b <- Box.test(z, lag = k, type = "Ljung-Box")
    tibble(serie = serie, rezago = k, estadistico = unname(b$statistic), p_valor = b$p.value,
           decision = ifelse(b$p.value < NIVEL_SIGNIFICANCIA, "Hay autocorrelación (no es ruido blanco)",
                             "No se detecta autocorrelación"))
  }))
}
tabla_lb <- bind_rows(lb(d_inf, "diferencia"), lb(abs(d_inf), "tamaño de la diferencia |d|"),
                      lb(d_inf^2, "diferencia al cuadrado d²")) |> redondear(6)
guardar_tabla(tabla_lb, "05_ljung_box")


# =============================================================================
# 4. DESCOMPOSICIÓN STL Y ESTACIONALIDAD
# =============================================================================
message("\n[4/9] Descomposición STL")
stl_semanal <- fuerza_stl(x_inf, 7)         # se guarda para el gráfico
tabla_stl <- bind_rows(lapply(PERIODOS_ESTACIONALES_CANDIDATOS, function(per) {
  bind_rows(lapply(list(list("nivel", x_inf), list("primera diferencia", d_inf)), function(par) {
    f <- fuerza_stl(par[[2]], per)
    tibble(serie = par[[1]], muestra = etiqueta_muestra, periodo_dias = per,
           # la fuerza de la tendencia solo tiene sentido en el nivel: una serie diferenciada no tiene tendencia por construcción
           fuerza_tendencia = ifelse(par[[1]] == "nivel", f$fuerza_tendencia, NA_real_),
           fuerza_estacional = f$fuerza_estacional)
  }))
})) |>
  mutate(lectura_estacional = case_when(fuerza_estacional < 0.1 ~ "Estacionalidad prácticamente nula",
                                        fuerza_estacional < 0.4 ~ "Estacionalidad débil",
                                        TRUE ~ "Estacionalidad apreciable")) |> redondear()
guardar_tabla(tabla_stl, "06_fuerza_estacional_stl")

dia_sem_inf <- lubridate::wday(fechas_dif_inf, week_start = 1)
prueba_anova <- function(y, nombre) {
  m <- lm(y ~ factor(dia_sem_inf)); f <- summary(m)$fstatistic
  tibble(variable = nombre, prueba = "ANOVA (F)", estadistico = unname(f[1]), gl = paste(f[2], f[3], sep = " y "),
         p_valor = pf(f[1], f[2], f[3], lower.tail = FALSE))
}
prueba_kw <- function(y, nombre) {
  k <- kruskal.test(y ~ factor(dia_sem_inf))
  tibble(variable = nombre, prueba = "Kruskal-Wallis", estadistico = unname(k$statistic),
         gl = as.character(unname(k$parameter)), p_valor = k$p.value)
}
tabla_dia_pruebas <- bind_rows(prueba_anova(d_inf, "diferencia d (Bs)"), prueba_kw(d_inf, "diferencia d (Bs)"),
                               prueba_anova(abs(d_inf), "tamaño |d| (Bs)"), prueba_kw(abs(d_inf), "tamaño |d| (Bs)")) |>
  mutate(decision = ifelse(p_valor < NIVEL_SIGNIFICANCIA, "Difiere según el día de la semana",
                           "No se detectan diferencias entre días"))
guardar_tabla(redondear(tabla_dia_pruebas, 6), "07_efecto_dia_semana")

tabla_dia_desc <- tibble(dia = dia_sem_inf, d = d_inf) |>
  group_by(dia) |>
  summarise(n = n(), cambio_medio_bs = mean(d), cambio_abs_medio_bs = mean(abs(d)),
            cambio_abs_mediano_bs = median(abs(d)), .groups = "drop") |>
  mutate(dia_semana = dias_semana_es[dia], .before = 1) |> select(-dia) |> redondear()
guardar_tabla(tabla_dia_desc, "07b_efecto_dia_semana_descriptivo")


# =============================================================================
# 5. PUNTOS DE QUIEBRE EN EL NIVEL (serie completa; DESCRIPTIVO)
# =============================================================================
message("\n[5/9] Puntos de quiebre")
if (TAMANO_MIN_SEGMENTO_QUIEBRE <= 0 || TAMANO_MIN_SEGMENTO_QUIEBRE >= 0.5) {
  stop("TAMANO_MIN_SEGMENTO_QUIEBRE debe ser una fracción entre 0 y 0.5. Revise la sección 6c de configuracion/config.R", call. = FALSE)
}
h_min <- floor(n_dias * TAMANO_MIN_SEGMENTO_QUIEBRE)        # misma regla que usa strucchange: floor(n * h)
bp <- strucchange::breakpoints(y ~ 1, h = TAMANO_MIN_SEGMENTO_QUIEBRE, breaks = MAX_PUNTOS_QUIEBRE,
                               data = data.frame(y = serie$paralelo_punto_medio))
resumen_bp <- summary(bp)
bic_bp <- as.numeric(resumen_bp$RSS["BIC", ])       # un BIC por cada número de quiebres: m = 0, 1, ..., MAX
mejor_m <- which.min(bic_bp) - 1
fechas_quiebre <- function(m) {
  if (m == 0) return(character(0))
  obs <- strucchange::breakpoints(bp, breaks = m)$breakpoints
  as.character(serie$fecha[obs + 1])               # primer día del nuevo segmento
}
tabla_quiebres <- tibble(n_quiebres = 0:MAX_PUNTOS_QUIEBRE,
                         suma_cuadrados_residuales = as.numeric(resumen_bp$RSS["RSS", ]),
                         bic = bic_bp) |>
  mutate(menor_bic = n_quiebres == mejor_m,
         primer_dia_de_cada_segmento_nuevo = vapply(n_quiebres, function(m) paste(fechas_quiebre(m), collapse = "; "), character(1)),
         tamano_minimo_segmento_dias = h_min) |> redondear()
guardar_tabla(tabla_quiebres, "08_puntos_de_quiebre")


# =============================================================================
# 6. VARIABILIDAD SEGÚN EL NIVEL, NORMALIDAD Y OFICIAL VARIABLE
# =============================================================================
message("\n[6/9] Variabilidad, normalidad y oficial variable")
nivel_previo <- x_inf[-length(x_inf)]
cortes <- quantile(nivel_previo, c(1/3, 2/3))
tercil <- findInterval(nivel_previo, cortes) + 1L
tabla_variabilidad <- tibble(tercil = tercil, nivel = nivel_previo, d = d_inf, r = r_inf) |>
  group_by(tercil) |>
  summarise(n = n(), nivel_min = min(nivel), nivel_medio = mean(nivel), nivel_max = max(nivel),
            desv_diferencia_bs = sd(d), media_abs_diferencia_bs = mean(abs(d)),
            desv_retorno_log_pct = sd(r), .groups = "drop") |>
  mutate(muestra = etiqueta_muestra, .before = 1) |> redondear()
guardar_tabla(tabla_variabilidad, "09_variabilidad_por_nivel")

normalidad <- function(z, nombre) {
  jb <- tseries::jarque.bera.test(z); mo <- momentos_forma(z)
  tibble(serie = nombre, muestra = etiqueta_muestra, n = length(z), asimetria = unname(mo["asimetria"]),
         curtosis_exceso = unname(mo["curtosis_exceso"]), jarque_bera = unname(jb$statistic), p_valor = jb$p.value,
         decision = ifelse(jb$p.value < NIVEL_SIGNIFICANCIA, "Rechaza la normalidad", "No rechaza la normalidad"))
}
tabla_normalidad <- bind_rows(normalidad(d_inf, "primera diferencia (Bs)"), normalidad(r_inf, "retorno logarítmico (%)")) |> redondear(6)
guardar_tabla(tabla_normalidad, "10_normalidad_cambios")

ofi_var <- serie |> filter(regimen_oficial == "variable") |> pull(oficial_venta)
tabla_ofi <- bind_rows(
  pruebas_estacionariedad(ofi_var, "oficial venta, nivel", paste0("oficial variable (n = ", length(ofi_var), "; muestra corta)")),
  pruebas_estacionariedad(diff(ofi_var), "oficial venta, primera diferencia", paste0("oficial variable (n = ", length(ofi_var) - 1, "; muestra corta)"))) |> redondear()
guardar_tabla(tabla_ofi, "11_oficial_variable_estacionariedad")


# =============================================================================
# 7. GRÁFICOS
# =============================================================================
message("\n[7/9] Gráficos")
pie_base <- paste0("Fuente: dolar-blue-bolivia-historico.csv, serie diaria (mediana de cada día). ",
                   "Unidad: ", UNIDAD_COTIZACION, ". Zona horaria supuesta: ", ZONA_HORARIA_DATOS, ".")
escala_fecha <- scale_x_date(date_breaks = "3 months", date_labels = "%Y-%m", expand = expansion(mult = 0.01))
giro_x <- theme(axis.text.x = element_text(angle = 45, hjust = 1))
col_part <- c(entrenamiento = "#2E86C1", validacion = "#F5B041", prueba = "#CB4335")
etq_part <- c(entrenamiento = "Entrenamiento", validacion = "Validación", prueba = "Prueba")

# --- 01 Partición ------------------------------------------------------------------
rect_part <- serie |> group_by(particion) |> summarise(ini = min(fecha), fin = max(fecha) + 1, .groups = "drop")
g01 <- ggplot() +
  geom_rect(data = rect_part, aes(xmin = ini, xmax = fin, ymin = -Inf, ymax = Inf, fill = particion), alpha = 0.18) +
  geom_line(data = serie, aes(fecha, paralelo_punto_medio), linewidth = 0.6, color = "#2C3E50") +
  geom_vline(xintercept = fecha_cambio_orden, linetype = "dotted", color = "grey30") +
  geom_vline(xintercept = fecha_oficial_variable, linetype = "dashed", color = "grey30") +
  scale_fill_manual(values = col_part, labels = etq_part, name = "Partición") + escala_fecha +
  labs(title = "Partición cronológica de la serie (70 % / 15 % / 15 %)",
       subtitle = paste0("Entrenamiento ", n_ent, " días, validación ", n_val, " y prueba ", n_pru,
                         ". Las pruebas estadísticas usan: ", BASE_INFERENCIA),
       x = "Fecha (año-mes)", y = paste0("Paralelo, punto medio (", UNIDAD_COTIZACION, ")"),
       caption = paste0(envolver(paste0("Línea punteada: primer día con el nuevo orden compra/venta del paralelo (", format(fecha_cambio_orden),
                                        "). Línea discontinua: primer día con oficial variable (", format(fecha_oficial_variable),
                                        "). Ambos hechos caen en la validación.")), "\n", pie_base)) +
  tema_proyecto() + giro_x
guardar_grafico(g01, "01_particion_cronologica")

# --- 02 Nivel vs primera diferencia ------------------------------------------------
largo02 <- bind_rows(
  tibble(fecha = serie_inf$fecha, valor = x_inf, panel = "Nivel (punto medio del paralelo)"),
  tibble(fecha = fechas_dif_inf, valor = d_inf, panel = "Primera diferencia (cambio respecto al día anterior)"))
g02 <- ggplot(largo02, aes(fecha, valor)) +
  geom_hline(data = tibble(panel = "Primera diferencia (cambio respecto al día anterior)", y = 0), aes(yintercept = y), color = "grey50") +
  geom_line(color = "#2C3E50", linewidth = 0.5) +
  facet_wrap(~ panel, ncol = 1, scales = "free_y") + escala_fecha +
  labs(title = "Nivel y primera diferencia del paralelo",
       subtitle = paste0("Muestra: ", etiqueta_muestra, ". Diferenciar elimina la deriva y deja una serie que oscila en torno a cero"),
       x = "Fecha (año-mes)", y = "Bs por USD (nivel) y Bs por USD por día (diferencia)", caption = pie_base) +
  tema_proyecto() + giro_x
guardar_grafico(g02, "02_nivel_vs_diferencia")

# --- 03 y 04 ACF/PACF nivel y diferencia -----------------------------------------------
g03 <- grafico_acf(filter(tabla_acf, serie == "nivel"), "ACF y PACF del nivel del paralelo",
                   paste0("Muestra: ", etiqueta_muestra, ". Una ACF que baja muy lento indica una serie no estacionaria"),
                   etiqueta_serie = "nivel")
guardar_grafico(g03, "03_acf_pacf_nivel", alto = 7.5)
g04 <- grafico_acf(filter(tabla_acf, serie == "diferencia"), "ACF y PACF de la primera diferencia",
                   paste0("Muestra: ", etiqueta_muestra, ". Las barras fuera de la banda indican memoria de corto plazo"),
                   etiqueta_serie = "primera diferencia")
guardar_grafico(g04, "04_acf_pacf_diferencia", alto = 7.5)

# --- 05 ACF de |d| y d^2 (agrupamiento de volatilidad) ---------------------------------------
vol <- bind_rows(filter(tabla_acf, serie == "tamaño de la diferencia |d|") |> mutate(panel = "Tamaño de la diferencia |d|"),
                 filter(tabla_acf, serie == "diferencia al cuadrado d²") |> mutate(panel = "Diferencia al cuadrado d²"))
g05 <- ggplot(vol, aes(rezago, acf)) +
  geom_hline(yintercept = 0, color = "grey40") +
  geom_segment(aes(xend = rezago, yend = 0, color = acf_fuera), linewidth = 1.1) + geom_point(aes(color = acf_fuera), size = 1.6) +
  geom_hline(aes(yintercept = banda_95), linetype = "dashed", color = "grey35") +
  geom_hline(aes(yintercept = -banda_95), linetype = "dashed", color = "grey35") +
  facet_wrap(~ panel, ncol = 1) +
  scale_color_manual(values = c("FALSE" = "#7F8C8D", "TRUE" = "#C0392B"),
                     labels = c("FALSE" = "Dentro de la banda", "TRUE" = "Fuera de la banda"), name = NULL) +
  scale_x_continuous(breaks = seq(0, REZAGO_MAX_ACF, by = 5)) +
  labs(title = "Memoria en el tamaño de los cambios (agrupamiento de volatilidad)",
       subtitle = paste0("Muestra: ", etiqueta_muestra, ". Si los días agitados siguen a días agitados, la ACF de |d| es positiva"),
       x = "Rezago (días)", y = "Autocorrelación (ACF)",
       caption = paste0(envolver("Banda discontinua: ±1,96/√n (≈95 % si no hubiera memoria)."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g05, "05_acf_volatilidad", alto = 7.5)

# --- 06 Descomposición STL semanal ----------------------------------------------------------------
comp <- stl_semanal$ajuste$time.series
largo06 <- tibble(fecha = serie_inf$fecha,
                  Observado = as.numeric(x_inf), Tendencia = as.numeric(comp[, "trend"]),
                  `Componente semanal` = as.numeric(comp[, "seasonal"]), Residuo = as.numeric(comp[, "remainder"])) |>
  pivot_longer(-fecha, names_to = "componente", values_to = "valor") |>
  mutate(componente = factor(componente, levels = c("Observado", "Tendencia", "Componente semanal", "Residuo")))
g06 <- ggplot(largo06, aes(fecha, valor)) +
  geom_line(color = "#2C3E50", linewidth = 0.5) + facet_wrap(~ componente, ncol = 1, scales = "free_y") + escala_fecha +
  labs(title = "Descomposición STL del paralelo con periodo semanal (7 días)",
       subtitle = paste0("Fuerza de la tendencia = ", fmt(filter(tabla_stl, periodo_dias == 7, serie == "nivel")$fuerza_tendencia, 3),
                         "; fuerza estacional semanal = ", fmt(filter(tabla_stl, periodo_dias == 7, serie == "nivel")$fuerza_estacional, 3),
                         " (0 = ninguna, 1 = total)"),
       x = "Fecha (año-mes)", y = paste0("Bs por USD"),
       caption = paste0(envolver("Los cuatro paneles tienen escalas distintas a propósito: el componente semanal es mucho menor que el resto."), "\n", pie_base)) +
  tema_proyecto() + giro_x
guardar_grafico(g06, "06_descomposicion_stl_semanal", alto = 8)

# --- 07 Efecto del día de la semana ------------------------------------------------------------------------
dat07 <- tibble(dia = factor(dias_semana_es[dia_sem_inf], levels = dias_semana_es), d = d_inf)
lim07 <- quantile(d_inf, c(0.02, 0.98))
g07 <- ggplot(dat07, aes(dia, d)) +
  geom_hline(yintercept = 0, color = "grey50") +
  geom_boxplot(aes(fill = "Caja: 50 % central; línea: mediana"), outlier.shape = NA, width = 0.6) +
  stat_summary(aes(shape = "Promedio"), fun = mean, geom = "point", size = 3.2, color = "#C0392B") +
  coord_cartesian(ylim = lim07) +
  scale_fill_manual(values = c("Caja: 50 % central; línea: mediana" = "#AEB6BF"), name = NULL) +
  scale_shape_manual(values = c("Promedio" = 18), name = NULL) +
  labs(title = "Cambio diario del paralelo según el día de la semana",
       subtitle = paste0("Muestra: ", etiqueta_muestra, ". Eje recortado a los percentiles 2 y 98 (no se elimina ningún dato)"),
       x = "Día de la semana", y = "Cambio respecto al día anterior (Bs por USD)", caption = pie_base) +
  tema_proyecto()
guardar_grafico(g07, "07_efecto_dia_semana")

# --- 08 Puntos de quiebre ------------------------------------------------------------------------------------------
ajuste_bp <- as.numeric(fitted(bp, breaks = mejor_m))
dat08 <- tibble(fecha = serie$fecha, valor = serie$paralelo_punto_medio, media_segmento = ajuste_bp)
quiebres_f <- as.Date(fechas_quiebre(mejor_m))
g08 <- ggplot(dat08, aes(fecha)) +
  geom_line(aes(y = valor, color = "Valor diario"), linewidth = 0.5) +
  geom_step(aes(y = media_segmento, color = paste0("Media de cada segmento (", mejor_m, " quiebres)")), linewidth = 1.2) +
  geom_vline(xintercept = quiebres_f, linetype = "dashed", color = "grey35") +
  scale_color_manual(values = setNames(c("grey60", "#C0392B"), c("Valor diario", paste0("Media de cada segmento (", mejor_m, " quiebres)"))), name = NULL) +
  escala_fecha +
  labs(title = "Cambios de nivel en el paralelo (puntos de quiebre en la media)",
       subtitle = paste0("Número de quiebres con menor BIC entre 0 y ", MAX_PUNTOS_QUIEBRE, ": ", mejor_m,
                         ". Serie completa; descriptivo, no se usó para elegir modelos"),
       x = "Fecha (año-mes)", y = paste0("Cotización (", UNIDAD_COTIZACION, ")"),
       caption = paste0(envolver(paste0("Líneas discontinuas: primer día de cada segmento nuevo (", paste(format(quiebres_f), collapse = ", "),
                                        "). Segmentos de al menos ", h_min, " días.")), "\n", pie_base)) +
  tema_proyecto() + giro_x
guardar_grafico(g08, "08_puntos_de_quiebre")

# --- 09 Cambios y niveles por partición --------------------------------------------------------------------------------
dat09 <- bind_rows(
  serie |> transmute(particion, valor = paralelo_punto_medio, panel = "Nivel (Bs por USD)"),
  serie |> filter(!is.na(diferencia)) |> transmute(particion, valor = diferencia, panel = "Cambio diario (Bs por USD por día)"))
lim09 <- quantile(serie$diferencia, c(0.02, 0.98), na.rm = TRUE)
g09 <- ggplot(dat09, aes(particion, valor, fill = particion)) +
  geom_boxplot(outlier.alpha = 0.4) + facet_wrap(~ panel, scales = "free_y") +
  scale_x_discrete(labels = etq_part) + scale_fill_manual(values = col_part, labels = etq_part, guide = "none") +
  labs(title = "¿Se parecen las tres particiones?",
       subtitle = "Compara el nivel y el cambio diario del paralelo en entrenamiento, validación y prueba",
       x = "Partición", y = "Valor (unidad según el panel)",
       caption = paste0(envolver("Caja: 50 % central de los días; línea: mediana; puntos: días fuera de 1,5 veces el rango de la caja."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g09, "09_comparacion_particiones")

# --- 10 Variabilidad según el nivel -------------------------------------------------------------------------------------------
dat10 <- tabla_variabilidad |>
  transmute(tercil = factor(tercil, labels = c("Nivel bajo", "Nivel medio", "Nivel alto")),
            `Desviación de la diferencia (Bs por día)` = desv_diferencia_bs,
            `Desviación del retorno logarítmico (%)` = desv_retorno_log_pct) |>
  pivot_longer(-tercil, names_to = "medida", values_to = "valor")
g10 <- ggplot(dat10, aes(tercil, valor)) +
  geom_col(fill = "#5D6D7E", width = 0.65) +
  geom_text(aes(label = fmt(valor, 2)), vjust = -0.4, size = 3.4) +
  facet_wrap(~ medida, scales = "free_y") + scale_y_continuous(expand = expansion(mult = c(0, 0.15))) +
  labs(title = "¿La variabilidad depende del nivel de la cotización?",
       subtitle = paste0("Muestra: ", etiqueta_muestra, ". Los días se agrupan en tres tramos del nivel del día anterior"),
       x = "Tramo del nivel del día anterior", y = "Desviación estándar",
       caption = paste0(envolver("Si el cambio en Bs creciera con el nivel y el retorno % fuera parejo, convendría trabajar con logaritmos; aquí ninguna medida es pareja entre tramos."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g10, "10_variabilidad_segun_nivel")

# --- 11 QQ de los cambios -------------------------------------------------------------------------------------------------------------
g11 <- ggplot(tibble(d = d_inf), aes(sample = d)) +
  stat_qq(alpha = 0.55, color = "#2C3E50") + stat_qq_line(color = "#C0392B", linewidth = 0.9) +
  labs(title = "Gráfico cuantil-cuantil de los cambios diarios frente a la normal",
       subtitle = paste0("Muestra: ", etiqueta_muestra, ". Curtosis en exceso = ", fmt(tabla_normalidad$curtosis_exceso[1], 1),
                         "; Jarque-Bera rechaza la normalidad"),
       x = "Cuantil teórico de la distribución normal", y = "Cuantil observado del cambio diario (Bs por USD)",
       caption = paste0(envolver("Si los cambios fueran normales, los puntos seguirían la línea roja. Los extremos que se alejan indican colas más pesadas."), "\n", pie_base)) +
  tema_proyecto()
guardar_grafico(g11, "11_qq_cambios_diarios")


# =============================================================================
# 8. PRUEBAS DE FUNCIONAMIENTO
# =============================================================================
message("\n[8/9] Pruebas de funcionamiento")
md5_serie_final <- unname(tools::md5sum(ruta_serie))
kpss_manual <- function(z, l = trunc(4 * (length(z) / 100)^0.25)) {   # fórmula del estadístico KPSS (nulo: nivel)
  n <- length(z); e <- z - mean(z); S <- cumsum(e)
  s2 <- sum(e^2) / n
  for (j in seq_len(l)) s2 <- s2 + 2 / n * (1 - j / (l + 1)) * sum(e[(j + 1):n] * e[1:(n - j)])
  sum(S^2) / (n^2 * s2)
}
lb_manual <- function(z, m) { n <- length(z); r <- as.numeric(stats::acf(z, lag.max = m, plot = FALSE)$acf)[-1]; n * (n + 2) * sum(r^2 / (n - seq_len(m))) }
suma_stl <- max(abs(as.numeric(rowSums(stl_semanal$ajuste$time.series)) - as.numeric(x_inf)))
kpss_tab <- filter(tabla_estacionariedad, serie == "nivel (paralelo punto medio)", prueba == "KPSS (nivel)")$estadistico
lb7_tab  <- filter(tabla_lb, serie == "diferencia", rezago == 7)$estadistico
bp_obs <- lapply(seq_len(MAX_PUNTOS_QUIEBRE), function(m) strucchange::breakpoints(bp, breaks = m)$breakpoints)
bp_ok <- all(vapply(bp_obs, function(b) all(diff(c(0, b, n_dias)) >= h_min) && !is.unsorted(b), logical(1)))
graficos_esperados <- 11

pruebas <- tribble(
  ~prueba, ~resultado,
  "serie_temporal.csv NO fue modificada por este script (MD5 igual al inicial)", identical(md5_serie_inicial, md5_serie_final),
  "La serie usable es continua (todos los días consecutivos)", contiguos,
  "Las tres particiones suman el total de días y están en orden cronológico", (n_ent + n_val + n_pru) == n_dias && !is.unsorted(serie$fecha) && all(diff(as.integer(serie$particion)) >= 0),
  "Las particiones respetan los porcentajes configurados (±1 día)", abs(n_ent - n_dias * PORC_ENTRENAMIENTO) <= 1 && abs(n_val - n_dias * PORC_VALIDACION) <= 1,
  "La muestra de inferencia no incluye días de validación ni de prueba (si BASE_INFERENCIA = entrenamiento)", BASE_INFERENCIA == "completa" || max(serie_inf$fecha) < min(serie$fecha[serie$particion != "entrenamiento"]),
  "La primera diferencia tiene un dato menos que el nivel", length(d_inf) == length(x_inf) - 1,
  "Estadístico KPSS (nivel) de la tabla coincide con la fórmula calculada a mano", abs(kpss_tab - kpss_manual(x_inf)) < 1e-6,
  "Estadístico de Ljung-Box (rezago 7) coincide con la fórmula calculada a mano", abs(lb7_tab - lb_manual(d_inf, 7)) < 1e-3,
  "ACF y PACF están entre -1 y 1", all(abs(tabla_acf$acf) <= 1) && all(abs(tabla_acf$pacf) <= 1),
  "El primer valor de la PACF coincide con el primero de la ACF (de cada serie)", all(abs(tabla_acf$acf[tabla_acf$rezago == 1] - tabla_acf$pacf[tabla_acf$rezago == 1]) < 1e-3),
  "Las tablas de pruebas tienen p-valores entre 0 y 1", all(tabla_estacionariedad$p_valor >= 0 & tabla_estacionariedad$p_valor <= 1) && all(tabla_lb$p_valor >= 0 & tabla_lb$p_valor <= 1),
  "Cada serie tiene un veredicto de estacionariedad", nrow(tabla_veredicto) == 4 && !anyNA(tabla_veredicto$veredicto),
  "STL: tendencia + componente estacional + residuo reconstruye la serie", suma_stl < 1e-8,
  "Fuerzas de tendencia y de estacionalidad están entre 0 y 1", all(tabla_stl$fuerza_tendencia >= 0 & tabla_stl$fuerza_tendencia <= 1, na.rm = TRUE) && all(tabla_stl$fuerza_estacional >= 0 & tabla_stl$fuerza_estacional <= 1),
  "Efecto del día de la semana: los 7 días tienen datos (suma de n = datos de la diferencia)", nrow(tabla_dia_desc) == 7 && sum(tabla_dia_desc$n) == length(d_inf),
  "Puntos de quiebre: la suma de cuadrados baja al aumentar el número de quiebres", !is.unsorted(rev(tabla_quiebres$suma_cuadrados_residuales)),
  "Puntos de quiebre: ordenados y con segmentos del tamaño mínimo", h_min > 0 && bp_ok,
  "Puntos de quiebre: hay un BIC por cada número de quiebres y el elegido es el de menor BIC", length(bic_bp) == MAX_PUNTOS_QUIEBRE + 1 && mejor_m == which.min(bic_bp) - 1 && sum(tabla_quiebres$menor_bic) == 1,
  "Variabilidad por nivel: los tres tramos suman los datos de la diferencia", sum(tabla_variabilidad$n) == length(d_inf),
  "Normalidad: asimetría y curtosis calculadas para ambas series", nrow(tabla_normalidad) == 2 && !anyNA(tabla_normalidad$curtosis_exceso),
  "Se generaron los 11 gráficos y existen en disco", length(.graficos_guardados) == graficos_esperados && all(file.exists(.graficos_guardados)),
  "Los encabezados de la serie diaria están en español", all(c("fecha", "oficial_venta", "paralelo_punto_medio") %in% names(serie_completa)),
  "Versión del proyecto en config.R es igual o posterior a la del script", numeric_version(VERSION_PROYECTO) >= numeric_version(VERSION_SCRIPT)
) |> mutate(estado = ifelse(resultado, "CORRECTO", "FALLÓ"))
guardar_tabla(pruebas |> select(prueba, estado), "99_pruebas_de_funcionamiento")

paquetes_usados <- c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales", "tseries", "forecast", "strucchange")
guardar_tabla(tibble(componente = c("R", paquetes_usados),
                     version = c(paste(R.version$major, R.version$minor, sep = "."),
                                 vapply(paquetes_usados, function(p) as.character(utils::packageVersion(p)), character(1)))),
              "98_paquetes_y_versiones")

if (any(!pruebas$resultado)) {
  stop("Fallaron ", sum(!pruebas$resultado), " prueba(s): ", paste(pruebas$prueba[!pruebas$resultado], collapse = " | "), call. = FALSE)
}


# =============================================================================
# 9. RESUMEN FINAL
# =============================================================================
duracion <- round(as.numeric(difftime(Sys.time(), inicio_ejecucion, units = "secs")), 1)
message("\n[9/9] Cierre")
message("\n==================== RESUMEN DEL ANÁLISIS TEMPORAL v", VERSION_SCRIPT, " ====================")
message("Partición: entrenamiento ", n_ent, " | validación ", n_val, " | prueba ", n_pru, " (pruebas sobre: ", BASE_INFERENCIA, ")")
for (i in seq_len(nrow(tabla_veredicto))) message("  ", tabla_veredicto$serie[i], ": ", tabla_veredicto$veredicto[i])
message("Diferenciaciones sugeridas (KPSS / ADF): ", paste(tabla_diferenciacion$d_sugerido, collapse = " / "))
message("Fuerza estacional semanal (nivel): ", fmt(filter(tabla_stl, periodo_dias == 7, serie == "nivel")$fuerza_estacional, 3),
        " | Quiebres de nivel con menor BIC: ", mejor_m)
message("Pruebas de funcionamiento: ", sum(pruebas$resultado), " de ", nrow(pruebas), " correctas")
message("Tiempo de ejecución: ", duracion, " segundos.")
message("=====================================================================")
