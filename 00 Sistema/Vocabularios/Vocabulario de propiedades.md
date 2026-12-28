---
tipo: sistema
estado: vigente
---
# Vocabulario de propiedades

> [!note] Uso
> Listas fijas de valores para las propiedades de clasificación. Al llenar una propiedad, usar el valor **escrito exactamente igual** que aquí; si hace falta uno nuevo, agregarlo primero en esta nota. Versión 43 (2026-12-27; historial al final), cerrada junto con la [[00 Sistema/Plantillas/Plantilla artículo|Plantilla artículo]] y la [[00 Sistema/Plantillas/Plantilla artículo por secciones|Plantilla artículo por secciones]]; el paso a paso está en [[00 Sistema/Procedimientos/Procedimiento apunte de artículo]].

## `tipo_estudio` (notas de artículo)
Lista: se marcan todos los valores que correspondan. No se usan valores negativos (un estudio no aleatorizado simplemente no lleva "Aleatorizado").

| Aspecto | Valores |
|---|---|
| Diseño | Ensayo clínico, Antes-después, Cohortes, Casos y controles, Transversal, Serie de casos, Revisión sistemática, Metaanálisis, Revisión narrativa, Revisión clínica, Guía clínica, Procedimiento o protocolo, Debate Pro-Con, Editorial |
| Asignación | Aleatorizado, Observacional |
| Temporalidad | Prospectivo, Retrospectivo |
| Centros | Multicéntrico, Unicéntrico |
| Cegamiento | Simple ciego, Doble ciego, Abierto |
| Análisis | Superioridad, No inferioridad, Costo-efectividad, Análisis secundario o post hoc, Adaptativo |

## `especialidad` (notas de artículo)
Lista: se marcan todas las que correspondan. Para una subárea de anestesia se marcan las dos (por ejemplo: Anestesiología + Anestesia regional).

**Especialidades:** Anestesiología, Cardiología, Cirugía, Cuidados paliativos, Endocrinología, Gastroenterología, Geriatría, Ginecología, Hematología, Infectología, Medicina de urgencia, Medicina del dolor, Medicina intensiva, Medicina perioperatoria, Medicina transfusional, Nefrología, Neumología, Neurocirugía, Neurología, Obstetricia, Oftalmología, Oncología, Pediatría, Traumatología y ortopedia, Urología.

**Subáreas de anestesia:** Anestesia cardiovascular, Anestesia obstétrica, Anestesia pediátrica, Anestesia regional, Anestesia torácica, Neuroanestesia, Vía aérea.

**Fuera por ahora (se pueden sumar):** Alergia e inmunología, Dermatología, Medicina física y rehabilitación, Medicina preventiva, Neurología intervencional, Oncología radioterápica, Psiquiatría, Radiología, Radiología intervencional, Reumatología.

*Origen: lista de especialidades de WikiJournalClub, traducida y recortada, más Anestesiología y Medicina perioperatoria (de The Bottom Line).*

## `tipo_concepto` (notas de concepto)
Lista: un concepto puede tener más de un valor.

| Valor | Ejemplos |
|---|---|
| Intervención | Lista de verificación de seguridad quirúrgica OMS |
| Desenlace | Mortalidad, Complicaciones postoperatorias, Infección del sitio quirúrgico, Neumonía |
| Escala o clasificación | Clasificación de Clavien, clasificación de ingresos del Banco Mundial |
| Definición o criterio | SIRS, sepsis, criterios del ACS NSQIP |
| Método estadístico | Regresión logística, ecuaciones de estimación generalizadas, prueba exacta de Fisher |
| Método de medición o monitorización | Análisis de función de transferencia, índice de reactividad de presión (PRx), oximetría del bulbo yugular |
| Diseño de estudio | Diseño adaptativo, Ensayo abierto (open-label) |
| Programa o guía | Safe Surgery Saves Lives, WHO Guidelines for Safe Surgery |

## `valor_tipo_estudio` (notas de concepto)
Texto, opcional. Solo en conceptos que corresponden a un valor de `tipo_estudio` (por ejemplo, [[Conceptos/Diseño adaptativo]] → `Adaptativo`; [[Conceptos/Ensayo abierto (open-label)]] → `Abierto`). Se escribe **exactamente igual** que en la tabla de `tipo_estudio`. Desde la versión 24 ninguna Base lo usa: la tabla incrustada de la nota muestra solo los apuntes que la enlazan.

