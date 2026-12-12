"""Pruebas de la documentación: que no se desactualice ni prometa algo que no existe.

Revisan, sobre los archivos reales del proyecto:
- la referencia de configuración coincide con lo que genera ``preproc.config.reference``;
- cada clave de ``settings.yaml`` está explicada;
- la versión es la misma en el código, la configuración, el historial y las guías;
- el índice nombra todas las guías y los archivos que las guías mencionan existen;
- los comandos ``python -m preproc ...`` de las guías son válidos;
- los ejemplos de YAML de las guías son YAML válido y usan claves que existen.
"""

from __future__ import annotations

import re
import shlex
from pathlib import Path

import pytest
import yaml

from preproc import __version__
from preproc.cli import build_parser
from preproc.config import reference
from preproc.config.defaults import DEFAULTS

ROOT = Path(__file__).resolve().parents[1]
DOCS = sorted((ROOT / "docs").glob("*.md"))
TEXT_FILES = [ROOT / "README.md", ROOT / "CHANGELOG.md", *DOCS]
# Guías que se escribieron al entregar cada fase: describen ese momento, así que no se les exige que estén al día en todo.
GUIDES = [p for p in DOCS if re.match(r"(0[3-9]|1[0-5])_", p.name)]

# Nombres de archivo que el usuario crea o que se generan al ejecutar: no existen en el proyecto y es correcto.
PLACEHOLDERS = ("mi_proyecto", "mi_dataset", "_tmp", "ejecucion_", "salidas", "ventas", "mi_archivo", "mi_modulo")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _rel(name: str) -> str:
    return name.replace("\\", "/")


# ------------------------------------------------------------------------------------------------------ referencia de claves
class TestReferenciaDeConfiguracion:
    def test_el_archivo_coincide_con_lo_generado(self):
        assert _read(reference.DOC_PATH) == reference.build_reference(), (
            "docs/14_referencia_de_configuracion.md está desactualizado. Ejecuta:  python -m preproc.config.reference"
        )

    def test_cada_clave_tiene_descripcion(self):
        rows = [ln for ln in _read(reference.DOC_PATH).splitlines() if ln.startswith("| `")]
        sin = [ln.split("|")[1].strip() for ln in rows if not ln.split("|")[3].strip()]
        assert len(rows) > 100
        assert not sin, f"Faltan comentarios en configs/settings.yaml para: {sin}"

    def test_incluye_todas_las_hojas_de_los_valores_por_defecto(self):
        listed = {ln.split("|")[1].strip().strip("`") for ln in _read(reference.DOC_PATH).splitlines() if ln.startswith("| `")}
        expected = {path for path, _ in reference.leaf_paths(DEFAULTS)}
        assert expected <= listed

    @pytest.mark.parametrize("value,expected", [(None, "`null`"), (True, "`true`"), (False, "`false`"), ("", '`""`'),
                                                 ([], "`[]`"), ({}, "`{}`"), (3, "`3`"), ("a", '`"a"`')])
    def test_formato_de_valores(self, value, expected):
        assert reference._show(value) == expected

    def test_comentarios_en_linea_y_comillas(self):
        assert reference._split_comment('"a # b"   # nota') == ('"a # b"', "nota")
        assert reference._split_comment("  true   # sí") == ("  true", "sí")
        assert reference._split_comment("sin comentario") == ("sin comentario", "")


# ------------------------------------------------------------------------------------------------------ versión
class TestVersion:
    def test_settings_declara_la_version_del_codigo(self):
        assert yaml.safe_load(_read(ROOT / "configs" / "settings.yaml"))["proyecto"]["version_plantilla"] == __version__

    def test_valor_por_defecto_de_version(self):
        assert DEFAULTS["proyecto"]["version_plantilla"] == __version__

    def test_el_historial_empieza_por_la_version_actual(self):
        first = re.search(r"^## (\d+\.\d+\.\d+)", _read(ROOT / "CHANGELOG.md"), re.M)
        assert first and first.group(1) == __version__

    def test_readme_dice_la_version(self):
        assert f"Versión {__version__}" in _read(ROOT / "README.md")

    @pytest.mark.parametrize("name", ["00_indice.md", "10_usar_tus_propios_datos.md", "11_como_extender_la_plantilla.md",
                                      "12_solucion_de_problemas.md", "13_glosario.md", "15_lista_de_comprobacion_windows.md", "16_dashboard_guia_principiante.md"])
    def test_guias_finales_dicen_la_version(self, name):
        assert f"**Versión de la plantilla:** {__version__}" in _read(ROOT / "docs" / name)

    def test_ultima_guia_de_fase_y_ejemplos(self):
        for example in (ROOT / "configs" / "ejemplos").glob("*.yaml"):
            data = yaml.safe_load(_read(example))
            assert data.get("proyecto", {}).get("version_plantilla", __version__) == __version__, example.name


