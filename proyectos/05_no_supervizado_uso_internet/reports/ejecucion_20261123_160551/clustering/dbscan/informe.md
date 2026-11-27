# DBSCAN — resultados

## Parámetros usados

| Parámetro | Valor | Origen |
|---|---|---|
| eps | 1.5 | settings.yaml |
| metric | euclidean | settings.yaml |
| min_samples | 5 | settings.yaml |

Parámetros que NO indicaste y toman el valor por defecto de la biblioteca: algorithm=auto, leaf_size=30, metric_params=None, n_jobs=None, p=None.

## Preparación de los datos

- Representación: **matrix**; escalado numérico: **standard**; categóricas: **onehot**.
- Columnas que formaron los grupos: q038_paga_mes_promedio_servicio_internet, q039_megas_consume_promedio_cantidad, q043_promedio_dias_semana_utiliza_internet, q102_promedio_dias_semana_utiliza_redes, q050_recabar_informacion_requisitos_formularios_tramites, q054_realizar_tramites_completamente_traves_internet, q069_realizado_curso_diplomado_maestria_internet, q077_realizado_compra_traves_internet, q086_vez_vendido_algo_ofertandolo_internet, q095_consulta_movimientos_saldos_cuenta_banco, q096_transferencia_cuentas_bancarias, q097_pagos_servicios_productos_traves_cuenta, q099_utiliza_redes_sociales_internet, q125_utiliza_correo_electronico.

## Datos nuevos (capacidades)

- predict(): **no** · transform(): **no** · solo fit_predict: **sí** · modelo reutilizable guardado: **no**.
- Solo ofrece fit_predict: no asigna observaciones nuevas. Con datos nuevos hay que volver a ejecutarlo y los grupos (y el ruido) pueden cambiar.

## Resultado del agrupamiento

- Grupos: **7** · tiempo de ajuste: 1.704 s · pico de memoria (Python/NumPy): 387.3 MB.

## Métricas internas

Espacio de evaluación: **matriz_preparada_euclidean** — matriz preparada del algoritmo (escalado standard, categóricas onehot) con distancia euclidean.
Observaciones evaluadas: 4655 de 5032.
Ruido: 377 observaciones (7.5%); en las métricas fue **excluido**.

| Métrica | Valor | Estado | Cómo leerla |
|---|--:|---|---|
| Silhouette | 0.02547 | calculada | mayor es mejor. |
| Davies-Bouldin | 0.9488 | calculada | menor es mejor. supone grupos convexos: poco fiable con agrupamientos por densidad |
| Calinski-Harabasz | 29.59 | calculada | mayor es mejor. supone grupos convexos: poco fiable con agrupamientos por densidad |

Ninguna métrica interna decide por sí sola cuál es el modelo adecuado. Los valores solo son comparables entre agrupamientos evaluados en el mismo espacio y con el mismo número de grupos.

## Avisos

- Hay un grupo con solo 0.08% de las observaciones (umbral de aviso 1.0%): puede ser ruido o un grupo poco fiable.
- Las métricas internas se calcularon sin las 377 observaciones de ruido; miden solo la calidad de lo que SÍ se agrupó.

# Perfil de los grupos — DBSCAN

Observaciones agrupadas: **4655** · ruido: **377**.

| Grupo | Observaciones | % del total |
|---|---:|---:|
| 0 | 4602 | 91.5% |
| 1 | 23 | 0.5% |
| 2 | 10 | 0.2% |
| 3 | 7 | 0.1% |
| 4 | 4 | 0.1% |
| 5 | 4 | 0.1% |
| 6 | 5 | 0.1% |
| ruido | 377 | 7.5% |

## Variables que más diferencian a los grupos

| # | Variable | Tipo | Medida | Valor | Usada por el algoritmo |
|--:|---|---|---|--:|:-:|
| 1 | q097_pagos_servicios_productos_traves_cuenta | categórica | v_cramer | 0.360 | sí |
| 2 | q096_transferencia_cuentas_bancarias | categórica | v_cramer | 0.349 | sí |
| 3 | q095_consulta_movimientos_saldos_cuenta_banco | categórica | v_cramer | 0.256 | sí |
| 4 | q099_utiliza_redes_sociales_internet | categórica | v_cramer | 0.211 | sí |
| 5 | q039_megas_consume_promedio_cantidad | numérica | eta_cuadrado | 0.156 | sí |

