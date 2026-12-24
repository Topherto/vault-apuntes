#!/usr/bin/env python3
"""Revisión de las láminas de una clase: mosaico, depuración, cámara y sello (Procedimiento láminas de clase).

Antes estaban dentro de `carpeta_clase.py` (2026-11-20); ese script sigue con el orden de la carpeta, el audio, el video y las fichas.
Trabaja sobre una carpeta de clase con nota de láminas (`… (láminas).md` y `Láminas/L##.webp`) o, en las clases antiguas, con el PDF
«(láminas del video)».

Uso (desde la raíz del vault; solo biblioteca estándar, ffmpeg, pdfinfo y el CLI de Obsidian):
  python3 -I "00 Sistema/Scripts/laminas_clase.py" mosaico CARPETA [CARPETA …]
  python3 -I "00 Sistema/Scripts/laminas_clase.py" sellar CARPETA [CARPETA …] --visto [--nota "límites aceptados"] [--acepta ID[,ID]] [--completo]
  python3 -I "00 Sistema/Scripts/laminas_clase.py" depurar CARPETA (--candidatas | --quitar 3,5-7 --motivo "texto" [--ejecutar])
  python3 -I "00 Sistema/Scripts/laminas_clase.py" camara CARPETA (--vista | --cuadros "3:x0,y0,x1,y1[,L|R|U|D]; 13-14:…" --motivo "texto" [--ejecutar])
  python3 -I "00 Sistema/Scripts/laminas_clase.py" camara CARPETA --auto [--movil] [--motivo "texto"] [--ejecutar]

  mosaico  Deja en $TMPDIR mosaicos (40 láminas por imagen) de las láminas de la clase, para mirarlos. No escribe en el vault.
  sellar   Después de mirar el mosaico: estampa «calidad revisada a ojo» (fecha y nota) en la nota de láminas (o en el Subject del
           PDF del video). Exige --visto. `carpeta_clase.py revisar` no da CUMPLE a una clase sin ese sello (2026-11-09).
           Con una nota de láminas corre antes `laminas_control.py` (2026-11-17): con un FALLA NO sella y sale con 1; con REVISAR
           o NO_COMPROBADO sella y lo deja anotado en el sello (`control automático: …`). Actualiza el registro de estado
           (`--sin-estado` lo omite). `--acepta texto_borde` acepta un FALLA que es un límite del video y no se puede corregir
           (p. ej. la galería de Zoom sobre el borde): exige --nota que lo explique, solo vale para esa comprobación y queda en
           el sello como «FALLA aceptado: …» (2026-11-20).
  depurar  Quita láminas (Zoom, editor, pantalla negra, repeticiones) con respaldo previo en <respaldos>/laminas/ y
           «EDITADO» en la nota o en el Subject del PDF; quita el sello (volver a `mosaico` y `sellar`).
           --candidatas sugiere láminas oscuras o casi repetidas sin quitar nada.
  camara   Tapa la cámara del docente en las láminas. La cámara cambia de lugar, así que los cuadros se marcan a mano por lámina,
           en fracciones del ancho y del alto (0 a 1; `--vista` deja en $TMPDIR hojas con cuadrícula para fijarlos). Cada cuadro se
           rellena replicando el borde limpio vecino, con mediana de ±15 filas para no copiar un rasgo fino como la barra de un logo (el lado se elige solo o se fuerza con L, R, U o D) y se borra el texto OCR bajo
           él. `--auto` detecta la cámara por rostro; `--movil` también tapa la que aparece en otro lugar. El contenido que tapaba no
           se recupera. Respaldo previo en <respaldos>/laminas/, «CÁMARA TAPADA» en la nota y se quita el sello.
"""
import datetime
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402

# El orden de la carpeta, el inventario y los controles comunes viven en carpeta_clase.py: se cargan por ruta, como hacen los demás scripts.
_spec = importlib.util.spec_from_file_location("carpeta_clase", os.path.join(os.path.dirname(os.path.abspath(__file__)), "carpeta_clase.py"))
cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cc)



def lista_nota(fm, k):
    """Elementos de una propiedad en forma de lista (`k:` y debajo `  - "valor"`)."""
    m = re.search(rf"^{k}:[ \t]*\n((?:[ \t]+- .*\n?)*)", fm + "\n", re.M)
    return [l.strip()[2:].strip().strip('"') for l in (m.group(1).splitlines() if m else [])]


def fijar_nota(fm, k, valor):
    """Reemplaza la propiedad k (con sus elementos de lista) por `k: valor` o por una lista; la agrega si falta. valor None la quita."""
    fm = re.sub(rf"^{k}:.*\n(?:[ \t]+- .*\n)*", "", fm + ("" if fm.endswith("\n") else "\n"), flags=re.M)
    if valor is None:
        return fm
    nuevo = (f"{k}:\n" + "".join(f'  - "{v}"\n' for v in valor)) if isinstance(valor, list) else f"{k}: {valor}\n"
    return fm + nuevo


def escribir_nota_txt(rel, fm, cuerpo):
    with open(cc.abs_(rel), "w", encoding="utf-8") as fp:
        fp.write("---\n" + fm.strip("\n") + "\n---" + cuerpo)


def _laminas_corto(ns, tope=6):
    ns = list(ns)
    return ", ".join(f"L{n}" for n in ns[:tope]) + (f" … (+{len(ns) - tope})" if len(ns) > tope else "")


def anotacion_control(inf):
    """Texto para el sello: qué dio REVISAR (con sus láminas) y qué no se pudo comprobar."""
    rev = [f"{c['id']} ({_laminas_corto(c['laminas']) if c['laminas'] else 'toda la clase'})" for c in inf["comprobaciones"] if c["estado"] == "REVISAR"]
    sin = [c["id"] for c in inf["comprobaciones"] if c["estado"] == "NO_COMPROBADO"]
    partes = [f"control automático: {inf['veredicto']}" + (" en " + ", ".join(rev) if rev else "")]
    if sin:
        partes.append("sin comprobar: " + ", ".join(sin))
    return "; ".join(partes)


_THUMBS_NOTA_PY = r"""
import sys, json
from PIL import Image, ImageDraw
rutas, salida, cols, por = json.loads(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
ims = []
for r in rutas:
    im = Image.open(r).convert("RGB"); ims.append(im.resize((360, max(2, round(im.height * 360 / im.width)))))
w, h = max(i.width for i in ims), max(i.height for i in ims)
for k in range(0, len(ims), por):
    ch = ims[k:k + por]; filas = (len(ch) + cols - 1) // cols
    M = Image.new("RGB", (cols * w, filas * h), "white")
    for j, im in enumerate(ch):
        x, y = (j % cols) * w, (j // cols) * h; M.paste(im, (x, y)); ImageDraw.Draw(M).text((x + 3, y + 3), "L" + str(k + j + 1), fill="red")
    M.save(f"{salida}_{k // por + 1}.png"); print(f"{salida}_{k // por + 1}.png")
"""

_CAND_NOTA_PY = r"""
import sys, json, numpy as np
from PIL import Image
previas = []; out = {"oscuras": [], "repetidas": []}
for i, r in enumerate(json.loads(sys.argv[1])):
    im = Image.open(r).convert("L"); im = im.resize((max(8, im.width // 4), max(8, im.height // 4)))
    a = np.asarray(im, dtype=float)
    if a.mean() < 20: out["oscuras"].append(i + 1)
    h, w = a.shape; b = a[:h // 8 * 8, :w // 8 * 8].reshape(8, h // 8, 8, w // 8).mean(axis=(1, 3))
    if any(q.shape == b.shape and np.abs(b - q).max() < 3 for q in previas): out["repetidas"].append(i + 1)
    previas = (previas + [b])[-15:]
print(json.dumps(out))
"""

_VISTA_NOTA_PY = r"""
import sys, json
from PIL import Image, ImageDraw
rutas, base = json.loads(sys.argv[1]), sys.argv[2]; tiles = []
for i, r in enumerate(rutas, 1):
    im = Image.open(r).convert("RGB"); W, H = im.size; g = ImageDraw.Draw(im)
    for k in range(1, 10):
        x, y = W * k // 10, H * k // 10
        g.line([(x, 0), (x, H)], fill=(255, 0, 0), width=1); g.text((x + 2, 2), f"{k / 10:.1f}", fill=(255, 0, 0))
        g.line([(0, y), (W, y)], fill=(0, 0, 255), width=1); g.text((2, y + 2), f"{k / 10:.1f}", fill=(0, 0, 255))
    g.text((W // 2 - 10, H // 2), f"L{i}", fill=(0, 0, 0))
    tiles.append(im.resize((480, max(2, int(480 * H / W)))))
alto = max(t.size[1] for t in tiles); rutas_out = []
for k in range(0, len(tiles), 12):
    hoja = Image.new("RGB", (480 * 4, alto * 3), "white")
    for j, t in enumerate(tiles[k:k + 12]): hoja.paste(t, ((j % 4) * 480, (j // 4) * alto))
    r = f"{base}_{k // 12 + 1}.png"; hoja.save(r); rutas_out.append(r)
print("\n".join(rutas_out))
"""

