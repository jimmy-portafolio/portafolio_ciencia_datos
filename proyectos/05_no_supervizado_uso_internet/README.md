# unsupervised_ml_template

Plantilla modular y reutilizable de **Machine Learning No Supervisado** (clustering, reducción de dimensionalidad y detección de anomalías) para datos estructurados, pensada para recibir el `dataset_limpio.csv` que genera `preproc_template`.

> **Estado: Fase 6 de 6 — plantilla completa (integración y cierre).**
> La plantilla lee tu dataset limpio, decide el rol de cada columna, valida que sea apto para modelar, **prepara los datos en memoria** según lo que necesita cada algoritmo y **ejecuta los algoritmos que habilites**: de **clustering** (K-means, K-Prototypes, K-Modes, jerárquico, DBSCAN, HDBSCAN, GMM y BIRCH) , de **reducción de dimensionalidad** (PCA, t-SNE, UMAP, NMF y TruncatedSVD) y de **detección de anomalías** (Isolation Forest, LOF, One-Class SVM y Elliptic Envelope). Evalúa, describe los resultados con los valores reales, dibuja gráficos, compara y guarda los modelos reutilizables. Además mide la **estabilidad** frente a la semilla, hace **barridos descriptivos** de k y de componentes, une todo en un **dataset enriquecido único**, hace una **comparación general entre familias** (sin elegir nunca un «mejor» modelo), **exporta** a CSV, Excel y Parquet y deja un **manifiesto de trazabilidad** con hashes. **Nunca elimina** las observaciones marcadas: solo las marca y las puntúa.

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Arquitectura, `settings.yaml`, carga, roles de columnas, validación, pruebas | Entregada |
| 2 | Preparación interna (codificación y escalado por algoritmo, pipelines, K-Prototypes) | Entregada |
| 3 | Clustering (8 algoritmos, métricas, perfiles, gráficos, comparación, modelos guardados) | Entregada |
| 4 | Reducción de dimensionalidad (5 métodos, medidas de vecindad y reconstrucción, pesos, gráficos, comparación) | Entregada |
| 5 | Detección de anomalías (4 detectores, puntuaciones, umbrales, evaluación, interpretación, gráficos, comparación, modelos guardados) | Entregada |
| 6 | Estabilidad, barridos de k y n_components, dataset enriquecido único, comparación general, exportación (CSV/Excel/Parquet), trazabilidad, documentación final | **Entregada (esta versión, la última)** |

---

## 1. La idea en 2 minutos

Trabajas con **dos plantillas** que se pasan el testigo:

```
 datos crudos ──► preproc_template ──► dataset_limpio.csv ──► unsupervised_ml_template ──► resultados
                  (limpia)             (escala y categorías     (valida, prepara EN MEMORIA
                                        ORIGINALES)              y modela)
```

- `preproc_template` **limpia** (duplicados, nulos, tipos, errores). No codifica ni escala.
- Esta plantilla **recibe el dataset limpio**, y **codifica y escala en memoria** (Fase 2), de forma distinta para cada algoritmo, sin tocar nunca tu archivo; luego agrupa (Fase 3), reduce dimensiones (Fase 4), detecta anomalías (Fase 5) y, al final (Fase 6), mide la estabilidad, compara, exporta y deja la trazabilidad.
- Los resultados siempre se relacionan con los **valores reales** (edad en años, sueldo en Bs., departamento como texto), no con matrices escaladas.

### Lo que esta plantilla NO hace (a propósito)

No limpia, no imputa, no elimina duplicados, no trata atípicos, no corrige tipos, no convierte texto en número, no transforma fechas. Si algo de eso hace falta, **te lo dice y te indica qué corregir en `preproc_template`**. Nunca repara datos en silencio.

---

## 2. Instalación (Windows, PowerShell)

Requisitos: Windows y **Python 3.13** (versión base del proyecto). Python 3.14 solo si todas las dependencias lo soportan: no se ha comprobado.

```powershell
# 1. Entra a la carpeta del proyecto (ajusta la ruta)
cd C:\ruta\a\unsupervised_ml_template

# 2. Crea el entorno virtual
py -3.13 -m venv .venv

# 3. Actívalo
.\.venv\Scripts\Activate.ps1
# Si PowerShell bloquea la activación, ejecuta primero (solo afecta a esta ventana):
#   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# 4. Instala las dependencias esenciales
python -m pip install --upgrade pip
pip install -r requirements.txt

# 5. (Opcional) bibliotecas para K-Prototypes, K-Modes y UMAP
pip install -r requirements-optional.txt
```

Si una biblioteca opcional no se instala, **no pasa nada**: solo se desactivan los algoritmos que la usan y la validación te lo avisa.

---

## 3. Cómo ejecutarla

```powershell
python main.py --config config/settings.yaml
```

Con el dataset sintético incluido (`data/clean/ejemplo_sintetico_clientes.csv`, 300 filas inventadas; **no proviene de `preproc_template`**) verás un resumen en pantalla y se creará:

