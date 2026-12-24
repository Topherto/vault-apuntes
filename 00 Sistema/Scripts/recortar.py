"""Recorta una tabla o figura de un PDF y la guarda en WebP (procedimiento, punto 4.2).

Uso:
  uv run -q --with pymupdf --with pillow python -I recortar.py ARTICULO.pdf PAG x0,y0,x1,y1 SALIDA.webp \
      [--formato sin-perdida|calidad88] [--ppp 300|nativo|NUMERO] [--rotar -90|90|180] [--gris] [--sin-anotaciones] [--vista VISTA.png] \
      [--esperado "TEXTO"]

  PAG            página del archivo PDF (1, 2, 3…), no la de la revista.
  x0,y0,x1,y1    caja en puntos PDF (ver pdf_info.py lineas / cuadricula). Incluye título y pie o leyenda.
  --formato      sin-perdida (por defecto): contenido de texto o vectores.
                 calidad88: imagen incrustada (fotos, ilustraciones, PDF escaneado).
  --ppp          300 (por defecto) o "nativo": la resolución de la imagen incrustada más grande dentro
                 de la caja (lo que corresponde a calidad88). También acepta un número.
  --rotar        grados en sentido antihorario para enderezar tablas impresas rotadas
                 (texto que sube de abajo hacia arriba → -90).
  --gris         guarda en escala de grises (solo si el original no tiene color).
  --sin-anotaciones  oculta la capa de anotaciones a mano (imagen transparente de página completa,
                 ver pdf_info.py info) antes de renderizar. Solo en memoria: el PDF no se modifica.
  --vista        además guarda una vista previa PNG de 1100 px como máximo, para revisarla.
  --esperado     texto o palabra clave obligatoria dentro de la caja (punto de control de calidad).
                 Si no se encuentra, detiene la ejecución sin escribir el archivo.
  --sin-rotulo   omite la comprobación del rótulo (ver abajo). Solo si el título o la leyenda no
                 están en esa página (p. ej., leyenda en la página de enfrente) o el recorte es la
                 continuación de una tabla o figura.

Comprobación del rótulo: si SALIDA termina en "Tab N.webp" o "Fig N.webp" y la página trae la línea
"Table N." / "Fig. N." / "Figure N:" (o Tabla/Figura), la caja debe contener esa línea y las que la
siguen en el mismo bloque de texto (el título o la leyenda impresa completa). Si no, se detiene sin
escribir y muestra la caja mínima que la incluiría. Si no encuentra el rótulo, solo avisa.

Puntos de control de contenido (diapositivas y figuras generales): extrae el texto dentro de la caja,
informa el título o encabezado detectado y alerta en consola si hay descalce evidente entre las palabras
clave del nombre de archivo y el texto de la caja o si otra zona de la página coincide mejor.

Comprobación de bordes: avisa (sin detener) si la caja corta palabras o si el texto dice «Continued».

Recorta desde la página renderizada (no extrae la imagen incrustada: en CMYK los colores pueden salir
invertidos). Escribe la salida y muestra tamaño y peso; si SALIDA ya existe, se detiene.
"""
import argparse
import io
import os
import re
import sys

import pymupdf
from PIL import Image


def capas_anotacion(page):
    """xref de las imágenes transparentes (con SMask) que cubren más del 90 % de la página."""
    area = page.rect.width * page.rect.height
    return [im[0] for im in page.get_images(full=True)
            if im[1] and any(r.width * r.height > 0.9 * area for r in page.get_image_rects(im[0]))]


def ppp_nativo(page, caja):
    mejor = 0.0
    capas = capas_anotacion(page)
    for im in page.get_images(full=True):
        if im[0] in capas:
            continue
        for r in page.get_image_rects(im[0]):
            if r.intersects(caja) and r.width > 0:
                mejor = max(mejor, im[2] / r.width * 72)
    if not mejor:
        sys.exit("--ppp nativo: no hay imágenes incrustadas en la caja; usar --formato sin-perdida y --ppp 300.")
    return mejor


