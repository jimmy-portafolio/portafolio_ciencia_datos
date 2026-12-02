# Bitácora del proyecto

Registro acumulativo de actividades. **No se eliminan registros anteriores.** Fuente de datos: `bitacora_proyecto.csv`.

## B001 — Revisión inicial del CSV y verificación independiente de las cifras

| Campo | Detalle |
|---|---|
| ID | B001 |
| Fecha | 2026-11-27 |
| Version | 0.1.0 |
| Fase | Fase 1: Auditoría |
| Objetivo | Comprender el dataset antes de definir la metodología |
| Cambios | Ninguno (solo lectura del original) |
| Archivos | datos/originales/dolar-blue-bolivia-historico.csv |
| Resultados | 84.181 filas; 860 días sin faltantes; hallazgos: oficial constante hasta 27/06/2026, inversión compra/venta del paralelo el 29/04/2026, ritmo de registro irregular, 1 registro en cero |
| Problemas | El diagnóstico inicial decía 'se debe investigar la relación compra/venta'; resultó ser una inversión permanente |
| Soluciones | Documentada con fecha y hora exactas (251,7 min entre ambos registros) |
| Estado | Completado |

## B002 — Creación de la estructura de carpetas y del archivo .Rproj

| Campo | Detalle |
|---|---|
| ID | B002 |
| Fecha | 2026-11-27 |
| Version | 0.1.0 |
| Fase | Fase 1: Auditoría |
| Objetivo | Separar datos originales, procesados, scripts, resultados y documentación |
| Cambios | Se crea la estructura; parametros_modelos.R y funciones_*.R se crean cuando se necesiten (evitar archivos vacíos) |
| Archivos | Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj; carpetas del proyecto; copia del CSV (MD5 idéntico al subido) |
| Resultados | Estructura lista |
| Problemas | Ninguno |
| Soluciones | No aplica |
| Estado | Completado |

## B003 — Configuración centralizada con encabezados en español

| Campo | Detalle |
|---|---|
| ID | B003 |
| Fecha | 2026-11-27 |
| Version | 0.1.0 |
| Fase | Fase 1: Auditoría |
| Objetivo | Concentrar todos los parámetros en un solo archivo |
| Cambios | Se define el mapeo de columnas original -> español (el CSV original no se toca); umbrales de auditoría, particiones 70/15/15, horizonte, nivel de confianza, dashboard |
| Archivos | configuracion/config.R |
| Resultados | Un solo archivo para cambiar parámetros; file.choose() si el CSV no existe |
| Problemas | Ninguno |
| Soluciones | No aplica |
| Estado | Completado |

## B004 — Desarrollo y prueba de v0.1.0_auditoria.R

| Campo | Detalle |
|---|---|
| ID | B004 |
| Fecha | 2026-11-27 |
| Version | 0.1.0 |
| Fase | Fase 1: Auditoría |
| Objetivo | Auditoría reproducible en R de los 18 controles solicitados |
| Cambios | Script nuevo (versión inicial) |
| Archivos | scripts/versiones/v0.1.0_auditoria.R; 23 tablas v0.1.0_*.csv; 10 gráficos v0.1.0_*.png |
| Resultados | Ejecución completa en ~6 s; cifras de R coinciden con la revisión independiente |
| Problemas | En la primera prueba: (1) la columna 'fecha' se creaba después de usarse; (2) rm() fallaba si la carpeta se hallaba en la primera iteración; (3) un gráfico emitía advertencias por escala logarítmica; (4) textos de gráficos afirmaban cosas no verificadas o fijas en el código |
| Soluciones | (1) y (2) corregidos en el mismo script antes de entregarlo; (3) histograma reemplazado por barras con conteos; (4) subtítulos reescritos de forma neutral y dinámica |
| Estado | Completado |

## B005 — Documentación inicial

| Campo | Detalle |
|---|---|
| ID | B005 |
| Fecha | 2026-11-27 |
| Version | 0.1.0 |
| Fase | Fase 1: Auditoría |
| Objetivo | Dejar documentado el diagnóstico, el diccionario, la metodología propuesta y los manuales |
| Cambios | Documentos nuevos |
| Archivos | README.md; documentacion/informe_auditoria.md; diccionario_datos.md; metodologia.md; manual_instalacion.md; manual_ejecucion.md |
| Resultados | Informe con conclusiones y recomendaciones para la siguiente etapa |
| Problemas | Se detectaron 2 cifras del informe que no coincidían con las tablas (brecha mínima +31 %, no +33 %; inversión posterior 99,98 %, no 100 %) |
| Soluciones | Corregidas tras verificar contra los datos |
| Estado | Completado |

## B006 — Prueba del script en la computadora Windows del usuario

| Campo | Detalle |
|---|---|
| ID | B006 |
| Fecha | 2026-11-27 |
| Version | 0.1.0 |
| Fase | Fase 1: Auditoría |
| Objetivo | Confirmar que el proyecto se ejecuta en Windows con RStudio |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.1.0_auditoria.R |
| Resultados | El script fue probado con R 4.3.3 en Linux; falta la corrida en Windows |
| Problemas | Pendiente de ejecución por el usuario |
| Soluciones | Seguir manual_ejecucion.md y reportar cualquier mensaje de error |
| Estado | En revisión |

## B007 — Exploración previa para decidir reglas de limpieza

| Campo | Detalle |
|---|---|
| ID | B007 |
| Fecha | 2026-11-27 |
| Version | 0.2.0 |
| Fase | Fase 2: Limpieza |
| Objetivo | Basar la frecuencia, la agregación y el tratamiento de días parciales en evidencia |
| Cambios | Ninguno (solo lectura) |
| Archivos | datos/originales/dolar-blue-bolivia-historico.csv |
| Resultados | Cobertura por hora: 849 de 860 días cubren las 24 h. Sensibilidad: la mediana es la más robusta con anomalías aisladas; con anomalías largas (p. ej. 30/07/2024, 61 registros) ningún método es inmune |
| Problemas | La primera intuición (la mediana siempre es más robusta) no se cumplió en los días con anomalías largas |
| Soluciones | Se agregó la bandera dia_revisar y se conservan media y último valor como alternativas |
| Estado | Completado |

## B008 — Actualización de configuracion/config.R

| Campo | Detalle |
|---|---|
| ID | B008 |
| Fecha | 2026-11-27 |
| Version | 0.2.0 |
| Fase | Fase 2: Limpieza |
| Objetivo | Confirmar parámetros de la serie y agregar los nuevos |
| Cambios | VERSION_PROYECTO 0.2.0; VARIABLE_OBJETIVO, FRECUENCIA_SERIE y METODO_AGREGACION pasan de provisionales a confirmados; nuevos: ZONA_HORARIA_AGREGACION, MIN_HORAS_DIA_COMPLETO, MAX_REGISTROS_MARCADOS_DIA |
| Archivos | configuracion/config.R |
| Resultados | Los scripts de v0.1.0 siguen funcionando sin cambios |
| Problemas | Ninguno |
| Soluciones | No aplica |
| Estado | Completado |

## B009 — Desarrollo y prueba de v0.2.0_limpieza.R