```
reports/
└── ejecucion_AAAAMMDD_HHMMSS/
    ├── configuracion_usada.yaml      copia exacta del settings.yaml usado
    ├── run_info.json                 hash del archivo, versiones de bibliotecas, columnas usadas...
    ├── run_manifest.json             (Fase 6) ficha técnica: parámetros por algoritmo, modelos y TODOS los archivos con su hash
    ├── validation/
    │   ├── informe_validacion.md     el informe para leer (empieza por aquí)
    │   ├── column_roles.csv          qué rol recibió cada columna y por qué
    │   ├── validation_issues.csv     errores, advertencias e informaciones
    │   └── input_summary.json        resumen numérico y estado de cada algoritmo
    ├── preparation/                  (Fase 2)
    │   ├── preparation_summary.csv   una fila por algoritmo: preparado / bloqueado, columnas, escalado
    │   ├── preparation_profiles.json el perfil de preparación efectivo de cada algoritmo
    │   └── preparation_traces.json   traza detallada: columnas usadas y excluidas (y por qué), avisos
    ├── clustering/                   (Fase 3)
    │   ├── clustering_summary.csv    una fila por algoritmo: estado, grupos, % de ruido, tiempos, métricas
    │   ├── clustering_capabilities.csv   ¿tiene predict? ¿solo fit_predict? ¿modelo guardado?
    │   └── <algoritmo>/              labels.csv (ids + grupo), informe.md, profile_*.csv, params_used.json
    ├── dimensionality_reduction/     (Fase 4)
    │   ├── dimensionality_reduction_summary.csv   una fila por método: estado, dimensiones, medidas, tiempos
    │   ├── dimensionality_reduction_capabilities.csv   ¿transform? ¿solo fit_transform? ¿modelo guardado?
    │   └── <método>/                 embedding.csv (ids + dimensiones), informe.md, loadings.csv, params_used.json...
    ├── anomaly_detection/            (Fase 5)
    │   ├── anomaly_detection_summary.csv   una fila por detector: estado, modo, nº y % marcadas, umbral, puntuación
    │   ├── anomaly_detection_capabilities.csv   ¿puntúa datos nuevos? ¿modelo guardado?
    │   └── <detector>/               scores.csv (ids + puntuación, umbral, rango, marca), top_anomalies.csv, variable_differences.csv, informe.md, params_used.json
    ├── metrics/                      clustering_metrics.csv, dimensionality_reduction_metrics.csv y anomaly_detection_metrics.csv (con estado, motivo y espacio) y stability_metrics.csv
    ├── stability/                    (Fase 6) estabilidad frente a la semilla: stability_summary.csv, informe_estabilidad.md y tablas por algoritmo
    ├── sweeps/                       (Fase 6) barridos de k y n_components: sweeps_summary.csv, informe_barridos.md y una tabla por algoritmo
    ├── comparison/                   ARI/NMI entre algoritmos, vecindades entre métodos, Jaccard/top-k/consenso entre detectores e informes de comparación; (Fase 6) informe_comparacion_general.md + general_*.csv
    ├── enriched_dataset/             clustering_labels.csv, dimensionality_embeddings.csv y anomaly_flags_scores.csv (resultados por familia)
    ├── export/                       (Fase 6) dataset_enriquecido.csv/.parquet/.xlsx (tu dataset + TODOS los resultados), column_dictionary.csv y resumen_resultados.xlsx (sin filas)
    └── visualizations/               clustering/, dimensionality_reduction/, anomaly_detection/, comparison/, stability/ y sweeps/ (png, svg o pdf)
models/
└── ejecucion_AAAAMMDD_HHMMSS/
    ├── preparation_<algoritmo>.joblib   la preparación ya ajustada, lista para reutilizar
    ├── clustering_<algoritmo>.joblib    modelo + preparación (solo algoritmos que admiten predict)
    ├── dimensionality_<método>.joblib   modelo + preparación (PCA, SVD, NMF, UMAP; t-SNE no se guarda)
    └── anomaly_<detector>.joblib        modelo + preparación (IF, One-Class SVM, Elliptic Envelope, LOF con novelty=true; LOF con novelty=false no se guarda)
logs/
└── ejecucion_AAAAMMDD_HHMMSS.log
```

Cada ejecución crea **su propia carpeta**; nunca se sobrescribe una anterior. Para ver las anteriores:

```powershell
python main.py --list-runs
```

**Por dónde empezar a leer:** `validation/informe_validacion.md` → el informe de cada algoritmo → `comparison/informe_comparacion_general.md` → `run_manifest.json` (si quieres auditar). La guía de lo último que se añadió es **[`docs/fase6_integracion.md`](docs/fase6_integracion.md)**.

**Códigos de salida:** `0` correcto (puede haber advertencias) · `2` la validación encontró errores, **o una preparación o un algoritmo quedó bloqueado o falló** (por ejemplo, una categórica con demasiadas categorías o un parámetro fuera de rango): `preparation/preparation_summary.csv`, `clustering/clustering_summary.csv` y `dimensionality_reduction/dimensionality_reduction_summary.csv` y `anomaly_detection/anomaly_detection_summary.csv` indican cuál y por qué · `3` error de configuración o de lectura del archivo. Un algoritmo que falla **no detiene a los demás**.

### Usar tu dataset real

Guía completa, paso a paso: **sección 3c** (más abajo). Resumen: copia tu CSV a `data/clean/`, cambia `input.path` y `columns` en el YAML y ejecuta `python main.py`.

---

## 3b. Antes de usar TU dataset (lista de comprobación)

La plantilla **transforma tus datos para el modelo** (escalado, codificación One-Hot, orden de ordinales, selección de columnas por algoritmo), siempre **en memoria** y sin tocar tu archivo. Lo que **no** hace es **limpiar**: no imputa ausentes, no quita duplicados ni outliers, no corrige tipos (de eso se encarga `preproc_template`). Por eso, antes de ejecutar:

| # | Comprueba | Si no se cumple |
|---|---|---|
| 1 | **No hay valores ausentes** (NaN, vacíos) en las columnas que se usan para modelar | Se detiene con `NAN_IN_COLUMN` y no ejecuta ningún algoritmo. Pasa antes el dataset por `preproc_template`. |
| 2 | **Declaraste las columnas** en `columns:` (`id_columns`, `numeric`, `categorical`, `ordinal`, `date`, `excluded`) | Las no declaradas se infieren solo si es seguro. Un entero con pocos valores (por ejemplo `hijos` = 0–3) es ambiguo y la plantilla se detiene (`UNRESOLVED_ROLE`): decláralo tú. |
| 3 | **No hay una columna con la respuesta real** (etiqueta) entre las usadas | Si la hay, declárala en `excluded`: un modelo no supervisado no debe entrenarse con ella. |
| 4 | Las **ordinales** tienen su orden en `preparation.ordinal_orders` | Sin orden declarado se tratan como nominales; nunca se inventa un orden. |
| 5 | Las categóricas tienen **20 categorías o menos** (`max_onehot_categories`) | Los algoritmos con One-Hot se **bloquean** con un mensaje; el resto sigue. No agrupa categorías por sí sola: excluye la columna o decide cómo agruparla. |
| 6 | El tamaño es razonable | K-Prototypes tiene un límite de **5 000 filas** (`validation.max_rows_by_algorithm`); el jerárquico, un límite de memoria. t-SNE con 20 000 filas tarda ≈ 3 min. La estabilidad y los barridos **no repiten** un algoritmo cuyo ajuste tardó más de 30 s. |
| 7 | Hay columnas **categóricas** si dejas activo K-Prototypes (o numéricas si dejas K-Modes) | Ese algoritmo se omite con un mensaje (`INSUFFICIENT_CATEGORICAL_COLUMNS`). Ponle `enabled: false` si tu dataset es solo numérico. |

