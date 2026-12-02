# Historial de versiones

Cada versión conserva su propio script en `scripts/versiones/`. Los scripts de versiones anteriores **no se modifican ni se sobrescriben**: si hay un error, se crea una versión nueva y se registra la corrección aquí y en la bitácora.

## v0.1.0 — Auditoría (27/11/2026)

**Script:** `scripts/versiones/v0.1.0_auditoria.R`
**Objetivo:** auditar el CSV sin modificarlo y definir la metodología con evidencia.

**Funcionalidades incorporadas (versión inicial):**
- Lectura del CSV con encabezados en español (mapeo en `config.R`).
- 18 controles de calidad: estructura, tipos, faltantes, duplicados, fechas, ceros, negativos, extremos, atípicos (globales y locales), intervalos, frecuencia, huecos, saltos bruscos, inconsistencias y distribuciones.
- 23 tablas CSV y 10 gráficos PNG.
- Tabla de hallazgos con severidad y recomendación.
- Registro de versiones de R y paquetes.

**Correcciones:** ninguna respecto a versiones previas (es la primera).
**Resultados:** ver `documentacion/informe_auditoria.md`.
**Archivos usados:** `configuracion/config.R`, `datos/originales/dolar-blue-bolivia-historico.csv`.

## v0.2.0 — Limpieza y preparación (27/11/2026)

**Script:** `scripts/versiones/v0.2.0_limpieza.R` (independiente de v0.1.0)
**Objetivo:** producir datos procesados y una serie de tiempo regular, documentando cada decisión.

**Funcionalidades incorporadas:**
- Verificación de orden cronológico y duplicados.
- Cero → NA (solo en la copia procesada; la fila se conserva y se marca).
- Banderas de calidad sin eliminar datos: huecos, divergencias compra/venta, atípicos locales.
- Variables derivadas: punto medio, diferencia, brecha, régimen del oficial, periodo del orden compra/venta.
- Comparación numérica de frecuencias (15 min / horaria / diaria) y de agregaciones (media / mediana / último).
- Serie diaria principal (mediana), serie horaria de sensibilidad.
- 16 pruebas de funcionamiento y registro de modificaciones (`v0.2.0_01_registro_de_modificaciones.csv`).

**Cambios en la configuración (`config.R`):** parámetros de serie confirmados (objetivo, frecuencia, agregación); nuevos `ZONA_HORARIA_AGREGACION`, `MIN_HORAS_DIA_COMPLETO`, `MAX_REGISTROS_MARCADOS_DIA`.

**Correcciones respecto a v0.1.0:** ninguna. La v0.1.0 se volvió a ejecutar y sus 23 tablas son idénticas.
**Resultados:** ver `documentacion/informe_limpieza.md`.
**Archivos usados:** `configuracion/config.R`, `datos/originales/dolar-blue-bolivia-historico.csv`.
**Archivos generados:** `datos/procesados/datos_limpios.csv`, `serie_temporal.csv`, `serie_horaria.csv`; tablas y gráficos `v0.2.0_*`.

## v0.3.0 — Análisis exploratorio (27/11/2026)

**Script:** `scripts/versiones/v0.3.0_exploracion.R` (independiente de v0.1.0 y v0.2.0; requiere haber ejecutado antes v0.2.0 para tener `serie_temporal.csv`)
**Objetivo:** describir la serie diaria: evolución, tendencia aparente, variabilidad, brecha oficial-paralelo, compra vs venta, cambios porcentuales, distribuciones, correlaciones y periodos de volatilidad.

**Funcionalidades incorporadas:**
- Cambios porcentuales diarios y desviación estándar móvil centrada (30 días).
- 13 tablas (`v0.3.0_01` … `v0.3.0_13`) y 14 gráficos con título, ejes, unidades, leyenda y subtítulo neutral.
- Correlaciones Pearson y Spearman en cuatro alcances y correlación cruzada con rezagos de −7 a +7 días.
- Episodios de alta volatilidad y de estabilidad (percentiles configurables, duración mínima configurable).
- 23 pruebas de funcionamiento, entre ellas verificar que `serie_temporal.csv` no cambió (MD5).

