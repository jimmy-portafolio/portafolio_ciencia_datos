# Informe de análisis estadístico temporal (Etapa 4 · v0.4.0)

**Proyecto:** Análisis, modelado y pronóstico de series de tiempo del dólar oficial y paralelo en Bolivia
**Script:** `scripts/versiones/v0.4.0_analisis_temporal.R`
**Datos usados:** `datos/procesados/serie_temporal.csv`, solo los días con `usar_en_modelo = TRUE` (858 días continuos, 22/07/2024 – 26/11/2026).
**Variable objetivo:** punto medio del paralelo, (compra + venta) / 2, en Bs por USD.
**Alcance:** este informe **contrasta propiedades estadísticas** de la serie (estacionariedad, memoria, estacionalidad, variabilidad). No ajusta modelos de pronóstico (eso es la v0.5.0) y **no atribuye causas** económicas ni políticas: los datos no las contienen.

> Cómo leer este informe: cada gráfico tiene **qué muestra**, **qué se observa** y **qué cuidado hay que tener**. Las cifras salen de `resultados/tablas/v0.4.0_*.csv` y fueron comparadas con un cálculo independiente hecho con otra herramienta (135 comparaciones; coinciden). Las pruebas se hicieron en R 4.3.3 sobre Linux; la corrida en Windows está pendiente (bitácora B022).

---

## 1. Partición cronológica y muestra de las pruebas

Se divide la serie **sin mezclar fechas** (70 % / 15 % / 15 %, configurable en `config.R`):

| Partición | Del | Al | Días | Nivel medio (Bs) | Desv. del nivel | Desv. del cambio diario (Bs) |
|---|---|---|---|---|---|---|
| Entrenamiento | 22/07/2024 | 14/03/2026 | 601 | 11,83 | 2,06 | 0,181 |
| Validación | 15/03/2026 | 20/07/2026 | 128 | 9,82 | 0,39 | 0,058 |
| Prueba | 21/07/2026 | 26/11/2026 | 129 | 11,85 | 0,31 | 0,148 |

**Decisión metodológica:** las pruebas inferenciales usan **solo el entrenamiento** (`BASE_INFERENCIA = "entrenamiento"`). Si se usara la serie completa, la información de validación y prueba influiría en decisiones previas al modelado (fuga de información). Se puede cambiar a `"completa"` en `config.R`.

**Lo importante de la partición:** las tres partes **no se parecen**. El entrenamiento contiene las grandes olas (rango 8,99–17,83); la validación es una etapa baja y tranquila (media 9,82); la prueba es más estable en nivel pero con cambios diarios más grandes que la validación. Los modelos se evaluarán, por tanto, en condiciones distintas a las que vieron al ajustarse. Esto es una limitación de los datos, no un error del procedimiento.

---

## 2. Resumen en diez líneas

1. **El nivel del paralelo no es estacionario:** ADF no rechaza la raíz unitaria (estadístico −1,14; p ≥ 0,10) y KPSS rechaza la estacionariedad (1,65; p ≤ 0,01). Ambas pruebas coinciden, también con el logaritmo.
2. **La primera diferencia sí es estacionaria:** ADF −10,20 (p ≤ 0,01) y KPSS 0,29 (p ≥ 0,10). Ambas coinciden. `ndiffs` sugiere d = 1 con ADF y con KPSS.
3. **La memoria de los cambios es corta:** el cambio de un día se parece al del día anterior (autocorrelación 0,31 en el rezago 1); la autocorrelación parcial es significativa en los rezagos 1, 2 y 3.
4. **Los cambios no son ruido blanco:** Ljung-Box rechaza independencia en los rezagos 7, 14 y 30.
5. **La estacionalidad en el *nivel* es prácticamente nula:** fuerza estacional STL de 0,015 (semanal) y 0,013 (30 días), en una escala de 0 a 1.
6. **Sí hay diferencias entre días de la semana en los cambios**, sobre todo en su *tamaño*: domingo y lunes se mueven poco (|d| medio de 0,037 Bs) y el jueves mucho (0,140 Bs). Tanto ANOVA como Kruskal-Wallis lo detectan (p < 0,002).
7. **La variabilidad se agrupa:** los días de cambios grandes tienden a seguir a días de cambios grandes (autocorrelación de |d| de 0,39 y 0,26 en los rezagos 1 y 2).
8. **Colas muy pesadas:** curtosis en exceso de 23,7 y asimetría de 2,4; Jarque-Bera rechaza la normalidad con claridad.
9. **La variabilidad no es pareja según el nivel:** el tramo medio (10,63–12,48 Bs) es el más variable, tanto en Bs (0,215) como en %. No crece de forma sistemática con el nivel.
10. **Cambios de régimen:** el criterio BIC elige 4 puntos de quiebre en la media del nivel (hasta 5 posibles). Es una descripción, no una explicación.

