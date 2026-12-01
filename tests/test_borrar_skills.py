"""Tests de la herramienta para borrar skills (.claude/skills/borrar-skills)."""
import importlib.util
from pathlib import Path

import pytest

RUTA = Path(__file__).resolve().parents[1] / ".claude/skills/borrar-skills/scripts/borrar_skills.py"
spec = importlib.util.spec_from_file_location("borrar_skills", RUTA)
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)


def crear_skill(carpeta: Path, nombre: str, desc: str = "Una skill de prueba") -> Path:
    d = carpeta / nombre
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\nname: {nombre}\ndescription: {desc}\n---\n# {nombre}\n")
    return d


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    home = tmp_path / "claude"
    proyecto = tmp_path / "repo"
    monkeypatch.setenv("CLAUDE_HOME", str(home))
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(proyecto))
    return home, proyecto


def test_listar_personales_y_de_proyecto(entorno, capsys):
    home, proyecto = entorno
    crear_skill(home / "skills", "personal-a")
    crear_skill(proyecto / ".claude/skills", "proyecto-b", "Hace cosas")
    crear_skill(home / "plugins/mkt/miplugin/skills", "del-plugin")
    assert bs.main(["listar"]) == 0
    salida = capsys.readouterr().out
    assert "[personal] personal-a" in salida and "[proyecto] proyecto-b" in salida
    assert "Hace cosas" in salida and "del-plugin" not in salida
    bs.main(["listar", "--todas"])
    assert "[plugin] miplugin:del-plugin" in capsys.readouterr().out


def test_borrar_y_restaurar(entorno):
    home, _ = entorno
    d = crear_skill(home / "skills", "vieja")
    assert bs.main(["borrar", "vieja", "--si"]) == 0
    assert not d.exists()
    assert [i["nombre"] for i in bs.en_papelera()] == ["vieja"]
    assert bs.main(["restaurar", "vieja"]) == 0
    assert (d / "SKILL.md").is_file() and bs.en_papelera() == []


def test_sin_confirmacion_no_borra(entorno, monkeypatch):
    home, _ = entorno
    d = crear_skill(home / "skills", "x")
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    assert bs.main(["borrar", "x"]) == 1
    assert d.exists()


def test_mismo_nombre_en_dos_ambitos_pide_ambito(entorno):
    home, proyecto = entorno
    crear_skill(home / "skills", "dup")
    p = crear_skill(proyecto / ".claude/skills", "dup")
    assert bs.main(["borrar", "dup", "--si"]) == 1
    assert bs.main(["borrar", "dup", "--ambito", "proyecto", "--si"]) == 0
    assert not p.exists() and (home / "skills/dup").exists()


def test_no_borra_skills_de_plugins_ni_nombres_raros(entorno, capsys):
    home, _ = entorno
    d = crear_skill(home / "plugins/mkt/miplugin/skills", "del-plugin")
    assert bs.main(["borrar", "del-plugin", "--si"]) == 1
    assert "claude plugin uninstall" in capsys.readouterr().err
    assert d.exists()
    assert bs.main(["borrar", "../../etc", "--si"]) == 2


def test_restaurar_no_sobrescribe(entorno):
    home, _ = entorno
    crear_skill(home / "skills", "s")
    bs.main(["borrar", "s", "--si"])
    crear_skill(home / "skills", "s", "nueva")
    assert bs.main(["restaurar", "s"]) == 1
    assert "nueva" in (home / "skills/s/SKILL.md").read_text()


def test_vaciar(entorno):
    home, _ = entorno
    crear_skill(home / "skills", "s")
    bs.main(["borrar", "s", "--si"])
    assert bs.main(["vaciar", "--si"]) == 0
    assert bs.en_papelera() == []


def test_skills_de_cuenta_se_listan_pero_no_se_borran(entorno, capsys):
    home, _ = entorno
    d = crear_skill(home / "skills/synced/lote1", "photocraft")
    bs.main(["listar"])
    assert "photocraft" not in capsys.readouterr().out
    bs.main(["listar", "--todas"])
    assert "[cuenta] photocraft" in capsys.readouterr().out
    assert bs.main(["borrar", "photocraft", "--si"]) == 1
    assert "claude.ai" in capsys.readouterr().err
    assert d.exists()
