# Informe de auditoría del dataset — Versión 0.1.0

**Proyecto:** Análisis, modelado y pronóstico de series de tiempo del dólar oficial y paralelo en Bolivia
**Archivo auditado:** `datos/originales/dolar-blue-bolivia-historico.csv` (MD5 `67284a311e850c6d13eef7f2bf9b3e65`)
**Fecha de la auditoría:** 27/11/2026 · **Script:** `scripts/versiones/v0.1.0_auditoria.R`
**Estado de los datos:** original intacto. Esta etapa **no** elimina, corrige ni rellena nada.

> Todas las cifras de este informe provienen de la ejecución del script en R y se pueden regenerar. Las tablas están en `resultados/tablas/v0.1.0_*.csv` y los gráficos en `resultados/graficos/v0.1.0_*.png`.

---

## 1. Resumen en lenguaje sencillo

El archivo está **bien armado** (sin celdas vacías, sin filas repetidas, fechas ordenadas y válidas) y cubre **860 días seguidos sin que falte ninguno**. Eso es una base excelente para series de tiempo.

Pero tiene **cuatro particularidades que cambian la forma de analizarlo**. Ninguna es un "error de formato"; son cosas que ocurren *dentro* de los datos y que un modelo, si no las conoce, interpretaría mal:

1. **El dólar oficial no se movió durante casi 2 años** (6,86 compra / 6,96 venta) y recién el 27/06/2026 empieza a cambiar. Después de esa fecha, compra y venta son idénticas.
2. **En el dólar paralelo, "compra" y "venta" se invierten de forma permanente el 29/04/2026**: antes la compra era mayor que la venta (99 % de los registros); después, la compra es menor (99,98 %).
3. **La frecuencia no es perfectamente regular.** Lo normal es un registro cada 15 minutos, pero hay un periodo con el doble de registros (mayo 2025) y otro con la mitad (abril 2026).
4. **Hay un registro con cotización paralela igual a cero** (02/06/2026), que no es una cotización posible.

Además hay saltos bruscos y divergencias entre compra y venta, concentrados en pocos momentos (julio–agosto 2024, abril–mayo 2025, julio 2025, diciembre 2025).

---

## 2. Resultado de los 18 controles solicitados

| # | Control | Resultado |
|---|---|---|
| 1 | Número de filas | 84.181 |
| 2 | Número de columnas | 5 |
| 3 | Variables | `datetime`, `official_buy`, `official_sell`, `blue_buy`, `blue_sell` (renombradas en español: ver `diccionario_datos.md`) |
| 4 | Tipos de datos | En el CSV todo es texto. En R: 1 fecha-hora + 4 numéricas. Todas se convirtieron sin errores |
| 5 | Valores faltantes | 0 |
| 6 | Registros duplicados | 0 filas completas duplicadas |
| 7 | Fechas duplicadas | 0 |
| 8 | Fechas incorrectas | 0 (sin fechas ilegibles, fuera de rango ni retrocesos en el orden) |
| 9 | Valores iguales a cero | 1 registro (fila 67109 del CSV): `paralelo_compra` y `paralelo_venta` = 0 |
| 10 | Valores negativos | 0 |
| 11 | Valores extremos | Oficial 6,86–12,64 · Paralelo compra 8,90–19,25 · Paralelo venta 8,84–18,90 (sin contar el cero) |
| 12 | Valores atípicos | Regla global IQR: 5.378 (compra) y 5.394 (venta) en el paralelo; 254 atípicos *locales* (≥ 3 % de la mediana móvil). Ver nota abajo |
| 13 | Intervalos entre observaciones | Mediana 15,0 min · percentil 99: 16,1 min · máximo 251,7 min |
| 14 | Frecuencia real | 15 min (92,25 % de los intervalos dentro de 15 ± 1 min) |
| 15 | Periodos sin registros | 0 días calendario sin datos · 449 huecos de ≥ 30 min (383 en abril 2026) |
| 16 | Cambios bruscos | 53 saltos ≥ 5 % (45 en el paralelo, 8 en el oficial) |
| 17 | Inconsistencias entre variables | Inversión compra/venta del paralelo; oficial con compra = venta; cero simultáneo; 164 divergencias ≥ 0,5 Bs |
| 18 | Distribución de cada variable | Asimetría positiva (1,07 a 1,81): más valores bajos con cola hacia valores altos. Ver `v0.1.0_04_estadisticos_descriptivos.csv` |

