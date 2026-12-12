"""Pruebas de punta a punta del pipeline y de la línea de comandos."""

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

import pandas as pd

from preproc import TEMPLATE_VERSION
import pytest
import yaml

from preproc.cli import main
from preproc.core import pipeline
from preproc.core.pipeline import run_pipeline
from preproc.utils.errors import DataLoadError
from preproc.utils.helpers import sha256_file

from conftest import PROJECT_ROOT, write_yaml


def _summary(run_dir: Path) -> dict:
    return json.loads((run_dir / "resumen_ejecucion.json").read_text(encoding="utf-8"))


def _example_config(tmp_path: Path, name: str, extra: dict | None = None) -> Path:
    """Copia un config de ejemplo, pero con la salida en una carpeta temporal."""
    data = yaml.safe_load((PROJECT_ROOT / "configs" / "ejemplos" / f"{name}.yaml").read_text(encoding="utf-8"))
    data.setdefault("proyecto", {})["directorio_salida"] = str(tmp_path / "salidas")
    data["logging"] = {"nivel": "INFO", "consola": False}
    for key, value in (extra or {}).items():
        data.setdefault(key, {}).update(value)
    return write_yaml(tmp_path / f"{name}.yaml", data)


@pytest.mark.parametrize("name", ["numerico", "categorico", "temporal", "mixto"])
def test_los_cuatro_datasets_de_ejemplo_corren_y_exportan(tmp_path, name):
    result = run_pipeline(_example_config(tmp_path, name))
    assert result.status == "OK" and result.exit_code == 0
    run_dir = result.run_dir
    summary = _summary(run_dir)
    assert summary["estado"] == "OK"
    assert summary["filas_iniciales"] == summary["filas_finales"]  # la plantilla solo limpia: ningún ejemplo cambia filas
    exported = pd.read_csv(run_dir / "datos" / "dataset_sin_cambios.csv", encoding="utf-8-sig")
    assert exported.shape[0] == summary["filas_iniciales"]
    for expected in ("ejecucion.log", "registro_transformaciones.csv", "registro_transformaciones.json"):
        assert (run_dir / "logs" / expected).exists()
    assert (run_dir / "configuracion_usada.yaml").exists()


def test_exporta_a_los_tres_formatos(tmp_path):
    cfg = _example_config(tmp_path, "mixto", {"exportacion": {"formatos": ["csv", "excel", "parquet"]}})
    result = run_pipeline(cfg)
    assert result.status == "OK"
    produced = sorted(p.name for p in (result.run_dir / "datos").iterdir())
    assert produced == ["dataset_sin_cambios.csv", "dataset_sin_cambios.parquet", "dataset_sin_cambios.xlsx"]
    assert all(o.get("relectura_ok") for o in _summary(result.run_dir)["archivos_generados"] if "formato" in o)


def test_el_dataset_original_no_se_modifica(tmp_path):
    original = PROJECT_ROOT / "datos" / "ejemplos" / "mixto.csv"
    before = sha256_file(original), original.stat().st_mtime_ns
    result = run_pipeline(_example_config(tmp_path, "mixto"))
    assert result.status == "OK"
    assert (sha256_file(original), original.stat().st_mtime_ns) == before
    assert _summary(result.run_dir)["dataset"]["sha256"] == before[0]


def test_dos_ejecuciones_crean_dos_carpetas_y_no_se_pisan(tmp_path):
    cfg = _example_config(tmp_path, "numerico")
    first = run_pipeline(cfg)
    first_files = {p: p.read_bytes() for p in first.run_dir.rglob("*") if p.is_file()}
    second = run_pipeline(cfg)
    assert first.run_dir != second.run_dir
    assert {p: p.read_bytes() for p in first.run_dir.rglob("*") if p.is_file()} == first_files


def test_error_de_configuracion_no_crea_carpeta_de_ejecucion(tmp_path, capsys):
    cfg = write_yaml(tmp_path / "mal.yaml", {"datset": {}, "proyecto": {"directorio_salida": str(tmp_path / "salidas")}})
    result = run_pipeline(cfg)
    assert (result.status, result.exit_code, result.run_dir) == ("ERROR", 1, None)
    assert not (tmp_path / "salidas").exists()
    assert "datset" in capsys.readouterr().out


