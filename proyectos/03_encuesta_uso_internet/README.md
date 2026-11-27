# Plantilla EDA (Exploratory Data Analysis)

Plantilla profesional, modular y reproducible en Python para el **Análisis Exploratorio de Datos** de archivos tabulares locales. Corre en una laptop con Windows 10/11, sin servicios en la nube, bases de datos ni APIs.

## 1. Qué hace

Dado un archivo CSV, Excel o Parquet y un archivo de configuración YAML, la plantilla:

1. **Carga** el archivo y registra ruta, formato, filas y columnas en el log.
2. **Valida** el dataset (columnas obligatorias/prohibidas, tipos, nulos, llaves únicas, rangos, categorías permitidas, fechas). Si algo falla, **no continúa** y dice exactamente qué columna, regla y valor causaron el error.
3. **Analiza**: resumen general, nulos, duplicados, variables numéricas, categóricas, fechas, correlaciones y outliers.
4. **Guarda** figuras (`outputs/figures`), tablas CSV (`outputs/tables`) y reportes (`outputs/reports`).
5. **Genera un reporte** Markdown y HTML (tema claro/oscuro, figuras incrustadas). Los "Hallazgos automáticos" y las "Recomendaciones preliminares" son opcionales (`report.include_findings` / `report.include_recommendations`, desactivados por defecto).
6. Opcionalmente genera un reporte `ydata-profiling`.

> **Es un EDA, no una limpieza:** nunca elimina duplicados ni outliers ni modifica el archivo original. Solo los identifica y documenta.

## 2. Fase de CRISP-DM

Corresponde a **Data Understanding** (comprensión de los datos): describir, explorar y verificar la calidad de los datos. Sus hallazgos alimentan la fase siguiente, **Data Preparation**.

## 3. Formatos de archivo soportados

| Formato | Extensión | Opciones configurables (YAML) |
|---|---|---|
| CSV | `.csv` | `separator`, `encoding`, `decimal` |
| Excel | `.xlsx` | `sheet_name` (índice o nombre) |
| Parquet | `.parquet` | `engine` |

La extensión del archivo debe coincidir con `dataset.format`. Cualquier otro formato (JSON, `.xls`, SQL, URLs, S3, Google Drive, Azure…) produce un error claro y explicativo.

## 4. Tipos de datos soportados

Datos **tabulares estructurados**, clasificados automáticamente en: numéricos, categóricos, booleanos, fecha y texto. No se soportan imágenes, audio, video, texto no estructurado ni datos en streaming.

## 5. Instalación en Windows

Requisitos: **Python 3.10, 3.11 o 3.12** (recomendado 3.11 o 3.12; `ydata-profiling` aún no soporta Python 3.13). Descarga Python desde python.org y marca *Add python.exe to PATH*.

```powershell
# Desde la carpeta eda_template
py -3.12 -m venv .venv
```

### Activar el entorno virtual

```powershell
# PowerShell
.venv\Scripts\Activate.ps1
# Si PowerShell bloquea la ejecución de scripts, habilítalos solo para esta sesión:
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# CMD
.venv\Scripts\activate.bat
```

Sabrás que está activo porque verás `(.venv)` al inicio de la línea.

### Instalar dependencias

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Verificar la instalación

```powershell
python -m pytest -v
```

## 6. Cómo ejecutar

```powershell
python main.py --config config/default.yaml
python main.py --config config/example_sales.yaml
```

Prueba rápida con el dataset de ejemplo incluido (ventas sintéticas con nulos, duplicados, outliers y fechas inválidas a propósito):

```powershell
python main.py --config config/example_sales.yaml
```

Resultados:

| Qué | Dónde |
|---|---|
| Reporte Markdown | `outputs/reports/eda_report.md` |
| Reporte HTML (un solo archivo, con figuras incrustadas) | `outputs/reports/eda_report.html` |
| Figuras (**un gráfico por imagen**: histograma, boxplot y densidad; evolución, año, mes, día de la semana y hora; boxplot de outliers por variable) | `outputs/figures/` |
| Tablas CSV (abren bien en Excel) | `outputs/tables/` |
| Log de ejecución | `outputs/eda.log` |

Si dos columnas generan el mismo nombre de archivo (por ejemplo `a/b` y `a_b`), la plantilla agrega un sufijo (`_2`, `_3`…) para no sobrescribir figuras ni tablas. Las columnas booleanas se analizan junto con las categóricas.

Códigos de salida: `0` correcto, `2` error de configuración, `3` error al cargar el dataset, `4` falló la validación, `1` error inesperado.

## 7. Cómo cambiar el dataset

1. Copia tu archivo a `data/raw/` (esa carpeta no se sube a Git).
2. Crea tu propia configuración: copia `config/example_sales.yaml` a `config/mi_proyecto.yaml`.
3. Edita al menos `dataset.path` y `dataset.format`:

```yaml
dataset:
  path: "data/raw/clientes.xlsx"
  format: "xlsx"
  excel_options:
    sheet_name: "Hoja1"
```

