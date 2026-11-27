# Guía de los algoritmos de clustering (Fase 3)

Esta guía explica, con lenguaje sencillo, qué hace cada algoritmo de agrupamiento (*clustering*) de la plantilla,
qué datos necesita, cómo se prepara, qué parámetros tiene, qué resultados entrega y cómo leerlos.

> **Qué es clustering.** Es aprendizaje **no supervisado**: no hay una columna "respuesta correcta". El algoritmo
> busca grupos de observaciones parecidas entre sí. Que un algoritmo devuelva grupos **no prueba** que esos grupos
> existan en la realidad: siempre hay que interpretarlos con conocimiento del tema.

## 0. Cómo usar esta guía

1. Mira la **tabla de decisión** (sección 1) para elegir candidatos.
2. Lee la ficha del algoritmo (sección 3): qué hace, cuándo falla, qué parámetros mover.
3. Ejecuta `python main.py` y abre, dentro de `reports/ejecucion_*/`:
   `clustering/<algoritmo>/informe.md` (parámetros, métricas y perfil de los grupos) y `visualizations/clustering/`.
4. Si ejecutaste varios algoritmos, lee `comparison/informe_comparacion.md` **y sus avisos**.

## 1. Tabla de decisión rápida

| Algoritmo | Tipo de datos | ¿Hay que decir cuántos grupos? | ¿Detecta ruido? | ¿Asigna datos nuevos (`predict`)? | Forma de grupos que encuentra |
|---|---|---|---|---|---|
| K-means | numéricos (y categóricas con One-Hot) | sí (`n_clusters`) | no | **sí** | esféricos, tamaño parecido |
| K-Prototypes | mixtos (numéricos + categóricos) | sí | no | **sí** | esféricos en el espacio mixto |
| K-Modes | solo categóricos | sí | no | **sí** | por coincidencia de categorías |
| Jerárquico | numéricos o mixtos (con Gower) | sí o por umbral de distancia | no | **no** (solo `fit_predict`) | depende del `linkage` |
| DBSCAN | numéricos (y categóricas con One-Hot) | **no** (usa `eps`) | **sí** (etiqueta −1) | **no** | cualquier forma, densidad uniforme |
| HDBSCAN | numéricos (y categóricas con One-Hot) | **no** | **sí** | **no** | cualquier forma, densidades distintas |
| GMM | solo numéricos | sí (`n_components`) | no | **sí** (y probabilidades) | elipses |
| BIRCH | solo numéricos | sí (opcional) | no | **sí** | esféricos; para datos grandes |

"`predict`" = asignar un grupo a observaciones **nuevas** sin volver a ajustar. La plantilla **no inventa**
métodos `predict` donde la biblioteca no los ofrece: en esos casos se vuelve a ejecutar el algoritmo.

## 2. Qué hace la plantilla alrededor de cada algoritmo

Para cada algoritmo habilitado (`enabled: true`) y compatible:

1. **Prepara** los datos en memoria según su perfil (Fase 2). El `dataset_limpio.csv` nunca se modifica.
2. **Valida los valores de sus parámetros** antes de ajustar (rangos, tipos y combinaciones). Un valor inválido
   bloquea **solo a ese algoritmo**, con un mensaje que dice qué clave del YAML corregir.
3. **Ajusta** el algoritmo midiendo el tiempo (y, si `comparison.measure_memory: true`, el pico de memoria
   de Python/NumPy; no incluye memoria de bibliotecas nativas).
4. **Evalúa** con métricas internas, en el **espacio propio** del algoritmo (sección 4).
5. **Interpreta** los grupos con los valores **originales** (no escalados) del dataset limpio (sección 5).
6. **Dibuja** gráficos (sección 6) y **guarda** resultados por fila con identificadores.
7. **Guarda el modelo** con Joblib solo si el algoritmo es reutilizable con datos nuevos.

Archivos que se escriben (dentro de `reports/ejecucion_AAAAMMDD_HHMMSS/`; nada se sobrescribe):

