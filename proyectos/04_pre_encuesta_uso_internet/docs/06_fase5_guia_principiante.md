# Módulo categórico y calidad de filas (limpieza y duplicados): guía para principiantes

**Versión de la plantilla:** 2.0.0 (esta guía nació en la 0.5.0 y se actualizó)
**Qué hace:** **limpia etiquetas** (espacios, mayúsculas, equivalencias), **agrupa categorías raras**, **rellena nulos categóricos** y **detecta duplicados**. Todo se elige **columna por columna** en `configs\settings.yaml`.
**Qué NO hace (desde la 2.0.0):** no **codifica** las categóricas como números (One-Hot, ordinal, frecuencia, binary). Eso lo hace la plantilla de modelos, según el algoritmo (por ejemplo K-Prototypes acepta categorías sin codificar). Tampoco entrena modelos.

---

## 1. Qué hace la limpieza categórica y en qué orden

| Etapa | Pasos (en este orden fijo) |
|---|---|
| **Limpieza** (`limpieza.activar: true`) | 1) `categorias` → 2) `fechas` → 3) `duplicados` → 4) pasos numéricos (conversión, infinitos, atípicos, nulos numéricos) |

¿Por qué ese orden?

- **Las etiquetas se unifican primero.** Si `"la paz "`, `"LA PAZ"` y `"La Paz"` siguen siendo tres categorías, la moda, las categorías raras y los duplicados salen mal.
- **Los duplicados se buscan después de unificar etiquetas** (así `"La Paz"` y `"la paz "` cuentan como iguales) y **antes de los pasos numéricos** (así una fila repetida no pesa el doble en la mediana con la que se rellenan los nulos).
- Como la plantilla de modelos recibirá etiquetas *ya limpias*, codificará bien: `"La Paz"` será una sola categoría.

Dentro de cada paso, el orden en que escribas las columnas en el YAML **no cambia el resultado**.

### Reglas de seguridad (valen también las del módulo numérico)

- **Nada pasa si no lo pides.** Con todo en `false` (valores por defecto) tus datos salen intactos.
- **No se corrige "a ojo".** El mapa de equivalencias solo cambia **lo que tú escribes**. No hay corrección aproximada ("parecidos") porque podría confundir `Sucre` con `Sucre Norte`.
- **No se borran filas** salvo que escribas la acción que borra **y** `autorizar_eliminacion: true`. Si no, la plantilla se detiene **antes** de procesar nada. Las filas borradas (de **cualquier** paso) quedan listadas, sin valores, en **un solo** archivo: `reportes\filas_eliminadas.csv`.
- **Nunca se sobrescribe una columna.** Las columnas nuevas se llaman `<columna>__<algo>`. Si ya existe una con ese nombre, la plantilla se detiene.

---

## 2. Limpieza de etiquetas — `limpieza.categorias`

```yaml
limpieza:
  activar: true
  categorias:
    activar: true
    columnas: ["departamento", "genero"]   # [] = todas las categóricas
    espacios: true                          # "La  Paz " -> "La Paz"
    mayusculas: "titulo"                    # null | "titulo" | "mayusculas" | "minusculas"
    mapa_equivalencias:                     # solo se corrige lo que escribas
      departamento:
        "Cbba": "Cochabamba"
    agrupar_raras: { activar: true, frecuencia_minima: 0.02, etiqueta: "Otros", columnas: ["municipio"] }
    nulos:
      activar: true
      por_columna:
        genero: { estrategia: "constante", valor: "Desconocido" }
```

**Orden dentro de una columna:** 1) espacios → 2) mapa → 3) mayúsculas → 4) nulos → 5) raras.

- **`espacios`**: quita espacios al inicio y al final, colapsa los repetidos en medio y convierte un texto **en blanco** en nulo.
- **`mayusculas`**:
  - `"titulo"` → `La Paz`. Los conectores del español (`de`, `la`, `del`, `y`…) quedan en minúscula, salvo al inicio: `santa cruz DE LA sierra` → `Santa Cruz de la Sierra`. **Ojo:** `Unión libre` pasa a `Unión Libre`; si no lo quieres, no la incluyas en `columnas` o déjala sin `mayusculas`.
  - `"mayusculas"` / `"minusculas"` → todo `LA PAZ` / `la paz`.
- **`mapa_equivalencias`**: se compara con el texto **ya sin espacios sobrantes** y **distingue mayúsculas** (`"Cbba"` no cambia `"cbba"`). Escribe **siempre entre comillas** (en YAML, `Sí`, `No` o `1` sin comillas se convierten en verdadero/falso/número y la plantilla se detiene). Las claves que no aparecen en los datos generan una advertencia: casi seguro están mal escritas.
- **`columnas`**: limita **espacios y mayúsculas**. Una columna nombrada en `mapa_equivalencias`, `nulos` o `agrupar_raras` recibe ese paso aunque no esté en `columnas`.

### 2.1 Categorías raras — `agrupar_raras`

**Úsalo cuando** una columna tiene muchas categorías con muy pocas filas (por ejemplo, 14 productos con menos del 1 %) y vas a llevarla a un modelo: cada categoría rara se vuelve una columna casi vacía al codificar.

