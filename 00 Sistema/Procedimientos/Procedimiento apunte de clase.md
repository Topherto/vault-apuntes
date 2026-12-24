---
tipo: sistema
estado: vigente
aliases:
  - Procedimiento de apunte de clase
---
# Procedimiento: apunte de clase

> [!note] Uso
> Pasos para hacer el apunte de una clase (presentación en PDF, audio o video y lecturas del módulo) con la [[00 Sistema/Plantillas/Plantilla clase|Plantilla clase]]. Versión 17, 2026-12-20; la forma común (redacción, callouts, figuras y Mermaid) está en [[00 Sistema/Procedimientos/Normas comunes de apuntes|Normas comunes de apuntes]]; los cambios de cada versión, al final. El orden de las fases lo fija el skill `apunte-clase`; este procedimiento dice **qué** se hace y **con qué fuente**.
> - **Destinatario:** un residente de anestesiología que no alcanzó a tomar apuntes.
> - **Ámbito:** el eje es la clase (láminas y lo que dijo el docente); las lecturas del módulo la explican y la corrigen. Para un artículo aislado, el [[00 Sistema/Procedimientos/Procedimiento apunte de artículo|apunte de artículo]]; para una semana de rotación, el [[00 Sistema/Procedimientos/Procedimiento manual docente|manual docente]].

---

## 0. Cómo pedirlo

### 0.1 Antes de pedirlo
- La carpeta de la clase con la estructura del [[00 Sistema/Procedimientos/Procedimiento carpeta de clase|Procedimiento carpeta de clase]]: `N. Nombre.mp4`, `N. Nombre.mp3`, las láminas (`N. Nombre.pdf` del curso o, si salen del video, la nota `N. Nombre (láminas).md` con sus WebP en `Láminas/L##.webp`), `Láminas/` para los recortes y las imágenes y las lecturas del módulo en `Material complementario/`. Si el curso no entrega el PDF de las láminas pero el video las muestra, se generan desde el video (punto 2.3).
- `git status` limpio en lo que se va a tocar. Los cambios de otras sesiones se dejan intactos.
- Obsidian abierto (la verificación final usa su CLI).

### 0.2 Mensaje para copiar
```
/apunte-clase carpeta="<curso>/<N. clase>"
```
Sin el skill:
```
Haz el apunte de la clase de la carpeta <ruta> siguiendo [[00 Sistema/Procedimientos/Procedimiento apunte de clase]], completo y sin pausa. [Curso: <nombre>, clase <N>, si no se deducen de la carpeta.]
```

---

## 1. Reglas propias de la clase

La fidelidad a las fuentes (`CLAUDE.md`) y la forma ([[00 Sistema/Procedimientos/Normas comunes de apuntes|Normas comunes de apuntes]]) valen completas; aquí va solo lo propio de la clase.

1. **Fuentes, todas locales y sin red.**
   - La **clase** (láminas y transcripción) fija los temas, el orden y lo que el docente enfatizó.
   - Las **lecturas del módulo** (`Material complementario/`) la explican y la corrigen. Se consultan por búsquedas en su texto local (punto 2.4), no se leen completas ni se consultan con NotebookLM.
   - **No se busca, descarga ni lee literatura externa, ni se buscan PMID o DOI** (ni `referencias.py` con red, ni `referencias_clase.py`, ni el acceso institucional). Los ensayos y guías que cita la clase se registran como los presenta la lámina y se citan con ella. Contrastar un ensayo con su artículo es otro pedido.
2. **La lámina frente a la lectura.** Si una lectura del módulo contradice a la lámina, el apunte sigue a la lectura y lo declara en *Diferencias entre la clase y las fuentes*; nunca se corrige en silencio ni se omite el dato de la lámina. Una cifra de lámina que parece un error con riesgo clínico (una dosis diez veces mayor, una unidad o un signo cambiados) y que ninguna lectura permite contrastar se copia como está, con un `> [!warning] Nota clínica` al lado que pide confirmarla antes de usarla, sin dar de memoria la «correcta»; también va a *Diferencias*.
3. **Atribución.** La cifra de un ensayo que muestra la lámina se cita con la lámina («en SIESTA, según la Lámina 12»); la de una tabla de una lectura que resume varios ensayos, con esa tabla y su fila. Las clases de recomendación se copian de la tabla de la guía si es una lectura del módulo, en la forma `(COR 2a, LOE B-NR)`; si solo están en la lámina, se citan con ella. Un cálculo propio se rotula «cálculo propio».
4. **Lámina como ancla, sin escribirla en el texto.** Lo que está en una lámina se redacta desde la lámina (texto y, si hace falta, la imagen), pero el apunte no lleva «(Lámina N)» ni marcas de tiempo (pedido del usuario, 2026-12-20: no sirven al repasar). Lo que el docente dice solo en el audio se busca antes en la transcripción (`grep -n`) y se atribuye en el texto («según el docente») o en una viñeta **Lo que enfatiza el docente**; si no está en la transcripción, no se le atribuye. La lámina sí se nombra cuando es el sujeto de la frase («la Lámina 7 compara…»), en los pies de imagen y en *Diferencias*.
5. **Láminas como imagen.** Se miran todas en las hojas de miniaturas; un esquema, una curva o una tabla no se describe solo por su texto extraído. De las láminas sacadas del video (OCR), toda cifra o símbolo (`< > ≤ ≥ ~ ± % °`) que el apunte cite se confirma en la imagen.

