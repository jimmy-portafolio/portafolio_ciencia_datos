# Fechas y tiempo: guía para principiantes (solo limpieza)

**Versión de la plantilla:** 2.0.0 · **Fecha:** 20 de noviembre de 2026
**Qué hace esta guía:** explica cómo la plantilla **limpia columnas de fecha**: convierte texto en fechas (con un formato que tú escribes), revisa rangos y zonas horarias, detecta **fechas repetidas** y **periodos faltantes**. Todo se elige en `configs\settings.yaml`, sección `limpieza.fechas`.
**Qué ya NO hace (desde la 2.0.0):** crear componentes de fecha (año, mes…), variables cíclicas, rezagos, ventanas móviles ni remuestreo. La plantilla **solo limpia**: esas operaciones se hacen en la plantilla de modelos (ver `CHANGELOG.md`).

---

## 1. Dónde encaja en la limpieza

| Etapa | Pasos (en este orden fijo) |
|---|---|
| **Limpieza** (`limpieza.activar: true`) | 1) `categorias` → 2) **`fechas`** → 3) `duplicados` → 4) pasos numéricos |

¿Por qué ese orden? **Las fechas se convierten antes de buscar duplicados**, para que un duplicado se compare por la fecha real y no por cómo estaba escrito el texto.

### Reglas de seguridad

