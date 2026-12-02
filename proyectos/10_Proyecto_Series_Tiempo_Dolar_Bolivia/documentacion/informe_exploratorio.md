# Informe exploratorio (Etapa 3 · v0.3.0)

**Proyecto:** Análisis, modelado y pronóstico de series de tiempo del dólar oficial y paralelo en Bolivia
**Script:** `scripts/versiones/v0.3.0_exploracion.R`
**Datos usados:** `datos/procesados/serie_temporal.csv`, solo los días con `usar_en_modelo = TRUE`: **858 días continuos, del 22/07/2024 al 26/11/2026**.
**Alcance:** este informe **describe**; no ajusta modelos, no contrasta hipótesis y **no atribuye causas** económicas ni políticas a lo que se ve. Los datos no contienen información sobre causas.

> Cómo leer este informe: cada gráfico tiene tres partes: **qué muestra**, **qué se observa** (con cifras verificadas) y **qué cuidado hay que tener** al interpretarlo.
> Todas las cifras salen de las tablas `resultados/tablas/v0.3.0_*.csv` y fueron comparadas con un cálculo independiente hecho con otra herramienta (coincidieron en todas las tablas revisadas).

---

## 1. Resumen en diez líneas

1. **El dólar oficial fue constante durante 705 de los 858 días** (compra 6,86 y venta 6,96 Bs por USD) y pasó a ser variable a fines de junio de 2026. Desde entonces tiene 152 días de movimiento.
2. **El paralelo (punto medio) subió y bajó en olas:** de 10,18 al inicio (22/07/2024) llegó a un **máximo de 17,83 el 15/05/2025**, bajó a un **mínimo de 8,985 el 29/01/2026** y terminó en 12,04 el 26/11/2026.
3. **La brecha paralelo–oficial** promedió 4,56 Bs (65 %) mientras el oficial fue fijo, con un máximo de 156 % en mayo de 2025. Con el oficial variable, la brecha media es de 0,08 Bs (0,8 %).
4. **Una recta no resume el paralelo:** la pendiente lineal es casi cero (−0,0014 Bs por día) y explica solo el 3,5 % de la variación. La serie sube, baja y vuelve a subir.
5. **Los cambios diarios son pequeños casi siempre, con saltos ocasionales grandes:** en 431 de 857 días el cambio fue menor a 0,25 %, pero hubo días de +15,3 % y −7,1 %. La curtosis en exceso es 30,4 (la distribución normal vale 0).
6. **La volatilidad no es constante:** hay 3 episodios de alta volatilidad (jul-ago 2024, ago-sep 2025, sep 2026) y 6 de estabilidad.
7. **Compra y venta del paralelo cambian de orden** el 30/04/2026: antes la venta estaba en promedio 0,049 Bs por debajo de la compra; después está 0,055 Bs por encima.
8. **Las correlaciones dependen de qué se compare.** Entre niveles de todos los días, oficial y paralelo casi no se correlacionan (0,03–0,05) solo porque el oficial no se movía. Con el oficial variable, los cambios diarios se correlacionan 0,66.
9. **El oficial se mueve el mismo día y al día siguiente que el paralelo** (correlaciones cruzadas de 0,66 y 0,59). Esto es una asociación temporal, no prueba quién causa a quién.
10. **Existe un patrón semanal en el *tamaño* de los cambios** (domingo y lunes se mueven menos), pero es un hallazgo descriptivo que se pondrá a prueba en la Etapa 4.

---

## 2. Tablas generadas