---

## 2. Fase 1: material y plan

Sin escribir en el vault (los temporales van en `/tmp/clase-<N>/`):

1. **Inventario:** `python3 -I "00 Sistema/Scripts/carpeta_clase.py" revisar "<carpeta>"`. Si no dice `CUMPLE` pero hay láminas (o video) y audio, se sigue y lo que falta va al mensaje final; el apunte no reordena la carpeta. Si falta lo esencial, se detiene y se propone ordenarla con el [[00 Sistema/Procedimientos/Procedimiento carpeta de clase|Procedimiento carpeta de clase]].
2. **Transcripción, si no existe:** pasos 1 a 3 del [[00 Sistema/Procedimientos/Procedimiento transcripción de clase|Procedimiento transcripción de clase]] (`reglas.py transcripcion`), con `transcribir.sh` en segundo plano al comienzo y el vocabulario tomado de las láminas. Se lee cuando termina, sin sondearla. El apunte la enlaza en la propiedad `transcripcion`.
3. **Láminas:**
   - **PDF del curso:** `uv run -q --with pymupdf --with pillow python -I "00 Sistema/Scripts/laminas.py" mapa "<carpeta>/<clase>.pdf" --texto --hoja /tmp/clase-<N>/laminas` numera las láminas (L1, L2…) y deja hojas de 12 miniaturas, que se abren todas como imagen.
   - **Del video:** la nota `<N. Nombre> (láminas).md` (una sección `## L7` por lámina, con su imagen `Láminas/L07.webp` y su OCR). Si existe, se reutiliza después de comprobarla (`--comprobar`, debe dar COINCIDE); si falta o no coincide, se sigue el [[00 Sistema/Procedimientos/Procedimiento láminas de clase|Procedimiento láminas de clase]] (skill `laminas-clase`). `laminas.py mapa NOTA.md` da el mapa igual que con un PDF.
   - Si hay PDF y video y difieren (número de láminas o títulos), se usan las del video, que coinciden con la transcripción, y se informa.
4. **Lecturas del módulo:** `pdftotext` de cada PDF a `/tmp/clase-<N>/`, una vez. Por cada tema de las láminas, una tanda de búsquedas en un solo comando: `python3 -I "00 Sistema/Scripts/pasajes.py" buscar "<carpeta>" "<patrón>"` (local) o `grep -n` en el texto. Antes de concluir que una lectura no trae algo, se busca con términos en inglés, sinónimos y abreviaturas. Cada cifra se escribe desde el pasaje leído, con su página. Autor, año, título y revista de cada lectura salen de su primera página o de su ficha de PDF.
5. **Plan** (interno; sus decisiones van al mensaje final):
   - **Propiedades:** `curso`, `rotacion` e `institucion_docente` se copian de otra clase del mismo curso que ya tenga apunte (`grep -h -E '^(curso|rotacion|institucion_docente):' "<carpeta del curso>"/*/*.md`), porque `Clases.base` agrupa por `curso`; si no hay otra, `curso` es el nombre oficial de la primera lámina o el de la carpeta del curso. `orden_curso` es el número de la carpeta de la clase (`3. Trombectomia…` → 3). Lo que diga el pedido manda.
   - Los H2 en el orden de la clase, los objetivos y el algoritmo de *Aplicación práctica*.
   - **Mapa lámina → sección**, con las láminas que se incrustan: solo las que enseñan algo que el texto no cubre (curvas, esquemas, tablas, imágenes); no títulos, separadores, láminas que repiten texto ni ilegibles.
   - Las diferencias detectadas con las lecturas.

---

## 3. Fase 2: láminas en el apunte