| Campo | Detalle |
|---|---|
| ID | B009 |
| Fecha | 2026-11-27 |
| Version | 0.2.0 |
| Fase | Fase 2: Limpieza |
| Objetivo | Producir datos_limpios.csv, serie_temporal.csv y serie_horaria.csv con cada decisión documentada |
| Cambios | Script nuevo e independiente de v0.1.0 |
| Archivos | scripts/versiones/v0.2.0_limpieza.R; datos/procesados/datos_limpios.csv; serie_temporal.csv; serie_horaria.csv; 7 tablas y 4 gráficos v0.2.0_* |
| Resultados | 84.181 filas -> 84.181 (0 eliminadas); 2 celdas 0 -> NA; 294 registros marcados; serie diaria de 860 días (858 usables); 16 de 16 pruebas correctas; ~8 s |
| Problemas | (1) al redondear, where(is.double) capturó la columna de hora y el script se detuvo; (2) la tabla de comparación de frecuencias mostraba 100 % de celdas vacías por un cruce de fechas defectuoso: lo detectó la verificación independiente en Python, no las pruebas internas; (3) un subtítulo de gráfico afirmaba de más |
| Soluciones | (1) se redondean solo las columnas de cotización; (2) conteo por coincidencia numérica y se añadieron 2 pruebas de coherencia (ahora 16); (3) subtítulo reescrito de forma neutral. Cifras finales verificadas con cálculo independiente (1.265 celdas vacías a 15 min, 14 horarias, 0 diarias) |
| Estado | Completado |

## B010 — Prueba de regresión de v0.1.0

| Campo | Detalle |
|---|---|
| ID | B010 |
| Fecha | 2026-11-27 |
| Version | 0.2.0 |
| Fase | Fase 2: Limpieza |
| Objetivo | Confirmar que la nueva configuración no altera la versión anterior |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.1.0_auditoria.R; resultados/tablas/v0.1.0_*.csv |
| Resultados | Las 23 tablas de v0.1.0 resultaron byte a byte idénticas tras volver a ejecutarla |
| Problemas | Ninguno |
| Soluciones | No aplica |
| Estado | Completado |

## B011 — Documentación de la Etapa 2

| Campo | Detalle |
|---|---|
| ID | B011 |
| Fecha | 2026-11-27 |
| Version | 0.2.0 |
| Fase | Fase 2: Limpieza |
| Objetivo | Dejar documentadas las decisiones y su evidencia |
| Cambios | Documentos nuevos y actualizados |
| Archivos | documentacion/informe_limpieza.md; diccionario_datos.md; metodologia.md; manual_ejecucion.md; README.md; bitacora/historial_versiones.md |
| Resultados | Informe de limpieza con tabla de decisiones, frecuencia y agregación |
| Problemas | Ninguno |
| Soluciones | No aplica |
| Estado | Completado |

## B012 — Prueba de v0.2.0 en la computadora Windows del usuario

| Campo | Detalle |
|---|---|
| ID | B012 |
| Fecha | 2026-11-27 |
| Version | 0.2.0 |
| Fase | Fase 2: Limpieza |
| Objetivo | Confirmar la ejecución en Windows con RStudio |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.2.0_limpieza.R |
| Resultados | Probado con R 4.3.3 en Linux; falta la corrida en Windows |
| Problemas | Pendiente de ejecución por el usuario |
| Soluciones | Seguir manual_ejecucion.md y reportar cualquier mensaje de error |
| Estado | En revisión |

## B013 — Sondeo previo de la serie diaria con cálculo independiente

| Campo | Detalle |
|---|---|
| ID | B013 |
| Fecha | 2026-11-27 |
| Version | 0.3.0 |
| Fase | Fase 3: Exploración |
| Objetivo | Diseñar el análisis exploratorio con lo que realmente hay en los datos |
| Cambios | Ninguno (solo lectura) |
| Archivos | datos/procesados/serie_temporal.csv |
| Resultados | Desviación de cambios % diarios 1,362; curtosis 30,4; 3 episodios de alta volatilidad; correlación oficial-paralelo en cambios 0,66 (n=152) |
| Problemas | Ninguno |
| Soluciones | No aplica |
| Estado | Completado |

## B014 — Parámetros del análisis exploratorio en config.R

| Campo | Detalle |
|---|---|
| ID | B014 |
| Fecha | 2026-11-27 |
| Version | 0.3.0 |
| Fase | Fase 3: Exploración |
| Objetivo | Que umbrales y ventanas sean configurables y no estén dentro del script |
| Cambios | VERSION_PROYECTO pasa a 0.3.0; nueva sección 6b con VENTANA_VOLATILIDAD_DIAS, PERCENTIL_VOLATILIDAD_ALTA, PERCENTIL_ESTABILIDAD, MIN_DIAS_EPISODIO y REZAGO_MAX_CORRELACION_CRUZADA (solo se agregan parámetros) |
| Archivos | configuracion/config.R |
| Resultados | Parámetros agregados sin alterar los existentes |
| Problemas | Ninguno |
| Soluciones | No aplica |
| Estado | Completado |

## B015 — Desarrollo y prueba de v0.3.0_exploracion.R

| Campo | Detalle |
|---|---|
| ID | B015 |
| Fecha | 2026-11-27 |
| Version | 0.3.0 |
| Fase | Fase 3: Exploración |
| Objetivo | Describir evolución, tendencia, variabilidad, brecha, compra/venta, cambios %, distribuciones, correlaciones y volatilidad |
| Cambios | Script nuevo e independiente; usa serie_temporal.csv sin modificarla |
| Archivos | scripts/versiones/v0.3.0_exploracion.R; 13 tablas, 14 gráficos, pruebas y paquetes v0.3.0_* |
| Resultados | 858 días analizados; 3 episodios de alta volatilidad y 6 de estabilidad; 23 de 23 pruebas correctas; ~5 s |
| Problemas | (1) un aviso por filas NA en el gráfico 04 (el primer día no tiene cambio); (2) pies de gráfico cortados en 11 y 12; (3) etiquetas TRUE/FALSE en el gráfico 11; (4) etiqueta del mínimo pisada por la línea en el gráfico 13; (5) los puntos del oficial en el gráfico 08 podían leerse como errores |
| Soluciones | (1) se filtran los NA antes de graficar; (2) captions envueltos; (3) etiquetas Sí/No; (4) etiqueta debajo del punto; (5) nota explicativa en el pie del gráfico; además se añadió la mediana al gráfico y tabla 13 porque el promedio sobrestimaba el patrón semanal |
| Estado | Completado |

## B016 — Verificación independiente de las 13 tablas y revisión visual de los 14 gráficos

| Campo | Detalle |
|---|---|
| ID | B016 |
| Fecha | 2026-11-27 |
| Version | 0.3.0 |
| Fase | Fase 3: Exploración |
| Objetivo | Comprobar que las cifras no dependen solo del propio script |
| Cambios | Ninguno |
| Archivos | resultados/tablas/v0.3.0_*.csv; resultados/graficos/v0.3.0_*.png |
| Resultados | Hitos, variaciones (asimetría, curtosis), correlaciones Pearson y Spearman de 4 alcances, diferencias, brecha, promedios mensuales, trimestrales y semanales, volatilidad mensual, cambio por día de semana: todo coincide con el cálculo independiente |
| Problemas | El primer intento de la verificación falló por un error del propio verificador (comparaba arreglos con una función para escalares) |
| Soluciones | Se corrigió el verificador y se repitió completo |
| Estado | Completado |

## B017 — Informe exploratorio y actualización de documentos

