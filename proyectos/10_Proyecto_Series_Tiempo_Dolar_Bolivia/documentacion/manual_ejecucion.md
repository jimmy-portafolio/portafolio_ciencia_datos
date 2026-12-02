# Manual de ejecución

**Versión del manual:** 0.2.0 (auditoría y limpieza). Se ampliará con cada versión.

## Ejecutar la auditoría (v0.1.0)

1. **Abra el proyecto:** en RStudio, menú **File > Open Project…** y elija `Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj`.
   *Comprobación:* arriba a la derecha de RStudio debe aparecer el nombre del proyecto.
2. En el panel **Files** (abajo a la derecha) entre a `scripts` → `versiones` y haga clic en **`v0.1.0_auditoria.R`**. Se abre en el editor.
3. Presione el botón **Source** (arriba a la derecha del editor) o la combinación **Ctrl + Shift + S**.
4. Espere unos 10 segundos. En la **Console** irá viendo mensajes `[1/9]`, `[2/9]`… hasta `[9/9]`.

## Qué debe ver al terminar

- En la consola: un bloque **RESUMEN DE LA AUDITORÍA v0.1.0** que dice `Filas: 84.181`, `Periodo: 2024-07-21 a 2026-11-27`, `Hallazgos registrados: 8 (Alta: 3, Media: 3, Informativo: 2)` y una tabla con los 8 hallazgos.
- La línea `El CSV original NO fue modificado (MD5: 67284a311e850c6d13eef7f2bf9b3e65)`.
- En `resultados/tablas/`: 23 archivos `v0.1.0_*.csv`.
- En `resultados/graficos/`: 10 archivos `v0.1.0_*.png`.

Para ver un gráfico: panel **Files** → `resultados` → `graficos` → clic en el PNG.

> Si al terminar ve el mensaje `Warning`, léalo: las advertencias no detienen el script, pero conviene avisar si aparecen.

## Qué hacer si algo falla

| Mensaje | Qué significa | Solución |
|---|---|---|
| `No se encontró la carpeta del proyecto` | RStudio no está dentro del proyecto | Abra el `.Rproj` con File > Open Project… |
| `Faltan paquetes de R: …` | Falta instalar algún paquete | Copie la línea `install.packages(...)` que muestra el mensaje y péguela en la Console |
| `No se encontró el CSV en: …` | El CSV no está en `datos/originales/` | Se abrirá una ventana: seleccione `dolar-blue-bolivia-historico.csv`. O copie el archivo a esa carpeta |
| `El CSV no tiene las columnas esperadas` | El archivo tiene otros encabezados | Revise `COLUMNAS_ORIGINAL_A_ESPANOL` en `configuracion/config.R` |
| `could not find function "%>%"` o error con `\|>` | R anterior a 4.1 | Actualice R |

## Cambiar parámetros

Todo se cambia en **`configuracion/config.R`**, buscando los comentarios `# MODIFICAR AQUÍ`. Por ejemplo, el umbral de salto brusco (`UMBRAL_SALTO_PORC`) o la zona horaria (`ZONA_HORARIA_DATOS`). Guarde el archivo y ejecute de nuevo el script.

## Volver a ejecutar

Puede ejecutar el script las veces que quiera: sobrescribe únicamente sus propias tablas y gráficos `v0.1.0_*`. **No toca** el CSV original ni los resultados de otras versiones.

---

## Ejecutar la limpieza (v0.2.0)

Requiere haber abierto el proyecto (`.Rproj`). **No necesita** ejecutar antes la v0.1.0, pero conviene hacerlo para entender los hallazgos.

1. En el panel **Files** abra `scripts` → `versiones` → **`v0.2.0_limpieza.R`**.
2. Presione **Source** (o **Ctrl + Shift + S**). Tarda unos 10 segundos.
3. En la **Console** verá los pasos `[1/8]` … `[8/8]`.

**Resultado esperado al final:**
- `Filas originales: 84.181 | Filas limpias: 84.181 (ninguna eliminada)`
- `Celdas 0 -> NA: 2 | Registros a revisar (marcados): 294 | Huecos marcados: 449`
- `Serie diaria: 860 días (858 usables, 2 parciales, 16 a revisar)`
- `Pruebas de funcionamiento: 16 de 16 correctas`
- `El CSV original NO fue modificado (MD5: 67284a311e850c6d13eef7f2bf9b3e65).`