**Cambios en la configuración (`config.R`):** `VERSION_PROYECTO = "0.3.0"` y nueva sección 6b con `VENTANA_VOLATILIDAD_DIAS`, `PERCENTIL_VOLATILIDAD_ALTA`, `PERCENTIL_ESTABILIDAD`, `MIN_DIAS_EPISODIO`, `REZAGO_MAX_CORRELACION_CRUZADA`. Solo se agregan parámetros.

**Correcciones respecto a versiones anteriores:** ninguna. Se volvieron a ejecutar v0.1.0 y v0.2.0 y sus 34 archivos de resultados (tablas, datos procesados y CSV original) son idénticos byte a byte.
**Resultados:** ver `documentacion/informe_exploratorio.md`. Los informes en formato RMarkdown se entregan en v1.0.0.
**Archivos usados:** `configuracion/config.R`, `datos/procesados/serie_temporal.csv`.
**Archivos generados:** tablas y gráficos `v0.3.0_*` (no genera datasets nuevos).

## v0.4.0 — Análisis estadístico temporal (27/11/2026)

**Script:** `scripts/versiones/v0.4.0_analisis_temporal.R`
**Objetivo:** contrastar las propiedades estadísticas de la serie (punto medio del paralelo) antes de modelar.

**Funcionalidades incorporadas:**
- Partición cronológica 70/15/15 (601, 128 y 129 días) y regla de redondeo acumulado; las pruebas usan solo el entrenamiento (`BASE_INFERENCIA`).
- Estacionariedad (ADF y KPSS) del nivel, del logaritmo, de la primera diferencia y del retorno logarítmico; diferenciación sugerida (`forecast::ndiffs`).
- ACF y PACF hasta el rezago 40 y prueba de Ljung-Box (rezagos 7, 14 y 30) para la diferencia, |d| y d².
- Descomposición STL (períodos 7 y 30) con fuerza de tendencia y estacional; efecto del día de la semana (ANOVA y Kruskal-Wallis).
- Puntos de quiebre en la media (`strucchange`, 0 a 5 quiebres, segmento mínimo 15 %); variabilidad por tercil del nivel; asimetría, curtosis y Jarque-Bera; estacionariedad del oficial variable (muestra corta).
- 15 tablas (`v0.4.0_01` … `v0.4.0_99`) y 11 gráficos con título, ejes, unidades, leyenda y nota de interpretación.
- 23 pruebas de funcionamiento (incluyen fórmulas manuales de KPSS y Ljung-Box, identidad de la descomposición STL y verificación de las particiones).

**Cambios en la configuración (`config.R`):** `VERSION_PROYECTO = "0.4.0"` y nueva sección 6c con `NIVEL_SIGNIFICANCIA`, `BASE_INFERENCIA`, `REZAGO_MAX_ACF`, `REZAGOS_LJUNG_BOX`, `PERIODOS_ESTACIONALES_CANDIDATOS`, `MAX_PUNTOS_QUIEBRE`, `TAMANO_MIN_SEGMENTO_QUIEBRE`. Solo se agregan parámetros.

**Correcciones respecto a versiones anteriores:** en `v0.3.0_exploracion.R` la prueba de versión pasó de igualdad exacta a "igual o posterior" (`numeric_version(VERSION_PROYECTO) >= numeric_version(VERSION_SCRIPT)`), porque con `config.R` 0.4.0 habría fallado. No cambia ningún cálculo ni resultado de v0.3.0 (23 de 23 pruebas correctas; resultados idénticos). Es la única edición a un script publicado y queda registrada aquí y en la bitácora (B021). Se volvieron a ejecutar v0.1.0 y v0.2.0 y sus 34 archivos de referencia son idénticos byte a byte.
**Resultados:** ver `documentacion/informe_temporal.md`. Los informes en formato RMarkdown se entregan en v1.0.0.
**Archivos usados:** `configuracion/config.R`, `datos/procesados/serie_temporal.csv`.
**Archivos generados:** tablas y gráficos `v0.4.0_*` (no genera datasets nuevos).

