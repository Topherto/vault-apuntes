---
tipo: sistema
estado: vigente
---
# Procedimiento: apunte de artículo

> [!note] Uso
> Pasos para hacer, completo y sin pausa, el apunte de un artículo en PDF, con la plantilla que corresponde al documento (punto 1). La forma común está en [[00 Sistema/Procedimientos/Normas comunes de apuntes|Normas comunes de apuntes]]; las listas de valores, en el [[00 Sistema/Vocabularios/Vocabulario de propiedades|vocabulario]]; la preparación del PDF, en el [[00 Sistema/Procedimientos/Procedimiento normalizar PDF|Procedimiento normalizar PDF]]. Versión 36, 2026-12-20; los cambios de cada versión, al final.

## 0. Cómo pedirlo

### 0.1 Antes de pedirlo
- **PDF:** guardarlo en la carpeta donde debe quedar el apunte (la nota se crea junto al PDF), con su nombre normalizado `Año_Revista_Autor_Título.pdf`. Si aún no lo tiene, se normaliza antes y en otra sesión, con el [[00 Sistema/Procedimientos/Procedimiento normalizar PDF|Procedimiento normalizar PDF]]: el apunte no renombra ni repara el PDF. Si no se tiene el PDF, se trae con el skill `agregar-articulo`.
- **Si es de un curso:** indicar el número de orden en el pedido (`orden=<n>`; el nombre del PDF no lleva número) y, si el PDF no está en la carpeta del curso, también el curso (`curso="…"`). Si faltan, el curso se copia de otro apunte de la misma carpeta y el orden queda vacío (punto 9); el mensaje final lo dice.
- **Obsidian abierto:** el CLI lo necesita para las comprobaciones, los tipos de propiedad y las Bases.
- Un chat nuevo no recuerda conversaciones anteriores: las reglas están en esta nota, en las plantillas y en el vocabulario. Un apunte por sesión.

### 0.2 Mensaje para copiar
**Forma corta (skill del proyecto):** adjuntar el PDF en el chat (o dar su ruta) y escribir `/apunte-articulo`, o pedir «haz el apunte». Si es de un curso, agregar `orden=<n>`; para revisar el plan antes de que se escriba, «con pausa». El skill (`.claude/skills/apunte-articulo/SKILL.md`) sigue este procedimiento y hace el apunte completo en el mismo turno; las decisiones que tomó van en el mensaje final, para corregirlas sobre el resultado.

**Forma larga** (si el skill no está disponible): adjuntar el PDF en Claudian y pegar este mensaje, completando lo que está entre `< >` o borrando esa línea:

```
Haz el apunte del PDF adjunto siguiendo [[00 Sistema/Procedimientos/Procedimiento apunte de artículo]].
orden_curso: <número, si es de un curso>
```

### 0.3 Casos especiales
- **PDF escaneado** (sin texto seleccionable): se lee desde la imagen y se dice en la viñeta *Origen* de la ficha (en la revisión clínica, en el callout de convenciones).
- **PDF con anotaciones a mano en una capa aparte** (imagen transparente de página completa sobre el texto vectorial; típico de un PDF anotado y exportado desde una tablet): **no es escaneado**. Se lee el texto como en cualquier PDF y las imágenes de tablas y figuras se recortan sin la capa (punto 4.2). El PDF no se modifica: las anotaciones son notas de estudio del usuario.
- **No es un estudio** (revisión narrativa, editorial, debate, carta, guía, revisión clínica): se usa la plantilla que le corresponde (punto 1), sin preguntar; el mensaje final dice cuál y por qué.
- **Varios PDF:** un apunte por sesión; si se piden varios en un mismo mensaje, un subagente por apunte. Se comparan después en la vista Matriz y en las notas de concepto que comparten.
- **Artículo de curso sin número de orden:** `orden_curso` queda vacío y el mensaje final lo pide. No se pregunta antes de escribir.
- **«Con pausa» en el pedido:** después de leer el PDF (punto 2) se presenta el plan (plantilla, secciones, tablas y figuras que se recortan y cuáles se transcriben, comparaciones o diagramas propios) y se espera la respuesta antes de escribir.

### 0.4 Qué revisar al terminar
1. Las tablas con dosis: desplegar *Transcripción de la tabla* y compararla con la imagen que está justo encima.
2. El resultado primario y la *Aplicabilidad clínica*: abrir el PDF desde el enlace ↗ de la tabla o figura que los sostiene.
3. La fila nueva en `00 Sistema/Bases/Apuntes.base` → vista Matriz.
4. Si se pidieron notas de concepto (punto 10), una compartida (por ejemplo [[Conceptos/Mortalidad]]): que aparezca el artículo.
5. En la plantilla por secciones, el resumen y los puntos clave: abrir dos o tres enlaces de página y comprobar que dicen lo mismo que el PDF.
6. `fecha_ultima_revision` queda vacía: la pone solo el usuario cuando estudia el apunte, y no se borra al corregirlo.

### 0.5 Después del apunte
- **Profundizaciones:** el mensaje final propone dos o tres, propias del artículo (por ejemplo, los subgrupos de una figura, los supuestos del margen de no inferioridad o una tabla que no se transcribió). Se piden en un mensaje aparte y se agregan al apunte con ediciones puntuales:

```
Agrega al apunte la profundización 2.
```

- **Notas de concepto aparte**, desde la lista de conceptos sin explicar del mensaje final:

```
Haz nota de concepto de X y de Y.
```

- **Ajustes de formato:** pedirlos indicando si se aplican también a la plantilla, a este procedimiento y a los apuntes ya hechos.
- **Flashcards**, después de leer el apunte (reglas en [[00 Sistema/Procedimientos/Procedimiento flashcards|Procedimiento flashcards]]):

```
Propón flashcards de este apunte.
```

## 1. Nota de destino y plantilla
- En la misma carpeta del PDF, con el nombre `Título abreviado del artículo (Primer autor Año).md`. El título abreviado va en inglés, como el original.
- El año es el de publicación del artículo. El del nombre del PDF es el del ejemplar (PubMed `pubdate`) y puede diferir en un año; la nota no se renombra cuando se renombra el PDF, ni al revés.
- Crear la nota con el nombre definitivo y después insertar la plantilla (Cmd+P → "Plantillas: Insertar plantilla" → la que corresponda).
- **Plantilla según el documento.** La elige el modelo al leer el PDF, sin preguntar, y el mensaje final dice cuál usó:

| Documento | Plantilla | Reglas (`reglas.py`) |
|---|---|---|
| Estudio original (ensayo clínico, cohortes, casos y controles, antes-después, transversal, serie de casos), revisión sistemática o metaanálisis | Plantilla artículo (v14) | `articulo` |
| Revisión narrativa, editorial, debate Pro-Con, carta o guía | Plantilla artículo por secciones (v15) | `secciones`, con el Anexo A |
| Revisión clínica, seminario de rotación, protocolo | Plantilla revisión clínica | `revision`, con el Anexo B |

