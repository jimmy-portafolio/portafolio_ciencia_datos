"""Pruebas unitarias del módulo categórico (Fase 5): etiquetas, nulos, raras, duplicados y codificación.

Los valores esperados están escritos a mano / calculados con Python puro, nunca con el código que se prueba.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from preproc.categorical.common import CategoricalConfigError
from preproc.categorical.labels import _title, clean_labels, fill_nulls, group_rare
from preproc.quality.duplicates import handle_duplicates


def _s(values, dtype="object"):
    return pd.Series(values, dtype=dtype)


def _list(series):
    """Serie -> lista de Python con None en los nulos (para comparar sin ambigüedad)."""
    return [None if pd.isna(v) else v for v in series.tolist()]


# ---------------------------------------------------------------- etiquetas
class TestLimpiezaDeEtiquetas:
    def test_espacios_y_mayusculas_titulo(self):
        s = _s(["  la  paz ", "LA PAZ", "La Paz", None, "   ", "El Alto"])
        out, st = clean_labels(s, spaces=True, mapping=None, case="titulo")
        assert _list(out) == ["La Paz", "La Paz", "La Paz", None, None, "El Alto"]
        assert st["n_vacios_a_nulo"] == 1
        assert st["n_cambiados_espacios"] == 2        # "  la  paz " y "   " (el blanco pasa a nulo)
        assert st["n_cambiados_mayusculas"] == 2      # "la paz" y "LA PAZ"
        assert (st["n_categorias_antes"], st["n_categorias_despues"]) == (5, 2)

    @pytest.mark.parametrize("text,expected", [
        ("santa cruz DE LA sierra", "Santa Cruz de la Sierra"),
        ("de la paz", "De la Paz"),               # el conector solo queda en minúscula si NO es la primera palabra
        ("CASADO/A", "Casado/a"),
        ("unión LIBRE", "Unión Libre"),
    ])
    def test_titulo_respeta_conectores_del_espanol(self, text, expected):
        assert _title(text) == expected

    def test_mayusculas_y_minusculas(self):
        s = _s(["La Paz", "oruro"])
        assert _list(clean_labels(s, spaces=False, mapping=None, case="mayusculas")[0]) == ["LA PAZ", "ORURO"]
        assert _list(clean_labels(s, spaces=False, mapping=None, case="minusculas")[0]) == ["la paz", "oruro"]

    def test_mapa_es_exacto_y_distingue_mayusculas(self):
        s = _s(["Cbba", "cbba", " Cbba", "Oruro"])
        out, st = clean_labels(s, spaces=True, mapping={"Cbba": "Cochabamba", "Sucre": "Chuquisaca"}, case=None)
        assert _list(out) == ["Cochabamba", "cbba", "Cochabamba", "Oruro"]   # "cbba" NO coincide: no se adivina
        assert st["n_cambiados_mapa"] == 2
        assert st["claves_mapa_sin_uso"] == ["Sucre"]

    def test_orden_espacios_luego_mapa_luego_mayusculas(self):
        # Si el orden fuera otro, "  la paz " no coincidiría con la clave del mapa o el resultado no quedaría en mayúsculas.
        out, _ = clean_labels(_s(["  la paz "]), spaces=True, mapping={"la paz": "Sede de Gobierno"}, case="mayusculas")
        assert _list(out) == ["SEDE DE GOBIERNO"]

    def test_sin_cambios_devuelve_la_misma_serie(self):
        s = _s(["A", "B", None])
        out, st = clean_labels(s, spaces=True, mapping=None, case=None)
        assert out is s
        assert st["n_categorias_antes"] == st["n_categorias_despues"] == 2

    def test_enteros_se_tratan_como_etiquetas_y_no_cambian(self):
        s = pd.Series([1, 2, None], dtype="Int64")
        out, _ = clean_labels(s, spaces=True, mapping=None, case=None)
        assert out is s

    def test_no_modifica_la_serie_original(self):
        s = _s([" a ", "B"])
        clean_labels(s, spaces=True, mapping={"a": "x"}, case="mayusculas")
        assert s.tolist() == [" a ", "B"]

    def test_categoria_pandas_se_limpia_y_conserva_nulos(self):
        s = pd.Series(pd.Categorical(["a ", "A", None]))
        out, _ = clean_labels(s, spaces=True, mapping=None, case="mayusculas")
        assert _list(out) == ["A", "A", None]


# ---------------------------------------------------------------- nulos
class TestNulosCategoricos:
    def test_constante(self):
        out, drop, info = fill_nulls(_s(["a", None, "b", None]), {"estrategia": "constante", "valor": "Desconocido"}, "c")
        assert _list(out) == ["a", "Desconocido", "b", "Desconocido"]
        assert info["n_imputados"] == 2 and not drop.any()

    def test_moda_con_empate_gana_el_primero_alfabetico(self):
        out, _, info = fill_nulls(_s(["b", "a", "a", "b", None]), {"estrategia": "moda"}, "c")
        assert _list(out)[-1] == "a" and "empate" in info["parametro"]

    def test_moda_sin_empate(self):
        out, _, info = fill_nulls(_s(["x", "y", "y", None]), {"estrategia": "moda"}, "c")
        assert _list(out)[-1] == "y" and "empate" not in info["parametro"]

    def test_moda_sin_ningun_valor_falla(self):
        with pytest.raises(CategoricalConfigError, match="moda"):
            fill_nulls(_s([None, None]), {"estrategia": "moda"}, "c")

    def test_conservar_no_toca_nada(self):
        s = _s(["a", None])
        out, drop, info = fill_nulls(s, {"estrategia": "conservar"}, "c")
        assert out is s and not drop.any() and info["n_imputados"] == 0

    def test_eliminar_controlado_solo_marca_las_filas(self):
        out, drop, info = fill_nulls(_s(["a", None, "b"]), {"estrategia": "eliminar_controlado"}, "c")
        assert drop.tolist() == [False, True, False] and info["n_a_eliminar"] == 1
        assert _list(out) == ["a", None, "b"]          # esta función no borra: lo hace la etapa, con autorización

    def test_sin_nulos(self):
        s = _s(["a", "b"])
        out, _, info = fill_nulls(s, {"estrategia": "constante", "valor": "X"}, "c")
        assert out is s and info["n_imputados"] == 0


# ---------------------------------------------------------------- raras
class TestCategoriasRaras:
    SERIE = ["A"] * 50 + ["B"] * 30 + ["C"] * 15 + ["D"] * 3 + ["E"] * 2

    def test_agrupa_las_que_estan_por_debajo(self):
        out, table, warn = group_rare(_s(self.SERIE), 0.05, "Otros", "c")
        assert out.value_counts().to_dict() == {"A": 50, "B": 30, "C": 15, "Otros": 5}
        assert dict(zip(table["categoria"], table["n"])) == {"D": 3, "E": 2}
        assert table["proporcion"].tolist() == [0.03, 0.02] and warn == ""

    def test_el_limite_es_estricto(self):
        # E pesa exactamente 0.02: NO es rara con frecuencia_minima = 0.02; D (0.03) tampoco -> nada que agrupar
        out, table, warn = group_rare(_s(self.SERIE), 0.02, "Otros", "c")
        assert len(table) == 0 and warn == "" and out.value_counts().to_dict()["E"] == 2

    def test_una_sola_rara_no_se_agrupa_y_avisa(self):
        out, table, warn = group_rare(_s(self.SERIE), 0.025, "Otros", "c")     # solo E (0.02) es rara
        assert len(table) == 0 and "solo 1" in warn and out.value_counts().to_dict()["E"] == 2

    def test_si_todas_son_raras_no_se_cambia_nada(self):
        s = _s(["a", "b", "c", "d"] * 5)                                         # cada una pesa 0.25
        out, table, warn = group_rare(s, 0.3, "Otros", "c")
        assert len(table) == 0 and "TODAS" in warn and out.nunique() == 4

    def test_etiqueta_ya_existente_se_suma_y_avisa(self):
        s = _s(["A"] * 50 + ["Otros"] * 10 + ["C"] * 30 + ["D"] * 7 + ["E"] * 3)
        out, table, warn = group_rare(s, 0.1, "Otros", "c")                       # "Otros" pesa 0.10: no es rara
        assert out.value_counts().to_dict() == {"A": 50, "C": 30, "Otros": 20}
        assert "ya existía" in warn and set(table["categoria"]) == {"D", "E"}

    def test_los_nulos_no_cuentan_ni_se_agrupan(self):
        s = _s(self.SERIE + [None] * 100)
        out, _, _ = group_rare(s, 0.05, "Otros", "c")
        assert out.isna().sum() == 100 and out.value_counts()["Otros"] == 5


# ---------------------------------------------------------------- duplicados
class TestDuplicados:
    DF = pd.DataFrame({"x": [1, 1, 2, 1, np.nan, np.nan], "y": ["a", "a", "b", "a", "z", "z"]})

    def test_marcar_conserva_la_primera(self):
        out, info, deleted = handle_duplicates(self.DF, {"subset": [], "conservar": "first", "accion": "marcar"})
        assert out["es_duplicado"].tolist() == [0, 1, 0, 1, 0, 1]
        assert (info["n_repeticiones"], info["n_filas_involucradas"], info["n_tratadas"]) == (3, 5, 3)
        assert len(deleted) == 0 and len(out) == 6 and out["es_duplicado"].dtype == "int8"

    def test_conservar_la_ultima(self):
        out, info, _ = handle_duplicates(self.DF, {"subset": [], "conservar": "last", "accion": "marcar"})
        assert out["es_duplicado"].tolist() == [1, 1, 0, 0, 1, 0] and info["n_repeticiones"] == 3

    def test_los_nulos_son_iguales_entre_si(self):
        out, _, _ = handle_duplicates(self.DF, {"subset": ["x"], "conservar": "first", "accion": "marcar"})
        assert out["es_duplicado"].tolist()[4:] == [0, 1]

    def test_subset_usa_solo_esas_columnas(self):
        df = pd.DataFrame({"k": [1, 1, 2], "v": ["a", "b", "c"]})
        assert handle_duplicates(df, {"subset": [], "conservar": "first", "accion": "marcar"})[1]["n_repeticiones"] == 0
        out, info, _ = handle_duplicates(df, {"subset": ["k"], "conservar": "first", "accion": "marcar"})
        assert out["es_duplicado"].tolist() == [0, 1, 0] and info["criterio"] == "k"

    def test_eliminar_borra_las_repeticiones_y_guarda_la_fila_original(self):
        out, info, deleted = handle_duplicates(self.DF, {"subset": [], "conservar": "first", "accion": "eliminar"})
        assert out.index.tolist() == [0, 2, 4] and "es_duplicado" not in out.columns
        assert deleted["fila_original"].tolist() == [2, 4, 6] and info["n_tratadas"] == 3

    def test_fila_original_respeta_filas_ya_eliminadas_antes(self):
        df = self.DF.drop(index=[0])            # la fila 1 ya se había eliminado en un paso anterior
        _, _, deleted = handle_duplicates(df, {"subset": [], "conservar": "first", "accion": "eliminar"})
        assert deleted["fila_original"].tolist() == [4, 6]          # el 1.er "1,a" que queda es la fila 2: gana; repiten la 4 y la 6

    def test_no_modifica_el_dataframe_recibido(self):
        before = self.DF.copy()
        handle_duplicates(self.DF, {"subset": [], "conservar": "first", "accion": "marcar"})
        pd.testing.assert_frame_equal(self.DF, before)

    def test_no_pisa_una_columna_existente(self):
        df = self.DF.assign(es_duplicado=0)
        with pytest.raises(CategoricalConfigError, match="es_duplicado"):
            handle_duplicates(df, {"subset": [], "conservar": "first", "accion": "marcar"})

    def test_subset_con_columna_inexistente_sugiere(self):
        with pytest.raises(CategoricalConfigError, match="¿'x'"):
            handle_duplicates(self.DF, {"subset": ["xx"], "conservar": "first", "accion": "marcar"})

    def test_sin_duplicados(self):
        out, info, deleted = handle_duplicates(pd.DataFrame({"a": [1, 2]}), {"subset": [], "conservar": "first", "accion": "eliminar"})
        assert len(out) == 2 and info["n_repeticiones"] == 0 and len(deleted) == 0


