# Comparación general

Ejecución: `ejecucion_20261123_160551`.

## Avisos de comparabilidad

- Esta comparación NO elige un mejor modelo, ni dentro de una familia ni entre familias. Las métricas de familias distintas miden cosas distintas (cohesión de grupos, fidelidad de una representación, rareza de una fila) y no se comparan, promedian ni suman entre sí.
- Clustering: se usaron codificaciones de categóricas distintas.
- Reducción de dimensionalidad: se usaron escalados distintos (pca=standard, tsne=standard, nmf=minmax, truncated_svd=standard): sus resultados parten de matrices distintas.
- Detección de anomalías: se usaron escalados distintos (isolation_forest=none, local_outlier_factor=standard, one_class_svm=standard, elliptic_envelope=standard): sus resultados parten de matrices distintas.
- No todos los algoritmos usaron las mismas variables originales (kmeans: 14, kprototypes: 14, dbscan: 14, pca: 4, tsne: 4, nmf: 4, truncated_svd: 14, isolation_forest: 14, local_outlier_factor: 14, one_class_svm: 14, elliptic_envelope: 4 variables): ven datos distintos (consulta `general_variables_used.csv`).
- Estas columnas no las usó ningún algoritmo (identificadores, auxiliares, excluidas o de otro tipo): id_boleta.
- Las matrices preparadas tienen distinto número de columnas según el algoritmo (la codificación One-Hot aumenta columnas): sus distancias no son equivalentes.
- No procesan datos nuevos: DBSCAN, t-SNE, Local Outlier Factor (LOF). Para datos nuevos hay que volver a ejecutarlos y el resultado cambia; la plantilla no inventa un método para ello.
- Hay grupos con menos de 5 filas: sus porcentajes de marcadas son muy inestables.
- La relación entre grupos y anomalías es descriptiva: un grupo con muchas filas marcadas no prueba que sean errores ni fraudes, y un detector distinto puede marcar otras filas.

## Qué se ejecutó

### Clustering

| Algoritmo | Estado | Resultado | Escalado | Categóricas | Cols. preparadas | Variables usadas | Tiempo (s) | Datos nuevos | Modelo guardado |
|---|---|---|---|---|---|---|---|---|---|
| K-means | ajustado | 3 grupos | standard | onehot | 24 | 14 | 0.3054 | sí | sí |
| K-Prototypes | ajustado | 3 grupos | standard | original | 14 | 14 | 120.8 | sí | sí |
| DBSCAN | ajustado | 7 grupos | standard | onehot | 24 | 14 | 1.704 | no | no |

### Reducción de dimensionalidad

| Algoritmo | Estado | Resultado | Escalado | Categóricas | Cols. preparadas | Variables usadas | Tiempo (s) | Datos nuevos | Modelo guardado |
|---|---|---|---|---|---|---|---|---|---|
| PCA | ajustado | 3 dimensiones | standard | onehot | 4 | 4 | 0.0054 | sí | sí |
| t-SNE | ajustado | 2 dimensiones | standard | onehot | 4 | 4 | 78.86 | no | no |
| NMF | ajustado | 3 dimensiones | minmax | onehot | 4 | 4 | 0.1368 | sí | sí |
| TruncatedSVD | ajustado | 3 dimensiones | standard | onehot | 24 | 14 | 0.0265 | sí | sí |

### Detección de anomalías

| Algoritmo | Estado | Resultado | Escalado | Categóricas | Cols. preparadas | Variables usadas | Tiempo (s) | Datos nuevos | Modelo guardado |
|---|---|---|---|---|---|---|---|---|---|
| Isolation Forest | ajustado | 252 marcadas | none | onehot | 24 | 14 | 1.767 | sí | sí |
| Local Outlier Factor (LOF) | ajustado | 1004 marcadas | standard | onehot | 24 | 14 | 1.732 | no | no |
| One-Class SVM | ajustado | 257 marcadas | standard | onehot | 24 | 14 | 0.2991 | sí | sí |
| Elliptic Envelope | ajustado | 252 marcadas | standard | onehot | 4 | 4 | 3.091 | sí | sí |

