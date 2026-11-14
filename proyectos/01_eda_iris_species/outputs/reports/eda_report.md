# Analisis de Iris - Reporte EDA

- **Fecha y hora de ejecución:** 2026-11-14T16:35:36-04:00
- **Dataset analizado:** `C:\Users\HP-Core i7\Documents\metodología_CRISP-DM\Iris_Species\data\raw\Iris.csv`
- **Formato del archivo:** csv
- **Filas × columnas:** 150 × 6
- **Configuración:** `C:\Users\HP-Core i7\Documents\metodología_CRISP-DM\Iris_Species\config\iris.yaml`

## Contenido

1. Resumen general
2. Calidad de datos
3. Valores nulos
4. Duplicados
5. Variables numéricas
6. Variables categóricas
7. Variables de fecha
8. Correlaciones
9. Outliers

## 1. Resumen general

- **Filas:** 150
- **Columnas:** 6
- **Memoria aproximada:** 0.01 MB
- **Columnas por tipo:** numéricas 5, categóricas 1, booleanas 0, fecha 0, texto 0, otras 0

![Columnas por tipo de dato](../figures/overview_column_types.png)

**Tipos de datos, nulos y valores únicos por columna**

| column | dtype | non_null | nulls | unique |
| --- | --- | --- | --- | --- |
| Id | int64 | 150 | 0 | 150 |
| SepalLengthCm | float64 | 150 | 0 | 35 |
| SepalWidthCm | float64 | 150 | 0 | 23 |
| PetalLengthCm | float64 | 150 | 0 | 43 |
| PetalWidthCm | float64 | 150 | 0 | 22 |
| Species | object | 150 | 0 | 3 |

**Primeras filas**

| Id | SepalLengthCm | SepalWidthCm | PetalLengthCm | PetalWidthCm | Species |
| --- | --- | --- | --- | --- | --- |
| 1 | 5.10 | 3.50 | 1.40 | 0.20 | Iris-setosa |
| 2 | 4.90 | 3.00 | 1.40 | 0.20 | Iris-setosa |
| 3 | 4.70 | 3.20 | 1.30 | 0.20 | Iris-setosa |
| 4 | 4.60 | 3.10 | 1.50 | 0.20 | Iris-setosa |
| 5 | 5.00 | 3.60 | 1.40 | 0.20 | Iris-setosa |

**Últimas filas**

| Id | SepalLengthCm | SepalWidthCm | PetalLengthCm | PetalWidthCm | Species |
| --- | --- | --- | --- | --- | --- |
| 146 | 6.70 | 3.00 | 5.20 | 2.30 | Iris-virginica |
| 147 | 6.30 | 2.50 | 5.00 | 1.90 | Iris-virginica |
| 148 | 6.50 | 3.00 | 5.20 | 2.00 | Iris-virginica |
| 149 | 6.20 | 3.40 | 5.40 | 2.30 | Iris-virginica |
| 150 | 5.90 | 3.00 | 5.10 | 1.80 | Iris-virginica |

**Resumen estadístico de variables numéricas**

| column | count | mean | std | min | 25% | 50% | 75% | max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Id | 150.00 | 75.50 | 43.45 | 1.00 | 38.25 | 75.50 | 112.75 | 150.00 |
| SepalLengthCm | 150.00 | 5.84 | 0.83 | 4.30 | 5.10 | 5.80 | 6.40 | 7.90 |
| SepalWidthCm | 150.00 | 3.05 | 0.43 | 2.00 | 2.80 | 3.00 | 3.30 | 4.40 |
| PetalLengthCm | 150.00 | 3.76 | 1.76 | 1.00 | 1.60 | 4.35 | 5.10 | 6.90 |
| PetalWidthCm | 150.00 | 1.20 | 0.76 | 0.10 | 0.30 | 1.30 | 1.80 | 2.50 |

**Resumen de variables categóricas y de texto**

| column | unique | top | top_freq | top_pct | missing |
| --- | --- | --- | --- | --- | --- |
| Species | 3 | Iris-setosa | 50 | 33.33 | 0 |


## 2. Calidad de datos

**Indicadores de calidad de datos**

| Indicador | Valor |
| --- | --- |
| Validación | Superada |
| Reglas evaluadas | not_empty, required_columns, expected_types, key_columns, numeric_ranges, allowed_categories |
| Celdas con valores nulos | 0 |
| Filas completas | 100.0% |
| Columnas con nulos | 0 |
| Filas duplicadas (fila completa) | 0 (0.00%) |
| Columnas constantes | ninguna |
| Columnas con outliers (IQR) | 1 de 4 |


## 3. Valores nulos

- **Filas con al menos un nulo:** 0 (0.0%)
- **Filas completas:** 150 (100.0%)
- **Total de celdas nulas:** 0

**Nulos por columna**

| column | dtype | missing_count | missing_pct |
| --- | --- | --- | --- |
| Id | int64 | 0 | 0.00 |
| PetalLengthCm | float64 | 0 | 0.00 |
| PetalWidthCm | float64 | 0 | 0.00 |
| SepalLengthCm | float64 | 0 | 0.00 |
| SepalWidthCm | float64 | 0 | 0.00 |
| Species | object | 0 | 0.00 |

![Porcentaje de nulos por columna](../figures/missing_percentage_bar.png)

![Mapa de calor de nulos](../figures/missing_heatmap.png)


## 4. Duplicados

Las filas duplicadas se **identifican pero no se eliminan**. Se cuentan las copias adicionales de cada fila (todas las apariciones salvo la primera).

**Resumen de duplicados por alcance**

| scope | total_rows | duplicate_rows | duplicate_pct | rows_in_duplicate_groups | duplicate_groups |
| --- | --- | --- | --- | --- | --- |
| fila completa | 150 | 0 | 0.00 | 0 | 0 |
| Id | 150 | 0 | 0.00 | 0 | 0 |

