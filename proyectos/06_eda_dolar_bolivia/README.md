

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

