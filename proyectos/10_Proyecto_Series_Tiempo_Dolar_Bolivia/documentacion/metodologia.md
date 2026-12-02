# Metodología del proyecto

**Estado:** v0.2.0. Variable objetivo, frecuencia y agregación **confirmadas** (ver `informe_limpieza.md`); el resto sigue siendo propuesta y se ajustará con la evidencia de cada etapa.

## 1. Principios

1. **Datos originales intactos.** Toda transformación genera un archivo nuevo.
2. **Nada se inventa.** No se rellenan huecos, no se eliminan atípicos de forma automática, no se atribuyen causas económicas sin fuente externa.
3. **Orden cronológico siempre.** Ninguna división aleatoria; nada de información futura durante el entrenamiento.
4. **Cada decisión se documenta:** problema, decisión, justificación, registros afectados y resultado (bitácora).
5. **Cada resultado es reproducible** con R y RStudio en Windows.

## 2. Preguntas que condicionan el diseño (surgidas de la auditoría)

| Hallazgo | Implicación metodológica |
|---|---|
| Oficial constante hasta el 27/06/2026 | No se puede aplicar ADF/ARIMA a todo el oficial; se modela solo desde la ruptura |
| Inversión compra/venta el 29/04/2026 | Modelar el punto medio como objetivo principal; compra y venta por separado con cautela |
| Frecuencia irregular (mayo 2025, abril 2026) | Agregar a una frecuencia fija antes de modelar |
| Un registro en cero | Tratarlo como NA, no como 0 |
| Zona horaria y unidad no documentadas | Declararlas como supuestos explícitos |

## 3. Variable objetivo (confirmada en v0.2.0)

- **Principal:** `paralelo_punto_medio` = (compra + venta) / 2. Justificación: no depende del orden de las columnas y por tanto no se contamina con el cambio del 29/04/2026.
- **Secundarias:** `paralelo_compra` y `paralelo_venta` por separado (la prioridad indicada por el proyecto), tratando el cambio de orden como evento documentado, **sin** intercambiar etiquetas sin evidencia.
- **Oficial:** análisis descriptivo del periodo constante y modelado solo desde el 27/06/2026 (≈ 154 días diarios; muestra corta, se informará la limitación).
- No se combinan las cuatro variables en un único modelo.

## 4. Frecuencia de trabajo (confirmada en v0.2.0)

| Alternativa | Observaciones | Ventajas | Desventajas |
|---|---|---|---|
| Intradía (≈15 min) | 84.181 | Máximo detalle | Cadencia cambiante (7,5 / 15 / 30 min) → período estacional ambiguo; modelos lentos |
| Horaria | ≈ 20.600 | Menos ruido, mantiene patrón intradiario | Aún hereda huecos de abril 2026 |
| **Diaria (recomendada)** | **860, sin días faltantes** | Frecuencia regular sin imputar; patrón semanal estudiable (m = 7); modelos rápidos | Pierde variación dentro del día; 2 días parciales |

**Resultado de v0.2.0:** celdas vacías en una cuadrícula regular: intradía 1,53 %, horaria 0,07 %, **diaria 0 %**. Serie principal **diaria**, 860 días (858 usables). Al agregar se compararon **media, mediana y último valor** del día; se eligió la **mediana** (la más robusta ante anomalías aisladas) y se conservaron media y último valor como sensibilidad. La mediana es robusta a datos aislados; la media es sensible a ellos; el último valor imita un "cierre" pero depende del ruido del último registro.

La serie horaria/intradía se usará, si hace falta, como análisis de sensibilidad y de volatilidad.

## 5. Plan de etapas

| Versión | Etapa | Contenido |
|---|---|---|
| 0.1.0 | Auditoría | **(completada)** |
| 0.2.0 | Limpieza | **(completada)** Cero → NA, banderas de calidad, variables derivadas, comparación de frecuencias y agregaciones, datasets procesados |
| 0.3.0 | Exploración | **(completada)** 14 gráficos, variaciones porcentuales, correlaciones (Pearson y Spearman), correlación cruzada, episodios de volatilidad, con interpretación en `informe_exploratorio.md` |
| 0.4.0 | Análisis temporal | **(completada)** Partición cronológica, ADF/KPSS, `ndiffs`, ACF/PACF, Ljung-Box, descomposición STL, efecto del día de la semana, puntos de quiebre, variabilidad y normalidad, con interpretación en `informe_temporal.md` |
| 0.5.0 | Modelado | **(completada)** Naive, Seasonal Naive, media móvil (7 y 30 días), ETS, ARIMA y SARIMA (este último como contraste, sin evidencia de estacionalidad), en Bs y en logaritmo; diagnóstico de residuos; interpretación en `informe_modelado.md` |
| 0.6.0 | Evaluación | **(completada)** Origen móvil en validación y prueba, MAE, RMSE, MSE, MASE, sMAPE y MAPE, Diebold-Mariano frente al Naive, cobertura de intervalos y selección con regla declarada; interpretación en `informe_evaluacion.md` |
| 0.7.0 | Pronóstico | **(completada)** Reajuste con todos los datos, horizonte configurable (30 días), intervalos del 95 %, modelo principal según la regla de la v0.6.0 y alternativa documentada; interpretación en `informe_pronostico.md` |
| 0.8.0 | Dashboard | **(completada)** Tablero Shiny (bslib + plotly + DT) con 6 pestañas, descarga del pronóstico y 28 pruebas; lee resultados, no recalcula; guía en `guia_dashboard.md` |
| 1.0.0 | Proyecto final | **(completada)** Informes RMarkdown (exploratorio y final), reproducción opcional de todo el pipeline, inventario de entregables y 30 pruebas finales |

