# Plantilla de preprocesamiento de datos (Python · Windows)

Un proyecto para **revisar y LIMPIAR tus datos** antes de analizarlos o de llevarlos a un modelo. Funciona con tablas (CSV, Excel o Parquet) que tengan columnas **numéricas**, **categóricas** y de **fechas**.

La idea: **no tocas el código**. Escribes en un archivo de texto (`configs/settings.yaml`) qué archivo de datos usar y cómo quieres tratarlo, ejecutas un comando y recibes reportes, tablas y gráficos en una carpeta nueva.

**Versión 2.0.0 — solo limpieza.** Entrega UN dataset limpio, en su escala y categorías originales (sin codificar ni escalar).  ·  Historial: `CHANGELOG.md`  ·  Índice de guías: `docs\00_indice.md`

### Qué hace

| Capacidad |
|---|
| Leer tu archivo y validar tu configuración |
| Detectar el tipo de cada columna (numérica, categórica, fecha, identificadora) |
| Diagnóstico inicial: nulos, duplicados, atípicos, etiquetas inconsistentes, fechas inválidas, huecos en series de tiempo, con **sugerencias** |
| **Limpieza numérica:** texto→número, infinitos, atípicos (IQR, Z-score, reglas de negocio, winsor), nulos (media, mediana, moda, constante, por grupo, KNN) |
| **Limpieza categórica:** espacios, mayúsculas, equivalencias que tú escribes, categorías raras, nulos categóricos |
| **Duplicados:** marcarlos (o eliminarlos con autorización) |
| **Fechas:** texto→fecha con formato explícito, rango esperado, zona horaria, claves repetidas, periodos faltantes |
| **Validación de calidad** (Pandera): reglas de rangos, valores permitidos, vacíos, repetidos, tipos y comparaciones con severidad **ERROR** (detiene), **WARNING** (avisa) o **REVIEW** (separa filas para revisar); Great Expectations opcional |
| **Diagnóstico final** (mismo análisis que el inicial, sobre el dataset final) y **reporte final antes/después**: tablas con el cambio de cada indicador, gráficos superpuestos (gris = antes, azul = después), operaciones aplicadas y, si quieres, una versión **HTML** de un solo archivo |
| Archivos de datos por ejecución: `dataset_sin_cambios` (el original), **`dataset_limpio`** (el que llevas a tu modelo: solo tus columnas originales) y, si la limpieza marcó algo, `marcas_de_limpieza` (las marcas 0/1 aparte) |
| Reportes en Markdown, tablas CSV y gráficos PNG; una carpeta nueva por ejecución (nunca se sobrescribe nada) |

### Qué NO hace (a propósito)

- No entrena modelos ni hace predicciones.
- No procesa texto libre (NLP), imágenes, audio ni video.
- No es una aplicación web ni tiene interfaz gráfica: se usa desde la terminal con un archivo de configuración.
- **No codifica categorías ni escala números** (One-Hot, ordinal, MinMax, Standard…). Eso lo hace la plantilla de modelos, en memoria, según lo que pida cada algoritmo (K-Means, PCA, DBSCAN, K-Prototypes…). Así el dataset limpio se puede reutilizar y cruzar con los clústeres usando los valores reales.
- No crea variables nuevas a partir de las fechas (año, mes, rezagos, ventanas) ni remuestrea: solo limpia y revisa las fechas.
- No modifica tus datos originales ni hace nada que no pidas en `settings.yaml`.

> **Tranquilo:** tus datos originales **nunca se modifican**. La limpieza escribe **archivos nuevos**, y solo hacen lo que tú pidas en `configs\settings.yaml` (columna por columna). Cómo elegir cada técnica: `docs\05_fase4_guia_principiante.md` (numéricas) `docs\06_fase5_guia_principiante.md` (categóricas y duplicados) `docs\07_fase6_guia_principiante.md` (fechas) `docs\08_fase7_guia_principiante.md` (validación de calidad) y `docs\09_fase8_guia_principiante.md` (reporte final antes y después). El mapa completo está en `docs\00_indice.md`.