- `frecuencia_minima: 0.02` → se agrupan las categorías con **menos del 2 %** de las filas no nulas (el límite exacto **no** es raro).
- **Debes nombrar las columnas** (`columnas`): no se agrupa "a ciegas".
- **Casos donde no se cambia nada (y se avisa):** si **solo una** categoría es rara (agrupar solo la renombraría) o si **todas** son raras (quedaría una sola categoría). Una categoría única y **inválida** (por ejemplo `Atlantida` en departamentos de Bolivia) se trata mejor con `mapa_equivalencias` o con nulos, porque tú decides a qué corresponde.
- Si ya existía una categoría llamada igual que `etiqueta`, las raras se suman a ella y se avisa.

### 2.2 Nulos categóricos — `nulos`

**No existe una estrategia única.** Elige según lo que *significa* el dato faltante:

| Estrategia | Cuándo usarla | Cuidado |
|---|---|---|
| `constante` (`valor: "Desconocido"`) | **La opción más honesta**: el vacío pasa a ser una categoría visible. Úsala si "no respondió" es información. | Elige un texto que no exista ya en la columna. |
| `moda` | Pocos nulos y una categoría claramente dominante. Con empate gana la primera **en orden alfabético**. | Inventa que la persona es "típica". Con muchos nulos distorsiona. |
| `conservar` | Quieres dejarlos vacíos (por ejemplo, antes de una codificación ordinal, donde no existe un valor "neutro"). | Algunos métodos posteriores no aceptan nulos. |
| `eliminar_controlado` | Casi nunca. Borra la **fila completa**. Exige `nulos.autorizar_eliminacion: true`. | Pierdes todas las demás columnas de esa fila. |

Reglas de decisión rápidas:
1. ¿Más de **30 %** de nulos? Primero pregunta por qué faltan; el diagnóstico lo avisa. Rellenar tanto es **inventar información**.
2. ¿Que falte significa algo? → `constante`.
3. ¿No sabes? → `constante: "Desconocido"` (es la que menos inventa).

**Indicador de nulo:** con `constante` y `moda` se agrega `<columna>__era_nulo` (1 = estaba vacía), porque **el dato rellenado no es un dato real**. Se apaga con `agregar_indicador: false` (en el bloque o por columna). No se crea si la columna no tenía nulos.

---

## 3. Duplicados — `limpieza.duplicados`

**Detectar no es borrar.**

```yaml
duplicados:
  activar: true
  subset: []                  # [] = la fila completa idéntica. O columnas clave, por ejemplo ["id_venta"]
  conservar: "first"          # cuál es "la original": "first" o "last"
  accion: "marcar"            # "marcar" (agrega es_duplicado) o "eliminar"
  autorizar_eliminacion: false
```

- Una fila es **duplicada** si repite a otra; **la original no se marca**. Con `conservar: "first"`, la primera aparición es la original.
- Los **nulos se consideran iguales** entre sí.
- `marcar` (recomendado para empezar) agrega la columna `es_duplicado` (0/1) y **no borra nada**. Revisa las filas marcadas y decide.
- `eliminar` exige `autorizar_eliminacion: true`. Las filas borradas quedan en `reportes\filas_eliminadas.csv` (número de fila original y motivo).
- **`subset`**: si tu dataset tiene un identificador distinto en cada fila (`id_cliente`), la fila completa **nunca** se repite. Usa `subset` con todas las columnas **menos** el identificador (ver `configs\ejemplos\categorico.yaml`).
- El informe también muestra `n_filas_involucradas`: cuenta la original y sus copias.

---

## 4. Codificación: ya no se hace aquí

Antes, esta plantilla también convertía etiquetas en números. **Desde la 2.0.0 eso lo hace la plantilla de modelos**, en memoria y según lo que necesite cada algoritmo (One-Hot para K-Means o PCA, nada para K-Prototypes, etc.). Para ella, tu trabajo aquí es dejar las categorías **limpias y consistentes**:

- Unifica espacios y mayúsculas (`limpieza.categorias`).
- Corrige lo que sabes que está mal escrito con `mapa_equivalencias`.
- Agrupa las categorías raras (`agrupar_raras`) si son demasiadas.
- Decide qué hacer con los nulos (`constante`, `moda`, `conservar`).
- Si una columna numérica es en realidad un **código** (`codigo_departamento` = 1…9), decláralo en `variables.categoricas` para que nadie la promedie ni la escale.

Si en tu YAML antiguo tienes el bloque `transformacion`, la plantilla se detiene y te dice que lo borres.

---

## 5. Lo que NO existe a propósito: *Target Encoding*

*Target Encoding* reemplaza cada categoría por el **promedio de la variable que quieres predecir**. Esta plantilla no modela ni tiene variable objetivo, así que nunca lo tuvo.

---

## 6. Qué archivos produce

