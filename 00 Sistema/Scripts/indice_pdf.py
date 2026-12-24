"""Índice (marcadores) para los PDF que no traen uno, detectado de los encabezados del texto.

La barra lateral del visor de PDF (comando «PDF++: Show outline») muestra el índice que trae el propio
PDF; el panel Esquema de Obsidian solo muestra encabezados de notas. Este script detecta los encabezados por tamaño y estilo de la letra (pymupdf4llm), los
limpia y los escribe como índice del PDF con **guardado incremental**: el contenido original queda
intacto al comienzo del archivo y el índice se agrega al final. Revertir es recortar el archivo a su
tamaño original (anotado en el registro).

Uso:
  uv run -q --with pymupdf4llm python -I "00 Sistema/Scripts/indice_pdf.py" ver PDF [PDF ...]
  ... indice_pdf.py ver --carpeta DIR [--recursivo] [--max N]   (solo veredicto por PDF y recuento)
  ... indice_pdf.py escribir PDF [PDF ...] | --carpeta DIR [--recursivo] [--max N]
  ... indice_pdf.py revertir PDF [PDF ...]
Opciones: --max-paginas N (por omisión 150; los PDF más largos se saltan, suelen ser libros);
--registro CSV (otro registro, para pruebas sobre copias en /tmp).

Qué PDF no se tocan (veredicto): TIENE_INDICE (ya trae índice, aunque sea pobre), ESCANEADO (sin capa
de texto con tamaños de letra), CIFRADO, LARGO (más de --max-paginas), POCOS (menos de 3 encabezados
tras la limpieza), NO_INCREMENTAL (el PDF está dañado y solo se podría reescribir completo) y ERROR.

Al escribir: anota la fila en `00 Sistema/Datos/indices_pdf.csv` (ruta, MD5 y tamaño antes y después,
n.º de encabezados) y actualiza `huella_md5`, `tamaño_bytes` y `tamaño_kb` en la ficha del PDF (la
que tiene `pdf: "[[ruta]]"`), sin tocar el resto de la ficha. `revertir` busca la fila por ruta o por
MD5 actual, comprueba que el PDF no cambió desde entonces, lo recorta y comprueba que el MD5 vuelve a
ser el original.
"""
import csv
import datetime
import hashlib
import os
import re
import sys
import unicodedata
from collections import defaultdict

import pymupdf
import pymupdf4llm

VAULT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REGISTRO = os.path.join(VAULT, "00 Sistema", "Datos", "indices_pdf.csv")
FICHAS = os.path.join(VAULT, "Adjuntos", "Fichas de PDF")
CAMPOS = ["fecha", "accion", "ruta", "md5_antes", "bytes_antes", "md5_despues", "bytes_despues", "n_encabezados"]
MIN_ENCABEZADOS = 3
MAX_NIVELES = 3
MAX_LARGO = 120


def nfc(s):
    return unicodedata.normalize("NFC", s)


def md5(ruta):
    h = hashlib.md5()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def relativa(ruta):
    a = nfc(os.path.abspath(ruta))
    v = nfc(VAULT)
    return a[len(v) + 1:] if a.startswith(v + os.sep) else a


# ---------- detección y limpieza ----------

def limpiar(titulo):
    t = re.sub(r"</?[a-zA-Z][^>]*>", "", titulo)          # <mark>, <sup>…
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)        # [texto](enlace)
    t = re.sub(r"(\*\*|__|`)", "", t)
    t = re.sub(r"(?<![\w])[*_]|[*_](?![\w])", "", t)       # _cursiva_, *cursiva*
    t = re.sub(r"\s+", " ", t).strip(" #-–—:·|")
    return t


def descartable(t):
    if len(t) < 3 or len(t) > MAX_LARGO:
        return True
    if re.fullmatch(r"[\W\d_]+", t):                       # solo números o signos
        return True
    if re.fullmatch(r"\d+[.)]?\s*[A-Ea-eVFTvft ,]{1,12}", t):  # respuestas de un test: «1. FTTFF»
        return True
    if re.fullmatch(r"\d+[.)]?\s*\(?[a-eA-E]\)?", t):            # «6. (b)»
        return True
    if re.fullmatch(r"(page|página|pág\.?)\s*\d+(\s*(of|de)\s*\d+)?", t, re.I):
        return True
    if t[0].islower() and t.endswith("."):                 # fragmento de frase: «thrombi may be missed.»
        return True
    if re.fullmatch(r"(?:\w ){3,}\w", t):                  # letras sueltas: «S A V E A H A A R T»
        return True
    return False


