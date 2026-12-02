# Informe de evaluación (Etapa 6 · v0.6.0)

**Proyecto:** Análisis, modelado y pronóstico de series de tiempo del dólar oficial y paralelo en Bolivia
**Script:** `scripts/versiones/v0.6.0_evaluacion.R` · **Parámetros:** `configuracion/parametros_modelos.R` (sección v0.6.0)
**Variable evaluada:** punto medio del paralelo, (compra + venta) / 2, en Bs por USD.
**Particiones (cronológicas):** entrenamiento 601 días (hasta 14/03/2026) · validación 128 días (15/03 a 20/07/2026) · prueba 129 días (21/07 a 26/11/2026).
**Alcance:** mide qué tan bien pronostican los 9 modelos de la v0.5.0 con datos que no vieron. **No genera el pronóstico final** (v0.7.0), no cambia ninguna especificación y no atribuye causas económicas ni políticas.

> Cómo leer este informe: cada gráfico tiene **qué muestra**, **qué se observa** y **qué cuidado hay que tener**. Las cifras salen de `resultados/tablas/v0.6.0_*.csv`. Se recalcularon con otra herramienta (241 comparaciones de métricas, pruebas de Diebold-Mariano y cobertura del Naive; el error a un día del ARIMA también): coinciden. Las pruebas se hicieron en R 4.3.3 sobre Linux; la corrida en Windows está pendiente de confirmación (bitácora B034).

---

## 1. Resumen en doce líneas

1. **Método:** *origen móvil*. Cada día de la partición se toma como "hoy"; cada modelo pronostica hasta 30 días y se compara con lo que realmente pasó. Así se obtienen 128 pronósticos a 1 día en validación (99 a 30 días) y 129 en prueba (100 a 30 días).
2. **Regla de selección fijada antes de ver resultados** (`parametros_modelos.R`): puntaje = media geométrica del RMSE relativo al Naive en 1, 7, 14 y 30 días; un modelo "gana" solo si, además de tener el menor puntaje, supera al Naive en al menos 2 de los 4 horizontes con la prueba de Diebold-Mariano (p < 0,05). Si no, **se recomienda el Naive**.
3. **En validación, el mejor puntaje fue del ARIMA (0,981)**, o sea, 1,9 % menos de error que el Naive. **Ningún modelo fue significativamente mejor en ningún horizonte.** Por la regla, **el modelo recomendado es el Naive.**
4. Cinco modelos (ARIMA, SARIMA, ETS, ETS log, ARIMA log) quedaron entre 0,981 y 0,982: **prácticamente empatados entre sí y con el Naive.** Las medias móviles (1,26 y 1,80) y el Naive estacional (1,33) fueron claramente peores.
5. **Las medias móviles y el Naive estacional pierden de forma significativa a 1 día** (error 1,9 a 4,2 veces el del Naive): promediar o repetir "el mismo día de la semana pasada" descarta información reciente que en esta serie sí importa.
6. **En prueba (se evaluó una sola vez), la familia ARIMA mejoró al Naive a 1 día:** RMSE 0,130 frente a 0,147 Bs (12 % menos), con Diebold-Mariano p = 0,041. **A 7, 14 y 30 días no hay diferencia** (cociente entre 0,99 y 1,02).
7. **ETS pasó de ligeramente mejor (validación) a peor que el Naive (prueba):** hasta 13 % más de error a 30 días. La ventaja pequeña de validación no se confirmó.
8. **Esa mejora a 1 día en prueba no cambia la recomendación.** La regla se declaró antes y la prueba solo confirma; no se usa para elegir. Se informa como hallazgo: es una ganancia pequeña, de un solo horizonte, con p cercana a 0,05 entre 32 comparaciones (ver §6).
9. **Los intervalos del 95 % cubrieron de más en validación (casi 100 %) y cerca de lo prometido en prueba** (96,7 % a 98,2 % en promedio). A 30 días cubren 100 %: son anchos (3,6 a 4,3 Bs de ancho medio), poco informativos.
10. **Los dos periodos son muy distintos.** En validación el Naive a 1 día tiene un error absoluto medio de 0,035 Bs; en prueba, 0,087 Bs (2,5 veces más). Un modelo no se puede juzgar con una sola ventana de ese tipo.
11. **Cuidado estadístico:** los orígenes consecutivos comparten información, por eso los errores no son independientes. Los p-valores usan la corrección de Harvey para ello, pero con ~100 a 130 orígenes siguen siendo orientativos.
12. **Consecuencia para la v0.7.0:** el pronóstico de referencia es el Naive (último valor conocido). El ARIMA(0,1,2) se publicará como alternativa documentada, útil sobre todo para el primer día, con la advertencia de que a más de 1 día no mejora al Naive.

