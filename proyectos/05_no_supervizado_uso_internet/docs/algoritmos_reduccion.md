# Guía de la reducción de dimensionalidad (Fase 4)

Esta guía explica, con lenguaje sencillo, qué hace cada método de reducción de dimensionalidad de la plantilla,
qué datos necesita, qué parámetros tiene, qué resultados entrega y **cómo leerlos (y cómo no leerlos)**.

> **Qué es reducir dimensionalidad.** Tus datos preparados tienen *p* columnas. Un método de reducción construye
> una representación nueva con solo *k* dimensiones (*k* < *p*) que intenta conservar algo importante de los datos:
> su variación (PCA, SVD), una descomposición en partes (NMF) o sus vecindades (t-SNE, UMAP). Es aprendizaje
> **no supervisado**: no hay una respuesta correcta contra la que comparar. Una representación bonita **no prueba**
> que haya estructura real en los datos.

## 0. Cómo usar esta guía

1. Mira la **tabla de decisión** (sección 1) y elige candidatos según tu objetivo.
2. Lee la ficha del método (sección 3): qué hace, cuándo falla, qué parámetros mover.
3. Ejecuta `python main.py` y abre, dentro de `reports/ejecucion_*/`:
   `dimensionality_reduction/<método>/informe.md` y la carpeta `visualizations/dimensionality_reduction/`.
4. Si ejecutaste varios métodos, lee `comparison/informe_comparacion_reduccion.md` **y sus avisos**.

## 1. Tabla de decisión rápida

| Método | Tipo | Datos | Objetivo típico | ¿Datos nuevos (`transform`)? | ¿Reconstruye (`inverse_transform`)? |
|---|---|---|---|---|---|
| PCA | lineal | numéricos | resumir variables correlacionadas, dibujar | **sí** | sí |
| TruncatedSVD | lineal, **sin centrar** | numéricos y categóricas One-Hot (dispersa) | resumir matrices grandes/dispersas | **sí** | sí |
| NMF | lineal, pesos ≥ 0 | numéricos **no negativos** | descomponer en "partes" aditivas | **sí** (aproximado, ver 3.3) | sí |
| t-SNE | no lineal | numéricos | **solo visualizar** vecindades locales | **no** (solo `fit_transform`) | no |
| UMAP *(opcional)* | no lineal | numéricos | visualizar vecindades; algo de estructura global | sí, **aproximado** | sí, aproximado |

Dos objetivos distintos que **no se mezclan**:

- **Representación reutilizable** (PCA, SVD, NMF, UMAP): guarda un modelo con Joblib y proyecta datos nuevos.
- **Visualización** (t-SNE): dibuja los datos que tienes. Con datos nuevos hay que volver a ejecutar con *todos*
  los datos y el dibujo cambia. La plantilla **no inventa** un `transform` para t-SNE ni lo guarda como modelo.

> **Regla de la plantilla:** una representación reducida **no se usa como entrada de otro modelo** (por ejemplo,
> clustering sobre t-SNE). Eso exige una decisión explícita tuya y su justificación; no ocurre en ninguna etapa.

## 2. Qué hace la plantilla alrededor de cada método

Para cada método habilitado (`enabled: true`) y compatible:

1. **Prepara** los datos en memoria con su perfil (Fase 2). El `dataset_limpio.csv` nunca se modifica.
   PCA, t-SNE, UMAP y NMF usan solo numéricas; TruncatedSVD admite categóricas y ordinales (One-Hot dispersa).
2. **Valida los valores de los parámetros contra la matriz real** (filas, columnas, dispersa o no) antes de ajustar.
   Un valor inválido bloquea **solo a ese método**, con un mensaje que dice qué clave del YAML corregir.
3. **Ajusta** midiendo tiempo y, si `comparison.measure_memory: true`, el pico de memoria de Python/NumPy.
4. **Evalúa** solo con las medidas que **aplican** a ese método (sección 4). Las demás quedan como `no_aplica`
   con su motivo; nunca se inventa un valor.
5. **Interpreta** con los valores originales (sección 5).
6. **Dibuja** (sección 6) y escribe resultados por fila **con identificadores**.
7. **Guarda el modelo** con Joblib solo si el método permite transformar datos nuevos.

Archivos (dentro de `reports/ejecucion_AAAAMMDD_HHMMSS/`; nada se sobrescribe):