def detectar(doc):
    """Lista de (nivel_bruto, página 0-based, título limpio) en el orden del documento."""
    chunks = pymupdf4llm.to_markdown(doc, page_chunks=True, show_progress=False, ignore_images=True,
                                      use_ocr=False)
    crudos = []
    for i, ch in enumerate(chunks):
        meta = ch.get("metadata", {}) or {}
        pag = meta.get("page_number", meta.get("page", i + 1))
        pag = (pag - 1) if isinstance(pag, int) and pag >= 1 else i
        for linea in ch.get("text", "").splitlines():
            m = re.match(r"^(#{1,6})\s+(.+)", linea)
            if m:
                t = limpiar(m.group(2))
                if not descartable(t):
                    crudos.append((len(m.group(1)), pag, t))
    # cabeceras o pies de página repetidos: el mismo texto en 3 o más páginas distintas
    paginas = defaultdict(set)
    for _, p, t in crudos:
        paginas[t.casefold()].add(p)
    salida = []
    for n, p, t in crudos:
        if len(paginas[t.casefold()]) >= 3:
            continue
        if salida and salida[-1][2].casefold() == t.casefold():
            continue
        salida.append((n, p, t))
    return salida


def niveles(items):
    """Niveles brutos (n.º de #) → 1..3, sin saltos (cada nivel ≤ anterior + 1)."""
    usados = sorted({n for n, _, _ in items})
    mapa = {n: i + 1 for i, n in enumerate(usados)}
    salida, previo = [], 0
    for n, p, t in items:
        nv = mapa[n]
        if nv > MAX_NIVELES:
            continue
        nv = min(nv, previo + 1)
        salida.append((nv, p, t))
        previo = nv
    return salida


def altura(page, titulo):
    """Coordenada y (arriba de la página = 0) del encabezado, para que el clic caiga sobre él."""
    palabras = titulo.split()
    for k in (6, 4, 2):
        frag = " ".join(palabras[:k])
        if len(frag) < 3:
            continue
        r = page.search_for(frag)
        if r:
            return max(0.0, r[0].y0 - 12)
    return 0.0


def analizar(ruta, max_paginas):
    """Devuelve (veredicto, toc, doc). toc en formato de set_toc; doc abierto solo si veredicto LISTO."""
    try:
        doc = pymupdf.open(ruta)
    except Exception as e:
        return f"ERROR ({e})", [], None
    if doc.needs_pass or doc.is_encrypted or (doc.metadata or {}).get("encryption"):
        doc.close()
        return "CIFRADO", [], None
    if doc.get_toc():
        n = len(doc.get_toc())
        doc.close()
        return f"TIENE_INDICE ({n})", [], None
    if doc.page_count > max_paginas:
        n = doc.page_count
        doc.close()
        return f"LARGO ({n} pág.)", [], None
    muestra = range(min(doc.page_count, 5))
    if sum(len(doc[i].get_text().strip()) for i in muestra) < 200:
        doc.close()
        return "ESCANEADO", [], None
    try:
        items = niveles(detectar(doc))
    except Exception as e:
        doc.close()
        return f"ERROR ({e})", [], None
    if len(items) < MIN_ENCABEZADOS:
        doc.close()
        return f"POCOS ({len(items)})", [], None
    toc = []
    for nv, p, t in items:
        y = altura(doc[p], t)
        toc.append([nv, t, p + 1, {"kind": pymupdf.LINK_GOTO, "page": p, "to": pymupdf.Point(0, y), "zoom": 0}])
    return "LISTO", toc, doc


# ---------- registro y ficha ----------

