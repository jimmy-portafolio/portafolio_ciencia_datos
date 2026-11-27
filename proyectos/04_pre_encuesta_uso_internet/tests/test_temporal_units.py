"""Pruebas unitarias del módulo temporal (Fase 6). Los valores esperados están calculados A MANO (no con el código probado)."""

from __future__ import annotations


import numpy as np
import pandas as pd
import pytest

from preproc.temporal.common import TemporalConfigError, new_column_name
from preproc.temporal.dates import key_duplicates, missing_periods_table, parse_column

nan = np.nan


def D(*texts: str) -> pd.Series:
    return pd.Series(pd.to_datetime(list(texts)))


# ---------------------------------------------------------------------------------------------------------------------
class TestParseColumn:
    def test_convierte_con_formato_y_cuenta_invalidas(self):
        s = pd.Series(["2025-01-31", "31/01/2025", "pendiente", None, " 2025-02-01 ", ""])
        parsed, flags, info = parse_column(s, "f", {"formato": "%Y-%m-%d"})
        assert parsed.isna().tolist() == [False, True, True, True, False, True]
        assert info["n_no_nulos"] == 4 and info["n_invalidas"] == 2 and info["n_convertidas"] == 2
        assert flags["invalida"].tolist() == [0, 1, 1, 0, 0, 0]  # el nulo y el vacío NO son "inválidos": ya estaban vacíos
        assert parsed.iloc[0] == pd.Timestamp("2025-01-31") and parsed.iloc[4] == pd.Timestamp("2025-02-01")
        assert info["minimo"] == "2025-01-31" and info["maximo"] == "2025-02-01"

    def test_dia_mes_no_se_adivina(self):
        # "03/04/2025" con %d/%m/%Y es 3 de abril; con %m/%d/%Y sería 4 de marzo. Gana lo que el usuario escribió.
        s = pd.Series(["03/04/2025"])
        assert parse_column(s, "f", {"formato": "%d/%m/%Y"})[0].iloc[0] == pd.Timestamp("2025-04-03")
        assert parse_column(s, "f", {"formato": "%m/%d/%Y"})[0].iloc[0] == pd.Timestamp("2025-03-04")

    def test_sin_indicador_si_se_pide_apagarlo_o_no_hay_invalidas(self):
        _, flags, _ = parse_column(pd.Series(["2025-01-01", "x"]), "f", {"formato": "%Y-%m-%d", "marcar_invalidas": False})
        assert flags == {}
        _, flags, _ = parse_column(pd.Series(["2025-01-01"]), "f", {"formato": "%Y-%m-%d"})
        assert flags == {}

    def test_texto_sin_formato_es_error(self):
        with pytest.raises(TemporalConfigError, match="no adivina formatos"):
            parse_column(pd.Series(["2025-01-01"]), "f", {})

    def test_columna_numerica_es_error(self):
        with pytest.raises(TemporalConfigError, match="numérica"):
            parse_column(pd.Series([20250101, 20250102]), "f", {"formato": "%Y%m%d"})

    def test_columna_que_ya_es_fecha_no_pide_formato(self):
        parsed, _, info = parse_column(D("2025-01-01", "2025-01-05"), "f", {})
        assert info["n_invalidas"] == 0 and parsed.equals(D("2025-01-01", "2025-01-05"))

    def test_rango_marcar_conserva_y_marca(self):
        s = pd.Series(["2024-12-31", "2025-01-01", "2025-06-30", "2025-07-01"])
        parsed, flags, info = parse_column(s, "f", {"formato": "%Y-%m-%d", "rango_esperado": ["2025-01-01", "2025-06-30"]})
        assert flags["fuera_de_rango"].tolist() == [1, 0, 0, 1]  # los extremos del rango SÍ están dentro
        assert parsed.notna().all() and info["n_fuera_de_rango"] == 2

    def test_rango_a_nulo_y_conservar(self):
        s = pd.Series(["2024-12-31", "2025-03-01"])
        parsed, flags, info = parse_column(s, "f", {"formato": "%Y-%m-%d", "rango_esperado": ["2025-01-01", None],
                                                    "accion_fuera_de_rango": "a_nulo"})
        assert parsed.isna().tolist() == [True, False] and flags == {} and info["n_fuera_de_rango"] == 1
        parsed, flags, _ = parse_column(s, "f", {"formato": "%Y-%m-%d", "rango_esperado": ["2025-01-01", None],
                                                 "accion_fuera_de_rango": "conservar"})
        assert parsed.notna().all() and flags == {}

    def test_zona_horaria_con_cambio_de_horario(self):
        # En Nueva York, el 2025-03-09 a las 02:30 NO existe y el 2025-11-02 a las 01:30 ocurre dos veces.
        s = pd.Series(["2025-03-09 02:30", "2025-11-02 01:30", "2025-06-01 12:00"])
        parsed, _, info = parse_column(s, "f", {"formato": "%Y-%m-%d %H:%M", "zona_horaria": "America/New_York"})
        assert parsed.isna().tolist() == [True, True, False]
        assert info["n_hora_no_valida"] == 2 and str(parsed.dt.tz) == "America/New_York"
        # La hora del reloj se conserva (12:00 local)
        assert parsed.iloc[2].hour == 12

    def test_zona_la_paz_no_tiene_horario_de_verano(self):
        parsed, _, info = parse_column(pd.Series(["2025-03-09 02:30"]), "f", {"formato": "%Y-%m-%d %H:%M", "zona_horaria": "America/La_Paz"})
        assert info["n_hora_no_valida"] == 0 and parsed.notna().all()


