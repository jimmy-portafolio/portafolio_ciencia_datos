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
