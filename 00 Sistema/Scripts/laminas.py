"""Mapa de las láminas de una presentación en PDF (Procedimiento apunte de clase, fases 1 y 2).

Detecta cada lámina aunque la página traiga varias (formato "folleto" de 2 o 3 por página),
le da un número correlativo (L1, L2…) y entrega su caja en puntos PDF, el título y el texto.
Con --hoja arma hojas de miniaturas numeradas para revisar todas las láminas como imagen en
una o dos lecturas, en vez de abrir página por página.

Uso:
  uv run -q --with pymupdf --with pillow python -I laminas.py mapa CLASE.pdf [--hoja PREFIJO] [--texto]
      Tabla L# · posición · caja · título. La posición es pN si la página trae una lámina y
      pNa, pNb… (de arriba abajo) si trae varias; sirve para citar por página (apuntes
      anteriores a la detección de folletos) y para rastrear ambas numeraciones. --texto agrega el texto completo de cada lámina
      (la fuente que se cita en el apunte como "lámina N"). --hoja escribe PREFIJO_1.png,
      PREFIJO_2.png… con 12 miniaturas por hoja, cada una rotulada con su L#.
  ... laminas.py apunte NOTA.md [--pdf CLASE.pdf] [--hoja PREFIJO]
      Lista las imágenes incrustadas en la nota (I1, I2…) con el encabezado bajo el que quedaron
      y marca las que no existen en disco. --hoja arma las miniaturas rotuladas I# para comprobar
      a ojo que cada lámina está en su sección (verificación final del apunte de clase).
      --pdf cuenta las láminas de la clase (misma numeración que mapa) y lista las que la nota no
      cita como «Lámina N», «Láminas N–M» o «Láminas N y M»: se miran en el mapa por si enseñan algo
      que el apunte no cubre. Solo informa; no cambia el código de salida.
  ... laminas.py comando CLASE.pdf L#|pN[a-c] SALIDA.webp
      Imprime el comando de recortar.py para esa lámina, con la caja y un --esperado tomado
      del título (revisarlo y ajustar el nombre antes de ejecutarlo).

Con la nota de láminas de la clase (`N. Nombre (láminas).md`, laminas_video.py --formato webp) en lugar del PDF (2026-11-15):
  ... laminas.py mapa NOTA.md [--hoja PREFIJO] [--texto]     L# · minutos en el video · título (--texto: el OCR de cada lámina)
  ... laminas.py comando NOTA.md L#                           la línea para incrustar la lámina entera en el apunte
  ... laminas.py apunte NOTA.md --pdf NOTA_LAMINAS.md         también cuenta las láminas de la nota de láminas
Las imágenes son las WebP de `Láminas/` (ya a tamaño nativo): no hay recortes de PDF; una lámina se incrusta entera.

Cómo detecta las láminas: rectángulos rellenos que ocupan más del 40 % del ancho y del 15 % del
alto de la página sin cubrirla entera (el marco de cada diapositiva en un folleto). Un fondo que
contiene dos o más de esas cajas sin que se superpongan es la hoja del folleto y se descarta. Si no hay,
la página entera es una lámina (PDF exportado directamente desde PowerPoint/Keynote).
"""
import sys

import pymupdf


def cajas_laminas(p):
    W, H = p.rect.width, p.rect.height
    cand = []
    for d in p.get_drawings():
        r = d["rect"]
        if d.get("fill") is None:
            continue
        if r.width > 0.4 * W and r.height > 0.15 * H and not (r.width > 0.9 * W and r.height > 0.9 * H):
            if not any(abs(r.x0 - c.x0) < 3 and abs(r.y0 - c.y0) < 3 and abs(r.x1 - c.x1) < 3 and abs(r.y1 - c.y1) < 3 for c in cand):
                cand.append(pymupdf.Rect(r))
    # un fondo de "papel" que contiene 2 o más cajas sin superponerse es la hoja del folleto,
    # no una lámina: se descarta él y no las diapositivas que lleva dentro
    def es_hoja(o):
        h = [c for c in cand if c != o and o.contains(c)]
        return any(not a.intersects(b) for i, a in enumerate(h) for b in h[i + 1:])
    cand = [c for c in cand if not es_hoja(c)]
    # descartar cajas contenidas en otra (fondos de cuadros dentro de la lámina)
    cand = [c for c in cand if not any(o != c and o.contains(c) for o in cand)]
    cand.sort(key=lambda r: (round(r.y0), r.x0))
    return cand or [p.rect]


