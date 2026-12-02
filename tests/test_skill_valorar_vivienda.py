"""Tests del script de la skill valorar-vivienda."""

import importlib.util
from pathlib import Path

import pytest

RUTA = Path(__file__).resolve().parents[1] / ".claude/skills/valorar-vivienda/scripts/valorar.py"
_spec = importlib.util.spec_from_file_location("valorar", RUTA)
valorar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(valorar)


def _datos(**extra):
    datos = {
        "anuncio": {"precio": 170000, "superficie_m2": 80, "estado": "buen estado"},
        "comparables": [
            {"precio": 160000, "superficie_m2": 80},
            {"precio": 168000, "superficie_m2": 80},
            {"precio": 176000, "superficie_m2": 80},
            {"precio": 184000, "superficie_m2": 80},
            {"precio": 192000, "superficie_m2": 80},
        ],
        "gastos": {"itp_pct": 8, "notaria": 900, "registro": 500, "gestoria": 300, "reforma": 0},
        "riesgos": [],
    }
    datos.update(extra)
    return datos


def test_rango_y_ofertas_ordenados():
    r = valorar.valorar(_datos())
    rv, o = r["rango_valor"], r["ofertas"]
    assert rv["bajo"] < rv["central"] < rv["alto"]
    assert rv["central"] == 176000
    assert o["oferta_inicial"] < o["precio_objetivo"] <= o["limite_maximo"] <= 170000


def test_sin_comparables_no_hay_ofertas():
    r = valorar.valorar(_datos(comparables=[{"precio": 1, "superficie_m2": 1}]))
    assert r["rango_valor"] is None and r["ofertas"] is None
    assert r["puntuacion"]["fiabilidad"] == "baja"
    assert any("insuficientes" in a for a in r["avisos"])


def test_gastos_itp_y_no_indicados():
    datos = _datos()
    del datos["gastos"]["notaria"]
    esc = valorar.valorar(datos)["gastos"]["precio_pedido"]
    assert esc["detalle"]["itp"] == 13600
    assert "notaria" in esc["no_indicado"]
    assert esc["coste_total"] == 170000 + 13600 + 500 + 300


def test_obra_nueva_usa_iva():
    datos = _datos()
    datos["anuncio"]["obra_nueva"] = True
    datos["gastos"].update({"iva_pct": 10, "ajd_pct": None})
    esc = valorar.valorar(datos)["gastos"]["precio_pedido"]
    assert esc["detalle"]["iva"] == 17000 and "itp" not in esc["detalle"]
    assert "ajd_pct" in esc["no_indicado"]


def test_riesgos_bajan_puntuacion_y_suben_margen():
    base = valorar.valorar(_datos())
    arriesgado = valorar.valorar(_datos(riesgos=[{"descripcion": "Ocupado", "gravedad": "alta"}]))
    assert arriesgado["puntuacion"]["total"] < base["puntuacion"]["total"]
    assert arriesgado["ofertas"]["margen_pct"] > base["ofertas"]["margen_pct"]
    assert arriesgado["ofertas"]["condiciones_limite"] == ["Ocupado"]


def test_markdown_y_pdf(tmp_path):
    datos = _datos(informe={"resumen": "Prueba"})
    md = valorar.a_markdown(valorar.valorar(datos), datos)
    assert "Oferta inicial" in md and "no es una tasación oficial" in md.lower()
    pytest.importorskip("reportlab")
    ruta = tmp_path / "informe.pdf"
    valorar.a_pdf(md, datos, str(ruta))
    assert ruta.read_bytes().startswith(b"%PDF")
