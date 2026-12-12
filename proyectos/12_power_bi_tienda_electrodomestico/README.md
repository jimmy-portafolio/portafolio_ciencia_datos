# Dashboard de ventas — Tienda de electrodomésticos

Proyecto de **Business Intelligence desarrollado en Power BI** para explorar el comportamiento de ventas de una tienda de productos electrónicos y consultar sus principales indicadores comerciales mediante gráficos y filtros interactivos.

## Vista previa del dashboard

![Vista previa del dashboard de ventas](assets/dashboard-preview.png)

> **Nota sobre la imagen:** esta vista previa fue reconstruida para GitHub a partir de los gráficos, tarjetas, filtros y datos contenidos en el archivo `.pbix` y el CSV. No es una captura de pantalla exportada directamente desde Power BI Desktop. Para mostrar una captura nativa, reemplaza `assets/dashboard-preview.png` por una imagen exportada desde Power BI.

## ¿Qué permite analizar?

El informe contiene una página con los siguientes indicadores y visualizaciones:

### Indicadores principales

- **Total de ventas:** 1,005,364.41 — suma del campo `Total`.
- **Ganancia bruta:** 250,463.13 — suma del campo `GrossIncome`.
- **Productos vendidos:** 1,284 — suma de las unidades registradas.
- **Calificación promedio:** 6.99 — promedio del campo `Rating`.

*La moneda no está especificada en el archivo CSV; por eso los importes se muestran sin símbolo monetario.*

### Gráficos del informe

1. **Ventas totales por ciudad y producto:** compara el importe de ventas de cada línea de producto en las ciudades.
2. **Ventas por sucursal y ciudad:** compara las ventas de las sucursales A, B y C en cada ciudad.
3. **Ventas por línea de producto:** muestra el importe total de ventas para cada categoría.
4. **Preferencia de pago de los clientes:** muestra la distribución de pedidos según el método de pago.

### Filtros

- **Fecha:** permite limitar el periodo analizado.
- **Año:** permite seleccionar el año.
- **Tipo de cliente:** permite filtrar clientes nuevos (`New`) y recurrentes (`Returning`).

## Datos utilizados

El proyecto utiliza `data_set/tienda_electronica.csv`, que contiene **500 registros y 15 columnas**, sin valores vacíos detectados en la revisión del archivo.

**Periodo de los datos:** 01/01/2024 al 14/05/2025.

| Columna | Descripción |
|---|---|
| `OrderID` | Identificador del pedido. |
| `OrderDate` | Fecha del pedido. |
| `Branch` | Sucursal (A, B o C). |
| `City` | Ciudad donde se registra la venta. |
| `CustomerType` | Tipo de cliente: nuevo o recurrente. |
| `Gender` | Género registrado para el cliente. |
| `ProductLine` | Línea o categoría del producto. |
| `UnitPrice` | Precio unitario. |
| `Quantity` | Cantidad de unidades. |
| `Payment` | Método de pago. |
| `Total` | Importe total del pedido. |
| `COGS` | Costo de los bienes vendidos. |
| `GrossIncome` | Ganancia bruta registrada. |
| `GrossMargin%` | Porcentaje de margen bruto. |
| `Rating` | Calificación registrada. |

## Estructura del repositorio

```text
.
├── README.md
├── tienda electrodomestico.pbix
├── data_set/
│   └── tienda_electronica.csv
└── assets/
    └── dashboard-preview.png
```

## Cómo abrir el proyecto

1. Descarga o clona este repositorio.
2. Abre `tienda electrodomestico.pbix` con **Microsoft Power BI Desktop**.
3. Explora los gráficos y utiliza los filtros del informe para analizar los datos.
4. El archivo CSV se conserva en `data_set/` como fuente de datos del proyecto.

## Herramientas

- **Microsoft Power BI Desktop:** elaboración y visualización del dashboard.
- **CSV:** almacenamiento del conjunto de datos.

## Objetivo del proyecto

Transformar los registros de ventas en información visual que facilite la revisión de ingresos, ganancia bruta, unidades vendidas, comportamiento por ciudad y sucursal, desempeño por línea de producto y preferencias de pago.

---

**Proyecto:** Dashboard de ventas de una tienda de electrodomésticos  
**Archivo principal:** `tienda electrodomestico.pbix`
