# Diccionario de datos

**Archivo original:** `datos/originales/dolar-blue-bolivia-historico.csv` (no se modifica nunca)
**Versión del diccionario:** 0.2.0 · **Fecha:** 27/11/2026

El proyecto usa **encabezados en español**. El cambio de nombre se hace al leer el archivo (mapeo en `configuracion/config.R`, objeto `COLUMNAS_ORIGINAL_A_ESPANOL`); el CSV original conserva sus nombres en inglés.

## Variables originales

| Nombre en el CSV original | Nombre en el proyecto | Tipo en R | Descripción | Observaciones comprobadas |
|---|---|---|---|---|
| `datetime` | `fecha_hora` | Fecha-hora (POSIXct) | Fecha y hora de cada registro, formato `AAAA-MM-DD HH:MM:SS` | Zona horaria **no documentada** (se supone UTC). Sin duplicados ni retrocesos. Del 21/07/2024 17:36:42 al 27/11/2026 19:56:22 |
| `official_buy` | `oficial_compra` | Numérico | Cotización oficial de compra | Constante en 6,86 hasta el 27/06/2026; después variable (9,73 – 12,64) |
| `official_sell` | `oficial_venta` | Numérico | Cotización oficial de venta | Constante en 6,96 hasta el 27/06/2026; desde entonces es igual a `oficial_compra` en el 100 % de los registros |
| `blue_buy` | `paralelo_compra` | Numérico | Cotización paralela de compra | Mayor que `paralelo_venta` hasta el 29/04/2026 y menor después. 1 registro en cero (02/06/2026 08:42:39) |
| `blue_sell` | `paralelo_venta` | Numérico | Cotización paralela de venta | Ídem. 1 registro en cero (el mismo) |

**Unidad:** se asume *bolivianos por dólar estadounidense (Bs/USD)*. Es una inferencia (6,86 y 6,96 coinciden con el tipo de cambio oficial histórico de Bolivia); **debe confirmarse con la fuente**.

**Significado de "compra" y "venta":** se conserva el significado literal. No se asume desde la óptica de quién se expresa cada lado. Dado que el orden se invierte el 29/04/2026, el significado podría no ser el mismo en todo el periodo.

## Variables derivadas (creadas en v0.2.0)

| Variable | Fórmula / regla | Para qué | Dónde está |
|---|---|---|---|
| `paralelo_punto_medio` | `(paralelo_compra + paralelo_venta) / 2` | Variable objetivo; no depende del orden compra/venta | registros y serie diaria |
| `diferencia_paralelo_venta_menos_compra` | `paralelo_venta − paralelo_compra` | Estudiar la relación entre ambas columnas | registros |
| `brecha_pct` | `(paralelo_punto_medio / oficial_venta − 1) × 100` | Diferencia relativa paralelo vs. oficial (base: `oficial_venta`) | registros y serie diaria |
| `intervalo_previo_min` | minutos desde el registro anterior | Continuidad temporal | registros |
| `regimen_oficial` | `fijo` antes del 27/06/2026 00:35:56; `variable` después (`mixto` en el día de transición) | Separar los dos regímenes del oficial | registros y serie diaria |
| `periodo_orden_paralelo` | `antes_del_cambio` hasta el 29/04/2026 16:40:50; `despues_del_cambio` desde el 29/04/2026 20:52:32 | Marcar el cambio de orden compra/venta | registros y serie diaria |

## Marcas de calidad (`datos_limpios.csv`)

| Marca | Significado |
|---|---|
| `marca_cero_a_na` | La fila tenía un cero que se convirtió en NA |
| `marca_hueco` | El registro llegó tras un intervalo ≥ 30 min |
| `marca_divergencia` | \|venta − compra\| ≥ 0,5 Bs en el paralelo |
| `marca_atipico_local_compra` / `_venta` | Desvío ≥ 3 % respecto de la mediana móvil de 97 registros |
| `marca_revisar` | Cualquiera de las tres marcas de sospecha anteriores |

Las marcas **no** implican error: son candidatos a revisión.

## Columnas de `serie_temporal.csv` (una fila por día)

`fecha`; `oficial_compra`, `oficial_venta`, `paralelo_compra`, `paralelo_venta`, `paralelo_punto_medio` (todas = **mediana diaria**); `paralelo_punto_medio_media` y `paralelo_punto_medio_ultimo` (alternativas de sensibilidad); `brecha_pct`; `n_registros`, `horas_con_registro`; `n_registros_marcados`, `n_cero_a_na`; `dia_completo`, `dia_revisar`, `usar_en_modelo`; `regimen_oficial`, `periodo_orden_paralelo`.

## Columnas de `serie_horaria.csv`

`hora`; las cinco cotizaciones (mediana de la hora); `n_registros`; `hora_sin_registros` (las horas sin datos quedan vacías, nunca rellenadas). Solo para sensibilidad.

## Variables calculadas en v0.3.0 (solo dentro del script y de las tablas; no se agregan a `serie_temporal.csv`)

