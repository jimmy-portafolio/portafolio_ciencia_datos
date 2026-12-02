------------------------------------------------------------------------

editor_options: markdown: wrap: sentence ---

# Análisis, modelado y pronóstico de series de tiempo del dólar oficial y paralelo en Bolivia

**Versión actual:** 1.0.0 — proyecto final integrado · **Estado:** completo (v0.1.0 a v1.0.0)

Proyecto académico y analítico de ciencia de datos, construido solo con **R y RStudio**. Los pronósticos son estimaciones estadísticas y **no garantizan** el comportamiento futuro del mercado.

## Objetivo

Analizar el comportamiento histórico del dólar oficial y paralelo de Bolivia, identificar tendencias, patrones y cambios estructurales, comparar modelos de series de tiempo y generar pronósticos con intervalos de incertidumbre, culminando en un dashboard interactivo local.

## Dataset

`datos/originales/dolar-blue-bolivia-historico.csv` — 84.181 registros, del 21/07/2024 al 27/11/2026, aproximadamente cada 15 minutos. El archivo original **nunca se modifica**. El proyecto usa encabezados **en español**:

| Original        | En el proyecto    |
|-----------------|-------------------|
| `datetime`      | `fecha_hora`      |
| `official_buy`  | `oficial_compra`  |
| `official_sell` | `oficial_venta`   |
| `blue_buy`      | `paralelo_compra` |
| `blue_sell`     | `paralelo_venta`  |

Detalles en `documentacion/diccionario_datos.md`.

## Tecnologías

Solo **R y RStudio en Windows**. Paquetes: readr, dplyr, tidyr, lubridate, ggplot2, scales, tseries, forecast, strucchange, shiny, bslib, plotly, DT, rmarkdown y knitr (Pandoc viene con RStudio).

## Estructura de carpetas

```         
Proyecto_Series_Tiempo_Dolar_Bolivia/
├── Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj
├── README.md
├── configuracion/        config.R (parámetros generales) y parametros_modelos.R (modelos y regla de evaluación, desde v0.5.0)
├── datos/
│   ├── originales/       CSV original (intocable)
│   └── procesados/       datos limpios y serie temporal (desde v0.2.0)
├── scripts/
│   ├── versiones/        un script independiente por versión (nunca se sobrescriben)
│   └── funciones/        funciones_informes.R (compartidas por los informes)
├── dashboard/            reservada (el tablero se abre con scripts/versiones/v0.8.0_dashboard.R)
├── resultados/           graficos/ tablas/ modelos/ pronosticos/
├── informes/             informe_exploratorio.Rmd e informe_final.Rmd, con su HTML generado
├── bitacora/             bitacora_proyecto.csv / .md, historial_versiones.md
└── documentacion/        diccionario, metodología, manuales, guía del tablero e informes de cada etapa
```

## Cómo ver el proyecto final (parte visual)

Solo se necesita **Windows, R (4.1 o superior) y RStudio**. No hace falta volver a ejecutar todo el análisis: los resultados ya vienen calculados dentro del ZIP.

### 1. Preparación (una sola vez)