| Tabla | Contenido |
|---|---|
| `v0.3.0_01_hitos_y_tendencia` | Valor inicial/final, máximo, mínimo, media, mediana, desviación, pendiente lineal y R² de las cinco cotizaciones |
| `v0.3.0_02_resumen_trimestral` | Por trimestre: días, media, mínimo, máximo, desviación, brecha media (marca trimestres parciales) |
| `v0.3.0_03_promedios_mensuales` | Igual por mes (marca meses parciales: 2024-07 y 2026-11) |
| `v0.3.0_04_promedios_semanales` | Igual por semana (lunes a domingo; marca semanas parciales) |
| `v0.3.0_05_estadisticos_variaciones` | Estadísticos de los cambios % diarios por variable y por régimen del oficial |
| `v0.3.0_06_mayores_cambios` | Los 10 mayores cambios diarios del punto medio paralelo y del oficial (venta), con la marca de días a revisar |
| `v0.3.0_07_diferencia_compra_venta` | Venta − compra, por periodo de orden (paralelo) y por régimen (oficial) |
| `v0.3.0_08_brecha_por_regimen` | Brecha en Bs y en % por régimen del oficial |
| `v0.3.0_09_correlaciones` | Pearson y Spearman en cuatro alcances (A, B, C, D) |
| `v0.3.0_10_correlacion_cruzada` | Correlación oficial–paralelo con rezagos de −7 a +7 días |
| `v0.3.0_11_episodios_volatilidad` | Episodios de alta volatilidad y de estabilidad |
| `v0.3.0_12_volatilidad_mensual` | Desviación y cambio máximo por mes |
| `v0.3.0_13_cambio_por_dia_de_semana` | Tamaño de los cambios según el día de la semana |
| `v0.3.0_98_…` y `v0.3.0_99_…` | Versiones de paquetes y pruebas de funcionamiento (23 de 23 correctas) |

---

## 3. Interpretación de cada gráfico

### Gráfico 01 — Evolución diaria del dólar oficial y paralelo (`v0.3.0_01_serie_historica.png`)

**Qué muestra:** las cuatro cotizaciones (compra y venta del oficial y del paralelo), una línea por variable, con la mediana de cada día.

**Qué se observa:**
- **El oficial es una línea horizontal** (6,86 compra, 6,96 venta) durante 705 días y luego **sube de golpe**: el 27/06/2026 la mediana diaria es 9,73. Desde entonces se mueve día a día y llega a un máximo de 12,64 el 09/09/2026; el último dato es 11,86.
- **El paralelo parte de unos 10,2**, hay un pico temprano de ~13,4 (principios de agosto de 2024), un largo tramo cercano a 11 hasta marzo de 2025, una subida fuerte hasta **17,9 (compra) a mediados de mayo de 2025**, una caída sostenida hasta **~9 en enero–febrero de 2026**, una recuperación lenta y, desde septiembre de 2026, una zona casi plana alrededor de 12.
- **Después del 28/06/2026 ambos mercados quedan casi superpuestos** (el oficial está unos 0,2 Bs por debajo del paralelo en las últimas dos semanas).
- Las líneas vertical punteada (30/04/2026) y discontinua (28/06/2026) marcan el nuevo orden compra/venta del paralelo y el primer día con oficial variable.

**Cuidado:** compra y venta de cada mercado casi se superponen, por eso se ven como una sola línea gruesa. La unidad (Bs por USD) y la zona horaria (UTC) son supuestos del proyecto, no datos confirmados por la fuente.

---

### Gráfico 02 — Brecha entre el paralelo y el oficial (`v0.3.0_02_brecha_paralelo_oficial.png`)

**Qué muestra:** la diferencia entre el punto medio del paralelo y la venta oficial, arriba en bolivianos y abajo en porcentaje.

**Qué se observa:**
- Mientras el oficial fue fijo (705 días), la brecha **nunca bajó de 2,03 Bs (29 %)** y su media fue de **4,56 Bs (65,5 %)**, con mediana de 59 %.
- **El máximo fue 10,87 Bs (156 %) el 15/05/2025**, el mismo día del máximo del paralelo, porque el oficial no se movía.
- La brecha **cae de golpe al 27–28/06/2026**, cuando el oficial salta a ~9,7.
- Con el oficial variable (152 días) la brecha oscila entre −0,73 y +1,47 Bs (−6,2 % a +14,6 %), con media de +0,08 Bs (0,8 %) y **52 de esos 152 días con brecha negativa** (paralelo por debajo de la venta oficial).

**Cuidado:** mientras el oficial es constante, **toda** la forma de la brecha es la forma del paralelo; no se puede separar el efecto de uno y otro. El gran salto de junio de 2026 es un cambio del oficial, no un movimiento del paralelo.

---

### Gráfico 03 — Diferencia entre venta y compra (`v0.3.0_03_compra_vs_venta.png`)

