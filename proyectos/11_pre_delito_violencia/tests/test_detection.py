"""Pruebas de la detección automática de tipos (Fase 3)."""

from __future__ import annotations

import copy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from preproc.config.loader import load_settings
from preproc.core.transform_log import TransformLog
from preproc.detection import roles as R
from preproc.detection.type_detector import (
    DetectionParams,
    detect_column,
    detect_types,
    normalize_label,
    normalize_name,
)
from preproc.io.readers import load_dataset
from preproc.utils.errors import ConfigError

from conftest import PROJECT_ROOT, write_yaml

P = DetectionParams()
N = 300  # filas de los datasets de prueba: suficientes para que las proporciones sean estables


def _role(series: pd.Series, name: str, params: DetectionParams = P, **kw) -> tuple[str, str]:
    decision, _ = detect_column(series, name, params, **kw)
    return decision.role, decision.subtype


@pytest.fixture
def rng():
    return np.random.default_rng(7)


# --------------------------------------------------------------------------
# Casos de la tabla del enunciado
# --------------------------------------------------------------------------
class TestCasosDelEnunciado:
    def test_edad_es_numerica(self, rng):
        assert _role(pd.Series(rng.integers(18, 80, N)), "Edad")[0] == R.NUMERIC

    def test_salario_es_numerica(self, rng):
        assert _role(pd.Series(rng.normal(3000, 800, N).round(2)), "Salario")[0] == R.NUMERIC

    def test_codigo_departamento_es_categorica_aunque_sean_numeros(self, rng):
        s = pd.Series(rng.integers(1, 10, N))
        assert _role(s, "Código_departamento") == (R.CATEGORICAL, "codigo")

    def test_id_cliente_es_identificadora(self):
        assert _role(pd.Series(range(5001, 5001 + N)), "ID_cliente")[0] == R.IDENTIFIER

    def test_fecha_venta_es_temporal(self):
        s = pd.Series(pd.date_range("2026-01-01", periods=N).strftime("%Y-%m-%d"))
        assert _role(s, "Fecha_venta") == (R.TEMPORAL, "fecha_texto")


# --------------------------------------------------------------------------
# Regla central: tener dígitos NO basta para ser numérica
# --------------------------------------------------------------------------
class TestNumerosQueNoSonCantidades:
    def test_codigo_con_ceros_a_la_izquierda_no_es_numerico(self, rng):
        s = pd.Series(rng.choice(["01", "02", "03", "10"], N))
        role, sub = _role(s, "zona")
        assert (role, sub) == (R.CATEGORICAL, "codigo_con_ceros")

    def test_codigo_postal_en_texto_es_categorico_por_el_nombre(self, rng):
        s = pd.Series(rng.choice(["1000", "2000", "3000"], N))
        assert _role(s, "codigo_postal")[0] == R.CATEGORICAL

    def test_texto_100_por_ciento_numerico_es_numerica(self, rng):
        s = pd.Series(rng.normal(100, 20, N).round(2).astype(str))
        assert _role(s, "monto") == (R.NUMERIC, "numerica_guardada_como_texto")

    def test_texto_casi_numerico_pide_revision(self, rng):
        values = rng.normal(100, 20, N).round(2).astype(str)
        values[:5] = "N/D"
        role, sub = _role(pd.Series(values), "monto")
        assert (role, sub) == (R.MANUAL_REVIEW, "texto_casi_numerico")

    def test_texto_infinito_escrito_no_cuenta_como_numero(self, rng):
        values = rng.normal(100, 20, N).round(2).astype(str)
        values[:40] = "inf"
        assert _role(pd.Series(values), "x")[0] == R.MANUAL_REVIEW

    def test_leer_como_texto_evita_clasificar_como_numerica(self, rng):
        s = pd.Series(rng.choice(["15", "27", "33"], N))
        assert _role(s, "grupo")[0] == R.NUMERIC
        assert _role(s, "grupo", force_text=True)[0] == R.CATEGORICAL

    def test_enteros_con_pocos_valores_son_ambiguos(self, rng):
        role, sub = _role(pd.Series(rng.integers(1, 6, N)), "calificacion")
        assert (role, sub) == (R.MANUAL_REVIEW, "entero_pocos_valores")

    def test_entero_binario_01_es_categorico(self, rng):
        assert _role(pd.Series(rng.integers(0, 2, N)), "compro") == (R.CATEGORICAL, "binaria")

    def test_binaria_con_nulos_guardada_como_float(self, rng):
        s = pd.Series(rng.integers(0, 2, N).astype(float))
        s.iloc[:10] = np.nan
        assert _role(s, "compro") == (R.CATEGORICAL, "binaria")

    def test_enteros_todos_distintos_sin_nombre_de_id_son_ambiguos(self):
        assert _role(pd.Series(range(1000, 1000 + N)), "numero")[0] == R.MANUAL_REVIEW

    def test_decimales_todos_distintos_siguen_siendo_numericos(self, rng):
        assert _role(pd.Series(rng.random(N)), "ratio")[0] == R.NUMERIC

    def test_float_con_nulos_pero_enteros_es_entera(self, rng):
        s = pd.Series(rng.integers(18, 90, N).astype(float))
        s.iloc[:20] = np.nan
        assert _role(s, "edad") == (R.NUMERIC, "entera")