| Ruta | Contenido |
|---|---|
| `clustering/clustering_summary.csv` | una fila por algoritmo: estado, grupos, % de ruido, tiempos, métricas, motivo si no corrió |
| `clustering/clustering_capabilities.csv` | `predict` / `transform` / solo `fit_predict` / reutilizable |
| `clustering/<alg>/labels.csv` | `row_index` + columnas identificadoras + `cluster` (**la correspondencia es por id, no por orden**) |
| `clustering/<alg>/informe.md` | parámetros (y su origen), capacidades, métricas, avisos, perfil de grupos |
| `clustering/<alg>/profile_*.csv` | tamaños, estadísticos numéricos, frecuencias categóricas, variables diferenciadoras |
| `clustering/<alg>/params_used.json` | parámetros efectivos, valores por defecto de la biblioteca, parámetros fijados por la plantilla |
| `metrics/clustering_metrics.csv` | todas las métricas en formato largo, con estado, motivo, espacio y política de ruido |
| `comparison/` | resumen, métricas lado a lado, matrices ARI/NMI, `informe_comparacion.md` |
| `enriched_dataset/clustering_labels.csv` | ids + una columna `cluster_<alg>` por algoritmo |
| `visualizations/clustering/`, `visualizations/comparison/` | gráficos (`png`, `svg` o `pdf` según el YAML) |
| `models/<ejecución>/clustering_<alg>.joblib` | modelo + preparador (solo algoritmos reutilizables) |

## 3. Fichas de algoritmos

En todas las fichas, "perfil de preparación" indica cómo se transforman los datos **internamente** para ese
algoritmo (se puede cambiar en `preparation.algorithms.<alg>` de `settings.yaml`).

---

### 3.1 K-means

**Idea.** Elige *k* centros, asigna cada observación al centro más cercano y mueve los centros a la media de sus
puntos, repitiendo hasta que no cambian.

**Matemática.** Minimiza la **inercia**: Σᵢ ‖xᵢ − μ꜀₍ᵢ₎‖² (suma de distancias euclídeas al cuadrado al centro del
grupo). Alterna asignación y recálculo de medias; converge a un mínimo **local**, por eso se repite `n_init` veces
con centros iniciales distintos y se queda con la mejor inercia.

**Cuándo usarlo.** Grupos más o menos esféricos y de tamaño parecido; es rápido y es la referencia habitual.
**Límites.** Hay que indicar *k*; no detecta formas alargadas ni ruido; es sensible a atípicos (la media se arrastra)
y a la escala de las variables.

**Datos y preparación.** Perfil: matriz; numéricas con escalado `standard`; categóricas con One-Hot; ordinales como
posición (0, 1, 2…, supone escalones iguales). Admite matrices dispersas.

**Parámetros (YAML `clustering.kmeans.params`).** `n_clusters` (entero ≥ 1 y menor que el nº de filas), `init`
(`k-means++` o `random`), `n_init`, `max_iter`, `random_state` (`null` = semilla de la ejecución).

**Salidas.** Etiquetas 0…k−1, inercia, nº de iteraciones. **Evaluación:** Silhouette, Davies-Bouldin,
Calinski-Harabasz (espacio euclídeo de la matriz preparada) e inercia. **Gráficos:** tamaños, dispersión 2D con
centros (★), variables por grupo. **Datos nuevos:** `predict` y `transform` disponibles; modelo guardado.

---

### 3.2 K-Prototypes (biblioteca opcional `kmodes`)

**Idea.** K-means para datos **mixtos**: usa medias para las numéricas y **modas** (categoría más frecuente) para
las categóricas, en el mismo agrupamiento, sin convertir las categorías en números.

**Matemática.** Minimiza Σ [ Σⱼ (xᵢⱼ − pⱼ)² + γ · nº de categorías distintas del prototipo ]. El parámetro **γ
(gamma)** equilibra cuánto pesan las categóricas frente a las numéricas.

**gamma.** Si `gamma: null`, la plantilla lo estima como 0.5 × la media de las desviaciones estándar de las numéricas
escaladas (es el mismo valor de la Fase 2) y lo registra como "fijado por la plantilla". Un γ alto hace que las
categóricas dominen; uno bajo, que mande lo numérico.

