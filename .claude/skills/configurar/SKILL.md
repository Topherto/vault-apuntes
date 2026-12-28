---
name: configurar
description: Instala y configura este vault paso a paso en un equipo nuevo, o cambia su configuración (dependencias, Obsidian y sus plugins, Zotero, Anki, NotebookLM, acceso institucional, git). Usar con «configura el vault», «ayúdame a instalarlo» o «activa Zotero/Anki/el acceso institucional». No cambia las reglas del sistema (sistema) ni hace apuntes.
argument-hint: "[revisar | zotero | anki | notebooklm | institucional | git]"
---

# Configurar el vault

Argumentos recibidos: `$ARGUMENTS`

Lleva a quien instala el vault desde el repositorio recién clonado hasta el primer apunte. La persona puede no saber usar la terminal: los comandos los corre Claude y a ella se le pide solo lo que nadie más puede hacer, **un paso por vez**, en lenguaje simple y diciendo dónde pulsar. El detalle de cada pieza está en `README.md`.

- Con argumento, ir directo a ese punto (tras el paso 1). `revisar`: solo el paso 1 y el informe final, sin cambiar nada.
- Se puede interrumpir y repetir: el paso 1 dice qué falta y se sigue desde ahí. Lo que ya está bien no se toca ni se vuelve a preguntar.

## Límites
- **Contraseñas, claves y códigos** los escribe solo la persona, en la ventana del programa. No pedirlos en el chat, no leerlos ni guardarlos.
- **Nada se instala sin su sí** al plan del paso 3. No usar `sudo`: si algo lo necesita (Homebrew), darle el comando para su Terminal.
- La configuración se escribe solo con `config_vault.py --poner`; no editar `config.json` a mano.
- No preguntar la especialidad ni crear carpetas de cursos: cada persona las crea como quiera, y solo `00 Sistema/`, `Adjuntos/` y `Conceptos/` tienen nombre fijo.
- No ampliar los permisos de Claude Code: la regla opcional se le muestra y la agrega ella (paso 7).

## 1. Revisar
`./instalar.sh` desde la carpeta del vault, fuera del sandbox (`dangerouslyDisableSandbox`: consulta Obsidian). Crea las carpetas estándar y dice qué hay y qué falta; no instala nada. Si no es macOS, avisar que varias partes no funcionan (OCR, compresión, avisos) y preguntar si quiere seguir.

## 2. Preguntar
Una sola tanda, con `AskUserQuestion` si está disponible, y solo lo que el paso 1 no respondió:
1. **Para qué lo usará** (varias): artículos en PDF; clases grabadas; flashcards en Anki; reportes con NotebookLM.
2. **Zotero:** si lo usa y quiere que los artículos se agreguen ahí.
3. **Acceso institucional:** si su universidad u hospital entra a las revistas por OpenAthens. Si no sabe, dejarlo apagado: se puede activar después.
4. **Historial con git:** solo en su equipo (recomendado) o además en un repositorio **privado** suyo.

## 3. Plan
Mostrar en una lista corta lo que se instalará (qué es, para qué y el comando), lo que hará Claude y lo que hará la persona, y **esperar su aprobación**. Incluir solo lo que corresponde a sus respuestas:

| Uso | Necesita |
|---|---|
| Siempre | `python uv ffmpeg poppler` (Homebrew), Obsidian con su CLI, Dataview y PDF++ |
| Clases grabadas | Whisper; la primera transcripción baja ~1,6 GB |
| Zotero | la app Zotero y `zotero-cli` |
| Flashcards | la app Anki con el complemento AnkiConnect (código 2055492159) |
| NotebookLM | `notebooklm` y su inicio de sesión |
| Acceso institucional | ego-browser |

Los comandos exactos son los que imprime `instalar.sh`.

## 4. Dependencias
Con el plan aprobado, instalar lo que falta, fuera del sandbox y en segundo plano lo que tarde. Si falta Homebrew, darle el comando de https://brew.sh para su Terminal (pide su contraseña) y esperar. Un programa recién instalado puede no aparecer hasta abrir otra terminal: comprobarlo con su ruta (`/opt/homebrew/bin/…`, `~/.local/bin/…`) antes de darlo por fallido.

