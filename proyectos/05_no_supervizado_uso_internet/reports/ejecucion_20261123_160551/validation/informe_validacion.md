# Informe de validación de la entrada

## Resumen de la entrada

- **filas**: 5032
- **columnas**: 15
- **columnas_identificadoras**: 1
- **columnas_numericas**: 4
- **columnas_categoricas**: 10
- **columnas_ordinales**: 0
- **columnas_fecha_excluidas**: 0
- **columnas_excluidas**: 0
- **columnas_auxiliares**: 0
- **columnas_sin_resolver**: 0
- **columnas_para_modelar**: 14
- **columnas_estimadas_si_onehot**: 24
- **memoria_densa_estimada_gb**: 0.0009

## Resultado

- Errores: **0**
- Advertencias: **5**
- Informaciones: **0**

## Estado de los algoritmos habilitados

| Algoritmo | Estado | Motivo |
|---|---|---|
| kmeans | compatible | Los datos cumplen los requisitos mínimos. |
| kprototypes | compatible | Los datos cumplen los requisitos mínimos. |
| dbscan | compatible | Los datos cumplen los requisitos mínimos. |
| pca | compatible | Los datos cumplen los requisitos mínimos. |
| tsne | compatible | Los datos cumplen los requisitos mínimos. |
| nmf | compatible | Los datos cumplen los requisitos mínimos. |
| truncated_svd | compatible | Los datos cumplen los requisitos mínimos. |
| isolation_forest | compatible | Los datos cumplen los requisitos mínimos. |
| local_outlier_factor | compatible | Los datos cumplen los requisitos mínimos. |
| one_class_svm | compatible | Los datos cumplen los requisitos mínimos. |
| elliptic_envelope | compatible | Los datos cumplen los requisitos mínimos. |

## Advertencias

- **[ONEHOT_MAY_DOMINATE_DISTANCES]** (algoritmo `kmeans`): Hay 10 columna(s) categórica(s)/ordinal(es) frente a 4 numérica(s): One-Hot puede generar muchas dimensiones y distorsionar las distancias de K-means.
  - Qué hacer: Considera K-Prototypes para datos mixtos.
- **[CATEGORICAL_NOT_NATIVE]** (algoritmo `pca`): PCA está pensado para variables numéricas; hay 10 columna(s) categórica(s)/ordinal(es). Su perfil de preparación las EXCLUYE por defecto; puedes incluirlas en preparation.algorithms, pero los resultados deben interpretarse con cautela.
  - Qué hacer: Revisa si el algoritmo es adecuado para tu dataset mixto.
- **[CATEGORICAL_NOT_NATIVE]** (algoritmo `tsne`): t-SNE está pensado para variables numéricas; hay 10 columna(s) categórica(s)/ordinal(es). Su perfil de preparación las EXCLUYE por defecto; puedes incluirlas en preparation.algorithms, pero los resultados deben interpretarse con cautela.
  - Qué hacer: Revisa si el algoritmo es adecuado para tu dataset mixto.
- **[CATEGORICAL_NOT_NATIVE]** (algoritmo `nmf`): NMF está pensado para variables numéricas; hay 10 columna(s) categórica(s)/ordinal(es). Su perfil de preparación las EXCLUYE por defecto; puedes incluirlas en preparation.algorithms, pero los resultados deben interpretarse con cautela.
  - Qué hacer: Revisa si el algoritmo es adecuado para tu dataset mixto.
- **[CATEGORICAL_NOT_NATIVE]** (algoritmo `elliptic_envelope`): Elliptic Envelope está pensado para variables numéricas; hay 10 columna(s) categórica(s)/ordinal(es). Su perfil de preparación las EXCLUYE por defecto; puedes incluirlas en preparation.algorithms, pero los resultados deben interpretarse con cautela.
  - Qué hacer: Revisa si el algoritmo es adecuado para tu dataset mixto.
