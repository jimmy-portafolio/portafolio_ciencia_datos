# Informe de pronóstico (Etapa 7 · v0.7.0)

**Proyecto:** Análisis, modelado y pronóstico de series de tiempo del dólar oficial y paralelo en Bolivia
**Script:** `scripts/versiones/v0.7.0_pronostico.R` · **Parámetros:** `configuracion/config.R` (`HORIZONTE_PRONOSTICO`, `NIVEL_CONFIANZA`) y `configuracion/parametros_modelos.R` (`MODELO_PRINCIPAL`)
**Variable pronosticada:** punto medio del paralelo, (compra + venta) / 2, en Bs por USD.
**Datos usados:** los 858 días usables, del 22/07/2024 al 26/11/2026. **Pronóstico:** 30 días, del 27/11/2026 al 26/12/2026, con intervalo del 95 %.

> **Aviso importante.** Este es un pronóstico **estadístico**: describe lo que el comportamiento pasado de la serie sugiere, con incertidumbre. **No es una predicción garantizada, no explica causas económicas ni políticas y no es una recomendación para comprar o vender divisas.** La serie tuvo cambios de nivel bruscos en el pasado y puede tenerlos de nuevo.
>
> Cómo leer este informe: cada gráfico tiene **qué muestra**, **qué se observa** y **qué cuidado hay que tener**. Las cifras salen de `resultados/tablas/v0.7.0_*.csv` y `resultados/pronosticos/v0.7.0_*.csv`. Se recalcularon con otra herramienta (Naive, Naive estacional, medias móviles con sus intervalos, ARIMA, ARIMA en logaritmo y ETS): coinciden. Las pruebas se hicieron en R 4.3.3 sobre Linux; la corrida en Windows está pendiente de confirmación (bitácora B040).

---

## 1. Resumen en diez líneas

1. **Último dato observado (26/11/2026): 12,040 Bs por USD.**
2. **Modelo principal: Naive** (el pronóstico es el último valor conocido). Es el que recomendó la regla de la v0.6.0, declarada antes de evaluar: ningún modelo superó al Naive de forma respaldada en validación. La v0.7.0 **no vuelve a elegir**; aplica esa decisión.
3. **Pronóstico del principal: 12,040 Bs en todo el horizonte** (una línea horizontal). Lo que cambia con los días es la incertidumbre.
4. **Intervalo del 95 % del principal:** a 1 día, de 11,72 a 12,36 Bs; a 7 días, de 11,19 a 12,89; a 14 días, de 10,84 a 13,24; **a 30 días (26/12/2026), de 10,29 a 13,79 Bs.**
5. **Alternativa documentada: ARIMA(0,1,2)**, el de mejor puntaje numérico en validación. Su pronóstico central es 12,036 Bs (0,004 Bs menos que el último dato) y su intervalo es algo más ancho: a 30 días, de 9,88 a 14,19 Bs.
6. **Principal y alternativa coinciden en el pronóstico central en menos de 0,01 Bs.** La diferencia práctica está en el ancho del intervalo y, solo para el primer día, en un posible refinamiento del ARIMA (la evaluación mostró una mejora a 1 día en prueba, no a 7 días o más).
7. **Los nueve modelos dan un pronóstico central entre 11,98 y 12,06 Bs a 30 días.** Los modelos que perdieron en la evaluación (medias móviles y Naive estacional) tienen además los intervalos más anchos.
8. **En la prueba, los intervalos del Naive cubrieron entre 91 % y 97 % de 1 a 14 días (94,6 % a 1 día) y 100 % desde unos 17 días.** O sea: a corto plazo cumplieron casi lo prometido y a largo plazo fueron conservadores (demasiado anchos).
9. **Los últimos 60 días fueron muy tranquilos** (cambio diario típico de 0,04 Bs, frente a 0,16 Bs en toda la serie). Los intervalos se calcularon con toda la historia, por lo que, **si la calma continúa, serán más anchos de lo necesario; si vuelve la volatilidad, serán razonables.** El modelo no puede anticipar cuál de las dos ocurrirá.
10. **Cómo usarlo:** como referencia de rango plausible, no como una cifra puntual a la que apostar. A 30 días el intervalo cubre casi 3,5 Bs de ancho (alrededor de ±15 % del valor actual).

