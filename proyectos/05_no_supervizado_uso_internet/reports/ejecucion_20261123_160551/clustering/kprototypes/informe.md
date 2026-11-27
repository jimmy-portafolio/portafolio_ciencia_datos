# K-Prototypes — resultados

## Parámetros usados

| Parámetro | Valor | Origen |
|---|---|---|
| gamma | 0.5 | fijado por la plantilla: gamma estimado por la plantilla (0.5 × media de las desviaciones estándar de las numéricas escaladas); es el mismo valor de la Fase 2 |
| init | Huang | settings.yaml |
| max_iter | 100 | settings.yaml |
| n_clusters | 3 | settings.yaml |
| n_init | 10 | settings.yaml |
| random_state | 42 | semilla de la ejecución (run.random_seed) |

Parámetros que NO indicaste y toman el valor por defecto de la biblioteca: cat_dissim=matching_dissim, n_jobs=1, num_dissim=euclidean_dissim, verbose=0.

## Preparación de los datos

- Representación: **mixed**; escalado numérico: **standard**; categóricas: **original**.
- Columnas que formaron los grupos: q038_paga_mes_promedio_servicio_internet, q039_megas_consume_promedio_cantidad, q043_promedio_dias_semana_utiliza_internet, q102_promedio_dias_semana_utiliza_redes, q050_recabar_informacion_requisitos_formularios_tramites, q054_realizar_tramites_completamente_traves_internet, q069_realizado_curso_diplomado_maestria_internet, q077_realizado_compra_traves_internet, q086_vez_vendido_algo_ofertandolo_internet, q095_consulta_movimientos_saldos_cuenta_banco, q096_transferencia_cuentas_bancarias, q097_pagos_servicios_productos_traves_cuenta, q099_utiliza_redes_sociales_internet, q125_utiliza_correo_electronico.

## Datos nuevos (capacidades)

- predict(): **sí** · transform(): **no** · solo fit_predict: **no** · modelo reutilizable guardado: **sí**.
- Los datos nuevos deben pasar por la MISMA preparación guardada (misma escala numérica). Una categoría no vista cuenta como distinta de todos los prototipos. gamma queda fijo.

## Resultado del agrupamiento

- Grupos: **3** · tiempo de ajuste: 120.758 s · pico de memoria (Python/NumPy): 12.4 MB.

## Métricas internas

Espacio de evaluación: **disimilitud_kprototypes** — disimilitud de K-Prototypes (Σ diferencias numéricas² + gamma=0.5 × categóricas distintas): la misma que el algoritmo minimiza.
Observaciones evaluadas: 5032 de 5032.

| Métrica | Valor | Estado | Cómo leerla |
|---|--:|---|---|
| Silhouette | 0.5305 | calculada | mayor es mejor. disimilitud con diferencias al cuadrado (no es una métrica) |
| Davies-Bouldin | — | no_aplica: exige un espacio euclídeo; este algoritmo se evalúa en 'disimilitud_kprototypes' | menor es mejor. |
| Calinski-Harabasz | — | no_aplica: exige un espacio euclídeo; este algoritmo se evalúa en 'disimilitud_kprototypes' | mayor es mejor. |
| coste de K-Prototypes | 1.233e+04 | calculada | menor es mejor. no comparable entre algoritmos ni entre distintos k |

Ninguna métrica interna decide por sí sola cuál es el modelo adecuado. Los valores solo son comparables entre agrupamientos evaluados en el mismo espacio y con el mismo número de grupos.

# Perfil de los grupos — K-Prototypes

Observaciones agrupadas: **5032**.

| Grupo | Observaciones | % del total |
|---|---:|---:|
| 0 | 491 | 9.8% |
| 1 | 1731 | 34.4% |
| 2 | 2810 | 55.8% |

## Variables que más diferencian a los grupos

