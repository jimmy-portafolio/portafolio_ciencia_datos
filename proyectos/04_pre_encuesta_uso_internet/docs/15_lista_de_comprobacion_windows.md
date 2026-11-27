# Lista de comprobación en Windows (la haces tú)

**Versión de la plantilla:** 2.0.0

La plantilla se desarrolló y probó en **Linux con Python 3.13** (pandas 3.0.5 y 3.1.1, Pandera 0.36.0, Great Expectations 1.25.0). **Nadie la ha ejecutado todavía en Windows con Python 3.14.** Esta lista sirve para confirmarlo. Tarda unos 15 minutos.

> Si **algo no coincide**, no sigas: copia el mensaje completo de PowerShell y la carpeta `logs\` de esa ejecución (ver `docs/12_solucion_de_problemas.md`, sección 0).

---

## A. Instalación (README, pasos 2.1 a 2.7)

| # | Comando (desde PowerShell abierto en la carpeta `preproc_template`) | Debe pasar |
|---|---|---|
| A1 | `py --version` | Muestra `Python 3.14.x` (o 3.11 o superior) |
| A2 | `py -m venv .venv` | Aparece la carpeta `.venv` |
| A2b | `.\.venv\Scripts\Activate.ps1` (paso aparte; si PowerShell lo bloquea: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` y repetir) | La línea empieza con `(.venv)`. Es opcional: los comandos de esta lista usan la ruta larga y funcionan igual sin activar |
| A3 | `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` | Termina con `Successfully installed …` |
| A4 | `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-formatos.txt` | Termina sin errores |
| A4b | `.\.venv\Scripts\python.exe -c "import pandas, numpy, sklearn, yaml, pandera, matplotlib; print('Bibliotecas OK')"` | Muestra `Bibliotecas OK` |
| A5 | `.\.venv\Scripts\python.exe -m preproc --version` | Muestra `preproc 2.0.0` |

## B. Configuración y primera ejecución

| # | Comando | Debe pasar |
|---|---|---|
| B1 | `.\.venv\Scripts\python.exe -m preproc --check-config` | `Configuración válida.` |
| B2 | `.\.venv\Scripts\python.exe -m preproc` | Termina con `Listo. Resultados en: …\salidas\ejecucion_…` y estado OK |
| B3 | Abre `salidas\ejecucion_…\resumen_ejecucion.json` | `"estado": "OK"`, filas 608 → 608, columnas 14 → 24, `"validacion"` con estado `CON_AVISOS` o `OK` |

## C. Resultados del ejemplo principal (`configs\settings.yaml`)