## Formato de N y resultados (notas de artículo)
- **N por grupo:** `n_intervencion` y `n_comparador` (números), con los mismos nombres en cualquier diseño. Son los **N que entraron en el cálculo final del desenlace primario** (sus denominadores), no los aleatorizados ni los asignados. En un antes-después, intervención = período posterior y comparador = período basal. `n_pacientes` es el total aleatorizado o incluido, así que la suma de los grupos puede ser menor.
- **Estudios incluidos:** `n_estudios_incluidos` (número). Estudios incluidos **que declara** una revisión (sistemática o narrativa) o un metaanálisis; si el artículo da cifras distintas, se usa la del texto de métodos o resultados y la diferencia va a *Inconsistencias internas*. En los estudios originales queda vacía. En la Biblioteca se muestra como *N estudios*, junto a *N*.
- **`resultado_primario`:** `Intervención X vs comparador Y (medida de efecto del artículo)`.
- **`desenlaces_secundarios`:** `[[Conceptos/Nota|Nombre del desenlace en el artículo: intervención X vs comparador Y (medida de efecto del artículo)]]`.
- **Eventos adversos:** van en `desenlaces_secundarios`, con " (evento adverso)" después del nombre. Si el artículo solo da algunos y remite al suplemento para el resto, se ponen los que trae el PDF.
- **Métricas de citas:** `n_citas` y `percentil_citas` son **opcionales** (solo se consultan en OpenAlex cuando el usuario lo solicite expresamente; no se aplican por defecto en apuntes de rotación).
- **Propiedades de revisiones de rotación:** en apuntes de rotación (`Plantilla revisión clínica`) se reemplaza el esquema PICO por:
  - `rotacion:` nombre de la rotación (ej. `Neuroanestesia`, `Intensivo`, `Torax`, `Cardiovascular`).
  - `tema_rotacion:` subtema o semana de rotación (ej. `1. Fisiología`, `2. Farmacología`, `3. Tumores`).
  - `patologia_o_tema:` tema clínico o entidad nosológica central abordada.
  - `farmacos_o_tecnicas:` lista de fármacos, monitores o procedimientos clave enlazados a sus notas en `Conceptos/`.
  - `perlas_clinicas:` lista de 3 a 5 viñetas directas con mensajes clínicos de alta aplicación en pabellón o UCI.
- **Reglas del paréntesis:**
  - Primero la intervención y después el comparador, siempre.
  - Valores y medida de efecto **tal como los informa el artículo**: porcentaje, mediana, media, tasa; OR, RR, HR, diferencia absoluta (DA), Hodges–Lehmann (HL), con su IC, P y NNT si los da. Orden: `(OR 0.57; IC 95% 0.40–0.79; P = 0.0002; NNT 12 [7–33])`. No se calcula nada que el artículo no informe.
  - Si el artículo solo da P: `(P = 0.003)`. Si no da ni medida de efecto ni P: `(sin estimación del efecto)`.
  - Si el valor no es un porcentaje, se indica la métrica y la unidad: `(días, mediana; HL −0.01; IC 95% −1.11 a 1.08)`.
  - Punto decimal; `P = 0.003`, `P < 0.001`, `P ≤ 0.0007` (con espacios).
  - Si hay varias mediciones (por ejemplo dolor por día), se describe en una frase corta con sus P.

## `version_plantilla` (notas de artículo)
- Número de la versión de la plantilla con que se hizo el apunte. Viene escrito en la plantilla y no se cambia después: `14`, Plantilla artículo (análisis crítico, desde su v14); `15`, Plantilla artículo por secciones (desde su v15); `16`, Plantilla revisión clínica (desde su v16).
- Los números no se repiten entre plantillas: la próxima versión de cualquiera de ellas toma el siguiente número libre (17) y `verificar.js` se actualiza para reconocerlo.
- `verificar.sh` lo usa para elegir qué revisar: con 14, la estructura de la Plantilla artículo v14; con 15, la de la plantilla por secciones (Anexo A del [[00 Sistema/Procedimientos/Procedimiento apunte de artículo|procedimiento]]); con 16, la del Anexo B sin la sección *Referencias* y con un enlace a una página del PDF en cada sección; vacío (apuntes anteriores, los hechos con la plantilla por secciones antes de su v15 y los de la revisión clínica antes de su v16), la del Anexo B; con otro número, falla.
- Tipo número en Obsidian (`.obsidian/types.json`).

