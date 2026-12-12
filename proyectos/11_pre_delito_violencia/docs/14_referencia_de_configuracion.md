# Referencia de configuración (todas las claves de `settings.yaml`)

> **Este archivo se genera solo** (`python -m preproc.config.reference`). No lo edites a mano: cambia el comentario en `configs\settings.yaml` y vuelve a generarlo. Una prueba automática avisa si quedan distintos.

**Cómo leerlo:** cada fila es una clave. Se escribe en el YAML con su ruta, por ejemplo `dataset.csv.separador` significa `dataset:` → `csv:` → `separador:`. **Por defecto** es el valor que se usa si no escribes la clave. Regla general: **todo lo que modifica datos viene apagado**. Las listas y diccionarios vacíos (`[]`, `{}`) se llenan con tus columnas.

## 1. proyecto

| Clave | Por defecto | Qué hace |
|---|---|---|
| `proyecto.nombre` | `"Proyecto_sin_nombre"` | QUÉ ES: nombre corto de tu proyecto. Aparece en el log y en los reportes. OPCIONES: cualquier texto entre comillas. |
| `proyecto.descripcion` | `""` | QUÉ ES: nota libre para recordar de qué trata el proyecto. Aparece en el resumen de la ejecución. OPCIONES: cualquier texto entre comillas, o "" para dejarlo vacío. |
| `proyecto.version_plantilla` | `"2.1.1"` | QUÉ ES: versión de la plantilla con la que escribiste este archivo. Solo informa. OPCIONES: normalmente no la cambies. Si no coincide con la plantilla, solo se avisa en el log. |
| `proyecto.directorio_entrada` | `"datos/entrada"` | QUÉ ES: carpeta donde se busca tu dataset cuando en dataset.ruta escribes SOLO el nombre del archivo. OPCIONES: una ruta de carpeta relativa al proyecto, por ejemplo "datos/entrada". |
| `proyecto.directorio_salida` | `"salidas"` | QUÉ ES: carpeta donde se guardan los resultados. Cada ejecución crea dentro su propia carpeta nueva (ejecucion_AAAAMMDD_HHMMSS), así que nunca se sobrescribe nada. OPCIONES: una ruta de carpeta relativa al proyecto (por ejemplo "salidas") o una ruta absoluta. |

## 2. dataset

| Clave | Por defecto | Qué hace |
|---|---|---|
| `dataset.ruta` | `""` | QUÉ ES: el archivo de datos que se va a limpiar. OPCIONES: solo el nombre ("ventas.csv", se busca en directorio_entrada) \| ruta relativa al proyecto ("datos/ejemplos/mixto.csv") \| ruta absoluta ("C:/Datos/ventas.csv"). En Windows usa "/" o "\\" (doble barra). |
| `dataset.formato` | `"csv"` | QUÉ ES: el tipo de archivo que vas a leer. Debe coincidir con la extensión del archivo. OPCIONES: "csv" \| "excel" \| "parquet" |
| `dataset.csv.separador` | `","` | QUÉ ES: el carácter que separa las columnas en el CSV. OPCIONES: "," \| ";" (los CSV de Excel en español suelen usar ";") \| "\t" (tabulador) \| "\|" |
| `dataset.csv.codificacion` | `"utf-8"` | QUÉ ES: la "tabla de caracteres" del archivo. Si ves letras raras (Ã³, �), este valor está mal. OPCIONES: "utf-8" \| "utf-8-sig" \| "cp1252" \| "latin-1" |
| `dataset.csv.decimal` | `"."` | QUÉ ES: el símbolo que separa los decimales en los números del archivo. OPCIONES: "." (3.14) \| "," (3,14) |
| `dataset.excel.hoja` | `0` | QUÉ ES: la hoja del Excel que se lee. OPCIONES: 0 (la primera hoja) \| otro número (1 = segunda hoja...) \| el nombre exacto entre comillas ("Ventas") |
| `dataset.valores_nulos` | `["", "NA", "N/A", "NULL", "null", "NaN", "nan"]` | QUÉ ES: textos que se consideran "valor ausente" (nulo) al leer el archivo. CUIDADO: si "NA" es un dato real en tu archivo (por ejemplo Namibia), quítalo de la lista. OPCIONES: una lista de textos entre comillas. Puedes agregar los tuyos, por ejemplo "NS/NR" o "Sin dato". |
| `dataset.muestra_filas` | `null` | QUÉ ES: cuántas filas leer. Sirve para probar rápido con un archivo muy grande. OPCIONES: null (leer todo) \| un número entero, por ejemplo 1000 (solo las primeras 1000 filas) |
| `dataset.columnas_obligatorias` | `[]` | QUÉ ES: columnas que DEBEN existir en el archivo. Si falta alguna, el proceso se detiene con un error claro. OPCIONES: una lista de nombres de columna, o [] si ninguna es obligatoria. |
| `dataset.columnas_conservar` | `[]` | QUÉ ES: lista de columnas que SÍ quieres usar (las demás se descartan del procesamiento). Además entran las obligatorias, los identificadores y las que aparezcan en "variables". OPCIONES: [] (usar todas las columnas) \| una lista de nombres de columna. |
| `dataset.columnas_excluir` | `[]` | QUÉ ES: columnas que NO quieres procesar. El archivo original no se toca. OPCIONES: [] (no excluir ninguna) \| una lista de nombres de columna. |
| `dataset.identificadores` | `[]` | QUÉ ES: columnas que identifican cada registro (una clave, como un id). Nunca se tratan como datos para modelar. OPCIONES: [] \| una lista de nombres de columna, por ejemplo ["id_venta"]. |
| `dataset.leer_como_texto` | `[]` | QUÉ ES: columnas que deben leerse como texto aunque parezcan números (para no perder ceros a la izquierda en códigos). OPCIONES: [] \| una lista de nombres de columna, por ejemplo ["codigo_postal"]. |
| `dataset.proteger_codigos` | `true` | QUÉ ES: protección automática de códigos. Si una columna del CSV parece número pero tiene ceros a la izquierda ("007", "05") o números de 16 dígitos o más, se lee como TEXTO para no perder esos ceros ni redondear el número; la plantilla te avisa. OPCIONES: true (proteger; recomendado) \| false (leer todo lo que parezca número como número). |

