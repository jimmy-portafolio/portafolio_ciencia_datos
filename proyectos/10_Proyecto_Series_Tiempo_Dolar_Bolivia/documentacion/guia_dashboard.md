# Guía del tablero (versión 0.8.0)

**Dashboard de Análisis y Pronóstico del Dólar en Bolivia** — aplicación Shiny que se abre en su navegador, en su propia computadora. No necesita Internet y **no recalcula modelos**: muestra los resultados que ya generaron las versiones 0.2.0 a 0.7.0.

## 1. Antes de abrirlo (una sola vez)

1. Instale los cuatro paquetes nuevos en la **Console** de RStudio:

   ```r
   install.packages(c("shiny", "bslib", "plotly", "DT"))
   ```

2. Compruebe que las etapas anteriores ya se ejecutaron (el tablero lee sus archivos): `v0.2.0_limpieza.R`, `v0.3.0_exploracion.R`, `v0.4.0_analisis_temporal.R`, `v0.5.0_modelado.R`, `v0.6.0_evaluacion.R` y `v0.7.0_pronostico.R`. Si falta algo, el tablero se detiene y le dice cuál archivo falta y qué script ejecutar.

## 2. Cómo abrirlo

1. **File > Open Project…** y abra `Proyecto_Series_Tiempo_Dolar_Bolivia.Rproj`.
2. En el panel **Files** abra `scripts` → `versiones` → **`v0.8.0_dashboard.R`**.
3. Presione **Source** (**Ctrl + Shift + S**).
4. En la **Console** verá los pasos `[1/6]` … `[6/6]` y `Pruebas de funcionamiento: 28 de 28 correctas`. Después se abre el navegador con el tablero (si no se abre solo, copie en el navegador la dirección `http://127.0.0.1:XXXX` que aparece en la Console).
5. Para cerrarlo: botón rojo **Stop** de la Console.

**Resultado esperado en la Console (R 4.3.3, Linux):**
- `Serie: 858 días (22/07/2024 a 26/11/2026) | pronóstico: 30 días | principal: Naive | alternativa: ARIMA`
- `Pruebas de funcionamiento: 28 de 28 correctas`
- `Último dato: 26/11/2026 = 12,040 Bs por USD`

Si las pruebas fallan, el tablero **no se abre** (se detiene a propósito) y muestra cuál falló: copie el mensaje completo y envíemelo.

## 3. Qué hay en cada pestaña

| Pestaña | Qué muestra | Controles |
|---|---|---|
| **Resumen** | Cuatro indicadores (último paralelo, oficial y brecha, pronóstico a 30 días con su intervalo, variación reciente), el gráfico de los últimos 180 días con el pronóstico, y un texto en palabras simples | Ninguno |
| **Serie histórica** | Compra, venta y punto medio del paralelo; compra y venta del oficial; brecha paralelo-oficial; resumen del rango | Series, rango de fechas, escala logarítmica, líneas de fin de entrenamiento y validación, media móvil y su ventana |
| **Análisis temporal** | Cambios diarios con volatilidad móvil; autocorrelación de los cambios; tamaño del cambio por día de la semana; pruebas de estacionariedad y quiebres de la v0.4.0 | Base (entrenamiento o toda la serie), ventana de volatilidad, rezagos |
| **Evaluación de modelos** | Tabla de selección (regla fijada antes de evaluar), error según el horizonte, cobertura de los intervalos, prueba de Diebold-Mariano | Partición (validación o prueba), métrica, modelos, horizontes |
| **Pronóstico** | Pronóstico de cualquiera de los 9 modelos con su intervalo, comparación con la alternativa, tabla de valores y de horizontes clave, **descarga en CSV** | Modelo, horizonte (1 a 30), días de historia, comparar, botón de descarga |
| **Documentación** | Qué es el tablero, límites y la bitácora acumulativa del proyecto | Buscador y filtros de la tabla |

Sugerencias de uso:
- En los gráficos: arrastre para acercar, doble clic para volver, pase el cursor para ver el valor exacto.
- Las tablas se ordenan haciendo clic en el encabezado y se pueden buscar.
- Enlace directo a una pestaña (útil para capturas): `http://127.0.0.1:XXXX/?pestana=pronostico` (valores: `resumen`, `serie`, `temporal`, `evaluacion`, `pronostico`, `documentacion`).

## 4. Cómo leer lo principal

