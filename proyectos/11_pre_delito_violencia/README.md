# Plantilla de preprocesamiento de datos (Python · Windows)

**Para qué sirve:** LIMPIAR una tabla de datos (CSV, Excel o Parquet) antes de analizarla o llevarla a un modelo. No tocas el código: escribes qué quieres en un archivo de texto (`configs\settings.yaml`), ejecutas un comando y recibes una carpeta nueva con el dataset limpio y los reportes.

**Versión 2.1.1** · Historial de cambios: `CHANGELOG.md` · Índice de todas las guías: `docs\00_indice.md`

**Qué hace:** detecta el tipo de cada columna, revisa nulos, duplicados, atípicos, etiquetas mal escritas y fechas, aplica **solo** la limpieza que tú pidas, valida reglas de calidad y te muestra un "antes y después".

**Qué NO hace:** no entrena modelos, no crea columnas nuevas, no codifica categorías ni escala números (eso lo hace tu plantilla de modelos). Y tus datos originales **nunca se modifican**: todo se escribe en archivos nuevos.

---

## 1. Instalación (se hace UNA sola vez)

Necesitas Windows 10/11 y **Python 3.11 o superior** (https://www.python.org/downloads/; en el instalador marca **Add python.exe to PATH**). Internet solo hace falta ahora, para descargar las bibliotecas.

**1) Descomprime en una carpeta corta.** Clic derecho en el `.zip` → *Extraer todo…* → elige algo como `C:\proyectos`. Evita Escritorio y Documentos (OneDrive bloquea archivos). Entra hasta la carpeta que contiene `README.md`, `preproc` y `configs`: esa es **la carpeta del proyecto**.

**2) Abre la terminal dentro de esa carpeta.** En el Explorador, haz clic en la barra de direcciones, borra el texto, escribe `powershell` y pulsa Enter. La última línea debe terminar en `preproc_template>`.

**3) Crea el entorno virtual** (una carpeta `.venv` con las bibliotecas solo de este proyecto):
```powershell
py -m venv .venv
```