**Una ejecución puede ser PARCIAL:** si algunos algoritmos no pueden correr con tus datos, los demás **sí terminan** y sus resultados son válidos. El final del log dice «EJECUCIÓN PARCIAL», cuántos terminaron y por qué no corrieron los otros, y el código de salida es 2 para que lo notes (los archivos de resultados se escriben igual).

---

## 3c. Ejecutar con un dataset NUEVO, paso a paso

Sirve para cualquier dataset **ya limpio** (CSV, Excel `.xlsx`/`.xlsm` o Parquet), las veces que quieras. No tocas el código: solo cambias el archivo de configuración.

**Paso 1. Coloca tu archivo.** Cópialo a `data/clean/` (por ejemplo `data/clean/mi_dataset.csv`). También puedes usar una ruta absoluta.

**Paso 2. Haz una copia del YAML para este dataset** (así no pierdes el original y puedes tener un YAML por dataset):

```powershell
Copy-Item config\settings.yaml config\mi_dataset.yaml
```

**Paso 3. Edita `config/mi_dataset.yaml`.** Solo estas partes cambian de un dataset a otro:

| Dónde | Qué poner |
|---|---|
| `input.path` | La ruta de tu archivo, por ejemplo `data/clean/mi_dataset.csv`. |
| `input.encoding`, `input.separator`, `input.decimal` | Si ves caracteres raros (`Ã³`), usa `utf-8-sig` o `latin-1`. Si tu CSV usa `;` como separador, ponlo aquí. |
| `columns.id_columns` | La(s) columna(s) que identifican cada fila (por ejemplo `[id]`). |
| `columns.numeric` | Columnas numéricas. Un entero con pocos valores distintos (por ejemplo, días de 0 a 7) **decláralo aquí**, para que la plantilla no se detenga por ambigüedad. |
| `columns.categorical` | Columnas de texto o categorías sin orden (incluye las Sí/No). |
| `columns.ordinal` y `preparation.ordinal_orders` | Solo si tienes categorías con orden (Bajo < Medio < Alto): declara la columna y su orden. Si no, deja `[]` y `{}`. |
| `columns.date` | Fechas. Se dejan fuera del modelado. |
| `columns.excluded` | Cualquier columna que no quieras usar, **sobre todo una que contenga la respuesta real** (etiqueta). |
| `anomaly_detection.reference_label_column` | Déjalo en `null` si tu dataset **no** tiene una etiqueta real de anomalía (el valor del ejemplo, `__atipico`, no existe en otros datasets). |
| `validation.max_rows_by_algorithm` | Si tu dataset tiene más de 5 000 filas, K-Prototypes se bloquea por tiempo. Sube el límite o ponle `enabled: false`. |

Todo lo demás (algoritmos activos y sus parámetros, gráficos, exportación) tiene valores por defecto razonables y se puede dejar igual. Cada clave del YAML tiene un comentario que explica qué hace.

**Paso 4. Comprueba la lista de la sección 3b** (sin valores ausentes, columnas declaradas, categóricas con 20 categorías o menos).

**Paso 5. Ejecuta** con el entorno virtual activo:

```powershell
python main.py --config config\mi_dataset.yaml
```

Si usas el YAML por defecto sin copiarlo, basta con `python main.py`.

**Paso 6. Lee los resultados** en `reports/ejecucion_AAAAMMDD_HHMMSS/`, en este orden: `validation/informe_validacion.md`, el informe de cada algoritmo y `comparison/informe_comparacion_general.md`. Cada ejecución crea una carpeta nueva con fecha y hora: **no sobrescribe** las anteriores. Para listarlas: `python main.py --list-runs`.

**Si algo sale mal:**

| Mensaje o código | Qué significa y qué hacer |
|---|---|
| `NAN_IN_COLUMN` | Hay valores vacíos en columnas que se usan. La plantilla no los rellena: límpialos antes (por ejemplo con `preproc_template`) o saca la columna con `excluded`. |
| `UNRESOLVED_ROLE` | No se pudo decidir con seguridad si una columna es numérica o categórica. Decláralo en `columns`. |
| `TOO_MANY_ROWS_FOR_ALGORITHM` | Tu dataset supera el límite de filas de ese algoritmo. Ajusta `validation.max_rows_by_algorithm` o desactívalo. |
| Una categórica con más de 20 categorías | Los algoritmos con One-Hot se bloquean; el resto sigue. Excluye la columna o agrúpala tú. |
| Código de salida `2` | Ejecución parcial: algunos algoritmos no corrieron, **los demás sí terminaron** y sus resultados son válidos. El log final dice cuáles y por qué. |
| Código de salida `3` | Error de configuración o de lectura del archivo (ruta, codificación o un nombre de columna mal escrito). |

---

## 4. Cómo funciona por dentro (Fase 1)

### 4.1 Roles de columnas (`src/preparation/column_roles.py`)

Cada columna recibe un **rol**: `id`, `numeric`, `categorical`, `ordinal`, `date`, `excluded`, `auxiliary` o `unresolved`.

**Prioridad para decidirlo:**
1. Lo que declares en `settings.yaml`.
2. `deteccion_de_tipos.csv`.
3. Inferencia por el tipo de dato — **solo si es fiable**.