**Archivos que genera:** en `datos/procesados/`: `datos_limpios.csv`, `serie_temporal.csv`, `serie_horaria.csv`; en `resultados/tablas/`: 7 archivos `v0.2.0_*.csv`; en `resultados/graficos/`: 4 archivos `v0.2.0_*.png`.

**Errores posibles:**

| Mensaje | Solución |
|---|---|
| `Fallaron N prueba(s): …` | Una prueba interna no se cumplió. Copie el mensaje completo y envíemelo; el script se detiene a propósito antes de dar el resultado por bueno |
| `METODO_AGREGACION debe ser 'media', 'mediana' o 'ultimo'` | Corrija ese valor en `configuracion/config.R` (sección 4) |
| `VENTANA_MEDIANA_MOVIL debe ser impar` | Use un número impar en `config.R` (sección 6) |
| Los demás mensajes | Son los mismos que en la sección de la v0.1.0 |

> Los CSV de `datos/procesados/` **sí se sobrescriben** cada vez que se ejecuta la v0.2.0 (son su resultado). El CSV original nunca se toca.

---

## Ejecutar la exploración (v0.3.0)

**Requisito:** haber ejecutado antes **`v0.2.0_limpieza.R`**, porque la v0.3.0 lee `datos/procesados/serie_temporal.csv`. Si ese archivo no existe, el script se detiene con un mensaje que lo indica.

1. En el panel **Files** abra `scripts` → `versiones` → **`v0.3.0_exploracion.R`**.
2. Presione **Source** (**Ctrl + Shift + S**). Tarda unos 5 a 10 segundos.
3. En la **Console** verá los pasos `[1/9]` … `[9/9]`.

**Resultado esperado al final:**
- `Días analizados: 858 (2024-07-22 a 2026-11-26)`
- `Cambio % diario del paralelo: desv. estándar 1,362 | curtosis en exceso 30,42`
- `Episodios de volatilidad: 3 de alta y 6 de estabilidad (umbrales 0,379 y 2,030)`
- `Pruebas de funcionamiento: 23 de 23 correctas`

**Archivos que genera:** en `resultados/tablas/`: 15 archivos `v0.3.0_*.csv` (13 tablas, más `98_paquetes_y_versiones` y `99_pruebas_de_funcionamiento`); en `resultados/graficos/`: 14 archivos `v0.3.0_*.png`. **No** modifica `serie_temporal.csv` (lo comprueba con una prueba interna).

**Parámetros que puede cambiar** (`configuracion/config.R`, sección 6b): `VENTANA_VOLATILIDAD_DIAS`, `PERCENTIL_VOLATILIDAD_ALTA`, `PERCENTIL_ESTABILIDAD`, `MIN_DIAS_EPISODIO`, `REZAGO_MAX_CORRELACION_CRUZADA`.

**Errores posibles:**

| Mensaje | Solución |
|---|---|
| `No existe 'datos/procesados/serie_temporal.csv'` | Ejecute primero `v0.2.0_limpieza.R` |
| `A serie_temporal.csv le faltan columnas` | Vuelva a ejecutar `v0.2.0_limpieza.R` (el archivo es de una versión anterior) |
| `Fallaron N prueba(s): …` | Copie el mensaje completo y envíemelo; el script se detiene a propósito |
| Aviso `Los días usables no son consecutivos` | Los cambios % se calculan solo entre días consecutivos; revise la limpieza si no lo esperaba |
| Los demás mensajes | Son los mismos que en la sección de la v0.1.0 |

Las interpretaciones de cada gráfico están en `documentacion/informe_exploratorio.md`.

---

## Ejecutar el análisis temporal (v0.4.0)

**Requisitos:**
- Haber ejecutado antes **`v0.2.0_limpieza.R`** (la v0.4.0 lee `datos/procesados/serie_temporal.csv`).
- Instalar los paquetes nuevos **tseries**, **forecast** y **strucchange** (en la Console: `install.packages(c("tseries", "forecast", "strucchange"))`). Si falta alguno, el script lo indica y se detiene.

1. En el panel **Files** abra `scripts` → `versiones` → **`v0.4.0_analisis_temporal.R`**.
2. Presione **Source** (**Ctrl + Shift + S**). Tarda unos 5 a 15 segundos.
3. En la **Console** verá los pasos `[1/9]` … `[9/9]`.

