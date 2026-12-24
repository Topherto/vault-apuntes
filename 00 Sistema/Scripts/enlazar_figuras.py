"""Enlaza las menciones de figuras y tablas de un PDF con su figura o tabla (prototipo).

Para cada pie «Figure 2.», «Fig. 2.», «Table 3.» crea un destino con nombre (`fig2`, `tab3`) en la
recuadro de la figura (o de la tabla) y un enlace sobre cada mención del cuerpo
(«Fig. 2», «fig. 1A», «Table 3»). PDF++ lo muestra igual que cualquier enlace interno: con Cmd y el
cursor sobre la mención aparece una vista previa de la página en esa posición, y un clic salta.

El destino es FitR (el recuadro de la figura o tabla con su pie), el tipo estándar para «mostrar este
recuadro»: cualquier visor lo entiende. PDF++ sin parchear solo convierte XYZ y FitBH a su subruta
(`destArrayToSubpath`), y la vista previa nativa de enlaces internos falla con Obsidian 1.12 (PDF++
0.40.31 se rompe al crear el visor del popover); por eso `parchear_pdfplus.py` agrega un popover propio
que dibuja ese recuadro.

Uso (por defecto escribe una copia y no toca el original):
  uv run -q --with pymupdf python -I enlazar_figuras.py ENTRADA.pdf SALIDA.pdf
  ... enlazar_figuras.py ENTRADA.pdf SALIDA.pdf --informe     (solo cuenta; no escribe)
  ... --incluir-dudosas    conserva las figuras o tablas cuyo recuadro es solo el pie (por defecto se omiten)

Qué hace con lo que ya existe: si el PDF ya tiene destinos `bibN` creados por `enlazar_citas.py`
(árbol plano), los conserva y agrega los nuevos ordenando el árbol. Se detiene sin escribir si el
árbol de destinos tiene /Kids o nombres `fig…`/`tab…` ya definidos.

Límites del prototipo: la figura se ubica por las imágenes y los trazos que hay justo encima del pie
(pie debajo, como en la mayoría de las revistas); las tablas se anclan en el pie (pie arriba). No
resuelve «Figuras 1 y 2» (enlaza solo el primer número), ni paneles repartidos en varias páginas.
"""
import re
import sys

import pymupdf

# Pie con signo («Fig. 1.», «Table 1:») o, como Springer, «Fig. 1 Texto» / «Table 1⏎Título» (número seguido
# de espacio o salto y de mayúscula); «Table 3s muestra…» y «Table 2 shows…» (minúscula) no son pies.
PIE = re.compile(r"^\s*(Figure|Fig\.?|FIGURE|FIG\.?|Table|TABLE)\s*(\d{1,2})(?:\s*[.:|—–\-]\s*\S|[ \t]*\n\s*[A-Z]|[ \t]+[A-Z])", re.S)
FIN_LINEA = re.compile(r"\b(Fig(?:ure)?s?\.?|Tables?)\s*$", re.I)
INICIO_LINEA = re.compile(r"\s*(\d{1,2})([A-Za-z]?)\b")
MENCION = re.compile(r"\b(Fig(?:ure)?s?\.?|Tables?)\s*(\d{1,2})([A-Za-z]?)\b", re.I)


def tipo(palabra):
    return "fig" if palabra.lower().startswith("f") else "tab"


def graficos(pagina):
    """Rectángulos de imágenes y trazos de la página (no de texto)."""
    r = [pymupdf.Rect(i["bbox"]) for i in pagina.get_image_info()]
    # etiquetas cortas (ejes, esquemas químicos) cuentan como parte de la figura
    r += [pymupdf.Rect(b[:4]) for b in pagina.get_text("blocks") if b[6] == 0 and len(b[4].strip()) < 25]
    r += [pymupdf.Rect(d["rect"]) for d in pagina.get_drawings() if d["rect"].width > 2 or d["rect"].height > 2]
    return [x for x in r if not x.is_empty and x.width * x.height > 4]


