# NMF — resultados

## Parámetros usados

| Parámetro | Valor | Origen |
|---|---|---|
| init | None | settings.yaml |
| max_iter | 500 | settings.yaml |
| n_components | 3 | settings.yaml |
| random_state | 42 | semilla de la ejecución (run.random_seed) |

Parámetros que NO indicaste y toman el valor por defecto de la biblioteca: alpha_H=same, alpha_W=0.0, beta_loss=frobenius, l1_ratio=0.0, shuffle=False, solver=cd, tol=0.0001, verbose=0.

## Preparación de los datos

- Representación: **matrix**; escalado numérico: **minmax**; categóricas: **onehot**.
- Columnas usadas: q038_paga_mes_promedio_servicio_internet, q039_megas_consume_promedio_cantidad, q043_promedio_dias_semana_utiliza_internet, q102_promedio_dias_semana_utiliza_redes.

## Datos nuevos (capacidades)

- transform(): **sí** · inverse_transform(): **sí** · solo fit_transform: **no** · modelo reutilizable guardado: **sí**.
- Los datos nuevos deben pasar por la MISMA preparación guardada y ser NO negativos (si no, se detiene con un error; no se corrigen). transform ajusta los pesos con los componentes fijos (re-solución numérica: coincide con la representación de entrenamiento solo de forma aproximada); los componentes no se actualizan.

## Resultado

- Dimensiones de la representación: **3** · tiempo de ajuste: 0.137 s · pico de memoria (Python/NumPy): 1.5 MB.

## Cómo leer (y cómo no leer) esta representación

- Cada componente es un perfil aditivo de variables (pesos ≥ 0): una observación se aproxima como suma de componentes ponderados. Los pesos más altos indican qué variables forman ese componente.
- NMF no tiene varianza explicada: la calidad se mide con el error de reconstrucción.
- El resultado depende de la inicialización y de la semilla (problema no convexo).

## Métricas de evaluación

Espacio original: **matriz preparada (5032 x 4)**. Observaciones evaluadas en vecindad: 3000 de 5032.

| Métrica | k | Valor | Estado | Cómo leerla |
|---|--:|--:|---|---|
| Varianza explicada acumulada |  | — | no_aplica: el método no es una descomposición lineal con varianza explicada. | mayor es mejor. |
| Error de reconstrucción (RMSE) |  | 0.03979 | calculada | menor es mejor. |
| Error de reconstrucción relativo |  | 0.07134 | calculada | menor es mejor. |
| R² de reconstrucción |  | 0.9746 | calculada | mayor es mejor. |
| Trustworthiness | 5 | 0.9928 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 5 | 0.9946 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 5 | 0.5582 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Trustworthiness | 10 | 0.9897 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 10 | 0.9919 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 10 | 0.6055 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Trustworthiness | 20 | 0.988 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 20 | 0.986 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 20 | 0.6415 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Trustworthiness | 50 | 0.9827 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 50 | 0.9736 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 50 | 0.6174 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Divergencia KL (t-SNE) |  | — | no_aplica: solo t-SNE minimiza una divergencia KL. | menor es mejor. |

Ninguna medida decide por sí sola si la representación es adecuada para tu objetivo.

## Avisos

- Las métricas de vecindad se calcularon con una muestra de 3000 filas de 5032 (evaluation.dimensionality_reduction.max_rows_neighborhood=3000).

# Interpretación de NMF

## Variables que más pesan en cada componente

### Componente 1

- **q043_promedio_dias_semana_utiliza_internet**: participación 97.6%, peso +11.702
- **q038_paga_mes_promedio_servicio_internet**: participación 1.6%, peso +0.193
- **q102_promedio_dias_semana_utiliza_redes**: participación 0.8%, peso +0.090
- **q039_megas_consume_promedio_cantidad**: participación 0.0%, peso +0.000

### Componente 2

- **q038_paga_mes_promedio_servicio_internet**: participación 73.4%, peso +2.378
- **q039_megas_consume_promedio_cantidad**: participación 26.6%, peso +0.861
- **q043_promedio_dias_semana_utiliza_internet**: participación 0.0%, peso +0.000
- **q102_promedio_dias_semana_utiliza_redes**: participación 0.0%, peso +0.000

### Componente 3

- **q102_promedio_dias_semana_utiliza_redes**: participación 92.3%, peso +10.764
- **q038_paga_mes_promedio_servicio_internet**: participación 7.4%, peso +0.865
- **q043_promedio_dias_semana_utiliza_internet**: participación 0.3%, peso +0.034
- **q039_megas_consume_promedio_cantidad**: participación 0.0%, peso +0.000

## Asociación de cada dimensión con las variables originales

### Dimensión 1

- q043_promedio_dias_semana_utiliza_internet (correlación de Pearson): +1.000
- q102_promedio_dias_semana_utiliza_redes (correlación de Pearson): +0.639
- q038_paga_mes_promedio_servicio_internet (correlación de Pearson): +0.130
- q039_megas_consume_promedio_cantidad (correlación de Pearson): +0.060

### Dimensión 2

- q038_paga_mes_promedio_servicio_internet (correlación de Pearson): +0.952
- q039_megas_consume_promedio_cantidad (correlación de Pearson): +0.608
- q102_promedio_dias_semana_utiliza_redes (correlación de Pearson): -0.091
- q043_promedio_dias_semana_utiliza_internet (correlación de Pearson): -0.021

### Dimensión 3

- q102_promedio_dias_semana_utiliza_redes (correlación de Pearson): +1.000
- q043_promedio_dias_semana_utiliza_internet (correlación de Pearson): +0.637
- q038_paga_mes_promedio_servicio_internet (correlación de Pearson): +0.118
- q039_megas_consume_promedio_cantidad (correlación de Pearson): +0.030

## Cómo leer esto

- El signo de cada componente es arbitrario; interpreta qué variables pesan y en qué sentido relativo, no el signo absoluto.
- Los pesos describen la matriz PREPARADA (escalada), no las unidades originales.
- Las asociaciones son descriptivas (correlación y η²): no demuestran causa ni se acompañan de valores p porque la representación se construyó con esos mismos datos.