## 6. Partición temporal (consideración importante)

Con los 858 días usables (22/07/2024 – 26/11/2026) y 70 / 15 / 15 %:

| Partición | Desde | Hasta | Días |
|---|---|---|---|
| Entrenamiento | 22/07/2024 | 14/03/2026 | 601 |
| Validación | 15/03/2026 | 20/07/2026 | 128 |
| Prueba | 21/07/2026 | 26/11/2026 | 129 |

**Las dos rupturas detectadas (29/04/2026 y 27/06/2026) caen dentro de la validación**, y la prueba queda íntegramente después de ellas. Para el punto medio del paralelo esto no invalida la división, pero hay que tenerlo presente al interpretar las métricas. Para el oficial el entrenamiento sería una línea constante: por eso se tratará aparte. Además se evaluará *rolling forecasting origin* (origen móvil) para no depender de una única división.

**Regla de partición (v0.4.0):** `n_ent = round(n × 0,70)` y el fin de la validación en `round(n × 0,85)`; la prueba toma el resto. Con 858 días: 601 / 128 / 129.

**Base de las pruebas inferenciales (decisión de v0.4.0):** por defecto se usa **solo el entrenamiento** (`BASE_INFERENCIA = "entrenamiento"`) para que validación y prueba no influyan en decisiones previas al modelado. Los puntos de quiebre y los gráficos de comparación de particiones usan la serie completa y son solo descriptivos. Los p-valores de ADF y KPSS son los acotados de las tablas de los paquetes (≤ 0,01 / ≥ 0,10). El nivel de significancia (0,05) está en `NIVEL_SIGNIFICANCIA`.

**Selección de modelos dentro de una familia (v0.5.0):** menor AICc con una regla de parsimonia: entre los modelos a no más de 2 unidades de AICc del mejor se elige el de menos parámetros (`UMBRAL_DELTA_AICC_PARSIMONIA` en `configuracion/parametros_modelos.R`). El AICc solo compara modelos de la misma familia, escala y datos; **la elección entre familias y entre Bs y logaritmo se hará con validación (v0.6.0)**. Esta regla se adoptó después de ver los resultados y está declarada en el informe de modelado.

**Evaluación y selección entre modelos (v0.6.0):** la regla se escribió en `parametros_modelos.R` **antes** de calcular resultados. (1) Origen móvil en validación, con los parámetros del entrenamiento. (2) Puntaje = media geométrica del RMSE relativo al Naive en los horizontes de `HORIZONTES_EVALUACION` (1, 7, 14 y 30 días). (3) Se elige el menor puntaje; la mejora está *respaldada* solo si, en al menos `UMBRAL_HORIZONTES_SIGNIFICATIVOS` (2) horizontes, el RMSE es menor que el del Naive y Diebold-Mariano da p < `NIVEL_SIGNIFICANCIA`. (4) Si no está respaldada, el modelo recomendado es el Naive. (5) La prueba se evalúa una sola vez, con los modelos reajustados con entrenamiento + validación, y solo confirma: no se usa para elegir ni ajustar.

**Pronóstico final (v0.7.0):** no se vuelve a elegir modelo. Se reajusta cada modelo con los 858 días (misma especificación) y se pronostica desde el último dato. El principal es el recomendado por la regla de la v0.6.0 (`MODELO_PRINCIPAL = "automatico"`); la alternativa, el mejor numérico en validación. Los intervalos son los del propio modelo (normales para Naive, ARIMA y ETS; cuantiles empíricos de errores pasados para las medias móviles) y se acompañan de la cobertura observada en la prueba.

## 7. Métricas

MAE, RMSE y MSE (error en las mismas unidades / al cuadrado), MASE (compara contra el modelo ingenuo; < 1 es mejor que el ingenuo), sMAPE y MAPE (error porcentual). MAPE solo se usa si no hay valores reales iguales a cero en el periodo evaluado (tras tratar el cero como NA, esta condición se cumple en el paralelo).

## 8. Paquetes de R previstos

| Paquete | Utilidad | Etapa |
|---|---|---|
| readr | Leer/escribir CSV | v0.1.0 (en uso) |
| dplyr, tidyr | Transformar y reorganizar tablas | v0.1.0 (en uso) |
| lubridate | Fechas y horas | v0.1.0 (en uso) |
| ggplot2, scales | Gráficos y formatos de ejes | v0.1.0 (en uso) |
| forecast | `ndiffs` (v0.4.0), Naive, ETS, ARIMA/SARIMA (v0.5.0, en uso); métricas y validación con origen móvil (`tsCV`) | v0.4.0 – v0.7.0 |
| tseries | Pruebas ADF y KPSS, Jarque-Bera | v0.4.0 (en uso) |
| strucchange | Puntos de quiebre en la media (`breakpoints`) | v0.4.0 (en uso) |
| zoo | Ventanas móviles y series ordenadas por tiempo | v0.3.0 – v0.4.0 |
| shiny, bslib | Aplicación web local y diseño | v0.8.0 |
| plotly | Gráficos interactivos | v0.8.0 |
| DT | Tablas interactivas | v0.8.0 |
| rmarkdown, knitr | Informes `.Rmd` | v1.0.0 |

Se evitarán paquetes innecesarios. La elección entre `forecast` y la familia `fable` se confirma en v0.5.0; se propone `forecast` por su documentación abundante y su sencillez para quien aprende.

## 9. Límites declarados

Los pronósticos serán estimaciones estadísticas con incertidumbre; **no garantizan** el comportamiento futuro del mercado y no se justificarán con hechos futuros inventados.
