# InfoChat Bolivia — Informe del proyecto
*Asignatura: Minería de Datos · Fuente de datos: El Deber (eldeber.com.bo)*

## 1. Explicación en 5 puntos
1. **Qué es:** una aplicación web en R/Shiny con un chat en español que responde sobre las noticias de El Deber.
2. **De dónde saca los datos:** un scraper responsable (rvest + httr2 + polite) lee la portada y las secciones y guarda título, URL, fecha, autor, sección, resumen, texto y etiquetas en SQLite.
3. **Cómo se mantiene al día:** cada 15–30 min compara lo nuevo con lo guardado mediante hashes y detecta notas nuevas, titulares y textos modificados y cambios en la portada.
4. **Cómo piensa:** minería de texto (limpieza, stopwords, stemming, TF-IDF, LSA, K-Means, temas, entidades) y búsqueda híbrida (BM25 + LSA + palabras clave).
5. **Cómo responde:** RAG con ellmer: recupera las notas más relevantes, las entrega como contexto a un modelo de lenguaje que responde solo con ellas, y el sistema agrega siempre las fuentes (título, URL, fecha de consulta).

## 2. Nombre
**InfoChat Bolivia**

## 3. Objetivo general
Desarrollar un asistente conversacional en R que, mediante web scraping responsable, minería de texto y RAG, responda preguntas en español sobre las noticias de El Deber citando siempre la fuente.

## 4. Objetivos específicos
- Extraer de forma ética noticias de la portada y de las secciones Bolivia, Santa Cruz, Economía, Deportes y Mundo.
- Almacenar y versionar los datos en SQLite, detectando noticias nuevas y cambios por hash.
- Aplicar minería de texto: limpieza, tokenización, stopwords, stemming, frecuencias, temas, entidades y clustering.
- Implementar recuperación híbrida (BM25 + LSA + palabras clave, similitud coseno) que se abstenga cuando no hay evidencia.
- Construir un chatbot RAG que no invente información y cite fuentes.
- Ofrecer una interfaz Shiny con chat, tabla de noticias, análisis y registro de cambios.
- Actualizar automáticamente cada 15–30 min en Windows.

## 5. Arquitectura
```
 El Deber (sitemap-news.xml / HTML)         Usuario
        │  robots.txt + pausas 2–5 s        │ pregunta
        ▼                                   ▼
 scraper_eldeber.R ──► limpieza_texto.R   ui.R / server.R (shiny, bslib, shinychat, DT)
        │                    │                    │
        ▼                    ▼                    ▼
 deteccion_cambios.R ──► SQLite ◄── chatbot_rag.R ──► ellmer ──► LLM
   (hash, portada)     (noticias, cambios,   │  ▲
        ▲               preguntas,           │  └─ embeddings.R (BM25 + LSA, coseno)
        │               embeddings,           └──── mineria_datos.R (temas, entidades, clusters)
 programador_tareas.R   portadas)
 (proceso Rscript en 2.º plano / Programador de tareas de Windows)
```
La extracción corre en un **proceso aparte** para no bloquear la app.

**Interfaz (v1.2):** portal propio (portada con destacado, «Lo último», tarjetas, buscador, lector con extracto) + **chat flotante** disponible en todas las pestañas; modo claro/oscuro con variables CSS de Bootstrap 5.3 (`www/estilos.css`); comportamiento del chat en `www/chat_flotante.js`; piezas de HTML puras y probables en `R/interfaz_portal.R`. No replica el diseño ni los textos completos de El Deber: muestra titular, resumen y un extracto corto con enlace a la nota original.

## 6. Tecnologías
shiny, bslib, shinychat, DT · rvest, xml2, httr2, polite, robotstxt, jsonlite · dplyr, tidyr, stringr, stringi, lubridate, purrr, digest · tidytext, SnowballC, stopwords, text2vec, Matrix, (tm, igraph opcionales) · DBI, RSQLite · ellmer · ggplot2, processx.

## 7. Estructura de carpetas
Ver `README.md`. Datos en `data/` (SQLite, modelo `.rds`, respaldos diarios), gráficos en `output/graficos/`.

## 8. Modelo de base de datos
| Tabla | Campos principales |
|---|---|
| `noticias` | id, titulo, titulo_listado, url (único), seccion, autor, fecha_publicacion, fecha_modificacion, lastmod_sitemap, fuente_fecha, fecha_extraccion, fecha_ultima_vista, resumen, contenido, etiquetas, imagen, hash_contenido, tema, en_portada, estado |
| `cambios` | id, noticia_id → noticias, tipo_cambio (`noticia_nueva`, `titular_modificado`, `contenido_actualizado`, `portada_entra`, `portada_sale`), fecha_deteccion, detalle |
| `preguntas` | id, pregunta, respuesta, fecha_consulta, fuentes_utilizadas |
| `embeddings` | id, noticia_id → noticias, vector (texto), modelo, fecha |
| `portadas` | id, fecha_extraccion, seccion, posicion, url, titulo (instantánea de cada listado) |
| `extracciones` | id, fecha_inicio, fecha_fin, estado, n_encontradas, n_nuevas, n_actualizadas, mensaje |