_COLOR_BORDE_PY = r"""
def colores_borde(px, W, H, x0, y0, x1, y1, lado, k=4, v=15):
    # colores del relleno por fila (L, R) o por columna (U, D): los de la franja vecina limpia, con mediana de ±v posiciones para que
    # un rasgo fino (la barra de un logo, una línea de texto) no se copie al relleno (curso K 4 L1); un degradado lento se conserva
    if lado in "LR":
        xs = x0 - k if lado == "L" else x1 + k
        cs = [px[xs, y] for y in range(y0, y1)]
    else:
        ys = y0 - k if lado == "U" else y1 + k
        cs = [px[x, ys] for x in range(x0, x1)]
    n = len(cs)
    out = []
    for i in range(n):
        w = cs[max(0, i - v):i + v + 1]
        out.append(tuple(sorted(c[j] for c in w)[len(w) // 2] for j in range(3)))
    return out
"""

_CAMARA_NOTA_PY = _COLOR_BORDE_PY + r"""
import sys, json
from PIL import Image
cuadros = json.loads(sys.argv[1])          # {"5": [[fx0, fy0, fx1, fy1, lado]], ...} con rutas en sys.argv[2] (lista, base 1)
rutas, destino = json.loads(sys.argv[2]), sys.argv[3]
import os
for pag, lista in cuadros.items():
    im = Image.open(rutas[int(pag) - 1]).convert("RGB"); W, H = im.size; px = im.load()
    for fx0, fy0, fx1, fy1, lado in lista:
        x0, x1, y0, y1 = int(round(fx0 * W)), int(round(fx1 * W)), int(round(fy0 * H)), int(round(fy1 * H))
        if lado == "auto":
            lado = "R" if (x0 <= 0.02 * W) else "L" if (x1 >= 0.98 * W) else ("R" if (x0 + x1) / 2 < W / 2 else "L")
        k = 4
        if lado == "L" and x0 - k >= 0:
            for y, c in zip(range(y0, y1), colores_borde(px, W, H, x0, y0, x1, y1, "L")):
                for x in range(x0, x1): px[x, y] = c
        elif lado == "R" and x1 + k <= W - 1:
            for y, c in zip(range(y0, y1), colores_borde(px, W, H, x0, y0, x1, y1, "R")):
                for x in range(x0, x1): px[x, y] = c
        elif lado == "U" and y0 - k >= 0:
            for x, c in zip(range(x0, x1), colores_borde(px, W, H, x0, y0, x1, y1, "U")):
                for y in range(y0, y1): px[x, y] = c
        elif lado == "D" and y1 + k <= H - 1:
            for x, c in zip(range(x0, x1), colores_borde(px, W, H, x0, y0, x1, y1, "D")):
                for y in range(y0, y1): px[x, y] = c
        else:
            sys.exit(f"lámina {pag}: no hay borde limpio al lado {lado} del cuadro {fx0},{fy0},{fx1},{fy1}")
    im.save(os.path.join(destino, os.path.basename(rutas[int(pag) - 1])), "WEBP", quality=80, method=6)
print(len(cuadros))
"""


_CAMARA_AUTO_PY = r"""
import sys, json, os, io
import numpy as np
from PIL import Image, ImageDraw
cfg = json.loads(sys.argv[1])
rutas, tmp, hojas = cfg["rutas"], cfg["destino"], cfg["hojas"]
ox, oy = cfg["origen"]; m = cfg["margen"]; UNIF = cfg["unif"]
import importlib.util
spec = importlib.util.spec_from_file_location("marco_camara", cfg["marco"])
mc = importlib.util.module_from_spec(spec); spec.loader.exec_module(mc)
def figura(W, H, g, S=4):
    # máscara antialias de la figura g = (forma, a, b, c, d) con g en píxeles de la lámina; S = factor de supermuestreo
    k = Image.new("L", (W * S, H * S), 0); d = ImageDraw.Draw(k)
    if g[0] == "c":
        cx, cy, r = g[1:4]; d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=255)
    else:
        x0, y0, x1, y1 = g[1:5]; d.rectangle([x0 * S, y0 * S, x1 * S, y1 * S], fill=255)
    return k.resize((W, H), Image.LANCZOS)
def crece(g, e):
    return ("c", g[1], g[2], g[3] + e) if g[0] == "c" else ("r", g[1] - e, g[2] - e, g[3] + e, g[4] + e)
if cfg["forma"] == "c":
    cx, cy, r = cfg["circulo"]; base = ("c", cx - ox, cy - oy, r + m)
else:
    x0, y0, x1, y1 = cfg["caja"]; base = ("r", x0 - ox - m, y0 - oy - m, x1 - ox + m, y1 - oy + m)
res, fichas = [], []
# Una lámina cuenta como con cámara solo si Vision halla un rostro en el recuadro de la cámara ampliado ×1,25 y agrandado ×3
# (marco_camara.rostro_en_camara). Sin rostro en el recuadro: con `movil` se busca un rostro en el resto de la lámina (cámara que
# cambió de lugar) y se tapa con la misma figura centrada en él; sin `movil` solo se lista. Si una línea de texto de la lámina cruza el
# borde de la figura (texto que seguía bajo la cámara) no se tapa: se lista para decidir a ojo.
MOVIL = cfg.get("movil", False)
def texto_cruza(im, g):
    # líneas de texto (Vision) que quedan en parte dentro y en parte fuera de la figura g; [] si no hay o Vision no está
    # Vision en un proceso hijo con tope de tiempo (vision_tope, cargado por marco_camara)
    b = io.BytesIO(); im.save(b, "PNG")
    try:
        lineas = mc.vision_tope.ocr(png=b.getvalue()) or []
    except Exception:
        return []
    W, H = im.size
    gx0, gy0, gx1, gy1 = (g[1] - g[3], g[2] - g[3], g[1] + g[3], g[2] + g[3]) if g[0] == "c" else g[1:5]
    out = []
    for o in lineas:
        t = o["t"]
        if sum(c.isalnum() for c in t) < 4:
            continue
        x0, y0, x1, y1 = o["b"]
        lx0, ly0, lx1, ly1 = x0 * W, y0 * H, x1 * W, y1 * H
        ix = max(0, min(lx1, gx1) - max(lx0, gx0)); iy = max(0, min(ly1, gy1) - max(ly0, gy0))
        frac = ix * iy / max(1, (lx1 - lx0) * (ly1 - ly0))
        if 0.05 < frac < 0.9:
            out.append(t[:30])
    return out
def rostro_movil(im, W, H, bbox):
    # el rostro más grande fuera del recuadro fijo, de tamaño parecido a la cámara; (cx, cy, alto del rostro) o None
    esc = 3 if W < 1000 else 2
    b = io.BytesIO(); im.resize((W * esc, H * esc), Image.LANCZOS).save(b, "PNG")
    R = mc.rostros(b.getvalue()) or []
    bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    mejor = None
    for fx0, fy0, fx1, fy1 in R:
        x0, y0, x1, y1 = fx0 * W, fy0 * H, fx1 * W, fy1 * H
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if bbox[0] <= cx <= bbox[2] and bbox[1] <= cy <= bbox[3]:
            continue
        if not (0.2 * bh <= (y1 - y0) <= 1.0 * bh):
            continue
        if mejor is None or (y1 - y0) > mejor[2]:
            mejor = (cx, cy, y1 - y0)
    return mejor
def circulo_camara(im, cx, cy, fh):
    # ajusta un círculo al borde de la cámara alrededor del rostro (Hough sobre los bordes de la imagen): centro a ±0,7 × alto del rostro del
    # centro del rostro y radio de 0,9 a 1,7 × ese alto. Devuelve (x, y, r, puntaje) o None; el puntaje es la fracción de la circunferencia que cae en un borde.
    W, H = im.size
    gr = np.asarray(im.convert("L")).astype(float)
    gy, gx = np.gradient(gr)
    mag = np.hypot(gx, gy)
    mag = np.maximum.reduce([mag, np.roll(mag, 1, 0), np.roll(mag, -1, 0), np.roll(mag, 1, 1), np.roll(mag, -1, 1)])   # borde engrosado 1 px
    edge = mag > max(6.0, float(np.percentile(mag, 88)))
    ang = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    mejor = None
    paso = max(2, int(fh / 20))
    for r in np.arange(0.9 * fh, 1.7 * fh + 1, max(2, fh / 20)):
        for dx in np.arange(-0.7 * fh, 0.7 * fh + 1, paso):
            for dy in np.arange(-0.7 * fh, 0.7 * fh + 1, paso):
                px = np.rint(cx + dx + r * np.cos(ang)).astype(int); py = np.rint(cy + dy + r * np.sin(ang)).astype(int)
                dentro = (px >= 0) & (px < W) & (py >= 0) & (py < H)
                if dentro.sum() < 0.8 * len(ang):
                    continue
                sc = float(edge[py[dentro], px[dentro]].sum()) / len(ang)
                if mejor is None or sc > mejor[3]:
                    mejor = (cx + dx, cy + dy, float(r), sc)
    return mejor
def mover(g, im, cx, cy, fh, W, H):
    # figura de la cámara en otro lugar, o None si no se puede fijar con seguridad. Círculo: la cámara cambia de tamaño y de lugar, así que
    # se ajusta al borde con circulo_camara (puntaje mínimo 0,6). Rectángulo: la misma figura centrada en el rostro.
    if g[0] == "c":
        c = circulo_camara(im, cx, cy, fh)
        if c is None or c[3] < 0.6:
            return None
        return ("c", c[0], c[1], c[2] + m)
    gx0, gy0, gx1, gy1 = g[1:5]
    w, h = gx1 - gx0, gy1 - gy0
    nx0 = min(max(0, cx - w / 2), W - w); ny0 = min(max(0, cy - h / 2), H - h)
    return ("r", nx0, ny0, nx0 + w, ny0 + h)
datos = []
for i, ruta in enumerate(rutas, 1):
    im = Image.open(ruta).convert("RGB"); W, H = im.size
    if base[0] == "c":
        bx0, by0, bx1, by1 = base[1] - base[3], base[2] - base[3], base[1] + base[3], base[2] + base[3]
    else:
        bx0, by0, bx1, by1 = base[1:5]
    cara = mc.rostro_en_camara(im, (bx0, by0, bx1, by1))
    if cara is None:
        sys.exit("falta Vision (pyobjc-framework-Vision): sin el detector de rostros no se confirma la cámara")
    datos.append((i, ruta, im, W, H, cara, (bx0, by0, bx1, by1)))
for i, ruta, im, W, H, cara, bbox in datos:
    bx0, by0, bx1, by1 = bbox
    g, movil = base, False
    pos = rostro_movil(im, W, H, bbox)      # rostro con el centro fuera del recuadro fijo: la cámara no está donde se marcó
    if not cara or pos is not None:
        if pos is None:
            res.append({"n": i, "res": "sin_camara"}); continue
        g = mover(base, im, pos[0], pos[1], pos[2], W, H)
        if not MOVIL or g is None:
            res.append({"n": i, "res": "posible_movil", "centro": [int(pos[0]), int(pos[1])], "sin_borde": MOVIL}); continue
        movil = True
    cruza = texto_cruza(im, g)
    if cruza:
        res.append({"n": i, "res": "texto_cruza", "texto": cruza[:2], "movil": movil}); continue
    mask = figura(W, H, g)
    anillo = np.array(figura(W, H, crece(g, 8))).astype(int) - np.array(figura(W, H, crece(g, 3))).astype(int) > 127
    a = np.asarray(im).astype(int)
    px = a[anillo]
    if len(px) < 30:
        res.append({"n": i, "res": "sin_anillo"}); continue
    color = tuple(int(v) for v in np.median(px, axis=0))
    cerca = float((np.abs(px - np.array(color)).max(axis=1) <= 12).mean())
    if cerca < UNIF:
        color = (255, 255, 255)     # fondo no uniforme (foto, imagen, banda): blanco, el color que más suele rodear a la cámara
    out = Image.composite(Image.new("RGB", (W, H), color), im, mask)
    out.save(os.path.join(tmp, os.path.basename(ruta)), "WEBP", quality=80, method=6)
    res.append({"n": i, "res": "tapada", "color": color, "uniforme": round(cerca, 2), "ok": cerca >= UNIF, "movil": movil})
    pad = 30
    gb = (g[1] - g[3], g[2] - g[3], g[1] + g[3], g[2] + g[3]) if g[0] == "c" else g[1:5]
    caja = (int(max(0, gb[0] - pad)), int(max(0, gb[1] - pad)), int(min(W, gb[2] + pad)), int(min(H, gb[3] + pad)))
    fichas.append((i, cerca >= UNIF, im.crop(caja), out.crop(caja), movil))
nombres = []
if fichas and hojas:
    tw = max(f[2].width for f in fichas); th = max(f[2].height for f in fichas)
    por, cols = 12, 3
    for h in range(0, len(fichas), por):
        grupo = fichas[h:h + por]; filas = (len(grupo) + cols - 1) // cols
        hoja = Image.new("RGB", (cols * (2 * tw + 20) + 10, filas * (th + 30) + 10), (255, 255, 255)); d = ImageDraw.Draw(hoja)
        for j, (n, ok, a0, d0, mov) in enumerate(grupo):
            x = 10 + (j % cols) * (2 * tw + 20); y = 10 + (j // cols) * (th + 30)
            d.text((x, y), f"L{n}" + ("  CÁMARA MÓVIL" if mov else "") + ("" if ok else "  FONDO NO UNIFORME"), fill=(200, 0, 0) if (not ok or mov) else (0, 0, 0))
            hoja.paste(a0, (x, y + 16)); hoja.paste(d0, (x + tw + 10, y + 16))
        p = f"{hojas}_{h // por + 1}.png"; hoja.save(p); nombres.append(p)
print(json.dumps({"res": res, "hojas": nombres}))
"""


