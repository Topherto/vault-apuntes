---
tipo: sistema
estado: vigente
---
# Procedimiento: flashcards

> [!note] Uso
> Pasos para proponer, escribir y sincronizar con Anki las flashcards de los apuntes, con la [[00 Sistema/Plantillas/Plantilla flashcards|Plantilla flashcards]]. Los valores fijos (mazos, formatos, etiquetas) están en [[00 Sistema/Vocabularios/Vocabulario de propiedades#Notas de flashcards|Vocabulario de propiedades]] y el script en [[00 Sistema/Scripts/Scripts|Scripts]]. Versión 12, 2026-11-26; los cambios de cada versión están al final, en *Historial de versiones*. El orden de los pasos de cada tarea lo fija el skill `flashcards` (`.claude/skills/flashcards/SKILL.md`).
> - **Principio:** la tarjeta oficial vive en el vault, en un formato propio que no depende de Anki ni de ningún plugin. Anki es la copia en la que se repasa y lo que se cambia allí vuelve a la nota (punto 6). Para cambiar de herramienta (por ejemplo, el plugin Spaced Repetition) basta con escribir otro adaptador, sin tocar las notas.
> - **La programación de los repasos nunca se escribe en el vault.** Vive solo en Anki.

## 0. Cómo pedirlo

### 0.1 Mensajes para copiar
- **Desde una selección**, mientras se lee el apunte: seleccionar el texto y escribir
```
Flashcard de esto.
```
- **Al terminar de leer un apunte:**
```
Propón flashcards de este apunte.
```
- **Enviar o sincronizar** (con Anki abierto en el Mac; las dos frases hacen lo mismo, punto 6):
```
Envía las flashcards a Anki.
```
```
Sincroniza Anki.
```
- **Después de revisar el archivo de propuestas** (punto 4.1):
```
Revisé las propuestas.
```
- **Revisar lo marcado en el teléfono:**
```
Revisa las flashcards con bandera.
```

### 0.2 Cómo aprobar
- **Desde una selección (de 1 a 3 variantes): en el chat.** Se responde, por ejemplo: «apruebo la 2» o «la 1, pero cambia…».
- **Al terminar un apunte (la tanda de 10 a 20): en el archivo de propuestas** (punto 4.1). Se marca *Aprobar* o *Descartar* bajo cada tarjeta, se escriben comentarios y al terminar se avisa en el chat.
- En los dos casos, solo se escriben en la nota de flashcards las aprobadas.

## 1. Nota de flashcards
- **Una nota por apunte**, en `Adjuntos/Flashcards/` (carpeta plana, como las de tablas y figuras; la única subcarpeta es `Propuestas/`, punto 4.1). El apunte **no se modifica**: desde él se llega a sus tarjetas por el panel *Backlinks* y por la Base [[00 Sistema/Bases/Flashcards.base|Flashcards.base]] (punto 8).
- **Nombre:**
  - Apunte con `citekey`: `{citekey} Flashcards.md`.
  - **Reporte de NotebookLM** (`tipo: reporte-notebooklm`): el reporte no tiene `citekey` propio, pero las tarjetas son del estudio que lo originó. Se usa el **`citekey` del estudio**, armado como en el apunte de artículo (año + abreviatura NLM de la revista + primer autor + 3 primeras palabras con significado del título) con los datos de la ficha del PDF (`año`, `sigla`, `primer_autor`, `titulo`; la abreviatura NLM está en *Siglas de revistas*): `{citekey del estudio} Flashcards.md`. Ejemplo: `2023jamaneurolwolfeffectivenesslumbarcerebrospinal Flashcards.md`. Si el estudio ya tiene apunte de artículo con `citekey`, las tarjetas van en la nota de ese apunte, no en la del reporte.
  - Nota de concepto: `Concepto {nombre del concepto} Flashcards.md`.
  - Otra nota sin `citekey` (manual, clase): `{nombre de la nota} Flashcards.md`.
- **Se crea** con la plantilla la primera vez que se aprueba una tarjeta de ese apunte. Propiedades:
  - `aliases`: `{alias del apunte} – Flashcards` (por ejemplo `Czosnyka 2022 – Flashcards`), para encontrarla con el buscador rápido. En un reporte, `{Autor Año} – Flashcards`.
  - `apunte`: enlace completo al apunte (o al concepto). En un reporte, al reporte con el alias «Reporte NotebookLM de {Autor Año}».
  - `apunte_origen`: solo en conceptos. Enlace al apunte en cuyo tema se creó el concepto; de él heredan el mazo y las etiquetas de carpeta y especialidad (punto 5).
  - `clave`: el `citekey` (en un reporte de NotebookLM, el del estudio); en notas sin `citekey`, el nombre en minúsculas, sin tildes y con guiones (en conceptos, `concepto-{nombre}`). Es la base de los ID.
  - `mazo`: punto 5.
  - `fecha_creacion` y `fecha_actualizacion`: esta última se cambia cada vez que se agrega, corrige o retira una tarjeta (`traer` y `adjuntar` la cambian en las notas que escriben).
  - `n_tarjetas`: número de tarjetas activas de la nota (un cloze cuenta como una, aunque en Anki dé varias; las retiradas no cuentan). Se actualiza junto con `fecha_actualizacion`. La muestra la Base.
- **Cuerpo:** las tarjetas en el orden del apunte, agrupadas bajo H2 con el mismo número y nombre de la sección H2 del apunte de donde salen. Al final, la sección `## Retiradas`.
- **Un concepto que aparece en varios artículos** tiene sus tarjetas en la nota del concepto, no repetidas en cada artículo.

## 2. Formato de la tarjeta
Cada tarjeta es un callout plegado seguido de su ID:

```markdown
> [!flashcard]- ¿Qué umbral de PRx se usa para definir la falla de la autorregulación y de dónde sale?
> **PRx > 0.3.** Se fijó en un modelo de hipotensión en lechones y no se verificó clínicamente.
>
> - **Fuente:** [[<carpeta>/…/Título (Czosnyka 2022)#3.2 Encabezado exacto|Czosnyka 2022 · 3.2]]
> - **Formato:** básica

^fc-2022anesthanalgczosnykaprocondebateclinical-001
```

- **Título del callout:** el frente de la tarjeta, en una sola línea.
- **Cuerpo:** el reverso. Puede tener varias líneas, listas e imágenes `![[…]]`.
- **Metadatos:** la última lista del callout, separada del reverso por una línea `>` vacía. Cada viñeta empieza con `**Campo:**`:
  - **Fuente** (obligatoria): enlace al encabezado exacto del apunte, con el texto visible `{alias} · {número de sección}`. En Anki se muestra como texto (alias, número y nombre de la sección), para saber el origen en el teléfono.
  - **Formato** (obligatorio): `básica`, `inversa` o `cloze`.
  - **Imagen frente** (opcional): `![[archivo]]` de `Adjuntos/`, que se muestra en el frente.
  - **Etiquetas** (opcional): etiquetas propias de la tarjeta, separadas por espacios (por ejemplo `origen::sintesis`). Aquí llegan también las que se ponen a mano en Anki (punto 5).
  - **Suspendida** (opcional): `sí`, cuando la tarjeta está suspendida. Se borra la línea para reactivarla (punto 7).
- **ID:** `^fc-{clave}-{NNN}`, en su propia línea, después de una línea en blanco. Los números son correlativos y **nunca se reutilizan**: el siguiente es el mayor de la nota más uno, incluidas las retiradas. El ID no cambia aunque se corrija la tarjeta.

### 2.1 Formatos
- **básica:** pregunta en el título, respuesta en el cuerpo.
- **inversa:** el término o la sigla en el título y la definición en el cuerpo; Anki crea las dos direcciones. Solo para siglas y definiciones.
- **cloze:** el título es el texto completo con los huecos en sintaxis de Anki, `{{c1::texto}}` o `{{c1::texto::pista}}`; el cuerpo, si tiene algo además de los metadatos, es el *extra* que se muestra al responder. Huecos con números distintos (`c1`, `c2`) dan tarjetas distintas; con el mismo número, se ocultan juntos y la tarjeta se revisa una sola vez.
  - **Cloze con tabla:** cuando los huecos van en una tabla (o en viñetas), la tabla va en el cuerpo con los huecos en sus celdas. Los bloques del cuerpo hasta el último que tiene huecos se muestran en el frente, debajo del título, y los que siguen son el *extra*. El título queda como la pregunta o el encabezado de la tabla.
- **Figuras:** tarjeta básica con la imagen recortada del apunte (en *Imagen frente* si la pregunta es sobre la figura, o en el cuerpo si es parte de la respuesta). La oclusión de imágenes queda para más adelante.

## 3. Contenido
- **Solo lo que está en el apunte:** la traducción del artículo y la **[Síntesis propia]**. Las tarjetas que salen de la síntesis llevan `origen::sintesis`. No se agrega conocimiento de fuera del apunte salvo que el usuario lo pida; en ese caso llevan `origen::externo` y la fuente dice de dónde salió. Las que el usuario crea en Anki y se adjuntan a un apunte llevan `origen::anki` (punto 7).
- **Una idea por tarjeta.** Respuesta corta: una cifra, una frase o una lista de hasta tres elementos. Las listas más largas se dividen en varios cloze, salvo las escalas y los procesos por niveles (punto siguiente).
- **Escalas y procesos por niveles** (grados, estadios, etapas en el tiempo, umbrales escalonados): una sola tarjeta **cloze con tabla** (punto 2.1), o con viñetas si son pocos y cortos. El nivel queda visible en la primera columna y lo que corresponde a cada nivel es un hueco. Todos los huecos llevan `c1`, para que en Anki sea una sola tarjeta, salvo que el usuario marque *Un cloze por fila* (punto 4.1): entonces cada fila lleva su propio número (`c1`, `c2`…), da una tarjeta y en cada tarjeta se oculta solo su fila. Las excepciones y la imagen van en el *extra*, después de la tabla. Por ejemplo: la escala de Ropper, los grados de Adams, la densidad del hematoma subdural según su antigüedad o la sensibilidad del TAC según las horas.
- **La pregunta se entiende sola**, sin el apunte a la vista, y tiene una sola respuesta correcta. Si la afirmación es propia del artículo (no un hecho general), la pregunta lo dice: «Según el lado Con…», «En el estudio…».
- Cifras con su unidad y tal como las informa el artículo. Sin preguntas de sí o no.
- **Prioridad: memoria clínica operativa.**
  1. Dosis, umbrales y cifras que cambian una conducta.
  2. Algoritmos, conductas (qué hacer y cuándo) y contraindicaciones.
  3. La conclusión del artículo o de la guía y su fuerza (qué mostró y qué no).
  4. Mecanismos.
  5. Controversias y limitaciones del artículo.
  
  La estadística del estudio (OR, RR o diferencias con su IC, valores p, tamaños de muestra, resultados secundarios) no va en tarjetas, salvo la magnitud del efecto principal cuando decide una conducta, y entonces con las cifras tal como las informa el artículo. Los detalles metodológicos, solo si el usuario los pide.
- Marcas del apunte: `\#` cuando un `#` va pegado a una palabra, igual que en los apuntes.

## 4. Propuesta y aprobación
- **Desde una selección:** proponer de 1 a 3 variantes, en formatos distintos si sirve, con la sección de origen.
- **Al terminar un apunte (solo cuando el usuario lo pide):** leer antes la nota de flashcards si existe, para no repetir las que ya hizo el usuario y complementarlas. Proponer de 10 a 20 tarjetas según la prioridad del punto 3.
- **Formato de la propuesta en el chat** (selección): numeradas, cada una con el formato, el frente, el reverso y la fuente (número de sección).
- **Tanda al terminar un apunte:** va en el archivo de propuestas (punto 4.1); en el chat solo un resumen y el enlace al archivo.
- **Al aprobar:** escribir enseguida las tarjetas aprobadas en la nota (creándola si no existe), con su ID, bajo el H2 que corresponde, y actualizar `fecha_actualizacion` y `n_tarjetas`. El envío a Anki es aparte (punto 6).
- **Al cerrar un apunte nuevo** con el skill `apunte-articulo`, solo recordar que se pueden pedir flashcards; no proponerlas sin que se pida.

### 4.1 Archivo de propuestas
- **Uno por apunte**, en `Adjuntos/Flashcards/Propuestas/`, con el nombre de la nota de flashcards cambiando ` Flashcards` por ` Propuestas` (`{citekey} Propuestas.md`, `Concepto {nombre} Propuestas.md`). `flashcards.py` no lee esta subcarpeta: nada llega a Anki mientras esté aquí.
- **Propiedades:** `tipo: propuesta de flashcards`, `aliases` (`{alias del apunte} – Propuestas de flashcards`), `apunte`, `ronda` (1, 2…) y `fecha_creacion`.
- **Cuerpo:**
  - Al inicio, un callout `[!info] Cómo revisar` con las reglas de la tabla de abajo.
  - Las tarjetas agrupadas en H2 según su estado: *Propuestas* en la primera ronda; *Rehechas* y *Sin respuesta* en las siguientes; *Reserva* para las que pasan del límite de 20.
  - Cada tarjeta, bajo un H3 `{número} · {formato} · {sección}`. El número se mantiene entre rondas. Si se rehízo, una línea con lo que pidió el usuario y lo que cambió.
  - El callout **desplegado** (`[!flashcard]+`), con el mismo contenido y metadatos del punto 2 pero **sin ID**: el ID se asigna al escribirla en la nota.
  - Debajo del callout:
```markdown
- [ ] Aprobar
- [ ] Descartar
- Comentario: 
```
  - En los cloze con huecos de números distintos (`c1`, `c2`…), una casilla más, antes del comentario: `- [ ] Todos los huecos como c1 (un solo repaso)`. En los cloze con tabla o viñetas con todos los huecos `c1`, la casilla contraria: `- [ ] Un cloze por fila (una tarjeta por fila)`. Así el usuario lo pide sin escribirlo como comentario.
- **Cómo se lee:**

| Lo que marca el usuario | Qué se hace |
|---|---|
| *Aprobar*, sin comentario | Se escribe tal cual |
| *Aprobar*, con comentario | Se escribe con el cambio pedido |
| *Descartar* | Se elimina |
| Nada, con comentario | Se rehace y vuelve en la ronda siguiente |
| Nada, sin comentario | Queda pendiente (en *Reserva*, se descarta) |
| *Todos los huecos como c1* | Los huecos pasan a `c1`. Con *Aprobar*, se escribe así; sin marca, se rehace así y vuelve en la ronda siguiente |
| *Un cloze por fila* | Cada fila (o viñeta) lleva su propio número (`c1`, `c2`…). Con *Aprobar*, se escribe así; sin marca, se rehace así y vuelve en la ronda siguiente |

  Si el usuario editó el texto de una tarjeta en el archivo, vale su versión.
- **Al recibir «Revisé las propuestas»** (sobre el **mismo archivo**, que se actualiza en cada ronda):
  1. Escribir las aprobadas en la nota de flashcards, con su ID (punto 4, *Al aprobar*).
  2. Quitar del archivo las aprobadas y las descartadas.
  3. Rehacer las que tienen comentario sin marca y subir `ronda` en uno.
  4. Resumir en el chat qué se escribió, qué se descartó y qué queda.
  5. Si no queda nada pendiente, mandar el archivo a la papelera con el CLI de Obsidian (`delete`, no permanente).
- **Figuras recortadas para una tarjeta** (un panel de una figura del apunte, sin la leyenda): van en `Adjuntos/Figuras de artículos/` como `{citekey} Fig {N}{panel o descripción}.webp` (por ejemplo `Fig 3A`). Se recortan del PDF del apunte con `recortar.py`, con la caja del panel (`pdf_info.py`) y el mismo formato que la figura completa, y se revisan como imagen. Si la tarjeta se descarta, el recorte va a la papelera para que no quede como imagen huérfana.

## 5. Mazos y etiquetas
Los calcula el script; no se escriben a mano en cada tarjeta.
- **Mazo:** `<raíz>::{mazo}`, uno por curso o área. `mazo` es la primera carpeta de la nota, sin la numeración inicial (`Cardiología/…` → `Cardiología`; `0. Clases primer año/…` → `Clases primer año`). Si el apunte está en la raíz del vault, no lleva mazo propio.
- **Etiquetas** (en minúsculas, sin tildes, con guiones en vez de espacios y signos):
  - `carpeta::…`: la ruta de carpetas desde la del mazo hasta la del apunte. Por ejemplo `carpeta::neuroanestesia::1-temas-primer-mes::1era-semana-fisiologia-y-farmacologia::1-fisiologia`. Sirve para estudiar por semana o por mes. Los conceptos la heredan de su `apunte_origen`.
  - `especialidad::…`: una por cada valor de la propiedad `especialidad` del apunte (o del `apunte_origen`).
  - `tema::…`: una por cada valor de `tags` del apunte (en conceptos, de la nota del concepto).
  - `articulo::{citekey}` en los apuntes; `concepto::{nombre}` en los conceptos; `nota::{clave}` en las demás.
  - Las de la viñeta *Etiquetas* de la tarjeta.
- Para estudiar algo concreto se crea en Anki un **mazo filtrado** con una búsqueda, por ejemplo `tag:carpeta::neuroanestesia::1-temas-primer-mes::1era-semana*` o `tag:tema::autorregulacion-cerebral`. No altera la programación normal.
- `estado::retirada`: la pone el script en las tarjetas retiradas (punto 7); si la tarjeta vuelve, la quita y la reactiva. No se escribe a mano.
- **Etiquetas puestas a mano en Anki:** las que se agregan allí pasan a la viñeta *Etiquetas* de la tarjeta, y las propias que se quitan allí se quitan de la nota (punto 6). Dos excepciones: las que pone Anki (`leech`, `marked`) se quedan en Anki y no pasan; y una de las familias anteriores (`carpeta`, `especialidad`, `tema`, `articulo`, `concepto`, `nota`, `origen`, `estado`) agregada a mano no se trae y el envío la quita.

## 6. Sincronización con Anki
- Con `flashcards.py` ([[00 Sistema/Scripts/Scripts|Scripts]]), mediante AnkiConnect. **Anki tiene que estar abierto en el Mac.** No hay nada en segundo plano: la sincronización ocurre al enviar.
- **Cuándo:** por lote, al cerrar una ronda del archivo de propuestas o cuando el usuario lo pide. Las tarjetas aprobadas desde una selección se acumulan hasta entonces. `enviar --simular` muestra antes lo que haría: sincroniza con AnkiWeb para leer, pero no escribe en el vault ni en Anki.
- **El ciclo** (`enviar`): AnkiWeb → traer de Anki → revisar (punto 8) y enviar → AnkiWeb. Termina con las banderas rojas y la lista *Para revisar*. Con errores de revisión no trae ni envía. `--sin-traer` solo envía.
- **Qué lado gana:** cada tarjeta se compara con su último acuerdo entre la nota y Anki.

| Qué cambió | Qué pasa |
|---|---|
| Solo la nota | Se envía a Anki |
| Solo Anki, y se puede pasar a la nota sin perder nada (prueba de ida y vuelta) | Se aplica en la nota, sin preguntar |
| Los dos | *Conflicto*: no se aplica. Mostrar las dos versiones y preguntar; `traer --forzar ID` deja la de Anki y `enviar --forzar ID`, la de la nota |
| Solo Anki, pero no convertible | No se aplica y se informa el motivo (por ejemplo, una imagen que solo coincide con otra del vault por mayúsculas). Se corrige en la nota o en Anki |

- **Qué llega desde Anki:** el texto del frente, del reverso y la imagen del frente; las imágenes pegadas (a `Adjuntos/Imágenes de flashcards/`); las etiquetas puestas o quitadas a mano (punto 5); la suspensión y las tarjetas borradas o creadas (punto 7). **No llegan:** *Fuente* ni *Enlace* (los calcula el vault), los cambios en tarjetas retiradas ni las notas de otros tipos puestas en los mazos de `<raíz>`. La programación de los repasos tampoco.
- **El envío** crea las tarjetas nuevas, actualiza las que cambiaron en la nota y suspende las retiradas; no pisa lo cambiado en Anki ni vuelve a crear lo borrado allí. La programación y el historial de repasos de cada tarjeta se conservan.
- Si lo traído deja inválida una tarjeta, no se aplica nada en su nota.
- **Revisar lo que llegó de Anki**, después de cada ciclo:
  1. En las tarjetas que el ciclo lista como texto traído, corregir en la nota **solo ortografía, tildes y signos**. Nunca cifras, dosis, términos ni contenido: lo dudoso se pregunta.
  2. Reponer el formato que la conversión puede perder en el bloque reescrito: sangrías de listas anidadas, `\#` y enlaces `[[nota|texto]]` (quedan como texto).
  3. Mirar las imágenes pegadas (se enlazan antes de que alguien las haya visto).
  4. Listar cada corrección (antes → después) y volver a ejecutar `enviar` para que lleguen a Anki.
- Cada tarjeta lleva en Anki los campos *Fuente* (texto) y *Enlace* (`obsidian://`, que abre el apunte en el Mac; en el teléfono no funciona) y su ID. Las imágenes se suben a Anki con el mismo nombre que tienen en el vault, **en minúsculas**: Anki 25.09 guarda así los archivos nuevos y en Android, que distingue mayúsculas, la imagen no cargaría con otro nombre.

## 7. Ciclo de vida
- **Error encontrado en el teléfono:** corregirlo allí mismo (llega a la nota en el siguiente envío) o marcar la tarjeta con la **bandera roja** de Anki. En el Mac, «Revisa las flashcards con bandera»: el script las lista con su ID, se corrigen en la nota, se envían y se les quita la bandera.
- **Corrección de un apunte:** buscar en su nota de flashcards las tarjetas cuya fuente apunta a las secciones corregidas y proponer los cambios.
- **Retirar una tarjeta:** moverla, con su ID, a `## Retiradas`. En Anki se suspende y no se borra, para no perder su historial.
- **Suspender o reactivar:** en Anki o con `Suspendida: sí` en la nota; el siguiente envío lo refleja en el otro lado. En las tarjetas que dan varias en Anki (inversa, cloze), se suspenden o reactivan todas: si son solo algunas, se informa y la nota no cambia.
- **Borrada en Anki:** pasa a `## Retiradas` y conserva su ID. Si además había cambiado en la nota, es un conflicto: `traer --aceptar-borrados ID` la retira y `enviar --forzar ID` la crea de nuevo. Para recuperar una retirada por esta vía, devolverla a su sección: el siguiente envío la crea otra vez, sin su historial.
- **Freno de borrados** (muchos de una vez suelen ser un error): no se retira ninguna si son más de 5 a la vez, ni si en una nota se borran dos o más que pasan del 20 % de sus tarjetas, o su única tarjeta. Una sola borrada en una nota con varias sí se retira. Si salta, preguntar: `traer --aceptar-borrados ID …` las retira y `enviar --forzar ID …` las vuelve a crear.
- **Creada en Anki** (con un tipo «<raíz> · …» y el campo ID vacío): buscar el apunte y el encabezado donde está lo que pregunta y pasarla con `adjuntar` (primero con `--simular`), sin preguntar. Queda en la nota de flashcards del apunte, con su *Fuente*, un ID nuevo y `origen::anki`, y en Anki pasa a su mazo. Si el apunte no tiene nota de flashcards, crearla con la plantilla (sin la tarjeta de ejemplo) y repetir. Después se revisa su ortografía (punto 6) y se informa a qué apunte y encabezado fue. Si ningún apunte cubre lo que pregunta, se queda en Anki y se informa.
- **Cambiar el formato** de una tarjeta ya enviada (por ejemplo, de básica a cloze): retirarla y escribir una nueva con el ID siguiente. Cada formato es un tipo de nota distinto en Anki y el script no los convierte.
- **Encabezado renombrado en el apunte:** Obsidian no actualiza los enlaces a encabezados; la revisión del punto 8 detecta las fuentes rotas y se corrigen.
- **Apunte movido o renombrado:** con el CLI de Obsidian, que actualiza los enlaces de la nota de flashcards.

## 8. Revisión
`flashcards.py revisar` comprueba, antes de cada envío:
- Propiedades: `tipo: flashcards`, `apunte` que existe, `clave`, `mazo`, y `apunte_origen` que existe en los conceptos.
- Cada tarjeta: callout plegado `[!flashcard]-`, ID con el formato `fc-{clave}-NNN` y sin repetir, *Fuente* que lleva a un encabezado que existe en el apunte, *Formato* válido, *Suspendida* solo con `sí`, cloze con al menos un hueco (en el título o en el cuerpo) y sin huecos en las básicas ni en las inversas, imágenes que existen.
- Que no haya notas de flashcards cuyo apunte no exista.
- Avisa, sin fallar, si `n_tarjetas` no coincide con las tarjetas activas.
- No revisa `Adjuntos/Flashcards/Propuestas/` (punto 4.1).

**En la verificación final de los apuntes:** `verificar.sh` revisa todas las notas de flashcards en cada corrida (`flashcards.py revisar --json`) y, en cada apunte verificado, informa cuántas tarjetas tiene. Un error en cualquier nota hace fallar la verificación. Así, si al corregir un apunte se renombra un encabezado y una tarjeta queda sin fuente, se detecta en ese momento.

**Base [[00 Sistema/Bases/Flashcards.base|Flashcards.base]]:**
- *Notas de flashcards:* agrupadas por mazo, con su apunte, `n_tarjetas` y fechas.
- *Artículos y sus flashcards:* los artículos agrupados según tengan o no su propia nota de flashcards (la nota de un concepto con `apunte_origen` en ese artículo no cuenta).

**Git:** no hacer commit salvo que el usuario lo pida. El mensaje no necesita aprobación previa y termina con las líneas de la sección *Git* de `CLAUDE.md` (solo `Co-Authored-By`; en Claude Code la imprime `uso_tokens.py --commit`).

## Historial de versiones
- **Versión publicada** (2026-12-21): primera versión de vault-apuntes, derivada de un vault personal de residencia; el historial previo no se incluye.