# ---------------------------------------------------------------------------------------------------------------------
class TestClaveYPeriodosFaltantes:
    def test_dos_claves_incompletas_iguales_tampoco_son_repetidas(self):
        df = pd.DataFrame({"f": pd.to_datetime([None, None, "2025-01-01", "2025-01-01"]), "g": ["A", "A", None, "B"]})
        # filas 0 y 1 son idénticas pero su fecha es desconocida; la fila 2 tiene el grupo vacío -> ninguna cuenta como repetida
        assert key_duplicates(df, ["f", "g"]).tolist() == [False, False, False, False]

    def test_observados_no_cuenta_fechas_repetidas(self):
        parsed = D("2025-01-01", "2025-01-01", "2025-01-01", "2025-01-04")
        row = missing_periods_table(parsed, "f", "diaria").iloc[0]
        assert (row["periodos_esperados"], row["periodos_observados"], row["periodos_faltantes"]) == (4, 2, 2)

    def test_clave_repetida_no_cuenta_la_primera_ni_las_claves_incompletas(self):
        df = pd.DataFrame({"f": D("2025-01-01", "2025-01-01", "2025-01-01", "2025-01-02", "2025-01-02", "2025-01-02"),
                           "g": ["A", "A", "B", "A", None, None]})
        df.loc[5, "f"] = pd.NaT
        # fila 1 repite (f=01-01, g=A); fila 3 es nueva; fila 4 y 5 tienen la clave incompleta -> no cuentan
        assert key_duplicates(df, ["f", "g"]).tolist() == [False, True, False, False, False, False]

    def test_periodos_faltantes_por_grupo(self):
        parsed = D("2025-01-01", "2025-01-02", "2025-01-05", "2025-01-01", "2025-01-02", "2025-01-03")
        groups = {"A": np.array([0, 1, 2]), "B": np.array([3, 4, 5])}
        table = missing_periods_table(parsed, "f", "diaria", groups).set_index("grupo")
        # A: del 1 al 5 hay 5 días esperados, 3 observados -> faltan 2. B: 3 de 3.
        assert table.loc["A", ["periodos_esperados", "periodos_observados", "periodos_faltantes"]].tolist() == [5, 3, 2]
        assert table.loc["B", "periodos_faltantes"] == 0

    def test_periodos_faltantes_mensual(self):
        table = missing_periods_table(D("2025-01-15", "2025-04-02"), "f", "mensual")
        assert table.iloc[0][["periodos_esperados", "periodos_observados", "periodos_faltantes"]].tolist() == [4, 2, 2]


def test_nombre_de_columna_nueva_nunca_pisa():
    cols = ["f", "f__mes"]
    with pytest.raises(TemporalConfigError, match="nunca sobrescribe"):
        new_column_name(cols, "f", "mes")
    assert new_column_name(cols, "f", "anio") == "f__anio"
    with pytest.raises(TemporalConfigError):
        new_column_name(cols, "f", "anio", taken={"f__anio"})


class TestSugerencias:
    def test_sugerencias_por_cada_hallazgo(self):
        from preproc.temporal.suggestions import temporal_suggestions
        tbl = pd.DataFrame([{"columna": "f", "formato": "%Y-%m-%d", "n_invalidas": 2, "fechas_repetidas": 3, "periodos_faltantes": 4,
                             "frecuencia_inferida": "D", "ordenada_en_el_archivo": False}])
        out = temporal_suggestions(tbl)
        blocks = out["bloque_yaml"].tolist()
        assert "limpieza.fechas.clave_temporal" in blocks
        assert blocks.count("limpieza.fechas.por_columna") == 4          # + periodos faltantes + aviso de orden
        assert "faltan 4 periodo(s)" in " ".join(out["motivo"]) and "diaria" in " ".join(out["sugerencia"])

    def test_sin_hallazgos_no_hay_sugerencias_y_nan_no_rompe(self):
        from preproc.temporal.suggestions import temporal_suggestions
        tbl = pd.DataFrame([{"columna": "f", "formato": "(no reconocido)", "n_invalidas": 0, "fechas_repetidas": np.nan,
                             "periodos_faltantes": np.nan, "ordenada_en_el_archivo": True}])
        assert len(temporal_suggestions(tbl)) == 0

    def test_grupos_con_huecos(self):
        from preproc.temporal.suggestions import temporal_suggestions
        tbl = pd.DataFrame([{"columna": "f", "formato": "(no reconocido)", "n_invalidas": 0, "ordenada_en_el_archivo": True}])
        groups = pd.DataFrame({"columna_fecha": ["f", "f"], "grupo": ["A", "B"], "periodos_faltantes": [2, 0]})
        out = temporal_suggestions(tbl, groups)
        assert len(out) == 1 and "1 grupo(s) con huecos" in out["motivo"].iloc[0]