**Qué muestra:** venta − compra de cada mercado, a lo largo del tiempo.

**Qué se observa:**
- **Oficial:** la diferencia es 0,10 Bs constante (705 días) y pasa a **0,00** cuando el oficial se vuelve variable (compra y venta iguales los 152 días).
- **Paralelo antes del 30/04/2026 (646 días):** diferencia media **−0,049 Bs** (la "venta" por debajo de la "compra"); solo 2 días con diferencia positiva en ese periodo. El valor más extremo es **+1,07 Bs el 30/07/2024** y el más negativo **−0,34 el 09/08/2024**, y ambos son días marcados "a revisar" en la limpieza, al inicio de la serie.
- **Paralelo después (211 días):** media **+0,055 Bs**, siempre entre +0,03 y +0,15. Es un cambio **permanente**, no un pico.

**Cuidado:** los nombres "compra" y "venta" del archivo **no se reetiquetaron** (decisión confirmada en la Etapa 1). Que la "venta" sea menor que la "compra" no es lo habitual en un mercado; el proyecto lo registra tal cual y por eso el modelado usa el **punto medio**, que no depende de ese orden.

---

### Gráfico 04 — Cambio porcentual diario (`v0.3.0_04_cambios_porcentuales_diarios.png`)

**Qué muestra:** cada barra compara un día con el anterior, en porcentaje. Arriba la venta oficial; abajo el punto medio del paralelo. Las barras rojas son días marcados "a revisar" en la limpieza.

**Qué se observa:**
- **Paralelo:** casi todas las barras son diminutas; la desviación estándar es 1,36 puntos porcentuales. Los mayores cambios: +15,25 % (31/07/2024), +9,76 % (04/09/2025), +9,50 % (18/12/2025), +8,53 % (01/08/2024). **Siete de los diez mayores cambios involucran un día marcado o su día previo**; los otros tres son 01/08/2024, 16/09/2026 y 18/09/2026.
- **Oficial:** cero durante los 704 días fijos; **+39,8 % el 27/06/2026** (de 6,96 a 9,73) y después los mayores movimientos en **septiembre de 2026**: −7,64 % (16/09), +9,89 % (19/09), +8,18 % (22/09), −4,68 % (15/09), −4,24 % (12/09). Ninguno está marcado como dudoso.

**Cuidado:** el salto oficial del 27/06/2026 domina la escala del panel superior. Los días rojos **no se eliminaron**: solo se señalan. Los picos del paralelo que siguen a un día marcado pueden ser, en parte, un "regreso" a un valor normal tras un día anómalo.

---

### Gráfico 05 — Distribución de los cambios porcentuales diarios (`v0.3.0_05_histograma_cambios_porcentuales.png`)

**Qué muestra:** cuántos días tuvieron cada tamaño de cambio. La curva roja es la campana normal con la misma media y desviación.

**Qué se observa:**
- **Una torre muy alta en cero:** 431 de 857 días (50 %) cambiaron menos de 0,25 % y 64 días no cambiaron nada.
- Las **colas son más largas que las de una normal:** curtosis en exceso **30,4** (normal = 0) y asimetría **+2,65** (cola más larga hacia las subidas). El mínimo es −7,08 % y el máximo +15,25 %; el 98 % de los días queda entre −3,77 % y +5,06 %.

**Cuidado:** esto significa que **la campana normal describe mal los cambios diarios** (demasiado concentrados en el centro y con saltos raros pero grandes). En las etapas de modelado habrá que revisar si los intervalos de pronóstico basados en normalidad quedan demasiado estrechos; por ahora es una expectativa a verificar, no un resultado.

---

### Gráfico 06 — Promedios diario, semanal y mensual (`v0.3.0_06_promedios_diario_semanal_mensual.png`)

**Qué muestra:** el punto medio del paralelo en gris (diario), en azul (promedio semanal) y en rojo (promedio mensual). Solo se dibujan semanas y meses completos.