| Campo | Detalle |
|---|---|
| ID | B017 |
| Fecha | 2026-11-27 |
| Version | 0.3.0 |
| Fase | Fase 3: Exploración |
| Objetivo | Dejar interpretados en lenguaje sencillo los 14 gráficos, con límites declarados |
| Cambios | Documentos nuevos y actualizados |
| Archivos | documentacion/informe_exploratorio.md; diccionario_datos.md; metodologia.md; manual_ejecucion.md; README.md; bitacora/historial_versiones.md |
| Resultados | Informe con interpretación de cada gráfico (qué muestra, qué se observa, qué cuidado tener) y tabla de implicaciones para las etapas siguientes |
| Problemas | Los informes RMarkdown (.Rmd) están previstos para v1.0.0, no en esta etapa |
| Soluciones | Este informe en Markdown es su versión previa; se declara en el informe y en el historial |
| Estado | Completado |

## B018 — Prueba de regresión de v0.1.0 y v0.2.0

| Campo | Detalle |
|---|---|
| ID | B018 |
| Fecha | 2026-11-27 |
| Version | 0.3.0 |
| Fase | Fase 3: Exploración |
| Objetivo | Confirmar que los parámetros nuevos de config.R no alteran las versiones anteriores |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.1.0_auditoria.R; v0.2.0_limpieza.R; resultados/tablas; datos/procesados |
| Resultados | Tras volver a ejecutar v0.1.0 y v0.2.0 con la nueva config.R, los 34 archivos comparados (23 tablas v0.1.0, 7 tablas v0.2.0, 3 datasets procesados y el CSV original) resultaron byte a byte idénticos (MD5); v0.2.0: 16 de 16 pruebas correctas |
| Problemas | Ninguno |
| Soluciones | No aplica |
| Estado | Completado |

## B019 — Prueba de v0.3.0 en la computadora Windows del usuario

| Campo | Detalle |
|---|---|
| ID | B019 |
| Fecha | 2026-11-27 |
| Version | 0.3.0 |
| Fase | Fase 3: Exploración |
| Objetivo | Confirmar la ejecución en Windows con RStudio |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.3.0_exploracion.R |
| Resultados | Probado con R 4.3.3 en Linux; falta la corrida en Windows |
| Problemas | Pendiente de ejecución por el usuario |
| Soluciones | Seguir manual_ejecucion.md y reportar cualquier mensaje de error |
| Estado | En revisión |

## B020 — Desarrollo del script v0.4.0 de análisis estadístico temporal

| Campo | Detalle |
|---|---|
| ID | B020 |
| Fecha | 2026-11-27 |
| Version | 0.4.0 |
| Fase | Fase 4: Análisis estadístico temporal |
| Objetivo | Contrastar estacionariedad, autocorrelación, estacionalidad, efecto del día de la semana, quiebres y variabilidad de la serie, sin fuga de información |
| Cambios | Nuevo script; config.R sube a VERSION_PROYECTO 0.4.0 y agrega sección 6c (NIVEL_SIGNIFICANCIA, BASE_INFERENCIA, REZAGO_MAX_ACF, REZAGOS_LJUNG_BOX, PERIODOS_ESTACIONALES_CANDIDATOS, MAX_PUNTOS_QUIEBRE, TAMANO_MIN_SEGMENTO_QUIEBRE); nuevos paquetes tseries, forecast y strucchange |
| Archivos | scripts/versiones/v0.4.0_analisis_temporal.R; configuracion/config.R; resultados/tablas/v0.4.0_*.csv (15); resultados/graficos/v0.4.0_*.png (11) |
| Resultados | Partición cronológica 601/128/129 días; las pruebas usan solo entrenamiento. Nivel no estacionario (ADF y KPSS coinciden) y primera diferencia estacionaria (d = 1 con ndiffs). ACF de la diferencia significativa en rezago 1 (0,31); PACF en 1-3. Estacionalidad en el nivel casi nula (fuerza STL 0,015). Tamaño del cambio difiere por día de la semana (ANOVA p = 0,0002; Kruskal-Wallis p < 0,00001). Volatilidad agrupada y colas pesadas (curtosis en exceso 23,7). BIC elige 4 quiebres (descriptivo). 23 de 23 pruebas correctas, aprox. 5,5 s en R 4.3.3 (Linux). Cifras comparadas con un cálculo independiente en otra herramienta: 135 comparaciones coinciden |
| Problemas | (1) BIC(bp) devolvía solo el BIC óptimo y el número de quiebres elegido salía 0 en vez de 4. (2) bp$h era NULL: la columna de tamaño mínimo de segmento desaparecía y la prueba era vacía. (3) La PACF difería de la herramienta independiente. (4) La fuerza de tendencia STL de la serie diferenciada dependía de la implementación |
| Soluciones | (1) Se toma el BIC por número de quiebres de summary(bp)$RSS y se agregó una prueba. (2) Se calcula h_min explícito, se valida y se reforzó la prueba. (3) No era error: R usa Yule-Walker sesgado; coincide con method='ywm' de la otra herramienta. (4) Se reporta NA porque no es interpretable en series diferenciadas |
| Estado | Completado |

## B021 — Regresión de v0.1.0 a v0.3.0 y corrección de la prueba de versión de v0.3.0

| Campo | Detalle |
|---|---|
| ID | B021 |
| Fecha | 2026-11-27 |
| Version | 0.4.0 |
| Fase | Fase 4: Análisis estadístico temporal |
| Objetivo | Confirmar que la nueva configuración no altera resultados anteriores y que v0.3.0 sigue ejecutándose con config.R posterior |
| Cambios | En v0.3.0_exploracion.R la prueba de versión pasó de igualdad exacta a numeric_version(VERSION_PROYECTO) >= numeric_version(VERSION_SCRIPT). Es una corrección de la prueba, no de los cálculos |
| Archivos | scripts/versiones/v0.3.0_exploracion.R; resultados/tablas; datos/procesados |
| Resultados | Se volvieron a ejecutar v0.1.0, v0.2.0, v0.3.0 y v0.4.0 con config 0.4.0. Los 34 archivos de referencia (tablas v0.1.0 y v0.2.0, datasets procesados y CSV original) son idénticos byte a byte (MD5). v0.2.0: 16/16; v0.3.0: 23/23; v0.4.0: 23/23 |
| Problemas | Con config 0.4.0 la prueba de igualdad exacta de versión de v0.3.0 habría fallado |
| Soluciones | Se relajó a 'igual o posterior' y se documentó en historial_versiones.md. Los resultados de v0.3.0 no cambian |
| Estado | Completado |

## B022 — Prueba de v0.4.0 en la computadora Windows del usuario

| Campo | Detalle |
|---|---|
| ID | B022 |
| Fecha | 2026-11-27 |
| Version | 0.4.0 |
| Fase | Fase 4: Análisis estadístico temporal |
| Objetivo | Confirmar la ejecución en Windows con RStudio (requiere haber ejecutado antes v0.2.0) |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.4.0_analisis_temporal.R |
| Resultados | Probado con R 4.3.3 en Linux; falta la corrida en Windows. Se deben instalar tseries, forecast y strucchange |
| Problemas | Pendiente de ejecución por el usuario |
| Soluciones | Seguir manual_ejecucion.md y reportar cualquier mensaje de error |
| Estado | En revisión |

## B023 — Confirmación del usuario sobre la ejecución en su computadora