---

## 2. Cómo se evaluó

| Elemento | Qué se hizo |
|---|---|
| Origen móvil | Todo día de la partición es un origen; el modelo ve datos solo hasta ese día. Los objetivos nunca salen de la partición |
| Validación | Modelos con los **parámetros del entrenamiento** (no se reestiman). Solo se actualiza el estado con la información observada hasta cada origen |
| Prueba | Mismos 9 modelos, **misma especificación**, reajustados con entrenamiento + validación. Se evalúan **una sola vez** |
| Horizontes | Todos de 1 a 30 días en tablas; claves para decidir: 1, 7, 14 y 30 días |
| Métricas | ME (sesgo), MAE, MSE, RMSE, MASE (escala: error medio absoluto del Naive a 1 día en el entrenamiento, 0,0817 Bs), MAPE y sMAPE |
| Comparación con el Naive | Cociente RMSE modelo / RMSE Naive y prueba de Diebold-Mariano (pérdida cuadrática, varianza ajustada al horizonte, corrección de Harvey) |
| Intervalos | Cobertura (¿cayó lo real dentro?), ancho medio y puntaje de Winkler (penaliza intervalos angostos que fallan) |
| Intervalos de la media móvil | Cuantiles empíricos de los errores pasados a cada horizonte (no tiene intervalo teórico) |

**Qué significa el MASE:** 1 = el modelo se equivoca igual que el Naive a un día dentro del entrenamiento. Menos de 1 es mejor que eso; más de 1, peor. En validación el Naive a 1 día tiene MASE 0,42 y en prueba 1,06: **la prueba fue un periodo más difícil que el entrenamiento y la validación.**

**Dos casos especiales que no son errores:**
- El **Naive estacional (7)** repite el valor de hace una semana. A 7 y 14 días (múltiplos de 7) su pronóstico es idéntico al del Naive, por eso su cociente es 1,00 y Diebold-Mariano no se puede calcular (se rotula "Idéntico al Naive").
- Un modelo con los mismos parámetros que el del entrenamiento puede quedar ligeramente por debajo del Naive "por azar muestral"; por eso se exige significancia, no solo un puntaje menor.

---

## 3. Gráficos

### 3.1 `v0.6.0_01_rmse_por_horizonte.png` — Error según el horizonte
**Qué muestra:** el RMSE (error típico, en Bs por USD) de cada modelo según cuántos días adelante se pronostica. Arriba, validación; abajo, prueba. El Naive va en línea discontinua gruesa.
**Qué se observa:**
- En validación el error crece de forma regular: de 0,06 Bs a 1 día a 0,43 Bs a 30 días. Los cinco modelos de ETS y ARIMA están pegados al Naive en todo el rango.
- Las medias móviles y el Naive estacional arrancan mucho más arriba (0,11 a 0,25 Bs a 1 día).
- En prueba el error es más grande (0,15 Bs a 1 día; 0,43 a 7 días) y **deja de crecer** después de la primera semana: parece una meseta. La media móvil de 7 días queda por debajo del resto entre 14 y 30 días, pero eso no es significativo (ver §3.2).
**Cuidado:** los horizontes comparten orígenes, por lo que las curvas son suaves por construcción, no porque el error sea predecible.