- **Un solo modo de reglas:** el tipo de documento se decide antes de leerlas, con la primera página del PDF y el `tipo_openalex` de su ficha de PDF, y se carga solo el modo que corresponde: cada uno trae el procedimiento, la plantilla, el vocabulario y los scripts que usa.

## 2. Lectura del PDF
- Extraer el texto una sola vez (`pdftotext -layout` a `/tmp/apunte-<citekey>/`) y leerlo de ahí por secciones (`grep`, `sed -n`), entero: también los métodos, las tablas y las limitaciones. Renderizar páginas (`pdftoppm`) solo para las tablas y figuras o si el PDF es escaneado.
- **Verificar cada tabla y figura que se use contra la imagen renderizada**, no solo contra el texto extraído. La extracción convierte "µg" en "mg" o en símbolos ilegibles, desordena columnas y falla con tablas rotadas. Un error de unidades en una dosis es el fallo más grave posible.
- Si el PDF no tiene texto seleccionable (escaneado), leerlo desde la imagen.
- `pdf_info.py info` dice si el PDF es escaneado (imagen opaca de página completa) o tiene una capa de anotaciones a mano (imagen transparente de página completa) y dónde están las leyendas de tablas y figuras, incluidas las rotadas ([[00 Sistema/Scripts/Scripts|Scripts]]).
- **Fuente única:** el contenido sale solo del PDF; no se agrega conocimiento externo al cuerpo del apunte. No se buscan el material suplementario (punto 8) ni los textos de los estudios que el artículo cita (punto 7). **Sin red:** los metadatos que el PDF no trae salen de su ficha de PDF (punto 9); no se consultan PubMed, Crossref ni OpenAlex.
- Las citas en el lector (PDF++) no se revisan durante el apunte: son parte de la preparación del PDF ([[00 Sistema/Procedimientos/Procedimiento normalizar PDF|Procedimiento normalizar PDF]]).

## 3. Estructura del cuerpo (Plantilla artículo v14)
- **Secciones fijas:** `## 1. Pregunta y resultado principal`, `## 2. Contexto y métodos`, `## 3. Resultados`, `## 4. Análisis crítico` y `## 5. Aplicabilidad clínica (bottom line)`, con ese título, en ese orden y con una línea horizontal (`---`) entre ellas; `verificar.sh` las comprueba. Los subtemas de las secciones 2 y 3 se pueden dividir o agregar si el artículo lo pide (2.5, 3.4…), numerados igual que su sección y sin título en inglés; `3.3 Subgrupos y análisis de sensibilidad` va solo si el artículo los informa. `3.1`, `4.1`, `4.2` y `4.3` van siempre.
- **Ficha bibliográfica:** la referencia en una línea (primer y segundo autor, et al.; el grupo, si lo hay), el diseño y el ámbito, el registro y el financiamiento, el PDF y el origen. La lista completa de autores, las fechas y la revista están en las propiedades.
- **1. Pregunta y resultado principal:** el callout PICO, con el resultado primario como lo informa el artículo y la conclusión de los autores, y 3 puntos clave, cada uno con su cifra y un enlace al subtema donde se desarrolla.
- **2. Contexto y métodos:** lo necesario para juzgar la validez y la aplicabilidad: por qué se hizo (1 a 3 viñetas), los criterios de inclusión y exclusión esenciales, el protocolo de cada rama con dosis y unidades, los desenlaces con su definición y momento, el cálculo del tamaño muestral y el análisis.
- **Breve:** cada subtema de métodos en 1 a 3 viñetas; el apunte no repite lo que muestran las tablas y figuras recortadas.
- **3. Resultados:** flujo de participantes, desenlace primario, desenlaces secundarios y seguridad, cada uno con su estimador, IC 95 % y P como los informa el artículo; no se calcula lo que no informa (un cálculo propio va como **[Síntesis propia]**). Los subgrupos dicen si eran preespecificados y si la interacción fue significativa.
- **4. Análisis crítico:** es **[Síntesis propia]**, salvo las limitaciones que declaran los autores. El riesgo de sesgo se juzga por dominios con la herramienta del diseño (RoB 2 en ensayos aleatorizados, ROBINS-I en estudios observacionales y antes-después, dominios críticos de AMSTAR 2 en revisiones sistemáticas): las filas de la tabla son los dominios de esa herramienta y cada juicio dice dónde lo informa el artículo (enlace al subtema). Fortalezas, limitaciones, financiamiento y conflictos de interés, en una viñeta cada uno. Las inconsistencias van en 4.3 (punto 6).
- **5. Aplicabilidad clínica:** **[Síntesis propia]**. Si cambia la práctica, en quién aplica y en quién no, y la conducta concreta para el pabellón, cada afirmación con su cifra y el subtema de donde sale.
- **Revisión sistemática o metaanálisis:** el PICO describe los estudios incluidos y el resultado primario es el estimador combinado con su heterogeneidad (I²); 2.2 resume la búsqueda, la selección y los estudios incluidos; 4.1 usa los dominios críticos de AMSTAR 2 y comenta el riesgo de sesgo que los autores asignaron a los estudios.
- **No van** (están en el PDF, a un clic desde la ficha): afiliaciones, agradecimientos y contribuciones, abreviaturas, fechas editoriales, la lista de referencias y las citas [n], la transcripción de las tablas que no son de uso clínico (punto 4) ni secciones de relleno. De la discusión entra lo que sirve al análisis crítico: cómo explican los autores sus resultados y las limitaciones que declaran.
- **Completo en lo que importa:** no se omiten las cifras de los desenlaces informados, los IC, las dosis, los criterios esenciales, las definiciones de los desenlaces ni las limitaciones.
- Los enlaces internos usan el encabezado completo, con su número: `[[#3.1 Desenlace primario|3.1]]`.

