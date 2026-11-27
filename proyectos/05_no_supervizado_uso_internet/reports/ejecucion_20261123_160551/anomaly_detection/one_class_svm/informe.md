# One-Class SVM — resultados

## Parámetros usados

| Parámetro | Valor | Origen |
|---|---|---|
| cache_size | 200 | settings.yaml |
| coef0 | 0.0 | settings.yaml |
| degree | 3 | settings.yaml |
| gamma | scale | settings.yaml |
| kernel | rbf | settings.yaml |
| max_iter | -1 | settings.yaml |
| nu | 0.05 | settings.yaml |
| shrinking | True | settings.yaml |
| tol | 0.001 | settings.yaml |

Parámetros que NO indicaste y toman el valor por defecto de la biblioteca: verbose=False.

## Preparación de los datos

- Representación: **matrix**; escalado numérico: **standard**; categóricas: **onehot**.
- Columnas usadas: q038_paga_mes_promedio_servicio_internet, q039_megas_consume_promedio_cantidad, q043_promedio_dias_semana_utiliza_internet, q102_promedio_dias_semana_utiliza_redes, q050_recabar_informacion_requisitos_formularios_tramites, q054_realizar_tramites_completamente_traves_internet, q069_realizado_curso_diplomado_maestria_internet, q077_realizado_compra_traves_internet, q086_vez_vendido_algo_ofertandolo_internet, q095_consulta_movimientos_saldos_cuenta_banco, q096_transferencia_cuentas_bancarias, q097_pagos_servicios_productos_traves_cuenta, q099_utiliza_redes_sociales_internet, q125_utiliza_correo_electronico.

## Modo de detección y datos nuevos

- Modo: **detección de valores atípicos sobre los datos de ajuste y, además, puntuación de observaciones nuevas (novelty detection)**.
- predict(): **sí** · puntúa observaciones nuevas (score_samples): **sí** · solo fit_predict: **no** · hay que reajustar con datos nuevos: **no** · modelo reutilizable guardado: **sí**.
- Los datos nuevos deben pasar por la MISMA preparación guardada (el escalado aprendido). El modelo guarda los vectores soporte, que son filas de entrenamiento: trátalo con el mismo cuidado que tus datos.

## Puntuación y umbral

- Puntuación: `score_samples` de la biblioteca (ORIGINAL, sin transformar): un valor MÁS BAJO indica una observación MÁS anómala.
- Umbral del modelo: **29.2818** (se marca si la puntuación es menor).
- Cómo se fijó el umbral: nu=0.05: umbral offset_ calculado por el ajuste; nu es (en teoría) una cota de la fracción de filas de ajuste marcadas; la fracción marcada real se informa aparte.
- Puntuación ≠ etiqueta: la puntuación es continua; la marca solo es una decisión con ese umbral. La escala de esta puntuación NO es comparable con la de otros algoritmos.

Distribución de las puntuaciones originales: min = 2.24, p01 = 24.89, p05 = 29.28, p25 = 32.82, p50 = 35.04, p75 = 37.77, p95 = 41.67, max = 45.6.

## Resultado

- Observaciones: **5032** · normales: **4775** · marcadas: **257** (5.11 %).
- Tiempo de ajuste: 0.299 s · pico de memoria (Python/NumPy): 2.5 MB.

## Cómo leer (y cómo no leer) estas puntuaciones

- La puntuación es score_samples de scikit-learn (más alta = más normal); la marca ocurre bajo el umbral offset_. Su valor absoluto no es una probabilidad ni una distancia interpretable; solo importan el orden y el umbral.
- nu es una cota teórica de la fracción de filas de ajuste marcadas, no una proporción exacta como contamination: la fracción marcada real puede diferir (y a veces superarla); se informa en el resumen.
- El resultado depende mucho de gamma, de nu y de la escala de las variables.

## Medidas internas (no usan etiquetas reales)

| Medida | Valor | Cómo leerla |
|---|--:|---|
| Observaciones marcadas | 257 | Cuántas filas quedaron por debajo del umbral del modelo. Depende del supuesto contamination/nu: no mide calidad. |
| % marcado | 5.107 | Proporción de filas marcadas. Con contamination numérico coincide con ese valor por construcción. |
| Fracción de puntuaciones empatadas | 0.3923 | Parte de las filas cuya puntuación se repite en otra fila (duplicados o valores idénticos). Con muchos empates el orden entre filas empatadas es arbitrario. |

Describen lo que el detector hizo, no si acertó: el porcentaje marcado lo decide casi siempre contamination/nu.

## Medidas externas (etiqueta real, solo evaluación posterior)

No calculadas: No se configuró una etiqueta real: no hay evaluación externa.

## Avisos

- Se incluyeron categóricas codificadas en One-Class SVM: el kernel usa distancias y las columnas 0/1 aportan según la codificación; interpreta con cuidado.
- 39.2 % de las puntuaciones están empatadas (duplicados o valores idénticos): el orden entre filas empatadas es arbitrario.

# Interpretación de One-Class SVM

## Cuántas observaciones

- Normales: **4775** · marcadas como anómalas: **257** (5.11 % de 5032).
- La lista de las observaciones más anómalas, con sus identificadores y valores originales, está en `top_anomalies.csv` (el informe no incluye registros).

## Variables numéricas que más diferencian a las marcadas

| Variable | d (marcadas − normales, en desviaciones de las normales) | Media normales | Media marcadas | Mediana normales | Mediana marcadas |
|---|--:|--:|--:|--:|--:|
| q039_megas_consume_promedio_cantidad | 2.06189 | 174.229 | 909.416 | 55 | 100 |
| q038_paga_mes_promedio_servicio_internet | 1.05252 | 70.712 | 111.907 | 60 | 100 |
| q102_promedio_dias_semana_utiliza_redes | -0.20755 | 4.88084 | 4.41634 | 5 | 6 |
| q043_promedio_dias_semana_utiliza_internet | -0.00596745 | 5.11728 | 5.10506 | 6 | 7 |

## Variables categóricas/ordinales que más diferencian a las marcadas

| Variable | V de Cramér | Categoría más sobrerrepresentada | % entre marcadas | % entre normales | Cociente |
|---|--:|---|--:|--:|--:|
| q096_transferencia_cuentas_bancarias | 0.228644 | Si | 37.4 % | 7.5 % | 4.9546 |
| q097_pagos_servicios_productos_traves_cuenta | 0.225761 | Si | 35.4 % | 7.0 % | 5.09265 |
| q069_realizado_curso_diplomado_maestria_internet | 0.209434 | Si | 24.1 % | 3.8 % | 6.3997 |
| q095_consulta_movimientos_saldos_cuenta_banco | 0.198562 | Si | 46.7 % | 13.9 % | 3.34771 |
| q077_realizado_compra_traves_internet | 0.183248 | Si | 35.0 % | 9.3 % | 3.74928 |

Las medidas de variables numéricas (d) y categóricas (V) tienen escalas distintas: no se comparan entre sí. La tabla completa está en `variable_differences.csv`.

## Cómo leer esto

- top_anomalies.csv lista las 20 observaciones de puntuación más baja; hay 257 marcadas (el resto está en scores.csv).
- Las diferencias son descriptivas: no demuestran causa ni indican fraude o error. Una anomalía estadística puede ser un caso legítimo. Nada se elimina ni se corrige.
