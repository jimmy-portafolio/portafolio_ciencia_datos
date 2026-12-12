# Fase 3 — Detección de tipos y diagnóstico inicial: guía para principiantes

> 📌 **Nota de la versión 2.0.0:** esta guía describe cómo se diseñó/construyó esa fase. Desde la 2.0.0 la plantilla **solo limpia**: el bloque `transformacion` (escalado, logaritmo, codificación, componentes de fecha, rezagos, ventanas y remuestreo) **ya no existe** y solo se exporta `dataset_limpio`. Lo que aquí se mencione sobre transformar es **histórico**; para la configuración vigente mira `configs\settings.yaml` y `docs/14_referencia_de_configuracion.md`.

**Versión de la plantilla:** 0.3.0 · **Fecha:** 17 de noviembre de 2026
**Qué hace esta versión:** además de lo de la Fase 2, ahora **clasifica cada columna** (numérica, categórica, temporal, identificadora o "revisión manual") y genera un **diagnóstico inicial** del dataset: tablas, un reporte en Markdown y gráficos PNG.
**Qué NO hace todavía:** limpiar, imputar, tratar atípicos, escalar, codificar ni validar con Pandera (Fases 4 a 8). **Nada de esta fase modifica tus datos**: solo mide y describe.

---

## 1. La idea central: tener números no significa ser numérica

| Columna | Valores | ¿Qué es? | Por qué |
|---|---|---|---|
| `edad` | 23, 41, 56 | **numérica** | Se puede promediar y comparar. |
| `codigo_departamento` | 1, 2, 3 … 9 | **categórica** | Son *nombres* de departamentos escritos con números. Promediarlos no tiene sentido. |
| `id_cliente` | 5001, 5002, … | **identificadora** | Identifica a cada persona; no se promedia ni se usa para predecir. |
| `fecha_venta` | "2026-03-15" | **temporal** | Es una fecha escrita como texto. |
| `version_sistema` | 1, 1, 1, 1 | **revisión manual** | Todas las filas valen lo mismo: no aporta información. |

Para decidir, la plantilla combina **tres pistas**: el tipo de dato, el **nombre** de la columna y **cuántos valores distintos** tiene. Si las pistas no alcanzan, **no adivina**: la deja en `revision_manual` y te pide que decidas tú.

### Las reglas, en orden (la primera que se cumple decide)

| N.º | Regla | Resultado |
|---|---|---|
| 1 | Lo que escribiste tú en `variables` o `dataset.identificadores` | **Tu decisión manda siempre** (`origen = manual`) |
| 2 | Columna vacía o con un solo valor | revision_manual |
| 3 | Fecha real (tipo datetime) | temporal |
| 4 | Verdadero/falso | categórica (binaria) |
| 5 | Texto que coincide con un formato de fecha de `formatos_fecha` (≥ 90 %) | temporal. Entre 50 % y 90 % → revision_manual |
| 6 | Nombre con "id" y casi sin repetir (≥ 95 % distintos) | identificadora |
| 7 | Nombre con "cod", "codigo" o "code" | categórica (si tiene pocos valores) / identificadora (si casi no se repite) / revision_manual |
| 8 | Texto que parece número | 100 % números → numérica; con ceros a la izquierda → código; 90–99 % (por ejemplo, "N/D") → revision_manual |
| 9 | Número con nombre de fecha (`mes`, `anio`, `dia_semana`…) y valores en rango | temporal (componente de fecha) |
| 10 | Solo 0 y 1 | categórica (binaria) |
| 11 | Enteros con ≤ 10 valores distintos, o enteros todos distintos sin nombre de id | revision_manual |
| 12 | Resto de números | numérica |
| 13 | Resto de texto: según cuántas categorías distintas hay | categórica / revision_manual |

**Detalle importante (regla 13):** las categorías se cuentan *después de normalizarlas* (quitar espacios sobrantes y pasar a minúsculas). Así, `"La Paz"`, `"la paz"` y `"La Paz "` cuentan como **una** categoría y el reporte te avisa de la inconsistencia. La plantilla **no corrige nada** en esta fase.

---

## 2. Qué archivos genera (dentro de `salidas\ejecucion_…\reportes\`)

| Archivo | Para qué sirve |
|---|---|
| `deteccion_de_tipos.csv` | **Empieza por aquí.** Una fila por columna: rol, origen (manual/automático), subtipo, criterio en palabras, sugerencia automática, dtype, nulos, valores distintos. |
| `diagnostico_inicial.md` | El reporte completo: hallazgos principales, resumen, nulos, duplicados, numéricas, categóricas, fechas y gráficos. |
| `diagnostico_inicial_*.csv` | Las mismas tablas del reporte, para abrirlas en Excel. |
| `graficos\inicial\*.png` | Mapa de valores ausentes, ausentes por columna, histograma + boxplot por variable numérica, barras por variable categórica, registros por periodo por variable temporal. Solo se grafican los tipos que existen. |

