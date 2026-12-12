# Fase 7 — Validación de calidad (ERROR / WARNING / REVIEW): guía para principiantes

**Versión de la plantilla:** 0.7.0 · **Fecha:** 18 de noviembre de 2026
**Qué hace esta versión:** además de la limpieza, ahora puede **comprobar reglas de calidad** sobre tus datos (rangos, valores permitidos, vacíos, repetidos, tipos, infinitos, comparaciones entre columnas) usando **Pandera**, y decidir qué pasa cuando una regla **no se cumple**: detener el proceso (**ERROR**), avisar y seguir (**WARNING**) o **separar las filas dudosas** para que una persona las revise (**REVIEW**). Opcionalmente pide una segunda opinión a **Great Expectations**.
**Qué NO hace todavía:** el reporte final con gráficos antes/después (Fase 8). Tampoco **corrige** datos: validar es *mirar y avisar*, no cambiar.

---

## 1. La idea en una frase

> Tú escribes **reglas** en `configs\settings.yaml` (bloque `validacion`). La plantilla las comprueba y, según la **severidad** de cada regla, **detiene**, **avisa** o **marca filas**. Nunca borra ni corrige nada por su cuenta.

### Las tres severidades

| Severidad | Qué pasa cuando la regla NO se cumple | Cuándo usarla | Qué verás |
|---|---|---|---|
| **ERROR** | El proceso **se detiene** (después de guardar el informe y el dataset original). El estado final es `ERROR` y el código de salida es 1. | Algo que **no puede** ser así: un identificador repetido, una columna imprescindible que no está, muy pocas filas. | Un mensaje en PowerShell con la regla que falló, y `reportes\validacion_resultados.csv`. |
| **WARNING** | El proceso **sigue**. Queda una **advertencia** en `resumen_ejecucion.json` y en el log. | Algo que conviene saber pero no impide trabajar: demasiados vacíos, un valor de categoría raro. | La advertencia en `advertencias` del resumen. |
| **REVIEW** | El proceso **sigue**. Las filas dudosas se **listan** y se **marcan** (no se borran). | Datos **individuales** que una persona debe mirar: una edad de 200, una fecha de fin anterior a la de inicio. | `reportes\validacion_filas_para_revision.csv` y la columna `requiere_revision` (0/1). |

**REVIEW solo existe para reglas que señalan *filas*** (rangos, valores aceptados, identificadores únicos, sin infinitos, comparaciones). Una regla como "máximo 5 % de vacíos" mira **toda la columna**, no una fila concreta; ahí solo puedes elegir `ERROR` o `WARNING`. Si escribes `REVIEW` donde no corresponde, la plantilla te lo dice antes de empezar.

---

## 2. Dos momentos: validación **previa** y validación **final**

| Momento | Cuándo | Sobre qué datos | Qué reglas |
|---|---|---|---|
| **Previa** | Justo después de cargar, **antes de limpiar** | El dataset recién cargado | `columnas_obligatorias` y `minimo_filas` |
| **Final** | Después de limpiar | El dataset que elijas con `aplicar_a` | Todas las demás (y `minimo_filas` otra vez) |

¿Para qué sirve la previa? Para **no perder tiempo**: si falta una columna imprescindible, no tiene sentido limpiar. La plantilla se detiene de inmediato, sin tocar nada.

### ¿Sobre qué dataset se valida? — `aplicar_a`

| Valor | Significado |
|---|---|
| `null` (por defecto) | El dataset **limpio** si `limpieza.activar` es `true`; si no, el **original**. |
| `"original"` | El dataset tal como se cargó. |
| `"limpio"` | El resultado de la limpieza (exige `limpieza.activar: true`). |
| `["original", "limpio"]` | Los dos, por separado. |

> ℹ️ Desde la 2.0.0 la plantilla **no escala ni codifica**: el dataset `limpio` conserva las unidades y las categorías originales, así que un rango `0–100` sigue teniendo sentido. Solo se valida `original` y/o `limpio`.

---

## 3. Las reglas, una por una