def pies_de_pagina(pagina):
    """{(tipo, n): (bbox_pie)} de los bloques de texto que empiezan como un pie."""
    res = {}
    for b in pagina.get_text("blocks"):
        if b[6] != 0:
            continue
        m = PIE.match(b[4])
        if m:
            res.setdefault((tipo(m.group(1)), int(m.group(2))), pymupdf.Rect(b[:4]))
    return res


HUECO_PT = 16   # hueco máximo hacia arriba entre el bloque principal de tinta y otro tramo sustancial
TRAMO_PT = 30   # alto mínimo de un tramo para sumarlo por encima del bloque principal


def _tinta_arriba(pagina, pie, tope):
    """Y del borde superior de la figura en una página escaneada, o None.

    Mide la tinta por filas en la columna del pie. El bloque principal es el tramo de tinta más alto
    (huecos de hasta 4 pt se unen). Hacia arriba solo se suman tramos sustanciales (>= TRAMO_PT) a
    menos de HUECO_PT, o tramos con un hueco de hasta 6 pt; así se detiene ante líneas sueltas de
    una tabla o del texto, aunque el gráfico tenga huecos internos mayores (el eje, p. ej.).
    """
    clip = pymupdf.Rect(pie.x0, max(tope, 0), pie.x1, pie.y0)
    if clip.height < 10:
        return None
    pix = pagina.get_pixmap(matrix=pymupdf.Matrix(1, 1), clip=clip, colorspace=pymupdf.csGRAY)
    w, h, datos = pix.width, pix.height, pix.samples
    tramos, cur = [], None
    for y in range(h):
        if any(datos[y * w + x] < 150 for x in range(w)):
            if cur is None:
                cur = [y, y]
            else:
                cur[1] = y
        elif cur and y - cur[1] > 4:
            tramos.append(cur)
            cur = None
    if cur:
        tramos.append(cur)
    if not tramos:
        return None
    k = max(range(len(tramos)), key=lambda i: tramos[i][1] - tramos[i][0])
    top = tramos[k][0]
    previo = None  # fin del tramo que se descartó justo encima
    def ancho(t):  # extensión horizontal de la tinta del tramo
        xs = [x for x in range(w) if any(datos[y * w + x] < 170 for y in range(t[0], t[1] + 1))]
        return (max(xs) - min(xs)) if xs else 0
    for t in reversed(tramos[:k]):
        hueco = top - t[1]
        # un tramo estrecho (marca del eje, p. ej. «20») también cuenta; una línea de tabla o de texto ocupa la columna
        if hueco <= 6 or (hueco <= HUECO_PT and t[1] - t[0] >= TRAMO_PT) or (hueco <= 30 and ancho(t) <= 0.25 * w):
            top = t[0]
        else:
            previo = t[1]
            break
    # margen para las marcas del eje que quedan sueltas encima del gráfico, sin pisar el tramo descartado
    top = max(top - 28, (previo + 4) if previo is not None else 3)
    return clip.y0 + top


def region_figura(pagina, pie):
    """Recuadro de la figura (ver `_region_figura`) más las líneas de continuación del pie, que el
    extractor deja como bloques aparte («…is the line of identity»)."""
    caja, metodo = _region_figura(pagina, pie)
    for _ in range(3):
        sig = [pymupdf.Rect(b[:4]) for b in pagina.get_text("blocks")
               if b[6] == 0 and not PIE.match(b[4]) and len(b[4].strip()) < 100
               and -6 <= b[1] - caja.y1 <= 8 and (b[3] - b[1]) <= 24
               and b[0] >= pie.x0 - 4 and b[2] <= pie.x1 + 4]
        if not sig:
            break
        caja |= min(sig, key=lambda r: r.y0)
    return caja, metodo


