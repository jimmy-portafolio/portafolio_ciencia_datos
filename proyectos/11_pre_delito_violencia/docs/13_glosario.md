# Glosario

**Versión de la plantilla:** 2.1.1 · Palabras que aparecen en la plantilla, explicadas sin jerga.

## Herramientas y archivos

| Término | Qué es |
|---|---|
| **Terminal / PowerShell** | Ventana donde se escriben comandos. |
| **Entorno virtual (`.venv`)** | Carpeta con las bibliotecas de este proyecto, separada del resto del computador. |
| **Biblioteca / paquete** | Código hecho por otros que el proyecto usa (pandas, scikit-learn…). Se instala con `pip`. |
| **YAML** | Formato de texto para escribir configuraciones (`clave: valor`). Importa la sangría: **2 espacios**, nunca Tab. |
| **`settings.yaml`** | El archivo donde dices qué datos usar y qué hacer con ellos. Es lo único que editas. |
| **Ejecución** | Cada vez que corres la plantilla. Crea su propia carpeta `ejecucion_AAAAMMDD_HHMMSS` en `salidas\`. |
| **Log** | Diario de lo que hizo el programa (`logs\ejecucion.log`). Si algo falla, empieza aquí. |
| **Registro de transformaciones** | Bitácora de qué operación de limpieza se aplicó a qué columna y a cuántas filas (solo cantidades, nunca valores). Conserva su nombre aunque la plantilla ya no transforma. |
| **`sha256`** | "Huella" de un archivo: si cambia una sola coma, cambia la huella. Sirve para comprobar que usaste el mismo archivo. |
| **CSV / Excel / Parquet** | Formatos de tabla. CSV es texto plano; Parquet es binario, compacto y rápido. |
| **Markdown (`.md`)** | Texto con formato simple (títulos, tablas). Se ve bien en Visual Studio Code con `Ctrl+Shift+V`. |

## Datos

| Término | Qué es |
|---|---|
| **Dataset** | Tu tabla de datos: filas = registros, columnas = variables. |
| **Variable numérica** | Una cantidad que se puede promediar (edad, monto). |
| **Variable categórica** | Una etiqueta (departamento, sexo). Un código con números (1, 2, 3) que representa categorías **también** es categórica. |
| **Variable temporal** | Una fecha u hora. |
| **Variable identificadora** | Código que distingue cada fila (`id_cliente`). Nunca se limpia como dato ni debería entrar al modelo. |
| **`revision_manual`** | La plantilla no está segura del tipo de la columna y te pide que decidas. No es un error. |
| **Nulo / ausente** | Dato que falta. |
| **Duplicado** | Fila repetida (idéntica en todas las columnas, o en las columnas clave que elijas). |
| **Valor atípico (outlier)** | Valor muy lejano al resto (una edad de 200). Puede ser un error o un dato real raro: **por eso se detecta primero y se trata solo si lo pides**. |
| **Cardinalidad** | Cuántos valores distintos tiene una categórica. "Alta cardinalidad" = muchos (ciudades, productos). |
| **Categoría rara** | Etiqueta que aparece muy pocas veces; se puede agrupar en "Otros". |
| **Columna derivada** | Columna nueva creada por la plantilla (un indicador de nulo, de atípico, de duplicado). En el reporte final aparece como `nueva`. |
| **Indicador `__era_nulo`** | Columna 0/1 que recuerda qué filas estaban vacías antes de rellenarlas. |

## Limpieza

| Término | Qué es |
|---|---|
| **Limpieza** | Corregir problemas (nulos, atípicos, etiquetas mal escritas, fechas como texto). |
| **Transformación (ya no está aquí)** | Cambiar la forma de los datos para un modelo (escalar, logaritmo, codificar). Desde la 2.0.0 la hace la **plantilla de modelos**, no esta. **Limpieza ≠ transformación**. |
| **Imputar** | Rellenar un dato que falta con un valor razonable (mediana, media, moda…). |
| **Winsorizar** | Limitar los valores extremos a un percentil (por ejemplo el 1 % y el 99 %) en vez de borrarlos. |
| **IQR** | Rango entre el 25 % y el 75 % de los datos; sirve para detectar atípicos. |
| **Z-score** | Cuántas desviaciones estándar se aleja un valor de la media. |
| **Periodo faltante** | Un día/mes/etc. del que no hay ningún registro en la serie. Se avisa; no se rellena solo. |

## Calidad y reportes

| Término | Qué es |
|---|---|
| **Validación / regla de calidad** | Condición que los datos deben cumplir (edad entre 0 y 120). Solo **mira y avisa**: no corrige. |
| **Severidad** | Qué pasa si la regla falla: **ERROR** detiene · **WARNING** avisa y sigue · **REVIEW** separa filas para revisarlas a mano. |
| **Pandera** | Biblioteca que comprueba las reglas. |
| **Great Expectations** | Otra biblioteca de validación; aquí es una **segunda opinión opcional**. |
| **Diagnóstico inicial / final** | Mediciones del dataset al empezar y al terminar. |
| **Reporte final (antes / después)** | Compara el dataset original con el final: tablas de cambio y gráficos superpuestos (gris = antes, azul = después). |
| **Detectar ≠ tratar** | Principio de la plantilla: encontrar un problema no lo corrige; solo se actúa sobre lo que escribes en el YAML. |
| **Fuga de datos (*data leakage*)** | Usar información de los datos de prueba para preparar los de entrenamiento (por ejemplo, imputar con la mediana de **todo** el dataset antes de separar). Hace que un modelo parezca mejor de lo que es. La plantilla no separa datos; si luego modelas, separa **primero**. |
| **Sintético** | Inventado. Los 4 datasets de práctica son sintéticos: no contienen datos de personas reales. |

## Dashboard

| Palabra | Qué significa |
|---|---|
| **Dashboard** | Página web local que muestra los resultados de la plantilla con gráficos interactivos. Solo lee; no modifica nada. |
| **Puntaje de calidad** | Número de 0 a 100 que resume completitud, unicidad, atípicos y validez. Sirve para comparar antes y después; no es un estándar. |
| **Balance (de una categórica)** | Qué tan parejas están sus categorías: 1 = parejas, cerca de 0 = casi todo en una sola. |
| **Correlación** | Qué tanto dos columnas numéricas suben o bajan juntas (de −1 a 1). Correlación no es causa. |
| **V de Cramér** | Lo mismo que la correlación pero para dos columnas de categorías (de 0 a 1). |
| **η² (eta cuadrado)** | Cuánto de la variación de un número lo explica una categoría (de 0 a 1). |
| **Curva acumulada** | Gráfico que dice qué % de las filas tiene un valor menor o igual a cada valor. Se lee mejor que un histograma cuando hay valores extremos. |
| **Muestra fija** | Subconjunto de filas que siempre es el mismo; se usa en los gráficos para que no se pongan lentos con datasets enormes. |

## Para la plantilla de modelos

| Término | Qué es |
|---|---|
| **Escalar** | Llevar columnas con unidades distintas a una escala comparable (Standard: media 0 y desviación 1 · MinMax: entre 0 y 1 · Robust: usa mediana e IQR). Lo hace la plantilla de modelos. |
| **Codificar** | Convertir categorías en números (One-Hot, ordinal…). Lo hace la plantilla de modelos, según el algoritmo. |