4. Ejecuta `python main.py --config config/mi_proyecto.yaml`.

Tu YAML **solo necesita contener lo que cambia**: se fusiona automáticamente sobre `config/default.yaml`.

Notas para Windows: las rutas relativas se leen desde la raíz del proyecto. Usa `/` (`data/raw/ventas.csv`) o comillas simples para rutas absolutas (`'C:\Datos\ventas.csv'`). Cierra el archivo en Excel antes de ejecutar.

## 8. Cómo cambiar los parámetros del análisis

Todo está en el YAML (ver comentarios en `config/default.yaml`). Los más usados:

| Quiero… | Parámetro |
|---|---|
| Desactivar la validación | `validation.enabled: false` |
| Exigir columnas / tipos / rangos | `validation.required_columns`, `expected_types`, `numeric_ranges`, `allowed_categories` |
| Tolerar un máximo de nulos | `validation.max_missing_percentage` (global o por columna) |
| Excluir IDs de los análisis numéricos | `analysis.exclude_columns: [order_id]` |
| Duplicados por llave | `analysis.duplicates.key_columns: [order_id]` |
| Outliers por z-score | `analysis.numeric.outlier_method: "zscore"` y `zscore_threshold` |
| Más/menos sensibilidad en IQR | `analysis.numeric.iqr_factor` |
| Correlación de Spearman | `analysis.correlation.method: "spearman"` |
| Umbral de correlación alta | `analysis.correlation.high_correlation_threshold` |
| Categorías raras | `analysis.categorical.rare_category_threshold` |
| Forzar columnas de fecha | `analysis.datetime.date_columns: [order_date]` |
| Umbrales de los hallazgos | `analysis.findings.*` |
| Incluir hallazgos / recomendaciones en el reporte | `report.include_findings`, `report.include_recommendations` (por defecto `false`) |
| Tema inicial del HTML | `report.html_theme: "auto"` (o `light` / `dark`) |
| Apagar un análisis | `analysis.<nombre>.enabled: false` |
| No guardar CSV | `outputs.save_csv_tables: false` |
| Reporte ydata-profiling | `profiling.enabled: true` |


## 8b. Trabajar con datos crudos (valores sucios)

La **validación** (`validation.*`) es estricta a propósito: si pides `expected_types: {edad: int}` y la columna trae `"cincuenta"`, se detiene y te dice por qué. Con un dataset crudo tienes dos caminos:

1. **Validación de calidad como diagnóstico:** deja `validation.enabled: false` (o quita `expected_types`, `numeric_ranges` y `date_columns`) y deja que el reporte documente los problemas.
2. **Convertir columnas sucias para analizarlas:** lista las columnas que deberían ser numéricas en `analysis.numeric.coerce_columns`. Lo que no se pueda convertir (`"cincuenta"`, `"N/D"`, `"Bs 120,50"`) queda como nulo **solo en la copia de análisis** y se documenta en el reporte y en `outputs/tables/numeric_conversion_invalid.csv`. Para fechas usa `analysis.datetime.date_columns`.

```yaml
validation:
  enabled: false
analysis:
  exclude_columns: [id_venta]
  numeric:
    coerce_columns: [edad_cliente, cantidad, precio_unitario_bs, total_venta_bs]
  datetime:
    date_columns: [fecha_venta]
```

Si repites una clave en el YAML (dos bloques `numeric:`, por ejemplo), la plantilla se detiene con un error en lugar de usar solo el último bloque en silencio.

## 8c. Datasets anchos (encuestas con cientos de columnas)

Para encuestas con muchas columnas, valores como `NS/NR` y columnas vacías:

```yaml
dataset:
  csv_options:
    encoding: "utf-8-sig"          # CSV exportado desde Excel con BOM
    na_values: ["NS/NR", "NSNR"]   # marcadores que deben tratarse como nulo
analysis:
  skip_empty_columns: true         # omite columnas 100% nulas (se listan en el reporte)
  exclude_columns: [id_boleta, ponderador_poblacion_total]
  numeric:     {max_plots: 15}     # gráficos solo para las primeras N variables (las tablas incluyen todas)
  categorical: {max_plots: 15}
```

Con 451 columnas y ~5 500 filas, la plantilla tarda unos 27 s y genera un HTML de ~13 MB con `max_plots: 15` (54 s y ~20 MB con 50). Los análisis **no aplican ponderadores muestrales** y tratan cada columna de respuesta múltiple (`_02`, `_03`…) como una variable independiente.

## 9. Cómo interpretar el reporte

Cada reporte abre con la fecha de ejecución, la ruta del dataset, el formato y sus dimensiones, y sigue este orden:

