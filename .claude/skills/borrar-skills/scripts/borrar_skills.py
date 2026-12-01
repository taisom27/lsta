#!/usr/bin/env python3
"""Lista, borra y restaura skills de Claude Code.

Ámbitos que se pueden borrar:
  personal  -> ~/.claude/skills/<nombre>/        (todas tus sesiones)
  proyecto  -> <proyecto>/.claude/skills/<nombre>/ (solo este repositorio)

Las skills de plugins (~/.claude/plugins/) se muestran pero NO se borran aquí:
pertenecen al plugin y se quitan con `claude plugin uninstall <plugin>@<marketplace>`.
Las skills de la cuenta de claude.ai (~/.claude/skills/synced/) también se muestran
pero no se borran: se sincronizan desde claude.ai y volverían; se quitan allí.

Borrar no destruye nada: la carpeta se mueve a la papelera
(~/.claude/papelera-skills/) y se puede recuperar con `restaurar`.

Uso:
  borrar_skills.py listar [--todas]                 # --todas incluye las de plugins
  borrar_skills.py borrar <nombre> [--ambito personal|proyecto] [--si]
  borrar_skills.py papelera                         # qué hay en la papelera
  borrar_skills.py restaurar <nombre> [--ambito personal|proyecto]
  borrar_skills.py vaciar [--si]                    # borra la papelera para siempre
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

NOMBRE_VALIDO = re.compile(r"^[\w.-]+$")


# ---------- rutas ----------

def claude_home() -> Path:
    return Path(os.environ.get("CLAUDE_HOME") or Path.home() / ".claude")


def raiz_proyecto() -> Path | None:
    raiz = os.environ.get("CLAUDE_PROJECT_DIR")
    if raiz:
        return Path(raiz)
    try:
        salida = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True
        ).stdout.strip()
        return Path(salida) if salida else None
    except (OSError, subprocess.CalledProcessError):
        return None


def carpetas_ambito() -> dict[str, Path]:
    carpetas = {"personal": claude_home() / "skills"}
    raiz = raiz_proyecto()
    if raiz:
        carpetas["proyecto"] = raiz / ".claude" / "skills"
    return carpetas


def papelera() -> Path:
    return claude_home() / "papelera-skills"


# ---------- lectura de skills ----------

def descripcion(skill_md: Path) -> str:
    """Saca el campo description del frontmatter de SKILL.md."""
    try:
        texto = skill_md.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    m = re.search(r"^---\s*\n(.*?)\n---", texto, re.S)
    if not m:
        return ""
    d = re.search(r"^description:\s*(.*)$", m.group(1), re.M)
    return d.group(1).strip().strip("\"'") if d else ""


def skills_en(carpeta: Path, ambito: str) -> list[dict]:
    if not carpeta.is_dir():
        return []
    resultado = []
    for d in sorted(carpeta.iterdir()):
        if d.is_dir() and (d / "SKILL.md").is_file():
            resultado.append(
                {"nombre": d.name, "ambito": ambito, "ruta": d, "descripcion": descripcion(d / "SKILL.md")}
            )
    return resultado


def skills_de_plugins() -> list[dict]:
    base = claude_home() / "plugins"
    if not base.is_dir():
        return []
    resultado = []
    for skill_md in sorted(base.glob("**/skills/*/SKILL.md")):
        d = skill_md.parent
        plugin = d.parent.parent.name
        resultado.append(
            {"nombre": f"{plugin}:{d.name}", "ambito": "plugin", "ruta": d, "descripcion": descripcion(skill_md)}
        )
    return resultado


def skills_de_cuenta() -> list[dict]:
    """Skills sincronizadas desde la cuenta de claude.ai (solo lectura)."""
    resultado = []
    for lote in sorted((claude_home() / "skills" / "synced").glob("*/")):
        resultado += skills_en(lote, "cuenta")
    return resultado


def todas(incluir_plugins: bool = False) -> list[dict]:
    resultado = []
    for ambito, carpeta in carpetas_ambito().items():
        resultado += skills_en(carpeta, ambito)
    if incluir_plugins:
        resultado += skills_de_cuenta() + skills_de_plugins()
    return resultado


def corto(texto: str, n: int = 90) -> str:
    return texto if len(texto) <= n else texto[: n - 1] + "…"


# ---------- comandos ----------

def cmd_listar(args) -> int:
    skills = todas(args.todas)
    if not skills:
        print("No hay skills personales ni de proyecto.")
        return 0
    for s in skills:
        print(f"[{s['ambito']}] {s['nombre']}\n    {corto(s['descripcion'])}\n    {s['ruta']}")
    if not args.todas:
        print("\n(Usa --todas para ver también las de tu cuenta de claude.ai y las de plugins, "
              "que no se borran desde aquí.)")
    return 0


def elegir(nombre: str, ambito: str | None) -> dict | None:
    candidatas = [s for s in todas() if s["nombre"] == nombre and (ambito is None or s["ambito"] == ambito)]
    if not candidatas:
        if any(s["nombre"] == nombre for s in skills_de_cuenta()):
            print(
                f"'{nombre}' viene de tu cuenta de claude.ai: si la borro aquí vuelve a "
                "sincronizarse. Quítala en claude.ai (ajustes de skills o el plugin que la instaló).",
                file=sys.stderr,
            )
        elif any(s["nombre"].split(":")[-1] == nombre for s in skills_de_plugins()):
            print(
                f"'{nombre}' es una skill de un plugin: no se borra suelta. "
                "Quita el plugin con `claude plugin uninstall <plugin>@<marketplace>` "
                "o desactívalo en `enabledPlugins` de settings.json.",
                file=sys.stderr,
            )
        else:
            print(f"No encuentro la skill '{nombre}'. Mira `listar`.", file=sys.stderr)
        return None
    if len(candidatas) > 1:
        print(
            f"'{nombre}' existe en varios ámbitos ({', '.join(s['ambito'] for s in candidatas)}). "
            "Indica cuál con --ambito.",
            file=sys.stderr,
        )
        return None
    return candidatas[0]


def confirmar(pregunta: str) -> bool:
    if not sys.stdin.isatty():
        print("Falta confirmación: repite el comando con --si.", file=sys.stderr)
        return False
    return input(f"{pregunta} [s/N] ").strip().lower() in {"s", "si", "sí", "y", "yes"}


def cmd_borrar(args) -> int:
    if not NOMBRE_VALIDO.match(args.nombre):
        print("Nombre de skill no válido.", file=sys.stderr)
        return 2
    s = elegir(args.nombre, args.ambito)
    if not s:
        return 1
    ruta: Path = s["ruta"]
    if ruta.is_symlink():
        print(f"{ruta} es un enlace simbólico; se quitará solo el enlace.")
    if not args.si and not confirmar(f"¿Mover la skill '{s['nombre']}' ({s['ambito']}) a la papelera?"):
        print("Cancelado.")
        return 1
    destino = papelera() / datetime.now().strftime("%Y%m%d-%H%M%S") / s["ambito"] / s["nombre"]
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        print(f"Ya hay una copia en {destino}; espera un segundo y repite.", file=sys.stderr)
        return 1
    # Se guarda la ruta original para poder restaurar en el sitio exacto.
    origen_json = destino.parent / ".origen.json"
    try:
        origen = json.loads(origen_json.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        origen = {}
    origen[s["nombre"]] = str(ruta)
    origen_json.write_text(json.dumps(origen, ensure_ascii=False), encoding="utf-8")
    shutil.move(str(ruta), str(destino))
    print(f"Borrada '{s['nombre']}' ({s['ambito']}). Está en la papelera: {destino}")
    print(f"Para recuperarla: restaurar {s['nombre']} --ambito {s['ambito']}")
    if s["ambito"] == "proyecto":
        print("Es una skill del repositorio: recuerda hacer commit del borrado si quieres que sea definitivo.")
    print("Las sesiones abiertas pueden seguir viéndola hasta que se reinicien.")
    return 0


def en_papelera() -> list[dict]:
    base = papelera()
    if not base.is_dir():
        return []
    resultado = []
    for lote in sorted(base.iterdir(), reverse=True):  # más recientes primero
        for ambito_dir in sorted(p for p in lote.iterdir() if p.is_dir()) if lote.is_dir() else []:
            origen = {}
            try:
                origen = json.loads((ambito_dir / ".origen.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
            for d in sorted(p for p in ambito_dir.iterdir() if p.is_dir() or p.is_symlink()):
                resultado.append(
                    {"nombre": d.name, "ambito": ambito_dir.name, "fecha": lote.name, "ruta": d,
                     "origen": origen.get(d.name)}
                )
    return resultado


def cmd_papelera(_args) -> int:
    items = en_papelera()
    if not items:
        print("La papelera está vacía.")
        return 0
    for i in items:
        print(f"[{i['ambito']}] {i['nombre']}  (borrada {i['fecha']})")
    return 0


def cmd_restaurar(args) -> int:
    items = [i for i in en_papelera() if i["nombre"] == args.nombre and (args.ambito in (None, i["ambito"]))]
    if not items:
        print(f"'{args.nombre}' no está en la papelera.", file=sys.stderr)
        return 1
    item = items[0]  # la copia más reciente
    carpetas = carpetas_ambito()
    if item["origen"]:
        destino = Path(item["origen"])
    elif item["ambito"] in carpetas:
        destino = carpetas[item["ambito"]] / item["nombre"]
    else:
        print("No sé a qué proyecto pertenecía; ejecútalo desde ese repositorio.", file=sys.stderr)
        return 1
    if destino.exists() or destino.is_symlink():
        print(f"Ya existe {destino}; no la sobrescribo.", file=sys.stderr)
        return 1
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(item["ruta"]), str(destino))
    print(f"Restaurada '{item['nombre']}' en {destino}")
    return 0


def cmd_vaciar(args) -> int:
    base = papelera()
    if not base.exists():
        print("La papelera ya está vacía.")
        return 0
    if not args.si and not confirmar("¿Borrar la papelera para siempre? No se podrá deshacer."):
        print("Cancelado.")
        return 1
    shutil.rmtree(base)
    print("Papelera vaciada.")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Lista, borra y restaura skills de Claude Code.")
    sub = p.add_subparsers(dest="comando", required=True)
    s = sub.add_parser("listar", help="lista las skills")
    s.add_argument("--todas", action="store_true", help="incluye las de la cuenta y plugins (solo lectura)")
    s.set_defaults(func=cmd_listar)
    s = sub.add_parser("borrar", help="mueve una skill a la papelera")
    s.add_argument("nombre")
    s.add_argument("--ambito", choices=["personal", "proyecto"])
    s.add_argument("--si", action="store_true", help="no pedir confirmación")
    s.set_defaults(func=cmd_borrar)
    s = sub.add_parser("papelera", help="muestra las skills borradas")
    s.set_defaults(func=cmd_papelera)
    s = sub.add_parser("restaurar", help="recupera una skill de la papelera")
    s.add_argument("nombre")
    s.add_argument("--ambito", choices=["personal", "proyecto"])
    s.set_defaults(func=cmd_restaurar)
    s = sub.add_parser("vaciar", help="borra la papelera para siempre")
    s.add_argument("--si", action="store_true", help="no pedir confirmación")
    s.set_defaults(func=cmd_vaciar)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
