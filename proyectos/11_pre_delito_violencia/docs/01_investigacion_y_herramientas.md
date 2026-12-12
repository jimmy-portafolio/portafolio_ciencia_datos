# Fase 1 · Parte A — Investigación técnica y clasificación de herramientas

> 📌 **Nota de la versión 2.0.0:** esta guía describe cómo se diseñó/construyó esa fase. Desde la 2.0.0 la plantilla **solo limpia**: el bloque `transformacion` (escalado, logaritmo, codificación, componentes de fecha, rezagos, ventanas y remuestreo) **ya no existe** y solo se exporta `dataset_limpio`. Lo que aquí se mencione sobre transformar es **histórico**; para la configuración vigente mira `configs\settings.yaml` y `docs/14_referencia_de_configuracion.md`.

**Proyecto:** Plantilla profesional, modular y reutilizable de preprocesamiento de datos estructurados (Python)
**Fecha de consulta de todas las fuentes:** 17 de noviembre de 2026
**Sistema operativo objetivo:** Windows (únicamente)
**Alcance:** solo preprocesamiento de datos numéricos, categóricos y temporales. Sin modelos predictivos.

> **Cómo leer este documento (para principiantes).** Primero verás qué hace la gente en el trabajo real. Después, una lista de las herramientas (bibliotecas) separadas en tres grupos: *Principales* (sin ellas la plantilla no funciona), *Recomendadas* (aportan mucho y las instalaremos) y *Opcionales* (solo si tu proyecto las necesita). Al final hay una tabla de qué verifiqué directamente en la documentación oficial y qué es síntesis mía.

---

## 1. Qué se hace hoy en el trabajo real

### 1.1 Actividades comunes por perfil

Esta tabla es una **síntesis**: combina lo que dice la documentación oficial de las bibliotecas con guías de estructura de proyectos y de buenas prácticas de pipelines de datos (ver sección 6). No es una encuesta a empresas concretas; no tengo acceso a los procesos internos de ninguna.

| Perfil | Qué suele hacer en preprocesamiento | Herramientas típicas |
|---|---|---|
| **Data Analyst** | Limpiar nulos y duplicados, estandarizar etiquetas, convertir fechas, revisar rangos, preparar tablas para reportes. | Pandas, Excel, SQL, notebooks |
| **Data Scientist** | Imputación, tratamiento de outliers, escalamiento, codificación, creación de variables de fecha, lags y ventanas móviles. | Pandas, NumPy, SciPy, Scikit-learn |
| **Data Engineer** | Pipelines repetibles y automatizados, validación de esquema, registro (logging), versionado de salidas, pruebas. | Python + Pandas/PyArrow, validadores (Pandera, Great Expectations), pytest, YAML |
| **ML Engineer** | Que el preprocesamiento sea reproducible y no filtre información del futuro (*data leakage*): pipelines de Scikit-learn, transformadores guardados. | Scikit-learn (`Pipeline`, `ColumnTransformer`) |
| **BI Developer** | Datos limpios y con tipos correctos para tableros; agregaciones por periodo. | Pandas, SQL, exportación a Excel/Parquet |

### 1.2 Las 8 preguntas del enunciado

| # | Pregunta | Respuesta resumida (práctica ampliamente usada) |
|---|---|---|
| 1 | Qué actividades | Cargar → inspeccionar → validar tipos → limpiar → tratar nulos/outliers → transformar → validar de nuevo → exportar. |
| 2 | Qué técnicas | Imputación simple (media/mediana/moda/constante), IQR y Z-score, escalado, One-Hot/Ordinal, extracción de componentes de fecha. |
| 3 | Qué bibliotecas | Pandas y NumPy como base; Scikit-learn para imputar/escalar/codificar; SciPy para estadística; Pandera o Great Expectations para validar. |
| 4 | Cómo organizan proyectos | Carpetas separadas para datos crudos, datos procesados, código fuente, configuración, pruebas y reportes (patrón popularizado por *Cookiecutter Data Science*). |
| 5 | Cómo automatizan | Scripts ejecutables por línea de comandos + archivo de configuración (YAML) en vez de modificar el código. |
| 6 | Cómo validan calidad | Validación de esquema, rangos, unicidad y nulos **dentro** del pipeline, no solo al final. |
| 7 | Cómo registran transformaciones | `logging` de Python + un registro (log) de qué operación se aplicó a qué columna. |
| 8 | Cómo reutilizan procesos | Funciones/clases modulares, configuración externa, y salidas idempotentes (volver a ejecutar da el mismo resultado sin duplicar datos). |

