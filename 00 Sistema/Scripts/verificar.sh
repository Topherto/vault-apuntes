#!/bin/zsh
# Verificación final de apuntes con el CLI de Obsidian (artículo: punto 11; clase: punto 5.4; el tipo se lee de la propiedad tipo).
# Uso: "00 Sistema/Scripts/verificar.sh" "ruta/del/apunte.md" ["otro apunte.md" ...]
#      Rutas relativas al vault, con extensión. Obsidian tiene que estar abierto con el vault.
# Informe: ✓ cumple, ✗ falla. La última línea dice si todo está correcto.
set -e
DIR="${0:A:h}"
[ $# -gt 0 ] || { sed -n '2,6p' "$0"; exit 1; }
VN=$(python3 -I "$DIR/config_vault.py" --vault) || { echo "No encuentro el vault en el CLI de Obsidian (¿está abierto?)"; exit 1; }
# Notas de flashcards: flashcards.py revisa todas (es rápido) y verificar.js incluye el resultado en «Global».
FC=$(python3 -I -B "$DIR/flashcards.py" revisar --json 2>&1) || true
# Las rutas se normalizan a NFC: grep y find devuelven los acentos descompuestos (NFD) y Obsidian no las encontraría.
CODE=$(FC="$FC" python3 -I -c '
import json, os, sys, unicodedata as u
s = open(sys.argv[1], encoding="utf-8").read()
try:
    fc = json.loads(os.environ["FC"])
except ValueError:
    fc = {"notas": 0, "errores": ["flashcards.py revisar falló: " + os.environ["FC"][-300:]], "avisos": [], "por_apunte": {}}
s = s.replace("__FLASHCARDS__", json.dumps(fc, ensure_ascii=False))
print(s.replace("__NOTAS__", json.dumps([u.normalize("NFC", a) for a in sys.argv[2:]], ensure_ascii=False)))' "$DIR/verificar.js" "$@")
obsidian vault="$VN" eval code="$CODE"
