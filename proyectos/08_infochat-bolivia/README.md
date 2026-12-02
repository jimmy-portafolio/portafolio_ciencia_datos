------------------------------------------------------------------------

editor_options: markdown: wrap: sentence ---

# InfoChat Bolivia

Una página de noticias con un **asistente de chat** al que le puedes preguntar lo que quieras sobre lo que publica [El Deber](https://eldeber.com.bo/). Hecho en **R + Shiny**. Siempre te dice de dónde sale cada dato (título, enlace y fecha de consulta) y, si no sabe algo, lo dice en vez de inventar.

*Proyecto académico de Minería de Datos · Versión 1.4 · solo para Windows.*

| Modo claro | Modo oscuro | Celular |
|----|----|----|
| ![claro](docs/capturas/portada_claro.png) | ![oscuro](docs/capturas/portada_oscuro.png) | ![móvil](docs/capturas/movil_oscuro.png) |

*(Capturas con datos de prueba. El botón 💬 de abajo a la derecha abre el chat.)*

## ¿Qué puedes hacer con la app?

- **Leer** las noticias en una portada ordenada: titular destacado, «Lo último», tarjetas por sección, buscador y palabras en tendencia.
- **Preguntar** al chat en cualquier momento (botón 💬 o tecla `/`): *«¿Qué pasó hoy?»*, *«¿Qué hay de economía?»*, *«Busca noticias sobre inflación»*, *«¿Qué cambió en la portada?»*, o pegar un enlace de El Deber para que lo resuma.
- **Cuidar tus ojos:** el botón ☀️/🌙 de arriba a la derecha cambia entre modo claro y oscuro (al abrir sigue la preferencia de tu Windows).
- Ver **análisis** (gráficos de palabras, secciones y temas) y el registro de **cambios** de la portada.

> **¿Es un clon de El Deber?** No, y es a propósito. Es un lector independiente con diseño propio: muestra titular, resumen y un extracto corto, y siempre enlaza a la nota original. No copia el logo, el diseño ni los artículos completos de El Deber, ni tiene suscripciones, publicidad o videos. Ver [«Ética y límites»](#ética-y-límites).

------------------------------------------------------------------------

## Instalación paso a paso (primera vez, \~20 minutos)

### Paso 1 · Instala R y RStudio (si no los tienes)

1.  Instala **R** (versión 4.2 o más nueva): <https://cran.r-project.org/bin/windows/base/> → «Download R for Windows» → ejecuta el instalador y deja todo por defecto.
2.  Instala **RStudio Desktop**: <https://posit.co/download/rstudio-desktop/> → ejecuta el instalador.
3.  *No necesitas instalar Rtools.*

### Paso 2 · Descarga el proyecto

1.  Descomprime el archivo `infochat-bolivia-v1.4.zip` en una carpeta sencilla, por ejemplo `C:\proyectos\infochat-bolivia`.
    - ⚠️ Evita rutas con tildes o ñ y evita carpetas sincronizadas con OneDrive (por ejemplo, el Escritorio a veces lo está): pueden dar errores raros.
2.  Abre RStudio → menú **File → Open Project…** → elige el archivo **`infochat-bolivia.Rproj`** de esa carpeta.
    - Sabrás que está bien porque arriba a la derecha dice `infochat-bolivia`.

### Paso 3 · Instala los paquetes de R (una sola vez)

En RStudio, abajo a la izquierda está la **Consola** (la ventana con el símbolo `>`). Haz clic ahí, pega esta línea y pulsa **Enter**:

``` r
source("instalar_paquetes.R")
```

Tarda unos minutos y escribe muchas líneas: es normal. Si te pregunta *«Do you want to install from sources…?»* responde **No** (`n`). Al final debe decir *«Todos los paquetes ya estan instalados»* o no mostrar errores en rojo.

### Paso 4 · Pon tu correo (30 segundos)

Abre el archivo `config.R` (panel de archivos, abajo a la derecha → doble clic). Busca esta línea y cambia `tu_correo@ejemplo.com` por tu correo real; guarda con **Ctrl+S**:

``` r
USER_AGENT <- "InfoChatBolivia/1.0 (proyecto academico de Mineria de Datos; contacto: tu_correo@ejemplo.com)"
```

*(Así El Deber sabe quién visita su sitio: es parte de scrapear de forma responsable.)*

### Paso 5 · Ejecuta la app 🚀

1.  En el panel de archivos abre **`app.R`**.
2.  Pulsa el botón verde **▶ Run App** (arriba a la derecha del editor).
3.  Se abre la aplicación. *(Si se abre dentro de RStudio, pulsa «Open in Browser» para verla más grande.)*

**La primera vez no hay noticias.** La app las descarga sola: verás «Buscando noticias nuevas…». Tarda varios minutos porque espera entre 2 y 5 segundos entre solicitudes para no sobrecargar el sitio de El Deber. Puedes dejarla abierta; la portada se llena sola cuando termina.

### Paso 6 (opcional) · Activa la IA para respuestas redactadas

**Sin este paso el chat funciona igual**: te muestra las notas más relevantes con sus fuentes. Con IA, además redacta respuestas y resúmenes. Elige **una** opción:

| Opción | Costo | Cómo |
|----|----|----|
| **Ollama** (local) | Gratis | Instala <https://ollama.com>, abre «Símbolo del sistema» y ejecuta `ollama pull llama3.1`. Luego pon en `.Renviron`: `INFOCHAT_LLM=ollama`, `INFOCHAT_MODELO=llama3.1` e `INFOCHAT_TIMEOUT=90`. Deja Ollama abierto mientras usas la app. |
| **Anthropic / OpenAI / Google** | De pago (tu clave de API) | Consigue una clave en el sitio del proveedor y úsala como se indica abajo. |

Para guardar la configuración, pega esto en la Consola de RStudio (una sola vez):

``` r
file.copy(".Renviron.example", ".Renviron")   # crea el archivo de configuración
file.edit(".Renviron")                        # lo abre: cambia INFOCHAT_LLM y pega tu clave; guarda con Ctrl+S
```

Después reinicia R (**Session → Restart R**) y pulsa **Run App** otra vez. El chat te avisa en su cabecera si hay IA (*«Asistente con IA»*) o no (*«Búsqueda en las noticias»*).

------------------------------------------------------------------------

## Qué puedes preguntarle (con IA activa)

El chat funciona **como un asistente normal** y además conoce las noticias de El Deber:

| Tipo de pregunta | Ejemplo | Cómo responde |
|----|----|----|
| **Cotidiana / conocimiento general** | *Hola, me llamo Jimmy* · *Explícame qué es la inflación* · *Dame ideas para estudiar* | El modelo contesta con su conocimiento, **recuerda lo que dijiste en la conversación** (tu nombre, el tema) y lo marca como *«Respuesta general de la IA: no proviene de El Deber»*. |
| **Noticias** | *¿Qué pasó hoy en Bolivia?* · *Busca noticias sobre el dólar* · *Resume este enlace…* | Responde solo con notas de El Deber y **siempre cita título, URL y fecha**. Si no hay información suficiente dice exactamente: *«No encontré información suficiente en El Deber para responder esa pregunta.»* |

- Si la pregunta menciona *noticias, hoy, ayer, El Deber…* y no hay notas que la respalden, **no inventa**: se abstiene.
- La memoria de la conversación vive solo en la memoria de la app (no se guarda en disco) y se borra con el botón ↺ **Nueva conversación**. Las preguntas generales **no se guardan** en la base de datos.
- Para que el chat hable **solo** de noticias, pon `INFOCHAT_GENERAL=0` en `.Renviron`.
- Sin IA (`INFOCHAT_LLM=ninguno`) solo responde sobre noticias.

## Cómo se usa

| Quiero… | Hago… |
|----|----|
| Preguntar algo | Botón **💬 Pregúntale a InfoChat** (abajo a la derecha) o tecla **`/`**. Cierra con **Esc**. |
| Preguntar por una noticia concreta | Botón **Preguntar** en su tarjeta. |
| Leer una noticia | **Leer** (extracto) y, desde ahí, «Leer la nota completa en El Deber». |
| Ver solo una sección | Pastillas **Todas · Bolivia · Economía · Deportes · Santa Cruz · Mundo**. |
| Buscar | Cuadro **Buscar en las noticias…** (o toca una palabra en tendencia). |
| Actualizar ahora | Botón **Actualizar**. La hora de la última actualización está debajo. |
| Cambiar cada cuánto se actualiza | Botón ⚙️ → 15 o 30 minutos (o apagar la actualización automática). |
| Modo claro / oscuro | Botón ☀️/🌙 arriba a la derecha. |
| Empezar otro tema en el chat | Botón ↺ en la cabecera del chat. |

## Actualizar aunque la app esté cerrada (opcional)

En la Consola de RStudio:

``` r
source("config.R"); source("R/programador_tareas.R"); crear_tarea_windows(30)
```

Crea una tarea del *Programador de tareas* de Windows que actualiza cada 30 minutos. Para quitarla: abre «Símbolo del sistema» y ejecuta `schtasks /Delete /TN InfoChatBolivia_Actualizar /F`.

## Si algo falla

| Problema | Qué hacer |
|----|----|
| `there is no package called 'xxx'` | Repite el Paso 3. Si un paquete falla, instálalo a mano: `install.packages("xxx")` y reintenta. |
| `Error in library(shinychat)` o `ellmer` | Están en CRAN y son recientes: `install.packages(c("shinychat","ellmer"))` y revisa que tu R sea ≥ 4.2 (`R.version.string`). |
| `cannot open file 'config.R'` | No abriste el proyecto con el `.Rproj` (Paso 2) o no estás en su carpeta. Usa **File → Open Project…**. |
| Letras raras (`Ã³`) | **Tools → Global Options → Code → Saving → Default text encoding: UTF-8**, reinicia R. |
| La portada sigue vacía | Espera unos minutos y revisa `data/actualizacion.log`. Sin internet o con un firewall corporativo no se puede descargar. |
| El log dice *«robots.txt no permite»* | Es una protección. **Respétala**; no la desactives. |
| El chat contesta ⚠️ *«El modelo de IA no respondió»* | Ollama está cerrado o el modelo no está descargado. Ábrelo (ícono en la bandeja de Windows), ejecuta `ollama list` y comprueba que aparezca `llama3.1`. |
| El chat dice *«No encontré información suficiente…»* | Es lo correcto cuando las noticias guardadas no tienen la respuesta. Prueba con otras palabras o actualiza. |
| Una cifra sale con ⚠️ *«Verifica estas cifras»* | La IA escribió un número que no está en las fuentes: compruébalo en la nota original. |
| Se ve vacío el cuadro del chat | Actualiza `shinychat` (`install.packages("shinychat")`) y reinicia R. |
| Aparece «La actualización no pudo completarse» | La app avisa una sola vez y espera antes de reintentar. Revisa `data/actualizacion.log` (sin internet, firewall o robots.txt). |
| Quiero empezar de cero | Cierra la app y borra la carpeta `data/` (se vuelve a crear). |
| Diagnosticar una nota | `diagnosticar_articulo("https://eldeber.com.bo/...")` en la Consola. |

## Si el chat tarda en responder

Desde la versión 1.3 el chat **nunca congela la app**: mientras el modelo de IA piensa puedes seguir navegando, y si no responde a tiempo recibes las notas encontradas con sus fuentes.

| Qué notas | Por qué |
|----|----|
| **Listados** («últimas noticias», «noticias de deportes», «qué cambió», «lo más importante») | Responden al instante: no usan el modelo de IA. |
| **Preguntas abiertas** («¿qué pasó con…?», «resume…») | Dependen del modelo. Un modelo grande o una conexión lenta tarda 10–30 s; la primera consulta con **Ollama** es más lenta porque carga el modelo en memoria. |

Qué hacer si tarda demasiado: 0. **Con Ollama, la primera respuesta es la más lenta** (carga el modelo en memoria; la app lo precarga al abrirse, pero tarda). Después Ollama lo descarga a los 5 minutos de inactividad; para que lo mantenga más tiempo, en «Símbolo del sistema»: `setx OLLAMA_KEEP_ALIVE 1h` y reinicia Ollama. 0. **Si el chat dice que el modelo no respondió:** en la Consola de RStudio ejecuta `source("global.R"); diagnosticar_llm()`. Te dice si se leyó el `.Renviron`, si la clave sirve y qué modelos puedes usar. 1. **Mide dónde se va el tiempo.** En la Consola de RStudio: `source("R/diagnostico.R"); diagnosticar_chat()`. Te dice si es la búsqueda, la clave de IA o el modelo. 2. **Usa un modelo más rápido/pequeño** (por ejemplo, un modelo «haiku», «mini» o «flash» del proveedor, o `llama3.2:3b` en Ollama). 3. **Cambia el tiempo máximo de espera** (por defecto 40 s) en `.Renviron`: `INFOCHAT_TIMEOUT=25`. 4. **Ver tiempos en vivo:** pon `INFOCHAT_DEBUG=1` en `.Renviron` y mira la Consola: cada pregunta imprime tiempo de búsqueda, tamaño del prompt y tiempo total. 5. **Sin IA** deja `INFOCHAT_LLM=ninguno`: las respuestas son instantáneas.

## Para el profesor / informe

- `docs/informe.md`: objetivos, arquitectura, metodología de minería de datos, limitaciones y guion de presentación.
- `CHANGELOG.md`: qué cambió en cada versión.
- Pruebas automáticas (sin internet): `Rscript tests/testthat.R` · Evaluación de la búsqueda: `Rscript tests/eval_recuperacion.R`.

### Estructura

| Archivo | Rol |
|----|----|
| `app.R`, `global.R`, `ui.R`, `server.R`, `config.R` | Aplicación Shiny y parámetros |
| `www/estilos.css`, `www/chat_flotante.js` | Diseño claro/oscuro, portal y chat flotante |
| `R/interfaz_portal.R` | Tarjetas, portada, lector y tema de gráficos |
| `R/scraper_eldeber.R` | Extracción (sitemap de noticias primero, luego HTML): robots.txt y pausas |
| `R/limpieza_texto.R` | Normalización, stopwords, stemming en español |
| `R/mineria_datos.R` | Frecuencias, temas, entidades, K-Means, tendencias, gráficos |
| `R/embeddings.R` | Búsqueda: BM25 + LSA + palabras clave, puerta de cobertura, MMR |
| `R/deteccion_cambios.R` | Hash SHA-256, notas nuevas, titulares y portada |
| `R/base_datos.R` | SQLite: `noticias`, `cambios`, `preguntas`, `embeddings`, `portadas`, `extracciones` |
| `R/chatbot_rag.R` | Intención, recuperación, prompt, ellmer, fuentes y verificación de cifras |
| `R/programador_tareas.R` | Ciclo de actualización y tarea de Windows |
| `tests/` | Pruebas automáticas y evaluación |

## Hallazgos sobre El Deber (consultado el 14/11/2026)

- `https://eldeber.com.bo/sitemap-news.xml` entrega, con una sola solicitud, las notas recientes con URL, fechas (UTC; la app las pasa a hora de La Paz), título y palabras clave. Se usa antes que el HTML.
- `robots.txt` permite rastrear la raíz y prohíbe rutas como `/buscar/`, `/portadas/` y `/service/`; no declara `Crawl-delay` (igual se esperan 2–5 s).
- `/bolivia` está desactualizada: la sección nacional vigente es `/pais`. Deportes se publica en `diez.bo` (mismo grupo).

## Qué está verificado y qué no (lee esto antes de presentar)

**Verificado** (pruebas automáticas + navegador real con datos de prueba): portada, filtros, búsqueda, lector, modo claro/oscuro (sin errores de JavaScript), botón flotante, tecla `/`, Esc, vista de celular, tablas y gráficos en ambos modos, lógica del chat (intenciones, abstención, seguimiento, fuentes, cifras), ciclo de actualización con la red simulada, y el formato real del sitemap y `robots.txt`.

**No verificado** (mi entorno no puede instalar de CRAN ni descargar noticias reales): - Los paquetes reales `text2vec`, `polite`, `robotstxt`, `ellmer` y `shinychat` no se ejecutaron: usé sustitutos mínimos. **El cuadro del chat en sí (mensajes, burbujas, caja de texto) no pude verlo**; solo su contenedor flotante. Si se ve mal en tu PC, es el primer lugar donde mirar. - La **mejora de velocidad (v1.3)** se probó con un modelo falso de 6 s en un navegador real (el listado responde en 0,2 s mientras el modelo piensa; la respuesta llega después), pero **no con ellmer ni un modelo real**: la latencia real depende de tu proveedor/modelo. Las respuestas del modelo aparecen completas, no letra por letra. - **Conversación general (v1.4):** probada con modelos falsos y en navegador real (memoria del nombre, preguntas de noticias con fuentes, abstención). La **calidad de las respuestas de `llama3.1`** y su velocidad en tu PC no pude medirlas. Ollama usa 2048 tokens de contexto por defecto, por eso los prompts de noticias se recortan (3500 caracteres de fuentes). - Los selectores HTML de las notas se probaron con HTML simulado. - La calidad de la búsqueda se midió con 32 notas y 21 preguntas **sintéticas** (los umbrales se calibraron ahí): son cifras orientativas. - Las imágenes de las notas se cargan desde el servidor de El Deber; no pude probar eso sin internet.

## Ética y límites {#ética-y-límites}

Respeta `robots.txt` y los [términos de uso](https://eldeber.com.bo/terminos); pausas de 2–5 s; User-Agent identificable; guarda solo lo necesario; no redistribuye contenido: en pantalla solo hay titular, resumen y un extracto corto (`EXTRACTO_MAX_CHARS`) con enlace a la nota original. Las imágenes se cargan directo del sitio de El Deber, no se copian (se pueden desactivar con `MOSTRAR_IMAGENES <- FALSE` en `config.R`). No guarda IP ni usuarios; las preguntas se guardan anónimas (desactívalo con `GUARDAR_HISTORIAL_PREGUNTAS <- FALSE`). Las respuestas pueden tener errores: verifica en la fuente. No es un servicio oficial de El Deber.