1.  Descomprima `Proyecto_Series_Tiempo_Dolar_Bolivia.zip` en una carpeta sencilla (por ejemplo `C:\Proyectos\`). No cambie los nombres de las carpetas.

2.  En RStudio elija **File \> Open Project…** y seleccione **`Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj`**. Es importante abrirlo así para que R trabaje desde la carpeta correcta.

3.  En la **Console** copie y ejecute (instala solo lo necesario para ver el resultado final):

    ``` r
    install.packages(c("readr", "dplyr", "tidyr", "lubridate",
                       "shiny", "bslib", "plotly", "DT",
                       "rmarkdown", "knitr"))
    ```

### 2. Ver el informe final

- **Sin usar R:** abra con doble clic `informes/informe_final.html` (se abre en el navegador). Ya viene generado, con gráficos, tablas, pronóstico y conclusiones.
- **Regenerarlo:** abra `scripts/versiones/v1.0.0_proyecto_final.R` y presione **Source** (**Ctrl + Shift + S**). En unos segundos vuelve a crear los dos informes HTML, corre las pruebas finales y abre el informe. Resultado esperado al final de la Console: `Pruebas de funcionamiento: 30 de 30 correctas`.

> Verifique que en `configuracion/config.R` (sección 9b) diga `FINAL_EJECUTAR_PIPELINE <- FALSE`. Ese es el valor normal: usa los resultados ya calculados.

### 3. Ver el tablero interactivo (dashboard)

1.  Abra `scripts/versiones/v0.8.0_dashboard.R` y presione **Source** (**Ctrl + Shift + S**).
2.  Se ejecutan las pruebas (`28 de 28 correctas`) y se abre el tablero en el navegador, con 6 pestañas: resumen, serie histórica, análisis, modelos, pronóstico y descargas.
3.  Para cerrarlo, presione el botón rojo **Stop** de la Console.

Guía de uso del tablero: `documentacion/guia_dashboard.md`.

### 4. Problemas frecuentes

| Problema | Solución |
|----|----|
| `No se encontró 'configuracion/config.R'` | Abra el proyecto con el archivo `.Rproj` (File \> Open Project…) |
| `Faltan paquetes: …` | Ejecute `install.packages("nombre_del_paquete")` con los que indica el mensaje |
| `No se encontró Pandoc` | Ejecute desde RStudio (incluye Pandoc) |
| Letras raras (Ã¡, Ã©) en el código | **File \> Reopen with Encoding… \> UTF-8** |
| El tablero no se abre solo | Copie en el navegador la dirección `http://127.0.0.1:XXXX` que aparece en la Console |

### 5. Volver a calcular todo desde cero (opcional)

No es necesario para ver el resultado final. El orden de ejecución de los 9 scripts está en `documentacion/manual_ejecucion.md`.

**Aviso conocido:** con R 4.6 y ggplot2 4.x, el script `v0.3.0_exploracion.R` se detiene en el gráfico 10 (mapa de calor de correlaciones). Está en diagnóstico (bitácora B053). No afecta los informes ni el tablero, que usan los resultados ya generados.

## Resultados disponibles

**v0.1.0 — Auditoría** - `documentacion/informe_auditoria.md` — conclusiones y recomendaciones. - `resultados/tablas/v0.1.0_*.csv` (23 tablas) y `resultados/graficos/v0.1.0_*.png` (10 gráficos). - Hallazgos principales: dólar oficial constante hasta el 27/06/2026; inversión permanente de compra/venta del paralelo el 29/04/2026; frecuencia no perfectamente regular (mayo 2025 y abril 2026); un registro en cero el 02/06/2026.

**v0.2.0 — Limpieza** - `documentacion/informe_limpieza.md` — decisiones documentadas. - `datos/procesados/datos_limpios.csv` (84.181 registros, ninguno eliminado, con marcas de calidad), `serie_temporal.csv` (serie diaria principal: 860 días, 858 usables) y `serie_horaria.csv` (sensibilidad). - Variable objetivo: `paralelo_punto_medio`; frecuencia diaria; agregación por mediana.

**v0.3.0 — Análisis exploratorio** - `documentacion/informe_exploratorio.md` — interpretación en lenguaje sencillo de cada uno de los 14 gráficos, con límites declarados. - `resultados/tablas/v0.3.0_*.csv` (13 tablas más pruebas y paquetes) y `resultados/graficos/v0.3.0_*.png` (14 gráficos). - Hallazgos principales: el oficial fue constante 705 de 858 días; el paralelo hizo un máximo de 17,83 (15/05/2025) y un mínimo de 8,985 (29/01/2026); la brecha media fue 65 % con el oficial fijo y 0,8 % con el oficial variable; los cambios diarios tienen colas largas (curtosis 30,4) y la volatilidad no es constante (3 episodios de alta volatilidad). Son descripciones, no explicaciones de causas.

**v0.4.0 — Análisis estadístico temporal** - `documentacion/informe_temporal.md` — interpretación en lenguaje sencillo de cada uno de los 11 gráficos y de las tablas, implicaciones para el modelado y límites. - `resultados/tablas/v0.4.0_*.csv` (13 tablas más pruebas y paquetes) y `resultados/graficos/v0.4.0_*.png` (11 gráficos). - Hallazgos principales (entrenamiento, 601 días): el nivel no es estacionario y su primera diferencia sí (d = 1); la memoria de los cambios es corta (rezago 1 = 0,31); la estacionalidad en el nivel es casi nula (fuerza 0,015) aunque el tamaño de los cambios difiere por día de la semana; la volatilidad se agrupa y las colas son muy pesadas (curtosis en exceso 23,7). Son propiedades estadísticas, no explicaciones de causas.

**v0.5.0 — Modelado** - `documentacion/informe_modelado.md` — modelos ajustados, decisiones, interpretación de los 7 gráficos, diagnóstico de residuos, implicaciones para la evaluación y límites. - `resultados/tablas/v0.5.0_*.csv` (9 tablas más pruebas y paquetes), `resultados/graficos/v0.5.0_*.png` (7 gráficos) y `resultados/modelos/v0.5.0_modelos_entrenamiento.rds`. - Hallazgos principales (ajuste con el entrenamiento, 601 días): ARIMA(0,1,2) en Bs y ARIMA(0,1,1) en logaritmo; ETS(M,Ad,N); el SARIMA con parte estacional semanal no mejora (ΔAICc +2,0). Los residuos del ARIMA no tienen autocorrelación, pero su varianza se agrupa y las colas son pesadas. El error dentro de la muestra del ARIMA (0,1445 Bs) es 5,6 % menor que el del Naive, **lo que no es evaluación de pronóstico**: eso se hace en la v0.6.0 con validación y prueba.

**v0.6.0 — Evaluación** - `documentacion/informe_evaluacion.md` — método (origen móvil), métricas, Diebold-Mariano, cobertura, selección con regla declarada de antemano, interpretación de los 7 gráficos y límites. - `resultados/tablas/v0.6.0_*.csv` (10 tablas más pruebas y paquetes) y `resultados/graficos/v0.6.0_*.png` (7 gráficos). - Hallazgos principales: en validación (128 días) ningún modelo supera al Naive de forma significativa, por lo que **el modelo recomendado es el Naive**. En la prueba (129 días, evaluada una sola vez), ARIMA/SARIMA mejoran al Naive solo a 1 día (RMSE 0,130 frente a 0,147 Bs, p = 0,04); a 7, 14 y 30 días no hay diferencia. ETS no mantuvo su leve ventaja de validación. Las medias móviles y el Naive estacional son peores. Son resultados estadísticos y orientativos, no explicaciones de causas ni consejo financiero.

**v0.7.0 — Pronóstico** - `documentacion/informe_pronostico.md` — pronóstico a 30 días, decisión del modelo, interpretación de los 5 gráficos, límites y cuidados. - `resultados/pronosticos/v0.7.0_*.csv` (principal, alternativa y todos los modelos), `resultados/tablas/v0.7.0_*.csv` (4 tablas más pruebas y paquetes) y `resultados/graficos/v0.7.0_*.png` (5 gráficos). - Resultado principal: último dato 12,040 Bs (26/11/2026). Modelo principal Naive (recomendado por la evaluación): 12,040 Bs en todo el horizonte; intervalo del 95 % a 30 días (26/12/2026) de 10,29 a 13,79 Bs. Alternativa ARIMA(0,1,2): 12,036 Bs, de 9,88 a 14,19 Bs. Es un pronóstico estadístico con incertidumbre, **no** una garantía ni una recomendación financiera.

**v0.8.0 — Dashboard** - `documentacion/guia_dashboard.md` — cómo abrirlo, qué muestra cada pestaña, cómo leerlo y sus límites. - `documentacion/capturas_dashboard/v0.8.0_*.png` (7 capturas) y `resultados/tablas/v0.8.0_*.csv` (inventario, paquetes y 28 pruebas). - Resultado: el tablero muestra la serie (último dato 12,040 Bs el 26/11/2026), el análisis temporal, la evaluación (modelo recomendado: Naive) y el pronóstico a 30 días con su intervalo del 95 %.

**v1.0.0 — Proyecto final** - `informes/informe_final.html` — informe integrado de 12 secciones (resumen ejecutivo, datos y auditoría, limpieza, exploración, análisis temporal, modelado, evaluación, pronóstico, tablero, decisiones y limitaciones, reproducibilidad y conclusiones). - `informes/informe_exploratorio.html` — los 14 gráficos de la exploración con su interpretación. Los `.Rmd` que los generan están en la misma carpeta. - `resultados/tablas/v1.0.0_*.csv` — inventario de 198 entregables, pruebas por versión y 30 pruebas finales. - Resultado: todo el análisis se reproduce desde cero en \~1 minuto con resultados idénticos byte a byte.

## Dashboard

*Dashboard de Análisis y Pronóstico del Dólar en Bolivia* (v0.8.0), en Shiny, ejecutable localmente: `scripts/versiones/v0.8.0_dashboard.R` con **Source** en RStudio. Seis pestañas: resumen, serie histórica, análisis temporal, evaluación de modelos, pronóstico (con descarga en CSV) y documentación. No recalcula modelos: lee los resultados de v0.2.0 a v0.7.0.

- Guía de uso: `documentacion/guia_dashboard.md`. Capturas: `documentacion/capturas_dashboard/`.
- Antes de abrirlo se ejecutan 28 pruebas automáticas; si una falla, no se abre.
- Estado: probado con R 4.3.3 en Linux; el usuario confirmó que abre en su computadora Windows.

## Control de versiones y bitácora

Cada versión tiene su script en `scripts/versiones/` y queda registrada en `bitacora/` (`bitacora_proyecto.csv`, `bitacora_proyecto.md`, `historial_versiones.md`). La bitácora es acumulativa: no se borran registros.
