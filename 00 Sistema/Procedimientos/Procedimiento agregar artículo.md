---
tipo: sistema
estado: vigente
---
# Procedimiento: agregar artículo

> [!note] Uso
> Agregar al vault un artículo que **todavía no está**, desde un enlace, un DOI, PMID o PMCID, su título o un PDF ya bajado: queda con el nombre `Año_Revista_Autor_Título.pdf` en la carpeta de su futuro apunte, con su ficha y en Zotero. Los PDF que ya están en el vault se ordenan con el [[00 Sistema/Procedimientos/Procedimiento normalizar PDF|Procedimiento normalizar PDF]]. Lo hace `agregar_articulo.py`; la búsqueda previa, `buscar_articulos.py` ([[00 Sistema/Scripts/Scripts|Scripts.md]]). Versión 7, 2026-12-14.

## 0. Buscar (si el pedido es un tema, no un artículo)
- `buscar_articulos.py "<consulta>"` busca en PubMed y marca cada resultado: **✓ en el vault** (enlace a su ficha), **en Zotero** (con o sin PDF) o **✗ no está**. La consulta va en inglés o con la sintaxis de PubMed; los filtros (`--tipo rct,meta,sistematica,revision,guia`, `--desde`, `--hasta`, `--gratis`, `--orden fecha`, `--max`) se deducen del pedido («ensayos de los últimos 5 años» → `--tipo rct --desde <año>`).
- Al usuario se le muestra la lista tal como sale (número, autor, año, revista, tipo, PMID, título y dónde está), sin resumirla ni reordenarla: el orden es el de PubMed. Un abstract, solo si lo pide (`--abstract 3,5`, de la última búsqueda); sus cifras no se copian a ninguna nota desde aquí.
- Con los números que el usuario elija, cada artículo sigue desde el punto 1 con su PMID. Elegir **no** lo hace el asistente: la búsqueda no agrega nada por sí sola.

## 1. Entrada
- **Qué se acepta:** URL (PubMed, PMC, doi.org, la página del artículo en la revista), DOI, PMID, PMCID, el título entre comillas o un PDF bajado (`--pdf`). Un artículo por vez; para varios, el script se corre una vez por cada uno en la misma sesión.
- **Carpeta:** la del futuro apunte, dentro del vault, y debe existir. Si el pedido no la da y no se deduce de la conversación (la nota abierta, la carpeta mencionada), se pregunta: no hay carpeta por omisión.
- **Red:** el script consulta PubMed, Crossref, Europe PMC, OpenAlex y PMC; se ejecuta con acceso a la red, fuera del sandbox.

