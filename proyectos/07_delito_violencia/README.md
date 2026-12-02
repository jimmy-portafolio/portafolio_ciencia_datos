# Plantilla EDA (Exploratory Data Analysis)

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