- **Nada pasa si no lo pides.** Con todo en `false` (valores por defecto) tus datos salen intactos.
- **No se adivinan formatos de fecha.** `03/04/2025` puede ser 3 de abril o 4 de marzo. Tú escribes el formato; lo que no coincide queda **vacío y marcado**, nunca "a la mejor".
- **Nunca se borran filas aquí.** Las fechas inválidas y las claves repetidas se **marcan**. Borrar sigue siendo cosa de `limpieza.duplicados` con `autorizar_eliminacion: true`.
- **Nunca se sobrescribe una columna.** Las nuevas se llaman `<columna>__<algo>`; si el nombre ya existe, la plantilla se detiene.
- **Los registros (`logs\`) solo guardan cantidades**, nunca fechas ni textos de tus datos.

---

## 2. Limpieza de fechas — `limpieza.fechas`

```yaml
limpieza:
  activar: true
  fechas:
    activar: true
    por_columna:
      fecha_venta:
        formato: "%Y-%m-%d"                    # OBLIGATORIO si la columna es texto
        zona_horaria: null                     # por ejemplo "America/La_Paz"
        rango_esperado: ["2025-01-01", "2026-12-31"]   # [mínimo, máximo]; null deja un lado libre
        accion_fuera_de_rango: "marcar"        # "conservar" | "marcar" | "a_nulo"
        marcar_invalidas: true                 # crea fecha_venta__invalida (0/1)
        frecuencia: "diaria"                   # solo para el informe de periodos faltantes
    clave_temporal: ["fecha_venta", "sucursal"]   # combinación que NO debería repetirse
    duplicados_clave: "reportar"               # "reportar" | "marcar"  (nunca borra)
    agrupar_por: ["sucursal"]                  # para el informe de periodos faltantes
```

**Símbolos de formato más comunes** (los de Python): `%Y` año de 4 cifras · `%m` mes (01–12) · `%d` día · `%H` hora (00–23) · `%M` minutos · `%S` segundos. Ejemplos: `"%d/%m/%Y"` para `31/01/2025`; `"%Y-%m-%d %H:%M:%S"` para `2025-01-31 08:30:00`.

- **`formato`**: obligatorio para texto. Si la columna **ya es fecha**, no hace falta. Si es **numérica** (por ejemplo `20250131`), la plantilla se detiene: conviértela primero a texto o pide ayuda, porque un número no se interpreta solo.
- **Fechas inválidas** (`"pendiente"`, `"31/02/2025"`): quedan vacías y, con `marcar_invalidas: true`, la columna `<col>__invalida` vale 1 en esas filas. Los vacíos que **ya estaban** vacíos no cuentan como inválidos.
- **`rango_esperado`**: los extremos **sí** están dentro del rango. Una fecha como `1900-01-01` (típica de un error) o una en el futuro lejano se detecta aquí.
  - `marcar` (recomendado): conserva la fecha y crea `<col>__fuera_de_rango`.
  - `conservar`: solo cuenta (informe).
  - `a_nulo`: la fecha pasa a vacía (después puedes decidir qué hacer).
- **`zona_horaria`**: dice en qué zona están escritas las horas. Los componentes (hora, día…) se leen **en hora local**. En países con cambio de horario, una hora que **no existe** o que ocurre **dos veces** queda vacía y se cuenta (Bolivia no cambia de horario).
- **`clave_temporal`**: una fila "repite la clave" si otra anterior tiene la misma combinación. La primera no se cuenta. **Una fila con una parte vacía de la clave no cuenta** (no se puede comparar una fecha desconocida).
  - `reportar`: solo informa (`reportes\temporal_claves.csv`).
  - `marcar`: además crea la columna `es_clave_temporal_repetida` (0/1).
- **`frecuencia` + `agrupar_por`**: generan `reportes\temporal_periodos_faltantes.csv` (por grupo). **No se rellena nada.**

> **Ojo con `limpieza.duplicados`:** si usas una columna de fecha en `subset`, las filas con fecha inválida quedan **iguales entre sí** (todas vacías) y pueden marcarse como duplicadas. Usa `clave_temporal` para repeticiones de fecha y deja `duplicados` para filas completas.

---

---

## 3. ¿Qué técnica uso? — resumen de decisiones

| Tengo… | Entonces… |
|---|---|
| Fechas guardadas como texto | `limpieza.fechas.por_columna` con su `formato` |
| Fechas "imposibles" (1900, año 2099) | `rango_esperado` + `marcar` |
| Horas con zona o cambio de horario | `zona_horaria` |
| Una venta repetida por día y sucursal | `clave_temporal` + `marcar`; luego decide si eliminas con `limpieza.duplicados` |
| Quiero ver huecos en la serie | `frecuencia` + `agrupar_por` (solo informe; **no rellena nada**) |
| Necesito año, mes, rezagos, ventanas o remuestreo | Ya no se hace aquí: usa la plantilla de modelos sobre `dataset_limpio` |

---

## 4. Archivos que se generan

| Archivo (en `reportes\`) | Qué contiene |
|---|---|
| `informe_temporal.md` | Resumen de la limpieza de fechas |
| `temporal_fechas.csv` | Por columna: formato, inválidas, mínimo, máximo, fuera de rango |
| `temporal_claves.csv` | Cuántas filas repiten la clave temporal |
| `temporal_periodos_faltantes.csv` | Periodos esperados, observados y faltantes por grupo |
| `diagnostico_inicial_sugerencias_temporales.csv` | Sugerencias automáticas (solo sugerencias: no cambian nada) |

Se puede apagar el informe con `exportacion.generar.reporte_temporal: false`.

> **Privacidad:** los **informes** pueden mostrar fechas mínimas y máximas; los **logs** y el **registro de transformaciones** solo guardan cantidades y nombres de columnas.

---

## 5. Errores frecuentes y cómo leerlos

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| `falta su 'formato'` | La columna es texto y no escribiste el formato | Añade `formato: "%Y-%m-%d"` (o el que corresponda) |
| `es numérica` | Intentas convertir un número a fecha | Revisa si la columna es realmente una fecha; conviértela a texto primero |
| `este bloque ya no existe desde la versión 2.0.0` | Tu `settings.yaml` antiguo aún tiene `transformacion:` | Borra ese bloque entero (ver `CHANGELOG.md`) |
| `¿Quisiste decir …?` | Error de escritura en una clave | Corrige el nombre |

---

## 6. Lista de comprobación en Windows (la haces tú)

Esta versión se probó en un entorno Linux con Python 3.13; **falta que la verifiques en tu Windows con Python 3.14**:

1. Abre **PowerShell** en la carpeta `preproc_template` y activa tu entorno (`.venv\Scripts\Activate.ps1`).
2. Instala/actualiza: `python -m pip install -r requirements.txt`.
3. Comprueba la configuración: `python -m preproc --check-config -c configs\settings.yaml`.
4. Ejecuta el ejemplo temporal: `python -m preproc -c configs\ejemplos\temporal.yaml`.
5. Abre `salidas\ejecucion_…\reportes\informe_temporal.md` y revisa que:
   - `temporal_fechas.csv` muestre 4 fechas inválidas en `fecha`;
   - `temporal_claves.csv` muestre 6 filas repetidas;
   - `datos\dataset_limpio.csv` tenga **989 filas** (no se cambia el número de filas) y **no** tenga columnas `__lag` ni `__rm7`.
6. Ejecuta las pruebas: `python -m pytest -q`. Deben pasar todas.
7. Si algo falla, copia el mensaje completo de PowerShell y la carpeta `logs\` de esa ejecución: alcanza para encontrar el problema.