### 3.2 `v0.6.0_02_rmse_relativo_al_naive.png` — ¿Alguien le gana al Naive?
**Qué muestra:** el cociente RMSE modelo / RMSE Naive en los cuatro horizontes clave. Verde = mejor que el Naive; rojo = peor. `*` mejora significativa y `†` peor significativo (Diebold-Mariano, 5 %).
**Qué se observa:**
- En validación **no hay ningún asterisco**: lo mejor es 0,94 (ARIMA a 1 día, p = 0,39). Hay `†` en media móvil 7 d (1,86), media móvil 30 d (4,24 y 1,76) y Naive estacional (2,98), todos a 1 día o 7 días.
- En prueba hay tres `*`: **ARIMA, ARIMA (log) y SARIMA a 1 día (0,88)**. ETS (log) tiene un `†` a 30 días (1,14).
- Entre 7 y 30 días los cocientes de la familia ARIMA van de 0,99 a 1,02: **empate con el Naive**.
**Cuidado:** son 32 comparaciones por partición; con un nivel de 5 %, se esperan 1 o 2 "significativos" por azar. Las tres marcas a 1 día no son independientes (son modelos casi idénticos), así que cuentan como un solo hallazgo.

### 3.3 `v0.6.0_03_cobertura_de_intervalos.png` — ¿Cumplen los intervalos del 95 %?
**Qué muestra:** de todos los pronósticos con intervalo del 95 %, qué porcentaje tuvo el valor real dentro. La línea discontinua marca el 95 % prometido. El eje empieza en 90 %.
**Qué se observa:**
- **Validación:** prácticamente todo en 99 % a 100 %. Los intervalos son **demasiado anchos** para un periodo tranquilo (se calibraron con el entrenamiento, que tuvo más variación).
- **Prueba:** entre 93 % y 99 % a 1, 7 y 14 días (cerca de lo prometido) y 100 % a 30 días en casi todos los modelos.
- Sin ningún modelo por debajo de 91 %, no hay intervalos "peligrosamente angostos".
**Cuidado:** que cubran de más a 30 días significa que el intervalo es seguro pero poco informativo (§3.4). Con orígenes solapados, ±2 a 3 puntos de diferencia no son concluyentes.

### 3.4 `v0.6.0_04_ancho_de_intervalos.png` — Cuán anchos son los intervalos
**Qué muestra:** el ancho medio del intervalo (en Bs por USD) según el horizonte.
**Qué se observa:** crece con el horizonte, de 0,6 Bs a 1 día hasta 3,6 a 4,7 Bs a 30 días. En prueba, los intervalos del Naive son más angostos que los del ARIMA y ETS a todos los horizontes (por ejemplo, 3,57 frente a 4,33 Bs a 30 días) y aun así cubren 100 %. El ancho del Naive estacional crece en escalones cada 7 días.
**Cuidado:** un intervalo más ancho cubre más pero informa menos; hay que leerlo junto al gráfico 3.3. La tabla 04 y 08 también traen el puntaje de Winkler.

### 3.5 `v0.6.0_05_pronosticos_de_ejemplo.png` — Un ejemplo concreto
**Qué muestra:** el pronóstico a 30 días desde el primer día de validación (arriba) y de prueba (abajo), con el intervalo del 95 % del ARIMA, comparado con lo que ocurrió.
**Qué se observa:** en ambos casos los pronósticos puntuales son **casi una línea horizontal** (el último valor conocido); la diferencia entre Naive, ETS y ARIMA es de centésimas de Bs. En validación lo real queda pegado a la línea. En prueba, lo real **sube cerca de 1 Bs** durante la primera semana y se queda por encima del pronóstico; el intervalo lo contiene, pero por poco.
**Cuidado:** un solo origen sirve para entender el método, **no para juzgar el desempeño**. No se interpreta la subida como efecto de ninguna causa económica o política; el informe no tiene base para atribuirla.