## 3. variables

| Clave | Por defecto | Qué hace |
|---|---|---|
| `variables.numericas` | `[]` | QUÉ ES: columnas que TÚ declaras numéricas (montos, edades, cantidades, porcentajes...). OPCIONES: [] \| una lista de nombres de columna. |
| `variables.categoricas` | `[]` | QUÉ ES: columnas que TÚ declaras categóricas (etiquetas o grupos). Útil para códigos con números (1, 2, 3...) que en realidad son categorías. OPCIONES: [] \| una lista de nombres de columna. |
| `variables.temporales` | `[]` | QUÉ ES: columnas que TÚ declaras de fecha u hora. OPCIONES: [] \| una lista de nombres de columna. |
| `variables.identificadoras` | `[]` | QUÉ ES: columnas identificadoras (claves). Es lo mismo que dataset.identificadores; puedes usar cualquiera de las dos. OPCIONES: [] \| una lista de nombres de columna. |
| `variables.revision_manual` | `[]` | QUÉ ES: columnas que quieres revisar tú antes de decidir qué hacer con ellas. No se limpian automáticamente. OPCIONES: [] \| una lista de nombres de columna. |

## 4. deteccion

| Clave | Por defecto | Qué hace |
|---|---|---|
| `deteccion.activar` | `true` | QUÉ ES: interruptor de la detección automática. OPCIONES: true (detecta los tipos) \| false (solo se usan las listas de la sección 3). |
| `deteccion.max_categorias_absolutas` | `30` | QUÉ ES: tope de categorías distintas para llamar "categórica" a una columna de pocas categorías (baja cardinalidad). OPCIONES: un número entero positivo. Con 30, una columna con hasta 30 valores distintos puede ser categórica. |
| `deteccion.max_proporcion_unicos_categorica` | `0.5` | QUÉ ES: además del tope anterior, los valores distintos no pueden ser más de esta fracción de las filas. OPCIONES: un número entre 0 y 1 (0.5 = la mitad de las filas). |
| `deteccion.max_categorias_alta_cardinalidad` | `100` | QUÉ ES: tope de categorías para las columnas categóricas de "alta cardinalidad" (muchas categorías; conviene revisar si agruparlas). OPCIONES: un número entero mayor que max_categorias_absolutas. Con 100: de 31 a 100 categorías es alta cardinalidad. |
| `deteccion.max_proporcion_unicos_alta_cardinalidad` | `0.2` | QUÉ ES: para alta cardinalidad, los valores distintos no pueden pasar de esta fracción de las filas. OPCIONES: un número entre 0 y 1 (0.2 = el 20 % de las filas). |
| `deteccion.min_proporcion_unicos_identificador` | `0.95` | QUÉ ES: si el NOMBRE de la columna parece un id, se confirma como identificadora cuando esta fracción de sus valores son distintos. OPCIONES: un número entre 0 y 1 (0.95 = el 95 % o más de los valores son distintos). |
| `deteccion.max_unicos_entero_ambiguo` | `10` | QUÉ ES: un entero con este número de valores distintos o menos es ambiguo (¿cantidad o categoría?) y se manda a revision_manual. OPCIONES: un número entero positivo. |
| `deteccion.min_proporcion_fechas_validas` | `0.9` | QUÉ ES: un texto se considera fecha si esta fracción de sus valores coincide con algún formato de formatos_fecha. OPCIONES: un número entre 0 y 1 (0.90 = el 90 % o más). |
| `deteccion.min_proporcion_texto_numerico` | `0.9` | QUÉ ES: un texto compuesto por números se considera numérico si esta fracción de sus valores son números. Con el 100 % -> numérica; con menos -> revision_manual. OPCIONES: un número entre 0 y 1 (0.90 = el 90 % o más). |
| `deteccion.formatos_fecha` | `["%Y-%m-%d", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %…` | QUÉ ES: los ÚNICOS formatos de fecha que se reconocen. La plantilla no adivina si 03/04/2026 es 3 de abril o 4 de marzo. Si tus fechas tienen otro formato, agrégalo aquí (por ejemplo "%d.%m.%Y"). OPCIONES: una lista de formatos de Python entre comillas. %Y año de 4 cifras \| %m mes \| %d día \| %H hora \| %M minuto \| %S segundo. |
| `deteccion.patrones_identificador` | `["(^\|_)id($\|_)", "identificador", "(^\|_)uuid($\|_)", "(^\|_…` | QUÉ ES: patrones (expresiones regulares) del nombre de una columna que hacen sospechar que es un identificador. Se comparan con el nombre en minúsculas, sin tildes y con guiones bajos ("Código Depto" -> "codigo_depto"). "(^\|_)id($\|_)" = la palabra "id" sola, al inicio, al final o entre guiones bajos (id_venta, cliente_id). Así "ancho_ideal" NO cuenta como identificador. OPCIONES: una lista de patrones entre comillas SIMPLES ('...'). Puedes agregar los tuyos. |
| `deteccion.patrones_codigo` | `["(^\|_)cod($\|_)", "codigo", "(^\|_)code($\|_)"]` | QUÉ ES: patrones del nombre que hacen sospechar un "código" (una categoría escrita con números). OPCIONES: una lista de patrones entre comillas SIMPLES ('...'). |
| `deteccion.max_filas_muestra` | `10000` | QUÉ ES: en datasets enormes, las pruebas de patrones usan una muestra fija (siempre la misma) de este tamaño. OPCIONES: un número entero positivo, por ejemplo 10000. |