## Seguimiento de lectura
Propiedades de las **fichas de PDF** (`tipo: ficha-pdf`, en `Adjuntos/Fichas de PDF/`, una por PDF) para saber qué documentos se han leído y cuándo se revisaron por última vez, tengan o no apunte. El apunte se enlaza desde la ficha (`apunte`, `referenciado_en`) y lleva solo `fecha_ultima_revision`, con su propio significado (última viñeta). Las llena **solo el usuario, a mano**, al revisar el documento; el asistente no las modifica. Una ficha sin valor es un documento que no se sigue.
- **`estado_lectura`:** `por-leer`, `leyendo`, `leído` o `revisado`. Es la lectura del usuario.
- **`fecha_ultima_revision`:** fecha `YYYY-MM-DD` de la última vez que el usuario abrió el documento para releerlo o repasarlo. Se reemplaza en cada revisión.
- **`n_revisiones`:** número entero de veces que se ha revisado (la primera lectura cuenta como 1).
- `fichas_pdf.py` crea las fichas nuevas con los tres campos vacíos y, al reescribir una ficha existente, **conserva** lo que el usuario anotó. Las fichas anteriores al 2026-11-02 no los traen: se agregan desde el panel de propiedades al anotar la primera revisión. Si un PDF se renombra y su ficha se crea de nuevo con otro nombre, los campos hay que pasarlos a mano.
- **En los apuntes** (`tipo` `clase`, `articulo`, `manual` y `reporte-notebooklm`), **`fecha_ultima_revision`** es la fecha en que el usuario **estudió** el apunte por última vez; vacía o ausente, sin estudiar. No dice si el contenido está aprobado. La pone solo el usuario y la reemplaza en cada estudio; el asistente la crea vacía y no la cambia ni la borra al corregir la nota. Se llena y se ve en `Apuntes.base`, vista *Control de estudio*.

## Abstract de las fichas de PDF
- **`conclusion_abstract`** (fichas de PDF, `tipo: ficha-pdf`): la sección de conclusión del abstract oficial, copiada tal cual y sin traducir, en una línea. La escribe `abstracts_fichas.py` junto con la sección `## Abstract` del cuerpo; `fichas_pdf.py` la conserva al regenerar la ficha. Solo existe si el abstract tiene secciones (en PubMed, la clasificada *CONCLUSIONS*); un abstract de un solo párrafo no la tiene, porque no se adivina. No reemplaza a `conclusion` de los apuntes, que es la conclusión de los autores leída en el artículo completo. Se ve en `Bibliografía.base`, vista *Abstracts y conclusiones*.
- **`resumen_claude`** (fichas de PDF, `tipo: ficha-pdf`): resumen breve en español, en una línea entre comillas, redactado por Claude a partir de partes del texto del PDF, solo para artículos que no traen abstract ni puntos clave. No es texto oficial ni fuente de dosis, y no reemplaza a `conclusion_abstract` ni a la sección `## Abstract`. La escribe el asistente; `fichas_pdf.py` la conserva al regenerar la ficha. El plugin `explorador-articulos` la muestra rotulada «Resumen de Claude».

## Métricas de OpenAlex de las fichas de PDF
Las escribe `referencias_fichas.py` al final de las propiedades, junto con la sección `## Referencias` del cuerpo; `fichas_pdf.py` las conserva al regenerar la ficha. Son datos de OpenAlex a la fecha de `fecha_openalex`, no se escriben a mano y no se actualizan solas (`--forzar` las renueva). El plugin `grafo-referencias` las usa para el tamaño y el color de los nodos.
- **`openalex`** (texto): identificador de la obra, `W…`.
- **`citas_globales`** (número): citas totales en OpenAlex.
- **`fwci`** (número): impacto de citas ponderado por área, año y tipo de documento; 1 = promedio.
- **`percentil_citas`** (número, 0–100): percentil de citas en su área y año.
- **`tema_openalex`** (texto): tema principal asignado por OpenAlex (en inglés).
- **`tipo_openalex`** (texto): `article`, `review`, `editorial`, `letter`, `book-chapter`…; no distingue ensayo de cohorte (eso es `tipo_estudio` del apunte).
- **`acceso_abierto`** (texto): `gold`, `green`, `hybrid`, `bronze`, `diamond` o `closed`.
- **`retractado`** (casilla): solo existe, con `true`, si OpenAlex marca el artículo como retractado y el contraste con Crossref y PubMed no lo descarta (las revisiones Cochrane retiradas al actualizarse no cuentan); se registra en `00 Sistema/Registros/Retractados.md`.
- **`refs_openalex`** (número): referencias que OpenAlex tiene del artículo (no es `n_referencias`, que acompaña a `referenciado_en`: las notas del vault que citan el PDF).
- **`fecha_openalex`** (fecha): día de la consulta.