---

## 3. Tablas generadas (15)

| Tabla | Contenido |
|---|---|
| `v0.4.0_01_particiones` | Fechas, tamaño y estadísticos de entrenamiento / validación / prueba |
| `v0.4.0_02_estacionariedad` | ADF y KPSS (nivel y tendencia) para nivel, logaritmo, diferencia y retorno logarítmico |
| `v0.4.0_02b_veredicto_estacionariedad` | Veredicto combinado de ADF y KPSS por serie |
| `v0.4.0_03_diferenciacion_sugerida` | Número de diferencias sugerido (`forecast::ndiffs`) |
| `v0.4.0_04_acf_pacf` | ACF y PACF hasta el rezago 40 para cuatro series, con banda del 95 % |
| `v0.4.0_05_ljung_box` | Prueba de Ljung-Box en rezagos 7, 14 y 30 |
| `v0.4.0_06_fuerza_estacional_stl` | Fuerza de tendencia y estacional (STL) con períodos 7 y 30 |
| `v0.4.0_07_efecto_dia_semana` | ANOVA y Kruskal-Wallis por día de la semana |
| `v0.4.0_07b_efecto_dia_semana_descriptivo` | Media, media absoluta y mediana absoluta del cambio por día |
| `v0.4.0_08_puntos_de_quiebre` | Quiebres en la media del nivel (0 a 5), con SCR y BIC |
| `v0.4.0_09_variabilidad_por_nivel` | Desviación del cambio por tercil del nivel del día anterior |
| `v0.4.0_10_normalidad_cambios` | Asimetría, curtosis en exceso y Jarque-Bera |
| `v0.4.0_11_oficial_variable_estacionariedad` | ADF y KPSS del oficial, solo los 152 días variables (muestra corta) |
| `v0.4.0_98_paquetes_y_versiones` | Paquetes y versiones usados |
| `v0.4.0_99_pruebas_de_funcionamiento` | 23 pruebas automáticas del script |

---

## 4. Interpretación de los gráficos

### Gráfico 01 — Partición cronológica (`v0.4.0_01_particion_cronologica.png`)
- **Qué muestra:** la serie con las tres particiones en colores distintos.
- **Qué se observa:** las divisiones caen el 14/03/2026 y el 20/07/2026. El entrenamiento incluye el máximo de 17,83 y el mínimo de 8,99.
- **Cuidado:** el orden en el tiempo se respeta siempre; no se hace validación cruzada con barajado.

### Gráfico 02 — Nivel frente a diferencia (`v0.4.0_02_nivel_vs_diferencia.png`)
- **Qué muestra:** arriba el nivel, abajo su cambio diario, en el entrenamiento.
- **Qué se observa:** el nivel deriva por tramos largos; el cambio diario oscila alrededor de cero con picos aislados.
- **Cuidado:** la imagen sugiere lo que confirman ADF y KPSS (tabla 02): diferenciar una vez basta para estabilizar la media. No significa que el modelo final deba ser una caminata aleatoria; eso se decide en la v0.5.0.

### Gráfico 03 — ACF y PACF del nivel (`v0.4.0_03_acf_pacf_nivel.png`)
- **Qué muestra:** correlación del nivel consigo mismo a distintos rezagos.
- **Qué se observa:** la ACF decae muy despacio (0,994 en el rezago 1; 0,872 en el 20). La PACF se corta tras el rezago 1 (0,994), con valores pequeños en 2 (−0,22) y 3 (0,10).
- **Cuidado:** esa ACF lenta es la huella típica de una serie no estacionaria; sus valores altos no indican una dependencia "fuerte" real, sino la tendencia.