> **Cómo abrir el `.md`:** con el Bloc de notas se ve como texto. Para verlo con tablas e imágenes, ábrelo en **Visual Studio Code** (clic derecho → *Open Preview*, o `Ctrl+Shift+V`). Los PNG se abren con doble clic.

### Ejemplo de lo que dice el reporte (dataset `mixto`)
- *6 columnas tienen valores ausentes; la peor es `edad_cliente` (5.1 %).*
- *Hay 8 filas duplicadas exactas.*
- *Posibles valores atípicos (regla IQR) en: cantidad, precio_unitario, … Solo se detectan; no se tocan.*
- *Etiquetas escritas de varias formas en: departamento* (33 escrituras distintas, 9 categorías reales).
- *Fechas que no se pudieron interpretar en: fecha_venta.*

### Qué mide el diagnóstico
- **General:** filas, columnas, duplicados exactos, columnas constantes, celdas ausentes.
- **Numéricas:** nulos, infinitos, texto no numérico, media, desviación, cuartiles, asimetría, negativos, ceros, **posibles atípicos** (regla IQR 1.5 y |z| > 3). **Solo se detectan**: decidir qué hacer es la Fase 4.
- **Categóricas:** categorías distintas (originales y normalizadas), moda, categorías raras (< 1 %), frecuencias con las etiquetas **entre comillas** para que veas espacios sobrantes.
- **Temporales:** fechas inválidas, mínimo y máximo, si el archivo está ordenado, fechas repetidas, **frecuencia inferida** (D, W, M, Q, Y, h) y **periodos faltantes** (también por grupo, si defines `transformacion.temporal.agrupar_por`). **No se rellena nada.**
- **Duplicados:** fila completa, identificadores repetidos y clave temporal (`limpieza.fechas.clave_temporal`).

---

## 3. Cómo usarlo con tu dataset (3 pasos)

1. **Deja las listas de `variables` vacías** y ejecuta (`.\.venv\Scripts\python.exe -m preproc --config configs\mi_proyecto.yaml`). La plantilla clasifica sola.
2. Abre `reportes\deteccion_de_tipos.csv`. Revisa las filas con `rol = revision_manual` y las que no te convenzan.
3. En tu archivo de configuración (`configs\mi_proyecto.yaml`, copia de `configs\settings.yaml`), escribe **solo lo que quieras fijar** en la lista correcta. Por ejemplo, `descuento_pct` son enteros con pocos valores (0, 5, 10…): la plantilla duda, pero tú sabes que es un porcentaje:

```yaml
variables:
  numericas: ["descuento_pct"]
```

Vuelve a ejecutar. Lo que escribiste aparece con `origen = manual`; si difiere de la sugerencia automática, la columna `observacion` lo anota (y se respeta lo tuyo).

---

## 4. Parámetros nuevos (bloque `deteccion` y `reportes`)

Todos tienen un valor por defecto razonable. Si te equivocas al escribirlos, el validador te lo dice al inicio con un mensaje claro (por ejemplo, un patrón regex mal escrito o una proporción fuera de 0–1).

| Parámetro | Por defecto | Qué controla |
|---|---|---|
| `deteccion.activar` | `true` | `false` = solo se usan tus listas. |
| `max_categorias_absolutas` | 30 | Máximo de categorías para "baja cardinalidad". |
| `max_proporcion_unicos_categorica` | 0.5 | Y que no sean más de esta proporción de las filas. |
| `max_categorias_alta_cardinalidad` | 100 | Hasta aquí es categórica "alta cardinalidad" (revisa si agruparla). |
| `max_proporcion_unicos_alta_cardinalidad` | 0.2 | Proporción máxima para alta cardinalidad. |
| `min_proporcion_unicos_identificador` | 0.95 | Qué tan "sin repetir" debe ser un identificador. |
| `patrones_identificador` / `patrones_codigo` | ver `configs\settings.yaml` | Palabras del nombre que indican id o código (expresiones regulares, entre comillas simples). |
| `max_unicos_entero_ambiguo` | 10 | Enteros con tan pocos valores → revision_manual. |
| `min_proporcion_fechas_validas` | 0.90 | Proporción mínima para decir "esto es una fecha". |
| `formatos_fecha` | 4 formatos | Los únicos formatos reconocidos (no se adivina día/mes). |
| `min_proporcion_texto_numerico` | 0.90 | Proporción mínima de "texto que parece número". |
| `max_filas_muestra` | 10000 | Muestra fija para pruebas de patrón en datasets grandes. |
| `reportes.diagnostico_inicial` | `true` | Enciende el diagnóstico. |
| `reportes.frecuencias_max_categorias` | 15 | Categorías mostradas por columna en las frecuencias. |
| `reportes.graficos.activar` / `dpi` / `max_por_tipo` | `true` / 120 / 20 | Gráficos PNG. |
| `exportacion.generar.reporte_deteccion` / `reporte_inicial` | `true` | Archivos de reporte. Si pides uno con su etapa apagada, la plantilla **avisa** (no lo ignora). |