η² (numéricas): fracción de la varianza explicada por el grupo. V de Cramér (categóricas): asociación entre categoría y grupo. 0 = sin diferencia, 1 = diferencia total.

## Descripción de cada grupo

### Grupo 0 (4602 observaciones, 91.5%)

- **q097_pagos_servicios_productos_traves_cuenta**: categoría modal «No» (95% del grupo vs 94% en general, lift 1.01). Distribución: No 95%, Si 5%.
- **q096_transferencia_cuentas_bancarias**: categoría modal «No» (95% del grupo vs 94% en general, lift 1.01). Distribución: No 95%, Si 5%.
- **q095_consulta_movimientos_saldos_cuenta_banco**: categoría modal «No» (89% del grupo vs 88% en general, lift 1.01). Distribución: No 89%, Si 11%.
- **q099_utiliza_redes_sociales_internet**: categoría modal «Si» (95% del grupo vs 94% en general, lift 1.00). Distribución: Si 95%, No 5%.
- **q039_megas_consume_promedio_cantidad**: media 152.947 (mediana 55, rango 20–2,500.0) frente a 165.663 en general, z=-0.04.

### Grupo 1 (23 observaciones, 0.5%)

- **q097_pagos_servicios_productos_traves_cuenta**: categoría modal «Si» (100% del grupo vs 6% en general, lift 17.11). Distribución: Si 100%.
- **q096_transferencia_cuentas_bancarias**: categoría modal «Si» (100% del grupo vs 6% en general, lift 16.22). Distribución: Si 100%.
- **q095_consulta_movimientos_saldos_cuenta_banco**: categoría modal «Si» (100% del grupo vs 12% en general, lift 8.33). Distribución: Si 100%.
- **q099_utiliza_redes_sociales_internet**: categoría modal «Si» (100% del grupo vs 94% en general, lift 1.06). Distribución: Si 100%.
- **q039_megas_consume_promedio_cantidad**: media 1,087.0 (mediana 1,000.0, rango 750–1,500.0) frente a 165.663 en general, z=+2.55.

### Grupo 2 (10 observaciones, 0.2%)

- **q097_pagos_servicios_productos_traves_cuenta**: categoría modal «Si» (100% del grupo vs 6% en general, lift 17.11). Distribución: Si 100%.
- **q096_transferencia_cuentas_bancarias**: categoría modal «Si» (100% del grupo vs 6% en general, lift 16.22). Distribución: Si 100%.
- **q095_consulta_movimientos_saldos_cuenta_banco**: categoría modal «Si» (100% del grupo vs 12% en general, lift 8.33). Distribución: Si 100%.
- **q099_utiliza_redes_sociales_internet**: categoría modal «Si» (100% del grupo vs 94% en general, lift 1.06). Distribución: Si 100%.
- **q039_megas_consume_promedio_cantidad**: media 2,510.0 (mediana 2,500.0, rango 2,200.0–3,000.0) frente a 165.663 en general, z=+6.50.

### Grupo 3 (7 observaciones, 0.1%)

- **q097_pagos_servicios_productos_traves_cuenta**: categoría modal «No» (100% del grupo vs 94% en general, lift 1.06). Distribución: No 100%.
- **q096_transferencia_cuentas_bancarias**: categoría modal «No» (100% del grupo vs 94% en general, lift 1.07). Distribución: No 100%.
- **q095_consulta_movimientos_saldos_cuenta_banco**: categoría modal «No» (100% del grupo vs 88% en general, lift 1.14). Distribución: No 100%.
- **q099_utiliza_redes_sociales_internet**: categoría modal «No» (100% del grupo vs 6% en general, lift 18.11). Distribución: No 100%.
- **q039_megas_consume_promedio_cantidad**: media 1,078.6 (mediana 950, rango 500–1,600.0) frente a 165.663 en general, z=+2.53.

### Grupo 4 (4 observaciones, 0.1%)

