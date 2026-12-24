---
name: flashcards
description: Propone, escribe, corrige y sincroniza con Anki en los dos sentidos las flashcards de un apunte o concepto (notas en Adjuntos/Flashcards/). Usar con «Flashcard de esto», «Propón flashcards de este apunte», «Revisé las propuestas», «Envía las flashcards a Anki», «Sincroniza Anki», «Revisa las flashcards con bandera», o al pedir crear, corregir o retirar tarjetas.
argument-hint: "[seleccion | tanda | ronda | enviar | banderas | corregir]"
---

# Flashcards

Argumentos recibidos: `$ARGUMENTS`

Este skill solo fija el **orden de los pasos** y las pausas. Las reglas están en `00 Sistema/Procedimientos/Procedimiento flashcards.md` (citado como "proc. N"); si algo de aquí y el procedimiento no coinciden, manda el procedimiento y se avisa la diferencia al usuario.

## Paso 0. Qué se pide y sobre qué apunte
- **Tarea**, según el mensaje (o el argumento):

| Mensaje | Tarea |
|---|---|
| «Flashcard de esto.» con texto seleccionado | A. Desde una selección |
| «Propón flashcards de este apunte.» | B. Tanda al terminar un apunte |
| «Revisé las propuestas.» | C. Ronda del archivo de propuestas |
| «Envía las flashcards a Anki.» o «Sincroniza Anki.» | D. Sincronización |
| «Revisa las flashcards con bandera.» | E. Banderas |
| Corregir o retirar una tarjeta, o un apunte que cambió | F. Corrección o retiro |

- **Apunte** (D y E no lo necesitan): la ruta del `editor_selection` o del `linked_content`; si no hay, la nota activa (`obsidian vault="…" eval code="app.workspace.getActiveFile()?.path"`). Si no queda claro, preguntar y detenerse. Si es una nota de concepto sin nota de flashcards, preguntar el `apunte_origen` si no es evidente (proc. 1).
- **Nota de flashcards:** `python3 -I -B "00 Sistema/Scripts/flashcards.py" revisar --json` da, en `por_apunte`, la nota de cada apunte y sus tarjetas activas. Si no está, aún no existe (se crea al aprobar la primera tarjeta, proc. 1).

## Paso 1. Leer las reglas
Una vez por conversación: `python3 -I "00 Sistema/Scripts/reglas.py" flashcards`. Muestra el procedimiento, la plantilla, la sección *Notas de flashcards* del vocabulario y la de `flashcards.py` de `Scripts.md`, sin lo que es solo para el usuario. Leer la salida completa; si ya se leyó en esta conversación y no cambió, no repetirla. Si termina con un AVISO, leer las notas completas.

## Uso de tokens
- **Apunte:** primero sus encabezados (`grep -n "^#"`), después solo las secciones que se necesitan (`sed -n`). Nunca *Referencias* ni *Información complementaria* salvo para una tarjeta que salga de ahí.
- **Nota de flashcards:** para ver qué hay, frentes e IDs (`grep -n "^> \[!flashcard\]\|^\^fc-"`); completa solo si se va a editar mucho.
- **Imágenes:** usar las del apunte; mirar un recorte nuevo una vez, como imagen, antes de usarlo.

## A. Desde una selección
1. Ubicar la sección del texto seleccionado: el encabezado H2/H3 anterior a sus líneas.
2. Ver si la nota de flashcards ya tiene una tarjeta sobre lo mismo (frentes, con `grep`).
3. Proponer en el chat de 1 a 3 variantes (proc. 4, *Formato de la propuesta*), numeradas, con formato, frente, reverso y fuente. **PAUSA** hasta que el usuario responda.
4. Con lo aprobado: **Escribir** (ver abajo). No enviar todavía: las tarjetas desde una selección se acumulan para el envío por lote (proc. 6). Terminar con cuántas quedan sin enviar y el mensaje «Sincroniza Anki.».

## B. Tanda al terminar un apunte
Solo si el usuario la pide (proc. 4).
1. Si ya hay un archivo en `Adjuntos/Flashcards/Propuestas/` para este apunte, no sobrescribirlo: preguntar si se sigue con él.
2. Leer la nota de flashcards, si existe, para no repetir y complementar lo que hizo el usuario.
3. Leer el apunte por secciones y elegir de 10 a 20 tarjetas con la prioridad de proc. 3 (memoria clínica operativa: dosis, umbrales, algoritmos, contraindicaciones y conclusiones antes que la estadística del estudio). Las que pasen de 20 van en *Reserva*.
4. Figuras: usar la imagen del apunte. Si conviene un solo panel, recortarlo como dice proc. 4.1 (leer antes en `Scripts.md` las secciones de `pdf_info.py` y `recortar.py`) y mirar el recorte.
5. Escribir el archivo de propuestas (proc. 4.1).
6. Comprobar en Obsidian que el archivo no tenga enlaces sin resolver (`app.metadataCache.unresolvedLinks[ruta]`) y que sus imágenes existan.
7. En el chat, un resumen corto y el enlace al archivo. **PAUSA** hasta «Revisé las propuestas.».

