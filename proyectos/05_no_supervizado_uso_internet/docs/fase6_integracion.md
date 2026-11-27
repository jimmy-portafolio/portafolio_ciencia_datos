# Fase 6: integración y cierre

Esta guía explica lo último que añade la plantilla: **estabilidad**, **barridos de k y de componentes**, el **dataset enriquecido único**, la **comparación general entre familias**, la **exportación** (CSV, Excel, Parquet) y la **trazabilidad** (`run_manifest.json`). Léela antes de interpretar `comparison/informe_comparacion_general.md`.

Todo se activa o apaga en `config/settings.yaml` (cada clave tiene su comentario). Nada de esto modifica tu dataset ni elimina filas.

---

## 1. Estabilidad frente a la semilla

**Pregunta que responde:** «si repito el algoritmo con otra semilla aleatoria, ¿obtengo lo mismo?»

**Cómo lo hace.** Para cada algoritmo que ya se ajustó bien, la plantilla lo vuelve a ajustar `stability.n_runs` veces (por defecto 5) con semillas distintas, sobre **la misma matriz preparada y los mismos parámetros** que en la ejecución principal. Solo cambia la semilla. (Si tu YAML fija `random_state`, la repetición lo libera: si no, todas las repeticiones saldrían iguales y la prueba no serviría.) Con `stability.seeds` puedes dar tu propia lista.

**Límite de tiempo.** Si el ajuste principal de un algoritmo tardó más de `stability.max_fit_seconds` (30 s por defecto), **no se repite** (cinco repeticiones multiplicarían el tiempo) y se informa como «no ejecutada» con el motivo. Súbelo si quieres repetirlo igual.

**Algoritmos deterministas.** Si la biblioteca no tiene parámetro de semilla (DBSCAN, LOF, One-Class SVM…), el resultado no puede cambiar con la semilla: se informa como `determinista` y **no se repite**. También son insensibles a la semilla t-SNE con `init: pca` y NMF con `nndsvda`: saldrá «alta» y es correcto.

**Qué se compara entre repeticiones (siempre de dos en dos):**

| Familia | Medida principal | Qué significa |
|---|---|---|
| Clustering | **ARI** (y NMI) | 1 = mismos grupos; ≈0 = tan distintos como el azar. El ruido (-1) se excluye. |
| Reducción | **Solapamiento de vecinos** y Procrustes | ¿los mismos puntos siguen siendo vecinos? Los ejes no se comparan directamente porque pueden girar o invertirse. |
| Anomalías | **Jaccard** de las filas marcadas, Spearman, solapamiento top-k | ¿se marcan las mismas filas? |

**Niveles `alta` / `moderada` / `baja`.** Se asignan con `stability.high_agreement` (0.9) y `stability.low_agreement` (0.7). Son **descriptivos**, no un veredicto.

> **Estabilidad no es calidad.** Un resultado puede ser estable y malo (por ejemplo, K-means con k mal elegido sale siempre igual), o variable y útil. La estabilidad solo te dice cuánto del resultado depende del azar.

**Archivos:** `stability/stability_summary.csv`, `stability/informe_estabilidad.md`, `stability/<familia>/<algoritmo>/{runs,pairs,summary}.csv`, `metrics/stability_metrics.csv` y gráficos en `visualizations/stability/`. En anomalías, `flag_frequency.csv` indica **en cuántas repeticiones** se marcó cada fila (lleva identificadores, como todo archivo por fila).

**Ejemplo (dataset sintético incluido):** Isolation Forest marcó conjuntos de filas distintos según la semilla (Jaccard medio ≈ 0.51, nivel *baja*): sus anomalías «de borde» dependen del azar. Elliptic Envelope salió *alta* (≈ 0.93). Con parámetros por defecto, K-means, PCA, t-SNE, NMF y TruncatedSVD dieron resultados idénticos con todas las semillas.

---

## 2. Barridos de k y de n_components

**Pregunta que responde:** «¿cómo cambian las medidas si pruebo otros valores de k (grupos) o de n_components?»

