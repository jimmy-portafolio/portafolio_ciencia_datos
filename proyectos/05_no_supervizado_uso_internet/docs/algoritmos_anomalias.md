# Guía de la detección de anomalías (Fase 5)

Esta guía explica, con lenguaje sencillo, qué hace cada detector de anomalías de la plantilla, qué datos necesita,
qué parámetros tiene, qué resultados entrega y **cómo leerlos (y cómo no leerlos)**.

> **Qué es una anomalía (aquí).** Una observación **estadísticamente rara** respecto al resto *según un algoritmo
> y unos parámetros concretos*. No es lo mismo que un error, un fraude o un caso que deba eliminarse: puede ser un
> cliente legítimo y excepcional. Es aprendizaje **no supervisado**: no existe una "respuesta correcta" contra la que
> medir, salvo que tú tengas una etiqueta de referencia (sección 7), y aun así se usa **solo después** de ajustar.

## 0. Cómo usar esta guía

1. Mira la **tabla de decisión** (sección 1) y elige candidatos.
2. Lee la ficha de cada detector (sección 3) y las reglas de lectura de puntuaciones (sección 2).
3. Ejecuta `python main.py` y abre, dentro de `reports/ejecucion_*/`:
   `anomaly_detection/<detector>/informe.md` y `visualizations/anomaly_detection/`.
4. Si ejecutaste varios, lee `comparison/informe_comparacion_anomalias.md` **y sus avisos**.

**Regla de oro de la plantilla:** *nunca borra* las observaciones marcadas. Solo las **marca**, les pone una
puntuación y las lista. Qué hacer con ellas lo decides tú, mirando los datos de origen.

## 1. Tabla de decisión rápida

| Detector | Idea | Variables | Escala numérica | Puntúa datos nuevos | Modelo guardado |
|---|---|---|---|---|---|
| Isolation Forest | las rarezas se "aíslan" con pocos cortes aleatorios | numéricas + categóricas (One-Hot) | **ninguna** (no la necesita) | sí | sí |
| LOF (`novelty: false`) | densidad local más baja que la de sus vecinos | numéricas + categóricas | estándar | **no** (solo detecta atípicos en estos datos) | **no** |
| LOF (`novelty: true`) | igual, pero entrenado con datos "normales" | numéricas + categóricas | estándar | sí | sí |
| One-Class SVM | frontera alrededor de la región densa (kernel) | numéricas + categóricas | estándar | sí | sí |
| Elliptic Envelope | elipse (covarianza robusta) alrededor del grueso | **solo numéricas**, densas | estándar | sí | sí |

## 2. Reglas de lectura (válidas para los cuatro)

### 2.1 Dirección de la puntuación
En **todos** los detectores de la plantilla, **más baja = más anómala**. Es la convención de scikit-learn
(`score_samples`, y `negative_outlier_factor_` en LOF). Por eso un valor negativo grande es "muy raro". La plantilla
conserva la puntuación **original** de la biblioteca; no la invierte ni la reescala.

### 2.2 Puntuación y etiqueta no son lo mismo
- La **puntuación** es continua: ordena de más a menos anómala.
- La **etiqueta** (`is_anomaly`) sale de comparar la puntuación con un **umbral** (`threshold`, el `offset_` del modelo):
  `is_anomaly = puntuación < umbral`.
- El umbral depende de `contamination` (IF, LOF, Elliptic Envelope) o de `nu` (One-Class SVM). **Cambiar ese
  parámetro cambia cuántas filas se marcan, no cuáles son más raras.** Para ver cuáles son más raras mira el orden
  de las puntuaciones (`scores.csv`, columna `rank`).
- `margin = puntuación − umbral`: negativo = marcada; cuanto más negativo, más lejos del umbral.

### 2.3 Las puntuaciones NO son comparables entre algoritmos
Isolation Forest va aproximadamente de −1 a 0; Elliptic Envelope usa distancias de Mahalanobis (valores como −53);
LOF usa un cociente de densidades (−1,5 en el ejemplo). La plantilla **no las promedia ni las compara**. Entre
detectores compara, en cambio: el **conjunto de filas marcadas** (Jaccard), el **solapamiento del top-k** y la
**correlación de rangos** (Spearman), más un **consenso por fila** (cuántos detectores la marcaron). No elige un
"mejor" detector.