**Cuándo usarlo.** Variables numéricas y categóricas juntas. **Límites.** Hay que indicar *k*; γ es una decisión
con impacto fuerte; es más lento que K-means (en el ejemplo, ~2 s con 300 filas y `n_init: 10`).

**Inicialización (hallazgo verificado).** `init: Cao` es **determinista**: da el mismo resultado con cualquier semilla
y `n_init`. En `KModes` la propia biblioteca fuerza `n_init=1` con Cao. Cao puede quedar en una solución peor
(en un caso de prueba, coste 140 frente a 41 con `Huang`). Por eso el valor por defecto de la plantilla es `Huang`.

**Preparación.** Representación `mixed`: numéricas escaladas (`standard`); categóricas **sin** codificar. Requiere
matriz densa. **Parámetros.** `n_clusters`, `init` (`Huang`, `Cao`, `random`), `n_init`, `max_iter`, `gamma`,
`random_state`.

**Evaluación.** En el **mismo espacio que el algoritmo**: la disimilitud Σ(dif. numéricas)² + γ·(categorías
distintas) entre pares (comprobado que reproduce el coste de `kmodes` exactamente). Silhouette sobre esa
matriz precomputada; Davies-Bouldin y Calinski-Harabasz **no aplican** (el espacio no es euclídeo). Además, el coste.
**Gráficos.** Dispersión con coordenadas principales (PCoA) de esas distancias. **Datos nuevos:** `predict` sí.

---

### 3.3 K-Modes (biblioteca opcional `kmodes`)

**Idea.** K-means para datos **solo categóricos**: cada grupo se resume con su moda por variable, y la distancia
cuenta cuántas categorías **no coinciden**.

**Matemática.** Minimiza el nº total de desajustes (disimilitud de coincidencia) entre cada observación y la moda
de su grupo.

**Cuándo usarlo.** Datasets 100 % categóricos. **Límites.** Si hay variables numéricas, **no participan** (la
plantilla lo avisa; no las discretiza sola). Con pocas variables o muchas categorías hay empates frecuentes.

**Preparación.** Categorías originales (no One-Hot), ordinales tratadas como categorías (no se inventa un orden
numérico). **Parámetros.** `n_clusters`, `init`, `n_init`, `max_iter`, `random_state`. **Evaluación.** Silhouette
sobre la disimilitud de coincidencia; coste. DB/CH no aplican. **Datos nuevos:** `predict` sí; una categoría no vista
cuenta como distinta de todas las modas.

---

### 3.4 Clustering jerárquico aglomerativo

**Idea.** Empieza con cada observación como su propio grupo y va **uniendo** los dos grupos más parecidos hasta
llegar a uno solo. El resultado es un árbol (**dendrograma**) que se "corta" a la altura deseada.

**Criterios de unión (`linkage`).** `ward` (minimiza el aumento de varianza; exige distancia euclídea),
`complete` (distancia máxima entre grupos), `average` (promedio), `single` (mínima; tiende a "encadenar" grupos).

**Matemática / calidad.** La plantilla calcula la **correlación cofenética**: correlación entre las distancias
originales y la altura del dendrograma en que se unen los pares; cerca de 1 = el árbol resume bien las distancias.
(Verificado en pruebas: mismas particiones que SciPy y misma correlación cofenética.)

**Cuándo usarlo.** Datasets pequeños o medianos, cuando interesa ver la estructura jerárquica.
**Límites.** Memoria y tiempo ≈ O(n²): con muchas filas es costoso; las uniones no se deshacen.
**Corte.** Indica **exactamente uno**: `n_clusters` o `distance_threshold` (la plantilla lo valida).

**Preparación.** Matriz densa; `ward` con One-Hot/escalado estándar; con Gower (`distance: gower`) se usa la matriz
precomputada y `ward` no es compatible. **Datos nuevos:** **no** (solo `fit_predict`); no se guarda modelo.
**Gráficos.** Dendrograma truncado (con la línea de corte), tamaños, dispersión y variables.

---

### 3.5 DBSCAN