**Resultado esperado al final:**
- `Partición: entrenamiento 601 | validación 128 | prueba 129 (pruebas sobre: entrenamiento)`
- Nivel: `No estacionaria (ADF y KPSS coinciden)`; primera diferencia: `Estacionaria (ADF y KPSS coinciden)`
- `Diferenciaciones sugeridas (KPSS / ADF): 1 / 1`
- `Fuerza estacional semanal (nivel): 0,015 | Quiebres de nivel con menor BIC: 4`
- `Pruebas de funcionamiento: 23 de 23 correctas`

**Archivos que genera:** en `resultados/tablas/`: 15 archivos `v0.4.0_*.csv` (13 tablas, más `98_paquetes_y_versiones` y `99_pruebas_de_funcionamiento`); en `resultados/graficos/`: 11 archivos `v0.4.0_*.png`. **No** modifica ningún dato procesado.

**Parámetros que puede cambiar** (`configuracion/config.R`, sección 6c): `NIVEL_SIGNIFICANCIA`, `BASE_INFERENCIA` (`"entrenamiento"` o `"completa"`), `REZAGO_MAX_ACF`, `REZAGOS_LJUNG_BOX`, `PERIODOS_ESTACIONALES_CANDIDATOS`, `MAX_PUNTOS_QUIEBRE`, `TAMANO_MIN_SEGMENTO_QUIEBRE`. Las porciones de la partición están en la sección de partición (`PORC_ENTRENAMIENTO`, etc.).

**Errores posibles:**

| Mensaje | Solución |
|---|---|
| `No existe 'datos/procesados/serie_temporal.csv'` | Ejecute primero `v0.2.0_limpieza.R` |
| Falta un paquete (`tseries`, `forecast` o `strucchange`) | Instálelo con `install.packages("nombre")` y vuelva a ejecutar |
| `Los días usables no son consecutivos` | La serie tiene huecos; revise la limpieza (v0.2.0). Las pruebas requieren una serie regular |
| `TAMANO_MIN_SEGMENTO_QUIEBRE debe ser una fracción entre 0 y 0.5` | Corrija el valor en la sección 6c de `config.R` |
| `Fallaron N prueba(s): …` | Copie el mensaje completo y envíemelo; el script se detiene a propósito |
| Los demás mensajes | Son los mismos que en la sección de la v0.1.0 |

Las interpretaciones de cada gráfico están en `documentacion/informe_temporal.md`.

---

## Ejecutar el modelado (v0.5.0)

**Requisitos:**
- Haber ejecutado antes **`v0.2.0_limpieza.R`** (la v0.5.0 lee `datos/procesados/serie_temporal.csv`).
- Paquetes **forecast** y **tseries** (los mismos de la v0.4.0; `strucchange` no se usa aquí).
- El archivo **`configuracion/parametros_modelos.R`** (viene en el ZIP).

1. En el panel **Files** abra `scripts` → `versiones` → **`v0.5.0_modelado.R`**.
2. Presione **Source** (**Ctrl + Shift + S**). Tarda unos 5 a 20 segundos (en Windows puede tardar algo más porque estima 64 ARIMA).
3. En la **Console** verá los pasos `[1/9]` … `[9/9]`.

**Resultado esperado al final:**
- `Entrenamiento: 601 días (2024-07-22 a 2026-03-14); validación y prueba NO usadas`
- Lista de los 9 modelos, entre ellos `ARIMA  ARIMA(0,1,2)`, `ARIMA (log)  ARIMA(0,1,1) sobre ln(x)`, `ETS  ETS(M,Ad,N)` y `SARIMA  SARIMA(0,1,2)(1,0,0)[7]`
- `SARIMA frente al ARIMA base: ΔAICc = 2,01 (no mejora)`
- `Pruebas de funcionamiento: 29 de 29 correctas`

> Si su computadora entrega un ARIMA ligeramente distinto (otra versión del paquete `forecast`), no es un error: avíseme y lo comparo.

**Archivos que genera:** en `resultados/tablas/`: 11 archivos `v0.5.0_*.csv` (9 tablas, más `98_paquetes_y_versiones` y `99_pruebas_de_funcionamiento`); en `resultados/graficos/`: 7 archivos `v0.5.0_*.png`; en `resultados/modelos/`: `v0.5.0_modelos_entrenamiento.rds`. **No** modifica ningún dato procesado.