---

## 2. Decisión del modelo (tabla `v0.7.0_01_decision_modelo.csv`)

| Posición en validación | Modelo | Puntaje validación | Puntaje prueba | Papel en el pronóstico |
|---|---|---|---|---|
| 1 | ARIMA | 0,981 | 0,971 | **Alternativa** (mejor numérico; mejora no respaldada en validación) |
| 2 | SARIMA | 0,981 | 0,970 | Comparación |
| 3 | ETS (log) | 0,982 | 1,081 | Comparación |
| 4 | ETS | 0,982 | 1,075 | Comparación |
| 5 | ARIMA (log) | 0,982 | 0,976 | Comparación |
| 6 | **Naive** | 1,000 | 1,000 | **Principal** (recomendado por la regla) |
| 7 | Media móvil 7 d | 1,264 | 1,137 | Comparación |
| 8 | Naive estacional (7) | 1,331 | 1,340 | Comparación |
| 9 | Media móvil 30 d | 1,797 | 1,509 | Comparación |

Puntaje = media geométrica del RMSE relativo al Naive en 1, 7, 14 y 30 días; menos de 1 es mejor que el Naive. **Por qué el Naive y no el ARIMA:** en validación la ventaja del ARIMA fue de 2 % y no significativa; en la prueba mejoró solo a 1 día. El criterio fijado de antemano exigía mejora significativa en al menos 2 de 4 horizontes, y no se cumplió. Cambiar la regla ahora, después de ver la prueba, sería usar la prueba para elegir. Quien quiera forzar otro modelo puede hacerlo con `MODELO_PRINCIPAL` en `parametros_modelos.R`; la tabla lo marca como "decisión manual" y debe quedar anotado en la bitácora.

---

## 3. Modelos reajustados con todos los datos (tabla `02_especificacion_modelos_finales`)

Cada modelo conserva **la misma especificación** que en las etapas anteriores y solo se reestiman sus parámetros con los 858 días:

| Modelo | Especificación | Parámetros con todos los datos | Parámetros con el entrenamiento (v0.5.0) |
|---|---|---|---|
| ARIMA | ARIMA(0,1,2), Bs | θ₁ = 0,395; θ₂ = −0,060 | θ₁ = 0,377; θ₂ = −0,066 |
| ARIMA (log) | ARIMA(0,1,1), logaritmo | θ₁ = 0,403 | θ₁ = 0,375 |
| SARIMA | ARIMA(0,1,2)(1,0,0)[7] | θ₁ = 0,394; θ₂ = −0,062; Θ = −0,020 | θ₁ = 0,377; θ₂ = −0,066; Θ = −0,005 |
| ETS | ETS(M,Ad,N), Bs | α = 0,9999; β = 0,044; φ = 0,866 | α = 0,998; β = 0,030; φ = 0,919 |
| ETS (log) | ETS(A,Ad,N), logaritmo | α = 0,9999; β = 0,102; φ = 0,800 | α = 0,9999; β = 0,093; φ = 0,800 |

Los parámetros cambian poco al agregar validación y prueba: el comportamiento de "memoria corta" de los cambios diarios (θ₁ cerca de 0,4) se mantiene. En el ETS en logaritmo, φ sigue pegado al límite inferior permitido (0,80), igual que en la v0.5.0; es una limitación del ajuste ya conocida. Naive, Naive estacional y medias móviles no tienen parámetros por estimar.

---

## 4. Gráficos