## 2. Propuesta
`agregar_articulo.py <entrada> --carpeta "<carpeta>"`, sin `--ejecutar`: identifica el artículo, busca su DOI y su PMID en las fichas, baja el PDF a `/tmp/agregar_articulo/` y propone el nombre. No escribe en el vault. Según lo que informe:
- **Ya está** (tiene ficha): se informa dónde y no se agrega. Otra copia en otra carpeta, solo si el usuario la pide (`--permitir-duplicado`).
- **`LISTO`:** se aplica (punto 3) sin preguntar. Incluye el PDF publicado en línea antes del ejemplar cuando PubMed y Crossref dan el mismo año del ejemplar: el nombre lleva ese año (regla de [[00 Sistema/Vocabularios/Siglas de revistas|Siglas de revistas]] y de `nombre_pdf.py`) y el script lo informa.
- **Guía** (PubMed la tipifica como `Practice Guideline`/`Guideline`): el script la nombra `Año_Sociedad_Título.pdf` y crea la ficha con `categoria: guia`; informa la sociedad propuesta, que se corrige con `--sociedad SIGLA` (o `--como-articulo` si no es una guía). Para dejar la etiqueta `revisar` en la ficha, `--etiqueta revisar` (no `property:set … type=list`).
- **`REVISAR`:** se muestran los avisos al usuario y se aplica con `--aceptar` solo si los aprueba. Si el problema es el autor (un grupo sin nombre corto, un apellido mal leído), el usuario da el correcto y se repite con `--autor NOMBRE --aceptar`; un grupo con nombre propio reconocible se agrega además a la tabla *Grupos de autores* de [[00 Sistema/Vocabularios/Siglas de revistas|Siglas de revistas]], para los próximos.
- **Manuscrito aceptado** (`REVISAR`, aviso «parece el manuscrito aceptado…»): el PDF es del artículo, pero no la versión final de la revista. Se le dice al usuario y, si lo aprueba, se aplica con `--aceptar` y se agrega a mano en el cuerpo de la ficha `- **Versión:** manuscrito aceptado, no la versión final de la revista`. Los protocolos, apéndices y suplementos se rechazan: no se fuerzan.
- **`SIGLA_FALTA`:** el script propone una sigla con las reglas de *Cómo se asigna una sigla* del glosario. **Toda sigla nueva la aprueba el usuario antes de usarla**: se le muestra la propuesta (y la alternativa) y, con su respuesta, se repite con `--sigla <SIGLA>`, que agrega la fila al glosario como aprobada y sigue. Si el script no propone (revista en español, la abreviatura ya es sigla de otra revista), la elige el usuario.
- **`SIGLA_NO_APROBADA`:** la sigla está en el glosario pero sin aprobar; se pregunta al usuario y, si la aprueba, se marca «sí» en el glosario y se repite.
- **Sin PDF:** el artículo no está en acceso abierto ni en Zotero. Entonces, si está configurado en `config.json`, el script prueba el **acceso institucional** (ego-browser con la sesión de tu institución; si venció, anota el artículo en la cola, abre la ventana de inicio de sesión y espera a que entres para seguir solo; con `--sin-espera` solo lo anota), que suele pasar sin verificación (la guía ILTS/LICAGE de Am J Transplant, bloqueada por CAPTCHA en doi.org, bajó así); `--sin-institucional` lo apaga. Que se pueda leer gratis en PMC o en la revista no basta: si no tiene licencia abierta, PMC, Europe PMC y las revistas bloquean las descargas automáticas, y el script **no** evade esos bloqueos: no se presenta como otro navegador ni resuelve verificaciones anti-robot (CAPTCHA, «no soy un robot»), tampoco si el usuario lo pide. Si aun así no hay PDF, se repite con **`--navegador`** en segundo plano: ego-browser abre el artículo (la página de PMC si tiene PMCID; si no, doi.org) y hace lo que haría el usuario (cierra el aviso de cookies, pulsa «PDF», guarda la descarga o el visor). Si aparece una verificación, cede el control y avisa (notificación y línea ⚠ en la salida): el usuario la marca y devuelve el control al agente, y el script sigue solo; o el usuario descarga el PDF y el script lo toma de `~/Downloads`. En el chat se le avisa al lanzar el comando que quizá deba marcar una verificación. Si prefiere, baja el PDF por su cuenta y se repite con `--pdf <ruta>`.
- **URL no resuelta** (la URL no trae el DOI ni el título, como las de JAMA, y la página bloquea al script): se repite con el título del artículo entre comillas o con su DOI.
- **`COLISION` o `SIN_METADATOS`:** se informa; no se fuerza.

## 3. Aplicar
1. El mismo comando con `--ejecutar` (y `--aceptar`, `--autor` o `--sigla` si correspondió): copia el PDF sin sobrescribir, crea la ficha (`estado_nombre: normalizado`) con el abstract oficial al final, en una sección `## Abstract`, y su conclusión en la propiedad `conclusion_abstract` si el abstract tiene secciones (`abstracts_fichas.py`; si no hay abstract, la sección lo dice), y agrega el artículo a la colección de Zotero de la carpeta (`<zotero.coleccion_raiz>/<carpeta>`), sin adjuntar el PDF. Su verificación (PDF en disco, huella igual a la de la ficha, archivo visto por Obsidian, Zotero) se copia al mensaje final. Si Zotero está cerrado, el artículo queda sin agregar y se dice.
2. **Citas en el lector:** `enlaces_pdf.py "<pdf nuevo>"` da el veredicto de PDF++ ([[00 Sistema/Procedimientos/Procedimiento normalizar PDF|Procedimiento normalizar PDF]], punto 2). La reparación con `enlazar_citas.py` solo si el usuario la pide.
3. **Índice en el lector:** `uv run -q --with pymupdf4llm python -I "00 Sistema/Scripts/indice_pdf.py" escribir "<pdf nuevo>"`, después de la reparación de citas si la hubo ([[00 Sistema/Procedimientos/Procedimiento normalizar PDF|Procedimiento normalizar PDF]], punto 2): agrega el índice si el PDF no lo trae y actualiza la huella en la ficha.
4. **Git:** quedan la ficha nueva, `00 Sistema/Datos/indices_pdf.csv` si se escribió el índice y, si se agregó una sigla, el glosario. Sin commit salvo que el usuario lo pida.

## 4. Mensaje final
Por artículo: el estado, la ruta del PDF y el enlace a su ficha, la fuente del PDF, la colección de Zotero, la verificación y el veredicto del índice copiados de la salida; lo que se decidió (sigla aprobada, `--aceptar`) y lo que queda pendiente (sin PDF, URL no resuelta), con lo que tiene que hacer el usuario. No se comprueba a mano la portada del PDF: lo compara `nombre_pdf.py` (título en el texto del PDF).

## Historial de versiones
- **2026-12-27:** punto 2, *Manuscrito aceptado*: un manuscrito con más páginas que el artículo publicado queda en `REVISAR` en vez de rechazarse.
- **Versión publicada** (2026-12-21): primera versión de vault-apuntes, derivada de un vault personal de residencia; el historial previo no se incluye.
