"""Genera el dataset SINTÉTICO de ejemplo `data/clean/ejemplo_sintetico_clientes.csv`.

IMPORTANTE: este archivo es inventado con una semilla fija. NO procede de
`preproc_template`. Sirve solo para probar la plantilla mientras no tengas un
dataset real limpio.

Contiene a propósito:
- Tres perfiles de clientes (para que el clustering tenga algo que encontrar).
- Unas pocas observaciones extremas legítimas (para detección de anomalías).
- Una columna constante (`pais`) para ver una advertencia de validación.
- Columnas auxiliares (`es_duplicado`, `__atipico`) y una fecha (`fecha_alta`).

Uso (desde la carpeta raíz del proyecto, con el entorno virtual activo):
    python data/generate_example_data.py            # crea el archivo si no existe
    python data/generate_example_data.py --force    # lo regenera (sobrescribe)

Por seguridad, NO sobrescribe un archivo existente salvo que uses --force.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_ROWS = 300


def build_example_dataset(n_rows: int = N_ROWS, seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    # Tres perfiles: jóvenes con poco ingreso, adultos medios, adultos con alto ingreso.
    profile = rng.choice(3, size=n_rows, p=[0.40, 0.35, 0.25])
    age_mu = np.array([24, 38, 52])[profile]
    income_mu = np.array([1800, 4200, 9500])[profile]
    tenure_mu = np.array([8, 30, 60])[profile]

    edad = np.clip(rng.normal(age_mu, 4), 18, 75).round().astype(int)
    ingreso = np.clip(rng.normal(income_mu, income_mu * 0.15), 800, None).round(2)
    antiguedad = np.clip(rng.normal(tenure_mu, 6), 1, None).round().astype(int)
    visitas = np.clip(rng.normal(np.array([14, 8, 4])[profile], 2.5), 0, None).round().astype(int)
    satisfaccion = np.clip(rng.normal(np.array([3.2, 3.8, 4.3])[profile], 0.8), 1, 5).round().astype(int)

    departamento = rng.choice(["La Paz", "Cochabamba", "Santa Cruz", "Oruro", "Potosí"],
                              size=n_rows, p=[0.35, 0.25, 0.25, 0.10, 0.05])
    plan_probs = np.array([[0.7, 0.25, 0.05], [0.25, 0.55, 0.20], [0.05, 0.30, 0.65]])
    tipo_plan = np.array([rng.choice(["Basico", "Estandar", "Premium"], p=plan_probs[p]) for p in profile])
    edu_probs = np.array([[0.15, 0.55, 0.20, 0.10], [0.05, 0.30, 0.35, 0.30], [0.02, 0.18, 0.30, 0.50]])
    nivel_educativo = np.array([
        rng.choice(["Primaria", "Secundaria", "Tecnico", "Universitario"], p=edu_probs[p]) for p in profile
    ])

    fechas = pd.Timestamp("2021-01-01") + pd.to_timedelta(rng.integers(0, 1800, size=n_rows), unit="D")

    # Unas pocas observaciones extremas legítimas (ingresos muy altos).
    extremos = rng.choice(n_rows, size=4, replace=False)
    ingreso[extremos] = ingreso[extremos] * 6

    return pd.DataFrame({
        "cliente_id": [f"C{i:04d}" for i in range(1, n_rows + 1)],
        "edad": edad,
        "ingreso_mensual": ingreso,
        "antiguedad_meses": antiguedad,
        "visitas_mes": visitas,
        "satisfaccion": satisfaccion,
        "departamento": departamento,
        "tipo_plan": tipo_plan,
        "nivel_educativo": nivel_educativo,
        "fecha_alta": fechas.strftime("%Y-%m-%d"),
        "pais": "Bolivia",
        "es_duplicado": False,
        "__atipico": np.isin(np.arange(n_rows), extremos).astype(int),
    })


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "clean" / "ejemplo_sintetico_clientes.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and "--force" not in sys.argv:
        print(f"Ya existe {out}. No se sobrescribe (usa --force si realmente quieres regenerarlo).")
        sys.exit(0)
    build_example_dataset().to_csv(out, index=False, encoding="utf-8")
    print(f"Dataset sintético escrito en: {out}")
