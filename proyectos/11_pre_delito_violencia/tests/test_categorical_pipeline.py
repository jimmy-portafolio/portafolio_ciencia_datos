"""Pruebas de extremo a extremo del módulo categórico y de duplicados (Fase 5): YAML -> pipeline -> archivos.

Los valores esperados están escritos a mano a partir de los datos de prueba (no se calculan con el código probado).
"""

from __future__ import annotations

import json

import pandas as pd

from preproc.config.defaults import deep_merge
from preproc.core.pipeline import run_pipeline

SECRET = "ZZ_ETIQUETA_SECRETA"      # etiqueta reconocible: no debe aparecer en logs ni en el registro de transformaciones

DEPTO = ["la paz ", "LA PAZ", "La Paz", "Oruro", None, "oruro", "Potosí", "  Potosí", "Sucre", "La Paz", "Oruro", "Tarija"]
NIVEL = ["Bajo", "Alto", "Medio", "Bajo", "Alto", None, "Medio", "Bajo", "Alto", "Medio", "Bajo", "Alto"]
VARS = {"numericas": ["monto"], "categoricas": ["depto", "nivel"], "temporales": [], "identificadoras": ["id"]}


def _df() -> pd.DataFrame:
    n = len(DEPTO)
    return pd.DataFrame({"id": range(1, n + 1), "depto": DEPTO, "nivel": NIVEL, "monto": [10.0 + i for i in range(n)]})


def _merge(a, b):
    return deep_merge(a, b)


def _run(make_project, overrides=None, df=None, vars_=None):
    base = {"variables": vars_ or VARS, "exportacion": {"generar": {"dataset_limpio": True}}}
    cfg, root = make_project(_merge(base, overrides or {}), df=df if df is not None else _df())
    return run_pipeline(cfg, base_dir=root)


def _csv(result, name):
    return pd.read_csv(result.run_dir / "datos" / f"{name}.csv", encoding="utf-8-sig", keep_default_na=True)


def _summary(result):
    return json.loads((result.run_dir / "resumen_ejecucion.json").read_text(encoding="utf-8"))


def _clean(**steps):
    return {"limpieza": {"activar": True, **steps}}


def _cats(**node):
    return {"categorias": {"activar": True, **node}}


def _strs(series):
    return [None if pd.isna(v) else v for v in series.tolist()]


# ------------------------------------------------------------------ limpieza de etiquetas
class TestLimpiezaDeEtiquetas:
    def test_espacios_y_mayusculas_unifican_las_categorias(self, make_project):
        r = _run(make_project, _clean(**_cats(mayusculas="titulo")))
        assert r.status == "OK", r.message
        out = _csv(r, "dataset_limpio")
        assert _strs(out["depto"]) == ["La Paz", "La Paz", "La Paz", "Oruro", None, "Oruro", "Potosí", "Potosí", "Sucre", "La Paz",
                                       "Oruro", "Tarija"]
        assert out["depto"].nunique() == 5
        # nivel ya estaba bien escrita: queda igual
        assert _strs(out["nivel"]) == NIVEL

    def test_el_dataset_original_no_cambia(self, make_project):
        r = _run(make_project, {**_clean(**_cats(mayusculas="titulo")), "exportacion": {"generar": {"dataset_sin_cambios": True}}})
        raw = _csv(r, "dataset_sin_cambios")
        assert raw["depto"].tolist()[:2] == ["la paz ", "LA PAZ"] and raw["depto"].iloc[7] == "  Potosí"

    def test_columnas_limita_donde_se_aplica(self, make_project):
        r = _run(make_project, _clean(**_cats(columnas=["nivel"], mayusculas="mayusculas")))
        out = _csv(r, "dataset_limpio")
        assert out["depto"].tolist()[0] == "la paz " and out["nivel"].iloc[0] == "BAJO"

    def test_mapa_equivalencias_corrige_solo_lo_escrito(self, make_project):
        r = _run(make_project, _clean(**_cats(mayusculas="titulo", mapa_equivalencias={"depto": {"Tarija": "Potosí", "Inexistente": "X"}})))
        out = _csv(r, "dataset_limpio")
        assert out["depto"].iloc[11] == "Potosí" and (out["depto"] == "Potosí").sum() == 3
        assert any("mapa_equivalencias" in w and "1 clave" in w for w in _summary(r)["advertencias"])

    def test_mapa_en_columna_fuera_de_columnas_solo_aplica_el_mapa(self, make_project):
        r = _run(make_project, _clean(**_cats(columnas=["nivel"], mayusculas="mayusculas", mapa_equivalencias={"depto": {"Sucre": "Chuquisaca"}})))
        out = _csv(r, "dataset_limpio")
        assert out["depto"].iloc[8] == "Chuquisaca" and out["depto"].iloc[0] == "la paz "    # sin espacios/mayúsculas en depto

    def test_blanco_pasa_a_nulo(self, make_project):
        df = _df().assign(depto=lambda d: d["depto"].where(d["id"] != 4, "   "))
        r = _run(make_project, _clean(**_cats()), df=df)
        out = _csv(r, "dataset_limpio")
        assert out["depto"].isna().sum() == 2


