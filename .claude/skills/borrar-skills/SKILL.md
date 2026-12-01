---
name: borrar-skills
description: Lista, borra y restaura skills de Claude Code (personales en ~/.claude/skills y de proyecto en .claude/skills). Úsala cuando el usuario pida "borra/elimina/quita la skill X", "¿qué skills tengo?", "limpia mis skills", "recupera la skill que borré" o "vacía la papelera de skills".
---

# Borrar skills

Script: `python3 "$CLAUDE_PROJECT_DIR/.claude/skills/borrar-skills/scripts/borrar_skills.py" <comando>`

| El usuario dice | Comando |
|---|---|
| "¿Qué skills tengo?" | `listar` (con `--todas` incluye las de plugins) |
| "Borra la skill X" | `listar`, confirma con el usuario, y luego `borrar X --si` (añade `--ambito personal\|proyecto` si existe en los dos) |
| "¿Qué he borrado?" | `papelera` |
| "Recupera la skill X" | `restaurar X` |
| "Vacía la papelera de skills" | confirma con el usuario y luego `vaciar --si` |

## Reglas

1. **Confirma siempre antes de borrar**, nombrando la skill y su ámbito. `--si` solo después de un sí explícito del usuario.
2. **Borrar = mover a la papelera** (`~/.claude/papelera-skills/`): se puede deshacer con `restaurar`. `vaciar` sí es definitivo.
3. **Skills de plugins**: no se borran sueltas. Ofrece `claude plugin uninstall <plugin>@<marketplace>` o desactivar el plugin en `enabledPlugins`. Las skills de la cuenta de claude.ai no están en este ordenador: se gestionan desde la web de claude.ai.
4. **Skills de proyecto**: tras borrar, el cambio queda en git; avisa de que hay que hacer commit para que sea definitivo.
5. Una sesión ya abierta puede seguir mostrando la skill hasta que se reinicie.