**Qué se observa:**
- Los promedios **suavizan los picos cortos** (por ejemplo, el pico de ~13,4 de agosto de 2024 casi desaparece en el promedio mensual) pero conservan las olas largas.
- **Mes más alto: mayo de 2025 (16,29). Mes más bajo: febrero de 2026 (9,11).**
- Hay 29 meses en la tabla, 2 parciales (julio de 2024 con 10 días y noviembre de 2026 con 26), y 123 semanas con 1 parcial.

**Cuidado:** promediar **no elimina** la tendencia ni cambia los datos; solo da una vista más calmada. Un promedio mensual puede ocultar movimientos importantes dentro del mes.

---

### Gráfico 07 — Histogramas de las cotizaciones (`v0.3.0_07_histogramas_niveles.png`)

**Qué muestra:** cuántos días cayó cada cotización en cada rango de valores, en cuatro paneles.

**Qué se observa:**
- **Oficial:** una torre gigante en 6,86 (compra) y 6,96 (venta), unas 700 observaciones, y unos pocos días repartidos entre 9,7 y 12,6.
- **Paralelo:** no hay un único pico; los días se reparten de 9 a 13, con una **cola larga hacia la derecha** hasta ~17,9. La mediana es 11,20 (compra) y 11,18 (venta).

**Cuidado:** estos histogramas mezclan 858 días de situaciones distintas (oficial fijo, oficial variable, ola de 2025). No describen "un valor típico" estable; describen la historia completa.

---

### Gráfico 08 — Diagramas de caja de las cuatro cotizaciones (`v0.3.0_08_boxplots_variables.png`)

**Qué muestra:** la caja es el 50 % central de los días, la línea gruesa es la mediana y los puntos son días lejos de la caja.

**Qué se observa:**
- **Paralelo:** caja entre ~10,0 y ~12,4 con mediana ~11,2 (compra: cuartiles 10,04–12,38; venta: 10,07–12,36); puntos hasta ~17,9. Compra y venta son prácticamente iguales.
- **Oficial:** la "caja" es solo una línea en 6,86 / 6,96 porque casi todos los días valían lo mismo; **los puntos sobre ella son los 152 días con el oficial variable**, no errores.

**Cuidado:** que el programa dibuje esos días como "atípicos" es una consecuencia de que el oficial fue fijo casi todo el tiempo. **No se eliminan ni se corrigen.**

---

### Gráfico 09 — Paralelo por trimestre (`v0.3.0_09_boxplots_por_trimestre.png`)

**Qué muestra:** una caja por trimestre con el punto medio del paralelo.

**Qué se observa:**
- **Trimestre más alto y más disperso: 2025-T2** (media 15,32, desviación 1,46, rango 12,41–17,83).
- **Más bajo y tranquilo: 2026-T1** (media 9,31, desviación 0,21).
- **2026-T4** (57 días) es el más estable: media 11,95, desviación 0,079. **2024-T3** (71 días) y **2026-T4** son parciales.
- La brecha media por trimestre baja de 120 % (2025-T2) a 0,6–1,0 % (2026-T3 y T4).

**Cuidado:** el ancho de la caja mide la dispersión **dentro** del trimestre, no el nivel; una caja angosta puede estar en un nivel alto o bajo. Los trimestres parciales no son comparables con los completos.

---

### Gráfico 10 — Matrices de correlación (`v0.3.0_10_matrices_de_correlacion.png`)

**Qué muestra:** cuatro cuadros de correlaciones (1 = se mueven juntas, 0 = sin relación lineal, −1 = en sentido opuesto), según qué se compare:
- **A.** niveles de todos los días; **B.** niveles solo con oficial variable; **C.** cambios % diarios con oficial variable; **D.** cambios % diarios del paralelo, todos los días.

**Qué se observa:**
- **A:** oficial vs paralelo **0,03–0,05**, es decir, casi nada. No significa que no se relacionen: el oficial **no variaba** en 705 de 858 días, y una variable constante no puede correlacionarse con otra.
- **B:** **0,91–0,92** (Spearman ~0,80). Ambas series subieron y se estabilizaron en el mismo periodo.
- **C:** **0,66** en cambios diarios (Spearman 0,55–0,56), n = 152. Esta es la medida más informativa sobre movimiento conjunto.
- **D:** compra vs venta del paralelo **0,92**; ambas con el punto medio **0,98**.

