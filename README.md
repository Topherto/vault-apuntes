# vault-apuntes

Sistema para armar un vault de Obsidian de apuntes médicos (artículos, clases grabadas, manuales docentes y flashcards) que **Claude Code** mantiene siguiendo reglas escritas: procedimientos, plantillas, vocabularios y scripts. Nació en una residencia de especialidad y se publica aquí sin contenido: trae el sistema, no los apuntes.

Todo está en español.

## Qué hace

| Pedido a Claude | Skill | Qué deja |
|---|---|---|
| «agrega este DOI/PMID/enlace» | `agregar-articulo` | PDF con nombre `Año_Revista_Autor_Título.pdf`, su ficha y (opcional) el ítem en Zotero |
| «normaliza este PDF» | `normalizar-pdf` | nombre estándar, ficha, índice y citas/figuras enlazadas en el lector PDF++ |
| «haz el apunte de este artículo» | `apunte-articulo` | apunte con plantilla según el tipo de documento, cifras verificadas contra el PDF |
| «ordena la carpeta de esta clase» | `carpeta-clase` | carpeta estándar, video comprimido (x265), mp3 y ficha de clase |
| «saca las láminas de esta clase» | `laminas-clase` | láminas del video en WebP con OCR, control automático y cámara del docente tapada |
| «transcribe esta clase» | `procesar-clase` | transcripción con Whisper y marcas de tiempo |
| «haz el apunte de esta clase» | `apunte-clase` | apunte desde láminas, transcripción y lecturas |
| «manual docente de esta carpeta» | `manual-docente` | capítulo formativo con figuras, diagramas y algoritmos |
| «reporte de este PDF con NotebookLM» | `reporte-notebooklm` | briefing doc junto al PDF |
| «propón flashcards de este apunte» | `flashcards` | tarjetas en Markdown, sincronizables con Anki |
| «configura el vault» | `configurar` | dependencias, Obsidian, plugins y ajustes, paso a paso |
| «mejora el flujo de…» | `sistema` | cambio del propio sistema con plan por fases |

Las reglas viven en `00 Sistema/` y los skills (`.claude/skills/`) las cargan con `reglas.py` antes de trabajar. La regla central (en `CLAUDE.md`): **ninguna cifra, dosis, PMID o resultado se escribe de memoria**; sale de una fuente leída en la sesión.

## Requisitos

