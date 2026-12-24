---
name: procesar-clase
description: Procesa UNA clase ya ordenada hasta dejarla sin pendientes en su ficha de estado (mp3, compresión del video, láminas desde el video y transcripción con Whisper). Lo llama mantenedor-vault; usar también con «procesa esta clase», «comprime esta clase», «transcribe esta clase» o «solo la transcripción». No ordena carpetas (carpeta-clase), no sella láminas y no hace el apunte (apunte-clase, que incluye la transcripción).
argument-hint: "carpeta=\"<ruta de la clase>\" [tareas=\"laminas,mp3,video,transcripcion\"]"
---

# Procesar una clase

Argumentos recibidos: `$ARGUMENTS`

Este skill fija el **orden de los pasos** de las tareas pendientes de una clase. Las reglas están en `00 Sistema/Procedimientos/Procedimiento carpeta de clase.md` (reglas 2 a 5, 9, 16 y 17; las láminas, en el Procedimiento láminas de clase) y en el de transcripción de clase; si algo de aquí y el procedimiento no coinciden, manda el procedimiento y se avisa la diferencia. **Una clase por llamada.** Para varias, una llamada por clase y en orden, nunca en paralelo: compresión y Whisper usan toda la CPU.

## Antes de empezar
- **Carpeta:** la de los argumentos; si no existe, preguntar y detenerse. **Tareas:** las de los argumentos o, si faltan, las que la ficha marque pendientes (paso 1).
- Obsidian abierto (`python3 -I "00 Sistema/Scripts/config_vault.py" --vault`). `git status` solo con lo que esta clase toca; los cambios de otras sesiones se dejan intactos.
- Reglas: `python3 -I "00 Sistema/Scripts/reglas.py" procesar`, todas sus partes. **Si la única tarea es la transcripción** («transcribe esta clase»), `reglas.py transcripcion` en su lugar (10 KB frente a 40 KB) y solo el paso 5. Trae de la carpeta de clase la estructura, el avance y la compresión, y las reglas de transcripción: no cargar además `carpeta` ni `transcripcion`. Las láminas (paso 2) siguen el skill `laminas-clase`, que carga su propio `reglas.py laminas`.

## Pasos
1. **Estado:** `python3 -I "00 Sistema/Scripts/estado_clases.py" tabla "<carpeta>"` y `carpeta_clase.py revisar "<carpeta>"`. Si `revisar` informa bloqueos, archivos «Sin regla», posible duplicado o más de una clase en la carpeta, **no se procesa**: eso es de `carpeta-clase` y se avisa. Si `compresion` es `sin descargar`, o el video pesa más de 2 GB, parar y pedir autorización (regla 7 de la auditoría): `ffprobe` lo baja de OneDrive.
2. **Láminas del video**, solo si `laminas` es `faltan` y el video muestra diapositivas (mirar unos fotogramas antes de decidir): se siguen los pasos 1 a 5 del skill **`laminas-clase`** (con el video original y **antes de comprimir**), sin cargar sus reglas aquí. **No se tapa la cámara, no se sella ni se quitan láminas aquí**: se devuelven el informe del control, las rutas de las hojas y de los mosaicos y las láminas sugeridas por `depurar --candidatas`, y la clase queda `video sin sello` hasta que quien lo pidió las mire.
3. **mp3** si `mp3` es `falta` o el audio no está comprimido: `carpeta_clase.py audio "<carpeta>"`, en segundo plano (`run_in_background`); el script reemplaza solo si pasa la comprobación (regla 3).
4. **Video** si `compresion` es `pendiente`: `carpeta_clase.py video "<carpeta>"`, en segundo plano, tras terminar el paso 3. Tarda ~1,4 veces la duración. El estado se consulta al terminar, no a cada rato.
5. **Transcripción** si `transcripcion` es `falta` o se pidió (proc. de transcripción, paso 2; usa el mp3 ya comprimido: por eso va después de 3):
   1. Vocabulario desde el texto de las láminas (nota de láminas o `pdftotext` a `/tmp`). Si la transcripción ya existe y es del mismo audio, saltar a 5.3.
   2. `transcribir.sh` con `run_in_background`; con `dangerouslyDisableSandbox` solo si el modelo de Whisper no está en `~/.cache/whisper`. Mientras corre no se consulta: se espera el aviso. Al terminar, las primeras 30 líneas y dos o tres términos del vocabulario con `grep -n -i`; si sale ilegible, papelera de Obsidian y repetir con mejor vocabulario (proc., regla 5).
   3. Si el apunte existe y su `transcripcion` está vacía, `property:set`; si no existe, no se crea. La ficha de la clase debe quedar con `transcripcion: "sí"` y `transcripcion_nota`.
6. **Registrar:** `audio`, `video` y `transcribir.sh` ya actualizan la ficha y el log solos al terminar (regla 16); `laminas_video.py` no, y tampoco lo registra un estado intermedio. Al empezar cada tarea larga, `estado_clases.py registrar "<clase>" "<tarea>" "iniciada"`; al terminar el conjunto, `estado_clases.py actualizar "<carpeta>" --ejecutar`, que reescribe la ficha y anota en `Log de clases.md` cada estado que cambió. Si una tarea falla, `registrar … "falló: <motivo>"` y no se sigue con las que dependen de ella.
7. **Comprobar:** `revisar` de la carpeta y la salida real de `estado_clases.py tabla "<carpeta>"`. `CUMPLE` no mide la calidad de las láminas ni de la transcripción.

## Límites
- No sella láminas, no quita páginas de un PDF y no manda nada a la papelera por su cuenta (los originales que van a la papelera los deja `carpeta_clase.py video|audio` después de su comprobación).
- No ordena ni renombra: para eso, `carpeta-clase`. No hace commit.

## Mensaje final
Por tarea: hecha, saltada (con el motivo) o fallida, con las cifras copiadas de la salida de los scripts (tamaños antes y después, duración, SSIM, minutos de audio y de proceso). De la transcripción: la nota como `[[enlace]]`, los términos mal transcritos si se vieron y si quedó enlazada al apunte. Estado de la ficha antes y después. Lo que queda pendiente y quién debe hacerlo (por ejemplo, «mirar los mosaicos y sellar»). Los límites de lo comprobado.
