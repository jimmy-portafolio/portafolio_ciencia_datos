# Análisis de ventas de tienda minorista con Power BI

## Descripción del proyecto

Este proyecto utiliza **Microsoft Power BI** para analizar las ventas de una tienda minorista. El informe reúne indicadores clave y visualizaciones que permiten revisar el volumen de ventas, los costos, la ganancia, la cantidad vendida y el comportamiento de las ventas por categoría, mes y método de pago.

El objetivo es convertir los datos de ventas en información fácil de interpretar para apoyar el seguimiento del desempeño comercial y facilitar la toma de decisiones.

## Vista previa del dashboard

![Vista previa del dashboard de análisis de ventas](dashboard-preview_tienda_ventas.png)



## ¿Qué muestra el dashboard?

### Indicadores principales (KPI)

- **Ventas totales:** suma del importe de ventas.
- **Costo total:** suma del costo estimado, calculado como `Amount - Profit` en la vista previa.
- **Ganancia total:** suma de la ganancia registrada.
- **Cantidad total:** suma de las unidades o cantidades registradas.
- **Margen de ganancia:** porcentaje calculado como `(Ganancia total / Ventas totales) × 100` para la vista previa.

### Gráficos

1. **Ventas por mes:** muestra la evolución mensual de las ventas.
2. **Ventas por categoría:** compara la participación de las categorías en el total vendido.
3. **Costos por categoría y método de pago:** permite comparar los costos entre categorías y métodos de pago.

## Estructura del repositorio

```text
15_analisis_tienda_ventas_con_power_bi/
├── dasboards_tienda.pbix       # Informe de Power BI
├── README.md                   # Documentación del proyecto
├── data/
│   └── Sales Dataset.csv       # Dataset utilizado como referencia
└── dashboard-preview.png  # Vista previa del dashboard para GitHub
```

## Dataset

El archivo `data/Sales Dataset.csv` contiene **1,194 registros** y **12 columnas**:

| Columna | Descripción |
|---|---|
| `Order ID` | Identificador del pedido. |
| `Amount` | Importe de la venta. |
| `Profit` | Ganancia registrada. |
| `Quantity` | Cantidad registrada en la operación. |
| `Category` | Categoría del producto. |
| `Sub-Category` | Subcategoría del producto. |
| `PaymentMode` | Método de pago. |
| `Order Date` | Fecha de la operación. |
| `CustomerName` | Nombre del cliente. |
| `State` | Estado o región registrada. |
| `City` | Ciudad registrada. |
| `Year-Month` | Periodo de la operación en formato año-mes. |

**Resumen del archivo:** 547 pedidos distintos; categorías: Electronics, Furniture, Office Supplies; métodos de pago: COD, Credit Card, Debit Card, EMI, UPI; fechas desde **22/03/2020** hasta **15/03/2025**.

## Tecnologías y herramientas

- **Microsoft Power BI Desktop:** elaboración y visualización del informe.
- **CSV:** almacenamiento de los registros de ventas.

## Cómo abrir el proyecto

1. Descarga o clona este repositorio.
2. Abre `dasboards_tienda.pbix` con **Power BI Desktop**.
3. Revisa el informe y sus visualizaciones.
4. Para actualizar los datos desde el CSV, comprueba la ruta del archivo y actualiza la fuente de datos desde Power BI.

## Correspondencia de campos

El informe PBIX utiliza nombres internos en español, mientras que el CSV suministrado contiene nombres en inglés. Para actualizar la fuente desde ese CSV, verifica la correspondencia de campos en Power Query o en el modelo:

| Campo del CSV | Campo equivalente del modelo PBIX |
|---|---|
| `Amount` | `total_venta` |
| `Profit` | `ganancia` |
| `Quantity` | `cantidad` |
| `Category` | `categoria` |
| `PaymentMode` | `modo_pago` |
| `Order Date` | `fecha` |
| `Amount - Profit` | `total_costo` (cálculo derivado) |
| `Profit / Amount` | `margen_ganancia` (cálculo de margen) |

La correspondencia anterior es semántica y sirve como guía para configurar la actualización; comprueba los nombres y tipos de datos en el modelo antes de refrescar el informe. La vista previa usa el costo como `Amount - Profit` y calcula el margen global como ganancia total dividida entre ventas totales. El CSV no especifica una moneda, por eso los importes de la vista previa se muestran sin símbolo monetario.

## Resultados calculados para la vista previa

| Indicador | Valor |
|---|---:|
| Ventas totales | 6,182,639 |
| Costo total estimado | 4,571,942 |
| Ganancia total | 1,610,697 |
| Cantidad total | 12,745 |
| Margen global | 26.1% |

---

**Proyecto de análisis de ventas con Power BI.**