# --------------------------------------------------------------------------
# Identificadores y códigos (por nombre + repetición)
# --------------------------------------------------------------------------
class TestIdentificadoresYCodigos:
    def test_id_con_muchas_repeticiones_no_se_decide_solo(self, rng):
        s = pd.Series(rng.integers(1, 200, 1000))  # 199 valores, se repiten mucho
        role, sub = _role(s, "id_cliente")
        assert (role, sub) == (R.MANUAL_REVIEW, "codigo_muchos_valores")

    def test_id_con_pocos_valores_es_clave_repetida_categorica(self, rng):
        s = pd.Series(rng.integers(1, 8, N))
        assert _role(s, "id_departamento") == (R.CATEGORICAL, "clave_repetida")

    def test_codigo_con_casi_todos_los_valores_distintos_identifica_filas(self):
        s = pd.Series([f"A{i:04d}" for i in range(N)])
        assert _role(s, "codigo_producto") == (R.IDENTIFIER, "codigo_unico")
        assert _role(pd.Series(range(N)), "codigo_producto") == (R.IDENTIFIER, "codigo_unico")

    def test_id_de_texto_unico(self):
        s = pd.Series([f"C-{i:05d}" for i in range(N)])
        assert _role(s, "cliente_id")[0] == R.IDENTIFIER

    def test_nombre_con_id_dentro_de_otra_palabra_no_cuenta(self, rng):
        # "ancho_ideal" contiene "id" pero no como palabra separada.
        assert _role(pd.Series(rng.normal(10, 2, N)), "ancho_ideal")[0] == R.NUMERIC

    def test_texto_todo_distinto_sin_nombre_de_id_es_ambiguo(self):
        s = pd.Series([f"persona numero {i}" for i in range(N)])
        assert _role(s, "descripcion") == (R.MANUAL_REVIEW, "todos_distintos")

    def test_nombres_con_tildes_y_mayusculas(self):
        assert normalize_name("Código Departamento") == "codigo_departamento"
        assert normalize_name("  ID-Cliente ") == "id_cliente"
        assert normalize_name("AÑO") == "ano"

    def test_patrones_configurables(self, rng):
        custom = DetectionParams(patrones_identificador=(r"^nro",))
        assert _role(pd.Series(range(N)), "nro_factura", custom)[0] == R.IDENTIFIER
        assert _role(pd.Series(range(N)), "id_factura", custom)[0] == R.MANUAL_REVIEW  # 'id' ya no es patrón