### Gráfico 04 — ACF y PACF de la diferencia (`v0.4.0_04_acf_pacf_diferencia.png`)
- **Qué muestra:** lo mismo, para el cambio diario.
- **Qué se observa:** ACF significativa en los rezagos 1 (0,31), 8 (−0,08), 9 (−0,11) y 34 (0,08); PACF en 1, 2 (−0,17), 3 (0,09), 8 y 34. La banda del 95 % es ±0,08.
- **Cuidado:** con 40 rezagos y un nivel del 5 % se esperan ≈ 2 cruces por azar, por lo que los rezagos 34 y quizá el 8–9 deben tomarse con cautela. El patrón sólido es el rezago 1 (y 2–3 en la PACF): estructura de orden pequeño.

### Gráfico 05 — ACF de la volatilidad (`v0.4.0_05_acf_volatilidad.png`)
- **Qué muestra:** autocorrelación de |d| y de d².
- **Qué se observa:** |d| es significativa en los rezagos 1 (0,39), 2 (0,26), 5–9 (0,11–0,17) y 37. d² lo es en 1 (0,30), 2 (0,09 en el límite), 8 y 9.
- **Cuidado:** significa que **la dispersión de los cambios no es constante en el tiempo** (volatilidad agrupada). Un modelo que asuma errores con varianza fija generará intervalos de predicción demasiado optimistas en las rachas agitadas y demasiado anchos en las calmas.

### Gráfico 06 — Descomposición STL semanal (`v0.4.0_06_descomposicion_stl_semanal.png`)
- **Qué muestra:** tendencia, componente semanal y resto del nivel.
- **Qué se observa:** la tendencia explica casi todo (fuerza 0,99); el componente semanal es diminuto (fuerza 0,015). Con período 30: 0,013; en la diferencia, 0,021 (semanal) y 0 (30 días).
- **Cuidado:** que la estacionalidad **en el nivel** sea nula no contradice el hallazgo del gráfico 07, que trata del *tamaño* de los cambios, no de su nivel medio.

### Gráfico 07 — Efecto del día de la semana (`v0.4.0_07_efecto_dia_semana.png`)
- **Qué muestra:** cambio medio y tamaño medio del cambio por día.
- **Qué se observa:** |d| medio: lunes 0,038; martes 0,084; miércoles 0,098; **jueves 0,140**; viernes 0,092; sábado 0,084; domingo 0,037. El cambio medio varía de −0,054 (sábado) a +0,060 (jueves). Pruebas: ANOVA p = 0,0014 (d) y 0,0002 (|d|); Kruskal-Wallis p < 0,00001 y 0,000002.
- **Cuidado:** (a) la hipótesis nació de mirar la Etapa 3 y se contrasta con los mismos datos: hay riesgo de "múltiples miradas". (b) Las medias están muy influidas por pocos días extremos; por eso se muestran también las medianas (0,015 el domingo, 0,048 el sábado). (c) No se afirma por qué ocurre (por ejemplo, un ritmo de publicación de precios); los datos no lo dicen.

### Gráfico 08 — Puntos de quiebre (`v0.4.0_08_puntos_de_quiebre.png`)
- **Qué muestra:** la serie completa con segmentos de media constante.
- **Qué se observa:** el BIC más bajo es con 4 quiebres (2.146,9): primeros días de segmento 28/03/2025, 03/08/2025, 09/12/2025 y 16/07/2026. Con 0 quiebres el BIC es 3.523,6; con 5, 2.159,0. Tamaño mínimo de segmento: 128 días.
- **Cuidado:** usa la serie completa y es **solo descriptivo**; no sirve para elegir modelos sin fuga. Las fechas cambian según cuántos quiebres se permitan (con uno: 01/11/2025; con dos: 03/04/2025 y 29/10/2025); son una aproximación, no un día exacto de "cambio".