ROTULO = {"Tab": r"(?:Table|TABLE|Tabla|TABLA)", "Fig": r"(?:Fig\.?|FIG\.?|Figure|FIGURE|Figura|FIGURA)"}


def comprobar_rotulo(page, caja, salida, tol=2):
    """(ok, mensaje). El rótulo es una línea que empieza con "Fig. N." / "Table N:" / "Figure N (…"."""
    m = re.search(r" (Tab|Fig) (\d+(?:\.\d+)*)\.webp$", salida)
    if not m:
        return True, "rótulo no comprobado (nombre sin «Tab N»/«Fig N» o continuación «-2»)"
    pat = re.compile(rf"^{ROTULO[m.group(1)]}\s*{re.escape(m.group(2))}\s*[.:|(]")
    zonas = []
    for b in page.get_text("dict")["blocks"]:
        ls = b.get("lines", [])
        for k, l in enumerate(ls):
            if pat.match("".join(s["text"] for s in l["spans"]).strip()):
                r = pymupdf.Rect(l["bbox"])
                for l2 in ls[k + 1:]:
                    r |= pymupdf.Rect(l2["bbox"])
                zonas.append(r)
    if not zonas:
        return True, f"AVISO: no encontré en la página la línea «{m.group(1)} {m.group(2)}»; revisar en la vista que el recorte incluya el título o la leyenda"
    grande = pymupdf.Rect(caja.x0 - tol, caja.y0 - tol, caja.x1 + tol, caja.y1 + tol)
    if any(grande.contains(z) for z in zonas):
        return True, "rótulo incluido"
    z = zonas[0]
    u = caja | z
    return False, (f"la caja no incluye completo el {'título' if m.group(1) == 'Tab' else 'texto de la leyenda'} "
                   f"(bloque del rótulo en {round(z.x0)},{round(z.y0)},{round(z.x1)},{round(z.y1)}). "
                   f"Caja que lo incluiría: {u.x0:.0f},{u.y0:.0f},{u.x1:.0f},{u.y1:.0f}. "
                   f"Si la leyenda no va (p. ej., está en otra página), usar --sin-rotulo.")


def comprobar_contenido(page, caja, salida, esperado=None):
    """Punto de control: valida --esperado si se indica y comprueba coherencia entre nombre y caja."""
    t = page.get_text("text", clip=caja).strip()
    lines = [l.strip() for l in t.split("\n") if l.strip()]
    encabezado = " // ".join(lines[:2]) if lines else "(sin texto vectorial/OCR)"
    
    if esperado:
        if esperado.lower() not in t.lower():
            return False, (f"Control de calidad falló: la caja no contiene el texto esperado «{esperado}».\n"
                           f"Texto detectado en caja: «{encabezado}».\n"
                           f"Verifique la página y las coordenadas del recorte."), None
    
    # Heurística para nombres descriptivos
    base = os.path.basename(salida).lower()
    base_limpia = re.sub(r"^\d+[a-z]?_", "", base)
    base_limpia = re.sub(r"\.webp$", "", base_limpia)
    palabras_clave = [p for p in base_limpia.split("_") if len(p) > 3 and p not in {"para", "como", "sobre", "desde", "stroke"}]
    
    alerta = None
    if palabras_clave and lines:
        t_lower = t.lower()
        coincidencias = sum(1 for p in palabras_clave if p in t_lower)
        if coincidencias == 0:
            t_total = page.get_text("text").lower()
            if any(p in t_total for p in palabras_clave):
                alerta = (f"AVISO DE POSIBLE DESCALCE: El nombre «{os.path.basename(salida)}» sugiere palabras clave "
                          f"{palabras_clave}, pero la caja contiene «{encabezado}». "
                          f"En otra zona de la página existe texto relacionado. Verifique las coordenadas.")
    
    return True, encabezado, alerta


