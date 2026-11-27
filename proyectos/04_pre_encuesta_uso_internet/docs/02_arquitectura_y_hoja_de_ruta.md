# Fase 1 · Parte B — Arquitectura propuesta y hoja de ruta

> 📌 **Nota de la versión 2.0.0:** esta guía describe cómo se diseñó/construyó esa fase. Desde la 2.0.0 la plantilla **solo limpia**: el bloque `transformacion` (escalado, logaritmo, codificación, componentes de fecha, rezagos, ventanas y remuestreo) **ya no existe** y solo se exporta `dataset_limpio`. Lo que aquí se mencione sobre transformar es **histórico**; para la configuración vigente mira `configs\settings.yaml` y `docs/14_referencia_de_configuracion.md`.

**Fecha:** 17 de noviembre de 2026 · **SO objetivo:** Windows · **Estado:** documento de diseño de la Fase 1, **aprobado e implementado por completo en la versión 1.0.0** (las decisiones concretas que cambiaron en el camino están en `CHANGELOG.md` y en cada guía de fase)

> **Idea central en una frase:** el código de Python nunca cambia entre proyectos; lo único que cambias es un archivo de texto (`settings.yaml`) que le dice qué datos cargar, qué columnas son de qué tipo y qué técnicas aplicar.

---

## 0. Observaciones sobre el enunciado (para que las revises)

Al leer tu documento encontré cosas que conviene aclarar antes de construir:

| # | Observación | Cómo la voy a resolver (salvo que me digas otra cosa) |
|---|---|---|
| 1 | La **sección 6 (Arquitectura)** está vacía; solo tiene el punto 6.1 "solo Windows". | La arquitectura la defino yo en este documento. |
| 2 | La numeración **salta** de la 15 a la 17 y de la 17 a la 24 (faltan 16 y 18–23). | Interpreto que son secciones que quitaste (por ejemplo pruebas, documentación, README). Como pytest está en tu lista de herramientas y pides "explicaciones para principiantes", **incluiré pruebas automáticas y documentación** como fases propias. Si esas secciones tenían requisitos específicos, pásamelos. |
| 3 | Pides **no desarrollar nada fuera de alcance**. | Respetaré el alcance: sin modelos, sin NLP, sin interfaz gráfica. La interfaz será **línea de comandos**. |
| 4 | Pides **"Great Expectations como alternativa opcional"**. | Lo dejo como módulo opcional, no instalado por defecto. |
| 5 | No definiste qué **datos de prueba** usar. | Generaré 4 datasets **sintéticos** (solo numérico, solo categórico, solo temporal, mixto) para probar. Sin datos reales ni personales. |

---

## 1. Entorno Windows