def registrar(fila):
    nuevo = not os.path.exists(REGISTRO)
    os.makedirs(os.path.dirname(REGISTRO), exist_ok=True)
    with open(REGISTRO, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        if nuevo:
            w.writeheader()
        w.writerow(fila)


def filas_registro():
    if not os.path.exists(REGISTRO):
        return []
    with open(REGISTRO, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ficha_de(rel):
    """Ficha cuyo `pdf:` enlaza a esta ruta del vault (None si no hay o si la ruta está fuera)."""
    if os.path.isabs(rel) or not os.path.isdir(FICHAS):
        return None
    buscado = f"[[{nfc(rel)}]]"
    for nombre in os.listdir(FICHAS):
        if not nombre.endswith(".md"):
            continue
        ruta = os.path.join(FICHAS, nombre)
        with open(ruta, encoding="utf-8") as f:
            cabeza = f.read(4000)
        m = re.search(r'^pdf:\s*"?(\[\[.*?\]\])"?\s*$', cabeza, re.M)
        if m and nfc(m.group(1)) == buscado:
            return ruta
    return None


def actualizar_ficha(rel, md5_completo, tam):
    ficha = ficha_de(rel)
    if not ficha:
        return "sin ficha"
    with open(ficha, encoding="utf-8") as f:
        texto = f.read()
    m = re.match(r"---\n(.*?\n)---\n", texto, re.S)
    if not m:
        return "ficha sin propiedades"
    cab = m.group(1)
    antes = re.search(r'^huella_md5:\s*"?([0-9a-f]*)"?\s*$', cab, re.M)
    cab2 = re.sub(r'^huella_md5:.*$', f'huella_md5: "{md5_completo[:8]}"', cab, count=1, flags=re.M)
    cab2 = re.sub(r'^(tama(?:ñ|ñ)o_bytes):.*$', rf'\g<1>: {tam}', cab2, count=1, flags=re.M)
    cab2 = re.sub(r'^(tama(?:ñ|ñ)o_kb):.*$', rf'\g<1>: {tam // 1024}', cab2, count=1, flags=re.M)
    if cab2 == cab:
        return f"ficha sin cambios ({os.path.basename(ficha)})"
    with open(ficha, "w", encoding="utf-8") as f:
        f.write("---\n" + cab2 + "---\n" + texto[m.end():])
    previa = antes.group(1) if antes else "?"
    return f"ficha actualizada ({os.path.basename(ficha)}; huella {previa} → {md5_completo[:8]})"


# ---------- comandos ----------

def mostrar(toc):
    for nv, t, p, _ in toc:
        print(f"    {'  ' * (nv - 1)}{t}  (p. {p})")


def cmd_ver(rutas, max_paginas, detalle):
    cuenta = defaultdict(int)
    for r in rutas:
        ver, toc, doc = analizar(r, max_paginas)
        cuenta[ver.split()[0]] += 1
        print(f"{ver:<22} {relativa(r)}" + (f"  [{len(toc)} encabezados]" if toc else ""))
        if detalle and toc:
            mostrar(toc)
        if doc:
            doc.close()
    if len(rutas) > 1:
        print("\nRecuento: " + ", ".join(f"{k} {v}" for k, v in sorted(cuenta.items())))


def cmd_escribir(rutas, max_paginas, detalle):
    cuenta = defaultdict(int)
    for r in rutas:
        rel = relativa(r)
        ver, toc, doc = analizar(r, max_paginas)
        if ver != "LISTO":
            cuenta[ver.split()[0]] += 1
            print(f"{ver:<22} {rel}  (no se escribe)")
            continue
        if not doc.can_save_incrementally():
            doc.close()
            cuenta["NO_INCREMENTAL"] += 1
            print(f"{'NO_INCREMENTAL':<22} {rel}  (no se escribe)")
            continue
        md5_a, tam_a = md5(r), os.path.getsize(r)
        try:
            doc.set_toc(toc)
            doc.save(r, incremental=True, encryption=pymupdf.PDF_ENCRYPT_KEEP, no_new_id=True)
        except Exception as e:
            doc.close()
            cuenta["ERROR"] += 1
            print(f"{'ERROR':<22} {rel}  ({e})")
            continue
        doc.close()
        # comprobación: el comienzo del archivo es el original y el índice se lee de vuelta
        with open(r, "rb") as f:
            inicio = hashlib.md5(f.read(tam_a)).hexdigest()
        leido = pymupdf.open(r).get_toc()
        if inicio != md5_a or [(a, b, c) for a, b, c in leido] != [(a, b, c) for a, b, c, _ in toc]:
            print(f"{'ERROR':<22} {rel}  (la comprobación falló: revisar a mano; tamaño original {tam_a})")
            cuenta["ERROR"] += 1
            continue
        md5_d, tam_d = md5(r), os.path.getsize(r)
        registrar({"fecha": datetime.date.today().isoformat(), "accion": "escrito", "ruta": rel,
                   "md5_antes": md5_a, "bytes_antes": tam_a, "md5_despues": md5_d,
                   "bytes_despues": tam_d, "n_encabezados": len(toc)})
        cuenta["ESCRITO"] += 1
        print(f"{'ESCRITO':<22} {rel}  [{len(toc)} encabezados; +{tam_d - tam_a} bytes; {actualizar_ficha(rel, md5_d, tam_d)}]")
        if detalle:
            mostrar(toc)
    if len(rutas) > 1:
        print("\nRecuento: " + ", ".join(f"{k} {v}" for k, v in sorted(cuenta.items())))


def cmd_revertir(rutas):
    filas = filas_registro()
    for r in rutas:
        rel = relativa(r)
        actual = md5(r)
        candidatas = [f for f in filas if f["accion"] == "escrito" and (f["md5_despues"] == actual or nfc(f["ruta"]) == nfc(rel))]
        if not candidatas:
            print(f"{'SIN_REGISTRO':<22} {rel}")
            continue
        fila = candidatas[-1]
        if actual == fila["md5_antes"]:
            print(f"{'YA_ORIGINAL':<22} {rel}  (ya está revertido)")
            continue
        if fila["md5_despues"] != actual:
            print(f"{'CAMBIADO':<22} {rel}  (el PDF cambió después de escribir el índice; no se recorta)")
            continue
        with open(r, "r+b") as f:
            f.truncate(int(fila["bytes_antes"]))
        vuelta = md5(r)
        if vuelta != fila["md5_antes"]:
            print(f"{'ERROR':<22} {rel}  (MD5 tras recortar {vuelta} ≠ original {fila['md5_antes']})")
            continue
        tam = os.path.getsize(r)
        registrar({"fecha": datetime.date.today().isoformat(), "accion": "revertido", "ruta": rel,
                   "md5_antes": actual, "bytes_antes": fila["bytes_despues"], "md5_despues": vuelta,
                   "bytes_despues": tam, "n_encabezados": 0})
        print(f"{'REVERTIDO':<22} {rel}  [MD5 original {vuelta[:8]}; {actualizar_ficha(rel, vuelta, tam)}]")


def pdfs_de(carpeta, maximo, recursivo):
    salida = []
    for raiz, dirs, archivos in os.walk(carpeta):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".")) if recursivo else []
        for a in sorted(archivos):
            if a.lower().endswith(".pdf"):
                salida.append(os.path.join(raiz, a))
                if maximo and len(salida) >= maximo:
                    return salida
    return salida


