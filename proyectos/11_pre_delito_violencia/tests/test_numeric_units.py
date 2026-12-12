"""Pruebas unitarias del módulo numérico (Fase 4).

Los valores esperados se calculan AQUÍ con numpy y Python puro, no con las funciones que se prueban.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from preproc.numeric.common import NumericConfigError, new_column_name, require_columns
from preproc.numeric.convert import convert_columns, parse_numeric_text
from preproc.numeric.impute import impute_columns, impute_series
from preproc.numeric.infinities import handle_infinities
from preproc.numeric.outliers import apply_outliers, detect_outliers
from preproc.numeric.suggestions import numeric_suggestions
from preproc.detection import roles as R


# ---------------------------------------------------------------- conversión
class TestConversion:
    def test_formato_europeo_coma_decimal_y_punto_de_miles(self):
        s = pd.Series(["1.234,56", "12,5", "7", "1.234.567", "-3,25"])
        out, bad, n = parse_numeric_text(s, decimal=",", thousands=".")
        assert out.tolist() == [1234.56, 12.5, 7.0, 1234567.0, -3.25]
        assert not bad.any() and n == 5

    def test_formato_anglosajon(self):
        out, bad, _ = parse_numeric_text(pd.Series(["1,234.5", "0.5", ".5", "+8", "1e3", " 7 "]), decimal=".", thousands=",")
        assert out.tolist() == [1234.5, 0.5, 0.5, 8.0, 1000.0, 7.0]
        assert not bad.any()

    @pytest.mark.parametrize("text", ["N/D", "12 kg", "12%", "1.2.3", "abc", "inf", "nan", "1e999", "--5", "1,5,5", "$100"])
    def test_textos_que_no_son_numeros_no_se_adivinan(self, text):
        out, bad, n = parse_numeric_text(pd.Series([text]), decimal=".", thousands=None)
        assert np.isnan(out.iloc[0]) and bad.iloc[0] and n == 1

    def test_miles_mal_formados_no_se_convierten(self):
        # "1.23" con punto como miles NO es 123 (los grupos de miles tienen 3 dígitos); con decimal ',' tampoco es válido.
        out, bad, _ = parse_numeric_text(pd.Series(["1.23", "12.3456", "1.2.3"]), decimal=",", thousands=".")
        assert out.isna().all() and bad.all()

    def test_nulos_y_vacios_no_cuentan_como_no_convertibles(self):
        s = pd.Series(["5", None, "", "   ", np.nan, "x"])
        out, bad, n = parse_numeric_text(s)
        assert bad.tolist() == [False, False, False, False, False, True]
        assert n == 2 and out.iloc[0] == 5.0 and out.iloc[1:].isna().all()

    def test_mismo_decimal_y_miles_es_error(self):
        with pytest.raises(ValueError):
            parse_numeric_text(pd.Series(["1"]), decimal=".", thousands=".")

    def test_convert_columns_no_modifica_la_entrada_y_agrega_indicador(self):
        df = pd.DataFrame({"m": ["1,5", "N/D", "3"], "otra": [1, 2, 3]})
        snapshot = df.copy(deep=True)
        out, rows = convert_columns(df, {"m": {"decimal": ",", "separador_miles": None, "marcar_no_convertibles": True}})
        pd.testing.assert_frame_equal(df, snapshot)
        assert out["m"].tolist()[0] == 1.5 and np.isnan(out["m"].iloc[1]) and out["m"].iloc[2] == 3.0
        assert out["m__no_convertible"].tolist() == [0, 1, 0] and out["m__no_convertible"].dtype == np.int8
        assert rows[0]["n_no_convertibles"] == 1 and rows[0]["n_convertidos"] == 2

    def test_sin_indicador_si_nada_falla_o_si_se_apaga(self):
        out, _ = convert_columns(pd.DataFrame({"m": ["1", "2"]}), {"m": {}})
        assert list(out.columns) == ["m"]
        out2, _ = convert_columns(pd.DataFrame({"m": ["1", "x"]}), {"m": {"marcar_no_convertibles": False}})
        assert list(out2.columns) == ["m"]

    def test_columna_ya_numerica_no_cambia(self):
        df = pd.DataFrame({"m": [1.5, 2.5]})
        out, rows = convert_columns(df, {"m": {}})
        pd.testing.assert_frame_equal(out, df)
        assert "ya era numérica" in rows[0]["nota"]

    def test_no_pisa_una_columna_existente(self):
        df = pd.DataFrame({"m": ["1", "x"], "m__no_convertible": [9, 9]})
        with pytest.raises(NumericConfigError, match="m__no_convertible"):
            convert_columns(df, {"m": {}})


# ---------------------------------------------------------------- infinitos
class TestInfinitos:
    def test_a_nulo_convierte_mas_y_menos_infinito(self):
        df = pd.DataFrame({"x": [1.0, np.inf, -np.inf, np.inf, 5.0]})
        snapshot = df.copy(deep=True)
        out, rows = handle_infinities(df, ["x"], "a_nulo")
        pd.testing.assert_frame_equal(df, snapshot)
        assert out["x"].isna().tolist() == [False, True, True, True, False]
        assert rows == [{"columna": "x", "n_mas_infinito": 2, "n_menos_infinito": 1, "accion": "a_nulo"}]

    def test_conservar_solo_cuenta(self):
        df = pd.DataFrame({"x": [1.0, np.inf]})
        out, rows = handle_infinities(df, ["x"], "conservar")
        assert np.isinf(out["x"].iloc[1]) and rows[0]["n_mas_infinito"] == 1

    def test_columna_sin_infinitos_no_genera_fila(self):
        _, rows = handle_infinities(pd.DataFrame({"x": [1.0, 2.0]}), ["x"], "a_nulo")
        assert rows == []


# ---------------------------------------------------------------- imputación
def _imp(df, col, **spec):
    return impute_series(df, col, spec)


class TestImputacion:
    DF = pd.DataFrame({"x": [1.0, 2.0, 2.0, 10.0, np.nan, np.nan]})

    def test_media_mediana_moda_calculadas_aparte(self):
        valid = [1.0, 2.0, 2.0, 10.0]
        mean, median = sum(valid) / 4, float(np.median(valid))
        for strategy, expected in (("media", mean), ("mediana", median), ("moda", 2.0)):
            out, info = _imp(self.DF, "x", estrategia=strategy)
            assert out.iloc[4] == out.iloc[5] == pytest.approx(expected)
            assert info["n_imputados"] == 2 and info["n_nulos_antes"] == 2 and info["n_sin_imputar"] == 0

    def test_los_valores_originales_no_cambian(self):
        out, _ = _imp(self.DF, "x", estrategia="media")
        assert out.iloc[:4].tolist() == [1.0, 2.0, 2.0, 10.0]

    def test_moda_con_empate_gana_el_menor(self):
        df = pd.DataFrame({"x": [5.0, 5.0, 3.0, 3.0, 9.0, np.nan]})
        out, _ = _imp(df, "x", estrategia="moda")
        assert out.iloc[5] == 3.0

    def test_constante(self):
        out, info = _imp(self.DF, "x", estrategia="constante", valor=-1)
        assert out.iloc[4:].tolist() == [-1.0, -1.0] and "-1" in info["parametro"]

    def test_sin_nulos_no_hace_nada(self):
        out, info = _imp(pd.DataFrame({"x": [1.0, 2.0]}), "x", estrategia="media")
        assert out.tolist() == [1.0, 2.0] and info["n_imputados"] == 0

    def test_columna_entera_sin_nulos_se_queda_igual(self):
        out, _ = _imp(pd.DataFrame({"x": [1, 2, 3]}), "x", estrategia="media")
        assert out.tolist() == [1.0, 2.0, 3.0]

    def test_columna_sin_valores_validos_es_error(self):
        with pytest.raises(NumericConfigError, match="ningún valor válido"):
            _imp(pd.DataFrame({"x": [np.nan, np.nan]}), "x", estrategia="media")

    def test_con_infinitos_es_error_claro(self):
        with pytest.raises(NumericConfigError, match="limpieza.infinitos"):
            _imp(pd.DataFrame({"x": [1.0, np.inf, np.nan]}), "x", estrategia="media")

    def test_por_grupo_mediana_con_respaldo_global(self):
        df = pd.DataFrame({
            "g": ["A", "A", "A", "A", "B", "B", "B", None, "C"],
            "x": [1.0, 2.0, 3.0, np.nan, 10.0, 20.0, np.nan, np.nan, np.nan],
        })
        out, info = _imp(df, "x", estrategia="por_grupo", agrupar_por=["g"], estadistico="mediana", respaldo="global")
        global_median = float(np.median([1, 2, 3, 10, 20]))  # 3.0
        assert out.iloc[3] == 2.0          # mediana de A
        assert out.iloc[6] == 15.0         # mediana de B
        assert out.iloc[7] == global_median  # sin grupo -> global
        assert out.iloc[8] == global_median  # grupo C sin ningún valor -> global
        assert info["n_imputados"] == 4 and info["n_sin_imputar"] == 0

    def test_por_grupo_sin_respaldo_deja_nulos(self):
        df = pd.DataFrame({"g": ["A", "A", "C"], "x": [1.0, np.nan, np.nan]})
        out, info = _imp(df, "x", estrategia="por_grupo", agrupar_por=["g"], respaldo="ninguno")
        assert out.iloc[1] == 1.0 and np.isnan(out.iloc[2])
        assert info["n_sin_imputar"] == 1

    def test_por_grupo_media_y_dos_columnas_de_grupo(self):
        df = pd.DataFrame({"a": ["x", "x", "x", "y"], "b": [1, 1, 2, 1], "v": [2.0, 4.0, np.nan, np.nan]})
        out, _ = _imp(df, "v", estrategia="por_grupo", agrupar_por=["a", "b"], estadistico="media", respaldo="global")
        assert out.iloc[:2].tolist() == [2.0, 4.0]
        global_mean = float(np.mean([2.0, 4.0]))  # (x,2) y (y,1) no tienen datos propios -> respaldo global
        assert out.iloc[2] == pytest.approx(global_mean) and out.iloc[3] == pytest.approx(global_mean)

    def test_por_grupo_columna_de_grupo_inexistente(self):
        with pytest.raises(NumericConfigError, match="no existe"):
            _imp(pd.DataFrame({"x": [1.0, np.nan]}), "x", estrategia="por_grupo", agrupar_por=["nope"])

    def test_knn_vecinos_a_mano(self):
        # x = [1, 2, 4, 7, 11, 16]; y falta en x = 7. Los 2 vecinos más cercanos (en x) son 4 (dist 3) y 11 (dist 4).
        df = pd.DataFrame({"x": [1.0, 2.0, 4.0, 7.0, 11.0, 16.0], "y": [10.0, 20.0, 40.0, np.nan, 110.0, 160.0]})
        out, _ = _imp(df, "y", estrategia="knn", columnas_auxiliares=["x"], n_vecinos=2, pesos="uniforme")
        assert out.iloc[3] == pytest.approx((40 + 110) / 2)
        out_w, _ = _imp(df, "y", estrategia="knn", columnas_auxiliares=["x"], n_vecinos=2, pesos="distancia")
        assert out_w.iloc[3] == pytest.approx((40 / 3 + 110 / 4) / (1 / 3 + 1 / 4))  # = 70
        assert out.iloc[[0, 1, 2, 4, 5]].tolist() == [10.0, 20.0, 40.0, 110.0, 160.0]

    def test_knn_no_depende_de_la_escala_de_las_auxiliares(self):
        base = pd.DataFrame({"x": [1.0, 2.0, 4.0, 7.0, 11.0, 16.0], "z": [5.0, 1.0, 3.0, 2.0, 6.0, 4.0],
                             "y": [10.0, 20.0, 40.0, np.nan, 110.0, 160.0]})
        scaled = base.assign(x=base["x"] * 1000)
        a, _ = _imp(base, "y", estrategia="knn", columnas_auxiliares=["x", "z"], n_vecinos=2)
        b, _ = _imp(scaled, "y", estrategia="knn", columnas_auxiliares=["x", "z"], n_vecinos=2)
        assert a.iloc[3] == pytest.approx(b.iloc[3])

    def test_knn_errores_claros(self):
        df = pd.DataFrame({"x": [1.0, 2.0], "t": ["a", "b"], "y": [1.0, np.nan]})
        with pytest.raises(NumericConfigError, match="no existe"):
            _imp(df, "y", estrategia="knn", columnas_auxiliares=["nope"])
        with pytest.raises(NumericConfigError, match="no es numérica"):
            _imp(df, "y", estrategia="knn", columnas_auxiliares=["t"])

    def test_impute_columns_indicador_solo_si_hubo_nulos_y_orden_independiente(self):
        df = pd.DataFrame({"a": [1.0, np.nan, 3.0], "b": [np.nan, 5.0, 7.0], "c": [1.0, 2.0, 3.0]})
        plan = {"a": {"estrategia": "media"}, "b": {"estrategia": "mediana"}, "c": {"estrategia": "media"}}
        out, rows = impute_columns(df, plan, add_flags=True)
        assert out["a__era_nulo"].tolist() == [0, 1, 0] and out["b__era_nulo"].tolist() == [1, 0, 0]
        assert "c__era_nulo" not in out.columns  # c no tenía nulos
        assert out["a"].tolist() == [1.0, 2.0, 3.0] and out["b"].tolist() == [6.0, 5.0, 7.0]
        rev, _ = impute_columns(df, dict(reversed(list(plan.items()))), add_flags=True)
        pd.testing.assert_frame_equal(out[["a", "b", "c"]], rev[["a", "b", "c"]])
        assert [r["indicador"] for r in rows] == ["a__era_nulo", "b__era_nulo", ""]

    def test_cada_columna_se_imputa_con_los_datos_de_entrada_no_con_el_resultado_de_otra(self):
        # b usa a como auxiliar y a también tiene nulos: el resultado no puede depender del orden del YAML.
        df = pd.DataFrame({"a": [1.0, 2.0, np.nan, 4.0, 5.0, 6.0], "b": [10.0, np.nan, np.nan, 40.0, 50.0, 60.0]})
        plan = {"a": {"estrategia": "media"}, "b": {"estrategia": "knn", "columnas_auxiliares": ["a"], "n_vecinos": 2}}
        one, _ = impute_columns(df, plan, add_flags=False)
        two, _ = impute_columns(df, dict(reversed(list(plan.items()))), add_flags=False)
        pd.testing.assert_frame_equal(one[["a", "b"]], two[["a", "b"]])
        # y a se imputó con la media de los valores ORIGINALES válidos
        assert one["a"].iloc[2] == pytest.approx(np.mean([1, 2, 4, 5, 6]))

    def test_indicador_se_puede_apagar_global_o_por_columna(self):
        df = pd.DataFrame({"a": [1.0, np.nan], "b": [np.nan, 2.0]})
        out, _ = impute_columns(df, {"a": {"estrategia": "media"}, "b": {"estrategia": "media"}}, add_flags=False)
        assert list(out.columns) == ["a", "b"]
        out2, _ = impute_columns(df, {"a": {"estrategia": "media", "agregar_indicador": True},
                                      "b": {"estrategia": "media"}}, add_flags=False)
        assert list(out2.columns) == ["a", "b", "a__era_nulo"]

    def test_no_pisa_columna_existente(self):
        df = pd.DataFrame({"a": [1.0, np.nan], "a__era_nulo": [7, 7]})
        with pytest.raises(NumericConfigError, match="a__era_nulo"):
            impute_columns(df, {"a": {"estrategia": "media"}}, add_flags=True)


# ---------------------------------------------------------------- atípicos
BASE = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]


class TestDeteccionAtipicos:
    def test_iqr_limites_calculados_con_numpy(self):
        data = BASE + [100.0, -50.0]
        q1, q3 = np.percentile(data, [25, 75])
        lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        det = detect_outliers(pd.Series(data), "x", {"metodo": "iqr"})
        assert det.lower == pytest.approx(lo) and det.upper == pytest.approx(hi)
        assert det.mask.tolist() == [(v < lo or v > hi) for v in data]
        assert det.mask.sum() == 2

    def test_iqr_con_factor_mayor_detecta_menos(self):
        data = pd.Series(BASE + [30.0])
        assert detect_outliers(data, "x", {"metodo": "iqr", "factor": 1.5}).mask.sum() == 1
        assert detect_outliers(data, "x", {"metodo": "iqr", "factor": 3.0}).mask.sum() == 0

    def test_iqr_cero_se_omite_con_motivo(self):
        det = detect_outliers(pd.Series([5.0] * 30 + [99.0]), "x", {"metodo": "iqr"})
        assert det.mask.sum() == 0 and "IQR" in det.skipped_reason

    def test_zscore_con_numpy(self):
        rng = np.random.default_rng(1)
        data = np.append(rng.normal(50, 5, 40), 120.0)
        mean, std = data.mean(), data.std(ddof=1)
        expected = np.abs(data - mean) > 3 * std
        det = detect_outliers(pd.Series(data), "x", {"metodo": "zscore", "umbral": 3.0})
        assert det.mask.tolist() == expected.tolist() and det.mask.sum() >= 1
        assert det.lower == pytest.approx(mean - 3 * std)

    def test_zscore_desviacion_cero_se_omite(self):
        det = detect_outliers(pd.Series([4.0, 4.0, 4.0]), "x", {"metodo": "zscore"})
        assert det.skipped_reason and not det.mask.any()

    def test_regla_de_negocio_solo_minimo_solo_maximo_y_estricta(self):
        s = pd.Series([-1.0, 0.0, 5.0, 100.0, 101.0])
        both = detect_outliers(s, "x", {"metodo": "regla_negocio", "minimo": 0, "maximo": 100})
        assert both.mask.tolist() == [True, False, False, False, True]  # los límites NO son atípicos
        only_min = detect_outliers(s, "x", {"metodo": "regla_negocio", "minimo": 0})
        assert only_min.mask.tolist() == [True, False, False, False, False] and only_min.upper is None
        only_max = detect_outliers(s, "x", {"metodo": "regla_negocio", "maximo": 100})
        assert only_max.mask.tolist() == [False, False, False, False, True]

    def test_winsor_percentiles(self):
        data = list(range(1, 101))
        lo, hi = np.percentile(data, [5, 95])
        det = detect_outliers(pd.Series(data, dtype=float), "x", {"metodo": "winsor", "percentil_inferior": 0.05, "percentil_superior": 0.95})
        assert det.lower == pytest.approx(lo) and det.upper == pytest.approx(hi)
        assert det.mask.sum() == sum(1 for v in data if v < lo or v > hi)

    def test_nulos_e_infinitos_nunca_son_atipicos_ni_distorsionan_limites(self):
        clean = pd.Series(BASE + [100.0])
        dirty = pd.Series(BASE + [100.0, np.nan, np.inf, -np.inf])
        a = detect_outliers(clean, "x", {"metodo": "iqr"})
        b = detect_outliers(dirty, "x", {"metodo": "iqr"})
        assert (a.lower, a.upper) == (b.lower, b.upper)
        assert b.mask.iloc[-3:].tolist() == [False, False, False]

    def test_serie_vacia(self):
        det = detect_outliers(pd.Series([np.nan, np.nan]), "x", {"metodo": "iqr"})
        assert det.skipped_reason and not det.mask.any()


def _apply(df, plan, *, flags=True, authorized=False):
    return apply_outliers(df, plan, add_flags=flags, authorized_delete=authorized)


class TestAccionesAtipicos:
    DF = pd.DataFrame({"x": BASE + [100.0, -50.0], "y": range(13)})
    IQR = {"metodo": "iqr"}

    def _limits(self):
        q1, q3 = np.percentile(self.DF["x"], [25, 75])
        return q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)

    def test_conservar_no_cambia_nada_pero_reporta(self):
        out, summary, detail, deleted, _ = _apply(self.DF, {"x": {**self.IQR, "accion": "conservar"}})
        pd.testing.assert_frame_equal(out, self.DF)
        assert summary[0]["n_atipicos"] == 2 and summary[0]["n_tratados"] == 0
        assert sorted(detail["valor"]) == [-50.0, 100.0] and deleted.empty

    def test_marcar_agrega_indicador_y_no_toca_valores(self):
        out, summary, *_ = _apply(self.DF, {"x": {**self.IQR, "accion": "marcar"}})
        assert out["x"].tolist() == self.DF["x"].tolist()
        assert out["x__atipico"].tolist() == [0] * 11 + [1, 1] and summary[0]["n_tratados"] == 2

    def test_limitar_recorta_a_los_limites(self):
        lo, hi = self._limits()
        out, *_ = _apply(self.DF, {"x": {**self.IQR, "accion": "limitar"}})
        assert out["x"].tolist() == np.clip(self.DF["x"], lo, hi).tolist()
        assert out["x__atipico"].sum() == 2  # indicador por defecto

    def test_marcar_siempre_deja_indicador_aunque_se_apaguen_los_indicadores(self):
        out, *_ = _apply(self.DF, {"x": {**self.IQR, "accion": "marcar"}}, flags=False)
        assert out["x__atipico"].sum() == 2

    def test_limitar_sin_indicador(self):
        out, *_ = _apply(self.DF, {"x": {**self.IQR, "accion": "limitar"}}, flags=False)
        assert "x__atipico" not in out.columns

    def test_a_nulo(self):
        out, *_ = _apply(self.DF, {"x": {**self.IQR, "accion": "a_nulo"}})
        assert out["x"].isna().tolist() == [False] * 11 + [True, True]


    def test_eliminar_borra_filas_y_las_lista_sin_valores(self):
        out, summary, _, deleted, warns = _apply(self.DF, {"x": {**self.IQR, "accion": "eliminar"}}, authorized=True)
        assert len(out) == 11 and out["x"].tolist() == BASE
        assert deleted["fila_original"].tolist() == [12, 13]  # fila 1 = primera fila de datos
        assert list(deleted.columns) == ["fila_original", "motivo"]
        assert summary[0]["n_tratados"] == 2 and any("eliminaron" in w for w in warns)

    def test_eliminar_sin_autorizacion_no_ocurre(self):
        with pytest.raises(ValueError):
            _apply(self.DF, {"x": {**self.IQR, "accion": "eliminar"}}, authorized=False)

    def test_eliminar_en_dos_columnas_cuenta_cada_fila_una_vez(self):
        df = pd.DataFrame({"a": BASE + [100.0, 12.0], "b": BASE + [12.0, 100.0]})
        out, _, _, deleted, _ = _apply(df, {"a": {**self.IQR, "accion": "eliminar"}, "b": {**self.IQR, "accion": "eliminar"}}, authorized=True)
        assert len(out) == 11 and deleted["fila_original"].tolist() == [12, 13]

    def test_el_orden_de_las_columnas_no_cambia_el_resultado(self):
        df = pd.DataFrame({"a": BASE + [100.0, 12.0], "b": BASE + [12.0, 100.0]})
        plan = {"a": {**self.IQR, "accion": "limitar"}, "b": {**self.IQR, "accion": "a_nulo"}}
        x, *_ = _apply(df, plan)
        y, *_ = _apply(df, dict(reversed(list(plan.items()))))
        pd.testing.assert_frame_equal(x[sorted(x.columns)], y[sorted(y.columns)])

    def test_metodo_omitido_genera_aviso_y_no_cambia_nada(self):
        df = pd.DataFrame({"x": [5.0] * 30 + [99.0]})
        out, summary, _, _, warns = _apply(df, {"x": {**self.IQR, "accion": "limitar"}})
        pd.testing.assert_frame_equal(out, df)
        assert "OMITIDA" in summary[0]["nota"] and warns

    def test_no_modifica_la_entrada(self):
        snapshot = self.DF.copy(deep=True)
        _apply(self.DF, {"x": {**self.IQR, "accion": "limitar"}})
        pd.testing.assert_frame_equal(self.DF, snapshot)

    def test_winsor_limitar(self):
        df = pd.DataFrame({"x": np.arange(1.0, 101.0)})
        lo, hi = np.percentile(df["x"], [5, 95])
        out, *_ = _apply(df, {"x": {"metodo": "winsor", "accion": "limitar", "percentil_inferior": 0.05, "percentil_superior": 0.95}})
        assert out["x"].tolist() == np.clip(df["x"], lo, hi).tolist()

    def test_regla_de_negocio_limitar_a_los_topes(self):
        df = pd.DataFrame({"p": [-5.0, 20.0, 135.5]})
        out, *_ = _apply(df, {"p": {"metodo": "regla_negocio", "minimo": 0, "maximo": 100, "accion": "limitar"}}, flags=False)
        assert out["p"].tolist() == [0.0, 20.0, 100.0]


# ---------------------------------------------------------------- columnas y roles
class TestEligibilidad:
    DF = pd.DataFrame({"n": [1.0, 2.0], "t": ["1", "2"], "c": [1, 2], "txt": ["a", "b"]})
    ROLES = {"n": R.NUMERIC, "t": R.MANUAL_REVIEW, "c": R.CATEGORICAL, "txt": R.MANUAL_REVIEW}

    def test_columna_numerica_ok(self):
        require_columns(self.DF, self.ROLES, ["n"], "bloque")

    def test_no_existe_con_sugerencia(self):
        with pytest.raises(NumericConfigError, match="¿Quisiste decir 'n'"):
            require_columns(self.DF, self.ROLES, ["nn"], "bloque")

    def test_categorica_no_se_trata_como_numero(self):
        with pytest.raises(NumericConfigError, match="'categorica'"):
            require_columns(self.DF, self.ROLES, ["c"], "bloque")

    def test_revision_manual_pide_decidir(self):
        with pytest.raises(NumericConfigError, match="variables.numericas"):
            require_columns(self.DF, self.ROLES, ["t"], "bloque")

    def test_texto_solo_pasa_para_conversion_o_si_se_va_a_convertir(self):
        require_columns(self.DF, self.ROLES, ["t"], "conv", allow_text=True)
        require_columns(self.DF.assign(n=["1", "2"]), self.ROLES, ["n"], "otro", will_be_numeric=frozenset({"n"}))
        with pytest.raises(NumericConfigError, match="conversion_numerica"):
            require_columns(self.DF.assign(n=["1", "2"]), self.ROLES, ["n"], "otro")

    def test_varios_problemas_juntos(self):
        with pytest.raises(NumericConfigError) as exc:
            require_columns(self.DF, self.ROLES, ["zz", "c"], "bloque")
        assert "zz" in str(exc.value) and "'c'" in str(exc.value)

    def test_nombre_nuevo_no_pisa(self):
        assert new_column_name(self.DF, "n", "log1p") == "n__log1p"
        with pytest.raises(NumericConfigError):
            new_column_name(self.DF.assign(n__log1p=1), "n", "log1p")


# ---------------------------------------------------------------- sugerencias
class TestSugerencias:
    @staticmethod
    def _row(**kw):
        base = {"columna": "x", "n_validos": 100, "n_nulos": 0, "n_infinitos": 0, "n_texto_no_numerico": 0,
                "asimetria": 0.0, "minimo": 1.0, "n_atipicos_iqr": 0, "pct_atipicos_iqr": 0.0}
        base.update(kw)
        return pd.DataFrame([base])

    @staticmethod
    def _tn(pct=0.0):
        return pd.DataFrame({"columna": ["x"], "pct_nulos": [pct]})

    def test_columna_sana_no_genera_sugerencias(self):
        assert numeric_suggestions(self._row(), self._tn()).empty

    def test_nulos_simetrica_media_y_asimetrica_mediana(self):
        a = numeric_suggestions(self._row(n_nulos=5), self._tn(5.0))
        assert "media" in a["sugerencia"].iloc[0] and (a["bloque_yaml"] == "limpieza.nulos_numericos").all()
        b = numeric_suggestions(self._row(n_nulos=5, asimetria=2.5), self._tn(5.0))
        assert any("mediana" in t for t in b["sugerencia"])
        c = numeric_suggestions(self._row(n_nulos=5, n_atipicos_iqr=3, pct_atipicos_iqr=3.0), self._tn(5.0))
        assert any("mediana" in t for t in c["sugerencia"])

    def test_muchos_nulos_pide_revisar_antes_de_imputar(self):
        t = numeric_suggestions(self._row(n_nulos=40), self._tn(40.0))
        assert "Revisar por qué faltan" in t["sugerencia"].iloc[0] and len(t) == 1

    def test_infinitos_texto_y_atipicos(self):
        t = numeric_suggestions(self._row(n_infinitos=2, n_texto_no_numerico=3, n_atipicos_iqr=4, pct_atipicos_iqr=4.0), self._tn())
        blocks = set(t["bloque_yaml"])
        assert {"limpieza.infinitos", "limpieza.conversion_numerica", "limpieza.outliers", "plantilla de modelos"} <= blocks

    def test_log_solo_si_asimetrica_y_sin_negativos(self):
        con = " ".join(numeric_suggestions(self._row(asimetria=3.0, minimo=0.0), self._tn())["sugerencia"])
        sin = " ".join(numeric_suggestions(self._row(asimetria=3.0, minimo=-2.0), self._tn())["sugerencia"])
        assert "log1p" in con and "log1p" not in sin

    def test_pocos_datos(self):
        t = numeric_suggestions(self._row(n_validos=10), self._tn())
        assert "pocos datos" in t["sugerencia"].iloc[0].lower()