**Nota sobre los atípicos (ítem 12).** La regla global "1,5 × IQR" marca como atípico todo lo que se aleja del 50 % central *de toda la serie*. En una serie que sube y baja por meses, eso marca periodos enteros de valores altos (por ejemplo, mayo 2025), que **no son errores**. En el oficial la regla pierde sentido (el IQR es 0 porque casi todo es un valor fijo). Por eso se añadió la comparación *local* (contra la mediana de los registros vecinos), que apunta a valores aislados. Ninguna de las dos reglas elimina datos: solo marcan candidatos a revisar.

---

## 3. Hallazgos y qué significan

### H03 — Un registro en cero (severidad alta)
El 02/06/2026 a las 08:42:39 las dos cotizaciones paralelas valen 0, mientras que 15 minutos antes valían ≈ 9,89/9,94 y 15 minutos después, lo mismo. **Un cero no es una cotización: es un error o un dato ausente escrito como cero.** Si se dejara así, haría caer artificialmente la serie un 100 % por un instante y arruinaría promedios y pronósticos. *Propuesta:* convertirlo a dato ausente (NA) en la limpieza, sin borrar la fila del original. (Gráfico 09.)

### H04 — "Compra" y "venta" del paralelo se invierten el 29/04/2026 (severidad alta)
Hasta el 29/04/2026 16:40:50 el último registro es compra 10,30 / venta 10,26 (compra > venta). El siguiente registro, 251,7 minutos después (el hueco más largo de todo el archivo), es compra 10,26 / venta 10,29. Desde ahí, compra < venta en el 99,98 % de los registros (20.274 de 20.279 registros válidos).

- **Hecho comprobado:** el orden cambió en un instante, de forma permanente, justo al terminar el periodo de registros irregulares de abril 2026.
- **No sabemos por qué.** Puede ser un cambio de fuente o un cambio en lo que significan las columnas. No se debe adivinar: la causa solo se confirma con la fuente del dataset.
- **Consecuencia práctica:** si se modelara `paralelo_compra` tal cual, el modelo vería un cambio de comportamiento que quizá no es del mercado. El **punto medio** `(compra + venta) / 2` casi no se ve afectado (la diferencia es de centavos). (Gráfico 05.)

### H05 — El dólar oficial es constante hasta el 27/06/2026 (severidad alta)
Durante 69.467 registros (21/07/2024 – 27/06/2026) el oficial vale exactamente 6,86 / 6,96. Luego salta a 9,73 (+39,8 %) y sigue cambiando con frecuencia (97 cambios en ≈ 5 meses). En los 14.714 registros posteriores, **compra y venta son iguales el 100 % del tiempo**, y la brecha entre paralelo y oficial pasa de +31 % … +135 % (según el mes) a un rango de −0,9 % … +1,9 % entre julio y noviembre de 2026. (Gráficos 01 y 10.)

- Una serie que no cambia **no se puede modelar** con pruebas como ADF/KPSS ni con ARIMA: no hay variación que explicar.
- El oficial solo es modelable **desde el 27/06/2026** (≈ 154 días), una muestra corta. Hay que usarlo con cautela y decirlo claramente.
- No se atribuye esta ruptura a ninguna causa económica o política: el archivo no lo documenta.

### H06 — Frecuencia no perfectamente regular (severidad media)
- Lo habitual es 1 registro cada 15 min (96 por día).
- **05/05/2025 – 01/06/2025:** ≈ 189 registros por día. Hay *pares* de registros casi simultáneos (separados ≈ 1,7 min) con valores a veces distintos, como si se capturara dos veces cada ciclo. (Gráfico 03.)
- **08/04/2026 – 29/04/2026:** ≈ 61 registros por día, con cadencia de 30 min y huecos de 90 min. (Gráficos 03 y 04.)
- Desde junio 2026 la mediana del intervalo sube ligeramente (15,06 → 15,20 min) y en octubre baja (14,73): son variaciones pequeñas.

*Consecuencia:* un modelo intradía necesitaría una frecuencia fija (por ejemplo, "96 por día"), y eso **no se cumple**. Agregar por hora o por día neutraliza el problema sin inventar datos.

### H07 — Cobertura diaria completa (informativo)
Entre el 21/07/2024 y el 27/11/2026 hay 860 días calendario y **ninguno** sin registros. El primer día (27 registros) y el último (80) son parciales.