def titulo(p, caja):
    mejor, tam = "", 0
    for b in p.get_text("dict", clip=caja)["blocks"]:
        for l in b.get("lines", []):
            txt = "".join(s["text"] for s in l["spans"]).strip()
            t = max((s["size"] for s in l["spans"]), default=0)
            if len(txt) > 3 and t > tam + 0.5:
                mejor, tam = txt, t
    return mejor


def laminas_nota(fn):
    """Láminas de una nota de láminas: misma forma que `laminas`, con la imagen WebP en lugar de la caja del PDF."""
    import os
    import re
    t = open(fn, encoding="utf-8").read()
    base = os.path.dirname(os.path.abspath(fn))
    out = []
    for sec in re.split(r"^(?=## L\d+\s*$)", t, flags=re.M)[1:]:
        n = int(re.match(r"## L(\d+)", sec).group(1))
        img = re.search(r"^!\[\[([^\]]+)\]\]", sec, re.M)
        mt = re.search(r"^\*\*(\d+:\d\d–\d+:\d\d)\*\*(?: · (.*))?$", sec, re.M)
        ocr = [re.sub(r"\\([#>*+\-.)])", r"\1", l[2:]) for l in sec.splitlines()
               if l.startswith("> ") and not l.startswith("> [!") and not l.startswith("> - ")]
        out.append({"n": n, "pag": n, "pos": f"L{n}", "caja": None, "titulo": (mt.group(2) or "") if mt else "",
                    "minutos": mt.group(1) if mt else "", "texto": "\n".join(ocr),
                    "imagen": os.path.join(base, img.group(1)) if img else None, "ruta": img.group(1) if img else ""})
    return None, out


def laminas(fn):
    if fn.lower().endswith(".md"):
        return laminas_nota(fn)
    doc = pymupdf.open(fn)
    out = []
    for i, p in enumerate(doc, 1):
        cajas = cajas_laminas(p)
        for k, c in enumerate(cajas):
            pos = f"p{i}" + ("abcdefghij"[k] if len(cajas) > 1 else "")
            out.append({"n": len(out) + 1, "pag": i, "pos": pos, "caja": c, "titulo": titulo(p, c),
                        "texto": p.get_text(clip=c).strip()})
    return doc, out