| Variable | Cálculo | Dónde aparece |
|---|---|---|
| `cambio_pct_<variable>` | (valor de hoy / valor de ayer − 1) × 100, solo entre días consecutivos; el primer día es NA | tablas 05, 06, 12, 13 |
| `brecha_bs` | `paralelo_punto_medio` − `oficial_venta` (Bs por USD) | tabla 08 |
| `diferencia_paralelo` / `diferencia_oficial` | venta − compra de cada mercado | tabla 07 |
| `sd_movil` | desviación estándar de `cambio_pct_paralelo_punto_medio` en ventana centrada de `VENTANA_VOLATILIDAD_DIAS` días (en los bordes la ventana se acorta; mínimo la mitad de la ventana con datos) | tabla 11, gráfico 12 |
| `mm31`, `mm91` | media móvil centrada de 31 y 91 días del punto medio (solo ventanas completas) | gráfico 13 |
| `dia_previo_revisar` | `TRUE` si el día anterior está marcado en `dia_revisar` | tabla 06 |
| `asimetria`, `curtosis_exceso` | coeficientes de muestra G1 y G2 (normal = 0) | tablas 05 y gráfico 05 |

## Variables calculadas en v0.4.0 (solo dentro del script y de las tablas; no se agregan a `serie_temporal.csv`)

| Variable | Cálculo | Dónde aparece |
|---|---|---|
| `particion` | `entrenamiento`, `validacion` o `prueba` según el orden cronológico. Con *n* días usables: `n_ent = round(n × 0,70)` y fin de validación = `round(n × 0,85)` (redondeo acumulado, porciones configurables) | tabla 01, gráficos 01 y 09 |
| `diferencia` (d) | `paralelo_punto_medio` de hoy − el de ayer (Bs por USD); el primer día es NA | tablas 02–05, 07, 09, 10 |
| `retorno_log_pct` | (ln(hoy) − ln(ayer)) × 100; el primer día es NA | tablas 02, 09, 10 |
| `abs_d` y `d²` | valor absoluto y cuadrado de la diferencia; miden el *tamaño* del cambio | tabla 05, gráfico 05 |
| `dia_semana` | lunes a domingo de la fecha del día | tablas 07 y 07b, gráfico 07 |
| `tercil` | tramo del **nivel del día anterior** (bajo, medio, alto; 200 días cada uno en el entrenamiento) | tabla 09, gráfico 10 |
| `fuerza_tendencia`, `fuerza_estacional` | 1 − Var(resto) / Var(tendencia + resto) y 1 − Var(resto) / Var(estacional + resto) de la descomposición STL (0 = nula, 1 = total) | tabla 06 |
| `asimetria`, `curtosis_exceso` | coeficientes de muestra G1 y G2 (normal = 0); Jarque-Bera con la fórmula clásica | tabla 10 |

## Variables y archivos de v0.5.0 (modelado; no se agregan a `serie_temporal.csv`)