# --------------------------------------------------------------------------
# Fechas
# --------------------------------------------------------------------------
class TestFechas:
    def _dates(self, n=200):
        return pd.Series(pd.date_range("2026-01-01", periods=n).strftime("%Y-%m-%d"))

    def test_fecha_real_datetime(self):
        s = pd.Series(pd.date_range("2026-01-01", periods=50))
        assert _role(s, "f") == (R.TEMPORAL, "fecha")

    def test_fecha_hora_real(self):
        s = pd.Series(pd.date_range("2026-01-01 08:30", periods=50, freq="h"))
        assert _role(s, "f") == (R.TEMPORAL, "fecha_hora")

    def test_fechas_en_texto_con_pocos_errores_siguen_siendo_temporales(self):
        s = self._dates()
        s.iloc[:5] = "2026-13-45"  # 2.5 % inválidas
        decision, _ = detect_column(s, "fecha", P)
        assert decision.role == R.TEMPORAL and decision.date_format == "%Y-%m-%d"

    def test_fechas_con_muchos_errores_piden_revision(self):
        s = self._dates()
        s.iloc[:60] = "no sé"  # 30 % inválidas
        assert _role(s, "fecha") == (R.MANUAL_REVIEW, "fechas_parciales")

    def test_formato_no_configurado_no_se_adivina(self):
        s = pd.Series(pd.date_range("2026-01-01", periods=N).strftime("%d.%m.%Y"))
        assert _role(s, "fecha")[0] != R.TEMPORAL

    def test_formato_nuevo_se_reconoce_si_se_configura(self):
        s = pd.Series(pd.date_range("2026-01-01", periods=N).strftime("%d.%m.%Y"))
        custom = DetectionParams(formatos_fecha=("%d.%m.%Y",))
        assert _role(s, "fecha", custom)[0] == R.TEMPORAL

    def test_no_confunde_dd_mm_con_mm_dd_si_solo_se_configura_uno(self):
        # 25/12/2026 solo es válida como día/mes/año.
        s = pd.Series(["25/12/2026", "13/01/2026", "31/03/2026"] * 50)
        decision, _ = detect_column(s, "f", P)
        assert decision.date_format == "%d/%m/%Y"

    @pytest.mark.parametrize("name, values, expected", [
        ("mes", [1, 6, 12, 3], R.TEMPORAL),
        ("anio", [2024, 2025, 2026, 2023], R.TEMPORAL),
        ("dia_semana", [0, 3, 6, 5], R.TEMPORAL),
        ("mes", [1, 6, 13, 3], R.MANUAL_REVIEW),  # 13 no es un mes
    ])
    def test_componentes_de_fecha(self, name, values, expected):
        s = pd.Series(np.resize(values, N))
        assert _role(s, name)[0] == expected

    def test_componente_que_no_es_fecha_por_el_nombre(self, rng):
        # "mesa" no es "mes".
        assert _role(pd.Series(rng.integers(1, 100, N)), "mesa")[0] == R.NUMERIC


# --------------------------------------------------------------------------
# Categóricas: cardinalidad sobre valores NORMALIZADOS
# --------------------------------------------------------------------------
class TestCategoricas:
    def test_etiquetas_con_distinta_escritura_cuentan_como_una(self, rng):
        s = pd.Series(rng.choice(["La Paz", "la paz", "LA PAZ", "La Paz ", "Oruro", "ORURO", "Potosí"], N))
        decision, stats = detect_column(s, "departamento", P)
        assert decision.role == R.CATEGORICAL
        assert stats["n_unicos"] == 7 and stats["n_unicos_normalizados"] == 3
        assert "categorías reales" in decision.note

    def test_normalize_label(self):
        assert normalize_label("  La   PAZ ") == "la paz"

    def test_dos_categorias_es_binaria(self, rng):
        assert _role(pd.Series(rng.choice(["Sí", "No"], N)), "activo") == (R.CATEGORICAL, "binaria")

    def test_alta_cardinalidad(self, rng):
        s = pd.Series([f"P{i % 40}" for i in range(400)])
        assert _role(s, "producto") == (R.CATEGORICAL, "alta_cardinalidad")

    def test_texto_libre_se_deja_en_revision(self, rng):
        s = pd.Series([f"comentario {i % 450}" for i in range(500)])
        assert _role(s, "comentario")[0] == R.MANUAL_REVIEW

    def test_muchas_categorias_en_pocas_filas_no_se_acepta(self):
        s = pd.Series([f"cat{i}" for i in range(20)] * 1)[:20]
        s = pd.Series(list(s) + list(s[:5]))  # 20 categorías en 25 filas
        assert _role(s, "x")[0] == R.MANUAL_REVIEW

    def test_category_dtype(self, rng):
        s = pd.Series(rng.choice(["a", "b", "c"], N)).astype("category")
        assert _role(s, "tipo")[0] == R.CATEGORICAL

    def test_bool(self, rng):
        assert _role(pd.Series(rng.choice([True, False], N)), "activo") == (R.CATEGORICAL, "binaria")

    def test_tipos_mezclados_en_object_no_rompen(self):
        s = pd.Series([1, "a", 2.5, None, "b"] * 40, dtype=object)
        role, _ = _role(s, "mezcla")
        assert role in (R.CATEGORICAL, R.MANUAL_REVIEW)

    def test_textos_vacios_cuentan_como_ausentes(self):
        s = pd.Series(["a", "b", " ", "", "a", "b"] * 30)
        _, stats = detect_column(s, "x", P)
        assert stats["n_filas_no_nulas"] == 120 and stats["n_unicos"] == 2


