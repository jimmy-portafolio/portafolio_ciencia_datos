# Lista de comprobación en Windows (la haces tú)

**Versión de la plantilla:** 2.1.1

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
| A5 | `.\.venv\Scripts\python.exe -m preproc --version` | Muestra `preproc 2.1.1` |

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
| C2 | `reportes\comparacion_resumen.csv` | Filas 608 → 608 · Columnas 14 → 14 · Duplicados 8 → 8 · "Celdas ausentes (solo columnas que existen antes y después)" **122 → 30** |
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

> Las columnas de esta tabla son las de `reportes\comparacion_resumen.csv`: **no cuentan las marcas 0/1** de la limpieza (van aparte, en `marcas_de_limpieza.csv`; `dataset_limpio.csv` conserva solo tus columnas originales). En cambio, `resumen_ejecucion.json` (`columnas_finales`) sí las suma: por eso allí el ejemplo principal dice 14 → 24.

| Ejemplo | Filas (antes → después) | Columnas (antes → después) | Para fijarte |
|---|---|---|---|
| `numerico` | 510 → 510 | 11 → 11 | Duplicados 10 → 10; celdas ausentes 105 → 34 |
| `categorico` | 400 → 400 | 11 → 11 | Celdas ausentes (columnas que siguen) 64 → 23 |
| `temporal` | 989 → 989 | 5 → 5 | Ya no remuestrea: conserva las filas; duplicados 6 → 6 |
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
Deben pasar **todas** (el número exacto puede variar; sin Great Expectations instalado, **6 pruebas se saltan** y es normal; sin las bibliotecas del dashboard se saltan además las pruebas de sus páginas). Si alguna falla, copia el **nombre del test** y el error completo.

Opcional con Great Expectations: `.\.venv\Scripts\python.exe -m pip install great-expectations` y repite; las pruebas que se saltaban ahora corren.

---

## I. El dashboard (opcional)

Con el entorno activado y después de la sección B:

| # | Comando | Debe pasar |
|---|---|---|
| I1 | `.\.venv\Scripts\python.exe -m pip install -r requirements-dashboard.txt` | Termina sin errores |
| I2 | `.\.venv\Scripts\python.exe -m preproc.dashboard --check` | Termina con `Todo listo.` y muestra la última ejecución y el puntaje de calidad |
| I3 | `.\.venv\Scripts\python.exe -m preproc.dashboard` | Se abre el navegador en `http://localhost:8501` con la página **Resumen** (5 indicadores y «Lo que conviene saber») |
| I4 | En la barra lateral, recorre las 12 páginas | Ninguna muestra un recuadro rojo de error. Algunas pueden decir «No hay datos de …» si esa parte no se generó (es normal; por ejemplo **Temporal** en un dataset sin fechas) |
| I5 | Página **Numéricas** › pestaña «Una columna a fondo» | Se ven el histograma, la curva acumulada y la caja; el interruptor «Comparar con el original» superpone gris y azul |
| I6 | Página **Explorador de datos**: elige una columna en «Columnas a filtrar» (barra lateral) | La tabla se reduce y el botón «Descargar lo que se ve» baja un CSV |
| I7 | Cambia el tema de Windows a oscuro (o ⋮ › Settings › Theme) | Los textos de los gráficos siguen legibles (no quedan claros sobre fondo claro) |
| I8 | Vuelve a la terminal y pulsa `Ctrl + C` | El dashboard se cierra y la terminal queda libre |

---

## J. Novedades de la 2.1.1 (revisión a fondo)

El ejemplo `configs\ejemplos\codigos.yaml` usa `datos\ejemplos\codigos.csv`, un archivo de 6 clientes cuyo `codigo_cliente` empieza en cero (`007`, `010`, `001`…).

| # | Qué haces | Qué debe pasar |
|---|---|---|
| J1 | `python -m preproc --config configs\ejemplos\codigos.yaml` | Termina en `OK` y en las advertencias aparece «Columnas con ceros a la izquierda … (se leyeron como TEXTO …): codigo_cliente» (`telefono` no aparece: solo se protege lo que empieza en cero o tiene 16 dígitos o más) |
| J2 | Abre `datos\dataset_sin_cambios.csv` y `datos\dataset_limpio.csv` de la ejecución | La columna `codigo_cliente` sigue siendo `007`, `010`, `123`… (no `7`, `10`, `123`) |
| J3 | En una copia del ejemplo pon `dataset.proteger_codigos: false` y repite | Ya no hay aviso y `codigo_cliente` pasa a `7`, `10`, `123`… (así se comporta si la desactivas a propósito) |
| J4 | En una copia del ejemplo pon `exportacion.csv.codificacion: "cp1252"`, cambia un valor de `codigo_cliente` por un texto con emoji y repite | Termina en `ERROR` con el mensaje «el carácter … no existe en la codificación» y **no** queda un `dataset_limpio.csv` a medias |

---

## ¿Qué hacer si todo salió bien?

La plantilla queda **verificada en tu entorno**. Anota la fecha y la versión de Python que usaste (por ejemplo en `proyecto.descripcion` de tu configuración) para saber con qué se comprobó.