## 5. limpieza

| Clave | Por defecto | Qué hace |
|---|---|---|
| `limpieza.activar` | `false` | QUÉ ES: interruptor general de la limpieza. En false no se ejecuta ningún paso de abajo. OPCIONES: true \| false |
| `limpieza.duplicados.activar` | `false` | QUÉ ES: interruptor del paso de duplicados. OPCIONES: true \| false |
| `limpieza.duplicados.subset` | `[]` | QUÉ ES: qué columnas definen que dos filas son "la misma". Si se repite esa combinación, es un duplicado. OPCIONES: [] (la fila completa idéntica) \| una lista de columnas clave, por ejemplo ["id_venta"] o ["id_boleta", "fecha"]. |
| `limpieza.duplicados.conservar` | `"first"` | QUÉ ES: de un grupo de filas repetidas, cuál se considera "la original". OPCIONES: "first" (la primera) \| "last" (la última) |
| `limpieza.duplicados.accion` | `"marcar"` | QUÉ ES: qué hacer con las filas repetidas. OPCIONES: "marcar" (agrega la columna es_duplicado con 0/1 y NO borra nada) \| "eliminar" (borra las repetidas; exige autorizar_eliminacion: true) |
| `limpieza.duplicados.autorizar_eliminacion` | `false` | QUÉ ES: permiso explícito para BORRAR filas duplicadas. Si accion es "eliminar" y esto está en false, la plantilla se detiene. OPCIONES: false (no se permite borrar) \| true (se permite) |
| `limpieza.conversion_numerica.activar` | `false` | QUÉ ES: interruptor del paso. En este ejemplo ninguna columna está guardada como texto. OPCIONES: true \| false |
| `limpieza.conversion_numerica.por_columna` | `{}` | QUÉ ES: las reglas de cada columna de texto que quieres convertir. decimal: "." \| ","   (el símbolo decimal del texto) separador_miles: null \| "." \| "," \| " " \| "_"   (el separador de miles del texto) marcar_no_convertibles: true (agrega <col>__no_convertible con 0/1) \| false OPCIONES: {} (ninguna) \| un bloque por columna. EJEMPLO: monto_texto: { decimal: ",", separador_miles: ".", marcar_no_convertibles: true } |
| `limpieza.infinitos.activar` | `false` | QUÉ ES: interruptor del paso. En este ejemplo no hay infinitos. OPCIONES: true \| false |
| `limpieza.infinitos.columnas` | `[]` | QUÉ ES: en qué columnas numéricas se buscan. OPCIONES: [] (todas las numéricas) \| una lista de columnas. |
| `limpieza.infinitos.accion` | `"a_nulo"` | QUÉ ES: qué hacer con los infinitos. OPCIONES: "a_nulo" (quedan vacíos y luego se pueden imputar) \| "conservar" (solo contarlos) |
| `limpieza.nulos_numericos.activar` | `false` | QUÉ ES: interruptor del paso. OPCIONES: true \| false |
| `limpieza.nulos_numericos.agregar_indicador` | `true` | QUÉ ES: agrega una columna <columna>__era_nulo (0/1) para recordar qué filas estaban vacías. OPCIONES: true \| false |
| `limpieza.nulos_numericos.por_columna` | `{}` | QUÉ ES: la estrategia para cada columna numérica con vacíos. OPCIONES de estrategia: "media" \| "mediana" \| "moda" (si hay empate gana el valor menor) \| "constante" (escribe valor: un número) \| "por_grupo" (agrupar_por: [columnas], estadistico: "media" \| "mediana" \| "moda", respaldo: "global" \| "ninguno") \| "knn" (columnas_auxiliares: [columnas numéricas], n_vecinos: 5, pesos: "uniforme" \| "distancia") EJEMPLO KNN: precio_unitario: { estrategia: "knn", columnas_auxiliares: ["cantidad", "monto_total"], n_vecinos: 5 } |
| `limpieza.outliers.activar` | `false` | QUÉ ES: interruptor del paso. OPCIONES: true \| false |
| `limpieza.outliers.autorizar_eliminacion` | `false` | QUÉ ES: permiso explícito para BORRAR filas atípicas (accion "eliminar"). Sin esto, la plantilla se detiene. OPCIONES: false \| true |
| `limpieza.outliers.agregar_indicador` | `true` | QUÉ ES: con "limitar" o "a_nulo" agrega <columna>__atipico (0/1) para saber qué filas cambiaron. OPCIONES: true \| false |
| `limpieza.outliers.por_columna` | `{}` | QUÉ ES: la regla de cada columna numérica. Cada columna lleva un metodo (cómo detectar) y una accion (qué hacer). metodo:  "iqr" (usa factor; por defecto 1.5) \| "zscore" (usa umbral; por defecto 3) \| "regla_negocio" (usa minimo y/o maximo que tú fijas) \| "winsor" (usa percentil_inferior y percentil_superior; por defecto 0.01 y 0.99) accion:  "conservar" (solo reportar) \| "marcar" (agrega <col>__atipico) \| "limitar" (recorta al límite) \| "a_nulo" (queda vacío y luego se puede imputar) \| "eliminar" (borra la fila; exige autorizar_eliminacion: true) OPCIONES: {} (ninguna) \| un bloque por columna, como los de abajo. |
| `limpieza.categorias.activar` | `false` | QUÉ ES: interruptor de la limpieza de etiquetas. OPCIONES: true \| false |
| `limpieza.categorias.columnas` | `[]` | QUÉ ES: a qué columnas se aplican los espacios y las mayúsculas. OPCIONES: [] (todas las columnas categóricas) \| una lista de columnas para limitarlo. |
| `limpieza.categorias.espacios` | `true` | QUÉ ES: quita espacios sobrantes al inicio, al final y repetidos en medio ("La  Paz " -> "La Paz"). También une las tildes escritas "aparte" (típico de Mac o Excel: "José" que se ve igual pero cuenta como otra categoría) y quita caracteres invisibles. OPCIONES: true \| false |
| `limpieza.categorias.mayusculas` | `null` | QUÉ ES: cómo se escriben las letras de las etiquetas. OPCIONES: null (no cambia nada) \| "titulo" (La Paz) \| "mayusculas" (LA PAZ) \| "minusculas" (la paz) |
| `limpieza.categorias.mapa_equivalencias` | `{}` | QUÉ ES: tabla de equivalencias para unir etiquetas escritas distinto. SOLO se corrige lo que escribas aquí; no hay correcciones "aproximadas". Se compara con el texto ya sin espacios sobrantes y distingue mayúsculas de minúsculas. Escribe todo entre comillas. OPCIONES: {} (sin equivalencias) \| un bloque por columna con "texto original": "texto corregido". EJEMPLO: mapa_equivalencias: departamento: "Atlantida": "Beni" |
| `limpieza.categorias.agrupar_raras.activar` | `false` | QUÉ ES: interruptor de la agrupación de categorías raras. OPCIONES: true (exige indicar las columnas) \| false |
| `limpieza.categorias.agrupar_raras.frecuencia_minima` | `0.02` | QUÉ ES: una categoría con menos de esta fracción de los registros no nulos se considera rara. OPCIONES: un número entre 0 y 1 (0.02 = menos del 2 %). |
| `limpieza.categorias.agrupar_raras.etiqueta` | `"Otros"` | QUÉ ES: el nombre de la categoría nueva que reúne a las raras. OPCIONES: cualquier texto entre comillas ("Otros", "Resto"). |
| `limpieza.categorias.agrupar_raras.columnas` | `[]` | QUÉ ES: en qué columnas se agrupan las raras. Es obligatorio nombrarlas cuando activar es true (no se agrupa "a ciegas"). OPCIONES: [] \| una lista de columnas categóricas. |
| `limpieza.categorias.nulos.activar` | `false` | QUÉ ES: interruptor del tratamiento de vacíos categóricos. OPCIONES: true \| false |
| `limpieza.categorias.nulos.agregar_indicador` | `true` | QUÉ ES: agrega una columna <columna>__era_nulo (0/1) para recordar qué filas estaban vacías. OPCIONES: true \| false |
| `limpieza.categorias.nulos.autorizar_eliminacion` | `false` | QUÉ ES: permiso explícito para BORRAR filas con vacíos (estrategia "eliminar_controlado"). Sin esto, la plantilla se detiene. OPCIONES: false \| true |
| `limpieza.categorias.nulos.por_columna` | `{}` | QUÉ ES: la estrategia para cada columna categórica con vacíos. Se indica columna por columna. OPCIONES de estrategia: "conservar" (no hace nada) \| "constante" (rellena con un texto; escribe valor: "texto") \| "moda" (rellena con la categoría más frecuente) \| "eliminar_controlado" (borra esas filas). EJEMPLO: genero: { estrategia: "constante", valor: "Desconocido" } |
| `limpieza.fechas.activar` | `false` | QUÉ ES: interruptor del paso de fechas. OPCIONES: true \| false |
| `limpieza.fechas.por_columna` | `{}` | QUÉ ES: las reglas de cada columna de fecha. Cada columna lleva estas opciones: formato: cómo está escrita la fecha en tu archivo (obligatorio si la columna es texto). %Y año \| %m mes \| %d día \| %H hora \| %M minuto \| %S segundo. zona_horaria: null (sin zona) \| un nombre de zona entre comillas, por ejemplo "America/La_Paz". rango_esperado: [mínimo, máximo] entre comillas; null en un lado = sin límite. Lo que quede fuera se avisa. accion_fuera_de_rango: "conservar" (solo contar) \| "marcar" (agrega <col>__fuera_de_rango) \| "a_nulo" (queda vacío). marcar_invalidas: true (agrega <col>__invalida con 0/1 para los textos que no coinciden con el formato) \| false. frecuencia: (opcional) "diaria" \| "semanal" \| "mensual" \| "trimestral" \| "anual" \| "horaria". Con esta clave el informe cuenta los periodos faltantes. OPCIONES: {} (ninguna) \| un bloque por cada columna de fecha, como el de abajo. |
| `limpieza.fechas.clave_temporal` | `[]` | QUÉ ES: columnas cuya combinación no debería repetirse (por ejemplo una fecha por sucursal). OPCIONES: [] \| una lista de columnas, por ejemplo ["fecha_venta", "sucursal"]. |
| `limpieza.fechas.duplicados_clave` | `"reportar"` | QUÉ ES: qué hacer cuando la clave_temporal se repite. Nunca se borran filas. OPCIONES: "reportar" (solo cuenta) \| "marcar" (agrega la columna es_clave_temporal_repetida) |
| `limpieza.fechas.agrupar_por` | `[]` | QUÉ ES: columnas para contar los periodos faltantes dentro de cada grupo (por ejemplo por sucursal). OPCIONES: [] \| una lista de columnas. |

