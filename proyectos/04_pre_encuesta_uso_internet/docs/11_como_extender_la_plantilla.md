# Cómo extender la plantilla (para quien quiere tocar el código)

**Versión de la plantilla:** 2.0.0 · Nivel: has escrito algo de Python. Si solo quieres **usar** la plantilla, no necesitas este documento.

---

## 1. Mapa del código

```
preproc/
  cli.py                  línea de comandos (python -m preproc)
  config/                 defaults.py (valores por defecto) · loader.py · schema*.py (validación del YAML) · reference.py
  io/                     readers.py (cargar) · writers.py (exportar y verificar) · run_manager.py (carpeta de cada ejecución)
  detection/              tipo de cada columna (numérica, categórica, temporal, identificadora)
  profiling/              diagnóstico (inicial y final), gráficos y sugerencias
  numeric/                conversión, infinitos, atípicos, imputación
  categorical/            etiquetas, categorías raras, nulos (+ quality/duplicates.py)
  temporal/               limpieza de fechas: formato, rango, claves repetidas, periodos faltantes
  validation/             reglas de calidad con Pandera (+ gx_adapter.py opcional)
  reporting/              reporte final antes/después, tablas, gráficos, Markdown y HTML
  core/                   pipeline.py (orden de etapas) · context.py · transform_log.py · data_stages.py · report_sections.py
  utils/                  errores propios y funciones pequeñas
tests/                    una carpeta plana: test_<módulo>_{units,config,pipeline}.py
configs/                  settings.yaml (principal) y ejemplos/
```

### El recorrido de una ejecución

`cli.py` → `core/pipeline.py::run_pipeline` → carga → **etapas** (`STAGES`, en orden fijo) → informes → exportación → resumen.

| Etapa | Interruptor en el YAML | Función |
|---|---|---|
| detección de tipos | `deteccion.activar` | `detection.stage.detect_types_stage` |
| diagnóstico inicial | `reportes.diagnostico_inicial` | `profiling.stage.initial_diagnostics_stage` |
| validación previa | `validacion.activar` | `validation.stage.validation_pre_stage` |
| limpieza (categorías, fechas, duplicados y numéricas) | `limpieza.activar` | `core.data_stages.cleaning_stage` |
| validación final | `validacion.activar` | `validation.stage.validation_final_stage` |
| diagnóstico final | `reportes.diagnostico_final` | `reporting.stage.final_diagnostics_stage` |

Todas las etapas reciben **un solo objeto**, `PipelineContext` (`core/context.py`), con la configuración, los datasets (`df_raw`, `df`, `df_clean`), los roles de columnas, las columnas derivadas, las advertencias y el registro de transformaciones.

---

## 2. Reglas de diseño (no las rompas)

1. **Nada se modifica si no se pide.** Todo lo que cambia datos viene **apagado** en `config/defaults.py`.
2. **`ctx.df_raw` es sagrado.** Trabaja sobre copias. Hay pruebas que comprueban que el original no cambia.
3. **Nunca sobrescribas columnas ni archivos.** Una columna nueva usa un nombre nuevo (`new_column_name`) y, si ya existe, **se detiene con un error claro**.
4. **Valida todo antes de cambiar nada.** Los pasos tienen una función `validate_*` que reúne **todos** los problemas de configuración y los muestra juntos.
5. **Detectar ≠ tratar.** Un diagnóstico mide; una acción solo ocurre si el usuario la escribió.
6. **Privacidad.** Logs y registro de transformaciones guardan **cantidades y parámetros**, nunca valores de filas. Si un informe muestra valores, avisa que no se comparta.
7. **Avisar, no callar.** Si algo se omite o se ignora, queda en `ctx.warnings` (aparece en el log y en `resumen_ejecucion.json`).
8. **Mensajes en español, nombres de código en inglés.** Los errores dicen **qué pasó, dónde y cómo arreglarlo**; si hay un nombre parecido, sugieren "¿Quisiste decir…?" (`utils.helpers.suggest`).
9. **Cada operación se registra** con `ctx.tlog.add(módulo, operación, column=…, params=…, rows_affected=…)`.
10. **Las columnas nuevas se anotan** en `ctx.derived_columns[nueva] = "cómo se creó"` y `ctx.column_roles[nueva] = R.DERIVED`.

---

## 3. Receta A — añadir una estrategia de imputación (ejemplo real: `minimo`)

Esta receta **se probó**: con estos cambios, `precio_unitario: { estrategia: "minimo" }` rellena los vacíos con el mínimo de la columna y lo anota en `numerico_imputacion.csv` como `mínimo = 4.37`.

