# Informe de limpieza y preparación — Versión 0.2.0

**Script:** `scripts/versiones/v0.2.0_limpieza.R` · **Fecha:** 27/11/2026
**Entradas:** `datos/originales/dolar-blue-bolivia-historico.csv` (intacto, MD5 `67284a311e850c6d13eef7f2bf9b3e65`)
**Salidas:** `datos/procesados/datos_limpios.csv`, `serie_temporal.csv`, `serie_horaria.csv`; tablas `resultados/tablas/v0.2.0_*.csv`; 4 gráficos `v0.2.0_*.png`.

> Principio de esta etapa: **no se eliminó ninguna fila, no se rellenó ningún hueco y no se inventó ningún dato.** Lo dudoso se *marca*; lo imposible (un cero) se declara *ausente*.

---

## 1. Resumen en lenguaje sencillo

De 84.181 registros salen 84.181 registros: ninguno eliminado. Solo hubo **una intervención sobre valores** (un cero que pasó a "dato ausente") y el resto fueron **marcas** y **columnas nuevas**. Con ellos se construyó una **serie diaria de 860 días sin ningún día faltante**, de los cuales 858 están completos y se usarán para modelar.

Las dos decisiones que usted aprobó se aplicaron así:
- **Variable objetivo:** `paralelo_punto_medio`, es decir, (compra + venta) / 2.
- **No se intercambiaron** las etiquetas de compra y venta; el cambio de orden quedó solo *marcado* (`periodo_orden_paralelo`).

---

## 2. Decisiones tomadas (registro completo en `v0.2.0_01_registro_de_modificaciones.csv`)

| # | Problema | Decisión | Por qué | Afectados |
|---|---|---|---|---|
| M01 | Orden cronológico / fechas duplicadas | Solo verificar | No había problema: 0 retrocesos y 0 duplicados | 0 |
| M02 | Cotización paralela = 0 (02/06/2026 08:42:39) | Convertir a **NA** en la copia procesada; la fila se conserva y queda marcada (`marca_cero_a_na`) | Es una caída del 100 % en un instante entre registros de ≈ 9,9: imposible. Imputar inventaría un dato | 1 fila (2 celdas) |
| M03 | Huecos | **No rellenar**; marcar (`marca_hueco`) los registros que llegan tras ≥ 30 min | Rellenar crea observaciones inexistentes y distorsiona la autocorrelación | 449 |
| M04 | Atípicos y divergencias compra/venta | **No eliminar**; marcar (`marca_divergencia`, `marca_atipico_local_*`, `marca_revisar`) | Sin fuente externa no se puede afirmar que sean errores; marcar permite el análisis con y sin ellos | 294 |
| M05 | Falta una variable independiente del orden compra/venta | Crear punto medio, diferencia, brecha, `regimen_oficial`, `periodo_orden_paralelo` | El punto medio no se contamina con la inversión del 29/04/2026 | 84.181 |
| M06 | Frecuencia | Serie **diaria** principal; horaria solo sensibilidad | Ver sección 3 | — |
| M07 | Método de agregación | **Mediana** principal; media y último valor guardados como alternativas | Ver sección 4 | — |
| M08 | Primer/último día parciales | Se conservan con `dia_completo = FALSE` y `usar_en_modelo = FALSE` | Una mediana con 7 o 20 horas no es comparable con la de un día completo | 2 días |

---

## 3. Frecuencia: comparación con números

Se midió cuántas celdas de una cuadrícula regular quedarían sin ningún registro:

| Frecuencia | Celdas esperadas | Celdas vacías | % vacías | Observación |
|---|---|---|---|---|
| Intradía (15 min) | 82.474 | 1.265 | 1,53 % | Además, 2.938 celdas con más de un registro (mayo 2025): regularizar obligaría a descartar o inventar datos |
| Horaria | 20.619 | 14 | 0,07 % | Casi regular; las 14 horas vacías quedan como NA (no se rellenan) |
| **Diaria** | **860** | **0** | **0 %** | Regular, sin imputar |

**Decisión:** serie principal **diaria**. La serie horaria se guarda (`serie_horaria.csv`) solo para análisis de sensibilidad y de volatilidad. (Gráfico `v0.2.0_01`.)

---

## 4. Método de agregación: media, mediana o último valor

Se comparó el punto medio diario calculado de tres maneras. Dos preguntas: (a) ¿cuánto ruido agrega cada método de un día al siguiente? y (b) ¿cuánto se mueve el resultado si se excluyen los registros con divergencia compra/venta?

| Método | Ruido día a día (desv. est. de los cambios) | Sensibilidad en días con ≤ 4 registros anómalos (RMSE) | Sensibilidad en días con > 4 registros anómalos (RMSE) |
|---|---|---|---|
| Media | **0,152** (más suave) | 0,0176 | 0,279 |
| **Mediana** | 0,163 | **0,0061** (más robusta) | 0,443 |
| Último valor | 0,177 (más ruidoso) | 0,164 | 0,000 |

