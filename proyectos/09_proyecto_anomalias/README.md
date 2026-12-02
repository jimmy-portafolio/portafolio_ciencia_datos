# Detección de anomalías en R

Proyecto de detección de anomalías sobre `dataset_limpio.csv` (5.032 boletas de un cuestionario de uso de internet), con varios métodos, un consenso entre ellos, validación con anomalías sintéticas, un dashboard interactivo, un informe y una bitácora con el script de cada versión.

> **Ninguna fila se elimina.** Los métodos solo marcan filas para revisión. El significado del valor 55 en megas (54,3 % de las filas) no está confirmado.

## 1. Cómo empezar

1.  Abre **`proyecto_anomalias.Rproj`** con RStudio (así `here::here()` encuentra la carpeta raíz).

2.  Instala los paquetes que falten:

    ``` r
    install.packages(c("here", "readr", "dplyr", "tidyr", "ggplot2", "scales", "stringr",
                       "robustbase", "mclust", "rrcov", "dbscan", "cluster", "MASS",
                       "shiny", "bslib", "plotly", "DT", "commonmark",
                       "rmarkdown", "knitr"))
    ```

3.  Ejecuta todo el proyecto: `source("scripts/00_ejecutar_todo.R")` (antes revisa tu instalación de R; si algo falta o falla, te dice qué).

4.  Abre el dashboard: `shiny::runApp("dashboard")` o abre `ejecutar_dashboard.R`.

Para generar el informe en Word necesitas **pandoc** (RStudio lo trae incluido).

## 2. Qué contiene cada carpeta

| Carpeta o archivo | Contenido |
|----|----|
| `R/` | Configuración (`00_config.R`) y funciones (`utils_*.R`). |
| `scripts/` | Un script por versión (`v01` a `v11.4`), `00_verificar_entorno.R` (revisa paquetes y dibuja una prueba de cada tipo de gráfico) y `00_ejecutar_todo.R` (revisa el entorno y corre v01 a v09 y v11.4, en orden; v10 y v11 a v11.3 ya están completas y la v11.4 regenera el informe final). |
| `data/raw/` | Dataset original, solo lectura. |
| `data/processed/` | Datos preparados y escenarios E1, E2 y E3. |
| `outputs/tablas/`, `figuras/`, `modelos/` | Resultados de cada versión. |
| `outputs/anomalias_consenso.csv` | **Resultado final**: una fila por boleta con puntuaciones, votos y nivel de confianza. |
| `bitacora/` | `bitacora.csv`, `BITACORA.md` y `versiones/` con una copia inmutable del script de cada versión. |
| `dashboard/` | Aplicación Shiny autosuficiente (datos, figuras y bitácora dentro). |
| `informe/` | **Informe final (v11):** `informe_final.Rmd`, `plantilla_final.docx` y el informe generado `informe_final.docx` y `.html`, con la estructura completa pedida y el código en el Anexo F. También el informe de 10 secciones de la v10 (`informe.Rmd`, `informe_anomalias.docx`), que se conserva por trazabilidad. |

## 3. Versiones

| Versión | Contenido |
|----|----|
| v01 | Configuración, carga y diagnóstico |
| v02 | Exploración y preparación (escenarios E1, E2, E3) |
| v03 | Atípicos univariados |
| v04 | Mahalanobis (clásica y robusta) |
| v05 | Mezclas gaussianas |
| v06 | LOF |
| v07 / v07.1 | Contextuales y colectivas / corrección del tamaño de los modelos |
| v08 | Consenso y validación con anomalías sintéticas |
| v09 | Dashboard Shiny |
| v10 | Informe, README y ejecución completa |
| v11 | Informe final con la estructura pedida, curvas ROC/PR, falsos positivos/negativos y código en anexo (`scripts/v11_informe_final.R`, se ejecuta aparte después de v01 a v10) |
| v11.1 | Corrección: el índice del Word trae ya la lista de secciones (`scripts/v11_1_indice_estatico.R`) |
| v11.2 | Capturas de pantalla del dashboard en el informe (`scripts/v11_2_dashboard_informe.R`; las capturas se toman con `scripts/v11_2_capturas_dashboard.py` si se define `V11_2_CAPTURAR=si`) |
| v11.3 | Anexo G del informe con el repositorio de GitHub y cómo subir el proyecto (`scripts/v11_3_github_informe.R`) |
| v11.4 | Compatibilidad con ggplot2 4.x (barra de color), verificación de entorno y ejecución completa en orden (`scripts/v11_4_compatibilidad.R`, `scripts/00_verificar_entorno.R`) |

