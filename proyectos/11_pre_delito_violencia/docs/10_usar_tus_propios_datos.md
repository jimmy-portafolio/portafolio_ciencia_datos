# Usar tus propios datos: flujo de trabajo recomendado

**Versión de la plantilla:** 2.1.1 · Para principiantes. No necesitas tocar código: solo el archivo de configuración.

> **Regla de oro:** la plantilla **no hace nada que no pidas**. Si dejas todo apagado, solo lee, mide y reporta. Cada paso de limpieza se enciende **columna por columna**. Y tus datos originales **nunca se modifican**.

---

## 1. El flujo en tres vueltas

No intentes configurar todo de una vez. Trabaja en **vueltas**; cada una tarda pocos minutos.

| Vuelta | Qué haces | Qué enciendes | Qué miras |
|---|---|---|---|
| **1. Mirar** | Cargar y diagnosticar. No se cambia nada. | Solo `dataset.*` | `reportes\deteccion_de_tipos.csv`, `reportes\diagnostico_inicial.md` |
| **2. Decidir y limpiar** | Elegir qué hacer con cada problema que apareció | `limpieza.*` (un paso a la vez) y `validacion` | `reportes\informe_numerico.md`, `informe_categorico.md`, `informe_temporal.md`, `reporte_final.md` |
| **3. Llevar al modelo** | Copiar `dataset_limpio.csv` a tu plantilla de modelos (ella codifica y escala) | — | `reporte_final.md` (antes y después) |

Entre vueltas, **vuelve a ejecutar**. Cada ejecución crea una carpeta nueva en `salidas\`, así que puedes comparar.

---

## 2. Vuelta 1: preparar el archivo de configuración

1. Copia tu archivo de datos a `datos\entrada\` (por ejemplo `ventas.csv`).
2. Copia **`configs\plantilla_inicio.yaml`** como `configs\mi_proyecto.yaml`. Es una plantilla mínima: solo carga y diagnostica, con la limpieza y la validación **apagadas**. (No copies `configs\settings.yaml` para empezar: es el ejemplo completo y menciona columnas del dataset de práctica que tus datos no tienen; falla con un error claro.)
3. En la copia cambia **solo** esto al principio:

```yaml
proyecto:
  nombre: "Mi_Proyecto"

dataset:
  ruta: "ventas.csv"            # solo el nombre: se busca en datos\entrada
  formato: "csv"                # "csv", "excel" o "parquet"
  identificadores: ["id_venta"] # la clave de cada fila (si existe)