- **Láminas de la nota del video:** ya son WebP; se incrusta la lámina entera con la línea que imprime `laminas.py comando "<carpeta>/<N. Nombre> (láminas).md" L7`, con «Lámina 7» en la descripción.
- **Láminas del PDF del curso:** `uv run -q --with pymupdf --with pillow python -I "00 Sistema/Scripts/laminas.py" comando "<carpeta>/<clase>.pdf" L7 "<carpeta>/Láminas/07_nombre_descriptivo.webp"` imprime la llamada a `recortar.py` con la caja de la lámina, `--formato calidad88 --ppp nativo` y un `--esperado` tomado del título; se ejecuta tal cual o con otro `--esperado` que solo esté en esa lámina. Una lámina por archivo, en `Láminas/` de la carpeta de la clase, con nombres `NN_descripcion.webp` en el orden de la clase (dos láminas de una página: `19a_…`, `19b_…`).
- Cada recorte se abre una vez (normas comunes, punto 3).

---

## 4. Fase 3: redacción

Estructura de la [[00 Sistema/Plantillas/Plantilla clase|Plantilla clase]]. **Breve:** el apunte explica lo que enseñó la clase, no la transcribe ni la repite lámina por lámina; la meta es de unos 20 a 25 KB, y si pasa de unos 30 KB se recorta lo que repite las láminas o las lecturas.

### 4.1 Propiedades y ficha
- Propiedades: `titulo`, `aliases`, `curso`, `orden_curso`, `docente`, `institucion_docente`, `rotacion`, `tipo: clase`, `transcripcion`, `tags`, `fecha_ultima_revision` (vacía), `fecha_creacion` (valores en el [[00 Sistema/Vocabularios/Vocabulario de propiedades|vocabulario]]).
- **Bajada** en cursiva bajo el H1: el problema clínico de la clase en una o dos líneas.
- **Ficha (`> [!info]`), corta:** curso, docente, enlaces a la clase (láminas, video y audio), lecturas del módulo (`📄 [[archivo.pdf|Autor (Revista Año) — título]]`) y ensayos y guías citados como los presenta la clase. Sin PubMed ni DOI.
- **Perlas (`> [!tip]`):** 3 o 4, cada una con su cita.
- **`## Objetivos docentes`** (sin número): 3 o 4 («Al terminar este apunte, el residente podrá…»). Sin índice: Obsidian muestra el esquema de la nota.

### 4.2 Cuerpo
Con la forma de las [[00 Sistema/Procedimientos/Normas comunes de apuntes|normas comunes]] (redacción desde el fundamento, callouts, KaTeX, tablas y Mermaid). Lo propio de la clase:
- **Se redacta sección por sección.** Antes de escribir cada sección se vuelven a abrir sus fuentes: el texto de sus láminas (salida de `laminas.py mapa --texto`), la transcripción en ese tramo y la lectura del módulo que la explica (con su tabla de recomendaciones, si es una guía). Cifras y COR/LOE se copian de ahí, no del plan ni de lo leído horas antes.
- H2 numerados (`## 1.`, `## 2.`…) en el orden de la clase. Lo que no viene de la clase y se agrega para explicarla lleva «(complemento)» en el encabezado.
- **Citas (formato B, estándar del vault):** `\[[[#^refN|N]]\]` (varias: `\[[[#^ref2|2]], [[#^ref5|5]]\]`) para las lecturas del módulo y para identificar un ensayo o una guía que cita la clase (punto 4.3). Una afirmación con cifra de una lectura lleva su cita. Nunca dentro de un encabezado: la cita va en la primera línea de la sección.
- **Enlaces entre clases** (estilo UpToDate): donde un concepto se desarrolla en otra clase, `(ver [[N. Clase#Sección exacta|texto breve]])` al final de la frase, con el encabezado copiado tal cual; 2 a 4 por apunte, solo si aportan.
- **Imágenes:** `![Lámina N: descripción](Láminas/NN_nombre.webp)` bajo la sección que la explica. Las curvas, esquemas y tablas llevan debajo su `> [!info]` de análisis (normas comunes, punto 2), con un título que dice el contenido y no el número («Grados de HIA», «Ketamina frente a etomidato en el registro NEAR»), escrito después de abrir la lámina como imagen (regla 5).
- **Callouts** de las normas comunes repartidos por el cuerpo, además de las perlas iniciales.
- **Ensayos:** lo que muestra la lámina (diseño, n, ramas, desenlace y su resultado) y lo que dice el docente, citado con la lámina. No se completa con lo que la lámina no trae. Si el ensayo está entre las lecturas del módulo, se completa desde su texto y lo que no coincide va a *Diferencias*.
- **Mermaid:** sin marcas de tiempo ni citas dentro de los diagramas, y sin línea *Fuente* debajo.

