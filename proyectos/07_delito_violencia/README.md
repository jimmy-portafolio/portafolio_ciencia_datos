# Plantilla EDA (Exploratory Data Analysis)

Plantilla profesional, modular y reproducible en Python para el **Análisis Exploratorio de Datos** de archivos tabulares locales. Corre en una laptop con Windows 10/11, sin servicios en la nube, bases de datos ni APIs.

## 1. Qué hace

Dado un archivo CSV, Excel o Parquet y un archivo de configuración YAML, la plantilla:

1. **Carga** el archivo y registra ruta, formato, filas y columnas en el log.
2. **Valida** el dataset (columnas obligatorias/prohibidas, tipos, nulos, llaves únicas, rangos, categorías permitidas, fechas). Si algo falla, **no continúa** y dice exactamente qué columna, regla y valor causaron el error.
3. **Analiza**: resumen general, nulos, duplicados, variables numéricas, categóricas, fechas, correlaciones y outliers.
4. **Guarda** figuras (`outputs/figures`), tablas CSV (`outputs/tables`) y reportes (`outputs/reports`).
5. **Genera un reporte** Markdown y HTML (tema claro/oscuro, figuras incrustadas). Los "Hallazgos automáticos" y las "Recomendaciones preliminares" son opcionales (`report.include_findings` / `report.include_recommendations`, desactivados por defecto).
6. **Genera un dashboard interactivo** (`outputs/reports/eda_dashboard.html`): un solo archivo, sin internet, que se adapta a cualquier dataset (ver sección 9b).
7. Opcionalmente genera un reporte `ydata-profiling`.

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
| Orden día/mes de las fechas de texto | `analysis.datetime.dayfirst: true` (día primero) / `false` / `"auto"` |
| Umbrales de los hallazgos | `analysis.findings.*` |
| Incluir hallazgos / recomendaciones en el reporte | `report.include_findings`, `report.include_recommendations` (por defecto `false`) |
| Tema inicial del HTML | `report.html_theme: "auto"` (o `light` / `dark`) |
| Apagar un análisis | `analysis.<nombre>.enabled: false` |
| No guardar CSV | `outputs.save_csv_tables: false` |
| Reporte ydata-profiling | `profiling.enabled: true` |


## 8b. Dataset crudo: qué editar en el YAML

Un dataset **crudo** es el que aún no pasó por preprocesamiento: puede traer texto en columnas numéricas (`"cincuenta"`, `"N/D"`, `"Bs 120,50"`), fechas como texto, ids repetidos, columnas vacías o códigos de "sin dato" (`999`, `"NS/NR"`). La plantilla **no limpia nada**: convierte solo en una copia de análisis y documenta lo que encuentra.

> **Dos plantillas YAML listas para usar** (solo cambias la ruta del archivo):
> - `config/plantilla_crudo.yaml`: validación apagada, `na_values` estándar, columnas vacías omitidas, correlación Spearman. Las opciones que dependen de tus columnas están comentadas para descomentarlas **después** de la primera corrida.
> - `config/plantilla_limpio.yaml`: validación encendida (máx. 5 % de nulos y reglas por columna comentadas), alertas más estrictas y correlación Pearson.
>
> **¿Debo saber qué columnas están vacías o tienen nulos?** No. Los nulos y las columnas vacías se detectan y se reportan solos (`skip_empty_columns: true`). Solo hay que escribir en el YAML lo que la plantilla no puede adivinar: ids a excluir, columnas numéricas escritas como texto, llaves únicas y valores que significan "sin dato". Si escribes un nombre que no existe, la plantilla avisa en el log y sigue; solo `duplicates.key_columns` falla con un mensaje claro que lista las columnas disponibles.

### Paso a paso