| Campo | Detalle |
|---|---|
| ID | B023 |
| Fecha | 2026-11-27 |
| Version | 0.4.0 |
| Fase | Fase 4: Análisis estadístico temporal |
| Objetivo | Registrar el resultado de la corrida en Windows (B022) |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.4.0_analisis_temporal.R |
| Resultados | El usuario informó a las 17:54 (La Paz) que el proyecto 'está corriendo normal' y pidió continuar. No indicó qué versiones corrió ni envió la consola; se toma como confirmación de la v0.4.0 (B022). B006, B012 y B019 siguen sin confirmación explícita |
| Problemas | Ninguno reportado |
| Soluciones | No aplica |
| Estado | Completado |

## B024 — Desarrollo del script v0.5.0 de modelado

| Campo | Detalle |
|---|---|
| ID | B024 |
| Fecha | 2026-11-27 |
| Version | 0.5.0 |
| Fase | Fase 5: Modelado |
| Objetivo | Ajustar con el entrenamiento los modelos Naive, Seasonal Naive, media móvil, ETS, ARIMA y SARIMA y revisar sus residuos, sin usar validación ni prueba |
| Cambios | Nuevo script y nuevo archivo configuracion/parametros_modelos.R (PERIODO_ESTACIONAL, VENTANAS_MEDIA_MOVIL, D_DIFERENCIAS, ORDEN_MAX_P/Q, PROBAR_CON_DERIVA, ORDEN_ESTACIONAL_MAX, AJUSTAR_VARIANTES_LOGARITMO, CRITERIO_SELECCION, UMBRAL_DELTA_AICC_PARSIMONIA); config.R sube a VERSION_PROYECTO 0.5.0 sin otros cambios |
| Archivos | scripts/versiones/v0.5.0_modelado.R; configuracion/parametros_modelos.R; configuracion/config.R; resultados/tablas/v0.5.0_*.csv (11); resultados/graficos/v0.5.0_*.png (7); resultados/modelos/v0.5.0_modelos_entrenamiento.rds |
| Resultados | 9 modelos ajustados con 601 días (22/07/2024 a 14/03/2026). ARIMA(0,1,2) en Bs (theta1 0,377; theta2 -0,066), ARIMA(0,1,1) en logaritmo, ETS(M,Ad,N) en Bs y ETS(A,Ad,N) en logaritmo. SARIMA con parte estacional semanal no mejora el AICc (+2,01). Residuos del ARIMA sin autocorrelación (Ljung-Box p 0,63/0,23/0,11) pero con varianza agrupada y colas pesadas (curtosis en exceso 16,1). RMSE dentro de la muestra: ARIMA 0,1445 frente a Naive 0,1531 Bs (no es evaluación). 29 de 29 pruebas correctas, aprox. 6 s en R 4.3.3 (Linux) |
| Problemas | (1) La deriva no se incluía: include.constant se pasó mal y las filas 'con deriva' repetían el modelo sin deriva. (2) forecast::ets no admite error multiplicativo con transformación logarítmica: 3 candidatos fallaban. (3) Con órdenes altos el estimador por defecto de ARIMA se quedaba en óptimos locales. (4) La columna 'elegido' marcaba empates. (5) readr escribía 0,1531 como 0.15310000000000001 |
| Soluciones | (1) Se pasa include.constant = deriva (con d = 1 equivale a deriva). (2) En logaritmo solo se prueba error aditivo (3 candidatos). (3) Se estiman dos métodos (CSS-ML y ML exacto) y se conserva el de mayor verosimilitud. (4) Se corrigió (1) y se agregó la regla de parsimonia con columnas mejor_aicc y elegido. (5) Los números se guardan como texto con 10 cifras significativas |
| Estado | Completado |

## B025 — Verificación independiente de v0.5.0 con otra herramienta

| Campo | Detalle |
|---|---|
| ID | B025 |
| Fecha | 2026-11-27 |
| Version | 0.5.0 |
| Fase | Fase 5: Modelado |
| Objetivo | Comprobar los resultados del script con un cálculo independiente (statsmodels y scipy, solo como verificador, no como entregable) |
| Cambios | Ninguno en los resultados finales |
| Archivos | resultados/tablas/v0.5.0_*.csv |
| Resultados | 40 de 40 comparaciones coinciden: RMSE y MAE de Naive, estacional y medias móviles; coeficientes, errores estándar y verosimilitud del ARIMA(0,1,2); parámetros del SARIMA; Ljung-Box de los residuos y de sus cuadrados; verosimilitud de los 16 ARIMA de la rejilla sin deriva (R nunca queda por debajo de la otra herramienta más de 0,15); RMSE del ETS. En el ARIMA en logaritmo y en el ETS el óptimo de R tiene mayor o igual verosimilitud que el de la otra herramienta, que se detuvo antes |
| Problemas | La primera verificación mostró que en 4 modelos de orden alto (2,2), (2,3), (3,2) y (3,3) R se quedaba en un óptimo local (hasta 3 unidades de log-verosimilitud por debajo). El AICc de los modelos de orden alto también quedaba mal estimado |
| Soluciones | Se estiman dos métodos y se conserva el de mayor verosimilitud (ver B024). Diferencias de parámetros en ETS y en el ARIMA en logaritmo no son errores: la verosimilitud es plana y la otra herramienta no converge igual |
| Estado | Completado |

## B026 — Decisión: regla de parsimonia para elegir ARIMA y ETS

| Campo | Detalle |
|---|---|
| ID | B026 |
| Fecha | 2026-11-27 |
| Version | 0.5.0 |
| Fase | Fase 5: Modelado |
| Objetivo | Evitar elegir modelos complejos por ventajas de AICc menores a 2 unidades |
| Cambios | Nuevo parámetro UMBRAL_DELTA_AICC_PARSIMONIA = 2 en parametros_modelos.R. Entre los modelos con ΔAICc ≤ 2 se elige el de menos parámetros (a igualdad, el de menor AICc). Valor 0 = AICc mínimo puro |
| Archivos | configuracion/parametros_modelos.R; scripts/versiones/v0.5.0_modelado.R; resultados/tablas/v0.5.0_01 y v0.5.0_02 |
| Resultados | El AICc mínimo puro elegía ARIMA(2,1,3) con 5 parámetros, solo 1,8 unidades mejor que ARIMA(0,1,2). Elegidos: ARIMA(0,1,2) en Bs y ARIMA(0,1,1) en logaritmo. ETS no cambia |
| Problemas | Regla adoptada DESPUÉS de ver los resultados; no estaba definida de antemano |
| Soluciones | Se declara en el informe (§3 y §8), es configurable y las tablas guardan ambas columnas (mejor_aicc y elegido). La decisión final entre modelos se tomará con validación (v0.6.0) |
| Estado | Completado |

## B027 — Regresión de v0.1.0 a v0.4.0 y reproducibilidad de v0.5.0

| Campo | Detalle |
|---|---|
| ID | B027 |
| Fecha | 2026-11-27 |
| Version | 0.5.0 |
| Fase | Fase 5: Modelado |
| Objetivo | Confirmar que subir config.R a 0.5.0 no altera versiones anteriores y que v0.5.0 es reproducible |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.1.0 a v0.5.0; resultados/tablas; datos/procesados |
| Resultados | Se volvieron a ejecutar v0.1.0 a v0.5.0. Los 34 archivos de referencia de v0.1.0 y v0.2.0 y todas las tablas de v0.3.0 y v0.4.0 son idénticos byte a byte (MD5); v0.2.0 16/16, v0.3.0 23/23, v0.4.0 23/23, v0.5.0 29/29. Dos ejecuciones seguidas de v0.5.0 producen tablas idénticas |
| Problemas | Ninguno |
| Soluciones | No aplica |
| Estado | Completado |