### 3.6 `v0.6.0_06_errores_a_un_dia.png` — Cómo se distribuyen los errores a un día
**Qué muestra:** la distribución del error (real − pronóstico) a 1 día de cada modelo.
**Qué se observa:** en validación, ETS y ARIMA tienen cajas tan angostas como el Naive; las medias móviles y el Naive estacional tienen cajas más anchas y desplazadas a la derecha (**error medio positivo**: tienden a quedar por debajo de lo real cuando la serie sube). En prueba, la familia ARIMA tiene una caja casi igual a la del Naive, con los errores extremos algo menos alejados. Hay errores atípicos grandes en todos los modelos.
**Cuidado:** el eje se recorta en los percentiles 0,5 y 99,5 para ver las cajas; algunos errores extremos quedan fuera del recuadro.

### 3.7 `v0.6.0_07_validacion_frente_a_prueba.png` — ¿Se confirma lo visto en validación?
**Qué muestra:** el puntaje (media geométrica del RMSE relativo al Naive) de cada modelo en validación (azul) y en prueba (rojo). 1× = igual que el Naive; a la izquierda, mejor.
**Qué se observa:**
- **Se confirma:** ARIMA, ARIMA (log) y SARIMA (ligeramente mejores que el Naive en ambas, de 0,98 a 0,97); media móvil 7, media móvil 30 y Naive estacional (peores en ambas).
- **No se confirma:** ETS y ETS (log) pasan de 0,98 en validación a 1,07 y 1,08 en prueba. **Su "ventaja" en validación no se sostuvo.**
**Cuidado:** que ARIMA se sostenga es alentador, pero la diferencia es de 2 a 3 % del RMSE: su significancia se vio solo a 1 día.

---

## 4. Tablas principales

| Tabla | Contenido |
|---|---|
| `v0.6.0_01_esquema_evaluacion.csv` | Cantidad de orígenes por horizonte, fechas de primer y último origen y objetivo |
| `v0.6.0_02_metricas_validacion.csv` / `06_metricas_prueba.csv` | ME, MAE, MSE, RMSE, MASE, MAPE, sMAPE y cociente frente al Naive, por modelo y horizonte 1 a 30 |
| `v0.6.0_03_diebold_mariano_validacion.csv` / `07_…prueba.csv` | Estadístico, p-valor y veredicto frente al Naive, por modelo y horizonte clave |
| `v0.6.0_04_cobertura_intervalos_validacion.csv` / `08_…prueba.csv` | Cobertura, ancho y puntaje de Winkler, por horizonte y global |
| `v0.6.0_05_seleccion_modelo_validacion.csv` | Puntaje, horizontes significativos, seleccionado y **recomendado** |
| `v0.6.0_09_comparacion_validacion_prueba.csv` | Puntaje en ambas particiones y si se confirma |
| `v0.6.0_10_pronosticos_evaluados.csv` | Cada pronóstico evaluado (modelo, fechas de origen y objetivo, real, punto, intervalo, error) en horizontes clave |
| `v0.6.0_99_pruebas_de_funcionamiento.csv` | 29 pruebas automáticas |

**Selección en validación (regla fijada antes):**

| Posición | Modelo | Puntaje | Horizontes significativos | Recomendado |
|---|---|---|---|---|
| 1 | ARIMA | 0,9805 | 0 | No |
| 2 | SARIMA | 0,9814 | 0 | No |
| 3 | ETS (log) | 0,9818 | 0 | No |
| 4 | ETS | 0,9823 | 0 | No |
| 5 | ARIMA (log) | 0,9824 | 0 | No |
| 6 | **Naive** | 1,0000 | — | **Sí** |
| 7 | Media móvil 7 d | 1,2644 | 0 | No |
| 8 | Naive estacional (7) | 1,3308 | 0 | No |
| 9 | Media móvil 30 d | 1,7967 | 0 | No |

---

## 5. Resultados detallados en los horizontes clave (RMSE en Bs por USD)

| Modelo | Valid. 1 d | Valid. 7 d | Valid. 14 d | Valid. 30 d | Prueba 1 d | Prueba 7 d | Prueba 14 d | Prueba 30 d |
|---|---|---|---|---|---|---|---|---|
| Naive | 0,059 | 0,179 | 0,296 | 0,432 | 0,147 | 0,426 | 0,453 | 0,436 |
| ARIMA | 0,056 | 0,177 | 0,295 | 0,431 | **0,130** | 0,423 | 0,457 | 0,439 |
| ETS | 0,059 | 0,172 | 0,291 | 0,431 | 0,148 | 0,450 | 0,508 | 0,491 |
| Media móvil 7 d | 0,110 | 0,225 | 0,316 | 0,443 | 0,287 | 0,438 | 0,413 | 0,399 |