### 4.1 `v0.7.0_01_pronostico_modelo_principal.png` — El pronóstico principal
**Qué muestra:** los últimos 120 días observados (línea oscura), el último dato (punto rojo), el pronóstico del Naive a 30 días (línea discontinua) y el intervalo del 95 % (banda gris).
**Qué se observa:** una línea horizontal en 12,04 Bs y una banda que se abre como un abanico: a 1 día mide unos 0,64 Bs de ancho, a 30 días unos 3,50 Bs. El tramo observado tuvo una oscilación fuerte entre agosto y septiembre (de 12,5 a 10,7 Bs) y luego se estabilizó cerca de 12 Bs.
**Cuidado:** que el pronóstico sea una línea plana **no significa** que se espere que no cambie nada; significa que, con lo observado, no hay una dirección estadísticamente defendible, y el último valor es la mejor referencia.

### 4.2 `v0.7.0_02_principal_frente_a_alternativa.png` — Naive frente a ARIMA
**Qué muestra:** los dos pronósticos con sus bandas del 95 %, sobre los últimos 45 días.
**Qué se observa:** las líneas centrales casi se superponen (12,040 y 12,036 Bs). La banda del ARIMA (azul) es más ancha que la del Naive: a 30 días, de 9,88 a 14,19 frente a 10,29 a 13,79.
**Cuidado:** la banda más ancha del ARIMA no la hace "más segura" ni "mejor": en la prueba, ambas cubrieron de forma parecida a 1 día y ambas 100 % desde unos 17 días.

### 4.3 `v0.7.0_03_nueve_modelos_horizontes_clave.png` — Los nueve modelos
**Qué muestra:** el pronóstico central (punto) y el intervalo del 95 % de cada modelo, a 1, 7, 14 y 30 días. La línea vertical es el último dato; el rombo marca al modelo principal.
**Qué se observa:** Naive, ARIMA, ARIMA (log), SARIMA, ETS y ETS (log) están muy juntos y con intervalos parecidos. Las medias móviles y el Naive estacional tienen centros ligeramente más bajos (11,96 a 11,99 Bs) y bandas mucho más anchas (por ejemplo, la media móvil de 30 días va de 9,42 a 15,17 Bs a 30 días).
**Cuidado:** estos tres últimos modelos perdieron claramente en la evaluación; se muestran para comparar, no como opciones. Cada panel tiene su propia escala.

### 4.4 `v0.7.0_04_pronostico_en_contexto_serie_completa.png` — El pronóstico en toda la serie
**Qué muestra:** los 858 días con el pronóstico (rojo) y su banda, y las líneas punteadas que separan entrenamiento, validación y prueba.
**Qué se observa:** a escala de toda la serie, el nivel pasó de 10 a 12 Bs, subió a casi 18 Bs en mayo de 2025, bajó a 9 Bs en marzo de 2026 y volvió a subir a 12 Bs. Los 30 días pronosticados parecen cortos; la banda, aun así, es del tamaño de varias oscilaciones pasadas.
**Cuidado:** estos cambios de nivel ya ocurrieron y se describen, no se explican. Con esa historia, el supuesto de que la variación futura se parece a la histórica es fuerte.

### 4.5 `v0.7.0_05_incertidumbre_ancho_y_cobertura.png` — Ancho del intervalo y cobertura observada
**Qué muestra:** arriba, la mitad del ancho del intervalo según el horizonte (Naive y ARIMA); abajo, el porcentaje de veces que lo real cayó dentro del intervalo en la prueba de la v0.6.0 (línea discontinua = 95 %).
**Qué se observa:** el semiancho crece de 0,3 a 1,7 Bs (Naive) o 2,2 Bs (ARIMA) a 30 días. En la prueba, el Naive cubrió entre 91 % y 95 % hasta unos 11 días (algo menos de lo prometido) y 100 % desde unos 17 días; el ARIMA cubrió 94,5 % a 97,5 % a corto plazo y 100 % desde unos 16 días.
**Cuidado:** estas coberturas salen de 100 a 129 orígenes solapados: son una guía. Que lleguen a 100 % significa que los intervalos largos son seguros pero poco informativos.