def _parse_camara(cam):
    """(forma, circulo|None, caja_cam) desde el texto de la propiedad `camara` de la nota, o None si no hay cámara marcada."""
    if not cam or cam.lower().startswith("ninguna"):
        return None
    mc = re.search(r"caja (\d+),(\d+),(\d+),(\d+)", cam)
    if not mc:
        return None
    circ = re.search(r"centro (\d+),(\d+) radio (\d+)", cam)
    return ("c" if circ else "r"), ([int(v) for v in circ.groups()] if circ else None), [int(v) for v in mc.groups()]


MARGEN_CAMARA = 4      # px hacia afuera del borde detectado de la cámara
UNIFORME_ANILLO = 0.85  # fracción mínima del anillo exterior que debe parecerse al color de relleno


def _camara_nota_auto(I, x, motivo, ejecutar, movil=False):
    """camara --auto: tapa la cámara que la nota ya trae marcada (propiedad `camara`) en cada lámina donde Vision halla un rostro
    dentro del recuadro. Relleno plano con la mediana de un anillo de 3 a 8 px fuera de la figura (blanco si ese anillo no es uniforme); avisa esas láminas.
    Con `movil` también tapa, con la misma figura centrada en el rostro, las láminas donde la cámara cambió de lugar; sin `movil` solo las lista.
    Nunca tapa donde una línea de texto de la lámina cruza el borde de la figura: las lista."""
    rel = f"{I['carpeta']}/{x}"
    t, fm = cc.leer_nota(rel)
    if "(tapada el " in cc.prop_nota(fm, "camara"):
        print(f"== {rel}\n   la cámara ya está tapada ({cc.prop_nota(fm, 'camara').split('(')[-1].rstrip(')')}): no se repite")
        return
    pc = _parse_camara(cc.prop_nota(fm, "camara"))
    if not pc:
        sys.exit("camara --auto: la nota no trae una cámara detectada en la propiedad `camara`")
    forma, circ, caja_cam = pc
    if cc.prop_nota(fm, "tramos"):
        sys.exit("camara --auto: la nota tiene `tramos` (varias cajas): el origen de cada lámina depende del tramo; usar `camara --cuadros`")
    caja = [int(v) for v in cc.prop_nota(fm, "caja").split(",")]
    rutas = _webp_nota(I, x)
    if caja_cam[2] <= caja[0] or caja_cam[0] >= caja[2] or caja_cam[3] <= caja[1] or caja_cam[1] >= caja[3]:
        print(f"== {rel}\n   la cámara cae fuera de la lámina: no hay nada que tapar")
        return
    tmp = tempfile.mkdtemp(prefix="camara_")
    hojas = os.path.join(tempfile.gettempdir(), "camara_auto_" + re.sub(r"\W+", "_", I["nombre"])[:40])
    cfg = {"rutas": rutas, "destino": tmp, "hojas": hojas, "origen": caja[:2], "margen": MARGEN_CAMARA, "unif": UNIFORME_ANILLO, "marco": os.path.join(os.path.dirname(os.path.abspath(__file__)), "marco_camara.py"),
           "forma": forma, "circulo": circ, "caja": caja_cam, "movil": movil}
    r = subprocess.run(["uv", "run", "-q", "--python", "3.13", "--with", "pillow", "--with", "numpy", "--with", "pyobjc-framework-Vision",
                        "python", "-I", "-c", _CAMARA_AUTO_PY, json.dumps(cfg)], capture_output=True, text=True)
    if r.returncode:
        shutil.rmtree(tmp, ignore_errors=True)
        sys.exit(f"camara --auto: falló ({r.stderr.strip()[-300:]}); no se tocó el vault")
    sal = json.loads(r.stdout.strip().splitlines()[-1])
    res = sal["res"]
    ps = [d["n"] for d in res if d["res"] == "tapada"]
    sin = [d["n"] for d in res if d["res"] in ("sin_camara", "sin_anillo")]
    movs = [d["n"] for d in res if d["res"] == "tapada" and d.get("movil")]
    posibles = [d for d in res if d["res"] == "posible_movil"]
    cruzan = [d for d in res if d["res"] == "texto_cruza"]
    raros = [d["n"] for d in res if d["res"] == "tapada" and not d["ok"]]
    hoy = datetime.date.today().isoformat()
    fig = (f"círculo centro {circ[0]},{circ[1]} radio {circ[2]}" if forma == "c" else f"rectángulo {caja_cam[0]},{caja_cam[1]},{caja_cam[2]},{caja_cam[3]}")
    print(f"== {rel}\n   cámara marcada: {fig} (+{MARGEN_CAMARA} px de margen)\n"
          f"   se taparía en {len(ps)} de {len(rutas)} láminas ({_resumen_paginas(ps) if ps else 'ninguna'})\n"
          f"   sin rostro en ninguna parte, NO se tocan (revisar a ojo si la cámara está): {_resumen_paginas(sin) if sin else 'ninguna'}\n"
          f"   cámara en otro lugar, tapada con --movil: {_resumen_paginas(movs) if movs else 'ninguna'}\n"
          + (f"   POSIBLE cámara en otro lugar, NO se tapa sin --movil (mirar la lámina): "
             + ", ".join(f"L{d['n']} (rostro hacia {d['centro'][0]},{d['centro'][1]})" for d in posibles) + "\n" if posibles else "")
          + (f"   texto de la lámina cruza el borde de la cámara, NO se tapa (decidir a ojo): "
             + ", ".join(f"L{d['n']} («{d['texto'][0]}»)" for d in cruzan) + "\n" if cruzan else "") +
          f"   fondo no uniforme (mirar el antes/después): {_resumen_paginas(raros) if raros else 'ninguna'}\n"
          f"   antes/después: " + (" ".join(sal["hojas"]) or "-"))
    if not ejecutar or not ps:
        shutil.rmtree(tmp, ignore_errors=True)
        if not ps:
            print("\n(No hay láminas para tapar.)")
        else:
            print(f"\n(Simulación: agregar --ejecutar para aplicarlo. Respaldo previo de esas WebP en {RESPALDOS}/{hoy}__…; el sello se quita.)")
        return
    respaldo = _respaldo_nota(I, x, [rutas[p - 1] for p in ps], hoy)
    for p in ps:
        shutil.copy2(os.path.join(tmp, os.path.basename(rutas[p - 1])), rutas[p - 1])
    motivo = (motivo or "cámara del docente sobre la lámina").replace(chr(34), chr(39))
    t, fm = cc.leer_nota(rel)
    fm = fijar_nota(fm, "editado", lista_nota(fm, "editado") + [
        f"{hoy}: CÁMARA TAPADA en L{_resumen_paginas(ps)} de {len(rutas)} ({motivo}; {fig}, margen {MARGEN_CAMARA} px, relleno plano del color del fondo; "
        f"sin rostro, sin tapar: {_resumen_paginas(sin) if sin else 'ninguna'}; cámara móvil tapada en: {_resumen_paginas(movs) if movs else 'ninguna'}; "
        f"sin tapar por texto bajo la cámara: {_resumen_paginas([d['n'] for d in cruzan]) if cruzan else 'ninguna'}); el contenido que tapaba no se recupera"])
    fm = re.sub(r"\(solo marcada, sin tapar\)", f"(tapada el {hoy} en {len(ps)} láminas)", fm)
    escribir_nota_txt(rel, fijar_nota(fm, "calidad", ""), t.split("---", 2)[2])
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"   ✓ {len(ps)} WebP rellenadas; originales en {respaldo}\n   Siguiente: `mosaico {I['carpeta']}`, mirarlo, y `sellar {I['carpeta']} --visto`.")