Todas se escriben dentro de `validacion:` en `configs\settings.yaml`. El archivo principal ya trae un ejemplo completo y comentado.

### 3.1 `columnas_obligatorias` (previa)

```yaml
columnas_obligatorias:
  columnas: ["id_venta", "fecha_venta", "monto_total"]
  severidad: "ERROR"        # "ERROR" o "WARNING"
```
Comprueba que esas columnas **existan** en el archivo cargado.

### 3.2 `minimo_filas` (previa y final)

```yaml
minimo_filas: { valor: 100, severidad: "ERROR" }    # valor: null = no se comprueba
```
Se evalúa antes y después de limpiar. Útil si una limpieza muy agresiva podría dejar casi sin datos.

### 3.3 `max_proporcion_nulos`

```yaml
max_proporcion_nulos:
  por_defecto: 0.20                 # 0.20 = 20 %: para todas las columnas que no estén en por_columna
  por_columna: { monto_total: 0.05 }
  severidad: "WARNING"
```
Falla si la columna tiene **más** vacíos que ese porcentaje (justo el límite **sí** cumple). `por_columna` manda sobre `por_defecto`. Las columnas que **creó la plantilla** (indicadores `__invalida`, columnas one-hot, `requiere_revision`…) **no** entran en `por_defecto`.

### 3.4 `rangos`

```yaml
rangos:
  edad_cliente:  { minimo: 0, maximo: 120, severidad: "REVIEW" }
  fecha_venta:   { minimo: "2025-01-01", maximo: "2026-12-31", severidad: "REVIEW" }   # fechas: ENTRE COMILLAS
```
Los límites son **inclusivos**. Puedes escribir solo `minimo` o solo `maximo`. Los **vacíos no fallan** un rango (para eso está `max_proporcion_nulos`). Con fechas con zona horaria se compara la **hora del reloj**.

### 3.5 `valores_aceptados`

```yaml
valores_aceptados:
  estado_transaccion: { valores: ["Completada", "Pendiente", "Cancelada", "Devuelta"], severidad: "WARNING" }
```
> ⚠️ **Escribe los valores entre comillas.** En YAML, `Si`, `No`, `Yes`, `On` **sin comillas** se leen como verdadero/falso. La plantilla lo detecta y te lo explica, pero el hábito correcto es siempre usar comillas.

No mezcles textos y números en la misma lista.

### 3.6 `identificadores_unicos`

```yaml
identificadores_unicos:
  columnas: ["id_venta"]
  severidad: "ERROR"        # o "REVIEW" para listar los repetidos sin detener
```
Marca **todas** las filas que comparten un valor repetido (si el id 7 aparece dos veces, se señalan las dos). Los vacíos no cuentan como repetidos.

### 3.7 `tipos_esperados`

```yaml
tipos_esperados:
  por_columna: { monto_total: "numerica", fecha_venta: "temporal" }     # "numerica" | "categorica" | "temporal"
  severidad: "ERROR"
```
Comprueba el **tipo real** de la columna en el dataset validado (un booleano cuenta como categórico, no como numérico).

### 3.8 `sin_infinitos`

```yaml
sin_infinitos: { activar: true, columnas: [], severidad: "ERROR" }      # columnas: [] = todas las numéricas
```
Un infinito (`inf`, `-inf`) suele aparecer al dividir entre cero o al aplicar logaritmo a 0. Estropea promedios y escalados.

### 3.9 `comparaciones`

```yaml
comparaciones:
  - { izquierda: "fecha_fin", operador: ">=", derecha: "fecha_inicio", severidad: "REVIEW" }
  - { izquierda: "precio_final", operador: "<=", derecha: "precio_lista", severidad: "REVIEW" }
```
Operadores: `>`, `<`, `>=`, `<=`, `==`, `!=`. Solo se comparan **dos columnas numéricas** o **dos de fecha**. Una fila donde alguna de las dos esté vacía **no falla** (no se puede comparar).

### 3.10 Si una regla no se puede evaluar

