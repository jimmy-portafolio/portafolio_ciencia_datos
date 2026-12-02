# CLAUDE.md

Plantilla de EDA (CRISP-DM: Data Understanding) para Windows. Código en `src/`, configuración en `config/*.yaml`.

## Comandos (Windows)

```powershell
# Crear entorno virtual (Python 3.10 a 3.12; 3.11 o 3.12 recomendado)
py -3.12 -m venv .venv

# Activar entorno virtual (PowerShell)
.venv\Scripts\Activate.ps1
# Activar entorno virtual (CMD)
.venv\Scripts\activate.bat

# Instalar dependencias
python -m pip install --upgrade pip
pip install -r requirements.txt

# Ejecutar los tests
python -m pytest -v

# Ejecutar el EDA
python main.py --config config/default.yaml
python main.py --config config/example_sales.yaml
```

## Reglas

- Solo se permiten archivos **locales** CSV, Excel (.xlsx) y Parquet. Nada de SQL, APIs, JSON, nube ni streaming.
- **No hardcodear** rutas, nombres de columnas ni parámetros en el código.
- Toda la configuración va en **YAML** (`config/`); `default.yaml` es la base y los demás YAML solo sobrescriben.
- **Validar** el dataset antes del análisis (`src/data/validators.py`); si falla, no se analiza.
- Guardar gráficos, tablas y reportes en `outputs/` (figures, tables, reports).
- Mantener el código **modular y reutilizable**: type hints en todas las funciones, `logging` en lugar de `print`, rutas con `pathlib.Path`.
- El EDA **no limpia datos**: no elimina duplicados ni outliers, solo los identifica y documenta.
- Los notebooks solo ejecutan y presentan; la lógica vive en `src/`.

## Dashboard interactivo
- `src/reporting/dashboard_data.py` calcula el payload (JSON) para cualquier DataFrame; `dashboard.py` lo inserta en `dashboard_assets/dashboard.html` junto con `dashboard.css` y `dashboard.js`.
- El JS no usa librerías ni internet. Todo texto del dataset se inserta con `textContent`; el JSON se escapa con `dumps_payload` (`<`, `>`, `&`, U+2028/2029) y no admite NaN/inf.
- Configuración en `dashboard.*` (default.yaml) y validación en `config_loader.py`. Un fallo del dashboard no debe detener el resto de reportes.
- Colores: paleta categórica validada, escala secuencial azul y divergente azul↔rojo; severidades siempre con ícono + texto. No usar doble eje ni rampas de valor en categorías nominales.
- Al cambiar el JS/CSS, regenerar con `python main.py --config config/example_sales.yaml` y revisar cada pestaña en tema claro y oscuro (Chrome headless: `--screenshot` con `#tab=<pestaña>&theme=dark`).
- Pestaña "Series de tiempo": backend en `dashboard_timeseries.py` (frecuencias H/D/W/M/Y precalculadas, huecos como `null`, tendencia con `np.polyfit`, estacionalidad solo si informa, análisis de huecos que dispara la alerta `time_gap`); frontend `renderSeries`/`multiLine`/`devBars` en `dashboard.js`. Config `dashboard.time_series.*` (validada en `config_loader.py`). Tests en `tests/test_dashboard_timeseries.py`. Mantener: sin doble eje (Base 100 para comparar), huecos sin interpolar, colores por variable fijos.

## Reglas aprendidas en la auditoría
- Toda clave nueva del YAML debe existir en `config/default.yaml`: `find_unknown_keys` avisa de las que no (los bloques vacíos `{}` admiten nombres de columna). Hay un test que exige que ningún YAML de `config/` tenga claves desconocidas; un ejemplo con una regla inexistente (como el antiguo `unique_columns`) haría creer que se valida algo que no se valida.
- Fechas de texto: usar siempre `parse_datetime_series` (deduce día/mes y respeta `analysis.datetime.dayfirst`); nunca `pd.to_datetime` directo sobre datos del usuario.
- Gráficos: ningún tamaño de figura puede depender sin tope del número de columnas (matplotlib falla sobre 65 535 px). Usar `MAX_FIGURE_INCHES`.
- Nombres de archivo: comparar sin distinguir mayúsculas (Windows/macOS).
- Los tests no deben asumir `dtype == object` (pandas 3 usa `str`).