| Ruta | Contenido |
|---|---|
| `dimensionality_reduction/dimensionality_reduction_summary.csv` | una fila por método: estado, dimensiones, medidas principales, tiempos, motivo si no corrió |
| `dimensionality_reduction/dimensionality_reduction_capabilities.csv` | `transform` / `inverse_transform` / solo `fit_transform` / reutilizable |
| `dimensionality_reduction/<método>/embedding.csv` | `row_index` + identificadores + `dim_1 … dim_k` (**la correspondencia es por id, no por orden**) |
| `dimensionality_reduction/<método>/informe.md` | parámetros (y su origen), capacidades, cómo leer, métricas, avisos, interpretación |
| `dimensionality_reduction/<método>/explained_variance.csv` | varianza por componente y acumulada (PCA, SVD) |
| `dimensionality_reduction/<método>/loadings.csv`, `variable_share.csv` | pesos por columna preparada y participación por variable original (métodos lineales) |
| `dimensionality_reduction/<método>/dimension_associations.csv` | asociación de cada dimensión con las variables originales |
| `dimensionality_reduction/<método>/neighborhood_curve.csv` | conservación de vecindad frente a k |
| `dimensionality_reduction/<método>/params_used.json` | parámetros efectivos, valores por defecto de la biblioteca, parámetros fijados por la plantilla |
| `metrics/dimensionality_reduction_metrics.csv` | todas las medidas en formato largo, con estado, motivo, espacio, k y muestreo |
| `comparison/` | resumen, medidas lado a lado, curvas, solapamiento de vecindades, `informe_comparacion_reduccion.md` |
| `enriched_dataset/dimensionality_embeddings.csv` | ids + todas las dimensiones de todos los métodos (para unir con otros análisis **por id**) |
| `visualizations/dimensionality_reduction/` y `visualizations/comparison/` | gráficos (sección 6) |
| `models/<ejecución>/dimensionality_<método>.joblib` | modelo reutilizable (PCA, SVD, NMF, UMAP; **no** t-SNE) |

## 3. Fichas de los métodos

### 3.1 PCA — Análisis de Componentes Principales

**Idea.** Encuentra direcciones nuevas (componentes) que recogen la mayor variación posible, ordenadas de más a
menos importante, y representa cada observación con las primeras *k*.

**Matemática, sin miedo.** Se resta la media de cada columna y se descompone la matriz: `X_centrada = U·S·Vᵀ`. Las filas
de `Vᵀ` son los **componentes**; la coordenada de cada observación es `Z = X_centrada·V`; la **varianza explicada** del
componente *i* es `sᵢ²/(n−1)`, y su **proporción** es esa varianza dividida por la suma de todas.

**Por qué importa el escalado.** PCA busca varianza: una variable medida en miles pesaría más que una medida en
unidades. Por eso el perfil estandariza las numéricas (`standard`).

**Parámetros clave.** `n_components` (entero ≥ 1 y ≤ min(filas, columnas); un decimal entre 0 y 1 = *fracción de
varianza que se quiere conservar*; `"mle"` = lo estima), `svd_solver` (`auto` elige uno compatible; con matriz dispersa
solo sirven `auto`, `arpack` y `covariance_eigh`), `whiten` (reescala cada componente a varianza 1: cambia las distancias).

**Datos nuevos.** Sí, con la misma preparación guardada. `inverse_transform` reconstruye en el espacio **preparado**
(escalado), no en unidades originales.

**Cómo NO leerlo.** El signo de un componente es arbitrario. La varianza explicada dice cuánta variación recoge, no
que esa variación sea la importante para tu objetivo. Es lineal: no captura curvas.

### 3.2 TruncatedSVD

**Idea.** Como PCA pero **sin centrar** los datos; por eso funciona con matrices dispersas (por ejemplo, muchas
columnas One-Hot) sin volverlas densas. Si los datos ya tienen media 0 por columna, coincide con PCA (se comprueba en
las pruebas).

**Varianza explicada.** scikit-learn la calcula como la varianza de las coordenadas proyectadas dividida por la suma
de las varianzas de las columnas. Como no se centra, **no es equivalente a la de PCA**: la comparación la avisa.