## Editorial, comentarios, errata y suplementario de las fichas de PDF
Las escribe `relaciones_fichas.py` al final de las propiedades, después de las de OpenAlex; `fichas_pdf.py` las conserva al regenerar la ficha. Son datos de PubMed y Europe PMC a la fecha de `fecha_pubmed`, no se escriben a mano y no se actualizan solas (`--forzar` las renueva). Solo existen las que tienen valor: que falte una casilla no prueba que el artículo no la tenga, solo que PubMed (o PMC) no lo registra. El detalle (PMID y referencia de cada texto) está en `00 Sistema/Datos/PubMed/relaciones.json` y en el panel lateral del plugin `grafo-referencias`.
- **`editorial`** (casilla): `true` si PubMed enlaza al artículo un texto que lo comenta y que su tipo de publicación marca como `Editorial` (`CommentIn`). No es la propiedad `tipo_estudio: Editorial` del apunte de un editorial.
- **`comentarios`** (casilla): `true` si PubMed enlaza un `CommentIn` que no es `Editorial` ni `Letter`: comentario de revista, de otro tipo o sin PMID (p. ej. «ACP Journal Club»), que no se puede tipificar. PubMed no marca como editorial todo lo que lo es: parte de lo que cuenta aquí puede ser un editorial sin marcar.
- **`cartas`** (número): cartas al editor que PubMed enlaza al artículo (`CommentIn` con tipo `Letter`), con las respuestas de los autores incluidas en la misma carta.
- **`errata`** (casilla): `true` si PubMed enlaza una fe de erratas (`ErratumIn`). La corrección puede cambiar una cifra del artículo: mirarla antes de citarlo.
- **`suplementario`** (casilla): `true` si Europe PMC dice que el artículo en PMC tiene material suplementario (`hasSuppl`). Solo los artículos de PMC lo dicen; el suplementario de la editorial de los demás no consta aquí.
- **`pmcid`** (texto): `PMC…`, si el artículo está en PMC.
- **`fecha_pubmed`** (fecha): día de la consulta.

## Notas de clase
Apuntes de clase, con la [[00 Sistema/Plantillas/Plantilla clase|Plantilla clase]]. Reglas en [[00 Sistema/Procedimientos/Procedimiento apunte de clase]].
- **`tipo`:** `clase`.
- **Sin `estado`:** los apuntes no llevan estado de revisión; lo estudiado va en `fecha_ultima_revision` (*Seguimiento de lectura*). Un apunte sirve de modelo cuando pasa `verificar.sh` y el usuario lo designa.
- **`curso`:** nombre oficial del curso o módulo, igual en todas las clases del curso. **`orden_curso`:** número entero de la clase dentro del curso.
- **`docente`:** nombre con su título (`Dr.`, `Dra.`). **`institucion_docente`:** institución o sociedad, texto libre.
- **`rotacion`:** la rotación a la que pertenece el tema, con el mismo valor que en las demás notas (por ejemplo `Neuroanestesia`, `Intensivo`, `Torax`).
- **`transcripcion`:** enlace entre comillas a la nota de transcripción, `"[[{nombre del apunte} Transcripción]]"` (desde el 2026-10-26). Los apuntes anteriores sin transcripción en el vault la dejan vacía.

## Notas de transcripción de clase
Notas con `tipo: transcripcion-clase`, en `Adjuntos/Transcripciones de clases/` (carpeta plana, nombre `{nombre del apunte} Transcripción.md`), creadas por `transcribir.sh`. Propiedades:
- **`apunte`:** nombre del apunte (texto, no enlace: la transcripción puede existir antes que el apunte). La relación se lee desde el apunte, en su propiedad `transcripcion`.
- **`audio`:** enlace entre comillas al archivo transcrito, con su ruta en el vault: `"[[<carpeta>/…/5. Nombre de la clase/5. Nombre de la clase.mp3]]"` (desde el 2026-10-28; antes, solo el nombre del archivo). Si el audio se renombra o se recomprime con `carpeta_clase.py`, Obsidian actualiza el enlace.
- **`duracion_min`:** número entero, minutos de audio (`ffprobe`, redondeado).
- **`modelo`:** modelo de Whisper.
- **`vocabulario`:** el texto que recibió Whisper como contexto inicial, tal cual.
- **`minutos_proceso`:** número entero, minutos reales que tardó Whisper.
- **`fecha_creacion`:** fecha en que se creó la nota (AAAA-MM-DD). Es la fecha de todas las notas del sistema (apuntes de artículo y de clase, conceptos, manuales, flashcards y transcripciones) desde el 2026-12-15; `fecha_agregado` es su nombre heredado: se acepta (`verificar.js`, `Apuntes.base`), no se usa.

Las 11 transcripciones anteriores al 2026-10-28 se completaron con los comandos y las horas que quedaron en los registros de sus sesiones. Debajo del título va el reproductor del audio (`![[…]]`, el mismo enlace de `audio`) y después el cuerpo, una línea `[mm:ss] texto` por segmento.

