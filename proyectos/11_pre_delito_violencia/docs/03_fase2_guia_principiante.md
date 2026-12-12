# Fase 2 — Cimientos: guía para principiantes

> 📌 **Nota de la versión 2.0.0:** esta guía describe cómo se diseñó/construyó esa fase. Desde la 2.0.0 la plantilla **solo limpia**: el bloque `transformacion` (escalado, logaritmo, codificación, componentes de fecha, rezagos, ventanas y remuestreo) **ya no existe** y solo se exporta `dataset_limpio`. Lo que aquí se mencione sobre transformar es **histórico**; para la configuración vigente mira `configs\settings.yaml` y `docs/14_referencia_de_configuracion.md`.

**Versión de la plantilla:** 0.2.0 · **Fecha:** 17 de noviembre de 2026
**Qué hace esta versión:** carga un dataset, valida tu configuración, registra todo, y lo exporta **sin transformarlo**, comprobando que el archivo exportado se puede volver a abrir.
**Qué NO hace todavía:** detectar tipos, limpiar, imputar, escalar, codificar, validar reglas de calidad ni generar gráficos (Fases 3 a 8).

---

## 1. Qué se construyó (y para qué sirve cada pieza)

| Pieza | Archivo | Qué hace, en simple |
|---|---|---|
| **Configuración** | `settings.yaml` | Tú escribes aquí qué archivo usar, qué columnas son de qué tipo, etc. |
| **Lector de configuración** | `preproc/config/loader.py` | Abre el YAML de forma segura (`safe_load`) y lo junta con los valores por defecto. |
| **Valores por defecto** | `preproc/config/defaults.py` | Lo que se usa si no escribes nada. Todo lo que modifica datos viene **apagado**. |
| **Validador** | `preproc/config/schema.py` | Revisa el YAML al inicio y te dice **todos** los errores juntos, con sugerencias ("¿quisiste decir `dataset`?"). |
| **Lectura de datos** | `preproc/io/readers.py` | Carga CSV / Excel / Parquet. Solo lee; nunca escribe sobre el original. Detiene el proceso si falta una columna obligatoria. |
| **Escritura de datos** | `preproc/io/writers.py` | Exporta y **vuelve a leer** lo exportado para comprobar que no se corrompió. Nunca sobrescribe. |
| **Carpeta de ejecución** | `preproc/io/run_manager.py` | Crea `salidas/ejecucion_FECHA_HORA/` nueva en cada corrida. |
| **Registro de transformaciones** | `preproc/core/transform_log.py` | Anota cada operación: qué, sobre qué columna, con qué parámetros, a cuántas filas. |
| **Logging** | `preproc/core/logging_setup.py` | Mensajes en pantalla y en archivo, sin valores de filas individuales. |
| **Pipeline** | `preproc/core/pipeline.py` | Ejecuta las etapas en orden. Ya tiene los "huecos" de las fases futuras. |
| **Línea de comandos** | `preproc/cli.py` | `python -m preproc ...` |
| **Datos de práctica** | `datos/ejemplos/*.csv` | 4 datasets inventados, con problemas puestos a propósito. |
| **Pruebas** | `tests/` | 87 pruebas automáticas. |

---

## 2. Instalación en Windows (una sola vez)

> **Nota (versión 0.3.0):** ya no se incluyen archivos `.bat`. La instalación y la ejecución se explican paso a paso en el `README.md`; esta sección es la versión resumida.