def test_columna_obligatoria_faltante_detiene_y_deja_evidencia(make_project):
    cfg, base = make_project({"dataset": {"columnas_obligatorias": ["id", "no_existe"]}})
    result = run_pipeline(cfg, base_dir=base)
    assert (result.status, result.exit_code) == ("ERROR", 1)
    summary = _summary(result.run_dir)
    assert summary["estado"] == "ERROR" and "no_existe" in summary["mensaje"]
    assert "no_existe" in (result.run_dir / "logs" / "ejecucion.log").read_text(encoding="utf-8")
    assert not list((result.run_dir / "datos").iterdir())  # no se exportó nada


def test_error_inesperado_se_registra_con_detalle(make_project, monkeypatch):
    cfg, base = make_project()

    def boom(*args, **kwargs):
        raise RuntimeError("fallo inventado")

    monkeypatch.setattr(pipeline, "load_dataset", boom)
    result = run_pipeline(cfg, base_dir=base)
    assert (result.status, result.exit_code) == ("ERROR", 2)
    log = (result.run_dir / "logs" / "ejecucion.log").read_text(encoding="utf-8")
    assert "Traceback" in log and "fallo inventado" in log
    assert _summary(result.run_dir)["estado"] == "ERROR"


def test_error_de_datos_esperado(make_project, monkeypatch):
    cfg, base = make_project()
    monkeypatch.setattr(pipeline, "load_dataset", lambda *a, **k: (_ for _ in ()).throw(DataLoadError("sin datos")))
    assert run_pipeline(cfg, base_dir=base).exit_code == 1


def test_etapa_pedida_pero_no_disponible_avisa_y_no_aplica_nada(make_project, monkeypatch):
    # Hoy todas las etapas existen; el mecanismo de aviso se prueba con una etapa "futura" inventada.
    from preproc.core import pipeline
    monkeypatch.setattr(pipeline, "STAGES", (*pipeline.STAGES, pipeline.Stage("etapa futura", "reportes.etapa_futura", None)))
    monkeypatch.setattr("preproc.config.loader.Settings.get", _get_con_etapa_futura(), raising=True)
    cfg, base = make_project({})
    result = run_pipeline(cfg, base_dir=base)
    assert result.status == "OK"
    summary = _summary(result.run_dir)
    assert summary["etapas_pedidas_no_disponibles"] == ["reportes.etapa_futura"]
    assert any("aún no está disponible" in w for w in summary["advertencias"])
    assert summary["filas_iniciales"] == summary["filas_finales"]


def _get_con_etapa_futura():
    from preproc.config.loader import Settings
    original = Settings.get

    def get(self, key, default=None):
        return True if key == "reportes.etapa_futura" else original(self, key, default)
    return get


def test_validacion_activa_sin_reglas_avisa(make_project):
    cfg, base = make_project({"validacion": {"activar": True}})
    result = run_pipeline(cfg, base_dir=base)
    assert result.status == "OK" and any("no hay ninguna regla" in w for w in _summary(result.run_dir)["advertencias"])


def test_etapa_de_limpieza_sin_pasos_no_cambia_nada(make_project):
    cfg, base = make_project({"limpieza": {"activar": True},
                              "exportacion": {"generar": {"dataset_limpio": True}}})
    result = run_pipeline(cfg, base_dir=base)
    assert result.status == "OK"
    names = sorted(p.name for p in (result.run_dir / "datos").iterdir())
    assert any(n.startswith("dataset_limpio") for n in names) and not any(n.startswith("dataset_transformado") for n in names)
    assert _summary(result.run_dir)["columnas_iniciales"] == _summary(result.run_dir)["columnas_finales"]


def test_el_log_no_contiene_valores_de_las_filas(make_project):
    secreto = "JUAN_PEREZ_CI_1234567"
    df = pd.DataFrame({"id": [1, 2, 3], "nombre": [secreto, "OTRO_NOMBRE_PRIVADO", "TERCERO_PRIVADO"]})
    cfg, base = make_project({"variables": {"numericas": [], "categoricas": ["nombre"], "temporales": []}}, df=df)
    result = run_pipeline(cfg, base_dir=base)
    assert result.status == "OK"
    for path in [*result.run_dir.joinpath("logs").iterdir(), result.run_dir / "resumen_ejecucion.json"]:
        text = path.read_text(encoding="utf-8-sig")
        assert secreto not in text and "OTRO_NOMBRE_PRIVADO" not in text, path.name


