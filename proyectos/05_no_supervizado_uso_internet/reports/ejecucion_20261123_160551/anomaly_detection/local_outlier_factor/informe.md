# Local Outlier Factor (LOF) — resultados

## Parámetros usados

| Parámetro | Valor | Origen |
|---|---|---|
| algorithm | auto | settings.yaml |
| contamination | auto | settings.yaml |
| leaf_size | 30 | settings.yaml |
| metric | minkowski | settings.yaml |
| n_neighbors | 20 | settings.yaml |
| novelty | False | settings.yaml |
| p | 2 | settings.yaml |

Parámetros que NO indicaste y toman el valor por defecto de la biblioteca: metric_params=None, n_jobs=None.

## Preparación de los datos

- Representación: **matrix**; escalado numérico: **standard**; categóricas: **onehot**.
- Columnas usadas: q038_paga_mes_promedio_servicio_internet, q039_megas_consume_promedio_cantidad, q043_promedio_dias_semana_utiliza_internet, q102_promedio_dias_semana_utiliza_redes, q050_recabar_informacion_requisitos_formularios_tramites, q054_realizar_tramites_completamente_traves_internet, q069_realizado_curso_diplomado_maestria_internet, q077_realizado_compra_traves_internet, q086_vez_vendido_algo_ofertandolo_internet, q095_consulta_movimientos_saldos_cuenta_banco, q096_transferencia_cuentas_bancarias, q097_pagos_servicios_productos_traves_cuenta, q099_utiliza_redes_sociales_internet, q125_utiliza_correo_electronico.

## Modo de detección y datos nuevos

- Modo: **detección de valores atípicos (outlier detection): solo puntúa las observaciones con que se ajustó**.
- predict(): **no** · puntúa observaciones nuevas (score_samples): **no** · solo fit_predict: **sí** · hay que reajustar con datos nuevos: **sí** · modelo reutilizable guardado: **no**.
- Con novelty=false solo existe fit_predict: sirve para detectar atípicos en los datos con que se ajusta. No puntúa observaciones nuevas; para eso hay que usar novelty=true o volver a ejecutar con todos los datos (las puntuaciones cambian). No se guarda como modelo.

## Puntuación y umbral

- Puntuación: `negative_outlier_factor_` de la biblioteca (ORIGINAL, sin transformar): un valor MÁS BAJO indica una observación MÁS anómala.
- Umbral del modelo: **-1.5** (se marca si la puntuación es menor).
- Cómo se fijó el umbral: contamination="auto": umbral fijo offset_ = −1,5 (LOF > 1,5 se marca); la proporción depende de los datos.
- Puntuación ≠ etiqueta: la puntuación es continua; la marca solo es una decisión con ese umbral. La escala de esta puntuación NO es comparable con la de otros algoritmos.

Distribución de las puntuaciones originales: min = -1.434e+10, p01 = -3.543e+09, p05 = -3.319e+08, p25 = -1.367, p50 = -1.102, p75 = -1, p95 = -0.9814, max = -0.9131.

## Resultado

- Observaciones: **5032** · normales: **4028** · marcadas: **1004** (19.95 %).
- Tiempo de ajuste: 1.732 s · pico de memoria (Python/NumPy): 388.9 MB.

## Cómo leer (y cómo no leer) estas puntuaciones

- La puntuación es −LOF: ≈ −1 significa densidad igual a la de sus vecinas; valores mucho más bajos (−2, −3…) indican zonas menos densas que su vecindario. No es una probabilidad.
- LOF compara cada fila con SU vecindario: una fila puede ser anómala aunque no sea el valor más extremo.
- novelty=false (outlier detection) y novelty=true (novelty detection) tienen métodos distintos; no se intercambian. Las filas de ajuste siempre se puntúan con negative_outlier_factor_.

## Medidas internas (no usan etiquetas reales)

| Medida | Valor | Cómo leerla |
|---|--:|---|
| Observaciones marcadas | 1004 | Cuántas filas quedaron por debajo del umbral del modelo. Depende del supuesto contamination/nu: no mide calidad. |
| % marcado | 19.95 | Proporción de filas marcadas. Con contamination numérico coincide con ese valor por construcción. |
| Fracción de puntuaciones empatadas | 0.3992 | Parte de las filas cuya puntuación se repite en otra fila (duplicados o valores idénticos). Con muchos empates el orden entre filas empatadas es arbitrario. |

Describen lo que el detector hizo, no si acertó: el porcentaje marcado lo decide casi siempre contamination/nu.

## Medidas externas (etiqueta real, solo evaluación posterior)

No calculadas: No se configuró una etiqueta real: no hay evaluación externa.

## Avisos

- UserWarning: Duplicate values are leading to incorrect results. Increase the number of neighbors for more accurate results.
- Se incluyeron categóricas codificadas en LOF: las columnas 0/1 aportan distancia y su peso depende de la codificación; interpreta con cuidado.
- 39.9 % de las puntuaciones están empatadas (duplicados o valores idénticos): el orden entre filas empatadas es arbitrario.

# Interpretación de Local Outlier Factor (LOF)

## Cuántas observaciones

- Normales: **4028** · marcadas como anómalas: **1004** (19.95 % de 5032).
- La lista de las observaciones más anómalas, con sus identificadores y valores originales, está en `top_anomalies.csv` (el informe no incluye registros).

## Variables numéricas que más diferencian a las marcadas

| Variable | d (marcadas − normales, en desviaciones de las normales) | Media normales | Media marcadas | Mediana normales | Mediana marcadas |
|---|--:|--:|--:|--:|--:|
| q039_megas_consume_promedio_cantidad | -0.244121 | 235.441 | 116.839 | 55 | 55 |
| q038_paga_mes_promedio_servicio_internet | -0.0675067 | 73.3853 | 70.5319 | 60 | 60 |
| q102_promedio_dias_semana_utiliza_redes | -0.0497255 | 4.8791 | 4.76892 | 5 | 6 |
| q043_promedio_dias_semana_utiliza_internet | 0.00297113 | 5.11544 | 5.12151 | 6 | 6 |

## Variables categóricas/ordinales que más diferencian a las marcadas

| Variable | V de Cramér | Categoría más sobrerrepresentada | % entre marcadas | % entre normales | Cociente |
|---|--:|---|--:|--:|--:|
| q050_recabar_informacion_requisitos_formularios_tramites | 0.126009 | No | 89.2 % | 76.4 % | 1.16825 |
| q125_utiliza_correo_electronico | 0.116586 | No | 60.0 % | 45.4 % | 1.32122 |
| q095_consulta_movimientos_saldos_cuenta_banco | 0.107967 | No | 92.2 % | 82.4 % | 1.119 |
| q096_transferencia_cuentas_bancarias | 0.0969742 | No | 96.5 % | 89.5 % | 1.07779 |
| q099_utiliza_redes_sociales_internet | 0.0916374 | No | 10.0 % | 4.6 % | 2.14543 |

Las medidas de variables numéricas (d) y categóricas (V) tienen escalas distintas: no se comparan entre sí. La tabla completa está en `variable_differences.csv`.

## Cómo leer esto

- top_anomalies.csv lista las 20 observaciones de puntuación más baja; hay 1004 marcadas (el resto está en scores.csv).
- Las diferencias son descriptivas: no demuestran causa ni indican fraude o error. Una anomalía estadística puede ser un caso legítimo. Nada se elimina ni se corrige.