### H08 — Saltos bruscos y divergencias (severidad media)
- 45 saltos ≥ 5 % en el paralelo; 12 son aislados y reversibles (candidatos a error de registro), por ejemplo el **24/04/2025** (compra pasa de 14,47 a 18,30 mientras la venta se queda en ≈ 13,8) y el **15/05/2025**.
- Otros se mueven en **ambas** columnas a la vez (por ejemplo el **17/12/2025**, 9,70 → 11,00): esto es más compatible con una variación real del mercado, aunque no se puede asegurar sin una fuente externa.
- Las 164 divergencias |venta − compra| ≥ 0,5 Bs se concentran en julio 2024 (67), mayo 2025 (35) y agosto 2024 (28). (Gráfico 06.)
- **Criterio para la limpieza:** un valor es sospechoso de error si *una sola* columna se mueve y luego vuelve; es plausible variación de mercado si *ambas* se mueven. Aun así, ningún valor se eliminará de forma automática.

### H02 — Metadatos no documentados (severidad media)
El CSV no dice: la **zona horaria** de `datetime`, la **unidad** (se asume Bs por USD porque 6,86/6,96 coincide con el tipo de cambio oficial histórico de Bolivia) ni el significado exacto de "compra" y "venta" (¿desde la óptica de quién?). La última fecha-hora del archivo (27/11/2026 19:56:22) es coherente con UTC, pero es solo una pista. Se trabaja con `UTC` como supuesto explícito (modificable en `config.R`).

### H01 — Estructura (informativo)
Sin celdas vacías, sin valores no numéricos, sin filas ni fechas duplicadas, orden cronológico correcto. Hay 41.146 registros idénticos al anterior en las 4 cotizaciones: es normal en mercados donde el precio no cambia en 15 minutos y **no** es un error.

---

## 4. Cómo leer cada gráfico

| Gráfico | Qué muestra | Lectura sencilla |
|---|---|---|
| 01 Serie de las 4 variables | Evolución completa | El paralelo sube hasta un máximo en mayo de 2025, baja hasta inicios de 2026 y se estabiliza cerca de 12. El oficial es una línea plana hasta junio de 2026 y luego sube hasta casi igualar al paralelo |
| 02 Intervalos entre registros | Cuánto tiempo separa un registro del siguiente | Casi todo está en 15 minutos; hay una cola de intervalos cortos (mayo 2025) y largos (abril 2026). Escala logarítmica |
| 03 Registros por día | Cantidad de datos por día | Normal = 96. Naranja: casi el doble (mayo 2025). Rojo: menos (abril 2026) |
| 04 Huecos | Intervalos de 30 min o más | Casi todos en abril de 2026 |
| 05 Venta − compra del paralelo | Diferencia entre ambas columnas | Negativa hasta el 29/04/2026 y positiva después: el orden se invierte |
| 06 Saltos bruscos | Puntos con cambios ≥ 5 % | Se agrupan en pocos episodios, no se reparten al azar |
| 07 Histogramas | Cuántas veces aparece cada valor | El oficial tiene un bloque enorme en 6,86/6,96; el paralelo se reparte entre 9 y 18 |
| 08 Diagramas de caja | 50 % central y valores alejados | Los "puntos" fuera de la caja en el paralelo reflejan periodos de precios altos, no errores |
| 09 Registro en cero | Ventana de 12 horas alrededor del cero | Un valle aislado de un solo registro: dato anómalo |
| 10 Oficial vs paralelo desde junio 2026 | Acercamiento de ambos | El oficial se mueve en escalones y se acerca al paralelo |

---

## 5. Lo que este informe NO concluye

- No explica **por qué** ocurrieron la ruptura del oficial ni la inversión compra/venta.
- No determina cuáles saltos son errores y cuáles son mercado real.
- No afirma que haya tendencia, estacionalidad o estacionariedad: eso se estudia en la v0.4.0 con pruebas estadísticas.
- No conoce la zona horaria ni la unidad real del archivo.

---

## 6. Recomendaciones para la siguiente etapa

1. **Serie principal diaria** del **punto medio paralelo**; evaluar también compra y venta por separado con una marca del cambio del 29/04/2026.
2. **No rellenar** huecos; comparar media, mediana y último valor del día al agregar.
3. Tratar el cero como **dato ausente**, sin borrar la fila original.
4. **Modelar el oficial solo desde 27/06/2026**, con advertencia de muestra corta; el periodo anterior se describe como nivel fijo.
5. **Confirmar con la fuente** zona horaria, unidad y significado de compra/venta.
6. Conservar los saltos y atípicos hasta clasificarlos con el criterio de la sección H08.
