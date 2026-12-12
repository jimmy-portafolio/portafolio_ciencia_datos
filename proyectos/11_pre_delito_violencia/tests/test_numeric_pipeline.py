"""Pruebas de extremo a extremo del módulo numérico (Fase 4): YAML -> pipeline -> archivos.

Los valores esperados se calculan aquí con numpy, de forma independiente.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from preproc.core.pipeline import run_pipeline

SECRET = 987654.321  # valor atípico "reconocible": no debe aparecer en logs ni en el registro de transformaciones

INGRESO = [10, 12, 11, 13, 12, 11, 14, 13, 12, SECRET, np.nan, 11, 12, 13, 10, 12, 11, 13, 12, 14]


def _df() -> pd.DataFrame:
    n = len(INGRESO)
    return pd.DataFrame({
        "id": range(1, n + 1),
        "ingreso": INGRESO,
        "edad": [30 + (i % 7) for i in range(n)],
        "depto": ["LP", "LP", "OR", "OR", "LP", "OR", "LP", "OR", "LP", "OR"] * 2,
    })


VARS = {"numericas": ["ingreso", "edad"], "categoricas": ["depto"], "temporales": [], "identificadoras": ["id"]}


def _run(make_project, overrides=None, df=None, vars_=None):
    base = {"variables": vars_ or VARS,
            "exportacion": {"generar": {"dataset_limpio": True}}}
    cfg, root = make_project(_merge(base, overrides or {}), df=df if df is not None else _df())
    result = run_pipeline(cfg, base_dir=root)
    return result


def _merge(a, b):
    from preproc.config.defaults import deep_merge
    return deep_merge(a, b)


def _csv(result, name):
    return pd.read_csv(result.run_dir / "datos" / f"{name}.csv", encoding="utf-8-sig")


def _summary(result):
    return json.loads((result.run_dir / "resumen_ejecucion.json").read_text(encoding="utf-8"))


def _clean(steps):
    return {"limpieza": {"activar": True, **steps}}


# ------------------------------------------------------------------ flujo completo con valores conocidos
class TestFlujoCompleto:
    PLAN = {
        **_clean({
            "outliers": {"activar": True, "por_columna": {"ingreso": {"metodo": "iqr", "accion": "marcar"}}},
            "nulos_numericos": {"activar": True, "por_columna": {"ingreso": {"estrategia": "mediana"}}},
        }),
    }

    @pytest.fixture
    def result(self, make_project):
        r = _run(make_project, self.PLAN)
        assert r.status == "OK", r.message
        return r

    def test_valores_limpios(self, result):
        clean = _csv(result, "dataset_limpio")
        valid = [v for v in INGRESO if not np.isnan(v)]
        median = float(np.median(valid))
        expected = [median if np.isnan(v) else v for v in INGRESO]
        assert clean["ingreso"].tolist() == pytest.approx(expected)
        assert clean["ingreso__era_nulo"].tolist() == [int(np.isnan(v)) for v in INGRESO]
        # El atípico se marca pero NO se cambia (detectar ≠ tratar).
        assert clean["ingreso__atipico"].tolist() == [1 if v == SECRET else 0 for v in INGRESO]
        assert clean.loc[9, "ingreso"] == pytest.approx(SECRET)


    def test_original_intacto_y_columnas_no_tocadas_iguales(self, result, make_project):
        raw = _csv(result, "dataset_sin_cambios")
        pd.testing.assert_frame_equal(raw, _df().astype(raw.dtypes.to_dict()), check_exact=False)
        assert raw["ingreso"].isna().sum() == 1 and "ingreso__era_nulo" not in raw.columns
        clean = _csv(result, "dataset_limpio")
        for col in ("id", "edad", "depto"):
            assert clean[col].tolist() == raw[col].tolist()


    def test_resumen_lista_columnas_nuevas_y_rol_derivada(self, result):
        s = _summary(result)
        assert set(s["columnas_nuevas"]) == {"ingreso__atipico", "ingreso__era_nulo"}
        assert s["tipos_de_columnas"]["derivada"] == 2
        assert s["columnas_finales"] == s["columnas_iniciales"] + 2 and s["filas_iniciales"] == s["filas_finales"]

    def test_registro_de_transformaciones(self, result):
        log = pd.read_csv(result.run_dir / "logs" / "registro_transformaciones.csv", encoding="utf-8-sig")
        num = log[log["module"].str.startswith("numeric.")]
        assert {"atipicos_marcar", "imputar_mediana"} <= set(num["operation"])
        imp = num[num["operation"] == "imputar_mediana"].iloc[0]
        assert imp["column"] == "ingreso" and imp["rows_affected"] == 1
        export_ops = set(log[log["module"] == "core.pipeline"]["operation"])
        assert {"exportar_dataset_sin_cambios", "exportar_dataset_limpio"} <= export_ops

    def test_ni_los_logs_ni_el_resumen_contienen_valores_de_filas(self, result):
        for path in [*result.run_dir.joinpath("logs").iterdir(), result.run_dir / "resumen_ejecucion.json"]:
            text = path.read_text(encoding="utf-8-sig")
            assert "987654" not in text, path.name

    def test_reportes_generados(self, result):
        rep = result.run_dir / "reportes"
        for name in ("informe_numerico.md", "numerico_atipicos_resumen.csv", "numerico_atipicos_detectados.csv",
                     "numerico_imputacion.csv", "numerico_antes_despues_limpieza.csv",
                     "diagnostico_inicial_sugerencias_numericas.csv"):
            assert (rep / name).exists(), name
        md = (rep / "informe_numerico.md").read_text(encoding="utf-8")
        assert "fuga de datos" in md and "ingreso" in md
        det = pd.read_csv(rep / "numerico_atipicos_detectados.csv", encoding="utf-8-sig")
        assert det["fila_original"].tolist() == [10] and det["valor"].iloc[0] == pytest.approx(SECRET)

    def test_el_diagnostico_inicial_incluye_sugerencias(self, result):
        md = (result.run_dir / "reportes" / "diagnostico_inicial.md").read_text(encoding="utf-8")
        assert "Sugerencias para la limpieza numérica" in md

    def test_es_determinista(self, make_project, tmp_path):
        r1 = _run(make_project, self.PLAN)
        r2 = run_pipeline(*_again(make_project, self.PLAN))
        assert (_csv(r1, "dataset_limpio").equals(_csv(r2, "dataset_limpio")))
        assert r1.run_dir != r2.run_dir


def _again(make_project, overrides):
    base = {"variables": VARS, "exportacion": {"generar": {"dataset_limpio": True}}}
    cfg, root = make_project(_merge(base, overrides), df=_df(), name="otra.yaml")
    return cfg, root


# ------------------------------------------------------------------ eliminar filas
class TestEliminar:
    def _plan(self, authorized=True):
        return _clean({"outliers": {"activar": True, "autorizar_eliminacion": authorized,
                                    "por_columna": {"ingreso": {"metodo": "iqr", "accion": "eliminar"}}}})

    def test_elimina_solo_si_esta_autorizado_y_lo_deja_escrito(self, make_project):
        r = _run(make_project, self._plan())
        assert r.status == "OK", r.message
        clean = _csv(r, "dataset_limpio")
        assert len(clean) == 19 and SECRET not in clean["ingreso"].tolist()
        assert len(_csv(r, "dataset_sin_cambios")) == 20  # el original conserva todas las filas
        deleted = pd.read_csv(r.run_dir / "reportes" / "filas_eliminadas.csv", encoding="utf-8-sig")
        assert list(deleted.columns) == ["fila_original", "motivo"] and deleted["fila_original"].tolist() == [10]
        s = _summary(r)
        assert (s["filas_iniciales"], s["filas_finales"]) == (20, 19)
        assert any("eliminaron 1 fila" in w for w in s["advertencias"])

    def test_sin_autorizacion_es_error_de_configuracion_y_no_crea_carpeta(self, make_project, tmp_path):
        r = _run(make_project, self._plan(authorized=False))
        assert (r.status, r.exit_code) == ("ERROR", 1) and r.run_dir is None
        assert "autorizar_eliminacion" in r.message
        assert not (tmp_path / "salidas").exists()


# ------------------------------------------------------------------ conversión + infinitos + grupos + KNN
class TestOtrosPasos:
    def test_conversion_con_formato_europeo_y_marcado_de_no_convertibles(self, make_project):
        df = _df().assign(monto=["1.234,5", "N/D", "10,25"] + ["7"] * 17)
        v = {**VARS, "revision_manual": ["monto"]}
        plan = _clean({"conversion_numerica": {"activar": True, "por_columna": {"monto": {"decimal": ",", "separador_miles": "."}}}})
        r = _run(make_project, plan, df=df, vars_=v)
        assert r.status == "OK", r.message
        clean = _csv(r, "dataset_limpio")
        assert clean["monto"].iloc[0] == 1234.5 and clean["monto"].iloc[2] == 10.25 and np.isnan(clean["monto"].iloc[1])
        assert clean["monto__no_convertible"].tolist()[:3] == [0, 1, 0] and clean["monto__no_convertible"].sum() == 1
        assert any("no son números" in w for w in _summary(r)["advertencias"])
        roles = _summary(r)["tipos_de_columnas"]
        assert "revision_manual" not in roles and roles["numerica"] == 3  # monto pasó a numérica tras convertirla
        assert _csv(r, "dataset_sin_cambios")["monto"].iloc[1] == "N/D"

    def test_infinitos_a_nulo_y_luego_media(self, make_project):
        ratio = [1.0, 2.0, 3.0, np.inf, -np.inf] + [2.0] * 15
        df = _df().assign(ratio=ratio)
        v = {**VARS, "numericas": ["ingreso", "edad", "ratio"]}
        plan = _clean({"infinitos": {"activar": True},
                       "nulos_numericos": {"activar": True, "por_columna": {"ratio": {"estrategia": "media"}}}})
        r = _run(make_project, plan, df=df, vars_=v)
        assert r.status == "OK", r.message
        finite = [x for x in ratio if np.isfinite(x)]
        clean = _csv(r, "dataset_limpio")
        assert clean["ratio"].iloc[3] == pytest.approx(np.mean(finite)) and clean["ratio"].iloc[4] == pytest.approx(np.mean(finite))
        assert clean["ratio__era_nulo"].tolist()[:5] == [0, 0, 0, 1, 1]
        assert np.isinf(_csv(r, "dataset_sin_cambios")["ratio"].iloc[3])


    def test_imputacion_por_grupo(self, make_project):
        df = _df()
        df.loc[0, "ingreso"] = np.nan  # LP
        df.loc[2, "ingreso"] = np.nan  # OR
        plan = _clean({"nulos_numericos": {"activar": True, "agregar_indicador": False, "por_columna": {
            "ingreso": {"estrategia": "por_grupo", "agrupar_por": ["depto"], "estadistico": "mediana"}}}})
        r = _run(make_project, plan, df=df)
        assert r.status == "OK", r.message
        for pos in (0, 2):
            d = df["depto"].iloc[pos]
            same = df[(df["depto"] == d) & df["ingreso"].notna()]["ingreso"]
            assert _csv(r, "dataset_limpio")["ingreso"].iloc[pos] == pytest.approx(float(np.median(same)))
        assert "ingreso__era_nulo" not in _csv(r, "dataset_limpio").columns

    def test_imputacion_knn(self, make_project):
        df = _df()
        df["edad"] = [10.0 * i for i in range(20)]
        df["ingreso"] = [2.0 * v for v in df["edad"]]
        df.loc[5, "ingreso"] = np.nan  # edad = 50; vecinos más cercanos: 40 y 60
        plan = _clean({"nulos_numericos": {"activar": True, "por_columna": {
            "ingreso": {"estrategia": "knn", "columnas_auxiliares": ["edad"], "n_vecinos": 2}}}})
        r = _run(make_project, plan, df=df)
        assert r.status == "OK", r.message
        assert _csv(r, "dataset_limpio")["ingreso"].iloc[5] == pytest.approx((80 + 120) / 2)

    def test_atipicos_limitar_con_regla_de_negocio(self, make_project):
        df = _df().assign(pct=[-5.0, 50.0, 135.5] + [10.0] * 17)
        v = {**VARS, "numericas": ["ingreso", "edad", "pct"]}
        plan = _clean({"outliers": {"activar": True, "agregar_indicador": False, "por_columna": {
            "pct": {"metodo": "regla_negocio", "minimo": 0, "maximo": 100, "accion": "limitar"}}}})
        r = _run(make_project, plan, df=df, vars_=v)
        assert _csv(r, "dataset_limpio")["pct"].tolist()[:3] == [0.0, 50.0, 100.0]
        assert _csv(r, "dataset_sin_cambios")["pct"].tolist()[:3] == [-5.0, 50.0, 135.5]


# ------------------------------------------------------------------ errores claros y avisos
class TestErroresYAvisos:
    def test_columna_inexistente_con_sugerencia(self, make_project):
        r = _run(make_project, _clean({"outliers": {"activar": True, "por_columna": {"ingres": {"metodo": "iqr"}}}}))
        assert r.exit_code == 1 and "no existe" in r.message and "¿Quisiste decir 'ingreso'" in r.message

    def test_columna_categorica_no_se_puede_tratar_como_numero(self, make_project):
        r = _run(make_project, _clean({"outliers": {"activar": True, "por_columna": {"depto": {"metodo": "iqr", "accion": "marcar"}}}}),
                 vars_={**VARS, "categoricas": []})
        assert r.exit_code == 1 and "depto" in r.message  # detectada como no numérica o texto

    def test_texto_sin_conversion_pide_conversion(self, make_project):
        df = _df().assign(monto=["1", "2", "N/D"] + ["3"] * 17)
        v = {**VARS, "numericas": ["ingreso", "edad", "monto"]}
        r = _run(make_project, _clean({"outliers": {"activar": True, "por_columna": {"monto": {"metodo": "iqr", "accion": "marcar"}}}}),
                 df=df, vars_=v)
        assert r.exit_code == 1 and "conversion_numerica" in r.message

    def test_un_error_de_datos_no_deja_datasets_a_medias(self, make_project):
        df = _df().assign(ingreso__era_nulo=0)          # la plantilla no pisa columnas existentes: se detiene
        plan = _clean({"nulos_numericos": {"activar": True, "por_columna": {"ingreso": {"estrategia": "media"}}}})
        r = _run(make_project, plan, df=df)
        assert r.status == "ERROR"
        assert not list((r.run_dir / "datos").glob("dataset_*"))

    def test_no_pisa_una_columna_existente_del_dataset(self, make_project):
        df = _df().assign(ingreso__era_nulo=0)
        plan = _clean({"nulos_numericos": {"activar": True, "por_columna": {"ingreso": {"estrategia": "media"}}}})
        r = _run(make_project, plan, df=df)
        assert r.exit_code == 1 and "ingreso__era_nulo" in r.message

    def test_bloques_de_fechas_y_temporal_activos_sin_nada_que_hacer_no_fallan(self, make_project):
        r = _run(make_project, _clean({"fechas": {"activar": True}}))
        assert r.status == "OK" and _summary(r)["advertencias"] == []

    def test_pasos_encendidos_con_etapa_maestra_apagada_se_avisan_y_no_se_aplican(self, make_project):
        plan = {"limpieza": {"activar": False, "nulos_numericos": {"activar": True, "por_columna": {"ingreso": {"estrategia": "media"}}}}}
        r = _run(make_project, plan)
        assert r.status == "OK"
        assert any("limpieza.nulos_numericos" in w and "limpieza.activar es false" in w for w in _summary(r)["advertencias"])
        assert _csv(r, "dataset_sin_cambios")["ingreso"].isna().sum() == 1
        assert not list((r.run_dir / "datos").glob("dataset_limpio*"))

    def test_dataset_limpio_pedido_con_limpieza_apagada_avisa(self, make_project):
        r = _run(make_project, {"exportacion": {"generar": {"dataset_limpio": True}}})
        assert any("dataset_limpio" in w and "limpieza.activar" in w for w in _summary(r)["advertencias"])

    def test_sin_pasos_el_reporte_numerico_no_se_genera(self, make_project):
        r = _run(make_project, _clean({}))
        assert r.status == "OK" and not (r.run_dir / "reportes" / "informe_numerico.md").exists()

    def test_reporte_numerico_se_puede_apagar(self, make_project):
        plan = {**_clean({"nulos_numericos": {"activar": True, "por_columna": {"ingreso": {"estrategia": "media"}}}}),
                "exportacion": {"generar": {"reporte_numerico": False}}}
        r = _run(make_project, plan)
        assert r.status == "OK"
        assert not (r.run_dir / "reportes" / "informe_numerico.md").exists()
        assert not list((r.run_dir / "reportes").glob("numerico_*.csv"))
        assert "ingreso__era_nulo" in _csv(r, "dataset_limpio").columns  # los datos sí se limpiaron

    def test_columna_constante_o_iqr_cero_avisa_y_sigue(self, make_project):
        df = _df().assign(const=[5.0] * 19 + [90.0])
        v = {**VARS, "numericas": ["ingreso", "edad", "const"]}
        plan = _clean({"outliers": {"activar": True, "por_columna": {"const": {"metodo": "iqr", "accion": "limitar"}}}})
        r = _run(make_project, plan, df=df, vars_=v)
        assert r.status == "OK"
        assert any("omitidos" in w and "const" in w for w in _summary(r)["advertencias"])
        assert _csv(r, "dataset_limpio")["const"].iloc[19] == 90.0

    def test_el_original_cargado_nunca_cambia(self, make_project):
        plan = _clean({"nulos_numericos": {"activar": True, "por_columna": {"ingreso": {"estrategia": "media"}}}})
        r = _run(make_project, plan)
        raw = _csv(r, "dataset_sin_cambios")
        assert raw["ingreso"].isna().sum() == 1 and raw["edad"].tolist() == _df()["edad"].tolist()
        assert list(raw.columns) == list(_df().columns)


# ------------------------------------------------------------------ configuraciones reales que se entregan
class TestConfiguracionesEntregadas:
    @staticmethod
    def _run_real(tmp_path, rel_path, name):
        import yaml
        from conftest import PROJECT_ROOT, write_yaml
        data = yaml.safe_load((PROJECT_ROOT / rel_path).read_text(encoding="utf-8"))
        data.setdefault("proyecto", {})["directorio_salida"] = str(tmp_path / name / "salidas")
        data["logging"] = {"nivel": "INFO", "consola": False}
        data.setdefault("reportes", {}).setdefault("graficos", {})["activar"] = False
        (tmp_path / name).mkdir()
        return run_pipeline(write_yaml(tmp_path / name / "cfg.yaml", data))

    def test_settings_principal_corre_sin_advertencias_y_deja_todo_imputado(self, tmp_path):
        from conftest import PROJECT_ROOT
        r = self._run_real(tmp_path, "configs/settings.yaml", "principal")
        assert r.status == "OK", r.message
        assert _summary(r)["advertencias"] == []
        raw = pd.read_csv(PROJECT_ROOT / "datos" / "ejemplos" / "mixto.csv")
        limpio, marcas = _csv(r, "dataset_limpio"), _csv(r, "marcas_de_limpieza")
        assert not [c for c in limpio.columns if c not in raw.columns]                               # solo columnas originales
        clean = pd.concat([limpio, marcas.drop(columns=["fila_original", *[c for c in marcas.columns if c in limpio.columns]])], axis=1)
        for col in ("edad_cliente", "monto_total", "precio_unitario"):
            assert clean[col].isna().sum() == 0 and raw[col].isna().sum() > 0
            assert clean[f"{col}__era_nulo"].sum() >= int(raw[col].isna().sum())
        assert clean["edad_cliente"].max() <= 100 and clean["descuento_pct"].between(0, 100).all()
        assert clean["edad_cliente__atipico"].sum() == int((raw["edad_cliente"] > 100).sum() + (raw["edad_cliente"] < 0).sum())
        assert len(clean) == len(raw)

    def test_ejemplo_numerico_cuenta_lo_esperado(self, tmp_path):
        from conftest import PROJECT_ROOT
        r = self._run_real(tmp_path, "configs/ejemplos/numerico.yaml", "numerico")
        assert r.status == "OK", r.message
        raw = pd.read_csv(PROJECT_ROOT / "datos" / "ejemplos" / "numerico.csv")
        rep = r.run_dir / "reportes"
        inf = pd.read_csv(rep / "numerico_infinitos.csv", encoding="utf-8-sig").set_index("columna")
        assert inf.loc["indice_ratio", "n_mas_infinito"] == int(np.isposinf(raw["indice_ratio"]).sum()) == 3
        conv = pd.read_csv(rep / "numerico_conversion.csv", encoding="utf-8-sig").set_index("columna")
        not_num = int(pd.to_numeric(raw["monto_texto"], errors="coerce").isna().sum())
        assert conv.loc["monto_texto", "n_no_convertibles"] == not_num == 8
        out = pd.read_csv(rep / "numerico_atipicos_resumen.csv", encoding="utf-8-sig").set_index("columna")
        assert out.loc["edad", "n_atipicos"] == int(((raw["edad"] < 0) | (raw["edad"] > 120)).sum())
        assert out.loc["temperatura", "n_atipicos"] == int(((raw["temperatura"] < -50) | (raw["temperatura"] > 60)).sum())
        clean = _csv(r, "dataset_limpio")
        num_cols = ["edad", "salario", "temperatura", "indice_ratio", "monto_texto", "porcentaje_avance"]
        assert clean[num_cols].isna().sum().sum() == 0 and np.isfinite(clean[num_cols].to_numpy()).all()

    @pytest.mark.parametrize("name", ["categorico", "temporal", "mixto"])
    def test_otros_ejemplos_siguen_corriendo(self, tmp_path, name):
        r = self._run_real(tmp_path, f"configs/ejemplos/{name}.yaml", name)
        assert r.status == "OK", r.message