Si dos fuentes discrepan, gana tu declaración y recibes una advertencia. Si la inferencia no es fiable (por ejemplo, una columna entera con solo valores 1–5: ¿escala numérica o categoría?), la columna queda `unresolved` y **la ejecución se detiene pidiéndote que la declares** (`columns.on_unresolved: stop`). Prefiere preguntar a equivocarse sin avisar.

Reglas importantes:
- **Identificadores**: nunca se usan para entrenar; sirven para unir resultados. Se leen siempre como texto (no pierdes el cero de `"00123"`).
- **Ordinales**: una variable es ordinal solo si declaras su orden en `preparation.ordinal_orders`. Sin orden → se trata como nominal. Nunca se inventa un orden.
- **Auxiliares** (`es_duplicado`, `__atipico`, `__era_nulo`, …): se excluyen del modelado por defecto.
- **Fechas**: se excluyen del modelado; no se transforman.

### 4.2 Validación (`src/validation/validate_model_input.py`)

Solo **observa e informa**. Comprueba, entre otras cosas:

| Comprobación | Resultado |
|---|---|
| Valores faltantes (NaN) en columnas de modelado | ERROR (no se imputa) |
| Valores infinitos | ERROR |
| Texto en una columna declarada numérica (o número guardado como texto) | ERROR (no se convierte) |
| Identificadores nulos o repetidos | ERROR |
| Valores fuera del orden ordinal declarado | ERROR |
| Columnas constantes o duplicadas | ADVERTENCIA (se recomienda excluirlas; no se eliminan) |
| Categórica con más categorías que `max_onehot_categories` | ADVERTENCIA que **requiere tu decisión** (no se agrupan categorías) |
| Matriz densa o de distancias demasiado grande para la memoria configurada | ADVERTENCIA / ERROR |
| Algoritmo habilitado incompatible con los datos (p. ej. K-Prototypes sin categóricas) | ERROR solo para ese algoritmo |
| Biblioteca opcional no instalada | ADVERTENCIA: se desactiva solo ese algoritmo |
| Parámetro del YAML que no existe en la biblioteca instalada | ERROR solo para ese algoritmo |

Cada hallazgo (`Issue`) tiene `severity`, `code`, `message` y `recommendation`.

### 4.3 Privacidad

Ningún log, informe ni mensaje contiene **valores de los registros**; solo recuentos, nombres de columnas, parámetros y metadatos. Hay pruebas automáticas que lo comprueban.

### 4.4 Reproducibilidad

`run_info.json` guarda el hash SHA-256 del archivo de entrada, el de la configuración, la semilla, la versión de Python y de cada biblioteca, y la lista de columnas usadas y excluidas.

---

## 5. Fase 2: preparación interna por algoritmo

### 5.1 ¿Por qué cada algoritmo se prepara distinto?

Tu `dataset_limpio.csv` conserva las escalas y categorías originales (edad en años, sueldo en Bs., departamento como texto). Pero los algoritmos no entienden igual esos datos:

- **K-means, DBSCAN, PCA...** miden distancias entre números: necesitan que las categorías sean números (One-Hot) y que las variables estén en una escala comparable.
- **K-Prototypes** quiere las categorías **como texto**: tiene su propia forma de medir su distancia.
- **Isolation Forest** usa árboles: no necesita escalar.
- **NMF** exige valores **no negativos**: escalar con `standard` crearía negativos.

Por eso **no existe una preparación universal**. La plantilla prepara los datos **en memoria, una vez por algoritmo**, y tu archivo nunca se modifica.

### 5.2 Perfil de cada algoritmo

`Usa`: N = numéricas, C = categóricas, O = ordinales. Son los valores **predeterminados**; los puedes cambiar en `settings.yaml`.

| Algoritmo | Representación | Usa | Categóricas | Escalado | ¿Acepta matriz dispersa? |
|---|---|---|---|---|---|
| K-means | matriz | N C O | One-Hot | standard | sí |
| K-Prototypes | mixta | N C O | texto original | standard (solo numéricas) | no aplica |
| K-Modes (opcional) | categórica | C O | texto original | ninguno | no aplica |
| Jerárquico | matriz | N C O | One-Hot | standard | **no** (densa) |
| DBSCAN | matriz | N C O | One-Hot | standard | sí |
| HDBSCAN | matriz | N C O | One-Hot | standard | sí |
| Gaussian Mixture | matriz | solo N | — | standard | **no** (densa) |
| BIRCH | matriz | solo N | — | standard | sí |
| PCA | matriz | solo N | — | standard | sí |
| t-SNE | matriz | solo N | — | standard | sí |
| UMAP | matriz | solo N | — | standard | sí |
| NMF | matriz | solo N | — | **ninguno** (exige ≥ 0) | sí |
| TruncatedSVD | matriz | N C O | One-Hot | standard | sí |
| Isolation Forest | matriz | N C O | One-Hot | **ninguno** | sí |
| LOF | matriz | N C O | One-Hot | standard | sí |
| One-Class SVM | matriz | N C O | One-Hot | standard | sí |
| Elliptic Envelope | matriz | solo N | — | standard | **no** (densa) |

"Solo N" significa que las categóricas y ordinales **se excluyen** (y la traza dice cuáles y por qué). Puedes incluirlas con `include_categorical: true`, pero entonces interpreta los resultados con cautela: esos algoritmos están pensados para números.

La columna "dispersa" se comprobó **ejecutando** cada algoritmo con scikit-learn 1.9.1 (y hay una prueba automática que avisa si una versión futura cambia ese comportamiento). Una matriz **dispersa** guarda solo los valores distintos de cero: con One-Hot ahorra mucha memoria. Las **densas** guardan todo; antes de crearlas la plantilla calcula cuánta memoria ocuparán y se detiene si superan `validation.max_dense_matrix_gb`.

### 5.3 ¿Cómo se decide el perfil? (3 niveles)

De menor a mayor prioridad:

