#!/bin/bash
# Transcribe el audio (o video) de una clase con Whisper y deja la transcripción como nota en
# Adjuntos/Transcripciones de clases/, con marcas de tiempo [mm:ss] por segmento, para citarla en el apunte de clase.
#
# Uso:
#   "00 Sistema/Scripts/transcribir.sh" AUDIO.mp3 ["vocabulario, de, la, clase"] ["Nombre del apunte"]
#
# Salida: Adjuntos/Transcripciones de clases/<Nombre del apunte> Transcripción.md (se versiona: es .md).
# El nombre del apunte es el 3.er argumento; si falta, el de la carpeta del audio (que en los cursos
# coincide con el del apunte). Si la nota ya existe y es del mismo audio, no se repite; si es de otro
# audio (dos cursos con una clase del mismo nombre), termina con error: dar otro nombre como 3.er argumento.
# Propiedades: tipo, apunte, audio (enlace al archivo dentro del vault), duracion_min (ffprobe), modelo,
# vocabulario (el contexto inicial que recibió Whisper), minutos_proceso (tiempo real de Whisper) y
# fecha_creacion. Debajo del título va el reproductor del audio (![[…]]).
# Modelo: large-v3-turbo (el base produce errores graves en términos médicos). Tarda del orden
# de la duración del audio en un M1; lanzarlo en segundo plano y seguir con otras fases.
# El vocabulario opcional se pasa a Whisper como contexto inicial (fármacos, escalas, ensayos)
# y mejora la ortografía de los términos técnicos.
# Al terminar, limpiar_transcripcion.py quita los segmentos vacíos y las rachas repetidas que Whisper inventa
# («Gracias.» sobre el silencio, bucles de una palabra); las marcas [mm:ss] de los demás segmentos no cambian.
set -euo pipefail
WHISPER="${WHISPER:-$(command -v whisper || echo "$HOME/Library/Python/3.9/bin/whisper")}"
MODELO="${MODELO:-large-v3-turbo}"
audio="$1"
vocab="${2:-$(python3 -I "$(dirname "$0")/config_vault.py" --vocabulario)}"   # config.json → transcripcion.vocabulario
[ -f "$audio" ] || { echo "No existe: $audio" >&2; exit 1; }
dir="$(cd "$(dirname "$audio")" && pwd)"
base="$(basename "${audio%.*}")"
raiz="$(cd "$(dirname "$0")/../.." && pwd)"
apunte="${3:-$(basename "$dir")}"
destino="$raiz/Adjuntos/Transcripciones de clases"
salida="$destino/$apunte Transcripción.md"

# Enlace al audio con su ruta dentro del vault; si el audio está fuera del vault, solo su nombre
ruta_abs="$dir/$(basename "$audio")"
case "$ruta_abs" in
  "$raiz"/*) enlace="[[${ruta_abs#"$raiz"/}]]" ;;
  *) enlace="$(basename "$audio")"; echo "Aviso: el audio está fuera del vault; la propiedad audio queda sin enlace" >&2 ;;
esac

mkdir -p "$destino"
if [ -f "$salida" ]; then
  # con o sin comillas: Obsidian las quita al guardar si el valor no las necesita
  previo="$(sed -n 's/^audio: *"\{0,1\}\([^"]*\)"\{0,1\} *$/\1/p' "$salida" | head -1)"
  # Las notas anteriores al 2026-10-28 guardaban solo el nombre del archivo
  if [ "$previo" = "$enlace" ] || [ "$previo" = "$(basename "$audio")" ] || [ "$previo" = "[[${ruta_abs#"$raiz"/}]]" ]; then
    echo "Ya existe, no se repite: $salida"; exit 0
  fi
  echo "Ya existe una transcripción con ese nombre, pero de otro audio ($previo): $salida" >&2
  echo "Dar otro nombre de apunte como 3.er argumento." >&2
  exit 1
fi

# Comillas y barras escapadas para el YAML de las propiedades
yaml() { printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'; }
duracion="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$audio" 2>/dev/null || true)"
duracion_min="$(awk -v d="$duracion" 'BEGIN { if (d + 0 > 0) printf "%d", d / 60 + 0.5 }')"

tmp="$(mktemp -d)"
t0="$(date +%s)"
"$WHISPER" "$audio" --model "$MODELO" --language es --task transcribe \
  --initial_prompt "$vocab" --output_format vtt --output_dir "$tmp" --verbose False --fp16 False
minutos_proceso="$(( ($(date +%s) - t0 + 30) / 60 ))"
# VTT -> "[mm:ss] texto" (una línea por segmento); "#" se escapa para que no cree etiquetas
{
  printf -- '---\ntipo: transcripcion-clase\napunte: "%s"\naudio: "%s"\n' "$(yaml "$apunte")" "$(yaml "$enlace")"
  if [ -n "$duracion_min" ]; then printf 'duracion_min: %s\n' "$duracion_min"; fi
  printf 'modelo: "%s"\nvocabulario: "%s"\nminutos_proceso: %s\nfecha_creacion: "%s"\n---\n' \
    "$MODELO" "$(yaml "$vocab")" "$minutos_proceso" "$(date +%Y-%m-%d)"
  printf '# Transcripción: %s\n\n' "$apunte"
  case "$enlace" in "[["*) printf '!%s\n\n' "$enlace" ;; esac
  awk '
    /-->/ { split($1, t, ":"); if (length(t)==3) { m = t[1]*60 + t[2]; s = t[3] } else { m = t[1]; s = t[2] }
            ts = sprintf("[%02d:%02d]", m, int(s)); getline txt; gsub(/#/, "\\#", txt); print ts " " txt "\n" }
  ' "$tmp/$base.vtt"
} > "$salida"
rm -rf "$tmp"
# Segmentos vacíos y rachas que Whisper inventa sobre el silencio («Gracias.» ×10) o en bucle: limpiar_transcripcion.py (2026-12-18)
python3 -I "$raiz/00 Sistema/Scripts/limpiar_transcripcion.py" "$salida" --ejecutar | grep -v '^$' | sed 's/^/limpieza: /' || true
echo "Transcripción: $salida ($(grep -c '^\[[0-9][0-9]*:' "$salida") segmentos; ${duracion_min:-?} min de audio; $minutos_proceso min de proceso)"
# Registro de estado (regla 16 del procedimiento de carpeta de clase): ficha de clase y log al día.
# SIN_ESTADO=1 lo omite. Un fallo aquí no invalida la transcripción ya escrita.
if [ "${SIN_ESTADO:-0}" != "1" ] && [ -f "$raiz/00 Sistema/Scripts/estado_clases.py" ]; then
  case "$dir" in
    "$raiz"/*) python3 -I "$raiz/00 Sistema/Scripts/estado_clases.py" actualizar "${dir#"$raiz"/}" --ejecutar 2>&1 | grep -E '^(Escritas|Log:)' | sed 's/^/estado: /' || true ;;
  esac
fi