## v0.5.0 — Modelado (27/11/2026)

**Script:** `scripts/versiones/v0.5.0_modelado.R`
**Objetivo:** ajustar con el entrenamiento los modelos del proyecto y revisar sus residuos, sin evaluar el pronóstico.

**Funcionalidades incorporadas:**
- Nueve modelos: Naive, Naive estacional (7), media móvil de 7 y de 30 días, ETS y ARIMA (en Bs y en logaritmo) y SARIMA como contraste.
- ETS: 6 especificaciones en Bs y 3 en logaritmo (con transformación el paquete solo admite error aditivo).
- ARIMA: rejilla de p y q de 0 a 3, con y sin deriva, en Bs y en logaritmo (64 modelos); cada uno se estima con dos métodos y se conserva el de mayor verosimilitud.
- Regla de parsimonia sobre el AICc (`UMBRAL_DELTA_AICC_PARSIMONIA`); contraste SARIMA con parte estacional semanal.
- Tablas de parámetros, ajuste dentro de la muestra y diagnóstico de residuos (Ljung-Box, Ljung-Box de los cuadrados, Jarque-Bera); prueba de humo del pronóstico a 30 días.
- 11 tablas (`v0.5.0_01` … `v0.5.0_99`), 7 gráficos y `resultados/modelos/v0.5.0_modelos_entrenamiento.rds`.
- 29 pruebas de funcionamiento (incluyen comprobaciones a mano de Naive, estacional y medias móviles, AICc, Ljung-Box y Jarque-Bera, y que los modelos se ajustan solo con el entrenamiento).

**Cambios en la configuración:** `config.R` solo sube `VERSION_PROYECTO` a `"0.5.0"`. Se crea `configuracion/parametros_modelos.R` con los parámetros de los modelos.

**Correcciones respecto a versiones anteriores:** ninguna. Se volvieron a ejecutar v0.1.0 a v0.4.0 y sus resultados son idénticos byte a byte (bitácora B027).
**Resultados:** ver `documentacion/informe_modelado.md`. Los informes en formato RMarkdown se entregan en v1.0.0.
**Archivos usados:** `configuracion/config.R`, `configuracion/parametros_modelos.R`, `datos/procesados/serie_temporal.csv`.
**Archivos generados:** tablas, gráficos y modelos `v0.5.0_*`.

## v0.6.0 — Evaluación (27/11/2026)

**Script:** `scripts/versiones/v0.6.0_evaluacion.R`
**Objetivo:** medir con datos no vistos qué tan bien pronostican los 9 modelos de la v0.5.0 y decidir, con una regla declarada de antemano, si alguno supera al Naive.

**Funcionalidades incorporadas:**
- Evaluación con **origen móvil**: cada día de la validación (y de la prueba) es un origen; pronósticos de 1 a 30 días.
- Validación con los parámetros del entrenamiento; prueba **una sola vez** con los modelos reajustados con entrenamiento + validación (misma especificación).
- Métricas por modelo y horizonte: ME, MAE, MSE, RMSE, MASE, MAPE y sMAPE; cociente frente al Naive; prueba de Diebold-Mariano (corrección de Harvey); cobertura, ancho y puntaje de Winkler de los intervalos del 95 %.
- Regla de selección escrita en `parametros_modelos.R` antes de calcular resultados (puntaje = media geométrica del RMSE relativo al Naive en 1, 7, 14 y 30 días; mejora respaldada si es significativa en al menos 2 horizontes).
- 10 tablas (`v0.6.0_01` … `v0.6.0_10`), más `98` y `99`; 7 gráficos; 29 pruebas de funcionamiento.

**Cambios en la configuración:** `config.R` solo sube `VERSION_PROYECTO` a `"0.6.0"`. `parametros_modelos.R` agrega `HORIZONTES_EVALUACION` y `UMBRAL_HORIZONTES_SIGNIFICATIVOS` y documenta la regla.

