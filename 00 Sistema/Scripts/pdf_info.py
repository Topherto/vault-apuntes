"""Analiza un PDF para ubicar tablas y figuras antes de recortarlas (procedimiento, puntos 2 y 4.2).

Uso (desde cualquier carpeta; el PDF se pasa como argumento):
  uv run -q --with pymupdf --with pillow python -I pdf_info.py info ARTICULO.pdf
      Por página: tamaño en puntos, palabras, imágenes incrustadas y líneas que empiezan con
      Table/Figure/Fig. Una imagen de página completa se clasifica así:
        - opaca → escaneo (el contenido es imagen: --formato calidad88 --ppp nativo);
        - con transparencia → capa de anotaciones a mano (exportada, por ejemplo, desde una
          tablet) sobre el artículo vectorial: recortar con --sin-anotaciones.
  ... pdf_info.py lineas ARTICULO.pdf PAG,x0,y0,x1,y1 [PAG,x0,y0,x1,y1 ...]
      Líneas de texto y trazos dentro de una zona (en puntos), para fijar los bordes del recorte.
      Los trazos "grandes" suelen ser el marco o el fondo de la tabla.
  ... pdf_info.py cuadricula ARTICULO.pdf PAG[,PAG...] PREFIJO_SALIDA
      Renderiza las páginas a 80 ppp con una cuadrícula cada 25 pt (rotulada cada 100 pt)
      para estimar a ojo las cajas. Escribe PREFIJO_SALIDA_pN.png.

Coordenadas: puntos PDF (1/72 de pulgada), origen arriba a la izquierda, como en PyMuPDF.
"""
import io
import re
import sys

import pymupdf


def info(fn):
    doc = pymupdf.open(fn)
    print(f"{fn}: {len(doc)} páginas")
    for i, p in enumerate(doc, 1):
        imgs = []
        for im in p.get_images(full=True):
            for r in p.get_image_rects(im[0]):
                cubre = r.width * r.height > 0.9 * p.rect.width * p.rect.height
                if not cubre:
                    tipo = ""
                elif im[1]:  # tiene máscara de transparencia (SMask)
                    tipo = " (página completa, transparente: CAPA DE ANOTACIONES → recortar con --sin-anotaciones)"
                else:
                    tipo = f" (página completa, opaca: escaneo a {im[2] / p.rect.width * 72:.1f} ppp)"
                imgs.append(f"imagen {im[2]}x{im[3]} en {[round(x) for x in r]}{tipo}")
        print(f"p{i} {p.rect.width:.0f}x{p.rect.height:.0f} pt, rot={p.rotation}, "
              f"palabras={len(p.get_text('words'))}, imágenes={len(imgs)}")
        for x in imgs:
            print("    ", x)
        for b in p.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                t = "".join(s["text"] for s in l["spans"]).strip()
                if re.match(r"^(Table|Figure|Fig\.?)\s*\d", t) and len(t) < 200:
                    d = "horizontal" if abs(l["dir"][0]) > 0.5 else "VERTICAL (tabla rotada)"
                    print(f"     {[round(x) for x in l['bbox']]} {d}: {t[:80]}")


def lineas(fn, specs):
    doc = pymupdf.open(fn)
    for spec in specs:
        pn, x0, y0, x1, y1 = [float(v) for v in spec.split(",")]
        p = doc[int(pn) - 1]
        R = pymupdf.Rect(x0, y0, x1, y1)
        print(f"--- p{int(pn)} zona {[x0, y0, x1, y1]}  (y0, y1, x0, x1, texto)")
        rows = []
        for b in p.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                r = pymupdf.Rect(l["bbox"])
                if r.intersects(R):
                    rows.append((round(r.y0), round(r.y1), round(r.x0), round(r.x1),
                                 "".join(s["text"] for s in l["spans"])[:45]))
        rows.sort()
        mostrar = rows if len(rows) <= 14 else rows[:7] + [("...",)] + rows[-7:]
        for x in mostrar:
            print("   ", x)
        dr = [d["rect"] for d in p.get_drawings() if pymupdf.Rect(d["rect"]).intersects(R)]
        if dr:
            big = [[round(v) for v in d] for d in dr if d.width * d.height > 5000]
            print(f"    trazos: {len(dr)}; grandes (marco o fondo): {big[:6]}")


def cuadricula(fn, pages, prefijo):
    from PIL import Image, ImageDraw
    doc = pymupdf.open(fn)
    dpi = 80
    k = dpi / 72
    for pn in pages:
        p = doc[pn - 1]
        pix = p.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB)
        im = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
        d = ImageDraw.Draw(im)
        for v in range(0, int(max(p.rect.width, p.rect.height)) + 1, 25):
            c = (255, 0, 0) if v % 100 == 0 else (255, 180, 180)
            if v <= p.rect.width:
                d.line([(v * k, 0), (v * k, im.height)], fill=c, width=1)
                if v % 100 == 0:
                    d.text((v * k + 2, 2), str(v), fill=(200, 0, 0))
            if v <= p.rect.height:
                d.line([(0, v * k), (im.width, v * k)], fill=c, width=1)
                if v % 100 == 0:
                    d.text((2, v * k + 2), str(v), fill=(200, 0, 0))
        out = f"{prefijo}_p{pn}.png"
        im.save(out)
        print(out)


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("info", "lineas", "cuadricula"):
        sys.exit(__doc__)
    cmd, fn = sys.argv[1], sys.argv[2]
    if cmd == "info":
        info(fn)
    elif cmd == "lineas":
        lineas(fn, sys.argv[3:])
    else:
        cuadricula(fn, [int(x) for x in sys.argv[3].split(",")], sys.argv[4])
