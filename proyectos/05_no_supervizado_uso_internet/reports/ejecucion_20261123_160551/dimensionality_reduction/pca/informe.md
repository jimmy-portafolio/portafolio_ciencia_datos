# PCA — resultados

## Parámetros usados

| Parámetro | Valor | Origen |
|---|---|---|
| n_components | 3 | settings.yaml |
| random_state | 42 | semilla de la ejecución (run.random_seed) |
| svd_solver | auto | settings.yaml |

Parámetros que NO indicaste y toman el valor por defecto de la biblioteca: copy=True, iterated_power=auto, n_oversamples=10, power_iteration_normalizer=auto, tol=0.0, whiten=False.

## Preparación de los datos

- Representación: **matrix**; escalado numérico: **standard**; categóricas: **onehot**.
- Columnas usadas: q038_paga_mes_promedio_servicio_internet, q039_megas_consume_promedio_cantidad, q043_promedio_dias_semana_utiliza_internet, q102_promedio_dias_semana_utiliza_redes.

## Datos nuevos (capacidades)

- transform(): **sí** · inverse_transform(): **sí** · solo fit_transform: **no** · modelo reutilizable guardado: **sí**.
- Los datos nuevos deben pasar por la MISMA preparación guardada (mismas columnas y escalado). Los componentes no se actualizan: si cambia la población conviene reajustar. inverse_transform reconstruye en el espacio preparado (escalado), no en unidades originales.

## Resultado

- Dimensiones de la representación: **3** · tiempo de ajuste: 0.005 s · pico de memoria (Python/NumPy): 0.2 MB.

## Cómo leer (y cómo no leer) esta representación

- Cada componente es una combinación lineal de las variables preparadas; los pesos (cargas) están en `loadings.csv`. El signo de un componente es arbitrario: lo que importa es la relación entre variables.
- La varianza explicada dice cuánta variación de los datos preparados recoge cada componente; no dice que esa variación sea la importante para tu objetivo.

## Métricas de evaluación

Espacio original: **matriz preparada (5032 x 4)**. Observaciones evaluadas en vecindad: 3000 de 5032.

| Métrica | k | Valor | Estado | Cómo leerla |
|---|--:|--:|---|---|
| Varianza explicada acumulada |  | 0.9104 | calculada | mayor es mejor. ≥80%: 3 comp.; ≥90%: 3 comp.; ≥95%: no alcanzado |
| Error de reconstrucción (RMSE) |  | 0.2993 | calculada | menor es mejor. |
| Error de reconstrucción relativo |  | 0.2993 | calculada | menor es mejor. |
| R² de reconstrucción |  | 0.9104 | calculada | mayor es mejor. |
| Trustworthiness | 5 | 0.9828 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 5 | 0.9967 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 5 | 0.5544 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Trustworthiness | 10 | 0.9765 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 10 | 0.9957 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 10 | 0.5775 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Trustworthiness | 20 | 0.9635 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 20 | 0.9944 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 20 | 0.5883 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Trustworthiness | 50 | 0.9503 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 50 | 0.9921 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 50 | 0.6109 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Divergencia KL (t-SNE) |  | — | no_aplica: solo t-SNE minimiza una divergencia KL. | menor es mejor. |

Ninguna medida decide por sí sola si la representación es adecuada para tu objetivo.

### Varianza por componente

| Componente | Varianza | Proporción | Acumulada |
|--:|--:|--:|--:|
| 1 | 1.74 | 43.50% | 43.50% |
| 2 | 1.332 | 33.30% | 76.80% |
| 3 | 0.5698 | 14.24% | 91.04% |

## Avisos

- Las métricas de vecindad se calcularon con una muestra de 3000 filas de 5032 (evaluation.dimensionality_reduction.max_rows_neighborhood=3000).

# Interpretación de PCA

## Variables que más pesan en cada componente

### Componente 1 (43.5% de la varianza)

- **q043_promedio_dias_semana_utiliza_internet**: participación 38.9%, peso +0.624
- **q102_promedio_dias_semana_utiliza_redes**: participación 37.8%, peso +0.615
- **q038_paga_mes_promedio_servicio_internet**: participación 14.3%, peso +0.379
- **q039_megas_consume_promedio_cantidad**: participación 8.9%, peso +0.299

### Componente 2 (33.3% de la varianza)

- **q039_megas_consume_promedio_cantidad**: participación 42.8%, peso +0.654
- **q038_paga_mes_promedio_servicio_internet**: participación 34.5%, peso +0.587
- **q102_promedio_dias_semana_utiliza_redes**: participación 12.2%, peso -0.350
- **q043_promedio_dias_semana_utiliza_internet**: participación 10.5%, peso -0.325

### Componente 3 (14.2% de la varianza)

- **q038_paga_mes_promedio_servicio_internet**: participación 51.2%, peso +0.716
- **q039_megas_consume_promedio_cantidad**: participación 48.2%, peso -0.694
- **q043_promedio_dias_semana_utiliza_internet**: participación 0.5%, peso -0.072
- **q102_promedio_dias_semana_utiliza_redes**: participación 0.1%, peso -0.031

## Asociación de cada dimensión con las variables originales

### Dimensión 1

- q043_promedio_dias_semana_utiliza_internet (correlación de Pearson): +0.823
- q102_promedio_dias_semana_utiliza_redes (correlación de Pearson): +0.811
- q038_paga_mes_promedio_servicio_internet (correlación de Pearson): +0.499
- q039_megas_consume_promedio_cantidad (correlación de Pearson): +0.394

### Dimensión 2

- q039_megas_consume_promedio_cantidad (correlación de Pearson): +0.755
- q038_paga_mes_promedio_servicio_internet (correlación de Pearson): +0.677
- q102_promedio_dias_semana_utiliza_redes (correlación de Pearson): -0.404
- q043_promedio_dias_semana_utiliza_internet (correlación de Pearson): -0.375

### Dimensión 3

- q038_paga_mes_promedio_servicio_internet (correlación de Pearson): +0.540
- q039_megas_consume_promedio_cantidad (correlación de Pearson): -0.524
- q043_promedio_dias_semana_utiliza_internet (correlación de Pearson): -0.054
- q102_promedio_dias_semana_utiliza_redes (correlación de Pearson): -0.023

## Cómo leer esto

- El signo de cada componente es arbitrario; interpreta qué variables pesan y en qué sentido relativo, no el signo absoluto.
- Los pesos describen la matriz PREPARADA (escalada), no las unidades originales.
- Las asociaciones son descriptivas (correlación y η²): no demuestran causa ni se acompañan de valores p porque la representación se construyó con esos mismos datos.