| Elemento | Descripción | Dónde aparece |
|---|---|---|
| `modelo` | Identificador del modelo: `naive`, `naive_estacional`, `media_movil_7`, `media_movil_30`, `ets`, `ets_log`, `arima`, `arima_log`, `sarima` | todas las tablas de v0.5.0 |
| `escala` | `Bs` (cotización en Bs por USD) o `logaritmo` (modelo ajustado sobre ln(x); los pronósticos vuelven a Bs como medianas) | tablas 01, 02, 04 |
| `aicc`, `aic`, `bic` | Criterios de información (menor = mejor ajuste penalizado). Solo comparables dentro de la misma familia y escala | tablas 01, 02, 03, 04 |
| `delta_aicc` | AICc del modelo menos el menor AICc de su escala | tablas 01, 02 |
| `mejor_aicc` / `elegido` | Modelo de menor AICc / modelo elegido con la regla de parsimonia | tablas 01, 02 |
| `ME_bs`, `MAE_bs`, `RMSE_bs`, `MAPE_pct` | Error un paso adelante **dentro de la muestra** sobre la ventana común de 571 días (no es evaluación) | tabla 06 |
| `lb_residuos` / `p_residuos` | Ljung-Box de los residuos (¿queda autocorrelación?) | tabla 07 |
| `lb_cuadrados` / `p_cuadrados` | Ljung-Box de los residuos al cuadrado (¿la varianza se agrupa?) | tabla 07 |
| `jarque_bera`, `asimetria`, `curtosis_exceso` | Normalidad de los residuos | tabla 08 |
| `v0.5.0_modelos_entrenamiento.rds` | Lista con los 9 modelos ajustados, fechas de entrenamiento y parámetros usados (para v0.6.0 y v0.7.0) | `resultados/modelos/` |
| `modelo`, `origen`, `h`, `objetivo` | Modelo; índice del último día conocido; días hacia adelante; índice del día pronosticado | tabla 10 (`fecha_origen`, `fecha_objetivo`, `horizonte`) |
| `ME`, `MAE`, `MSE`, `RMSE` | Sesgo (real − pronóstico), error absoluto medio, error cuadrático medio y su raíz, en Bs por USD (MSE en Bs²) | v0.6.0 tablas 02 y 06 |
| `MASE` | MAE dividido por el error medio absoluto del Naive a 1 día en el entrenamiento (0,0817 Bs). 1 = igual que ese Naive | v0.6.0 tablas 02 y 06 |
| `MAPE_pct`, `sMAPE_pct` | Error porcentual absoluto medio y su versión simétrica | v0.6.0 tablas 02 y 06 |
| `RMSE_relativo_naive`, `MAE_relativo_naive` | Cociente con el Naive del mismo horizonte (menos de 1 = mejor que el Naive) | v0.6.0 tablas 02 y 06 |
| `estadistico_dm`, `p_valor`, `resultado` | Prueba de Diebold-Mariano frente al Naive (corrección de Harvey); veredicto con `NIVEL_SIGNIFICANCIA` | v0.6.0 tablas 03 y 07 |
| `cobertura`, `ancho_medio_bs`, `puntaje_intervalo_medio` | Proporción de valores reales dentro del intervalo, ancho medio y puntaje de Winkler (menor = mejor) | v0.6.0 tablas 04 y 08 |
| `puntaje`, `horizontes_significativos`, `seleccionado`, `recomendado` | Media geométrica del RMSE relativo; cantidad de horizontes con mejora significativa; menor puntaje; modelo que recomienda la regla | v0.6.0 tabla 05 |
| `rol` / `rol_en_el_pronostico` | `principal` (recomendado por la v0.6.0), `alternativa` (mejor numérico en validación) o `comparación` | v0.7.0 tablas y archivos de pronóstico |
| `horizonte`, `fecha` | Días hacia adelante desde el último dato (1 a 30) y fecha pronosticada | `resultados/pronosticos/v0.7.0_*.csv` |
| `punto`, `inferior`, `superior`, `ancho_intervalo`, `nivel_confianza` | Pronóstico central, límites del intervalo, su ancho (Bs por USD) y el nivel (0,95) | `resultados/pronosticos/v0.7.0_*.csv` |
| `cambio_vs_ultimo_bs`, `cambio_vs_ultimo_pct` | Pronóstico menos el último dato observado, en Bs y en % | `resultados/pronosticos/v0.7.0_*.csv` |
| `rmse_prueba`, `mae_prueba`, `cobertura_observada_prueba`, `n_origenes_prueba` | Desempeño del modelo en la prueba a ese horizonte (de la v0.6.0), como contexto del pronóstico | v0.7.0 tabla 03 |
| `parametros_reajuste_todos_los_datos`, `parametros_entrenamiento_v050` | Parámetros estimados con los 858 días y con el entrenamiento | v0.7.0 tabla 02 |
| `variacion_diaria_bs` | Valor del día menos el del día anterior | v0.7.0 tabla 04 |

## Tablas de la versión 0.8.0 (tablero)

| Campo | Significado | Dónde aparece |
|---|---|---|
| `pestana`, `identificador_url`, `contenido`, `fuente_de_datos` | Nombre de cada pestaña del tablero, valor para el enlace directo (`?pestana=`), qué muestra y qué archivos lee | `v0.8.0_01_inventario_tablero.csv` |
| `prueba`, `estado` | Descripción de cada prueba automática y su resultado (`CORRECTO` o `FALLÓ`) | `v0.8.0_99_pruebas_de_funcionamiento.csv` |
| `componente`, `version` | R y paquetes usados por el tablero con su versión | `v0.8.0_98_paquetes_y_versiones.csv` |

El tablero no crea otros datos: todo lo que muestra sale de los archivos de v0.2.0 a v0.7.0.

## Tablas de la versión 1.0.0 (proyecto final)

| Campo | Significado | Dónde aparece |
|---|---|---|
| `ruta`, `tipo`, `version_de_origen`, `tamano_kb`, `existe` | Cada archivo entregable (script, informe, documento, tabla, gráfico, modelo), la versión que lo generó, su tamaño y si existe | `v1.0.0_01_inventario_entregables.csv` |
| `version`, `tabla_de_pruebas`, `n_pruebas`, `n_correctas` | Pruebas automáticas de cada versión (la v0.1.0 no tiene tabla de pruebas) | `v1.0.0_02_resumen_pruebas_por_version.csv` |
| `informe`, `existe`, `tamano_kb`, `graficos_incluidos` | Informes HTML generados y cuántos gráficos llevan incrustados | `v1.0.0_03_informes_generados.csv` |
| `prueba`, `estado` | Las 30 pruebas finales y su resultado (`CORRECTO` o `FALLÓ`) | `v1.0.0_99_pruebas_de_funcionamiento.csv` |
| `componente`, `version` | R, paquetes y Pandoc usados | `v1.0.0_98_paquetes_y_versiones.csv` |

## Reglas de calidad conocidas

- Una cotización en cero **no es válida**; se tratará como dato ausente (NA) sin borrar la fila original.
- Los huecos temporales **no se rellenan**.
- Ningún valor atípico se elimina automáticamente.