**Parámetros clave.** `n_components`, `algorithm` (`randomized` por defecto: `n_components` ≤ columnas; `arpack`:
`n_components` < min(filas, columnas)).

### 3.3 NMF — Factorización de Matrices No Negativas

**Idea.** Descompone cada observación como una **suma de partes** con pesos no negativos: `X ≈ W·H`, con `W` y `H` ≥ 0.
Las filas de `H` son las "partes" (componentes) y cada fila de `W` es la representación reducida.

**Requisito.** La matriz preparada debe ser **no negativa**. La plantilla lo comprueba y, si hay negativos, detiene
**solo NMF** con un mensaje claro; **no los corrige en silencio**. Si necesitas escalar, usa
`preparation.algorithms.nmf.numeric_scaling: minmax` (cada variable a [0, 1]). El YAML de ejemplo ya lo hace.

**Sin varianza explicada.** La calidad se mide con el error de reconstrucción. Depende de la inicialización y de la
semilla (el problema no es convexo).

**Datos nuevos.** Sí, pero los datos nuevos también deben ser ≥ 0 tras la preparación (si no, error). *Hallazgo
verificado:* transformar de nuevo los datos de entrenamiento da una representación **muy cercana pero no idéntica**
(diferencias de ~1e-4 en el ejemplo), porque `transform` vuelve a resolver los pesos con los componentes fijos.

### 3.4 t-SNE

**Idea.** Dibuja los datos en 2D (o 3D) de modo que los vecinos del espacio original queden cerca en el dibujo.

**Matemática, sin miedo.** Convierte distancias en probabilidades de ser vecinos usando una gaussiana ajustada para que
cada punto tenga la **perplexity** pedida (algo así como un número efectivo de vecinos). En el dibujo usa una
distribución t de Student y mueve los puntos para minimizar la divergencia de Kullback-Leibler `KL(P‖Q)`; el valor final
se informa.

**Parámetros clave.** `perplexity` (**menor que el número de filas**; típico 5–50), `n_components` (≤ 3 con el método
`barnes_hut` por defecto), `max_iter` (≥ 250), `init` (`pca` = arranque determinista; `random` = la semilla cambia el dibujo).
*Hallazgo verificado:* con `init: pca` cambiar la semilla **no** cambia el dibujo en el ejemplo.

**Cómo NO leerlo.**

- Las **distancias entre grupos lejanos** del dibujo no equivalen a las del espacio original.
- El **tamaño** y la **densidad** de un grupo en el dibujo no significan lo mismo que en los datos.
- Los **ejes** no tienen significado propio.
- No dice cuántos grupos hay: dibuja vecindades, no decide grupos.

**Datos nuevos.** No: solo `fit_transform`. No se guarda como modelo.

### 3.5 UMAP *(opcional: `pip install umap-learn`)*

**Idea.** Construye un grafo de vecinos cercanos y busca una representación de pocas dimensiones que conserve esa
estructura. Suele dibujar la estructura local parecido a t-SNE y conservar algo más la global, pero **no se deben
interpretar las distancias del dibujo como reales**.

**Parámetros clave.** `n_neighbors` (pocos = más local; **menor que el número de filas**), `min_dist` (≥ 0 y ≤ `spread`),
`n_components`, `metric` (`euclidean`, `manhattan`, `cosine`, `chebyshev`).

**Reproducibilidad.** Con `random_state` fijo el resultado se repite (verificado), pero umap-learn desactiva entonces el
paralelismo. Sin semilla cambia en cada ejecución. La primera ejecución puede tardar varios segundos más (compila código).

**Datos nuevos.** `transform` e `inverse_transform` existen pero son **aproximados**: transformar los datos de
entrenamiento no reproduce exactamente la representación original. El modelo guardado conserva internamente los datos
preparados con los que se ajustó, así que trátalo con el mismo cuidado que tus datos.

## 4. Medidas de evaluación

Ninguna sirve para todos los métodos. La plantilla calcula cada una **solo donde tiene sentido**.

