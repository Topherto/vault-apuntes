#!/usr/bin/env python3
"""Quita de una transcripción de Whisper los segmentos vacíos y las rachas repetidas que Whisper inventa (2026-12-18).

Whisper escribe «Gracias.», «Gracias por ver el video.» o un bucle de una palabra («del», «del», «del»…) cuando el audio es silencio,
música o una lámina sin voz (clase 68 de curso B: 08:57–10:07 mientras se muestra un escáner). En las 349 transcripciones del
vault había 248 rachas de 3 o más segmentos cortos idénticos (1 754 segmentos, en 109 notas) y ninguna racha larga de frases reales.

Uso (solo biblioteca estándar; transcribir.sh lo llama con --ejecutar al terminar):
  python3 -I "00 Sistema/Scripts/limpiar_transcripcion.py" RUTA [RUTA…] [--ejecutar] [--muestras N]

  RUTA        una nota «… Transcripción.md» o una carpeta (todas las «*Transcripción.md» de dentro).
  --ejecutar  escribe las notas; sin él solo dice qué quitaría.
  --muestras  muestra N rachas de ejemplo (con su minuto) por nota.

Reglas (las marcas [mm:ss] de los demás segmentos no cambian: las citas del apunte siguen valiendo):
  - un segmento vacío («[12:34]» sin texto) se quita;
  - una racha de MIN_RACHA o más segmentos seguidos con el mismo texto (comparado sin mayúsculas ni signos) de hasta MAX_LARGO
    caracteres: si es una frase de silencio (SILENCIO: «gracias», «gracias por ver el video»…) se quita entera; si no (bucle de una
    palabra o frase corta), queda solo el primero.
Lo que no revisa: una alucinación que no se repite (un «Gracias.» suelto, una frase inventada distinta cada vez) ni las rachas de 2.
"""
import argparse
import glob
import os
import re
import sys

MIN_RACHA = 3
MAX_LARGO = 40
SILENCIO = {"gracias", "muchas gracias", "gracias por ver", "gracias por ver el video", "gracias por ver el vídeo",
            "subtítulos realizados por la comunidad de amaraorg", "subtitulos realizados por la comunidad de amaraorg",
            "suscríbete", "suscribete", "música", "musica"}
SEG = re.compile(r"^\[(\d+):(\d\d)\] ?(.*)$")


def norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", t.lower())).strip()


def limpiar(lineas):
    """(líneas nuevas, vacíos quitados, segmentos de silencio quitados, segmentos de bucle quitados, rachas [(minuto, texto, n, regla)])."""
    segs = [i for i, l in enumerate(lineas) if SEG.match(l)]
    quitar, vacios, silencio, bucle, rachas = set(), 0, 0, 0, []
    vivos = []
    for i in segs:
        if not SEG.match(lineas[i]).group(3).strip():
            quitar.add(i)
            vacios += 1
        else:
            vivos.append(i)
    k = 0
    while k < len(vivos):
        t = norm(SEG.match(lineas[vivos[k]]).group(3))
        j = k
        while j + 1 < len(vivos) and norm(SEG.match(lineas[vivos[j + 1]]).group(3)) == t:
            j += 1
        n = j - k + 1
        crudo = SEG.match(lineas[vivos[k]]).group(3).strip()
        if n >= MIN_RACHA and len(crudo) <= MAX_LARGO:
            m = SEG.match(lineas[vivos[k]])
            if t in SILENCIO or not t:
                quitar.update(vivos[k:j + 1])
                silencio += n
                rachas.append((f"{m.group(1)}:{m.group(2)}", crudo, n, "silencio: se quita"))
            else:
                quitar.update(vivos[k + 1:j + 1])
                bucle += n - 1
                rachas.append((f"{m.group(1)}:{m.group(2)}", crudo, n, "bucle: queda el primero"))
        k = j + 1
    out, saltar = [], False
    for i, l in enumerate(lineas):
        if i in quitar:
            saltar = True                       # la línea en blanco que sigue al segmento se va con él
            continue
        if saltar and not l.strip():
            saltar = False
            continue
        saltar = False
        out.append(l)
    return out, vacios, silencio, bucle, rachas


def notas(rutas):
    for r in rutas:
        if os.path.isdir(r):
            yield from sorted(glob.glob(os.path.join(r, "*Transcripción.md")))
        elif os.path.isfile(r):
            yield r
        else:
            sys.exit(f"no existe: {r}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rutas", nargs="+")
    ap.add_argument("--ejecutar", action="store_true")
    ap.add_argument("--muestras", type=int, default=0)
    o = ap.parse_args()
    tot = [0, 0, 0, 0, 0]
    for f in notas(o.rutas):
        texto = open(f, encoding="utf-8").read()
        if not re.search(r"^tipo: transcripcion-clase", texto, re.M):
            print(f"  (no es una transcripción de clase, se salta: {os.path.basename(f)})")
            continue
        lineas = texto.split("\n")
        nuevas, vacios, silencio, bucle, rachas = limpiar(lineas)
        tot[0] += 1
        if not (vacios or silencio or bucle):
            continue
        tot[1] += 1
        tot[2] += vacios
        tot[3] += silencio
        tot[4] += bucle
        print(f"{os.path.basename(f)}: {vacios} vacíos, {silencio} de silencio, {bucle} de bucles")
        for minuto, t, n, regla in rachas[:o.muestras]:
            print(f"    [{minuto}] «{t}» ×{n} ({regla})")
        if o.ejecutar:
            with open(f, "w", encoding="utf-8") as h:
                h.write("\n".join(nuevas))
    print(f"\n{tot[0]} transcripciones; con cambios {tot[1]}: {tot[2]} segmentos vacíos, {tot[3]} de silencio y {tot[4]} de bucles "
          + ("quitados." if o.ejecutar else "por quitar (sin --ejecutar no se escribió nada)."))


if __name__ == "__main__":
    main()