### 2.4 Detección de atípicos vs. detección de novedades
| | *Outlier detection* | *Novelty detection* |
|---|---|---|
| Pregunta | ¿cuáles de **estos** datos son raros? | ¿es rara esta observación **nueva**? |
| Entrenamiento | con todos los datos, que pueden contener anomalías | idealmente con datos normales |
| Datos nuevos | no aplica | `score_samples` / `predict` |

En la plantilla, `capabilities.csv` indica el **modo** de cada detector. LOF con `novelty: false` **no tiene**
`predict` ni `score_samples` para datos nuevos, y la plantilla **no los inventa**; con `novelty: true` sí, pero
entonces las puntuaciones del conjunto de ajuste **no** se calculan con `score_samples` (daría un resultado sesgado
porque cada punto sería su propio vecino): se usa `negative_outlier_factor_`. Los dos modos **no se intercambian**.

### 2.5 Lo que NO se afirma
Sin causalidad, sin "esto es un fraude", sin "esto es un error". Las diferencias que verás son **descriptivas**.

## 3. Fichas de los detectores

### 3.1 Isolation Forest
**Idea.** Construye muchos árboles que cortan variables y valores al azar. Una fila rara queda sola con pocos cortes
(camino corto); una normal necesita muchos. La puntuación sale del camino medio.
**Perfil de preparación:** sin escalado numérico (los cortes no dependen de la escala), categóricas One-Hot.
**Parámetros principales (YAML):**
- `n_estimators` (100): número de árboles; más árboles = puntuación más estable, más lento.
- `max_samples` (`auto`): filas por árbol.
- `contamination` (0.05): **proporción esperada** de anomalías. Fija el umbral.
  - Con `"auto"` scikit-learn usa un umbral fijo de −0,5. **En el dataset de ejemplo marcó entre el 20 % y el 44 %
    de las filas** según la semilla, que es demasiado para llamarlo "anomalía". Por eso el YAML trae `0.05`.
- `max_features` (1.0): fracción de variables por árbol. (`0` no falla en scikit-learn: usa 1 en silencio; la
  plantilla lo rechaza con un mensaje claro.)
- `random_state`: `null` = se usa la semilla global de la plantilla.
**Cuándo sirve:** muchas filas, variables mezcladas, sin supuestos de forma.
**Limitaciones:** con `contamination` fija **siempre** marcará esa proporción aunque no haya anomalías reales;
puede ser aleatorio entre semillas (la estabilidad se estudiará en la Fase 6).

### 3.2 Local Outlier Factor (LOF)
**Idea.** Compara la densidad alrededor de una fila con la de sus `n_neighbors` vecinos. Una fila en una zona mucho
menos densa que sus vecinos es atípica *localmente* (detecta rarezas aunque haya grupos de densidades distintas).
**Perfil:** escalado estándar + One-Hot (usa distancias).
**Parámetros:** `n_neighbors` (20): pocos = muy local y ruidoso; muchos = más global. `metric`/`p` (minkowski, 2 =
euclídea): `cosine` exige `algorithm: brute` o `auto`. `contamination` (`auto` o proporción). `novelty` (false/true,
ver 2.4).
**Cuándo sirve:** grupos con densidades diferentes; atípicos locales.
**Limitaciones:** sensible a `n_neighbors` y a la escala; duplicados exactos (más de `n_neighbors` copias) vuelven
la densidad infinita y la plantilla lo avisa; con `novelty: false` no puntúa datos nuevos. **Dato del ejemplo:** con
los valores por defecto marcó exactamente las 4 filas inyectadas.

### 3.3 One-Class SVM
**Idea.** Aprende una frontera flexible (kernel) que deja la mayor parte de los datos dentro y el origen del
espacio fuera. Lo que cae fuera es anómalo.
**Perfil:** escalado estándar + One-Hot. **El escalado es crítico** (el kernel usa distancias).
**Parámetros:**
- `nu` (0,05; entre 0 y 1, **exclusivo**): cota **teórica** de la fracción de fuera-de-frontera (como mucho) y de
  vectores soporte (como mínimo). **En la práctica la fracción marcada puede superar `nu`** (lo verificamos: con
  `nu: 0.02` marcó 5,3 %). La plantilla avisa cuando se pasa de `nu×1,5 + 1/n`. `nu = 1` falla al ajustar y la
  plantilla lo bloquea antes.