## 4. Tablas y figuras
- **Cuáles se recortan:** como máximo 3, las que sostienen el apunte (desenlace primario, seguridad, características basales si sirven para juzgar la aplicabilidad, diagrama de flujo si las pérdidas importan) y toda tabla o figura de uso clínico. Las demás se mencionan con un enlace a su página del PDF (`[[ruta del PDF#page=P|Tabla 4, p. P]]`).
- **Cuáles se transcriben:** solo las de **uso clínico**: dosis, umbrales, criterios, algoritmos y escalas. Las demás quedan como imagen con su lectura clínica.
- **Numeración:** la del original, tal cual, para que el apunte se parezca lo más posible al documento: `Tabla 1`, o `Tabla 5.1` en un capítulo de libro que numera por capítulo. Si el original no numera una tabla o figura, va **sin número**: `Figura. Título traducido`.
- **Ubicación:** encabezado propio `#### Tabla N. Título traducido` o `#### Figura N. Título traducido` bajo el subtema del apunte donde se usa: las características basales en 2.2 o 3.1, el diagrama de flujo y el desenlace primario en 3.1, la seguridad en 3.2. Si varias quedan bajo el mismo subtema, van en el orden del artículo. Sin enlaces dentro de los encabezados.
- Cada mención de una tabla o figura en el cuerpo es un enlace a su encabezado: `[[#Tabla N. Título|Tabla N]]`.

### 4.1 Bloque de cada tabla y figura
Bajo el encabezado, en este orden (ejemplo en la plantilla):
1. **La imagen:** `![[{citekey} Tab N.webp]]` o `![[{citekey} Fig N.webp]]`.
2. **El enlace a su página:** `↗ [[ruta del PDF#page=P|Ver en el PDF, p. P]]`. P es la página del archivo PDF (1, 2, 3…), no la de la revista.
3. **La lectura clínica:** `**Lectura clínica:**` y 1 a 3 viñetas con las filas, columnas o curvas que deciden, con sus cifras verificadas contra la imagen.
4. **Solo si es de uso clínico**, un callout plegado con lo transcrito: en una tabla, `> [!abstract]- Transcripción de la tabla (traducida y verificada)` (punto 4.3), con el pie traducido al final; en una figura (un algoritmo, por ejemplo), `> [!abstract]- Contenido de la figura (descrito desde la imagen)`.

La leyenda de una figura queda en la imagen recortada (el recorte la incluye, punto 4.2): no se transcribe.

### 4.2 Imágenes
- **Carpetas:** tablas en `Adjuntos/Tablas de artículos/` y figuras en `Adjuntos/Figuras de artículos/`. No se usan subcarpetas: el `citekey` al inicio del nombre evita repetidos y agrupa los archivos de cada artículo.
- **Nombre:** `{citekey} Tab N.webp` o `{citekey} Fig N.webp`, con N igual al número del original (`Tab 5.1.webp`). Sin número en el original: `{citekey} Fig.webp` (o `Tab.webp`); si hay más de una sin número, un ordinal pegado y en minúscula según el orden de aparición (`fig1.webp`, `fig2.webp`; `tab1.webp`), solo en el nombre del archivo: el encabezado sigue sin número. La forma distinta evita choques con las numeradas y muestra de dónde sale el número: `Fig 1` es el número del artículo; `fig1`, el orden propio. Si una tabla o figura ocupa varias páginas, una imagen por página (`Tab N-1.webp`, `Tab N-2.webp`), incrustadas seguidas antes del enlace. Los paneles de una misma figura (A, B…) van en una sola imagen.
- **Recorte:** desde la página renderizada, no extrayendo la imagen incrustada (si viene en CMYK, los colores pueden salir invertidos). Incluye el título, el cuerpo y el pie o la leyenda impresos. Las tablas impresas rotadas se enderezan.
- **Formato:** según el contenido, con la regla de las [[00 Sistema/Procedimientos/Normas comunes de apuntes|normas comunes]] (punto 3).
- **Anotaciones a mano:** si `pdf_info.py info` informa una capa de anotaciones, el recorte se hace con `recortar.py --sin-anotaciones`. La capa se oculta solo en memoria: la imagen muestra el artículo limpio y el PDF no cambia.
- **Herramientas:** `pdf_info.py lineas` o `cuadricula` para fijar la caja y `recortar.py` para guardar la imagen con el formato que corresponde ([[00 Sistema/Scripts/Scripts|Scripts]]).
- **Revisión:** cada recorte se mira una vez (normas comunes, punto 3). `recortar.py` se detiene si la caja no incluye completo el título o la leyenda que empieza con «Table N» o «Fig. N» en esa página, e indica la caja que lo incluiría; `--sin-rotulo` solo cuando el título o la leyenda está en otra página.
- **Tablas anchas:** no se divide la imagen. A unos 640 px de ancho la letra puede quedar chica; se lee abriendo la imagen en una pestaña nueva (clic derecho → *Abrir en pestaña nueva*).

### 4.3 Transcripción
- Solo de las tablas y figuras de uso clínico (punto 4). Completa, con valores, unidades, IC y valores de P cuando existan. Si el artículo no trae estadística, indicarlo en lugar de dejar columnas vacías.
- Si una tabla es muy ancha, dividirla en partes (A, B…) repitiendo la columna de identificación, sin omitir columnas, y explicarlo en una línea al comienzo del callout. Los valores literales o la negrita del original también se avisan ahí.
- Se verifica contra la imagen renderizada (punto 2), igual que antes: que quede plegada no la exime de estar completa y correcta.

### 4.4 Comparaciones propias
Tabla armada en el apunte para cruzar, aspecto por aspecto, **dos o más alternativas comparables** (protocolos, técnicas, grupos, períodos) que el artículo describe por separado y no compara en una tabla suya. Se decide al planificar y el mensaje final lo dice.
- **Encabezado:** `Comparación: A frente a B`, un nivel por debajo del subtema donde termina la última descripción; sin número ni la palabra «Tabla».
- **Primera línea:** `**[Síntesis propia]** Tabla armada con lo que el artículo describe en [[#…|3.3]] y [[#…|3.4]]; no es una tabla del artículo.`
- **Contenido:** solo datos del PDF, una fila por aspecto y una columna por alternativa; lo que el artículo no menciona, **No descrito**; dosis y unidades copiadas del cuerpo ya verificado; sin citas [n] en las celdas (un dato de otra sección, con enlace interno a ella). A la vista, sin imagen ni callout plegado.

### 4.5 Esquemas y diagramas de flujo propios (Mermaid)
Para los algoritmos, árboles de decisión, cascadas o clasificaciones que el artículo describe en prosa o en listas, con la regla de las [[00 Sistema/Procedimientos/Normas comunes de apuntes|normas comunes]] (punto 4): cada cifra y cada tiempo de un nodo, del artículo o de la fuente que se cita junto al diagrama.

## 5. Marcas de contenido
- **[Síntesis propia]** en negrita al inicio de todo bloque que no sea traducción del artículo: cálculos, comparaciones propias (punto 4.4), comentarios y las secciones 4 y 5 de la v14.
- Erratas aparentes: transcribir tal cual y marcar como *literal*.
- **`\#`** para un `#` pegado a una palabra (normas comunes, punto 1).
- Material mencionado pero no incluido en el PDF: describirlo solo por su título e indicar que no está en el PDF.
- Lo obtenido fuera del PDF (`pmid` y `revista`, de la ficha de PDF) se declara en la viñeta *Origen* de la ficha. En la plantilla por secciones, igual; en la revisión clínica, ver el Anexo B (B.3).

