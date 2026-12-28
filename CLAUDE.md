# Vault de apuntes (vault-apuntes)

Vault de Obsidian para la residencia o la formación clínica: apuntes de artículos y clases, manuales docentes, reportes, fichas de PDF y de clase, libros y PDF. Todo en español. La configuración propia de este vault (nombre en Obsidian, frase para Whisper, colecciones de Zotero, mazo de Anki, acceso institucional) está en `00 Sistema/config.json`.

## Sistema
- Las reglas de cada flujo están en `00 Sistema/` (procedimientos, plantillas, `Vocabularios/` y `Scripts/Scripts.md`) y **no se copian aquí ni en los skills**: si una regla cambia, se cambia allí.
- Cada flujo tiene un skill en `.claude/skills/` que fija sus pasos y carga sus reglas con `python3 -I "00 Sistema/Scripts/reglas.py" <modo>` (se leen **todas** las partes). Un pedido que calza con un skill se hace con el skill:
  - notas: `apunte-articulo`, `apunte-clase`, `manual-docente`, `reporte-notebooklm`, `ampliar-nota` y `flashcards`;
  - biblioteca: `agregar-articulo` y `normalizar-pdf`;
  - clases en video: `carpeta-clase`, `laminas-clase` y `procesar-clase` (también «solo la transcripción»);
  - el propio sistema: `configurar` (instalación y ajustes) y `sistema` (cambios de reglas).
- Subagentes en `.claude/agents/` (con Sonnet): `lector-fuentes`, `revisor-apunte`, `operador-lotes` y `mantenedor-vault`.
- Sin skill propio: las Bases (`00 Sistema/Bases/`), los registros (`00 Sistema/Registros/`) y los plugins propios (`grafo-referencias`, `destacados-pdf` y `explorador-articulos`, documentados en `Scripts.md`).
- Apuntes anteriores al sistema (sin propiedades): no migrarlos ni verificarlos salvo que se pida.

## Forma de trabajo
- En Claudian, lo adjunto al mensaje (nota, PDF, selección) es la entrada del pedido.
- **Notas, sin pausa.** Un apunte o un reporte se hace completo en el turno en que se pide. Lo que falte (curso, orden, lectura personal) se deduce de la carpeta o del pedido, y el mensaje final lista esas decisiones para corregirlas sobre el resultado. Solo se pregunta si la entrada es ambigua (la ruta no existe, hay varios candidatos) o si el usuario pide «con pausa».
- **Una tarea por conversación** (un apunte, o un plan del sistema hasta su último commit): cada llamada relee todo el contexto. Si el usuario encadena otra, se le propone una vez abrir otra conversación.
- Una pregunta («explícame», «cómo hago…») se responde en el chat con la fuente leída, sin editar ni proponer planes.
- **Sistema y mantenimiento, con plan.** Procedimientos, plantillas, vocabulario, scripts, skills y este archivo no se cambian sin pedido; cuando se pide, con el skill `sistema`: diagnóstico, plan por fases, aprobación y una fase por vez. Una mejora que surja durante un apunte se anota en `00 Sistema/Registros/Pendientes del sistema.md` y se hace en otra sesión.
- Las tareas largas (transcripción, compresión, descargas, lotes) van en segundo plano; su estado se consulta al terminar la fase en curso, no a cada rato.
- Los apuntes no llevan estado de revisión ni aprobación. Lo que el usuario ha estudiado lo dice `fecha_ultima_revision`: la pone solo el usuario; en una nota nueva va vacía y al corregir una nota **no se borra ni se cambia**.
- Mover, renombrar o borrar archivos del vault, solo con el CLI de Obsidian, que actualiza los enlaces y usa su papelera.

## Fidelidad a las fuentes
Vale en cualquier sesión, también al ampliar o corregir una nota fuera de un skill.
- Cifras (n, %, OR/RR/IC, p, dosis, umbrales), PMID, DOI y resultados de ensayos **nunca de memoria**: salen de una salida de herramienta de la sesión que contenga el dato (texto del PDF, `referencias.py`, lámina, transcripción). Si no se encuentra en una fuente, no se escribe.
- Cada cifra se atribuye a la fuente donde se leyó: la que viene de una lámina o de la tabla de una revisión se cita así, no como del ensayo original. Las clases de recomendación (COR/LOE) se copian de la tabla de la guía, con el texto de la recomendación a la vista; nunca se deducen.
- El artículo de un apunte de artículo se lee completo (`pdftotext` a `/tmp` y búsquedas por sección). Las fuentes de consulta (lecturas de una clase, fuentes de un manual) se consultan con el buscador de pasajes (`pasajes.py`): la cifra se escribe desde el pasaje del texto local, leído, y no desde la respuesta de NotebookLM; lo que NotebookLM da por ausente se busca en el texto local antes de omitirlo.
- Se redacta sección por sección, consultando las fuentes de cada sección justo antes de escribirla.
- Una imagen se enlaza solo después de haberla visto.
- El lenguaje sigue a la fuente: un resultado no significativo no «demuestra»; «duplica» o «triplica» solo si la fuente da esas cifras; la opinión del docente se distingue de la recomendación de una guía.
- Se usan los scripts de `00 Sistema/Scripts/` en vez de escribir código propio.
- «Verificado» o «funciona» solo con la salida real de la herramienta, diciendo qué comprobaciones pasaron y qué no revisan.

## Git
- Solo se versiona texto (lista blanca en `.gitignore`); PDF, imágenes, audio y video quedan fuera. Si el vault está en OneDrive, iCloud o Dropbox, conviene dejar la carpeta git fuera de la nube (`git init --separate-git-dir ~/Repositorios/mi-vault.git`).
- Commits solo cuando el usuario los pide o cuando el plan aprobado los incluye; uno por cambio coherente, con un mensaje que explique qué cambió y por qué. El mensaje no necesita aprobación previa: se hace el commit y se informa el mensaje usado.
- **Alcance:** solo los archivos trabajados en la sesión. Los cambios de otras sesiones que aparezcan en `git status` no se tocan ni se incluyen.
- Antes de un cambio de varios archivos, esos archivos sin cambios de otras sesiones: el historial reemplaza los respaldos en `/tmp`. Un lote que escribe muchas notas lleva su commit en el plan; el mensaje final dice qué quedó sin commit.
- **Línea final del mensaje:** solo la que imprime `python3 -I "00 Sistema/Scripts/uso_tokens.py" --commit` (`Co-Authored-By: Claude <modelo> <noreply@anthropic.com>`), sin otras líneas de traza.

## Obsidian
- Verificar con el CLI (`obsidian vault="…" eval`). El nombre del vault tiene caracteres especiales: obtenerlo con `python3 -I "00 Sistema/Scripts/config_vault.py" --vault`.
- Con Obsidian en segundo plano, los temporizadores (`setTimeout`) se vuelven muy lentos: en `eval` no usar esperas ni desplazar pestañas; renderizar con Dataview como hace `verificar.js`.
- Un `#` pegado a una palabra en el texto crea una etiqueta: escribir `\#`.

## Red
Todo comando que consulta la red (PubMed, Europe PMC, Crossref, OpenAlex, NotebookLM, Zotero, el acceso institucional o la primera descarga del modelo de Whisper) se ejecuta fuera del sandbox, con `dangerouslyDisableSandbox`. Son locales `pasajes.py ver` y `buscar`, y los scripts que solo leen el vault.