## B028 — Prueba de v0.5.0 en la computadora Windows del usuario

| Campo | Detalle |
|---|---|
| ID | B028 |
| Fecha | 2026-11-27 |
| Version | 0.5.0 |
| Fase | Fase 5: Modelado |
| Objetivo | Confirmar la ejecución en Windows con RStudio (requiere v0.2.0 ejecutada antes y los paquetes forecast y tseries) |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.5.0_modelado.R; configuracion/parametros_modelos.R |
| Resultados | Probado con R 4.3.3 en Linux; falta la corrida en Windows |
| Problemas | Pendiente de ejecución por el usuario |
| Soluciones | Seguir manual_ejecucion.md y reportar cualquier mensaje de error |
| Estado | En revisión |

## B029 — Decisión: regla de selección de modelo declarada antes de evaluar

| Campo | Detalle |
|---|---|
| ID | B029 |
| Fecha | 2026-11-27 |
| Version | 0.6.0 |
| Fase | Fase 6: Evaluación |
| Objetivo | Evitar elegir el modelo mirando la validación o la prueba y limitar la elección por azar |
| Cambios | parametros_modelos.R agrega HORIZONTES_EVALUACION (1, 7, 14, 30), UMBRAL_HORIZONTES_SIGNIFICATIVOS (2) y la regla escrita en comentarios: origen móvil en validación, puntaje = media geométrica del RMSE relativo al Naive, mejora respaldada solo con Diebold-Mariano significativo en al menos 2 horizontes, si no se recomienda el Naive; la prueba se evalúa una sola vez con modelos reajustados con entrenamiento + validación y no sirve para elegir |
| Archivos | configuracion/parametros_modelos.R; configuracion/config.R (VERSION_PROYECTO 0.6.0) |
| Resultados | Regla escrita antes de ejecutar ninguna evaluación |
| Problemas | Ninguno (a diferencia de la regla de parsimonia de B026, esta sí se fijó de antemano) |
| Soluciones | Si se quisiera cambiar, debe registrarse aquí como decisión posterior a ver resultados |
| Estado | Completado |

## B030 — Desarrollo y primera ejecución de v0.6.0_evaluacion.R

| Campo | Detalle |
|---|---|
| ID | B030 |
| Fecha | 2026-11-27 |
| Version | 0.6.0 |
| Fase | Fase 6: Evaluación |
| Objetivo | Implementar origen móvil, métricas, Diebold-Mariano, cobertura, selección y prueba única con reajuste |
| Cambios | Nuevo script v0.6.0_evaluacion.R (10 secciones, 10 tablas, 7 gráficos, 29 pruebas). Después de ver los resultados solo se corrigieron errores de programación y de presentación, sin tocar la regla ni los modelos |
| Archivos | scripts/versiones/v0.6.0_evaluacion.R; resultados/tablas/v0.6.0_*; resultados/graficos/v0.6.0_* |
| Resultados | Corre completo en unos 10 segundos con 29 de 29 pruebas correctas |
| Problemas | (1) Un argumento mal puesto en la llamada a envolver() del gráfico 07 detuvo la ejecución. (2) La prueba de Diebold-Mariano no se puede calcular cuando el pronóstico es idéntico al del Naive (el Naive estacional a 7 y 14 días): la prueba de 'sin NA' fallaba. (3) Subtítulo del gráfico 02 recortado; eje de cobertura con 0 a 100 % que apretaba los puntos; marcas del gráfico 07 poco útiles |
| Soluciones | (1) Se corrigió el argumento. (2) Se agregó el veredicto 'Idéntico al Naive (mismo pronóstico)' y la prueba exige que solo esos casos queden sin p-valor; no afecta a los modelos que compiten. (3) Subtítulos envueltos, eje de cobertura de 90 a 100 %, marcas ajustadas |
| Estado | Completado |

## B031 — Resultados de la evaluación (validación y prueba)

| Campo | Detalle |
|---|---|
| ID | B031 |
| Fecha | 2026-11-27 |
| Version | 0.6.0 |
| Fase | Fase 6: Evaluación |
| Objetivo | Registrar el resultado de la regla y lo observado en la prueba |
| Cambios | Ninguno |
| Archivos | resultados/tablas/v0.6.0_05_seleccion_modelo_validacion.csv; v0.6.0_09_comparacion_validacion_prueba.csv; documentacion/informe_evaluacion.md |
| Resultados | Validación: el mejor puntaje fue ARIMA 0,981; ningún modelo fue significativamente mejor que el Naive en ningún horizonte, por lo que la regla recomienda el Naive. Prueba (una sola vez): ARIMA, ARIMA (log) y SARIMA mejoran al Naive solo a 1 día (RMSE 0,130 frente a 0,147 Bs; p = 0,04); a 7, 14 y 30 días no hay diferencia; ETS y ETS (log) pasan a peor que el Naive (puntaje 1,07 y 1,08); medias móviles y Naive estacional peores en ambas particiones. Intervalos: cobertura casi 100 % en validación y 93 % a 99 % (1 a 14 días) en prueba |
| Problemas | La mejora a 1 día en prueba es pequeña, de un solo horizonte, con p cerca de 0,05 entre 32 comparaciones y en un periodo de error 2,5 veces mayor que el de validación |
| Soluciones | Se informa como hallazgo pero NO cambia el modelo recomendado (la prueba no sirve para elegir). El ARIMA(0,1,2) se publicará como alternativa documentada en v0.7.0 |
| Estado | Completado |

## B032 — Verificación independiente y revisión visual de v0.6.0

| Campo | Detalle |
|---|---|
| ID | B032 |
| Fecha | 2026-11-27 |
| Version | 0.6.0 |
| Fase | Fase 6: Evaluación |
| Objetivo | Confirmar que las métricas, las pruebas y los gráficos son correctos |
| Cambios | Ninguno |
| Archivos | scripts de verificación en el entorno de trabajo (no forman parte del proyecto); resultados/graficos/v0.6.0_*.png |
| Resultados | Con otra herramienta se recalcularon MAE, RMSE, ME, MASE, MAPE y sMAPE del Naive, Naive estacional y medias móviles en 4 horizontes y 2 particiones, Diebold-Mariano de las medias móviles y la cobertura del Naive: 241 comparaciones sin diferencias (anchos de intervalo con diferencia de 0,05 % por el divisor de la desviación estándar). El RMSE y MAE a 1 día del ARIMA(0,1,2) con parámetros fijos coinciden (0,0556 y 0,0353). Se revisaron los 7 gráficos |
| Problemas | La primera versión del informe decía que la escala del MASE era 0,1295 Bs; la comprobación independiente mostró que es 0,0817 Bs |
| Soluciones | Corregido en el informe antes de entregarlo. El MASE de las tablas estaba bien |
| Estado | Completado |

## B033 — Regresión de v0.1.0 a v0.5.0 y reproducibilidad de v0.6.0

