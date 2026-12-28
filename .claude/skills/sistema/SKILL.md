---
name: sistema
description: Cambia el sistema del vault (scripts de 00 Sistema/Scripts, procedimientos, plantillas, vocabulario, reglas.py, skills, subagentes, Bases, plugins propios o CLAUDE.md) con plan por fases, aprobación y la lista de lo que cada cambio obliga a actualizar. Usar con «mejora/arregla el flujo de…», «agrega un script/skill», «resuelve los pendientes del sistema», «actualiza el CLAUDE.md» o cualquier cambio de reglas. No se usa durante un apunte.
argument-hint: "<qué cambiar> [solo plan]"
---

# Cambios al sistema

Argumentos recibidos: `$ARGUMENTS`

Este skill fija cómo se cambia el sistema del vault: scripts, procedimientos, plantillas, vocabulario, `reglas.py`, skills, subagentes, Bases, los plugins propios (`grafo-referencias`, `destacados-pdf`, `explorador-articulos`) y `CLAUDE.md`. Es la única fuente de la lista «qué obliga a actualizar cada cambio»; las reglas de cada flujo siguen en `00 Sistema/`.

## Antes de empezar
- **No durante un apunte:** una mejora que surge en una sesión de apunte se anota en `00 Sistema/Registros/Pendientes del sistema.md` y se hace en una sesión propia.
- `git status`: los archivos que se van a tocar, sin cambios de otras sesiones (el historial reemplaza los respaldos; los cambios ajenos no se tocan ni se incluyen; si un archivo los tiene, avisar antes) y, si se va a verificar en Obsidian, Obsidian abierto (`python3 -I "00 Sistema/Scripts/config_vault.py" --vault`).
- Leer solo lo que el cambio toca: la sección del script en `Scripts.md`, el procedimiento y el skill afectados. `reglas.py <modo>` muestra lo que hoy lee ese flujo.

## Pasos
1. **Diagnóstico con datos:** qué falla o qué falta, medido (salida de un script, sesiones, `uso_tokens.csv`, bytes de `reglas.py`). Sin escribir en el vault.
2. **Plan por fases** en el chat: qué cambia en cada fase, qué archivos toca y cómo se comprueba. **PAUSA** hasta la aprobación (con «solo plan», terminar aquí). Las decisiones que son del usuario (retirar algo, cambiar una regla, una propiedad nueva) se preguntan aquí, no a mitad de la ejecución.
3. **Ejecutar una fase por vez**, con la lista de abajo, y comprobarla antes de pasar a la siguiente.
4. **Commit por fase** si el plan aprobado lo dice o el usuario lo pide; solo los archivos de la sesión. La línea final es la que imprime `python3 -I "00 Sistema/Scripts/uso_tokens.py" --commit`.
5. **Cierre:** borrar de `Pendientes del sistema.md` lo resuelto y anotar lo que quedó sin hacer; un cambio grande deja su registro en `00 Sistema/Registros/` (diagnóstico, decisiones del usuario y medidas antes y después).

## Qué obliga a actualizar cada cambio
| Cambio | También se actualiza |
|---|---|
| Script nuevo o con uso distinto | Su sección en `Scripts.md` (solo el uso vigente; el relato de pruebas y arreglos va a `00 Sistema/Registros/Cambios de scripts.md`); `S` y `MODOS` de `reglas.py` si lo usa un flujo; el skill que lo llama. |
| Regla de un flujo | Su procedimiento (versión e *Historial de versiones*). No se copia en el skill ni en `CLAUDE.md`: buscar con `grep` los restos de la regla anterior en skills, subagentes y los demás procedimientos. |
| Encabezado renombrado en un procedimiento, el vocabulario o `Scripts.md` | `MODOS` y `S` de `reglas.py` (si no, el modo muestra la nota completa y termina con AVISO). |
| Propiedad nueva o con otro tipo | `Vocabulario de propiedades.md` (versión), `.obsidian/types.json`, la plantilla, las Bases que la muestran, `.obsidian/snippets/ocultar-propiedades.css` si debe quedar oculta y, si es de fichas de PDF, que `fichas_pdf.py` la conserve al regenerar. |
| Plantilla | `version_plantilla` si cambia la estructura, y lo que `verificar.js` exige para esa versión. |
| Skill nuevo | `.claude/skills/<nombre>/SKILL.md` con `description` breve (qué hace, cuándo se usa, qué no hace; sin lista de scripts ni dos puntos seguidos de espacio); su modo en `reglas.py`; su nombre en la sección *Sistema* de `CLAUDE.md`. |
| Subagente | `.claude/agents/<nombre>.md` y su nombre en `CLAUDE.md`. |
| Plugin propio (`.obsidian/plugins/<id>/`) | Su sección en `Scripts.md` (uso vigente); `node --check` y, si tiene pruebas, `node --test`; `plugin:reload id=<id>` y comprobarlo en Obsidian con `eval`. Un plugin nuevo, también su nombre en *Sistema* de `CLAUDE.md`. |
| `CLAUDE.md` | Solo reglas que aplican a cualquier sesión. Lo propio de un flujo va a su procedimiento o a su skill. |

## Costo de contexto
- `CLAUDE.md` y las `description` de skills y subagentes se cargan en **todas** las sesiones; la salida de `reglas.py <modo>`, en todas las llamadas de ese flujo. Lo que se agrega ahí se paga siempre: medir los bytes antes y después.
- Cada parte de `reglas.py` debe quedar bajo 26 000 bytes (sobre unos 30 000 caracteres la salida se guarda en un archivo y hay que releerla).

## Comprobar (según lo que se tocó)
- Todos los modos sin AVISO y sus bytes: `for m in articulo secciones revision clase manual flashcards transcripcion normalizar agregar carpeta procesar laminas fichas reporte ampliar; do python3 -I "00 Sistema/Scripts/reglas.py" $m | grep -c "AVISO: revisar"; done` (todos en 0), y los bytes de cada parte con `wc -c`.
- Sintaxis: `python3 -I -m py_compile` de los `.py`, `node --check` de los `.js`, `zsh -n` de los `.sh`.
- El script con un caso real y, si cambia una regla de apuntes, `verificar.sh` sobre un apunte existente de ese tipo: el resultado debe ser el mismo que antes del cambio, o diferir solo en lo buscado.
- `git status`: solo los archivos de la fase.

## Mensaje final
Por fase: qué cambió y por qué, la salida real de cada comprobación, lo que **no** se comprobó, el commit (hash y mensaje) si se hizo y lo que queda pendiente.