1. **Resumen general:** tamaño, memoria, tipos de columnas, primeras/últimas filas y estadísticos.
2. **Calidad de datos:** indicadores clave (validación, filas completas, duplicados, columnas constantes).
3. **Valores nulos:** tabla por columna, mapa de calor (azul oscuro = nulo; si hay muchas filas se muestra una muestra uniforme) y barras de porcentaje.
4. **Duplicados:** por fila completa y por llave; se cuentan las copias *adicionales* (todas menos la primera).
5. **Variables numéricas:** cada variable tiene su histograma, su boxplot y (si tiene suficientes valores distintos) su gráfico de densidad, como **imágenes separadas** de tamaño completo. `skewness` > 0 indica cola a la derecha; `kurtosis` es el *exceso* de curtosis (0 = normal). Los porcentajes de ceros y negativos se calculan sobre valores no nulos.
6. **Variables categóricas:** categorías únicas, más y menos frecuentes, categorías raras.
7. **Variables de fecha:** rango, registros por año/mes/día/hora, evolución y fechas inválidas.
8. **Correlaciones:** pares con |r| ≥ umbral. Correlación alta entre predictores sugiere multicolinealidad.
9. **Outliers:** límites, cantidad y porcentaje. Un outlier estadístico **no es necesariamente un error**: investígalo antes de decidir.
10. **Hallazgos automáticos** *(opcional, desactivado por defecto)*: mensajes ordenados por severidad (ALTA, MEDIA, BAJA, INFO). Actívalo con `report.include_findings: true`.
11. **Recomendaciones preliminares** *(opcional, desactivado por defecto)* para la preparación de datos. Actívalo con `report.include_recommendations: true`.

**Tema del reporte HTML:** usa colores suaves y tiene tema claro y oscuro. El botón de la esquina superior derecha alterna entre *automático* (sigue la configuración de tu sistema), *claro* y *oscuro*, y el navegador recuerda tu elección. El tema inicial se define con `report.html_theme`.

## 10. Cómo agregar un nuevo tipo de análisis

1. Crea `src/analysis/mi_analisis.py` con funciones puras (calculan) y una `run_mi_analisis(df, cfg, outputs)` que guarde tablas/figuras con `persist_table` / `persist_figure` y devuelva un `dict`.
2. Añade su sección al YAML: `analysis.mi_analisis: {enabled: true, ...}`.
3. Llámalo en `run_analyses` de `main.py`, con `enabled("mi_analisis", "mi_analisis")` y `_run_step(...)`.
4. Muéstralo en el reporte en `build_report_sections` (`src/reporting/markdown_report.py`) y, si quieres un hallazgo automático, en `generate_findings`. El HTML hereda el cambio automáticamente.
5. Añade tests en `tests/`.

## 11. Cómo agregar un nuevo formato en el futuro

1. En `src/data/loaders.py`: añade el formato a `SUPPORTED_FORMATS`, sus extensiones a `FORMAT_EXTENSIONS`, una función `_read_<formato>(path, options)` y regístrala en `_READERS` junto con el nombre de su sección de opciones.
2. En `config/default.yaml`: añade `dataset.<formato>_options` con sus opciones.
3. En `config_loader.validate_config_schema`: valida la nueva sección si lo necesitas.
4. Añade un test de carga en `tests/test_loaders.py` y el nuevo formato a esta documentación.

## 12. Limitaciones actuales

- Solo archivos locales **CSV, XLSX y Parquet** (no `.xls`, JSON, SQL, APIs, nube ni streaming).
- Se carga el dataset completo en memoria: para archivos mayores que la RAM disponible, usa un muestreo previo.
- Excel: se lee una sola hoja por ejecución.
- La detección de columnas de fecha en texto es heurística; fuerza las ambiguas con `analysis.datetime.date_columns`.
- Los gráficos individuales se limitan a `analysis.numeric.max_plots` variables (50 por defecto).
- El reporte está en español.
- `ydata-profiling` limita Python a ≤ 3.12 y puede tardar en datasets grandes (usa `minimal: true`).

## 13. Estructura del proyecto

```
eda_template/
├── config/
│   ├── default.yaml            # configuración base (todos los parámetros)
│   └── example_sales.yaml      # ejemplo para un dataset de ventas
├── data/
│   ├── raw/                    # tus datos (ignorados por Git)
│   └── samples/                # datasets de ejemplo (sales_sample.csv)
├── notebooks/
│   └── 01_eda_exploration.ipynb   # ejecuta y presenta; la lógica vive en src/
├── outputs/
│   ├── figures/  reports/  tables/   # resultados generados
├── src/
│   ├── config/config_loader.py       # carga, fusión y validación del YAML
│   ├── data/loaders.py               # carga CSV / Excel / Parquet
│   ├── data/validators.py            # validaciones previas al EDA
│   ├── analysis/                     # overview, missing, duplicates, numeric,
│   │                                 # categorical, datetime, correlation, outliers
│   ├── visualization/                # plots.py (primitivas), report_plots.py
│   ├── reporting/                    # markdown_report.py, html_report.py
│   └── utils/                        # logger.py, file_utils.py
├── tests/                            # pytest (datasets sintéticos, sin internet)
├── main.py                           # punto de entrada
├── requirements.txt
├── CLAUDE.md
└── README.md
```

### Notebook

El notebook usa las mismas funciones que `main.py`. Para abrirlo instala Jupyter (no es parte de las dependencias obligatorias): `pip install jupyterlab` y luego `jupyter lab`.