## Fichas de clase (estado)
Notas con `tipo: estado-clase`, en `Adjuntos/Fichas de clase/` (carpeta plana, nombre `{curso} - {clase}.md`), generadas por `estado_clases.py` ([[00 Sistema/Procedimientos/Procedimiento carpeta de clase|Procedimiento carpeta de clase]], regla 16). No se editan a mano: se reescriben.
- **`compresion`:** `hevc`, `pendiente` (el video no está en H.265 y va a 1000 kbps o más), `no aplica` (no está en H.265 pero va a menos de 1000 kbps: recomprimirlo no ahorra; no cuenta como pendiente), `sin descargar` (video de OneDrive que aún no se baja) `sin video` o `sin grabación` (clase marcada sin grabación: solo documentos o láminas).
- **`mp3`:** `sí`, `falta` o `sin grabación`.
- **`transcripcion`:** `sí` (hay una nota en `Adjuntos/Transcripciones de clases/` cuyo `audio` apunta al mp3), `falta` o `sin grabación`.
- **`laminas`:** `curso` (PDF que entrega el curso), `video sellada`, `video sin sello`, `faltan` o `no aplica` (marcada `--sin-laminas`: el video no las muestra; o clase sin grabación sin PDF). Las marcas las pone `estado_clases.py marcar` y viven en estos valores. `laminas_sello` lleva la fecha del sello, si hay.
- **`estado_carpeta`:** el veredicto de `carpeta_clase.py revisar` (`CUMPLE`, `NO CUMPLE`, `BLOQUEADO`, `sin descargar` o `sin revisar`).
- **`pendientes`:** lista con las propiedades anteriores que faltan; **`n_pendientes`:** su cantidad (0 = la clase está al día).
- **Enlaces:** `apunte`, `video`, `audio`, `transcripcion_nota`, `laminas_video` y `laminas_curso` (entre comillas, vacíos si no existen). **`clase`, `curso`, `orden_curso`, `carpeta`, `actualizado`.**
- **`grupo_curso`** (texto, 2026-11-14): «Curso › módulo» cuando la carpeta madre de la clase es un módulo numerado (`01_…`, `6. …`) dentro de un curso (ej. `curso B › 08_Ventilacion_Mecanica`); si no, solo el curso (`curso A`). `Clases.base` agrupa por esta propiedad.
- **`laminas_nota`** (enlace, 2026-11-14): la nota de láminas de la clase, `{clase} (láminas).md` en su carpeta (cada lámina en WebP con su OCR); vacío si no existe.
- **`laminas_pdf`** (enlace, 2026-11-14): el PDF de láminas del curso o, si no lo hay, el regenerado a pedido desde la nota de láminas (`{clase} (láminas).pdf`); vacío si no hay ninguno.
- **`material`** (lista de enlaces, 2026-11-14) y **`n_material`** (número): los archivos de `Material complementario/` de la clase, también en subcarpetas.

## Notas de láminas de clase
Notas con `tipo: laminas-clase`, junto al video de la clase (nombre `{clase} (láminas).md`), generadas por `laminas_video.py --formato webp` (2026-11-15; piloto: la clase 5b de Pediatría). Reemplazan al PDF «(láminas del video)»: cada lámina se guarda a su tamaño nativo en `Láminas/L01.webp…` (WebP q80) y la nota las lista en orden. Una sección `## L7` por lámina (el ancla `[[{clase} (láminas)#L7]]` la cita), con sus minutos en el video, su título, la imagen, su texto OCR y, si los dos motores discrepan, la lista *Revisar a ojo*. No es el original del curso: las cifras se confirman en la imagen.
- **`tipo`:** `laminas-clase`. **`clase`:** nombre de la clase. **`video`:** enlace entre comillas al mp4.
- **`n_laminas`** (número), **`caja`** (texto «x0,y0,x1,y1» del área de la lámina en el fotograma), **`paso`** (número: segundos entre fotogramas), **`marco`** (casilla: `false` si se pasó `--sin-marco`), **`mascara_camara`** (casilla: `true` si al segmentar se enmascaró la cámara confirmada; sin la propiedad, `--comprobar` repite la detección sin máscara, que es como se generaron las notas anteriores al 2026-11-16), **`tolerancia_marco`** y **`min_muestras`** (números, solo si difieren del valor por omisión), **`tramos`** (texto «desde-hasta=x0,y0,x1,y1» en segundos, varios separados por «;»: caja propia de un tramo del video cuando el encuadre cambia; `caja` rige fuera de ellos; solo si se generó con `--tramo`), **`origen_caja`** (`automática`, `indicada` o `calibrada`), **`fusion`** (`construccion`, solo si se generó con esa regla; sin la propiedad vale `titulo`, la original). Son lo que lee `laminas_video.py --comprobar NOTA.md`, junto con la línea de minutos de cada sección.
- **`camara`:** forma, caja y si cae sobre la lámina; al generar queda «solo marcada»; `laminas_clase.py camara --auto` la tapa tras mirar la vista previa y deja «(tapada el FECHA en N láminas)» (decisión del 2026-11-15: tapar es irreversible, solo con aprobación). Si se decide dejarla a la vista, se escribe a mano «(sin tapar, aceptado el FECHA: motivo)»: así `laminas_control.py` da REVISAR y no FALLA a la cámara con rostro sin tapar (2026-11-17). **`ocr`:** lista de los motores usados. **`generado`:** fecha.
- **`calidad`:** el sello de la revisión a ojo (fecha y nota), seguido desde el 2026-11-17 de «· control automático: REVISAR en … ; sin comprobar: …» (lo que dio `laminas_control.py` al sellar); vacío hasta que se revisa el mosaico.

