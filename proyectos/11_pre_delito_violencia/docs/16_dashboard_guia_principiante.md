# Guía del dashboard (para principiantes)

**Versión de la plantilla:** 2.1.1 · Nivel: principiante. No hace falta saber programar.

El dashboard es una **página web local** que te muestra, con gráficos que se pueden pasar el ratón por encima, lo que hizo la plantilla con tus datos. Se abre en tu navegador, pero **no sube nada a internet** (el servidor solo escucha en tu propio computador, `localhost`) y **no modifica ningún archivo**: solo lee la carpeta `salidas\`.

Funciona con **cualquier dataset**: no tiene nombres de columnas escritos en el código. Todo se arma con lo que la plantilla detectó en tu archivo (qué columnas son numéricas, categóricas, fechas o identificadoras).

---

## 1. Instalarlo (una sola vez)

Abre la terminal en la carpeta del proyecto y **activa el entorno virtual** (debes ver `(.venv)` al inicio de la línea; si no sabes cómo, README paso 2.5). Luego:

```powershell
python -m pip install -r requirements-dashboard.txt
```

Instala dos bibliotecas: **Streamlit** (la página web) y **Plotly** (los gráficos). Tarda un par de minutos.

## 2. Abrirlo

1. Ejecuta la plantilla con tu configuración (si todavía no lo hiciste): `python -m preproc`
2. Abre el dashboard:

```powershell
python -m preproc.dashboard
```

3. Se abre el navegador en `http://localhost:8501`. Si no se abre solo, copia esa dirección en Chrome o Edge.
4. Para cerrarlo: vuelve a la terminal y pulsa `Ctrl + C`.

Opciones útiles (todas son opcionales):

| Comando | Para qué sirve |
|---|---|
| `python -m preproc.dashboard --check` | Comprueba que todo está listo (paquetes y resultados) **sin abrir** nada. |
| `python -m preproc.dashboard --ejecucion ejecucion_20261127_153730` | Abre directamente esa ejecución. |
| `python -m preproc.dashboard --salidas D:\mis_resultados` | Lee otra carpeta de resultados. |
| `python -m preproc.dashboard --puerto 8502` | Usa otro puerto si el 8501 está ocupado. |
| `python -m preproc.dashboard --sin-navegador` | No abre el navegador solo. |

> **Truco:** si ejecutas la plantilla otra vez mientras el dashboard está abierto, pulsa **Volver a leer la carpeta** en la barra lateral y elige la ejecución nueva en la lista **Ejecución**.

## 3. Cómo se ve

- **Barra lateral (izquierda):** las 12 páginas, la lista de ejecuciones (las más nuevas primero; 🟢 correcto, 🟠 con avisos, 🔴 con errores) y el botón para volver a leer.
- **Tema claro u oscuro:** sigue el de tu Windows. Se cambia en el menú ⋮ de arriba a la derecha › Settings. Los gráficos cambian de colores solos.
- **Gráficos:** pasa el ratón para ver el valor exacto; arrastra para acercar; doble clic para volver; el ícono de cámara descarga el gráfico como imagen.
- **Tablas:** haz clic en el título de una columna para ordenar; el ícono de lupa busca; el de descarga baja la tabla.

### Los colores (siempre significan lo mismo)

| Color | Significa |
|---|---|
| **Gris** | **Antes** de limpiar (el original) |
| **Azul** | **Después** de limpiar |
| Verde / amarillo / rojo | Estado: correcto / atención / grave (siempre acompañado de un ícono o una palabra, nunca solo color) |
| Gris claro "Otras" | Las categorías que no caben en el gráfico, juntas |

---

## 4. Las 12 páginas

### Visión general
**Resumen.** La página para empezar. Arriba, cinco indicadores: filas y columnas finales (con la diferencia contra el original), celdas vacías, **puntaje de calidad** y cuántas filas tienen alguna marca. Abajo a la izquierda, **«Lo que conviene saber»**: hallazgos escritos en palabras simples y ordenados por importancia (🟠 atención, 🔵 información, 🟢 correcto). A la derecha, la calidad antes y después. Al final, el inventario de columnas con un histograma pequeño de cada numérica.

**Antes vs después.** Qué cambió: indicadores generales, una **cascada** que explica qué pasó con las filas (cuántas se quitaron y por qué motivo), las celdas vacías por columna y la tabla de qué pasó con cada columna. Más abajo, cuánto movió la limpieza el promedio, la mediana o la desviación de cada numérica (útil para ver el efecto de imputar).

**Calidad de datos.** Cuatro pestañas: **Vacíos** (por columna, con un *mapa de vacíos* que muestra si faltan juntos), **Duplicados**, **Atípicos** (por columna, con la regla IQR) y **Consistencia** (etiquetas escritas de varias formas, categorías raras).

### Variables
**Numéricas.** Una tabla con todas (con histograma pequeño, promedio, asimetría, % de atípicos) y, en la otra pestaña, **una columna a fondo**: histograma (con la opción de superponer el original), curva acumulada, caja y bigotes, y qué hizo la plantilla con esa columna.

**Categóricas.** Cuántas categorías tiene cada una y qué tan **balanceada** está (1 = categorías parejas; cerca de 0 = casi todo en una sola). En la otra pestaña, una columna a fondo con sus categorías más comunes y la comparación antes/después.

**Temporal.** Para columnas de fecha: calidad de las fechas (inválidas, rango, frecuencia), registros a lo largo del tiempo (por día, semana, mes…), un mapa de cuándo ocurren (día de la semana × mes), los periodos que faltan y las claves repetidas. Si tu dataset no tiene fechas, la página lo dice y listo.