---

## 1. Qué necesitas

- Un computador con **Windows 10 u 11**.
- **Python 3.11 o superior.** La plantilla se probó a fondo con **Python 3.13** (en Linux). Con **Python 3.14** se espera que funcione igual, pero **la primera vez que la corras en tu Windows tú lo confirmas**: sigue la sección 3 y, al terminar, la lista corta de comprobación (paso 3.5). Si la instalación (paso 2.6) fallara con 3.14, usa Python 3.13: se explica abajo.
- Conexión a internet **solo la primera vez** (para instalar las bibliotecas).
- Un editor de texto para modificar el archivo de configuración. Sirve el Bloc de notas, pero es más cómodo **Visual Studio Code** (gratis): https://code.visualstudio.com

---

## 2. Instalación (se hace una sola vez)

Los pasos se escriben en una ventana negra o azul llamada **terminal** (PowerShell). No tienes que entender los comandos: copia y pega uno por uno y pulsa **Enter**.

### Paso 2.1 — Descomprime el proyecto en una carpeta CORTA
Haz clic derecho sobre `preproc_template_v2.0.0.zip` → **Extraer todo…** y, en la ventana que aparece, **cambia la ubicación a una carpeta corta**, por ejemplo `C:\proyectos`.

> **Por qué una carpeta corta:** Windows tiene problemas con rutas de más de unos 260 caracteres, y la plantilla crea archivos con nombres largos dentro de `salidas\`. Evita también carpetas sincronizadas con **OneDrive** (Escritorio, Documentos), porque la sincronización puede bloquear archivos mientras se escriben.

**Ojo con la carpeta doble:** "Extraer todo" suele crear una carpeta con el nombre del zip y, **dentro**, la carpeta `preproc_template`. Por ejemplo: `C:\proyectos\preproc_template_v2.0.0\preproc_template`. **La carpeta que te sirve es la de más adentro: la que contiene `README.md`, `preproc`, `configs`, `datos`, `docs` y `requirements.txt`.** Puedes moverla a `C:\proyectos\preproc_template` para acortar la ruta.

### Paso 2.2 — Abre la terminal DENTRO de esa carpeta
1. Abre la carpeta `preproc_template` en el Explorador de archivos (la que contiene `README.md`).
2. Haz clic en la **barra de direcciones** (arriba, donde aparece la ruta de la carpeta).
3. Borra lo que dice, escribe `powershell` y pulsa **Enter**.

Se abre una ventana cuya última línea termina en `preproc_template>`. **Todos los comandos siguientes se escriben ahí.** (Los mismos comandos funcionan en el Símbolo del sistema, `cmd`.)

> Importante: los comandos deben ejecutarse **desde esa carpeta**. Si ejecutas desde otra, aparecerá el error `No module named preproc`.

### Paso 2.3 — Comprueba que tienes Python
```powershell
py --version
```
Debe responder algo como `Python 3.14.0` (cualquier versión **3.11 o mayor** sirve).

- Si dice que `py` no se reconoce, instala Python desde https://www.python.org/downloads/ y, en la primera pantalla del instalador, **marca la casilla "Add python.exe to PATH"**. Luego cierra la terminal y repite el paso 2.2.
- Si tienes **varias versiones** de Python, `py -0p` las lista, y `py -3.13 --version` comprueba una concreta.
- Usaremos `py` solo para **crear** el entorno (paso 2.4). Después de **activarlo** (paso 2.5), todos los comandos usan simplemente `python`.

### Paso 2.4 — Crea el "entorno virtual"
Es una carpeta (`.venv`) donde se instalan las bibliotecas **solo para este proyecto**, sin afectar el resto de tu computador.
```powershell
py -m venv .venv
```
Tarda unos segundos y no muestra nada si salió bien. Aparece una carpeta nueva `.venv`. **Esto se hace una sola vez.**

> Para crearlo con una versión concreta (por ejemplo la 3.13): `py -3.13 -m venv .venv`.

### Paso 2.5 — Activa el entorno virtual
Crear el entorno (paso 2.4) y **activarlo** son cosas distintas: el entorno se crea una vez, pero **se activa cada vez que abres una terminal nueva**.

```powershell
# PowerShell
.\.venv\Scripts\Activate.ps1
```
Sabrás que funcionó porque la línea de la terminal empieza con **`(.venv)`**.

Si PowerShell dice `la ejecución de scripts está deshabilitada en este sistema` (o `running scripts is disabled`), es una protección de Windows. Habilita los scripts **solo para esta ventana** (se olvida al cerrarla) y vuelve a activar:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Si usas el **Símbolo del sistema** (cmd) en vez de PowerShell:
```
.venv\Scripts\activate.bat
```

Para **desactivarlo** (opcional): escribe `deactivate` o cierra la ventana. No borra nada; el entorno sigue en la carpeta `.venv`.

> **Plan B sin activar:** si la activación no te funciona, puedes escribir `.\.venv\Scripts\python.exe` en lugar de `python` en cualquier comando de este README. Hace exactamente lo mismo.

### Paso 2.6 — Instala las bibliotecas
Con el entorno activado (debes ver `(.venv)`):
```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```
Tarda unos minutos (descarga pandas, matplotlib, etc.). Al final debe decir `Successfully installed ...`.

*Solo si vas a leer o guardar archivos Excel o Parquet*, instala además:
```powershell
python -m pip install -r requirements-formatos.txt
```

**Si la instalación falla** con `Failed building wheel`, `error: Microsoft Visual C++ 14.0 is required` o `No matching distribution found`, es casi seguro que alguna biblioteca todavía no publica su versión para tu Python (suele pasar con versiones muy nuevas). Solución: instala **Python 3.13** desde https://www.python.org/downloads/, desactiva el entorno (`deactivate`), borra la carpeta `.venv` (`rmdir /s /q .venv`) y repite desde el paso 2.4 con `py -3.13 -m venv .venv`.

### Paso 2.7 — Verifica la instalación
```powershell
python -c "import pandas, numpy, sklearn, yaml, pandera, matplotlib; print('Bibliotecas OK')"
python -m preproc --version
```
Deben aparecer `Bibliotecas OK` y `preproc 2.0.0`. Con eso **la instalación terminó**: no tienes que repetirla.

---

## 3. Ejecutar el proyecto

Cada vez que quieras ejecutar la plantilla (aunque ya la hayas instalado), haz **estas dos cosas primero**:

1. Abre la terminal **dentro de la carpeta `preproc_template`** (paso 2.2).
2. **Activa el entorno virtual** (paso 2.5): debes ver `(.venv)` al inicio de la línea.

Si ya tenías la terminal abierta y activada, sigue directo con el paso 3.1.

### Paso 3.1 — Revisa que la configuración esté bien (no procesa datos)
```powershell
python -m preproc --check-config
```
Debe mostrar `Configuración válida.` y un resumen. Si hay un error, el mensaje te dice **en qué línea y cómo arreglarlo**.

### Paso 3.2 — Ejecuta con el ejemplo incluido
```powershell
python -m preproc
```
Sin más indicaciones, usa el archivo **`configs\settings.yaml`**, que apunta a un dataset de práctica (`datos\ejemplos\mixto.csv`, inventado). Tarda de 10 a 30 segundos (la primera vez, un poco más). Verás mensajes de avance y, al final:
```
Listo. Resultados en: ...\salidas\ejecucion_AAAAMMDD_HHMMSS
```
Si en cambio ves `ERROR: …`, lee el mensaje completo (casi siempre dice la solución) y la sección 7.

### Paso 3.3 — Mira los resultados
Abre la carpeta **`salidas`** → entra a la carpeta `ejecucion_...` más reciente. Cada vez que ejecutas se crea una carpeta **nueva**; las anteriores no se tocan.

| Dónde | Qué es | Cómo leerlo |
|---|---|---|
| `reportes\deteccion_de_tipos.csv` | **Empieza por aquí.** Qué tipo detectó para cada columna y por qué. | Excel |
| `reportes\diagnostico_inicial.md` | El reporte completo en texto: hallazgos, nulos, duplicados, atípicos, categorías, fechas. | Visual Studio Code (ver abajo) |
| `reportes\diagnostico_inicial_*.csv` | Las mismas tablas, para abrirlas en Excel (incluye `…sugerencias_numericas.csv`). | Excel |
| `reportes\informe_numerico.md` | Resumen de la limpieza numérica (qué se hizo, con qué parámetros, antes y después). | Visual Studio Code |
| `reportes\numerico_*.csv` | Una tabla por paso: conversión, infinitos, atípicos, imputación. | Excel |
| `reportes\informe_categorico.md` | Resumen de la limpieza de etiquetas, nulos categóricos, categorías raras y duplicados. | Visual Studio Code |
| `reportes\categorico_*.csv` | Una tabla por paso (etiquetas, nulos y duplicados). | Excel |
| `reportes\informe_temporal.md` | Resumen de la limpieza de fechas (formato, rango, claves repetidas, periodos faltantes). | Visual Studio Code |
| `reportes\temporal_*.csv` | Una tabla por paso: fechas, claves repetidas y periodos faltantes. | Excel |
| `reportes\informe_validacion.md` | Resumen de la validación de calidad: qué reglas se cumplen y cuáles no (con su severidad ERROR / WARNING / REVIEW). | Visual Studio Code |
| `reportes\validacion_resultados.csv` | Una fila por regla: cumple / NO CUMPLE / NO SE PUDO EVALUAR. | Excel |
| `reportes\validacion_filas_para_revision.csv` | Solo si hay reglas REVIEW: las filas que una persona debe mirar (no se borran; en `datos\marcas_de_limpieza.csv` llevan `requiere_revision = 1`). | Excel |
| `reportes\filas_eliminadas.csv` | Solo si eliminaste filas (con autorización): número de fila y motivo. | Excel |
| `reportes\reporte_final.md` | **El resumen "antes y después"**: qué cambió en filas, columnas, nulos, duplicados, tipos y distribuciones, y qué operaciones se aplicaron. Con `reportes.html.activar: true` también se crea `reporte_final.html` (un solo archivo con gráficos; doble clic). | Visual Studio Code / navegador |
| `reportes\comparacion_*.csv` | Las tablas del reporte final (resumen, columnas, numéricas, categóricas, temporales, duplicados) y `operaciones_aplicadas.csv`. | Excel |
| `reportes\diagnostico_final.md` y `diagnostico_final_*.csv` | El mismo diagnóstico del inicio, pero del dataset final. | Visual Studio Code / Excel |
| `reportes\graficos\comparacion\*.png` y `graficos\final\*.png` | Gráficos antes/después (gris = antes, azul = después) y gráficos del dataset final. | Doble clic |
| `reportes\graficos\inicial\*.png` | Gráficos: mapa de nulos, histogramas, barras, series de tiempo. | Doble clic |
| `datos\dataset_sin_cambios.csv` | Copia exacta de tus datos (siempre el original). | Excel |
| `datos\dataset_limpio.csv` | **El resultado que llevas a tu modelo.** Tus datos después de la limpieza, en su escala y categorías originales, **con las mismas columnas que el original** (sin columnas nuevas). | Excel |
| `datos\marcas_de_limpieza.csv` | Solo si la limpieza marcó algo. Las marcas 0/1 (`es_duplicado`, `edad_cliente__era_nulo`, `requiere_revision`…): una fila por fila del dataset limpio, con `fila_original` y tus identificadores para cruzarlas. No es una transformación de tus datos. Se controla con `exportacion.marcas_de_limpieza` (`"archivo_aparte"` por defecto, `"dentro_del_dataset"` o `"no_guardar"`). | Excel |
| `logs\ejecucion.log` | Diario de lo que hizo el programa. **Si algo falla, mira aquí.** | Bloc de notas |
| `logs\registro_transformaciones.csv` | Qué operaciones se hicieron en cada columna. | Excel |
| `configuracion_usada.yaml` | Copia de la configuración usada (para repetir el resultado). | Bloc de notas |
| `resumen_ejecucion.json` | Resumen de la ejecución (estado, tiempos, advertencias). | Bloc de notas |

**Cómo ver el `.md` con tablas e imágenes:** abre el archivo con **Visual Studio Code** y pulsa `Ctrl + Shift + V` (vista previa). En el Bloc de notas se ve, pero como texto plano.

### Qué hacer con el resultado (llevarlo a tu plantilla de modelos)
El archivo que te sirve es **`datos\dataset_limpio.csv`** de la carpeta `ejecucion_…` más reciente: está en su escala, con sus categorías originales y **sin columnas nuevas**. Cópialo a la carpeta de entrada de tu plantilla de modelos (por ejemplo, la de aprendizaje no supervisado): ella codificará las categorías y escalará los números **en memoria**, según el algoritmo que uses. El archivo `reportes\deteccion_de_tipos.csv` te dice qué rol tiene cada columna (numérica, categórica, fecha, identificadora). Las columnas indicadoras que agrega la limpieza (`__era_nulo`, `__atipico`, `es_duplicado`, `requiere_revision`) las puedes dejar fuera del modelo si no las quieres.

### Paso 3.4 — Prueba los otros 4 ejemplos
```powershell
python -m preproc --config configs\ejemplos\numerico.yaml
python -m preproc --config configs\ejemplos\categorico.yaml
python -m preproc --config configs\ejemplos\temporal.yaml
python -m preproc --config configs\ejemplos\mixto.yaml
```
Cada uno usa un dataset inventado con problemas puestos a propósito (nulos, duplicados, atípicos, etiquetas mal escritas, fechas inválidas), para que veas qué detecta la plantilla.

### Paso 3.5 — Lista corta de comprobación (5 minutos)
Después del paso 3.2, confirma que **tu Windows** da los mismos resultados que se obtuvieron al desarrollar la plantilla. Abre la carpeta `salidas\ejecucion_…` más reciente:

| # | Qué mirar | Debe verse |
|---|---|---|
| 1 | La terminal, última línea | `Listo. Resultados en: …` |
| 2 | `resumen_ejecucion.json` | `"estado": "OK"`, filas **608 → 608**, columnas **14 → 24** |
| 3 | `reportes\comparacion_resumen.csv` (Excel) | Duplicados **8 → 8**; la fila "Celdas ausentes (solo columnas que existen antes y después)" **122 → 30**; "Columnas" **14 → 25** (el reporte cuenta también las 11 marcas, que se guardan en `marcas_de_limpieza.csv`; `dataset_limpio.csv` sigue con 14 columnas) |
| 4 | `reportes\reporte_final.md` (Visual Studio Code, `Ctrl+Shift+V`) | Texto con tablas, sin caracteres raros en las tildes |
| 5 | `reportes\graficos\comparacion\` | **14** imágenes PNG; al abrir una se ve el gris (antes) y el azul (después) |
| 6 | `logs\ejecucion.log` | No contiene la palabra `Traceback` |

Si **todo coincide**, la plantilla funciona en tu Windows. Para la comprobación completa (los 4 ejemplos, el HTML, una detención a propósito y las pruebas automáticas) usa `docs\15_lista_de_comprobacion_windows.md`. Si algo **no** coincide, ve a la sección 7: dice qué copiar para pedir ayuda.

---

## 4. Usar TUS propios datos

1. **Copia tu archivo** (por ejemplo `ventas.csv`) a la carpeta `datos\entrada`. El original nunca se modifica.
2. **Haz una copia de la configuración:** copia **`configs\plantilla_inicio.yaml`** y pégala en la misma carpeta con otro nombre, por ejemplo `configs\mi_proyecto.yaml`. (Es una plantilla mínima, con la limpieza apagada. No copies `settings.yaml`: es el ejemplo completo y trae columnas del dataset de práctica que tus datos no tienen.)
3. **Ábrela con Visual Studio Code** y cambia lo mínimo:
   ```yaml
   proyecto:
     nombre: "Mi_Proyecto"

   dataset:
     ruta: "ventas.csv"      # solo el nombre: se busca en datos\entrada
     formato: "csv"          # "csv", "excel" o "parquet"
   ```
   - **Si tu archivo está en otra carpeta** (por ejemplo `C:\Users\tu_usuario\Documents\ventas.csv`), escribe la ruta con **barras normales** o con **comillas simples**; con comillas dobles y `\` el YAML falla:
     ```text
     ruta: "C:/Users/tu_usuario/Documents/ventas.csv"      # correcto
     ruta: 'C:\Users\tu_usuario\Documents\ventas.csv'      # correcto (comillas simples)
     ruta: "C:\Users\tu_usuario\Documents\ventas.csv"      # INCORRECTO
     ```
   - Si al abrir el reporte ves letras raras (`Ã³`), cambia `codificacion` dentro de `dataset.csv` a `"cp1252"` o `"latin-1"`.
   - Si tu CSV separa con punto y coma (`;`), cambia `separador` a `";"`.
   - Deja vacías las listas de `variables` la primera vez: la plantilla detecta los tipos sola.
   - Cuando ya sepas qué quieres hacer (limpiar, validar), sigue `docs\10_usar_tus_propios_datos.md`.
4. **Valida y ejecuta**, indicando tu archivo con `--config`:
   ```powershell
   python -m preproc --config configs\mi_proyecto.yaml --check-config
   python -m preproc --config configs\mi_proyecto.yaml
   ```
5. **Revisa `reportes\deteccion_de_tipos.csv`.** Si alguna columna quedó como `revision_manual` o no te convence, escríbela tú en la lista correcta de `variables` (por ejemplo `numericas: ["descuento_pct"]`) y vuelve a ejecutar. **Lo que escribas manda siempre sobre la detección automática.**

**Reglas de YAML que conviene recordar** (están también al inicio de `configs\settings.yaml`):
- Usa **2 espacios** para la sangría, nunca la tecla Tab.
- Escribe **entre comillas** los textos: `"No"`, `"Sí"`, `","`, `";"`.
- Para encender o apagar usa `true` / `false` (minúsculas, sin comillas).
- Una lista se escribe `["a", "b"]`; vacía, `[]`.
- Una línea que empieza con `#` es un comentario.
- Las rutas se miden desde la carpeta principal del proyecto (la que contiene `preproc`), **no** desde `configs`.