| # | Variable | Tipo | Medida | Valor | Usada por el algoritmo |
|--:|---|---|---|--:|:-:|
| 1 | q039_megas_consume_promedio_cantidad | numérica | eta_cuadrado | 0.753 | sí |
| 2 | q043_promedio_dias_semana_utiliza_internet | numérica | eta_cuadrado | 0.606 | sí |
| 3 | q102_promedio_dias_semana_utiliza_redes | numérica | eta_cuadrado | 0.585 | sí |
| 4 | q099_utiliza_redes_sociales_internet | categórica | v_cramer | 0.304 | sí |
| 5 | q038_paga_mes_promedio_servicio_internet | numérica | eta_cuadrado | 0.266 | sí |

η² (numéricas): fracción de la varianza explicada por el grupo. V de Cramér (categóricas): asociación entre categoría y grupo. 0 = sin diferencia, 1 = diferencia total.

## Descripción de cada grupo

### Grupo 0 (491 observaciones, 9.8%)

- **q039_megas_consume_promedio_cantidad**: media 1,415.0 (mediana 1,200.0, rango 30–5,000.0) frente a 211.777 en general, z=+2.64.
- **q043_promedio_dias_semana_utiliza_internet**: media 5.599 (mediana 7, rango 1–7) frente a 5.117 en general, z=+0.23.
- **q102_promedio_dias_semana_utiliza_redes**: media 5.202 (mediana 6, rango 0–7) frente a 4.857 en general, z=+0.15.
- **q099_utiliza_redes_sociales_internet**: categoría modal «Si» (95% del grupo vs 94% en general, lift 1.01). Distribución: Si 95%, No 5%.
- **q038_paga_mes_promedio_servicio_internet**: media 138.126 (mediana 140, rango 40–350) frente a 72.816 en general, z=+1.52.

### Grupo 1 (1731 observaciones, 34.4%)

- **q039_megas_consume_promedio_cantidad**: media 85.705 (mediana 55, rango 20–1,200.0) frente a 211.777 en general, z=-0.28.
- **q043_promedio_dias_semana_utiliza_internet**: media 2.913 (mediana 3, rango 1–7) frente a 5.117 en general, z=-1.06.
- **q102_promedio_dias_semana_utiliza_redes**: media 2.485 (mediana 2, rango 0–7) frente a 4.857 en general, z=-1.04.
- **q099_utiliza_redes_sociales_internet**: categoría modal «Si» (85% del grupo vs 94% en general, lift 0.90). Distribución: Si 85%, No 15%.
- **q038_paga_mes_promedio_servicio_internet**: media 58.422 (mediana 60, rango 2–201) frente a 72.816 en general, z=-0.34.

### Grupo 2 (2810 observaciones, 55.8%)

- **q039_megas_consume_promedio_cantidad**: media 79.198 (mediana 55, rango 20–1,000.0) frente a 211.777 en general, z=-0.29.
- **q043_promedio_dias_semana_utiliza_internet**: media 6.39 (mediana 7, rango 2–7) frente a 5.117 en general, z=+0.61.
- **q102_promedio_dias_semana_utiliza_redes**: media 6.258 (mediana 7, rango 2–7) frente a 4.857 en general, z=+0.61.
- **q099_utiliza_redes_sociales_internet**: categoría modal «Si» (100% del grupo vs 94% en general, lift 1.06). Distribución: Si 100%.
- **q038_paga_mes_promedio_servicio_internet**: media 70.271 (mediana 60, rango 2–215) frente a 72.816 en general, z=-0.06.

## Cómo leer este informe

- Las diferencias describen a los grupos; **no demuestran causas**.
- No se asignan nombres de negocio: ponerlos es una decisión tuya, con conocimiento del tema.
- También se perfilan variables que el algoritmo no usó (columna «Usada por el algoritmo»): sirven para describir los grupos, no influyeron en su formación.
- η² y V de Cramér no son comparables entre sí de forma estricta (escalas distintas); el orden mezcla ambas solo como guía. Son medidas descriptivas, no pruebas de significancia.