**Correcciones respecto a versiones anteriores:** ninguna. Se volvieron a ejecutar v0.1.0 a v0.5.0 con la configuración 0.6.0 y sus resultados son idénticos byte a byte (bitácora B033).
**Resultados:** ver `documentacion/informe_evaluacion.md`. Resumen: en validación ningún modelo supera al Naive de forma significativa; el modelo recomendado es el Naive. En la prueba, la familia ARIMA mejora al Naive solo a 1 día.
**Archivos usados:** `configuracion/config.R`, `configuracion/parametros_modelos.R`, `datos/procesados/serie_temporal.csv`, `resultados/modelos/v0.5.0_modelos_entrenamiento.rds`.
**Archivos generados:** tablas y gráficos `v0.6.0_*` (no modifica datos ni modelos).

## v0.7.0 — Pronóstico (29/11/2026)

**Script:** `scripts/versiones/v0.7.0_pronostico.R`
**Objetivo:** generar el pronóstico a 30 días con intervalo del 95 %, reajustando los modelos con todos los datos, sin volver a elegir modelo.

**Funcionalidades incorporadas:**
- Reajuste de los 9 modelos con los 858 días (misma especificación) y pronóstico desde el último dato (26/11/2026).
- Modelo principal = el recomendado por la v0.6.0 (Naive); alternativa documentada = mejor puntaje numérico en validación (ARIMA). Parámetro `MODELO_PRINCIPAL` para forzar otro (decisión manual, queda marcada).
- Tablas de decisión, de especificaciones finales, de horizontes clave y de últimos datos; archivos de pronóstico en `resultados/pronosticos/` (los usará el tablero).
- 5 gráficos y 30 pruebas de funcionamiento (incluyen comprobaciones a mano de Naive, medias móviles y Naive estacional, la propiedad teórica del ARIMA(0,1,2) y que ningún pronóstico usa información posterior al último dato).

**Cambios en la configuración:** `config.R` sube `VERSION_PROYECTO` a `"0.7.0"`; `parametros_modelos.R` agrega `MODELO_PRINCIPAL`.

**Correcciones respecto a versiones anteriores:** ninguna. Se volvieron a ejecutar v0.1.0 a v0.6.0 y sus resultados son idénticos byte a byte (bitácora B039).
**Resultados:** ver `documentacion/informe_pronostico.md`. Los informes en formato RMarkdown se entregan en v1.0.0.
**Archivos usados:** `configuracion/config.R`, `configuracion/parametros_modelos.R`, `datos/procesados/serie_temporal.csv`, `resultados/modelos/v0.5.0_modelos_entrenamiento.rds`, tablas `v0.6.0_05`, `_06`, `_08` y `_09`.
**Archivos generados:** `v0.7.0_*` en tablas, gráficos y pronósticos (no modifica datos ni modelos).

## v0.8.0 — Dashboard (29/11/2026)

**Script:** `scripts/versiones/v0.8.0_dashboard.R`
**Objetivo:** tablero interactivo (Shiny) para explorar la serie, el análisis temporal, la evaluación de modelos y el pronóstico, sin recalcular nada.

**Funcionalidades incorporadas:**
- 6 pestañas: Resumen, Serie histórica, Análisis temporal, Evaluación de modelos, Pronóstico y Documentación (con la bitácora acumulativa).
- Gráficos interactivos (plotly) y tablas con buscador (DT) en español; descarga del pronóstico en CSV; enlaces directos a cada pestaña (`?pestana=`).
- Lee los resultados de v0.2.0 a v0.7.0; si falta un archivo se detiene indicando qué script ejecutar. No modifica ningún archivo anterior (lo comprueba con MD5).
- 28 pruebas automáticas antes de abrir (datos, gráficos y servidor con `shiny::testServer`); si una falla, el tablero no se abre.
- Se abre solo con **Source** en RStudio; con `Rscript` solo ejecuta las pruebas (salvo `DASHBOARD_LANZAR=1`).

