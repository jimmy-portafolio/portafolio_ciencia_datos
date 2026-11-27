# Elliptic Envelope — resultados

## Parámetros usados

| Parámetro | Valor | Origen |
|---|---|---|
| assume_centered | False | settings.yaml |
| contamination | 0.05 | settings.yaml |
| random_state | 42 | semilla de la ejecución (run.random_seed) |
| store_precision | True | settings.yaml |
| support_fraction | None | settings.yaml |

## Preparación de los datos

- Representación: **matrix**; escalado numérico: **standard**; categóricas: **onehot**.
- Columnas usadas: q038_paga_mes_promedio_servicio_internet, q039_megas_consume_promedio_cantidad, q043_promedio_dias_semana_utiliza_internet, q102_promedio_dias_semana_utiliza_redes.

## Modo de detección y datos nuevos

- Modo: **detección de valores atípicos sobre los datos de ajuste y, además, puntuación de observaciones nuevas (novelty detection)**.
- predict(): **sí** · puntúa observaciones nuevas (score_samples): **sí** · solo fit_predict: **no** · hay que reajustar con datos nuevos: **no** · modelo reutilizable guardado: **sí**.
- Los datos nuevos deben pasar por la MISMA preparación guardada. La elipse (centro y covarianza) no se actualiza. Solo matrices densas numéricas.

## Puntuación y umbral

- Puntuación: `score_samples` de la biblioteca (ORIGINAL, sin transformar): un valor MÁS BAJO indica una observación MÁS anómala.
- Umbral del modelo: **-174046** (se marca si la puntuación es menor).
- Cómo se fijó el umbral: contamination=0.05: el umbral es el percentil 5 % de las puntuaciones del ajuste, así que se marca esa proporción de filas por construcción.
- Puntuación ≠ etiqueta: la puntuación es continua; la marca solo es una decisión con ese umbral. La escala de esta puntuación NO es comparable con la de otros algoritmos.

Distribución de las puntuaciones originales: min = -3.249e+06, p01 = -5.026e+05, p05 = -1.74e+05, p25 = -35.44, p50 = -6.366, p75 = -2.602, p95 = -0.8521, max = -0.1718.

## Resultado

- Observaciones: **5032** · normales: **4780** · marcadas: **252** (5.01 %).
- Tiempo de ajuste: 3.091 s · pico de memoria (Python/NumPy): 4.3 MB.

## Cómo leer (y cómo no leer) estas puntuaciones

- La puntuación es −(distancia de Mahalanobis al cuadrado) al centro robusto: 0 = en el centro; cuanto más negativa, más lejos. Puede interpretarse (bajo normalidad) con la distribución χ² con p grados de libertad, pero esta plantilla no asume que se cumpla.
- Supone datos aproximadamente gaussianos, sin colinealidad y con muchas más filas que columnas; se avisa cuando no se cumple, pero NO se elimina ninguna variable.
- contamination fija cuántas filas se marcan (siempre esa proporción); no la descubre el modelo.

## Medidas internas (no usan etiquetas reales)

| Medida | Valor | Cómo leerla |
|---|--:|---|
| Observaciones marcadas | 252 | Cuántas filas quedaron por debajo del umbral del modelo. Depende del supuesto contamination/nu: no mide calidad. |
| % marcado | 5.008 | Proporción de filas marcadas. Con contamination numérico coincide con ese valor por construcción. |
| Fracción de puntuaciones empatadas | 0.6355 | Parte de las filas cuya puntuación se repite en otra fila (duplicados o valores idénticos). Con muchos empates el orden entre filas empatadas es arbitrario. |

Describen lo que el detector hizo, no si acertó: el porcentaje marcado lo decide casi siempre contamination/nu.

## Medidas externas (etiqueta real, solo evaluación posterior)

No calculadas: No se configuró una etiqueta real: no hay evaluación externa.

## Avisos

- 63.6 % de las puntuaciones están empatadas (duplicados o valores idénticos): el orden entre filas empatadas es arbitrario.

# Interpretación de Elliptic Envelope

## Cuántas observaciones

- Normales: **4780** · marcadas como anómalas: **252** (5.01 % de 5032).
- La lista de las observaciones más anómalas, con sus identificadores y valores originales, está en `top_anomalies.csv` (el informe no incluye registros).

## Variables numéricas que más diferencian a las marcadas

| Variable | d (marcadas − normales, en desviaciones de las normales) | Media normales | Media marcadas | Mediana normales | Mediana marcadas |
|---|--:|--:|--:|--:|--:|
| q039_megas_consume_promedio_cantidad | 8.72129 | 121.833 | 1917.86 | 55 | 2000 |
| q038_paga_mes_promedio_servicio_internet | 1.55473 | 69.6377 | 133.103 | 60 | 130 |
| q043_promedio_dias_semana_utiliza_internet | 0.154303 | 5.10063 | 5.42063 | 6 | 7 |
| q102_promedio_dias_semana_utiliza_redes | 0.0183703 | 4.85502 | 4.89683 | 5 | 6 |

Las medidas de variables numéricas (d) y categóricas (V) tienen escalas distintas: no se comparan entre sí. La tabla completa está en `variable_differences.csv`.

## Cómo leer esto

- top_anomalies.csv lista las 20 observaciones de puntuación más baja; hay 252 marcadas (el resto está en scores.csv).
- Las diferencias son descriptivas: no demuestran causa ni indican fraude o error. Una anomalía estadística puede ser un caso legítimo. Nada se elimina ni se corrige.
