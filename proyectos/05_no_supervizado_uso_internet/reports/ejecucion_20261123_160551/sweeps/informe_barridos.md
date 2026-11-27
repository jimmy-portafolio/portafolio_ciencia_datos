# Barridos de k y de n_components

> **Cómo leerlo.** Cada tabla ajusta el mismo algoritmo, con la misma preparación, semilla y parámetros, variando solo el número de grupos o de componentes. **El informe no elige ningún valor**: las medidas internas se contradicen con frecuencia y la decisión depende de tu objetivo y de cómo interpretes los grupos. Las curvas de un algoritmo no se comparan con las de otro.

## Clustering: número de grupos

### K-means (`n_clusters`)

| valor | estado | Silhouette | Davies-Bouldin | Calinski-Harabasz | Inercia / coste |
|---|---|---|---|---|---|
| 2 | ajustado | 0.2334 | 1.624 | 1432 | 2.394e+04 |
| 3 | ajustado | 0.2655 | 1.388 | 1486 | 1.933e+04 |
| 4 | ajustado | 0.2162 | 1.671 | 1273 | 1.748e+04 |
| 5 | ajustado | 0.2178 | 1.562 | 1123 | 1.624e+04 |
| 6 | ajustado | 0.2034 | 1.586 | 1020 | 1.526e+04 |
| 7 | ajustado | 0.1974 | 1.603 | 945.6 | 1.444e+04 |
| 8 | ajustado | 0.1982 | 1.647 | 886.4 | 1.376e+04 |

Dónde alcanza cada medida su valor más favorable (**descriptivo, no es una recomendación**):

- Silhouette: 3 (0.2655; más alto = grupos más compactos y separados).
- Davies-Bouldin: 3 (1.388; más bajo = grupos más compactos y separados).
- Calinski-Harabasz: 3 (1486; más alto = mayor dispersión entre grupos que dentro de ellos).
- Las medidas coinciden en un mismo valor (3).

- Inercia / coste: siempre baja al subir k: no decide por sí sola; busca un codo.

### K-Prototypes (`n_clusters`)

No se barrió: el ajuste principal tardó 121 s (límite: 30 s, sweeps.max_fit_seconds) y el barrido lo ajustaría muchas veces.

## Reducción de dimensionalidad: número de componentes

### PCA (`n_components`)

| valor | estado | Varianza explicada acumulada | R² de reconstrucción | Error relativo de reconstrucción | Trustworthiness | Continuidad |
|---|---|---|---|---|---|---|
| 1 | ajustado | 0.435 | 0.435 | 0.7517 | 0.8624 | 0.9664 |
| 2 | ajustado | 0.768 | 0.768 | 0.4817 | 0.9647 | 0.9933 |
| 3 | ajustado | 0.9104 | 0.9104 | 0.2993 | 0.9765 | 0.9957 |
| 4 | ajustado | 1 | 1 | 4.899e-16 | 0.9986 | 0.9984 |

Componentes mínimos para alcanzar cada varianza explicada acumulada: 80 % → 3; 90 % → 3; 95 % → 4.

Todas estas medidas tienden a mejorar al añadir componentes, así que **no hay un número «mejor»**: elegir es un compromiso entre una representación más simple y una más fiel. Mira dónde la ganancia al añadir un componente deja de ser relevante para tu objetivo.

- Varianza explicada acumulada: siempre sube al añadir componentes.

### NMF (`n_components`)

| valor | estado | R² de reconstrucción | Error relativo de reconstrucción | Trustworthiness | Continuidad |
|---|---|---|---|---|---|
| 1 | ajustado | 0.7279 | 0.2333 | 0.9109 | 0.9873 |
| 2 | ajustado | 0.891 | 0.1477 | 0.9925 | 0.9933 |
| 3 | ajustado | 0.9746 | 0.07134 | 0.9897 | 0.9919 |
| 4 | ajustado | 0.9908 | 0.04281 | 0.9921 | 0.9916 |

Todas estas medidas tienden a mejorar al añadir componentes, así que **no hay un número «mejor»**: elegir es un compromiso entre una representación más simple y una más fiel. Mira dónde la ganancia al añadir un componente deja de ser relevante para tu objetivo.


### TruncatedSVD (`n_components`)

| valor | estado | Varianza explicada acumulada | R² de reconstrucción | Error relativo de reconstrucción | Trustworthiness | Continuidad |
|---|---|---|---|---|---|---|
| 1 | ajustado | 0.02764 | 0.02587 | 0.6521 | 0.7836 | 0.9309 |
| 2 | ajustado | 0.325 | 0.3238 | 0.5433 | 0.8427 | 0.9455 |
| 3 | ajustado | 0.5442 | 0.5431 | 0.4466 | 0.9044 | 0.9752 |
| 4 | ajustado | 0.6392 | 0.6381 | 0.3974 | 0.9362 | 0.9806 |
| 5 | ajustado | 0.7229 | 0.7223 | 0.3482 | 0.9581 | 0.989 |
| 6 | ajustado | 0.7846 | 0.7842 | 0.3069 | 0.9765 | 0.9925 |
| 7 | ajustado | 0.8437 | 0.8436 | 0.2613 | 0.9805 | 0.9951 |
| 8 | ajustado | 0.8876 | 0.8875 | 0.2216 | 0.9907 | 0.9966 |
| 9 | ajustado | 0.9166 | 0.9166 | 0.1908 | 0.9947 | 0.9981 |
| 10 | ajustado | 0.9361 | 0.9361 | 0.167 | 0.9964 | 0.9986 |

Componentes mínimos para alcanzar cada varianza explicada acumulada: 80 % → 7; 90 % → 9; 95 % → no se alcanza en el rango.

Todas estas medidas tienden a mejorar al añadir componentes, así que **no hay un número «mejor»**: elegir es un compromiso entre una representación más simple y una más fiel. Mira dónde la ganancia al añadir un componente deja de ser relevante para tu objetivo.

- Varianza explicada acumulada: siempre sube al añadir componentes.

## Condiciones

- Misma matriz preparada, misma semilla (`run.random_seed`, salvo `random_state` fijo en el YAML) y demás parámetros del YAML; solo cambia el número barrido.
- Las medidas de cada tabla están en el espacio propio del algoritmo (ver `metrics/` de su familia).