- `kernel` (rbf), `gamma` (`scale`): ancho del kernel. `scale` = 1 / (n_variables × varianza de X); la plantilla
  guarda el `gamma` efectivo (`gamma_effective`) en `extra`. `gamma` muy alto = sobreajuste (marca casi todo);
  muy bajo = frontera casi lineal.
- `degree` (solo `poly`), `coef0` (`poly`, `sigmoid`), `tol`, `shrinking`, `cache_size`, `max_iter` (−1 = sin límite).
**Limitaciones:** lento con muchas filas (crece más que linealmente); muy sensible a `gamma` y a la escala.

### 3.4 Elliptic Envelope
**Idea.** Supone que el grueso de los datos es aproximadamente **gaussiano**, estima media y covarianza de forma
robusta (MCD) y marca lo que queda lejos de la elipse (distancia de Mahalanobis).
**Perfil:** solo numéricas, densas, escalado estándar. Categóricas y ordinales **no entran** (se informa).
**Parámetros:** `contamination` (0,05), `support_fraction` (`null` = automático; entre 0 y 1), `assume_centered`,
`store_precision`, `random_state`.
**Requisitos y avisos (`diagnose`)**, sin eliminar nunca variables:
- pocas filas respecto a variables (filas ≤ variables, o menos de 5 filas por variable),
- columnas constantes, rango de la matriz menor que el número de columnas (**colinealidad**),
- número de condición alto (> 1e8) y más de 20 variables (**alta dimensionalidad**: la covarianza se estima mal).
Si aparece alguno, el informe lo dice; qué variable quitar (si procede) lo decides tú en `columns`.
**Limitaciones:** si los datos no son aproximadamente elípticos (colas pesadas, grupos separados), marcará
demasiado. En el ejemplo recuperó las 4 filas inyectadas dentro de su top-4 (AUC 1,0) pero con
`contamination: 0.05` marcó 15, de modo que su precisión fue 0,27.

## 4. Qué hace la plantilla alrededor de cada detector

Para cada detector habilitado (`enabled: true`) y compatible:

1. **Prepara** los datos en memoria con su perfil (Fase 2). `dataset_limpio.csv` nunca se modifica. Las columnas
   auxiliares (`es_duplicado`, `__*`) y los identificadores **no** entran como variables.
2. **Valida los valores** de los parámetros contra los datos reales (`n_neighbors < n_filas`, `nu` en (0,1), etc.). Un
   valor inválido bloquea **solo a ese detector**.
3. **Ajusta** midiendo tiempo y, si `comparison.measure_memory: true`, memoria.
4. **Evalúa** (sección 7), **interpreta** (sección 5), **dibuja** (sección 6) y escribe resultados por fila con id.
5. **Guarda el modelo** con Joblib solo si puede puntuar datos nuevos (IF, One-Class SVM, Elliptic Envelope y LOF
   con `novelty: true`; **LOF `novelty: false` no se guarda**).

Archivos (en `reports/ejecucion_AAAAMMDD_HHMMSS/`; nada se sobrescribe):

| Ruta | Contenido |
|---|---|
| `anomaly_detection/anomaly_detection_summary.csv` | una fila por detector: estado, modo, nº y % de marcadas, umbral, nombre y dirección de la puntuación |
| `anomaly_detection/anomaly_detection_capabilities.csv` | qué puede hacer cada uno (puntuar datos nuevos, reutilizable…) |
| `anomaly_detection/<detector>/scores.csv` | `row_index` + id + `score`, `threshold`, `margin`, `rank`, `is_anomaly` (0/1) (**correspondencia por id**) |
| `anomaly_detection/<detector>/top_anomalies.csv` | las observaciones más anómalas con sus **valores originales** y las variables que destacan |
| `anomaly_detection/<detector>/variable_differences.csv` | diferencias marcadas vs. normales por variable |
| `anomaly_detection/<detector>/informe.md` | informe en texto (**sin ids ni valores de filas**) |
| `anomaly_detection/<detector>/params_used.json` | parámetros efectivos y los que se forzaron |
| `metrics/anomaly_detection_metrics.csv` | todas las medidas con su estado (`calculada`, `no_calculada`, `no_aplica`) y su motivo |
| `comparison/informe_comparacion_anomalias.md` y `anomaly_*.csv` | comparación (Jaccard, top-k, correlación de rangos, consenso, métricas externas) |
| `enriched_dataset/anomaly_flags_scores.csv` | **tu dataset limpio completo** + por detector las columnas `<detector>_score`, `<detector>_is_anomaly` y `<detector>_rank` |
| `visualizations/anomaly_detection/` y `visualizations/comparison/anomaly_*.png` | gráficos |
| `models/ejecucion_*/anomaly_<detector>.joblib` | modelo reutilizable (carpeta `models/` del proyecto) |