def _webp_nota(I, x):
    """Rutas absolutas de las WebP de la nota, en el orden de sus secciones."""
    t, _ = cc.leer_nota(f"{I['carpeta']}/{x}")
    # Obsidian reescribe a ruta completa los enlaces al mover WebP de otras clases: se aceptan ambas formas (en orden de aparición)
    return [cc.abs_(f"{I['carpeta']}/{r}") for r in re.findall(r"^!\[\[(?:[^\]|\n]*/)?(Láminas/L\d+\.webp)\]\]", t, re.M)]


def _respaldo_nota(I, x, archivos, hoy):
    """Copia la nota y las WebP que se van a tocar a <respaldos>/laminas/<fecha>__<nota>/ (fuera de OneDrive)."""
    d = os.path.join(RESPALDOS, f"{hoy}__{os.path.splitext(x)[0]}")
    k = 1
    while os.path.exists(d):
        k += 1
        d = os.path.join(RESPALDOS, f"{hoy}__{k}__{os.path.splitext(x)[0]}")
    os.makedirs(os.path.join(d, cc.LAMINAS))
    shutil.copy2(cc.abs_(f"{I['carpeta']}/{x}"), d)
    for a in archivos:
        shutil.copy2(a, os.path.join(d, cc.LAMINAS))
    return d


def _mosaico_nota(I, x):
    rutas = _webp_nota(I, x)
    r = subprocess.run(["uv", "run", "-q", "--with", "pillow", "python", "-I", "-c", _THUMBS_NOTA_PY, json.dumps(rutas),
                        os.path.join(tempfile.gettempdir(), "mosaico_nota_" + re.sub(r"\W+", "_", I["nombre"])), "8", "40"],
                       capture_output=True, text=True)
    print(f"== {I['carpeta']}/{x}")
    print(r.stdout.strip() or r.stderr.strip())


def _sellar_nota(I, x, sello, completo=False, acepta=()):
    """Sella una nota de láminas tras correr el control automático. Devuelve False si no se selló por un FALLA o porque el control no corrió."""
    rel = f"{I['carpeta']}/{x}"
    _, fm = cc.leer_nota(rel)
    if cc.prop_nota(fm, "calidad"):
        print(f"ya tenía sello: {rel}")
        return True
    inf = cc.control_laminas(I["carpeta"], completo)
    if inf is None:
        print(f"NO SE SELLA {rel}: el control automático no corrió (ver el error arriba); sin él no se puede afirmar que cumple")
        return False
    fallas = cc.imprimir_control(inf)
    aceptadas = [c for c in inf["comprobaciones"] if c["estado"] == "FALLA" and c["id"] in acepta]
    fallas = [f for f in fallas if f.split(":", 1)[0] not in {c["id"] for c in aceptadas}]
    if fallas:
        print(f"NO SE SELLA {rel}: el control automático da FALLA ({len(fallas)}). Corregir (`camara`, `depurar`, `laminas_video.py`…), "
              f"volver a `mosaico` y a `sellar`.")
        return False
    sello = sello + " · " + anotacion_control(inf)
    if aceptadas:
        sello = sello.replace("control automático: FALLA", "control automático: REVISAR (con FALLA aceptado)", 1)   # sin otros FALLA: el veredicto sin lo aceptado
        sello += "; FALLA aceptado: " + ", ".join(f"{c['id']} ({_laminas_corto(c['laminas']) if c['laminas'] else 'toda la clase'})" for c in aceptadas)
    t, fm = cc.leer_nota(rel)
    escribir_nota_txt(rel, fijar_nota(fm, "calidad", '"' + sello.replace('"', "'") + '"'), t.split("---", 2)[2])
    _, fm = cc.leer_nota(rel)
    print(("sellado: " if cc.prop_nota(fm, "calidad") else "NO SE PUDO SELLAR: ") + rel)
    return True


def _enlaces_ajenos(carpeta):
    """Notas de FUERA de la carpeta que mencionan una lámina `L##.webp`: {ruta relativa: texto}. Obsidian, al renombrar
    `Láminas/L05.webp`, reescribe en esas notas los enlaces que resuelve (por nombre corto) a ese archivo, aunque apunten a
    la lámina de otra clase. Se guarda su texto antes de renombrar para comprobarlo y restaurarlo después."""
    r = subprocess.run(["grep", "-rlE", r"L[0-9]+\.webp", "--include=*.md", cc.RAIZ], capture_output=True, text=True)
    propia = cc.abs_(carpeta) + os.sep
    res = {}
    for ruta in r.stdout.splitlines():
        if not cc.nfc(ruta).startswith(cc.nfc(propia)):
            with open(ruta, encoding="utf-8") as f:
                res[ruta] = f.read()
    return res