## Relación entre grupos y anomalías (descriptiva)

Para cada algoritmo de clustering y detector: filas marcadas dentro de cada grupo. Los porcentajes son por grupo (qué parte del grupo se marcó), no la probabilidad de que sea un error.

**K-means × Isolation Forest**

| Grupo | Filas | Marcadas | % del grupo marcado | % de todas las marcadas |
|---|---|---|---|---|
| 0 | 1721 | 48 | 2.789 | 19.05 |
| 1 | 484 | 80 | 16.53 | 31.75 |
| 2 | 2827 | 124 | 4.386 | 49.21 |

**K-means × Local Outlier Factor (LOF)**

| Grupo | Filas | Marcadas | % del grupo marcado | % de todas las marcadas |
|---|---|---|---|---|
| 0 | 1721 | 392 | 22.78 | 39.04 |
| 1 | 484 | 22 | 4.545 | 2.191 |
| 2 | 2827 | 590 | 20.87 | 58.77 |

**K-means × One-Class SVM**

| Grupo | Filas | Marcadas | % del grupo marcado | % de todas las marcadas |
|---|---|---|---|---|
| 0 | 1721 | 70 | 4.067 | 27.24 |
| 1 | 484 | 120 | 24.79 | 46.69 |
| 2 | 2827 | 67 | 2.37 | 26.07 |

**K-means × Elliptic Envelope**

| Grupo | Filas | Marcadas | % del grupo marcado | % de todas las marcadas |
|---|---|---|---|---|
| 0 | 1721 | 1 | 0.058 | 0.397 |
| 1 | 484 | 251 | 51.86 | 99.6 |
| 2 | 2827 | 0 | 0 | 0 |

**K-Prototypes × Isolation Forest**

| Grupo | Filas | Marcadas | % del grupo marcado | % de todas las marcadas |
|---|---|---|---|---|
| 0 | 491 | 75 | 15.28 | 29.76 |
| 1 | 1731 | 54 | 3.12 | 21.43 |
| 2 | 2810 | 123 | 4.377 | 48.81 |

**K-Prototypes × Local Outlier Factor (LOF)**

| Grupo | Filas | Marcadas | % del grupo marcado | % de todas las marcadas |
|---|---|---|---|---|
| 0 | 491 | 23 | 4.684 | 2.291 |
| 1 | 1731 | 393 | 22.7 | 39.14 |
| 2 | 2810 | 588 | 20.93 | 58.57 |

**K-Prototypes × One-Class SVM**

| Grupo | Filas | Marcadas | % del grupo marcado | % de todas las marcadas |
|---|---|---|---|---|
| 0 | 491 | 119 | 24.24 | 46.3 |
| 1 | 1731 | 74 | 4.275 | 28.79 |
| 2 | 2810 | 64 | 2.278 | 24.9 |

**K-Prototypes × Elliptic Envelope**

| Grupo | Filas | Marcadas | % del grupo marcado | % de todas las marcadas |
|---|---|---|---|---|
| 0 | 491 | 251 | 51.12 | 99.6 |
| 1 | 1731 | 1 | 0.058 | 0.397 |
| 2 | 2810 | 0 | 0 | 0 |

**DBSCAN × Isolation Forest**

| Grupo | Filas | Marcadas | % del grupo marcado | % de todas las marcadas |
|---|---|---|---|---|
| ruido (-1) | 377 | 165 | 43.77 | 65.48 |
| 0 | 4602 | 87 | 1.89 | 34.52 |
| 1 | 23 | 0 | 0 | 0 |
| 2 | 10 | 0 | 0 | 0 |
| 3 | 7 | 0 | 0 | 0 |
| 4 | 4 | 0 | 0 | 0 |
| 5 | 4 | 0 | 0 | 0 |
| 6 | 5 | 0 | 0 | 0 |

**DBSCAN × Local Outlier Factor (LOF)**

