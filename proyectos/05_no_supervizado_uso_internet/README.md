# unsupervised_ml_template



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