### 4.3 Cierre
- **Aplicación práctica** (penúltimo H2 numerado, antes de la síntesis): **un** algoritmo, el que la clase enseña: la conducción paso a paso (`flowchart LR` o por fases) o el rescate ante la crisis aguda del tema (`flowchart TD`). Integra lo que ya está en el apunte, con las mismas citas y sin cifras nuevas; lo que no viene de la clase lleva «(complemento)».
- **Síntesis docente:** los mensajes principales de la clase, según el docente (lámina de cierre o transcripción).
- **`## Diferencias entre la clase y las fuentes`** (sin número, antes de las referencias), en un `> [!warning]`: una viñeta por diferencia, con el texto de la lámina entre comillas, lo que dice la lectura y la cita, sin explicaciones que no estén en una fuente; incluye las notas clínicas de la regla 2. Si no hay diferencias, se escribe que no se encontraron; si ninguna lectura trata esas cifras, se dice así.
- **`## Abreviaturas`** (sin número, después de *Diferencias* y antes de las referencias): las siglas del apunte en una línea, en orden alfabético, «SIGLA: significado.», como en las guías clínicas.
- **`## N. Referencias`** (numerado, el último H2), sin DOI ni PMID, en formato B: una referencia por párrafo, `**[N]** … ^refN`, numeradas en orden de aparición y separadas por una línea en blanco:
  - lecturas del módulo: `**[N]** **Autores.** *Título*. **Revista**. Año. ↗ [[archivo.pdf#page=P|PDF en el vault, p. P]] ^refN`, con la página de lo citado;
  - ensayos y guías que cita la clase: `**[N]** **Autor et al.** *Título o nombre del ensayo*. **Revista**. Año. ^refN`, con los datos que da la lámina (sin «Citado en la Lámina N»);
  - la **última** es la clase misma (curso, módulo, docente, año); una referencia que se agrega después va antes que ella.

---

## 5. Fase 4: verificación, una sola pasada

Al terminar, en un solo comando:
```bash
python3 -I "00 Sistema/Scripts/referencias.py" --cifras "<nota>.md" --extra "<láminas: PDF del curso o nota (láminas).md>" --extra "Adjuntos/Transcripciones de clases/<apunte> Transcripción.md"; "00 Sistema/Scripts/verificar.sh" "<nota>.md"
```
- **`--cifras`** busca cada cifra en la fuente que cita su línea: el PDF enlazado en la referencia citada (`[^N]` o `[[#^refN|N]]`) o, en las líneas sin cita, todos los `--extra` (láminas y transcripción; desde la v15 ya no hay «Lámina N» ni marcas que restrinjan la búsqueda, así que valida con menos precisión). Una sub-viñeta hereda la cita de su viñeta madre y una tabla, la de su encabezado. Cada hallazgo se resuelve citando la fuente, rotulando el cálculo propio o quitando la cifra. Comprueba que la cifra **exista** cerca en la fuente, no que signifique lo mismo; de las láminas del video lee el OCR, no la imagen (regla 5).
- **`verificar.sh`** reconoce `tipo: clase` (lo que revisa está en `Scripts.md`).
- Se corrige lo que señalen y se repite solo el que falló, una vez; lo que siga fallando va al mensaje final.
- `git status`: solo el apunte y, si se creó en la sesión, su transcripción.

---

## 6. Mensaje final

- Enlace a la nota (`[[ruta]]`) y su tamaño.
- **Decisiones tomadas sin preguntar:** curso y orden, de dónde salen las láminas, láminas incrustadas y estructura, para que el usuario las corrija sobre el apunte.
- **Cómo se leyó cada fuente:** láminas, transcripción y cada lectura (por búsquedas en su texto), y las cifras de lámina que ninguna lectura permitió contrastar.
- *Diferencias*: cuántas, y las de riesgo clínico.
- La salida real de la verificación («pasan las comprobaciones automáticas», nunca «verificado con éxito») y lo que no revisa: que cada cifra pertenezca al ensayo y al grupo que dice el apunte, que la explicación sea correcta y que no falten diferencias con la clase.
- Si el usuario pidió commit, el mensaje usado (`Clase <N> <Curso>: apunte de <Título>`). Al final, que se pueden pedir flashcards.

---

## Historial de versiones
- **Versión publicada** (2026-12-21): primera versión de vault-apuntes, derivada de un vault personal de residencia; el historial previo no se incluye.
