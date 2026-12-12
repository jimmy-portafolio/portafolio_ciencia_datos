# Fase 8 — Diagnóstico final y reporte final "antes y después": guía para principiantes

**Versión de la plantilla:** 0.8.0 · **Fecha:** 18 de noviembre de 2026
**Qué hace esta versión:** además de la limpieza y la validación, ahora **mide el dataset final** con el mismo diagnóstico que usó al empezar y arma un **reporte final** que pone lado a lado **antes y después**: tablas con el cambio de cada indicador, gráficos superpuestos (gris = antes, azul = después) y la lista de operaciones aplicadas. Opcionalmente genera el mismo reporte como **un solo archivo HTML** que se abre con doble clic.
**Qué NO hace todavía:** la documentación final y el empaquetado definitivo (Fase 9). Tampoco **cambia** datos: el reporte solo **mira y compara**.

---

## 1. La idea en una frase

> Al empezar, la plantilla fotografía tus datos (diagnóstico inicial). Al terminar, **vuelve a fotografiarlos** (diagnóstico final) y te muestra las dos fotos juntas, para que veas **qué cambió, cuánto y por qué**.

Hay dos piezas, y cada una tiene su interruptor en `configs\settings.yaml`:

| Pieza | Qué produce | Interruptor |
|---|---|---|
| **Diagnóstico final** | `diagnostico_final.md`, tablas `diagnostico_final_*.csv` y gráficos en `graficos\final\` | `reportes.diagnostico_final` |
| **Reporte final** | `reporte_final.md`, tablas `comparacion_*.csv`, `operaciones_aplicadas.csv` y gráficos en `graficos\comparacion\` | `exportacion.generar.reporte_final` |
| **Versión HTML** (opcional) | `reporte_final.html` | `reportes.html.activar` |

```yaml
reportes:
  diagnostico_final: true      # mide el dataset final
  html:
    activar: false             # true = además crea reporte_final.html
  graficos:
    activar: true
    dpi: 120
    max_por_tipo: 20

exportacion:
  generar:
    reporte_final: true        # el informe "antes y después"