El MASE de los modelos competitivos a 1 día en prueba es ≈ 1,00 a 1,06; a 30 días, ≈ 3,6 a 4,2. En ambas particiones, el sMAPE del Naive a 30 días es de 3,3 % (validación) y 2,5 % (prueba): **a un mes, el pronóstico puede equivocarse en promedio por un 2 % a 3 % del valor del dólar paralelo.**

---

## 6. Interpretación y límites

1. **Lo que sí se puede decir:** a 1 día, la familia ARIMA fue igual o ligeramente mejor que el Naive en ambas particiones; a 7 días o más, **nada supera de forma consistente al Naive**. Es el comportamiento típico de una serie donde el último valor concentra casi toda la información útil.
2. **Lo que no se puede decir:** que el ARIMA es "mejor" de forma demostrada. En validación no fue significativo; en prueba lo fue a un solo horizonte, con p = 0,04, entre 32 comparaciones, y con un periodo de prueba que difiere mucho del de validación.
3. **Honestidad metodológica:** (a) la regla de selección se escribió antes de calcular los resultados; (b) la prueba se evaluó **una sola vez** y no se cambió nada después de verla (los cambios al script posteriores a ver resultados fueron solo correcciones de programación y de presentación de gráficos, sin tocar la regla ni los modelos: un argumento mal puesto, el tratamiento del caso "pronóstico idéntico al Naive" y ajustes de ejes y subtítulos; ver bitácora B030); (c) la regla de **parsimonia** de la v0.5.0 sí se adoptó después de ver los resultados de AICc (B026).
4. **Dos regímenes muy distintos:** el error del Naive a 1 día pasó de 0,035 a 0,087 Bs entre validación y prueba. Los parámetros estimados con el entrenamiento y reajustados con la validación pueden no representar periodos futuros de otro tipo; la advertencia de la v0.4.0 (varianza que cambia y puntos de quiebre) sigue vigente.
5. **Los intervalos** se basan en normalidad y varianza constante, supuestos que la v0.5.0 mostró que no se cumplen del todo. En la práctica cubrieron de más; podrían mejorarse en una etapa posterior (por ejemplo, con simulación de errores).
6. **Número efectivo de datos:** orígenes consecutivos se parecen mucho. Los p-valores son orientativos y no deben leerse como probabilidades exactas.
7. **Qué significa "pronóstico" aquí:** estadístico. Describe lo que el comportamiento pasado de la serie sugiere, con incertidumbre; no es una predicción económica ni una recomendación de compra o venta de divisas.

---

## 7. Consecuencias para la etapa siguiente (v0.7.0)

- **Modelo de referencia recomendado:** Naive (último valor conocido).
- **Alternativa documentada:** ARIMA(0,1,2) en Bs (y su par SARIMA, que da casi lo mismo), con la advertencia de que su ventaja se observa solo a 1 día.
- **No usar** como modelo principal: medias móviles, Naive estacional ni ETS.
- El pronóstico final se generará con los datos de entrenamiento + validación + prueba, horizonte de 30 días y nivel de confianza 95 %, y se mostrará con el intervalo y con una nota de incertidumbre.
- La v0.7.0 no vuelve a seleccionar modelos: aplica la decisión de esta etapa.

---

## 8. Cómo reproducir

1. Ejecutar antes `v0.2.0_limpieza.R` y `v0.5.0_modelado.R` (esta guarda `resultados/modelos/v0.5.0_modelos_entrenamiento.rds`).
2. Ejecutar `scripts/versiones/v0.6.0_evaluacion.R` (unos 10 segundos). Debe terminar con "Pruebas de funcionamiento: 29 de 29 correctas".
3. Dos ejecuciones seguidas generan tablas idénticas (se comprobó con MD5).