## 9. Ejemplos de uso (comportamiento esperado)
| Pregunta | Qué hace el sistema |
|---|---|
| ¿Qué noticias son las más recientes? | Lista las 8 notas más recientes (resumen de una línea) + fuentes |
| ¿Qué está pasando hoy en Bolivia? | Notas con fecha de hoy, resumidas |
| ¿Qué noticias hay sobre economía? | Búsqueda híbrida; sección y tema forman parte del documento indexado |
| Busca noticias sobre inflación en Bolivia | Recupera notas con relevancia ≥ 0,12 **y** cobertura ≥ 0,34 de los términos de la pregunta; si ninguna, responde la frase de "sin información suficiente" |
| Dame un resumen de las últimas 10 noticias | Toma 10 notas, las resume y cita [1]…[10] |
| ¿Qué cambió en la portada desde la última actualización? | Entradas/salidas de portada y titulares modificados (tabla `cambios`) |
| ¿Qué noticias se publicaron en la última hora? | Filtra por fecha de publicación; si no hay, lo dice |
| ¿Cuáles son los temas más repetidos? | Palabras y temas más frecuentes calculados con tidytext |
| Resume esta noticia: [enlace] | Solo dominios permitidos; usa la nota guardada o la descarga (respetando robots.txt) |
| ¿Cuáles son las noticias más importantes del día? | Orden de la portada de El Deber (único indicador de importancia disponible) |
| ¿Qué noticias hay sobre deportes? | Pregunta solo con una sección: lista las últimas notas de esa sección |
| Dame más detalles de la segunda | Memoria de 1 turno (solo en RAM): amplía la fuente [2] de la respuesta anterior |
| Hola / gracias / ¿qué puedes hacer? | Charla básica y ayuda con ejemplos, sin buscar ni usar el modelo |
| ¿Qué está en tendencia hoy? | Palabras clave del sitemap que suben en 24 h respecto del resto de la semana |
| Dame una cronología del caso X | Busca las notas del tema y las ordena de la más antigua a la más reciente |

Respuesta típica: *"Según una noticia publicada hoy en El Deber, el Gobierno habilitó la importación de gas… [1]"* seguida de **Fuentes · El Deber · consultado el dd/mm/aaaa hh:mm** con título enlazado, sección y fecha.

## 10. Metodología de minería de datos (paso a paso)
1. **Adquisición:** listado de cada sección (titulares = enlaces dentro de h1/h2/h3 cuya URL termina en `_<número>`); metadatos de cada nota (`og:*`, JSON-LD, fecha en texto o en el ID de la URL); cuerpo = párrafos útiles sin menús, publicidad ni listas de enlaces.
2. **Limpieza:** minúsculas, sin tildes ni puntuación, sin enlaces ni números sueltos (solo para buscar; se muestra el texto original).
3. **Tokenización y stopwords:** lista Snowball en español + palabras muy comunes en periodismo.
4. **Stemming:** Snowball español (`SnowballC`).
5. **Frecuencias y palabras clave:** `tidytext::unnest_tokens` + conteo.
6. **Clasificación temática:** léxico por tema (política, economía, deportes, seguridad, sociedad, internacional) con el título contado doble y la sección como prior.
7. **Entidades (heurística):** secuencias capitalizadas, siglas y gazetario de lugares → personas, instituciones, lugares, fechas.
8. **Representación:** documento = título×3 + resumen×2 + etiquetas×2 + sección + tema + cuerpo. Se guarda el vocabulario **completo** (BM25) y, aparte, un espacio LSA de 60 dimensiones sobre los términos que aparecen al menos 2 veces.
9. **Clustering:** K-Means sobre los vectores LSA (k = 2…8 según tamaño); alternativa DBSCAN.
10. **Recuperación (v1.1):** relevancia = 0,40·BM25 normalizado + 0,30·coseno LSA + 0,30·coincidencia de palabras clave. Luego:
    - **Puerta de cobertura:** la nota debe contener al menos el 34 % (ponderado por rareza/idf) de los términos de la pregunta; los términos que no existen en el corpus cuentan como no encontrados. Es lo que permite abstenerse ante "Mundial de curling en Marte".
    - **Bono de actualidad** (hasta +15 %, vida media 72 h): solo reordena, nunca vuelve relevante una nota irrelevante.
    - **MMR** (λ = 0,75): evita que las 6 fuentes sean la misma noticia repetida.
    - **Expansión de consulta** con una lista editable de sinónimos del dominio (`SINONIMOS_CONSULTA`): compensa que BM25 es léxico.
    - **Por qué no TF-IDF + LSA solos (v1.0):** el nombre propio que aparece en una sola nota era inencontrable y no había forma de abstenerse.