**Cuidado:** la correlación entre **niveles** de dos series que suben y bajan (cuadro B) tiende a ser alta aunque no haya una relación real; los **cambios** (cuadro C) son más confiables. **Correlación no es causalidad.** El alcance A se muestra a propósito para evitar la conclusión equivocada de que "no tienen relación".

---

### Gráfico 11 — Correlación cruzada (`v0.3.0_11_correlacion_cruzada.png`)

**Qué muestra:** la correlación entre el cambio % del oficial del día *t+k* y el cambio % del paralelo del día *t*, para k de −7 a +7. Barras rojas = fuera de la banda de ±0,159 (aproximadamente el 95 % si no hubiera relación). Solo con los 152 días con oficial variable.

**Qué se observa:**
- **k = 0: 0,66; k = +1: 0,59.** Son claramente las barras más altas. El oficial se mueve el mismo día que el paralelo y también el día siguiente.
- Otras barras salen de la banda pero son moderadas: k = +5 (0,30), k = −7 (−0,31), k = −2 (−0,24), k = +4 (0,19), k = −3 (−0,18), k = −6 (−0,17). En total **8 de 15 rezagos** quedan fuera de la banda.

**Cuidado:**
- La banda supone que las series no tienen memoria, y estas sí la tienen; por eso las barras de |r| ≤ 0,31 deben tomarse con cautela y no interpretarse una por una.
- Solo **k = 0 y k = +1** son claramente distintas del resto.
- Un desfase de un día **no demuestra que el paralelo "cause" el cambio del oficial**: ambos pueden reaccionar a un tercer factor que los datos no contienen.

---

### Gráfico 12 — Volatilidad móvil y episodios (`v0.3.0_12_volatilidad_movil_y_episodios.png`)

**Qué muestra:** la desviación estándar de los cambios diarios del paralelo en ventanas de 30 días (cuánto "se agita" la serie). Las franjas rojas son episodios de alta volatilidad (≥ percentil 90 = 2,03) y las verdes de estabilidad (≤ percentil 25 = 0,38), con al menos 7 días seguidos.

**Qué se observa:**
- **Alta volatilidad (3 episodios):** 22/07–16/08/2024 (26 días, desviación media 4,29), 20/08–17/09/2025 (29 días, 2,36) y 04/09–27/09/2026 (24 días, 2,18).
- **Estabilidad (6 episodios):** 01/10–04/11/2024 (35 días), 13/12/2024–24/02/2025 (74 días, el más largo, desviación media 0,27), 27/03–12/04/2026 (17), 17/05–22/06/2026 (37), 12/10–30/10/2026 (19) y 06/11–26/11/2026 (21).
- El episodio de septiembre de 2026 **coincide en el calendario** con los mayores movimientos diarios del oficial (11 al 22 de septiembre). Es una coincidencia observada, no una explicación.
- Los últimos 30 días del paralelo se movieron entre 11,885 y 12,16.

**Cuidado:**
- Los umbrales son percentiles **de la propia serie**: "alta" significa "alta comparada con esta historia", no un criterio externo.
- El primer episodio empieza el primer día de la serie, donde la ventana se acorta, y contiene 4 días marcados a revisar; es el más sensible a datos dudosos.
- **Que la volatilidad cambie con el tiempo es relevante para el modelado:** muchos modelos clásicos suponen una dispersión constante; se revisará en la evaluación de residuos.

---

### Gráfico 13 — Tendencia aparente (`v0.3.0_13_tendencia_medias_moviles.png`)

**Qué muestra:** el paralelo diario (gris) y dos medias móviles centradas de 31 y 91 días, con los puntos máximo y mínimo.

**Qué se observa:**
- **Máximo 17,83 (15/05/2025); mínimo 8,985 (29/01/2026).** La media de 31 días llega a 16,70 (29/05/2025) y baja a 9,11 (13/02/2026); la de 91 días llega a 15,70 (08/06/2025) y baja a 9,26 (08/03/2026).
- Se distinguen tres fases: **alza** de marzo a mayo de 2025, **baja** de junio de 2025 a febrero de 2026 y **recuperación** desde abril de 2026, con estabilización alrededor de 12 desde septiembre.
- Lo que arroja la tabla 01 coincide: el cambio total del paralelo entre el primer y el último día es +18,3 %, pero la **pendiente lineal es −0,0014 Bs/día con R² = 0,035**.

