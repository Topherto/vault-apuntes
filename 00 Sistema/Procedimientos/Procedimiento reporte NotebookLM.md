---
tipo: sistema
estado: vigente
aliases:
  - Procedimiento de reporte NotebookLM
---
# Procedimiento: reporte NotebookLM de un PDF

> [!note] Uso
> Versión 6, 2026-12-20 (propiedad `fecha_ultima_revision`, vacía: la pone solo el usuario cuando estudia el reporte). Versión 5, 2026-12-03 (punto 3: reporte de toda una carpeta, a pedido). Versión 4, 2026-11-23 (punto 7: audio de un PDF, siempre `.m4a`, con la instrucción vigente del registro de iteraciones; el Git pasa al punto 8). Genera con NotebookLM un reporte de **un** PDF (o, a pedido, de toda su carpeta: punto 3) para orientarse sin gastar contexto, lo guarda junto al PDF, lo vincula a su ficha y convierte sus bloques ASCII: las tablas a tabla Markdown y los dibujos a Mermaid o SVG. Pedir el reporte basta: no se presenta plan ni se espera aprobación, salvo que el pedido sea ambiguo. El orden de los pasos lo fija el skill `reporte-notebooklm`. El reporte **no es un apunte**: no reemplaza a `apunte-articulo`.

## 1. Notebook y fuente
1. `python3 -I "00 Sistema/Scripts/pasajes.py" listar` (fuera del sandbox). Si no existe el notebook de la carpeta («Vault · <carpeta madre> · <carpeta>»), `pasajes.py crear "<carpeta>"`: **sube todos los PDF de la carpeta**, no solo el pedido.
2. El id de la fuente sale de `notebooklm source list -n <id notebook> --json` (buscar el PDF por nombre). El reporte se limita a esa fuente con `-s`, para no mezclar los demás artículos.
3. Si el PDF está escaneado, antes `ocr_buscable.py`. Comparten sesión: no correr dos comandos de NotebookLM a la vez. Si la sesión venció, el usuario corre `notebooklm login --browser chrome`.

## 2. Generar
- **Formato:** por omisión, `briefing-doc` (el prompt propio de NotebookLM), siempre con `--language es`. `study-guide`, `blog-post` o `custom` solo si el usuario los pide.
- **Custom (solo a pedido):** el prompt es el de [[00 Sistema/Plantillas/Prompt reporte NotebookLM|Prompt reporte NotebookLM]] (v3), copiado a `/tmp/<tema>/prompt.txt`: `notebooklm generate report --format custom --prompt-file /tmp/<tema>/prompt.txt -n <notebook> -s <fuente> --language es --wait`.
- **Cupo:** cada generación gasta cupo de la cuenta; no regenerar ni probar variantes sin que el usuario lo pida.
- **Descarga:** `notebooklm download report /tmp/<tema>/<nombre>.md -n <notebook> --latest --force`. «Último» es el último artefacto del notebook: comprobar que el título coincide con el recién generado.
- El reporte **no se contrasta con el PDF salvo que el usuario lo pida**: la idea es ahorrar contexto. Si lo pide, la lectura es completa (`pdftotext` a `/tmp`) y el resultado va en un recuadro plegado del reporte, no en el texto.

## 3. Guardar y vincular
- **Ubicación y nombre:** junto al PDF, `{nombre del PDF sin extensión} Reporte NLM.md`; las variantes llevan sufijo (`… Reporte NLM custom v3.md`).
- **Propiedades** (`tipo: reporte-notebooklm`, `formato`, `idioma`, `fuente`, `ficha`, `notebook`, `generado`, `fecha_ultima_revision` vacía): ver *Notas de reporte de NotebookLM* en el [[00 Sistema/Vocabularios/Vocabulario de propiedades|vocabulario]]. La salida de NotebookLM va **sin editar**, salvo los bloques ASCII convertidos (punto 4), con una cabecera que enlaza al PDF y a la ficha, dice qué bloques se convirtieron y en qué (tabla o esquema) y, si hubo contraste, un recuadro plegado.
- **Ficha del PDF:** propiedad `notebooklm` (lista de enlaces entre comillas, en orden de creación) y una línea «Reporte NotebookLM» en el cuerpo. `fichas_pdf.py` las conserva al regenerar la ficha (también tras un renombre).
- Comprobar con el CLI de Obsidian que los enlaces del reporte y de la ficha resuelven.
- **Reporte de toda la carpeta** (solo si se pide; adoptado el 2026-12-03): un `-s` por cada PDF de la carpeta, sin las copias de un mismo artículo ni las fuentes del notebook sin archivo en el vault. Nombre `{carpeta} Reporte NLM.md`, en la carpeta; `fuente` y `ficha` como **listas**, un enlace por PDF en el orden de sus nombres; la cabecera enumera los PDF y dice cuáles se excluyeron y por qué. En la ficha de cada PDF, el enlace en `notebooklm` y la línea «Reporte NotebookLM: … (briefing doc de toda la carpeta)», que `fichas_pdf.py` conserva. Sus flashcards necesitan antes un citekey propio (con varias fichas, `flashcards.py` no lo deduce).

