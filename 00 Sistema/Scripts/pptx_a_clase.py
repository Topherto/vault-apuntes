#!/usr/bin/env python3
"""Convierte un .pptx narrado (una diapositiva = un audio: .wav, .m4a, .mp3 u otro que lea ffmpeg) en lo que
necesita una clase estándar: PDF de láminas, audio unido, mp3 y un video por diapositiva. Procedimiento carpeta de clase, regla 10 (2026-11-09).

Origen: los 2 .pptx de `7. Respiratorio` (clases 1 y 2, 445 y 315 MB; 26 diapositivas y 26 audios cada uno). Antes se
hizo con código suelto en /tmp; el PDF que exporta LibreOffice traía los audios incrustados y pesaba 812 MB.

Uso (desde la raíz del vault; trabaja SIEMPRE fuera del vault, en un directorio de trabajo vacío):
  python3 -I "00 Sistema/Scripts/pptx_a_clase.py" preparar ARCHIVO.pptx DIR_TRABAJO [--pdf LAMINAS.pdf]
  python3 -I "00 Sistema/Scripts/pptx_a_clase.py" verificar DIR_TRABAJO VIDEO.mp4

  preparar  Descomprime el .pptx en DIR/x, toma las láminas de --pdf (el PDF oficial del curso, si lo hay) o las exporta
            con LibreOffice (/Applications/LibreOffice.app); si el PDF pesa más de 5 MB por página le quita lo
            incrustado (audio) y comprueba que cada página se vea igual (diferencia media por píxel). Comprueba que haya
            tantas páginas como diapositivas y que el texto de cada página coincida con el de su diapositiva (orden).
            Arma el audio unido (cada diapositiva dura max(duración de su audio, tiempo de avance `advTm`): una pausa del
            .pptx se respeta), el mp3 (VBR mono, -q:a 7) y las imágenes, y deja `info.json`. NO codifica el video
            (~1,4 veces su duración: se lanza en segundo plano con el comando que imprime).
  verificar Con el video ya codificado: duración (±0,5 s) contra la esperada, códec HEVC, pista de audio, SSIM de un
            fotograma contra su lámina y correlación del audio contra el audio unido, en 3 puntos. Después se sigue
            con el procedimiento: carpeta de la clase con Obsidian, `ordenar` y `revisar` hasta CUMPLE.

Límites: cada lámina muestra el estado final de la diapositiva (sin pasos de animación); si el PDF sale de LibreOffice,
la fidelidad es la de su render y el icono de audio puede quedar dibujado en la esquina. Los .pptx sin un audio por
diapositiva se detienen (no se adivina qué audio va con qué lámina).
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
SOFFICE = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
MAX_MB_PAGINA = 5.0
AUDIO_EXT = "wav|m4a|mp3|aac|wma|aiff?|ogg"   # ffmpeg pasa cada uno a WAV antes de unirlos
UV = ["uv", "run", "-q", "--with", "pymupdf", "--with", "numpy", "--with", "pillow", "python", "-I", "-c"]


def cargar_cc():
    s = importlib.util.spec_from_file_location("carpeta_clase", os.path.join(AQUI, "carpeta_clase.py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def descomprimir(pptx, destino):
    """Extrae sin permitir rutas que salgan del directorio (un .pptx es un zip ajeno)."""
    raiz = os.path.realpath(destino)
    with zipfile.ZipFile(pptx) as z:
        for n in z.namelist():
            if not os.path.realpath(os.path.join(raiz, n)).startswith(raiz + os.sep):
                sys.exit(f"ruta sospechosa dentro del .pptx: {n}")
        z.extractall(raiz)


_LIMPIAR_PY = r"""
import sys, pymupdf, numpy as np
src, dst = sys.argv[1], sys.argv[2]
a = pymupdf.open(src); n = pymupdf.open()
n.insert_pdf(a, annots=False)
for p in n: [p.delete_annot(x) for x in list(p.annots() or [])]
for nombre in list(n.embfile_names()): n.embfile_del(nombre)
n.save(dst, garbage=4, deflate=True)
b = pymupdf.open(dst); mx = 0.0
for i in range(len(a)):
    f = lambda d: np.frombuffer(d[i].get_pixmap(matrix=pymupdf.Matrix(0.5, 0.5), colorspace=pymupdf.csGRAY).samples, dtype=np.uint8).astype(float)
    mx = max(mx, float(np.abs(f(a) - f(b)).mean()))
