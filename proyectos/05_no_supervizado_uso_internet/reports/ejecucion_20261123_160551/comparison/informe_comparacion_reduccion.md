# Comparación de métodos de reducción de dimensionalidad

## Avisos de comparabilidad

- Esta comparación NO elige un mejor método: las medidas son distintas, no todas existen en todos los métodos y dependen del objetivo (visualizar, resumir, reutilizar con datos nuevos).
- Los métodos produjeron distinto número de dimensiones: la varianza explicada, el error de reconstrucción y la vecindad dependen de ese número.
- Los métodos usaron preparaciones distintas (escalado, codificación o representación): la vecindad 'original' de cada uno se mide en SU propia matriz preparada.
- pca NO usó estas columnas que otros sí usaron: q050_recabar_informacion_requisitos_formularios_tramites, q054_realizar_tramites_completamente_traves_internet, q069_realizado_curso_diplomado_maestria_internet, q077_realizado_compra_traves_internet, q086_vez_vendido_algo_ofertandolo_internet, q095_consulta_movimientos_saldos_cuenta_banco, q096_transferencia_cuentas_bancarias, q097_pagos_servicios_productos_traves_cuenta, q099_utiliza_redes_sociales_internet, q125_utiliza_correo_electronico.
- tsne NO usó estas columnas que otros sí usaron: q050_recabar_informacion_requisitos_formularios_tramites, q054_realizar_tramites_completamente_traves_internet, q069_realizado_curso_diplomado_maestria_internet, q077_realizado_compra_traves_internet, q086_vez_vendido_algo_ofertandolo_internet, q095_consulta_movimientos_saldos_cuenta_banco, q096_transferencia_cuentas_bancarias, q097_pagos_servicios_productos_traves_cuenta, q099_utiliza_redes_sociales_internet, q125_utiliza_correo_electronico.
- nmf NO usó estas columnas que otros sí usaron: q050_recabar_informacion_requisitos_formularios_tramites, q054_realizar_tramites_completamente_traves_internet, q069_realizado_curso_diplomado_maestria_internet, q077_realizado_compra_traves_internet, q086_vez_vendido_algo_ofertandolo_internet, q095_consulta_movimientos_saldos_cuenta_banco, q096_transferencia_cuentas_bancarias, q097_pagos_servicios_productos_traves_cuenta, q099_utiliza_redes_sociales_internet, q125_utiliza_correo_electronico.
- La varianza explicada de PCA y de TruncatedSVD no es equivalente (SVD no centra los datos).
- Se mezclan métodos lineales y no lineales: los primeros ofrecen pesos por variable; los segundos solo describen vecindad local y sus ejes no tienen significado propio.
- tsne: solo fit_transform; no proyecta datos nuevos ni se guarda como modelo.
- El solapamiento de vecindades usa una muestra de 3000 de 5032 observaciones (semilla 42).

## Resumen

| algoritmo | tipo | dimensiones | columnas_preparadas | escalado_numerico | transform_datos_nuevos | inverse_transform | reutilizable | tiempo_ajuste_s | pico_memoria_mb |
|---|---|---|---|---|---|---|---|---|---|
| pca | lineal | 3 | 4 | standard | True | True | True | 0.0054 | 0.18 |
| tsne | no lineal | 2 | 4 | standard | False | False | False | 78.8645 | 33.32 |
| nmf | lineal | 3 | 4 | minmax | True | True | True | 0.1368 | 1.53 |
| truncated_svd | lineal | 3 | 24 | standard | True | True | True | 0.0265 | 1.53 |

## Medidas de calidad (vecindad con k=10; cada fila en su propio espacio)

| algoritmo | explained_variance_ratio_total | reconstruction_r2 | reconstruction_rmse | reconstruction_rel_error | trustworthiness | continuity | knn_preservation | kl_divergence | observaciones_evaluadas |
|---|---|---|---|---|---|---|---|---|---|
| pca | 0.9104 | 0.9104 | 0.2993 | 0.2993 | 0.9765 | 0.9957 | 0.5775 | — | 3000 |
| tsne | — | — | — | — | 0.9964 | 0.9933 | 0.5891 | 0.352 | 3000 |
| nmf | — | 0.9746 | 0.03979 | 0.07134 | 0.9897 | 0.9919 | 0.6055 | — | 3000 |
| truncated_svd | 0.5442 | 0.5431 | 0.3411 | 0.4466 | 0.9044 | 0.9752 | 0.2696 | — | 3000 |

«—» = no calculada o no aplica a ese método (el motivo está en `metrics/dimensionality_reduction_metrics.csv`).

## Solapamiento de vecindades (k=10)

Fracción media de los k vecinos que coinciden entre dos representaciones (1 = mismas vecindades).

| | pca | tsne | nmf | truncated_svd |
|---|---:|---:|---:|---:|
| pca | 1.00 | 0.44 | 0.45 | 0.25 |
| tsne | 0.44 | 1.00 | 0.49 | 0.19 |
| nmf | 0.45 | 0.49 | 1.00 | 0.20 |
| truncated_svd | 0.25 | 0.19 | 0.20 | 1.00 |