**Parámetros que puede cambiar** (`configuracion/parametros_modelos.R`): `PERIODO_ESTACIONAL`, `VENTANAS_MEDIA_MOVIL`, `D_DIFERENCIAS`, `ORDEN_MAX_P`, `ORDEN_MAX_Q`, `PROBAR_CON_DERIVA`, `ORDEN_ESTACIONAL_MAX`, `AJUSTAR_VARIANTES_LOGARITMO`, `UMBRAL_DELTA_AICC_PARSIMONIA` (con 0 se elige el AICc mínimo puro). La partición y el horizonte siguen en `configuracion/config.R`, sección 5.

**Errores posibles:**

| Mensaje | Solución |
|---|---|
| `No existe 'datos/procesados/serie_temporal.csv'` | Ejecute primero `v0.2.0_limpieza.R` |
| `No existe 'configuracion/parametros_modelos.R'` | Copie el archivo desde el ZIP a la carpeta `configuracion` |
| Falta un paquete (`forecast` o `tseries`) | Instálelo con `install.packages("nombre")` y vuelva a ejecutar |
| `Los días usables no son consecutivos` | La serie tiene huecos; revise la limpieza (v0.2.0) |
| `Fallaron N prueba(s): …` | Copie el mensaje completo y envíemelo; el script se detiene a propósito |
| Avisos amarillos de `forecast` o `Arima` | Normales en la estimación; el script los silencia. Si aparecen, no impiden el resultado |

Las interpretaciones de cada gráfico están en `documentacion/informe_modelado.md`.

---

## Ejecutar la evaluación (v0.6.0)

**Requisitos:**
- Haber ejecutado antes **`v0.2.0_limpieza.R`** y **`v0.5.0_modelado.R`** (la v0.6.0 carga `resultados/modelos/v0.5.0_modelos_entrenamiento.rds` que genera la v0.5.0).
- Paquetes **forecast** y **tseries** (ya instalados para las versiones anteriores).
- El archivo **`configuracion/parametros_modelos.R`** (viene en el ZIP).

1. En el panel **Files** abra `scripts` → `versiones` → **`v0.6.0_evaluacion.R`**.
2. Presione **Source** (**Ctrl + Shift + S**). Tarda unos 10 a 30 segundos.
3. En la **Console** verá los pasos `[1/10]` … `[10/10]`.

**Resultado esperado al final** (valores de referencia con R 4.3.3):
- `Validación (128 días) y prueba (129 días), origen móvil, horizontes clave: 1, 7, 14, 30`
- Lista de puntajes: ARIMA 0,981 (`<- mejor`), SARIMA 0,981, ETS (log) 0,982, ETS 0,982, ARIMA (log) 0,982, Naive 1,000, Media móvil 7 d 1,264, Naive estacional (7) 1,331, Media móvil 30 d 1,797
- `Mejora respaldada estadísticamente: no | modelo recomendado: Naive`
- `En la prueba, el mejor puntaje fue de: SARIMA (0,970)`
- `Pruebas de funcionamiento: 29 de 29 correctas`

> Si su computadora da puntajes con diferencias en el tercer decimal (otra versión de `forecast`), no es un error; avíseme y lo comparo. Lo importante es que las pruebas terminen en 29 de 29.

**Archivos que genera:** en `resultados/tablas/`: 12 archivos `v0.6.0_*.csv` (10 tablas, más `98_paquetes_y_versiones` y `99_pruebas_de_funcionamiento`); en `resultados/graficos/`: 7 archivos `v0.6.0_*.png`. **No** modifica datos ni modelos (lo comprueba con MD5).

**Parámetros que puede cambiar** (`configuracion/parametros_modelos.R`, sección v0.6.0): `HORIZONTES_EVALUACION` (horizontes que deciden la selección; deben ser ≤ `HORIZONTE_PRONOSTICO`) y `UMBRAL_HORIZONTES_SIGNIFICATIVOS`. **No cambie la regla después de ver resultados**; si lo hace, regístrelo en la bitácora.

**Errores posibles:**

| Mensaje | Solución |
|---|---|
| `No existe 'resultados/modelos/v0.5.0_modelos_entrenamiento.rds'` | Ejecute primero `v0.5.0_modelado.R` |
| `Los modelos guardados por la v0.5.0 no corresponden a la partición actual` | Cambió la partición o los datos; vuelva a ejecutar `v0.5.0_modelado.R` |
| `HORIZONTES_EVALUACION no puede superar HORIZONTE_PRONOSTICO` | Corrija el valor en `parametros_modelos.R` |
| `No se pudo reajustar un ARIMA…` | Envíeme el mensaje completo |
| `Fallaron N prueba(s): …` | Copie el mensaje completo y envíemelo; el script se detiene a propósito |