1. **Copia** el archivo a `data/raw/` y crea tu YAML (parte de `config/default.yaml`; solo escribe lo que cambia).
2. **Primera corrida de diagnóstico:** pon la ruta del archivo y `validation.enabled: false`. Así la plantilla no se detiene y el reporte te muestra los problemas.
3. **Revisa** el reporte y el dashboard (pestaña *Calidad*) y la tabla `outputs/tables/numeric_conversion_invalid.csv`.
4. **Ajusta el YAML** con la tabla de abajo y vuelve a correr.
5. **Cuando el dataset ya esté estable**, puedes volver a activar la validación con reglas (`required_columns`, `expected_types`, `numeric_ranges`) como red de seguridad.

### Qué editar según lo que veas

| Lo que ves en el archivo | Qué editar en el YAML |
|---|---|
| Una columna numérica tiene texto (`"cincuenta"`, `"N/D"`, `"Bs 120,50"`) y aparece como texto/categórica | Agrégala a `analysis.numeric.coerce_columns`. Lo que no se pueda convertir queda como nulo en la copia y se documenta. |
| "Sin dato" escrito de otra forma (`NA`, `-`, `999`, `NS/NR`) | Lista esos valores en `dataset.csv_options.na_values` (o `excel_options.na_values`). Ojo: se aplica a **todas** las columnas. |
| Las fechas vienen como texto (`"2024-07-21 17:36:42"`) | Agrégalas a `analysis.datetime.date_columns` (nunca a `coerce_columns`). |
| Hay identificadores (id, nombre, correo, documento) | Agrégalos a `analysis.exclude_columns` para que no se analicen como variables. |
| Hay ids repetidos o filas duplicadas por llave | `analysis.duplicates.key_columns: [id]` (el id debe seguir existiendo; no lo excluyas de otra forma que impida leerlo). |
| Hay columnas 100 % vacías | Nada: `analysis.skip_empty_columns: true` ya las omite y las lista. |
| Solo te interesan algunas columnas (encuestas anchas) | `dataset.use_columns: [col1, col2, ...]` (ver sección 8c). |
| El separador o los decimales no se leen bien (Excel en español guarda con `;` y coma decimal) | `dataset.csv_options.separator`, `encoding` y `decimal` (por ejemplo `";"`, `"latin-1"`, `","`). Si el CSV se lee como una sola columna, la plantilla se detiene con un error que indica el separador probable. |
| Fechas como `03/04/2024` (¿3 de abril o 4 de marzo?) | `analysis.datetime.dayfirst`: `true` = día/mes/año (lo habitual en Bolivia y Latinoamérica), `false` = mes/día, `"auto"` (por defecto) = se deduce si algún día supera 12. Si todas las fechas son ambiguas, `auto` asume mes/día y lo avisa en el log. |
| La validación detiene el análisis y quieres ver el reporte igual | `validation.enabled: false`, o quita `expected_types`, `numeric_ranges` y `date_columns` de `validation`. |
| Un cero o un valor imposible (0 en un precio, edad 999) | Déjalo: el EDA lo muestra como outlier para que decidas en preprocesamiento. Si prefieres tratarlo como nulo, ponlo en `na_values`. |

### Ejemplo (ventas crudas)

```yaml
dataset:
  path: "data/raw/ventas.csv"
  format: "csv"
  csv_options:
    separator: ","
    na_values: ["N/D", "NS/NR", "-"]      # "sin dato" escrito de otras formas

validation:
  enabled: false                          # diagnóstico: no detenerse por datos sucios

analysis:
  exclude_columns: [id_venta, nombre_cliente, correo_cliente]   # identificadores y texto libre
  duplicates:
    key_columns: [id_venta]               # detecta ids repetidos
  numeric:
    coerce_columns: [edad_cliente, cantidad, precio_unitario_bs, total_venta_bs]   # SOLO columnas numéricas escritas como texto
  datetime:
    date_columns: [fecha_venta]           # las fechas van aquí, no en coerce_columns
```

### Errores frecuentes