**1.** `preproc/config/schema_numeric.py` — permite el nombre en el YAML (si no, la validación lo rechaza con "valor no permitido") y di qué claves extra acepta:
```python
IMPUTE_STRATEGIES = ("media", "mediana", "moda", "minimo", "constante", "por_grupo", "knn")
...
_IMPUTE_EXTRA = {
    "media": (), "mediana": (), "moda": (), "minimo": (),
    ...
}
```
**2.** `preproc/numeric/impute.py` — añade la rama dentro de `impute_series` (calcula con los valores válidos y deja escrito el parámetro, nunca valores de filas):
```python
    elif strategy == "minimo":
        if valid.empty:
            raise NumericConfigError(f"La columna '{col}' no tiene ningún valor válido: no se puede calcular el mínimo.")
        value = float(valid.min())
        filled = series.fillna(value)
        info["parametro"] = f"mínimo = {value:.6g}"
```
**3.** `configs/settings.yaml` — menciónala en el comentario de `nulos_numericos.por_columna` (línea "OPCIONES de estrategia"). Luego regenera la referencia: `python -m preproc.config.reference`.

**4.** `tests/test_numeric_units.py` — añade una prueba con un cálculo **hecho a mano** (no uses el mismo código para calcular el valor esperado).

**5.** Documenta la técnica en `docs/05_fase4_guia_principiante.md` (cuándo usarla y cuándo no).

> **Nota:** la plantilla ya no escala ni codifica. Si necesitas una técnica de escalado o de codificación nueva, va en la **plantilla de modelos**, no aquí.

---

## 4. Receta B — añadir una regla de validación

Las reglas viven en `preproc/validation/rules.py`. Cada tipo de regla es una función `_add_<nombre>(b, spec)` que le pasa a un `_Builder` una o varias reglas (`b.new(...)`) con un `pa.Check` de Pandera.

1. **Defaults:** en `config/defaults.py`, dentro de `validacion`, añade la clave con su valor apagado.
2. **Esquema del YAML:** en `config/schema_validation.py`, añade la clave a la lista de claves permitidas y valida sus campos (`_block(...)`). Aquí también se decide si admite `REVIEW` (solo las reglas que señalan **filas**).
3. **La regla:** copia como modelo `_add_infinities` (una regla por columna) o `_add_comparisons` (entre columnas) y regístrala en `build_rules`.
4. **Pruebas:** al menos una prueba donde la regla **se cumple**, una donde **falla** y una donde **no se puede evaluar** (columna ausente o tipo incompatible).
5. **Documentación:** `docs/08_fase7_guia_principiante.md` y el comentario en `settings.yaml`.

---

## 5. Receta C — añadir una etapa nueva al flujo

1. Crea tu módulo (por ejemplo `preproc/mi_modulo/stage.py`) con una función `mi_etapa(ctx: PipelineContext) -> None`.
2. Añádela a `STAGES` en `core/pipeline.py` con su **interruptor** (clave del YAML):
   ```python
   Stage("mi etapa", "mi_bloque.activar", mi_etapa),
   ```
3. Define el bloque en `defaults.py` (apagado) y en `schema.py` (qué claves y tipos acepta).
4. Si cambia datos, hazlo sobre `ctx.df` (una copia), registra con `ctx.tlog.add(...)`, anota columnas derivadas y deja el resultado donde corresponda (`ctx.df_clean`).
5. Si genera tablas de informe, usa `core.report_sections.add_section(ctx, clave, título, tabla, nota)`.
6. Si puede fallar por causas ajenas a los datos (por ejemplo un gráfico), envuélvela como hace `reporting.stage._safe`: una advertencia y el detalle técnico al log, **sin tumbar** la exportación de los datasets.

---

## 6. Pruebas

```powershell
.\.venv\Scripts\python.exe -m pytest -q                  # todas
.\.venv\Scripts\python.exe -m pytest -q tests\test_numeric_units.py   # un archivo
.\.venv\Scripts\python.exe -m pytest -q -k "imputacion"  # por palabra
```
Convenciones:
- `*_units.py`: funciones sueltas, con **valores calculados a mano**.
- `*_config.py`: la validación del YAML (mensajes de error, sugerencias).
- `*_pipeline.py`: ejecuciones completas sobre un mini proyecto temporal (fixture `make_project`).
- `pyproject.toml` convierte `DeprecationWarning` y `FutureWarning` en **errores**: si pandas anuncia que algo desaparecerá, te enteras en las pruebas.
- Una **prueba de "mutación" manual** ayuda a comprobar que tus pruebas sirven: rompe a propósito una línea del código (por ejemplo invierte un signo) y confirma que **alguna prueba falla**. Si ninguna falla, falta una prueba.

---

## 7. Dependencias

`requirements.txt` (núcleo), `requirements-formatos.txt` (Excel y Parquet), `requirements-opcional.txt` (Great Expectations) y `requirements-dev.txt` (pytest). Si añades una biblioteca: ponla en el archivo que corresponde, con versión mínima, y haz que su ausencia produzca un **mensaje claro** (mira `io/readers.py`, que explica qué instalar).

---

## 8. Lo que está fuera de alcance (a propósito)

Modelos y predicción, **transformación para modelos** (escalado y codificación), NLP, imágenes/audio/video y aplicaciones web o gráficas. Eso va en proyectos aparte (por ejemplo, la plantilla de modelos no supervisados) que **consumen** `dataset_limpio`, para no mezclar la limpieza con el modelado.