| Campo | Detalle |
|---|---|
| ID | B033 |
| Fecha | 2026-11-27 |
| Version | 0.6.0 |
| Fase | Fase 6: Evaluación |
| Objetivo | Confirmar que subir config.R a 0.6.0 no altera versiones anteriores y que v0.6.0 es reproducible |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.1.0 a v0.6.0; resultados/tablas |
| Resultados | Se volvieron a ejecutar v0.1.0 a v0.5.0: los 34 archivos de referencia de v0.1.0 y v0.2.0 son idénticos byte a byte (MD5); v0.2.0 16/16, v0.3.0 23/23, v0.4.0 23/23, v0.5.0 29/29. Dos ejecuciones seguidas de v0.6.0 producen tablas idénticas, también después de regenerar el .rds con v0.5.0 |
| Problemas | Ninguno |
| Soluciones | No aplica |
| Estado | Completado |

## B034 — Prueba de v0.6.0 en la computadora Windows del usuario

| Campo | Detalle |
|---|---|
| ID | B034 |
| Fecha | 2026-11-27 |
| Version | 0.6.0 |
| Fase | Fase 6: Evaluación |
| Objetivo | Confirmar la ejecución en Windows con RStudio (requiere v0.2.0 y v0.5.0 ejecutadas antes) |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.6.0_evaluacion.R; configuracion/parametros_modelos.R |
| Resultados | Probado con R 4.3.3 en Linux; falta la corrida en Windows |
| Problemas | Pendiente de ejecución por el usuario |
| Soluciones | Seguir manual_ejecucion.md y reportar cualquier mensaje de error |
| Estado | En revisión |

## B035 — Decisión: el pronóstico aplica la decisión de la v0.6.0 y no vuelve a elegir modelo

| Campo | Detalle |
|---|---|
| ID | B035 |
| Fecha | 2026-11-29 |
| Version | 0.7.0 |
| Fase | Fase 7: Pronóstico |
| Objetivo | Evitar que la elección del modelo final se haga mirando el pronóstico o la prueba |
| Cambios | parametros_modelos.R agrega MODELO_PRINCIPAL ("automatico" = recomendado por la v0.6.0; o el identificador de un modelo para forzarlo). La alternativa mostrada es el de mejor puntaje numérico en validación. config.R sube VERSION_PROYECTO a 0.7.0 |
| Archivos | configuracion/config.R; configuracion/parametros_modelos.R |
| Resultados | Principal = Naive (recomendado); alternativa = ARIMA(0,1,2) |
| Problemas | Ninguno |
| Soluciones | Si el usuario fuerza otro modelo, la tabla de decisión lo marca como decisión manual y debe anotarse en la bitácora |
| Estado | Completado |

## B036 — Desarrollo y ejecución de v0.7.0_pronostico.R

| Campo | Detalle |
|---|---|
| ID | B036 |
| Fecha | 2026-11-29 |
| Version | 0.7.0 |
| Fase | Fase 7: Pronóstico |
| Objetivo | Reajustar los 9 modelos con los 858 días y pronosticar 30 días con intervalo del 95 % |
| Cambios | Nuevo script v0.7.0_pronostico.R (7 secciones, 4 tablas, 3 archivos de pronóstico en resultados/pronosticos, 5 gráficos, 30 pruebas). Después de la primera ejecución solo se corrigieron la etiqueta de la especificación ETS (de 'amortiguada' a 'ETS(M,Ad,N)') y la unidad del eje de cobertura (porcentaje) |
| Archivos | scripts/versiones/v0.7.0_pronostico.R; resultados/tablas/v0.7.0_*; resultados/pronosticos/v0.7.0_*; resultados/graficos/v0.7.0_* |
| Resultados | Corre completo en unos 10 segundos con 30 de 30 pruebas correctas desde la primera ejecución |
| Problemas | Ninguno funcional |
| Soluciones | No aplica |
| Estado | Completado |

## B037 — Resultados del pronóstico y hallazgos

| Campo | Detalle |
|---|---|
| ID | B037 |
| Fecha | 2026-11-29 |
| Version | 0.7.0 |
| Fase | Fase 7: Pronóstico |
| Objetivo | Registrar lo que dice el pronóstico y sus límites |
| Cambios | Ninguno |
| Archivos | documentacion/informe_pronostico.md; resultados/pronosticos/ |
| Resultados | Último dato 26/11/2026 = 12,040 Bs. Naive: 12,040 Bs en todo el horizonte; intervalo del 95 % a 1 día de 11,72 a 12,36, a 7 días de 11,19 a 12,89, a 14 días de 10,84 a 13,24 y a 30 días de 10,29 a 13,79 (26/12/2026). ARIMA(0,1,2): 12,036 Bs; a 30 días de 9,88 a 14,19. Los nueve modelos dan un pronóstico central entre 11,98 y 12,06 Bs a 30 días |
| Problemas | Los intervalos usan la variabilidad de toda la historia (cambio diario típico 0,16 Bs) y los últimos 60 días fueron mucho más tranquilos (0,04 Bs): si la calma sigue, serán conservadores. En la prueba cubrieron 91 % a 97 % hasta 14 días y 100 % desde unos 17 |
| Soluciones | Se documenta como límite en el informe. Mejoras posibles (volatilidad variable en el tiempo, intervalos por simulación) quedan fuera del alcance y no se evaluaron. El dólar oficial no se pronostica por tener solo unos 150 días con variación |
| Estado | Completado |

## B038 — Verificación independiente y revisión visual de v0.7.0

| Campo | Detalle |
|---|---|
| ID | B038 |
| Fecha | 2026-11-29 |
| Version | 0.7.0 |
| Fase | Fase 7: Pronóstico |
| Objetivo | Confirmar que los pronósticos y los gráficos son correctos |
| Cambios | Ninguno |
| Archivos | scripts de verificación en el entorno de trabajo (no forman parte del proyecto); resultados/graficos/v0.7.0_*.png |
| Resultados | Con otra herramienta se recalcularon Naive (punto e intervalo), Naive estacional, medias móviles de 7 y 30 días con sus intervalos empíricos, ARIMA(0,1,2) (parámetros y pronóstico), ARIMA(0,1,1) en logaritmo y ETS(M,Ad,N) con los parámetros de R: coinciden (diferencias máximas de 0,00005 a 0,003 Bs). Se revisaron los 5 gráficos |
| Problemas | El ajuste del ARIMA en logaritmo de la otra herramienta se detuvo antes del óptimo (θ = 0,370; R: 0,403; el óptimo por perfil de verosimilitud es cercano a 0,405 y su verosimilitud es mayor) |
| Soluciones | No es un error de R: con el parámetro de R fijo, intervalos y pronóstico coinciden (≤ 0,004 Bs). Mismo comportamiento ya visto en B025 |
| Estado | Completado |

## B039 — Regresión de v0.1.0 a v0.6.0 y reproducibilidad de v0.7.0

| Campo | Detalle |
|---|---|
| ID | B039 |
| Fecha | 2026-11-29 |
| Version | 0.7.0 |
| Fase | Fase 7: Pronóstico |
| Objetivo | Confirmar que subir config.R a 0.7.0 no altera versiones anteriores y que v0.7.0 es reproducible |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.1.0 a v0.7.0; resultados/tablas; resultados/pronosticos |
| Resultados | Se volvieron a ejecutar v0.1.0 a v0.6.0: los 34 archivos de referencia de v0.1.0 y v0.2.0 y todas las tablas de v0.3.0 a v0.6.0 son idénticos byte a byte (MD5); v0.2.0 16/16, v0.3.0 23/23, v0.4.0 23/23, v0.5.0 29/29, v0.6.0 29/29. Dos ejecuciones seguidas de v0.7.0 producen tablas y archivos de pronóstico idénticos |
| Problemas | Ninguno |
| Soluciones | No aplica |
| Estado | Completado |

