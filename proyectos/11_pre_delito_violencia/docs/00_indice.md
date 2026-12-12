# Índice de la documentación

**Versión de la plantilla:** 2.1.1 (solo limpieza + dashboard) · Si es tu primera vez, lee **solo** la sección 1.

---

## 1. Si recién empiezas (en este orden)

1. **`README.md`** (carpeta principal): instalación paso a paso en Windows y primera ejecución.
2. **`docs/10_usar_tus_propios_datos.md`**: cómo preparar la configuración para TU archivo y el flujo de trabajo recomendado.
3. *(Opcional, cuando ya tengas resultados)* **`docs/16_dashboard_guia_principiante.md`**: míralos en un panel interactivo.
4. **`docs/12_solucion_de_problemas.md`**: qué hacer cuando aparece un error (casi todos los mensajes están explicados).
5. **`docs/13_glosario.md`**: palabras como *imputar*, *atípico*, *fuga de datos*, *severidad*.

## 2. Para decidir qué técnica usar (una guía por tema)

| Si quieres… | Lee |
|---|---|
| Entender cómo se lee el archivo, las carpetas de salida y el log | `docs/03_fase2_guia_principiante.md` |
| Saber cómo decide la plantilla si una columna es numérica, categórica, fecha o identificador, y leer el diagnóstico inicial | `docs/04_fase3_guia_principiante.md` |
| Limpiar **números** (texto→número, infinitos, atípicos, nulos) | `docs/05_fase4_guia_principiante.md` |
| Limpiar **categorías** y tratar duplicados | `docs/06_fase5_guia_principiante.md` |
| Limpiar **fechas** (formatos, rangos, claves repetidas, huecos) | `docs/07_fase6_guia_principiante.md` |
| Escribir **reglas de calidad** (ERROR / WARNING / REVIEW) | `docs/08_fase7_guia_principiante.md` |
| Leer el **reporte final** "antes y después" y el HTML | `docs/09_fase8_guia_principiante.md` |

> Las guías de las Fases 2 a 8 se escribieron **cuando se entregó cada versión**. Si alguna dice "todavía no", "llegará en la Fase N" o "esta versión", describe ese momento. **Importante desde la 2.0.0:** la plantilla ya no transforma (no escala, no codifica, no crea variables de fecha ni remuestrea); si una guía lo menciona, esa parte quedó retirada y la hace la plantilla de modelos. Lo vigente está en esta lista y en `docs/14_referencia_de_configuracion.md`.

## 3. Consulta rápida

| Documento | Para qué sirve |
|---|---|
| `docs/14_referencia_de_configuracion.md` | **Todas** las claves de `settings.yaml`: valor por defecto y qué hacen (se genera sola). |
| `docs/15_lista_de_comprobacion_windows.md` | Qué comprobar tú en tu Windows con Python 3.14 antes de dar la plantilla por buena. |
| `docs/16_dashboard_guia_principiante.md` | El **dashboard**: cómo instalarlo y abrirlo, qué muestra cada una de sus 12 páginas y cómo leerlas. |
| `configs\plantilla_inicio.yaml` | **Punto de partida para tus datos**: mínima, con todo lo que modifica datos apagado. |
| `configs\settings.yaml` | El ejemplo completo: cada línea explica qué significa y qué valores acepta. |
| `configs\ejemplos\*.yaml` | Cuatro configuraciones listas para los datasets de práctica. |
| `CHANGELOG.md` | Qué trajo cada versión. |

## 4. Si quieres modificar o ampliar el código

| Documento | Para qué sirve |
|---|---|
| `docs/11_como_extender_la_plantilla.md` | Mapa del código, reglas de diseño y recetas para añadir una técnica, una regla o una etapa. |
| `docs/02_arquitectura_y_hoja_de_ruta.md` | Decisiones de diseño y la hoja de ruta de las 9 fases. |
| `docs/01_investigacion_y_herramientas.md` | Investigación que respalda la elección de bibliotecas (pandas, Pandera, scikit-learn…). |

## 5. Qué NO es esta plantilla

**Limpia** datos estructurados (numéricos, categóricos y de fecha) y entrega un dataset limpio en su escala y categorías originales. **No** codifica ni escala (eso lo hace la plantilla de modelos), no entrena modelos, no hace predicción, no procesa texto libre (NLP), imágenes, audio ni video, y no tiene aplicación web ni interfaz gráfica.