| Tema | Decisión |
|---|---|
| Versión de Python | **3.12** recomendada (mínimo 3.11 por Pandas 3.0). |
| Entorno aislado | `venv` dentro de la carpeta del proyecto (`.venv`). Así no mezclas bibliotecas con otros proyectos. |
| Comandos | PowerShell y `cmd`. Los comandos se explican paso a paso en el `README.md` (sin archivos `.bat`). |
| Rutas | Siempre con `pathlib.Path`. En YAML se podrá escribir `datos/entrada/ventas.csv` con `/` (funciona en Windows) o con `\\`. Nada de rutas escritas a mano con `\`. |
| Codificación | Archivos del proyecto y logs en **UTF-8**. Para CSV con tildes (Excel en español suele guardar en `cp1252`/`latin-1`), la codificación de lectura es un parámetro del YAML. |
| Excel abierto | En Windows, si el `.xlsx` de salida está abierto en Excel, el archivo queda bloqueado. Como **nunca sobrescribimos** (cada ejecución crea su carpeta con fecha y hora), el problema casi no aparece; si ocurre, se muestra un mensaje claro. |
| Nombres de carpeta | Sin tildes ni espacios en nombres de carpetas/archivos que genera la plantilla (evita errores de ruta). |
| Rutas largas | Mantener la carpeta del proyecto cerca de la raíz (por ejemplo `C:\proyectos\preproc`) por el límite clásico de 260 caracteres de Windows. |
| Consola | Los mensajes no usarán emojis ni caracteres raros, porque la consola de Windows puede fallar al mostrarlos. |
| Importante sobre mis pruebas | Yo construyo y pruebo en un entorno Linux. Escribiré el código sin nada específico de Linux y lo validaré con pruebas; **no puedo ejecutar Windows aquí**, así que te pasaré una lista corta de comprobaciones para que las hagas tú en tu PC al recibir cada fase. |

---

## 2. Principios de diseño

1. **Todo se controla desde `settings.yaml`.** El código no tiene nombres de columnas escritos adentro.
2. **La configuración manual manda sobre la detección automática.** Siempre.
3. **Ante la duda, "revisión manual".** Nunca se adivina un tipo ni se corrige una categoría sin regla explícita.
4. **Seguro por defecto.** Todo lo que modifica datos viene **apagado** salvo lo básico; no se escala, no se codifica, no se elimina nada sin que lo pidas.
5. **Nunca se sobrescribe nada.** Cada ejecución crea su propia carpeta `salidas/ejecucion_AAAAMMDD_HHMMSS/`. Los datos originales son de solo lectura.
6. **Detectar ≠ tratar.** Primero se detecta (y se reporta), después se decide qué hacer con lo detectado.
7. **Limpieza ≠ transformación.** Dos etapas independientes; cada una se enciende o apaga sola.
8. **Todo queda registrado,** sin datos personales en los logs (se registran cantidades y nombres de columnas, no valores de filas).
9. **Falla de forma ruidosa.** Si falta una columna obligatoria o se rompe una regla crítica, se detiene con un mensaje claro en español. Nunca continúa en silencio.
10. **Módulos pequeños, con una sola responsabilidad,** para que un principiante pueda leer uno a la vez.

---

## 3. Estructura de carpetas propuesta

```
preproc_template/
├── configs/                      <- AQUÍ está settings.yaml, EL archivo que editas por proyecto
│   ├── settings.yaml             (y copias suyas para otros datasets)
│   └── ejemplos/
│       ├── numerico.yaml
│       ├── categorico.yaml
│       ├── temporal.yaml
│       └── mixto.yaml
├── datos/
│   ├── entrada/                  <- tus datos originales (solo lectura)
│   └── ejemplos/                 <- datasets sintéticos de práctica
├── salidas/                      <- se crea sola; una subcarpeta por ejecución
│   └── ejecucion_20261117_180000/
│       ├── datos/                (limpio, transformado)
│       ├── reportes/             (inicial, final, validación, gráficos)
│       ├── logs/                 (log de ejecución, registro de transformaciones)
│       └── configuracion_usada.yaml
├── src/
│   └── preproc/
│       ├── __init__.py
│       ├── cli.py                <- punto de entrada: "python -m preproc"
│       ├── config/
│       │   ├── loader.py         <- lee YAML con safe_load
│       │   ├── schema.py         <- valida que el YAML esté bien escrito
│       │   └── defaults.py       <- valores seguros por defecto
│       ├── io/
│       │   ├── readers.py        <- CSV, Excel, Parquet
│       │   ├── writers.py        <- exporta y verifica que se pueda releer
│       │   └── run_manager.py    <- carpeta de ejecución, versionado, hash
│       ├── detection/
│       │   └── type_detector.py  <- numérica / categórica / temporal / id / revisión manual
│       ├── profiling/
│       │   ├── diagnostics.py    <- reporte inicial y final
│       │   └── plots.py          <- gráficos (matplotlib)
│       ├── numeric/
│       │   ├── diagnosis.py
│       │   ├── imputation.py
│       │   ├── outliers.py       <- detectar y tratar (separados)
│       │   └── transforms.py
│       ├── categorical/
│       │   ├── cleaning.py
│       │   ├── imputation.py
│       │   └── encoding.py
│       ├── temporal/
│       │   ├── parsing.py
│       │   ├── cleaning.py
│       │   ├── features.py       <- componentes y codificación cíclica
│       │   └── series_ops.py     <- resampling, lags, rolling
│       ├── validation/
│       │   ├── rules.py          <- construye esquema Pandera desde YAML
│       │   ├── outcomes.py       <- ERROR / WARNING / REVIEW
│       │   └── gx_adapter.py     <- OPCIONAL (Great Expectations)
│       ├── core/
│       │   ├── context.py        <- objeto que viaja por el pipeline
│       │   ├── pipeline.py       <- orquesta las etapas en orden
│       │   ├── transform_log.py  <- registro de transformaciones
│       │   └── logging_setup.py
│       └── utils/
│           ├── errors.py         <- errores propios con mensajes claros
│           └── helpers.py
├── tests/                        <- pruebas con pytest, por módulo
├── docs/                         <- guías para principiantes
│   ├── 01_investigacion_y_herramientas.md   (ya entregado)
│   ├── 02_arquitectura_y_hoja_de_ruta.md    (este documento)
│   └── (guía de inicio, glosario, cómo añadir un dataset… en fases posteriores)
├── requirements.txt              <- núcleo
├── requirements-opcional.txt     <- category_encoders, great-expectations…
├── pyproject.toml
└── README.md
```

> Los nombres de carpetas del código van en inglés (convención de Python), pero los **mensajes, comentarios, YAML y documentación estarán en español**. Si prefieres todo en español, dímelo ahora.

---

## 4. Flujo del pipeline

Cada recuadro es una **etapa** que puede activarse o apagarse en el YAML.

```
 configs/settings.yaml
      |
      v
 [1] Cargar configuración  --> valida el YAML (mensajes claros si está mal escrito)
      |
 [2] Cargar dataset        --> CSV / Excel / Parquet (original intacto)
      |
 [3] Detectar tipos        --> numérica | categórica | temporal | identificadora | revisión manual
      |                         (la config manual manda sobre las heurísticas)
 [4] Diagnóstico INICIAL   --> reporte + gráficos "antes"
      |
 [5] Validación previa     --> columnas obligatorias, esquema  (ERROR detiene aquí)
      |
 ┌── A. LIMPIEZA Y CALIDAD (activable) ──────────────────────────────┐
 │   duplicados · tipos · fechas · categorías · nulos · outliers     │
 │                          └──> DATASET LIMPIO                      │
 └───────────────────────────────────────────────────────────────────┘
      |
 ┌── B. TRANSFORMACIÓN (activable) ──────────────────────────────────┐
 │   escalado · log · codificación · componentes de fecha · lags     │
 │                          └──> DATASET TRANSFORMADO                │
 └───────────────────────────────────────────────────────────────────┘
      |
 [6] Validación final      --> reglas de calidad (ERROR / WARNING / REVIEW)
      |
 [7] Diagnóstico FINAL     --> reporte + gráficos "antes vs después"
      |
 [8] Exportar              --> archivos + verificación de que se pueden volver a cargar
