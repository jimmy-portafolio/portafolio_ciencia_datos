# Comparación de algoritmos de clustering

## Avisos de comparabilidad

- Esta comparación NO elige un mejor modelo: las métricas internas miden aspectos distintos y dependen del espacio, la preparación y el número de grupos.
- Las métricas se calcularon en ESPACIOS DISTINTOS (matriz_preparada_euclidean, disimilitud_kprototypes): sus valores (Silhouette, Davies-Bouldin, Calinski-Harabasz) no son directamente comparables.
- Los algoritmos usaron preparaciones distintas (escalado, codificación o representación): cada uno vio los datos de forma diferente.
- Los algoritmos produjeron distinto número de grupos; Silhouette, Davies-Bouldin y Calinski-Harabasz dependen de ese número.
- Algunos algoritmos marcaron ruido: sus métricas se calcularon con otro conjunto de observaciones (columna observaciones_evaluadas) y el ARI/NMI excluye ese ruido.
- El coste/inercia lo define cada algoritmo; no se compara entre algoritmos.

## Resumen

| algoritmo | grupos | ruido_pct | espacio_evaluacion | escalado_numerico | codificacion_categorica | tiempo_ajuste_s | pico_memoria_mb |
|---|---|---|---|---|---|---|---|
| kmeans | 3 | 0.0 | matriz_preparada_euclidean | standard | onehot | 0.3054 | 2.22 |
| kprototypes | 3 | 0.0 | disimilitud_kprototypes | standard | original | 120.7584 | 12.39 |
| dbscan | 7 | 7.49 | matriz_preparada_euclidean | standard | onehot | 1.7043 | 387.29 |

## Métricas internas (cada fila en su propio espacio)

| algoritmo | silhouette | davies_bouldin | calinski_harabasz | cost | aic | bic | cophenetic_correlation | espacio_evaluacion |
|---|---|---|---|---|---|---|---|---|
| kmeans | 0.2655 | 1.388 | 1486 | 1.933e+04 | — | — | — | matriz_preparada_euclidean |
| kprototypes | 0.5305 | — | — | 1.233e+04 | — | — | — | disimilitud_kprototypes |
| dbscan | 0.02547 | 0.9488 | 29.59 | — | — | — | — | matriz_preparada_euclidean |

«—» = no calculada o no aplica (el motivo está en `metrics/clustering_metrics.csv`).

## Concordancia entre agrupamientos (ARI)

ARI = 1: misma partición; ≈ 0: nivel del azar. Solo observaciones agrupadas por ambos algoritmos.

| | kmeans | kprototypes | dbscan |
|---|---:|---:|---:|
| kmeans | 1.00 | 0.97 | 0.03 |
| kprototypes | 0.97 | 1.00 | 0.03 |
| dbscan | 0.03 | 0.03 | 1.00 |