## 6. validacion

| Clave | Por defecto | Qué hace |
|---|---|---|
| `validacion.activar` | `false` | QUÉ ES: interruptor de la validación. Solo mira y avisa: no corrige datos. OPCIONES: true \| false |
| `validacion.aplicar_a` | `null` | QUÉ ES: qué dataset se valida al final. OPCIONES: null (el limpio; o el original si no hay limpieza) \| "original" \| "limpio" \| una lista: ["original", "limpio"] |
| `validacion.exportar_si_hay_error` | `false` | QUÉ ES: si hay un ERROR, ¿se entrega igual el dataset_limpio? OPCIONES: false (no se entrega el dataset_limpio si hay un ERROR) \| true (se entrega igual) |
| `validacion.marcar_filas_en_dataset` | `true` | QUÉ ES: agrega al dataset validado la columna requiere_revision (0/1) para las filas con regla REVIEW. OPCIONES: true \| false |
| `validacion.incluir_valores_en_reporte` | `false` | QUÉ ES: si el informe de filas para revisión muestra los valores de los datos (cuidado si son sensibles). OPCIONES: false (no los muestra) \| true (los muestra) |
| `validacion.columnas_obligatorias.columnas` | `[]` | QUÉ ES: la lista de columnas que deben existir. OPCIONES: [] \| una lista de nombres de columna. |
| `validacion.columnas_obligatorias.severidad` | `"ERROR"` | QUÉ ES: qué pasa si falta alguna. OPCIONES: "ERROR" \| "WARNING" |
| `validacion.minimo_filas.valor` | `null` | QUÉ ES: el mínimo de filas. OPCIONES: null (no se comprueba) \| un número entero, por ejemplo 100. |
| `validacion.minimo_filas.severidad` | `"ERROR"` | QUÉ ES: qué pasa si hay menos filas. OPCIONES: "ERROR" \| "WARNING" |
| `validacion.max_proporcion_nulos.por_defecto` | `null` | QUÉ ES: límite para todas las columnas que no estén en por_columna. OPCIONES: null (ninguno) \| un número entre 0 y 1 (0.20 = 20 %). |
| `validacion.max_proporcion_nulos.por_columna` | `{}` | QUÉ ES: límite propio por columna (gana sobre por_defecto). OPCIONES: {} \| un bloque columna: proporción, por ejemplo { monto_total: 0.05 }. |
| `validacion.max_proporcion_nulos.severidad` | `"WARNING"` | QUÉ ES: qué pasa si una columna tiene más vacíos que el límite. OPCIONES: "ERROR" \| "WARNING" |
| `validacion.rangos` | `{}` | QUÉ ES: valores mínimo y máximo permitidos por columna (límites inclusivos). Los vacíos no se evalúan aquí. OPCIONES: {} \| un bloque por columna: { minimo: número o fecha entre comillas, maximo: número o fecha, severidad: "ERROR" \| "WARNING" \| "REVIEW" }. EJEMPLO: edad_cliente: { minimo: 0, maximo: 120, severidad: "REVIEW" } |
| `validacion.valores_aceptados` | `{}` | QUÉ ES: lista de valores permitidos para una columna categórica. Cualquier otro valor se avisa. Escribe los valores ENTRE COMILLAS (Si/No sin comillas cambian de significado en YAML). OPCIONES: {} \| un bloque por columna: { valores: ["a", "b"], severidad: "ERROR" \| "WARNING" \| "REVIEW" }. |
| `validacion.identificadores_unicos.columnas` | `[]` | QUÉ ES: las columnas que no deben tener valores repetidos. OPCIONES: [] \| una lista de nombres de columna. |
| `validacion.identificadores_unicos.severidad` | `"ERROR"` | QUÉ ES: qué pasa si hay repetidos. Con "REVIEW" los repetidos se listan para revisarlos (no se borran). OPCIONES: "ERROR" \| "WARNING" \| "REVIEW" |
| `validacion.tipos_esperados.por_columna` | `{}` | QUÉ ES: el tipo esperado por columna. OPCIONES: {} \| un bloque columna: tipo, con tipo = "numerica" \| "categorica" \| "temporal". |
| `validacion.tipos_esperados.severidad` | `"ERROR"` | QUÉ ES: qué pasa si una columna no tiene el tipo esperado. OPCIONES: "ERROR" \| "WARNING" |
| `validacion.sin_infinitos.activar` | `false` | QUÉ ES: interruptor de la regla. OPCIONES: true \| false |
| `validacion.sin_infinitos.columnas` | `[]` | QUÉ ES: en qué columnas se comprueba. OPCIONES: [] (todas las numéricas) \| una lista de columnas. |
| `validacion.sin_infinitos.severidad` | `"ERROR"` | QUÉ ES: qué pasa si queda algún infinito. OPCIONES: "ERROR" \| "WARNING" \| "REVIEW" |
| `validacion.comparaciones` | `[]` | QUÉ ES: compara dos columnas entre sí (solo dos numéricas o dos de fecha). Por ejemplo, que la fecha de fin no sea anterior a la de inicio. OPCIONES: [] (ninguna) \| una lista de reglas. Operadores: > \| < \| >= \| <= \| == \| != EJEMPLO: - { izquierda: "fecha_fin", operador: ">=", derecha: "fecha_inicio", severidad: "REVIEW" } |
| `validacion.great_expectations.activar` | `false` | QUÉ ES: interruptor de la segunda opinión. OPCIONES: false \| true |