## C. Ronda del archivo de propuestas
1. Leer el archivo completo y clasificar cada tarjeta según la tabla de proc. 4.1. Si una marca es ambigua (por ejemplo, *Aprobar* y *Descartar* a la vez), preguntar solo por esa.
2. Las aprobadas: **Escribir** (ver abajo).
3. Seguir los pasos de proc. 4.1, *Al recibir «Revisé las propuestas»*: quitar aprobadas y descartadas, rehacer las comentadas y subir `ronda`; si no queda nada, el archivo a la papelera con el CLI (`delete`).
4. Recortes hechos para tarjetas descartadas: a la papelera con el CLI.
5. El cierre de una ronda es un lote: hacer la **Sincronización** (D) si Anki responde; si no, dejarlo pendiente y avisar.
6. Resumir: qué se escribió (con sus IDs), qué se descartó, qué queda para la ronda siguiente.

## D. Sincronización
1. Anki abierto: `curl -s -m 5 localhost:8765 -X POST -d '{"action":"version","version":6}'`. Si no responde, pedir al usuario que abra Anki en el Mac y detenerse.
2. `flashcards.py enviar --simular` (todas las notas, o la del apunte). Si la revisión da errores, corregirlos en la nota y repetir.
3. `flashcards.py enviar`: el ciclo de proc. 6.
4. Atender la salida, en especial *Para revisar* (proc. 6 y 7):
   - Creadas en Anki: pasarlas con `adjuntar`, primero con `--simular`, sin preguntar.
   - Conflictos y borradas retenidas: mostrar las dos versiones o la lista. **PAUSA**; `--forzar ID` y `--aceptar-borrados ID` solo con la respuesta del usuario.
   - Lo demás (no convertibles, tarjetas que ningún apunte cubre, avisos): informarlo.
5. Revisar el texto traído y el adjuntado como dice proc. 6, *Revisar lo que llegó de Anki*; si se corrigió algo, repetir `enviar`.
6. Informar con la salida real: traídas, enviadas (nuevas, actualizadas, retiradas), correcciones (antes → después), adjuntadas (apunte y encabezado), lo pendiente, si se sincronizó con AnkiWeb y las banderas (E, si el usuario lo pide).

## E. Banderas
1. `flashcards.py banderas` (Anki abierto, como en D.1).
2. Por cada tarjeta, leer su callout en la nota y la sección de su fuente en el apunte, y proponer en el chat la corrección o el retiro. **PAUSA**.
3. Aplicar lo aprobado (ver F), hacer la **Sincronización** y después `flashcards.py banderas --quitar ID …` con las corregidas.

## F. Corrección o retiro
- Según proc. 7: corregir en la nota manteniendo el ID; retirar moviendo la tarjeta, con su ID, a `## Retiradas`; cambiar de formato es retirar y crear una nueva con el ID siguiente.
- Si cambió un apunte: buscar las tarjetas cuya fuente lleva a las secciones cambiadas y proponer los cambios. **PAUSA**.
- Después, **Escribir** (pasos 3 y 4) y ofrecer la sincronización.

## Escribir (en A, C, E y F)
1. Si la nota de flashcards no existe, crearla con la plantilla (proc. 1) y borrar sus comentarios `%% PLANTILLA`.
2. Cada tarjeta nueva, con el siguiente ID libre que da `revisar`, bajo el H2 de su sección y en el orden del apunte (proc. 1 y 2).
3. Actualizar `fecha_actualizacion` y `n_tarjetas`.
4. `flashcards.py revisar <nota>` hasta que no haya errores ni avisos nuevos.

## Cierre
- `git status`: lo nuevo de la sesión debe ser solo las notas de flashcards (incluidas las que escribieron `traer` y `adjuntar`), `00 Sistema/Datos/Flashcards/`, el archivo de propuestas y los recortes (dejando intactos cambios de otras sesiones). **No hacer commit** salvo que el usuario lo pida; si lo pide, hacerlo sin esperar aprobación del mensaje, que termina con las líneas que imprime `uso_tokens.py --commit` (sección *Git* de `CLAUDE.md`).
- Mover, renombrar o borrar archivos solo con el CLI de Obsidian.
