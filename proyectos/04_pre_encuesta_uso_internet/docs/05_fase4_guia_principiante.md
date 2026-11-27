# Módulo numérico (limpieza): guía para principiantes

**Versión de la plantilla:** 2.0.0 (esta guía nació en la 0.4.0 y se actualizó)
**Qué hace:** **limpia** las columnas **numéricas**: convierte texto a número, trata infinitos, detecta y trata valores atípicos y rellena nulos. Todo se elige **columna por columna** en `configs\settings.yaml`.
**Qué NO hace (desde la 2.0.0):** no escala ni aplica logaritmo. Eso lo hace la plantilla de modelos, según el algoritmo. Tampoco entrena modelos.

---

## 1. Las dos versiones de tu dataset

Cada ejecución puede producir **dos** archivos de datos. Nunca se pisan entre sí:

| Archivo (carpeta `datos\`) | Qué es | Se genera si… |
|---|---|---|
| `dataset_sin_cambios` | Copia **exacta** de lo que cargaste. Siempre es el original, aunque hayas limpiado. | `exportacion.generar.dataset_sin_cambios: true` |
| `dataset_limpio` | El original **después de la limpieza** (conversión, infinitos, atípicos, nulos). | `limpieza.activar: true` y `exportacion.generar.dataset_limpio: true` |

Idea importante: **limpiar no es lo mismo que transformar.** Limpiar corrige *errores y vacíos* (un 250 de edad, una celda vacía). Transformar cambia la *forma* de los números para un modelo (escalarlos, aplicar logaritmo): eso **ya no lo hace esta plantilla**; lo hace la plantilla de modelos con tu `dataset_limpio`, porque cada algoritmo pide algo distinto.

### Reglas de seguridad que se cumplen siempre

- **Nada pasa si no lo pides.** Con todo en `false` (los valores por defecto) tus datos salen intactos.
- **Detectar no es tratar.** Un método (`metodo`) *encuentra* los valores atípicos; una acción (`accion`) *decide qué hacer* con ellos. Por defecto la acción es `conservar` (solo reportar).
- **No se borran filas** salvo que escribas `accion: "eliminar"` **y** además `autorizar_eliminacion: true`. Si pones lo primero sin lo segundo, la plantilla se detiene con un mensaje claro *antes* de procesar nada.
- **Nunca se sobrescribe una columna.** Las marcas nuevas se llaman `<columna>__<algo>` (por ejemplo `edad__era_nulo`) y se guardan en `marcas_de_limpieza.csv`, no dentro de `dataset_limpio`. Si ya existe una columna con ese nombre, la plantilla se detiene.
- **Todo queda registrado** en `logs\registro_transformaciones.csv` (qué se hizo, a qué columna y a cuántas filas), **sin valores de filas individuales**.

---

## 2. El orden en que se ejecuta (fijo, para que el resultado sea predecible)

```
1. conversion_numerica  →  2. infinitos  →  3. outliers  →  4. nulos_numericos
```

¿Por qué ese orden?

- Un texto como `"1.234,50"` debe convertirse **antes** de poder hacer cuentas (1).
- Un infinito arruinaría cualquier media o límite; se convierte en nulo (2).
- Los atípicos se tratan **antes** de rellenar nulos (3 → 4) para que la mediana o la media que se usa para rellenar **no esté contaminada** por valores imposibles (una edad de 250 inflaría la media).

Dentro de cada paso, el orden en que escribas las columnas en el YAML **no cambia el resultado** (cada columna se calcula con los datos que *entraron* al paso).

---

## 3. Cómo se activa (lo mínimo)

Un interruptor general y, dentro, un interruptor por paso:

```yaml
limpieza:
  activar: true                      # interruptor general de la etapa
  nulos_numericos:
    activar: true                    # interruptor del paso
    por_columna:
      edad: { estrategia: "mediana" }
```

Si pones un paso en `activar: true` pero el interruptor general en `false`, **no se ejecuta** y la plantilla te lo **avisa** (no lo ignora en silencio).

Las columnas que nombres deben ser **numéricas**. Si nombras una categórica (por ejemplo `codigo_departamento`) o un identificador, la plantilla se detiene y te dice por qué. Eso evita errores como "calcular la mediana del código de departamento".

---

## 4. ¿Cuándo usar cada técnica?

### 4.1 Conversión de texto a número — `limpieza.conversion_numerica`

**Úsala cuando** una columna con cantidades quedó guardada como texto: `"1.234,50"`, `"N/D"`.

```yaml
conversion_numerica:
  activar: true
  por_columna:
    monto_texto: { decimal: ",", separador_miles: ".", marcar_no_convertibles: true }
```

- `decimal`: el símbolo que separa los decimales (`"."` o `","`).
- `separador_miles`: `null` si no hay, o `"."`, `","`, `" "`, `"_"`.
- Solo se convierten textos que **son números completos**. `"N/D"`, `"12 kg"` o `"12%"` **no se adivinan**: quedan vacíos y se cuentan como "no convertibles". Con `marcar_no_convertibles: true` se agrega `monto_texto__no_convertible` (1 = no se pudo convertir).
- Cuidado con los miles: con `separador_miles: "."`, el texto `"1.23"` **no** vale 123 (los grupos de miles tienen 3 dígitos); se marca como no convertible.

### 4.2 Infinitos — `limpieza.infinitos`

**Úsalo cuando** una columna tiene `inf` o `-inf` (típico de dividir entre cero). Un solo infinito hace que la media sea infinita.

- `accion: "a_nulo"` (recomendado): el infinito pasa a ser nulo; después lo puedes rellenar en el paso 4.
- `accion: "conservar"`: solo los cuenta.
- `columnas: []` significa "todas las numéricas".

### 4.3 Nulos numéricos — `limpieza.nulos_numericos`

**No existe una estrategia única**: la eliges por columna según lo que *significa* el dato faltante.

| Estrategia | Cuándo usarla | Cuidado |
|---|---|---|
| `media` | La columna es simétrica y **sin atípicos** (por ejemplo, una temperatura estable). | Un atípico la arrastra. |
| `mediana` | **La opción segura por defecto.** Columnas con cola larga o atípicos (salario, precio, edad). | Reduce un poco la variación real. |
| `moda` | Valores que se repiten mucho (cantidad de unidades pedidas). Si hay empate gana el valor **menor**. | Poco útil con decimales continuos. |
| `constante` | El vacío significa algo concreto: "sin descuento" = 0. Indica `valor: 0`. | Tú decides el número: asegúrate de que tenga sentido. |
| `por_grupo` | El valor típico **depende de otra columna**: el precio depende de la categoría del producto. Indica `agrupar_por`, `estadistico` y `respaldo`. | Con grupos pequeños el estadístico es inestable. `respaldo: "global"` usa el valor de todo el dataset si un grupo no tiene datos. |
| `knn` | Hay **otras columnas numéricas que se parecen** a la que rellenas. Busca las filas más parecidas (`n_vecinos`) y promedia. Indica `columnas_auxiliares`. | Más lento. Las columnas auxiliares se estandarizan internamente. Poco fiable con pocos datos. |

Reglas de decisión rápidas:
1. ¿Más de **30 %** de nulos? Primero pregúntate por qué faltan: rellenar tanto es **inventar información**. El diagnóstico te lo avisa.
2. ¿Hay atípicos o asimetría fuerte? → `mediana`.
3. ¿El dato depende de una categoría? → `por_grupo`.
4. ¿El vacío tiene un significado de negocio? → `constante`.
5. ¿No sabes? → `mediana`.

**Indicador de nulo:** por defecto se agrega `edad__era_nulo` (1 = esta fila estaba vacía y se rellenó). Es importante: **el dato rellenado no es un dato real**, y a veces *el hecho de que falte* ya es información. Se puede apagar con `agregar_indicador: false` (en el bloque o en una columna).

Nota: el indicador también marca las celdas que **se volvieron nulas en pasos anteriores** (infinitos, atípicos con `a_nulo`, textos no convertibles), porque también se rellenaron.

### 4.4 Valores atípicos — `limpieza.outliers`

**Primero se DETECTA (`metodo`), luego se DECIDE qué hacer (`accion`).**

**Métodos para detectar**

| Método | Cómo detecta | Úsalo cuando |
|---|---|---|
| `iqr` (`factor: 1.5`) | Fuera de `Q1 − factor·IQR` o `Q3 + factor·IQR`. | Es el método **general**. Resiste a los extremos. `factor: 3` detecta solo los muy extremos. |
| `zscore` (`umbral: 3`) | A más de 3 desviaciones estándar de la media. | Datos con forma de campana y **sin** atípicos enormes: un atípico muy grande infla la desviación y **esconde a los demás** (en el ejemplo de temperatura, los tres 999 ensanchan tanto el límite que el z-score solo detecta esos 3, mientras que IQR detecta 10). |
| `regla_negocio` (`minimo`, `maximo`) | Fuera del rango que **tú sabes** que es posible. | Cuando conoces el límite real: edad entre 0 y 120, porcentaje entre 0 y 100. **Es el más confiable.** El límite exacto **no** cuenta como atípico. |
| `winsor` (`percentil_inferior`, `percentil_superior`) | Fuera de los percentiles (por defecto 1 % y 99 %). | Quieres recortar los extremos sin decidir un número a mano. Solo con `limitar`, `marcar` o `conservar`. |

Si el método no se puede calcular (por ejemplo, IQR = 0 porque casi todos los valores son iguales, o desviación = 0) la columna **se omite con una advertencia**; nunca se inventa un límite.

**Acciones para tratar**

| Acción | Qué pasa | Úsala cuando |
|---|---|---|
| `conservar` *(por defecto)* | Nada cambia; queda en el reporte. | Quieres **mirar** antes de decidir. **Empieza siempre por aquí o por `marcar`.** |
| `marcar` | Agrega `<col>__atipico` (1 = atípico). Los valores no se tocan. | Quieres decidir después, o dejar que el modelo/analista use la marca. |
| `limitar` | Recorta al límite (capping): lo que pasa del máximo vale el máximo. | El valor es **real pero extremo** y no quieres que domine; o el límite es un tope físico (porcentaje > 100 → 100). |
| `a_nulo` | El valor queda vacío (y el paso 4 lo puede rellenar). | El valor es **imposible** (edad 250, temperatura 999 = código de "sin dato"). |
| `eliminar` | **Borra la fila completa.** Exige `autorizar_eliminacion: true`. | Casi nunca. Solo si la fila entera es basura. Las filas quedan listadas (sin valores) en `reportes\filas_eliminadas.csv`. |

---

## 5. Qué archivos produce

Dentro de `salidas\ejecucion_…\reportes\` (cuando hubo pasos numéricos):

| Archivo | Contenido |
|---|---|
| `informe_numerico.md` | **Empieza por aquí.** Resumen de todos los pasos, con el aviso de fuga de datos. Ábrelo con VS Code (`Ctrl + Shift + V`). |
| `numerico_conversion.csv` | Cuántos textos se convirtieron y cuántos no. |
| `numerico_infinitos.csv` | Infinitos encontrados por columna. |
| `numerico_atipicos_resumen.csv` | Por columna: método, acción, límites, cuántos se detectaron y cuántos se trataron. |
| `numerico_atipicos_detectados.csv` | Cada atípico: fila, columna, **valor**, si es alto o bajo. (Fila 1 = primera fila de datos.) |
| `numerico_imputacion.csv` | Estrategia usada y su parámetro (por ejemplo `mediana = 37`). |
| `numerico_antes_despues_*.csv` | Media, desviación, mínimo, mediana y máximo antes y después de cada etapa. |
| `filas_eliminadas.csv` | Solo si eliminaste filas: número de fila y motivo (sin valores). |
| `diagnostico_inicial_sugerencias_numericas.csv` | Sugerencias automáticas del diagnóstico (también en `diagnostico_inicial.md`). |

**Sobre privacidad:** los *logs* y el registro de transformaciones nunca llevan valores de filas. Pero `numerico_atipicos_detectados.csv` **sí muestra el valor** de cada atípico (hace falta para revisarlo). Si tus datos son sensibles, no compartas ese archivo o apaga `exportacion.generar.reporte_numerico`.

Las **sugerencias** del diagnóstico son reglas simples (por ejemplo "hay asimetría y atípicos → mediana"). **Solo sugieren; no aplican nada.**

---

## 6. Fuga de datos (*data leakage*) — léelo si vas a usar los datos para modelar

La media, la mediana y los límites de atípicos se calculan con **todas las filas**. Si después separas tus datos en *entrenamiento* y *prueba*, la prueba ya "influyó" en esos números: el modelo parecerá mejor de lo que realmente es.

**Qué hacer:** si vas a modelar, **separa primero** entrenamiento y prueba, y calcula estos valores **solo con entrenamiento** (y luego aplícalos a la prueba). El escalado, que antes también tenía este riesgo, ya no ocurre aquí: lo hace la plantilla de modelos. Esta plantilla **no entrena modelos ni separa los datos**; el aviso aparece en el informe para que lo recuerdes. Para análisis descriptivo (entender un dataset) no hay problema.

---

## 7. Errores y avisos frecuentes

| Mensaje | Qué significa y qué hacer |
|---|---|
| `la columna 'x' no existe en el dataset. ¿Quisiste decir 'y'?` | Error de escritura en el YAML. Corrígelo. |
| `la columna 'x' no se puede tratar como número. Su tipo es 'categorica'…` | Nombraste una categórica o identificadora en un paso numérico. Quítala de ahí. |
| `la columna 'x' está guardada como texto. Primero conviértela con limpieza.conversion_numerica` | Agrega esa columna a `conversion_numerica` (sección 4.1). |
| `'eliminar' borra filas completas y no está autorizado…` | Cambia la acción, o escribe `autorizar_eliminacion: true` (solo si de verdad quieres borrar filas). |
| `La columna 'x' tiene valores infinitos…` | Activa `limpieza.infinitos` (sección 4.2). |
| `No se puede crear la columna 'x__era_nulo' porque ya existe` | Tu dataset ya tiene una columna con ese nombre. Renómbrala. |
| `Atípicos de 'x' (iqr) omitidos: …IQR es 0` | Casi todos los valores son iguales; usa `regla_negocio`. |
| `limpieza.nulos_numericos está en true, pero limpieza.activar es false` | Pon `limpieza.activar: true`. |

---

## 8. Cómo comprobar que funciona en tu Windows

La lista completa está en `docs/15_lista_de_comprobacion_windows.md`. Para este módulo, lo esencial:

1. `.\.venv\Scripts\python.exe -m preproc --config configs\ejemplos\numerico.yaml` termina con `Listo.`
2. En `salidas\ejecucion_…\datos\` hay **tres** archivos: `dataset_sin_cambios.csv`, `dataset_limpio.csv` (solo columnas originales) y `marcas_de_limpieza.csv` (con marcas como `edad__era_nulo`).
3. `reportes\informe_numerico.md` se ve bien en VS Code y `numerico_atipicos_detectados.csv` se abre bien en Excel.
4. **Experimento:** en `configs\settings.yaml` cambia `accion: "limitar"` de `descuento_pct` a `"eliminar"` y ejecuta: debe detenerse con un mensaje sobre `autorizar_eliminacion`. Vuelve a ponerlo como estaba.
5. Si algo falla, copia `salidas\ejecucion_…\logs\ejecucion.log`.

---

## 9. Siguiente paso

Cuando tus números estén limpios, sigue con las categorías (`docs/06_fase5_guia_principiante.md`) y las fechas (`docs/07_fase6_guia_principiante.md`). Para escalar o aplicar logaritmo, usa la plantilla de modelos con el `dataset_limpio`.