## Notas de flashcards
Notas con `tipo: flashcards`, en `Adjuntos/Flashcards/`. Reglas en [[00 Sistema/Procedimientos/Procedimiento flashcards]].
- **`tipo`:** `flashcards` (la nota de cada apunte); `propuesta de flashcards` (el archivo temporal de revisión, en `Adjuntos/Flashcards/Propuestas/`).
- **`mazo`:** la primera carpeta de la nota, sin la numeración inicial; en Anki va como `<raíz>::{mazo}`. No es una lista cerrada: sale de la carpeta del apunte. Por ejemplo, `Cardiología/…` → `Cardiología`.
- **`n_tarjetas`:** número entero de tarjetas activas de la nota; un cloze cuenta como una y las retiradas no cuentan.
- **Formato de cada tarjeta:** `básica`, `inversa`, `cloze`.
- **`Suspendida`** (viñeta de la tarjeta): solo `sí`; sin la viñeta, la tarjeta está activa.
- **Familias de etiquetas en Anki:** `carpeta::`, `especialidad::`, `tema::`, `articulo::`, `concepto::`, `nota::` (las calcula el script), `origen::` (`origen::sintesis`, `origen::externo` y `origen::anki`, esta última en las creadas en Anki; van en la viñeta *Etiquetas* de la tarjeta) y `estado::retirada` (la pone el script en las retiradas). Siempre en minúsculas, sin tildes y con guiones.

## Notas de reporte de NotebookLM
Notas con `tipo: reporte-notebooklm`, junto al PDF de origen (nombre `{nombre del PDF sin extensión} Reporte NLM.md`), con la salida de NotebookLM sin editar. Son material de orientación, no apuntes: las cifras se confirman contra el PDF antes de usarlas. Propiedades:
- **`formato`:** `briefing-doc`, `study-guide`, `blog-post` o `custom` (el formato pedido al CLI `notebooklm generate report`).
- **`idioma`:** código del idioma del reporte (`es`).
- **`fuente`:** enlace entre comillas al PDF, con su ruta en el vault. En el reporte de toda una carpeta (`{carpeta} Reporte NLM.md`, punto 3 del procedimiento), lista de enlaces, uno por PDF.
- **`ficha`:** enlace entre comillas a la ficha del PDF en `Adjuntos/Fichas de PDF/` (en el reporte de una carpeta, lista, una por PDF). La ficha enlaza de vuelta con la línea «Reporte NotebookLM». No se muestra en la nota (`.obsidian/snippets/ocultar-propiedades.css` la oculta en las notas que también tienen `fuente`): a la ficha se llega desde el PDF. Sigue en el YAML y en el panel lateral, porque `flashcards.py` arma con ella el citekey.
- **`notebook`:** título del notebook de NotebookLM (texto).
- **`generado`:** fecha de generación.

**En la ficha del PDF** (`tipo: ficha-pdf`) va la propiedad **`notebooklm`**: lista de enlaces entre comillas a los reportes de ese PDF (`"[[ruta/… Reporte NLM]]"`) y a sus apuntes de audio (`"[[ruta/… Audio NLM.m4a]]"`, siempre `.m4a`; ver el punto 7 del [[00 Sistema/Procedimientos/Procedimiento reporte NotebookLM|procedimiento]]), en orden de creación. En el cuerpo de la ficha, cada reporte lleva la línea «Reporte NotebookLM» y cada audio, «Apunte de audio NotebookLM». La agrega el asistente al guardar un reporte; `fichas_pdf.py` la conserva al regenerar la ficha.