**PowerShell, dentro de la carpeta del proyecto:**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-formatos.txt -r requirements-dev.txt
```

> **Activar el entorno es un paso aparte** (README, paso 2.5): `.\.venv\Scripts\Activate.ps1`. Con `(.venv)` visible puedes escribir `python`; si no lo activas, escribe `.\.venv\Scripts\python.exe` antes de cada comando y hace lo mismo. Si PowerShell bloquea el script, usa `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` (solo vale para esa ventana).

`requirements-formatos.txt` (Excel y Parquet) solo hace falta si usas esos formatos. Si trabajas solo con CSV, puedes quitarlo del comando.

---

## 3. Primera ejecución

```powershell
.\.venv\Scripts\python.exe -m preproc --check-config      # solo revisa el YAML
.\.venv\Scripts\python.exe -m preproc                     # ejecuta con configs\settings.yaml
```

Verás líneas como esta (el formato es *fecha | nivel | módulo | mensaje*):

```
2026-11-17 18:04:18 | INFO     | preproc.io.readers | Dataset cargado: 608 filas x 14 columnas (sha256 ed91acf58d63…)
2026-11-17 18:04:18 | INFO     | preproc.io.writers | Exportado y verificado: dataset_sin_cambios.csv (608 filas x 14 columnas)
```

### Qué hay en `salidas\ejecucion_AAAAMMDD_HHMMSS\`

| Archivo | Para qué sirve |
|---|---|
| `datos\dataset_sin_cambios.csv` | Copia del dataset cargado (prueba de que carga y exporta bien). En la Fase 8 aquí irán `dataset_limpio` y `dataset_transformado`. |
| `logs\ejecucion.log` | Todo lo que pasó, en orden. Si algo falla, aquí está el detalle. |
| `logs\registro_transformaciones.csv` / `.json` | Qué operaciones se aplicaron a qué columna. |
| `configuracion_usada.yaml` | Tu configuración + valores por defecto, tal como se usó. Sirve para reproducir el resultado. |
| `resumen_ejecucion.json` | Estado final (OK/ERROR), filas, huella (sha256) del archivo de entrada, advertencias, archivos generados. |
| `reportes\` | Vacía por ahora (Fases 3 y 8). |

**Códigos de salida** (útiles si automatizas): `0` = todo bien · `1` = problema de configuración o de datos (esperado, con mensaje claro) · `2` = error inesperado del programa (el detalle técnico queda en el log).

---

## 4. Cómo usar TU propio dataset (5 pasos)

1. Copia tu archivo a `datos\entrada\` (por ejemplo `ventas.csv`).
2. Copia `configs\settings.yaml` a `configs\mi_proyecto.yaml`.
3. En la copia cambia:
   - `proyecto.nombre`
   - `dataset.ruta: "ventas.csv"` (solo el nombre: se busca en `datos/entrada`)
   - `dataset.csv.separador`, `codificacion` y `decimal` si hace falta
   - las listas de `variables` (qué columnas son numéricas, categóricas, temporales, identificadoras)
   - `dataset.columnas_obligatorias` y `dataset.identificadores`
4. Valida: `.\.venv\Scripts\python.exe -m preproc --check-config -c configs\mi_proyecto.yaml`
5. Ejecuta: `.\.venv\Scripts\python.exe -m preproc -c configs\mi_proyecto.yaml`

No tocas ningún archivo `.py`.

---

## 5. Parámetros que funcionan en esta versión

| Parámetro | Qué hace | Cómo modificarlo | Error típico |
|---|---|---|---|
| `proyecto.nombre` | Nombre en logs y resumen | Cualquier texto entre comillas | Escribir `2026` sin comillas (es número) |
| `proyecto.directorio_entrada` | Carpeta donde buscar el dataset si pones solo el nombre | `"datos/entrada"` | — |
| `proyecto.directorio_salida` | Dónde se crean las carpetas de ejecución | `"salidas"` | Poner la misma carpeta del dataset (se rechaza) |
| `dataset.ruta` | Archivo a procesar | Nombre, ruta relativa o absoluta (usa `/` o `\\`) | Una sola `\` en rutas con comillas dobles |
| `dataset.formato` | `csv`, `excel` o `parquet` | Debe coincidir con la extensión | `.xls` antiguo: guárdalo como `.xlsx` |
| `dataset.csv.separador` | Separador de columnas | `","` o `";"` | CSV de Excel en español suele ser `;` |
| `dataset.csv.codificacion` | Cómo se guardaron las tildes | `"utf-8"`, `"utf-8-sig"`, `"cp1252"`, `"latin-1"` | Letras raras (`Ã³`): cambiar de codificación |
| `dataset.csv.decimal` | Punto o coma decimal | `"."` o `","` | Números leídos como texto |
| `dataset.excel.hoja` | Hoja de Excel | `0` (primera) o `"NombreHoja"` | Nombre de hoja mal escrito |
| `dataset.valores_nulos` | Textos que significan "vacío" | Lista; quita `"NA"` si es un dato real | Un país `NA` (Namibia) leído como vacío |
| `dataset.muestra_filas` | Leer solo las primeras N filas | `1000` o `null` | — |
| `dataset.columnas_obligatorias` | Si falta alguna, el proceso se detiene | Lista de nombres | Nombre con tilde/espacio distinto |
| `dataset.columnas_conservar` | Si no está vacía, solo esas columnas (más obligatorias, identificadores y las de `variables`) | Lista | — |
| `dataset.columnas_excluir` | Columnas que se descartan | Lista | Usarla también en `variables` (se rechaza) |
| `dataset.identificadores` | Columnas clave; nunca se escalan ni codifican | Lista | Ponerla también en `variables.numericas` (se rechaza) |
| `dataset.leer_como_texto` | Leer como texto aunque parezcan números | Lista (`"007"` se queda `"007"`) | — |
| `dataset.proteger_codigos` | Leer como texto solas las columnas con ceros a la izquierda o de 16+ dígitos | `true` / `false` | `true` |
| `variables.*` | Rol de cada columna; **manda sobre la detección automática** | 5 listas | Una columna en dos listas (se rechaza) |
| `exportacion.formatos` | Formatos de salida | `["csv"]`, `["csv", "excel", "parquet"]` | Pedir Excel sin `openpyxl` |
| `exportacion.generar.*` | Qué resultados se generan | `true`/`false` | Pedir resultados de fases futuras (se avisa) |
| `exportacion.csv.codificacion` | Codificación de salida | `"utf-8-sig"` (recomendada para abrir en Excel) | — |
| `exportacion.verificar_relectura` | Relee lo exportado | `true` | — |
| `logging.nivel` | Detalle de mensajes | `"INFO"`, `"DEBUG"`, `"WARNING"`, `"ERROR"` | — |
| `logging.consola` | También en pantalla | `true`/`false` | — |

Los bloques `deteccion`, `limpieza`, `transformacion` y `validacion` ya muestran en `settings.yaml` los parámetros previstos, pero **se ignoran hasta su fase**. Si pones `activar: true` en ellos, la plantilla lo dice en el log y en `resumen_ejecucion.json` ("esa etapa aún no está disponible"): no finge que lo hizo.

---

## 6. Decisiones e interpretaciones que tomé (revísalas)

| # | Decisión | Por qué |
|---|---|---|
| 1 | El paquete está en `preproc/` en la raíz (no en `src/preproc/` como propuse). | Así `python -m preproc` funciona sin instalar nada extra; es más simple para empezar. |
| 2 | `dataset.columnas_conservar` = **lista blanca** (si no está vacía, solo esas); `columnas_excluir` = **lista negra**. | El enunciado no define "conservar"; esta es la lectura más natural. Dime si pensabas en "proteger de borrado". |
| 3 | `dataset.identificadores` (clave de registros) y `variables.identificadoras` (rol de la columna) coexisten. | El enunciado los menciona en dos secciones. Un identificador del dataset se trata como identificador aunque no esté en `variables`. |
| 4 | Los textos nulos son una **lista explícita** (`valores_nulos`) y se desactiva el criterio automático de pandas. | Con el criterio automático, `NA` (Namibia, "No Aplica") se convierte en vacío sin avisar. |
| 5 | Quité `logging.archivo`; el log en archivo se controla con `exportacion.generar.log_ejecucion`. | Evita dos interruptores para lo mismo. |
| 6 | Añadí `exportacion.generar.dataset_sin_cambios`. | Para comprobar en esta fase la carga y exportación; pasará a `false` en la Fase 8. |
| 7 | Si el YAML tiene un error, **no se crea carpeta de ejecución** (el error sale solo por pantalla). | No hay dónde guardar un log todavía. |
| 8 | Las fechas de la carpeta de ejecución usan la hora **local** de tu PC. | Es lo que esperas ver en el nombre. |

---

## 7. Qué probé y qué NO

**Probado (automáticamente, 87 pruebas):**
- Configuración: bloques/claves desconocidas con sugerencia, tipos incorrectos, roles repetidos, YAML mal escrito, archivo no UTF-8, BOM, YAML con código malicioso (no se ejecuta).
- Lectura: CSV español (`;`, coma decimal, `cp1252`), `NA` como dato vs como nulo, ceros a la izquierda, Excel, Parquet, archivos vacíos, columnas obligatorias faltantes.
- Escritura: ida y vuelta en los 3 formatos, nunca sobrescribe, detecta datos que cambian al releer.
- Pipeline: los 4 datasets de ejemplo, el original no cambia (misma huella y fecha), dos ejecuciones no se pisan, **los logs no contienen valores de filas**, los archivos de log se cierran.
- Comprobé que las pruebas **fallan de verdad** cuando rompo el código a propósito (5 casos).
- Probado con **pandas 3.0.5 y 3.1.1**, Python 3.13, con avisos de "deprecado" tratados como errores.

**NO probado — necesito que lo compruebes tú en Windows:**
- Ejecución real en Windows y con **Python 3.14** (confirmé que existen paquetes para 3.14 en Windows, pero no pude ejecutarlos).

### Lista de comprobaciones en tu PC (≈10 minutos)

| # | Qué hacer | Resultado esperado |
|---|---|---|
| 1 | Descomprime el proyecto en una ruta corta, por ejemplo `C:\proyectos\preproc`. | — |
| 2 | Instala con los comandos del `README.md`. | Termina con `Successfully installed`. Si falla, copia el mensaje. |
| 3 | `.\.venv\Scripts\python.exe -m pytest -q` | `87 passed` (en la Fase 2). Si algún test falla, copia el nombre y el error. |
| 4 | `.\.venv\Scripts\python.exe -m preproc` | "Listo. Resultados en…" y una carpeta nueva en `salidas`. |
| 5 | Ejecuta de nuevo el mismo comando. | Aparece una **segunda** carpeta; la primera queda intacta. |
| 6 | Abre `salidas\...\datos\dataset_sin_cambios.csv` en Excel. | Las tildes (`Potosí`) se ven bien. |
| 7 | En PowerShell: `.\.venv\Scripts\python.exe -m preproc -c configs\ejemplos\temporal.yaml` | Termina bien. |
| 8 | Cambia `exportacion.formatos` a `["csv", "excel", "parquet"]` y ejecuta. | Aparecen `.csv`, `.xlsx` y `.parquet`. |
| 9 | Pon `dataset.ruta: "no_existe.csv"` y ejecuta. | Mensaje claro en español, sin pantalla de errores técnicos. |
| 10 | Cambia `logging.nivel` a `"DEBUG"` y ejecuta. | El log tiene más detalle. |

---

## 8. Siguiente fase (Fase 3)

Detección automática de tipos (numérica / categórica / temporal / identificadora / revisión manual), con la regla fundamental de no clasificar como numérico algo solo porque contiene números (`Código_departamento` → categórica, `ID_cliente` → identificador), y el **diagnóstico inicial** (reporte y gráficos "antes").