11. **Detección de cambios:** SHA-256 de título+cuerpo normalizado; comparación de titulares e instantáneas de portada; una nota se vuelve a descargar solo si el `lastmod` del sitemap es posterior al guardado.
11b. **Tendencias:** razón (recientes+1)/(previas+1) de cada palabra clave del sitemap, 24 h frente al resto de la semana.
11c. **Control de cifras:** si la respuesta del modelo contiene un número de 2+ dígitos que no aparece en las fuentes enviadas, se agrega la advertencia «Verifica estas cifras». Atrapa el error más dañino, no garantiza que el resto sea cierto.
12. **RAG:** recuperación → contexto numerado → LLM con reglas estrictas → fuentes agregadas por código.
13. **Estadísticas y gráficos:** notas por sección, palabras frecuentes, publicaciones por día y temas.

## 11. Posibles problemas y soluciones
| Problema | Solución |
|---|---|
| El Deber cambia su HTML | Selectores con respaldos (meta → JSON-LD → texto); `diagnosticar_articulo()` para depurar |
| `robots.txt` bloquea una ruta | Se respeta: la sección se omite; no se desactiva la verificación |
| Notas tras suscripción (paywall) | Solo se guarda lo visible; el resumen (`og:description`) queda como respaldo |
| Sección `/bolivia` obsoleta | Se usa `/pais` |
| Deportes en otro dominio (`diez.bo`) | Permitido explícitamente |
| Fecha no disponible | Respaldo: ID con marca de tiempo; si no, fecha de extracción |
| Alucinaciones del LLM | Prompt restrictivo, umbral de relevancia, mensaje exacto de "sin información", fuentes generadas por código |
| Inyección de instrucciones en el texto de las notas | El prompt declara las fuentes como datos, no instrucciones |
| Latencia del ciclo | Proceso en segundo plano, tope de notas por ciclo |
| Pocas notas → LSA débil | Con < 5 notas se usa solo búsqueda por palabras clave |
| Paráfrasis sin palabras en común | Límite conocido de la búsqueda léxica: se mitiga con `SINONIMOS_CONSULTA`; la solución real son embeddings neuronales (ver mejoras futuras) |
| Umbrales calibrados con datos sintéticos | Recalibrar `UMBRAL_RELEVANCIA` / `COBERTURA_MINIMA` con preguntas reales usando `tests/eval_recuperacion.R` |
| "Importancia" no medible | Se usa posición en portada y se declara |
| Costo del LLM | Ollama local o modo sin modelo |

## 12. Mejoras futuras
Embeddings neuronales multilingües (Ollama + `ragnar`); NER real (`udpipe`/spaCy); grafo de entidades con `igraph`; análisis de sentimiento; alertas por tema; PostgreSQL (`RPostgres`); despliegue en shinyapps.io/Posit Connect; evaluación del RAG con un conjunto de preguntas de referencia; ampliar a otros medios con su permiso.

## 13. Guion breve para presentar (≈5 min)
1. **Problema (30 s):** hay mucha información y es difícil saber qué cambió; queremos preguntar en lenguaje natural y ver la fuente.
2. **Solución (30 s):** InfoChat Bolivia: scraper ético → SQLite → minería de texto → RAG → chat en Shiny.
3. **Demo (2 min):** pregunta "¿qué noticias hay sobre economía?", muestra las fuentes; pregunta algo inexistente para mostrar que no inventa; abre *Cambios* y *Análisis*.
4. **Minería (1 min):** limpieza → stemming → BM25/LSA → coseno → K-Means → hash para cambios.
5. **Ética y límites (45 s):** robots.txt, pausas, sin redistribución, cita de fuentes, errores posibles del modelo.
6. **Cierre (15 s):** trabajo futuro y preguntas.

## 14. Consideraciones éticas y técnicas
Respeto de términos y `robots.txt`; pausas aleatorias de 2–5 s y tope por ciclo; User-Agent identificable; extracción solo de lo necesario; cita de fuente y enlace en toda respuesta; sin datos personales (las preguntas se guardan sin IP ni usuario y se puede desactivar); aviso de proyecto académico; priorizar RSS/sitemap si existen; sin redistribución masiva.

## Rendimiento del chat (v1.3)
Se midió por etapas: búsqueda local ≈ 0,15 s; llamada al modelo = resto del tiempo. Medidas: respuesta asíncrona con tiempo máximo y respaldo extractivo, listados sin modelo, presupuesto de prompt (6000 caracteres), cachés y precalentamiento. Se corrigió además un bucle de relanzamiento de la actualización automática (dependencia reactiva indebida), cubierto por prueba de regresión. Limitación: la latencia real del modelo depende del proveedor y no se pudo medir con ellmer real.

## Conversación general (v1.4)
Con IA activa el chat clasifica cada mensaje: charla básica (respuesta fija), noticias (RAG con fuentes y abstención exacta) o conversación general (modelo sin fuentes, con memoria de 6 mensajes solo en RAM, marcada como «no proviene de El Deber»). La clasificación usa pistas léxicas («noticias», «hoy», «El Deber»…) y la evidencia recuperada; si el modelo se abstiene en algo no periodístico, se conversa. Se corrigió la llamada asíncrona a ellmer (`chat_async` no admite `echo`) y se ajustó el prompt al contexto de 2048 tokens de Ollama.