## 6. Inconsistencias (subtema 4.3)
- Lista numerada de datos que no coinciden dentro del artículo (texto, abstract, tablas, casos). En cada ítem, qué dice cada fuente y dónde. No corregir. Si no hay, se escribe «No se encontraron».
- Recalcular porcentajes y totales cuando sea posible; el cálculo va como **[Síntesis propia]**.

## 7. Cifras de otros estudios y comprobación de cifras
- **Sin citas [n] ni lista de referencias** en la v14: la bibliografía está en el PDF. `n_referencias` se llena igual (punto 9).
- **Cifras de otros estudios** que cita el artículo (en la introducción o la discusión): van solo si sirven al análisis, atribuidas al artículo («según la discusión del artículo, …»), sin buscar el estudio original ni su abstract.
- **Comprobación de cifras (al terminar):** `python3 -I "00 Sistema/Scripts/referencias.py" --cifras "ruta/del/apunte.md"` busca cada cifra del apunte en el PDF de la propiedad `pdf` y lista las líneas con cifras que no aparecen. Cada hallazgo se revisa en el PDF: un cálculo propio se rotula **[Síntesis propia]**, una cifra mal copiada se corrige y una que no está en el PDF se quita. Los DOI y los rangos de páginas escritos de otra forma salen como falsos positivos. Comprueba que la cifra exista en el PDF, no que diga lo que el apunte afirma.
- La plantilla por secciones tampoco lleva citas ni referencias: los estudios van por su nombre y cada sección enlaza a su página del PDF (A.1). Las de la revisión clínica siguen el Anexo B (B.4).

## 8. Material suplementario
- No se busca fuera del PDF. Si el artículo remite a material suplementario, la ficha lo dice: «Material suplementario: el artículo remite a … (no se consultó)». Si el usuario lo pide después, se busca como profundización y se marca como contenido externo al PDF.

## 9. Propiedades (YAML)
- **Fuentes:**
  - PDF: título, autores, revista abreviada, año, volumen, páginas, fechas, sección, DOI, diseño y datos PICO.
  - Ficha de PDF (`Adjuntos/Fichas de PDF/`, la que enlaza el PDF; **sin red**, decisión del usuario del 2026-11-28): `pmid`, `revista` (nombre completo) y el `doi` si el PDF no lo trae. `revista_abrev` es la abreviatura que imprime el PDF. `tipo_publicacion`, `mesh` e `issn` quedan vacíos salvo que el PDF los traiga. Una diferencia entre la ficha y el PDF se informa en el mensaje final.
  - `n_citas` y `percentil_citas` (OpenAlex): solo si el usuario los pide, con `n_citas_fuente: OpenAlex` y `n_citas_fecha`.
- **Formatos:**
  - `autores`: lista con "Apellido, Nombre" (igual en `autor_correspondencia`).
  - `citekey`: `[año][revista_abrev sin espacios ni puntos][apellido del primer autor][3 primeras palabras con significado del título]`, todo en minúscula y sin separadores. Ejemplo: `2009nengljmedhaynessurgicalsafetychecklist`.
  - `aliases`: "Primer autor Año" y el nombre del ensayo, si tiene.
  - `volumen`, `numero` y `pmid` entre comillas (texto).
  - `fecha_publicacion` y `fecha_publicacion_online`: solo con el día exacto que da el artículo o la revista (AAAA-MM-DD). Si solo se conoce el mes ("March 2026"), quedan vacías: no se completa con el día 1.
  - `especialidad` y `tipo_estudio`: solo valores del vocabulario.
  - `curso` y `orden_curso`: solo en artículos de un curso, sin preguntar. `curso`, del pedido o de otro apunte de la misma carpeta (el nombre oficial, no el de la carpeta); `orden_curso`, solo del pedido (`orden=<n>`): si falta, vacío y el mensaje final lo pide.
  - `version_plantilla`: viene en la plantilla y no se cambia (14 en la Plantilla artículo, 15 en la Plantilla artículo por secciones, 16 en la Plantilla revisión clínica); `verificar.sh` la usa para elegir qué revisar (punto 11).
  - `n_referencias`: número de referencias de la bibliografía del PDF, también en la v14 y la v15, que no las transcriben (`refs_openalex` de la ficha, como control).
  - `n_pacientes`: total aleatorizado o incluido; `n_intervencion` y `n_comparador`: N por grupo que entró en el cálculo final del desenlace primario (sus denominadores). En un antes-después, intervención = período posterior y comparador = período basal.
  - `n_estudios_incluidos`: los que **declara** una revisión o un metaanálisis (si el artículo da cifras distintas, la de métodos o resultados, y la diferencia a inconsistencias, punto 6). En los estudios originales queda vacía; en las revisiones, los N de pacientes quedan vacíos salvo un N combinado.
  - `resultado_primario` y `desenlaces_secundarios`: formato del vocabulario (`Intervención X vs comparador Y (medida de efecto del artículo)`), con la medida de efecto que usa el artículo (OR, RR, HR, DA, HL…, con IC, P y NNT si los da). No se calcula nada que no informe.
  - Eventos adversos: dentro de `desenlaces_secundarios`, con " (evento adverso)" después del nombre.
  - `conclusion`: la del abstract, traducida. `descripcion`: síntesis propia en una frase, con cifras del abstract. **Sin abstract** (editoriales, cartas): `conclusion` traduce las frases generales del apartado de conclusiones del cuerpo (o de su párrafo final), y `descripcion` toma las cifras del cuerpo.
- Las propiedades que no apliquen se dejan vacías; no se borran.
- Las propiedades propias de las revisiones narrativas, los debates y las editoriales (`cssclasses`) están en el Anexo A (A.4), y las de las revisiones clínicas (`cssclasses`, `rotacion`, `perlas_clinicas`…), en el Anexo B (B.6).

## 10. Notas de concepto
- **Solo si el usuario las pide** (decisión del usuario del 2026-11-28). Sin pedido, `intervencion`, `desenlace_primario` y `desenlaces_secundarios` van como texto, no se crean notas en `Conceptos/` ni se corre `enlazar_conceptos.py`, y el mensaje final lista los conceptos que el artículo usa sin explicar. Cuando se piden, valen las reglas de 10.1 (no las muestra `reglas.py`: leerlas en esta nota, con *`tipo_concepto`* del vocabulario y `enlazar_conceptos.py` de Scripts).