- **Poner una fecha en `coerce_columns`:** se ignora con un aviso (convertirla a número la destruiría). Las fechas van en `datetime.date_columns`.
- **Si el dataset ya está limpio** (todas las columnas numéricas son números), no necesitas `coerce_columns` ni desactivar la validación.
- **Escribir mal una clave del YAML** (`analisis`, `outlier_methd`): la plantilla avisa en el log con *«La clave … no existe y se ignora. ¿Quisiste decir …?»* y sigue; revisa esos avisos al empezar, porque la opción mal escrita no tiene efecto.
- **Repetir una clave del YAML** (dos bloques `numeric:`, por ejemplo): la plantilla se detiene con un error en lugar de usar solo el último bloque en silencio.
- **Nombres de columna:** deben coincidir exactamente con la cabecera del archivo (mayúsculas, espacios y acentos). Si no, el error lista las columnas disponibles.
- **Limitaciones:** no adivina separadores decimales (`"Bs 120,50"` queda como inválido), no aplica ponderadores de encuestas y no unifica variantes de "sin dato" que no hayas listado en `na_values`.

## 8b-bis. Ejemplos listos: dataset crudo vs dataset limpio

La plantilla incluye los **mismos pedidos** en dos estados, cada uno con su YAML comentado. Ábrelos lado a lado para ver qué cambia en la configuración:

| | Crudo | Limpio |
|---|---|---|
| Datos | `data/samples/pedidos_crudo.csv` (308 filas, 12 columnas) | `data/samples/pedidos_limpio.csv` (300 filas, 10 columnas) |
| YAML | `config/example_dataset_crudo.yaml` | `config/example_dataset_limpio.yaml` |
| Comando | `python main.py --config config/example_dataset_crudo.yaml` | `python main.py --config config/example_dataset_limpio.yaml` |

**Qué trae el crudo a propósito:** 8 pedidos repetidos, fechas como texto con hora y 5 `"sin fecha"`, edad con `N/D`, `NS/NR`, `"cincuenta"` y un `999`, cantidad con `"-"`, precios como `"Bs 120,50"` y 2 en cero, ciudad escrita de 3 formas (`La Paz`, `LA PAZ`, `la paz `), correos con nulos, una columna 100 % vacía y una constante.

| Parte del YAML | Dataset **crudo** | Dataset **limpio** |
|---|---|---|
| `validation.enabled` | `false` (diagnóstico: no se detiene) | `true` (red de seguridad) |
| Reglas de validación | ninguna | `required_columns`, `expected_types`, `numeric_ranges`, `allowed_categories`, `max_missing_percentage`, `key_columns`, `date_columns` |
| `csv_options.na_values` | `["N/D", "NS/NR", "-"]` | no hace falta |
| `numeric.coerce_columns` | `[edad, cantidad, precio_unitario_bs, total_bs]` | no hace falta |
| `skip_empty_columns` | `true` (omite `comentarios`) | no hace falta |
| `datetime.date_columns` | `[fecha_pedido]` (reporta las 5 inválidas) | `[fecha_pedido]` |
| `duplicates.key_columns` | `[id_pedido]` (detecta 8 repetidos) | `[id_pedido]` (0 repetidos) |
| `exclude_columns` | `[correo, cliente]` | `[id_pedido, correo, cliente]` |
| `correlation.method` | `spearman` (más robusto con valores raros) | `pearson` |

**Qué esperar al correrlos:**
- *Crudo:* termina bien y el reporte/dashboard documenta cada problema (alertas de duplicados, fechas e inválidos numéricos, tabla `outputs/tables/numeric_conversion_invalid.csv`). Los problemas **no se corrigen**: se muestran para decidir en preprocesamiento. La ciudad en 3 variantes aparece como 3 categorías distintas, y el `999` y los ceros aparecen como outliers.
- *Limpio:* pasa la validación estricta y el reporte queda casi sin alertas.
- *Prueba de contraste:* si apuntas el YAML limpio al CSV crudo, la validación lo detiene con código de salida 4 y lista cada incumplimiento. Esa es justamente su función.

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