## Esquemas
Diagramas e ilustraciones en `Adjuntos/Esquemas/`, nombrados `{tema} - {esquema}`. **Mermaid para diagramas** (flujos, algoritmos, relaciones causales, líneas de tiempo) y **SVG para ilustraciones** (formas, ejes, curvas). Ambos son texto: entran en git y se pueden regenerar. Herramienta: `esquemas.py` (ver [[00 Sistema/Scripts/Scripts|Scripts]]).
- **Mermaid:** nota `.md` con `tipo: esquema`, `formato: mermaid`, `tema` y `fuente` (enlace entre comillas al PDF), un solo bloque `mermaid` y debajo la línea «*Fuente: …, página*».
- **SVG:** archivo `.svg` sin propiedades; el pie de fuente va dentro del dibujo («Fuente: autor año, revista, página»). Las curvas se generan con `esquemas.py curva` desde un JSON en `Adjuntos/Esquemas/Especificaciones/` (mismo nombre que el SVG).
- **Fidelidad:** cada número del esquema sale del PDF; lo que dibuja el asistente y no está en el artículo (tamaños relativos, forma exacta de una curva) se rotula «ilustrativo» o «interpretación». Un esquema se enlaza solo después de verlo renderizado (`esquemas.py renderizar`).
- **Incrustar:** `![[Adjuntos/Esquemas/{tema} - {esquema}.svg]]` (o `.md` para Mermaid) en la nota, en el lugar del esquema ASCII que reemplaza (`esquemas.py incrustar --reemplazar`) o bajo `## Esquemas` si es un conjunto. En los reportes NotebookLM el reemplazo del ASCII es automático.
- **En la ficha del PDF** (`tipo: ficha-pdf`) va la propiedad **`esquemas`**: lista de enlaces entre comillas a los esquemas de ese PDF. La agrega `esquemas.py ficha`; `fichas_pdf.py` la conserva al regenerar la ficha.
- `formato: comparacion` se usó solo en la nota del piloto.
- **Las tablas no son esquemas:** una tabla ASCII (`+---+`, filas con `|`) o un bloque de barras que compara cifras se convierte en **tabla Markdown** dentro del reporte, con su línea de fuente: sin archivo en `Adjuntos/Esquemas/` y sin tocar la propiedad `esquemas` de la ficha.

## Notas de destacados de PDF
Notas con `tipo: destacados`, en `Adjuntos/Destacados/` (nombre `{nombre de la ficha sin « Ficha»} Destacados.md`, o el del PDF si no tiene ficha), donde el plugin `destacados-pdf` pega cada destacado de PDF++ de ese PDF (ver [[00 Sistema/Scripts/Scripts|Scripts]]). Son el material de lectura del usuario: el texto copiado del PDF con su enlace, sobre el que toma sus apuntes. PDF++ pinta el destacado en el PDF a partir de ese enlace; el PDF no se modifica. Las propiedades las escribe el plugin al crear la nota:
- **`fuente`:** enlace entre comillas al PDF, con su ruta en el vault.
- **`ficha`:** enlace entre comillas a la ficha del PDF (solo si tiene ficha). No se muestra en la nota, como en los reportes de NotebookLM.
- **`creado`** (fecha).

**En la ficha del PDF** (`tipo: ficha-pdf`) va la propiedad **`destacados`** (texto): enlace entre comillas a la nota donde se pegan los destacados de ese PDF, que puede ser la nota de `Adjuntos/Destacados/` u otra que el usuario eligió (por ejemplo, su apunte). La escribe el plugin con el primer destacado o con el comando «Cambiar la nota de destacados de este PDF»; `fichas_pdf.py` la conserva al regenerar la ficha. Un PDF sin ficha que eligió otra nota guarda el vínculo en el `data.json` del plugin.

