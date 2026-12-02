# Informe de modelado (Etapa 5 · v0.5.0)

**Proyecto:** Análisis, modelado y pronóstico de series de tiempo del dólar oficial y paralelo en Bolivia
**Script:** `scripts/versiones/v0.5.0_modelado.R` · **Parámetros:** `configuracion/parametros_modelos.R`
**Variable modelada:** punto medio del paralelo, (compra + venta) / 2, en Bs por USD.
**Datos usados para ajustar:** **solo el entrenamiento**: 601 días, del 22/07/2024 al 14/03/2026. Validación (128 días) y prueba (129 días) **no se tocaron**.
**Alcance:** este informe describe cómo se ajustaron los modelos y si sus residuos se portan como se espera. **No evalúa el pronóstico** (eso es la v0.6.0), no genera el pronóstico final (v0.7.0) y no atribuye causas económicas ni políticas.

> Cómo leer este informe: cada gráfico tiene **qué muestra**, **qué se observa** y **qué cuidado hay que tener**. Las cifras salen de `resultados/tablas/v0.5.0_*.csv`. Se verificaron con un cálculo independiente hecho con otra herramienta (40 comparaciones; coinciden). Las pruebas se hicieron en R 4.3.3 sobre Linux; la corrida en Windows está pendiente de confirmación (bitácora B028).

---

## 1. Resumen en diez líneas

1. **Se ajustaron 9 modelos:** Naive, Naive estacional (7 días), media móvil de 7 y de 30 días, ETS y ARIMA (cada uno en Bs y en logaritmo, salvo que el ETS en logaritmo solo admite error aditivo), y SARIMA como contraste.
2. **ARIMA elegido (en Bs): ARIMA(0,1,2)**, dos parámetros de media móvil: θ₁ = 0,377 (error 0,041) y θ₂ = −0,066 (error 0,041, no significativo por sí solo). En la práctica es casi una media móvil de orden 1 sobre los cambios diarios.
3. **ARIMA elegido (en logaritmo): ARIMA(0,1,1)**, θ₁ = 0,375.
4. **El mejor AICc estricto era ARIMA(2,1,3)** (5 parámetros), pero le gana solo por 1,8 unidades al elegido, así que ambos son casi equivalentes; se aplicó una **regla de parsimonia** declarada (§3).
5. **Agregar deriva (tendencia lineal) no ayuda:** ARIMA(0,1,2) con deriva queda 2,0 unidades de AICc peor.
6. **SARIMA no mejora al ARIMA:** la parte estacional semanal empeora el AICc en 2,0 (el coeficiente estacional estimado es −0,005 con error 0,042, o sea, cero). Coincide con la v0.4.0 (estacionalidad en el nivel casi nula).
7. **ETS elegido (en Bs): ETS(M,Ad,N)**, con α = 0,998: el nivel casi copia el último dato. Se parece mucho a un Naive con una tendencia pequeña y amortiguada.
8. **Dentro de la muestra, el ARIMA tiene un error típico (RMSE) de 0,1445 Bs frente a 0,1531 del Naive** (5,6 % menos). Pero esto se mide sobre datos ya vistos: **no es evidencia de que pronostique mejor**.
9. **Los residuos del ARIMA ya no tienen autocorrelación detectable** (Ljung-Box p = 0,63; 0,23 y 0,11 en 7, 14 y 30 días), pero **su varianza no es constante** y sus colas son pesadas (curtosis en exceso 16,1; normalidad rechazada).
10. **Consecuencia para la etapa siguiente:** los intervalos de predicción basados en la normal pueden salir mal calibrados; hay que medir su cobertura real en validación.

---

## 2. Modelos ajustados

| Modelo | Escala | Especificación | AICc | Nota |
|---|---|---|---|---|
| Naive | Bs | Pronóstico = último valor | — | Referencia obligatoria |
| Naive estacional (7) | Bs | Pronóstico = valor de hace 7 días | — | Contraste |
| Media móvil 7 d | Bs | Promedio de los últimos 7 días | — | Pronóstico plano; intervalos empíricos |
| Media móvil 30 d | Bs | Promedio de los últimos 30 días | — | Pronóstico plano; intervalos empíricos |
| ETS | Bs | ETS(M,Ad,N) | 1.735,2 | Elegido entre 6 |
| ETS (log) | ln(x) | ETS(A,Ad,N) | −1.240,6 | Entre 3 (con transformación solo hay error aditivo) |
| ARIMA | Bs | ARIMA(0,1,2) | −427,4 | Parsimonia sobre 32 combinaciones |
| ARIMA (log) | ln(x) | ARIMA(0,1,1) | −3.431,7 | Parsimonia sobre 32 combinaciones |
| SARIMA | Bs | SARIMA(0,1,2)(1,0,0)[7] | −425,4 | Contraste; no mejora al ARIMA |