---

## 5. Decisiones que tomé (revísalas)

1. **El umbral de categóricas cambió de 5 % a 50 %.** Mi primera idea (`0.05`) rechazaba casi todas las categóricas reales en datasets pequeños. Ahora la regla principal es "≤ 30 categorías **y** ≤ 50 % de las filas".
2. **Enteros con ≤ 10 valores distintos → `revision_manual`.** Ejemplo: `descuento_pct` (0, 5, 10…). Podría ser cantidad o categoría codificada; prefiero preguntar. Si te resulta molesto, baja `max_unicos_entero_ambiguo`.
3. **Los componentes de fecha (`mes`, `anio`, `dia_semana`…) se clasifican como `temporal`** solo si el nombre lo indica *y* los valores caen en el rango válido. Esos nombres están dentro del código; si necesitas otros, decláralos a mano en `variables`.
4. **Formatos de fecha cerrados.** No se prueba `%m/%d/%Y` por defecto porque `03/04/2026` sería ambiguo. Si tus datos usan ese formato, agrégalo en `formatos_fecha`.
5. **`id_cliente` repetido muchas veces no se clasifica solo.** Puede ser una clave de grupo (cliente con muchas compras): queda en `revision_manual` hasta que tú decidas.
6. **La frecuencia temporal se infiere del archivo completo** (mediana de la separación entre fechas distintas). Los periodos faltantes por grupo usan esa misma frecuencia. En datos de ventas, un día sin ventas no es necesariamente un error: por eso solo se **reporta**.
7. **Las etiquetas de las categóricas sí aparecen en el reporte** (es parte de verlas). Los **logs y el registro de transformaciones no contienen valores de filas**: solo nombres de columnas, conteos y criterios. Una prueba automática lo vigila.
8. **El histograma omite valores a más de 3·IQR** para que se vea la forma de los datos; el boxplot muestra todos y el gráfico lo avisa.

---

## 6. Qué probé y qué NO

**Probado (227 pruebas automáticas, todas pasan):**
- Los 5 casos de la tabla del enunciado y muchos casos límite (ceros a la izquierda, texto con "N/D", fechas parciales, infinitos, columnas vacías, tipos mezclados, nombres con tildes).
- Los números del diagnóstico (nulos, infinitos, atípicos, periodos faltantes, fechas inválidas) se **recalculan en la prueba de forma independiente** y se comparan.
- Los 4 datasets de ejemplo **sin listas manuales** dan roles sensatos (por ejemplo `version_sistema` y `monto_texto` → revisión manual).
- Que las etapas **no modifican el dataset** y que el exportado es idéntico al original.
- Que los logs no filtran valores de filas.
- Pruebas de mutación: rompí el código a propósito de 9 maneras (por ejemplo, ignorar la regla de códigos, contar mal un periodo, filtrar un valor al log) y las pruebas detectaron las 9.
- pandas 3.0.5 y 3.1.1; matplotlib 3.9 y 3.11. Revisé a ojo los gráficos generados.

**NO probado — necesito que lo compruebes tú en Windows (≈10 minutos):**
1. La instalación del `README.md` (pasos 2.4 y 2.5) termina sin errores con Python 3.14 (ahora también se usa `matplotlib`).
2. `.\.venv\Scripts\python.exe -m preproc` termina con "Listo. Resultados en…".
3. En `salidas\ejecucion_…\reportes\` existen `deteccion_de_tipos.csv`, `diagnostico_inicial.md` y la carpeta `graficos\inicial` con los PNG.
4. Los PNG se abren y se ven bien (títulos y tildes correctos).
5. `deteccion_de_tipos.csv` abierto en Excel muestra bien las tildes y las columnas.
6. En VS Code, la vista previa del `.md` muestra tablas e imágenes.
7. `.\.venv\Scripts\python.exe -m pytest -q` termina con **227 passed** (225 en la entrega 0.3.0 original; +2 al mover `settings.yaml` a `configs`).
8. Cambia `descuento_pct` de lista (por ejemplo, bórralo de `numericas`), vuelve a ejecutar y mira que la advertencia de `revision_manual` aparezca.
9. Pon `reportes.graficos.activar: false` y comprueba que no se generan PNG.
10. Si algo falla, copia el contenido de `salidas\ejecucion_…\logs\ejecucion.log` y envíamelo.

---

## 7. Siguiente fase (Fase 4)

**Módulo numérico** (limpieza y transformación): diagnóstico por columna, imputación elegida columna por columna (media, mediana, moda, constante, por grupo, KNN), atípicos (IQR, Z-score, reglas de negocio, winsorización) separando *detectar* de *tratar*, y escalado (Standard, MinMax, Robust, log). Seguirá el principio de esta plantilla: **nada se modifica ni se elimina sin que lo pidas en el `settings.yaml`.**
