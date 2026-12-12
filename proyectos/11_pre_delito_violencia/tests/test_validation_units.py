"""Pruebas unitarias del motor de validación (Fase 7): cada tipo de regla con datos pequeños y resultados calculados a mano."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from preproc.validation.outcomes import (ERROR, REVIEW, WARNING, Evaluation, Finding, findings_table, review_labels)
from preproc.validation.rules import evaluate

nan = np.nan


def _ev(df, spec, mode="final", **kw):
    ev, rules = evaluate(df, spec, "limpio", mode=mode, **kw)
    return ev


def _one(ev: Evaluation) -> Finding:
    assert len(ev.findings) == 1, ev.findings
    return ev.findings[0]


class TestRangos:
    DF = pd.DataFrame({"a": [1.0, 2.0, 3.0, nan, 500.0, -4.0]})

    def test_filas_fuera_de_rango_y_el_vacio_no_falla(self):
        f = _one(_ev(self.DF, {"rangos": {"a": {"minimo": 0, "maximo": 100, "severidad": REVIEW}}}))
        assert f.rows == [4, 5] and f.n_failed == 2 and f.severity == REVIEW and f.kind == "rango" and f.evaluated

    def test_solo_minimo_o_solo_maximo(self):
        assert _one(_ev(self.DF, {"rangos": {"a": {"minimo": 0}}})).rows == [5]
        assert _one(_ev(self.DF, {"rangos": {"a": {"maximo": 100}}})).rows == [4]

    def test_los_limites_son_inclusivos(self):
        assert not _ev(self.DF, {"rangos": {"a": {"minimo": -4, "maximo": 500}}}).findings

    def test_severidad_por_defecto_es_review(self):
        assert _one(_ev(self.DF, {"rangos": {"a": {"maximo": 10}}})).severity == REVIEW

    def test_fechas(self):
        df = pd.DataFrame({"f": pd.to_datetime(["2025-01-01", "2024-12-31", None, "2026-01-01"])})
        f = _one(_ev(df, {"rangos": {"f": {"minimo": "2025-01-01", "maximo": "2025-12-31"}}}))
        assert f.rows == [1, 3]

    def test_fechas_los_dos_limites_son_inclusivos(self):
        df = pd.DataFrame({"f": pd.to_datetime(["2025-01-01", "2025-12-31", "2026-01-01", "2024-12-31"])})
        f = _one(_ev(df, {"rangos": {"f": {"minimo": "2025-01-01", "maximo": "2025-12-31"}}}))
        assert f.rows == [2, 3]

    def test_fechas_con_zona_horaria_se_comparan_por_la_hora_del_reloj(self):
        s = pd.to_datetime(pd.Series(["2025-01-01 00:30", "2024-12-31 23:30"])).dt.tz_localize("America/La_Paz")
        f = _one(_ev(pd.DataFrame({"f": s}), {"rangos": {"f": {"minimo": "2025-01-01"}}}))
        assert f.rows == [1]

    def test_columna_ausente_no_se_puede_evaluar_y_review_baja_a_warning(self):
        f = _one(_ev(self.DF, {"rangos": {"zzz": {"minimo": 0, "severidad": REVIEW}}}))
        assert not f.evaluated and f.severity == WARNING and "no existe" in f.detail

    def test_error_se_mantiene_si_no_se_puede_evaluar(self):
        f = _one(_ev(self.DF, {"rangos": {"zzz": {"minimo": 0, "severidad": ERROR}}}))
        assert not f.evaluated and f.severity == ERROR

    def test_columna_categorica_no_se_puede_evaluar(self):
        f = _one(_ev(pd.DataFrame({"c": ["a", "b"]}), {"rangos": {"c": {"minimo": 0}}}))
        assert not f.evaluated and "valores_aceptados" in f.detail

    def test_limites_incompatibles_con_el_tipo(self):
        f = _one(_ev(self.DF, {"rangos": {"a": {"minimo": "2025-01-01"}}}))
        assert not f.evaluated and "numérica" in f.detail
        df = pd.DataFrame({"f": pd.to_datetime(["2025-01-01"])})
        g = _one(_ev(df, {"rangos": {"f": {"minimo": 5}}}))
        assert not g.evaluated and "fecha" in g.detail


class TestNulos:
    DF = pd.DataFrame({"a": [1.0, nan, 3.0, 4.0, 5.0], "b": ["x"] * 5, "c": [None, None, None, "z", "z"]})

    def test_supera_el_limite(self):
        f = _one(_ev(self.DF, {"max_proporcion_nulos": {"por_columna": {"a": 0.1}}}))
        assert f.n_failed == 1 and f.severity == WARNING and "1 vacío(s) de 5" in f.detail and "20.0 %" in f.detail

    def test_el_limite_exacto_cumple(self):
        assert not _ev(self.DF, {"max_proporcion_nulos": {"por_columna": {"a": 0.2}}}).findings

    def test_por_defecto_se_aplica_a_todas_y_por_columna_manda(self):
        ev = _ev(self.DF, {"max_proporcion_nulos": {"por_defecto": 0.5, "por_columna": {"c": 0.7}}})
        assert ev.n_rules == 3 and not ev.findings
        ev = _ev(self.DF, {"max_proporcion_nulos": {"por_defecto": 0.5}})
        assert [f.column for f in ev.findings] == ["c"] and ev.findings[0].n_failed == 3

    def test_exclude_saca_columnas_de_la_regla_para_todas(self):
        ev = _ev(self.DF, {"max_proporcion_nulos": {"por_defecto": 0.1}}, exclude=frozenset({"a", "c"}))
        assert ev.n_rules == 1 and not ev.findings

    def test_exclude_no_afecta_a_una_columna_pedida_por_nombre(self):
        ev = _ev(self.DF, {"max_proporcion_nulos": {"por_columna": {"a": 0.1}}}, exclude=frozenset({"a"}))
        assert len(ev.findings) == 1

    def test_severidad_error(self):
        f = _one(_ev(self.DF, {"max_proporcion_nulos": {"por_columna": {"c": 0.1}, "severidad": ERROR}}))
        assert f.severity == ERROR

    def test_dataset_vacio_cumple(self):
        assert not _ev(self.DF.iloc[0:0], {"max_proporcion_nulos": {"por_columna": {"a": 0.0}}}).findings


class TestValoresAceptados:
    def test_filas_con_valores_no_aceptados(self):
        df = pd.DataFrame({"e": ["ok", "no", None, "ok", "raro"]})
        f = _one(_ev(df, {"valores_aceptados": {"e": {"valores": ["ok", "no"]}}}))
        assert f.rows == [4] and f.severity == WARNING

    def test_numeros(self):
        df = pd.DataFrame({"n": [1, 2, 3, 9]})
        assert _one(_ev(df, {"valores_aceptados": {"n": {"valores": [1, 2, 3], "severidad": REVIEW}}})).rows == [3]


class TestUnicos:
    def test_marca_todas_las_filas_repetidas(self):
        df = pd.DataFrame({"id": [1, 2, 2, 3, 3, 4]})
        f = _one(_ev(df, {"identificadores_unicos": {"columnas": ["id"]}}))
        assert f.rows == [1, 2, 3, 4] and f.severity == ERROR and f.kind == "unico"

    def test_los_vacios_no_cuentan_como_repetidos(self):
        df = pd.DataFrame({"id": [1.0, nan, nan, 2.0]})
        assert not _ev(df, {"identificadores_unicos": {"columnas": ["id"]}}).findings

    def test_con_review_se_listan_las_filas(self):
        df = pd.DataFrame({"id": [7, 7]})
        f = _one(_ev(df, {"identificadores_unicos": {"columnas": ["id"], "severidad": REVIEW}}))
        assert f.severity == REVIEW and f.rows == [0, 1]


class TestTipos:
    DF = pd.DataFrame({"n": [1.0, 2.0], "c": ["a", "b"], "f": pd.to_datetime(["2025-01-01", "2025-01-02"]), "b": [True, False]})

    @pytest.mark.parametrize("col,tipo", [("n", "numerica"), ("c", "categorica"), ("f", "temporal"), ("b", "categorica")])
    def test_cumple(self, col, tipo):
        assert not _ev(self.DF, {"tipos_esperados": {"por_columna": {col: tipo}}}).findings

    def test_no_cumple_afecta_a_todas_las_filas(self):
        f = _one(_ev(self.DF, {"tipos_esperados": {"por_columna": {"c": "numerica"}}}))
        assert f.n_failed == 2 and "categórica" in f.detail and f.severity == ERROR

    def test_un_booleano_no_es_numerico(self):
        assert len(_ev(self.DF, {"tipos_esperados": {"por_columna": {"b": "numerica"}}}).findings) == 1


class TestInfinitos:
    DF = pd.DataFrame({"a": [1.0, np.inf, -np.inf, nan], "b": [1.0, 2.0, 3.0, 4.0], "c": ["x"] * 4})

    def test_detecta_filas_con_infinito(self):
        ev = _ev(self.DF, {"sin_infinitos": {"activar": True}})
        assert ev.n_rules == 2                                       # a y b (la categórica no entra)
        assert _one(ev).rows == [1, 2] and ev.findings[0].column == "a"

    def test_apagado_no_evalua(self):
        assert _ev(self.DF, {"sin_infinitos": {"activar": False}}).n_rules == 0

    def test_columna_pedida_categorica_no_se_puede_evaluar(self):
        f = _one(_ev(self.DF, {"sin_infinitos": {"activar": True, "columnas": ["c"]}}))
        assert not f.evaluated

    def test_exclude_saca_derivadas(self):
        assert _ev(self.DF, {"sin_infinitos": {"activar": True}}, exclude=frozenset({"a"})).n_rules == 1


class TestComparaciones:
    def test_numericas(self):
        df = pd.DataFrame({"x": [1.0, 5.0, 3.0, nan], "y": [2.0, 4.0, 3.0, 1.0]})
        f = _one(_ev(df, {"comparaciones": [{"izquierda": "x", "operador": "<=", "derecha": "y"}]}))
        assert f.rows == [1] and f.severity == REVIEW and f.column == "x <= y" and set(f.cols) == {"x", "y"}

    @pytest.mark.parametrize("op,filas", [(">", [0, 2]), (">=", [0]), ("<", [1, 2]), ("==", [0, 1]), ("!=", [2])])
    def test_operadores(self, op, filas):
        df = pd.DataFrame({"x": [1, 2, 3], "y": [2, 2, 3]})
        # x=1,2,3 ; y=2,2,3 -> x>y: nadie; se prueba contra filas que NO cumplen
        got = _one(_ev(df.assign(x=[1, 5, 3]), {"comparaciones": [{"izquierda": "x", "operador": op, "derecha": "y"}]})).rows
        expected = {">": [0, 2], ">=": [0], "<": [1, 2], "==": [0, 1], "!=": [2]}[op]
        assert got == expected == filas

    def test_fechas_con_vacios(self):
        df = pd.DataFrame({"ini": pd.to_datetime(["2025-01-02", "2025-01-01", None]), "fin": pd.to_datetime(["2025-01-01", "2025-01-05", "2025-01-01"])})
        f = _one(_ev(df, {"comparaciones": [{"izquierda": "ini", "operador": "<=", "derecha": "fin"}]}))
        assert f.rows == [0]

    def test_fechas_con_y_sin_zona_se_comparan_por_la_hora_del_reloj(self):
        ini = pd.to_datetime(pd.Series(["2025-01-02 10:00", "2025-01-01 10:00"])).dt.tz_localize("America/La_Paz")
        fin = pd.to_datetime(pd.Series(["2025-01-02 10:00", "2025-01-01 09:00"]))          # sin zona
        f = _one(_ev(pd.DataFrame({"ini": ini, "fin": fin}), {"comparaciones": [{"izquierda": "ini", "operador": "<=", "derecha": "fin"}]}))
        assert f.rows == [1]

    def test_tipos_mezclados_no_se_pueden_comparar(self):
        df = pd.DataFrame({"x": [1.0], "f": pd.to_datetime(["2025-01-01"])})
        f = _one(_ev(df, {"comparaciones": [{"izquierda": "x", "operador": "<", "derecha": "f"}]}))
        assert not f.evaluated and f.severity == WARNING

    def test_columna_ausente(self):
        f = _one(_ev(pd.DataFrame({"x": [1]}), {"comparaciones": [{"izquierda": "x", "operador": "<", "derecha": "q", "severidad": ERROR}]}))
        assert not f.evaluated and f.severity == ERROR and "'q'" in f.detail

    def test_no_repite_filas_aunque_haya_varias_columnas(self):
        df = pd.DataFrame({"x": [9, 9], "y": [1, 1], "z": [0, 0]})
        f = _one(_ev(df, {"comparaciones": [{"izquierda": "x", "operador": "<", "derecha": "y"}]}))
        assert f.rows == [0, 1] and f.n_failed == 2


class TestFilasMinimas:
    def test_falla_y_cumple(self):
        df = pd.DataFrame({"a": [1, 2, 3]})
        f = _one(_ev(df, {"minimo_filas": {"valor": 10}}))
        assert f.severity == ERROR and f.n_failed == 3 and "3 fila(s)" in f.detail
        assert not _ev(df, {"minimo_filas": {"valor": 3}}).findings

    def test_en_modo_previa_y_final_se_evalua_en_ambos(self):
        df = pd.DataFrame({"a": [1]})
        assert _ev(df, {"minimo_filas": {"valor": 5}}, mode="previa").n_rules == 1
        assert _ev(df, {"minimo_filas": {"valor": 5}}, mode="final").n_rules == 1


class TestColumnasObligatorias:
    def test_previa(self):
        df = pd.DataFrame({"a": [1], "b": [2]})
        ev = _ev(df, {"columnas_obligatorias": {"columnas": ["a", "q"]}}, mode="previa")
        f = _one(ev)
        assert f.column == "q" and f.severity == ERROR and ev.n_rules == 2 and [p[2] for p in ev.passed] == ["a"]

    def test_no_se_evalua_en_modo_final(self):
        assert _ev(pd.DataFrame({"a": [1]}), {"columnas_obligatorias": {"columnas": ["q"]}}, mode="final").n_rules == 0

    def test_severidad_warning(self):
        f = _one(_ev(pd.DataFrame({"a": [1]}), {"columnas_obligatorias": {"columnas": ["q"], "severidad": WARNING}}, mode="previa"))
        assert f.severity == WARNING


class TestVariasReglas:
    def test_los_ids_son_consecutivos_y_cada_fallo_va_a_su_regla(self):
        df = pd.DataFrame({"a": [1.0, 99.0, nan], "e": ["x", "y", "z"]})
        spec = {"max_proporcion_nulos": {"por_columna": {"a": 0.1}}, "rangos": {"a": {"maximo": 50}},
                "valores_aceptados": {"e": {"valores": ["x", "y"]}}}
        ev = _ev(df, spec)
        assert ev.n_rules == 3 and [f.rule_id for f in ev.findings] == ["R001", "R002", "R003"]
        assert [(f.kind, f.rows) for f in ev.findings] == [("nulos", []), ("rango", [1]), ("valores_aceptados", [2])]
        assert ev.counts() == {ERROR: 0, WARNING: 2, REVIEW: 1}

    def test_sin_reglas_no_hay_nada(self):
        ev = _ev(pd.DataFrame({"a": [1]}), {})
        assert ev.n_rules == 0 and not ev.findings and not ev.passed

    def test_indice_no_numerico_conserva_las_etiquetas(self):
        df = pd.DataFrame({"a": [1.0, 99.0]}, index=["u", "v"])
        assert _one(_ev(df, {"rangos": {"a": {"maximo": 50}}})).rows == ["v"]

    def test_indice_con_saltos(self):
        df = pd.DataFrame({"a": [1.0, 99.0, 2.0]}, index=[10, 20, 30])
        assert _one(_ev(df, {"rangos": {"a": {"maximo": 50}}})).rows == [20]


class TestTablas:
    def _evaluation(self):
        df = pd.DataFrame({"a": [1.0, 99.0, nan], "e": ["x", "y", "z"]})
        spec = {"max_proporcion_nulos": {"por_columna": {"e": 0.5, "a": 0.1}}, "rangos": {"a": {"maximo": 50}, "q": {"maximo": 1}}}
        return _ev(df, spec)

    def test_findings_table_ordena_primero_lo_que_falla_y_no_tiene_valores(self):
        t = findings_table([self._evaluation()])
        assert list(t.columns) == ["dataset", "regla", "tipo", "columna", "severidad", "resultado", "filas_que_fallan", "descripcion", "detalle"]
        assert t["resultado"].tolist() == ["NO CUMPLE", "NO CUMPLE", "NO SE PUDO EVALUAR", "cumple"]
        assert t["severidad"].tolist()[-1] == "" and t["filas_que_fallan"].tolist()[-1] == 0
        assert "99" not in t.to_csv()                        # ningún valor del dato en la tabla

    def test_findings_table_vacia(self):
        assert findings_table([]).empty and findings_table([]).shape[1] == 9

    def test_review_labels(self):
        df = pd.DataFrame({"a": [1.0, 99.0, 98.0], "b": [5.0, 5.0, 5.0]})
        ev = _ev(df, {"rangos": {"a": {"maximo": 50}}, "comparaciones": [{"izquierda": "a", "operador": "<", "derecha": "b"}]})
        labels = review_labels(ev)
        assert sorted(labels) == [1, 2]
        assert [r for r, _ in labels[1]] == ["R001", "R002"] and labels[1][1][1] == ["a", "b"]

    def test_review_labels_ignora_error_y_warning(self):
        df = pd.DataFrame({"a": [1.0, 99.0]})
        assert review_labels(_ev(df, {"rangos": {"a": {"maximo": 50, "severidad": ERROR}}})) == {}