# ------------------------------------------------------------------ nulos categóricos
class TestNulosCategoricos:
    def test_constante_con_indicador(self, make_project):
        r = _run(make_project, _clean(**_cats(mayusculas="titulo", nulos={"activar": True, "por_columna": {
            "depto": {"estrategia": "constante", "valor": "Desconocido"}}})))
        out = _csv(r, "dataset_limpio")
        assert out["depto"].iloc[4] == "Desconocido" and out["depto"].isna().sum() == 0
        assert out["depto__era_nulo"].tolist() == [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0]
        assert _summary(r)["columnas_nuevas"]["depto__era_nulo"]

    def test_sin_nulos_no_se_crea_indicador(self, make_project):
        r = _run(make_project, _clean(**_cats(nulos={"activar": True, "por_columna": {"id_texto": {"estrategia": "constante", "valor": "X"}}})),
                 df=_df().assign(id_texto="a"), vars_={**VARS, "categoricas": ["depto", "nivel", "id_texto"]})
        out = _csv(r, "dataset_limpio")
        assert "id_texto__era_nulo" not in out.columns and (out["id_texto"] == "a").all()

    def test_indicador_se_puede_apagar_por_columna_y_en_general(self, make_project):
        r = _run(make_project, _clean(**_cats(nulos={"activar": True, "agregar_indicador": False, "por_columna": {
            "nivel": {"estrategia": "moda"}}})))
        assert "nivel__era_nulo" not in _csv(r, "dataset_limpio").columns
        r2 = _run(make_project, _clean(**_cats(nulos={"activar": True, "agregar_indicador": False, "por_columna": {
            "nivel": {"estrategia": "moda", "agregar_indicador": True}}})))
        assert _csv(r2, "dataset_limpio")["nivel__era_nulo"].sum() == 1

    def test_moda_con_empate_gana_el_primero_alfabetico(self, make_project):
        # nivel: Bajo 4, Alto 4, Medio 3 (empate Alto/Bajo) -> "Alto"
        r = _run(make_project, _clean(**_cats(nulos={"activar": True, "por_columna": {"nivel": {"estrategia": "moda"}}})))
        out = _csv(r, "dataset_limpio")
        assert out["nivel"].iloc[5] == "Alto" and out["nivel__era_nulo"].sum() == 1

    def test_moda_se_calcula_despues_de_unificar_etiquetas(self, make_project):
        # Sin unificar, "la paz " / "LA PAZ" / "La Paz" serían 3 categorías distintas y la moda sería otra.
        r = _run(make_project, _clean(**_cats(mayusculas="titulo", nulos={"activar": True, "por_columna": {"depto": {"estrategia": "moda"}}})))
        assert _csv(r, "dataset_limpio")["depto"].iloc[4] == "La Paz"

    def test_conservar_deja_el_nulo(self, make_project):
        r = _run(make_project, _clean(**_cats(nulos={"activar": True, "por_columna": {"nivel": {"estrategia": "conservar"}}})))
        out = _csv(r, "dataset_limpio")
        assert out["nivel"].isna().sum() == 1 and "nivel__era_nulo" not in out.columns

    def test_eliminar_controlado_borra_filas_y_las_registra(self, make_project):
        r = _run(make_project, _clean(**_cats(nulos={"activar": True, "autorizar_eliminacion": True, "por_columna": {
            "depto": {"estrategia": "eliminar_controlado"}, "nivel": {"estrategia": "eliminar_controlado"}}})))
        assert r.status == "OK", r.message
        out = _csv(r, "dataset_limpio")
        assert out["id"].tolist() == [i for i in range(1, 13) if i not in (5, 6)]
        deleted = pd.read_csv(r.run_dir / "reportes" / "filas_eliminadas.csv", encoding="utf-8-sig")
        assert deleted["fila_original"].tolist() == [5, 6]
        assert "depto" in deleted["motivo"].iloc[0] and "nivel" in deleted["motivo"].iloc[1]

    def test_eliminar_controlado_sin_autorizacion_detiene_antes_de_ejecutar(self, make_project):
        r = _run(make_project, _clean(**_cats(nulos={"activar": True, "por_columna": {"depto": {"estrategia": "eliminar_controlado"}}})))
        assert r.exit_code == 1 and r.run_dir is None and "autorizar_eliminacion" in r.message