**Idea.** Define un grupo como una región **densa**: un punto es *núcleo* si tiene al menos `min_samples` vecinos a
distancia ≤ `eps`; los grupos crecen uniendo núcleos cercanos. Lo que queda aislado es **ruido (−1)**.

**Cuándo usarlo.** Formas arbitrarias y presencia de ruido; no hay que indicar el nº de grupos.
**Límites.** `eps` es **muy** sensible y depende de la escala; no maneja bien densidades distintas entre grupos; la
distancia pierde sentido en muchas dimensiones.

**Cómo elegir `eps`.** Mira `visualizations/clustering/dbscan_k_distancia.png`: es la distancia de cada punto a su
k-ésimo vecino, ordenada. El "codo" sugiere el `eps`. En el dataset de ejemplo, `eps: 0.5` marcó **100 % de ruido**
y por eso el YAML de ejemplo usa `eps: 1.5`. Con tus datos hay que volver a mirarlo.

**Ruido en las métricas.** El ruido **no es un grupo**. Por defecto (`evaluation.clustering.exclude_noise: true`) las
métricas se calculan **sin** el ruido y queda escrito qué se hizo (`noise_policy`). Se avisa si el ruido supera
`max_noise_pct_warning`. Si todo es ruido, las métricas salen "no_calculada" con el motivo.

**Parámetros.** `eps`, `min_samples`, `metric`. **Datos nuevos:** **no** (solo `fit_predict`).

---

### 3.6 HDBSCAN

**Idea.** Versión jerárquica de DBSCAN: prueba **todos los radios** a la vez y conserva los grupos más estables,
así que no necesita `eps` y tolera densidades distintas. También marca ruido (−1).

**Parámetros.** `min_cluster_size` (tamaño mínimo de grupo), `min_samples` (`null` = automático), `metric`.
La plantilla fija `copy=True` (evita un cambio de comportamiento anunciado por scikit-learn) y registra la **fuerza de
pertenencia** de cada observación (`membership_strength`, 0–1).

**Límites.** Con `min_cluster_size` pequeño puede marcar mucho ruido (en el ejemplo, `min_cluster_size: 5` dio 60 %
de ruido). **Datos nuevos:** la implementación de scikit-learn solo ofrece `fit_predict`; no se guarda modelo.
Evaluación, ruido y gráficos: igual que DBSCAN.

---

### 3.7 GMM — Mezcla de gaussianas

**Idea.** Supone que los datos salen de varias distribuciones normales (elipses). Cada observación tiene una
**probabilidad** de pertenecer a cada grupo; la etiqueta es la de mayor probabilidad.

**Matemática.** Ajusta pesos, medias y covarianzas por el algoritmo EM (esperanza-maximización) maximizando la
verosimilitud. **AIC** y **BIC** = ajuste penalizado por el nº de parámetros (menor = mejor; BIC penaliza más).
Solo comparan modelos **GMM sobre los mismos datos**.

**Parámetros.** `n_components`, `covariance_type` (`full`, `tied`, `diag`, `spherical`), `n_init`, `max_iter`,
`random_state`. **Límites.** Solo numéricas (por defecto excluye categóricas, con aviso); con muchas variables y
pocos datos la covarianza `full` se vuelve inestable; exige matriz densa. Se avisa si EM no convergió.
**Salidas extra.** Probabilidades y `max_probability` por observación. **Datos nuevos:** `predict` sí.

---

### 3.8 BIRCH

**Idea.** Resume los datos en un árbol de **subgrupos** compactos en **una sola pasada**; después agrupa esos
subgrupos. Pensado para datasets grandes.

**Parámetros.** `n_clusters` (nº final de grupos; con `null` se dejan los subgrupos, la plantilla lo avisa),
`threshold` (radio máximo de un subgrupo), `branching_factor` (subgrupos por nodo). `compute_labels` debe ser `true`.
**Límites.** Solo numéricas; asume grupos esféricos; el resultado depende del `threshold` y puede depender del orden
de los datos. **Datos nuevos:** `predict` y `transform` sí; puede seguir aprendiendo (`partial_fit`).

