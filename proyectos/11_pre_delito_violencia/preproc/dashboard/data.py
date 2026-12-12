"""Capa de datos del dashboard: lee una carpeta ``salidas\\ejecucion_AAAAMMDD_HHMMSS`` SIN depender de Streamlit.

Todo es genérico: los tipos de columna salen de lo que detectó la plantilla (``deteccion_de_tipos.csv``) y, si ese
archivo no existe, se infieren de los datos. Ninguna función conoce nombres de columnas concretos.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

RUN_PREFIX = "ejecucion_"
ROLES = ("numerica", "categorica", "temporal", "identificadora", "revision_manual")
ROLE_LABELS = {
    "numerica": "Numérica", "categorica": "Categórica", "temporal": "Temporal",
    "identificadora": "Identificadora", "revision_manual": "Revisión manual", "otra": "Otra",
}
# Sufijos de las marcas 0/1 que crea la limpieza -> nombre legible.
FLAG_KINDS = {
    "__era_nulo": "Valor imputado", "__atipico": "Atípico", "__invalida": "Fecha inválida",
    "__fuera_de_rango": "Fecha fuera de rango", "__no_convertible": "No convertible a número",
    "__no_finito": "Infinito", "es_duplicado": "Fila duplicada", "es_clave_temporal_repetida": "Clave temporal repetida",
    "requiere_revision": "Requiere revisión",
}
STATUS_LABELS = {"OK": "Correcto", "CON_AVISOS": "Con avisos", "ERROR": "Con errores", "DETENIDO": "Detenido"}

DEFAULT_DASHBOARD = {
    "titulo": None, "puerto": 8501, "max_filas_graficos": 50000, "max_filas_tabla": 2000,
    "top_categorias": 15, "correlacion_metodo": "pearson",
}


# ----------------------------------------------------------------------------------------------------------------------
# Descubrir ejecuciones
# ----------------------------------------------------------------------------------------------------------------------
def discover_runs(root: Path | str) -> list[Path]:
    """Carpetas ``ejecucion_*`` dentro de ``root`` (las más nuevas primero). Solo cuenta las que tienen resumen o reportes."""
    base = Path(root)
    if not base.is_dir():
        return []
    runs = [p for p in base.iterdir() if p.is_dir() and p.name.startswith(RUN_PREFIX)
            and ((p / "resumen_ejecucion.json").exists() or (p / "reportes").is_dir() or (p / "datos").is_dir())]
    return sorted(runs, key=lambda p: p.name, reverse=True)


def load_run(path: Path | str) -> "RunData":
    return RunData(Path(path))


def _read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, yaml.YAMLError):
        return {}


def flatten(d: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """{'a': {'b': 1}} -> {'a.b': 1} (para comparar la configuración con los valores por defecto)."""
    out: dict[str, Any] = {}
    for key, value in (d or {}).items():
        path = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, dict) and value:
            out.update(flatten(value, path))
        else:
            out[path] = value
    return out


def flag_kind(column: str) -> str:
    """Tipo legible de una marca (``edad__era_nulo`` -> 'Valor imputado')."""
    for suffix, label in FLAG_KINDS.items():
        if column == suffix or column.endswith(suffix):
            return label
    return "Otra marca"


def flag_base(column: str) -> str:
    """Columna de la que viene la marca (``edad__era_nulo`` -> 'edad'; ``es_duplicado`` -> '(fila)')."""
    for suffix in ("__era_nulo", "__atipico", "__invalida", "__fuera_de_rango", "__no_convertible", "__no_finito"):
        if column.endswith(suffix):
            return column[: -len(suffix)]
    return "(fila)"


# ----------------------------------------------------------------------------------------------------------------------
# Una ejecución
# ----------------------------------------------------------------------------------------------------------------------
@dataclass
class RunData:
    run_dir: Path
    _tables: dict[str, pd.DataFrame] = field(default_factory=dict, repr=False)
    _frames: dict[str, pd.DataFrame | None] = field(default_factory=dict, repr=False)
    _cache: dict[str, Any] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        self.run_dir = Path(self.run_dir)
        self.summary: dict[str, Any] = _read_json(self.run_dir / "resumen_ejecucion.json")
        self.config: dict[str, Any] = _read_yaml(self.run_dir / "configuracion_usada.yaml")

    # ------------------------------------------------------------------ identidad
    @property
    def name(self) -> str:
        return self.run_dir.name

    @property
    def project(self) -> str:
        return str(self.summary.get("proyecto") or self.cfg("proyecto.nombre", self.run_dir.parent.parent.name))

    @property
    def status(self) -> str:
        return str(self.summary.get("estado") or "DESCONOCIDO")

    @property
    def started(self) -> pd.Timestamp | None:
        raw = self.summary.get("inicio")
        if raw:
            try:
                ts = pd.Timestamp(raw)
                return ts.tz_localize(None) if ts.tzinfo else ts
            except (ValueError, TypeError):
                pass
        m = re.search(r"(\d{8})_(\d{6})", self.name)
        return pd.to_datetime(m.group(1) + m.group(2), format="%Y%m%d%H%M%S", errors="coerce") if m else None

    def cfg(self, dotted: str, default: Any = None) -> Any:
        node: Any = self.config
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return default if node is None else node

    def dash(self, key: str) -> Any:
        """Opción ``dashboard.<key>`` de la configuración usada (con valor por defecto)."""
        value = self.cfg(f"dashboard.{key}", None)
        return DEFAULT_DASHBOARD[key] if value is None else value

    # ------------------------------------------------------------------ tablas de reportes y logs
    def table(self, name: str, folder: str = "reportes") -> pd.DataFrame:
        """CSV ``reportes\\<name>.csv`` (o de ``logs``). DataFrame vacío si no existe: las páginas lo toleran."""
        key = f"{folder}/{name}"
        if key not in self._tables:
            path = self.run_dir / folder / f"{name}.csv"
            try:
                self._tables[key] = pd.read_csv(path, encoding="utf-8-sig", low_memory=False) if path.exists() else pd.DataFrame()
            except (OSError, ValueError, pd.errors.ParserError, pd.errors.EmptyDataError):
                self._tables[key] = pd.DataFrame()
        return self._tables[key]

    def has_table(self, name: str, folder: str = "reportes") -> bool:
        return not self.table(name, folder).empty

    def text(self, relative: str, limit: int = 400_000) -> str:
        path = self.run_dir / relative
        try:
            return path.read_text(encoding="utf-8", errors="replace")[:limit] if path.exists() else ""
        except OSError:
            return ""

    # ------------------------------------------------------------------ datasets
    _STEMS = {"antes": "dataset_sin_cambios", "despues": "dataset_limpio", "marcas": "marcas_de_limpieza"}

    def dataset_path(self, which: str) -> Path | None:
        for ext in (".csv", ".parquet", ".xlsx"):
            path = self.run_dir / "datos" / f"{self._STEMS[which]}{ext}"
            if path.exists():
                return path
        return None

    def has_frame(self, which: str) -> bool:
        return self.dataset_path(which) is not None

    def frame(self, which: str) -> pd.DataFrame | None:
        """'antes' (dataset_sin_cambios), 'despues' (dataset_limpio) o 'marcas'. ``None`` si no se generó."""
        if which in self._frames:
            return self._frames[which]
        path = self.dataset_path(which)
        df: pd.DataFrame | None = None
        if path is not None:
            tokens = [t for t in (self.cfg("dataset.valores_nulos", []) or []) if isinstance(t, str)]
            if "" not in tokens:
                tokens.append("")
            try:
                if path.suffix == ".csv":
                    csv = self.cfg("exportacion.csv", {}) or {}
                    df = pd.read_csv(path, sep=csv.get("separador", ","), encoding=csv.get("codificacion", "utf-8-sig"),
                                     decimal=csv.get("decimal", "."), na_values=tokens, keep_default_na=False, low_memory=False)
                elif path.suffix == ".parquet":
                    df = pd.read_parquet(path)
                else:
                    df = pd.read_excel(path, na_values=tokens, keep_default_na=False)
            except Exception:  # un archivo ilegible no debe tumbar el dashboard
                df = None
        self._frames[which] = df
        return df

    # ------------------------------------------------------------------ roles de columnas
    def roles(self) -> dict[str, str]:
        """columna -> rol (numerica, categorica, temporal, identificadora, revision_manual, otra)."""
        if "roles" in self._cache:
            return self._cache["roles"]
        roles: dict[str, str] = {}
        det = self.table("deteccion_de_tipos")
        if not det.empty and {"columna", "rol"} <= set(det.columns):
            roles.update({str(c): str(r) for c, r in zip(det["columna"], det["rol"])})
        else:
            for name in ("diagnostico_final_tipos_y_nulos", "diagnostico_inicial_tipos_y_nulos"):
                tn = self.table(name)
                if not tn.empty and {"columna", "rol"} <= set(tn.columns):
                    roles.update({str(c): str(r) for c, r in zip(tn["columna"], tn["rol"])})
                    break
        for which in ("despues", "antes"):
            df = self.frame(which)
            if df is None:
                continue
            for col in df.columns:
                roles.setdefault(str(col), infer_role(df[col]))
        self._cache["roles"] = roles
        return roles

    def columns_of(self, role: str, which: str = "despues") -> list[str]:
        df = self.frame(which)
        if df is None:
            return []
        return [c for c in df.columns if self.roles().get(str(c)) == role]

    def date_format(self, column: str) -> str | None:
        for name, col in (("temporal_fechas", "formato"), ("deteccion_de_tipos", "formato_fecha")):
            t = self.table(name)
            if not t.empty and col in t.columns and "columna" in t.columns:
                row = t[t["columna"] == column]
                if not row.empty and isinstance(row.iloc[0][col], str) and "%" in row.iloc[0][col]:
                    return row.iloc[0][col]
        return None

    def typed(self, which: str) -> pd.DataFrame | None:
        """El dataset con números como número y fechas como fecha (solo para graficar; el archivo no se toca)."""
        key = f"typed_{which}"
        if key in self._cache:
            return self._cache[key]
        df = self.frame(which)
        if df is None:
            return None
        out = df.copy()
        infinite: dict[str, int] = {}
        for col in out.columns:
            role = self.roles().get(str(col), "otra")
            if role == "numerica":
                if not pd.api.types.is_numeric_dtype(out[col]):
                    out[col] = pd.to_numeric(out[col], errors="coerce")
                # Un infinito (división entre cero) rompe los rangos de los gráficos: se ignora al graficar y se cuenta aparte.
                if pd.api.types.is_float_dtype(out[col]):
                    n_inf = int(np.isinf(out[col].to_numpy(dtype="float64", na_value=np.nan)).sum())
                    if n_inf:
                        infinite[str(col)] = n_inf
                        out[col] = out[col].replace([np.inf, -np.inf], np.nan)
            elif role == "temporal":
                out[col] = to_datetime(out[col], self.date_format(str(col)))
        self._cache[key] = out
        self._cache[f"inf_{which}"] = infinite
        return out

    def infinite_counts(self, which: str) -> dict[str, int]:
        """Cuántos valores infinitos (±∞) tenía cada columna numérica; no se grafican."""
        self.typed(which)
        return dict(self._cache.get(f"inf_{which}", {}))

    def best(self, prefer: str = "despues") -> tuple[str, pd.DataFrame | None]:
        """(nombre, dataset tipado): el pedido o, si no se exportó, el otro. Así las páginas funcionan con cualquier configuración."""
        for which in (prefer, "antes" if prefer == "despues" else "despues"):
            df = self.typed(which)
            if df is not None:
                return which, df
        return prefer, None

    def sample(self, which: str, n: int | None = None) -> pd.DataFrame | None:
        """Muestra reproducible (para que los gráficos no se vuelvan lentos con millones de filas)."""
        df = self.typed(which)
        if df is None:
            return None
        n = int(n or self.dash("max_filas_graficos"))
        return df if len(df) <= n else df.sample(n=n, random_state=0).sort_index()

    # ------------------------------------------------------------------ números del resumen
    def metric(self, key: str, default: Any = None) -> Any:
        node: Any = self.summary
        for part in key.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def indicator(self, indicator_contains: str) -> tuple[float | None, float | None]:
        """(antes, después) de una fila de ``comparacion_resumen.csv`` cuyo indicador contiene el texto."""
        t = self.table("comparacion_resumen")
        if t.empty or "indicador" not in t.columns:
            return None, None
        row = t[t["indicador"].astype(str).str.contains(indicator_contains, case=False, regex=False)]
        if row.empty:
            return None, None
        return _num(row.iloc[0].get("antes")), _num(row.iloc[0].get("despues"))

    def missing_cells(self, moment: str) -> tuple[int, int]:
        """(celdas vacías, celdas totales) de 'inicial' o 'final' según los diagnósticos."""
        t = self.table(f"diagnostico_{moment}_tipos_y_nulos")
        g = self.table(f"diagnostico_{moment}_resumen_general")
        if t.empty or "n_nulos" not in t.columns:
            return 0, 0
        if "rol" in t.columns:
            t = t[t["rol"].astype(str) != "indicador"]   # las marcas 0/1 no son columnas del dataset
        rows = 0
        if not g.empty:
            r = g[g["indicador"].astype(str).str.lower() == "filas"]
            rows = int(_num(r.iloc[0]["valor"]) or 0) if not r.empty else 0
        return int(t["n_nulos"].sum()), int(rows * len(t))

    def run_metrics(self) -> dict[str, Any]:
        """Una fila de métricas para comparar ejecuciones (historial)."""
        ini, fin = self.missing_cells("inicial"), self.missing_cells("final")
        sc = self.quality()
        v = self.summary.get("validacion", {}) or {}
        return {
            "ejecucion": self.name, "inicio": self.started, "proyecto": self.project, "estado": self.status,
            "filas_iniciales": self.summary.get("filas_iniciales"), "filas_finales": self.summary.get("filas_finales"),
            "columnas_iniciales": self.summary.get("columnas_iniciales"), "columnas_finales": self.summary.get("columnas_finales"),
            "celdas_vacias_antes": ini[0], "celdas_vacias_despues": fin[0],
            "pct_vacias_antes": round(100 * ini[0] / ini[1], 2) if ini[1] else None,
            "pct_vacias_despues": round(100 * fin[0] / fin[1], 2) if fin[1] else None,
            "calidad_antes": sc["antes"]["total"], "calidad_despues": sc["despues"]["total"],
            "reglas_evaluadas": v.get("reglas_evaluadas"), "reglas_que_cumplen": v.get("reglas_que_cumplen"),
            "reglas_ERROR": v.get("reglas_ERROR"), "reglas_WARNING": v.get("reglas_WARNING"), "reglas_REVIEW": v.get("reglas_REVIEW"),
            "duracion_segundos": self.summary.get("duracion_segundos"),
            "advertencias": len(self.summary.get("advertencias", []) or []),
        }

    # ------------------------------------------------------------------ puntaje de calidad
    def quality(self) -> dict[str, dict[str, Any]]:
        """Puntaje orientativo 0-100 con sus dimensiones, ANTES y DESPUÉS (ver ``quality_score``)."""
        if "quality" not in self._cache:
            antes, despues = quality_score(self, "inicial"), quality_score(self, "final")
            # Para comparar justo, el total de AMBOS usa solo las dimensiones que existen en los dos momentos.
            common = [k for k in QUALITY_WEIGHTS if antes["dimensiones"].get(k) is not None and despues["dimensiones"].get(k) is not None]
            for sc in (antes, despues):
                sc["total_completo"] = sc["total"]
                if common:
                    w = sum(QUALITY_WEIGHTS[k] for k in common)
                    sc["total"] = round(sum(QUALITY_WEIGHTS[k] * sc["dimensiones"][k] for k in common) / w, 1)
                sc["comunes"] = common
            self._cache["quality"] = {"antes": antes, "despues": despues}
        return self._cache["quality"]

    # ------------------------------------------------------------------ inventario
    def files(self) -> pd.DataFrame:
        rows = []
        for p in sorted(self.run_dir.rglob("*")):
            if p.is_file():
                rows.append({"archivo": p.relative_to(self.run_dir).as_posix(), "carpeta": p.parent.relative_to(self.run_dir).as_posix(),
                             "tipo": p.suffix.lstrip(".").lower() or "—", "kb": round(p.stat().st_size / 1024, 1)})
        return pd.DataFrame(rows, columns=["archivo", "carpeta", "tipo", "kb"])


def _num(x: Any) -> float | None:
    try:
        v = float(x)
        return None if np.isnan(v) else v
    except (TypeError, ValueError):
        return None


def infer_role(s: pd.Series) -> str:
    """Rol de una columna cuando la plantilla no dejó el detalle (heurística simple y conservadora)."""
    if pd.api.types.is_datetime64_any_dtype(s):
        return "temporal"
    if pd.api.types.is_bool_dtype(s):
        return "categorica"
    if pd.api.types.is_numeric_dtype(s):
        nun = s.nunique(dropna=True)
        return "categorica" if nun <= 10 and nun / max(len(s), 1) < 0.05 else "numerica"
    nun = s.nunique(dropna=True)
    return "categorica" if nun <= max(30, 0.5 * len(s)) else "otra"


def to_datetime(s: pd.Series, fmt: str | None = None) -> pd.Series:
    """Convierte a fecha sin romper: si el formato falla, lo intenta mixto; lo que no se pueda queda vacío."""
    if pd.api.types.is_datetime64_any_dtype(s):
        return s.dt.tz_convert(None) if getattr(s.dt, "tz", None) is not None else s
    for kwargs in ({"format": fmt} if fmt else {}, {"format": "ISO8601"}, {"format": "mixed"}):
        try:
            out = pd.to_datetime(s, errors="coerce", utc=True, **kwargs)
            if out.notna().sum() >= max(1, 0.5 * s.notna().sum()):
                return out.dt.tz_convert(None)
        except (ValueError, TypeError):
            continue
    return pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")


# ----------------------------------------------------------------------------------------------------------------------
# Puntaje de calidad
# ----------------------------------------------------------------------------------------------------------------------
QUALITY_WEIGHTS = {"completitud": 0.35, "unicidad": 0.20, "atipicos": 0.20, "validez": 0.25}


def quality_score(run: RunData, moment: str) -> dict[str, Any]:
    """Puntaje orientativo (0-100) de ``'inicial'`` o ``'final'``. NO es un estándar: es una guía para comparar antes y después.

    - **completitud**: % de celdas con dato (del diagnóstico de tipos y nulos).
    - **unicidad**: 100 − % de filas repetidas exactas.
    - **atipicos**: 100 − % de valores numéricos fuera de la regla IQR.
    - **validez**: % de reglas de validación que cumplen (solo si la validación estuvo activa; 'previa' = antes, 'limpio' = después).
    Si una dimensión no se puede calcular, su peso se reparte entre las demás.
    """
    dims: dict[str, float | None] = {}
    nulls, cells = run.missing_cells(moment)
    dims["completitud"] = round(100 * (1 - nulls / cells), 2) if cells else None

    g = run.table(f"diagnostico_{moment}_resumen_general")
    rows = None
    if not g.empty:
        r = g[g["indicador"].astype(str).str.lower() == "filas"]
        rows = _num(r.iloc[0]["valor"]) if not r.empty else None
    dup = run.table(f"diagnostico_{moment}_duplicados")
    if rows and not dup.empty and "filas_repetidas" in dup.columns:
        full = dup[dup["tipo"].astype(str).str.contains("completa", case=False)]
        dims["unicidad"] = round(100 * (1 - float(full["filas_repetidas"].sum()) / rows), 2) if not full.empty else None
    else:
        dims["unicidad"] = None

    num = run.table(f"diagnostico_{moment}_numericas")
    if not num.empty and {"n_validos", "n_atipicos_iqr"} <= set(num.columns) and num["n_validos"].sum() > 0:
        dims["atipicos"] = round(100 * (1 - float(num["n_atipicos_iqr"].sum()) / float(num["n_validos"].sum())), 2)
    else:
        dims["atipicos"] = None

    val = run.table("validacion_resultados")
    dims["validez"] = None
    if not val.empty and {"dataset", "resultado"} <= set(val.columns):
        wanted = "previa" if moment == "inicial" else "limpio"
        sub = val[val["dataset"].astype(str) == wanted]
        if not sub.empty:
            dims["validez"] = round(100 * float((sub["resultado"].astype(str).str.strip().str.lower() == "cumple").mean()), 2)

    avail = {k: v for k, v in dims.items() if v is not None}
    total = None
    if avail:
        w = sum(QUALITY_WEIGHTS[k] for k in avail)
        total = round(sum(QUALITY_WEIGHTS[k] * v for k, v in avail.items()) / w, 1)
    return {"total": total, "dimensiones": dims}


# ----------------------------------------------------------------------------------------------------------------------
# Estadística genérica (sin scipy para que el dashboard cargue rápido)
# ----------------------------------------------------------------------------------------------------------------------
def cramers_v(x: pd.Series, y: pd.Series) -> float:
    """V de Cramér con corrección de sesgo (0 = sin asociación, 1 = asociación total)."""
    tab = pd.crosstab(x, y)
    if tab.shape[0] < 2 or tab.shape[1] < 2:
        return float("nan")
    obs = tab.to_numpy(dtype=float)
    n = obs.sum()
    exp = np.outer(obs.sum(1), obs.sum(0)) / n
    chi2 = float(((obs - exp) ** 2 / np.where(exp == 0, np.nan, exp)).sum(where=exp > 0))
    r, k = obs.shape
    phi2 = chi2 / n
    phi2c = max(0.0, phi2 - (k - 1) * (r - 1) / (n - 1))
    rc, kc = r - (r - 1) ** 2 / (n - 1), k - (k - 1) ** 2 / (n - 1)
    denom = min(kc - 1, rc - 1)
    return float(np.sqrt(phi2c / denom)) if denom > 0 else float("nan")


def eta_squared(values: pd.Series, groups: pd.Series) -> float:
    """η² (cuánto de la variación de un número explica una categoría; 0 a 1)."""
    df = pd.DataFrame({"v": values, "g": groups}).dropna()
    if df["g"].nunique() < 2 or len(df) < 3:
        return float("nan")
    total = ((df["v"] - df["v"].mean()) ** 2).sum()
    if total == 0:
        return float("nan")
    between = df.groupby("g")["v"].agg(["count", "mean"])
    return float((between["count"] * (between["mean"] - df["v"].mean()) ** 2).sum() / total)


def entropy_balance(counts: pd.Series) -> float:
    """Balance de una categórica: 1 = categorías parejas, 0 = casi todo en una sola (entropía de Shannon normalizada)."""
    p = counts[counts > 0] / counts.sum()
    if len(p) < 2:
        return 0.0
    return float(-(p * np.log(p)).sum() / np.log(len(p)))


def histogram_counts(s: pd.Series, bins: int = 20) -> list[float]:
    v = pd.to_numeric(s, errors="coerce").dropna()
    if v.empty or v.min() == v.max():
        return [float(len(v))] if len(v) else []
    counts, _ = np.histogram(v, bins=bins)
    return [float(c) for c in counts]