**Cuidado:** la media de 91 días solo existe del 05/09/2024 al 12/10/2026 (necesita la ventana completa) y llega con retraso a los giros. "Tendencia aparente" describe lo que se ve, **no** es un componente estimado: eso se hará en la Etapa 4 con descomposición y pruebas formales.

---

### Gráfico 14 — Tamaño del cambio según el día de la semana (`v0.3.0_14_cambio_por_dia_de_semana.png`)

**Qué muestra:** el cambio absoluto medio (barras) y mediano (rombos rojos) del paralelo, por día de la semana.

**Qué se observa:**
- **Promedio:** jueves 0,97 %, miércoles 0,82 %, viernes 0,75 %, sábado 0,66 %, martes 0,65 %, **domingo 0,32 % y lunes 0,30 %**.
- **Mediana:** domingo 0,13 % y lunes 0,18 % son también los más bajos; el sábado tiene la mediana más alta (0,40 %).
- La cadencia de registros es pareja entre días (alrededor de 98 registros por día en todos), así que el patrón **no** proviene de que falten datos algún día.
- Una comprobación adicional (excluyendo los días marcados y julio–agosto de 2024) mantiene a domingo y lunes como los de menor movimiento (≈0,31 %), frente a 0,6–0,7 % de los demás. Esta comprobación no se guarda en las tablas.

**Cuidado:** es descriptivo y **no es una prueba de estacionalidad**. Se mide el *tamaño* de los cambios, no si el precio sube o baja según el día (el cambio medio con signo es cercano a cero en todos los días, entre −0,29 % y +0,36 %). Los días se calculan con fechas UTC (supuesto del proyecto); en la hora de Bolivia (UTC−4) el límite entre un día y otro se movería 4 horas.

---

## 4. Qué significan estos hallazgos para las siguientes etapas

| Hallazgo | Consecuencia prevista (hipótesis a verificar) |
|---|---|
| El oficial fue constante 705 días y variable solo 152 | Se tratará aparte; con tan pocos días variables, cualquier modelo del oficial tendrá evidencia limitada |
| Una recta no resume el paralelo y hay olas largas | Probablemente requiera diferenciación; se verificará con ADF/KPSS en v0.4.0 |
| Volatilidad no constante y curtosis alta (30,4) | Revisar residuos y calibración de intervalos en v0.6.0 |
| Cambios de comportamiento (30/04/2026 y 27–28/06/2026) | Ambos caen en la validación (15/03–20/07/2026); evaluar con origen móvil además de la partición única |
| Posible patrón semanal en el tamaño de los cambios | Contrastar en v0.4.0 si hay estacionalidad real antes de usar SARIMA o Seasonal Naive |
| Días marcados "a revisar" asociados a varios de los mayores saltos | Mantener la columna `dia_revisar` y evaluar la sensibilidad (media y último valor ya están guardados) |

---

## 5. Límites de este análisis

- **Es descriptivo.** No se ajustaron modelos ni se hicieron pruebas de hipótesis. Las bandas de la correlación cruzada son aproximadas.
- **Las correlaciones no demuestran causas.** Nada en los datos permite explicar *por qué* se movió una cotización.
- **Supuestos heredados del proyecto:** unidad Bs por USD y zona horaria UTC (no confirmadas por la fuente); las etiquetas compra/venta no se cambiaron.
- **El oficial variable tiene solo 152 días**, y el 27/06/2026 es un día de transición (`regimen_oficial = mixto`) cuyo cambio de +39,8 % refleja el salto desde el valor fijo.
- **Serie diaria = mediana del día:** una elección documentada en la Etapa 2; las alternativas (media y último valor) siguen disponibles en `serie_temporal.csv`.
- **Pruebas ejecutadas en R 4.3.3 sobre Linux;** la ejecución en Windows queda pendiente de confirmación por el usuario.
- Los informes en formato **RMarkdown (`.Rmd`)** se entregarán en la versión 1.0.0; este informe en Markdown es su versión previa.