# --------------------------------------------------------------------------
# Vacías, constantes, infinitos
# --------------------------------------------------------------------------
class TestCasosLimite:
    def test_todo_nulo(self):
        assert _role(pd.Series([None] * 50, dtype="float64"), "x") == (R.MANUAL_REVIEW, "todo_nulo")

    def test_constante(self):
        assert _role(pd.Series([1] * 50), "version") == (R.MANUAL_REVIEW, "constante")

    def test_solo_infinitos(self):
        s = pd.Series([np.inf, -np.inf] * 20)
        assert _role(s, "x")[0] == R.MANUAL_REVIEW

    def test_infinitos_aislados_no_cambian_la_clasificacion(self, rng):
        s = pd.Series(rng.normal(50, 10, N).round(2))
        s.iloc[0] = np.inf
        assert _role(s, "indice")[0] == R.NUMERIC

    def test_serie_vacia(self):
        assert _role(pd.Series([], dtype="float64"), "x")[0] == R.MANUAL_REVIEW

    def test_no_modifica_la_serie(self, rng):
        s = pd.Series(rng.choice(["a ", "A", "b"], N))
        before = s.copy()
        detect_column(s, "x", P)
        pd.testing.assert_series_equal(s, before)

    def test_muestreo_es_determinista(self):
        s = pd.Series(pd.date_range("2000-01-01", periods=30000, freq="h").strftime("%Y-%m-%d %H:%M:%S"))
        small = DetectionParams(max_filas_muestra=500)
        a = detect_column(s, "f", small)[0]
        b = detect_column(s, "f", small)[0]
        assert a == b and a.role == R.TEMPORAL


# --------------------------------------------------------------------------
# Dataset completo: lo manual manda
# --------------------------------------------------------------------------
def _settings(tmp_path: Path, df: pd.DataFrame, variables=None, dataset=None, deteccion=None):
    (tmp_path / "datos").mkdir(exist_ok=True)
    (tmp_path / "datos" / "d.csv").write_text(df.to_csv(index=False), encoding="utf-8")
    cfg = {
        "dataset": {"ruta": "datos/d.csv", **(dataset or {})},
        "variables": variables or {},
        "deteccion": deteccion or {},
    }
    return load_settings(write_yaml(tmp_path / "s.yaml", cfg), base_dir=tmp_path)


