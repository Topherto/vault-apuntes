---
name: carpeta-clase
description: Deja la carpeta de una clase con video en el estándar del vault (ordena video, audio, láminas, Material complementario y fichas, y comprime; saca las láminas del video solo si se pide). Usar con «ordena la carpeta de esta clase», «comprime los videos de este curso», «deja esta clase en el estándar» o carpetas de clases para ordenar. No transcribe (procesar-clase) ni hace el apunte (apunte-clase).
argument-hint: "<carpeta de la clase> [otras carpetas…] [solo plan] [sin comprimir]"
---

# Carpeta de clase

Argumentos recibidos: `$ARGUMENTS`

Este skill fija el **orden de los pasos**. Las reglas están en `00 Sistema/Procedimientos/Procedimiento carpeta de clase.md` (citadas como «regla N» y «paso N»); si algo de aquí y el procedimiento no coinciden, manda el procedimiento y se avisa la diferencia al usuario. **Sin pausa** (regla 9): solo se pregunta por los bloqueos de `revisar`, los archivos «Sin regla» (regla 8) y las carpetas que no son de una clase (paso 2: número y nombre de cada clase); lo demás se ejecuta y va al mensaje final.

## Antes de empezar
- **Carpetas:** las de los argumentos; si una no existe, preguntar. Varias: una por vez y en orden (regla 9).
- `git status` limpio en lo que se va a tocar (apunte, transcripción y fichas de la clase; los cambios de otras sesiones no se tocan) y Obsidian abierto (`python3 -I "00 Sistema/Scripts/config_vault.py" --vault`).
- **Reglas:** `python3 -I "00 Sistema/Scripts/reglas.py" carpeta`, completas; no volver a leer esas notas. Las láminas del video (paso 2) las lleva el skill `laminas-clase`, con su propio `reglas.py laminas`: no se cargan aquí.
- Muchas clases (un curso entero): un subagente `operador-lotes` por grupo de carpetas, que devuelve solo el resumen.

## Pasos (paso 1 a 7 del procedimiento)
1. **Revisar:** `carpeta_clase.py revisar "<carpeta>"`. Si avisa duplicados o un `.pptx`, leer antes en `Scripts.md` la subsección de `duplicado`, `papelera` y `fichas` o la sección de `pptx_a_clase.py`, que `reglas.py carpeta` no trae. Si hay bloqueos, archivos «Sin regla» o varias clases en una carpeta, esa carpeta no se toca: la pregunta, solo por eso y con la salida a la vista, va al mensaje final, y se sigue con las demás.
   - **Duplicados (regla 10):** si `revisar` avisa «posible duplicado de X», antes de ordenar o comprimir: `carpeta_clase.py duplicado "<carpeta>" "X"`. Solo con veredicto DUPLICADO, `papelera "<carpeta>" --de "X"` (primero sin `--ejecutar`, y se revisa el plan). Si algo no tiene copia, no se borra nada y la pregunta va al mensaje final.
   - **Fichas desactualizadas (regla 14):** si `revisar` las avisa, `fichas "<carpeta>"` sin `--ejecutar`; con `--ejecutar` solo las de la carpeta que se trabaja, y las demás se informan.
2. **Láminas desde el video** (paso 3), **solo si el usuario las pidió** y la clase no tiene PDF de láminas y el video las muestra. Sin pedido, si la clase las necesita, no se comprime su video (en el paso 4, solo `audio`) y el mensaje final lo dice. Cuando se piden, se sigue el skill **`laminas-clase`** (Procedimiento láminas de clase) con el video **original** y antes de comprimir. No se repiten aquí sus pasos. Si `revisar` da la clase por «sin láminas» con un video ya en H.265, mirar unos fotogramas antes de aceptarlo (Scripts.md, `carpeta_clase.py`). La clase no se da por ordenada hasta que ese skill la deje sellada, o el usuario decida dejarla pendiente (queda `video sin sello`).
   - **`.pptx` narrado (regla 13):** `pptx_a_clase.py preparar` y `verificar` (Scripts.md); el video se codifica en segundo plano con el comando que imprime.
3. **Ordenar:** `ordenar` sin `--ejecutar` (plan), revisarlo y, si coincide con lo que mostró `revisar`, el mismo comando con `--ejecutar` (con `--laminas` o `--lectura` si `revisar` no pudo decidir). Con «solo plan», terminar aquí.
4. **Comprimir** (salvo «sin comprimir»): `audio` y `video` (y `codigo` en el curso A) en segundo plano. Las comprobaciones de la regla 3 las hace el script; su estado se mira al terminar el resto, no a cada rato.
5. **Comprobar** (paso 6): `revisar` debe decir `CUMPLE`. Sin `verificar.sh`, salvo que se pida.
6. **Git** (paso 7): solo notas `.md` (apunte, transcripción y fichas, por los enlaces que actualizó Obsidian). **No hacer commit** salvo que el usuario lo pida; si lo pide, hacerlo sin esperar aprobación del mensaje.

## Mensaje final
Por carpeta: lo que se ordenó (nombres nuevos, lo que fue a `Material complementario/`, fichas actualizadas); la compresión con los tamaños antes y después copiados de la salida; `CUMPLE` o lo que falta; lo que quedó sin comprimir por falta de láminas; los duplicados enviados a la papelera con su comprobación (SHA o duración y SSIM) y lo que no tenía copia; el resultado de `laminas-clase` (láminas quitadas, control y sello) o por qué quedó pendiente; las preguntas pendientes (bloqueos, «Sin regla», clases nuevas); los límites (SSIM y correlación se miden en 3 tramos; el mosaico es a 40 ppp; CUMPLE solo mide lo que bloquea `revisar`, no la calidad de las láminas más allá de eso); y el paso siguiente que corresponda (transcripción o apunte). Si el usuario pide commit, el mensaje termina con las líneas que imprime `uso_tokens.py --commit` (sección *Git* de `CLAUDE.md`).
