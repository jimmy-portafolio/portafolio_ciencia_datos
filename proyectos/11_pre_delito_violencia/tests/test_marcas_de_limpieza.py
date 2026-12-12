"""Las marcas 0/1 de la limpieza (es_duplicado, __era_nulo…) NO van dentro de dataset_limpio por defecto."""
from __future__ import annotations

import pandas as pd
import pytest

from preproc.config.loader import load_settings
from preproc.core.pipeline import run_pipeline
from preproc.utils.errors import PreprocError

PLAN = {
    "limpieza": {
        "activar": True,
        "duplicados": {"activar": True, "subset": ["departamento", "edad"], "accion": "marcar"},
        "nulos_numericos": {"activar": True, "por_columna": {"edad": {"estrategia": "mediana"}}, "agregar_indicador": True},
    },
    "variables": {"numericas": ["edad"], "categoricas": ["departamento"], "temporales": ["fecha"], "identificadoras": ["id"]},
}


def _datos(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.loc[df.index[:3], "edad"] = None
    return df


def _run(make_project, sample_df, modo=None):
    over = {**PLAN, "exportacion": {"generar": {"dataset_limpio": True}}}
    if modo:
        over["exportacion"]["marcas_de_limpieza"] = modo
    else:
        over["exportacion"]["marcas_de_limpieza"] = "archivo_aparte"
    cfg, base = make_project(over, df=_datos(sample_df))
    return run_pipeline(cfg, base_dir=base)


def _leer(r, nombre):
    return pd.read_csv(r.run_dir / "datos" / f"{nombre}.csv", encoding="utf-8-sig")


class TestArchivoAparte:
    def test_dataset_limpio_solo_trae_columnas_originales(self, make_project, sample_df):
        r = _run(make_project, sample_df)
        assert r.status == "OK", r.message
        limpio = _leer(r, "dataset_limpio")
        assert list(limpio.columns) == list(sample_df.columns)          # ni una columna nueva, mismo orden
        assert limpio["edad"].isna().sum() == 0                          # la imputación sí se aplicó

    def test_las_marcas_van_en_su_archivo_con_fila_original_e_identificador(self, make_project, sample_df):
        r = _run(make_project, sample_df)
        marcas = _leer(r, "marcas_de_limpieza")
        assert list(marcas.columns) == ["fila_original", "id", "es_duplicado", "edad__era_nulo"]
        assert marcas["edad__era_nulo"].sum() == 3
        assert set(marcas["es_duplicado"]) <= {0, 1}
        assert len(marcas) == len(_leer(r, "dataset_limpio"))
        assert list(marcas["fila_original"]) == list(range(1, len(marcas) + 1))

    def test_las_marcas_se_pueden_cruzar_con_el_dataset_limpio(self, make_project, sample_df):
        r = _run(make_project, sample_df)
        limpio, marcas = _leer(r, "dataset_limpio"), _leer(r, "marcas_de_limpieza")
        assert (limpio["id"].to_numpy() == marcas["id"].to_numpy()).all()
        # las filas marcadas como nulas son las 3 primeras (las que se vaciaron antes de limpiar)
        assert list(marcas.loc[marcas["edad__era_nulo"] == 1, "fila_original"]) == [1, 2, 3]

    def test_el_dataset_sin_cambios_no_se_toca(self, make_project, sample_df):
        r = _run(make_project, sample_df)
        sc = _leer(r, "dataset_sin_cambios")
        assert list(sc.columns) == list(sample_df.columns) and len(sc) == len(sample_df)

    def test_sin_marcas_no_se_crea_el_archivo(self, make_project, sample_df):
        over = {"limpieza": {"activar": True}, "exportacion": {"generar": {"dataset_limpio": True}}}
        cfg, base = make_project(over)
        r = run_pipeline(cfg, base_dir=base)
        assert r.status == "OK", r.message
        assert not (r.run_dir / "datos" / "marcas_de_limpieza.csv").exists()

    def test_la_fila_original_sobrevive_si_se_eliminan_filas(self, make_project, sample_df):
        over = {**PLAN, "exportacion": {"generar": {"dataset_limpio": True}, "marcas_de_limpieza": "archivo_aparte"}}
        over["limpieza"] = {**PLAN["limpieza"],
                            "duplicados": {"activar": True, "subset": ["departamento", "edad"], "accion": "eliminar",
                                           "autorizar_eliminacion": True}}
        df = pd.DataFrame({"id": [1, 2, 3, 4, 5, 6], "edad": [20.0, None, 30.0, 20.0, 41.0, 30.0],
                           "departamento": ["La Paz", "Oruro", "Potosí", "La Paz", "Oruro", "Potosí"],
                           "fecha": [f"2026-01-0{i}" for i in range(1, 7)]})
        cfg, base = make_project(over, df=df)
        r = run_pipeline(cfg, base_dir=base)
        assert r.status == "OK", r.message
        marcas, limpio = _leer(r, "marcas_de_limpieza"), _leer(r, "dataset_limpio")
        assert len(marcas) == len(limpio) == 4 and list(marcas["fila_original"]) == [1, 2, 3, 5]
        assert (marcas["id"].to_numpy() == limpio["id"].to_numpy()).all()

    def test_requiere_revision_tambien_va_al_archivo_de_marcas(self, make_project, sample_df):
        over = {**PLAN, "exportacion": {"generar": {"dataset_limpio": True}, "marcas_de_limpieza": "archivo_aparte"},
                "validacion": {"activar": True, "aplicar_a": ["limpio"],
                               "rangos": {"edad": {"minimo": 0, "maximo": 30, "severidad": "REVIEW"}}}}
        cfg, base = make_project(over)
        r = run_pipeline(cfg, base_dir=base)
        assert r.status == "OK", r.message
        assert "requiere_revision" not in _leer(r, "dataset_limpio").columns
        marcas = _leer(r, "marcas_de_limpieza")
        assert "requiere_revision" in marcas.columns and marcas["requiere_revision"].sum() > 0


class TestOtrosModos:
    def test_dentro_del_dataset_conserva_el_comportamiento_anterior(self, make_project, sample_df):
        r = _run(make_project, sample_df, "dentro_del_dataset")
        limpio = _leer(r, "dataset_limpio")
        assert {"es_duplicado", "edad__era_nulo"} <= set(limpio.columns)
        assert not (r.run_dir / "datos" / "marcas_de_limpieza.csv").exists()

    def test_no_guardar_descarta_las_marcas(self, make_project, sample_df):
        r = _run(make_project, sample_df, "no_guardar")
        assert list(_leer(r, "dataset_limpio").columns) == list(sample_df.columns)
        assert not (r.run_dir / "datos" / "marcas_de_limpieza.csv").exists()

    def test_el_valor_por_defecto_es_archivo_aparte(self):
        from preproc.config.defaults import DEFAULTS
        assert DEFAULTS["exportacion"]["marcas_de_limpieza"] == "archivo_aparte"

    def test_valor_invalido_se_rechaza_con_sugerencia(self, make_project):
        cfg, base = make_project({"exportacion": {"marcas_de_limpieza": "aparte"}})
        with pytest.raises(PreprocError) as exc:
            load_settings(cfg, base_dir=base)
        assert "marcas_de_limpieza" in str(exc.value)