Ejemplo: pides un rango sobre una columna que no existe, o sobre una columna de texto. La plantilla **no se cae**: la regla aparece como `NO SE PUDO EVALUAR` en `validacion_resultados.csv`, con el motivo. Su severidad es la que escribiste, **excepto REVIEW, que baja a WARNING** (si no se pudo evaluar no hay filas que separar, pero sí conviene que alguien lo vea).

---

## 4. Qué hacer con las filas REVIEW

1. Abre `reportes\validacion_filas_para_revision.csv`. Columnas:
   - `fila`: posición en el dataset validado (1 = primera fila de datos).
   - `fila_original`: posición en el **archivo que cargaste** (útil si la limpieza eliminó filas).
   - `reglas`: qué reglas señalaron esa fila (`R001, R003`…). El detalle de cada regla está en `validacion_resultados.csv`.
   - `columnas`: qué columnas intervienen.
2. En `datos\marcas_de_limpieza.csv` verás la columna **`requiere_revision`** (1 = revisar; se cruza con `dataset_limpio` por `fila_original` o por tu identificador). Con ella puedes filtrar en Excel o en pandas.
3. **Tú decides** qué hacer: corregir en el archivo de origen, ignorar, o excluir esas filas en tu propio análisis posterior. La plantilla **nunca borra** una fila REVIEW.

Para no crear la columna: `marcar_filas_en_dataset: false` (la lista de filas se escribe igual).
Si tu dataset **ya tiene** una columna llamada `requiere_revision`, la plantilla se detiene (**nunca sobrescribe columnas**): renómbrala primero.

### ¿Y los valores?

Por privacidad, los informes de validación **no muestran valores de tus datos** (solo posiciones de filas y nombres de regla). Si necesitas verlos en el informe:

```yaml
incluir_valores_en_reporte: true     # añade la columna 'valores' (por ejemplo "edad=200.0")
```
El informe avisará que **no debes compartirlo** si los datos son sensibles. Los **logs** y el **registro de transformaciones** nunca llevan valores, pase lo que pase.

---

## 5. ¿Qué pasa cuando hay un ERROR?

