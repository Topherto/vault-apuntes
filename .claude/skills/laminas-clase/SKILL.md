---
name: laminas-clase
description: Saca las láminas de una clase desde su video (nota con WebP y OCR), corre el control automático, depura y deja la clase lista para tapar la cámara y sellar. Usar con «saca las láminas de esta clase», «extrae las láminas del video», «migra las láminas a WebP» o láminas con el control en FALLA. Lo llaman carpeta-clase y procesar-clase. No ordena ni comprime la carpeta (carpeta-clase) ni hace el apunte (apunte-clase), y no tapa la cámara ni sella sin que lo apruebe quien mira las imágenes.
argument-hint: "<carpeta de la clase> [otras carpetas…] [solo plan]"
---

# Láminas de clase

Argumentos recibidos: `$ARGUMENTS`

Este skill fija el **orden de los pasos**. Las reglas (L1 a L4) y los pasos están en `00 Sistema/Procedimientos/Procedimiento láminas de clase.md`; si algo de aquí y el procedimiento no coinciden, manda el procedimiento y se avisa la diferencia. **Una clase por vez**, en orden: la detección y el OCR usan toda la CPU.

## Antes de empezar
- **Carpetas:** las de los argumentos; si una no existe, preguntar. La clase debe estar ordenada (estructura de `carpeta-clase`); si `revisar` informa bloqueos o archivos «Sin regla», no se toca y se avisa.
- Obsidian abierto (`python3 -I "00 Sistema/Scripts/config_vault.py" --vault`) y `git status` limpio en lo que se va a tocar; los cambios de otras sesiones no se tocan.
- **Reglas:** `python3 -I "00 Sistema/Scripts/reglas.py" laminas`, todas sus partes. No cargar además `carpeta`.
- Las comprobaciones de `laminas_video.py`, el OCR y `laminas_control.py` se corren con `uv run -q --python 3.13 …` (las líneas exactas están en `Scripts.md`).

## Pasos (los del procedimiento, sección 3)
1. **¿Hacen falta?** Curso sin PDF de láminas y video que las muestra (mirar unos fotogramas). Si la clase ya tiene nota o PDF «(láminas del video)», `laminas_video.py VIDEO --comprobar NOTA_O_PDF` debe dar COINCIDE antes de reutilizar; con NO COINCIDE y un apunte que cita «Lámina N», detenerse y preguntar.
2. **Vista:** `laminas_video.py VIDEO --vista`; mirar la imagen (caja, títulos, cámara). Si el título o el encabezado salen cortados o la caja no es la lámina, `--caja` a mano.
3. **Generar** con el video original y antes de comprimir: `--caja auto` (o la caja a mano; `--caja diapositiva` si hay interfaz fija alrededor; `--sin-marco` solo con diapositivas a cuadro completo). Una clase sin sellar con FALLA se regenera con `lote_laminas.py rehacer CARPETA`.
4. **Control:** `carpeta_clase.py revisar "<carpeta>"`. Un FALLA se corrige y se vuelve a correr; un REVISAR se mira en su hoja de contacto.
5. **Mosaico y depuración** (comandos de `laminas_clase.py`, no de `carpeta_clase.py`): `mosaico` y mirarlo; `depurar --candidatas` (solo sugiere); `depurar --quitar … --motivo … --ejecutar` para lo que no es diapositiva (nunca si un apunte cita «Lámina N»; si avisa que restauró enlaces de otras notas, comprobar con `git diff`); `mosaico` otra vez.
6. **Cámara sobre la lámina:** `camara CARPETA --auto` (simulación, mirar las hojas antes/después; `--movil` si cambia de lugar) y solo con aprobación `--ejecutar`.
7. **Sellar:** `sellar CARPETA --visto --nota "límites aceptados"`. **Sellar afirma que se miró el mosaico**: sin mirarlo, no se sella.
8. **Comprobar y registrar:** `revisar` en `CUMPLE`; el estado se actualiza solo con `sellar`.

## Si lo ejecuta un subagente (`operador-lotes`)
Hace solo los pasos 1 a 5 hasta `mosaico` y `depurar --candidatas`, sin quitar nada. **Se detiene y devuelve la clase** ante: una cámara confirmada sobre la lámina, cualquier FALLA o REVISAR del control, un NO COINCIDE de `--comprobar`, la caja que `--vista` no deja clara, y todo lo no previsto. No tapa la cámara, no quita láminas y no sella.

## Mensaje final
Por clase: número de láminas y su relación con la transcripción; el resultado del control comprobación por comprobación (copiado de la salida), las rutas de las hojas de contacto y de los mosaicos, las láminas sugeridas por `depurar --candidatas`, lo que se quitó y tapó (con el respaldo), el sello o lo que falta para sellar, y los límites (el mosaico es a 40 ppp; el OCR no es el texto original: toda cifra se confirma en la imagen; el control no revisa cifras). Sin commit salvo que el usuario lo pida.
