#!/bin/zsh
# Prepara el vault: crea las carpetas estándar y revisa qué dependencias faltan. No instala nada por su cuenta:
# imprime los comandos para que los ejecutes tú. Uso: ./instalar.sh
set -u
cd "${0:A:h}"
echo "== Carpetas"
for d in "Conceptos" \
         "Adjuntos/Fichas de PDF" "Adjuntos/Fichas de clase" "Adjuntos/Transcripciones de clases" \
         "Adjuntos/Flashcards" "Adjuntos/Esquemas" "00 Sistema/Registros" "00 Sistema/Datos/OpenAlex" "00 Sistema/Datos/PubMed"; do
  mkdir -p "$d" && echo "  ✓ $d"
done
chmod +x "00 Sistema/Scripts/"*.sh 2>/dev/null

echo "== Dependencias"
faltan=()
revisa() { if command -v "$1" >/dev/null 2>&1; then echo "  ✓ $1"; else echo "  ✗ $1  → $2"; faltan+=("$2"); fi; }
revisa brew      'instala Homebrew: https://brew.sh'
revisa python3   'brew install python'
revisa uv        'brew install uv'
revisa ffmpeg    'brew install ffmpeg'
revisa pdftotext 'brew install poppler'
revisa git       'xcode-select --install'
revisa claude    'Claude Code: https://code.claude.com/docs'
revisa obsidian  'Obsidian ≥ 1.12: Ajustes → General → Interfaz de línea de comandos, y registra el CLI'
revisa whisper   'uv tool install openai-whisper   (o pipx install openai-whisper)'
echo "== Opcionales"
command -v zotero-cli >/dev/null 2>&1 && echo "  ✓ zotero-cli" || echo "  · zotero-cli  → uv tool install \"zotero-mcp-server==0.15.1\" (con Zotero abierto)"
command -v notebooklm >/dev/null 2>&1 && echo "  ✓ notebooklm" || echo "  · notebooklm  → uv tool install notebooklm-py; luego notebooklm login (reportes y buscador de pasajes)"
command -v ego-browser >/dev/null 2>&1 && echo "  ✓ ego-browser" || echo "  · ego-browser → solo para el acceso institucional y la descarga con navegador"

echo "== Ubicación y git"
case "${PWD:A}" in
  *CloudStorage*|*"Mobile Documents"*|*OneDrive*|*Dropbox*|*"Google Drive"*)
    if [ -d .git ]; then echo "  · el vault está en la nube: saca la carpeta git de ahí (README, «Si tu vault está en OneDrive…»)"; else echo "  ✓ vault en la nube, con la carpeta git fuera"; fi;;
  *) echo "  ✓ fuera de la nube";;
esac
if git remote get-url origin 2>/dev/null | grep -q 'Topherto/vault-apuntes'; then
  echo "  · git apunta a la plantilla, no a un repositorio tuyo → git remote rename origin plantilla && git branch --unset-upstream"
fi

echo "== Plugins de Obsidian"
for p in dataview pdf-plus; do
  if [ -f ".obsidian/plugins/$p/main.js" ]; then echo "  ✓ $p"; else echo "  ✗ $p  → Ajustes → Complementos de la comunidad"; fi
done

echo "== Configuración"
if vault="$(python3 -I "00 Sistema/Scripts/config_vault.py" --vault 2>/dev/null)" && [ -n "$vault" ]; then
  echo "  ✓ vault en Obsidian: $vault"
else
  echo "  · Obsidian aún no conoce esta carpeta: ábrela con «Abrir carpeta como bóveda», instala Dataview y PDF++ y vuelve a correr ./instalar.sh"
fi
if [ ${#faltan[@]} -eq 0 ]; then echo "Dependencias completas. Para configurar el resto, abre Claude Code en esta carpeta y escribe /configurar"; else echo "Faltan ${#faltan[@]}: ejecuta los comandos de arriba y vuelve a correr ./instalar.sh, o abre Claude Code en esta carpeta y escribe /configurar"; fi
