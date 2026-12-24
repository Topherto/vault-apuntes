"""Repara un PDF para que el popover de referencias de PDF++ funcione.

PDF++ solo muestra la bibliografía al pasar el cursor sobre una cita si el PDF tiene destinos con
nombre (`bib1`, `B1`…) de tipo XYZ (o FitBH) y enlaces internos hacia ellos. Este script cubre el
fallo que `enlaces_pdf.py` diagnostica como SIN ENLACES (citas en superíndice y bibliografía
numerada «23. Autor…», como Purdon 2015): crea un destino `bibN` en cada entrada de la bibliografía
y un enlace sobre cada número citado en el cuerpo. Requiere además el parche de PDF++
(`parchear_pdfplus.py`), porque en esos PDF el pie de página va antes que la bibliografía en el
archivo y PDF++ sin parche mostraría el pie en vez de la referencia.

Uso (el PDF se pasa como argumento; por defecto escribe una copia y no toca el original):
  uv run -q --with pymupdf python -I enlazar_citas.py ENTRADA.pdf SALIDA.pdf
  ... enlazar_citas.py ENTRADA.pdf --reemplazar
      Sustituye el PDF por la versión reparada y guarda el original en
      <respaldos>/pdf-originales/ (config.json, fuera del vault). Después hay que regenerar la ficha
      del PDF (cambia su huella MD5): fichas_pdf.py conserva el seguimiento de lectura.

Qué NO hace: no cambia el texto, las imágenes ni las páginas; solo agrega destinos y enlaces.
Con `--rehacer` repara también los PDF que ya tienen enlaces de cita de la editorial pero mal puestos
(anclas imprecisas, nombres que PDF++ no reconoce): borra esos enlaces hacia la bibliografía, agrega
los `bibN` y las citas por texto, y conserva el resto de destinos (figuras, tablas…); no escribe si
perdería alguno.
Se detiene sin escribir nada si no encuentra una bibliografía numerada consistente (1, 2, 3… sin
saltos) o ningún número citado en superíndice. No cubre citas «(Autor, año)» ni «[12]».
"""
import os
import re
import shutil
import sys

import pymupdf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402

COPIAS = os.path.join(cv.RESPALDOS, "pdf-originales")
ENCABEZADO = re.compile(r"(References|Bibliography|Referencias|Literature Cited|Reference List|Works Cited)\s*[:.]?", re.I)
# «1. Autor», «1) Autor», «1 Autor» y, para texto de OCR que pierde los espacios, «1.Autor»
ENTRADA_REF = re.compile(r"^\s*(\d{1,3})(?:[.)]\s*|\s+)[A-ZÁÉÍÓÚÑ]")
SOLO_NUMEROS = re.compile(r"^[\d,\s–\-]+$")


def tramo(ocurrencias, inicio):
    """Entradas n = 1, 2, 3… en orden de lectura a partir de la ocurrencia `inicio`; tolera saltos de
    hasta 2 números seguidos (una entrada que no se leyó bien). Devuelve {n: ocurrencia}."""
    n_actual, res = 1, {1: ocurrencias[inicio]}
    for oc in ocurrencias[inicio + 1:]:
        if n_actual + 1 <= oc[0] <= n_actual + 3:
            n_actual = oc[0]
            res[n_actual] = oc
    return res