## 7. exportacion

| Clave | Por defecto | Qué hace |
|---|---|---|
| `exportacion.formatos` | `["csv"]` | QUÉ ES: en qué formatos se escriben los datasets. OPCIONES: una lista con uno o más de: "csv" \| "excel" (necesita openpyxl) \| "parquet" (necesita pyarrow) |
| `exportacion.marcas_de_limpieza` | `"archivo_aparte"` | QUÉ ES: dónde se guardan las MARCAS 0/1 que crea la limpieza (es_duplicado, <col>__era_nulo, <col>__no_convertible, <col>__atipico, <col>__invalida, <col>__fuera_de_rango, es_clave_temporal_repetida y requiere_revision). Estas marcas NO son una transformación de tus datos: solo avisan qué fila o celda se tocó o es dudosa. OPCIONES: "archivo_aparte"      (RECOMENDADO) dataset_limpio queda SOLO con tus columnas originales y las marcas van a datos/marcas_de_limpieza.csv (con fila_original y tus identificadores para poder cruzarlas) \| "dentro_del_dataset" (las marcas se agregan como columnas nuevas dentro de dataset_limpio) \| "no_guardar"         (las marcas no se guardan; los reportes igual las cuentan) |
| `exportacion.generar.dataset_sin_cambios` | `true` | QUÉ ES: copia EXACTA del dataset cargado (siempre el original, aunque limpies). OPCIONES: true \| false |
| `exportacion.generar.dataset_limpio` | `false` | QUÉ ES: el dataset después de la limpieza. ES EL ARCHIVO QUE LLEVAS A LA PLANTILLA DE MODELOS. Requiere limpieza.activar: true. Con marcas_de_limpieza: "archivo_aparte" (arriba) trae solo tus columnas originales, sin columnas nuevas. OPCIONES: true \| false |
| `exportacion.generar.reporte_inicial` | `true` | QUÉ ES: reportes/diagnostico_inicial.md y sus tablas CSV. Requiere reportes.diagnostico_inicial: true. OPCIONES: true \| false |
| `exportacion.generar.reporte_deteccion` | `true` | QUÉ ES: reportes/deteccion_de_tipos.csv: el rol de cada columna (numérica, categórica...). Requiere deteccion.activar: true. OPCIONES: true \| false |
| `exportacion.generar.reporte_final` | `false` | QUÉ ES: reportes/reporte_final.md: compara el original con el dataset limpio (antes y después) con gráficos. OPCIONES: true \| false |
| `exportacion.generar.registro_transformaciones` | `true` | QUÉ ES: la bitácora de qué operaciones se le hicieron a cada columna (CSV y JSON). OPCIONES: true \| false |
| `exportacion.generar.log_ejecucion` | `true` | QUÉ ES: el archivo de log de la ejecución (lo que pasó, paso a paso). OPCIONES: true \| false |
| `exportacion.generar.configuracion_usada` | `true` | QUÉ ES: copia de la configuración efectiva usada en esta ejecución (para poder repetirla). OPCIONES: true \| false |
| `exportacion.generar.resultados_validacion` | `true` | QUÉ ES: reportes/informe_validacion.md y validacion_*.csv (si la validación está activa). OPCIONES: true \| false |
| `exportacion.generar.reporte_numerico` | `true` | QUÉ ES: reportes/informe_numerico.md y las tablas numerico_*.csv. OJO: numerico_atipicos_detectados.csv muestra el VALOR de cada atípico; si tus datos son sensibles, pon false o no lo compartas. OPCIONES: true \| false |
| `exportacion.generar.reporte_categorico` | `true` | QUÉ ES: reportes/informe_categorico.md y las tablas categorico_*.csv (con la limpieza categórica activa). OPCIONES: true \| false |
| `exportacion.generar.reporte_temporal` | `true` | QUÉ ES: reportes/informe_temporal.md y las tablas temporal_*.csv (con fechas activas). OPCIONES: true \| false |
| `exportacion.csv.separador` | `","` | QUÉ ES: el separador de columnas de los CSV que se escriben. OPCIONES: "," \| ";" \| "\t" (tabulador) \| "\|" |
| `exportacion.csv.codificacion` | `"utf-8-sig"` | QUÉ ES: la tabla de caracteres de los CSV que se escriben. "utf-8-sig" hace que Excel en Windows muestre bien las tildes. OPCIONES: "utf-8-sig" \| "utf-8" \| "cp1252" \| "latin-1" |
| `exportacion.csv.decimal` | `"."` | QUÉ ES: el símbolo decimal de los CSV que se escriben. OPCIONES: "." \| "," |
| `exportacion.excel.hoja_nombre` | `"datos"` | QUÉ ES: nombre de la hoja donde van los datos. OPCIONES: cualquier texto entre comillas ("datos", "limpio"). |
| `exportacion.verificar_relectura` | `true` | QUÉ ES: después de exportar, vuelve a leer cada archivo para comprobar que no se corrompió. OPCIONES: true \| false |

