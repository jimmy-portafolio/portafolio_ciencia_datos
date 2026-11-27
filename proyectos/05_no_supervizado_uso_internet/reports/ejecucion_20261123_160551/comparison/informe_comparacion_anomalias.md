# Comparación de detectores de anomalías

## Avisos de comparabilidad

- Las puntuaciones de algoritmos distintos tienen escalas y significados propios: NO se comparan ni se promedian. Se comparan los conjuntos marcados y los órdenes.
- Esta comparación no elige un 'mejor' detector: el número de marcas lo decide en gran parte contamination/nu y cada algoritmo detecta un tipo distinto de rareza.
- Los detectores marcaron porcentajes distintos (5.0 %–20.0 %): el índice de Jaccard penaliza esa diferencia aunque ordenen parecido. Mira también el solapamiento top-k y la correlación de rangos.
- Los detectores no usaron las mismas variables (Isolation Forest: 14 variables; Local Outlier Factor (LOF): 14 variables; One-Class SVM: 14 variables; Elliptic Envelope: 4 variables): ven datos distintos y no son del todo comparables (por ejemplo, Elliptic Envelope solo admite numéricas).
- Algún detector (LOF con novelty=false) solo detecta atípicos en estos datos y no puede puntuar observaciones nuevas; los demás sí.

## Resumen

| algoritmo | modo | n_anomalias | porcentaje_marcado | puntua_datos_nuevos | reutilizable | escalado_numerico | tiempo_ajuste_s | pico_memoria_mb |
|---|---|---|---|---|---|---|---|---|
| Isolation Forest | detección de valores atípicos sobre los datos de ajuste y, además, puntuación de observaciones nuevas (novelty detection) | 252 | 5.008 | True | True | none | 1.7666 | 1.87 |
| Local Outlier Factor (LOF) | detección de valores atípicos (outlier detection): solo puntúa las observaciones con que se ajustó | 1004 | 19.952 | False | False | standard | 1.7322 | 388.92 |
| One-Class SVM | detección de valores atípicos sobre los datos de ajuste y, además, puntuación de observaciones nuevas (novelty detection) | 257 | 5.107 | True | True | standard | 0.2991 | 2.5 |
| Elliptic Envelope | detección de valores atípicos sobre los datos de ajuste y, además, puntuación de observaciones nuevas (novelty detection) | 252 | 5.008 | True | True | standard | 3.0911 | 4.31 |

La regla del umbral de cada detector y las variables que usó están en `anomaly_comparison_summary.csv`.

## Coincidencia entre las observaciones marcadas (índice de Jaccard)

Intersección / unión de los conjuntos marcados (1 = mismo conjunto, 0 = ninguna en común; «—» = ninguno marcó nada).

| | Isolation Forest | Local Outlier Factor (LOF) | One-Class SVM | Elliptic Envelope |
|---|---:|---:|---:|---:|
| Isolation Forest | 1.00 | 0.01 | 0.23 | 0.09 |
| Local Outlier Factor (LOF) | 0.01 | 1.00 | 0.06 | 0.01 |
| One-Class SVM | 0.23 | 0.06 | 1.00 | 0.23 |
| Elliptic Envelope | 0.09 | 0.01 | 0.23 | 1.00 |

## Coincidencia entre las 20 observaciones más anómalas de cada detector

Fracción de esas filas que coincide (no depende de contamination/nu).

| | Isolation Forest | Local Outlier Factor (LOF) | One-Class SVM | Elliptic Envelope |
|---|---:|---:|---:|---:|
| Isolation Forest | 1.00 | 0.00 | 0.15 | 0.20 |
| Local Outlier Factor (LOF) | 0.00 | 1.00 | 0.00 | 0.00 |
| One-Class SVM | 0.15 | 0.00 | 1.00 | 0.45 |
| Elliptic Envelope | 0.20 | 0.00 | 0.45 | 1.00 |

## Correlación de rangos de Spearman entre las puntuaciones

Solo compara el ORDEN de las filas (no los valores): 1 = mismo orden, 0 = sin relación, −1 = orden inverso.

| | Isolation Forest | Local Outlier Factor (LOF) | One-Class SVM | Elliptic Envelope |
|---|---:|---:|---:|---:|
| Isolation Forest | 1.00 | 0.22 | 0.43 | 0.35 |
| Local Outlier Factor (LOF) | 0.22 | 1.00 | 0.16 | 0.25 |
| One-Class SVM | 0.43 | 0.16 | 1.00 | 0.12 |
| Elliptic Envelope | 0.35 | 0.25 | 0.12 | 1.00 |

## Consenso por observación

| Marcada por | Observaciones |
|--:|--:|
| 0 de 4 detectores | 3541 |
| 1 de 4 detectores | 1271 |
| 2 de 4 detectores | 170 |
| 3 de 4 detectores | 46 |
| 4 de 4 detectores | 4 |

El recuento por fila está en `enriched_dataset/anomaly_flags_scores.csv`. Que varios detectores coincidan no prueba que la fila sea un error o un fraude.
