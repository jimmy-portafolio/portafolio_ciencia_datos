"""Genera 4 datasets SINTÉTICOS (inventados) para practicar y probar la plantilla.

No contienen datos reales ni personales. Cada archivo trae problemas de calidad
a propósito (nulos, duplicados, valores atípicos, etiquetas inconsistentes,
fechas inválidas, periodos faltantes…) para que la plantilla tenga algo que detectar y tratar.

Uso (desde la carpeta del proyecto):
    python scripts/generate_sample_data.py

Es determinista: con la misma semilla produce siempre los mismos archivos.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261117
OUT_DIR = Path(__file__).resolve().parents[1] / "datos" / "ejemplos"

DEPARTAMENTOS = {
    "La Paz": 2, "Cochabamba": 3, "Santa Cruz": 7, "Oruro": 4, "Potosí": 5,
    "Tarija": 6, "Chuquisaca": 1, "Beni": 8, "Pando": 9,
}


def _inject_nulls(series: pd.Series, rng: np.random.Generator, fraction: float) -> pd.Series:
    mask = rng.random(len(series)) < fraction
    out = series.astype("object").copy()
    out[mask] = np.nan
    return out


def _messy_label(value: str, rng: np.random.Generator) -> str:
    """Devuelve la etiqueta tal cual, en mayúsculas, minúsculas o con espacios sobrantes."""
    roll = rng.random()
    if roll < 0.80:
        return value
    if roll < 0.88:
        return value.upper()
    if roll < 0.94:
        return value.lower()
    return value + " "


def make_numerico(rng: np.random.Generator, n: int = 500) -> pd.DataFrame:
    df = pd.DataFrame({"id_registro": np.arange(1001, 1001 + n)})
    edad = rng.normal(38, 12, n).round().clip(18, 75).astype(float)
    edad[rng.choice(n, 3, replace=False)] = [250, -3, 199]  # imposibles
    df["edad"] = edad
    salario = rng.lognormal(mean=8.0, sigma=0.45, size=n).round(2)
    salario[rng.choice(n, 4, replace=False)] = [95000.0, 120000.0, 88000.0, 150000.0]  # atípicos altos
    df["salario"] = salario
    df["ingresos_mensuales"] = (salario * rng.normal(1.05, 0.05, n)).round(2)
    df["gastos_mensuales"] = (df["ingresos_mensuales"] * rng.uniform(0.4, 0.9, n)).round(2)
    df.loc[rng.choice(n, 5, replace=False), "gastos_mensuales"] *= -1  # reembolsos: negativos válidos en este contexto
    df["temperatura"] = rng.normal(18, 5, n).round(1)
    df.loc[rng.choice(n, 3, replace=False), "temperatura"] = 999.0  # código de sensor dañado
    df["porcentaje_avance"] = rng.uniform(0, 100, n).round(1)
    df.loc[rng.choice(n, 4, replace=False), "porcentaje_avance"] = [120.0, 135.5, -5.0, 101.0]
    df["cantidad_unidades"] = rng.poisson(12, n)
    df["version_sistema"] = 1  # columna constante
    monto = (salario * rng.uniform(0.1, 0.3, n)).round(2).astype(str)
    monto[rng.choice(n, 8, replace=False)] = "N/D"
    df["monto_texto"] = monto  # número guardado como texto
    ratio = rng.uniform(0.5, 2.0, n).round(3)
    ratio[rng.choice(n, 3, replace=False)] = np.inf
    df["indice_ratio"] = ratio  # contiene infinitos

    for col, frac in (("edad", 0.05), ("salario", 0.06), ("ingresos_mensuales", 0.04),
                      ("temperatura", 0.03), ("cantidad_unidades", 0.02)):
        df[col] = _inject_nulls(df[col], rng, frac).astype(float)

    duplicates = df.sample(10, random_state=1)
    return pd.concat([df, duplicates], ignore_index=True).sample(frac=1, random_state=2).reset_index(drop=True)


def make_categorico(rng: np.random.Generator, n: int = 400) -> pd.DataFrame:
    deptos = list(DEPARTAMENTOS)
    depto = rng.choice(deptos, n, p=[0.30, 0.15, 0.25, 0.06, 0.07, 0.07, 0.05, 0.03, 0.02])
    municipios = {
        "La Paz": ["La Paz", "El Alto", "Viacha", "Achocalla"],
        "Cochabamba": ["Cochabamba", "Sacaba", "Quillacollo"],
        "Santa Cruz": ["Santa Cruz de la Sierra", "Montero", "Warnes"],
        "Oruro": ["Oruro", "Caracollo"],
        "Potosí": ["Potosí", "Uyuni"],
        "Tarija": ["Tarija", "Yacuiba"],
        "Chuquisaca": ["Sucre", "Monteagudo"],
        "Beni": ["Trinidad", "Riberalta"],
        "Pando": ["Cobija"],
    }
    df = pd.DataFrame({"id_cliente": np.arange(5001, 5001 + n)})
    df["genero"] = [
        _messy_label(v, rng) if rng.random() < 0.2 else v
        for v in rng.choice(["Masculino", "Femenino", "Otro"], n, p=[0.48, 0.48, 0.04])
    ]
    df["departamento"] = [_messy_label(d, rng) for d in depto]
    df["codigo_departamento"] = [DEPARTAMENTOS[d] for d in depto]  # código numérico: es categórica, no cantidad
    df["municipio"] = [rng.choice(municipios[d]) for d in depto]
    df["estado_civil"] = rng.choice(["Soltero/a", "Casado/a", "Divorciado/a", "Viudo/a", "Unión libre"], n, p=[0.35, 0.40, 0.08, 0.05, 0.12])
    df["nivel_educativo"] = rng.choice(["Primaria", "Secundaria", "Técnico", "Licenciatura", "Posgrado"], n, p=[0.15, 0.35, 0.2, 0.25, 0.05])
    df["es_activo"] = rng.choice(["Sí", "No"], n, p=[0.8, 0.2])
    productos = [f"Producto_{i:02d}" for i in range(1, 41)]
    weights = np.array([1 / (i + 1) for i in range(40)])
    df["tipo_producto"] = rng.choice(productos, n, p=weights / weights.sum())  # cardinalidad alta con cola larga
    df["categoria_cliente"] = rng.choice(["A", "B", "C"], n, p=[0.2, 0.5, 0.3])
    df["estado_transaccion"] = rng.choice(["Completada", "Pendiente", "Cancelada", "Devuelta"], n, p=[0.7, 0.15, 0.1, 0.05])
    for col, frac in (("genero", 0.03), ("estado_civil", 0.05), ("nivel_educativo", 0.04), ("municipio", 0.02)):
        df[col] = _inject_nulls(df[col], rng, frac)
    df.loc[rng.choice(n, 3, replace=False), "departamento"] = "Atlantida"  # categoría desconocida
    return df


def make_temporal(rng: np.random.Generator) -> pd.DataFrame:
    days = pd.date_range("2025-01-01", "2026-05-15", freq="D")
    frames = []
    for sucursal, base in (("Norte", 120.0), ("Sur", 80.0)):
        trend = np.linspace(0, 25, len(days))
        weekly = 15 * np.sin(2 * np.pi * days.day_of_week / 7)
        ventas = (base + trend + weekly + rng.normal(0, 8, len(days))).round(2)
        frames.append(pd.DataFrame({
            "fecha": days, "sucursal": sucursal, "ventas_diarias": ventas,
            "transacciones": rng.poisson(40, len(days)),
        }))
    df = pd.concat(frames, ignore_index=True)

    # Periodos faltantes: se quitan 12 días de la sucursal Norte y 5 de la Sur.
    drop_norte = df[(df.sucursal == "Norte")].sample(12, random_state=3).index
    drop_sur = df[(df.sucursal == "Sur")].sample(5, random_state=4).index
    df = df.drop(index=drop_norte.union(drop_sur)).reset_index(drop=True)

    df["fecha_hora"] = (pd.to_datetime(df["fecha"]) + pd.to_timedelta(rng.integers(8 * 3600, 20 * 3600, len(df)), unit="s"))
    df["fecha"] = df["fecha"].dt.strftime("%Y-%m-%d")
    df["fecha_hora"] = df["fecha_hora"].dt.strftime("%Y-%m-%d %H:%M:%S")

    # Fechas inválidas y nulas.
    bad = rng.choice(len(df), 6, replace=False)
    df.loc[bad[:2], "fecha"] = ["2025-13-45", "2026-02-30"]
    df.loc[bad[2:4], "fecha"] = ["sin fecha", "pendiente"]
    df.loc[bad[4:], "fecha"] = np.nan

    # Valores nulos y atípicos en la serie.
    df.loc[rng.choice(len(df), 20, replace=False), "ventas_diarias"] = np.nan
    df.loc[rng.choice(len(df), 4, replace=False), "ventas_diarias"] = [900.0, 1200.0, -50.0, 15.0]

    # Duplicados por clave (fecha, sucursal): 6 filas repetidas.
    dups = df.dropna(subset=["fecha"]).sample(6, random_state=5)
    df = pd.concat([df, dups], ignore_index=True)

    # Desordenar: la serie no llega ordenada cronológicamente.
    return df.sample(frac=1, random_state=6).reset_index(drop=True)


def make_mixto(rng: np.random.Generator, n: int = 600) -> pd.DataFrame:
    deptos = list(DEPARTAMENTOS)
    depto = rng.choice(deptos, n, p=[0.30, 0.15, 0.25, 0.06, 0.07, 0.07, 0.05, 0.03, 0.02])
    categorias = {"Alimentos": ["Arroz", "Aceite", "Harina", "Azúcar"], "Bebidas": ["Jugo", "Gaseosa", "Agua"],
                  "Limpieza": ["Detergente", "Lejía", "Jabón"], "Higiene": ["Shampoo", "Pasta dental"],
                  "Hogar": ["Escoba", "Balde", "Lámpara"]}
    categoria = rng.choice(list(categorias), n, p=[0.35, 0.25, 0.15, 0.15, 0.10])
    producto = [rng.choice(categorias[c]) for c in categoria]
    fechas = pd.to_datetime("2025-01-01") + pd.to_timedelta(rng.integers(0, 500, n), unit="D")
    cantidad = rng.poisson(5, n) + 1
    precio = rng.lognormal(3.0, 0.5, n).round(2)
    descuento = rng.choice([0, 5, 10, 15, 20], n, p=[0.5, 0.2, 0.15, 0.1, 0.05]).astype(float)
    df = pd.DataFrame({
        "id_venta": np.arange(500001, 500001 + n),
        "fecha_venta": fechas.strftime("%Y-%m-%d"),
        "sucursal": rng.choice(["Sucursal Norte", "Sucursal Sur", "Sucursal Centro"], n),
        "departamento": [_messy_label(d, rng) for d in depto],
        "codigo_departamento": [DEPARTAMENTOS[d] for d in depto],
        "producto": producto,
        "categoria_producto": categoria,
        "cantidad": cantidad,
        "precio_unitario": precio,
        "descuento_pct": descuento,
        "monto_total": (cantidad * precio * (1 - descuento / 100)).round(2),
        "edad_cliente": rng.normal(37, 11, n).round().clip(18, 80),
        "genero": rng.choice(["Masculino", "Femenino", "Otro"], n, p=[0.47, 0.49, 0.04]),
        "estado_transaccion": rng.choice(["Completada", "Pendiente", "Cancelada", "Devuelta"], n, p=[0.72, 0.13, 0.10, 0.05]),
    })
    df.loc[rng.choice(n, 4, replace=False), "monto_total"] = [25000.0, 31000.0, 18000.0, 40000.0]  # atípicos
    df.loc[rng.choice(n, 3, replace=False), "descuento_pct"] = [150.0, 120.0, -10.0]  # fuera de rango
    df.loc[rng.choice(n, 3, replace=False), "edad_cliente"] = [240.0, 5.0, 199.0]
    df.loc[rng.choice(n, 3, replace=False), "fecha_venta"] = ["2025-02-30", "no registrada", "31/12/2025"]
    for col, frac in (("monto_total", 0.04), ("edad_cliente", 0.06), ("precio_unitario", 0.02),
                      ("departamento", 0.03), ("genero", 0.04), ("fecha_venta", 0.02)):
        df[col] = _inject_nulls(df[col], rng, frac)
    for col in ("monto_total", "edad_cliente", "precio_unitario"):
        df[col] = df[col].astype(float)
    duplicates = df.sample(8, random_state=7)
    return pd.concat([df, duplicates], ignore_index=True).sample(frac=1, random_state=8).reset_index(drop=True)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    datasets = {
        "numerico": make_numerico(rng),
        "categorico": make_categorico(rng),
        "temporal": make_temporal(rng),
        "mixto": make_mixto(rng),
    }
    for name, df in datasets.items():
        path = OUT_DIR / f"{name}.csv"
        df.to_csv(path, index=False, encoding="utf-8")
        print(f"{path.relative_to(OUT_DIR.parents[1])}: {df.shape[0]} filas x {df.shape[1]} columnas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