def test_los_archivos_de_log_quedan_cerrados(make_project):
    cfg, base = make_project()
    result = run_pipeline(cfg, base_dir=base)
    assert logging.getLogger("preproc").handlers == []
    shutil.rmtree(result.run_dir)  # en Windows fallaría si el log siguiera abierto
    assert not result.run_dir.exists()


def test_salida_igual_a_carpeta_del_dataset_es_error_de_configuracion(make_project):
    cfg, base = make_project({"proyecto": {"directorio_salida": "datos"}})
    result = run_pipeline(cfg, base_dir=base)
    assert (result.exit_code, result.run_dir) == (1, None)


def test_desactivar_registro_y_log(make_project):
    cfg, base = make_project({"exportacion": {"generar": {"registro_transformaciones": False, "log_ejecucion": False,
                                                           "configuracion_usada": False}}})
    result = run_pipeline(cfg, base_dir=base)
    assert result.status == "OK"
    assert list((result.run_dir / "logs").iterdir()) == []
    assert not (result.run_dir / "configuracion_usada.yaml").exists()


def test_registro_de_transformaciones_describe_la_carga(make_project):
    cfg, base = make_project()
    result = run_pipeline(cfg, base_dir=base)
    log = pd.read_csv(result.run_dir / "logs" / "registro_transformaciones.csv", encoding="utf-8-sig")
    ops = log["operation"].tolist()
    assert ops[0] == "cargar_dataset" and ops[-1] == "exportar_dataset_sin_cambios"
    assert set(ops[1:-1]) == {"detectar_tipo", "diagnostico_inicial"}


# --------------------------------------------------------------------------- línea de comandos
class TestCli:
    def test_version(self, capsys):
        with pytest.raises(SystemExit) as exc:
            main(["--version"])
        assert exc.value.code == 0 and TEMPLATE_VERSION in capsys.readouterr().out

    def test_check_config_valido_y_no_crea_salidas(self, capsys, tmp_path):
        salidas = PROJECT_ROOT / "salidas"  # puede existir si ya ejecutaste el proyecto: solo importa que no cambie
        before = sorted(p.name for p in salidas.iterdir()) if salidas.exists() else None
        code = main(["--check-config", "--config", str(PROJECT_ROOT / "configs" / "settings.yaml")])
        out = capsys.readouterr().out
        assert code == 0 and "Configuración válida" in out
        after = sorted(p.name for p in salidas.iterdir()) if salidas.exists() else None
        assert after == before

    def test_check_config_invalido(self, tmp_path, capsys):
        cfg = write_yaml(tmp_path / "x.yaml", {"logging": {"nivel": "TRACE"}, "dataset": {"ruta": "a.csv"}})
        assert main(["--check-config", "-c", str(cfg)]) == 1
        assert "logging.nivel" in capsys.readouterr().out

    def test_ejecucion_completa_devuelve_codigo_0(self, tmp_path, capsys):
        cfg = _example_config(tmp_path, "temporal")
        assert main(["-c", str(cfg)]) == 0
        assert "Listo" in capsys.readouterr().out

    def test_sin_argumentos_usa_configs_settings_yaml_desde_cualquier_carpeta(self, monkeypatch, tmp_path, capsys):
        monkeypatch.chdir(tmp_path)  # estamos en otra carpeta y no se indica --config
        assert main(["--check-config"]) == 0
        assert "Ejemplo_Ventas_Mixto" in capsys.readouterr().out

    def test_la_estructura_publicada_no_tiene_bat_ni_settings_en_la_raiz(self):
        assert (PROJECT_ROOT / "configs" / "settings.yaml").is_file()
        assert not (PROJECT_ROOT / "settings.yaml").exists()
        assert not list(PROJECT_ROOT.glob("*.bat"))

    def test_config_relativo_a_la_raiz_del_proyecto(self, monkeypatch, tmp_path, capsys):
        monkeypatch.chdir(tmp_path)  # estamos en otra carpeta
        assert main(["--check-config", "-c", "configs/ejemplos/mixto.yaml"]) == 0