## Uso en Bases
Archivos en `00 Sistema/Bases/`:
- **`Apuntes.base`** (2026-11-14): los apuntes del vault (`tipo` `articulo`, `clase`, `manual` y `reporte-notebooklm`, fuera de `00 Sistema/`). Vistas *Todos los apuntes* (agrupados por tipo, con curso o área, fecha y flashcards), *Control de estudio* (por curso o rotación: primero los apuntes sin estudiar y luego los que llevan más días sin repasar; la fecha se escribe en la misma tabla), *Artículos*, *Matriz - Ensayos y Cohortes*, *Matriz - Revisiones y Seminarios* y *Enlazan esta nota*.
- **Vista *Enlazan esta nota*:** se incrusta en cada nota de concepto (`![[00 Sistema/Bases/Apuntes.base#Enlazan esta nota]]`, sección *Artículos que lo enlazan*) y muestra los apuntes que enlazan la nota (`file.hasLink(this.file)`). Reemplaza a `Artículos por concepto.base` y sus vistas *Desenlace*, *Intervención* y *General*: ya no se usan `tipo_concepto` ni `valor_tipo_estudio` para elegir la vista. Abierta fuera de un concepto, la vista queda vacía.
- **`Bibliografía.base`** (2026-11-14): el gestor bibliográfico. Fichas de PDF (`tipo: ficha-pdf`) de artículos, guías, protocolos, libros y capítulos; las docentes (láminas y material de clase) quedan fuera. Cada fila enlaza al PDF («Autor Año»), a su ficha y al apunte si lo tiene. Vistas *Toda la bibliografía*, *Artículos* (con las métricas de OpenAlex), *Guías y protocolos*, *Libros y capítulos*, *Por revista*, *Por autor*, *Por año*, *Por tema* (`tema_openalex`), *Ensayos clínicos*, *Editorial, comentarios, erratas y suplementario* (`editorial`, `comentarios`, `cartas`, `errata` y `suplementario`, de `relaciones_fichas.py`), *Abstracts y conclusiones* (columna `conclusion_abstract` y enlace a la sección `## Abstract` de la ficha, que se muestra al pasar el cursor) y *Seguimiento de lectura* (agrupada por `estado_lectura`, con los días desde la última revisión).
- **`Salud del vault.base`** (2026-11-14): listas de trabajo para mantener el vault, pensadas para el usuario y para un agente (`obsidian base:query path="00 Sistema/Bases/Salud del vault.base" view="…" format=paths`). Incluye todas las fichas de PDF, también las docentes. Cada vista y lo que la resuelve:
  | Vista | Qué lista | Se resuelve con |
  |---|---|---|
  | *Problemas de fichas de PDF* | Toda ficha con al menos uno de los problemas de abajo; la columna *Problemas* dice cuáles | La vista de cada problema |
  | *PDF no encontrado* | El enlace `pdf` no lleva a ningún archivo (el PDF se movió fuera de Obsidian o se borró) | Buscar el PDF; si no existe, la ficha va a la papelera |
  | *Repetidos* | `estado_nombre: duplicado-sin-renombrar`, agrupados por `grupo_articulo` | `carpeta_clase.py duplicado` y `papelera` (regla 10 del procedimiento de carpeta de clase) |
  | *Sin normalizar* | Fichas no docentes con `estado_nombre: original` | Skill `normalizar-pdf` |
  | *Datos incompletos* | Fichas no docentes sin año o sin primer autor, y artículos sin DOI ni PMID | Skill `normalizar-pdf` (o `agregar-articulo` si hay que identificarlo) |
  | *Sin abstract* | Artículos con PMID sin `conclusion_abstract` (incluye los que ninguna fuente tiene: la ficha lo dice en su sección `## Abstract`) | `abstracts_fichas.py` |
  | *Sin OpenAlex* | Fichas con DOI sin `openalex` | `referencias_fichas.py` |
  | *Retractados* | `retractado: true` | Revisar los apuntes que lo citan (`00 Sistema/Registros/Retractados.md`) |

  En las fórmulas, una propiedad que falta se pregunta con `if(prop, false, true)`: `!prop` no la detecta (comprobado el 2026-11-14: las vistas *Sin abstract* y *Sin OpenAlex* daban 0 contra 329 y 6).
- **`Flashcards.base`**: vistas *Notas de flashcards* (agrupadas por `mazo`) y *Artículos y sus flashcards* (cada artículo con sus notas de flashcards, agrupados por si las tiene). Reglas en [[00 Sistema/Procedimientos/Procedimiento flashcards]], punto 8.
- **`Clases.base`** (2026-11-14): una fila por clase (fichas `tipo: estado-clase`), agrupadas por `grupo_curso` (Curso › módulo) y ordenadas por `orden_curso`. Columnas: clase, video, mp3, transcripción, apunte, láminas (la nota de láminas; mientras no se migre, «PDF del video (por migrar)»), PDF (el del curso o el regenerado), material complementario y fecha de actualización. Vistas *Clases*, *Con apunte* y *Sin apunte*. Lo pendiente de procesar (compresión, mp3, transcripción, láminas sin sello) y las carpetas que no cumplen están en `Salud del vault.base` (vistas *Clases con pendientes* y *Carpetas de clase que no cumplen*).

Reglas comprobadas al armar las bases (2026-10-17):
- **"Contiene" sobre una propiedad con enlace busca solo en la ruta de la nota de concepto, no en el texto visible.** Para buscar en el texto (por ejemplo "30 días"), filtrar por las fórmulas *Desenlace primario (texto, para filtrar)* y *Desenlaces secundarios (texto, para filtrar)*, que están en minúscula: escribir el valor en minúscula.
- **"Contiene" sobre una lista exige el elemento completo.** `tipo_estudio` y `especialidad` funcionan porque cada valor es exacto (de este vocabulario); en `desenlaces_secundarios` usar la fórmula de texto.
- **Ordenar:** la columna por la que se ordena debe estar visible en la vista.
- **Enlaces en propiedades:** el valor completo debe ser el enlace (`[[Conceptos/Nota|texto visible]]`); un enlace seguido de texto no se reconoce.
- **Dataview no respeta los archivos excluidos:** en consultas Dataview agregar `FROM -"00 Sistema"`. Bases sí los respeta.

## Historial de versiones
- **Versión 43** (2026-12-27): propiedad `resumen_claude` de las fichas de PDF, que muestra el plugin `explorador-articulos`.
- **Versión publicada** (2026-12-21): primera versión de vault-apuntes, derivada de un vault personal de residencia; el historial previo no se incluye.