class TestDatasetCompleto:
    @pytest.fixture
    def df(self, rng):
        return pd.DataFrame({
            "id_cliente": range(N),
            "edad": rng.integers(18, 80, N),
            "departamento": rng.choice(["La Paz", "Oruro", "Potosí"], N),
            "fecha": pd.date_range("2026-01-01", periods=N).strftime("%Y-%m-%d"),
        })

    def test_automatico_sin_listas(self, tmp_path, df):
        rep = detect_types(df, _settings(tmp_path, df))
        roles = dict(zip(rep["columna"], rep["rol"]))
        assert roles == {"id_cliente": R.IDENTIFIER, "edad": R.NUMERIC, "departamento": R.CATEGORICAL, "fecha": R.TEMPORAL}
        assert set(rep["origen"]) == {"automatico"}

    def test_lo_manual_gana_y_se_anota_la_diferencia(self, tmp_path, df):
        s = _settings(tmp_path, df, variables={"categoricas": ["edad"]})
        rep = detect_types(df, s).set_index("columna")
        assert rep.at["edad", "rol"] == R.CATEGORICAL and rep.at["edad", "origen"] == "manual"
        assert rep.at["edad", "sugerencia_automatica"] == R.NUMERIC
        assert "Se respeta tu configuración" in rep.at["edad", "observacion"]
        assert rep.at["departamento", "origen"] == "automatico"

    def test_identificadores_del_dataset_cuentan_como_manual(self, tmp_path, df):
        s = _settings(tmp_path, df, dataset={"identificadores": ["edad"]})
        rep = detect_types(df, s).set_index("columna")
        assert rep.at["edad", "rol"] == R.IDENTIFIER and rep.at["edad", "origen"] == "manual"

    def test_revision_manual_explicita_se_respeta(self, tmp_path, df):
        s = _settings(tmp_path, df, variables={"revision_manual": ["edad"]})
        assert detect_types(df, s).set_index("columna").at["edad", "rol"] == R.MANUAL_REVIEW

    def test_umbral_configurable_cambia_el_resultado(self, tmp_path, df):
        # Con solo 2 categorías permitidas, 'departamento' (3) ya no es "baja cardinalidad".
        s = _settings(tmp_path, df, deteccion={"max_categorias_absolutas": 2, "max_categorias_alta_cardinalidad": 2})
        assert detect_types(df, s).set_index("columna").at["departamento", "rol"] == R.MANUAL_REVIEW

    def test_leer_como_texto_se_respeta(self, tmp_path, rng):
        df = pd.DataFrame({"grupo": rng.choice([15, 27, 33], N)})
        s = _settings(tmp_path, df, dataset={"leer_como_texto": ["grupo"]})
        loaded = load_dataset(s, TransformLog()).df
        assert detect_types(loaded, s).at[0, "rol"] == R.CATEGORICAL

    def test_el_reporte_tiene_todas_las_columnas_y_ninguna_fila_de_mas(self, tmp_path, df):
        rep = detect_types(df, _settings(tmp_path, df))
        assert rep["columna"].tolist() == list(df.columns)
        assert {"rol", "origen", "subtipo", "criterio", "sugerencia_automatica", "formato_fecha"} <= set(rep.columns)

    def test_no_modifica_el_dataframe(self, tmp_path, df):
        before = df.copy(deep=True)
        detect_types(df, _settings(tmp_path, df))
        pd.testing.assert_frame_equal(df, before)


# --------------------------------------------------------------------------
# Los 4 datasets de ejemplo, SIN listas manuales: resultados esperables
# --------------------------------------------------------------------------
EXPECTED = {
    "numerico": {
        "id_registro": R.IDENTIFIER, "edad": R.NUMERIC, "salario": R.NUMERIC, "ingresos_mensuales": R.NUMERIC,
        "gastos_mensuales": R.NUMERIC, "temperatura": R.NUMERIC, "porcentaje_avance": R.NUMERIC,
        "cantidad_unidades": R.NUMERIC, "version_sistema": R.MANUAL_REVIEW, "monto_texto": R.MANUAL_REVIEW,
        "indice_ratio": R.NUMERIC,
    },
    "categorico": {
        "id_cliente": R.IDENTIFIER, "genero": R.CATEGORICAL, "departamento": R.CATEGORICAL,
        "codigo_departamento": R.CATEGORICAL, "municipio": R.CATEGORICAL, "estado_civil": R.CATEGORICAL,
        "nivel_educativo": R.CATEGORICAL, "es_activo": R.CATEGORICAL, "tipo_producto": R.CATEGORICAL,
        "categoria_cliente": R.CATEGORICAL, "estado_transaccion": R.CATEGORICAL,
    },
    "temporal": {
        "fecha": R.TEMPORAL, "sucursal": R.CATEGORICAL, "ventas_diarias": R.NUMERIC,
        "transacciones": R.NUMERIC, "fecha_hora": R.TEMPORAL,
    },
    "mixto": {
        "id_venta": R.IDENTIFIER, "fecha_venta": R.TEMPORAL, "sucursal": R.CATEGORICAL, "departamento": R.CATEGORICAL,
        "codigo_departamento": R.CATEGORICAL, "producto": R.CATEGORICAL, "categoria_producto": R.CATEGORICAL,
        "cantidad": R.NUMERIC, "precio_unitario": R.NUMERIC,
        "descuento_pct": R.MANUAL_REVIEW,  # pocos enteros distintos (0, 5, 10…): puede ser cantidad o categoría
        "monto_total": R.NUMERIC, "edad_cliente": R.NUMERIC, "genero": R.CATEGORICAL, "estado_transaccion": R.CATEGORICAL,
    },
}