| Medida | Rango | Mejor | Qué mide | PCA | SVD | NMF | t-SNE | UMAP |
|---|---|---|---|:-:|:-:|:-:|:-:|:-:|
| Varianza explicada (por componente y acumulada) | [0, 1] | mayor | parte de la variación que recoge | ✓ | ✓ (distinta) | — | — | — |
| Error de reconstrucción: RMSE, relativo y R² | [0,∞) / (−∞,1] | menor / mayor | diferencia entre la matriz preparada y la reconstruida | ✓ | ✓ | ✓ | — | — (aprox.) |
| Trustworthiness | [0, 1] | mayor | ¿los vecinos del dibujo ya eran vecinos? (*falsos vecinos*) | ✓ | ✓ | ✓ | ✓ | ✓ |
| Continuidad | [0, 1] | mayor | ¿los vecinos originales siguen cerca? (*vecinos perdidos*) | ✓ | ✓ | ✓ | ✓ | ✓ |
| Conservación de k vecinos | [0, 1] | mayor | fracción media de los k vecinos que se conservan | ✓ | ✓ | ✓ | ✓ | ✓ |
| Divergencia KL | [0,∞) | menor | lo que t-SNE minimiza | — | — | — | ✓ | — |

Puntos a tener en cuenta:

- **Espacio.** La vecindad "original" se mide en la matriz preparada del propio método (y con su métrica si la tiene).
  En la representación se usa la distancia euclídea.
- **El R² de reconstrucción de PCA es igual a la varianza explicada acumulada** (se verifica en las pruebas).
- **Trustworthiness y continuidad** se calculan con la función de scikit-learn (la continuidad es la misma función con
  los papeles intercambiados; con métricas no euclídeas se usa una implementación propia comprobada contra la de sklearn).
  Exigen `k < n/2`; si no se cumple, la fila queda `no_calculada` con el motivo.
- **Conservación de k vecinos** es más estricta: no mira rangos. Es normal que sea bastante menor que trustworthiness.
- **Muestreo.** Las medidas de vecindad cuestan n×n. Con más de `max_rows_neighborhood` filas (3000 por defecto) se usa
  una muestra con semilla fija y queda registrado (`sampled`, `n_evaluated`).
- **Umbrales de aviso** (`min_cumulative_variance_warning`, `min_trustworthiness_warning`) **no son criterios de
  calidad**: solo avisan.

## 5. Interpretación con valores reales

- **Pesos de los métodos lineales** (PCA, SVD, NMF): `loadings.csv` (por columna preparada) y `variable_share.csv`
  (**participación** de cada variable original). En PCA/SVD cada componente tiene norma 1, así que la participación de una
  variable es la suma de los cuadrados de sus pesos y suma 1 por componente; en NMF es el peso de la variable dividido por la
  suma de los pesos. Una categórica con varias columnas One-Hot se agrupa en su variable original.
- **Asociaciones** (todos los métodos): correlación de Pearson (numéricas) y η² (categóricas y ordinales, que se tratan
  como categorías; no se les inventa una escala). Son **descriptivas**: sin valores p y sin afirmar causa. En t-SNE y UMAP
  los ejes son arbitrarios, así que son solo exploratorias.
- Los informes contienen nombres de variables y categorías agregadas, **nunca filas ni identificadores**.

## 6. Gráficos

| Archivo | Qué muestra |
|---|---|
| `<método>_varianza` | barras por componente + línea acumulada (+ espectro completo de la matriz preparada como diagnóstico en PCA) |
| `<método>_dispersion_2d` | dimensiones 1 y 2 |
| `<método>_pares` y `<método>_dispersion_3d` | pares de dimensiones y vista 3D estática (≥ 3 dimensiones). La vista 3D puede engañar: prefiere los pares |
| `<método>_pesos` | pesos con mayor valor absoluto por componente (azul/naranja = signo) |
| `<método>_vecindad` | trustworthiness, continuidad y conservación de k vecinos frente a k |
| `comparison/dimensionality_embeddings` | representaciones 2D de todos los métodos lado a lado (ejes **no** comparables entre paneles) |
| `comparison/dimensionality_vecindad` | las curvas de vecindad de todos los métodos |
| `comparison/dimensionality_solapamiento` | solapamiento de vecindades entre pares de métodos |

`visualization.color_embedding_by: <columna>` colorea los dibujos con una variable del dataset (categórica con leyenda;
numérica con barra de color). **Solo ayuda a leer**: no interviene en el ajuste. Si la columna no existe se avisa y se
dibuja sin color.

## 7. Comparar métodos (y qué NO hace)

