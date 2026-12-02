# Cambios

## 1.4.4 (29/11/2026) — reintentos ante «servicio saturado» (503) y modelo de respaldo
- Causa hallada con el aviso de la v1.4.2: Google respondió **503 «alta demanda»** con `gemini-3.8-flash` (error temporal del servicio, no de la configuración).
- **Reintentos automáticos** (2) ante errores temporales (503, 429, 500/502/504, «alta demanda») con espera de 2 y 4 s, dentro del tiempo máximo.
- **Modelo de respaldo** opcional: `INFOCHAT_MODELO_RESPALDO` (p. ej. `gemini-3.5-flash-lite`); el último reintento lo usa.
- El motivo mostrado en el chat ya no trae los códigos de color de la consola (`[38;5;232m…`), y el consejo depende del error: temporal / límite de uso / clave o modelo.
- +1 prueba (reintentos, respaldo, limpieza). Total: 67 pruebas, 0 fallos.

## 1.4.3 (29/11/2026) — diagnóstico de la IA y aviso «Pensando…» correcto
- **Error de interfaz:** el aviso «Pensando… (con Ollama…)» salía siempre, aunque usaras Google o Anthropic. Ahora solo dice «con Ollama» si de verdad usas Ollama.
- **Nueva herramienta `diagnosticar_llm()`** (Consola de RStudio): comprueba si se leyó el `.Renviron`, si la clave está presente, **lista los modelos que tu clave de Google puede usar**, avisa si tu `INFOCHAT_MODELO` no está entre ellos y hace una prueba real mostrando el motivo si falla.
- +1 prueba. Total: 66 pruebas, 0 fallos.

## 1.4.2 (29/11/2026) — el chat dice por qué el modelo no respondió
- Cuando el modelo de IA no responde, el aviso ahora indica **el proveedor real** (antes siempre hablaba de Ollama aunque usaras Google o Anthropic), el **motivo concreto** (clave, modelo retirado, cuota, tiempo agotado) y qué revisar. Las claves se ocultan si aparecieran en un mensaje de error.
- `.Renviron.example`: aviso de que los modelos de Google se retiran con el tiempo y conviene usar un Flash vigente.
- +1 prueba. Total: 65 pruebas, 0 fallos.

## 1.4.1 (29/11/2026) — el chat entiende la nota que tienes abierta y respeta el formato que pides
- **Nota abierta como contexto:** si abres una noticia en el portal y preguntas «dame una lista de esos 11 viajes», «resume esta nota» o «¿qué dice el artículo sobre Uruguay?», el chat responde sobre **esa nota**. Antes la trataba como una búsqueda nueva y mostraba un listado de noticias parecidas.
- **Formato pedido:** las instrucciones al modelo ahora piden respetar lo que pidas (lista numerada completa, dato puntual, tabla, resumen). El límite de ~150 palabras ya no aplica a listas ni a detalles completos.
- La nota abierta se olvida al cambiar de tema o al iniciar una conversación nueva (solo vive en RAM).
- +2 pruebas (nota abierta y prompt con formato). Total: 64 pruebas, 0 fallos.

## 1.4.0 (15/11/2026) — el chat conversa, y se corrige la llamada a Ollama
**Chat**
- **Conversación general** (con IA activa): saluda, recuerda lo dicho («me llamo Jimmy») y responde preguntas cotidianas o de conocimiento general, marcando que **no provienen de El Deber** y sin fuentes. Las preguntas de noticias siguen respondiendo solo con notas citadas y con la abstención exacta cuando no hay información. Se puede desactivar con `INFOCHAT_GENERAL=0`.
- **Memoria de la conversación** (últimos 6 mensajes) solo en RAM; no se guarda nada de la conversación general en la base de datos.
- Las intenciones de «listado» ya no se disparan con frases cotidianas («paso a paso», «qué pasa si…», «los principales ríos», «una hora»).
- Si el modelo se abstiene en algo que no pedía noticias, el chat conversa en su lugar.
- **Indicador «Pensando…» dentro del chat** (antes una notificación que tapaba el pie) y **barra de desplazamiento vertical** visible en el chat, en modo claro y oscuro.
- Precarga del modelo de Ollama al abrir la app.

**Errores corregidos (hallados al revisar la documentación de ellmer)**
- `chat_async()` **no acepta `echo`**: el argumento se enviaba al modelo como parte del mensaje. Ahora `echo = "none"` se fija al crear el chat.
- Ollama usa solo **2048 tokens de contexto** por defecto: los prompts de noticias se acortan a 3500 caracteres de fuentes para Ollama (si no, el modelo perdía sus reglas).
- Con Ollama, si no se indica modelo se usa `llama3.1`.

**Calidad:** +40 pruebas (`test-general.R`, doble de `chat_async` con la firma real de ellmer) y verificación en navegador.

## 1.3.0 (15/11/2026) — chat rápido y robusto
**Causa de la lentitud (medida):** la búsqueda local tarda ~0,15 s; el tiempo se iba en la llamada al modelo de IA (síncrona, con prompts grandes y sin aviso) y en un fallo de la actualización automática que relanzaba procesos en bucle.