### Gráfico 09 — Comparación de particiones (`v0.4.0_09_comparacion_particiones.png`)
- **Qué muestra:** cajas del nivel y del cambio diario por partición.
- **Qué se observa:** el nivel es muy distinto (mediana ≈ 11,2 / 9,9 / 11,9); el cambio diario del entrenamiento tiene las colas más largas (hasta ±1), la validación la caja más estrecha.
- **Cuidado:** modelos que funcionen bien en validación (tranquila) pueden fallar en la prueba (más agitada), y viceversa. Hay que comparar contra la referencia ingenua en cada partición.

### Gráfico 10 — Variabilidad según el nivel (`v0.4.0_10_variabilidad_segun_nivel.png`)
- **Qué muestra:** desviación del cambio en Bs y del retorno logarítmico (%) por tramo de nivel del día anterior.
- **Qué se observa:** en Bs: 0,109 / 0,215 / 0,200; en %: 1,09 / 1,83 / 1,37. El tramo bajo (≤ 10,63) es el más calmo en ambas medidas.
- **Cuidado:** si el cambio en Bs creciera con el nivel y el retorno % fuera parejo, convendría el logaritmo. Aquí ninguna escala es pareja, así que **la decisión sobre transformar queda pendiente** de la comparación de modelos en la v0.5.0.

### Gráfico 11 — Gráfico Q-Q de los cambios (`v0.4.0_11_qq_cambios_diarios.png`)
- **Qué muestra:** cuantiles reales frente a los de una normal.
- **Qué se observa:** el centro sigue la línea; ambos extremos se separan fuertemente (hasta ≈ +1,6 y −0,9 Bs). Curtosis en exceso 23,7 (retorno % 25,4); asimetría 2,4.
- **Cuidado:** los intervalos de predicción basados en normalidad subestimarán la probabilidad de saltos grandes. No se eliminan esos días: son datos reales, aunque 15 de los días de entrenamiento están marcados `dia_revisar`.

---

## 5. El dólar oficial variable (muestra corta)

Con solo 152 días variables (desde 28/06/2026), el nivel del oficial (venta) rechaza la raíz unitaria en ADF (−4,14) pero también rechaza la estacionariedad en KPSS (1,17; p ≤ 0,01): **las dos pruebas se contradicen**. Su primera diferencia es estacionaria con ambas (ADF −5,04; KPSS 0,13). Con una muestra tan corta y un salto inicial de +39,8 % en una sola jornada, **no es posible un análisis fiable** del oficial como serie propia; se declara como limitación.

---

## 6. Implicaciones para la Etapa 5 (modelado)

Son **hipótesis de trabajo**, no decisiones:

- **Diferenciar una vez (d = 1)** parece suficiente; probar también d = 0 con tendencia como contraste.
- **Órdenes pequeños** (p, q hasta ≈ 3) son coherentes con la ACF y la PACF de la diferencia.
- **Seasonal Naive y SARIMA no están respaldados por la fuerza estacional** (≈ 0,015): se incluyen como pide el proyecto, pero se espera que no superen a la referencia ingenua en el nivel.
- **Estacionalidad anual no evaluable:** el entrenamiento cubre ≈ 1,65 años, insuficiente para estimarla.
- **Intervalos de predicción:** la volatilidad agrupada y las colas pesadas obligan a mirar la cobertura real de los intervalos en la etapa 6, no solo su ancho teórico.
- **Transformación logarítmica:** pendiente de decidir por desempeño en validación.
- **La referencia ingenua será exigente:** con alta persistencia diaria, superarla en horizontes cortos es difícil.

---

## 7. Límites declarados

- Los resultados dependen de la muestra de entrenamiento (601 días) y de dos mercados con regímenes cambiantes; **no hay garantía de que se repitan** en otra etapa.
- Las pruebas ADF y KPSS informan p-valores acotados por la tabla (≤ 0,01 / ≥ 0,10); se reportan como límites, no como valores exactos.
- Se hicieron múltiples pruebas (≈ 25); algunas significancias de poco margen pueden ser casuales.
- Los puntos de quiebre usan la serie completa y no se emplean para seleccionar modelos.
- La zona horaria (UTC) y la unidad (Bs por USD) son supuestos documentados.
- Los informes en formato RMarkdown (`.Rmd`) se entregan en la **v1.0.0**.