Con 451 columnas y ~5 500 filas, la plantilla tarda unos 27 s y genera un HTML de ~13 MB con `max_plots: 15` (54 s y ~20 MB con 50). Con más de 40 columnas numéricas el mapa de correlación dibuja solo las 40 más correlacionadas (la matriz completa va en el CSV), el gráfico de nulos muestra las 40 columnas con más nulos y el mapa de nulos omite los nombres de columna si hay más de 60. Los análisis **no aplican ponderadores muestrales** y tratan cada columna de respuesta múltiple (`_02`, `_03`…) como una variable independiente.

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

## 9b. Dashboard interactivo

Además de los reportes, cada corrida genera `outputs/reports/eda_dashboard.html`. Se abre con doble clic en cualquier navegador moderno (Chrome, Edge, Firefox) y **no necesita internet ni instalar nada**: CSS, JavaScript y datos viajan dentro del mismo archivo.

**Se adapta solo al dataset.** Las pestañas aparecen únicamente si hay datos para mostrar (sin columnas de fecha no hay pestaña *Fechas*; sin variables numéricas no hay *Numéricas* ni *Relaciones*).

| Pestaña | Qué muestra |
|---|---|
| **Resumen** | Puntaje de calidad 0–100 con sus componentes, KPIs, composición de tipos de columna, alertas principales y columnas con más nulos |
| **Calidad** | Alertas filtrables por severidad (Crítica / Grave / Atención / Correcto), nulos por columna, nulos por fila y mapa de nulos |
| **Variables** | Explorador columna por columna (buscador, filtro por tipo, orden) y diccionario de datos descargable en CSV |
| **Numéricas** | Tarjeta por variable con histograma, tabla resumen y detalle con boxplot, outliers y recorte P1–P99 |
| **Categóricas** | Tarjeta por variable con sus categorías más frecuentes y tabla resumen |
| **Fechas** | Línea de tiempo con rango (todo / último año / 90 / 30 días) y agrupación (día / semana / mes / año), más estacionalidad por año, mes, día de la semana y hora |
| **Series de tiempo** | Valor de las variables numéricas a lo largo del tiempo: hasta 8 variables a la vez, frecuencia (hora / día / semana / mes / año), agregación (media, mín., máx., suma, último), media móvil, **Base 100** para comparar variables de distinta escala, tendencia (dirección, cambio, R²), volatilidad, estacionalidad (mes, día de la semana, hora) y **huecos** de fechas sin datos |
| **Relaciones** | Matriz de correlación (clic en una celda abre su dispersión), pares más relacionados y explorador de dispersión con línea de tendencia |
| **Datos** | Primeras, últimas y muestra aleatoria de filas, con búsqueda, orden, paginación y descarga CSV |
| **Metodología** | Cómo se calcula cada indicador y datos de la corrida |

**Detalles de uso**
- Cada gráfico tiene el botón **Tabla** para ver sus valores exactos.
- El botón **Auto / Claro / Oscuro** cambia el tema y se recuerda; `dashboard.default_theme` define el inicial.
- **Imprimir / PDF** usa el diálogo del navegador (con estilos de impresión).
- Se puede enlazar una vista concreta: `eda_dashboard.html#tab=variables&col=nombre_columna`.
- Accesible con teclado, con lectores de pantalla (cada gráfico tiene etiqueta y tabla equivalente) y sin depender solo del color (las severidades llevan ícono y texto).

**Configuración** (sección `dashboard:` de `config/default.yaml`): `enabled`, `title`, `default_theme`, `include_alerts`, `histogram_bins`, `top_categories`, `max_columns_profiled`, `max_correlation_columns`, `scatter_sample_size`, `scatter_max_columns`, `preview_rows`, `preview_max_columns`.