1. **Perfil propio del algoritmo** (tabla anterior): lo que el algoritmo necesita.
2. **`preparation.defaults`**: solo rellena lo que el perfil del algoritmo deja abierto. No puede, por ejemplo, forzar escalado en NMF.
3. **`preparation.algorithms.<algoritmo>`**: tu decisión para ese algoritmo; gana siempre.

Ejemplo para escalar con rangos [0, 1] y que NMF acepte los datos:

```yaml
preparation:
  algorithms:
    nmf: {numeric_scaling: minmax}
```

Si pides algo incoherente (por ejemplo, categóricas sin codificar para K-means), **solo ese algoritmo se bloquea**, con un mensaje que explica por qué.

### 5.4 Codificación de categorías

| Tipo | Qué se hace | Por qué |
|---|---|---|
| **Nominal** (ciudad, plan) | One-Hot: una columna 0/1 por categoría | No tiene orden; con números 0, 1, 2 se inventaría uno |
| **Ordinal** (nivel educativo) | Posición 0, 1, 2... **según el orden que declaras** en `preparation.ordinal_orders` | Respeta el orden, pero supone escalones iguales (la traza lo avisa). Alternativa: `ordinal_treatment: onehot` |
| **Categoría rara** | **No se agrupa** salvo que configures `min_frequency` o `max_categories` | Agrupar es una decisión tuya, no automática |
| **Demasiadas categorías** | La preparación se **detiene** (`max_onehot_categories`) y te pide decidir | Una variable de 300 categorías crearía 300 columnas |

**Categorías nuevas** al aplicar el modelo a datos futuros (`handle_unknown`): `ignore` (todas sus columnas valen 0), `error` (se detiene) o `infrequent_if_exist` (caen en el grupo de infrecuentes; requiere que tú configures los umbrales).

### 5.5 K-Prototypes y el parámetro `gamma`

K-Prototypes calcula la distancia entre dos observaciones como:

```
distancia = Σ (diferencia numérica)²  +  gamma × (nº de categorías distintas)
```

**`gamma` es el equilibrio** entre ambas partes: grande → mandan las categóricas; pequeño → mandan las numéricas. Si lo dejas en `null`, la plantilla lo estima con la **misma fórmula que usa `kmodes`**:

```
gamma = 0.5 × media(desviación estándar de las numéricas ya escaladas)
```

calculada solo con los datos de entrenamiento. Con escalado `standard` queda en **0.5**. Es un punto de partida razonable, no una verdad: prueba otros valores y comprueba si los grupos tienen sentido. La prueba automática que lo compara con `KPrototypes` real se ejecutó con `kmodes 0.12.2` y coincide.

### 5.6 Reglas que la preparación respeta

- **Sin fuga de información**: escaladores y codificadores se ajustan (`fit`) solo con los datos de entrenamiento y luego se aplican (`transform`).
- **No repara nada**: si encuentra valores faltantes, infinitos o texto en una numérica, **se detiene** con un mensaje claro (arréglalo en `preproc_template`).
- **No modifica tu DataFrame ni tu archivo.**
- **Pesos** (`preparation.weights`): multiplican una variable ya escalada para que influya más (>1) o menos (<1) en las distancias. No aplican a K-Prototypes, K-Modes ni Gower.
- **Distancia de Gower** (`distance: gower` en el jerárquico): la Fase 2 solo prepara los datos (numéricas sin escalar + categóricas originales); la distancia se calcula en la Fase 3.
- **Sin valores en logs ni mensajes de error**: solo recuentos y nombres de columnas.

### 5.7 Guardar y reutilizar la preparación

Cada preparación ajustada se guarda en `models/<ejecución>/preparation_<algoritmo>.joblib` con sus versiones de bibliotecas. Para reutilizarla:

```python
from src.preparation.persistence import load_preparer
payload = load_preparer("models/ejecucion_AAAAMMDD_HHMMSS/preparation_kmeans.joblib")
X_nuevo = payload["preparer"].transform(df_nuevo)   # misma preparación que al entrenar
```

> **Seguridad:** los `.joblib` usan `pickle`; cargarlos ejecuta código. **Carga solo archivos que hayas creado tú.**
> Si las versiones de scikit-learn/pandas/numpy no coinciden con las del guardado, la carga se detiene (puedes forzarla con `strict_versions=False`, bajo tu responsabilidad).

La matriz preparada **no se escribe a disco por defecto**. Si activas `export_prepared_matrix: true` (para auditar), se crea `preparation/audit/` con valores derivados de tus datos y los identificadores de fila: protégela igual que tus datos.

---

## 6. Fase 3: clustering

Qué algoritmos hay, cómo elegir y cómo leer los resultados está en **[`docs/algoritmos_clustering.md`](docs/algoritmos_clustering.md)** (léela antes de interpretar tus grupos). Resumen:

### 6.1 Cómo activar algoritmos
En `config/settings.yaml`, sección `clustering`, pon `enabled: true` en los algoritmos que quieras. Por defecto están activos K-means, K-Prototypes y DBSCAN. K-Prototypes y K-Modes necesitan la biblioteca opcional `kmodes`; si faltan, ese algoritmo se omite con un aviso y los demás siguen.

### 6.2 Qué hace por cada algoritmo
1. Comprueba los **valores** de sus parámetros (rangos y combinaciones). Si algo está mal, bloquea **solo a ese algoritmo** y dice qué clave corregir.
2. Lo ajusta con la matriz preparada en la Fase 2.
3. Calcula métricas internas **en el espacio propio del algoritmo** (Silhouette, Davies-Bouldin, Calinski-Harabasz, inercia/coste, AIC/BIC en GMM, cofenética en jerárquico). Si una métrica no se puede calcular, lo dice y explica por qué.
4. Describe los grupos con los **valores originales**: tamaños, medias/medianas/percentiles, categorías modales, y las variables que más los diferencian (η² y V de Cramér).
5. Dibuja gráficos y guarda las etiquetas **con los identificadores** (la correspondencia es por id, no por orden de filas).
6. Guarda el modelo con Joblib **solo** si el algoritmo permite asignar datos nuevos (`predict`). DBSCAN, HDBSCAN y el jerárquico solo ofrecen `fit_predict`: la plantilla **no inventa** un `predict` para ellos.