```

> ⚠️ El HTML **necesita** el reporte final: si pones `html.activar: true` y `reporte_final: false`, la plantilla se detiene al empezar y te lo explica.

---

## 2. ¿Con qué se compara?

- **Antes** = el dataset **tal como se cargó** (el original; nunca se modifica).
- **Después** = el dataset **final**. La plantilla elige el más avanzado que exista:
  1. `limpio` (si activaste `limpieza`),
  2. si no, el `original`.

Si no activaste la limpieza, "antes" y "después" son **iguales**: el reporte lo dice con un aviso y **no dibuja** los gráficos de comparación (no tendría sentido comparar algo consigo mismo).

---

## 3. Cómo leer el reporte final (`reporte_final.md`)

Ábrelo con Visual Studio Code (o abre el HTML con doble clic). Tiene estas secciones; las que no tienen contenido (por ejemplo, "Temporales" si no hay fechas) simplemente no aparecen.

| Sección | Qué te dice | Qué mirar |
|---|---|---|
| **1. Resumen** | Filas, columnas, duplicados, celdas ausentes, antes y después | La columna `cambio` (después − antes) |
| **2. Validación** | Reglas de la Fase 7 y cuántas se cumplen | Si hubo ERROR, aquí está el motivo |
| **3. Columnas** | Una fila por columna: `conservada`, `eliminada` o `nueva`, con su tipo, nulos y valores únicos antes/después, y **cómo se creó** si es nueva | Las columnas `nueva` y su `como_se_creo` |
| **4. Numéricas** | Mínimo, máximo, media, mediana, desviación, nulos, atípicos… antes y después | Que el máximo absurdo (p. ej. edad 200) ya no esté |
| **5. Categóricas** | Categorías únicas, inconsistencias de escritura, categorías raras, moda | Que `departamento` pase de 33 a 9 categorías, por ejemplo |
| **6. Temporales** | Fechas inválidas, mínimo, máximo, periodos faltantes, fechas repetidas | Que las fechas inválidas queden marcadas |
| **7. Duplicados** | Filas repetidas antes y después | Ver la nota de abajo |
| **8. Operaciones aplicadas** | Cada operación (módulo, nombre, veces, columnas, filas afectadas) | Que lo que ocurrió sea lo que pediste |
| **9. Gráficos antes y después** | Los PNG de `graficos\comparacion\` | Gris = antes, azul = después |
| **10. Advertencias** | Avisos de la ejecución | Léelos siempre |

### Las tablas "largas"
Las comparaciones por columna vienen en formato **largo**: una fila por columna *e indicador*, con las columnas `antes`, `despues` y `cambio`. Así puedes filtrar en Excel (por ejemplo, solo `n_nulos`).

### Dos detalles que evitan confusiones

1. **Celdas ausentes.** Al limpiar se **crean columnas nuevas** (que se guardan en `marcas_de_limpieza.csv`, no en `dataset_limpio`; indicadores como `__era_nulo`, `__invalida`, `requiere_revision`…) y algunas tienen vacíos a propósito. Por eso el total de celdas ausentes puede *subir* aunque tus datos hayan mejorado. El resumen incluye una fila extra, **"Celdas ausentes (solo columnas que existen antes y después)"**, que compara solo las columnas que siguen siendo las mismas: esa es la que mide la mejora de verdad.
2. **Duplicados.** Se cuentan **sin las columnas nuevas** (si no, una columna marcadora como `es_duplicado` haría parecer que ya no hay repetidos). La tabla de duplicados llama a esa fila "(fila completa, sin columnas nuevas)".

### Los gráficos de comparación

| Archivo (`graficos\comparacion\`) | Qué muestra |
|---|---|
| `comparacion_ausentes.png` | Porcentaje de vacíos por columna, antes y después (solo columnas que tenían vacíos en alguno de los dos momentos) |
| `comparacion_numerica_<columna>.png` | Histograma: **relleno azul** = después, **contorno gris** = antes |
| `comparacion_categorica_<columna>.png` | Barras agrupadas de las 10 categorías más frecuentes (unión de antes y después) |
| `comparacion_temporal_<columna>.png` | Registros por periodo: línea gris gruesa (antes) bajo línea azul fina (después) |

Solo se dibujan columnas que **existen en los dos momentos con el mismo tipo**. Las columnas nuevas **no** se comparan (no tienen "antes"); mira su distribución en `graficos\final\`.

Si un gráfico falla (por ejemplo, una columna rara), el reporte **sigue** y lo anota en "Advertencias".

---

## 4. El diagnóstico final (`diagnostico_final.md`)

Es **exactamente el mismo análisis** del diagnóstico inicial, pero sobre el dataset final. Sirve para ver "cómo quedó" sin el ruido de la comparación. Incluye `diagnostico_final_*.csv` y `graficos\final\*.png`.

- Las columnas **derivadas** (creadas por la plantilla) se marcan con origen `derivada` y su tipo se deduce de su contenido.
- Los **indicadores 0/1** (por ejemplo `edad__era_nulo`) **no** se grafican (un gráfico de dos barras no aporta); siguen en las tablas.
- El límite `reportes.graficos.max_por_tipo` se aplica igual que en el diagnóstico inicial.

---

## 5. HTML opcional

```yaml
reportes:
  html:
    activar: true
