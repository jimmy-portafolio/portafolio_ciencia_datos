# Estabilidad frente a la semilla aleatoria

Semillas usadas: 42, 43, 44, 45, 46 (5 repeticiones por algoritmo que usa azar). Cada repetición usa **los mismos datos preparados**; solo cambia la semilla.

> **Cómo leerlo.** La estabilidad dice cuánto se parecen los resultados al cambiar la semilla. **No es calidad**: un resultado muy estable puede ser igualmente poco útil. «Alta» ≥ 0.9, «baja» < 0.7 son solo descripciones de la medida principal media, no criterios de decisión. No se elige ningún «mejor» algoritmo.

## Clustering

Medida principal: **ARI entre repeticiones (1 = misma partición; ≈0 = como al azar)**.

| Algoritmo | Estado | Repeticiones | Medida principal (media) | Peor par | Nivel |
|---|---|---:|---:|---:|---|
| K-means | evaluada | 5 | 1 | 1 | alta |
| K-Prototypes | no_ejecutada | 0 | — | — | no calculable |
| DBSCAN | determinista | 0 | — | — | determinista |

**K-means**

- Todas las repeticiones fueron idénticas: con estos parámetros el algoritmo se comporta de forma determinista (la semilla no cambia el resultado).
- Estabilidad no es calidad: mide solo cuánto cambia el resultado al cambiar la semilla.
- Entre pares de repeticiones: ari media 1 (mín. 1, máx. 1); nmi media 1 (mín. 1, máx. 1); n_compared media 5032 (mín. 5032, máx. 5032).

**K-Prototypes**

- El ajuste principal tardó 121 s (límite de repetición: 30 s, stability.max_fit_seconds): no se repite para no multiplicar el tiempo.

**DBSCAN**

- No tiene parámetro de semilla (random_state): con los mismos datos y parámetros da siempre el mismo resultado, así que no se repite.

## Reducción de dimensionalidad

Medida principal: **solapamiento de los k vecinos (1 = mismas vecindades)**.

| Algoritmo | Estado | Repeticiones | Medida principal (media) | Peor par | Nivel |
|---|---|---:|---:|---:|---|
| PCA | evaluada | 5 | 1 | 1 | alta |
| t-SNE | no_ejecutada | 0 | — | — | no calculable |
| NMF | evaluada | 5 | 0.9936 | 0.9923 | alta |
| TruncatedSVD | evaluada | 5 | 0.9979 | 0.9966 | alta |

**PCA**

- El solapamiento de vecindades usa una muestra de 3000 de 5032 observaciones.
- Todas las repeticiones fueron idénticas: con estos parámetros el algoritmo se comporta de forma determinista (la semilla no cambia el resultado).
- PCA con solver completo es determinista; la semilla solo importa con solvers aleatorizados (`randomized`, `arpack`).
- Estabilidad no es calidad: mide solo cuánto cambia el resultado al cambiar la semilla.
- Entre pares de repeticiones: neighbor_overlap media 1 (mín. 1, máx. 1); procrustes_disparity media 4.672e-30 (mín. 4.672e-30, máx. 4.672e-30).
- Medidas internas que variaron entre repeticiones: trustworthiness de 0.9759 a 0.9769; continuity de 0.9956 a 0.9959; knn_preservation de 0.5765 a 0.5902.

**t-SNE**

- El ajuste principal tardó 79 s (límite de repetición: 30 s, stability.max_fit_seconds): no se repite para no multiplicar el tiempo.

**NMF**

- El solapamiento de vecindades usa una muestra de 3000 de 5032 observaciones.
- Estabilidad no es calidad: mide solo cuánto cambia el resultado al cambiar la semilla.
- Entre pares de repeticiones: neighbor_overlap media 0.9936 (mín. 0.9923, máx. 0.9953); procrustes_disparity media 1.938e-28 (mín. 3.872e-29, máx. 5.522e-28).
- Medidas internas que variaron entre repeticiones: trustworthiness de 0.9897 a 0.9912; continuity de 0.9919 a 0.9925; knn_preservation de 0.6055 a 0.6453.

**TruncatedSVD**

- El solapamiento de vecindades usa una muestra de 3000 de 5032 observaciones.
- Estabilidad no es calidad: mide solo cuánto cambia el resultado al cambiar la semilla.
- Entre pares de repeticiones: neighbor_overlap media 0.9979 (mín. 0.9966, máx. 0.9994); procrustes_disparity media 7.899e-17 (mín. 6.298e-18, máx. 2.138e-16).
- Medidas internas que variaron entre repeticiones: trustworthiness de 0.9034 a 0.9057; continuity de 0.9752 a 0.9762; knn_preservation de 0.2696 a 0.2926.

## Detección de anomalías

Medida principal: **Jaccard de las filas marcadas (1 = mismo conjunto)**.

| Algoritmo | Estado | Repeticiones | Medida principal (media) | Peor par | Nivel |
|---|---|---:|---:|---:|---|
| Isolation Forest | evaluada | 5 | 0.8065 | 0.7622 | moderada |
| Local Outlier Factor (LOF) | determinista | 0 | — | — | determinista |
| One-Class SVM | determinista | 0 | — | — | determinista |
| Elliptic Envelope | evaluada | 5 | 0.9874 | 0.9688 | alta |

**Isolation Forest**

- Que una fila se marque siempre no prueba que sea una anomalía real: solo que el detector la marca con independencia de la semilla.
- Estabilidad no es calidad: mide solo cuánto cambia el resultado al cambiar la semilla.
- Entre pares de repeticiones: jaccard_flagged media 0.8065 (mín. 0.7622, máx. 0.8736); spearman_scores media 0.9847 (mín. 0.973, máx. 0.992); topk_overlap media 0.695 (mín. 0.6, máx. 0.8).
- Medidas internas que variaron entre repeticiones: threshold de -0.6365 a -0.6324.

**Local Outlier Factor (LOF)**

- No tiene parámetro de semilla (random_state): con los mismos datos y parámetros da siempre el mismo resultado, así que no se repite.

**One-Class SVM**

- No tiene parámetro de semilla (random_state): con los mismos datos y parámetros da siempre el mismo resultado, así que no se repite.

**Elliptic Envelope**

- Que una fila se marque siempre no prueba que sea una anomalía real: solo que el detector la marca con independencia de la semilla.
- Estabilidad no es calidad: mide solo cuánto cambia el resultado al cambiar la semilla.
- Entre pares de repeticiones: jaccard_flagged media 0.9874 (mín. 0.9688, máx. 1); spearman_scores media 0.9986 (mín. 0.9965, máx. 1); topk_overlap media 0.98 (mín. 0.95, máx. 1).
- Medidas internas que variaron entre repeticiones: threshold de -1.757e+05 a -1.74e+05.

## Condiciones de la comparación

- Se repite el ajuste con distintas semillas sobre la **misma matriz preparada** y los **mismos parámetros**; si el YAML fija `random_state`, aquí se sustituye por la semilla de cada repetición.
- No se remuestrean los datos ni se varían los parámetros; esto no mide la robustez frente a otros datos.
- Las medidas se calculan en cada familia con su propia definición y **no son comparables entre familias**.