def main(argv):
    if len(argv) < 2 or argv[0] not in ("ver", "escribir", "revertir"):
        print(__doc__)
        return 2
    comando, resto = argv[0], argv[1:]
    def opcion(nombre, defecto=None):
        if nombre in resto:
            i = resto.index(nombre)
            valor = resto[i + 1]
            del resto[i:i + 2]
            return valor
        return defecto
    global REGISTRO
    REGISTRO = opcion("--registro", REGISTRO)
    max_paginas = int(opcion("--max-paginas", 150))
    maximo = int(opcion("--max", 0))
    carpeta = opcion("--carpeta")
    recursivo = "--recursivo" in resto
    if recursivo:
        resto.remove("--recursivo")
    if carpeta and not os.path.isdir(carpeta):
        print(f"No existe la carpeta: {carpeta}")
        return 1
    rutas = pdfs_de(carpeta, maximo, recursivo) if carpeta else resto
    faltan = [r for r in rutas if not os.path.isfile(r)]
    if faltan:
        print("No existe: " + "; ".join(faltan))
        return 1
    detalle = not carpeta
    if comando == "ver":
        cmd_ver(rutas, max_paginas, detalle)
    elif comando == "escribir":
        cmd_escribir(rutas, max_paginas, detalle)
    else:
        cmd_revertir(rutas)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