### 6.3 Ruido (DBSCAN y HDBSCAN)
La etiqueta `-1` es **ruido, no un grupo**. Se informa su porcentaje, se avisa si es muy alto, y por defecto las métricas se calculan **sin** el ruido (`evaluation.clustering.exclude_noise`), dejando escrito qué se hizo. **Ojo:** con `eps` mal elegido DBSCAN puede marcar todo como ruido (con `eps: 0.5` ocurre en el dataset de ejemplo); usa el gráfico `dbscan_k_distancia` para ajustarlo.

### 6.4 Comparar algoritmos
`comparison/informe_comparacion.md` compara parámetros, preparación, tiempos, memoria, métricas y la **concordancia entre agrupamientos (ARI)**. **No elige un "mejor" modelo** y avisa cuando los resultados no son comparables (espacios de evaluación, escalado, columnas o número de grupos distintos).

### 6.5 Privacidad
Los logs y los reportes de validación y preparación **no contienen valores de tus registros**. Los informes de **perfil de grupos** sí muestran **categorías agregadas** (por ejemplo "tipo_plan: premium, 62 % del grupo 1") porque describir un grupo lo exige; **nunca** muestran filas individuales ni identificadores. Los identificadores solo aparecen en los archivos por fila (`labels.csv` y `enriched_dataset/`).

### 6.6 Lo que se añadió en la Fase 6
Barrido de *k* (curvas descriptivas, sin elegir ningún valor), estabilidad con varias semillas (ARI/NMI), exportación a Excel/Parquet y trazabilidad: ver la sección 6d.

---

## 6b. Fase 4: reducción de dimensionalidad

Qué métodos hay, cómo elegir y cómo leer los resultados (y cómo **no** leerlos) está en **[`docs/algoritmos_reduccion.md`](docs/algoritmos_reduccion.md)**. Léela antes de interpretar un dibujo. Resumen:

### 6b.1 Cómo activar métodos
En `config/settings.yaml`, sección `dimensionality_reduction`, pon `enabled: true` en los que quieras (por defecto: PCA, t-SNE, NMF y TruncatedSVD; UMAP necesita `pip install umap-learn`). `n_components` es el número de dimensiones de la representación.

### 6b.2 Dos objetivos que no se mezclan
- **Representación reutilizable** (PCA, TruncatedSVD, NMF, UMAP): se guarda un modelo con Joblib y se pueden proyectar datos nuevos. En UMAP la proyección es **aproximada**, y en NMF casi idéntica pero no exacta.
- **Visualización** (t-SNE): solo dibuja los datos que tienes. scikit-learn no ofrece `transform` para t-SNE y la plantilla **no inventa uno**: con datos nuevos hay que volver a ejecutarlo y el dibujo cambia. Sus distancias globales y el tamaño de los grupos del dibujo **no son fiables**.

**Ninguna representación reducida se usa como entrada de otro modelo** (por ejemplo, clustering sobre t-SNE) sin una decisión explícita tuya.

### 6b.3 Qué hace por cada método
1. Comprueba los **valores** de sus parámetros contra la matriz real (filas, columnas, dispersa o no). Si algo está mal, bloquea **solo a ese método**.
2. Lo ajusta con la matriz preparada en la Fase 2. **NMF exige datos no negativos**: si hay negativos se detiene solo NMF; no se corrigen en silencio (usa `preparation.algorithms.nmf.numeric_scaling: minmax`).
3. Calcula **solo las medidas que aplican**: varianza explicada (PCA, SVD), error de reconstrucción (PCA, SVD, NMF), trustworthiness, continuidad y conservación de k vecinos (todos), divergencia KL (solo t-SNE). Las que no aplican quedan como `no_aplica` con su motivo.
4. Interpreta con valores reales: pesos de cada variable original en los componentes (métodos lineales) y asociación de cada dimensión con las variables (correlación y η²; sin valores p).
5. Dibuja varianza, dispersiones (2D, pares y 3D), pesos y conservación de vecindad. `visualization.color_embedding_by` colorea con una variable del dataset (solo para leer).
6. Guarda el modelo **solo** si permite transformar datos nuevos.

### 6b.4 Comparar métodos
`comparison/informe_comparacion_reduccion.md` pone lado a lado las medidas, el **solapamiento de vecindades** entre representaciones y los avisos de comparabilidad. **No elige un "mejor" método.**

### 6b.5 Privacidad
Igual que en la Fase 3: logs y reportes de validación y preparación sin valores de registros; los informes de pesos muestran nombres de variables y categorías agregadas, nunca filas ni identificadores. Los identificadores solo aparecen en los archivos por fila (`embedding.csv` y `enriched_dataset/`).

### 6b.6 Lo que se añadió en la Fase 6
Barrido de `n_components` (varianza acumulada y compromiso, sin elegir ningún valor), estabilidad con varias semillas, exportación y trazabilidad: ver la sección 6d.

---

## 6c. Fase 5: detección de anomalías

Qué detectores hay, cómo leer sus puntuaciones (y cómo **no** leerlas) está en **[`docs/algoritmos_anomalias.md`](docs/algoritmos_anomalias.md)**. Léela antes de interpretar una marca. Resumen:

### 6c.1 Cómo activar detectores
En `config/settings.yaml`, sección `anomaly_detection`, pon `enabled: true` en los que quieras (por defecto los cuatro: Isolation Forest, LOF, One-Class SVM y Elliptic Envelope; no necesitan bibliotecas opcionales).