**Series de tiempo — cómo funciona y cómo configurarla.** No necesitas declarar nada: aparece sola si el dataset tiene al menos una columna de fecha (detectada automáticamente o puesta en `analysis.datetime.date_columns`) y una numérica con variación. Las fechas **no** llevan "tipo" en el YAML como las numéricas porque se detectan solas; `date_columns` solo sirve para forzar una ambigua. Opciones en `dashboard.time_series` (todas opcionales):

| Clave | Para qué sirve | Por defecto |
|---|---|---|
| `enabled` | `false` oculta la pestaña | `true` |
| `columns` | Variables concretas a graficar, p. ej. `[official_sell, blue_sell]` (vacío = las primeras numéricas) | `[]` |
| `max_columns` | Máximo de variables disponibles (1–8, una por color) | `8` |
| `max_points` | Máximo de puntos por frecuencia; bájalo si el HTML pesa mucho (30–20000) | `1000` |
| `max_date_columns` | Cuántas columnas de fecha tienen serie propia (1–5) | `2` |

Lectura correcta: los huecos se dibujan **cortados** (no se unen con una línea ni se rellenan con cero); si hay un hueco grande aparece una alerta en *Calidad*. Para comparar variables de escalas distintas usa **Base 100** (no hay doble eje). La estacionalidad se muestra solo cuando aporta información y puede reflejar la tendencia, no solo un patrón repetido. La pestaña **no** descompone ni pronostica la serie: describe lo observado. Las plantillas `plantilla_crudo.yaml` y `plantilla_limpio.yaml` traen estas opciones comentadas dentro de `dashboard:`. Para datasets muy anchos (cientos de columnas) baja `max_columns_profiled` y `preview_max_columns` para mantener el archivo liviano.

**Privacidad:** la pestaña *Datos* incluye filas reales del dataset dentro del HTML. Compártelo con el mismo cuidado que el dataset original (o pon `preview_rows` en 1, o `enabled: false`).

**Cómo se calcula el puntaje:** 40 % completitud, 20 % unicidad (filas no duplicadas), 20 % estructura (columnas ni vacías ni constantes) y 20 % atípicos. Es un indicador orientativo para comparar versiones del mismo dataset; la lista de alertas es lo que realmente guía las decisiones. Las alertas usan los umbrales de `analysis.findings`.

**Límites:** la dispersión usa una muestra reproducible; el mapa de nulos y la vista de datos muestran solo un subconjunto de filas (los KPIs y estadísticos usan todas). Si el dashboard falla por un dato inesperado, el resto de los reportes se genera igual y el error queda en el log.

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
│   ├── plantilla_crudo.yaml    # PLANTILLA para un dataset crudo (solo cambias la ruta)
│   ├── plantilla_limpio.yaml   # PLANTILLA para un dataset limpio (solo cambias la ruta)
│   ├── example_dataset_crudo.yaml    # ejemplo completo con data/samples/pedidos_crudo.csv
│   ├── example_dataset_limpio.yaml   # ejemplo completo con data/samples/pedidos_limpio.csv
│   └── example_sales.yaml      # ejemplo para un dataset de ventas
├── data/
│   ├── raw/                    # tus datos crudos (ignorados por Git)
│   ├── processed/              # tus datos limpios (ignorados por Git)
│   └── samples/                # datasets de ejemplo (sales_sample, pedidos_crudo, pedidos_limpio)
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
│   ├── reporting/                    # markdown_report.py, html_report.py,
│   │                                 # dashboard.py, dashboard_data.py, dashboard_timeseries.py, dashboard_assets/ (css/js/html)
│   └── utils/                        # logger.py, file_utils.py
├── tests/                            # pytest (datasets sintéticos, sin internet)
├── main.py                           # punto de entrada
├── requirements.txt
├── CLAUDE.md
└── README.md
```

### Notebook

El notebook usa las mismas funciones que `main.py`. Para abrirlo instala Jupyter (no es parte de las dependencias obligatorias): `pip install jupyterlab` y luego `jupyter lab`.