## 5. Interpretación con valores reales

- **Cuántas** marcadas y qué porcentaje.
- **Top-N** observaciones más anómalas con id y valores originales (`top_anomalies.csv`).
- **Variables que más diferencian** (descriptivo): numéricas con diferencia estandarizada
  `d = (media marcadas − media normales) / desviación de las normales`; categóricas y ordinales con V de Cramér y
  la categoría más sobrerrepresentada. Las ordinales se tratan como categorías: **no se inventa un orden**.
- **Variables destacadas por fila:** z robusta alta frente a las normales, o categorías muy raras entre ellas.
- Con muy pocas marcadas (< 5) las diferencias son inestables y el informe lo advierte. Una anomalía puede ser una
  **combinación** de variables corriente por separado.

## 6. Gráficos

Distribución de puntuaciones (con el umbral), puntuaciones ordenadas, dispersión 2D (PCA de la matriz preparada;
*solo para dibujar*: el detector usó el espacio completo), variables que más diferencian, y entre detectores:
cuántas marcó cada uno y mapas de acuerdo (Jaccard, top-k). Las marcadas se distinguen por **color y por forma**
(marcador/rayado), no solo por color.

## 7. Evaluación

**Siempre (sin etiquetas):** nº y % de marcadas, fracción de puntuaciones empatadas y cuantiles de la puntuación. Avisos:
si se marca más del `max_flagged_pct_warning` (30 %) o ninguna fila.

**Con etiqueta de referencia (opcional).** Solo si en `evaluation.anomaly_detection.reference_label_column` indicas una
columna con la verdad (p. ej. `__atipico` en el ejemplo, `reference_label_positive: 1`):
- La etiqueta **nunca** se usa para entrenar y **se bloquea** si por error coincide con una variable usada (sería
  circular). Se usa **después** del ajuste.
- Se calculan ROC-AUC y *average precision* (con la puntuación, sin invertir su dirección), y precisión, exhaustividad,
  F1, matriz de confusión y precisión en el top-k (con la etiqueta del detector). Con una sola clase en la referencia,
  quedan `no_calculada` con el motivo.
- **Cuidado:** una etiqueta de referencia suele ser incompleta; "falso positivo" puede ser una anomalía real que nadie
  etiquetó. No lo interpretes como fraude ni error.

## 8. Cómo puntuar datos nuevos

```python
from pathlib import Path
from src.algorithms.persistence import load_model_bundle, score_new
bundle = load_model_bundle(Path("models/ejecucion_AAAAMMDD_HHMMSS/anomaly_isolation_forest.joblib"))
res = score_new(bundle, df_nuevo)          # df_nuevo con las mismas columnas que el dataset limpio
res["scores"], res["is_anomaly"], res["margin"]
```
Aplica la **misma** preparación ajustada con los datos originales (sin reajustar). Con categorías nunca vistas, si
`handle_unknown: ignore` (valor por defecto) todas las columnas One-Hot de esa variable valen 0; con `error` se detiene. Un detector que no admite datos nuevos
(LOF `novelty: false`) lo dice con un mensaje; no se inventa el método.

## 9. Limitaciones generales

- Marcar `contamination` o `nu` como "proporción real de anomalías" es una **suposición tuya**, no un hecho de los datos.
- Los cuatro detectores discrepan mucho entre sí (en el ejemplo, Jaccard entre 0,03 y 0,27): cada uno busca un tipo
  distinto de rareza. Que coincidan varios es un indicio útil, no una prueba.
- Escalas muy distintas, duplicados, constantes y variables irrelevantes alteran las distancias. La plantilla no las
  corrige: te avisa.
- No se evaluó estabilidad con distintas semillas (Fase 6).