`comparison/informe_comparacion_reduccion.md` pone lado a lado resumen, medidas y el **solapamiento de vecindades**
(fracción de vecinos que dos representaciones comparten; sirve aunque sus ejes no se puedan comparar). Avisa cuando:
hay distinto número de dimensiones, preparaciones o columnas usadas, se mezclan métodos lineales y no lineales, PCA y SVD
(varianza no equivalente), t-SNE (solo `fit_transform`) o UMAP (transform aproximado).

**No elige un "mejor" método.** Las medidas son distintas, no todas existen en todos los métodos y un método de
visualización y una representación reutilizable responden a objetivos distintos.

## 8. Ejemplo real (dataset sintético de 300 filas incluido)

Con la configuración que se entrega (`pca`, `tsne`, `nmf` y `truncated_svd` habilitados; `headline_k: 10`):

| Método | Dim. | Columnas preparadas | Var. explicada | R² reconstr. | Trustworthiness | Continuidad | k vecinos (k=10) | KL |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| PCA | 3 | 5 | 0.932 | 0.932 | 0.988 | 0.993 | 0.688 | — |
| t-SNE | 2 | 5 | — | — | 0.993 | 0.993 | 0.787 | 0.182 |
| NMF | 3 | 5 | — | 0.945 | 0.978 | 0.989 | 0.652 | — |
| TruncatedSVD | 3 | 15 | 0.636 | 0.636 | 0.921 | 0.936 | 0.324 | — |

Cómo se lee, con cuidado:

- **PCA**: 3 componentes recogen el 93,2 % de la varianza (70,4 %, 15,9 % y 6,9 %). El componente 1 reúne
  `antiguedad_meses`, `edad` e `ingreso_mensual` en un sentido y `visitas_mes` en el opuesto; el componente 2 es casi solo
  `satisfaccion` (participación 91,6 %); el componente 3 reparte su peso entre `visitas_mes` e `ingreso_mensual`.
- **Los cuatro métodos conservan bien la vecindad** (trustworthiness ≥ 0,92); TruncatedSVD queda más abajo porque trabaja
  sobre 15 columnas (incluye categóricas One-Hot y no centra), **no** porque sea "peor": ve otra matriz.
- **Los valores no son comparables sin cuidado**: los métodos tienen distinto número de dimensiones y usaron matrices
  distintas (PCA/t-SNE/NMF: 5 columnas numéricas; SVD: 15). El informe de comparación lo avisa.
- Son datos **sintéticos**: sirven para comprobar que la plantilla funciona, no para sacar conclusiones sobre datos reales.

## 9. Errores frecuentes y qué hacer

| Mensaje / situación | Causa | Qué hacer |
|---|---|---|
| `n_components … no puede superar min(filas, columnas)` | pides más dimensiones que columnas preparadas | baja `n_components` en el YAML |
| `perplexity … debe ser menor que el número de filas` (`TSNE_PERPLEXITY_TOO_HIGH`) | muy pocas filas para esa perplexity | baja `perplexity` |
| NMF "exige datos no negativos" | el escalado generó negativos o hay variables negativas | `preparation.algorithms.nmf.numeric_scaling: minmax` o excluye esas columnas |
| `no hay reducción de dimensionalidad` (aviso) | `n_components` ≥ columnas preparadas | usa menos dimensiones |
| "con una matriz dispersa … el solver … no funciona" | PCA con One-Hot dispersa | `svd_solver: auto`/`arpack`, o `preparation.defaults.sparse_output: false` |
| "Falta la biblioteca opcional umap-learn" | UMAP no instalada | `pip install umap-learn` (o déjalo `enabled: false`) |
| ConvergenceWarning de NMF en los avisos | no alcanzó la tolerancia | sube `max_iter` o revisa la escala |

## 10. Qué está verificado y qué no

Verificado con pruebas automáticas (entorno Linux, Python 3.13.18, scikit-learn 1.9.1, umap-learn 0.6.0): ajuste y
fidelidad frente a scikit-learn, igualdad R² = varianza explicada en PCA, SVD = PCA con datos centrados, continuidad frente
a scikit-learn, validación de parámetros contra la biblioteca real, reproducibilidad con semilla, guardado y recarga de
modelos, y la ejecución completa con el dataset de ejemplo.

**No verificado:** Windows, Python 3.14, tu `deteccion_de_tipos.csv` real, ni UMAP en Windows.
