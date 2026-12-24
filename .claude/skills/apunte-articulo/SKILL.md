---
name: apunte-articulo
description: Hace completo y sin pausa el apunte de un artículo científico en PDF, con la plantilla que corresponde al documento (estudio, revisión por secciones o revisión clínica) y su verificación. Usar con «haz el apunte», «apunte de este PDF/artículo» o un PDF de artículo adjunto para resumir. No renombra el PDF (normalizar-pdf) ni lo trae al vault (agregar-articulo).
argument-hint: "<PDF adjunto o ruta> [orden=N] [curso=\"…\"] [con pausa]"
---

# Apunte de artículo

Argumentos recibidos: `$ARGUMENTS`

Este skill fija el **orden de las fases**. Las reglas están en `00 Sistema/Procedimientos/Procedimiento apunte de artículo.md` (citado como "proc. N"); si algo de aquí y el procedimiento no coinciden, manda el procedimiento y se avisa la diferencia al usuario. El apunte se hace completo en este turno, sin pausa (salvo «con pausa» en el pedido, proc. 0.3): lo que falte se decide como dice el procedimiento y va al mensaje final.

## Antes de empezar
- **PDF:** la ruta de los argumentos, o el PDF adjunto en el mensaje (enlace `[[ruta|nombre]]`: usar la ruta, no el nombre). Si no hay ninguno o hay más de uno, preguntar cuál y detenerse. Varios apuntes pedidos juntos: un subagente por apunte (proc. 0.3).
- **Curso y orden:** los del pedido (`curso="…"`, `orden=N`); si faltan, se deciden como dice el proc. 9 (curso copiado de otro apunte de la carpeta; orden vacío) y se informan al final. No se pregunta.
- **Nombre del PDF:** si no está normalizado (`Año_Revista_Autor_Título.pdf`), se hace el apunte igual y el mensaje final propone normalizarlo en otra sesión, con el skill `normalizar-pdf` (proc. 0.1). El apunte no renombra el PDF.
- `git status` del vault (los cambios de otras sesiones se dejan intactos; si tocan este apunte, avisar) y Obsidian abierto (`python3 -I "00 Sistema/Scripts/config_vault.py" --vault`).

## Uso de contexto (en todas las fases)
Todo lo que entra al contexto se vuelve a pagar en cada llamada siguiente, hasta el final de la sesión:
- **Un solo modo de reglas:** el que corresponde al documento (fase 1). Cargar otro modo duplica las reglas en todas las llamadas que siguen.
- **Llamadas independientes juntas:** las lecturas, recortes y comandos que no dependen entre sí van en el mismo turno o en un solo comando de Bash.
- **Fuente única:** el PDF. No se buscan el suplemento ni los estudios que cita (proc. 2, 7 y 8).
- **Texto del PDF:** extraerlo una vez a `/tmp/apunte-<citekey>/` y leer de ahí por tramos (`grep -n`, `sed -n`), en vez de volver a leer el texto completo.
- **Imágenes:** para ubicar algo, `pdf_info.py` antes que mirar páginas. Una tabla o figura se verifica mirando su recorte (proc. 2 y 4.2); una página completa, solo si hace falta (fijar la caja, PDF escaneado). Una imagen ya revisada no se vuelve a mirar si no cambió.
- **Sin red** (proc. 9): los metadatos salen del PDF y de su ficha de PDF. No se usan `referencias.py --metadatos`, el MCP de PubMed ni otra búsqueda en internet.
- **Verificación:** una sola pasada de los scripts de la fase 4; no releer el apunte completo.
- **Conceptos:** solo si el usuario los pide (proc. 10).

## Fase 1. Documento, reglas y plan (proc. 1 y 2)
1. **Tipo de documento, antes de las reglas:** en un solo comando, `pdf_info.py info "<pdf>"`, la primera página (`pdftotext -layout -l 1 "<pdf>" -`) y las propiedades de su ficha de PDF (`grep -rlF "<nombre del PDF>" "Adjuntos/Fichas de PDF"` y, de esa ficha, `pmid`, `doi`, `revista`, `tipo_openalex` y `refs_openalex`). Con la sección de la revista, el título y `tipo_openalex`, el modo (proc. 1): estudio original, revisión sistemática o metaanálisis → `articulo`; revisión narrativa, editorial, debate, carta o guía → `secciones`; revisión clínica, seminario o protocolo → `revision`.
2. **Reglas:** `python3 -I "00 Sistema/Scripts/reglas.py" <modo>` y las partes siguientes que indica al final de cada una. Cada modo trae el procedimiento, su plantilla, el vocabulario y los scripts que usa. Leerlas todas y no volver a leer esas notas durante el apunte. Si termina con un AVISO, leer las notas completas.
3. `pdftotext -layout` del PDF completo a `/tmp/apunte-<citekey>/`. Con lo que dijo `pdf_info.py`: ¿texto seleccionable, **escaneado** o con **capa de anotaciones a mano** (se recorta con `--sin-anotaciones`)? Páginas, tablas y figuras (incluidas las rotadas). Con tablas rotadas, `pdftotext -layout` da líneas enormes: usar `-raw` para el texto y `pdf_info.py` para ubicarlas.
4. **Plan interno**, sin presentarlo: secciones y subtemas (en la plantilla por secciones, los apartados del documento y la página del PDF donde empieza cada uno, A.1), tablas y figuras que se recortan (con su formato, proc. 4.2) y cuáles se transcriben por ser de uso clínico (proc. 4), comparaciones o diagramas propios (proc. 4.4 y 4.5) y nombre de la nota (proc. 1). Con «con pausa» en el pedido, se presenta y se espera la respuesta.