def comprobar_bordes(page, caja, tol=1.0):
    """Aviso si alguna palabra queda cortada por el borde de la caja (tabla o figura truncada) o si el recorte
    parece seguir en otra página («Continued»). No detiene: solo avisa."""
    avisos = []
    cortadas = []
    for x0, y0, x1, y1, w, *_ in page.get_text("words", clip=caja):
        if x0 < caja.x0 - tol or x1 > caja.x1 + tol or y0 < caja.y0 - tol or y1 > caja.y1 + tol:
            cortadas.append(w)
    # get_text(clip) devuelve las palabras que cruzan la caja con su bbox completa: si sobresale, estaba cortada
    if cortadas:
        avisos.append(f"AVISO: el borde de la caja corta {len(cortadas)} palabra(s) (p. ej. «{cortadas[0]}»); "
                      "ampliar la caja o revisar la vista")
    texto = page.get_text("text", clip=caja)
    if re.search(r"\(\s*(continued|cont\.?|continuaci\u00f3n)\s*\)|continued on next page|contin\u00faa", texto, re.I):
        avisos.append("AVISO: el recorte menciona «Continued»: la tabla o figura sigue en otra página; "
                      "recortar la continuación como «-2» (ver --sin-rotulo)")
    return avisos


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("pdf"); a.add_argument("pagina", type=int); a.add_argument("caja"); a.add_argument("salida")
    a.add_argument("--formato", choices=["sin-perdida", "calidad88"], default="sin-perdida")
    a.add_argument("--ppp", default="300")
    a.add_argument("--rotar", type=int, default=0)
    a.add_argument("--gris", action="store_true")
    a.add_argument("--sin-anotaciones", action="store_true")
    a.add_argument("--vista")
    a.add_argument("--esperado", help="Texto o palabras clave que deben estar presentes dentro de la caja (punto de control).")
    a.add_argument("--sin-rotulo", action="store_true")
    o = a.parse_args()
    if os.path.exists(o.salida):
        sys.exit(f"Ya existe {o.salida}; no se sobrescribe.")
    doc = pymupdf.open(o.pdf)
    page = doc[o.pagina - 1]
    caja = pymupdf.Rect(*[float(v) for v in o.caja.split(",")])
    if o.sin_anotaciones:
        capas = capas_anotacion(page)
        if not capas:
            sys.exit("--sin-anotaciones: la página no tiene una capa de anotaciones (ver pdf_info.py info).")
        for x in capas:
            page.delete_image(x)  # solo en memoria; el documento no se guarda
    
    # Puntos de control de contenido
    bien_cont, encabezado, alerta_descalce = comprobar_contenido(page, caja, o.salida, o.esperado)
    if not bien_cont:
        sys.exit(f"No se escribió {o.salida}: {encabezado}")
    if alerta_descalce:
        print(f"\n⚠️  {alerta_descalce}\n", file=sys.stderr)

    rotulo = "rótulo no comprobado (--sin-rotulo)"
    if not o.sin_rotulo:
        bien, rotulo = comprobar_rotulo(page, caja, o.salida)
        if not bien:
            sys.exit(f"No se escribió {o.salida}: {rotulo}")
    for av in comprobar_bordes(page, caja):
        print(f"\n⚠️  {av}\n", file=sys.stderr)
    ppp = ppp_nativo(page, caja) if o.ppp == "nativo" else float(o.ppp)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(ppp / 72, ppp / 72), clip=caja, colorspace=pymupdf.csRGB, alpha=False)
    im = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
    if o.rotar:
        im = im.rotate(o.rotar, expand=True)
    if o.gris:
        im = im.convert("L")
    if o.formato == "sin-perdida":
        im.save(o.salida, "WEBP", lossless=True, method=6)
    else:
        im.save(o.salida, "WEBP", quality=88, method=6)
    if o.vista:
        v = im.copy(); v.thumbnail((1100, 1100)); v.save(o.vista)
    print(f"{o.salida}: {im.size[0]}x{im.size[1]} px, {os.path.getsize(o.salida) // 1024} KB "
          f"({o.formato}, {ppp:.1f} ppp, p{o.pagina}{', sin anotaciones' if o.sin_anotaciones else ''}); "
          f"{rotulo} | Contenido: «{encabezado}»")


if __name__ == "__main__":
    main()
