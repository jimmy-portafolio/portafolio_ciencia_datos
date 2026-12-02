# Manual de instalación (Windows)

**Versión:** 0.1.0 · Solo necesita R, RStudio y unos paquetes de R. No se usa Python, Power BI, Tableau ni SQL.

## 1. Instalar R

1. Descargue **R para Windows** desde CRAN (https://cran.r-project.org → *Download R for Windows* → *base*).
2. Ejecute el instalador y acepte las opciones por defecto.
3. Versión recomendada: **R 4.3 o superior** (mínimo R 4.1, porque el código usa el operador `|>`).

## 2. Instalar RStudio

1. Descargue **RStudio Desktop** (gratuito) desde https://posit.co/download/rstudio-desktop/
2. Ejecute el instalador con las opciones por defecto.

> No necesita instalar *Rtools* para esta versión: los paquetes se instalan ya compilados.

## 3. Copiar el proyecto

1. Descomprima `Proyecto_Series_Tiempo_Dolar_Bolivia.zip` en una carpeta **corta y sencilla**, por ejemplo `C:\Proyectos\`.
2. Evite carpetas sincronizadas con OneDrive o rutas muy largas; a veces causan errores al guardar archivos.
3. Verifique que existe el archivo `datos\originales\dolar-blue-bolivia-historico.csv`.

## 4. Instalar los paquetes de R

Abra RStudio. En el panel **Console** (abajo a la izquierda) pegue esta línea y presione **Enter**:

```r
install.packages(c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales"))
```

Si RStudio pregunta si desea usar una biblioteca personal, responda **Sí**. La instalación puede tardar unos minutos.

Para comprobar que todo quedó instalado, ejecute en la consola:

```r
sapply(c("readr", "dplyr", "tidyr", "lubridate", "ggplot2", "scales"), requireNamespace, quietly = TRUE)
```

Debe mostrar `TRUE` en las seis. Si alguna dice `FALSE`, vuelva a ejecutar `install.packages()` con ese nombre.

## 5. Paquetes adicionales para la v0.4.0 (análisis temporal)

Desde la v0.4.0 se necesitan tres paquetes más. Instálelos una sola vez en la **Console**:

```r
install.packages(c("tseries", "forecast", "strucchange"))
```

Se instalan ya compilados en Windows; `forecast` instala varios paquetes de apoyo y puede tardar unos minutos. Para comprobarlo:

```r
sapply(c("tseries", "forecast", "strucchange"), requireNamespace, quietly = TRUE)
```

Las versiones v0.5.0 (modelado), v0.6.0 (evaluación) y v0.7.0 (pronóstico) **no necesitan paquetes nuevos**: usan `forecast` y `tseries`.

## 5b. Paquetes del tablero (v0.8.0)

Antes de ejecutar `v0.8.0_dashboard.R` instale cuatro paquetes más, una sola vez, en la **Console**:

```r
install.packages(c("shiny", "bslib", "plotly", "DT"))
```

Se instalan ya compilados en Windows y pueden tardar unos minutos. Para comprobarlo:

```r
sapply(c("shiny", "bslib", "plotly", "DT"), requireNamespace, quietly = TRUE)
```

Debe mostrar `TRUE` en los cuatro. Se necesita un navegador (Chrome, Edge o Firefox); no hace falta Internet para usar el tablero.

## 5c. Paquetes del proyecto final (v1.0.0)

Para generar los informes se necesitan dos paquetes más, una sola vez, en la **Console**:

```r
install.packages(c("rmarkdown", "knitr"))
```

**Pandoc** (el programa que convierte el informe a HTML) viene incluido con RStudio: no hay que instalarlo. Solo si usa R fuera de RStudio hay que instalarlo aparte (https://pandoc.org/installing.html). Para comprobarlo:

```r
sapply(c("rmarkdown", "knitr"), requireNamespace, quietly = TRUE)
rmarkdown::pandoc_available()
```

Los tres resultados deben ser `TRUE`.

## 6. Problemas frecuentes

| Problema | Solución |
|---|---|
| `package ‘xxx’ is not available` | Revise la conexión a Internet y que esté usando una versión reciente de R |
| Aparecen letras raras (Ã¡, Ã©) en el código | Menú **File > Reopen with Encoding… > UTF-8** |
| Error por el operador `\|>` | Su R es anterior a 4.1: actualice R |