Dentro de `salidas\ejecucion_…\reportes\`:

| Archivo | Contenido |
|---|---|
| `informe_categorico.md` | **Empieza por aquí.** Resumen de todos los pasos categóricos y de duplicados, con el aviso de fuga de datos. Ábrelo con VS Code (`Ctrl + Shift + V`). |
| `categorico_etiquetas.csv` | Por columna: cuántas etiquetas cambiaron (espacios, mapa, mayúsculas), claves del mapa sin usar y categorías antes/después. |
| `categorico_nulos.csv` | Estrategia usada y su parámetro (por ejemplo `moda = 'Casado/a'`) e indicador creado. |
| `categorico_raras.csv` | Categorías agrupadas, cuántas filas y qué proporción. |
| `categorico_duplicados.csv` | Criterio, cuántas filas se repiten y cuántas están involucradas. |
| `filas_eliminadas.csv` | Solo si eliminaste filas (de cualquier paso): número de fila y motivo (sin valores). |
| `diagnostico_inicial_sugerencias_categoricas.csv` | Sugerencias automáticas del diagnóstico (también en `diagnostico_inicial.md`). |

**Sobre privacidad:** los *logs* y el registro de transformaciones **nunca** llevan valores de filas ni nombres de categorías (solo cantidades). Los **informes** sí muestran nombres de categorías y los valores usados para rellenar (hace falta para revisarlos). Si tus datos son sensibles, no los compartas o apaga `exportacion.generar.reporte_categorico`.

Las **sugerencias** del diagnóstico son reglas simples (por ejemplo "esta columna tiene 33 escrituras para 9 categorías → unifica espacios y mayúsculas"). **Solo sugieren; no aplican nada.**

---

## 7. Errores y avisos frecuentes

| Mensaje | Qué significa y qué hacer |
|---|---|
| `la columna 'x' no existe en el dataset. ¿Quisiste decir 'y'?` | Error de escritura en el YAML. Corrígelo. |
| `…el par 'a': 7 debe estar escrito entre comillas en ambos lados` | En `mapa_equivalencias` escribe `"a": "7"` (con comillas). |
| `…agrupar_raras.columnas: con activar: true hay que nombrar las columnas` | Escribe `columnas: ["municipio"]`. |
| `…'eliminar_controlado' / 'eliminar' borra filas completas y no está autorizado…` | Cambia la estrategia, o escribe `autorizar_eliminacion: true` (solo si de verdad quieres borrar filas). |
| `la columna 'x' está en variables.numericas, pero se le pide un tratamiento categórico` | Quítala de ahí, o declárala en `variables.categoricas` si de verdad es una categoría. |
| `transformacion: este bloque ya no existe desde la versión 2.0.0` | Borra el bloque `transformacion` de tu YAML (sección 4). |
| `'x': N clave(s) de mapa_equivalencias no aparecen en los datos` | Revisa cómo está escrita en el dataset (mayúsculas y tildes). |
| `'x': solo 1 categoría es rara…` / `TODAS las categorías son raras…` | No se cambió nada; ver 2.1. |
| `No se puede crear la columna 'x__era_nulo' / 'es_duplicado' porque ya existe` | Tu dataset ya tiene una columna con ese nombre. Renómbrala. |
| `limpieza.categorias está en true, pero limpieza.activar es false` | Pon `limpieza.activar: true`. |

---

## 8. Fuga de datos (*data leakage*) — léelo si vas a usar los datos para modelar

En esta guía, estos valores se calculan con **todas las filas**: la **moda** que rellena nulos y la **frecuencia** de cada categoría (para agrupar raras). Si después separas tus datos en *entrenamiento* y *prueba*, la prueba ya "influyó" en esos números.

**Qué hacer:** si vas a modelar, **separa primero** entrenamiento y prueba, y calcula estos valores **solo con entrenamiento**. Esta plantilla **no entrena modelos ni separa los datos**; el aviso aparece en el informe para que lo recuerdes. Para análisis descriptivo no hay problema.

---

## 9. Cómo comprobar que funciona en tu Windows

La lista completa está en `docs/15_lista_de_comprobacion_windows.md`. Para este módulo:

1. `.\.venv\Scripts\python.exe -m preproc --config configs\ejemplos\categorico.yaml` termina bien con **0 advertencias**.
2. En `salidas\ejecucion_…\datos\` hay **tres** archivos. En `marcas_de_limpieza.csv` hay **2** filas con `es_duplicado = 1` y la columna `genero__era_nulo`; en `dataset_limpio.csv` ya no hay columnas nuevas, y las categorías siguen siendo **texto** (no hay columnas como `genero__Femenino`).
3. `reportes\informe_categorico.md` se ve bien en VS Code (tablas y tildes).
4. **Experimento 1:** en `configs\ejemplos\categorico.yaml` cambia `accion: "marcar"` de `duplicados` a `"eliminar"` y ejecuta: debe detenerse con un mensaje sobre `autorizar_eliminacion`. Vuelve a ponerlo como estaba.
5. Si algo falla, copia `salidas\ejecucion_…\logs\ejecucion.log`.

---

## 10. Siguiente paso

Limpia las fechas (`docs/07_fase6_guia_principiante.md`) y, cuando todo esté limpio, lleva `dataset_limpio.csv` a tu plantilla de modelos.