**Relaciones.** Qué columnas se mueven juntas. Cuatro pestañas: **correlación** entre numéricas (Pearson o Spearman) con la lista de los pares más relacionados; **asociación entre categóricas** (V de Cramér); **número ↔ categoría** (η², cuánto de la variación de un número explica una categoría) y un **gráfico de dispersión libre** donde eliges los ejes y el color. Sirve sobre todo para detectar columnas redundantes antes de modelar.

### Datos
**Explorador de datos.** Mira las filas del dataset limpio, del original o de las marcas. Filtra por hasta 6 columnas (rangos, categorías o fechas), busca texto y **descarga lo que ves** como CSV. Tiene un perfil rápido de cualquier columna.

**Marcas de limpieza.** Qué celdas y filas tocó la plantilla (imputadas, atípicas, duplicadas, fechas inválidas…), por tipo y por columna, qué marcas aparecen juntas y si se concentran en alguna parte del archivo. En la pestaña **Excluir y descargar** eliges qué tipos de marca quieres quitar y bajas una **copia** del dataset limpio sin esas filas (por ejemplo, sin las filas que tenían celdas imputadas). Los archivos originales no se tocan.

### Control
**Validación.** El resultado de las reglas de `validacion.reglas` (si las activaste): cuántas cumplen, cuáles no, con su severidad, y las filas señaladas para revisión humana.

**Trazabilidad.** Seis pestañas: las operaciones aplicadas, los avisos y el log, **qué opciones de tu `settings.yaml` son distintas de la plantilla base** (lo que hace único a tu proyecto), los informes en texto (`reporte_final.md`, diagnósticos…), los gráficos PNG que generó la plantilla y el inventario de archivos con un botón para bajar **toda la ejecución en un .zip**.

**Historial.** Cada ejecución queda en su propia carpeta; aquí las comparas: evolución del puntaje de calidad y de las filas, una tabla de todas las ejecuciones y una comparación de **dos ejecuciones** con las diferencias de configuración entre ellas.

---

## 5. Cómo leer el «puntaje de calidad»

Es un número de 0 a 100 que resume cuatro cosas:

| Dimensión | Qué mide | Peso |
|---|---|---|
| Completitud | % de celdas con dato | 35 % |
| Unicidad | 100 − % de filas repetidas exactas | 20 % |
| Sin atípicos | 100 − % de valores fuera de la regla IQR | 20 % |
| Validez | % de reglas de validación que cumplen (solo si la activaste) | 25 % |

El total antes y después se compara **solo con las dimensiones que existen en los dos momentos**, para que la comparación sea justa. **No es un estándar de la industria:** es una guía para ver si la limpieza ayudó. Un atípico no es un error, y un 100 no significa que los datos sean "buenos" para tu pregunta.

## 6. Qué necesita cada página

| Página | Necesita |
|---|---|
| Resumen, Calidad | Los diagnósticos (se generan solos) |
| Antes vs después, puntaje de calidad | `exportacion.generar.reporte_final: true` |
| Numéricas, Categóricas, Temporal, Relaciones, Explorador | `exportacion.generar.dataset_limpio: true` o `dataset_sin_cambios: true` (si falta uno usa el otro y lo avisa) |
| Marcas de limpieza | `exportacion.marcas_de_limpieza: "archivo_aparte"` (el valor por defecto) |
| Validación | `validacion.activar: true` y reglas escritas |

Cuando falta algo, la página **te lo dice y te indica qué línea cambiar**; nunca se rompe.

## 7. Ajustes (bloque `dashboard:` del settings.yaml)

| Opción | Qué hace |
|---|---|
| `titulo` | Título de la página Resumen (vacío = nombre del proyecto) |
| `puerto` | Puerto local (por defecto 8501) |
| `max_filas_graficos` | Máximo de filas para dispersión y relaciones; si el dataset es más grande se usa una **muestra fija** (siempre la misma) para que no se ponga lento. Los resúmenes y las tablas usan todo |
| `max_filas_tabla` | Máximo de filas visibles por tabla (las descargas llevan todas) |
| `top_categorias` | Cuántas categorías se dibujan por columna; el resto va a «Otras» |
| `correlacion_metodo` | `"pearson"` o `"spearman"` |

Cada una está explicada línea por línea en `configs\settings.yaml` (sección 11) y en `docs\14_referencia_de_configuracion.md`. Por defecto el dashboard lee `proyecto.directorio_salida` de `configs\settings.yaml`.

## 8. Si algo sale mal

| Lo que ves | Qué hacer |
|---|---|
| `Faltan paquetes para el dashboard: streamlit, plotly` | Activa el entorno `(.venv)` y ejecuta `python -m pip install -r requirements-dashboard.txt` |
| `No hay ejecuciones todavía` | Ejecuta primero `python -m preproc` y vuelve a abrir el dashboard |
| `Port 8501 is already in use` | Ya hay un dashboard abierto (ciérralo con `Ctrl + C`) o usa `--puerto 8502` |
| El navegador no se abre | Escribe `http://localhost:8501` en la barra de direcciones |
| Una página dice "No hay datos de …" | Es normal si esa parte no se generó; lee el consejo que trae y cambia esa línea en `settings.yaml` |
| Va lento con un dataset enorme | Baja `dashboard.max_filas_graficos` |

## 9. Preguntas frecuentes

**¿Modifica mis datos?** No. Solo lee. Las descargas que ofrece son copias nuevas.
**¿Necesito internet?** Solo para instalarlo. Al usarlo, todo corre en tu computador.
**¿Puedo ver ejecuciones de otros proyectos?** Sí: apúntale a su carpeta `salidas` con `--salidas`.
**¿Y si cambio de dataset?** No cambies nada del dashboard: lee los resultados nuevos y se adapta.