## B040 — Prueba de v0.7.0 en la computadora Windows del usuario

| Campo | Detalle |
|---|---|
| ID | B040 |
| Fecha | 2026-11-29 |
| Version | 0.7.0 |
| Fase | Fase 7: Pronóstico |
| Objetivo | Confirmar la ejecución en Windows con RStudio (requiere v0.2.0, v0.5.0 y v0.6.0 ejecutadas antes) |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.7.0_pronostico.R; configuracion/parametros_modelos.R |
| Resultados | Probado con R 4.3.3 en Linux; falta la corrida en Windows |
| Problemas | Pendiente de ejecución por el usuario |
| Soluciones | Seguir manual_ejecucion.md y reportar cualquier mensaje de error |
| Estado | En revisión |

## B041 — Desarrollo del tablero Shiny (v0.8.0)

| Campo | Detalle |
|---|---|
| ID | B041 |
| Fecha | 2026-11-29 |
| Version | 0.8.0 |
| Fase | Fase 8: Dashboard |
| Actividad | Desarrollo del tablero Shiny (v0.8.0) |
| Objetivo | Explorar serie, análisis temporal, evaluación y pronóstico de forma interactiva sin recalcular modelos |
| Cambios | config.R sube VERSION_PROYECTO a 0.8.0; no cambia ningún parámetro |
| Archivos | scripts/versiones/v0.8.0_dashboard.R; resultados/tablas/v0.8.0_01, _98 y _99 |
| Resultados | Tablero con 6 pestañas (resumen, serie histórica, análisis temporal, evaluación, pronóstico, documentación), descarga del pronóstico en CSV, enlaces directos por pestaña y 28 pruebas automáticas; solo lee resultados de v0.2.0 a v0.7.0 y se detiene con mensaje claro si falta algún archivo |
| Problemas | Ninguno |
| Soluciones | Ninguna |
| Estado | Completado |

## B042 — Corrección del arnés de pruebas del servidor durante el desarrollo

| Campo | Detalle |
|---|---|
| ID | B042 |
| Fecha | 2026-11-29 |
| Version | 0.8.0 |
| Fase | Fase 8: Dashboard |
| Actividad | Corrección del arnés de pruebas del servidor durante el desarrollo |
| Objetivo | Que las pruebas con shiny::testServer ejecuten el código de cada prueba dentro del módulo |
| Cambios | Solo el arnés de pruebas del propio v0.8.0 |
| Archivos | scripts/versiones/v0.8.0_dashboard.R |
| Resultados | 28 de 28 pruebas correctas |
| Problemas | En la primera corrida fallaron 6 pruebas del servidor con 'attempt to apply non-function' porque testServer evalúa la expresión en un entorno propio y la función auxiliar no podía usarlo |
| Soluciones | Se reescribe e$nombre como nombre dentro de la expresión antes de pasarla a testServer; no hubo error en los datos ni en el tablero |
| Estado | Completado |

## B043 — Revisión visual del tablero en un navegador real

| Campo | Detalle |
|---|---|
| ID | B043 |
| Fecha | 2026-11-29 |
| Version | 0.8.0 |
| Fase | Fase 8: Dashboard |
| Actividad | Revisión visual del tablero en un navegador real |
| Objetivo | Confirmar que cada pestaña se dibuja bien y sin errores de Shiny |
| Cambios | Ajustes visuales: color de la barra, alto automático de las tablas, eje secundario de volatilidad, formato de fechas, columnas de la tabla de horizontes clave, nota de nivel nominal en la cobertura |
| Archivos | documentacion/capturas_dashboard/v0.8.0_*.png |
| Resultados | 6 pestañas y 3 subpestañas sin errores de Shiny; el cambio de modelo en la pestaña de pronóstico actualiza gráfico y tablas |
| Problemas | Primeras capturas: tablas cortadas por altura fija, texto de la pestaña activa ilegible y eje secundario recortado; en el navegador de prueba dos archivos estáticos de los paquetes DT y plotly responden 404 sin afectar el contenido |
| Soluciones | Se corrigió con alto automático en las tablas, estilo propio de la barra y rango/formatos del eje; los dos 404 vienen de la instalación de paquetes del entorno de prueba y habrá que confirmar si aparecen en Windows |
| Estado | Completado |

## B044 — Regresión de v0.1.0 a v0.7.0 y reproducibilidad de v0.8.0

| Campo | Detalle |
|---|---|
| ID | B044 |
| Fecha | 2026-11-29 |
| Version | 0.8.0 |
| Fase | Fase 8: Dashboard |
| Actividad | Regresión de v0.1.0 a v0.7.0 y reproducibilidad de v0.8.0 |
| Objetivo | Confirmar que subir config.R a 0.8.0 no altera versiones anteriores y que el tablero es reproducible |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.1.0 a v0.8.0; resultados/tablas; resultados/pronosticos |
| Resultados | Se volvieron a ejecutar v0.1.0 a v0.7.0: 34 de 34 y 49 de 49 archivos de referencia idénticos (MD5); las 3 tablas de v0.8.0 son idénticas en dos corridas |
| Problemas | Ninguno |
| Soluciones | Ninguna |
| Estado | Completado |

## B045 — Prueba de v0.8.0 en la computadora Windows del usuario

| Campo | Detalle |
|---|---|
| ID | B045 |
| Fecha | 2026-11-29 |
| Version | 0.8.0 |
| Fase | Fase 8: Dashboard |
| Actividad | Prueba de v0.8.0 en la computadora Windows del usuario |
| Objetivo | Confirmar que el tablero abre en Windows con RStudio (requiere instalar shiny, bslib, plotly y DT, y haber ejecutado v0.2.0 a v0.7.0) |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.8.0_dashboard.R; documentacion/guia_dashboard.md |
| Resultados | Probado con R 4.3.3 en Linux; el usuario confirmó (29/11/2026) que el tablero abrió en su computadora Windows |
| Problemas | Ninguno |
| Soluciones | Ninguna |
| Estado | Completado |

## B046 — Script integrador del proyecto final (v1.0.0)

| Campo | Detalle |
|---|---|
| ID | B046 |
| Fecha | 2026-11-29 |
| Version | 1.0.0 |
| Fase | Fase 9: Proyecto final |
| Actividad | Script integrador del proyecto final (v1.0.0) |
| Objetivo | Reproducir todo el análisis, generar los informes y comprobar el conjunto de entregables |
| Cambios | config.R sube VERSION_PROYECTO a 1.0.0 y agrega la sección 9b (FINAL_EJECUTAR_PIPELINE, FINAL_RENDERIZAR_INFORMES, FINAL_ABRIR_INFORMES) |
| Archivos | scripts/versiones/v1.0.0_proyecto_final.R; scripts/funciones/funciones_informes.R; configuracion/config.R |
| Resultados | Script con reproducción opcional del pipeline v0.1.0 a v0.8.0, render de informes, inventario de 198 archivos, resumen de pruebas por versión y 30 pruebas finales |
| Problemas | Ninguno |
| Soluciones | Ninguna |
| Estado | Completado |

