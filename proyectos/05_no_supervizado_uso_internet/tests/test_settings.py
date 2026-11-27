"""Pruebas de la lectura y validación de settings.yaml."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from src.utils.settings import (
    DEFAULT_SETTINGS,
    ConfigError,
    deep_merge,
    get_path,
    load_settings,
    resolve_path,
    validate_settings,
)
from src.validation.algorithm_requirements import (
    ALGORITHMS,
    FAMILIES,
    check_availability,
    valid_parameter_names,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SETTINGS_FILE = PROJECT_ROOT / "config" / "settings.yaml"


def write_yaml(tmp_path: Path, content: dict | str) -> Path:
    path = tmp_path / "s.yaml"
    path.write_text(content if isinstance(content, str) else yaml.safe_dump(content), encoding="utf-8")
    return path


# ------------------------------------------------------------- archivo real
def test_project_settings_file_loads():
    settings = load_settings(SETTINGS_FILE)
    assert settings["input"]["path"].endswith("ejemplo_sintetico_clientes.csv")
    assert settings["preparation"]["defaults"]["export_prepared_matrix"] is False


def test_every_algorithm_has_enabled_flag_in_project_settings():
    raw = yaml.safe_load(SETTINGS_FILE.read_text(encoding="utf-8"))
    for family in FAMILIES:
        for name, spec in ALGORITHMS.items():
            if spec.family == family:
                assert isinstance(raw[family][name]["enabled"], bool), f"{family}.{name}"


def test_parameters_in_project_settings_exist_in_installed_libraries():
    """Ningún parámetro del YAML puede ser inventado (se compara con la firma real)."""
    raw = yaml.safe_load(SETTINGS_FILE.read_text(encoding="utf-8"))
    checked = 0
    for family in FAMILIES:
        for name, cfg in raw[family].items():
            valid = valid_parameter_names(ALGORITHMS[name])
            if valid is None:  # biblioteca opcional no instalada en este entorno
                continue
            unknown = set(cfg.get("params") or {}) - valid
            assert not unknown, f"{family}.{name}: parámetros inexistentes {unknown}"
            checked += 1
    assert checked >= 10  # los de scikit-learn siempre se comprueban


def test_all_sklearn_algorithm_classes_exist():
    for name, spec in ALGORITHMS.items():
        if spec.sklearn_class:
            available, why = check_availability(spec)
            assert available, f"{name}: {why}"


def test_every_yaml_key_has_a_comment():
    """Regla del proyecto: todas las claves del YAML están comentadas (arriba o en la misma línea)."""
    lines = SETTINGS_FILE.read_text(encoding="utf-8").splitlines()
    key_line = re.compile(r"^\s*[A-Za-z_][\w\-]*\s*:(\s|$)")
    sin_comentario = []
    for i, line in enumerate(lines):
        if not key_line.match(line) or line.lstrip().startswith("#"):
            continue
        inline = "#" in line.split(":", 1)[1]
        above = i > 0 and lines[i - 1].lstrip().startswith("#")
        # Una clave justo después de otra clave comentada de su mismo bloque no cuenta: debe tener su comentario.
        if not (inline or above):
            sin_comentario.append(f"línea {i + 1}: {line.strip()}")
    assert not sin_comentario, "Claves sin comentario:\n" + "\n".join(sin_comentario)


# ------------------------------------------------------------------ errores
def test_unknown_top_level_key_is_rejected(tmp_path):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv"}, "colums": {"numeric": ["a"]}})
    with pytest.raises(ConfigError, match="colums"):
        load_settings(path)


def test_unknown_nested_key_is_rejected(tmp_path):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv", "formato": "csv"}})
    with pytest.raises(ConfigError, match="input.formato"):
        load_settings(path)


def test_unknown_algorithm_is_rejected(tmp_path):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv"}, "clustering": {"kmeanz": {"enabled": True}}})
    with pytest.raises(ConfigError, match="kmeanz"):
        load_settings(path)


def test_algorithm_in_wrong_family_is_rejected(tmp_path):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv"}, "anomaly_detection": {"kmeans": {"enabled": True}}})
    with pytest.raises(ConfigError, match="kmeans"):
        load_settings(path)


def test_wrong_type_is_rejected(tmp_path):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv"}, "run": {"random_seed": "cuarenta"}})
    with pytest.raises(ConfigError, match="run.random_seed"):
        load_settings(path)


def test_boolean_is_not_accepted_as_integer(tmp_path):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv"}, "run": {"random_seed": True}})
    with pytest.raises(ConfigError, match="run.random_seed"):
        load_settings(path)


def test_invalid_choice_is_rejected(tmp_path):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv", "format": "word"}})
    with pytest.raises(ConfigError, match="input.format"):
        load_settings(path)


def test_enabled_must_be_boolean(tmp_path):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv"}, "clustering": {"kmeans": {"enabled": "si"}}})
    with pytest.raises(ConfigError, match="enabled"):
        load_settings(path)


def test_missing_input_path(tmp_path):
    with pytest.raises(ConfigError, match="input.path"):
        load_settings(write_yaml(tmp_path, {"run": {"random_seed": 1}}))


def test_yaml_syntax_error(tmp_path):
    with pytest.raises(ConfigError, match="sintaxis"):
        load_settings(write_yaml(tmp_path, "input:\n  path: [sin cerrar\n"))


def test_missing_config_file(tmp_path):
    with pytest.raises(ConfigError, match="No se encontró"):
        load_settings(tmp_path / "no_existe.yaml")


def test_ordinal_order_must_be_non_empty_list(tmp_path):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv"},
                                "preparation": {"ordinal_orders": {"nivel": []}}})
    with pytest.raises(ConfigError, match="ordinal_orders.nivel"):
        load_settings(path)


def test_empty_yaml_lists_become_empty_lists(tmp_path):
    path = write_yaml(tmp_path, "input:\n  path: x.csv\ncolumns:\n  numeric:\n  excluded:\n")
    settings = load_settings(path)
    assert settings["columns"]["numeric"] == [] and settings["columns"]["excluded"] == []


# ---------------------------------------------------------------- utilidades
def test_defaults_are_filled_when_keys_missing(tmp_path):
    settings = load_settings(write_yaml(tmp_path, {"input": {"path": "x.csv"}}))
    assert settings["run"]["random_seed"] == 42
    assert settings["preparation"]["defaults"]["sparse_output"] is True
    assert all(cfg["enabled"] is False for cfg in settings["clustering"].values())


def test_deep_merge_does_not_mutate_inputs():
    base = {"a": {"b": 1, "c": 2}}
    override = {"a": {"b": 9}}
    merged = deep_merge(base, override)
    assert merged == {"a": {"b": 9, "c": 2}}
    assert base == {"a": {"b": 1, "c": 2}} and override == {"a": {"b": 9}}


def test_get_path_and_resolve_path(tmp_path):
    assert get_path({"a": {"b": 3}}, "a.b") == 3
    assert get_path({"a": {"b": 3}}, "a.x", default="d") == "d"
    assert resolve_path("sub/x.csv", tmp_path) == (tmp_path / "sub" / "x.csv").resolve()
    absolute = (tmp_path / "abs.csv").resolve()
    assert resolve_path(absolute, Path("/otra")) == absolute


def test_default_settings_with_path_is_valid():
    settings = deep_merge(DEFAULT_SETTINGS, {"input": {"path": "x.csv"}})
    assert validate_settings(settings) == []


# ------------------------------------------------- Fase 3: evaluación, interpretación, gráficos, comparación
def test_phase3_defaults_are_filled(tmp_path):
    s = load_settings(write_yaml(tmp_path, {"input": {"path": "x.csv"}}))
    assert s["evaluation"]["clustering"]["exclude_noise"] is True
    assert s["evaluation"]["clustering"]["silhouette_sample_size"] is None
    assert s["interpretation"]["top_n_variables"] == 5 and s["interpretation"]["max_categories_listed"] == 15
    assert s["visualization"]["image_format"] == "png" and s["comparison"]["enabled"] is True


@pytest.mark.parametrize("section,key,value,fragment", [
    ("visualization", "dpi", 10, "visualization.dpi"),
    ("visualization", "dpi", 5000, "visualization.dpi"),
    ("visualization", "image_format", "gif", "visualization.image_format"),
    ("visualization", "max_points_scatter", 1, "max_points_scatter"),
    ("visualization", "top_n_variables", 0, "top_n_variables"),
    ("interpretation", "top_n_variables", 0, "interpretation.top_n_variables"),
    ("interpretation", "max_categories_listed", 0, "max_categories_listed"),
    ("comparison", "enabled", "si", "comparison.enabled"),
])
def test_phase3_invalid_values_are_rejected(tmp_path, section, key, value, fragment):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv"}, section: {key: value}})
    with pytest.raises(ConfigError, match=fragment):
        load_settings(path)


@pytest.mark.parametrize("key,value", [
    ("silhouette_sample_size", 1), ("min_cluster_pct_warning", 150), ("max_noise_pct_warning", -1),
    ("exclude_noise", "yes"),
])
def test_phase3_invalid_evaluation_values_are_rejected(tmp_path, key, value):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv"}, "evaluation": {"clustering": {key: value}}})
    with pytest.raises(ConfigError, match=key):
        load_settings(path)


def test_phase3_unknown_keys_are_rejected(tmp_path):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv"}, "visualization": {"colour": "red"}})
    with pytest.raises(ConfigError, match="visualization.colour"):
        load_settings(path)


# ------------------------------------------------- Fase 6: comparación general, estabilidad, barridos, exportación, trazabilidad
def test_phase6_defaults_are_filled(tmp_path):
    s = load_settings(write_yaml(tmp_path, {"input": {"path": "x.csv"}}))
    assert s["comparison"]["general"] is True
    assert s["stability"]["n_runs"] == 5 and s["stability"]["seeds"] is None
    assert s["stability"]["high_agreement"] == 0.9 and s["stability"]["low_agreement"] == 0.7
    assert s["sweeps"]["k_min"] == 2 and s["sweeps"]["k_max"] == 8
    assert s["export"]["excel_dataset_max_rows"] == 100000 and s["export"]["parquet"] is True
    assert s["tracking"]["hash_outputs"] is True and s["tracking"]["max_hash_file_mb"] == 200


@pytest.mark.parametrize("section,key,value,fragment", [
    ("stability", "n_runs", 1, "stability.n_runs"),
    ("stability", "n_runs", 500, "stability.n_runs"),
    ("stability", "n_runs", "cinco", "stability.n_runs"),
    ("stability", "neighbors_k", 0, "stability.neighbors_k"),
    ("stability", "high_agreement", 1.5, "stability.high_agreement"),
    ("stability", "seeds", [1], "stability.seeds"),
    ("stability", "seeds", [3, 3], "stability.seeds"),
    ("stability", "seeds", [], "stability.seeds"),
    ("stability", "families", ["clustering", "inventada"], "stability.families"),
    ("stability", "algorithms", ["no_existe"], "stability.algorithms"),
    ("sweeps", "k_min", 1, "sweeps.k_min"),
    ("sweeps", "k_max", 1000, "sweeps.k_max"),
    ("sweeps", "n_components_max", 0, "sweeps.n_components_max"),
    ("sweeps", "families", ["anomaly_detection_x"], "sweeps.families"),
    ("export", "excel_dataset_max_rows", 0, "excel_dataset_max_rows"),
    ("export", "excel_dataset_max_rows", 2_000_000, "excel_dataset_max_rows"),
    ("export", "parquet", "si", "export.parquet"),
    ("tracking", "max_hash_file_mb", 0, "tracking.max_hash_file_mb"),
    ("tracking", "hash_outputs", "no", "tracking.hash_outputs"),
    ("comparison", "general", "si", "comparison.general"),
])
def test_phase6_invalid_values_are_rejected(tmp_path, section, key, value, fragment):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv"}, section: {key: value}})
    with pytest.raises(ConfigError, match=fragment):
        load_settings(path)


def test_phase6_cross_field_rules(tmp_path):
    with pytest.raises(ConfigError, match="low_agreement"):
        load_settings(write_yaml(tmp_path, {"input": {"path": "x.csv"},
                                            "stability": {"low_agreement": 0.95, "high_agreement": 0.8}}))
    with pytest.raises(ConfigError, match="k_min"):
        load_settings(write_yaml(tmp_path, {"input": {"path": "x.csv"}, "sweeps": {"k_min": 9, "k_max": 5}}))


@pytest.mark.parametrize("section", ["stability", "sweeps", "export", "tracking"])
def test_phase6_unknown_keys_are_rejected(tmp_path, section):
    path = write_yaml(tmp_path, {"input": {"path": "x.csv"}, section: {"inventada": 1}})
    with pytest.raises(ConfigError, match=f"{section}.inventada"):
        load_settings(path)


# ------------------------------------------------- límites de tamaño y de tiempo
def test_default_row_limit_and_fit_time_limits(tmp_path):
    s = load_settings(write_yaml(tmp_path, {"input": {"path": "x.csv"}}))
    assert s["validation"]["max_rows_by_algorithm"] == {"kprototypes": 5000}
    assert s["stability"]["max_fit_seconds"] == 30 and s["sweeps"]["max_fit_seconds"] == 30


@pytest.mark.parametrize("section,key,value,fragment", [
    ("validation", "max_rows_by_algorithm", {"inventado": 10}, "desconocidos"),
    ("validation", "max_rows_by_algorithm", {"kprototypes": 0}, "al menos 1"),
    ("validation", "max_rows_by_algorithm", {"kprototypes": "mucho"}, "al menos 1"),
    ("validation", "max_rows_by_algorithm", ["kprototypes"], "max_rows_by_algorithm"),
    ("stability", "max_fit_seconds", 0, "stability.max_fit_seconds"),
    ("sweeps", "max_fit_seconds", 0, "sweeps.max_fit_seconds"),
])
def test_invalid_limits_are_rejected(tmp_path, section, key, value, fragment):
    with pytest.raises(ConfigError, match=fragment):
        load_settings(write_yaml(tmp_path, {"input": {"path": "x.csv"}, section: {key: value}}))


def test_row_limit_can_be_raised_per_algorithm(tmp_path):
    s = load_settings(write_yaml(tmp_path, {"input": {"path": "x.csv"},
                                            "validation": {"max_rows_by_algorithm": {"kprototypes": 100000}}}))
    assert s["validation"]["max_rows_by_algorithm"]["kprototypes"] == 100000