def _restaurar_ajenos(antes):
    """Compara con lo guardado por `_enlaces_ajenos`; si Obsidian cambió alguna nota ajena, restaura su texto y avisa."""
    cambiadas = []
    for ruta, texto in antes.items():
        try:
            with open(ruta, encoding="utf-8") as f:
                ahora = f.read()
        except OSError:
            continue
        if ahora != texto:
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(texto)
            cambiadas.append(os.path.relpath(ruta, cc.RAIZ))
    return cambiadas


def _depurar_nota(I, x, quitar, motivo, ejecutar, candidatas):
    rel = f"{I['carpeta']}/{x}"
    t, fm = cc.leer_nota(rel)
    cab, secs = cc.secciones_nota(t)
    n = len(secs)
    rutas = _webp_nota(I, x)
    if len(rutas) != n and not candidatas:
        sys.exit(f"depurar: la nota tiene {n} secciones pero {len(rutas)} enlaces a Láminas/L##.webp; con eso las WebP no se corresponden con las secciones. "
                 "Corregir antes (`lote_laminas.py enlaces --ejecutar` si Obsidian reescribió los enlaces) y repetir.")
    if candidatas:
        r = subprocess.run(["uv", "run", "-q", "--with", "pillow", "--with", "numpy", "python", "-I", "-c", _CAND_NOTA_PY, json.dumps(rutas)],
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"no se pudo medir: {r.stderr.strip()[-200:]}")
        c = json.loads(r.stdout)
        print(f"== {rel}\n   láminas oscuras: {_resumen_paginas(c['oscuras']) or 'ninguna'}\n"
              f"   casi iguales a una de las 15 anteriores (bloques 8×8, diferencia máxima < 3 sobre 255): "
              f"{_resumen_paginas(c['repetidas']) or 'ninguna'}")
        inf = cc.control_laminas(I["carpeta"])
        if inf is None:
            print("   (el control automático no corrió: sin él no se listan las que parecen interfaz del editor o de Zoom)")
        else:
            por = {k["id"]: k for k in inf["comprobaciones"]}
            ui = por.get("no_diapositiva", {}).get("laminas", [])
            print(f"   parecen interfaz del editor o de Zoom/Meet (texto de la nota, control no_diapositiva): {_resumen_paginas(ui) or 'ninguna'}\n"
                  f"   duran menos de 4 s (control duracion): {_resumen_paginas(por.get('duracion', {}).get('laminas', [])) or 'ninguna'}")
        print("   Es una sugerencia: mirar el mosaico (`mosaico`) antes de quitar nada; una lámina que repite a otra puede ser un regreso real.")
        return
    if not quitar or not motivo:
        sys.exit("depurar: --quitar 3,5-7 y --motivo «texto» (o --candidatas)")
    ps = _paginas(quitar)
    if not ps or ps[0] < 1 or ps[-1] > n or len(ps) >= n:
        sys.exit(f"depurar: láminas fuera de 1-{n} o se quitarían todas")
    if I["apunte"] and re.search(r"!\[\[(?:Láminas/)?L\d+\.webp", open(cc.abs_(f"{I['carpeta']}/{I['apunte']}"), encoding="utf-8").read()):
        sys.exit("depurar: el apunte ya incrusta láminas L##.webp y al renumerar quedarían mal; depurar va antes del apunte")
    minutos = {num: (re.search(r"^\*\*(\d+:\d\d–\d+:\d\d)\*\*", sec, re.M) or [None, "?"])[1] for num, sec in secs}
    hoy = datetime.date.today().isoformat()
    print(f"== {rel}\n   quitar {len(ps)} de {n} láminas ({_resumen_paginas(ps)}): {motivo}\n"
          f"   respaldo: la nota y esas WebP en {RESPALDOS}/{hoy}__…\n"
          f"   quedan {n - len(ps)}: se renumeran L1…L{n - len(ps)} y se renombran sus WebP; el sello de calidad se quita")
    if not ejecutar:
        print("\n(Simulación: agregar --ejecutar para aplicarlo.)")
        return
    respaldo = _respaldo_nota(I, x, [rutas[p - 1] for p in ps if os.path.exists(rutas[p - 1])], hoy)
    ajenas = _enlaces_ajenos(I["carpeta"])             # red de seguridad: comprueba que ninguna nota ajena cambió
    for p in ps:                                        # las WebP quitadas, a la papelera de Obsidian (las que ya no están se saltan:
        if os.path.exists(rutas[p - 1]):               # repetir el comando tras un corte a mitad retoma desde aquí)
            cc.a_papelera(os.path.relpath(rutas[p - 1], cc.RAIZ))
    quedan = [num for num, _ in secs if num not in ps]
    # Renumerar EN DISCO, no con Obsidian (2026-12-16): con `alwaysUpdateLinks`, cada `obsidian move` reescribía los enlaces
    # `L##.webp` de notas de otras clases (97 notas en la clase 2 de curso C; en la 27 un ETIMEDOUT a mitad dejó embeds dentro
    # del texto). Un renombre en disco no reescribe nada: la nota de la clase se escribe aquí abajo con los nombres nuevos.
    # Orden ascendente: el destino de cada una ya quedó libre (quitada o renombrada antes).
    for nuevo, viejo in enumerate(quedan, 1):
        if nuevo != viejo:
            dst = cc.abs_(f"{I['carpeta']}/{cc.LAMINAS}/L{nuevo:02d}.webp")
            if os.path.exists(dst):
                sys.exit(f"depurar: ya existe {os.path.relpath(dst, cc.RAIZ)}; no se renombró nada más (respaldo en {respaldo})")
            os.rename(rutas[viejo - 1], dst)
    restauradas = _restaurar_ajenos(ajenas)
    partes = []
    for nuevo, viejo in enumerate(quedan, 1):
        sec = dict(secs)[viejo]
        sec = re.sub(r"^## L\d+\s*$", f"## L{nuevo}", sec, count=1, flags=re.M)
        sec = re.sub(r"^!\[\[[^\]]*\]\]", f"![[{cc.LAMINAS}/L{nuevo:02d}.webp]]", sec, count=1, flags=re.M)
        partes.append(sec)
    prev = lista_nota(fm, "depuradas") + [minutos[p] for p in ps]
    fm2 = fijar_nota(fm, "n_laminas", str(len(quedan)))
    fm2 = fijar_nota(fm2, "depuradas", prev)
    fm2 = fijar_nota(fm2, "editado", lista_nota(fm, "editado") + [f"{hoy}: quitadas L{_resumen_paginas(ps)} de {n} ({motivo.replace(chr(34), chr(39))})"])
    fm2 = fijar_nota(fm2, "calidad", "")
    escribir_nota_txt(rel, fm2, cab.split("---", 2)[2] + "".join(partes))
    print(f"   ✓ {x}: {n} → {len(quedan)} láminas; respaldo en {respaldo}")
    time.sleep(5)                                       # Obsidian guarda con retraso: segunda pasada sobre las notas ajenas
    restauradas += [r for r in _restaurar_ajenos(ajenas) if r not in restauradas]
    if restauradas:
        print(f"   AVISO: cambiaron {len(restauradas)} nota(s) de otras carpetas durante el renumerado; se restauró su texto:\n"
              + "\n".join(f"     {r}" for r in restauradas)
              + "\n   (Obsidian puede tardar en guardar: repetir `git status` en un minuto y revisar que no vuelvan a cambiar.)")
    print(f"   Siguiente: `mosaico {I['carpeta']}`, mirarlo, y `sellar {I['carpeta']} --visto`.")