### 10.1 Cuando se piden
- `intervencion`, `desenlace_primario` y cada elemento de `desenlaces_secundarios` son un enlace completo: `[[Conceptos/Nota|texto del artículo]]`. Un enlace seguido de texto no se reconoce.
- Antes de crear un concepto, revisar si ya existe en `Conceptos/` (también por sus alias) y reutilizarlo. Preferir un nombre general que agrupe términos equivalentes (por ejemplo, "Retorno no planificado al quirófano" → Reintervención no planificada).
- Conceptos nuevos: crear la nota en `Conceptos/` con el nombre definitivo, insertar la "Plantilla concepto", llenar `tipo_concepto` y `aliases`, y elegir la vista de Bases según el tipo (`#Desenlace`, `#Intervención` o `#General`). Si el concepto es un valor de `tipo_estudio`, llenar `valor_tipo_estudio` con ese valor exacto. Al crearlo durante un apunte se deja como nota mínima (Definición pendiente y la tabla de artículos), siguiendo los comentarios de la plantilla.
- **Enlaces en el cuerpo:** **todas** las menciones de un concepto del apunte son un enlace a su nota, `[[Conceptos/Nota|texto del apunte]]`, para abrir el concepto (clic o vista previa) mientras se lee; desde la nota del concepto, el panel *Backlinks* muestra dónde se nombra.
  - Conceptos del apunte: los de las propiedades, los creados o pedidos para el apunte y las notas de `Conceptos/` que enlazan a él.
  - Dónde: todo el cuerpo, incluidas tablas (con `\|`), *Información complementaria* e *Inconsistencias*. No en encabezados, títulos de callout, ficha, convenciones ni *Referencias*.
  - Cómo: con `enlazar_conceptos.py` ([[00 Sistema/Scripts/Scripts|Scripts]]), al final del apunte y después de crear los conceptos; primero sin `--aplicar`, para revisar. Si el apunte nombra un concepto de otra forma, se agrega esa forma a los `aliases` de la nota y se vuelve a correr. No se buscan aliases que sean palabras comunes o unidades (por ejemplo, *Abierto* o *MET*).

## 11. Verificación final
**Una sola pasada**, al terminar: `referencias.py --cifras "ruta del apunte.md"` (punto 7) y `"00 Sistema/Scripts/verificar.sh" "ruta del apunte.md"`, en un solo comando. Se corrige lo que señalen y se repite solo el que falló, una vez; lo que siga fallando va al mensaje final. No hay revisiones a mano. `verificar.sh` elige qué revisar según `version_plantilla` (14: la v14; 15: A.5; 16 o sin ella: B.7) y lo que comprueba está en [[00 Sistema/Scripts/Scripts|Scripts]]. Las fallas globales previas (por ejemplo, imágenes huérfanas de otros apuntes) se informan sin tocarlas.

## 12. Mensaje final al usuario
- Dónde quedó la nota y las decisiones tomadas sin preguntar: la plantilla y por qué, `curso` y `orden_curso` (o que faltan), las tablas y figuras recortadas y cuáles se transcribieron, y las comparaciones o diagramas propios.
- El resultado de `verificar.sh` y de `--cifras`: qué comprobaciones pasaron y qué no revisan.
- Las inconsistencias más relevantes para la práctica clínica (en la plantilla por secciones, las advertencias de lectura) y las diferencias entre el PDF y su ficha.
- Las escalas, clasificaciones o conceptos que el artículo usa sin explicar (listarlos, no explicarlos en el apunte): sus notas de concepto se hacen solo si se piden (punto 10.1).
- **Profundizaciones:** dos o tres, propias del artículo, numeradas y en una línea cada una, que se pueden pedir después (punto 0.5).
- Sin commit salvo que se pida (sección *Git* de `CLAUDE.md`).
- Al final, una línea que recuerde que se pueden pedir flashcards del apunte («Propón flashcards de este apunte.»). No proponerlas sin que se pidan.

## Anexo A. Plantilla por secciones (v15)
Reglas que se suman a los puntos 1, 2, 4, 5 y 7 a 12 cuando el apunte usa la [[00 Sistema/Plantillas/Plantilla artículo por secciones|Plantilla artículo por secciones]] v15: revisiones narrativas, editoriales, debates Pro-Con, cartas y guías. El apunte sirve para leer rápido y ordenar el contenido: resume el documento, lo sigue en su orden de forma condensada y remite a sus páginas para el detalle. Donde contradicen a esos puntos, mandan estas. Las muestra `reglas.py secciones`, junto con su plantilla. Los apuntes por secciones anteriores a la v15 (sin `version_plantilla`) tienen la estructura del Anexo B y no se migran.

### A.1 Estructura
- **Ficha bibliográfica**, como la de la v14 (punto 3), con dos viñetas propias: **Tipo y alcance** (en una revisión, cómo buscó la literatura: bases, período e idiomas, o «no describe cómo buscó») y **Conflictos de interés**, en una línea y con lo que importa para leerlo (por ejemplo, un autor que dirigió un ensayo que el documento evalúa).
- **`## 1. Puntos clave`**, siempre la primera sección:
  - `**Resumen:**` un párrafo de 4 a 6 líneas con el contenido del documento: de qué trata, cómo recorre el tema y qué concluye. Sirve para repasarlo sin leer el apunte entero.
  - **Una viñeta por sección principal** del cuerpo, en su orden (al menos 3: en un documento con menos secciones, una por subtema principal), con la idea principal de esa sección, sus cifras clave (dosis, umbrales, metas, recomendaciones) y el enlace a ella o a su subtema: `→ [[#4. Manejo de la presión arterial (Blood Pressure Management)|4]]`. Una sección breve o de contexto (introducción, apartados finales) puede ir en la viñeta de la vecina.
  - El abstract no se traduce. Un recuadro que resume el documento entero (*Key Points*, *Summary*) se integra aquí.
- **Cuerpo condensado:** una sección H2 por cada apartado principal del documento, en su orden y numeradas desde 2, con el título original entre paréntesis. Si el documento no tiene subtítulos (una editorial de texto corrido), una sola sección `## 2. Texto del documento`, con subtemas propios sin título en inglés. Subtemas H3 (2.1, 2.2…) solo si el apartado tiene subtítulos o es largo.
  - **Viñetas con lo esencial:** el argumento de cada apartado y lo que concluye. **Completo** en dosis, umbrales, metas, criterios de selección y recomendaciones (en una guía, con su clase y nivel copiados de su tabla y el texto de la recomendación a la vista); el resto, resumido. El detalle queda en el PDF.
  - **Largo máximo:** el cuerpo (desde la sección 2, sin las transcripciones plegadas ni las imágenes) mide **como máximo un tercio** del texto del PDF sin su bibliografía. `referencias.py --cifras` lo informa al final (A.5); si avisa, se condensa antes de terminar: se resume lo que no es dosis, umbral, meta, criterio ni recomendación, no se quitan esas cifras. Se redacta ya condensado desde el principio: no se traduce el apartado para recortarlo después.
  - **Enlace a la página:** cada sección empieza con el enlace a la página del PDF donde empieza el apartado, `↗ [[ruta del PDF#page=P|p. P]]` (P es la página del archivo, no la de la revista); un subtema largo lleva el suyo. Es el camino a la fuente y reemplaza a las citas y a la lista de referencias.
  - **Estudios citados:** por su nombre (el del ensayo, o autor y año), con sus cifras como las presenta el documento y atribuidas a él («según la revisión, en AMETIS…»), sin número de cita y sin buscar el estudio (punto 7).
  - Un recuadro que acompaña a una sección (glosario, *Key points* de un capítulo) se integra en esa sección.