**4) Actívalo.** Debe aparecer `(.venv)` al inicio de la línea:
```powershell
.\.venv\Scripts\Activate.ps1
```
Si dice *"la ejecución de scripts está deshabilitada"*, escribe esto y vuelve a activar:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```
(En `cmd` se activa con `.venv\Scripts\activate.bat`.)

**5) Instala las bibliotecas** (tarda unos minutos):
```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-formatos.txt
python -m pip install -r requirements-dashboard.txt
```
La 3.ª línea es para leer Excel/Parquet y la 4.ª para el dashboard. Si no los usarás, puedes omitirlas.

**6) Verifica:**
```powershell
python -c "import pandas, numpy, sklearn, yaml, pandera, matplotlib; print('Bibliotecas OK')"
python -m preproc --version
```
Debe decir `Bibliotecas OK` y `preproc 2.1.1`. **Listo: no repites nada de esto.**

> Si la instalación falla con `Failed building wheel` o `No matching distribution found`, tu Python es demasiado nuevo para alguna biblioteca: instala **Python 3.13**, borra la carpeta `.venv` y repite desde el paso 3 con `py -3.13 -m venv .venv`.

---

## 2. Cómo ejecutar (cada vez que lo uses)

1. Abre la terminal **dentro de la carpeta del proyecto** (paso 2 de arriba).
2. **Activa el entorno:** `.\.venv\Scripts\Activate.ps1` (debes ver `(.venv)`).
3. Ejecuta:
```powershell
python -m preproc
```
Sin más indicaciones usa `configs\settings.yaml`, que apunta a un dataset de práctica inventado. Tarda de 10 a 30 segundos y termina con:
```
Listo. Resultados en: ...\salidas\ejecucion_AAAAMMDD_HHMMSS
```
Abre la carpeta `salidas` → la carpeta `ejecucion_…` más reciente. Ahí está todo (sección 4).

> Si la activación no te funciona, escribe `.\.venv\Scripts\python.exe` en lugar de `python` en cualquier comando. Hace lo mismo.

---

## 3. Opciones para ejecutarlo

| Quiero… | Comando |
|---|---|
| Ejecutar con la configuración por defecto | `python -m preproc` |
| Ejecutar con **mi** archivo de configuración | `python -m preproc --config configs\mi_proyecto.yaml` |
| Solo comprobar que mi configuración está bien (no procesa datos) | `python -m preproc --config configs\mi_proyecto.yaml --check-config` |
| Ver la versión | `python -m preproc --version` |
| Ver la ayuda | `python -m preproc -h` |
| Probar un ejemplo numérico | `python -m preproc --config configs\ejemplos\numerico.yaml` |
| Probar un ejemplo de categorías | `python -m preproc --config configs\ejemplos\categorico.yaml` |
| Probar un ejemplo de fechas | `python -m preproc --config configs\ejemplos\temporal.yaml` |
| Probar un ejemplo mixto (los tres tipos) | `python -m preproc --config configs\ejemplos\mixto.yaml` |
| Probar un ejemplo de códigos con ceros (`007`) | `python -m preproc --config configs\ejemplos\codigos.yaml` |
| Ver los resultados en un **dashboard** en el navegador | `python -m preproc.dashboard` |

Cada ejecución crea una carpeta **nueva** en `salidas\`; las anteriores no se tocan.

---

## 4. Cómo es la salida

Dentro de `salidas\ejecucion_AAAAMMDD_HHMMSS\`:

```
ejecucion_AAAAMMDD_HHMMSS\
├── datos\
│   ├── dataset_limpio.csv          ← EL RESULTADO: tus datos ya limpios
│   ├── dataset_sin_cambios.csv     ← copia exacta del original
│   └── marcas_de_limpieza.csv      ← avisos 0/1 (duplicado, era nulo, revisar…), aparte
├── reportes\
│   ├── deteccion_de_tipos.csv      ← qué tipo detectó en cada columna
│   ├── diagnostico_inicial.md      ← problemas encontrados en tus datos
│   ├── reporte_final.md            ← "antes y después" de la limpieza
│   ├── informe_validacion.md       ← reglas de calidad: cuáles se cumplen
│   └── graficos\                   ← imágenes PNG
├── logs\ejecucion.log              ← diario de lo que pasó (míralo si algo falla)
├── resumen_ejecucion.json          ← estado final: OK o ERROR, filas, tiempos
└── configuracion_usada.yaml        ← copia de la configuración (para repetir el resultado)
```

**Qué abrir y en qué orden:**

1. `resumen_ejecucion.json` → debe decir `"estado": "OK"`.
2. `reportes\diagnostico_inicial.md` → qué problemas tienen tus datos.
3. `reportes\reporte_final.md` → qué cambió la limpieza.
4. `datos\dataset_limpio.csv` → el archivo que llevas a tu modelo.

Los `.md` se leen mejor con **Visual Studio Code** (https://code.visualstudio.com): ábrelo y pulsa `Ctrl + Shift + V`. Los `.csv` se abren con Excel.

**Importante sobre `dataset_limpio.csv`:**
- Tiene **las mismas columnas que tu original**; nunca agrega columnas nuevas.
- Las marcas de limpieza van aparte, en `marcas_de_limpieza.csv` (solo existe si la limpieza marcó algo). Cada fila trae `fila_original` para cruzarla con tus datos.
- Solo se crea si `exportacion.generar.dataset_limpio` está en `true` (ya lo está en `configs\settings.yaml`).

---

## 5. Cómo ejecutarlo con TU dataset nuevo

Hazlo en **dos vueltas**. Primero miras tus datos (sin cambiar nada) y después decides qué limpiar.

### Vuelta 1 — Mirar tus datos

1. **Copia tu archivo** (por ejemplo `ventas.csv`) a la carpeta `datos\entrada\`.
2. **Copia la plantilla de configuración:** copia `configs\plantilla_inicio.yaml` y pégala en la misma carpeta con el nombre `configs\mi_proyecto.yaml`. *(No uses `settings.yaml` para empezar: menciona columnas del dataset de práctica.)*
3. **Ábrela con Visual Studio Code** y cambia solo estas líneas:
```yaml
proyecto:
  nombre: "Mi_Proyecto"

dataset:
  ruta: "ventas.csv"             # solo el nombre: se busca en datos\entrada
  formato: "csv"                 # "csv", "excel" o "parquet"
  identificadores: ["id_venta"]  # la columna que identifica cada fila (si existe)
```
4. **Comprueba y ejecuta:**
```powershell
python -m preproc --config configs\mi_proyecto.yaml --check-config
python -m preproc --config configs\mi_proyecto.yaml
```
5. **Abre** `reportes\deteccion_de_tipos.csv` (¿acertó el tipo de cada columna?) y `reportes\diagnostico_inicial.md` (¿qué problemas tienen tus datos?).

Esta vuelta **solo mira y reporta**: todavía no limpia ni crea `dataset_limpio.csv`.

Si algo sale mal al leer el archivo:

| Síntoma | Qué cambiar en `mi_proyecto.yaml` |
|---|---|
| Letras raras (`Ã³`) | `dataset.csv.codificacion: "cp1252"` (o `"latin-1"`) |
| Una sola columna enorme | `dataset.csv.separador: ";"` |
| Decimales con coma (`12,5`) | `dataset.csv.decimal: ","` |
| Tu archivo está en otra carpeta | `ruta: "C:/Users/tu_usuario/Documents/ventas.csv"` (con barras normales `/`, nunca `\` entre comillas dobles) |
| Una columna salió con el tipo equivocado | escríbela tú en la lista correcta de `variables` (por ejemplo `numericas: ["descuento_pct"]`); lo que escribes manda |

### Vuelta 2 — Limpiar

1. En `mi_proyecto.yaml`, enciende la limpieza y la entrega del resultado:
```yaml
limpieza:
  activar: true
  nulos_numericos:
    activar: true
    por_columna:
      edad: { estrategia: "mediana" }   # cambia "edad" por una columna tuya

