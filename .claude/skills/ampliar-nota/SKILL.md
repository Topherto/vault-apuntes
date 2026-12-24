---
name: ampliar-nota
description: Amplía o corrige una nota ya hecha (reporte de NotebookLM, apunte, manual o concepto) con contenido tomado de fuentes leídas en la sesión, sea profundizar una definición, agregar un apartado, una tabla comparativa o las dosis de una guía. Usar con «profundiza en…», «agrega un apartado de…», «explica por qué…», «dame las dosis de…» o «déjalo como tabla» sobre una nota abierta o adjunta. No rehace el apunte ni crea flashcards.
argument-hint: "<qué agregar o cambiar> [nota]"
---

# Ampliar o corregir una nota

Argumentos recibidos: `$ARGUMENTS`

Este skill fija el **orden de las fuentes** y cómo se marca lo agregado cuando se amplía una nota ya hecha: reporte de NotebookLM, apunte de artículo o de clase, manual o concepto. Rige la sección *Fidelidad a las fuentes* de `CLAUDE.md`: una cifra, una dosis, un umbral o una recomendación se escribe solo desde una salida de herramienta de esta sesión que la contenga.

## Paso 0. Nota y tipo de pedido
- **Nota:** la del `linked_content` o del `editor_selection`; si no hay, la nota activa (`obsidian vault="…" eval code="app.workspace.getActiveFile()?.path"`). Si no queda claro, preguntar y detenerse.
- **Tipo de pedido:**
  - **Forma** (pasar a viñetas, a tabla, reordenar, acortar, borrar una sección): se edita con lo que la nota ya dice, sin cargar reglas ni buscar fuentes. Ninguna cifra cambia; si al reordenar falta un dato, no se completa de memoria.
  - **Contenido nuevo** (profundizar, explicar un mecanismo, agregar un apartado, dosis, criterios, comparar guías): pasos 1 a 4.
- Leer de la nota solo sus encabezados (`grep -n "^#"`) y la sección que se toca.

## Paso 1. Reglas (solo con contenido nuevo)
`python3 -I "00 Sistema/Scripts/reglas.py" ampliar`, una vez por conversación.

## Paso 2. Fuente, en este orden
1. **La fuente de la nota:** el PDF de la propiedad `pdf` o del que salió el reporte, y en una clase sus láminas, transcripción y `Material complementario/`. Se busca con `pasajes.py buscar` o con `pdftotext` a `/tmp` y `grep`.
2. **Lo que ya está en el vault:** `grep -ril "<término>" "Adjuntos/Fichas de PDF"` (título y abstract de cada ficha) y, con el candidato, su PDF.
3. **Una fuente nueva**, si las anteriores no lo traen: guía o revisión con el skill `agregar-articulo` (búsqueda en PubMed, PDF y ficha en la carpeta de la nota) y se lee el pasaje; para la cifra de un ensayo citado, `referencias.py --abstract <PMID>`. Con red, fuera del sandbox.
4. **Sin fuente:** las cifras, dosis, umbrales y recomendaciones no se escriben, y se dice en el mensaje final qué se buscó. Una explicación conceptual (un mecanismo, una definición) que no se encontró en ninguna fuente se puede escribir solo rotulada `*(sin fuente: conocimiento general)*`.

Si el pedido nombra la fuente («según las guías AHA y ERC», «de la revisión de…»), se usa esa y no otra; si no está en el vault, paso 3.

## Paso 3. Escribir
- En el lugar que dice el pedido y con el formato de la nota (viñetas, tablas, callouts ya usados). No se rehace lo que no se pidió.
- **Cada dato agregado lleva su fuente a la vista:** enlace a la página del PDF local (`[[ruta/al.pdf#page=N|Autor año, p. N]]`) o la forma de cita que la nota ya usa (nota al pie, «Lámina N»). Una cifra que viene de la tabla de una revisión se atribuye a la revisión, no al ensayo original. Las clases de recomendación se copian de la tabla de la guía.
- **Reporte de NotebookLM:** la cabecera pasa de «sin editar» a «con ediciones propias» y dice qué se tocó (procedimiento de reporte, punto 5).
- `fecha_ultima_revision` (cuándo la estudió el usuario) se conserva tal cual. Un `#` pegado a una palabra se escribe `\#`.

## Paso 4. Comprobar
- Enlaces: `app.metadataCache.unresolvedLinks["<ruta>"]` vacío para lo agregado.
- Apunte de artículo o de clase: `referencias.py --cifras "<nota>"` y `verificar.sh "<nota>"`; solo pueden quedar los hallazgos que la nota ya tenía.
- Otras notas: releer lo agregado contra el pasaje del que salió.
- `git status`: solo la nota y, si se agregó una fuente, su ficha. **No hacer commit** salvo que el usuario lo pida.

## Mensaje final
Qué se agregó y dónde; por cada dato, la fuente y la página; lo que se buscó y no se encontró; lo que quedó rotulado sin fuente, y lo que no se comprobó.
