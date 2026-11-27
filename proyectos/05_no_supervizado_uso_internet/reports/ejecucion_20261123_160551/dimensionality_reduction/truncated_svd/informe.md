# TruncatedSVD — resultados

## Parámetros usados

| Parámetro | Valor | Origen |
|---|---|---|
| algorithm | randomized | settings.yaml |
| n_components | 3 | settings.yaml |
| random_state | 42 | semilla de la ejecución (run.random_seed) |

Parámetros que NO indicaste y toman el valor por defecto de la biblioteca: n_iter=5, n_oversamples=10, power_iteration_normalizer=auto, tol=0.0.

## Preparación de los datos

- Representación: **matrix**; escalado numérico: **standard**; categóricas: **onehot**.
- Columnas usadas: q038_paga_mes_promedio_servicio_internet, q039_megas_consume_promedio_cantidad, q043_promedio_dias_semana_utiliza_internet, q102_promedio_dias_semana_utiliza_redes, q050_recabar_informacion_requisitos_formularios_tramites, q054_realizar_tramites_completamente_traves_internet, q069_realizado_curso_diplomado_maestria_internet, q077_realizado_compra_traves_internet, q086_vez_vendido_algo_ofertandolo_internet, q095_consulta_movimientos_saldos_cuenta_banco, q096_transferencia_cuentas_bancarias, q097_pagos_servicios_productos_traves_cuenta, q099_utiliza_redes_sociales_internet, q125_utiliza_correo_electronico.

## Datos nuevos (capacidades)

- transform(): **sí** · inverse_transform(): **sí** · solo fit_transform: **no** · modelo reutilizable guardado: **sí**.
- Los datos nuevos deben pasar por la MISMA preparación guardada. Los componentes no se actualizan. inverse_transform reconstruye en el espacio preparado, no en unidades originales.

## Resultado

- Dimensiones de la representación: **3** · tiempo de ajuste: 0.027 s · pico de memoria (Python/NumPy): 1.5 MB.

## Cómo leer (y cómo no leer) esta representación

- No se centran los datos: si las columnas no tienen media 0, el primer componente puede reflejar sobre todo la posición media. El perfil por defecto escala con `standard` (media 0 en las numéricas).
- La proporción de varianza sigue la definición de scikit-learn (ver docstring del módulo); no es igual que la de PCA.

## Métricas de evaluación

Espacio original: **matriz preparada (5032 x 24)**. Observaciones evaluadas en vecindad: 3000 de 5032.

| Métrica | k | Valor | Estado | Cómo leerla |
|---|--:|--:|---|---|
| Varianza explicada acumulada |  | 0.5442 | calculada | mayor es mejor. ≥80%: no alcanzado; ≥90%: no alcanzado; ≥95%: no alcanzado |
| Error de reconstrucción (RMSE) |  | 0.3411 | calculada | menor es mejor. |
| Error de reconstrucción relativo |  | 0.4466 | calculada | menor es mejor. |
| R² de reconstrucción |  | 0.5431 | calculada | mayor es mejor. |
| Trustworthiness | 5 | 0.9172 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 5 | 0.9813 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 5 | 0.263 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Trustworthiness | 10 | 0.9044 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 10 | 0.9752 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 10 | 0.2696 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Trustworthiness | 20 | 0.8977 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 20 | 0.9693 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 20 | 0.3203 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Trustworthiness | 50 | 0.893 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Continuidad | 50 | 0.9609 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Conservación de k vecinos | 50 | 0.3698 | calculada | mayor es mejor. muestra de 3000 de 5032 filas (semilla 42) |
| Divergencia KL (t-SNE) |  | — | no_aplica: solo t-SNE minimiza una divergencia KL. | menor es mejor. |

Ninguna medida decide por sí sola si la representación es adecuada para tu objetivo.

### Varianza por componente

| Componente | Varianza | Proporción | Acumulada |
|--:|--:|--:|--:|
| 1 | 0.1689 | 2.76% | 2.76% |
| 2 | 1.817 | 29.74% | 32.50% |
| 3 | 1.339 | 21.92% | 54.42% |

## Avisos

- TruncatedSVD no centra los datos: su varianza explicada no es comparable con la de PCA.
- Las métricas de vecindad se calcularon con una muestra de 3000 filas de 5032 (evaluation.dimensionality_reduction.max_rows_neighborhood=3000).

# Interpretación de TruncatedSVD

## Variables que más pesan en cada componente

### Componente 1 (2.8% de la varianza)

- **q069_realizado_curso_diplomado_maestria_internet**: participación 11.3% (2 columnas)
- **q086_vez_vendido_algo_ofertandolo_internet**: participación 11.0% (2 columnas)
- **q099_utiliza_redes_sociales_internet**: participación 10.9% (2 columnas)
- **q097_pagos_servicios_productos_traves_cuenta**: participación 10.8% (2 columnas)
- **q096_transferencia_cuentas_bancarias**: participación 10.8% (2 columnas)

### Componente 2 (29.7% de la varianza)

- **q102_promedio_dias_semana_utiliza_redes**: participación 36.1%, peso +0.601
- **q043_promedio_dias_semana_utiliza_internet**: participación 35.9%, peso +0.599
- **q038_paga_mes_promedio_servicio_internet**: participación 13.3%, peso +0.365
- **q039_megas_consume_promedio_cantidad**: participación 8.6%, peso +0.294
- **q125_utiliza_correo_electronico**: participación 2.6% (2 columnas)

### Componente 3 (21.9% de la varianza)

- **q039_megas_consume_promedio_cantidad**: participación 42.2%, peso +0.649
- **q038_paga_mes_promedio_servicio_internet**: participación 33.9%, peso +0.582
- **q102_promedio_dias_semana_utiliza_redes**: participación 12.6%, peso -0.355
- **q043_promedio_dias_semana_utiliza_internet**: participación 10.6%, peso -0.326
- **q099_utiliza_redes_sociales_internet**: participación 0.2% (2 columnas)

## Asociación de cada dimensión con las variables originales

### Dimensión 1

- q095_consulta_movimientos_saldos_cuenta_banco (η²): 0.493
- q096_transferencia_cuentas_bancarias (η²): 0.476
- q097_pagos_servicios_productos_traves_cuenta (η²): 0.428
- q050_recabar_informacion_requisitos_formularios_tramites (η²): 0.334
- q054_realizar_tramites_completamente_traves_internet (η²): 0.324

### Dimensión 2

- q102_promedio_dias_semana_utiliza_redes (correlación de Pearson): +0.811
- q043_promedio_dias_semana_utiliza_internet (correlación de Pearson): +0.809
- q038_paga_mes_promedio_servicio_internet (correlación de Pearson): +0.493
- q039_megas_consume_promedio_cantidad (correlación de Pearson): +0.397
- q099_utiliza_redes_sociales_internet (η²): 0.140

### Dimensión 3

- q039_megas_consume_promedio_cantidad (correlación de Pearson): +0.752
- q038_paga_mes_promedio_servicio_internet (correlación de Pearson): +0.674
- q102_promedio_dias_semana_utiliza_redes (correlación de Pearson): -0.411
- q043_promedio_dias_semana_utiliza_internet (correlación de Pearson): -0.377
- q099_utiliza_redes_sociales_internet (η²): 0.044

## Cómo leer esto

- El signo de cada componente es arbitrario; interpreta qué variables pesan y en qué sentido relativo, no el signo absoluto.
- Los pesos describen la matriz PREPARADA (escalada), no las unidades originales.
- Las asociaciones son descriptivas (correlación y η²): no demuestran causa ni se acompañan de valores p porque la representación se construyó con esos mismos datos.