Se ajusta el mismo algoritmo, con la misma preparación, semilla y parámetros, variando **solo** ese número (`sweeps.k_min`…`sweeps.k_max` en clustering; `1…sweeps.n_components_max` en reducción).

| Qué se barre | Qué NO se barre |
|---|---|
| K-means, K-Prototypes, K-Modes, jerárquico, BIRCH (`n_clusters`), GMM (`n_components`), PCA, TruncatedSVD, NMF | DBSCAN y HDBSCAN (no tienen k), t-SNE y UMAP (la dimensión es para visualizar) y los detectores de anomalías |

Igual que en la estabilidad, un algoritmo cuyo ajuste principal tardó más de `sweeps.max_fit_seconds` (30 s) no se barre y se informa el motivo.

**El informe no elige ningún valor.** Muestra las curvas y dónde alcanza cada medida su valor más favorable **como dato descriptivo**; las medidas se contradicen a menudo. La inercia/coste siempre baja al subir k, así que no decide por sí sola (busca un «codo»). En reducción se muestran los componentes necesarios para llegar a 80 %, 90 % y 95 % de varianza y se recuerda el compromiso: más componentes conservan más información, pero resumen menos.

**Archivos:** `sweeps/sweeps_summary.csv`, `sweeps/informe_barridos.md`, `sweeps/<familia>/<algoritmo>_sweep.csv` y `visualizations/sweeps/sweep_<algoritmo>.png`.

---

## 3. Dataset enriquecido único

`export/dataset_enriquecido.csv` es **tu dataset limpio + los resultados de todos los algoritmos** en un solo archivo:

* Todas tus columnas originales, **sin cambios** y en su orden (nunca se sustituyen por las columnas escaladas o codificadas).
* Clustering: `cluster_<algoritmo>` (`-1` = ruido) y, si existe, `cluster_<algoritmo>_membership`.
* Reducción: `<método>_dim_1 … <método>_dim_k`.
* Anomalías: `<detector>_score`, `<detector>_rank`, `<detector>_is_anomaly`; con 2 o más detectores, `n_detectors_flagged` y `flagged_by`.
* `row_index` (posición de la fila en **esta** ejecución) y `run_id` (qué ejecución lo produjo).

**Se une por identificador, nunca por el orden de los archivos.** Cada archivo de resultados trae las columnas identificadoras; la plantilla construye una clave por fila, comprueba que **todas** existen en el dataset y que no hay repetidas, y asigna cada resultado a su fila por esa clave. Si no hay identificadores únicos usa `row_index` (y lo avisa). Un archivo cuya correspondencia **no se puede verificar no se une** (queda anotado en `run_manifest.json` y en el log) en lugar de unirse a ciegas.

`export/column_dictionary.csv` explica de dónde sale cada columna: original o resultado, algoritmo, modelo guardado y dirección de las puntuaciones (en esta plantilla, **más bajo = más anómalo**; no se compara entre detectores).

> **Privacidad.** Este archivo contiene tus datos e identificadores, como todo archivo por fila. Protégelo igual que tu dataset. Los `.md`, los logs y el manifiesto **no** contienen valores de filas.

---

## 4. Comparación general entre familias

`comparison/informe_comparacion_general.md` junta todo en un solo informe:

1. **Avisos de comparabilidad.** Qué escalados, codificaciones, variables y espacios distintos se usaron, y por qué eso hace que dos resultados no sean directamente comparables. También lista las columnas que **ningún** algoritmo usó.
2. **Qué se ejecutó.** Una tabla por familia: estado, resultado, preparación, columnas, tiempo, y si el algoritmo procesa datos nuevos o guarda modelo.
3. **Grupos × anomalías (descriptivo).** Por cada algoritmo de clustering y cada detector: cuántas filas marcadas hay dentro de cada grupo. Para DBSCAN/HDBSCAN, cuánto coincide el **ruido** con las filas marcadas (Jaccard).
4. **Resumen de estabilidad y de barridos**, con enlace a sus informes.

Archivos de apoyo (sin identificadores ni valores de filas): `general_overview.csv`, `general_variables_used.csv` (matriz algoritmo × variable), `general_cluster_anomaly.csv`, `general_noise_vs_flagged.csv`.