**Alternativas técnicas que existen pero NO usaremos como base:** Polars/Dask (para datos muy grandes; fuera de alcance), dbt (transformaciones dentro de bases de datos SQL), Airflow/Prefect (orquestadores para producción en servidores), ydata-profiling (reportes automáticos pesados). Se mencionan para que sepas que existen.

---

## 2. Cambios importantes de Pandas 3.0 que afectan a la plantilla

Verificado en las notas oficiales de Pandas 3.0 (<https://pandas.pydata.org/docs/whatsnew/v3.0.0.html>):

1. **Las columnas de texto ahora son de tipo `str`, no `object`.** Cualquier código que haga `dtype == object` para detectar texto puede fallar. *Consecuencia para la plantilla:* detectaremos tipos con `pd.api.types` (funciones como `is_string_dtype`), no comparando con `object`.
2. **Copy-on-Write:** ya no existe `SettingWithCopyWarning` y la asignación encadenada (`df[df.a > 0]["b"] = 1`) deja de funcionar. *Consecuencia:* siempre asignaremos con `df.loc[mask, "col"] = valor`.
3. **Resolución de fechas:** `to_datetime` ya no devuelve siempre nanosegundos (por ejemplo, puede dar `datetime64[us]`). *Consecuencia:* no convertiremos fechas a enteros con `astype("int64")`.
4. **Requisitos mínimos:** Python 3.11+ y NumPy 1.26+. *Consecuencia:* la plantilla exigirá Python 3.11 o superior.
5. PyArrow es **opcional** (si está instalado, se usa para texto). Zonas horarias ahora usan `zoneinfo` de la biblioteca estándar.

Alias de frecuencia vigentes (documentación oficial de series temporales, <https://pandas.pydata.org/docs/user_guide/timeseries.html>): `D` diaria, `W` semanal, `ME` fin de mes, `QE` fin de trimestre, `YE` fin de año, `h` horaria. Según mi conocimiento general (no aparece en el fragmento que revisé), los alias antiguos `M`, `Q`, `A/Y`, `H` están en desuso desde Pandas 2.2; el módulo temporal traducirá nombres amigables del YAML (`mensual`, `trimestral`…) a los alias correctos.

---

## 3. Clasificación de herramientas

### 3.1 PRINCIPALES — la plantilla no funciona sin ellas

| Herramienta | Para qué (en palabras simples) | Versión comprobada | Fuente oficial |
|---|---|---|---|
| **Python ≥ 3.11** | El lenguaje. Pandas 3.0 lo exige. En Windows recomiendo **3.12**. | 3.13 en mi entorno de pruebas | <https://docs.python.org/3/> |
| **pandas** | Tabla de datos (`DataFrame`): cargar, filtrar, agrupar, fechas, rolling, resample. | 3.0.5 | <https://pandas.pydata.org/docs/> |
| **NumPy** | Cálculo numérico (infinitos, percentiles). Se instala junto con pandas. | 2.5.3 | <https://numpy.org/doc/stable/> |
| **scikit-learn** | Solo sus *transformadores* de preprocesamiento: `SimpleImputer`, `KNNImputer`, `StandardScaler`, `MinMaxScaler`, `RobustScaler`, `OneHotEncoder`, `OrdinalEncoder`, `ColumnTransformer`. **No** se entrena ningún modelo. | 1.9.1 | <https://scikit-learn.org/stable/modules/preprocessing.html> |
| **SciPy** | Z-score (`scipy.stats.zscore`) y estadística. Scikit-learn ya lo instala como dependencia, así que no suma peso. | 1.18.1 | <https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.zscore.html> |
| **PyYAML** | Leer `settings.yaml`. Siempre con `yaml.safe_load` (nunca `yaml.load`, que puede ejecutar código). | 6.0.3 | <https://pyyaml.org/wiki/PyYAMLDocumentation> |
| **`logging`** (biblioteca estándar) | Registro de lo que hace el proceso. | incluida en Python | <https://docs.python.org/3/howto/logging.html> |
| **`pathlib`, `argparse`, `json`, `datetime`, `hashlib`** (estándar) | Rutas en Windows, línea de comandos, huellas (hash) de archivos para trazabilidad. | incluidas | — |

### 3.2 RECOMENDADAS — aportan ventajas importantes y las instalaremos

| Herramienta | Por qué la recomiendo | Versión | Fuente oficial |
|---|---|---|---|
| **Pandera** | Validación de esquema y reglas (tipos, rangos, valores permitidos, únicos). Se define en código y permite construir el esquema **a partir del YAML**. Admite `raise_warning=True` en un check (emite advertencia en vez de error) y validación "perezosa" que junta todos los fallos. | 0.36.0 (PyPI) | <https://pandera.readthedocs.io/> |
| **pytest** | Pruebas automáticas: garantizan que, si cambias algo, lo que ya funcionaba sigue funcionando. | 9.1.1 | <https://docs.pytest.org/> |
| **matplotlib** | Gráficos de reportes (histogramas, boxplots, barras, series, mapa de nulos). Una sola biblioteca de gráficos basta; evitamos duplicar con seaborn. | 3.11.2 | <https://matplotlib.org/stable/> |
| **openpyxl** | Leer y escribir `.xlsx`. Solo se usa si el formato de entrada/salida es Excel. | 3.1.5 | <https://openpyxl.readthedocs.io/> |
| **pyarrow** | Leer y escribir **Parquet**. Solo se usa si el formato es Parquet. | 26.0.1 (PyPI) | <https://arrow.apache.org/docs/python/> |

> *openpyxl y pyarrow serán **importación diferida**:* si tu proyecto solo usa CSV, no se necesitan. Si pides Excel o Parquet sin tenerlas, la plantilla mostrará un mensaje claro de qué instalar.

### 3.3 OPCIONALES — solo si el dataset o el proyecto lo justifican

| Herramienta | Cuándo tiene sentido | Fuente oficial |
|---|---|---|
| **category_encoders** (v2.11.2) | Solo para `BinaryEncoder` (variables con muchas categorías). Alternativa sin dependencia extra: codificación por frecuencia propia o agrupar categorías raras. | <https://contrib.scikit-learn.org/category_encoders/> |
| **Great Expectations (GX Core)** (v1.25.0 en PyPI) | Validaciones avanzadas o reportes de calidad tipo "Data Docs". Es pesada; Pandera cubre lo requerido. Su documentación indica Python ≥ 3.10. | <https://docs.greatexpectations.io/docs/core/introduction/gx_overview> |
| **Jupyter** | Si quieres explorar los resultados en cuaderno. La plantilla no lo requiere. | <https://jupyter.org/> |
| **ruff / black** | Formateo y revisión de estilo del código. | — |
| **pydantic** | Alternativa para validar el YAML. **No la usaremos**: validaremos el YAML con código propio sencillo y mensajes en español, para no sumar dependencias. | <https://docs.pydantic.dev/> |

### 3.4 Lo que expresamente NO se incluirá

`Target Encoding` y cualquier codificador **supervisado** (necesitan una variable objetivo, fuera de alcance). En *category_encoders*, mi conocimiento general es que `BinaryEncoder`, `OrdinalEncoder`, `OneHotEncoder`, `HashingEncoder`, `BaseNEncoder` y `CountEncoder` son no supervisados, y que `TargetEncoder`, `LeaveOneOutEncoder`, `CatBoostEncoder`, `WOEEncoder` y similares son supervisados. **La página principal que revisé no hace esa clasificación**, así que lo comprobaré contra la página de cada codificador en la Fase 5 antes de usarlo.

---

## 4. Hallazgos oficiales que condicionan el diseño

| Hallazgo (verificado en la fuente) | Decisión de diseño |
|---|---|
| Scikit-learn: la transformación debe aprenderse **solo** de los datos de entrenamiento; ajustar con todo el conjunto filtra información (*data leakage*). Esto aplica a `StandardScaler`, `SimpleImputer`, `PCA`, etc. (<https://scikit-learn.org/stable/common_pitfalls.html>) | Los transformadores se ajustan (`fit`) y guardan por separado; se puede reutilizar uno ya ajustado sobre datos nuevos. Explicaremos el concepto con ejemplos sencillos. |
| Scikit-learn: `RobustScaler` es la opción indicada con muchos outliers; escalar con media y varianza funciona mal en ese caso. `QuantileTransformer` reduce el efecto de outliers pero distorsiona correlaciones. `Box-Cox` exige valores estrictamente positivos. (<https://scikit-learn.org/stable/modules/preprocessing.html>) | La guía de cada técnica incluirá estas advertencias; el log-transform validará que los valores sean positivos. |
| `OneHotEncoder`: `handle_unknown` controla categorías no vistas; `min_frequency`/`max_categories` agrupan categorías raras. `OrdinalEncoder` pasa NaN por defecto. | `handle_unknown` será configurable en YAML. |
| `ColumnTransformer` aplica distintas transformaciones a distintas columnas (por nombre, tipo o patrón) y `remainder` decide qué pasa con las demás (`drop` por defecto, `passthrough`). | Usaremos listas **explícitas de columnas** desde el YAML y `remainder="passthrough"` para no perder columnas sin avisar. |
| Pandas `rolling`: con ventana temporal el índice debe ser monótono; `closed='left'` calcula "hasta ese instante" **sin incluir la observación actual**, lo que evita contaminar el pasado con información del presente. `rolling` se encadena con `groupby`. (<https://pandas.pydata.org/docs/user_guide/window.html>) | Ordenar siempre por tiempo antes; calcular por grupo (entidad); opción `closed` y desplazamiento configurables. |
| `pd.to_datetime(errors='coerce')` convierte lo no interpretable en `NaT`; `dayfirst` **no es estricto** (si no puede, cae a mes-primero con advertencia). | Pediremos `formato` explícito en YAML cuando sea posible y **validaremos** el resultado (conteo de `NaT` nuevos) antes de aceptar la conversión. |
| Pandera: `nullable=True` debe indicarse explícitamente para aceptar nulos; `coerce=True` convierte tipos antes de validar; `required=False` hace opcional una columna; `strict` controla columnas extra. Los *checks* integrados incluyen `isin`, `in_range`, `greater_than`, `str_matches`; los personalizados reciben una `Series`. `raise_warning=True` emite advertencia en lugar de error. (<https://pandera.readthedocs.io/en/latest/checks.html>) | Mapeo ERROR / WARNING / REVIEW (ver documento de arquitectura, sección 7). |
| PyYAML: `yaml.safe_load` es la forma segura de leer YAML. | Única función de lectura permitida. |
| Logging: nivel por defecto `WARNING`; se recomienda `logging.getLogger(__name__)` por módulo. | Un logger por módulo, nivel configurable desde YAML. |

---

## 5. Estado de verificación (transparencia)

| Fuente | ¿Qué revisé? | Estado |
|---|---|---|
| Pandas 3.0 *What's new* | Cambios de string dtype, CoW, fechas, requisitos | ✅ Revisado (la página es larga; leí los primeros 100 000 caracteres de 293 261) |
| Pandas guía de ventanas (*rolling*) | `closed`, `min_periods`, `center`, groupby | ✅ Revisado |
| Pandas guía de series temporales | `to_datetime`, zonas horarias, alias de frecuencia | ✅ Revisado en parte (100 000 de 186 687 caracteres) |
| Scikit-learn *Preprocessing*, *Compose*, *Common pitfalls* (v1.9.1) | Escaladores, codificadores, ColumnTransformer, data leakage | ✅ Revisado. `set_output(transform="pandas")`: la página *Compose* no lo documenta; está en otra sección que revisaré en la Fase 2. |
| Pandera (inicio, DataFrame Schemas, Checks) | Esquemas, checks, `raise_warning`, instalación `pandera[pandas]` | ✅ Revisado en documentación. Además hice una **prueba real** con pandas 3.0.5 + pandera 0.36.0: `lazy=True` entrega `failure_cases` con columna, regla, índice de fila y valor, y `raise_warning=True` emite `SchemaWarning` (detalle en el documento de arquitectura, sección 12). |
| Great Expectations | Resumen de GX Core, registro de cambios | ⚠️ Revisado superficialmente; es opcional. |
| category_encoders | Descripción general, versión | ⚠️ Parcial (ver 3.4) |
| PyYAML, pytest, `logging`, SciPy `zscore` | Resultados de búsqueda de las páginas oficiales | ⚠️ Confirmé existencia y contenido principal en los resultados; no leí las páginas completas |
| NumPy, openpyxl, pyarrow, matplotlib | Solo versiones instalables (pip) | ⚠️ Documentación enlazada, **no revisada** en esta fase |
| Práctica laboral (sección 1) | Guías de estructura de proyectos y artículos de buenas prácticas de ETL | ⚠️ Fuentes secundarias (ver abajo); es una síntesis |

---

## 6. Fuentes consultadas (17-nov-2026)

**Documentación oficial**

- Pandas 3.0: <https://pandas.pydata.org/docs/whatsnew/v3.0.0.html>
- Pandas ventanas: <https://pandas.pydata.org/docs/user_guide/window.html>
- Pandas series temporales: <https://pandas.pydata.org/docs/user_guide/timeseries.html>
- Scikit-learn preprocesamiento: <https://scikit-learn.org/stable/modules/preprocessing.html>
- Scikit-learn composición: <https://scikit-learn.org/stable/modules/compose.html>
- Scikit-learn errores comunes (data leakage): <https://scikit-learn.org/stable/common_pitfalls.html>
- SciPy `zscore`: <https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.zscore.html>
- PyYAML: <https://pyyaml.org/wiki/PyYAMLDocumentation>
- Pandera: <https://pandera.readthedocs.io/en/latest/> · Checks: <https://pandera.readthedocs.io/en/latest/checks.html> · Esquemas: <https://pandera.readthedocs.io/en/latest/dataframe_schemas.html>
- Great Expectations: <https://docs.greatexpectations.io/docs/core/introduction/gx_overview> · Cambios: <https://docs.greatexpectations.io/docs/core/changelog>
- pytest: <https://docs.pytest.org/>
- Python `logging`: <https://docs.python.org/3/howto/logging.html>
- category_encoders: <https://contrib.scikit-learn.org/category_encoders/>

**Fuentes secundarias (práctica de la industria; no son documentación oficial)**

- Cookiecutter Data Science (estructura de proyectos): <https://cookiecutter-data-science.drivendata.org/>
- IBM, *ETL best practices*: <https://www.ibm.com/think/insights/etl-best-practices>
- OneUptime, *ETL Best Practices* (idempotencia, validación, manejo de errores): <https://oneuptime.com/blog/post/2026-02-13-etl-best-practices/view>

---

## 7. Resumen de la decisión

- **Núcleo mínimo:** Python 3.11+ (recomendado 3.12), pandas, NumPy, scikit-learn, SciPy, PyYAML y la biblioteca estándar.
- **Se instalarán además:** pandera, pytest, matplotlib, y openpyxl/pyarrow para Excel/Parquet.
- **Quedan opcionales:** category_encoders (BinaryEncoder), Great Expectations, Jupyter, ruff.
- **Prohibido por alcance:** cualquier codificador supervisado y cualquier modelo predictivo.
