---
name: reporte-notebooklm
description: Genera con NotebookLM el reporte de un PDF del vault (briefing doc por omisión), lo guarda junto al PDF, lo vincula a su ficha y convierte sus bloques ASCII (tablas a tabla Markdown, dibujos a Mermaid o SVG). Usar con «reporte de este PDF con NotebookLM», «briefing doc», «genera el reporte», «incrusta los esquemas» o «resumen de audio» (apunte de audio, proc. 7). No hace apuntes (apunte-articulo) ni amplía un reporte ya hecho (ampliar-nota).
argument-hint: "pdf=\"<ruta del PDF>\" [formato=briefing-doc|study-guide|blog-post|custom]"
---

# Reporte NotebookLM

Argumentos recibidos: `$ARGUMENTS`

Este skill solo fija el **orden de los pasos**. Las reglas están en `00 Sistema/Procedimientos/Procedimiento reporte NotebookLM.md` (citado como "proc. N"); si algo de aquí y el procedimiento no coinciden, manda el procedimiento y se avisa la diferencia al usuario.

## Antes de empezar
- **PDF:** el de los argumentos o el enlace `[[ruta|nombre]]` del mensaje (usar la ruta). Si no hay, preguntarlo y detenerse. **Formato:** `briefing-doc`; otro solo si el usuario lo pide. Pedir el reporte basta: no se presenta plan ni se espera aprobación.
- `git status` del vault (los cambios de otras sesiones se dejan intactos) y Obsidian abierto (`python3 -I "00 Sistema/Scripts/config_vault.py" --vault`).
- Ejecutar `python3 -I "00 Sistema/Scripts/reglas.py" reporte`: muestra el procedimiento y las secciones del vocabulario y de `Scripts.md` que hacen falta. Solo con `custom`, leer además `00 Sistema/Plantillas/Prompt reporte NotebookLM.md`. Leer la salida completa. Si termina con un AVISO, leer las notas completas.

## Pasos
1. **Notebook y fuente** (proc. 1), fuera del sandbox: `pasajes.py listar`; si falta, `crear`; id de la fuente con `notebooklm source list --json`.
2. **Generar y descargar** (proc. 2; si el pedido es un audio, proc. 7: el archivo es siempre `.m4a`) con `--language es`, limitado a la fuente con `-s` (si se pide el de toda la carpeta, un `-s` por PDF: proc. 3). Solo con `custom`, el prompt de la plantilla copiado a `/tmp`. Sin contrastar con el PDF salvo pedido.
3. **Guardar y vincular** (proc. 3): nota junto al PDF con sus propiedades, salida sin editar (salvo los bloques ASCII convertidos), propiedad `notebooklm` y línea del cuerpo en la ficha. Comprobar los enlaces con el CLI de Obsidian.
4. **Bloques ASCII, siempre** (proc. 4): `esquemas.py ascii`; cada bloque según su tipo: tabla → tabla Markdown en el reporte; dibujo → Mermaid (diagrama) o SVG (ilustración) con `validar`, `renderizar` y mirar la imagen, `incrustar --reemplazar N` y `ficha`. Cifras siempre buscadas con `pasajes.py buscar` en el PDF local. Sin bloques ASCII, no se crea nada.
5. **Edición y contraste** (proc. 5), solo si se piden; cambiar la cabecera si hubo edición propia.
6. **Git:** `git status` solo con los archivos de la sesión. **No hacer commit** salvo que el usuario lo pida; si lo pide, hacerlo sin esperar aprobación del mensaje, que termina con las líneas de la sección *Git* de `CLAUDE.md`.

## Mensaje final
Las notas creadas como enlaces, formato y notebook, si se contrastó con el PDF (y qué no revisa), qué propiedades o fichas se tocaron y, qué bloques ASCII se convirtieron en tabla o en qué esquema, qué cifras se buscaron en el PDF y cuáles no aparecieron.