def _region_figura(pagina, pie):
    """Recuadro de la figura: gráficos contiguos justo encima del pie (misma columna) más el pie."""
    gs = graficos(pagina)
    caja = pymupdf.Rect(pie)
    arriba = pie.y0
    # tope: el pie de otra figura o un párrafo largo encima (figuras apiladas, texto del cuerpo)
    tope = max([b[3] for b in pagina.get_text("blocks")
                if b[6] == 0 and b[3] <= pie.y0 + 1 and b[2] > pie.x0 and b[0] < pie.x1
                and (PIE.match(b[4]) or len(b[4].strip()) >= 120)] + [0])
    gs = [g for g in gs if g.y0 >= tope - 2]
    # gráficos que pertenecen al pie de otra figura puesto a su costado (pie junto a la imagen)
    otros = [pymupdf.Rect(b[:4]) for b in pagina.get_text("blocks")
             if b[6] == 0 and PIE.match(b[4]) and pymupdf.Rect(b[:4]) != pie]
    def ajeno(g):
        return any(min(g.y1, q.y1) - max(g.y0, q.y0) > 10 and (0 <= q.x0 - g.x1 <= 30 or 0 <= g.x0 - q.x1 <= 30)
                   for q in otros)
    def propio(g):  # imagen justo encima del pie y en su misma columna: no es del pie vecino
        solape = min(g.x1, pie.x1) - max(g.x0, pie.x0)
        return pie.y0 - 30 <= g.y1 <= pie.y0 + 2 and solape >= 0.5 * min(g.width, pie.width)
    # cabecera de revista: trazos pequeños en el margen superior (no son parte de la figura)
    gs = [g for g in gs if not (g.y1 < 0.055 * pagina.rect.height and g.height < 20)]
    gs = [g for g in gs if propio(g) or not ajeno(g)]
    hay = True
    while hay:
        hay = False
        for g in gs:
            if g.y1 <= arriba + 2 and g.y1 >= arriba - 26 and g.y0 < arriba and g.x1 > pie.x0 - 4 and g.x0 < pie.x1 + 4:
                arriba = g.y0
                caja |= g
                hay = True
    if arriba >= pie.y0:  # pie al costado de la imagen (Anesth Analg): gráficos pegados a izquierda o derecha
        lado = [g for g in graficos(pagina) if min(g.y1, pie.y1) - max(g.y0, pie.y0) > 10
                and (0 <= pie.x0 - g.x1 <= 30 or 0 <= g.x0 - pie.x1 <= 30) and g.width * g.height > 2000]
        if lado:
            for g in lado:
                caja |= g
            return caja, "gráficos al costado"
    # página escaneada (una imagen que cubre la página): no hay gráficos que medir. Se mide la tinta
    # en la columna del pie hacia arriba, hasta un hueco en blanco mayor que HUECO_PT, el texto largo
    # de arriba o el número de página
    if caja.height < 100:
        try:
            escaneada = any(r.width * r.height >= 0.8 * pagina.rect.width * pagina.rect.height
                            for im in pagina.get_images(full=True) for r in pagina.get_image_rects(im[0]))
        except Exception:
            escaneada = False
        if escaneada:
            tope2 = max([tope] + [b[3] for b in pagina.get_text("blocks")
                                  if b[6] == 0 and re.fullmatch(r"\s*\d{1,3}\s*", b[4]) and b[3] < 0.1 * pagina.rect.height])
            top = _tinta_arriba(pagina, pie, tope2)
            if top is not None and pie.y0 - top > 40:
                return pymupdf.Rect(pie.x0, top, pie.x1, pie.y1), "escaneada (tinta sobre el pie)"
    return caja, "gráficos" if arriba < pie.y0 else "solo pie"


def region_tabla(pagina, pie):
    """Recuadro de la tabla: el pie más la tabla detectada justo debajo; si no hay, el pie y 150 pt hacia abajo."""
    try:
        tablas = [pymupdf.Rect(x.bbox) for x in pagina.find_tables().tables]
    except Exception:
        tablas = []
    debajo = [x for x in tablas if x.y0 >= pie.y1 - 6 and x.y0 - pie.y1 < 60 and x.x1 > pie.x0 and x.x0 < pie.x1]
    if debajo:
        return pie | min(debajo, key=lambda x: x.y0), "tabla detectada"
    return pymupdf.Rect(pie.x0, pie.y0, pie.x1, min(pie.y1 + 150, pagina.rect.y1)), "pie + 150 pt"