## 8. reportes

| Clave | Por defecto | Qué hace |
|---|---|---|
| `reportes.carpeta` | `"reportes"` | QUÉ ES: nombre de la subcarpeta (dentro de la carpeta de cada ejecución) donde van los reportes. OPCIONES: cualquier nombre de carpeta entre comillas ("reportes"). |
| `reportes.diagnostico_inicial` | `true` | QUÉ ES: mide el dataset tal como llegó (nulos, duplicados, atípicos, fechas...). Solo lee. OPCIONES: true \| false |
| `reportes.diagnostico_final` | `false` | QUÉ ES: mide el dataset limpio con el mismo diagnóstico que el inicial, para comparar antes y después. Solo lee. OPCIONES: true \| false |
| `reportes.frecuencias_max_categorias` | `15` | QUÉ ES: en las tablas de frecuencias, cuántas categorías se muestran por columna (el resto se suma). OPCIONES: un número entero positivo, por ejemplo 15. |
| `reportes.html.activar` | `false` | QUÉ ES: además de reporte_final.md crea reporte_final.html (un solo archivo con gráficos; se abre con doble clic). Requiere exportacion.generar.reporte_final: true. OPCIONES: false \| true |
| `reportes.graficos.activar` | `true` | QUÉ ES: interruptor de los gráficos. Con false solo se generan tablas y texto (más rápido). OPCIONES: true \| false |
| `reportes.graficos.dpi` | `120` | QUÉ ES: resolución de los PNG. Más alto = más nítido y más pesado. OPCIONES: un número entero positivo, por ejemplo 120 (rápido) o 200 (más nítido). |
| `reportes.graficos.max_por_tipo` | `20` | QUÉ ES: máximo de gráficos por tipo de variable (para datasets con muchas columnas). OPCIONES: un número entero positivo, por ejemplo 20. |