```
Genera `reporte_final.html`: **un solo archivo** con tablas y gráficos incrustados (no necesita internet ni la carpeta de gráficos). Es cómodo para **enviarlo por correo** o abrirlo con doble clic. Pesa más que el `.md` (los gráficos van dentro; en los ejemplos, entre 230 KB y 490 KB).

---

## 6. Qué pasa en situaciones especiales

| Situación | Qué ocurre |
|---|---|
| **Una regla de validación ERROR detiene el proceso** | Igual se escribe `reporte_final.md` (con el motivo del ERROR arriba), con sus tablas y gráficos de lo que se alcanzó a procesar, y el dataset original. **No** hay `diagnostico_final.md`, porque el proceso no llegó a esa etapa. |
| **Falla la creación del diagnóstico o del reporte** | El proceso **no se cae**: se anota una advertencia (`No se pudo generar … (Tipo: mensaje)`), el detalle técnico va al log y se **siguen exportando los datasets**. |
| **`graficos.activar: false`** | Se omiten todos los PNG; las tablas y el texto se generan igual. |
| **Sin limpieza** | "Antes = después"; hay aviso y no se dibujan comparaciones. |
| **Dataset sin columnas de cierto tipo** | La sección correspondiente no aparece (y no se crea su CSV vacío). |

---

## 7. Privacidad

- Los **logs** y el **registro de transformaciones** guardan solo **cantidades y parámetros**, nunca valores de tus datos.
- El **reporte final** y el diagnóstico sí muestran **estadísticas** (mínimo, máximo, categoría más frecuente, etc.). Por eso llevan una nota: **no los compartas si tus datos son sensibles**.

---

## 8. Archivos que se generan

| Archivo (en `reportes\`) | Qué contiene |
|---|---|
| `reporte_final.md` | **El reporte principal** "antes y después" |
| `reporte_final.html` | Lo mismo en un solo archivo (solo si `html.activar: true`) |
| `comparacion_resumen.csv` | Indicadores generales, antes / después / cambio |
| `comparacion_columnas.csv` | Una fila por columna: conservada, eliminada o nueva |
| `comparacion_numericas.csv` / `comparacion_categoricas.csv` / `comparacion_temporales.csv` | Comparación por tipo (largo; solo si hay columnas de ese tipo) |
| `comparacion_duplicados.csv` | Duplicados antes y después |
| `operaciones_aplicadas.csv` | Resumen de las operaciones del registro de transformaciones |
| `diagnostico_final.md` y `diagnostico_final_*.csv` | Diagnóstico del dataset final |
| `graficos\comparacion\*.png` | Gráficos antes/después |
| `graficos\final\*.png` | Gráficos del dataset final |

---

## 9. Errores frecuentes y cómo leerlos

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| `reportes.html.activar … reporte_final` | Pediste HTML sin reporte final | Pon `exportacion.generar.reporte_final: true` o apaga el HTML |
| `No se pudo generar el reporte final (…)` | Falló una etapa de reporte; el resto siguió | Mira el detalle en `logs\` y reporta el mensaje completo |
| `No se pudo generar el diagnóstico final (…)` | Igual, para el diagnóstico | Igual |
| `(imagen no disponible: …)` dentro del HTML | Un gráfico no existía al armar el HTML | Revisa las advertencias; vuelve a ejecutar |
| `antes y después son iguales` | No hay limpieza activa | Activa lo que necesites en `limpieza` |
| No veo `comparacion_temporales.csv` | No hay columnas de fecha | Es normal |

---

## 10. Lista de comprobación en Windows (la haces tú)

Esta versión se probó en Linux con Python 3.13 (pandas 3.0.5 y 3.1.1, Pandera 0.36.0, Great Expectations 1.25.0); **falta que la verifiques en tu Windows con Python 3.14**:

1. Abre **PowerShell** en la carpeta `preproc_template` y activa tu entorno (`.venv\Scripts\Activate.ps1`).
2. Actualiza: `python -m pip install -r requirements.txt`.
3. Comprueba la configuración: `python -m preproc --check-config -c configs\settings.yaml`.
4. Ejecuta: `python -m preproc -c configs\settings.yaml`.
5. En `salidas\ejecucion_…\reportes\` deben existir `reporte_final.md`, `diagnostico_final.md` y la carpeta `graficos\comparacion\` (14 gráficos con el archivo principal).
6. Abre `comparacion_resumen.csv`: **608 filas** antes y después; columnas **14 → 50**; duplicados **8 → 8**; celdas ausentes de columnas que existen antes y después **122 → 30**.
7. Abre `comparacion_columnas.csv`: **14 conservadas**, **36 nuevas**, **0 eliminadas**.
8. Abre un PNG de `graficos\comparacion\` (por ejemplo `comparacion_numerica_edad_cliente.png`): debe verse el contorno **gris** (antes) y el relleno **azul** (después), con leyenda.
9. Activa el HTML (`reportes.html.activar: true`), ejecuta de nuevo y abre `reporte_final.html` con doble clic: deben verse tablas y gráficos.
10. Prueba los 4 ejemplos: `python -m preproc -c configs\ejemplos\numerico.yaml` (y `categorico`, `temporal`, `mixto`). En `mixto` no hay limpieza: el reporte debe decir que antes y después son iguales.
11. Ejecuta las pruebas: `python -m pytest -q`. Deben pasar todas (las de Great Expectations se saltan si no está instalada).
12. Si algo falla, copia el mensaje completo de PowerShell y la carpeta `logs\` de esa ejecución.
