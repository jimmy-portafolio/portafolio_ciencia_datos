# Solución de problemas

**Versión de la plantilla:** 2.1.1 · Busca tu mensaje por **momento** (dónde apareció). Casi todos los errores de la plantilla **dicen la causa y la solución**; esta guía los reúne.

---

## 0. Antes de buscar: cómo leer un error

1. Lee el mensaje **completo** en PowerShell. Casi siempre trae una línea que empieza con **Solución:** o **¿Quisiste decir…?**.
2. Si el mensaje dice `ERROR de configuración`, el problema está en tu YAML; la plantilla **no tocó tus datos**.
3. Si dice `Error inesperado: …`, es un fallo del programa (no tuyo). El detalle técnico está en `salidas\ejecucion_…\logs\ejecucion.log`.
4. Códigos de salida (por si automatizas): **0** = bien · **1** = problema esperado de configuración o de datos · **2** = error inesperado.

### Qué copiar cuando pidas ayuda
Alcanza con: (1) el mensaje completo de PowerShell, (2) `logs\ejecucion.log` de esa ejecución, (3) `configuracion_usada.yaml`. **No** envíes tus datos si son sensibles: con esas tres cosas casi siempre se encuentra el problema.

---

## 1. Instalación y arranque

| Mensaje o síntoma | Causa | Solución |
|---|---|---|
| `'py' no se reconoce…` | Python no está instalado o no está en el PATH | Reinstálalo desde python.org marcando **Add python.exe to PATH**; cierra y abre PowerShell |
| `No module named preproc` | La terminal no está en la carpeta del proyecto | Abre PowerShell **dentro** de `preproc_template` (debe verse `preproc_template>`) |
| `py` abre la Microsoft Store, o `python` no funciona | Windows tiene un acceso directo "python" que abre la tienda | Usa `py` para crear el entorno (`py -m venv .venv`) y después siempre `.\.venv\Scripts\python.exe` |
| `Failed building wheel`, `Microsoft Visual C++ 14.0 is required` o `No matching distribution found` | Alguna biblioteca aún no publica su versión para tu Python (suele pasar con versiones muy nuevas) | Instala **Python 3.13**, borra `.venv` (`rmdir /s /q .venv`) y crea el entorno con `py -3.13 -m venv .venv` |
| `No module named pandas` (o `yaml`, `sklearn`, `pandera`, `matplotlib`) | Faltó instalar, o el entorno no está activado (no ves `(.venv)`) | Activa el entorno (README, paso 2.5) y ejecuta `python -m pip install -r requirements.txt` |
| `running scripts is disabled on this system` al activar el entorno | PowerShell bloquea scripts | Habilita scripts **solo en esa ventana**: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` y vuelve a ejecutar `.\.venv\Scripts\Activate.ps1` (README, paso 2.5). Alternativa: usa `.\.venv\Scripts\python.exe` en lugar de `python` |
| La instalación de `pandas`/`numpy` falla | Python demasiado nuevo o antiguo para esa versión | Usa Python 3.11 o superior; actualiza pip: `.\.venv\Scripts\python.exe -m pip install --upgrade pip` |
| `Para … se necesita el paquete 'openpyxl'` (o `pyarrow`) | Excel/Parquet sin instalar | `.\.venv\Scripts\python.exe -m pip install -r requirements-formatos.txt` |
| `Great Expectations no está instalado` | Activaste `validacion.great_expectations.activar` sin instalarlo | `python -m pip install great-expectations` o ponlo en `false` |

---

## 2. Configuración (`settings.yaml`)

| Mensaje o síntoma | Causa | Solución |
|---|---|---|
| `tiene un error de escritura YAML` | Sangría con Tab, falta `:`, comillas sin cerrar | Usa **2 espacios**, no Tab; comillas a los textos como `"No"` o `","`; revisa la línea que indica |
| `no está guardado en UTF-8` | Guardaste el YAML con otra codificación | En tu editor: Guardar como → **UTF-8** |
| `tiene una ruta de Windows entre comillas dobles…` o `expected escape sequence` | Escribiste una ruta con `\` entre comillas dobles (por ejemplo `"C:\Users\..."`) | Usa barras normales, `"C:/Users/tu_usuario/ventas.csv"`, o comillas simples, `'C:\Users\tu_usuario\ventas.csv'` |
| `No se encontró el archivo de configuración` | Ruta o nombre mal escrito en `--config` | Revisa el nombre; las rutas se miden desde la carpeta del proyecto |
| `clave desconocida o que no se usa con esta opción. ¿Quisiste decir …?` | Error de escritura en el nombre de una clave | Corrige el nombre; todas las claves válidas están en `docs/14_referencia_de_configuracion.md` |
| `debe ser true o false` / `se leyó como verdadero/falso` | Escribiste `Si`/`No`/`yes`/`no` sin comillas | YAML convierte `No` en `false`. Ponlos entre comillas: `"No"` |
| Valor numérico leído como texto, o al revés | Comillas de más o de menos | Los números van **sin** comillas (`0.05`), los textos **con** ellas |
| `está en true, pero limpieza.activar es false` | Encendiste un paso pero no su interruptor general | Pon `limpieza.activar: true` |
| `transformacion: este bloque ya no existe desde la versión 2.0.0` | Tu YAML viene de una versión 1.x y trae el bloque `transformacion` | Bórralo. Quita también `dataset_transformado` de `exportacion.generar` y usa `"limpio"` en `validacion.aplicar_a`. La codificación y el escalado los hace la plantilla de modelos |
| `reportes.html.activar … reporte_final` | HTML pedido sin reporte final | `exportacion.generar.reporte_final: true` o apaga el HTML |
| `La carpeta de salida no puede ser la misma carpeta del dataset` | `proyecto.directorio_salida` apunta donde están tus datos | Usa `"salidas"` u otra carpeta |
| Una columna aparece en dos listas de `variables` | Una columna solo puede tener un tipo | Déjala en una sola lista |

---

## 3. Carga de datos

| Mensaje o síntoma | Causa | Solución |
|---|---|---|
| `No se encontró el dataset` | `dataset.ruta` mal | Si escribes **solo el nombre**, el archivo debe estar en `datos\entrada`; o usa ruta relativa/absoluta |
| `dataset.formato es 'csv' pero el archivo … tiene extensión` | Formato y extensión no coinciden | Corrige `dataset.formato` o el nombre |
| `está en el formato antiguo .xls` | `.xls` no se lee | Guárdalo como `.xlsx` desde Excel |
| `No se pudo leer … con la codificación` / letras raras (`Ã³`, `�`) | Codificación equivocada | `dataset.csv.codificacion`: `"utf-8-sig"`, `"cp1252"` o `"latin-1"` |
| `No se pudo interpretar … como CSV` / todo en una columna | Separador equivocado o filas con distinto número de columnas | `dataset.csv.separador: ";"` (Excel en español) |
| `No se pudo leer la hoja …` | Nombre de hoja mal escrito | `dataset.excel.hoja`: nombre exacto o `0` |
| `está vacío` / `tiene encabezados pero ninguna fila` | Archivo sin datos | Revisa el archivo |
| `Faltan columnas obligatorias` | `dataset.columnas_obligatorias` pide algo que no está | Compara con "Columnas encontradas" que muestra el mensaje (mayúsculas, espacios, tildes) |
| `menciona columnas que no existen en el dataset` | Error de escritura en el YAML | Usa el nombre exacto; el mensaje sugiere el parecido |
| `Columnas con ceros a la izquierda o números de 16 dígitos o más (se leyeron como TEXTO …)` | La plantilla protegió códigos como `007` para no perder los ceros | No es un error. Si de verdad son cantidades: ponlas en `variables.numericas` y usa `limpieza.conversion_numerica`; para desactivar la protección: `dataset.proteger_codigos: false` |

---

## 4. Limpieza

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| `la columna 'x' no se puede tratar como número. Su tipo es 'categorica'` | Nombraste una categórica en un paso numérico | Quítala de ahí (o declárala en `variables.numericas` si de verdad lo es) |
| `está guardada como texto. Primero conviértela con limpieza.conversion_numerica` | Número guardado como texto | Añádela a `conversion_numerica` con su `decimal` y `separador_miles` |
| `'eliminar' borra filas completas y no está autorizado` | Pediste borrar sin permiso | Cambia la acción, o `autorizar_eliminacion: true` si de verdad quieres borrar |
| `tiene valores infinitos` | `inf` en una columna numérica que vas a tratar (atípicos, nulos) | Activa `limpieza.infinitos` (`accion: "a_nulo"`) y luego imputa |
| `No se puede crear la columna 'x__…' porque ya existe` | Tu dataset ya tiene una columna con ese nombre | Renómbrala en el origen: la plantilla **nunca sobrescribe** |
| `Atípicos de 'x' (iqr) omitidos: …IQR es 0` | Casi todos los valores son iguales | Usa `regla_negocio` (límites que tú escribes) |
| `falta su 'formato'` | La columna de fecha es texto y no diste el formato | `formato: "%Y-%m-%d"` (o el que corresponda) |
| `no es una fecha` | Pides un paso de fechas (rango, frecuencia…) sobre una columna que sigue siendo texto | Declárala en `limpieza.fechas.por_columna` con su `formato` |

---

## 5. Validación (Pandera)

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| `La validación encontró N regla(s) con severidad ERROR` | Una regla ERROR no se cumple; el proceso **se detuvo a propósito** | Abre `reportes\validacion_resultados.csv`; corrige datos, regla o baja la severidad. Se guardan igual los reportes y `dataset_sin_cambios` |
| `REVIEW separa FILAS, pero esta regla no señala filas concretas` | `REVIEW` en una regla que mira toda la columna | Usa `ERROR` o `WARNING` |
| `NO SE PUDO EVALUAR` (en el CSV) | La columna no existe o su tipo no encaja | Lee la columna `detalle` y corrige |
| `'minimo' es mayor que 'maximo'` | Límites al revés | Corrígelos |
| `pide validar el dataset 'limpio', pero limpieza.activar está en false` | `aplicar_a` no coincide con el resto | Activa la limpieza o valida el `original` |
| `ya existe … 'requiere_revision'` | Tu dataset ya tiene esa columna | Renómbrala en el origen |
| Advertencia `no hay ninguna regla escrita` | `validacion.activar: true` sin reglas | Escribe al menos una |

---

## 6. Reportes y gráficos

| Síntoma | Causa | Solución |
|---|---|---|
| No veo `reporte_final.md` | `exportacion.generar.reporte_final: false` | Pon `true` |
| No veo `diagnostico_final.md` | `reportes.diagnostico_final: false`, o la validación se detuvo con ERROR | Pon `true`; si hubo ERROR, corrígelo |
| No hay carpeta `graficos` | `reportes.graficos.activar: false` | Pon `true` |
| Faltan gráficos de algunas columnas | Límite `reportes.graficos.max_por_tipo` | Súbelo (por defecto 20) |
| No hay `graficos\comparacion` | No hay limpieza: antes = después | Activa los pasos de limpieza que necesites |
| `No se pudo generar el reporte final (…)` / `…el diagnóstico final (…)` | Falló el informe, no tus datos. El resto **siguió** | Mira el detalle en `logs\ejecucion.log` y envíalo |
| `(imagen no disponible: …)` en el HTML | Un gráfico no existía al armarlo | Revisa las advertencias y repite |
| El `.md` se ve como texto raro | Estás usando el Bloc de notas | Abre con **Visual Studio Code** y pulsa `Ctrl+Shift+V` |
| Tildes rotas al abrir un CSV en Excel | Codificación de exportación | Déjala en `exportacion.csv.codificacion: "utf-8-sig"` |
| El total de celdas ausentes **subió** después | Se crearon columnas nuevas con vacíos a propósito (por ejemplo `<col>__fecha_invalida`) | Mira la fila "solo columnas que existen antes y después" del resumen |

---

## 7. Exportación y archivos

| Síntoma | Causa | Solución |
|---|---|---|
| `El archivo exportado … no se pudo volver a cargar` | La verificación de relectura falló | Revisa que el archivo no esté abierto en Excel y repite (cada ejecución crea una carpeta nueva) |
| `Ya existe …; la plantilla nunca sobrescribe archivos` | Un archivo con ese nombre ya estaba en la carpeta de la ejecución | Repite la ejecución: se crea una carpeta nueva |
| `El resultado (… filas x … columnas) no cabe en una hoja de Excel` | Excel tiene un límite de filas y columnas | Quita `"excel"` de `exportacion.formatos` y usa `csv` o `parquet` |
| `Excel no admite fechas con zona horaria` | Hay columnas de fecha con zona horaria | Exporta a `csv` o `parquet`, o conviértelas a fechas sin zona |
| `No se pudo escribir …` | El archivo está abierto en Excel, o la carpeta está protegida | Ciérralo, o cambia `proyecto.directorio_salida` a una carpeta tuya |
| `el carácter '…' no existe en la codificación 'cp1252'` (o `latin-1`) | Tus datos tienen un emoji u otro carácter que esa codificación no puede guardar | En `exportacion.csv.codificacion` usa `"utf-8-sig"` (guarda cualquier carácter y Excel en Windows lo lee bien) |
| `FileNotFoundError` con una ruta larguísima / `OSError: [Errno 22]` | La ruta total supera el límite de Windows (unos 260 caracteres) | Mueve el proyecto a una carpeta corta (`C:\proyectos\preproc_template`) o apunta `proyecto.directorio_salida` a una carpeta corta |
| Rutas muy largas en Windows | Ruta total demasiado larga | Descomprime el proyecto en una carpeta corta (`C:\proyectos\preproc_template`) |
| Se llena el disco | Cada ejecución guarda una carpeta nueva | Borra las ejecuciones viejas de `salidas\` (la plantilla nunca las borra) |

---

## 7b. El dashboard

| Lo que ves | Causa | Qué hacer |
|---|---|---|
| `Faltan paquetes para el dashboard: streamlit, plotly` | El dashboard usa bibliotecas aparte | Con `(.venv)` activo: `python -m pip install -r requirements-dashboard.txt` |
| `No hay ejecuciones todavía` | La carpeta `salidas` está vacía o es otra | Ejecuta `python -m preproc`; o usa `--salidas CARPETA` |
| `Port 8501 is already in use` | Ya hay otro dashboard abierto | Ciérralo (`Ctrl + C`) o usa `--puerto 8502` |
| Una página dice «No hay datos de …» | Esa parte no se generó en la ejecución | Lee el consejo que muestra (casi siempre es una línea de `exportacion.generar`) y ejecuta de nuevo |
| Faltan «Antes vs después» o el puntaje de calidad | La ejecución no generó el reporte final | `exportacion.generar.reporte_final: true` |
| Los cambios del `settings.yaml` no aparecen | Ejecutaste la plantilla pero el dashboard muestra otra ejecución | En la barra lateral pulsa **Volver a leer la carpeta** y elige la ejecución nueva |
| Va lento | Dataset muy grande | Baja `dashboard.max_filas_graficos` en settings.yaml |
| `Error: puerto: debe ser mayor o igual a 1024` (o similar) | Valor inválido en el bloque `dashboard:` | Corrige esa línea (ver `docs/14`, sección 11) |

## 8. Preguntas frecuentes

**¿Se modifican mis datos originales?** No. Se leen y se exportan copias nuevas. `dataset_sin_cambios` es una copia exacta.

**¿Por qué no limpió nada?** Porque `limpieza.activar` (y el paso concreto) está en `false`, o el paso no tiene columnas en `por_columna`. Detectar no es tratar: la plantilla solo hace lo que escribes.

**¿Por qué la plantilla se detuvo en vez de "arreglarlo sola"?** Por diseño: prefiere avisar con un mensaje claro antes que adivinar y cambiar tus datos sin que lo sepas.

**¿Puedo ejecutarla dos veces con el mismo archivo?** Sí. Cada ejecución crea su propia carpeta `ejecucion_AAAAMMDD_HHMMSS`.

**¿Sirve para texto libre, imágenes o para entrenar un modelo?** No. Es solo para datos estructurados (numéricos, categóricos, fechas).

**¿Cómo repito exactamente un resultado?** Usa el mismo `settings.yaml` (o el `configuracion_usada.yaml` de esa ejecución) y el mismo archivo de datos; el `sha256` de la entrada queda en `resumen_ejecucion.json` para confirmar que es el mismo archivo.

**¿Qué hago con una columna en `revision_manual`?** Decide su tipo y escríbela en la lista correcta de `variables`. No es un error: es la plantilla pidiéndote que decidas en vez de adivinar.