## B047 — Informes RMarkdown (exploratorio y final)

| Campo | Detalle |
|---|---|
| ID | B047 |
| Fecha | 2026-11-29 |
| Version | 1.0.0 |
| Fase | Fase 9: Proyecto final |
| Actividad | Informes RMarkdown (exploratorio y final) |
| Objetivo | Entregar los informes en RMarkdown, únicos .Rmd del proyecto, generados desde los resultados reales |
| Cambios | Ajustes tras la revisión visual: celdas vacías en blanco, fechas en dd/mm/aaaa, etiqueta de la partición con tilde y aclaración de la columna de comparación validación-prueba |
| Archivos | informes/informe_exploratorio.Rmd; informes/informe_final.Rmd; informes/*.html |
| Resultados | Informe exploratorio con los 14 gráficos y su interpretación; informe final con 12 secciones, 14 gráficos y cifras recalculadas desde las tablas; HTML autocontenido de unos 4 MB cada uno |
| Problemas | En la primera versión del informe final la columna 'Se confirma en prueba' mostraba 'Sí' para modelos peores que el Naive (significaba que el resultado coincidía en las dos particiones, no que mejoraran) |
| Soluciones | Se reemplazó por 'Puntaje < 1 en validación' y 'en prueba' con una nota que aclara que no equivale a significancia estadística |
| Estado | Completado |

## B048 — Reproducción completa del pipeline y regresión

| Campo | Detalle |
|---|---|
| ID | B048 |
| Fecha | 2026-11-29 |
| Version | 1.0.0 |
| Fase | Fase 9: Proyecto final |
| Actividad | Reproducción completa del pipeline y regresión |
| Objetivo | Confirmar que todo el análisis se reproduce desde cero con resultados idénticos |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v0.1.0 a v1.0.0; resultados/tablas; resultados/pronosticos; datos/procesados |
| Resultados | Con FINAL_EJECUTAR_PIPELINE = TRUE se ejecutaron v0.1.0 a v0.8.0 en sesiones limpias en 58 segundos: todos los CSV de resultados idénticos byte a byte (MD5); 34 de 34 y 49 de 49 archivos de referencia anteriores idénticos; 30 de 30 pruebas finales correctas |
| Problemas | Ninguno |
| Soluciones | Ninguna |
| Estado | Completado |

## B049 — Correcciones durante el desarrollo del script final

| Campo | Detalle |
|---|---|
| ID | B049 |
| Fecha | 2026-11-29 |
| Version | 1.0.0 |
| Fase | Fase 9: Proyecto final |
| Actividad | Correcciones durante el desarrollo del script final |
| Objetivo | Dejar constancia de errores menores hallados al probar v1.0.0 |
| Cambios | Solo el propio v1.0.0 |
| Archivos | scripts/versiones/v1.0.0_proyecto_final.R |
| Resultados | 28 de 30 y luego 30 de 30 pruebas |
| Problemas | Dos pruebas fallaban por errores del propio script: el tipo de archivo se asignaba con mayúsculas y los scripts quedaban como 'otro', y la búsqueda de títulos de sección fallaba porque el HTML parte los títulos largos en dos líneas |
| Soluciones | Se corrigió la asignación de tipos con minúsculas y se normalizaron los espacios antes de buscar los títulos; no hubo errores en datos ni informes |
| Estado | Completado |

## B050 — Prueba de v1.0.0 en la computadora Windows del usuario

| Campo | Detalle |
|---|---|
| ID | B050 |
| Fecha | 2026-11-29 |
| Version | 1.0.0 |
| Fase | Fase 9: Proyecto final |
| Actividad | Prueba de v1.0.0 en la computadora Windows del usuario |
| Objetivo | Confirmar que el script final y los informes se generan en Windows con RStudio (requiere instalar rmarkdown y knitr; Pandoc viene con RStudio) |
| Cambios | Ninguno |
| Archivos | scripts/versiones/v1.0.0_proyecto_final.R; informes/*.Rmd |
| Resultados | Probado con R 4.3.3 y Pandoc 3.1.3 en Linux; falta la corrida en Windows |
| Problemas | Pendiente de ejecución por el usuario |
| Soluciones | Seguir manual_ejecucion.md y reportar cualquier mensaje de error |
| Estado | En revisión |

## B051 — Instrucciones de ejecución en el README

| Campo | Detalle |
|---|---|
| ID | B051 |
| Fecha | 2026-11-29 |
| Version | 1.0.0 |
| Fase | Fase 9: Proyecto final |
| Actividad | Instrucciones de ejecución en el README |
| Objetivo | Que el README explique cómo ejecutar el proyecto completo |
| Cambios | Nueva sección 'Cómo ejecutar el proyecto' (preparación, opción rápida con un solo script, opción paso a paso con resultados esperados, parámetros y problemas frecuentes) |
| Archivos | README.md |
| Resultados | README con guía de ejecución completa; no cambia código ni resultados |
| Problemas | Ninguno |
| Soluciones | Ninguna |
| Estado | Completado |

## B052 — README simplificado para ver solo el resultado final

| Campo | Detalle |
|---|---|
| ID | B052 |
| Fecha | 2026-11-29 |
| Version | 1.0.0 |
| Fase | Fase 9: Proyecto final |
| Actividad | README simplificado para ver solo el resultado final |
| Objetivo | Que el usuario pueda abrir informes y tablero sin repetir el análisis |
| Cambios | La sección de ejecución se reemplaza por 'Cómo ver el proyecto final (parte visual)': 10 paquetes, informe final HTML, regenerar con v1.0.0 (FINAL_EJECUTAR_PIPELINE=FALSE), tablero v0.8.0 y problemas frecuentes |
| Archivos | README.md; documentacion/manual_ejecucion.md |
| Resultados | README centrado en la parte visual; no cambia código ni resultados |
| Problemas | La opción rápida anterior (pipeline=TRUE) falló en Windows con R 4.6 y ggplot2 4.x (ver B053) |
| Soluciones | Se quitó la opción rápida del README; el pipeline completo queda como opcional en el manual |
| Estado | Completado |

## B053 — Incidencia al reproducir v0.3.0 en Windows (R 4.6.2, ggplot2 4.x)

| Campo | Detalle |
|---|---|
| ID | B053 |
| Fecha | 2026-11-29 |
| Version | 0.3.0 |
| Fase | Fase 3: Exploración |
| Actividad | Incidencia al reproducir v0.3.0 en Windows (R 4.6.2, ggplot2 4.x) |
| Objetivo | Encontrar la causa del error en el gráfico 10 (mapa de calor de correlaciones) |
| Cambios | Ninguno todavía; se entregó aparte el script diagnostico_ggplot2.R (no es una versión ni forma parte del ZIP) |
| Archivos | scripts/versiones/v0.3.0_exploracion.R |
| Resultados | Error 'no applicable method for @ applied to an object of class NULL' (validación S7 de ggplot2 4.x). Pruebas del proyecto hechas con ggplot2 3.4.4; no se pudo reproducir en el entorno de desarrollo |
| Problemas | Causa exacta aún desconocida |
| Soluciones | Pendiente: el usuario ejecuta el script de diagnóstico; la corrección irá en un nuevo script v0.3.1 sin sobrescribir v0.3.0 |
| Estado | En revisión |