def _camara_nota(I, x, cuadros, motivo, ejecutar, vista, auto=False, movil=False):
    if auto:
        return _camara_nota_auto(I, x, motivo, ejecutar, movil)
    rel = f"{I['carpeta']}/{x}"
    rutas = _webp_nota(I, x)
    if vista:
        base = os.path.join(tempfile.gettempdir(), f"camara_vista_{re.sub(r'[^A-Za-z0-9]+', '_', I['nombre'])[:40]}")
        r = subprocess.run(["uv", "run", "-q", "--with", "pillow", "python", "-I", "-c", _VISTA_NOTA_PY, json.dumps(rutas), base],
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"no se pudo generar la vista: {r.stderr.strip()[-200:]}")
        print(f"== {rel}\n   Hojas con cuadrícula (fracciones del ancho en rojo y del alto en azul), 12 láminas por hoja:\n"
              + "\n".join("   " + t for t in r.stdout.split()))
        return
    if not cuadros or not motivo:
        sys.exit('camara: --cuadros "3:0.00,0.00,0.22,0.30; 5:0.78,0.70,1,1" --motivo «texto» (o --vista)')
    C = _cuadros_camara(cuadros, len(rutas))
    ps = sorted(C)
    hoy = datetime.date.today().isoformat()
    print(f"== {rel}\n   tapar {sum(len(v) for v in C.values())} cuadro(s) en {len(ps)} de {len(rutas)} láminas ({_resumen_paginas(ps)}): {motivo}\n"
          f"   respaldo de esas WebP en {RESPALDOS}/{hoy}__…\n   el sello de calidad se quita (volver a `mosaico` y `sellar`)")
    if not ejecutar:
        print("\n(Simulación: agregar --ejecutar para aplicarlo.)")
        return
    tmp = tempfile.mkdtemp(prefix="camara_")
    r = subprocess.run(["uv", "run", "-q", "--with", "pillow", "python", "-I", "-c", _CAMARA_NOTA_PY,
                        json.dumps({str(k): v for k, v in C.items()}), json.dumps(rutas), tmp], capture_output=True, text=True)
    if r.returncode or r.stdout.split() != [str(len(ps))]:
        sys.exit(f"camara: falló la edición ({r.stderr.strip()[-200:] or r.stdout.strip()}); no se tocó el vault")
    respaldo = _respaldo_nota(I, x, [rutas[p - 1] for p in ps], hoy)
    for p in ps:
        shutil.copy2(os.path.join(tmp, os.path.basename(rutas[p - 1])), rutas[p - 1])
    t, fm = cc.leer_nota(rel)
    fm = fijar_nota(fm, "editado", lista_nota(fm, "editado") + [f"{hoy}: CÁMARA TAPADA en L{_resumen_paginas(ps)} de {len(rutas)} ({motivo.replace(chr(34), chr(39))}); cuadros a mano, el contenido que tapaban no se recupera"])
    escribir_nota_txt(rel, fijar_nota(fm, "calidad", ""), t.split("---", 2)[2])
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"   ✓ {len(ps)} WebP rellenadas; originales en {respaldo}\n   Siguiente: `mosaico {I['carpeta']}`, mirarlo, y `sellar {I['carpeta']} --visto`.")


_MOSAICO_PY = r"""
import sys, glob
from PIL import Image, ImageDraw
d, salida, cols, por = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
fs = sorted(glob.glob(d + "/p-*.png")); ims = [Image.open(f).convert("RGB") for f in fs]
w, h = max(i.width for i in ims), max(i.height for i in ims)
for k in range(0, len(ims), por):
    ch = ims[k:k + por]; filas = (len(ch) + cols - 1) // cols
    M = Image.new("RGB", (cols * w, filas * h), "white")
    for j, im in enumerate(ch):
        x, y = (j % cols) * w, (j // cols) * h; M.paste(im, (x, y)); ImageDraw.Draw(M).text((x + 3, y + 3), str(k + j + 1), fill="red")
    M.save(f"{salida}_{k // por + 1}.png"); print(f"{salida}_{k // por + 1}.png")
"""

_SELLAR_PY = r"""
import sys, pymupdf
d = pymupdf.open(sys.argv[1]); m = d.metadata
m["subject"] = ((m.get("subject") or "").rstrip(" .;") + "; " + sys.argv[2]).strip("; ")
d.set_metadata(m); d.save(sys.argv[1], incremental=True, encryption=pymupdf.PDF_ENCRYPT_KEEP)
"""


def _pdfs_video(carpetas, lecturas=()):
    for c in carpetas:
        I = cc.inventario(c, None, lecturas)
        for x in I["pdf_video"]:
            yield I, x


def _notas_laminas(carpetas, lecturas=()):
    for c in carpetas:
        I = cc.inventario(c, None, lecturas)
        for x in I["nota_lam"]:
            yield I, x


def cmd_mosaico(carpetas, lecturas=()):
    """Deja mosaicos de las láminas del video (PDF o nota con WebP) para mirarlos antes de sellar (no escribe en el vault)."""
    hay = False
    for I, x in _notas_laminas(carpetas, lecturas):
        hay = True
        _mosaico_nota(I, x)
    for I, x in _pdfs_video(carpetas, lecturas):
        hay = True
        t = tempfile.mkdtemp(prefix="mosaico_")
        subprocess.run(["pdftoppm", "-r", "36", "-png", cc.abs_(f"{I['carpeta']}/{x}"), t + "/p"], check=True)
        r = subprocess.run(["uv", "run", "-q", "--with", "pillow", "python", "-I", "-c", _MOSAICO_PY, t,
                            os.path.join(tempfile.gettempdir(), "mosaico_" + re.sub(r"\W+", "_", I["nombre"])), "8", "40"],
                           capture_output=True, text=True)
        print(f"== {I['carpeta']}/{x}")
        print(r.stdout.strip() or r.stderr.strip())
    if not hay:
        print("ninguna carpeta tiene PDF de láminas generado del video")
        return
    print("\nMirar: texto cortado en los bordes, galería de participantes (fondo negro con rostros), barra del editor de "
          "PowerPoint, miniatura de cámara tapando contenido, páginas repetidas por vaivén y láminas ilegibles.\n"
          "Si está bien: `sellar CARPETA --visto [--nota \"límites que se aceptan\"]`.")


def cmd_sellar(carpetas, visto, nota, lecturas=(), completo=False, acepta=()):
    """Estampa «calidad revisada a ojo» en el Subject de los PDF del video. Exige --visto: lo afirma quien miró el mosaico."""
    if not visto:
        sys.exit("sellar: solo después de mirar el mosaico (`mosaico CARPETA`); confirmarlo con --visto")
    if acepta and not nota:
        sys.exit("sellar: --acepta exige --nota que explique por qué el FALLA es un límite del video")
    hoy = datetime.date.today().isoformat()
    sello = f"{cc.SELLO_CALIDAD} {hoy}" + (f" ({nota})" if nota else "")
    sin_sellar = 0
    for I, x in _notas_laminas(carpetas, lecturas):
        sin_sellar += not _sellar_nota(I, x, sello, completo, acepta)
    for I, x in _pdfs_video(carpetas, lecturas):
        ruta = cc.abs_(f"{I['carpeta']}/{x}")
        if cc.SELLO_CALIDAD in subprocess.run(["pdfinfo", ruta], capture_output=True, text=True).stdout:
            print(f"ya tenía sello: {I['carpeta']}/{x}")
            continue
        r = subprocess.run(["uv", "run", "-q", "--with", "pymupdf", "python", "-I", "-c", _SELLAR_PY, ruta, sello],
                           capture_output=True, text=True)
        ok = cc.SELLO_CALIDAD in subprocess.run(["pdfinfo", ruta], capture_output=True, text=True).stdout
        print(("sellado: " if ok else f"NO SE PUDO SELLAR ({r.stderr.strip()[-120:]}): ") + f"{I['carpeta']}/{x}")
    if sin_sellar:
        sys.exit(1)
RESPALDOS = os.path.join(cv.RESPALDOS, "laminas")


_DEPURAR_PY = r"""
import sys, json, pymupdf
src, dst, quitar, nota, sello = sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), sys.argv[4], sys.argv[5]
d = pymupdf.open(src); n = len(d)
d.select([i for i in range(n) if i + 1 not in quitar])
m = d.metadata
partes = [p.strip() for p in (m.get("subject") or "").split(";") if p.strip() and not p.strip().startswith(sello)]
partes.append(nota)
m["subject"] = "; ".join(partes)
d.set_metadata(m); d.save(dst, garbage=3, deflate=True); print(n, len(pymupdf.open(dst)))
"""

_CAND_PY = r"""
import sys, json, pymupdf, numpy as np
d = pymupdf.open(sys.argv[1]); previas = []; out = {"oscuras": [], "repetidas": []}
for i, p in enumerate(d):
    pm = p.get_pixmap(matrix=pymupdf.Matrix(0.25, 0.25), colorspace=pymupdf.csGRAY)
    a = np.frombuffer(pm.samples, dtype=np.uint8).reshape(pm.height, pm.width).astype(float)
    if a.mean() < 20: out["oscuras"].append(i + 1)
    h, w = a.shape; b = a[:h // 8 * 8, :w // 8 * 8].reshape(8, h // 8, 8, w // 8).mean(axis=(1, 3))
    if any(q.shape == b.shape and np.abs(b - q).max() < 3 for q in previas): out["repetidas"].append(i + 1)
    previas = (previas + [b])[-2:]
print(json.dumps(out))
"""


def _paginas(texto):
    out = set()
    for t in texto.split(","):
        t = t.strip()
        if "-" in t:
            a, b = t.split("-")
            out |= set(range(int(a), int(b) + 1))
        elif t:
            out.add(int(t))
    return sorted(out)


def _resumen_paginas(ps):
    out, i = [], 0
    while i < len(ps):
        j = i
        while j + 1 < len(ps) and ps[j + 1] == ps[j] + 1:
            j += 1
        out.append(str(ps[i]) if i == j else f"{ps[i]}-{ps[j]}")
        i = j + 1
    return ", ".join(out)