---

## 4. Métricas de evaluación

Son métricas **internas**: usan los datos y las etiquetas, no una "respuesta correcta".

| Métrica | Rango | Mejor | Qué mide | Límites |
|---|---|---|---|---|
| Silhouette | [−1, 1] | mayor | cohesión interna vs. separación del grupo vecino | favorece grupos compactos; costosa (n×n); poco fiable con formas alargadas |
| Davies-Bouldin | [0, ∞) | menor | parecido medio de cada grupo con su vecino más cercano | solo espacio euclídeo; supone grupos convexos |
| Calinski-Harabasz | [0, ∞) | mayor | dispersión entre grupos / dentro de grupos | crece con *k*; solo espacio euclídeo |
| Inercia / coste | [0, ∞) | menor | lo que el propio algoritmo minimiza | siempre baja al subir *k*; **no comparable entre algoritmos** |
| AIC / BIC (GMM) | — | menor | ajuste penalizado | solo entre GMM sobre los mismos datos |
| Cofenética (jerárquico) | [−1, 1] | mayor | fidelidad del dendrograma | no valida el nº de grupos elegido |

**Reglas que la plantilla cumple**

- **Espacio propio:** cada algoritmo se evalúa en el espacio y la distancia en que trabaja (matriz preparada,
  disimilitud de K-Prototypes/K-Modes, Gower). Cada resultado dice cuál fue.
- **Comprobaciones previas:** Silhouette, DB y CH exigen entre 2 y n−1 grupos. Si no se cumple, la métrica queda
  `no_calculada` con el motivo; nunca se inventa un valor. Si el cálculo falla, se captura y se informa (sin valores
  de tus datos).
- **Silhouette con muestra:** con muchas filas, `evaluation.clustering.silhouette_sample_size` calcula con una muestra
  y queda anotado.
- **Avisos:** grupo con menos del `min_cluster_pct_warning` % de observaciones, mucho ruido, un solo grupo.

## 5. Interpretación de los grupos

Se hace con los **valores originales** del dataset limpio (no los escalados ni codificados):

- **Tamaño** de cada grupo (cantidad y %). El ruido se informa aparte.
- **Numéricas:** media, mediana, mínimo, máximo, desviación estándar y percentiles 5, 25, 75 y 95, por grupo y en
  general, más el valor **z** (cuántas desviaciones estándar se aleja la media del grupo de la general).
- **Categóricas y ordinales:** categoría modal, frecuencias y proporciones, y el **lift** (proporción en el grupo ÷
  proporción general; 2 = el doble de frecuente que en general). Las ordinales se muestran en su orden declarado.
- **Variables que más diferencian:** **η²** (eta cuadrado, 0–1) para numéricas y **V de Cramér** (0–1) para
  categóricas. Son medidas descriptivas. **No se usan valores p**: los grupos se formaron con esos mismos datos, así
  que la prueba sería circular. η² y V de Cramér no son estrictamente comparables entre sí.
- Se perfilan **todas** las variables, también las que el algoritmo no usó (columna "usada por el algoritmo").
- **No se asignan nombres de negocio** ni se afirma causalidad: una diferencia describe, no explica.

## 6. Gráficos

Se generan con matplotlib, con una paleta fija de 8 colores (grupo 0 = azul, 1 = naranja…; del grupo 8 en adelante,
gris oscuro, con aviso; el ruido = "x" gris). Son estáticos (no hay dashboards).

| Gráfico | Qué muestra | Aviso importante |
|---|---|---|
| `*_tamanos` | cantidad y % por grupo | — |
| `*_dispersion` | grupos en 2D (PCA, SVD truncada si la matriz es dispersa, o PCoA con distancias) | la proyección **solo sirve para dibujar**: los grupos se formaron en el espacio completo; se avisa si es una muestra (`max_points_scatter`) |
| `*_variables` | cajas (numéricas) y barras apiladas (categóricas) de las variables más diferenciadoras | `top_n_variables` |
| `hierarchical_dendrograma` | árbol truncado con la línea de corte | hojas agrupadas muestran su tamaño |
| `dbscan_k_distancia` | ayuda para elegir `eps` | es orientativo |
| `comparison/clustering_ari` | concordancia entre algoritmos | solo observaciones no-ruido |