| Grupo | Filas | Marcadas | % del grupo marcado | % de todas las marcadas |
|---|---|---|---|---|
| ruido (-1) | 377 | 73 | 19.36 | 7.271 |
| 0 | 4602 | 930 | 20.21 | 92.63 |
| 1 | 23 | 0 | 0 | 0 |
| 2 | 10 | 0 | 0 | 0 |
| 3 | 7 | 1 | 14.29 | 0.1 |
| 4 | 4 | 0 | 0 | 0 |
| 5 | 4 | 0 | 0 | 0 |
| 6 | 5 | 0 | 0 | 0 |

**DBSCAN × One-Class SVM**

| Grupo | Filas | Marcadas | % del grupo marcado | % de todas las marcadas |
|---|---|---|---|---|
| ruido (-1) | 377 | 156 | 41.38 | 60.7 |
| 0 | 4602 | 89 | 1.934 | 34.63 |
| 1 | 23 | 0 | 0 | 0 |
| 2 | 10 | 6 | 60 | 2.335 |
| 3 | 7 | 1 | 14.29 | 0.389 |
| 4 | 4 | 2 | 50 | 0.778 |
| 5 | 4 | 0 | 0 | 0 |
| 6 | 5 | 3 | 60 | 1.167 |

**DBSCAN × Elliptic Envelope**

| Grupo | Filas | Marcadas | % del grupo marcado | % de todas las marcadas |
|---|---|---|---|---|
| ruido (-1) | 377 | 100 | 26.52 | 39.68 |
| 0 | 4602 | 129 | 2.803 | 51.19 |
| 1 | 23 | 5 | 21.74 | 1.984 |
| 2 | 10 | 10 | 100 | 3.968 |
| 3 | 7 | 3 | 42.86 | 1.19 |
| 4 | 4 | 0 | 0 | 0 |
| 5 | 4 | 0 | 0 | 0 |
| 6 | 5 | 5 | 100 | 1.984 |

**Ruido de clustering frente a filas marcadas**

| Clustering | Detector | Ruido | Marcadas | En ambos | Jaccard |
|---|---|---|---|---|---|
| dbscan | isolation_forest | 377 | 252 | 165 | 0.3556 |
| dbscan | local_outlier_factor | 377 | 1004 | 73 | 0.0558 |
| dbscan | one_class_svm | 377 | 257 | 156 | 0.3264 |
| dbscan | elliptic_envelope | 377 | 252 | 100 | 0.189 |

El ruido de DBSCAN/HDBSCAN (puntos sin vecindad densa) y una anomalía (fila rara según un detector) son ideas parecidas pero NO equivalentes.

## Estabilidad frente a la semilla (resumen)

| Algoritmo | Familia | Estado | Medida principal media | Nivel |
|---|---|---|---:|---|
| K-means | Clustering | evaluada | 1 | alta |
| K-Prototypes | Clustering | no_ejecutada | — | no calculable |
| DBSCAN | Clustering | determinista | — | determinista |
| PCA | Reducción de dimensionalidad | evaluada | 1 | alta |
| t-SNE | Reducción de dimensionalidad | no_ejecutada | — | no calculable |
| NMF | Reducción de dimensionalidad | evaluada | 0.9936 | alta |
| TruncatedSVD | Reducción de dimensionalidad | evaluada | 0.9979 | alta |
| Isolation Forest | Detección de anomalías | evaluada | 0.8065 | moderada |
| Local Outlier Factor (LOF) | Detección de anomalías | determinista | — | determinista |
| One-Class SVM | Detección de anomalías | determinista | — | determinista |
| Elliptic Envelope | Detección de anomalías | evaluada | 0.9874 | alta |

Detalle en `stability/informe_estabilidad.md`. Estabilidad no es calidad.

## Barridos de k y n_components

Se barrió: K-means (n_clusters), PCA (n_components), NMF (n_components), TruncatedSVD (n_components). Detalle en `sweeps/informe_barridos.md`; los barridos no eligen ningún valor.

## Dónde está cada comparación

- Dentro de cada familia: `comparison/informe_comparacion.md` (clustering), `comparison/informe_comparacion_reduccion.md` (reducción), `comparison/informe_comparacion_anomalias.md` (anomalías).
- Resultados fila por fila de todas las familias en un solo archivo: `export/dataset_enriquecido.csv` (con `export/column_dictionary.csv` para saber de dónde sale cada columna).