![Porcentaje de duplicados](../figures/duplicates_summary.png)


## 5. Variables numéricas

**Estadísticos descriptivos (kurtosis = exceso de curtosis de Fisher)**

| column | count | mean | median | std | min | q1 | q3 | max | range | skewness | kurtosis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SepalLengthCm | 150 | 5.84 | 5.80 | 0.83 | 4.30 | 5.10 | 6.40 | 7.90 | 3.60 | 0.31 | -0.55 |
| SepalWidthCm | 150 | 3.05 | 3.00 | 0.43 | 2.00 | 2.80 | 3.30 | 4.40 | 2.40 | 0.33 | 0.29 |
| PetalLengthCm | 150 | 3.76 | 4.35 | 1.76 | 1.00 | 1.60 | 5.10 | 6.90 | 5.90 | -0.27 | -1.40 |
| PetalWidthCm | 150 | 1.20 | 1.30 | 0.76 | 0.10 | 0.30 | 1.80 | 2.50 | 2.40 | -0.10 | -1.34 |

**Ceros, negativos y outliers (los porcentajes se calculan sobre valores no nulos)**

| column | zeros_count | zeros_pct | negatives_count | negatives_pct | iqr_outliers_count | iqr_outliers_pct |
| --- | --- | --- | --- | --- | --- | --- |
| SepalLengthCm | 0 | 0.00 | 0 | 0.00 | 0 | 0.00 |
| SepalWidthCm | 0 | 0.00 | 0 | 0.00 | 4 | 2.67 |
| PetalLengthCm | 0 | 0.00 | 0 | 0.00 | 0 | 0.00 |
| PetalWidthCm | 0 | 0.00 | 0 | 0.00 | 0 | 0.00 |

### Distribución de SepalLengthCm

![Histograma de SepalLengthCm](../figures/numeric_SepalLengthCm_histogram.png)

![Boxplot de SepalLengthCm](../figures/numeric_SepalLengthCm_boxplot.png)

![Densidad de SepalLengthCm](../figures/numeric_SepalLengthCm_density.png)

### Distribución de SepalWidthCm

![Histograma de SepalWidthCm](../figures/numeric_SepalWidthCm_histogram.png)

![Boxplot de SepalWidthCm](../figures/numeric_SepalWidthCm_boxplot.png)

![Densidad de SepalWidthCm](../figures/numeric_SepalWidthCm_density.png)

### Distribución de PetalLengthCm

![Histograma de PetalLengthCm](../figures/numeric_PetalLengthCm_histogram.png)

![Boxplot de PetalLengthCm](../figures/numeric_PetalLengthCm_boxplot.png)

![Densidad de PetalLengthCm](../figures/numeric_PetalLengthCm_density.png)

### Distribución de PetalWidthCm

![Histograma de PetalWidthCm](../figures/numeric_PetalWidthCm_histogram.png)

![Boxplot de PetalWidthCm](../figures/numeric_PetalWidthCm_boxplot.png)

![Densidad de PetalWidthCm](../figures/numeric_PetalWidthCm_density.png)


## 6. Variables categóricas

Se consideran categorías raras las de frecuencia relativa menor a 1.0%. Las tablas de frecuencias completas están en `outputs/tables/categorical_frequencies.csv`.

**Resumen de variables categóricas**

| column | n_unique | top_category | top_count | top_pct | least_frequent | rare_categories | rare_rows_pct | n_missing |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Species | 3 | Iris-setosa | 50 | 33.33 | Iris-setosa (50); Iris-versicolor (50); Iris-virginica (50) | 0 | 0.00 | 0 |

![Frecuencias de Species](../figures/categorical_Species_frequency.png)


## 7. Variables de fecha

_El análisis de variables de fecha está desactivado en la configuración._


## 8. Correlaciones

Método: **pearson**. Umbral de correlación alta: **|r| ≥ 0.8**.

**Pares con correlación alta**

| column_a | column_b | correlation | abs_correlation |
| --- | --- | --- | --- |
| PetalLengthCm | PetalWidthCm | 0.96 | 0.96 |
| SepalLengthCm | PetalLengthCm | 0.87 | 0.87 |
| SepalLengthCm | PetalWidthCm | 0.82 | 0.82 |

![Matriz de correlación](../figures/correlation_heatmap_pearson.png)


## 9. Outliers

Método: **IQR** (factor IQR = 1.5). Los outliers se identifican y documentan, **no se eliminan**.

**Resumen de outliers por columna**

| column | method | n_valid | lower_bound | upper_bound | min | max | outlier_count | outlier_pct | below_lower | above_upper |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SepalLengthCm | IQR | 150 | 3.15 | 8.35 | 4.30 | 7.90 | 0 | 0.00 | 0 | 0 |
| SepalWidthCm | IQR | 150 | 2.05 | 4.05 | 2.00 | 4.40 | 4 | 2.67 | 1 | 3 |
| PetalLengthCm | IQR | 150 | -3.65 | 10.35 | 1.00 | 6.90 | 0 | 0.00 | 0 | 0 |
| PetalWidthCm | IQR | 150 | -1.95 | 4.05 | 0.10 | 2.50 | 0 | 0.00 | 0 | 0 |

![Boxplot y límites de outliers de SepalLengthCm](../figures/outliers_SepalLengthCm_boxplot.png)

![Boxplot y límites de outliers de SepalWidthCm](../figures/outliers_SepalWidthCm_boxplot.png)

![Boxplot y límites de outliers de PetalLengthCm](../figures/outliers_PetalLengthCm_boxplot.png)

![Boxplot y límites de outliers de PetalWidthCm](../figures/outliers_PetalWidthCm_boxplot.png)
