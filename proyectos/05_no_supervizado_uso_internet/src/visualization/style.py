"""Estilo común de los gráficos.

* Backend ``Agg``: se guardan archivos, no se abren ventanas (funciona sin pantalla).
* Paleta categórica de 8 colores, asignados SIEMPRE en el mismo orden (grupo 0 = azul, grupo 1 = naranja...).
  Se validó con el validador de la guía de visualización (separación para daltonismo y rango de luminosidad).
  Los colores claros (aqua, amarillo, magenta) tienen poco contraste con el fondo, por eso todos los gráficos
  llevan leyenda y/o etiquetas visibles: el color nunca es la única forma de identificar un grupo.
* Más de 8 grupos: del grupo 8 en adelante se dibujan en gris oscuro (no se inventan colores nuevos) y el
  gráfico lo avisa.
* El ruido (-1) se dibuja con una "x" gris, para que no se confunda con un grupo.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from src.algorithms.base import NOISE_LABEL  # noqa: E402

CATEGORICAL = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
OVERFLOW = "#52514e"
NOISE = "#898781"
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_SECONDARY = "#52514e"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "h"]


def color_of(group: int) -> str:
    if group == NOISE_LABEL:
        return NOISE
    return CATEGORICAL[group] if 0 <= group < len(CATEGORICAL) else OVERFLOW


def marker_of(group: int) -> str:
    if group == NOISE_LABEL:
        return "x"
    return MARKERS[group % len(MARKERS)]


def group_name(group: int) -> str:
    return "ruido" if group == NOISE_LABEL else f"grupo {group}"


def apply_style() -> None:
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "axes.edgecolor": AXIS, "axes.labelcolor": INK_SECONDARY, "axes.titlecolor": INK,
        "axes.titlesize": 12, "axes.titleweight": "regular", "axes.titlelocation": "left",
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False,
        "xtick.color": INK_SECONDARY, "ytick.color": INK_SECONDARY, "text.color": INK,
        "font.size": 10, "legend.frameon": False, "figure.dpi": 100,
    })


def overflow_note(groups) -> str | None:
    n = sum(1 for g in groups if g >= len(CATEGORICAL))
    return (f"Hay más de {len(CATEGORICAL)} grupos: los grupos {len(CATEGORICAL)}+ se dibujan en gris oscuro."
            if n else None)