exportacion:
  generar:
    dataset_limpio: true
```
2. **Cada paso de limpieza se pide columna por columna.** Sin pedir nada, `dataset_limpio.csv` queda igual al original. Para ver las opciones (nulos, atípicos, etiquetas, duplicados, fechas, validación), abre la parte `limpieza:` de `configs\settings.yaml`: cada línea trae **"QUÉ ES"** y **"OPCIONES"**, y puedes copiar los bloques que necesites.
3. Ejecuta de nuevo con `--config configs\mi_proyecto.yaml`, mira `reportes\reporte_final.md` y repite. **Cambia una cosa a la vez**, así sabes qué provocó cada cambio.

Guía completa paso a paso: `docs\10_usar_tus_propios_datos.md`. Todas las opciones de configuración: `docs\14_referencia_de_configuracion.md`.

**Reglas del archivo YAML:** sangría con **2 espacios** (nunca Tab); textos entre comillas (`"Sí"`, `";"`); `true` / `false` en minúscula; listas como `["a", "b"]` (vacía: `[]`); una línea con `#` es un comentario.

---

## 6. Dashboard (opcional)

Una página que se abre en tu navegador y muestra los resultados con gráficos. **Solo lee**: no cambia ningún dato.

```powershell
python -m preproc.dashboard
```
Se abre en `http://localhost:8501`. Para cerrarlo, vuelve a la terminal y pulsa `Ctrl + C`. Antes debes haber ejecutado la plantilla al menos una vez, y haber instalado `requirements-dashboard.txt` (paso 5 de la instalación). Si ejecutas la plantilla de nuevo con el dashboard abierto, pulsa **Volver a leer la carpeta** en la barra lateral. Guía de cada página: `docs\16_dashboard_guia_principiante.md`.

---

## 7. Si algo sale mal

| Mensaje o problema | Qué hacer |
|---|---|
| `'py' no se reconoce` | Reinstala Python marcando **Add python.exe to PATH** y abre una terminal nueva. |
| `No module named preproc` | La terminal no está en la carpeta del proyecto (debe terminar en `preproc_template>`). |
| `No module named pandas` (u otra) | El entorno no está activado (no ves `(.venv)`) o faltó instalar. Actívalo y repite el paso 5 de la instalación. |
| `la ejecución de scripts está deshabilitada` | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` y activa de nuevo. |
| `ERROR de configuración: …` | Tu YAML tiene un error. El mensaje dice la línea y la clave exacta. |
| `No se encontró el dataset` | Revisa `dataset.ruta`; si es solo el nombre, el archivo debe estar en `datos\entrada`. |
| `PermissionError` / `No se pudo escribir` | Un archivo de salida está abierto en Excel, o el proyecto está en OneDrive. Ciérralo o muévelo a `C:\proyectos`. |
| `La validación encontró N regla(s) con severidad ERROR` | Una regla de `validacion` no se cumple y el proceso se detuvo a propósito. Abre `reportes\validacion_resultados.csv`. |
| Un código como `007` aparece como `7` | La plantilla ya lo protege y avisa; si falla otra columna: `dataset.leer_como_texto: ["codigo"]`. |
| Otra cosa | Abre `logs\ejecucion.log` de la última ejecución: ahí está el detalle. |

**Para pedir ayuda, copia tres cosas** (no envíes tus datos): el mensaje **completo** de la terminal, `logs\ejecucion.log` y `configuracion_usada.yaml`. Más casos en `docs\12_solucion_de_problemas.md`.

---

## 8. Más información

| Carpeta o archivo | Para qué sirve |
|---|---|
| `configs\settings.yaml` | El ejemplo completo y comentado línea por línea. |
| `configs\plantilla_inicio.yaml` | Punto de partida para tus propios datos. |
| `configs\ejemplos\` y `datos\ejemplos\` | 5 ejemplos listos con datos inventados. |
| `datos\entrada\` | Aquí van tus datos reales (solo lectura). |
| `salidas\` | Resultados; una carpeta nueva por ejecución. |
| `docs\` | Guías para principiantes; empieza por `docs\00_indice.md`. |
| `CHANGELOG.md` | Qué trajo cada versión. |

**Probar que todo funciona (opcional):**
```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```
Debe terminar con `passed` y sin `failed` (se saltan unas pocas pruebas opcionales; es normal).

**Sobre las pruebas:** la plantilla se probó a fondo en Linux con Python 3.13. En tu Windows (Python 3.14) se espera que funcione igual, pero **la primera vez lo confirmas tú** con la lista corta de `docs\15_lista_de_comprobacion_windows.md`.