def cmd_depurar(carpeta, quitar, motivo, ejecutar, candidatas, lecturas=()):
    """Quita páginas de un PDF de láminas del video (galería de Zoom, editor, pantalla negra, repeticiones). Antes copia el
    original a <respaldos>/laminas/ (fuera de OneDrive y de /tmp); escribe «EDITADO» en el Subject y quita el
    sello de calidad: hay que volver a mirar el mosaico y sellar. --candidatas solo sugiere páginas, no quita nada."""
    I = cc.inventario(carpeta, None, lecturas)
    if I["nota_lam"] and I["pdf_video"]:
        sys.exit(f"depurar: la carpeta tiene la nota de láminas ({I['nota_lam'][0]}) y también el PDF «(láminas del video)» "
                 f"({I['pdf_video'][0]}): es una migración a medias. Terminarla (`--comprobar` y papelera del PDF) o retirar "
                 "la nota antes de depurar; así no se edita el formato equivocado.")
    if len(I["nota_lam"]) == 1 and not I["pdf_video"]:
        return _depurar_nota(I, I["nota_lam"][0], quitar, motivo, ejecutar, candidatas)
    if len(I["pdf_video"]) != 1:
        sys.exit(f"depurar: se necesita exactamente una nota de láminas o un PDF «(láminas del video)» y hay {len(I['nota_lam'])} y {len(I['pdf_video'])}"
                 + (f" ({'; '.join(I['nota_lam'])}): si una es una copia de conflicto de OneDrive («… 2.md»), compararlas (`cmp`) y mandar a la papelera la copia solo si es igual o se decidió cuál vale" if len(I['nota_lam']) > 1 else ""))
    x = I["pdf_video"][0]
    rel = f"{I['carpeta']}/{x}"
    if candidatas:
        r = subprocess.run(["uv", "run", "-q", "--with", "pymupdf", "--with", "numpy", "python", "-I", "-c", _CAND_PY, cc.abs_(rel)],
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"no se pudo medir: {r.stderr.strip()[-200:]}")
        c = json.loads(r.stdout)
        print(f"== {rel}\n   páginas oscuras: {_resumen_paginas(c['oscuras']) or 'ninguna'}\n"
              f"   casi iguales a una de las 2 anteriores (bloques 8×8, diferencia máxima < 3 sobre 255): "
              f"{_resumen_paginas(c['repetidas']) or 'ninguna'}\n"
              "   Es una sugerencia: mirar el mosaico (`mosaico`) antes. No detecta galería de Zoom, editor ni miniaturas.")
        return
    if not quitar or not motivo:
        sys.exit("depurar: --quitar 3,5-7 y --motivo «texto» (o --candidatas)")
    ps = _paginas(quitar)
    n = int(re.search(r"^Pages:\s*(\d+)", subprocess.run(["pdfinfo", cc.abs_(rel)], capture_output=True, text=True).stdout, re.M).group(1))
    if not ps or ps[0] < 1 or ps[-1] > n or len(ps) >= n:
        sys.exit(f"depurar: páginas fuera de 1-{n} o se quitarían todas")
    hoy = datetime.date.today().isoformat()
    respaldo = os.path.join(RESPALDOS, f"{hoy}__{x}")
    print(f"== {rel}\n   quitar {len(ps)} de {n} páginas ({_resumen_paginas(ps)}): {motivo}\n   respaldo: {respaldo}\n"
          f"   quedan {n - len(ps)} páginas; el sello de calidad se quita (volver a `mosaico` y `sellar`)")
    if not ejecutar:
        print("\n(Simulación: agregar --ejecutar para aplicarlo.)")
        return
    nota = f"EDITADO {hoy}: quitadas pp. {_resumen_paginas(ps)} de {n} ({motivo})"
    tmp = tempfile.mkdtemp(prefix="depurar_")
    nuevo = os.path.join(tmp, x)
    r = subprocess.run(["uv", "run", "-q", "--with", "pymupdf", "python", "-I", "-c", _DEPURAR_PY, cc.abs_(rel), nuevo,
                        json.dumps(ps), nota, cc.SELLO_CALIDAD], capture_output=True, text=True)
    if r.returncode or r.stdout.split() != [str(n), str(n - len(ps))]:
        sys.exit(f"depurar: falló la edición ({r.stderr.strip()[-200:] or r.stdout.strip()}); no se tocó el vault")
    os.makedirs(RESPALDOS, exist_ok=True)
    k = 1
    while os.path.exists(respaldo):
        k += 1
        respaldo = os.path.join(RESPALDOS, f"{hoy}__{k}__{x}")
    shutil.copy2(cc.abs_(rel), respaldo)
    if os.path.getsize(respaldo) != os.path.getsize(cc.abs_(rel)):
        sys.exit("depurar: el respaldo no coincide en tamaño; no se tocó el vault")
    cc.reemplazar(rel, nuevo)
    print(f"   ✓ {x}: {n} → {n - len(ps)} páginas; original en {respaldo}\n"
          f"   Siguiente: `mosaico {carpeta}`, mirarlo, y `sellar {carpeta} --visto`.")


_CAMARA_PY = _COLOR_BORDE_PY + r"""
import sys, io, json, pymupdf
from PIL import Image
src, dst, cuadros, nota, sello = sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), sys.argv[4], sys.argv[5]
d = pymupdf.open(src)
for pag, lista in cuadros.items():
    p = d[int(pag) - 1]
    imgs = p.get_images(full=True)
    if len(imgs) != 1:
        sys.exit(f"página {pag}: se esperaba 1 imagen y hay {len(imgs)}")
    xr = imgs[0][0]
    im = Image.open(io.BytesIO(d.extract_image(xr)["image"])).convert("RGB")
    W, H = im.size
    px = im.load()
    for fx0, fy0, fx1, fy1, lado in lista:
        x0, x1, y0, y1 = int(round(fx0 * W)), int(round(fx1 * W)), int(round(fy0 * H)), int(round(fy1 * H))
        if lado == "auto":
            lado = "R" if (x0 <= 0.02 * W) else "L" if (x1 >= 0.98 * W) else ("R" if (x0 + x1) / 2 < W / 2 else "L")
        k = 4
        if lado == "L" and x0 - k >= 0:
            for y, c in zip(range(y0, y1), colores_borde(px, W, H, x0, y0, x1, y1, "L")):
                for x in range(x0, x1): px[x, y] = c
        elif lado == "R" and x1 + k <= W - 1:
            for y, c in zip(range(y0, y1), colores_borde(px, W, H, x0, y0, x1, y1, "R")):
                for x in range(x0, x1): px[x, y] = c
        elif lado == "U" and y0 - k >= 0:
            for x, c in zip(range(x0, x1), colores_borde(px, W, H, x0, y0, x1, y1, "U")):
                for y in range(y0, y1): px[x, y] = c
        elif lado == "D" and y1 + k <= H - 1:
            for x, c in zip(range(x0, x1), colores_borde(px, W, H, x0, y0, x1, y1, "D")):
                for y in range(y0, y1): px[x, y] = c
        else:
            sys.exit(f"página {pag}: no hay borde limpio al lado {lado} del cuadro {fx0},{fy0},{fx1},{fy1}")
        r = p.rect
        p.add_redact_annot(pymupdf.Rect(r.x0 + fx0 * r.width, r.y0 + fy0 * r.height, r.x0 + fx1 * r.width, r.y0 + fy1 * r.height))
    b = io.BytesIO(); im.save(b, "JPEG", quality=90)
    p.replace_image(xr, stream=b.getvalue())
    p.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE)
m = d.metadata
partes = [t.strip() for t in (m.get("subject") or "").split(";") if t.strip() and not t.strip().startswith(sello)]
partes.append(nota)
m["subject"] = "; ".join(partes)
d.set_metadata(m); d.save(dst, garbage=3, deflate=True); print(len(d), len(pymupdf.open(dst)))
"""

_VISTA_PY = r"""
import sys, io, pymupdf
from PIL import Image, ImageDraw
d = pymupdf.open(sys.argv[1]); base = sys.argv[2]; tiles = []
for i, p in enumerate(d, 1):
    im = Image.open(io.BytesIO(d.extract_image(p.get_images(full=True)[0][0])["image"])).convert("RGB")
    W, H = im.size; g = ImageDraw.Draw(im)
    for k in range(1, 10):
        x, y = W * k // 10, H * k // 10
        g.line([(x, 0), (x, H)], fill=(255, 0, 0), width=1); g.text((x + 2, 2), f"{k / 10:.1f}", fill=(255, 0, 0))
        g.line([(0, y), (W, y)], fill=(0, 0, 255), width=1); g.text((2, y + 2), f"{k / 10:.1f}", fill=(0, 0, 255))
    g.text((W // 2 - 10, H // 2), f"P{i}", fill=(0, 0, 0))
    tiles.append(im.resize((480, max(2, int(480 * H / W)))))
alto = max(t.size[1] for t in tiles); rutas = []
for k in range(0, len(tiles), 12):
    hoja = Image.new("RGB", (480 * 4, alto * 3), "white")
    for j, t in enumerate(tiles[k:k + 12]): hoja.paste(t, ((j % 4) * 480, (j // 4) * alto))
    r = f"{base}_{k // 12 + 1}.png"; hoja.save(r); rutas.append(r)
print("\n".join(rutas))
"""