**Importante:** el AICc solo compara modelos de la **misma familia, la misma escala y los mismos datos**. No se puede comparar el AICc de un ARIMA en Bs con el de uno en logaritmo ni con el de un ETS. La decisión entre escalas y entre familias se tomará por **desempeño en validación** (v0.6.0).

Los modelos quedan guardados en `resultados/modelos/v0.5.0_modelos_entrenamiento.rds`.

---

## 3. Decisiones metodológicas de esta etapa

- **d = 1 en el ARIMA**, siguiendo la v0.4.0 (ADF y KPSS coinciden; `ndiffs` = 1).
- **Rejilla del ARIMA:** p y q de 0 a 3, con y sin deriva, en Bs y en logaritmo (64 modelos). Cada combinación se estima con dos métodos (CSS-ML y ML exacto) y se conserva el de mayor verosimilitud, porque con órdenes altos el método por defecto a veces se queda en un óptimo local (se detectó al verificar con otra herramienta).
- **Regla de parsimonia (`UMBRAL_DELTA_AICC_PARSIMONIA = 2`):** entre los modelos con AICc a no más de 2 unidades del mejor, se elige el de menos parámetros (a igualdad, el de menor AICc). Con valor 0 se elige el AICc mínimo puro. **Transparencia:** esta regla se adoptó después de ver que el AICc mínimo puro elegía ARIMA(2,1,3), con 5 parámetros y solo 1,8 unidades de ventaja. Es una regla corriente y está en la configuración, pero **no estaba definida de antemano**. Las tablas guardan tanto el modelo de menor AICc (`mejor_aicc`) como el elegido (`elegido`).
- **ETS:** se prueban 6 especificaciones en Bs (error aditivo o multiplicativo; sin tendencia, con tendencia o con tendencia amortiguada) y 3 en logaritmo. No se incluye estacionalidad por lo hallado en la v0.4.0.
- **SARIMA como contraste:** se toma el ARIMA base y se prueban las partes estacionales (P, Q) con P y Q en {0, 1}, excluyendo (0,0). No se diferencia estacionalmente. La metodología pide SARIMA "solo si hay evidencia"; no la hay, así que se ajusta únicamente para comprobarlo.
- **Variantes en logaritmo:** se ajustan para decidir después, con evidencia de validación, si conviene transformar. Los pronósticos en logaritmo, al volver a Bs, son medianas (no medias).
- **Referencias simples:** los intervalos de la media móvil se calculan con los errores reales que habría tenido en el entrenamiento a cada horizonte (cuantiles empíricos), porque no es un modelo probabilístico.
- **Ventana común de comparación:** todas las métricas dentro de la muestra usan los mismos 571 días (del 21/08/2024 al 14/03/2026), es decir, se descartan los primeros 30 días, que la media móvil de 30 necesita para arrancar.

---

## 4. Interpretación de los gráficos

### Gráfico 01 — Ajuste dentro de la muestra (`v0.5.0_01_ajuste_dentro_de_muestra.png`)
- **Qué muestra:** arriba, el entrenamiento completo con lo observado, el ajuste del ARIMA y el del ETS; abajo, un zoom a los últimos 90 días.
- **Qué se observa:** a la escala completa las tres líneas casi se superponen. En el zoom se ve que los ajustes **llegan un día tarde**: cuando el dato salta (por ejemplo a mediados de diciembre de 2025), el ajuste reacciona al día siguiente, y a veces se pasa (el ARIMA marca un pico cercano a 10,4 cuando lo observado llegó a 10,1).
- **Cuidado:** que las líneas se vean pegadas **no significa buen pronóstico**: cada punto ajustado solo predice un día adelante y conoce el día anterior. Con datos persistentes, repetir el último valor ya se ve "casi perfecto".