@pytest.mark.parametrize("name", list(EXPECTED))
def test_datasets_de_ejemplo_deteccion_automatica(tmp_path, name):
    data = yaml.safe_load((PROJECT_ROOT / "configs" / "ejemplos" / f"{name}.yaml").read_text(encoding="utf-8"))
    data = copy.deepcopy(data)
    data["variables"] = {k: [] for k in R.YAML_KEY_TO_ROLE}
    data.setdefault("dataset", {})["identificadores"] = []
    data["dataset"]["ruta"] = str(PROJECT_ROOT / data["dataset"]["ruta"])
    settings = load_settings(write_yaml(tmp_path / "c.yaml", data), base_dir=tmp_path)
    df = load_dataset(settings, TransformLog()).df
    rep = detect_types(df, settings)
    assert dict(zip(rep["columna"], rep["rol"])) == EXPECTED[name]


def test_mixto_marca_las_escrituras_inconsistentes_de_departamento(tmp_path):
    data = yaml.safe_load((PROJECT_ROOT / "configs" / "ejemplos" / "mixto.yaml").read_text(encoding="utf-8"))
    data["dataset"]["ruta"] = str(PROJECT_ROOT / data["dataset"]["ruta"])
    settings = load_settings(write_yaml(tmp_path / "c.yaml", data), base_dir=tmp_path)
    df = load_dataset(settings, TransformLog()).df
    row = detect_types(df, settings).set_index("columna").loc["departamento"]
    assert row["n_unicos"] > row["n_unicos_normalizados"] and "categorías reales" in row["observacion"]


# --------------------------------------------------------------------------
# Validación de la configuración de detección
# --------------------------------------------------------------------------
class TestConfigDeteccion:
    def _check(self, tmp_path, deteccion):
        return load_settings(write_yaml(tmp_path / "s.yaml", {"dataset": {"ruta": "x.csv"}, "deteccion": deteccion}),
                             base_dir=tmp_path)

    @pytest.mark.parametrize("deteccion, fragment", [
        ({"patrones_identificador": ["(sin cerrar"]}, "expresión regular válida"),
        ({"patrones_codigo": ["[a-"]}, "expresión regular válida"),
        ({"formatos_fecha": ["YYYY-MM-DD"]}, "formato de fecha"),
        ({"min_proporcion_fechas_validas": 1.5}, "menor o igual a 1"),
        ({"min_proporcion_fechas_validas": 0.3}, "mayor que 0.5"),
        ({"max_proporcion_unicos_categorica": "mucho"}, "debe ser un número"),
        ({"max_proporcion_unicos_categorica": True}, "debe ser un número"),
        ({"max_categorias_absolutas": 0}, "mayor o igual a 1"),
        ({"max_categorias_absolutas": 2.5}, "número entero"),
        ({"max_categorias_absolutas": 50, "max_categorias_alta_cardinalidad": 20}, "no puede ser menor"),
        ({"max_filas_muestra": 10}, "mayor o igual a 100"),
        ({"activar": "si"}, "true o false"),
        ({"max_categorias_absoluta": 30}, "¿Quisiste decir 'max_categorias_absolutas'?"),
    ])
    def test_valores_invalidos_se_rechazan_con_mensaje_claro(self, tmp_path, deteccion, fragment):
        with pytest.raises(ConfigError) as exc:
            self._check(tmp_path, deteccion)
        assert fragment in str(exc.value)

    def test_se_reportan_todos_los_problemas_juntos(self, tmp_path):
        with pytest.raises(ConfigError) as exc:
            self._check(tmp_path, {"patrones_codigo": ["("], "formatos_fecha": ["x"], "max_filas_muestra": 1})
        assert len(exc.value.problems) == 3

    def test_enteros_son_validos_como_proporcion(self, tmp_path):
        s = self._check(tmp_path, {"max_proporcion_unicos_categorica": 1, "min_proporcion_fechas_validas": 1})
        assert s.get("deteccion.max_proporcion_unicos_categorica") == 1

    def test_otros_valores_por_defecto_se_conservan(self, tmp_path):
        s = self._check(tmp_path, {"max_categorias_absolutas": 12})
        assert s.get("deteccion.max_unicos_entero_ambiguo") == 10 and s.get("deteccion.max_categorias_absolutas") == 12
