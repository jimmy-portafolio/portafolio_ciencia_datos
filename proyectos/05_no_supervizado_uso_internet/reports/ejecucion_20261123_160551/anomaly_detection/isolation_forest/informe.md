# Isolation Forest — resultados

## Parámetros usados

| Parámetro | Valor | Origen |
|---|---|---|
| bootstrap | False | settings.yaml |
| contamination | 0.05 | settings.yaml |
| max_features | 1.0 | settings.yaml |
| max_samples | auto | settings.yaml |
| n_estimators | 100 | settings.yaml |
| random_state | 42 | semilla de la ejecución (run.random_seed) |

Parámetros que NO indicaste y toman el valor por defecto de la biblioteca: n_jobs=None, verbose=0, warm_start=False.

## Preparación de los datos

- Representación: **matrix**; escalado numérico: **none**; categóricas: **onehot**.
- Columnas usadas: q038_paga_mes_promedio_servicio_internet, q039_megas_consume_promedio_cantidad, q043_promedio_dias_semana_utiliza_internet, q102_promedio_dias_semana_utiliza_redes, q050_recabar_informacion_requisitos_formularios_tramites, q054_realizar_tramites_completamente_traves_internet, q069_realizado_curso_diplomado_maestria_internet, q077_realizado_compra_traves_internet, q086_vez_vendido_algo_ofertandolo_internet, q095_consulta_movimientos_saldos_cuenta_banco, q096_transferencia_cuentas_bancarias, q097_pagos_servicios_productos_traves_cuenta, q099_utiliza_redes_sociales_internet, q125_utiliza_correo_electronico.

## Modo de detección y datos nuevos

- Modo: **detección de valores atípicos sobre los datos de ajuste y, además, puntuación de observaciones nuevas (novelty detection)**.
- predict(): **sí** · puntúa observaciones nuevas (score_samples): **sí** · solo fit_predict: **no** · hay que reajustar con datos nuevos: **no** · modelo reutilizable guardado: **sí**.
- Los datos nuevos deben pasar por la MISMA preparación guardada. El modelo no se actualiza: si cambia la población normal conviene reajustarlo. La puntuación de una fila nueva se compara con el umbral del ajuste original.

## Puntuación y umbral

- Puntuación: `score_samples` de la biblioteca (ORIGINAL, sin transformar): un valor MÁS BAJO indica una observación MÁS anómala.
- Umbral del modelo: **-0.636485** (se marca si la puntuación es menor).
- Cómo se fijó el umbral: contamination=0.05: el umbral es el percentil 5 % de las puntuaciones del ajuste, así que se marca esa proporción de filas por construcción.
- Puntuación ≠ etiqueta: la puntuación es continua; la marca solo es una decisión con ese umbral. La escala de esta puntuación NO es comparable con la de otros algoritmos.

Distribución de las puntuaciones originales: min = -0.7188, p01 = -0.6847, p05 = -0.6365, p25 = -0.5143, p50 = -0.388, p75 = -0.3575, p95 = -0.3497, max = -0.3473.

## Resultado

- Observaciones: **5032** · normales: **4780** · marcadas: **252** (5.01 %).
- Tiempo de ajuste: 1.767 s · pico de memoria (Python/NumPy): 1.9 MB.

## Cómo leer (y cómo no leer) estas puntuaciones

- La puntuación es la de scikit-learn: más baja = más anómala. Con contamination="auto" el umbral es −0,5.
- contamination solo mueve el umbral que decide la marca; las puntuaciones no cambian. Un valor numérico es un supuesto tuyo sobre la proporción de anomalías, no un hallazgo del modelo.
- Isolation Forest es aleatorio: con otra semilla las puntuaciones cambian un poco (ver estabilidad en la Fase 6).

## Medidas internas (no usan etiquetas reales)

| Medida | Valor | Cómo leerla |
|---|--:|---|
| Observaciones marcadas | 252 | Cuántas filas quedaron por debajo del umbral del modelo. Depende del supuesto contamination/nu: no mide calidad. |
| % marcado | 5.008 | Proporción de filas marcadas. Con contamination numérico coincide con ese valor por construcción. |
| Fracción de puntuaciones empatadas | 0.4507 | Parte de las filas cuya puntuación se repite en otra fila (duplicados o valores idénticos). Con muchos empates el orden entre filas empatadas es arbitrario. |

Describen lo que el detector hizo, no si acertó: el porcentaje marcado lo decide casi siempre contamination/nu.

## Medidas externas (etiqueta real, solo evaluación posterior)

No calculadas: No se configuró una etiqueta real: no hay evaluación externa.

## Avisos

- 45.1 % de las puntuaciones están empatadas (duplicados o valores idénticos): el orden entre filas empatadas es arbitrario.

# Interpretación de Isolation Forest

## Cuántas observaciones

- Normales: **4780** · marcadas como anómalas: **252** (5.01 % de 5032).
- La lista de las observaciones más anómalas, con sus identificadores y valores originales, está en `top_anomalies.csv` (el informe no incluye registros).

## Variables numéricas que más diferencian a las marcadas

| Variable | d (marcadas − normales, en desviaciones de las normales) | Media normales | Media marcadas | Mediana normales | Mediana marcadas |
|---|--:|--:|--:|--:|--:|
| q039_megas_consume_promedio_cantidad | 0.866887 | 193.61 | 556.365 | 55 | 60 |
| q038_paga_mes_promedio_servicio_internet | 0.68302 | 71.3866 | 99.9286 | 60 | 100 |
| q043_promedio_dias_semana_utiliza_internet | 0.310301 | 5.08431 | 5.73016 | 6 | 7 |
| q102_promedio_dias_semana_utiliza_redes | 0.216095 | 4.83243 | 5.3254 | 5 | 7 |

## Variables categóricas/ordinales que más diferencian a las marcadas

| Variable | V de Cramér | Categoría más sobrerrepresentada | % entre marcadas | % entre normales | Cociente |
|---|--:|---|--:|--:|--:|
| q096_transferencia_cuentas_bancarias | 0.470265 | Si | 67.9 % | 6.0 % | 11.381 |
| q097_pagos_servicios_productos_traves_cuenta | 0.468955 | Si | 65.1 % | 5.4 % | 12.0108 |
| q077_realizado_compra_traves_internet | 0.437577 | Si | 69.4 % | 7.6 % | 9.19514 |
| q095_consulta_movimientos_saldos_cuenta_banco | 0.403155 | Si | 79.4 % | 12.3 % | 6.47381 |
| q054_realizar_tramites_completamente_traves_internet | 0.402419 | Si | 62.7 % | 7.3 % | 8.63684 |

Las medidas de variables numéricas (d) y categóricas (V) tienen escalas distintas: no se comparan entre sí. La tabla completa está en `variable_differences.csv`.

## Cómo leer esto

- top_anomalies.csv lista las 20 observaciones de puntuación más baja; hay 252 marcadas (el resto está en scores.csv).
- Las diferencias son descriptivas: no demuestran causa ni indican fraude o error. Una anomalía estadística puede ser un caso legítimo. Nada se elimina ni se corrige.