# ------------------------------------------------------------------ raras
class TestRaras:
    def test_agrupa_raras_despues_de_unificar(self, make_project):
        # depto limpio (11 no nulos): La Paz 4, Oruro 3, Potosí 2, Sucre 1, Tarija 1 -> con 0.1: Sucre y Tarija (0.0909) son raras
        r = _run(make_project, _clean(**_cats(mayusculas="titulo", agrupar_raras={
            "activar": True, "frecuencia_minima": 0.1, "etiqueta": "Otros", "columnas": ["depto"]})))
        out = _csv(r, "dataset_limpio")
        assert out["depto"].value_counts().to_dict() == {"La Paz": 4, "Oruro": 3, "Potosí": 2, "Otros": 2}
        assert out["depto"].isna().sum() == 1
        table = pd.read_csv(r.run_dir / "reportes" / "categorico_raras.csv", encoding="utf-8-sig")
        assert dict(zip(table["categoria"], table["n"])) == {"Sucre": 1, "Tarija": 1}

    def test_no_agrupa_si_no_se_nombran_columnas(self, make_project):
        r = _run(make_project, _clean(**_cats(agrupar_raras={"activar": True})))
        assert r.exit_code == 1 and "nombrar las columnas" in r.message


# ------------------------------------------------------------------ duplicados
class TestDuplicados:
    DF = pd.DataFrame({"id": [1, 2, 3, 4], "depto": ["La Paz", "la paz ", "Oruro", "Oruro"], "v": [1.0, 1.0, 2.0, 3.0]})
    V = {"numericas": ["v"], "categoricas": ["depto"], "temporales": [], "identificadoras": ["id"]}

    def _go(self, make_project, dup, with_cats=True):
        steps = {"duplicados": {"activar": True, "subset": ["depto", "v"], **dup}}
        if with_cats:
            steps.update(_cats(mayusculas="titulo"))
        return _run(make_project, _clean(**steps), df=self.DF, vars_=self.V)

    def test_marcar_encuentra_duplicados_que_solo_aparecen_tras_unificar_etiquetas(self, make_project):
        r = self._go(make_project, {"accion": "marcar"})
        out = _csv(r, "dataset_limpio")
        assert out["es_duplicado"].tolist() == [0, 1, 0, 0] and len(out) == 4
        # Sin unificar etiquetas, "La Paz" y "la paz " son categorías distintas: no hay duplicados.
        sin = _csv(self._go(make_project, {"accion": "marcar"}, with_cats=False), "dataset_limpio")
        assert sin["es_duplicado"].sum() == 0

    def test_conservar_la_ultima(self, make_project):
        out = _csv(self._go(make_project, {"conservar": "last"}), "dataset_limpio")
        assert out["es_duplicado"].tolist() == [1, 0, 0, 0]

    def test_eliminar_autorizado(self, make_project):
        r = self._go(make_project, {"accion": "eliminar", "autorizar_eliminacion": True})
        out = _csv(r, "dataset_limpio")
        assert out["id"].tolist() == [1, 3, 4] and "es_duplicado" not in out.columns
        deleted = pd.read_csv(r.run_dir / "reportes" / "filas_eliminadas.csv", encoding="utf-8-sig")
        assert deleted["fila_original"].tolist() == [2] and "duplicada" in deleted["motivo"].iloc[0]
        assert _summary(r)["filas_finales"] == 3

    def test_eliminar_sin_autorizacion_no_ejecuta_nada(self, make_project):
        r = self._go(make_project, {"accion": "eliminar"})
        assert r.exit_code == 1 and r.run_dir is None and "autorizar_eliminacion" in r.message

    def test_subset_con_columna_inexistente(self, make_project):
        r = _run(make_project, _clean(duplicados={"activar": True, "subset": ["depart"]}), df=self.DF, vars_=self.V)
        assert r.exit_code == 1 and "depart" in r.message and "¿'depto'?" in r.message
        assert not list((r.run_dir / "datos").glob("dataset_*")) if r.run_dir else True

    def test_no_pisa_la_columna_es_duplicado(self, make_project):
        r = _run(make_project, _clean(duplicados={"activar": True}), df=self.DF.assign(es_duplicado=0), vars_=self.V)
        assert r.exit_code == 1 and "es_duplicado" in r.message

    def test_filas_eliminadas_de_varios_pasos_van_en_un_solo_archivo_ordenado(self, make_project):
        df = _df()
        df.loc[1, "monto"] = 1e6       # atípico en la fila 2 (el nulo de depto está en la fila 5: el archivo debe salir ordenado)
        plan = _clean(**{
            **_cats(nulos={"activar": True, "autorizar_eliminacion": True, "por_columna": {"depto": {"estrategia": "eliminar_controlado"}}}),
            "outliers": {"activar": True, "autorizar_eliminacion": True,
                         "por_columna": {"monto": {"metodo": "regla_negocio", "maximo": 100, "accion": "eliminar"}}},
        })
        r = _run(make_project, plan, df=df)
        assert r.status == "OK", r.message
        deleted = pd.read_csv(r.run_dir / "reportes" / "filas_eliminadas.csv", encoding="utf-8-sig")
        assert deleted["fila_original"].tolist() == [2, 5]
        assert len([o for o in _summary(r)["archivos_generados"] if o["tipo"] == "filas_eliminadas"]) == 1