```

**Cómo viaja la información:** un objeto `PipelineContext` guarda el DataFrame actual, la configuración, el clasificador de columnas, el registro de transformaciones y los resultados de validación. Cada etapa recibe el contexto y lo devuelve. Un principiante puede leer una etapa sin entender las demás.

---

## 5. Reglas por defecto (seguras)

Tal como pides en la sección 12 del enunciado:

- Se **conservan** las variables originales.
- **No** se escala automáticamente.
- **No** se codifica sin autorización.
- **No** se elimina información sin regla explícita (y los outliers solo se eliminan con `autorizar_eliminacion: true`).
- **No** se sobrescriben archivos originales ni resultados anteriores.
- Se generan **dos resultados**: *dataset limpio* (mantiene columnas originales con problemas de calidad corregidos) y *dataset transformado* (columnas escaladas, codificadas y derivadas). Un documento explicará las diferencias.

---

## 6. Esquema del `settings.yaml` (solo los grandes bloques)

El ejemplo completo y comentado línea por línea llegará en la Fase 2.

```yaml
proyecto:        # nombre, descripción, versión de la plantilla, rutas de entrada/salida
dataset:         # ruta, formato (csv/excel/parquet), separador, codificación, hoja,
                 # columnas obligatorias / a conservar / a excluir, identificadores
variables:       # numericas, categoricas, temporales, identificadoras, revision_manual
                 # (lo escrito aquí manda sobre la detección automática)
deteccion:       # umbrales de las heurísticas (cardinalidad, % únicos, formatos de fecha)
limpieza:        # activar/desactivar y parámetros por columna:
  duplicados:
  nulos_numericos:     # estrategia POR COLUMNA: media | mediana | moda | constante | por_grupo | knn
  nulos_categoricos:   # moda | constante | "Desconocido" | eliminar_controlado
  outliers:            # método (iqr|zscore|regla_negocio|winsor) + acción (conservar|marcar|limitar|transformar|eliminar)
  categorias:          # trim, mayúsculas/minúsculas, mapa de equivalencias, agrupar raras
  fechas:              # formato, zona horaria, rango esperado, duplicados por clave temporal
transformacion:  # escalado, log, codificación, componentes de fecha, cíclica, resampling, lags, rolling
validacion:      # reglas de calidad, % máximo de nulos, rangos, valores aceptados,
                 # severidad (ERROR | WARNING | REVIEW) por regla
