---
name: apunte-clase
description: Hace completo y sin pausa el apunte docente de una clase a partir de sus láminas, la transcripción del audio y las lecturas de Material complementario, con su verificación. Usar con «apunte de clase», «haz el apunte de esta clase/video/presentación» o la carpeta de una clase. Incluye la transcripción si falta; no ordena la carpeta (carpeta-clase).
argument-hint: "carpeta=\"<ruta de la clase>\" [curso=\"<nombre>\" orden=N] [con pausa]"
---

# Apunte de clase

Argumentos recibidos: `$ARGUMENTS`

Este skill fija el **orden de las fases**; sus fases 1 a 4 son las del procedimiento. Las reglas están en `00 Sistema/Procedimientos/Procedimiento apunte de clase.md` (citado como "proc. N") y la forma, en `Normas comunes de apuntes.md`; si algo de aquí y el procedimiento no coinciden, manda el procedimiento y se avisa la diferencia.

**Sin pausa** (`CLAUDE.md`): las cuatro fases se hacen en el mismo turno y las decisiones se informan al final. Solo se pregunta si falta algo que impide hacerlo o si el pedido dice «con pausa»; entonces se presenta el plan de la fase 1 y se espera.

## Antes de empezar
- **Carpeta:** la de los argumentos o la del mensaje (enlace `[[ruta|nombre]]`: usar la ruta). Si no hay, preguntarla y detenerse.
- **Curso y orden:** los del pedido; si faltan, se deducen como dice el proc. 2.5 y se informan al final.
- `git status` de lo que se va a tocar (los cambios de otras sesiones no se tocan) y Obsidian abierto (`python3 -I "00 Sistema/Scripts/config_vault.py" --vault`).
- **Reglas:** `python3 -I "00 Sistema/Scripts/reglas.py" clase` y sus partes siguientes, leídas una vez. Si termina con un AVISO, leer las notas completas. Las secciones de los scripts en `Scripts.md` se leen solo si un script falla.

## Uso de contexto (en todas las fases)
- **Sin red** (proc. regla 1): ni NotebookLM, ni PMID o DOI, ni literatura externa.
- **Llamadas independientes juntas**, en el mismo turno o en un solo comando.
- **Transcripción en segundo plano**, si falta: se lanza al comienzo y se lee cuando avisa que terminó.
- **Textos:** cada PDF se extrae una vez a `/tmp/clase-<N>/` y se consulta por búsquedas (`pasajes.py buscar`, `grep -n`, `sed -n`).
- **Imágenes:** las láminas, en las hojas de miniaturas; cada recorte se mira una vez.
- **Verificación:** con los dos comandos del proc. 5; no releer el apunte completo.

## Fase 1. Material y plan (proc. 2)
1. Inventario con `carpeta_clase.py revisar`.
2. Transcripción, si falta: `reglas.py transcripcion` y sus pasos 1 a 3, con `transcribir.sh` en segundo plano.
3. Láminas: `laminas.py mapa --texto --hoja` y abrir todas las hojas. Si salen del video y la nota no existe o no coincide, seguir antes el skill `laminas-clase`.
4. Lecturas del módulo: `pdftotext` una vez y una tanda de `pasajes.py buscar` o `grep` por tema; cada cifra desde el pasaje leído, con su página.
5. Plan interno: propiedades, H2, mapa lámina → sección con las que se incrustan, el algoritmo de *Aplicación práctica* y las diferencias con las lecturas.

## Fase 2. Láminas en el apunte (proc. 3)
`laminas.py comando` para cada lámina del plan (de la nota del video, la línea para incrustarla; del PDF del curso, el `recortar.py` que se ejecuta). Cada recorte se mira una vez. Mover, renombrar o borrar, solo con el CLI de Obsidian.

## Fase 3. Redacción (proc. 4)
- Plantilla clase; `tipo: clase`. **Breve:** meta de 20 a 25 KB.
- **Sección por sección:** antes de cada una, una tanda de `grep` en sus fuentes (texto de sus láminas, transcripción en ese tramo y la lectura que la explica), en un solo comando.
- **La lámina es el ancla** (proc. regla 4), pero no se escribe «(Lámina N)» ni marcas de tiempo; lo dicho solo en el audio, atribuido («según el docente») tras hallarlo en la transcripción.
- **Formato v15** (proc. 4.2-4.3): citas en formato B `\[[[#^refN|N]]\]`, 2 a 4 enlaces `(ver [[N. Clase#Sección|texto]])` a otras clases, `## Abreviaturas` antes de las referencias; sin tarjetas de repaso ni recuadro «En pabellón».
- **Ensayos y COR/LOE** como los muestra la lámina o la tabla de la guía si es una lectura (proc. regla 3). Una cifra de lámina con riesgo clínico, con su `> [!warning] Nota clínica` (proc. regla 2).
- **Cierre** (proc. 4.3): un solo algoritmo en *Aplicación práctica*, *Síntesis docente*, *Diferencias entre la clase y las fuentes*, `## Abreviaturas` y `## N. Referencias` en formato B (`**[N]** … ^refN`) sin DOI ni PMID, con la clase como última referencia.
- Si la transcripción termina durante la redacción, leerla e incorporar lo que el docente dijo fuera de las láminas.

## Fase 4. Verificar (proc. 5), una sola pasada
`referencias.py --cifras` (con `--extra` de las láminas y de la transcripción) y `verificar.sh`, en un solo comando. Se corrige lo que señalen y se repite solo el que falló, una vez; lo que siga va al mensaje final. `git status`: solo el apunte y, si se creó en la sesión, su transcripción. **Sin commit** salvo que el usuario lo pida; si lo pide, sin esperar aprobación del mensaje.

## Mensaje final (proc. 6)
Enlace y tamaño de la nota; decisiones tomadas sin preguntar; cómo se leyó cada fuente; cuántas diferencias y las de riesgo clínico; la salida real de la verificación y lo que no revisa; si se pidió commit, el mensaje usado; y que se pueden pedir flashcards.