- **macOS** (Apple Silicon o Intel). Varios scripts usan el OCR de Vision y comandos de macOS; en Linux o Windows partes del sistema no funcionan.
- [Homebrew](https://brew.sh), y con él: `brew install python uv ffmpeg poppler`.
- [Obsidian](https://obsidian.md) 1.12 o posterior, con el **CLI activado**: Ajustes → General → Interfaz de línea de comandos, y registrar el CLI (agrega `obsidian` al PATH; reinicia la terminal). Los scripts lo usan para mover archivos sin romper enlaces y para verificar notas. Ver la [ayuda del CLI](https://obsidian.md/help/cli).
- [Claude Code](https://code.claude.com/docs) con una cuenta de Claude.
- **Whisper** para transcribir: `uv tool install openai-whisper`. La primera transcripción baja el modelo (`large-v3-turbo`, ~1,6 GB).
- Plugins de la comunidad de Obsidian: **Dataview** y **PDF++** (necesarios); Colored Tags, Editing Toolbar, Image Toolkit, Notebook Navigator y Surfing (opcionales). Los plugins propios `grafo-referencias`, `destacados-pdf` y `explorador-articulos` (carpetas con los datos y el resumen de cada artículo) ya vienen en `.obsidian/plugins/`.

Opcionales:
- **Zotero** + `uv tool install "zotero-mcp-server==0.15.1"` (da `zotero-cli`): agrega cada artículo a una colección que refleja la carpeta.
- **NotebookLM** (`uv tool install notebooklm-py`, luego `notebooklm login`): reportes y buscador de pasajes en las lecturas de una clase.
- **Anki** con AnkiConnect: sincronización de flashcards.
- **ego-browser**: acceso institucional y descarga de PDF con navegador.

## Instalación

### Guiada (recomendada)

Con [Claude Code](https://code.claude.com/docs) instalado, ábrelo en la carpeta donde quieras guardar tu vault (por ejemplo, `Documentos`) y pega esto:

```text
Instala y configura el vault de apuntes de https://github.com/Topherto/vault-apuntes
1. Clónalo aquí, en una carpeta nueva llamada «Mi vault».
2. Lee «Mi vault/.claude/skills/configurar/SKILL.md» y síguelo paso a paso, trabajando dentro de esa carpeta.
Pregúntame lo necesario, muéstrame el plan antes de instalar algo y avísame qué debo hacer yo.
```

Claude revisa tu equipo, pregunta para qué usarás el vault, instala solo lo que apruebes y te dice qué pulsar en Obsidian. Las contraseñas las escribes siempre tú. Si ya lo clonaste, abre Claude Code en la carpeta del vault y escribe `/configurar`; sirve también para seguir donde quedaste o activar algo después (`/configurar zotero`).

### A mano

```bash
git clone https://github.com/Topherto/vault-apuntes.git "Mi vault"
cd "Mi vault"
./instalar.sh
```

`instalar.sh` crea las carpetas estándar y dice qué dependencias faltan (no instala nada por su cuenta). Luego:

1. Abre la carpeta como vault en Obsidian («Abrir carpeta como bóveda»). Obsidian pregunta si confías en el autor, porque el vault trae tres plugins propios (`.obsidian/plugins/`, puedes leer su código): «Confiar en el autor y activar complementos» los activa. Luego instala y activa Dataview y PDF++ en Ajustes → Complementos de la comunidad, corre `python3 -I "00 Sistema/Scripts/parchear_pdfplus.py"` (corrige las vistas previas de citas de PDF++) y reinicia Obsidian. Al volver a correr `./instalar.sh` debe mostrar el nombre del vault.
2. Edita `00 Sistema/config.json` solo si lo necesitas: todo trae valores por omisión (ver abajo).
3. En la carpeta del vault, ejecuta `claude` y empieza por `Inicio.md`. Claude Code pedirá permiso para correr los scripts: acepta los de `00 Sistema/Scripts/`, o permítelos de una vez con la regla `Bash(python3 -I "00 Sistema/Scripts/*)` en `permissions.allow` de `.claude/settings.local.json`.

**Si tu vault está en OneDrive, iCloud o Dropbox:** deja la carpeta git fuera de la nube (`git init --separate-git-dir ~/Repositorios/mi-vault.git`) y también la de respaldos. El `.gitignore` versiona solo texto: los PDF, imágenes y videos nunca entran a git.

## Configuración (`00 Sistema/config.json`)

| Clave | Para qué |
|---|---|
| `vault.nombre_obsidian` | nombre del vault como lo lista `obsidian vaults`; vacío = el nombre de la carpeta |
| `transcripcion.vocabulario` | frase que orienta a Whisper, p. ej. «Clase de cardiología en español de México.» |
| `zotero.coleccion_raiz` | colección raíz en Zotero |
| `anki.mazo_raiz` | mazo raíz en Anki (y prefijo de los tipos de nota) |
| `red.identificador` | nombre de la herramienta que se envía a PubMed y OpenAlex (sin datos personales) |
| `respaldos` | carpeta de respaldos de láminas y PDF originales, fuera del vault |
| `institucional` | acceso con la suscripción de tu institución vía OpenAthens (abajo) |

`python3 -I "00 Sistema/Scripts/config_vault.py"` muestra la configuración efectiva y si encuentra el vault en Obsidian; con `--poner anki.mazo_raiz="Residencia"` cambia un valor sin editar el archivo.

### Acceso institucional (opcional)

Si tu universidad u hospital entra a las revistas por **OpenAthens**, el sistema puede bajar los PDF de pago con tu sesión:

```json
"institucional": {
  "activo": true,
  "nombre": "Universidad Ejemplo",
  "openathens_redirector": "https://go.openathens.net/redirector/ejemplo.edu?url=",
  "texto_reconocimiento": "UNIVERSIDAD EJEMPLO",
  "pagina_prueba": "https://www.sciencedirect.com/science/article/pii/<un artículo de pago>"
}
```

El redirector te lo da el portal de tu biblioteca. Luego: `python3 -I "00 Sistema/Scripts/institucional.py" --iniciar-sesion` (inicias sesión a mano en la ventana que se abre) y `--comprobar`. Cuando la sesión venza no hace falta repetirlo: al agregar un artículo se abre sola la ventana, y la descarga sigue cuando entras. Si no estás, el artículo queda en una cola (`--ver-cola`) y se baja la próxima vez que haya sesión. Si guardaste tu clave en el gestor de contraseñas de ego lite, puedes activar `ingreso_automatico` (con `opcion_ingreso` y `dominio_ingreso`) para que el sistema elija la cuenta y pulse «Ingresar» por ti; viene apagado, y conviene confirmar antes que tu institución lo permite. **El sistema nunca ve ni guarda tus credenciales.** Respeta las condiciones de tu biblioteca: es para los pocos artículos de un apunte, no para descargas masivas. Si tu institución usa EZproxy, hay que adaptar `institucional.js`.

## Estructura

El sistema solo fija tres carpetas; el resto lo organizas como quieras.

```
00 Sistema/   reglas: Procedimientos, Plantillas, Vocabularios, Bases, Scripts y config.json
Adjuntos/     lo que el sistema genera: fichas de PDF y de clase, transcripciones, flashcards, esquemas
Conceptos/    notas de concepto, que se van creando a medida que los apuntes relacionan conceptos
.claude/      skills y subagentes de Claude Code
CLAUDE.md     reglas generales para Claude en este vault
```

Tus apuntes van en las carpetas que tú crees, por curso, rotación, tema o como te acomode. Cada apunte vive junto a su fuente. Un ejemplo ficticio:

```
Cardiología/                          ← un curso o área (en Anki, el mazo «Cardiología»)
├── 2025_RevEj_Pérez_Título.pdf       ← un artículo: Año_Revista_Autor_Título.pdf (normalizar-pdf)
├── Título (Pérez 2025).md            ← su apunte (apunte-articulo), junto al PDF
└── 3. Electrocardiograma/            ← una clase grabada: «N. Nombre de la clase»
    ├── 3. Electrocardiograma.mp4     ← el video (comprimido por carpeta-clase)
    ├── 3. Electrocardiograma.mp3     ← el audio, para Whisper
    ├── Láminas/                      ← PDF de la presentación o láminas sacadas del video
    ├── Material complementario/      ← lecturas que la clase recomienda
    └── 3. Electrocardiograma.md      ← el apunte de clase (apunte-clase)
```

Las carpetas no se configuran: solo `00 Sistema/`, `Adjuntos/` y `Conceptos/` tienen nombre fijo, porque los scripts escriben ahí; no las renombres ni las muevas. En Anki, el mazo de cada apunte es su primera carpeta: si agrupas todo bajo una sola (por ejemplo `Residencia/Cardiología/…`), todo irá al mazo «Residencia».

## Personalizar

El sistema está pensado para cambiarse: pídele a Claude «mejora el flujo de…» y el skill `sistema` hará un diagnóstico y un plan por fases antes de tocar nada. Las mejoras que surgen mientras se hace un apunte se anotan en `00 Sistema/Registros/Pendientes del sistema.md`.

Los ejemplos clínicos de las plantillas y procedimientos vienen de una residencia de anestesiología; sirven igual para otra especialidad, y la lista de especialidades y subáreas de `Vocabulario de propiedades.md` se ajusta a la tuya.

## Aviso

Es una herramienta de estudio. Los apuntes que genera son resúmenes de fuentes y deben revisarse; no reemplazan el juicio clínico ni las guías vigentes. Respeta los derechos de autor de los PDF y videos que agregues: el sistema los guarda en tu equipo y no los publica.

## Licencia

[MIT](LICENSE).