Las interpretaciones de cada gráfico están en `documentacion/informe_evaluacion.md`.

---

## Ejecutar el pronóstico (v0.7.0)

**Requisitos:**
- Haber ejecutado antes **`v0.2.0_limpieza.R`**, **`v0.5.0_modelado.R`** y **`v0.6.0_evaluacion.R`** (la v0.7.0 lee el `.rds` de la v0.5.0 y las tablas `v0.6.0_05`, `_06`, `_08` y `_09`).
- Paquetes **forecast** y **tseries** (ya instalados).
- El archivo **`configuracion/parametros_modelos.R`** (viene en el ZIP).

1. En el panel **Files** abra `scripts` → `versiones` → **`v0.7.0_pronostico.R`**.
2. Presione **Source** (**Ctrl + Shift + S**). Tarda unos 10 a 30 segundos.
3. En la **Console** verá los pasos `[1/7]` … `[7/7]`.

**Resultado esperado al final** (valores de referencia con R 4.3.3):
- `Último dato: 26/11/2026 = 12,040 Bs por USD`
- `Modelo principal: Naive | alternativa: ARIMA`
- Líneas "A 1, 7, 14 y 30 días" con el pronóstico y su intervalo; por ejemplo, a 30 días (26/12/2026): `Naive 12,040 [10,29; 13,79]` y `ARIMA 12,036 [9,88; 14,19]`
- `Pruebas de funcionamiento: 30 de 30 correctas`

**Archivos que genera:** en `resultados/pronosticos/`: 3 archivos `v0.7.0_pronostico_*.csv` (principal, alternativa y todos los modelos); en `resultados/tablas/`: 6 archivos `v0.7.0_*.csv` (4 tablas, más `98` y `99`); en `resultados/graficos/`: 5 archivos `v0.7.0_*.png`. **No** modifica datos ni modelos (lo comprueba con MD5).

**Parámetros que puede cambiar:** `HORIZONTE_PRONOSTICO` y `NIVEL_CONFIANZA` (`config.R`, sección 5) y `MODELO_PRINCIPAL` (`parametros_modelos.R`; con `"automatico"` se usa el recomendado por la v0.6.0). Si cambia `HORIZONTE_PRONOSTICO` o `NIVEL_CONFIANZA`, vuelva a ejecutar antes la v0.6.0, porque la cobertura que se muestra sale de ella. Si fuerza otro modelo con `MODELO_PRINCIPAL`, anótelo en la bitácora como decisión manual.

**Errores posibles:**

| Mensaje | Solución |
|---|---|
| `No existe 'resultados/modelos/v0.5.0_modelos_entrenamiento.rds'` | Ejecute primero `v0.5.0_modelado.R` |
| `Faltan tablas de la evaluación (v0.6.0)` | Ejecute primero `v0.6.0_evaluacion.R` |
| `Los modelos de la v0.5.0 no corresponden a la partición actual` | Cambió la partición o los datos; vuelva a ejecutar `v0.5.0_modelado.R` y `v0.6.0_evaluacion.R` |
| `MODELO_PRINCIPAL debe ser "automatico" o el identificador…` | Corrija el valor en `parametros_modelos.R` |
| `No se pudo reajustar un ARIMA…` | Envíeme el mensaje completo |
| `Fallaron N prueba(s): …` | Copie el mensaje completo y envíemelo; el script se detiene a propósito |

Las interpretaciones de cada gráfico están en `documentacion/informe_pronostico.md`.

---

## Abrir el tablero (v0.8.0)

**Requisitos:**
- Paquetes **shiny**, **bslib**, **plotly** y **DT** instalados (ver `manual_instalacion.md`, sección 5b).
- Haber ejecutado antes **v0.2.0, v0.3.0, v0.4.0, v0.5.0, v0.6.0 y v0.7.0** (el tablero lee sus resultados).

1. En el panel **Files** abra `scripts` → `versiones` → **`v0.8.0_dashboard.R`**.
2. Presione **Source** (**Ctrl + Shift + S**). Las pruebas tardan unos 10 segundos y luego se abre el navegador con el tablero.
3. Para cerrarlo, botón rojo **Stop** de la Console.

**Resultado esperado en la Console** (valores de referencia con R 4.3.3):
- `Serie: 858 días (22/07/2024 a 26/11/2026) | pronóstico: 30 días | principal: Naive | alternativa: ARIMA`
- `Pruebas de funcionamiento: 28 de 28 correctas`
- `Último dato: 26/11/2026 = 12,040 Bs por USD | principal: Naive | alternativa: ARIMA`
- `Abriendo el tablero…` y una dirección `http://127.0.0.1:XXXX`