## 9. logging

| Clave | Por defecto | Qué hace |
|---|---|---|
| `logging.nivel` | `"INFO"` | QUÉ ES: cuánto detalle tienen los mensajes. OPCIONES: "DEBUG" (muy detallado) \| "INFO" (normal) \| "WARNING" (solo avisos) \| "ERROR" (solo errores) |
| `logging.consola` | `true` | QUÉ ES: además de guardarlos en el archivo de log, ¿se muestran en la pantalla? OPCIONES: true \| false |

## 10. pruebas

| Clave | Por defecto | Qué hace |
|---|---|---|
| `pruebas.diagnosticos_adicionales` | `false` | QUÉ ES: reservada para uso futuro: hoy no cambia nada. OPCIONES: false \| true |

## 11. dashboard

| Clave | Por defecto | Qué hace |
|---|---|---|
| `dashboard.titulo` | `""` | QUÉ ES: título que se muestra en la página «Resumen». Vacío = se usa el nombre del proyecto. OPCIONES: cualquier texto, por ejemplo "Encuesta TIC 2025" (o "" para usar proyecto.nombre). |
| `dashboard.puerto` | `8501` | QUÉ ES: puerto local donde se abre el dashboard (la dirección es http://localhost:<puerto>). OPCIONES: un número entero entre 1024 y 65535. Si 8501 está ocupado, prueba 8502. |
| `dashboard.max_filas_graficos` | `50000` | QUÉ ES: máximo de filas que usan los gráficos de dispersión y las relaciones. Si el dataset es más grande se usa una muestra fija (siempre la misma), para que el dashboard no se ponga lento. Las tablas y los resúmenes usan todo. OPCIONES: un número entero, por ejemplo 50000 (normal) o 200000 (si tu computador es potente). |
| `dashboard.max_filas_tabla` | `2000` | QUÉ ES: máximo de filas que se muestran en las tablas del dashboard (las descargas siempre llevan todas). OPCIONES: un número entero, por ejemplo 2000. |
| `dashboard.top_categorias` | `15` | QUÉ ES: cuántas categorías se dibujan por columna categórica; el resto se junta en «Otras». OPCIONES: un número entero entre 3 y 100, por ejemplo 15. |
| `dashboard.correlacion_metodo` | `"pearson"` | QUÉ ES: método con el que se abre la correlación entre columnas numéricas (después se puede cambiar en la página). OPCIONES: "pearson" (relación en línea recta) \| "spearman" (si una sube la otra sube; resiste mejor los atípicos) |