## Fase 2. Recortes (proc. 4.2)
- **Qué se recorta**, como máximo 3: en la plantilla por secciones, solo las tablas y figuras de uso clínico; las demás van como una viñeta con su enlace (A.2). En la v14, las que sostienen el apunte (proc. 4).
- `pdf_info.py lineas` o `cuadricula` para fijar la caja y `recortar.py` para guardar cada imagen; se mira con `recortar.py --vista`. **Sin recortes propios** (PIL, `sips`, `magick`): si una caja corta el contenido, se corrige la caja y se vuelve a ejecutar `recortar.py`. `pdf_info.py` y `recortar.py` se ejecutan con `uv run -q --with pymupdf --with pillow python -I <script>`, no con `python3 -I` a secas; `recortar.py` avisa si el borde de la caja corta palabras o si la tabla sigue en otra página («Continued»). `recortar.py` no sobrescribe: para reemplazar un recorte, mandar el anterior a la papelera con el CLI de Obsidian (`obsidian vault="…" delete path="…"`), nunca con `rm`, y volver a ejecutarlo.
- Mirar cada recorte y confirmar que está completo (título, cuerpo, pie o leyenda), derecho y con sus colores. Las cifras que se citen de una tabla o figura se leen en la imagen, no solo en el texto extraído.

## Fase 3. Redacción
- **Plantilla por secciones:** se redacta ya condensado, con el largo máximo de A.1 (un tercio del texto del PDF sin bibliografía); `--cifras` lo informa en la fase 4.
- Crear la nota con la plantilla (proc. 1) y redactarla **sección por sección** (proc. 3, Anexo A o Anexo B): antes de cada sección, una tanda de `grep` en el texto extraído (métodos, resultados, la tabla que la sostiene), en un solo comando. Cada cifra sale de una salida de herramienta de esta sesión.
- Marcas de contenido y `\#` (proc. 5); inconsistencias (proc. 6) o, en la plantilla por secciones, advertencias de lectura solo si aparecen al leer (A.3); propiedades con los metadatos de la fase 1, incluida `cssclasses` según el tipo de estudio (proc. 9, A.4 o B.6). Notas de concepto y `enlazar_conceptos.py`, solo si el usuario los pidió (proc. 10.1).
- Trabajo intermedio en `/tmp/apunte-<citekey>/`; en el vault, solo lo definitivo. Mover, renombrar o borrar archivos solo con el CLI de Obsidian.

## Fase 4. Verificar (proc. 11), una sola pasada
1. En un solo comando: `referencias.py --cifras "<apunte>.md"` (proc. 7; usa el PDF de la propiedad `pdf`) y `verificar.sh "<apunte>.md"`. Con la plantilla por secciones, si la línea *Largo (v15)* avisa, se condensa el cuerpo.
2. Se corrige cada hallazgo leyendo el PDF (un cálculo propio se rotula **[Síntesis propia]**) y se repite solo el script que falló, una vez. Lo que siga fallando, y las fallas globales previas, van al mensaje final sin más vueltas. Sin revisiones a mano.
3. `git status`: lo nuevo debe ser solo el apunte, sus imágenes y, si se pidieron, notas de concepto. **No hacer commit** salvo que el usuario lo pida; si lo pide, hacerlo sin esperar aprobación del mensaje.

## Mensaje final (proc. 12)
Enlace a la nota; **decisiones tomadas sin preguntar** (plantilla y por qué, curso y orden o que faltan, tablas y figuras recortadas y cuáles se transcribieron, comparaciones o diagramas propios); la salida real de `--cifras` y `verificar.sh` («pasan las comprobaciones automáticas», nunca «verificado con éxito») y lo que **no** revisan; las inconsistencias relevantes (en la plantilla por secciones, las advertencias de lectura) y las diferencias entre el PDF y su ficha; los conceptos sin explicar; **dos o tres profundizaciones** numeradas, propias del artículo; si el PDF no está normalizado, la propuesta de hacerlo en otra sesión; y el recordatorio de pedir flashcards («Propón flashcards de este apunte.»). Si el usuario pide commit, el mensaje termina con las líneas que imprime `uso_tokens.py --commit` (sección *Git* de `CLAUDE.md`).