No se dibuja un gráfico de barras comparando métricas entre algoritmos: están en espacios distintos y sería engañoso.

## 7. Comparación entre algoritmos (`comparison/`)

Entrega parámetros, perfiles de preparación, columnas usadas, espacio de evaluación, grupos, % de ruido, tiempo y
memoria, métricas lado a lado y la concordancia entre agrupamientos:

- **ARI (Adjusted Rand Index):** 1 = misma partición; ≈ 0 = nivel del azar. **NMI:** información mutua normalizada.
  Se calculan solo con observaciones que **ninguno** de los dos marcó como ruido (la matriz `clustering_n_common.csv`
  dice cuántas).

**La plantilla no elige un "mejor modelo".** Avisa cuando la comparación no es limpia: espacios de evaluación
distintos, escalado/codificación distintos, columnas usadas distintas, distinto número de grupos o ruido.

### Ejemplo real (dataset sintético incluido, 300 filas, 8 algoritmos)

K-means, K-Prototypes, jerárquico y GMM coinciden (ARI ≈ 0.94–0.99); K-Modes, que solo usa categóricas, casi no
coincide con ellos (ARI ≈ 0.08). Lectura correcta: en ese dataset los grupos los define lo **numérico**; las
categóricas, por sí solas, no los reproducen. No significa que K-Modes "esté mal": mira otra información.

## 8. Cuatro comparaciones que conviene entender

### 8.1 K-means vs K-Prototypes
K-means necesita números: las categorías se vuelven columnas One-Hot (0/1), que se escalan y pesan como las
numéricas sin que nadie lo decida. K-Prototypes trata las categóricas como categorías y **tú controlas** su peso con
γ. K-means es más rápido y más simple; K-Prototypes es más natural con datos mixtos pero depende de γ y es más
lento. Si no hay categóricas, son equivalentes en espíritu: usa K-means.

### 8.2 K-Prototypes vs K-Modes
K-Prototypes usa numéricas **y** categóricas; K-Modes **solo categóricas** (descarta las numéricas, con aviso). Usa
K-Modes cuando **todo** es categórico; K-Prototypes cuando hay mezcla.

### 8.3 DBSCAN vs HDBSCAN
Ambos buscan regiones densas y marcan ruido. DBSCAN usa **un solo** radio `eps` (delicado, igual para todos los
grupos). HDBSCAN prueba todos los radios y se queda con los más estables, tolerando densidades distintas, y su
parámetro principal (`min_cluster_size`) es más fácil de razonar. DBSCAN es más simple de explicar; HDBSCAN suele
ser más cómodo cuando no sabes qué `eps` usar.

### 8.4 Jerárquico vs particional (K-means, GMM…)
Los particionales parten de *k* fijo y optimizan una función; el jerárquico construye **todos los niveles** (puedes
cortar en 2, 3 o 6 grupos mirando el dendrograma) pero no deshace uniones, cuesta O(n²) y no asigna datos nuevos.
Los particionales escalan mejor y permiten `predict`.

## 9. Errores frecuentes al interpretar

- Creer que el *k* "correcto" es el de mejor Silhouette: es una pista, no una respuesta.
- Comparar Silhouette de dos algoritmos en espacios distintos (la plantilla lo avisa).
- Mirar el gráfico 2D como si fuera el espacio real de los grupos.
- Nombrar los grupos ("clientes premium") sin respaldo: la plantilla no lo hace por ti.
- Olvidar que DBSCAN/HDBSCAN descartan ruido: un Silhouette alto con 60 % de ruido describe solo el 40 %.

## 10. Qué queda para fases posteriores

Ayudas para elegir *k* (codo, barrido de *k*), estabilidad con distintas semillas, exportación a Excel/Parquet y la
trazabilidad final se completan en la **Fase 6**. Reducción de dimensionalidad (Fase 4) y detección de anomalías
(Fase 5) aún no se ejecutan.