- **q097_pagos_servicios_productos_traves_cuenta**: categoría modal «Si» (100% del grupo vs 6% en general, lift 17.11). Distribución: Si 100%.
- **q096_transferencia_cuentas_bancarias**: categoría modal «Si» (100% del grupo vs 6% en general, lift 16.22). Distribución: Si 100%.
- **q095_consulta_movimientos_saldos_cuenta_banco**: categoría modal «Si» (100% del grupo vs 12% en general, lift 8.33). Distribución: Si 100%.
- **q099_utiliza_redes_sociales_internet**: categoría modal «Si» (100% del grupo vs 94% en general, lift 1.06). Distribución: Si 100%.
- **q039_megas_consume_promedio_cantidad**: media 95 (mediana 60, rango 60–200) frente a 165.663 en general, z=-0.20.

### Grupo 5 (4 observaciones, 0.1%)

- **q097_pagos_servicios_productos_traves_cuenta**: categoría modal «No» (100% del grupo vs 94% en general, lift 1.06). Distribución: No 100%.
- **q096_transferencia_cuentas_bancarias**: categoría modal «No» (100% del grupo vs 94% en general, lift 1.07). Distribución: No 100%.
- **q095_consulta_movimientos_saldos_cuenta_banco**: categoría modal «Si» (100% del grupo vs 12% en general, lift 8.33). Distribución: Si 100%.
- **q099_utiliza_redes_sociales_internet**: categoría modal «Si» (100% del grupo vs 94% en general, lift 1.06). Distribución: Si 100%.
- **q039_megas_consume_promedio_cantidad**: media 67.25 (mediana 57.5, rango 55–99) frente a 165.663 en general, z=-0.27.

### Grupo 6 (5 observaciones, 0.1%)

- **q097_pagos_servicios_productos_traves_cuenta**: categoría modal «No» (100% del grupo vs 94% en general, lift 1.06). Distribución: No 100%.
- **q096_transferencia_cuentas_bancarias**: categoría modal «No» (100% del grupo vs 94% en general, lift 1.07). Distribución: No 100%.
- **q095_consulta_movimientos_saldos_cuenta_banco**: categoría modal «No» (100% del grupo vs 88% en general, lift 1.14). Distribución: No 100%.
- **q099_utiliza_redes_sociales_internet**: categoría modal «No» (100% del grupo vs 6% en general, lift 18.11). Distribución: No 100%.
- **q039_megas_consume_promedio_cantidad**: media 1,800.0 (mediana 1,800.0, rango 1,700.0–2,000.0) frente a 165.663 en general, z=+4.53.

### Grupo ruido (377 observaciones, 7.5%)

- **q097_pagos_servicios_productos_traves_cuenta**: categoría modal «No» (60% del grupo vs 94% en general, lift 0.64). Distribución: No 60%, Si 40%.
- **q096_transferencia_cuentas_bancarias**: categoría modal «No» (55% del grupo vs 94% en general, lift 0.59). Distribución: No 55%, Si 45%.
- **q095_consulta_movimientos_saldos_cuenta_banco**: categoría modal «Si» (60% del grupo vs 12% en general, lift 5.01). Distribución: Si 60%, No 40%.
- **q099_utiliza_redes_sociales_internet**: categoría modal «Si» (92% del grupo vs 94% en general, lift 0.97). Distribución: Si 92%, No 8%.
- **q039_megas_consume_promedio_cantidad**: media 781.167 (mediana 360, rango 20–5,000.0) frente a 165.663 en general.

## Cómo leer este informe

- Las diferencias describen a los grupos; **no demuestran causas**.
- No se asignan nombres de negocio: ponerlos es una decisión tuya, con conocimiento del tema.
- También se perfilan variables que el algoritmo no usó (columna «Usada por el algoritmo»): sirven para describir los grupos, no influyeron en su formación.
- El ruido (-1) no es un grupo: se perfila aparte y no entra en los valores generales ni en las medidas de diferenciación.
- η² y V de Cramér no son comparables entre sí de forma estricta (escalas distintas); el orden mezcla ambas solo como guía. Son medidas descriptivas, no pruebas de significancia.