- **No van:** la traducción del abstract, *Lo que el abstract no dice*, el callout de convenciones, los apartados finales del artículo (agradecimientos, contribuciones, correspondencia), *Información complementaria* (el financiamiento y los conflictos van en la ficha; las abreviaturas quedan en el PDF), *Inconsistencias internas*, la lista de referencias, las citas [n] ni las notas al pie de referencias (decisión del usuario del 2026-11-06).
- Línea horizontal (`---`) entre secciones. Los enlaces internos usan el encabezado completo, con su número.

### A.2 Tablas y figuras
- **Solo se recortan las de uso clínico** (dosis, umbrales, criterios, algoritmos, escalas), con el bloque del punto 4.1 y su transcripción plegada.
- **Las demás no se recortan:** van como una viñeta en el subtema donde el documento las menciona, con su título traducido, lo que muestran en 1 o 2 líneas y el enlace a su página: `- **Tabla 1** (características y desenlaces de los ensayos): … ↗ [[ruta del PDF#page=P|p. P]]`. No llevan encabezado `#### Tabla N` (verificar.sh exige imagen a cada encabezado de tabla o figura).
- Los recortes se hacen con `recortar.py` y se miran una sola vez con `--vista` (punto 4.2), sin recortes propios con otras herramientas. Una tabla rotada o en varias páginas se recorta en sus partes `N-1`, `N-2`, con la caja que da `pdf_info.py`.
- **Ubicación:** un nivel por debajo del subtema donde el documento la menciona por primera vez; si no la menciona, donde está impresa.

### A.3 Advertencias de lectura
- Callout `> [!warning] Advertencias de lectura` al final del cuerpo, **solo si** al leer aparece una discrepancia que cambia la interpretación clínica: el texto afirma algo que su propia tabla contradice, una dosis o un umbral distinto en dos lugares, una figura que recomienda lo que el texto deja en duda. **Como máximo 3**, una viñeta cada una, con lo que dice cada parte y dónde (enlace a la sección o a la página).
- No se buscan a propósito: no se recalculan cocientes ni se cruzan columnas para encontrarlas. No entran erratas, números de cita, fechas ni diferencias con la ficha de PDF (van al mensaje final).
- Antes de anotar una, comprobar que no sean dos datos que se complementan (por ejemplo, un techo de presión arterial para las primeras 24 h y un piso para las primeras 72 h).
- Si no hay, no va el callout.

### A.4 Propiedades
- Como en el punto 9. `n_estudios_incluidos`, solo si el documento lo declara; las propiedades PICO, solo si el documento contrasta alternativas (si no, vacías). `n_referencias` se llena aunque la bibliografía no se transcriba.
- **Revisión narrativa:** si `tipo_estudio` incluye *Revisión narrativa*, agregar `cssclasses: [revision-narrativa]` (con `obsidian property:set`, tipo lista). El snippet `ocultar-propiedades` oculta entonces `n_pacientes`, `desenlace_primario` y `resultado_primario` en la vista de la nota; siguen en el YAML y en el panel lateral, y las Bases no cambian.
- **Debate Pro-Con:** si `tipo_estudio` incluye *Debate Pro-Con*, agregar `cssclasses: [debate]` (igual, con `obsidian property:set`, tipo lista). El snippet oculta `n_pacientes`, `n_estudios_incluidos`, `desenlace_primario` y `resultado_primario`; `n_intervencion`, `n_comparador` y `desenlaces_secundarios` ya están ocultas en todos los apuntes. Siguen en el YAML y en el panel lateral, y las Bases no cambian.
- **Editorial:** si `tipo_estudio` incluye *Editorial*, agregar `cssclasses: [editorial]` (igual, con `obsidian property:set`, tipo lista). El snippet oculta las mismas propiedades que en los debates. `poblacion`, `intervencion` y `comparador` describen lo que la editorial contrasta, si lo hace; si no, quedan vacías. La editorial y el artículo que comenta **se enlazan entre sí**, en la ficha bibliográfica de cada apunte.

### A.5 Verificación
Con `version_plantilla: 15`, `verificar.sh` revisa, en lugar de las secciones fijas de la v14:
- La ficha bibliográfica y `## 1. Puntos clave` como primera sección, con su resumen y al menos 3 viñetas, cada una con un enlace a una sección del apunte; informa con «·» las secciones sin viñeta propia.
- H2 numerados correlativos y, en cada sección desde la 2, al menos un enlace a una página del PDF.
- Que no queden secciones de la plantilla anterior (*Información complementaria*, *Inconsistencias internas*, *Referencias*, callout de convenciones) y, si hay advertencias, que sean 3 como máximo.
- Las tablas y figuras, como en la v14: lectura clínica y, si hay transcripción, plegada y con filas.
- Además, `referencias.py --cifras` (punto 7), que al final informa el largo del cuerpo frente al PDF y avisa si pasa del tercio (A.1).

## Anexo B. Plantilla revisión clínica (y apuntes por secciones anteriores a la v15)
Reglas que se suman a los puntos 1 a 12 cuando el apunte usa la [[00 Sistema/Plantillas/Plantilla revisión clínica|Plantilla revisión clínica]] (revisiones clínicas, seminarios de rotación, protocolos); donde contradicen a los puntos 3 a 8 y 11 (v14), mandan estas. Valen también para corregir los apuntes por secciones anteriores a la v15 y los de revisión clínica anteriores a la v16 (sin `version_plantilla`), que no se migran. Desde la v16 no hay citas [n], notas al pie con PubMed ni *Referencias* (B.4).

