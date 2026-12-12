"""Hallazgos automáticos en lenguaje simple. Todo sale de las tablas y datasets de la ejecución (nada fijo por dataset)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .data import RunData, flag_kind

LEVEL_ORDER = {"critical": 0, "warning": 1, "info": 2, "ok": 3}
LEVEL_ICON = {"critical": "🔴", "warning": "🟠", "info": "🔵", "ok": "🟢"}
LEVEL_LABEL = {"critical": "Crítico", "warning": "Atención", "info": "Información", "ok": "Correcto"}


@dataclass(frozen=True)
class Insight:
    level: str          # critical | warning | info | ok
    title: str
    text: str
    page: str = ""      # página del dashboard donde ver el detalle


def _pct(a: float, b: float) -> str:
    return f"{100 * a / b:.1f} %" if b else "—"


def _n(x: float | int) -> str:
    return f"{int(round(x)):,}".replace(",", " ")


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def build_insights(run: RunData, max_items: int = 14) -> list[Insight]:
    out: list[Insight] = []
    s = run.summary

    # --- estado general ---------------------------------------------------------------------------------------------
    estado = run.status
    if estado == "ERROR":
        out.append(Insight("critical", "La ejecución terminó con errores", "Revisa el motivo en Trazabilidad > registro y en reporte_final.md.", "Trazabilidad"))
    elif estado == "CON_AVISOS" or s.get("advertencias"):
        n = len(s.get("advertencias", []) or [])
        out.append(Insight("warning", "La ejecución terminó con avisos", f"Hay {n} advertencia(s) registradas." if n else "La validación dejó avisos.", "Trazabilidad"))

    # --- filas ------------------------------------------------------------------------------------------------------
    fi, ff = s.get("filas_iniciales"), s.get("filas_finales")
    if fi and ff is not None:
        if ff < fi:
            out.append(Insight("info", f"Se eliminaron {_n(fi - ff)} filas ({_pct(fi - ff, fi)})",
                               f"Pasó de {_n(fi)} a {_n(ff)} filas. Solo se borra con tu permiso explícito en settings.yaml.", "Antes vs después"))
        else:
            out.append(Insight("ok", "No se eliminó ninguna fila", f"Se conservaron las {_n(ff)} filas del original.", "Antes vs después"))

    # --- vacíos -----------------------------------------------------------------------------------------------------
    n0, c0 = run.missing_cells("inicial")
    n1, c1 = run.missing_cells("final")
    if c0:
        if n1 < n0:
            out.append(Insight("ok", f"Celdas vacías: {_n(n0)} → {_n(n1)}", f"Bajaron de {_pct(n0, c0)} a {_pct(n1, c1)} de todas las celdas.", "Calidad de datos"))
        elif n1 > n0:
            out.append(Insight("warning", f"Hay más celdas vacías que al inicio ({_n(n0)} → {_n(n1)})",
                               "Suele pasar al convertir textos inválidos a vacío (fechas o números). Revisa qué columnas.", "Calidad de datos"))
        elif n1 > 0:
            out.append(Insight("info", f"Quedan {_n(n1)} celdas vacías ({_pct(n1, c1)})", "No se aplicó ninguna estrategia para esas celdas.", "Calidad de datos"))
        else:
            out.append(Insight("ok", "No hay celdas vacías", "El dataset final está completo.", "Calidad de datos"))
    tn = run.table("diagnostico_final_tipos_y_nulos")
    if not tn.empty and "pct_nulos" in tn.columns:
        worst = tn.sort_values("pct_nulos", ascending=False).iloc[0]
        if worst["pct_nulos"] >= 20:
            out.append(Insight("warning", f"'{worst['columna']}' tiene {worst['pct_nulos']:.1f} % de vacíos",
                               "Con tantos vacíos, cualquier imputación inventa mucho. Considera excluir la columna o entender por qué falta.", "Calidad de datos"))

    # --- imputaciones (se cuentan en el archivo de marcas: ahí no entran filas que luego se eliminaron) ----------------
    imputed = 0
    mk0 = run.frame("marcas")
    if mk0 is not None and len(mk0):
        imputed = int(sum(mk0[c].sum() for c in mk0.columns if c.endswith("__era_nulo") and set(pd.unique(mk0[c].dropna())) <= {0, 1}))
    else:
        for name in ("numerico_imputacion", "categorico_nulos"):
            t = run.table(name)
            if not t.empty and "n_imputados" in t.columns:
                imputed += int(t["n_imputados"].sum())
    if imputed:
        out.append(Insight("info", f"Se imputaron {_n(imputed)} celdas", "Quedan marcadas en 'Marcas de limpieza' para que puedas excluirlas o analizarlas aparte.", "Marcas de limpieza"))

    # --- duplicados -------------------------------------------------------------------------------------------------
    dd = run.table("comparacion_duplicados")
    if not dd.empty:
        for _, r in dd.iterrows():
            ra, rd = r.get("repetidas_antes", 0), r.get("repetidas_despues", 0)
            if rd and rd > 0:
                lvl = "warning" if "identificador" in str(r["tipo"]) else "info"
                cols = "toda la fila" if "sin columnas" in str(r["columnas"]) else f"columnas {r['columnas']}"
                out.append(Insight(lvl, f"Quedan {_n(rd)} filas repetidas ({r['tipo']})", f"Se comparó por {cols}. Antes había {_n(ra)}.", "Calidad de datos"))
            elif ra and ra > 0:
                out.append(Insight("ok", f"Se resolvieron los repetidos de tipo '{r['tipo']}'", f"Antes: {_n(ra)}; ahora: 0.", "Calidad de datos"))

    # --- atípicos ---------------------------------------------------------------------------------------------------
    ao = run.table("numerico_atipicos_resumen")
    if not ao.empty and "n_atipicos" in ao.columns:
        tot = int(ao["n_atipicos"].sum())
        if tot:
            top = ao.sort_values("pct_atipicos", ascending=False).iloc[0]
            out.append(Insight("info", f"{_n(tot)} valores atípicos detectados", f"La columna con más es '{top['columna']}' ({top['pct_atipicos']:.1f} %). Acción aplicada: {top['accion']}.", "Numéricas"))
    else:
        num = run.table("diagnostico_final_numericas")
        if not num.empty and "pct_atipicos_iqr" in num.columns:
            bad = num[num["pct_atipicos_iqr"] >= 5]
            if not bad.empty:
                names = ", ".join(f"'{c}'" for c in bad["columna"].head(3))
                out.append(Insight("warning", f"{len(bad)} columna(s) numérica(s) con 5 % o más de atípicos", f"Por ejemplo {names}. La plantilla no los trató (outliers apagado).", "Numéricas"))

    # --- fechas -----------------------------------------------------------------------------------------------------
    tf = run.table("temporal_fechas")
    if not tf.empty and "n_invalidas" in tf.columns:
        bad = int(tf["n_invalidas"].sum())
        if bad:
            out.append(Insight("warning", f"{_n(bad)} fecha(s) inválida(s) pasaron a vacío", "Son textos que no coinciden con el formato indicado (por ejemplo 31/02). No se adivinó nada.", "Temporal"))
    tt = run.table("diagnostico_final_temporales")
    if not tt.empty and "periodos_faltantes" in tt.columns:
        miss = tt[tt["periodos_faltantes"].fillna(0) > 0]
        if not miss.empty:
            r = miss.iloc[0]
            out.append(Insight("info", f"Faltan {_n(r['periodos_faltantes'])} periodos en '{r['columna']}'", f"Frecuencia inferida: {r.get('frecuencia_inferida', '?')}. La plantilla solo lo informa; no rellena huecos.", "Temporal"))

    # --- validación -------------------------------------------------------------------------------------------------
    v = s.get("validacion", {}) or {}
    if v.get("reglas_evaluadas"):
        e, w, r_ = v.get("reglas_ERROR", 0), v.get("reglas_WARNING", 0), v.get("reglas_REVIEW", 0)
        cumplen = f"{v.get('reglas_que_cumplen', 0)} de {v['reglas_evaluadas']} reglas cumplen"
        if e:
            out.append(Insight("critical", f"{e} regla(s) con severidad ERROR no cumplen", cumplen + ".", "Validación"))
        elif w or r_:
            out.append(Insight("warning", f"{cumplen}; {w} WARNING y {r_} REVIEW", "Las filas REVIEW quedan señaladas para revisión humana.", "Validación"))
        else:
            out.append(Insight("ok", "Todas las reglas de validación cumplen", cumplen + ".", "Validación"))

    # --- revisión manual --------------------------------------------------------------------------------------------
    rm = run.table("diagnostico_final_revision_manual")
    if not rm.empty:
        out.append(Insight("warning", f"{len(rm)} columna(s) quedaron en revisión manual", "La plantilla no pudo decidir su tipo: " + ", ".join(f"'{c}'" for c in rm["columna"].head(4)) + ".", "Trazabilidad"))

    # --- calidad del dataset final (necesita los datos) --------------------------------------------------------------
    df = run.typed("despues")
    if df is not None and len(df):
        const = [c for c in df.columns if df[c].nunique(dropna=True) <= 1 and run.roles().get(str(c)) != "identificadora"]
        if const:
            out.append(Insight("info", f"{len(const)} columna(s) constante(s)", "Tienen un solo valor, así que no aportan a un modelo: " + ", ".join(f"'{c}'" for c in const[:4]) + ".", "Explorador de datos"))
        cats = run.columns_of("categorica")
        dom = []
        for c in cats:
            vc = df[c].value_counts(normalize=True, dropna=True)
            if len(vc) >= 2 and vc.iloc[0] >= 0.9:
                dom.append((c, vc.iloc[0]))
        if dom:
            dom.sort(key=lambda t: -t[1])
            out.append(Insight("info", f"{len(dom)} categórica(s) casi sin variación (≥ 90 % en una sola categoría)", f"Por ejemplo '{dom[0][0]}' ({100 * dom[0][1]:.0f} %).", "Categóricas"))
        nums = run.columns_of("numerica")
        skew = [(c, float(df[c].skew())) for c in nums if df[c].notna().sum() > 10]
        skew = [t for t in skew if abs(t[1]) >= 2]
        if skew:
            skew.sort(key=lambda t: -abs(t[1]))
            out.append(Insight("info", f"{len(skew)} columna(s) numérica(s) muy asimétrica(s)", f"Por ejemplo '{skew[0][0]}' (asimetría {skew[0][1]:.1f}). Para modelar conviene escalar de forma robusta o usar logaritmo (en tu plantilla de modelos).", "Numéricas"))
        if len(nums) >= 2:
            corr = df[nums].corr(numeric_only=True).abs().where(lambda m: ~np.eye(len(m), dtype=bool))
            if corr.notna().to_numpy().any():
                pair = corr.stack().sort_values(ascending=False)
                (a, b), val = pair.index[0], pair.iloc[0]
                if val >= 0.85:
                    out.append(Insight("info", f"Correlación muy alta entre '{a}' y '{b}' (|r| = {val:.2f})", "Miden casi lo mismo; en un clustering pesan doble.", "Relaciones"))

    # --- marcas -----------------------------------------------------------------------------------------------------
    mk = run.frame("marcas")
    if mk is not None and len(mk):
        flags = [c for c in mk.columns if c != "fila_original" and set(pd.unique(mk[c].dropna())) <= {0, 1}]
        if flags:
            any_flag = int((mk[flags].sum(axis=1) > 0).sum())
            out.append(Insight("info", f"{_pct(any_flag, len(mk))} de las filas tienen alguna marca", f"{_n(any_flag)} filas con al menos una de {_plural(len(flags), 'marca', 'marcas')} ({_plural(len({flag_kind(c) for c in flags}), "tipo", "tipos")}).", "Marcas de limpieza"))

    out.sort(key=lambda i: LEVEL_ORDER[i.level])
    return out[:max_items]