Cada versión se registra con `registrar_version()`: copia inmutable del script, huella md5, cambios, decisiones, parámetros, resultados y problemas. **Las versiones no se sobrescriben**: una corrección se registra como versión nueva (por ejemplo `v07.1`). Para comprobar que nada cambió:

``` r
source("R/00_config.R"); source("R/utils_bitacora.R")
verificar_bitacora()
```

## 4. Cómo leer el resultado

`outputs/anomalias_consenso.csv` tiene, por fila, seis puntuaciones (0 a 1), siete votos (`voto_*`) y el nivel de confianza:

| Nivel   | Criterios que marcan la fila |
|---------|------------------------------|
| alta    | 3 o más                      |
| media   | 2                            |
| baja    | 1                            |
| ninguna | 0                            |

Los siete criterios son: univariado, Mahalanobis, GMM, LOF, contextual, coherencia y colectiva. El nivel es una **prioridad de revisión**, no un veredicto: una anomalía puede ser un dato válido pero raro.

## 5. Reglas del proyecto

- **Una sola semilla** (`SEMILLA <- 123`) en `R/00_config.R`.
- **Rutas relativas** con `here::here()`; nunca rutas absolutas.
- **Nada se elimina**: los métodos marcan, no borran.
- **Las cifras salen del código**: las tablas y el informe se regeneran al volver a ejecutar.
- **Los límites se anotan** en la bitácora (sección «Problemas encontrados»).

## 6. Límites conocidos

- No hay etiquetas reales de anomalías: la validación usa anomalías sintéticas diseñadas por el autor.
- Las filas reales con anomalías verdaderas cuentan como falsos positivos en la validación, así que la precisión medida es un mínimo.
- LOF con distancia de Gower rindió casi como el azar en la validación sintética: detecta otro tipo de rareza.
- El significado del 55 en `q039` (megas) y el origen del dataset no están documentados.
- El dashboard y el informe se probaron en Linux; en Windows pueden verse pequeñas diferencias.

## 7. Reproducibilidad

El entorno de cada versión está en `bitacora/versiones/vNN_sessioninfo.txt`. Todo se probó con R 4.3.3.

Si abres el informe en Word, al abrirlo te pedirá actualizar los campos: acepta, para que se genere el índice.

## Subir el proyecto a GitHub

1.  Crea un repositorio vacío en github.com (sin README ni .gitignore).
2.  En una terminal, dentro de esta carpeta: `git init`, `git add .`, `git commit -m "Proyecto de detección de anomalías"`, `git branch -M main`, `git remote add origin https://github.com/USUARIO/proyecto_anomalias.git` y `git push -u origin main`.
3.  GitHub pide un token de acceso personal (no la contraseña) o usa GitHub Desktop.
4.  Revisa antes si puedes publicar `data/raw/dataset_limpio.csv`; si no estás seguro, crea el repositorio privado.
5.  Escribe la dirección del repositorio en `repositorio:` al comienzo de `informe/informe_final.Rmd` y vuelve a generar el informe.

## Si aparece un error al dibujar gráficos

Ejecuta `source(here::here("scripts", "00_verificar_entorno.R"))`: muestra la versión de R, qué paquetes faltan y qué tipo de gráfico no se dibuja. Un caso conocido: **ggplot2 4.0.4 compilado para R 4.6.2 usado con R 4.6.1** no dibuja la barra de color continua (`no applicable method for '@' applied to an object of class "NULL"`). El proyecto lo detecta y usa una leyenda por pasos equivalente (los resultados no cambian). La solución de fondo es actualizar R y reinstalar los paquetes: `install.packages(c("ggplot2", "scales", "S7"))`.