### 6c.2 Ideas clave
- **Una anomalía es una rareza estadística**, no un error ni un fraude. La plantilla **no borra** ninguna observación; la marca y te da su puntuación y sus valores originales.
- **En todos los detectores, puntuación más baja = más anómala.** Se conserva la puntuación original de scikit-learn y **no es comparable entre algoritmos**; la comparación usa los conjuntos marcados, el solapamiento top-k, la correlación de rangos y un consenso por fila. **No elige un "mejor" detector.**
- **`contamination` y `nu` fijan cuántas filas se marcan**, no cuáles son más raras. Con `contamination: "auto"` Isolation Forest marcó entre el 20 % y el 44 % del dataset de ejemplo, por eso el YAML trae `0.05`. En One-Class SVM, `nu` es una cota teórica: la fracción marcada puede superarla (la plantilla avisa).
- **Atípicos vs. novedades:** LOF con `novelty: false` solo detecta atípicos en tus datos y **no** puntúa datos nuevos (no se guarda como modelo ni se inventa un `predict`); con `novelty: true` sí puntúa datos nuevos. Los tres demás detectores sirven para ambos usos.
- **Elliptic Envelope** solo usa numéricas y avisa si hay colinealidad, pocas filas por variable o alta dimensionalidad. **Nunca elimina variables** por su cuenta.

### 6c.3 Qué hace por cada detector
1. Comprueba los **valores** de sus parámetros contra los datos reales; si algo está mal, bloquea **solo a ese detector**.
2. Lo ajusta con la matriz preparada en la Fase 2 (sin ids ni etiquetas verdaderas).
3. Calcula medidas internas (nº y % marcadas, cuantiles de puntuación, empates) y, **solo si indicas una columna de referencia** (`evaluation.anomaly_detection.reference_label_column`), medidas externas (AUC, precisión, exhaustividad, F1…) **después** del ajuste. Esa columna se bloquea si coincide con una variable usada.
4. Interpreta con valores reales: observaciones más anómalas y variables en las que difieren las marcadas de las normales (descriptivo, sin causalidad).
5. Dibuja gráficos y guarda las puntuaciones **con los identificadores** (`scores.csv`) y el **dataset enriquecido** (`enriched_dataset/anomaly_flags_scores.csv`, con todas tus columnas originales más puntuación, marca y rango por detector).
6. Guarda el modelo con Joblib solo si puede puntuar datos nuevos; `score_new` los puntúa (ver la guía, sección 8).

### 6c.4 Privacidad
Logs, reportes de validación y preparación **y los informes `.md` de anomalías** no contienen valores de registros ni identificadores: solo nombres de variables, parámetros y estadísticas agregadas. Los identificadores y valores por fila viven únicamente en los archivos por fila (`scores.csv`, `top_anomalies.csv`, `enriched_dataset/`).

### 6c.5 Lo que se añadió en la Fase 6
Estabilidad con varias semillas (Jaccard de las filas marcadas, Spearman, top-k), exportación a Excel/Parquet, comparación general entre familias y trazabilidad final: ver la sección 6d.

---

## 6d. Fase 6: integración y cierre

La guía completa y para principiantes es **[`docs/fase6_integracion.md`](docs/fase6_integracion.md)**. Resumen:

| Pieza | Qué hace | Dónde queda |
|---|---|---|
| **Estabilidad** (`stability`) | Repite cada algoritmo con otras semillas, sobre la misma matriz preparada, y compara las repeticiones (ARI/NMI, vecinos, Jaccard). Los algoritmos sin semilla se informan como deterministas. **Estabilidad no es calidad.** | `stability/` |
| **Barridos** (`sweeps`) | Ajusta el mismo algoritmo variando solo *k* o `n_components` y muestra las curvas. **No elige ningún valor.** | `sweeps/` |
| **Dataset enriquecido** | Tu dataset + los resultados de todos los algoritmos, unido **por identificador** (nunca por el orden de los archivos). Lo que no se puede verificar no se une. | `export/dataset_enriquecido.csv` y `column_dictionary.csv` |
| **Comparación general** (`comparison.general`) | Panorama de todo lo ejecutado, matriz algoritmo × variable, grupos × anomalías y avisos de comparabilidad. **No elige un «mejor» modelo.** | `comparison/informe_comparacion_general.md` |
| **Exportación** (`export`) | CSV, Parquet y Excel (el de filas solo si cabe en `export.excel_dataset_max_rows`; el de resumen no lleva filas). Texto que parece fórmula se escribe como texto. | `export/` |
| **Trazabilidad** (`tracking`) | `run_manifest.json`: entrada con hash, columnas, configuración, versiones, parámetros por algoritmo, modelos y archivos con hash. `python main.py --list-runs` lista las ejecuciones anteriores. | `run_manifest.json` |

### 6d.1 Privacidad en la Fase 6
Los `.md`, los logs, el manifiesto y los CSV de comparación **no** contienen identificadores ni valores de filas. Llevan identificadores, como todo archivo por fila: `export/dataset_enriquecido.*` y `stability/.../flag_frequency.csv`. Protégelos como tus datos.

### 6d.2 Lo que NO hace (a propósito)
No elige un mejor modelo (ni dentro de una familia ni entre familias), no compara métricas incompatibles, no suma puntuaciones de detectores distintos, no elimina filas marcadas y no inventa `predict`/`transform` donde el algoritmo no lo tiene.

---

## 7. Pruebas

```powershell
pytest
```

Incluyen configuración, carga (CSV/Excel/Parquet), roles, validación, **perfiles de preparación, codificación, escalado, ausencia de fuga de información, K-Prototypes (incluida la fórmula de gamma contra `kmodes`), guardado Joblib**, y de la Fase 3: **recuperación de grupos conocidos por cada algoritmo, validación de parámetros, distancias contra `kmodes`, dendrograma contra SciPy, métricas contra scikit-learn, perfiles, gráficos, comparación, modelos guardados**, y de la Fase 4: **ajuste de PCA/SVD/NMF/t-SNE contra scikit-learn, R² de reconstrucción = varianza explicada, SVD = PCA con datos centrados, continuidad contra scikit-learn, validación de parámetros contra la biblioteca real, reproducibilidad, modelos guardados (PCA, SVD, NMF, UMAP) y recargados, NMF con negativos, medidas que no aplican**, y de la Fase 5: **recuperación de anomalías inyectadas, dirección de las puntuaciones, LOF con `novelty` falso/verdadero sin mezclarse, `nu` y `contamination`, avisos de Elliptic Envelope sin eliminar variables, etiqueta de referencia bloqueada si es una variable usada, métricas externas contra scikit-learn, modelos guardados y `score_new`, dataset enriquecido sin perder columnas**, y de la Fase 6: **estabilidad (medidas por par contra scikit-learn, algoritmos deterministas, semillas), barridos, unión del dataset enriquecido por identificador con archivos desordenados o incompletos, comparación general sin «mejor modelo», Excel sin inyección de fórmulas ni pérdida de ceros a la izquierda, Parquet, manifiesto con hashes verificable, no sobrescritura y ausencia de identificadores en informes y logs**, privacidad de logs e informes y ejecuciones completas de `main.py`.

