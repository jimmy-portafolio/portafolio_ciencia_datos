# K-means — resultados

## Parámetros usados

| Parámetro | Valor | Origen |
|---|---|---|
| init | k-means++ | settings.yaml |
| max_iter | 300 | settings.yaml |
| n_clusters | 3 | settings.yaml |
| n_init | 10 | settings.yaml |
| random_state | 42 | semilla de la ejecución (run.random_seed) |

Parámetros que NO indicaste y toman el valor por defecto de la biblioteca: algorithm=lloyd, copy_x=True, tol=0.0001, verbose=0.

## Preparación de los datos

- Representación: **matrix**; escalado numérico: **standard**; categóricas: **onehot**.
- Columnas que formaron los grupos: q038_paga_mes_promedio_servicio_internet, q039_megas_consume_promedio_cantidad, q043_promedio_dias_semana_utiliza_internet, q102_promedio_dias_semana_utiliza_redes, q050_recabar_informacion_requisitos_formularios_tramites, q054_realizar_tramites_completamente_traves_internet, q069_realizado_curso_diplomado_maestria_internet, q077_realizado_compra_traves_internet, q086_vez_vendido_algo_ofertandolo_internet, q095_consulta_movimientos_saldos_cuenta_banco, q096_transferencia_cuentas_bancarias, q097_pagos_servicios_productos_traves_cuenta, q099_utiliza_redes_sociales_internet, q125_utiliza_correo_electronico.

## Datos nuevos (capacidades)

- predict(): **sí** · transform(): **sí** · solo fit_predict: **no** · modelo reutilizable guardado: **sí**.
- Los datos nuevos deben pasar por la MISMA preparación guardada. Una categoría no vista queda con todas sus columnas One-Hot en 0 (handle_unknown=ignore). Los centros no se actualizan: si cambia la población, conviene reajustar.

## Resultado del agrupamiento

- Grupos: **3** · tiempo de ajuste: 0.305 s · pico de memoria (Python/NumPy): 2.2 MB.

## Métricas internas

Espacio de evaluación: **matriz_preparada_euclidean** — matriz preparada del algoritmo (escalado standard, categóricas onehot) con distancia euclidean.
Observaciones evaluadas: 5032 de 5032.

| Métrica | Valor | Estado | Cómo leerla |
|---|--:|---|---|
| Silhouette | 0.2655 | calculada | mayor es mejor. |
| Davies-Bouldin | 1.388 | calculada | menor es mejor. |
| Calinski-Harabasz | 1486 | calculada | mayor es mejor. |
| inercia | 1.933e+04 | calculada | menor es mejor. no comparable entre algoritmos ni entre distintos k |

Ninguna métrica interna decide por sí sola cuál es el modelo adecuado. Los valores solo son comparables entre agrupamientos evaluados en el mismo espacio y con el mismo número de grupos.

# Perfil de los grupos — K-means

Observaciones agrupadas: **5032**.

| Grupo | Observaciones | % del total |
|---|---:|---:|
| 0 | 1721 | 34.2% |
| 1 | 484 | 9.6% |
| 2 | 2827 | 56.2% |

## Variables que más diferencian a los grupos

| # | Variable | Tipo | Medida | Valor | Usada por el algoritmo |
|--:|---|---|---|--:|:-:|
| 1 | q039_megas_consume_promedio_cantidad | numérica | eta_cuadrado | 0.752 | sí |
| 2 | q043_promedio_dias_semana_utiliza_internet | numérica | eta_cuadrado | 0.614 | sí |
| 3 | q102_promedio_dias_semana_utiliza_redes | numérica | eta_cuadrado | 0.579 | sí |
| 4 | q099_utiliza_redes_sociales_internet | categórica | v_cramer | 0.309 | sí |
| 5 | q038_paga_mes_promedio_servicio_internet | numérica | eta_cuadrado | 0.263 | sí |

η² (numéricas): fracción de la varianza explicada por el grupo. V de Cramér (categóricas): asociación entre categoría y grupo. 0 = sin diferencia, 1 = diferencia total.

## Descripción de cada grupo

### Grupo 0 (1721 observaciones, 34.2%)

- **q039_megas_consume_promedio_cantidad**: media 88.335 (mediana 55, rango 20–1,200.0) frente a 211.777 en general, z=-0.27.
- **q043_promedio_dias_semana_utiliza_internet**: media 2.886 (mediana 3, rango 1–7) frente a 5.117 en general, z=-1.08.
- **q102_promedio_dias_semana_utiliza_redes**: media 2.482 (mediana 2, rango 0–7) frente a 4.857 en general, z=-1.04.
- **q099_utiliza_redes_sociales_internet**: categoría modal «Si» (84% del grupo vs 94% en general, lift 0.90). Distribución: Si 84%, No 16%.
- **q038_paga_mes_promedio_servicio_internet**: media 58.399 (mediana 60, rango 2–201) frente a 72.816 en general, z=-0.34.

### Grupo 1 (484 observaciones, 9.6%)

- **q039_megas_consume_promedio_cantidad**: media 1,423.1 (mediana 1,200.0, rango 30–5,000.0) frente a 211.777 en general, z=+2.66.
- **q043_promedio_dias_semana_utiliza_internet**: media 5.628 (mediana 7, rango 1–7) frente a 5.117 en general, z=+0.25.
- **q102_promedio_dias_semana_utiliza_redes**: media 5.271 (mediana 6, rango 0–7) frente a 4.857 en general, z=+0.18.
- **q099_utiliza_redes_sociales_internet**: categoría modal «Si» (96% del grupo vs 94% en general, lift 1.02). Distribución: Si 96%, No 4%.
- **q038_paga_mes_promedio_servicio_internet**: media 138.13 (mediana 140, rango 40–350) frente a 72.816 en general, z=+1.52.

### Grupo 2 (2827 observaciones, 56.2%)

- **q039_megas_consume_promedio_cantidad**: media 79.546 (mediana 55, rango 20–1,000.0) frente a 211.777 en general, z=-0.29.
- **q043_promedio_dias_semana_utiliza_internet**: media 6.387 (mediana 7, rango 2–7) frente a 5.117 en general, z=+0.61.
- **q102_promedio_dias_semana_utiliza_redes**: media 6.232 (mediana 7, rango 1–7) frente a 4.857 en general, z=+0.60.
- **q099_utiliza_redes_sociales_internet**: categoría modal «Si» (100% del grupo vs 94% en general, lift 1.06). Distribución: Si 100%.
- **q038_paga_mes_promedio_servicio_internet**: media 70.411 (mediana 60, rango 2–215) frente a 72.816 en general, z=-0.06.

## Cómo leer este informe

- Las diferencias describen a los grupos; **no demuestran causas**.
- No se asignan nombres de negocio: ponerlos es una decisión tuya, con conocimiento del tema.
- También se perfilan variables que el algoritmo no usó (columna «Usada por el algoritmo»): sirven para describir los grupos, no influyeron en su formación.
- η² y V de Cramér no son comparables entre sí de forma estricta (escalas distintas); el orden mezcla ambas solo como guía. Son medidas descriptivas, no pruebas de significancia.