def montar(items, prefijo, por_hoja=12, ancho=520, cols=3):
    """items: lista de (rótulo, imagen PIL). Escribe hojas PNG de miniaturas rotuladas."""
    from PIL import Image, ImageDraw
    for h in range(0, len(items), por_hoja):
        grupo = items[h:h + por_hoja]
        miniaturas = []
        for rot, im in grupo:
            im = im.convert("RGB")
            im = im.resize((ancho, max(1, int(im.height * ancho / im.width))))
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, 22 * len(rot) + 16, 44], fill=(200, 0, 0))
            d.text((8, 6), rot, fill=(255, 255, 255), font_size=32)
            miniaturas.append(im)
        alto = max(m.height for m in miniaturas)
        filas = (len(miniaturas) + cols - 1) // cols
        lienzo = Image.new("RGB", (cols * (ancho + 10), filas * (alto + 10)), (255, 255, 255))
        for k, m in enumerate(miniaturas):
            lienzo.paste(m, ((k % cols) * (ancho + 10), (k // cols) * (alto + 10)))
        salida = f"{prefijo}_{h // por_hoja + 1}.png"
        lienzo.save(salida)
        print(f"hoja: {salida} ({grupo[0][0]}–{grupo[-1][0]})")


def hoja(doc, ls, prefijo):
    from PIL import Image
    items = []
    if doc is None:
        for l in ls:
            if l["imagen"]:
                items.append((f"L{l['n']}", Image.open(l["imagen"])))
        return montar(items, prefijo)
    for l in ls:
        pix = doc[l["pag"] - 1].get_pixmap(clip=l["caja"], dpi=int(72 * 520 / l["caja"].width))
        items.append((f"L{l['n']} {l['pos']}", Image.frombytes("RGB", (pix.width, pix.height), pix.samples)))
    montar(items, prefijo)


def imagenes_apunte(nota):
    """Imágenes incrustadas en la nota, en orden, con el encabezado bajo el que quedaron."""
    import os
    import re
    base = os.path.dirname(os.path.abspath(nota))
    enc, out = "(antes del primer encabezado)", []
    for linea in open(nota, encoding="utf-8"):
        m = re.match(r"(#{2,4}) (.+)", linea)
        if m:
            enc = m.group(2).strip()
            continue
        for ruta in re.findall(r"!\[[^\]]*\]\(([^)]+\.(?:webp|png|jpe?g))\)", linea) + \
                re.findall(r"!\[\[([^\]|]+\.(?:webp|png|jpe?g))", linea):
            out.append((enc, ruta, os.path.join(base, ruta)))
    return out


def laminas_citadas(texto):
    """Números de lámina que cita la nota: «Lámina 6», «Láminas 6–8», «Láminas 6, 7 y 9»."""
    import re
    nums = set()
    lista = r"\d+(?:\s*[–—-]\s*\d+)?(?:\s*(?:,|\by\b|\be\b)\s*\d+(?:\s*[–—-]\s*\d+)?)*"
    for m in re.finditer(r"[Ll]áminas?\s+(" + lista + ")", texto):
        for parte in re.split(r"\s*(?:,|\by\b|\be\b)\s*", m.group(1)):
            r = re.match(r"(\d+)\s*[–—-]\s*(\d+)$", parte.strip())
            if r and 0 < int(r.group(2)) - int(r.group(1)) < 60:
                nums.update(range(int(r.group(1)), int(r.group(2)) + 1))
            elif parte.strip().isdigit():
                nums.add(int(parte.strip()))
    return nums


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("mapa", "comando", "apunte"):
        sys.exit(__doc__)
    if sys.argv[1] == "apunte":
        from PIL import Image
        imgs = imagenes_apunte(sys.argv[2])
        items, faltan = [], 0
        for k, (enc, ruta, abs_) in enumerate(imgs, 1):
            existe = __import__("os").path.exists(abs_)
            faltan += not existe
            print(f"I{k:<3} {'✓' if existe else '✗ NO EXISTE'}  §{enc[:60]}  ←  {ruta}")
            if existe:
                items.append((f"I{k}", Image.open(abs_)))
        if "--pdf" in sys.argv:
            _, ls = laminas(sys.argv[sys.argv.index("--pdf") + 1])
            citadas = laminas_citadas(open(sys.argv[2], encoding="utf-8").read())
            total = len(ls)
            sin = [str(n) for n in range(1, total + 1) if n not in citadas]
            print(f"Láminas citadas: {len(citadas & set(range(1, total + 1)))} de {total}. "
                  f"Sin citar: {', '.join(sin) or 'ninguna'}")
            fuera = sorted(n for n in citadas if n > total)
            if fuera:
                print(f"Citas a láminas que no existen (el PDF tiene {total}): {', '.join(map(str, fuera))}")
        if "--hoja" in sys.argv and items:
            montar(items, sys.argv[sys.argv.index("--hoja") + 1])
        sys.exit(1 if faltan else 0)
    modo, fn = sys.argv[1], sys.argv[2]
    doc, ls = laminas(fn)
    if modo == "comando":
        sel = sys.argv[3]
        if doc is None:
            l = next((x for x in ls if x["n"] == int(sel.lstrip("Ll"))), None)
            if l is None:
                sys.exit(f"no existe la lámina {sel}")
            print(f"![[{l['ruta']}]]   (lámina entera, ya a tamaño nativo; cita «Lámina {l['n']}» en la descripción)")
            return
        l = next((x for x in ls if x["pos"] == sel.lower()), None) if sel[:1] in "pP" \
            else ls[int(sel.lstrip("Ll")) - 1]
        if l is None:
            sys.exit(f"no existe la lámina {sel}")
        c = l["caja"]
        esperado = " ".join(l["titulo"].split()[:4]) or l["texto"].split("\n")[0][:30]
        print(f'uv run -q --with pymupdf --with pillow python -I "00 Sistema/Scripts/recortar.py" "{fn}" {l["pag"]} '
              f'{c.x0:.0f},{c.y0:.0f},{c.x1:.0f},{c.y1:.0f} "{sys.argv[4]}" --formato calidad88 --ppp nativo '
              f'--esperado "{esperado}" --sin-rotulo')
        return
    print(f"{fn}: " + (f"{len(doc)} páginas, " if doc is not None else "nota de láminas, ") + f"{len(ls)} láminas")
    for l in ls:
        c = l["caja"]
        if c is None:
            print(f"L{l['n']:<3} {l['minutos']:<11} {l['ruta']:<18} {l['titulo'][:70]}")
        else:
            print(f"L{l['n']:<3} {l['pos']:<5} {c.x0:.0f},{c.y0:.0f},{c.x1:.0f},{c.y1:.0f}  {l['titulo'][:70]}")
        if "--texto" in sys.argv:
            for linea in l["texto"].splitlines():
                if linea.strip():
                    print(f"        {linea.strip()}")
    if "--hoja" in sys.argv:
        hoja(doc, ls, sys.argv[sys.argv.index("--hoja") + 1])


if __name__ == "__main__":
    main()