```

4. Deja `limpieza` y `validacion` con `activar: false` por ahora.

5. Valida y ejecuta:
```powershell
.\.venv\Scripts\python.exe -m preproc --config configs\mi_proyecto.yaml --check-config
.\.venv\Scripts\python.exe -m preproc --config configs\mi_proyecto.yaml
```

6. Abre en este orden:
   1. `reportes\deteccion_de_tipos.csv`: ¿acertó el tipo de cada columna? Si no, escribe esa columna en la lista correcta de `variables` (manda sobre la detección). Las que quedaron como `revision_manual` son dudas que **te** toca resolver.
   2. `reportes\diagnostico_inicial.md`: nulos, duplicados, atípicos, etiquetas inconsistentes, fechas inválidas… con **sugerencias**.

---

## 3. Problemas típicos al cargar (y la clave que lo arregla)

| Síntoma | Qué cambiar |
|---|---|
| Letras raras (`Ã³`, `�`) | `dataset.csv.codificacion`: `"utf-8-sig"`, `"cp1252"` o `"latin-1"` |
| Una sola columna enorme / columnas mal partidas | `dataset.csv.separador`: `";"` (Excel en español) |
| Números con coma decimal (`12,5`) que se leen como texto | `dataset.csv.decimal: ","`. Si además traen punto de miles (`1.234,50`), usa `limpieza.conversion_numerica` con `decimal` y `separador_miles` |
| Códigos con ceros a la izquierda (`00123`) | La plantilla los detecta y los lee como texto sola (`dataset.proteger_codigos: true`) y te avisa. Si quieres forzar otra columna: `dataset.leer_como_texto: ["codigo"]` |
| "NA" es un dato real (por ejemplo Namibia) | Quita `"NA"` de `dataset.valores_nulos` |
| Archivo grande, solo quiero probar | `dataset.muestra_filas: 1000` |
| Excel con varias hojas | `dataset.excel.hoja: "NombreHoja"` |
| Archivo `.xls` antiguo | Ábrelo en Excel y guárdalo como `.xlsx` |
| Columnas que no quiero procesar | `dataset.columnas_excluir: ["notas"]` |

---

## 4. Vuelta 2: del diagnóstico a la configuración

Cada hallazgo del diagnóstico tiene una herramienta. **Enciende una a la vez** y revisa el reporte.

| Hallazgo en `diagnostico_inicial.md` | Qué configurar | Guía |
|---|---|---|
| Números guardados como texto (`"1.234,50"`; los símbolos como `$` o `kg` **no** se adivinan) | `limpieza.conversion_numerica` | `docs/05_fase4_guia_principiante.md` |
| Valores infinitos | `limpieza.infinitos` | `docs/05_…` |
| Atípicos (una edad de 200) | `limpieza.outliers` (primero *detectar*, luego decidir qué *hacer*) | `docs/05_…` |
| Nulos numéricos | `limpieza.nulos_numericos` (media, mediana, moda, constante, por grupo, KNN) | `docs/05_…` |
| Etiquetas mal escritas ("la paz", "La Paz ") | `limpieza.categorias` (espacios, mayúsculas, `mapa_equivalencias`) | `docs/06_fase5_guia_principiante.md` |
| Categorías muy poco frecuentes | `limpieza.categorias.agrupar_raras` | `docs/06_…` |
| Filas repetidas | `limpieza.duplicados` (por defecto solo **marca**) | `docs/06_…` |
| Fechas como texto, fechas inválidas, claves repetidas, huecos | `limpieza.fechas` | `docs/07_fase6_guia_principiante.md` |
| Valores que "no deberían existir" | `validacion` (reglas con ERROR / WARNING / REVIEW) | `docs/08_fase7_guia_principiante.md` |

**Detectar ≠ tratar.** El diagnóstico **detecta**; solo se **trata** lo que tú escribes en `por_columna`. Borrar filas exige además `autorizar_eliminacion: true`.

---

## 5. Vuelta 3: llevar el dataset limpio a tu plantilla de modelos

Cuando la limpieza te convenza, tu resultado es **`datos\dataset_limpio.csv`** (carpeta `ejecucion_…` más reciente). Está en su **escala y categorías originales**: sin codificar y sin escalar.

| Qué necesitas | Quién lo hace |
|---|---|
| Convertir categorías en números (One-Hot, ordinal…) | **La plantilla de modelos**, en memoria, según el algoritmo |
| Escalar o normalizar números (Standard, MinMax, Robust) | **La plantilla de modelos** |
| Logaritmo de una columna muy sesgada | **La plantilla de modelos** (o `limpieza.outliers` con `limitar` si solo quieres recortar extremos) |
| Año, mes, rezagos, ventanas, remuestreo | **La plantilla de modelos** o tu propio análisis; esta plantilla solo limpia las fechas |

Por qué se separa así: cada algoritmo pide transformaciones distintas (K-Means y PCA necesitan números escalados, K-Prototypes acepta categorías sin codificar, NMF exige valores no negativos). Mantener el dataset limpio aparte permite reutilizarlo en otras plantillas y **cruzar los clústeres con los valores reales** para interpretarlos.

Qué mirar antes de llevarlo:
- `reportes\deteccion_de_tipos.csv`: el rol de cada columna (numérica, categórica, fecha, identificadora).
- Las columnas **indicadoras** que agrega la limpieza (`<col>__era_nulo`, `<col>__atipico`, `es_duplicado`, `requiere_revision`): déjalas fuera del modelo si no las quieres.
- `reportes\reporte_final.md`: te muestra qué cambió, columna por columna (`docs/09_fase8_guia_principiante.md`).

---

## 6. Si vas a modelar después (aviso importante)

Esta plantilla **no entrena modelos ni separa entrenamiento y prueba**. Pero algunos pasos de limpieza calculan valores con **todas** las filas (media o mediana para imputar, límites de atípicos, categorías raras). Si luego modelas con aprendizaje **supervisado**, **separa primero** entrenamiento y prueba y calcula esos valores **solo con entrenamiento**; si no, hay **fuga de datos** (*data leakage*) y tus resultados se verán mejores de lo que son. Los informes lo recuerdan. (En aprendizaje no supervisado, como el clustering, no hay variable objetivo que filtrar, pero el cuidado sigue valiendo si vas a aplicar el modelo a datos nuevos.)

---

## 7. Buenas costumbres

- **Una copia de configuración por proyecto** (`configs\mi_proyecto.yaml`); no edites el de ejemplo.
- **Cambia una cosa y vuelve a ejecutar.** Si algo sale raro, sabes cuál fue.
- **Guarda la carpeta de la ejecución** que te sirvió: trae `configuracion_usada.yaml` (la receta exacta) y `resumen_ejecucion.json` (con la huella `sha256` de tu archivo de entrada).
- **Datos sensibles:** los logs y el registro de operaciones (`registro_transformaciones`) solo guardan cantidades. Los **reportes sí muestran estadísticas** (mínimos, máximos, categoría más frecuente) y `numerico_atipicos_detectados.csv` muestra valores de atípicos. **No los compartas** si tus datos son sensibles, o apaga esos reportes en `exportacion.generar`.
- **Datos reales de personas:** `datos\entrada\` es para ti. No subas esa carpeta a ningún lugar público.
- **Todas las claves** están explicadas en `docs/14_referencia_de_configuracion.md`.
