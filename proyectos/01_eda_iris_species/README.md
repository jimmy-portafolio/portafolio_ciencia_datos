# EJECUTAR EL PROYECTO
## 1. Instalación en Windows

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
### como ejecutar el proyecto
```powershell
python main.py --config config/iris.yaml
```

Resultados:

| Qué | Dónde |
|---|---|
| Reporte Markdown | `outputs/reports/eda_report.md` |
| Reporte HTML (un solo archivo, con figuras incrustadas) | `outputs/reports/eda_report.html` |
| Figuras (**un gráfico por imagen**: histograma, boxplot y densidad; evolución, año, mes, día de la semana y hora; boxplot de outliers por variable) | `outputs/figures/` |
| Tablas CSV (abren bien en Excel) | `outputs/tables/` |
| Log de ejecución | `outputs/eda.log` |