---

## 5. Tablas y archivos

| Archivo | Contenido |
|---|---|
| `resultados/pronosticos/v0.7.0_pronostico_principal.csv` | 30 filas: fecha, horizonte, punto, inferior, superior, ancho, cambio frente al último dato (Bs y %) |
| `resultados/pronosticos/v0.7.0_pronostico_alternativa.csv` | Igual, para la alternativa |
| `resultados/pronosticos/v0.7.0_pronostico_todos_los_modelos.csv` | 270 filas (9 modelos × 30 días), con el rol de cada uno |
| `resultados/tablas/v0.7.0_01_decision_modelo.csv` | Puntajes de validación y prueba, rol y motivo |
| `resultados/tablas/v0.7.0_02_especificacion_modelos_finales.csv` | Especificación, parámetros reajustados y del entrenamiento, AICc |
| `resultados/tablas/v0.7.0_03_resumen_horizontes_clave.csv` | A 1, 7, 14 y 30 días: pronóstico, intervalo, RMSE y cobertura observados en la prueba |
| `resultados/tablas/v0.7.0_04_ultimos_datos_observados.csv` | Últimos 14 días reales y su variación diaria |
| `resultados/tablas/v0.7.0_99_pruebas_de_funcionamiento.csv` | 30 pruebas automáticas |

Los archivos de `resultados/pronosticos/` son los que leerá el tablero de la v0.8.0.

---

## 6. Límites y cuidados

1. **No hay dirección pronosticada.** El Naive, el ARIMA y el ETS dan un pronóstico central casi igual al último valor. Eso es coherente con los hallazgos de la evaluación: a 7 días o más, nada superó al Naive de forma consistente.
2. **El intervalo supone volatilidad estable y errores normales.** La v0.5.0 mostró que los errores tienen colas pesadas y varianza que cambia en el tiempo. Los intervalos se calcularon con la variabilidad de toda la historia (cambio diario típico de 0,16 Bs), mucho mayor que la de los últimos 60 días (0,04 Bs). Un modelo que ajuste la volatilidad en el tiempo (por ejemplo, de tipo GARCH) podría dar intervalos que se adapten, pero no está en el alcance del proyecto y no se evaluó.
3. **Cambios de nivel.** La serie tuvo cambios de nivel bruscos y rupturas en el pasado (v0.4.0). Ningún modelo de este proyecto puede anticiparlos; si ocurre uno, el pronóstico y el intervalo quedarán desactualizados.
4. **El horizonte de 30 días es largo para esta serie.** El error típico del Naive pasó de 0,06 a 0,43 Bs entre 1 y 30 días en validación y de 0,15 a 0,44 Bs en la prueba (v0.6.0).
5. **Solo el dólar paralelo (punto medio).** El dólar oficial se mantuvo fijo la mayor parte de la serie y solo es variable desde el 28/06/2026 (unos 150 días); no se pronostica aquí porque no hay suficiente historia variable para evaluarlo con el mismo rigor. Si se necesita, se puede tratar como una etapa aparte, con esa limitación.
6. **Los datos terminan el 26/11/2026.** Si hay cotizaciones posteriores, no están en este pronóstico; para actualizar hay que volver a limpiar los datos y ejecutar las versiones en orden.
7. **Los resultados no se interpretan como causas** económicas, políticas ni de mercado.

---

## 7. Cómo reproducir

1. Ejecutar antes `v0.2.0_limpieza.R`, `v0.5.0_modelado.R` y `v0.6.0_evaluacion.R` (esta última guarda las tablas con la decisión del modelo).
2. Ejecutar `scripts/versiones/v0.7.0_pronostico.R` (unos 10 segundos). Debe terminar con "Pruebas de funcionamiento: 30 de 30 correctas".
3. Dos ejecuciones seguidas generan tablas y archivos de pronóstico idénticos (se comprobó con MD5).
