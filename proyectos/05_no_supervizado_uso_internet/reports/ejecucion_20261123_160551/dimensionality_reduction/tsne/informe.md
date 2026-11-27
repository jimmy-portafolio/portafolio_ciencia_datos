# t-SNE — resultados

## Parámetros usados

| Parámetro | Valor | Origen |
|---|---|---|
| init | pca | settings.yaml |
| learning_rate | auto | settings.yaml |
| max_iter | 1000 | settings.yaml |
| n_components | 2 | settings.yaml |
| perplexity | 30.0 | settings.yaml |
| random_state | 42 | semilla de la ejecución (run.random_seed) |

Parámetros que NO indicaste y toman el valor por defecto de la biblioteca: angle=0.5, early_exaggeration=12.0, method=barnes_hut, metric=euclidean, metric_params=None, min_grad_norm=1e-07, n_iter_without_progress=300, n_jobs=None, verbose=0.

## Preparación de los datos

- Representación: **matrix**; escalado numérico: **standard**; categóricas: **onehot**.
- Columnas usadas: q038_paga_mes_promedio_servicio_internet, q039_megas_consume_promedio_cantidad, q043_promedio_dias_semana_utiliza_internet, q102_promedio_dias_semana_utiliza_redes.

## Datos nuevos (capacidades)

- transform(): **no** · inverse_transform(): **no** · solo fit_transform: **sí** · modelo reutilizable guardado: **no**.
- scikit-learn solo ofrece fit_transform: no proyecta observaciones nuevas. Con datos nuevos hay que volver a ejecutar t-SNE con TODOS los datos y el dibujo cambia. No se guarda como modelo.

## Resultado

- Dimensiones de la representación: **2** · tiempo de ajuste: 78.865 s · pico de memoria (Python/NumPy): 33.3 MB.

## Cómo leer (y cómo no leer) esta representación

- t-SNE es para VISUALIZAR vecindades locales. No interpretes distancias entre grupos lejanos, ni el tamaño o la densidad de los grupos del dibujo, como si fueran las del espacio original.
- Con `init: random` otra semilla cambia el dibujo; con `init: pca` el arranque es determinista. Con la misma semilla y los mismos datos es reproducible.
- No existe transformación de datos nuevos: la representación no se reutiliza ni se usa como entrada de otros modelos.

## Métricas de evaluación

Espacio original: **matriz preparada (5032 x 4)**. Observaciones evaluadas en vecindad: 3000 de 5032.

| Métrica | k | Valor | Estado | Cómo leerla |
|---|--:|--:|---|---|
| Varianza explicada acumulada |  | — | no_aplica: el método no es una descomposición lineal con varianza explicada. | mayor es mejor. |
| Error de reconstrucción (RMSE) |  | — | no_aplica: el método no dispone de inverse_transform(). | menor es mejor. |
| Error de reconstrucción relativo |  | — | no_aplica: el método no dispone de inverse_transform(). | menor es mejor. |
| R² de reconstrucción |  | — | no_aplica: el método no dispone de inverse_transform(). | mayor es mejor. |
| Trustworthiness | 5 | 0.9973 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 5 | 0.9947 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 5 | 0.5245 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Trustworthiness | 10 | 0.9964 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 10 | 0.9933 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 10 | 0.5891 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Trustworthiness | 20 | 0.9935 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 20 | 0.9889 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 20 | 0.6417 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Trustworthiness | 50 | 0.9813 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 50 | 0.9728 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 50 | 0.637 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Divergencia KL (t-SNE) |  | 0.352 | calculada | menor es mejor. no comparable entre perplexities distintas |

Ninguna medida decide por sí sola si la representación es adecuada para tu objetivo.

## Avisos

- Las métricas de vecindad se calcularon con una muestra de 3000 filas de 5032 (evaluation.dimensionality_reduction.max_rows_neighborhood=3000).

# Interpretación de t-SNE

## Asociación de cada dimensión con las variables originales

### Dimensión 1

- q043_promedio_dias_semana_utiliza_internet (correlación de Pearson): +0.777
- q102_promedio_dias_semana_utiliza_redes (correlación de Pearson): +0.614
- q038_paga_mes_promedio_servicio_internet (correlación de Pearson): +0.370
- q039_megas_consume_promedio_cantidad (correlación de Pearson): +0.085

### Dimensión 2

- q038_paga_mes_promedio_servicio_internet (correlación de Pearson): +0.620
- q039_megas_consume_promedio_cantidad (correlación de Pearson): +0.525
- q102_promedio_dias_semana_utiliza_redes (correlación de Pearson): -0.419
- q043_promedio_dias_semana_utiliza_internet (correlación de Pearson): -0.374

## Cómo leer esto

- Este método no es lineal: no hay pesos por variable. Las asociaciones son solo exploratorias (los ejes del dibujo no tienen significado propio).
- Las asociaciones son descriptivas (correlación y η²): no demuestran causa ni se acompañan de valores p porque la representación se construyó con esos mismos datos.