# ------------------------------------------------------------------ flujo completo, privacidad y avisos
class TestFlujoYPrivacidad:
    def test_flujo_completo_numerico_mas_categorico(self, make_project):
        plan = {
            **_clean(**_cats(mayusculas="titulo", nulos={"activar": True, "por_columna": {"depto": {"estrategia": "moda"}}}),
                     duplicados={"activar": True, "subset": ["depto", "nivel", "monto"]}),
        }
        r = _run(make_project, plan)
        assert r.status == "OK", r.message
        out = _csv(r, "dataset_limpio")
        assert out["depto"].isna().sum() == 0 and "depto__era_nulo" in out.columns and "es_duplicado" in out.columns
        assert len(out) == 12
        assert out["monto"].tolist() == [10.0 + i for i in range(12)]            # lo numérico queda en su escala original

    def test_las_columnas_numericas_no_cambian_por_el_paso_categorico(self, make_project):
        r = _run(make_project, _clean(**_cats(mayusculas="titulo")))
        assert _csv(r, "dataset_limpio")["monto"].tolist() == [10.0 + i for i in range(12)]

    def test_etiquetas_no_aparecen_en_logs_ni_en_registro(self, make_project):
        df = _df().assign(depto=lambda d: d["depto"].where(d["id"] != 3, SECRET))
        plan = {**_clean(**_cats(mayusculas="titulo", agrupar_raras={"activar": True, "frecuencia_minima": 0.2, "columnas": ["depto"]},
                                nulos={"activar": True, "por_columna": {"depto": {"estrategia": "moda"}}}))}
        r = _run(make_project, plan, df=df)
        assert r.status == "OK", r.message
        for path in list((r.run_dir / "logs").glob("*")):
            text = path.read_text(encoding="utf-8").lower()
            assert SECRET.lower() not in text, f"{path.name} contiene una etiqueta del dataset"
            for label in ("la paz", "oruro", "potosí"):
                assert label not in text, f"{path.name} contiene la etiqueta {label!r}"

    def test_el_informe_categorico_existe_y_trae_el_aviso_de_fuga(self, make_project):
        r = _run(make_project, _clean(**_cats(mayusculas="titulo")))
        md = (r.run_dir / "reportes" / "informe_categorico.md").read_text(encoding="utf-8")
        assert "fuga de datos" in md and "Limpieza de etiquetas" in md
        assert (r.run_dir / "reportes" / "categorico_etiquetas.csv").exists()

    def test_el_informe_se_puede_apagar(self, make_project):
        r = _run(make_project, {**_clean(**_cats()), "exportacion": {"generar": {"reporte_categorico": False}}})
        assert not (r.run_dir / "reportes" / "informe_categorico.md").exists()

    def test_pasos_encendidos_con_etapa_maestra_apagada_se_avisan(self, make_project):
        plan = {"limpieza": {"activar": False, "categorias": {"activar": True, "mayusculas": "titulo"},
                             "duplicados": {"activar": True}}}
        r = _run(make_project, plan)
        w = " ".join(_summary(r)["advertencias"])
        assert "limpieza.duplicados" in w and "limpieza.categorias" in w
        assert not list((r.run_dir / "datos").glob("dataset_limpio*"))

    def test_cada_ejecucion_crea_una_carpeta_nueva(self, make_project):
        a = _run(make_project, _clean(**_cats()))
        import time
        time.sleep(1.1)
        b = _run(make_project, _clean(**_cats()))
        assert a.run_dir != b.run_dir and a.run_dir.exists() and b.run_dir.exists()

    def test_todos_los_problemas_de_columnas_se_informan_juntos(self, make_project):
        plan = {**_clean(**_cats(columnas=["depot"], nulos={"activar": True, "por_columna": {"nivle": {"estrategia": "moda"}}}),
                         duplicados={"activar": True, "subset": ["nada"]})}
        r = _run(make_project, plan, vars_={**VARS, "numericas": []})
        assert r.exit_code == 1
        # limpieza falla primero con TODOS sus problemas juntos
        assert "depot" in r.message and "nivle" in r.message and "nada" in r.message


