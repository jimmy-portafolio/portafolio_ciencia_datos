# Historial de versiones

Cada fase del proyecto se entregó como una versión. Formato: qué se añadió y qué cambió para quien usa la plantilla.

## 2.1.1 — Revisión a fondo (errores encontrados con datos extremos)
**README reescrito:** ahora es corto y práctico (instalación, cómo ejecutar, opciones de ejecución, cómo es la salida y cómo usar un dataset nuevo). El detalle que ya no está en el README sigue en `docs\`.

Se probó la plantilla con más de 200 datasets aleatorios (1 a 400 filas, todo nulo, constantes, infinitos, texto con coma decimal, Unicode, Excel, Parquet, `latin-1`, BOM, rutas de Windows) y con 300 mil filas, comparando los resultados contra un cálculo independiente. Se encontraron y corrigieron estos errores:
- **Códigos con ceros a la izquierda se destruían en silencio** (`007` → `7`, también en `dataset_sin_cambios`). Ahora el CSV se protege solo: esas columnas (y las de 16 dígitos o más, que un decimal redondearía) se leen como texto y la plantilla lo avisa. Nuevo `dataset.proteger_codigos` (por defecto `true`; `false` para desactivar).
- **Una columna numérica con estrategia de imputación pero sin nulos se reescribía de entero a decimal** (`1` → `1.0`). Ahora queda exactamente igual.
- **Categorías "duplicadas invisibles":** `José` con la tilde como letra aparte (típico de Mac o Excel) y `José` normal contaban como dos categorías; también los caracteres de ancho cero. El paso `espacios` ahora los unifica (y el diagnóstico las cuenta como una).
- **Columna categórica 100 % vacía:** el diagnóstico inicial caía con `KeyError`. La tabla de frecuencias conserva sus columnas aunque no haya filas.
- **Tabla de diagnóstico numérico sin columnas** cuando ninguna numérica tenía datos (rompía la página Calidad del dashboard). Ahora siempre tiene las mismas 20 columnas.
- **Dashboard con infinitos en el original** (división entre cero): Resumen y Numéricas se caían con `autodetected range of [-inf, inf] is not finite`. Los infinitos no se dibujan y la página avisa cuántos había.
- **Exportar con `cp1252`/`latin-1` datos con emoji u otros caracteres** daba "Error inesperado" y dejaba el archivo a medias. Ahora es un error claro (con la solución: `utf-8-sig`) y no queda ningún archivo parcial.
- **Mensaje de validación equivocado:** si una regla ERROR fallaba antes de limpiar, el aviso mandaba a `validacion_resultados.csv` (que no existe en ese caso); ahora nombra `validacion_previa.csv`.
- **KNN con 100 mil filas o más** avisa antes de empezar que puede tardar varios minutos (es cuadrático); el resto de la limpieza con 300 mil filas tarda unos 25 segundos.
- Pruebas nuevas: 15 (841 en total). Se comprobó además que el dashboard carga sus 12 páginas sin errores sobre 224 ejecuciones distintas.

## 2.1.0 — Dashboard interactivo y 3 correcciones de reportes
**Nuevo: `python -m preproc.dashboard`.** Panel web local (Streamlit + Plotly, claro y oscuro) con **12 páginas**: Resumen (indicadores, hallazgos automáticos en lenguaje simple, puntaje de calidad), Antes vs después (cascada de filas), Calidad de datos, Numéricas, Categóricas, Temporal, Relaciones (correlación, V de Cramér, η², dispersión), Explorador de datos (filtros y descargas), Marcas de limpieza (con descarga de una copia sin las filas marcadas), Validación, Trazabilidad (opciones distintas de la base, informes, PNG, .zip) e Historial (comparar ejecuciones y configuraciones).
- **Se adapta a cualquier dataset:** ningún nombre de columna está escrito en el código; todo sale de los resultados de la ejecución. Si falta algo (por ejemplo `dataset_limpio` o el reporte final), la página lo dice e indica qué línea cambiar.
- **Solo lee** la carpeta de salidas: no modifica ningún archivo (hay una prueba que lo comprueba). El servidor escucha solo en `localhost`.
- Colores validados para daltonismo y contraste en modo claro y oscuro (gris = antes, azul = después); estados siempre con ícono o texto.
- Nuevo bloque `dashboard:` en `settings.yaml` (sección 11): `titulo`, `puerto`, `max_filas_graficos`, `max_filas_tabla`, `top_categorias`, `correlacion_metodo`. Nuevo `requirements-dashboard.txt` (streamlit ≥ 1.52, plotly ≥ 6). Comandos: `--check`, `--ejecucion`, `--salidas`, `--puerto`, `--sin-navegador`.
- Nueva guía `docs/16_dashboard_guia_principiante.md`, README paso 3.6, glosario, solución de problemas y lista de comprobación (sección I).
**Correcciones de reportes** (descubiertas al probar el dashboard con una encuesta real; no cambian `dataset_limpio` ni `marcas_de_limpieza`):
- Los diagnósticos ya **no cuentan las marcas 0/1 como variables numéricas** (antes, p. ej. `q050__era_nulo` salía con "5.3 % de atípicos").
- El diagnóstico final ya **no cuenta como distintas filas que solo se diferencian por las marcas**: la "fila completa" repetida del diagnóstico final coincide con la del comparativo.
- `comparacion_resumen.csv` ya **no suma las marcas a "Columnas" ni a los indicadores de celdas**: el ejemplo principal pasa de "Columnas 14 → 25" a "14 → 14". (`resumen_ejecucion.json` sigue sumándolas: 14 → 24.)
- Pruebas nuevas: 44 (datos, páginas, gráficos en claro y oscuro, lanzador).

## 2.0.0 — Solo limpieza (cambio de arquitectura)
**Cambio que rompe configuraciones antiguas:** la plantilla ya NO transforma. Entrega UN dataset limpio en su escala y categorías originales; la codificación de categóricas y el escalado los hace la plantilla de modelos, en memoria, según lo que necesite cada algoritmo (K-Means, PCA, DBSCAN, K-Prototypes…). Así el dataset limpio se reutiliza en otras plantillas y se cruza con los clústeres usando valores reales.
- **Se elimina el bloque `transformacion` completo** de `settings.yaml`: escalado (Standard, MinMax, Robust), logaritmo, codificación (One-Hot, ordinal, frecuencia, binary) y todo lo temporal derivado (componentes, cíclicas, rezagos, ventanas móviles, remuestreo). Si un YAML antiguo lo conserva, la plantilla se detiene con un mensaje que explica qué borrar.
- Se elimina `dataset_transformado` (de `exportacion.generar` y de las salidas) y la opción `transformado` de `validacion.aplicar_a`. El resultado para llevar al modelo es `datos\dataset_limpio.csv`.
- La acción de atípicos `transformar` (crear `<col>__log1p`) también se elimina; siguen `conservar`, `marcar`, `limitar`, `a_nulo` y `eliminar`.
- `limpieza.fechas` pasa a ser la única parte de fechas: formato explícito, rango, zona horaria, claves repetidas y periodos faltantes (`agrupar_por` ahora vive en `limpieza.fechas`).
- **`configs\settings.yaml` reescrito:** cada línea lleva encima "QUÉ ES" y "OPCIONES" (los valores que puedes escribir), pensado para leerse sin conocimientos previos.
- Archivos de ejemplo (`configs\ejemplos\*.yaml`) y `plantilla_inicio.yaml` actualizados; el ejemplo temporal ya no remuestrea (conserva sus 989 filas).
- **`dataset_limpio` ya NO trae columnas nuevas:** las marcas 0/1 de la limpieza (`es_duplicado`, `<col>__era_nulo`, `__no_convertible`, `__atipico`, `__invalida`, `__fuera_de_rango`, `es_clave_temporal_repetida`, `requiere_revision`) se guardan aparte en `datos\marcas_de_limpieza.csv` (con `fila_original` y tus identificadores). Nueva opción `exportacion.marcas_de_limpieza`: `"archivo_aparte"` (por defecto) | `"dentro_del_dataset"` (comportamiento anterior) | `"no_guardar"`. Las marcas no son una transformación de tus datos: solo avisan qué se tocó o es dudoso. Los reportes siguen contándolas.
- **README reorganizado en pasos separados:** 2.4 crear el entorno virtual · 2.5 **activarlo** (PowerShell, solución al bloqueo de scripts, cmd, desactivar) · 2.6 instalar bibliotecas · 2.7 verificar · 3 ejecutar. Los comandos del README ahora son cortos (`python -m preproc`) con el entorno activado; `.\.venv\Scripts\python.exe` queda como plan B.
- La bitácora `registro_transformaciones` conserva su nombre: es el registro de las operaciones de limpieza.
- Cómo actualizar un YAML de 1.x: borra el bloque `transformacion:`, quita `dataset_transformado` de `exportacion.generar` y cambia `aplicar_a: "transformado"` por `"limpio"`.

## 1.0.1 — Endurecimiento para Windows
- **Rutas de Windows en el YAML:** una ruta como `"C:\datos\nuevo.csv"` (barras invertidas entre comillas dobles) se leía mal sin avisar (`\n` = salto de línea, `\t` = tabulación) o daba un error de YAML poco claro. Ahora la plantilla lo detecta y explica cómo escribirla (`"C:/datos/nuevo.csv"` o comillas simples).
- README: instalación y ejecución reescritas para Windows (carpeta corta, carpeta doble al extraer el zip, OneDrive, `py` y Microsoft Store, instalación con Python 3.13 si 3.14 falla, comprobación de la instalación y lista corta de comprobación de 5 minutos).
- `docs/12` y `docs/15` ampliados con estos casos.
- 11 pruebas nuevas para las rutas de Windows (935 pruebas en total).
- Comprobado por simulación: ningún archivo de la plantilla se abre sin codificación explícita (importante en Windows) y los nombres de archivos de gráficos se limpian de caracteres no permitidos.

## 1.0.0 — Fase 9 · Documentación final y empaquetado
- Nueva documentación: índice (`docs/00_indice.md`), usar tus propios datos (10), cómo extender (11), solución de problemas (12), glosario (13), **referencia completa de configuración generada automáticamente** (14) y lista de comprobación en Windows (15).
- `python -m preproc.config.reference` regenera la referencia a partir de `defaults.py` y de los comentarios de `settings.yaml`; una prueba falla si la documentación queda desactualizada.
- `settings.yaml`: todas las claves tienen ahora comentario; `minimo_filas` y `sin_infinitos` pasan a escribirse en varias líneas; se añaden `exportacion.generar.reporte_categorico` y `reporte_temporal` al archivo principal.
- README reorganizado (inicio rápido, tabla de resultados, mapa de documentación) y con datos corregidos.
- Pruebas que protegen la documentación: enlaces entre documentos, comandos y archivos mencionados, versión coherente y claves documentadas.
- Nueva `configs\plantilla_inicio.yaml`: configuración mínima (todo lo que modifica datos apagado) para empezar con tus propios datos; evita el error de copiar el ejemplo completo.
- Sin cambios en el comportamiento de los datos respecto de 0.8.0 (924 pruebas pasan).

## 0.8.0 — Fase 8 · Diagnóstico final y reporte final
- Diagnóstico final (mismo análisis que el inicial, sobre el dataset final).
- `reporte_final.md`: tablas de cambio antes/después (resumen, columnas, numéricas, categóricas, temporales, duplicados), operaciones aplicadas y gráficos superpuestos (gris = antes, azul = después).
- `reporte_final.html` opcional (un solo archivo con gráficos incrustados).
- Si un informe falla, el proceso sigue y los datasets se exportan igual.

## 0.7.0 — Fase 7 · Validación de calidad
- Reglas con Pandera y severidades ERROR / WARNING / REVIEW; validación previa y final; filas para revisión; adaptador opcional de Great Expectations.

## 0.6.0 — Fase 6 · Módulo temporal
- Fechas con formato explícito, rango y zona horaria; claves repetidas; periodos faltantes; componentes; cíclicas; remuestreo; rezagos y ventanas móviles por grupo y sin fuga de datos.

## 0.5.0 — Fase 5 · Módulo categórico
- Limpieza de etiquetas, equivalencias, categorías raras, nulos categóricos, duplicados y codificación (One-Hot, ordinal, frecuencia, binary). Sin Target Encoding.

## 0.4.0 — Fase 4 · Módulo numérico
- Conversión de texto a número, infinitos, atípicos (IQR, Z-score, reglas de negocio, winsorización), imputación (media, mediana, moda, constante, por grupo, KNN), logaritmo y escalado.
- `dataset_limpio` y `dataset_transformado` se exportan; `dataset_sin_cambios` es siempre el original.

## 0.3.0 — Fase 3 · Detección de tipos y diagnóstico inicial
- Detección automática (manda lo que escribes a mano), diagnóstico inicial con sugerencias y gráficos.

## 0.2.0 — Fase 2 · Cimientos
- Configuración validada, carga CSV/Excel/Parquet, carpeta nueva por ejecución, log, registro de transformaciones y exportación con verificación de relectura.

## 0.1.0 — Fase 1 · Investigación y arquitectura
- Documentos de investigación y de arquitectura; sin código.
