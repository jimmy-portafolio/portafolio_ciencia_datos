"""Tests de la plantilla EDA.

Se fuerza el backend ``Agg`` de Matplotlib (sin ventanas) para que los tests funcionen en
cualquier equipo, incluido uno sin interfaz gráfica.
"""

import matplotlib

matplotlib.use("Agg")