---

## 5. Opciones del comando

```powershell
python -m preproc [opciones]
```
| Opción | Para qué sirve |
|---|---|
| *(ninguna)* | Ejecuta con `configs\settings.yaml`. |
| `--config RUTA` (o `-c`) | Ejecuta con otro archivo de configuración. |
| `--check-config` | Solo valida la configuración y muestra un resumen; no procesa datos. |
| `--version` | Muestra la versión. |

---

## 6. Probar que todo funciona (opcional)

El proyecto trae pruebas automáticas. Para ejecutarlas, la primera vez instala dos listas más (la herramienta de pruebas y los formatos Excel/Parquet, que algunas pruebas usan):
```powershell
python -m pip install -r requirements-dev.txt -r requirements-formatos.txt
python -m pytest -q
```
Al final debe decir algo como **`782 passed, 6 skipped`**. Es normal que se salten 6 pruebas si no instalaste Great Expectations (es opcional). El número exacto puede cambiar en versiones futuras. Si algo falla, copia el nombre del test y el error.

---

## 7. Si algo sale mal

| Mensaje o problema | Qué significa y qué hacer |
|---|---|
| `'py' no se reconoce…` | Python no está instalado o no está en el PATH. Reinstálalo marcando **Add python.exe to PATH** (paso 2.3). |
| `No module named preproc` | La terminal no está en la carpeta del proyecto. Repite el paso 2.2 (debes ver `preproc_template>` al final de la línea). |
| `No module named pandas` (u otra biblioteca) | Faltó instalar, o el entorno **no está activado** (no ves `(.venv)`). Actívalo (paso 2.5) y, si faltó instalar, repite el paso 2.6. |
| `py` abre la Microsoft Store, o `python` no funciona | Usa `py` solo para crear el entorno (paso 2.4); luego **activa** el entorno (paso 2.5) y `python` ya apunta al correcto. Si no logras activarlo, usa `.\.venv\Scripts\python.exe` en lugar de `python`. |
| `la ejecución de scripts está deshabilitada` / `running scripts is disabled` al activar | PowerShell bloquea scripts. Ejecuta `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` y activa de nuevo (paso 2.5), o usa `cmd` con `.venv\Scripts\activate.bat`. |
| `Failed building wheel` / `No matching distribution found` al instalar | Tu Python es demasiado nuevo para alguna biblioteca. Usa Python 3.13 (final del paso 2.6). |
| `tiene una ruta de Windows entre comillas dobles` o `expected escape sequence` | Escribiste una ruta con `\` entre comillas dobles. Usa `"C:/carpeta/archivo.csv"` o comillas simples (sección 4). |
| `PermissionError` / `No se pudo escribir …` | Hay un archivo de salida abierto en Excel, o la carpeta está sincronizada con OneDrive. Ciérralo, o mueve el proyecto a `C:\proyectos`. |
| `FileNotFoundError` con una ruta larguísima | La ruta supera el límite de Windows. Mueve el proyecto a una carpeta corta (paso 2.1). |
| `ERROR de configuración: …` | Tu YAML tiene un problema. El mensaje dice la línea y la clave exacta, y a veces sugiere la corrección ("¿Quisiste decir…?"). |
| `No se encontró el dataset` | Revisa `dataset.ruta`. Si escribes solo el nombre, el archivo debe estar en `datos\entrada`. |
| Letras raras (`Ã³`, `�`) | Cambia `dataset.csv.codificacion` a `"cp1252"` o `"latin-1"`. |
| `La validación encontró N regla(s) con severidad ERROR` | Una regla ERROR de `validacion` no se cumple y el proceso se detuvo a propósito. Abre `reportes\validacion_resultados.csv`, corrige los datos o la regla (o bájala a `WARNING`/`REVIEW`). Guía: `docs\08_fase7_guia_principiante.md`. |
| El reporte dice `revision_manual` | No es un error: la plantilla no está segura del tipo y te pide decidir (sección 4, paso 5). |
| Otra cosa | Abre `salidas\ejecucion_…\logs\ejecucion.log`: ahí está el detalle técnico. |

**Para pedir ayuda, copia estas tres cosas** (no envíes tus datos): (1) el mensaje **completo** de la terminal, (2) `logs\ejecucion.log` de esa ejecución y (3) `configuracion_usada.yaml`. Más errores explicados en `docs\12_solucion_de_problemas.md`.

---

## 8. Qué hay en cada carpeta

| Carpeta / archivo | Qué contiene |
|---|---|
| `configs\settings.yaml` | **El archivo que editas** (está comentado línea por línea). |
| `configs\plantilla_inicio.yaml` | **Punto de partida para tus datos** (mínima, todo apagado). |
| `configs\ejemplos\` | Configuraciones listas para los 4 datasets de práctica. |
| `datos\ejemplos\` | 4 datasets **sintéticos** (inventados) para practicar. |
| `datos\entrada\` | Aquí van tus datos reales (solo lectura: nunca se modifican). |
| `salidas\` | Resultados; una carpeta nueva por ejecución (se crea sola). |
| `preproc\` | El código (módulos pequeños, uno por responsabilidad). No necesitas tocarlo. |
| `tests\` | Pruebas automáticas (pytest). |
| `docs\` | Guías por fase: investigación, arquitectura y guía para principiantes (empieza por `00_indice.md`). |
| `scripts\` | Utilidades: `generate_sample_data.py` (regenera los 4 datasets de práctica). |
| `CHANGELOG.md` | Qué trajo cada versión. |
| `requirements*.txt` | Listas de bibliotecas a instalar. |

---

## 9. Glosario mínimo

- **Terminal / PowerShell:** ventana donde se escriben comandos.
- **Entorno virtual (`.venv`):** carpeta con las bibliotecas de este proyecto, separada del resto del computador.
- **YAML:** formato de texto simple para escribir configuraciones (`clave: valor`).
- **Dataset:** tu tabla de datos (filas = registros, columnas = variables).
- **Variable numérica / categórica / temporal / identificadora:** cantidad (edad), etiqueta (departamento), fecha, o código que identifica cada fila (`id_cliente`).
- **Valor atípico:** valor muy lejano al resto. La plantilla primero lo **detecta** y solo hace algo con él (marcar, limitar, vaciar…) si tú lo pides; borrar la fila exige una autorización aparte.
- **Imputar:** rellenar un dato que falta con un valor razonable (mediana, media…).
- **Nulo:** dato que falta.
- **Antes / después:** el dataset tal como se cargó frente al dataset final; el `reporte_final` los compara indicador por indicador.
- **Columna derivada:** columna nueva creada por la plantilla (un indicador de nulo, de atípico, de duplicado…). Aparece como `nueva` en el reporte final.
- **Validación / regla de calidad:** una condición que tus datos deben cumplir (por ejemplo, edad entre 0 y 120). Cada regla tiene una **severidad**: **ERROR** detiene, **WARNING** avisa, **REVIEW** separa filas para revisar a mano.

---

## 10. Hoja de ruta

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Investigación y arquitectura | ✔ |
| 2 | Cimientos: configuración, carga, registro, exportación | ✔ |
| 3 | Detección de tipos y diagnóstico inicial | ✔ |
| 4 | Módulo numérico (conversión, infinitos, atípicos, imputación) | ✔ |
| 5 | Módulo categórico (limpieza, categorías raras) y duplicados | ✔ |
| 6 | Módulo de fechas (formato, rango, claves repetidas, huecos) | ✔ |
| 7 | Validación con Pandera (ERROR / WARNING / REVIEW) + Great Expectations opcional | ✔ |
| 8 | Pipeline completo: diagnóstico final y reporte final antes/después (con HTML opcional) | ✔ |
| 9 | Documentación final y empaquetado | ✔ |
| 2.0.0 | **Solo limpieza:** se retira la transformación (la hace la plantilla de modelos) | ✔ **(esta versión)** |

Más detalle en `docs\02_arquitectura_y_hoja_de_ruta.md`.

---

## 11. Mapa de la documentación

| Quiero… | Abre |
|---|---|
| Saber por dónde empezar | `docs\00_indice.md` |
| Usar mis propios datos paso a paso | `docs\10_usar_tus_propios_datos.md` |
| Resolver un error | `docs\12_solucion_de_problemas.md` |
| Saber qué significa una palabra | `docs\13_glosario.md` |
| Ver **todas** las claves de `settings.yaml` | `docs\14_referencia_de_configuracion.md` |
| Comprobar que todo funciona en mi Windows | `docs\15_lista_de_comprobacion_windows.md` |
| Modificar o ampliar el código | `docs\11_como_extender_la_plantilla.md` |