**Archivos que genera:** en `resultados/tablas/`: `v0.8.0_01_inventario_tablero.csv`, `v0.8.0_98_paquetes_y_versiones.csv` y `v0.8.0_99_pruebas_de_funcionamiento.csv`. **No** modifica ningún otro archivo.

**Errores posibles:**

| Mensaje | Solución |
|---|---|
| `Faltan paquetes: …` | `install.packages(c("shiny", "bslib", "plotly", "DT"))` |
| `Faltan archivos de etapas anteriores: …` | Ejecute los scripts que indica el mensaje, en orden |
| `Fallaron N prueba(s): …` | Copie el mensaje completo y envíemelo; el tablero no se abre a propósito |
| `Address already in use` | Cierre el tablero anterior o use otro puerto: `Sys.setenv(DASHBOARD_PUERTO = "7392")` |

La descripción de cada pestaña y cómo leerla está en `documentacion/guia_dashboard.md`.

---

## Cerrar el proyecto: informes y pruebas finales (v1.0.0)

**Requisitos:**
- Paquetes **rmarkdown** y **knitr** instalados (ver `manual_instalacion.md`, sección 5c). Pandoc viene con RStudio.
- Haber ejecutado antes **v0.2.0 a v0.8.0** (o activar `FINAL_EJECUTAR_PIPELINE <- TRUE` en `config.R`, sección 9b, para que este script los ejecute por usted).

1. En el panel **Files** abra `scripts` → `versiones` → **`v1.0.0_proyecto_final.R`**.
2. Presione **Source** (**Ctrl + Shift + S**). Tarda unos 5 segundos (alrededor de 1 minuto si reproduce todo el pipeline).
3. Al terminar se abre el informe final en el navegador (si `FINAL_ABRIR_INFORMES` es `TRUE`).

**Resultado esperado en la Console** (valores de referencia con R 4.3.3):
- `[1/5] Reproducción del pipeline` (omitida o con las 8 versiones reproducidas)
- `[informe] informe_exploratorio.html` y `[informe] informe_final.html` (unos 4 MB cada uno)
- `Pruebas de funcionamiento: 30 de 30 correctas`
- `Proyecto completo: 9 versiones, 53 registros en la bitácora, 198 archivos inventariados.`
- `Último dato: 26/11/2026 = 12,040 Bs por USD | pronóstico a 30 días: 12,040 [10,29; 13,79]`

**Archivos que genera:** `informes/informe_exploratorio.html`, `informes/informe_final.html` y 5 archivos `v1.0.0_*.csv` en `resultados/tablas/`. Con `FINAL_EJECUTAR_PIPELINE = TRUE` también vuelve a escribir los resultados de v0.1.0 a v0.8.0 (que deben salir idénticos; lo comprueba con MD5). **Aviso (B053):** con R 4.6 y ggplot2 4.x, v0.3.0 se detiene en el gráfico 10; mientras se corrige, deje `FINAL_EJECUTAR_PIPELINE <- FALSE` (valor por defecto).

**También puede generar un informe con el botón Knit:** abra `informes/informe_final.Rmd` o `informes/informe_exploratorio.Rmd` en RStudio y presione **Knit**. Antes establezca la carpeta de trabajo del proyecto (abrir el `.Rproj` lo hace) y, si RStudio lo pide, elija *Knit Directory > Project Directory*.

**Parámetros que puede cambiar** (`config.R`, sección 9b): `FINAL_EJECUTAR_PIPELINE`, `FINAL_RENDERIZAR_INFORMES` y `FINAL_ABRIR_INFORMES`.

**Errores posibles:**

| Mensaje | Solución |
|---|---|
| `Faltan paquetes: …` | `install.packages(c("rmarkdown", "knitr"))` |
| `No se encontró Pandoc…` | Ejecute desde RStudio (incluye Pandoc) o instale Pandoc |
| `Falta la tabla '…'` / `Falta el gráfico '…'` | Ejecute antes la versión indicada, o use `FINAL_EJECUTAR_PIPELINE <- TRUE` |
| `Falló v0.X.0_….R al reproducir el pipeline` | Revise las últimas líneas que muestra el mensaje y envíemelas |
| `Fallaron N prueba(s): …` | Copie el mensaje completo y envíemelo; el script se detiene a propósito |