exportacion:     # formatos de salida, qué archivos generar, versionado
reportes:        # qué gráficos, carpeta de reportes
logging:         # nivel (DEBUG/INFO/WARNING/ERROR), archivo
pruebas:         # activar diagnósticos adicionales
```

**Cómo se cambia de dataset:** copias `configs/settings.yaml` a `configs/mi_proyecto.yaml`, cambias la ruta del dataset y las listas de columnas, y ejecutas `python -m preproc --config configs/mi_proyecto.yaml`. No tocas ningún `.py`.

---

## 7. Control de errores: ERROR / WARNING / REVIEW

| Resultado | Qué hace la plantilla | Cómo se implementa |
|---|---|---|
| **ERROR** | Detiene el proceso con un mensaje claro y deja registro. | Reglas marcadas como críticas (columna obligatoria faltante, tipo imposible de convertir, identificador duplicado si se exige unicidad). Excepción propia `ErrorDeValidacion`. |
| **WARNING** | Continúa y registra una advertencia. | Check de Pandera con `raise_warning=True` o validación propia que solo registra. |
| **REVIEW** | Continúa, pero **separa/marca** los registros dudosos para revisión humana. | Validación "perezosa" de Pandera (recoge todos los fallos), cuyos índices de filas se guardan en un archivo `registros_para_revision.csv` y/o una columna de marca. *Implementado en la Fase 7: las filas van a `validacion_filas_para_revision.csv` y a la columna `requiere_revision` del dataset validado.* |

Cada regla del YAML lleva su `severidad`. Si no la indicas, el valor por defecto es **WARNING**, excepto columnas obligatorias que es **ERROR**.

---

## 8. Data Leakage (fuga de información): cómo lo trata el diseño

**Ejemplo sencillo.** Quieres escalar el precio de las casas y vas a evaluar después con casas "nuevas". Si calculas el promedio con **todas** las casas, incluidas las que luego usarás para evaluar, tu escalador "ya vio" esos datos: el resultado se ve mejor de lo que realmente será. Debió calcularse solo con las casas de entrenamiento.

**En series temporales** es igual: si el promedio móvil de hoy incluye el valor de hoy y mañana, estás usando el futuro.

**Decisiones:**

1. Esta plantilla **no entrena modelos ni separa entrenamiento/prueba**. Pero deja los transformadores ajustados guardables (`joblib`) y reutilizables: puedes ajustarlos con un conjunto y aplicarlos a otro.
2. En lags y ventanas móviles: ordenar por tiempo, calcular **por entidad** (nunca mezclar sucursales o municipios) y usar `closed='left'` o `shift` para **excluir la observación actual** cuando se pida (opción `evitar_fuga: true`, activa por defecto).
3. Documentación con ejemplos de "bien" y "mal".

---

## 9. Registro de transformaciones (trazabilidad)

Una tabla (CSV + JSON) con una fila por operación:

| paso | modulo | columna | operacion | parametros | filas_afectadas | detalle |
|---|---|---|---|---|---|---|
| 12 | numeric.imputation | salario | imputar_mediana | `{"mediana": 3200}` | 41 | 41 nulos → mediana |
| 15 | categorical.cleaning | departamento | normalizar_etiqueta | `{"mapa": "equivalencias"}` | 17 | `"la paz"`→`"La Paz"` (conteos, sin valores de filas individuales) |

- **Sin datos personales:** se registran conteos, parámetros y nombres de columnas. Para categorías normalizadas se guarda el par valor original → valor normalizado **solo cuando la columna es una categoría de catálogo** (departamento, estado…), no en columnas marcadas como sensibles o identificadoras.
- Cada ejecución guarda: nombre del proyecto, dataset, hash (huella) del archivo de entrada, fecha/hora, configuración usada, filas iniciales/finales, advertencias, errores y estado final.

---

## 10. Hoja de ruta por fases

Cada fase termina con **código probado + explicación para principiantes + una lista de comprobaciones para tu PC con Windows**. No avanzo a la siguiente hasta tu OK.

| Fase | Contenido | Entregable verificable |
|---|---|---|
| **1** *(esta)* | Investigación, clasificación de herramientas, arquitectura | 2 documentos |
| **2** | Cimientos: estructura de carpetas, `settings.yaml` completo y comentado, lector y validador del YAML, logging, carga/exportación (CSV/Excel/Parquet), carpeta de ejecución versionada, CLI básica, 4 datasets sintéticos | Ejecutar `python -m preproc` y que cargue, registre y exporte sin transformar nada |
| **3** | Detección automática de tipos + reporte de detección + diagnóstico inicial | Reporte de columnas con criterio usado (probado con los casos de tu tabla: `Edad`, `Código_departamento`, `ID_cliente`, `Fecha_venta`) |
| **4** ✔ | Módulo numérico: diagnóstico con sugerencias, conversión de texto, infinitos, imputación, outliers (detectar vs tratar), escalado, log. **Entregada en la v0.4.0** (`dataset_limpio` y `dataset_transformado` ya se exportan; `dataset_sin_cambios` es siempre el original) | Pruebas por técnica + guía "cuándo usar cada una" (`docs/05_fase4_guia_principiante.md`) |
| **5** ✔ | Módulo categórico: limpieza de etiquetas, equivalencias, categorías raras, nulos, duplicados y codificación (One-Hot, ordinal, frecuencia, binary; sin Target Encoding). **Entregada en la v0.5.0** | Pruebas por técnica + guía "cuándo usar cada codificador" (`docs/06_fase5_guia_principiante.md`) |
| **6** ✔ | Módulo temporal: conversión de fechas con formato explícito, rango y zona horaria, claves repetidas, periodos faltantes, componentes, cíclicas, remuestreo, rezagos y ventanas móviles por grupo. **Entregada en la v0.6.0** | Pruebas anti-fuga (lags y ventanas no mezclan grupos ni miran el futuro) + guía (`docs/07_fase6_guia_principiante.md`) |
| **7** ✔ | Validación con Pandera (ERROR/WARNING/REVIEW; previa y final; filas para revisión) + adaptador opcional de Great Expectations. **Entregada en la v0.7.0** | Pruebas de los tres resultados, de privacidad y de la detención con ERROR + guía (`docs/08_fase7_guia_principiante.md`) |
| **8** ✔ | Pipeline completo: diagnóstico final, reporte final antes/después (tablas de cambio, gráficos superpuestos, operaciones aplicadas) y HTML opcional de un solo archivo. **Entregada en la v0.8.0** | Pruebas de tablas, gráficos, HTML, privacidad, robustez y detención con ERROR + guía (`docs/09_fase8_guia_principiante.md`) |
| **8** | Pipeline completo: dataset limpio + transformado, reportes final, gráficos antes/después, verificación de re-carga | Ejecución de punta a punta con los 4 datasets |
| **9** ✔ | Documentación final: índice, guía de uso con tus propios datos, cómo extender, solución de problemas, glosario, referencia de configuración generada automáticamente, lista de comprobación en Windows y empaquetado `.zip`. **Entregada en la v1.0.0** | Pruebas que mantienen la documentación al día (`tests/test_documentation.py`) y tu lista de comprobación en Windows (`docs/15_lista_de_comprobacion_windows.md`) |

---

## 11. Decisiones que necesito de ti antes de la Fase 2

1. **Idioma de los nombres internos del código** (carpetas/archivos/funciones): ¿inglés como propongo, o todo en español?
2. **Formato de los reportes:** propongo Markdown + CSV/JSON + imágenes PNG. ¿Prefieres además un **reporte único en HTML** (se abre con doble clic en el navegador) o en **Word**?
3. **Datos de prueba:** ¿te sirven los 4 datasets sintéticos o quieres que use alguno tuyo (por ejemplo, un archivo de la Encuesta de Hogares) como caso de prueba real?
4. **Python en tu PC:** ¿qué versión tienes instalada? (`py --version` en PowerShell). Si es menor a 3.11, te guiaré para instalar la 3.12.

---

## 12. Pruebas preliminares que hice para validar el diseño (17-nov-2026)

Antes de proponerte esta arquitectura probé en mi entorno (Python 3.13, **pandas 3.0.5**, **pandera 0.36.0**, scikit-learn 1.9.1) los puntos donde el diseño podía romperse:

| Prueba | Resultado |
|---|---|
| Pandera 0.36.0 funciona con pandas 3.0.5 (`import pandera.pandas as pa`) | ✅ Sí |
| Las columnas de texto se ven como `str` y `pd.api.types.is_string_dtype` las reconoce | ✅ Sí (por eso no usaremos `dtype == object`) |
| Validación `lazy=True` devuelve una tabla de fallos con columna, regla, **índice de fila** y valor | ✅ Sí → hace posible el resultado **REVIEW** (separar filas dudosas) |
| `Check(..., raise_warning=True)` emite `SchemaWarning` en lugar de detener | ✅ Sí → hace posible **WARNING** |
| Unicidad (`unique=True`) marca todas las filas repetidas | ✅ Sí |
| `groupby("g")["v"].rolling(2, closed="left")` no incluye la observación actual y no mezcla grupos (primer valor de cada grupo = vacío) | ✅ Sí → base del `evitar_fuga` |
| `to_datetime` devuelve `datetime64[us]` y el alias `ME` funciona | ✅ Sí |

**Límite:** son pruebas pequeñas en Linux. Las pruebas completas de cada módulo vienen en cada fase, y las comprobaciones en Windows las haces tú con la lista que te daré.