print(len(a), len(b), round(mx, 4))
"""


def laminas(pdf_dado, pptx, dirt):
    if pdf_dado:
        pdf = os.path.abspath(pdf_dado)
    else:
        if not os.path.exists(SOFFICE):
            sys.exit("no hay LibreOffice y no se dio --pdf (brew install --cask libreoffice, o pasar el PDF oficial)")
        print("   exportando a PDF con LibreOffice…", flush=True)
        subprocess.run([SOFFICE, "--headless", "--convert-to", "pdf", "--outdir", dirt, pptx], capture_output=True, timeout=900)
        pdf = os.path.join(dirt, os.path.splitext(os.path.basename(pptx))[0] + ".pdf")
        if not os.path.exists(pdf):
            sys.exit("LibreOffice no produjo el PDF")
    n = int(re.search(r"^Pages:\s*(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout, re.M).group(1))
    mbp = os.path.getsize(pdf) / 1e6 / n
    print(f"   PDF de láminas: {os.path.basename(pdf)} · {n} páginas · {os.path.getsize(pdf) / 1e6:.1f} MB ({mbp:.2f} MB/página)")
    if mbp > MAX_MB_PAGINA:
        limpio = os.path.join(dirt, "laminas.pdf")
        r = subprocess.run(UV + [_LIMPIAR_PY, pdf, limpio], capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"no se pudo quitar lo incrustado: {r.stderr.strip()[-200:]}")
        a, b, dif = r.stdout.split()
        print(f"   AVISO: pesaba más de {MAX_MB_PAGINA:g} MB por página (audio incrustado). Reconstruido sin lo incrustado: "
              f"{os.path.getsize(limpio) / 1e6:.1f} MB, {b} de {a} páginas, diferencia visual media máxima {dif}/255")
        if a != b or float(dif) > 1:
            sys.exit("el PDF reconstruido no coincide con el original: no seguir")
        pdf = limpio
    elif not pdf_dado:
        shutil.copy2(pdf, os.path.join(dirt, "laminas.pdf"))
        pdf = os.path.join(dirt, "laminas.pdf")
    return pdf, n


def diapositivas(x):
    """[(archivo de la diapositiva, wav, avance en s, texto)] en el orden de la presentación."""
    base = x + "/ppt"
    pres = open(base + "/presentation.xml", encoding="utf8").read()
    rels = open(base + "/_rels/presentation.xml.rels", encoding="utf8").read()
    ids = re.findall(r'<p:sldId [^>]*r:id="(rId\d+)"', pres)
    dest = {}
    for m in re.finditer(r"<Relationship ([^>]*)/>", rels):
        a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        dest[a["Id"]] = a["Target"]
    out = []
    for i, rid in enumerate(ids, 1):
        s = os.path.basename(dest[rid])
        r = open(f"{base}/slides/_rels/{s}.rels", encoding="utf8").read()
        wavs = sorted(set(re.findall(rf'media/([^"]+\.(?:{AUDIO_EXT}))"', r, re.I)))
        if len(wavs) != 1:
            sys.exit(f"la diapositiva {i} ({s}) tiene {len(wavs)} audios ({AUDIO_EXT.replace('|', ', ')}): "
                     "este script exige uno por diapositiva")
        xml = open(f"{base}/slides/{s}", encoding="utf8").read()
        adv = re.search(r'advTm="(\d+)"', xml)
        texto = " ".join(re.findall(r"<a:t>([^<]*)</a:t>", xml))
        out.append((s, f"{base}/media/{wavs[0]}", int(adv.group(1)) / 1000 if adv else 0.0, texto))
    return out


def palabras(t):
    return {w for w in re.findall(r"[a-záéíóúñü0-9]{4,}", t.lower())}


def cmd_preparar(pptx, dirt, pdf_dado):
    if not os.path.isfile(pptx):
        sys.exit(f"no existe {pptx}")
    dirt = os.path.abspath(dirt)
    if os.path.exists(dirt) and os.listdir(dirt):
        sys.exit(f"{dirt} no está vacío: usar un directorio de trabajo nuevo, fuera del vault")
    os.makedirs(dirt, exist_ok=True)
    x = os.path.join(dirt, "x")
    os.makedirs(x)
    descomprimir(pptx, x)
    sl = diapositivas(x)
    print(f"== {os.path.basename(pptx)}: {len(sl)} diapositivas con un audio cada una")
    pdf, n = laminas(pdf_dado, os.path.abspath(pptx), dirt)
    if n != len(sl):
        sys.exit(f"el PDF tiene {n} páginas y el .pptx {len(sl)} diapositivas: no se arma el video")
    # orden: el texto de cada página debe parecerse al de su diapositiva
    mal = []
    for i, (_, _, _, texto) in enumerate(sl, 1):
        pg = subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), pdf, "-"], capture_output=True, text=True).stdout
        a, b = palabras(texto), palabras(pg)
        if len(a) >= 5 and len(a & b) / len(a) < 0.5:
            mal.append(i)
    print("   Orden PDF/diapositivas: " + ("las páginas coinciden con el texto de cada diapositiva" if not mal else
          f"AVISO: no coincide el texto en las diapositivas {mal}; comparar a ojo antes de seguir"))
    subprocess.run(["pdftoppm", "-r", "144", "-png", pdf, dirt + "/s"], check=True)
    imgs = sorted(f for f in os.listdir(dirt) if f.startswith("s-") and f.endswith(".png"))
    segs, lista, info = [], [], []
    for i, (_, wav, adv, _) in enumerate(sl, 1):
        d = max(dur(wav), adv)
        seg = f"{dirt}/a{i:02d}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-af", "aresample=44100,apad", "-t", f"{d:.3f}", "-ac", "1",
                        "-c:a", "pcm_s16le", seg], check=True)
        segs.append(seg)
        lista.append((f"{dirt}/{imgs[i - 1]}", d))
        info.append({"n": i, "dur": round(d, 3), "wav": round(dur(wav), 3), "avance": adv})
    open(dirt + "/audio.txt", "w").write("".join(f"file '{s}'\n" for s in segs))
    open(dirt + "/img.txt", "w").write("".join(f"file '{p}'\nduration {d:.3f}\n" for p, d in lista) + f"file '{lista[-1][0]}'\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", dirt + "/audio.txt", "-c", "copy",
                    dirt + "/audio_full.wav"], check=True)
    total = dur(dirt + "/audio_full.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", dirt + "/audio_full.wav", "-ac", "1", "-codec:a", "libmp3lame",
                    "-q:a", "7", dirt + "/clase.mp3"], check=True)
    json.dump({"total": total, "pdf": pdf, "diapositivas": info}, open(dirt + "/info.json", "w"), ensure_ascii=False)
    pausas = [i for i in info if i["avance"] > i["wav"] + 1]
    print(f"   Audio unido: {total:.2f} s ({total / 60:.1f} min); mp3: {os.path.getsize(dirt + '/clase.mp3') / 1e6:.1f} MB")
    if pausas:
        print("   Pausas del .pptx respetadas (avance mayor que el audio): "
              + ", ".join(f"diap. {i['n']} (+{i['avance'] - i['wav']:.0f} s)" for i in pausas))
    print(f"\n   Laminas: {pdf}\n   mp3:     {dirt}/clase.mp3\n\nCodificar el video (en segundo plano; ~1,4 veces su duración):\n"
          f"   ffmpeg -nostdin -y -f concat -safe 0 -i '{dirt}/img.txt' -i '{dirt}/audio_full.wav' -vf "
          f"'fps=2,scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p' -c:v libx265 -preset slow -crf 28 -tag:v hvc1 "
          f"-c:a aac -b:a 64k -ac 1 -t {total:.3f} '{dirt}/clase.mp4' 2> '{dirt}/enc.log'\n"
          f"Después: `verificar {dirt} {dirt}/clase.mp4`.")


def cmd_verificar(dirt, video):
    cc = cargar_cc()
    dirt = os.path.abspath(dirt)
    info = json.load(open(dirt + "/info.json"))
    s = cc.sondear(video)
    if not s:
        sys.exit("no se puede leer el video")
    ok = True

    def linea(c, t):
        nonlocal ok
        ok &= c
        print(("   ✓ " if c else "   ✗ ") + t)

    linea(abs(s["dur"] - info["total"]) <= 0.5, f"duración {s['dur']:.2f} s (esperada {info['total']:.2f} s, ±0,5)")
    linea((s["v"] or {}).get("codec_name") == "hevc", f"códec {(s['v'] or {}).get('codec_name')}")
    linea(bool(s["a"]), "pista de audio")
    imgs = sorted(f for f in os.listdir(dirt) if f.startswith("s-") and f.endswith(".png"))
    acum, medios = 0.0, []
    for d in info["diapositivas"]:
        medios.append(acum + d["dur"] / 2)
        acum += d["dur"]
    vals = []
    for k in (len(medios) // 6, len(medios) // 2, len(medios) * 5 // 6):
        img = f"{dirt}/{imgs[k]}"
        wh = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=:", img],
                            capture_output=True, text=True).stdout.strip()
        r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-ss", f"{medios[k]:.2f}", "-i", video, "-i", img, "-frames:v", "1",
                            "-lavfi", f"[0:v]scale={wh.replace(':', ':')},format=yuv420p[a];[1:v]format=yuv420p[b];[a][b]ssim",
                            "-f", "null", "-"], capture_output=True, text=True)
        m = re.findall(r"All:([\d.]+)", r.stderr)
        vals.append(float(m[-1]) if m else 0.0)
    linea(min(vals) >= cc.SSIM_MIN, "SSIM fotograma/lámina en 3 diapositivas: " + ", ".join(f"{v:.4f}" for v in vals)
          + f" (mínimo {cc.SSIM_MIN})")
    c = cc.correlacion_audio(video, dirt + "/audio_full.wav", info["total"])
    linea(min(c) >= cc.CORR_DUP, "correlación de audio contra el audio unido en 3 tramos de 30 s: " + ", ".join(f"{v:.4f}" for v in c))
    print("   Límite: 3 puntos de imagen y 3 tramos de audio; no se mira el video completo. Mirar además un fotograma a ojo.")
    sys.exit(0 if ok else 1)


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help") or a[0] not in ("preparar", "verificar"):
        print(__doc__.strip())
        sys.exit(0 if a and a[0] in ("-h", "--help") else 2)
    for f in ("ffmpeg", "ffprobe", "pdfinfo", "pdftoppm", "pdftotext", "uv"):
        if not shutil.which(f):
            sys.exit(f"falta {f}")
    if a[0] == "preparar":
        pdf = None
        if "--pdf" in a:
            i = a.index("--pdf")
            pdf = a[i + 1] if i + 1 < len(a) else sys.exit("falta el PDF después de --pdf")
            a = a[:i] + a[i + 2:]
        if len(a) != 3:
            sys.exit("preparar ARCHIVO.pptx DIR_TRABAJO [--pdf LAMINAS.pdf]")
        cmd_preparar(a[1], a[2], pdf)
    else:
        if len(a) != 3:
            sys.exit("verificar DIR_TRABAJO VIDEO.mp4")
        cmd_verificar(a[1], a[2])


if __name__ == "__main__":
    main()