# ------------------------------------------------------------------ configuraciones entregadas
class TestConfiguracionesEntregadas:
    def _real(self, tmp_path, rel):
        import shutil
        from conftest import PROJECT_ROOT
        root = tmp_path / "proyecto"
        shutil.copytree(PROJECT_ROOT, root, ignore=shutil.ignore_patterns("salidas", "__pycache__", ".git", ".pytest_cache", "*.zip"))
        return run_pipeline(root / rel, base_dir=root)

    def test_ejemplo_categorico(self, tmp_path):
        r = self._real(tmp_path, "configs/ejemplos/categorico.yaml")
        assert r.status == "OK", r.message
        assert _summary(r)["advertencias"] == []
        limpio, marcas = _csv(r, "dataset_limpio"), _csv(r, "marcas_de_limpieza")
        assert not [c for c in limpio.columns if c.endswith("__era_nulo") or c == "es_duplicado"]     # el dataset limpio NO trae marcas
        out = pd.concat([limpio, marcas.drop(columns=["fila_original", *[c for c in marcas.columns if c in limpio.columns]])], axis=1)             # (solo en esta prueba, para contarlas)
        assert len(out) == 400
        assert out["es_duplicado"].sum() == 2                                       # 2 filas repiten a otra (sin contar el id)
        assert out["genero"].isna().sum() == 0 and set(out["genero"]) == {"Femenino", "Masculino", "Otro", "Desconocido"}
        assert out["genero__era_nulo"].sum() == 7 and out["estado_civil__era_nulo"].sum() == 24
        assert out["nivel_educativo"].isna().sum() == 23                            # "conservar": los nulos siguen siendo nulos
        assert (out["municipio"] == "Otros").sum() == 25                             # Trinidad, Sucre, Oruro y Riberalta (7+7+6+5)
        assert set(out["es_activo"].dropna()) <= {"Sí", "No"}                       # las etiquetas siguen siendo texto (sin codificar)

    def test_settings_principal_con_categorias(self, tmp_path):
        r = self._real(tmp_path, "configs/settings.yaml")
        assert r.status == "OK", r.message
        out = _csv(r, "dataset_limpio")
        assert out["departamento"].nunique() <= 9 and out["genero"].isna().sum() == 0
        assert set(out["sucursal"].dropna()) == {"Sucursal Norte", "Sucursal Sur", "Sucursal Centro"}   # sin codificar: sigue siendo texto