def destinos_y_menciones(doc):
    destinos = {}  # nombre -> (pno, rect, método)
    for pno, pagina in enumerate(doc):
        for (t, n), pie in pies_de_pagina(pagina).items():
            nombre = f"{t}{n}"
            if nombre in destinos:
                continue  # el primer pie es el de la figura; los siguientes suelen ser paneles o referencias
            caja, metodo = region_figura(pagina, pie) if t == "fig" else region_tabla(pagina, pie)
            destinos[nombre] = (pno, caja, metodo)
    menciones = []
    for pno, pagina in enumerate(doc):
        pies = [b[:4] for b in pagina.get_text("blocks") if b[6] == 0 and PIE.match(b[4])]
        for b in pagina.get_text("rawdict")["blocks"]:
            lineas = b.get("lines", [])
            for k, l in enumerate(lineas):
                if any(pymupdf.Rect(l["bbox"]).intersects(pymupdf.Rect(p)) for p in pies):
                    continue
                chars = [c for s in l["spans"] for c in s["chars"]]
                texto = "".join(c["c"] for c in chars)
                # «Figure» al final de una línea y el número al inicio de la siguiente
                fin = FIN_LINEA.search(texto)
                if fin and k + 1 < len(lineas) and not any(pymupdf.Rect(lineas[k + 1]["bbox"]).intersects(pymupdf.Rect(p)) for p in pies):
                    c2 = [c for s in lineas[k + 1]["spans"] for c in s["chars"]]
                    t2 = "".join(c["c"] for c in c2)
                    m2 = INICIO_LINEA.match(t2)
                    if m2:
                        nombre = f"{tipo(fin.group(1))}{int(m2.group(1))}"
                        if nombre in destinos:
                            for cs in (chars[fin.start():fin.end()], c2[:m2.end()]):
                                rect = pymupdf.Rect(cs[0]["bbox"])
                                for c in cs[1:]:
                                    rect |= pymupdf.Rect(c["bbox"])
                                menciones.append((pno, nombre, rect))
                for m in MENCION.finditer(texto):
                    nombre = f"{tipo(m.group(1))}{int(m.group(2))}"
                    if nombre not in destinos:
                        continue
                    cs = chars[m.start():m.end()]
                    rect = pymupdf.Rect(cs[0]["bbox"])
                    for c in cs[1:]:
                        rect |= pymupdf.Rect(c["bbox"])
                    menciones.append((pno, nombre, rect))
    return destinos, menciones


PAR_NOMBRE = re.compile(r"(\((?:\\.|[^\\)])*\)|<[0-9A-Fa-f\s]+>)\s*(\[[^\]]*\]|\d+\s+\d+\s+R|<<.*?>>)", re.S)


def _decodificar(token):
    """Texto de un nombre del PDF, literal «(…)» o hexadecimal «<FEFF…>»."""
    if token.startswith("<"):
        b = bytes.fromhex(re.sub(r"\s", "", token[1:-1]))
        return b[2:].decode("utf-16-be", "replace") if b[:2] == b"\xfe\xff" else b.decode("latin-1")
    return re.sub(r"\\(.)", r"\1", token[1:-1])


def _hojas(doc, texto, vistos, hojas):
    """{nombre: (token, destino)} de un nodo del árbol de nombres, bajando por /Kids (sin repetir nodos)."""
    cuerpo = re.sub(r"/Limits\s*\[[^\]]*\]", "", texto)
    for m in PAR_NOMBRE.finditer(cuerpo.split("/Kids")[0] if "/Kids" in cuerpo else cuerpo):
        hojas[_decodificar(m.group(1))] = (m.group(1), m.group(2))
    if "/Kids" in cuerpo:
        ini = cuerpo.index("/Kids")
        for k in re.findall(r"(\d+)\s+\d+\s+R", cuerpo[ini:cuerpo.index("]", ini)]):
            if int(k) not in vistos:
                vistos.add(int(k))
                _hojas(doc, doc.xref_object(int(k)), vistos, hojas)


