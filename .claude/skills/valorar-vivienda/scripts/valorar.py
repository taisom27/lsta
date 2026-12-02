#!/usr/bin/env python3
"""Cálculo orientativo de valor y oferta para una vivienda anunciada en España.

Uso:
    python3 valorar.py datos.json            # imprime el informe en Markdown
    python3 valorar.py datos.json --json     # imprime el resultado en JSON
    python3 valorar.py datos.json --pdf x.pdf  # además genera un PDF (necesita reportlab)

No es una tasación oficial. Ver references/metodologia.md.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path

AVISO = (
    "Estimación orientativa basada en el anuncio y en las fuentes indicadas. "
    "No es una tasación oficial ni garantiza el precio real de compraventa."
)
CAMPOS_CLAVE = [
    "precio", "superficie_m2", "habitaciones", "banos", "planta", "ascensor",
    "estado", "ano_construccion", "certificado_energetico",
]


def _num(valor):
    """Devuelve un float o None si el valor no es un número válido."""
    if isinstance(valor, bool) or valor is None:
        return None
    try:
        n = float(valor)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None


def _percentil(valores: list[float], p: float) -> float:
    """Percentil con interpolación lineal (p entre 0 y 1)."""
    datos = sorted(valores)
    k = (len(datos) - 1) * p
    i = math.floor(k)
    j = min(i + 1, len(datos) - 1)
    return datos[i] + (datos[j] - datos[i]) * (k - i)


def _redondear_abajo(x: float, paso: int = 1000) -> int:
    return int(math.floor(x / paso) * paso)


def _redondear(x: float, paso: int = 1000) -> int:
    return int(round(x / paso) * paso)


def euros_m2_comparables(comparables: list[dict]) -> list[float]:
    resultado = []
    for c in comparables or []:
        precio, sup = _num(c.get("precio")), _num(c.get("superficie_m2"))
        if not precio or not sup or precio <= 0 or sup <= 0:
            continue
        ajuste = _num(c.get("ajuste_pct")) or 0.0
        resultado.append(precio / sup * (1 + ajuste / 100))
    return resultado


def rango_valor(anuncio: dict, comparables: list[dict]) -> dict | None:
    sup = _num(anuncio.get("superficie_m2"))
    eur_m2 = euros_m2_comparables(comparables)
    if not sup or sup <= 0 or len(eur_m2) < 3:
        return None
    return {
        "eur_m2_bajo": round(_percentil(eur_m2, 0.25)),
        "eur_m2_central": round(statistics.median(eur_m2)),
        "eur_m2_alto": round(_percentil(eur_m2, 0.75)),
        "bajo": _redondear(_percentil(eur_m2, 0.25) * sup),
        "central": _redondear(statistics.median(eur_m2) * sup),
        "alto": _redondear(_percentil(eur_m2, 0.75) * sup),
        "n_comparables": len(eur_m2),
    }


def _contar_riesgos(riesgos: list[dict]) -> dict:
    cuenta = {"alta": 0, "media": 0, "baja": 0}
    for r in riesgos or []:
        g = str(r.get("gravedad", "")).lower()
        if g in cuenta:
            cuenta[g] += 1
    return cuenta


def margen_negociacion(anuncio: dict, zona: dict, riesgos: list[dict], rango: dict | None) -> float:
    margen = 5.0
    dias = _num(anuncio.get("dias_publicado")) or 0
    rebajas = int(_num(anuncio.get("rebajas")) or 0)
    if dias > 90:
        margen += 2
    margen += min(max(rebajas, 0), 3)
    cuenta = _contar_riesgos(riesgos)
    margen += 3 * cuenta["alta"] + 1 * cuenta["media"]
    tendencia = (zona or {}).get("tendencia")
    if tendencia == "baja":
        margen += 2
    elif tendencia == "sube":
        margen -= 2
    precio = _num(anuncio.get("precio"))
    if rango and precio and precio > rango["alto"]:
        margen += 3
    return max(2.0, min(15.0, margen))


def gastos_compra(precio: float, anuncio: dict, gastos: dict) -> dict:
    """Gastos para un precio dado. Lo que falta se marca como no indicado."""
    gastos = gastos or {}
    detalle: dict[str, float] = {}
    no_indicado: list[str] = []
    obra_nueva = bool(anuncio.get("obra_nueva")) or anuncio.get("estado") == "obra nueva"
    impuestos = ["iva_pct", "ajd_pct"] if obra_nueva else ["itp_pct"]
    for clave in impuestos:
        pct = _num(gastos.get(clave))
        if pct is None:
            no_indicado.append(clave)
        else:
            detalle[clave.replace("_pct", "")] = round(precio * pct / 100)
    comision = _num(gastos.get("comision_pct"))
    if comision:
        detalle["comision"] = round(precio * comision / 100 * 1.21)  # IVA 21 % de la comisión
    for clave in ("notaria", "registro", "gestoria", "reforma"):
        valor = _num(gastos.get(clave))
        if valor is None:
            no_indicado.append(clave)
        else:
            detalle[clave] = round(valor)
    total_gastos = sum(detalle.values())
    return {
        "precio": round(precio),
        "detalle": detalle,
        "total_gastos": total_gastos,
        "coste_total": round(precio + total_gastos),
        "no_indicado": no_indicado,
    }


def puntuacion(anuncio: dict, rango: dict | None, riesgos: list[dict]) -> dict:
    precio = _num(anuncio.get("precio"))
    if rango and precio:
        diff = (precio - rango["central"]) / rango["central"]
        p_precio = 40 * max(0.0, min(1.0, 0.5 - diff * 2.5))
    else:
        p_precio = 0.0
    cuenta = _contar_riesgos(riesgos)
    p_riesgos = max(0, 25 - 8 * cuenta["alta"] - 4 * cuenta["media"] - cuenta["baja"])
    n = rango["n_comparables"] if rango else 0
    p_comp = 8 if n >= 5 else 5 if n >= 3 else 0
    presentes = sum(1 for c in CAMPOS_CLAVE if anuncio.get(c) not in (None, ""))
    p_datos = p_comp + 7 * presentes / len(CAMPOS_CLAVE)
    dias = _num(anuncio.get("dias_publicado")) or 0
    rebajas = int(_num(anuncio.get("rebajas")) or 0)
    p_neg = 5 + (7 if dias > 90 else 0) + min(4 * max(rebajas, 0), 8)
    total = round(p_precio + p_riesgos + p_datos + p_neg)
    return {
        "total": max(0, min(100, total)),
        "precio_vs_valor": round(p_precio, 1),
        "riesgos": p_riesgos,
        "calidad_datos": round(p_datos, 1),
        "negociacion": p_neg,
        "fiabilidad": "baja" if not rango else ("media" if n < 5 else "aceptable"),
    }


def valorar(datos: dict) -> dict:
    anuncio = datos.get("anuncio") or {}
    comparables = datos.get("comparables") or []
    zona = datos.get("zona") or {}
    riesgos = datos.get("riesgos") or []
    gastos = datos.get("gastos") or {}
    precio = _num(anuncio.get("precio"))
    avisos: list[str] = []

    rango = rango_valor(anuncio, comparables)
    if not rango:
        avisos.append(
            "Datos insuficientes para un rango de valor (hacen falta superficie y al menos "
            "3 comparables válidos). No se calculan ofertas."
        )
    margen = margen_negociacion(anuncio, zona, riesgos, rango)

    ofertas = None
    if rango and precio:
        ref = min(precio, rango["central"])
        ofertas = {
            "margen_pct": margen,
            "oferta_inicial": _redondear_abajo(ref * (1 - margen / 100)),
            "precio_objetivo": _redondear(ref * (1 - margen / 200)),
            "limite_maximo": _redondear_abajo(min(precio, rango["alto"])),
            "condiciones_limite": [
                r.get("descripcion", "") for r in riesgos
                if str(r.get("gravedad", "")).lower() in ("alta", "media")
            ],
        }

    escenarios = {}
    if precio:
        escenarios["precio_pedido"] = gastos_compra(precio, anuncio, gastos)
    if ofertas:
        escenarios["precio_objetivo"] = gastos_compra(ofertas["precio_objetivo"], anuncio, gastos)
        escenarios["limite_maximo"] = gastos_compra(ofertas["limite_maximo"], anuncio, gastos)
    faltan = next(iter(escenarios.values()), {}).get("no_indicado", [])
    if faltan:
        avisos.append("Gastos no indicados (no incluidos en el total): " + ", ".join(faltan))

    faltan_campos = [c for c in CAMPOS_CLAVE if anuncio.get(c) in (None, "")]
    if faltan_campos:
        avisos.append("El anuncio no indica: " + ", ".join(faltan_campos))

    return {
        "anuncio": anuncio,
        "rango_valor": rango,
        "ofertas": ofertas,
        "gastos": escenarios,
        "puntuacion": puntuacion(anuncio, rango, riesgos),
        "riesgos": riesgos,
        "avisos": avisos,
        "aviso_legal": AVISO,
    }


def _eur(x) -> str:
    return "—" if x is None else f"{int(round(x)):,} €".replace(",", ".")


def a_markdown(r: dict, datos: dict | None = None) -> str:
    a = r["anuncio"]
    lineas = [f"# Valoración: {a.get('titulo') or 'vivienda'}", ""]
    if a.get("url"):
        lineas += [f"Anuncio: {a['url']}", ""]
    p = r["puntuacion"]
    lineas += [
        f"**Puntuación: {p['total']}/100** (fiabilidad {p['fiabilidad']}) · "
        f"precio {p['precio_vs_valor']}/40 · riesgos {p['riesgos']}/25 · "
        f"datos {p['calidad_datos']}/15 · negociación {p['negociacion']}/20",
        "",
        f"Precio pedido: {_eur(_num(a.get('precio')))} · Superficie: {a.get('superficie_m2') or '—'} m²",
        "",
    ]
    rv = r["rango_valor"]
    if rv:
        lineas += [
            "## Rango de valor orientativo",
            f"- Bajo: {_eur(rv['bajo'])} ({rv['eur_m2_bajo']} €/m²)",
            f"- Central: {_eur(rv['central'])} ({rv['eur_m2_central']} €/m²)",
            f"- Alto: {_eur(rv['alto'])} ({rv['eur_m2_alto']} €/m²)",
            f"- Comparables usados: {rv['n_comparables']}",
            "",
        ]
    o = r["ofertas"]
    if o:
        lineas += [
            "## Oferta",
            f"- Oferta inicial: **{_eur(o['oferta_inicial'])}** (margen {o['margen_pct']:.0f} %)",
            f"- Precio objetivo: **{_eur(o['precio_objetivo'])}**",
            f"- Límite máximo: **{_eur(o['limite_maximo'])}**",
        ]
        if o["condiciones_limite"]:
            lineas.append("  - Condicionado a aclarar: " + "; ".join(o["condiciones_limite"]))
        lineas.append("")
    if r["gastos"]:
        lineas += ["## Gastos de compra", "", "| Concepto | " + " | ".join(r["gastos"]) + " |",
                   "|---|" + "---|" * len(r["gastos"])]
        conceptos = []
        for esc in r["gastos"].values():
            for k in esc["detalle"]:
                if k not in conceptos:
                    conceptos.append(k)
        filas = [("precio", "Precio")] + [(k, k.upper() if len(k) <= 3 else k.capitalize()) for k in conceptos]
        for clave, nombre in filas:
            vals = [esc["precio"] if clave == "precio" else esc["detalle"].get(clave) for esc in r["gastos"].values()]
            lineas.append(f"| {nombre} | " + " | ".join(_eur(v) for v in vals) + " |")
        lineas.append("| **Coste total** | " + " | ".join(
            f"**{_eur(esc['coste_total'])}**" for esc in r["gastos"].values()) + " |")
        lineas.append("")
    if r["riesgos"]:
        lineas += ["## Riesgos"] + [f"- [{x.get('gravedad', '?')}] {x.get('descripcion', '')}" for x in r["riesgos"]] + [""]
    if datos and datos.get("comparables"):
        lineas += ["## Comparables", "", "| Precio | m² | €/m² (sin ajuste) | Ajuste | Fuente |", "|---|---|---|---|---|"]
        for c in datos["comparables"]:
            pr, su = _num(c.get("precio")), _num(c.get("superficie_m2"))
            em = round(pr / su) if pr and su else None
            lineas.append(f"| {_eur(pr)} | {su or '—'} | {em or '—'} | {c.get('ajuste_pct') or 0} % | "
                          f"{c.get('url') or '—'} {c.get('fecha') or ''} |")
        lineas.append("")
    if r["avisos"]:
        lineas += ["## Avisos"] + [f"- {x}" for x in r["avisos"]] + [""]
    lineas += [f"_{r['aviso_legal']}_", ""]
    return "\n".join(lineas)


def a_pdf(markdown: str, datos: dict, ruta: str) -> None:
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    except ImportError:
        sys.exit("Falta reportlab: instala con 'pip install reportlab' o usa el informe en Markdown.")
    from xml.sax.saxutils import escape

    estilos = getSampleStyleSheet()
    historia = []
    extra = (datos or {}).get("informe") or {}
    secciones_extra = [(k.capitalize(), v) for k, v in extra.items() if v]
    for linea in markdown.splitlines():
        texto = escape(linea).replace("**", "")
        if linea.startswith("# "):
            historia.append(Paragraph(texto[2:], estilos["Title"]))
        elif linea.startswith("## "):
            historia.append(Paragraph(texto[3:], estilos["Heading2"]))
        elif linea.startswith("|---"):
            continue
        elif linea.strip():
            historia.append(Paragraph(texto.replace("|", " · ").strip(" ·"), estilos["BodyText"]))
        else:
            historia.append(Spacer(1, 6))
    for titulo, valor in secciones_extra:
        historia.append(Paragraph(escape(titulo), estilos["Heading2"]))
        valores = valor if isinstance(valor, list) else [valor]
        for v in valores:
            historia.append(Paragraph(escape(str(v)), estilos["BodyText"]))
    SimpleDocTemplate(ruta, pagesize=A4, title="Valoración de vivienda").build(historia)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Valoración orientativa de una vivienda anunciada.")
    parser.add_argument("datos", help="JSON con anuncio, comparables, gastos y riesgos")
    parser.add_argument("--json", action="store_true", help="salida en JSON")
    parser.add_argument("--pdf", help="ruta del PDF a generar")
    args = parser.parse_args(argv)

    datos = json.loads(Path(args.datos).read_text(encoding="utf-8"))
    resultado = valorar(datos)
    md = a_markdown(resultado, datos)
    print(json.dumps(resultado, ensure_ascii=False, indent=2) if args.json else md)
    if args.pdf:
        a_pdf(md, datos, args.pdf)
        print(f"\nPDF generado: {args.pdf}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