# ------------------------------------------------------------------------------------------------------ índice y enlaces
class TestEnlaces:
    def test_el_indice_nombra_todas_las_guias(self):
        index = _read(ROOT / "docs" / "00_indice.md")
        missing = [p.name for p in DOCS if p.name != "00_indice.md" and p.name not in index]
        assert not missing, f"El índice no menciona: {missing}"

    def test_el_readme_apunta_al_indice(self):
        assert "docs\\00_indice.md" in _read(ROOT / "README.md")

    def test_los_archivos_mencionados_existen(self):
        pattern = re.compile(r"`((?:docs|configs|scripts|tests|preproc|datos[\\/]ejemplos)[\\/][^`\s*<>…]*?\.(?:md|yaml|py|csv|txt))`")
        problems = []
        for path in TEXT_FILES:
            for m in pattern.finditer(_read(path)):
                name = m.group(1)
                if any(token in name for token in PLACEHOLDERS) or name.startswith("datos/entrada"):
                    continue
                if not (ROOT / _rel(name)).exists():
                    problems.append(f"{path.name}: {name}")
        assert not problems, "Archivos mencionados que no existen:\n" + "\n".join(problems)

    def test_los_archivos_de_requirements_mencionados_existen(self):
        for path in TEXT_FILES:
            for name in re.findall(r"requirements[\w-]*\.txt", _read(path)):
                assert (ROOT / name).exists(), f"{path.name}: {name}"

    def test_los_enlaces_de_markdown_a_archivos_existen(self):
        for path in TEXT_FILES:
            for target in re.findall(r"\]\(([^)#\s]+)\)", _read(path)):
                if target.startswith(("http", "mailto")):
                    continue
                assert (path.parent / target).exists(), f"{path.name}: {target}"


# ------------------------------------------------------------------------------------------------------ comandos
class TestComandos:
    COMMAND = re.compile(r"-m preproc(?![\w.])([^`\n]*)")

    def _commands(self):
        for path in TEXT_FILES:
            for line in _read(path).splitlines():
                m = self.COMMAND.search(line)
                if m and not m.group(1).lstrip().startswith(("\"", "'", ")")):   # "python -m preproc" entre comillas = una mención, no un comando
                    yield path.name, m.group(1).strip()

    def test_hay_comandos_que_revisar(self):
        assert len(list(self._commands())) > 15

    def test_los_comandos_se_pueden_interpretar(self):
        parser = build_parser()
        for name, args in self._commands():
            if any(token in args for token in ("[opciones]", "…", "...")):
                continue
            try:
                parser.parse_args(shlex.split(args.replace("\\", "/"), comments=True))
            except SystemExit as exc:  # --version termina con código 0; cualquier otro es un error de uso
                assert exc.code in (0, None), f"{name}: comando inválido: python -m preproc {args}"

    def test_las_configuraciones_de_los_comandos_existen(self):
        for name, args in self._commands():
            for token in re.findall(r"configs[\\/][^\s`\"'#]+\.yaml", args):
                if any(p in token for p in PLACEHOLDERS):
                    continue
                assert (ROOT / _rel(token)).exists(), f"{name}: {token}"


# ------------------------------------------------------------------------------------------------------ YAML de las guías
def _known_paths() -> dict[tuple[str, ...], object]:
    out: dict[tuple[str, ...], object] = {}

    def walk(node: dict, prefix: tuple[str, ...]) -> None:
        for key, value in node.items():
            out[prefix + (key,)] = value
            if isinstance(value, dict) and value:
                walk(value, prefix + (key,))

    walk(DEFAULTS, ())
    for extra in reference.extra_paths():
        out[tuple(extra.split("."))] = None
    return out


KNOWN = _known_paths()


def _unknown_keys(data: dict) -> list[str]:
    """Claves de un fragmento de YAML que no existen en ninguna parte de la configuración."""
    def under(node: object, value: object, trail: tuple[str, ...], bad: list[str]) -> None:
        if not isinstance(value, dict) or not isinstance(node, dict) or not node:
            return  # bloque libre (por_columna, rangos…): lo que hay dentro lo escribe el usuario
        for key, sub in value.items():
            if key not in node and trail + (key,) not in {p[-len(trail) - 1:] for p in KNOWN if len(p) > len(trail)}:
                bad.append(".".join(trail + (key,)))
            elif key in node:
                under(node[key], sub, trail + (key,), bad)

    problems: list[str] = []
    for key, value in data.items():
        candidates = [v for path, v in KNOWN.items() if path[-1] == key]
        if not candidates:
            problems.append(key)
            continue
        best: list[str] | None = None
        for node in candidates:
            bad: list[str] = []
            if isinstance(node, dict) and isinstance(value, dict):
                for sub_key, sub_value in value.items():
                    if node and sub_key not in node and not any(p[-2:] == (key, sub_key) for p in KNOWN):
                        bad.append(f"{key}.{sub_key}")
                    elif sub_key in node:
                        under(node[sub_key], sub_value, (key, sub_key), bad)
            if not bad:
                best = []
                break
            best = bad if best is None or len(bad) < len(best) else best
        problems += best or []
    return problems