## 4. Bloques ASCII (automático)
Cada reporte nuevo pasa por este punto. Si `esquemas.py ascii` no encuentra bloques, no se crea nada.
1. `esquemas.py ascii "<reporte>"` lista los bloques ASCII con su número, su tipo (`tabla`, `barras` o `dibujo`) y la conversión sugerida.
2. **Tabla ASCII** (`+---+`, filas con `|`) → **tabla Markdown**, no esquema: sin archivo en `Adjuntos/Esquemas/`, sin renderizar y sin tocar la propiedad `esquemas` de la ficha. **Barras** (`█`) que comparan desenlaces → tabla Markdown con los valores; si es un flujo, Mermaid. Se edita el reporte en su lugar, con una línea de fuente en cursiva debajo (páginas del PDF).
3. **Dibujo** → **Mermaid** si es un diagrama (flujo, algoritmo, relación causal, línea de tiempo) y **SVG** si es una ilustración (formas, compartimentos, curva con ejes; las curvas con `esquemas.py curva` desde un JSON). Reglas en *Esquemas* del vocabulario. Antes de crear uno, buscar si ya existe en `Adjuntos/Esquemas/` el mismo tema y reutilizarlo.
4. **Cifras** (tabla o esquema): cada número se busca en el texto local del PDF con `pasajes.py buscar "<carpeta>" "<número o frase>" --fuente "<parte del nombre>"` (sin red, sin leer el PDF completo). Si no aparece, el número no va. En un esquema, lo ilustrativo (tamaños, forma de una curva) se rotula «ilustrativo» y el pie lleva la fuente.
5. **Solo para esquemas:** `esquemas.py validar` y `esquemas.py renderizar`, y **mirar la imagen** antes de enlazar (fuera del sandbox para Mermaid); luego `esquemas.py incrustar "<reporte>" "<esquema>" --reemplazar N` (el número cambia tras cada reemplazo: volver a correr `ascii`) y `esquemas.py ficha "<ficha>" "<esquema>"`.
- `ascii` clasifica por la forma del bloque, no por su contenido: la decisión final es de quien convierte. `validar` no revisa cifras ni aspecto. Mermaid se verificó con mermaid 11 en Chrome, no en el Obsidian del usuario. Detecta tablas `+---+`, con filas `|…|` y con bordes Unicode (`┌─┬─┐`, `╔═╦═╗`); **no detecta** un flujo hecho solo con `|` y `v` ni una tabla alineada con espacios: si el reporte trae uno, se convierte igual al verlo.

## 5. Edición y contraste (solo si el usuario lo pide)
- Una edición propia cambia la cabecera de «sin editar» a «con ediciones propias» y dice qué se tocó; lo agregado desde el PDF se toma de su texto (`pdftotext` o `pasajes.py buscar`), nunca de memoria.
- La figura del artículo se recorta con `recortar.py` (a `Adjuntos/Figuras de artículos/`, con `--vista` y `--esperado`).
- El contraste completo con el PDF va en un recuadro plegado del reporte.

## 6. Lo que se sabe de la calidad (Ropper 2012, una sola prueba)
- Sirve para dosis, umbrales, fórmulas, guías y efectos adversos; con el prompt v3 las cifras clínicas salieron correctas y no hubo errores de conducta.
- **No sirve para lo que dice de cada estudio** (diseño, n, hallazgos): rellena con los títulos de la bibliografía y con conocimiento propio, y suma mecanismos que el artículo no da.
- Un reporte con prompt de exhaustividad omite menos datos pero inventa más; la fidelidad del verbo (`should` → «se recomienda») sí mejora con instrucciones. Falta probar con un estudio original y con una guía.

## 7. Audio de un PDF («apunte de audio»)
Un «resumen de audio» del PDF es un **apunte de audio**: material de orientación como el reporte, sin plan ni aprobación.
- **Generar** (fuera del sandbox; mismo notebook y fuente que el punto 1, `-s` siempre): `notebooklm generate audio -n <notebook> -s <fuente> --language es --format deep-dive --length default --wait --timeout 1500 --json "<instrucción>" > /tmp/<tema>/gen.json`. La instrucción es la **vigente** de [[00 Sistema/Registros/Iteraciones de audio NotebookLM|Iteraciones de audio NotebookLM]] (general, sin nombrar el artículo; sus bloques de énfasis y de cierre solo si el usuario los pide). El formato y la duración son los de arriba salvo que el usuario pida otros. La instrucción exacta se informa al usuario en el mensaje final. Mismo cupo que el reporte (punto 2).
- **Descargar:** `notebooklm download audio -n <notebook> -a <id del artefacto> --force "<carpeta del PDF>/<nombre del PDF sin extensión> Audio NLM.m4a"`. **La extensión es `.m4a`, nunca `.mp4` ni `.mp3`:** NotebookLM entrega AAC en un contenedor MP4 (`ffprobe`: `codec_name=aac`), así que `.mp3` obligaría a recodificar con pérdida y `.mp4` lo hace pasar por un video de clase (`carpeta_clase.py` lo comprimiría; `estado_clases.py` la carpeta como clase). Comprobar con `ffprobe` el códec y la duración.
- **Vincular:** el enlace `"[[ruta/… Audio NLM.m4a]]"` se agrega a la lista `notebooklm` de la ficha editando el YAML a mano (`obsidian property:set` reescribe la ficha: convierte la lista en texto y quita comillas), más la línea «Apunte de audio NotebookLM» en el cuerpo (`fichas_pdf.py` la regenera con esa etiqueta si el enlace termina en `.m4a`, `.mp3`, `.mp4`, `.wav` o `.aac`). Comprobar con el CLI de Obsidian que el enlace resuelve.
- **No se contrasta ni se cita:** el audio no es fuente de cifras; no se escucha ni se compara con el PDF salvo que el usuario pida el análisis (transcripción con Whisper a `/tmp`, contraste con el texto del PDF y registro de la iteración en [[00 Sistema/Registros/Iteraciones de audio NotebookLM|Iteraciones de audio NotebookLM]]).

## 8. Git
Solo los archivos de la sesión (reporte, ficha, esquemas si los hubo, notas del sistema). Commit solo si el usuario lo pide; sin esperar aprobación del mensaje, que termina con la línea de la sección *Git* de `CLAUDE.md`.