def fusionar_arbol(doc, nuevos):
    """Agrega {nombre: 'dest'} al árbol /Names/Dests conservando (y ordenando) los que ya hay. Si el árbol
    tiene /Kids lo aplana en un solo nivel; el llamador comprueba después que no se perdió ningún nombre."""
    cat = doc.pdf_catalog()
    tipo_n, valor = doc.xref_get_key(cat, "Names")
    existentes = {}
    if tipo_n != "null":
        texto = doc.xref_object(int(valor.split()[0])) if tipo_n == "xref" else valor
        m = re.search(r"/Dests\s+(\d+)\s+\d+\s+R", texto)
        raiz = doc.xref_object(int(m.group(1))) if m else texto
        _hojas(doc, raiz, set(), existentes)
        for k in existentes:
            if k in nuevos:
                raise SystemExit(f"No se escribió nada: el destino «{k}» ya existe.")
    todos = {**existentes, **{k: (f"({k})", v) for k, v in nuevos.items()}}
    arbol = "<< /Names [ " + " ".join(f"{todos[k][0]} {todos[k][1]}" for k in sorted(todos)) + " ] >>"
    if tipo_n == "null":
        doc.xref_set_key(cat, "Names", f"<< /Dests {arbol} >>")
    elif tipo_n == "xref":
        doc.xref_set_key(int(valor.split()[0]), "Dests", arbol)
    else:
        doc.xref_set_key(cat, "Names", f"<< /Dests {arbol} >>")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args or "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__.strip())
        return
    solo_informe = "--informe" in sys.argv
    if not solo_informe and len(args) < 2:
        raise SystemExit("Falta la ruta de salida (o usar --informe).")
    doc = pymupdf.open(args[0])
    destinos, menciones = destinos_y_menciones(doc)
    rotadas = sorted({pno + 1 for pno, _, _ in menciones if doc[pno].rotation} | {d[0] + 1 for d in destinos.values() if doc[d[0]].rotation})
    if rotadas:
        print(f"Páginas rotadas (se omiten sus figuras y menciones): {rotadas}")
        destinos = {n: d for n, d in destinos.items() if not doc[d[0]].rotation}
        menciones = [m for m in menciones if not doc[m[0]].rotation and m[1] in destinos]
    dudosas = sorted(n for n, (_, _, m) in destinos.items() if m in ("solo pie", "pie + 150 pt"))
    if dudosas and "--incluir-dudosas" not in sys.argv:
        print(f"Omitidas (no se encontró la figura o la tabla; mostrarían solo el pie): {dudosas}")
        destinos = {n: d for n, d in destinos.items() if n not in dudosas}
        menciones = [m for m in menciones if m[1] in destinos]
    cuenta = {}
    for _, n, _ in menciones:
        cuenta[n] = cuenta.get(n, 0) + 1
    for n in sorted(destinos, key=lambda k: (k[:3], int(k[3:]))):
        pno, caja, metodo = destinos[n]
        print(f"  {n:6} pág {pno + 1:3} caja=({caja.x0:4.0f},{caja.y0:4.0f},{caja.x1:4.0f},{caja.y1:4.0f}) {metodo:15} menciones: {cuenta.get(n, 0)}")
    print(f"{len(destinos)} destinos y {len(menciones)} menciones enlazables")
    if solo_informe:
        return
    if not destinos or not menciones:
        raise SystemExit("No se escribió nada: no hay figuras o tablas con menciones.")
    for pno, nombre, rect in menciones:
        doc[pno].insert_link({"kind": pymupdf.LINK_GOTO, "page": -1, "from": rect, "to": nombre})
    nuevos = {}
    for nombre, (pno, caja, _) in destinos.items():
        inv = ~doc[pno].transformation_matrix
        a, b = pymupdf.Point(caja.x0, caja.y1) * inv, pymupdf.Point(caja.x1, caja.y0) * inv
        izq, der, abajo, arriba = min(a.x, b.x) - 2, max(a.x, b.x) + 2, min(a.y, b.y) - 2, max(a.y, b.y) + 2
        nuevos[nombre] = f"[{doc.page_xref(pno)} 0 R /FitR {izq:.2f} {abajo:.2f} {der:.2f} {arriba:.2f}]"
    fusionar_arbol(doc, nuevos)
    doc.save(args[1], garbage=0, deflate=True)
    print(f"Escrito en {args[1]}")


if __name__ == "__main__":
    main()