## 5. Obsidian
1. **La persona:** abrir Obsidian → «Abrir carpeta como bóveda» → elegir esta carpeta → «Confiar en el autor y activar complementos» (son los tres plugins propios, con su código en `.obsidian/plugins/`). Luego Ajustes → General → Interfaz de línea de comandos → activar y registrar. Esperar a que diga que está.
2. **Nombre:** `python3 -I "00 Sistema/Scripts/config_vault.py" --vault`. Si no lo encuentra, `obsidian vaults verbose`: si esta carpeta aparece con otro nombre, `--poner vault.nombre_obsidian="…"`. Dos bóvedas con el mismo nombre se confunden: que renombre una.
3. **Plugins de la comunidad:** `obsidian vault="<nombre>" plugin:install id=dataview enable` y lo mismo con `id=pdf-plus`. Si el CLI no puede, los instala ella en Ajustes → Complementos de la comunidad.
4. **Parche de PDF++** (vistas previas de citas): `python3 -I "00 Sistema/Scripts/parchear_pdfplus.py"` y después `obsidian vault="<nombre>" plugin:reload id=pdf-plus`.
5. **Comprobar:** `obsidian vault="<nombre>" plugins:enabled filter=community` debe listar `dataview`, `pdf-plus`, `grafo-referencias`, `destacados-pdf` y `explorador-articulos`.

## 6. Configuración
`python3 -I "00 Sistema/Scripts/config_vault.py" --poner clave=valor [clave=valor …]`. Todo trae valores por omisión; cambiar solo lo que corresponda:
- **Clases:** `transcripcion.vocabulario`, una frase con el idioma, el país y el tema de sus clases. Proponerla.
- **Zotero:** `zotero.coleccion_raiz`. Con Zotero abierto, Ajustes → Avanzado → permitir que otras aplicaciones se comuniquen con Zotero.
- **Anki:** `anki.mazo_raiz`. AnkiConnect lo instala ella (Herramientas → Complementos → Obtener complementos) y reinicia Anki. Comprobar con Anki abierto: `curl -s -m 5 localhost:8765 -d '{"action":"version","version":6}'`.
- **NotebookLM:** ella corre `notebooklm login` en su Terminal y entra con su cuenta.
- **Carpeta en la nube** (si `instalar.sh` avisa): sacar la carpeta git de ahí con `git init --separate-git-dir "$HOME/Repositorios/<nombre>.git"` (mueve el historial, no lo borra; antes, comprobar que ese destino no exista). `respaldos` también debe quedar fuera de la nube.
- **Acceso institucional:** el redirector, el texto de reconocimiento y la página de prueba se explican en *Acceso institucional* de `README.md`. El redirector lo da el portal de su biblioteca: no inventarlo. Luego `institucional.py --iniciar-sesion` (entra ella) y `--comprobar`. Dejar `ingreso_automatico` apagado salvo que lo pida.

**Git:** el clon apunta al repositorio de la plantilla, que no es de ella. Cambiarle el nombre, para no intentar subir ahí sus apuntes: `git remote rename origin plantilla && git branch --unset-upstream`. Si quiere copia en GitHub, un repositorio **privado** propio como `origin`, creado con su aprobación. Ofrecer un primer commit con la configuración. Las mejoras de la plantilla se traen después con `git pull plantilla main`.

## 7. Comprobar y terminar
1. Repetir `./instalar.sh` y `config_vault.py`, y correr `reglas.py articulo` (debe imprimir las reglas sin AVISO).
2. **Permisos (opcional):** para que Claude Code no pregunte por cada script, puede agregar ella `Bash(python3 -I "00 Sistema/Scripts/*)` a `permissions.allow` en `.claude/settings.local.json`. Decirle que así esos scripts corren sin pedir permiso.
3. **Informe:** qué quedó listo, qué se comprobó con salida real, qué no se probó y qué falta, con el paso exacto. No decir que una pieza funciona si no se comprobó.
4. **Primer uso:** proponer uno según sus respuestas, por ejemplo crear una carpeta y pedir «agrega este DOI a <carpeta>» y luego «haz el apunte de este artículo», en otra conversación.