1. Se **guardan** los informes de validación (`reportes\`), el log, el registro y el **dataset original** (`datos\dataset_sin_cambios.csv`).
2. **No** se exporta `dataset_limpio` (para que nadie use por error datos que no pasaron la validación).
   - Si quieres inspeccionarlos igualmente: `exportar_si_hay_error: true` (exporta lo que ya se haya generado).
3. PowerShell muestra el mensaje con **cada regla ERROR** (`R002: 'id_venta' no tiene valores repetidos. 2 fila(s) no cumplen…`) y el estado final es `ERROR` (código de salida 1).

Tienes tres caminos: **corregir los datos**, **corregir la regla** (¿el límite está bien puesto?), o **bajar la severidad** a `WARNING`/`REVIEW` si no es crítica.

---

## 6. Great Expectations (opcional y avanzado)

**Great Expectations** es otra librería de validación. En esta plantilla es una **segunda opinión**: Pandera **decide** (es la que produce ERROR/WARNING/REVIEW) y Great Expectations vuelve a comprobar **las reglas que sabe expresar** para ver si coincide.

```yaml
great_expectations:
  activar: true
```
Antes hay que instalarla (pesa bastante): `python -m pip install great-expectations`. Si activas la opción sin instalarla, la plantilla se detiene **al principio** con ese mismo consejo.

- Se comparan: `rangos` numéricos, `valores_aceptados`, `identificadores_unicos`, `max_proporcion_nulos` y `minimo_filas`. El resto aparece como `no comparada`.
- El resultado queda en `reportes\validacion_great_expectations.csv` (columna `coinciden`: `sí` / `NO`).
- Si **no coinciden**, se añade una **WARNING** (suele ser un caso de borde, por ejemplo cómo cada librería trata un vacío). El resultado oficial sigue siendo el de Pandera.

Si no la necesitas, déjala en `false`: la plantilla funciona completa sin ella.

---

## 7. Archivos que se generan

| Archivo (en `reportes\`) | Qué contiene |
|---|---|
| `informe_validacion.md` | Resumen legible de toda la validación |
| `validacion_previa.csv` | Resultado de la validación previa (solo si hubo hallazgos) |
| `validacion_resumen.csv` | Por dataset: filas, reglas, cuántas cumplen, cuántas ERROR/WARNING/REVIEW |
| `validacion_resultados.csv` | **Una fila por regla**: las que no cumplen primero, y al final las que cumplen |
| `validacion_filas_para_revision.csv` | Filas señaladas por reglas REVIEW (solo si las hay) |
| `validacion_great_expectations.csv` | Comparación con Great Expectations (solo si la activaste) |

Además, `resumen_ejecucion.json` incluye el bloque `validacion` con el `estado` (`OK`, `CON_AVISOS` o `ERROR`) y las cantidades. Se pueden apagar los informes con `exportacion.generar.resultados_validacion: false` (el resumen JSON se escribe siempre).

---

## 8. Errores frecuentes y cómo leerlos

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| `REVIEW separa FILAS, pero esta regla no señala filas concretas` | Pusiste `REVIEW` en `max_proporcion_nulos`, `tipos_esperados`, `columnas_obligatorias` o `minimo_filas` | Usa `ERROR` o `WARNING` |
| `se leyó como verdadero/falso` | Escribiste `Si`/`No` sin comillas en `valores` | Ponlos entre comillas: `"Si"`, `"No"` |
| `'minimo' es mayor que 'maximo'` | Límites al revés | Corrígelos |
| `pide validar el dataset 'limpio', pero limpieza.activar está en false` | `aplicar_a` y el resto del YAML no coinciden | Activa la limpieza o valida el `original` |
| `no hay ninguna regla escrita` (advertencia) | `validacion.activar: true` pero sin reglas | Escribe al menos una regla |
| `ya existe ... 'requiere_revision'` | Tu dataset tiene una columna con ese nombre | Renómbrala en el origen |
| `NO SE PUDO EVALUAR` (en el CSV) | La columna no existe o su tipo no encaja con la regla | Lee la columna `detalle` y corrige la regla |
| `Great Expectations no está instalado` | Activaste GE sin instalarlo | `python -m pip install great-expectations` o ponlo en `false` |
| `La validación encontró N regla(s) con severidad ERROR` | Una o más reglas ERROR no se cumplen | Mira `validacion_resultados.csv`; corrige datos, regla o severidad |

---

## 9. Lista de comprobación en Windows (la haces tú)

Esta versión se probó en Linux con Python 3.13 (pandas 3.0.5 y 3.1.1, Pandera 0.36.0, Great Expectations 1.25.0); **falta que la verifiques en tu Windows con Python 3.14**:

1. Abre **PowerShell** en la carpeta `preproc_template` y activa tu entorno (`.venv\Scripts\Activate.ps1`).
2. Instala/actualiza: `python -m pip install -r requirements.txt`.
3. Comprueba la configuración: `python -m preproc --check-config -c configs\settings.yaml`.
4. Ejecuta con el archivo principal: `python -m preproc -c configs\settings.yaml`.
5. Abre `salidas\ejecucion_…\reportes\validacion_resumen.csv` y comprueba: dataset `limpio`, **608 filas**, **28 reglas**, **27 cumplen**, **1 REVIEW**, **16 filas para revisión**. Esa regla REVIEW es `id_venta` repetido.
6. En `datos\marcas_de_limpieza.csv` filtra `requiere_revision = 1`: deben salir 16 filas.
7. **Prueba un ERROR a propósito:** en una copia de `settings.yaml` cambia `identificadores_unicos.severidad` a `"ERROR"` y ejecuta. Debe terminar con el mensaje de validación, existir `datos\dataset_sin_cambios.csv` y **no** existir `dataset_limpio.csv`.
8. (Opcional) Instala Great Expectations, pon `great_expectations.activar: true` y revisa `validacion_great_expectations.csv`.
9. Ejecuta las pruebas: `python -m pytest -q`. Deben pasar todas (las de Great Expectations se saltan si no está instalada).
10. Si algo falla, copia el mensaje completo de PowerShell y la carpeta `logs\` de esa ejecución.