### Gráfico 02 — Rejilla de ARIMA (`v0.5.0_02_rejilla_arima_aicc.png`)
- **Qué muestra:** la diferencia de AICc (ΔAICc) de cada combinación (p, q) frente al mejor de su escala, en cuatro paneles (Bs y logaritmo, con y sin deriva).
- **Qué se observa:** los modelos sin parte de media móvil (q = 0) son claramente peores (ΔAICc de 19 a 80 con p = 0 y 1). Desde q = 1 las diferencias se reducen a pocas unidades. En Bs sin deriva hay varios modelos casi equivalentes: (2,3) es el de menor AICc (0), (3,3) a 0,7, (0,2) a 1,8 y (1,1) a 1,8; (0,1) queda a 2,3. En logaritmo (0,2) y (1,1) empatan en 0,0 y (0,1) está a 1,8. Las versiones con deriva nunca ganan.
- **Cuidado:** diferencias menores a 2 no son una "victoria" del modelo con menor AICc. Por eso se aplicó la regla de parsimonia; el borde negro marca el elegido. La elección entre (0,2), (1,1) y modelos mayores es frágil: lo que importa es que **todos son ARMA pequeños sobre una serie diferenciada una vez**.

### Gráfico 03 — Candidatos de ETS (`v0.5.0_03_candidatos_ets.png`)
- **Qué muestra:** ΔAICc de cada especificación de ETS, en Bs y en logaritmo.
- **Qué se observa:** en Bs gana ETS(M,Ad,N) por 11,0 unidades sobre ETS(M,N,N) (sin tendencia); los de error aditivo quedan muy atrás (44 a 79). En logaritmo gana ETS(A,Ad,N), con 11,5 unidades de ventaja sobre el que no tiene tendencia.
- **Cuidado:** en el modelo en logaritmo el parámetro de amortiguación (φ = 0,80) queda **en el borde inferior permitido**, lo que indica que la estimación está limitada por el rango del optimizador. En el modelo en Bs, la verosimilitud es muy plana: la otra herramienta encontró parámetros distintos con una verosimilitud casi igual. Los parámetros del ETS **no deben leerse con precisión**.

### Gráfico 04 — Contraste SARIMA (`v0.5.0_04_contraste_sarima.png`)
- **Qué muestra:** cuánto cambia el AICc al agregar parte estacional semanal al ARIMA(0,1,2).
- **Qué se observa:** todas las variantes con parte estacional empeoran el AICc: +2,01, +2,01 y +4,05. El coeficiente estacional del SARIMA elegido es −0,005 (error 0,042).
- **Cuidado:** esto concluye que **no hay estacionalidad semanal en el nivel**, no que los días de la semana sean irrelevantes: la v0.4.0 halló que el *tamaño* de los cambios sí varía por día. Eso afecta a la varianza, que este tipo de modelo no representa.

### Gráfico 05 — Residuos en el tiempo (`v0.5.0_05_residuos_en_el_tiempo.png`)
- **Qué muestra:** los residuos estandarizados (divididos por su desviación) del ARIMA y del ETS.
- **Qué se observa:** la mayoría están entre −2 y +2, pero hay **rachas de dispersión alta** (mayo–junio de 2025, agosto–septiembre de 2025, noviembre de 2025) y valores aislados de hasta ≈ 7 desviaciones. Entre periodos tranquilos los residuos son casi cero.
- **Cuidado:** se ve la **volatilidad agrupada**: el modelo supone que los errores tienen la misma dispersión siempre, y no es así. Los residuos del ETS multiplicativo son relativos (proporciones) y los del ARIMA están en Bs; por eso se estandarizan.

### Gráfico 06 — Autocorrelación de los residuos del ARIMA (`v0.5.0_06_acf_residuos_arima.png`)
- **Qué muestra:** arriba, la autocorrelación de los residuos; abajo, la de sus cuadrados.
- **Qué se observa:** arriba hay tres rezagos apenas fuera de la banda (9: −0,09; 15: 0,08; 26: 0,10) y Ljung-Box **no rechaza** (p = 0,63, 0,23 y 0,11): no queda memoria relevante. Abajo, los cuadrados tienen autocorrelación fuerte en los rezagos 1 (0,25), 2 (0,19) y 9 (0,15) y Ljung-Box lo confirma (p ≈ 0).
- **Cuidado:** con 30 rezagos se esperan 1 o 2 cruces por azar; tres cruces marginales no cambian la conclusión. En cambio, la agrupación de la varianza es robusta: aparece también en los demás modelos.