class TestYamlDeLasGuias:
    def _blocks(self):
        for path in [ROOT / "README.md", *GUIDES]:
            for i, m in enumerate(re.finditer(r"```yaml\n(.*?)```", _read(path), re.S), 1):
                yield f"{path.name}#{i}", m.group(1)

    def test_hay_ejemplos(self):
        assert len(list(self._blocks())) > 20

    def test_todos_son_yaml_valido(self):
        for label, text in self._blocks():
            try:
                yaml.safe_load(text)
            except yaml.YAMLError as exc:
                pytest.fail(f"{label}: YAML inválido: {exc}")

    def test_las_claves_existen_en_la_configuracion(self):
        problems = []
        for label, text in self._blocks():
            data = yaml.safe_load(text)
            if isinstance(data, dict):
                problems += [f"{label}: {key}" for key in _unknown_keys(data)]
        assert not problems, "Claves que no existen:\n" + "\n".join(problems)

    def test_el_verificador_detecta_una_clave_inventada(self):
        assert _unknown_keys({"limpieza": {"activar": True, "paso_inventado": {}}})
        assert _unknown_keys({"clave_inventada": 1})
        assert not _unknown_keys({"limpieza": {"activar": True, "duplicados": {"activar": True}}})
        assert _unknown_keys({"transformacion": {"activar": True}})          # el bloque se retiró en la 2.0.0
        assert not _unknown_keys({"duplicados": {"activar": True, "subset": ["id"]}})


# ------------------------------------------------------------------------------------------------------ plantilla de inicio
class TestPlantillaDeInicio:
    PATH = ROOT / "configs" / "plantilla_inicio.yaml"

    def test_es_valida_y_tiene_todo_lo_que_cambia_datos_apagado(self):
        from preproc.config.loader import load_settings

        settings = load_settings(self.PATH)
        for key in ("limpieza.activar", "validacion.activar"):
            assert settings.get(key) is False, key

    @pytest.mark.parametrize("sample", ["mixto", "numerico", "categorico", "temporal"])
    def test_corre_con_los_datasets_de_practica_sin_cambiar_nada(self, tmp_path, sample):
        from preproc.core.pipeline import run_pipeline

        cfg = yaml.safe_load(_read(self.PATH))
        cfg["dataset"]["ruta"] = str(ROOT / "datos" / "ejemplos" / f"{sample}.csv")
        cfg["proyecto"]["directorio_salida"] = str(tmp_path / "salidas")
        cfg["reportes"]["graficos"]["activar"] = False
        path = tmp_path / "mi_proyecto.yaml"
        path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        result = run_pipeline(path, base_dir=ROOT)
        assert result.status == "OK", result.message
        files = {p.name for p in result.run_dir.rglob("*") if p.is_file()}
        assert {"deteccion_de_tipos.csv", "diagnostico_inicial.md", "dataset_sin_cambios.csv", "reporte_final.md"} <= files
        assert "dataset_limpio.csv" not in files and "dataset_transformado.csv" not in files

    def test_no_trae_el_bloque_transformacion(self):
        assert "transformacion" not in yaml.safe_load(_read(self.PATH))

    def test_se_menciona_en_el_readme_y_en_la_guia(self):
        assert "plantilla_inicio.yaml" in _read(ROOT / "README.md")
        assert "plantilla_inicio.yaml" in _read(ROOT / "docs" / "10_usar_tus_propios_datos.md")


class TestDashboardDocs:
    """Los comandos del dashboard que aparecen en las guías deben ser válidos y los archivos mencionados, existir."""

    def test_los_comandos_del_dashboard_se_pueden_interpretar(self):
        from preproc.dashboard.__main__ import build_parser as dash_parser

        found = 0
        for path in TEXT_FILES:
            for m in re.finditer(r"python -m preproc\.dashboard([^\n`|]*)", _read(path)):
                args = m.group(1).strip()
                if args.startswith(("\"", "'", ")")):
                    continue
                found += 1
                try:
                    dash_parser().parse_args(shlex.split(args, posix=False))
                except SystemExit as exc:
                    assert exc.code in (0, None), f"{path.name}: comando inválido: python -m preproc.dashboard {args}"
        assert found >= 5

    def test_requirements_del_dashboard(self):
        text = _read(ROOT / "requirements-dashboard.txt")
        assert "streamlit>=1.52" in text and "plotly>=6" in text

    def test_el_bloque_dashboard_esta_en_settings_y_defaults(self):
        settings = yaml.safe_load(_read(ROOT / "configs" / "settings.yaml"))
        assert set(settings["dashboard"]) == set(DEFAULTS["dashboard"])