- **Pronóstico plano del Naive.** El modelo principal es el Naive (repite el último valor, 12,040 Bs). No significa que se espere que nada cambie: significa que, con lo observado, ningún modelo mostró de forma consistente una mejora sobre el Naive a 7 días o más. El intervalo del 95 % (de 10,29 a 13,79 Bs a 30 días) es lo que comunica la incertidumbre.
- **Alternativa ARIMA.** Es el mejor modelo en validación por puntaje, pero su ventaja es pequeña y solo a 1 día; por eso es la alternativa y no el principal.
- **Cobertura.** Un intervalo del 95 % debería contener el valor real alrededor del 95 % de las veces. En la pestaña de evaluación puede ver si los intervalos de cada modelo se acercaron a ese nivel por horizonte.
- **Autocorrelación.** En el entrenamiento, el cambio de un día se parece algo al del día anterior (rezago 1 ≈ 0,31) y casi nada a los demás. Las barras rojas pasan las bandas de azar (±1,96/√n).
- **Dólar oficial.** Fue fijo (6,96) hasta el 27/06/2026 y variable después; por eso los análisis del oficial tienen pocos días de variación y no se pronostica.

## 5. Límites

- El pronóstico es **estadístico**, con incertidumbre; no es una garantía ni una recomendación para comprar o vender divisas.
- El tablero **no explica causas** económicas ni políticas.
- Los intervalos usan la variabilidad de toda la historia; si los días recientes siguen tranquilos, serán conservadores.
- Los datos terminan el 26/11/2026 (el 27/11/2026 es un día parcial y se excluye).

## 6. Cómo actualizar con datos nuevos

1. Reemplace el CSV en `datos/originales/` (mismo nombre) o cambie el nombre en `config.R`.
2. Ejecute en orden `v0.2.0` → `v0.3.0` → `v0.4.0` → `v0.5.0` → `v0.6.0` → `v0.7.0` y por último `v0.8.0_dashboard.R`.
3. Revise la bitácora: si el modelo recomendado cambia, queda registrado en `v0.7.0_01_decision_modelo.csv`.

## 7. Parámetros del tablero (`configuracion/config.R`, sección del dashboard)

| Parámetro | Uso |
|---|---|
| `DASHBOARD_TITULO` | Título de la barra superior |
| `DASHBOARD_TEMA_BOOTSTRAP` | Tema de Bootstrap (por defecto `"flatly"`) |
| `DASHBOARD_COLOR_PRIMARIO` | Color principal (por defecto `#1B4F72`) |
| `DASHBOARD_ABRIR_NAVEGADOR` | `TRUE` abre el navegador automáticamente |

Variables de entorno opcionales: `DASHBOARD_PUERTO` (puerto fijo) y `DASHBOARD_LANZAR=1` (abrir el tablero también al ejecutar con `Rscript`; en RStudio con **Source** se abre siempre).

## 8. Problemas frecuentes

| Mensaje o síntoma | Solución |
|---|---|
| `Faltan paquetes: …` | Ejecute `install.packages(c("shiny", "bslib", "plotly", "DT"))` |
| `Faltan archivos de etapas anteriores: …` | Ejecute los scripts que se indican en el mensaje, en orden |
| `Fallaron N prueba(s): …` | Copie el mensaje completo y envíemelo; el tablero no se abre a propósito |
| El navegador no se abre | Copie la dirección `http://127.0.0.1:…` de la Console y péguela en su navegador |
| `Address already in use` | Cierre el tablero anterior con **Stop** o defina otro puerto con `Sys.setenv(DASHBOARD_PUERTO = "7392")` |
| Los gráficos tardan en aparecer | Es normal la primera vez (1 a 3 segundos); si siguen en blanco, recargue la página (F5) |

## 9. Capturas de referencia

En `documentacion/capturas_dashboard/` hay una captura de cada pestaña tomada con el tablero en funcionamiento (`v0.8.0_resumen.png`, `v0.8.0_serie.png`, `v0.8.0_temporal.png`, `v0.8.0_temporal_autocorrelacion.png`, `v0.8.0_evaluacion.png`, `v0.8.0_pronostico.png`, `v0.8.0_documentacion.png`).

## 10. Verificación realizada

- 28 pruebas automáticas (datos, gráficos y servidor con `shiny::testServer`), incluidas la coincidencia de la autocorrelación con la tabla de la v0.4.0, la del modelo principal con el recomendado por la v0.6.0 y que el tablero **no modifica** ningún archivo de las etapas anteriores (MD5).
- Revisión visual en un navegador real: 6 pestañas y 3 subpestañas sin errores de Shiny, y cambio de modelo en vivo.
- Regresión: al subir `VERSION_PROYECTO` a 0.8.0, las versiones v0.1.0 a v0.7.0 se volvieron a ejecutar y sus resultados son idénticos byte a byte.
- Las pruebas automáticas se hicieron con R 4.3.3 en Linux; el usuario confirmó (29/11/2026) que el tablero abre en su computadora con Windows.