Dentro de `salidas\ejecucion_…\`:

| # | Archivo | Qué debes ver |
|---|---|---|
| C1 | `reportes\deteccion_de_tipos.csv` | Una fila por columna; `descuento_pct` como `numerica` (la fijaste a mano) |
| C2 | `reportes\comparacion_resumen.csv` | Filas 608 → 608 · Columnas 14 → 25 · Duplicados 8 → 8 · "Celdas ausentes (solo columnas que existen antes y después)" **122 → 30** |
| C3 | `reportes\comparacion_columnas.csv` | **14 conservadas, 11 nuevas, 0 eliminadas** |
| C4 | `reportes\validacion_resumen.csv` | Dataset `limpio`: **28 reglas, 27 cumplen, 1 REVIEW, 16 filas para revisión** (la regla REVIEW es `id_venta` repetido) |
| C5 | `reportes\reporte_final.md` | Ábrelo con Visual Studio Code (`Ctrl+Shift+V`): 10 secciones, con tablas y gráficos |
| C6 | `reportes\graficos\comparacion\` | **14** imágenes PNG; abre una (por ejemplo `comparacion_numerica_edad_cliente.png`): contorno **gris** (antes) y relleno **azul** (después), con leyenda |
| C7 | `reportes\diagnostico_final.md` y `graficos\final\` | Existen y se abren |
| C8 | `datos\` | Tres archivos: `dataset_sin_cambios.csv` (608 × 14), `dataset_limpio.csv` (608 × **14**: las mismas columnas, **sin** columnas nuevas) y `marcas_de_limpieza.csv` (608 × 13: `fila_original`, `id_venta` y 11 marcas 0/1, una de ellas `requiere_revision`). **No** existe `dataset_transformado.csv` |
| C9 | `datos\marcas_de_limpieza.csv` filtrado por `requiere_revision = 1` | **16 filas** |
| C10 | Abre `dataset_sin_cambios.csv` y tu `datos\ejemplos\mixto.csv` | Mismos datos: el original **no** se modificó |
| C11 | `logs\ejecucion.log` | Sin la palabra `Traceback` |

## D. Los otros ejemplos

```powershell
.\.venv\Scripts\python.exe -m preproc -c configs\ejemplos\numerico.yaml
.\.venv\Scripts\python.exe -m preproc -c configs\ejemplos\categorico.yaml
.\.venv\Scripts\python.exe -m preproc -c configs\ejemplos\temporal.yaml
.\.venv\Scripts\python.exe -m preproc -c configs\ejemplos\mixto.yaml
```
Cada uno debe terminar con `Listo.` y estos números en `reportes\comparacion_resumen.csv`:

> Las columnas "después" del reporte **incluyen las marcas 0/1** de la limpieza. En los archivos, `dataset_limpio.csv` conserva solo las columnas originales y las marcas están en `marcas_de_limpieza.csv`.

| Ejemplo | Filas (antes → después) | Columnas (antes → después) | Para fijarte |
|---|---|---|---|
| `numerico` | 510 → 510 | 11 → 21 | Duplicados 10 → 10; celdas ausentes 105 → 34 |
| `categorico` | 400 → 400 | 11 → 15 | Celdas ausentes (columnas que siguen) 64 → 23 |
| `temporal` | 989 → 989 | 5 → 9 | Ya no remuestrea: conserva las filas; duplicados 6 → 6 |
| `mixto` | 608 → 608 | 14 → 14 | **Sin limpieza**: antes = después; el reporte lo avisa y no dibuja comparaciones |

## E. HTML opcional

1. En una copia de `configs\settings.yaml`, pon `reportes.html.activar: true`.
2. Ejecuta con `-c` y esa copia.
3. Abre `reportes\reporte_final.html` con doble clic: deben verse tablas y gráficos **sin** internet.

## F. Una detención a propósito (ERROR)

1. En una copia de `configs\settings.yaml`, en `validacion.identificadores_unicos`, cambia `severidad` a `"ERROR"`.
2. Ejecuta con esa copia.
3. Debe terminar con `ERROR: La validación encontró 1 regla(s) con severidad ERROR…` y **código de salida 1** (`echo $LASTEXITCODE` → `1`).
4. En esa ejecución deben existir `datos\dataset_sin_cambios.csv` y `reportes\reporte_final.md` (con el motivo del ERROR) y **no** `datos\dataset_limpio.csv`.

## G0. Rutas de Windows en el YAML

En una copia de `configs\plantilla_inicio.yaml` pon `ruta: "C:\Users\tu_usuario\x.csv"` (con `\` y comillas dobles) y ejecuta `--check-config`: debe **rechazarla** explicando que uses barras normales o comillas simples. Luego pon `ruta: "C:/Users/tu_usuario/Documents/un_archivo_tuyo.csv"` (un CSV pequeño que exista) y debe aceptarla.

## G. Tus propios datos (opcional)

Copia `configs\plantilla_inicio.yaml` como `configs\mi_proyecto.yaml` y sigue `docs/10_usar_tus_propios_datos.md` con un archivo pequeño que **no** sea sensible. Verifica sobre todo: tildes correctas (codificación), separador correcto y que `deteccion_de_tipos.csv` tenga sentido.

## H. Pruebas automáticas

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```
Deben pasar **todas** (el número exacto puede variar; sin Great Expectations instalado, **6 pruebas se saltan** y es normal). Si alguna falla, copia el **nombre del test** y el error completo.

Opcional con Great Expectations: `.\.venv\Scripts\python.exe -m pip install great-expectations` y repite; las pruebas que se saltaban ahora corren.

---

## ¿Qué hacer si todo salió bien?

La plantilla queda **verificada en tu entorno**. Anota la fecha y la versión de Python que usaste (por ejemplo en `proyecto.descripcion` de tu configuración) para saber con qué se comprobó.