**Cambios en la configuración:** `config.R` sube `VERSION_PROYECTO` a `"0.8.0"`. Usa los parámetros `DASHBOARD_*` que ya existían. Paquetes nuevos: `shiny`, `bslib`, `plotly`, `DT`.

**Correcciones respecto a versiones anteriores:** ninguna. Se volvieron a ejecutar v0.1.0 a v0.7.0 y sus resultados son idénticos byte a byte (bitácora B044).
**Resultados:** ver `documentacion/guia_dashboard.md` y las capturas en `documentacion/capturas_dashboard/`.
**Archivos usados:** `configuracion/config.R`, `configuracion/parametros_modelos.R`, `datos/procesados/serie_temporal.csv`, `resultados/pronosticos/v0.7.0_*.csv`, tablas `v0.3.0` a `v0.7.0` y `bitacora/bitacora_proyecto.csv`.
**Archivos generados:** `resultados/tablas/v0.8.0_01_inventario_tablero.csv`, `v0.8.0_98_paquetes_y_versiones.csv`, `v0.8.0_99_pruebas_de_funcionamiento.csv`.

## v1.0.0 — Proyecto final integrado (29/11/2026)

**Script:** `scripts/versiones/v1.0.0_proyecto_final.R`
**Objetivo:** cerrar el proyecto con informes RMarkdown, reproducción completa del análisis y comprobación de que el conjunto de entregables es completo, coherente y cumple las reglas.

**Funcionalidades incorporadas:**
- Dos informes RMarkdown (los únicos `.Rmd` del proyecto): `informes/informe_exploratorio.Rmd` e `informes/informe_final.Rmd`, que se convierten en HTML autocontenido (`informes/*.html`). Las tablas y cifras se leen de los resultados; los textos de interpretación son los verificados en cada etapa.
- Reproducción opcional del pipeline completo (`FINAL_EJECUTAR_PIPELINE = TRUE`): ejecuta v0.1.0 a v0.8.0 en orden, cada una en una sesión limpia de R, y comprueba que los resultados son idénticos byte a byte.
- Funciones compartidas en `scripts/funciones/funciones_informes.R`.
- Inventario de entregables, resumen de pruebas por versión y tabla de informes generados (`v1.0.0_01`, `_02`, `_03`).
- 30 pruebas finales: un script por versión, `.Rmd` solo en `informes/`, ningún archivo de lenguajes o herramientas prohibidas, sin rutas absolutas, documentación completa, CSV original intacto, pruebas de cada versión en CORRECTO, coherencia del modelo principal y del pronóstico, bitácora acumulativa e historial, y cifras de los informes iguales a las tablas.

**Cambios en la configuración:** `config.R` sube `VERSION_PROYECTO` a `"1.0.0"` y agrega la sección 9b con `FINAL_EJECUTAR_PIPELINE`, `FINAL_RENDERIZAR_INFORMES` y `FINAL_ABRIR_INFORMES`. Paquetes nuevos: `rmarkdown` y `knitr` (Pandoc viene con RStudio).

**Correcciones respecto a versiones anteriores:** ninguna. Al reproducir el pipeline completo, los resultados de v0.1.0 a v0.8.0 son idénticos byte a byte (bitácora B048).
**Resultados:** ver `informes/informe_final.html`, `informes/informe_exploratorio.html` y `documentacion/manual_ejecucion.md`.
**Archivos usados:** todos los resultados de v0.1.0 a v0.8.0, `documentacion/`, `bitacora/` y `informes/*.Rmd`.
**Archivos generados:** `informes/informe_exploratorio.html`, `informes/informe_final.html`, `resultados/tablas/v1.0.0_01_inventario_entregables.csv`, `_02_resumen_pruebas_por_version.csv`, `_03_informes_generados.csv`, `_98_paquetes_y_versiones.csv` y `_99_pruebas_de_funcionamiento.csv`.

## Estado del plan de versiones

Todas las versiones previstas (v0.1.0 a v1.0.0) están completadas. Cualquier cambio posterior se registra como una nueva versión (por ejemplo, v1.1.0 al incorporar datos nuevos), sin sobrescribir scripts anteriores.