**Qué NO hace, a propósito:**

* **No elige un «mejor modelo»**, ni dentro de una familia ni entre familias. Una métrica sola no basta, y las métricas de familias distintas miden cosas distintas (cohesión de grupos, fidelidad de una representación, rareza de una fila).
* No promedia ni suma puntuaciones de algoritmos distintos.
* No dice que una fila marcada sea un error o un fraude, ni propone eliminarla. **Marcar no es eliminar.**

---

## 5. Exportación

Todo en `export/`. Cada formato se apaga con su clave en la sección `export` del YAML.

| Archivo | Contenido | ¿Lleva filas? |
|---|---|---|
| `dataset_enriquecido.csv` | dataset + resultados (UTF-8) | **Sí** |
| `column_dictionary.csv` | de dónde sale cada columna | No |
| `dataset_enriquecido.parquet` | lo mismo en Parquet (necesita `pyarrow`; si falta se avisa y se omite) | **Sí** |
| `dataset_enriquecido.xlsx` | lo mismo en Excel, **solo si cabe** en `export.excel_dataset_max_rows` (100 000 por defecto; Excel admite 1 048 576 filas) | **Sí** |
| `resumen_resultados.xlsx` | panorama, métricas por familia, estabilidad, barridos, variables usadas, grupos × anomalías y avisos | No |

**Cuidados con Excel (ya incluidos):**

* Un texto que empiece por `=`, `+`, `-` o `@` se escribe **siempre como texto**, nunca como fórmula. Así un valor de tus datos no puede ejecutarse al abrir el archivo (inyección de fórmulas).
* Los identificadores se guardan como texto, así que **no pierden los ceros a la izquierda**.
* Los nombres de hoja se recortan a 31 caracteres y no repiten.

Para datasets grandes usa el CSV o el Parquet; Excel no está pensado para eso.

---

## 6. Trazabilidad

`run_manifest.json` (se escribe al final) es la «ficha técnica» de la ejecución. Contiene solo **metadatos**:

* archivo de entrada, nombre, filas, columnas y **hash SHA-256**;
* columnas usadas para modelar, identificadores y excluidas;
* fecha, copia de la configuración y su hash, semilla;
* versiones de Python y de las bibliotecas;
* por algoritmo: estado, **parámetros configurados**, **variables originales usadas** y perfil de preparación;
* semillas de la estabilidad, resumen de barridos, estado de cada exportación y cómo se unió el dataset enriquecido;
* **modelos guardados con su hash**;
* **todos los archivos generados con tamaño y hash** (los de más de `tracking.max_hash_file_mb` se listan sin hash);
* si indicaste `input.preproc_run_dir`: la versión y el hash de la configuración de `preproc_template`.

**Para qué sirve:** comprobar meses después que un resultado salió de *este* dataset, *esta* configuración y *estas* versiones, y detectar si alguien modificó un archivo de resultados (`verify_manifest`, ver `src/tracking/experiment_tracking.py`).

**Ver ejecuciones anteriores:**

```powershell
python main.py --list-runs
```

Muestra una tabla (ejecución, dataset, filas, semilla, algoritmos ajustados, versión) leyendo los `run_info.json`. No ejecuta nada y no modifica nada.

**Nunca se sobrescribe una ejecución anterior:** cada una tiene su carpeta (`ejecucion_AAAAMMDD_HHMMSS`) y su carpeta de modelos.

---

## 7. Límites que conviene recordar

* **Estabilidad ≠ calidad**; **barrido ≠ recomendación**; **comparación ≠ ranking**.
* Las puntuaciones de anomalía **no son comparables** entre detectores (cada uno usa su propia escala).
* Los algoritmos sin `predict`/`transform` (DBSCAN, HDBSCAN, jerárquico, t-SNE, LOF con `novelty=false`) **no procesan datos nuevos**; la plantilla no inventa un método para ello.
* `row_index` solo identifica la fila dentro de una ejecución. Para cruzar con otras fuentes usa tus identificadores.
* El informe de grupos × anomalías es **descriptivo**; un grupo con pocas filas da porcentajes muy inestables (la plantilla lo avisa por debajo de 5 filas).