**Chat**
- **Respuesta asíncrona**: el modelo se llama sin bloquear la app; hay indicador de «buscando/escribiendo» y tiempo máximo (`INFOCHAT_TIMEOUT`, 40 s). Si el modelo falla o tarda, se muestran las notas encontradas con sus fuentes y un aviso claro.
- **Los listados no usan el modelo** (recientes, sección, importantes, qué cambió): respuesta instantánea.
- **Prompts más cortos** (presupuesto de caracteres por intención) → respuestas más rápidas y baratas.
- Cachés: modelo de búsqueda (se relee solo si cambia el archivo) y estadísticas de tendencias; precalentamiento al abrir la app.
- `diagnosticar_chat()` mide búsqueda y modelo e indica el cuello de botella; `INFOCHAT_DEBUG=1` imprime tiempos por pregunta.

**Actualización automática (error grave corregido)**
- El observador leía `rv$proc` dentro de `lanzar()`; cuando un proceso fallaba se relanzaba sin fin (cada pocos segundos, lanzando Rscript y consultando El Deber, con avalancha de avisos). Ahora usa `isolate`, espera mínima entre lanzamientos (5 min automático, 1 min manual) y avisa una vez si falla.

**Calidad**
- +2 archivos de pruebas (`test-velocidad.R`, `test-autoactualizacion.R`) incluida una prueba de regresión del bucle; verificación en navegador con modelo falso lento.
- Pendiente: respuesta en streaming (no verificable sin ellmer/shinychat reales).

## 1.2.0 (15/11/2026) — portal, modo oscuro y chat siempre disponible
**Interfaz**
- Nuevo diseño tipo portal de noticias (propio, no copia el de El Deber): titular destacado, «Lo último», tarjetas por sección con colores, buscador, palabras en tendencia y lector con extracto corto + enlace a la nota original.
- **Modo claro y oscuro** con botón en la barra; por defecto sigue la preferencia del sistema. Fondo crema suave / gris azulado (nunca blanco o negro puros). Los gráficos y tablas también cambian.
- **Chat flotante** disponible en todas las pestañas: botón 💬, burbuja de invitación (una vez por sesión), atajo `/` para abrirlo y `Esc` para cerrarlo, sugerencias, botón «Preguntar» en cada noticia, «Nueva conversación», pantalla completa en celular.
- Selector de sección como pastillas, ajustes de actualización en una ventana emergente, tablas DT en español sin descargar nada de internet.

**Chat**
- Charla básica (saludos, gracias, «¿qué puedes hacer?») sin buscar noticias ni gastar el modelo. Antes `hola` respondía «No encontré información suficiente».
- Si no hay clave de API válida se usa el modo sin IA directamente (antes se intentaba llamar al modelo en cada pregunta) y la cabecera del chat lo indica.
- «Última actualización: NA» ya no aparece en los mensajes.

**Errores hallados al probar en un navegador real y corregidos**
- Un manejador de mensajes de JavaScript con un número incorrecto de argumentos bloqueaba por completo la conexión de Shiny (la pantalla quedaba vacía).

**Documentación y calidad**
- README reescrito para principiantes (instalación paso a paso, uso, solución de problemas, qué está verificado).
- +40 pruebas (interfaz, charla, modo sin IA) y verificación en Chromium con capturas en `docs/capturas/`.

## 1.1.0 (14/11/2026) — auditoría y mejoras
Auditoría de la v1.0 con un corpus sintético de referencia y pruebas automáticas. Defectos hallados y corregidos:

**Recuperación (el núcleo del RAG)**
- *Defecto:* los términos que aparecían en una sola nota se descartaban, así que un nombre propio único (p. ej. una empresa) no se podía encontrar. *Ahora:* BM25 sobre el vocabulario completo.
- *Defecto:* ante preguntas fuera de tema la v1.0 se abstenía bien solo en ~40–60 % de los casos de la evaluación (devolvía notas con una palabra en común). *Ahora:* puerta de cobertura ponderada por rareza (100 % en la evaluación sintética).
- Bono de actualidad que solo reordena, MMR para diversificar fuentes, expansión de consulta con sinónimos del dominio.

**Datos y actualización**
- Se usa `sitemap-news.xml` (verificado en el sitio real) como fuente primaria: fechas fiables (UTC → La Paz), etiquetas y `lastmod`.
- Solo se vuelve a descargar una nota si su `lastmod` es posterior al guardado (antes: revisión rotativa a ciegas).
- Migración automática de bases v1.0; retención de preguntas (30 días) y portadas (14 días).
- *Error propio hallado por las pruebas:* `xml_ns_strip()` no elimina el prefijo `news:`, lo que habría dejado título, fecha y etiquetas del sitemap en `NA`. Se busca por nombre local.

**Chat**
- Preguntas con solo una sección ("noticias de deportes") listan esa sección; "inflación en Bolivia" sigue siendo búsqueda.
- Memoria de un turno ("la segunda", "más detalles") guardada solo en RAM de la sesión.
- Nuevas intenciones: tendencias y cronología.
- Control de cifras: advierte si el modelo escribe un número que no está en las fuentes.

**Calidad**
- Suite `testthat` (`Rscript tests/testthat.R`) y evaluación de recuperación (`tests/eval_recuperacion.R`).
- Requiere R ≥ 4.2.

## 1.0.0 (30/10/2026)
Versión inicial entregada.