### B.1 Estructura del cuerpo
- **Cuerpo numerado según el artículo** (misma regla para todos los documentos que usan estas plantillas):
  - **1 Abstract.** Sus subtemas siguen los apartados del abstract; si no es estructurado, un solo subtema 1.1. *Lo que el abstract no dice* es siempre el **último** subtema de la sección 1 y lleva el número que le toque (1.5 con cuatro apartados, 1.2 si no es estructurado, 1.6 con cinco).
    - **Documento sin abstract** (editoriales, cartas, NEJM *Clinical Practice*): sin sección Abstract ni *Lo que el abstract no dice*; `## 1.` es su primer apartado. Sin subtítulos (editorial de texto corrido): una sola sección (`## 1. Texto de la editorial`) con subtemas propios sin título en inglés y el párrafo de cierre como último subtema `1.N Conclusión`, con un callout `[!note] Origen de este subtema`. Un recuadro que resume todo el documento (*Key Clinical Points*…) va en su sección sin número (*Recuadros destacados*), antes de la 1. El mensaje final lo dice. Modelos: Wijeysundera 2026 (editorial sin subtítulos) y Lawton 2017 (con recuadro de resumen).
  - Después, **una sección H2 por cada apartado principal del artículo, en su orden y con números correlativos** (IMRaD: 2 Introducción, 3 Metodología, 4 Resultados, 5 Discusión; la introducción sin título se llama igual "Introducción"). No se agrupan ni se reordenan apartados para ajustar la numeración.
  - **Conclusión:** un apartado propio de conclusiones va como sección; un párrafo de conclusión al cierre de la Discusión va como su **último subtema** ("5.N Conclusión", sin título en inglés), con el callout de la plantilla.
  - Al final, **Apartados finales del artículo** (apéndice, contribuciones, agradecimientos, apoyo a la investigación…), con el número que le toque.