def entradas_bibliografia(doc):
    """({n: (pno, x, y_superior)}, pagina_inicial) de la bibliografía numerada; (None, motivo) si no
    es consistente. Elige el tramo consecutivo 1…N más largo después del encabezado «References» y
    rechaza el PDF si hay otra lista de tamaño comparable (numeración reiniciada: cuadros, anexos)."""
    if sum(len(p.get_text().strip()) for p in doc) < 400 * len(doc):
        return None, "el PDF casi no tiene texto (escaneado): hace falta OCR antes (ver ocr_pdf.swift)"
    encabezados = []
    for pno in range(len(doc)):
        for b in doc[pno].get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                if ENCABEZADO.fullmatch("".join(s["text"] for s in l["spans"]).strip()):
                    encabezados.append(pno)
    sin_encabezado = not encabezados
    if sin_encabezado:  # bibliografía a continuación del texto, sin título: se busca en todo el PDF y se exige más
        encabezados = [0]
    ocurrencias = []  # (n, pno, x, y) en orden de lectura
    for pno in range(min(encabezados), len(doc)):
        for b in doc[pno].get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                m = ENTRADA_REF.match("".join(s["text"] for s in l["spans"]))
                if m:
                    ocurrencias.append((int(m.group(1)), pno, l["bbox"][0], l["bbox"][1]))
    tramos = [tramo(ocurrencias, s) for s, oc in enumerate(ocurrencias) if oc[0] == 1]
    if not tramos:  # el número de entrada va en una línea aparte (Lancet): se usa solo si no hay «1. Autor»
        ocurrencias = []
        for pno in range(min(encabezados), len(doc)):
            for b in doc[pno].get_text("dict")["blocks"]:
                for l in b.get("lines", []):
                    m = re.fullmatch(r"\s*(\d{1,3})\s*", "".join(s["text"] for s in l["spans"]))
                    if m:
                        ocurrencias.append((int(m.group(1)), pno, l["bbox"][0], l["bbox"][1]))
        tramos = [tramo(ocurrencias, s) for s, oc in enumerate(ocurrencias) if oc[0] == 1]
    if not tramos:
        return None, "no hay entradas numeradas «1. Autor…» después del encabezado"
    tramos.sort(key=len, reverse=True)
    principal = tramos[0]
    ids = {id(o) for o in principal.values()}
    for otro in tramos[1:]:
        compartidas = sum(1 for o in otro.values() if id(o) in ids)
        if len(otro) >= 3 and compartidas < len(otro) / 2 and len(principal) < 3 * len(otro):
            return None, (f"la numeración se repite: hay listas de tamaño comparable ({len(principal)} y {len(otro)} "
                          "entradas; varias listas de referencias o numeración reiniciada)")
    if len(principal) < (12 if sin_encabezado else 5):
        return None, (f"no se encontró el encabezado «References» y la lista numerada es corta ({len(principal)} entradas)"
                      if sin_encabezado else f"solo {len(principal)} entradas numeradas")
    faltan = [n for n in range(1, max(principal) + 1) if n not in principal]
    if len(faltan) > max(3, max(principal) // 10):
        return None, f"la numeración tiene demasiados saltos (faltan {faltan[:8]})"
    entradas = {n: (o[1], o[2], o[3]) for n, o in principal.items()}
    pagina_1 = entradas[1][0]
    return entradas, max([p for p in encabezados if p <= pagina_1] or [pagina_1])


def citas_en_superindice(doc, hasta_pagina, validas):
    """[(pno, n, rect)] para cada número citado en superíndice antes de la bibliografía."""
    citas = []
    for pno in range(hasta_pagina):
        for b in doc[pno].get_text("rawdict")["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    if not (s["flags"] & 1):
                        continue
                    txt = "".join(c["c"] for c in s["chars"])
                    if not SOLO_NUMEROS.match(txt.strip()):
                        continue
                    for m in re.finditer(r"\d+", txt):
                        n = int(m.group())
                        if n not in validas:
                            continue
                        cs = s["chars"][m.start():m.end()]
                        rect = pymupdf.Rect(cs[0]["bbox"])
                        for c in cs[1:]:
                            rect |= pymupdf.Rect(c["bbox"])
                        citas.append((pno, n, rect))
    return citas


AGRUPADA = re.compile(r"[(\[](\d{1,3}(?:\s*[,–\-]\s*\d{1,3})*)[)\]]")


def citas_entre_parentesis(doc, hasta_pagina, validas):
    """[(pno, n, rect)] para citas «(61)», «(5, 7)» o «[12]» en el cuerpo. Conservador: descarta las que
    parecen enumeraciones («(1) después…», o al comienzo de línea) para no enlazar una referencia falsa."""
    citas = []
    for pno in range(hasta_pagina):
        for b in doc[pno].get_text("rawdict")["blocks"]:
            for l in b.get("lines", []):
                chars = [c for s in l["spans"] for c in s["chars"]]
                texto = "".join(c["c"] for c in chars)
                for m in AGRUPADA.finditer(texto):
                    if m.start() == 0 or not re.search(r"[\w.,;:)]\s?$", texto[:m.start()]):
                        continue
                    if re.match(r"\s[a-záéíóúñ]", texto[m.end():m.end() + 2]):
                        continue
                    for g in re.finditer(r"\d+", m.group(1)):
                        n = int(g.group())
                        if n not in validas:
                            continue
                        a = m.start(1) + g.start()
                        cs = chars[a:a + len(g.group())]
                        rect = pymupdf.Rect(cs[0]["bbox"])
                        for c in cs[1:]:
                            rect |= pymupdf.Rect(c["bbox"])
                        citas.append((pno, n, rect))
    return citas


def quitar_enlaces_a_bibliografia(doc, inicio):
    """Borra los enlaces internos del cuerpo que apuntan a la bibliografía (de la página `inicio` en
    adelante): son los de la editorial, con anclas imprecisas u otro nombre. Devuelve cuántos quitó."""
    nombres = doc.resolve_names()
    quitados = 0
    for pno in range(inicio):
        for l in doc[pno].get_links():
            if l["kind"] != pymupdf.LINK_GOTO and l["kind"] != pymupdf.LINK_NAMED:
                continue
            destino = l.get("page", -1)
            if destino is None or destino < 0:
                destino = nombres.get(l.get("nameddest") or l.get("name") or "", {}).get("page", -1)
            if destino >= inicio:
                doc[pno].delete_link(l)
                quitados += 1
    return quitados


def crear_enlaces(doc, rehacer=False):
    entradas, inicio = entradas_bibliografia(doc)
    if entradas is None:
        raise SystemExit(f"No se escribió nada: {inicio}.")
    citas = citas_en_superindice(doc, inicio, entradas)
    estilo = "superíndice"
    if not citas:
        citas = citas_entre_parentesis(doc, inicio, entradas)
        estilo = "entre paréntesis o corchetes"
        if len({n for _, n, _ in citas}) < max(10, len(entradas) // 2):  # pocas: casi seguro enumeraciones y no citas
            raise SystemExit(f"No se escribió nada: solo {len(citas)} citas entre paréntesis para {len(entradas)} entradas (poco fiable).")
    if not citas:
        raise SystemExit("No se escribió nada: no hay números citados en superíndice ni entre paréntesis antes de la bibliografía.")
    for pno in {p for p, _, _ in citas}:
        if doc[pno].rotation:
            raise SystemExit(f"No se escribió nada: la página {pno + 1} está rotada.")
    quitados = quitar_enlaces_a_bibliografia(doc, inicio) if rehacer else 0
    for pno, n, rect in citas:
        doc[pno].insert_link({"kind": pymupdf.LINK_GOTO, "page": -1, "from": rect, "to": f"bib{n}"})
    hojas = []
    for n in sorted(entradas, key=lambda k: f"bib{k}"):  # el árbol de nombres va ordenado como texto
        pno, x, y = entradas[n]
        # de coordenadas de PyMuPDF (origen arriba a la izquierda, relativo al área visible) a las
        # del PDF; la matriz de la página cubre CropBox desplazado y distinto del MediaBox
        px, py = pymupdf.Point(x, y) * ~doc[pno].transformation_matrix
        hojas.append(f"(bib{n}) [{doc.page_xref(pno)} 0 R /XYZ {max(px - 1, 0):.2f} {py + 2:.2f} null]")
    arbol = "<< /Names [ " + " ".join(hojas) + " ] >>"
    if rehacer:  # se conservan los destinos de la editorial (figuras, tablas…) y se agregan los bibN
        _fusionar_arbol()(doc, {re.match(r"\((bib\d+)\)", h).group(1): h.split(") ", 1)[1] for h in hojas})
        faltan = [n for n in range(1, max(entradas) + 1) if n not in entradas]
        return (f"{len(citas)} enlaces de cita ({estilo}) y {len(entradas)} destinos bibN; "
                f"{quitados} enlaces de la editorial reemplazados" + (f"; sin destino las entradas {faltan}" if faltan else ""))
    cat = doc.pdf_catalog()
    tipo, valor = doc.xref_get_key(cat, "Names")
    if tipo == "null":
        doc.xref_set_key(cat, "Names", f"<< /Dests {arbol} >>")
    else:
        # ya hay /Names (con otras ramas: archivos, JavaScript…): se agrega /Dests dentro de él
        xref_names = int(valor.split()[0]) if tipo == "xref" else None
        if xref_names is None:
            raise SystemExit("No se escribió nada: /Names está incrustado y no se pudo fusionar.")
        if doc.xref_get_key(xref_names, "Dests")[0] != "null":
            raise SystemExit("No se escribió nada: el PDF ya tiene un árbol /Names/Dests.")
        doc.xref_set_key(xref_names, "Dests", arbol)
    faltan = [n for n in range(1, max(entradas) + 1) if n not in entradas]
    aviso = f"; sin destino las entradas {faltan}" if faltan else ""
    return f"{len(citas)} enlaces de cita ({estilo}) y {len(entradas)} destinos bibN{aviso}"


def _fusionar_arbol():
    """`fusionar_arbol` de enlazar_figuras.py (con `python -I` el directorio del script no está en sys.path)."""
    import importlib.util
    espec = importlib.util.spec_from_file_location("enlazar_figuras", os.path.join(os.path.dirname(os.path.abspath(__file__)), "enlazar_figuras.py"))
    mod = importlib.util.module_from_spec(espec)
    espec.loader.exec_module(mod)
    return mod.fusionar_arbol


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args or "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__.strip())
        return
    entrada = args[0]
    reemplazar = "--reemplazar" in sys.argv
    if not reemplazar and len(args) < 2:
        raise SystemExit("Falta la ruta de salida (o usar --reemplazar).")
    salida = entrada + ".tmp" if reemplazar else args[1]
    if os.path.exists(salida):
        raise SystemExit(f"{salida} ya existe; no se sobrescribe.")
    doc = pymupdf.open(entrada)
    rehacer = "--rehacer" in sys.argv
    nombres_antes = set(doc.resolve_names())
    if not rehacer and (nombres_antes or any(l["kind"] == pymupdf.LINK_GOTO for p in range(min(len(doc), 12)) for l in doc[p].get_links())):
        raise SystemExit("No se escribió nada: el PDF ya tiene destinos o enlaces internos; este script solo repara los SIN ENLACES (ver enlaces_pdf.py).")
    resumen = crear_enlaces(doc, rehacer)
    doc.save(salida, garbage=0, deflate=True)
    doc.close()
    if rehacer:  # no se debe perder ningún destino que ya tenía el PDF
        perdidos = nombres_antes - set(pymupdf.open(salida).resolve_names())
        if perdidos:
            os.remove(salida)
            raise SystemExit(f"No se escribió nada: se perderían {len(perdidos)} destinos de la editorial (p. ej. {sorted(perdidos)[:3]}).")
    if reemplazar:
        os.makedirs(COPIAS, exist_ok=True)
        copia = os.path.join(COPIAS, os.path.basename(entrada))
        if os.path.exists(copia):
            os.remove(salida)
            raise SystemExit(f"Ya hay un original guardado en {copia}; no se reemplazó nada.")
        shutil.copy2(entrada, copia)
        os.replace(salida, entrada)
        print(f"{resumen}. Original guardado en {copia}. Regenerar la ficha del PDF.")
    else:
        print(f"{resumen}. Escrito en {salida}")


if __name__ == "__main__":
    main()