Las pruebas de bibliotecas opcionales (`kmodes`, `umap-learn`) se **omiten solas** si no las tienes instaladas.

**Qué está verificado y qué no:** las pruebas se ejecutaron en **Linux con Python 3.13.18** (963 correctas y 26 omitidas sin las bibliotecas opcionales; 987 correctas y 2 omitidas con `kmodes` y `umap-learn` instaladas; la suite completa tarda unos 12–19 minutos). **No** se han ejecutado en Windows ni con Python 3.14. El formato de `deteccion_de_tipos.csv` se **supone** (la lectura es tolerante y configurable): falta comprobarlo con un archivo real producido por `preproc_template`.

---

## 8. Estructura del proyecto (completa, Fase 6)

```
unsupervised_ml_template/
├── config/settings.yaml              toda la configuración, comentada en español
├── data/
│   ├── clean/ejemplo_sintetico_clientes.csv   dataset SINTÉTICO de ejemplo
│   └── generate_example_data.py      lo genera (no sobrescribe sin --force)
├── src/
│   ├── data_access/load_clean_data.py     lectura del dataset, deteccion_de_tipos.csv, trazabilidad
│   ├── preparation/
│   │   ├── column_roles.py                roles de columnas
│   │   ├── preparation_profiles.py        perfil de preparación de cada algoritmo
│   │   ├── build_pipeline.py              Pipeline + ColumnTransformer (matrices numéricas)
│   │   ├── categorical_encoding.py        One-Hot y ordinales con orden declarado
│   │   ├── numeric_scaling.py             escaladores y pesos
│   │   ├── adapters/kprototypes_adapter.py  datos mixtos (K-Prototypes, K-Modes, Gower) y gamma
│   │   ├── persistence.py                 guardado Joblib y exportación opcional
│   │   └── run_preparation.py             etapa de preparación llamada por main.py
│   ├── algorithms/                        (Fases 3, 4 y 5)
│   │   ├── base.py                        clase base, capacidades, parámetros efectivos
│   │   ├── param_checks.py                validación de rangos y combinaciones de parámetros
│   │   ├── distances.py                   Gower y disimilitudes de K-Prototypes / K-Modes
│   │   ├── persistence.py                 guardar y cargar modelos reutilizables
│   │   ├── clustering/                    los 8 algoritmos (un módulo cada uno, con teoría)
│   │   ├── clustering_report.py           informe .md de cada algoritmo
│   │   ├── run_clustering.py              etapa de clustering llamada por main.py
│   │   ├── dimensionality/                los 5 métodos de reducción (un módulo cada uno, con teoría)
│   │   ├── dimensionality_report.py       informe .md de cada método de reducción
│   │   ├── run_dimensionality.py          etapa de reducción llamada por main.py
│   │   ├── anomaly_detection/             los 4 detectores (un módulo cada uno, con teoría) y su clase base
│   │   ├── anomaly_report.py              informe .md de cada detector
│   │   ├── run_anomaly.py                 etapa de anomalías llamada por main.py
│   │   ├── refit.py                       reajuste de un algoritmo con otra semilla o parámetro (estabilidad y barridos)
│   │   ├── run_stability.py               etapa de estabilidad (Fase 6)
│   │   └── run_sweeps.py                  etapa de barridos (Fase 6)
│   ├── evaluation/                        clustering_metrics.py, dimensionality_metrics.py y anomaly_metrics.py
│   ├── interpretation/                    cluster_profiles.py, dimensionality_profiles.py y anomaly_analysis.py (valores reales)
│   ├── visualization/                     estilo, proyección 2D, gráficos de clustering, reducción, anomalías, estabilidad y barridos
│   ├── comparison/                        compare_models.py (ARI/NMI), compare_representations.py (vecindades), compare_anomalies.py (Jaccard, top-k, consenso),
│   │                                      stability.py (estabilidad), sweeps.py (barridos), compare_general.py + run_general.py (comparación entre familias)
│   ├── export/                            unified_dataset.py (dataset enriquecido por id) y export_results.py (CSV, Excel, Parquet)
│   ├── tracking/                          experiment_tracking.py (run_manifest.json, verificación de hashes, listado de ejecuciones)
│   ├── validation/
│   │   ├── algorithm_requirements.py      catálogo de los 17 algoritmos y sus requisitos
│   │   ├── validate_model_input.py        validaciones
│   │   ├── report.py                      Issue / ValidationReport
│   │   └── export_validation.py           escribe los reportes
│   └── utils/ settings.py, logging_config.py, reproducibility.py
├── docs/algoritmos_clustering.md        guía de los 8 algoritmos de clustering (léela)
├── docs/algoritmos_reduccion.md         guía de los 5 métodos de reducción de dimensionalidad (léela)
├── docs/algoritmos_anomalias.md         guía de los 4 detectores de anomalías (léela)
├── docs/fase6_integracion.md            guía de estabilidad, barridos, dataset enriquecido, comparación general, exportación y trazabilidad (léela)
├── tests/
├── main.py
├── requirements.txt
├── requirements-optional.txt
└── pytest.ini
```

Las carpetas `reports/`, `logs/` y `models/` se crean al ejecutar.