**Cómo leerlo, sin exagerar:**
- La **mediana** es la más robusta ante anomalías *aisladas* (pocos registros por día): casi 3 veces menos sensible que la media y unas 27 veces menos que el último valor.
- La **media** es la más suave de un día al siguiente, pero un pico de pocas horas la arrastra (ejemplo: 24/04/2025, gráfico `v0.2.0_03`).
- El **último valor** depende de lo que ocurra justo al cierre: es el más ruidoso.
- **Ningún método es inmune a anomalías largas** (más de 4 registros marcados en un día; 6 días con esa condición en esta comparación, p. ej. 30/07/2024 con 61). En esos casos la mediana incluso se mueve más que la media. Por eso esos días se marcan como `dia_revisar` y se estudiarán en la sensibilidad, no se descartan.

**Decisión:** principal = **mediana**; la media y el último valor quedan como columnas (`paralelo_punto_medio_media`, `paralelo_punto_medio_ultimo`) para comprobar en la etapa de modelado si las conclusiones dependen del método.

**Dato adicional sobre el oficial:** la mediana diaria coincide con el último valor en los 860 días y nunca produce un valor que no haya existido (importante porque el oficial cambia en escalones).

(Gráfico `v0.2.0_02`: las diferencias entre métodos son pequeñas casi siempre; el último valor es el que más se aleja.)

---

## 5. Qué contiene cada archivo procesado

**`datos_limpios.csv`** (84.181 filas, 18 columnas): todos los registros originales con encabezados en español, más:

| Columna nueva | Significado |
|---|---|
| `paralelo_punto_medio` | (compra + venta) / 2 |
| `diferencia_paralelo_venta_menos_compra` | venta − compra |
| `brecha_pct` | (punto medio / `oficial_venta` − 1) × 100 |
| `intervalo_previo_min` | minutos desde el registro anterior |
| `marca_cero_a_na` | la fila tenía un cero que pasó a NA |
| `marca_hueco` | llegó tras un intervalo ≥ 30 min |
| `marca_divergencia` | \|venta − compra\| ≥ 0,5 Bs |
| `marca_atipico_local_compra/_venta` | desvío ≥ 3 % de la mediana móvil |
| `marca_revisar` | cualquiera de las marcas de sospecha |
| `regimen_oficial` | `fijo` antes del 27/06/2026, `variable` después |
| `periodo_orden_paralelo` | `antes_del_cambio` / `despues_del_cambio` (29/04/2026 20:52:32) |

**`serie_temporal.csv`** (860 días): una fila por día, con la mediana diaria de cada cotización, el punto medio principal y sus alternativas, `brecha_pct`, cobertura (`n_registros`, `horas_con_registro`) y marcas (`dia_completo`, `dia_revisar`, `usar_en_modelo`, `regimen_oficial`, `periodo_orden_paralelo`). Los días de transición figuran como `mixto`.

**`serie_horaria.csv`** (20.619 horas): mediana por hora; las 14 horas sin registros quedan con `hora_sin_registros = TRUE` y valores vacíos.

---

## 6. Resultado en cifras

| Concepto | Valor |
|---|---|
| Filas originales → limpias | 84.181 → 84.181 (0 eliminadas) |
| Celdas de 0 a NA | 2 (en 1 fila) |
| Registros marcados `marca_revisar` | 294 (divergencias 164; atípicos locales 182; hay solapamiento) |
| Registros marcados `marca_hueco` | 449 |
| Serie diaria | 860 días, 0 faltantes; **858 usables** (22/07/2024 – 26/11/2026) |
| Días `dia_revisar` | 16 |
| Días con oficial `variable` usables | 152 (el resto es constante) |
| Pruebas de funcionamiento | 16 de 16 correctas (`v0.2.0_99_...csv`) |

La serie diaria usable del punto medio paralelo va de 8,99 a 17,83 Bs (mediana 11,19).

---

## 7. Lo que debe tener presente

1. **El oficial sigue siendo un caso aparte.** Solo 152 días usables tienen oficial variable. Se modelará con cautela y la muestra corta se declarará siempre.
2. **Partición 70/15/15 sobre los 858 días usables:** entrenamiento 22/07/2024 – 14/03/2026 (601 días), validación 15/03/2026 – 20/07/2026 (128 días), prueba 21/07/2026 – 26/11/2026 (129 días). Las dos rupturas (29/04 y 27/06/2026) caen en la validación.
3. **Las marcas son hipótesis, no veredictos.** Que un registro esté marcado no significa que sea un error.
4. **Supuestos aún sin confirmar con la fuente:** zona horaria (UTC), unidad (Bs por USD) y significado de compra/venta. Si usted cambia `ZONA_HORARIA_AGREGACION`, los días se cortarán a otra hora y habrá que volver a ejecutar la v0.2.0.

## 8. Siguiente etapa

**v0.3.0 — Análisis exploratorio** sobre la serie diaria y los registros marcados: evolución, variaciones porcentuales, volatilidad, brecha oficial/paralelo, correlaciones, distribuciones y promedios por día/semana/mes, todo con interpretación en lenguaje sencillo.