- **Secciones finales sin número y con título fijo:** `## Información complementaria` (con `### Financiamiento`, `### Conflictos de interés`, `### Material suplementario`, `### Abreviaturas`, `### Otros datos del artículo`), `## Inconsistencias internas del artículo` y `## Referencias (References)`. **No se renombran ni se numeran**: así se enlazan, se buscan (`section:("Inconsistencias internas")`) y se incrustan igual en todos los apuntes.
- Subtemas en H3 y H4 según los apartados del artículo, numerados como su sección (3.1, 3.1.1); desde H5, sin número. Con el título original en inglés entre paréntesis si se traduce; los subtemas propios, sin él.
- Los enlaces internos usan el encabezado completo, con su número: `[[#3.2 Aleatorización…|3.2]]`; para las secciones finales, sin número: `[[#Material suplementario]]`.
- Incluir todo apartado que traiga el artículo: casos ilustrativos, paneles, leyendas de todas las figuras, apéndices, contribuciones, agradecimientos.
- **Recuadros destacados** (texto en un recuadro aparte del cuerpo: *Panel*, *Box*, *Key points*, *Research in context*, *What this study adds*…). El criterio es si el texto los cita:
  - **Citado en el texto o numerado** ("see panel", "Box 1"): como una **tabla** (B.2), con encabezado `#### Panel N. Título traducido` (o `Recuadro N.`; sin número si el original no lo tiene) un nivel bajo el subtema que lo cita primero, imagen `{citekey} Panel N.webp` en `Adjuntos/Tablas de artículos/`, enlace a su página y transcripción plegada; las menciones enlazan a su encabezado. Modelo: Rigg 2002.
  - **No citado**: callout visible `> [!summary] Título traducido (Título original)`, sin número ni imagen, completo y traducido.
    - Si **resume el artículo entero** (*Editor's Perspective*, *Key Points*, *Research in context*…), no va dentro del abstract sino en una **sección propia sin número** `## Título traducido (Título original)`, después de `## 1. Abstract` si está impreso a su lado o antes de la sección 1 si no hay abstract, con `---` antes y después y sin cambiar la numeración. Modelos: Valadkhani 2026 y Moniz-Garcia 2024.
    - Si **acompaña a una sección** (glosario, puntos clave de un capítulo), va al inicio de esa sección o subtema, sin encabezado. Modelos: Czosnyka 2022 y Sewell 2019.
- Línea horizontal (`---`) entre secciones principales.
- Exhaustivo: no omitir cifras, intervalos de confianza, dosis, fármacos, criterios de inclusión y exclusión, definiciones ni limitaciones.

### B.2 Tablas y figuras
- Vale también para los recuadros destacados citados (*Panel N*, punto B.1), que siguen el formato de tabla.
- **Ubicación:** un nivel bajo el subtema donde **el artículo** la menciona primero, aunque esté impresa en otra página (no cuentan las secciones propias del apunte); si no la menciona, bajo el subtema donde está impresa. Varias bajo el mismo subtema, en el orden del artículo.
- **Bloque** (modelo en Rivera-Lara 2017), bajo el encabezado y en este orden:
  1. La imagen y el enlace a su página, como en la v14 (punto 4.1).
  2. **Solo en figuras:** la leyenda completa traducida, a la vista (`- **Leyenda original (traducida):** …`).
  3. **Un callout plegado** con lo transcrito:
     - Tablas de uso clínico (punto 4): `> [!abstract]- Transcripción de la tabla (traducida y verificada)`. Dentro van, en este orden, el callout de presentación anidado (`> > [!note] Presentación de la Tabla N`), la tabla transcrita y el pie traducido. Las demás tablas no llevan callout: llevan la lectura clínica de la v14 (`**Lectura clínica:**`, 2 a 4 viñetas).
     - Figuras: `> [!abstract]- Contenido de la figura (descrito desde la imagen)`, con la descripción (por ejemplo, un diagrama de flujo como lista jerárquica).
- Una tabla ancha dividida en partes, los valores literales y la negrita del original se explican en el callout de presentación.

### B.3 Convenciones e inconsistencias
- El callout de convenciones va **plegado** (`> [!note]- Convenciones de este apunte`): explica cómo se hizo el apunte y se abre solo cuando hace falta revisarlo. Lleva la viñeta **Conceptos** de la plantilla.
- Lo obtenido fuera del PDF (enlaces, suplemento, citas) va en un callout `[!warning] Contenido externo al PDF` o se declara en el callout de convenciones.
- Las inconsistencias (punto 6) van en la sección final *Inconsistencias internas del artículo*.

### B.4 Citas y referencias
- **Revisión clínica v16** (decisión del usuario del 2026-11-07): sin citas [n], sin notas al pie `[^N]` con PubMed y sin la sección *Referencias (References)*. Los estudios citados van por su nombre (ensayo, o autor y año), con sus cifras como las presenta el documento y atribuidas a él; cada sección numerada desde la 2 empieza con el enlace a su página del PDF, `↗ [[ruta del PDF#page=P|p. P]]`, como en A.1. Las lecturas locales del módulo o la rotación se enlazan a su página exacta (`📄 [[ruta_del_archivo.pdf#page=P|Título visible]]`). `n_referencias` se llena igual. Sin red.

### B.4.1 Apuntes anteriores a la v16 (solo al corregirlos)
No las muestra `reglas.py`: se leen aquí si se pide corregir uno de esos apuntes.
- **MCP de PubMed:** solo para las referencias que `referencias.py` deja *revisar* o *sin resolver*, de a una y con búsquedas acotadas.
- Detectar en el PDF todos los números de cita en superíndice (por tamaño y posición del texto) y comprobar que cada uno esté en la frase correspondiente del apunte. Si falta alguno, agregarlo en su frase.
- Formato de cita en estudios originales: `\[[[#^ref13|13]]\]`; varias: `\[[[#^ref14|14]], [[#^ref20|20]]\]`. **Los rangos se escriben con todos los números por separado** (6-9 → 6, 7, 8, 9).
- **Referencias directas e interactivas en revisiones y apuntes formativos:** para agilizar el estudio sin obligar al lector a desplazarse al final de la nota:
  - **Lecturas locales del módulo/rotación:** enlace directo a la página exacta del PDF en el vault (`📄 [[ruta_del_archivo.pdf#page=P|Título visible]]`).
  - **Notas al pie flotantes con popovers directos (`[^N]`):** en revisiones clínicas, seminarios y capítulos donde se citan afirmaciones docentes o perlas, se emplean notas al pie interactivas (`[^N]`) cuyo texto al pie contiene el enlace directo a PubMed/DOI y a la cita original. Al pasar el cursor en Obsidian de escritorio (o pulsar en móvil), se abre la ventana emergente (*popover*) con el enlace inmediato sin perder el lugar de lectura.
- Sección *Referencias (References)*: cada referencia como párrafo `**[n]** Cita tal cual del PDF.` y, en la línea siguiente, `↗ [PubMed](…) · [DOI](…) ^refn` (más `· [PMC](…)` si hay texto completo gratis). Transcribir desde la imagen de la página; unir las palabras partidas al final de línea.
- La sección *Referencias* empieza con el callout **plegado** `> [!note]- Origen de esta sección` (de dónde salen las citas y los enlaces), igual que el callout de convenciones: se abre solo cuando hace falta revisarlo.
- **Herramienta:** `referencias.py --pdf` ([[00 Sistema/Scripts/Scripts|Scripts]]) arma la línea ↗ de cada referencia que encuentra y comprueba con este criterio; las marcadas *revisar* o *sin resolver* se comprueban o buscan a mano con el MCP de PubMed.
- **Cifras de otros estudios:** como en la v14 (punto 7), se registran como las presenta el documento, con su cita [n] o su nota al pie, sin buscar el texto completo ni el abstract del estudio citado. Si el usuario lo pide después (profundización), se usan `texto_completo.py` y `referencias.py --abstract` ([[00 Sistema/Scripts/Scripts|Scripts]]).
- **Comprobación de cifras (al terminar):** `python3 -I "00 Sistema/Scripts/referencias.py" --cifras "ruta/del/apunte.md"` (sin `--extra` usa el PDF de la propiedad `pdf` en las líneas sin nota al pie, incluidas las que citan [n]; las que citan una nota al pie se buscan en su fuente). Lista las líneas con cifras que no aparecen en sus fuentes. Cada hallazgo se revisa: un cálculo propio se rotula, un error se corrige.
- **Notas al pie `[^N]`** (revisiones clínicas y apuntes formativos): `referencias.py --comprobar-nota "ruta/del/apunte.md"` comprueba que cada PMID exista y coincida en autor y año.
- **Criterio de identificación en PubMed:** coinciden primer autor, año, revista, volumen y primera página. Si el PDF no trae volumen ni páginas (por ejemplo, "Epub ahead of print"), por título.
- Si no está en PubMed (libro, guía, página web): `↗ No está en PubMed.` Para estas solo se usa la URL que trae el propio PDF, salvo que el usuario pida buscar otra. Si se busca una fuente externa, se prefiere el sitio oficial del autor o editor, se comprueba que coincida con la cita (año, edición, volumen, páginas) y se escribe `↗ No está en PubMed · [Fuente (descripción)](URL)`; si no es la misma edición, se agrega un aviso (modelo: [15] de Haynes; [8] de BigpAK-2). La fuente y la fecha de consulta se anotan en el callout de origen de la sección *Referencias*.
- Las diferencias menores entre la cita impresa y PubMed **se informan en el chat, no en la nota**. En la nota solo se anota una identificación dudosa.
- Los DOI con paréntesis se codifican (`(` → `%28`, `)` → `%29`).

### B.5 Información complementaria y material suplementario
- **Material suplementario:** no se busca fuera del PDF (punto 8). Si el PDF lo menciona, se describe por su título en *Material suplementario* y se dice que no se consultó.
- **Revisiones clínicas y seminarios:** `Información complementaria` compacta: material suplementario solo si el PDF trae enlaces o adjuntos (si no, una línea que lo dice); financiamiento y conflictos en 1–2 líneas; **fórmulas** fisiológicas o farmacocinéticas del texto (ej. $PPC = PAM - PIC$); **metas fisiológicas** de referencia para el quirófano (PAM, PPC, PaCO2, glucosa, temperatura), en tabla o lista; abreviaturas y glosario útiles para la rotación.

### B.6 Propiedades
- **Revisión clínica y seminarios:** si `tipo_estudio` incluye *Revisión clínica* (o *Procedimiento o protocolo*), esta plantilla con `cssclasses: [revision-clinica]` (el snippet `ocultar-propiedades` oculta las propiedades PICO y de tamaño en la nota) y las propiedades clínicas del vocabulario: `rotacion`, `tema_rotacion`, `patologia_o_tema`, `farmacos_o_tecnicas` y `perlas_clinicas`. Se ven en la vista *Matriz - Revisiones y Seminarios* de `Apuntes.base`.
- **Revisiones narrativas, debates y editoriales** (también los apuntes anteriores a la v15): `cssclasses` y propiedades propias según el Anexo A (A.4).

### B.7 Verificación
`verificar.sh` revisa, en lugar de las secciones fijas de la v14: H2 numeradas sin huecos y secciones finales con su título fijo sin número (en la v16, sin *Referencias*); sin `version_plantilla`, cada `^refn` citado y su número igual a `n_referencias`, y en la v16 un enlace a la página del PDF en cada sección desde la 2 y ningún `^refn`; convenciones plegadas; cada tabla o figura con su callout plegado (tabla con filas) o, si no es de uso clínico, su lectura clínica; en la vista de lectura, imágenes que cargan y callouts plegados. Además, `referencias.py --cifras` (punto 7).

## Historial de versiones
- **Versión publicada** (2026-12-21): primera versión de vault-apuntes, derivada de un vault personal de residencia; el historial previo no se incluye.