def _cuadros_camara(texto, n):
    """'3:0.0,0.0,0.22,0.3; 13-14:0.07,0,0.32,0.36,R' -> {pagina: [(x0, y0, x1, y1, lado)]}; fracciones del ancho y alto."""
    out = {}
    for parte in texto.split(";"):
        if not parte.strip():
            continue
        if ":" not in parte:
            sys.exit(f"camara: «{parte.strip()}» no tiene la forma PÁGINAS:x0,y0,x1,y1[,L|R|U|D]")
        pags, caja = parte.split(":", 1)
        v = [t.strip() for t in caja.split(",")]
        lado = v[4].upper() if len(v) == 5 else "auto"
        if len(v) not in (4, 5) or lado not in ("auto", "L", "R", "U", "D"):
            sys.exit(f"camara: cuadro «{caja.strip()}» inválido (x0,y0,x1,y1 y, opcional, el lado limpio L, R, U o D)")
        try:
            x0, y0, x1, y1 = (float(t) for t in v[:4])
        except ValueError:
            sys.exit(f"camara: cuadro «{caja.strip()}» con números inválidos")
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            sys.exit(f"camara: cuadro «{caja.strip()}» fuera de 0-1 o con x0>=x1 o y0>=y1")
        for pg in _paginas(pags):
            if pg < 1 or pg > n:
                sys.exit(f"camara: página {pg} fuera de 1-{n}")
            out.setdefault(pg, []).append((x0, y0, x1, y1, lado))
    if not out:
        sys.exit("camara: --cuadros vacío")
    return out


def cmd_camara(carpeta, cuadros, motivo, ejecutar, vista, lecturas=(), auto=False, movil=False):
    """Tapa la cámara del docente en páginas de un PDF «(láminas del video)»: cuadros a mano (fracciones del ancho y alto,
    porque la cámara cambia de lugar), rellenos replicando el borde limpio vecino. El contenido tapado no se recupera.
    Antes copia el original a <respaldos>/laminas/; anota «CÁMARA TAPADA» en el Subject y quita el sello."""
    I = cc.inventario(carpeta, None, lecturas)
    if len(I["nota_lam"]) == 1 and (auto or not I["pdf_video"]):
        return _camara_nota(I, I["nota_lam"][0], cuadros, motivo, ejecutar, vista, auto, movil)
    if auto:
        sys.exit("camara --auto: solo con una nota de láminas (los PDF del video llevan cuadros a mano)")
    if len(I["pdf_video"]) != 1:
        sys.exit(f"camara: se necesita exactamente una nota de láminas o un PDF «(láminas del video)» y hay {len(I['nota_lam'])} y {len(I['pdf_video'])}"
                 + (f" ({'; '.join(I['nota_lam'])}): si una es una copia de conflicto de OneDrive («… 2.md»), compararlas (`cmp`) y mandar a la papelera la copia solo si es igual o se decidió cuál vale" if len(I['nota_lam']) > 1 else ""))
    x = I["pdf_video"][0]
    rel = f"{I['carpeta']}/{x}"
    if vista:
        base = os.path.join(tempfile.gettempdir(), f"camara_vista_{re.sub(r'[^A-Za-z0-9]+', '_', I['nombre'])[:40]}")
        r = subprocess.run(["uv", "run", "-q", "--with", "pymupdf", "--with", "pillow", "python", "-I", "-c", _VISTA_PY,
                            cc.abs_(rel), base], capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"no se pudo generar la vista: {r.stderr.strip()[-200:]}")
        print(f"== {rel}\n   Hojas con cuadrícula (fracciones del ancho en rojo y del alto en azul), 12 páginas por hoja:\n"
              + "\n".join("   " + t for t in r.stdout.split()))
        return
    if not cuadros or not motivo:
        sys.exit('camara: --cuadros "3:0.00,0.00,0.22,0.30; 5:0.78,0.70,1,1" --motivo «texto» (o --vista)')
    n = int(re.search(r"^Pages:\s*(\d+)", subprocess.run(["pdfinfo", cc.abs_(rel)], capture_output=True, text=True).stdout, re.M).group(1))
    C = _cuadros_camara(cuadros, n)
    ps = sorted(C)
    hoy = datetime.date.today().isoformat()
    respaldo = os.path.join(RESPALDOS, f"{hoy}__{x}")
    print(f"== {rel}\n   tapar {sum(len(v) for v in C.values())} cuadro(s) en {len(ps)} de {n} páginas ({_resumen_paginas(ps)}): {motivo}\n"
          f"   respaldo: {respaldo}\n   el sello de calidad se quita (volver a `mosaico` y `sellar`)")
    if not ejecutar:
        print("\n(Simulación: agregar --ejecutar para aplicarlo.)")
        return
    nota = f"CÁMARA TAPADA {hoy}: pp. {_resumen_paginas(ps)} de {n} ({motivo}); cuadros a mano, el contenido que tapaban no se recupera"
    tmp = tempfile.mkdtemp(prefix="camara_")
    nuevo = os.path.join(tmp, x)
    r = subprocess.run(["uv", "run", "-q", "--with", "pymupdf", "--with", "pillow", "python", "-I", "-c", _CAMARA_PY, cc.abs_(rel), nuevo,
                        json.dumps({str(k): v for k, v in C.items()}), nota, cc.SELLO_CALIDAD], capture_output=True, text=True)
    if r.returncode or r.stdout.split() != [str(n), str(n)]:
        sys.exit(f"camara: falló la edición ({r.stderr.strip()[-200:] or r.stdout.strip()}); no se tocó el vault")
    os.makedirs(RESPALDOS, exist_ok=True)
    k = 1
    while os.path.exists(respaldo):
        k += 1
        respaldo = os.path.join(RESPALDOS, f"{hoy}__{k}__{x}")
    shutil.copy2(cc.abs_(rel), respaldo)
    if os.path.getsize(respaldo) != os.path.getsize(cc.abs_(rel)):
        sys.exit("camara: el respaldo no coincide en tamaño; no se tocó el vault")
    cc.reemplazar(rel, nuevo)
    print(f"   ✓ {x}: {len(ps)} página(s) con la cámara tapada; original en {respaldo}\n"
          f"   Siguiente: `mosaico {carpeta}`, mirarlo, y `sellar {carpeta} --visto`.")

def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help") or a[0] not in ("mosaico", "sellar", "depurar", "camara"):
        print(__doc__.strip())
        sys.exit(0 if a and a[0] in ("-h", "--help") else 2)
    os.chdir(cc.RAIZ)
    cmd, resto = a[0], a[1:]
    banderas = {x for x in resto if x.startswith("--")}
    lecturas = []
    while "--lectura" in resto:
        i = resto.index("--lectura")
        lecturas.append(resto[i + 1] if i + 1 < len(resto) else sys.exit("falta el PDF después de --lectura"))
        resto = resto[:i] + resto[i + 2:]
    valores = {}
    for opcion in ("--nota", "--quitar", "--motivo", "--cuadros", "--acepta"):
        if opcion in resto:
            i = resto.index(opcion)
            valores[opcion] = resto[i + 1] if i + 1 < len(resto) else sys.exit(f"falta el valor después de {opcion}")
            resto = resto[:i] + resto[i + 2:]
    carpetas = [x for x in resto if not x.startswith("--")]
    if not carpetas:
        sys.exit("falta la carpeta de la clase")
    if cmd == "depurar":
        if len(carpetas) != 1:
            sys.exit("depurar: una carpeta por vez")
        cmd_depurar(carpetas[0], valores.get("--quitar"), valores.get("--motivo"), "--ejecutar" in banderas,
                    "--candidatas" in banderas, lecturas)
        return
    if cmd == "camara":
        if len(carpetas) != 1:
            sys.exit("camara: una carpeta por vez")
        cmd_camara(carpetas[0], valores.get("--cuadros"), valores.get("--motivo"), "--ejecutar" in banderas,
                   "--vista" in banderas, lecturas, "--auto" in banderas, "--movil" in banderas)
        return
    for f in ("ffmpeg", "ffprobe", "pdfinfo"):
        if not shutil.which(f):
            sys.exit(f"falta {f}")
    if cmd == "mosaico":
        cmd_mosaico(carpetas, lecturas)
    else:
        try:
            cmd_sellar(carpetas, "--visto" in banderas, valores.get("--nota"), lecturas, "--completo" in banderas,
                       [x.strip() for x in valores.get("--acepta", "").split(",") if x.strip()])
        finally:                  # con una clase sin sellar por un FALLA, cmd_sellar sale con 1: las demás igual actualizan su estado
            if "--sin-estado" not in banderas:
                cc._estado(carpetas)


if __name__ == "__main__":
    main()