### Gráfico 07 — Error dentro de la muestra de todos los modelos (`v0.5.0_07_ajuste_rmse_todos_los_modelos.png`)
- **Qué muestra:** el RMSE de cada modelo sobre los mismos 571 días, un día adelante.
- **Qué se observa:** Naive 0,153 · ETS 0,152 · ETS (log) 0,151 · ARIMA 0,1445 · ARIMA (log) 0,1447 · SARIMA 0,1445 · media móvil 7 d 0,311 · Naive estacional 0,493 · media móvil 30 d 0,667. Las referencias que **se alejan del último valor** (media móvil, estacional) fallan mucho más; los modelos de la familia ARIMA bajan el error 5,6 % frente al Naive.
- **Cuidado:** **es un ajuste sobre datos ya vistos, no una evaluación.** Las diferencias entre ARIMA, ETS y Naive son chicas; con un solo periodo y una serie con saltos, podrían no sostenerse con datos nuevos. La elección se hace en la v0.6.0.

---

## 5. Diagnóstico de residuos (tablas 07 y 08)

| Modelo | Autocorrelación restante (Ljung-Box, p en 7 / 14 / 30 días) | Varianza agrupada (cuadrados, p) |
|---|---|---|
| Naive | Sí (p ≈ 0) | Sí |
| ETS (Bs) | Sí (p ≈ 0; 0,001 en 30) | Sí en 7 y 14 días |
| ARIMA (Bs) | **No** (0,63 / 0,23 / 0,11) | Sí (p ≈ 0) |
| ARIMA (log) | **No** (0,47 / 0,35 / 0,39) | Sí (p ≈ 0 en 7 y 14; 0,0008 en 30) |
| SARIMA | No (0,45 / 0,16 / 0,08) | Sí |

La normalidad de los residuos se **rechaza en todos los modelos**. El ARIMA en Bs tiene asimetría 1,24 y curtosis en exceso 16,1 (la normal valdría 0): pocos errores muy grandes. Los intervalos de predicción clásicos (que suponen normalidad y varianza fija) **no son confiables a ciegas**.

---

## 6. Prueba de humo del pronóstico (tabla 09)

Solo comprueba que cada modelo puede pronosticar los 30 días configurados desde el último día de entrenamiento, con intervalos del 95 % coherentes (límite inferior ≤ punto ≤ límite superior, todo finito y positivo en las variantes en logaritmo). **Los nueve modelos pasan.** El ancho del intervalo del ARIMA crece de 0,66 Bs (día 1) a 4,73 Bs (día 30); el del Naive, de 0,71 a 3,88 Bs.

**No debe leerse como pronóstico ni como comparación**: no se contrastó con datos reales y parte de un día fijo del pasado (14/03/2026).

---

## 7. Implicaciones para la Etapa 6 (evaluación)

Son hipótesis de trabajo, no decisiones:

- **El Naive es la vara de medida.** Con la persistencia diaria de la serie, un modelo debe mejorarlo por margen claro para justificarse (MASE < 1 frente al Naive, calculado en el mismo horizonte).
- **Comparar escalas y familias solo con datos no vistos**: validación (y, al final, prueba). El AICc no lo permite.
- **Evaluar con origen móvil (rolling origin)**, porque validación y prueba son periodos muy distintos entre sí (v0.4.0) y una sola división puede engañar.
- **Medir la cobertura real de los intervalos del 95 %** (qué fracción de datos cae dentro), además de su ancho, por la volatilidad agrupada y las colas pesadas.
- **Horizontes:** el horizonte configurado es 30 días; conviene evaluar también 1, 7 y 14 días para ver cómo se degrada el error.
- **Decidir logaritmo o Bs** según el desempeño, no por AICc.
- Modelos de varianza cambiante (tipo ARCH/GARCH) quedan **fuera del alcance** del proyecto; se mencionan solo porque los residuos los sugieren.

---

## 8. Límites declarados

- Todo se ajustó con 601 días que incluyen las grandes olas de 2025 (máximo de 17,83 Bs); **no hay garantía de que la estructura estimada se mantenga** en otros periodos.
- La elección del ARIMA depende de la regla de parsimonia, adoptada después de ver los resultados (ver §3). Con otro umbral habría salido ARIMA(2,1,3).
- La verosimilitud de ETS es plana; sus parámetros no están bien identificados (ver gráfico 03).
- Las métricas dentro de la muestra no miden capacidad de pronóstico.
- Los intervalos de la media móvil son empíricos y los del resto suponen normalidad, que se rechaza.
- Los modelos se probaron en R 4.3.3 sobre Linux; la corrida en Windows depende de la confirmación del usuario.
- Los informes en formato RMarkdown (`.Rmd`) se entregan en la **v1.0.0**.
