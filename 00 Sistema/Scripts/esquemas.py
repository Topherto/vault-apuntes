#!/usr/bin/env python3
"""Esquemas del vault: Mermaid para diagramas y SVG para ilustraciones (2026-11-10).

Uso (desde la raíz del vault; solo biblioteca estándar):
  python3 -I esquemas.py curva ESPEC.json SALIDA.svg   dibuja un gráfico de curvas (ejes, bandas, leyenda) desde un JSON
  python3 -I esquemas.py validar ARCHIVO [ARCHIVO...]  comprueba un .svg o un .md de Mermaid (estructura, fuente, textos dentro del lienzo)
  python3 -I esquemas.py renderizar ARCHIVO [--salida PNG] [--ancho N --alto N]
                                                       lo dibuja con Chrome headless para mirarlo antes de enlazarlo
  python3 -I esquemas.py ascii NOTA.md                 lista los bloques de código ASCII (número, líneas, tipo tabla/barras/dibujo y a qué pasarlos)
  python3 -I esquemas.py incrustar NOTA.md ESQUEMA [--titulo "## Esquemas"] [--reemplazar N]
                                                       agrega `![[esquema]]` bajo ese encabezado (lo crea al final si falta);
                                                       con --reemplazar N, en lugar del bloque ASCII número N
  python3 -I esquemas.py ficha FICHA.md ESQUEMA        agrega el esquema a la propiedad `esquemas` de la ficha de un PDF

Las reglas (carpeta, propiedades, pie de fuente) están en «Esquemas» del Vocabulario de propiedades.
`renderizar` de un Mermaid descarga mermaid.js una vez a /tmp/esquemas_cache (red: ejecutar fuera del sandbox).
"""
import json
import math
import re
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CACHE = Path("/tmp/esquemas_cache")
MERMAID_URL = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"
CARPETA = "Adjuntos/Esquemas"
FUENTE_TIPO = 'font-family="Helvetica, Arial, sans-serif"'


def salir(msg):
    sys.exit(f"ERROR: {msg}")


# ---------------------------------------------------------------- curva
def f(n):
    return f"{n:.1f}"


def valores_curva(c):
    """Lista de (x, y) en unidades de datos: `puntos` tal cual o una exponencial x0→x1, y0→y1 con curvatura k."""
    if "puntos" in c:
        return [tuple(p) for p in c["puntos"]]
    x0, x1, y0, y1 = c["x0"], c["x1"], c["y0"], c["y1"]
    k = c.get("k", 3.0)
    n = c.get("n", 120)
    pts = []
    for i in range(n + 1):
        u = i / n
        pts.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * (math.exp(k * u) - 1) / (math.exp(k) - 1)))
    return pts


def curva(espec, salida):
    e = json.loads(Path(espec).read_text(encoding="utf-8"))
    W, H = e.get("ancho", 900), e.get("alto", 500)
    izq, der, sup, inf = 90, W - 110, 85, H - 125
    xmin, xmax = e.get("x_min", 0), e.get("x_max", 100)
    ymin, ymax = e.get("y_min", 0), e.get("y_max", 40)

    def px(x):
        return izq + (x - xmin) / (xmax - xmin) * (der - izq)

    def py(y):
        return inf - (y - ymin) / (ymax - ymin) * (inf - sup)

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" {FUENTE_TIPO}>',
         f'<rect width="{W}" height="{H}" fill="white"/>',
         f'<text x="{W/2:g}" y="28" text-anchor="middle" font-size="18" font-weight="bold" fill="#222">{escape(e["titulo"])}</text>']
    for b in e.get("bandas", []):
        s.append(f'<rect x="{izq}" y="{f(py(b["y1"]))}" width="{der-izq}" height="{f(py(b["y0"]) - py(b["y1"]))}" fill="{b.get("color", "#fdebd0")}"/>')
    s.append(f'<line x1="{izq}" y1="{sup}" x2="{izq}" y2="{inf}" stroke="#333" stroke-width="2"/>')
    s.append(f'<line x1="{izq}" y1="{inf}" x2="{der}" y2="{inf}" stroke="#333" stroke-width="2"/>')
    for v in e.get("y_marcas", []):
        s.append(f'<line x1="{izq-5}" y1="{f(py(v))}" x2="{izq}" y2="{f(py(v))}" stroke="#333"/>'
                 f'<text x="{izq-10}" y="{f(py(v)+4)}" text-anchor="end" font-size="12" fill="#333">{v:g}</text>')
    for v in e.get("x_marcas", []):
        s.append(f'<line x1="{f(px(v))}" y1="{inf}" x2="{f(px(v))}" y2="{inf+5}" stroke="#333"/>'
                 f'<text x="{f(px(v))}" y="{inf+19}" text-anchor="middle" font-size="12" fill="#333">{v:g}</text>')
    ymid = (sup + inf) / 2
    s.append(f'<text x="30" y="{ymid:g}" text-anchor="middle" font-size="13" fill="#333" transform="rotate(-90 30 {ymid:g})">{escape(e["y_rotulo"])}</text>')
    s.append(f'<text x="{(izq+der)/2:g}" y="{inf+24}" text-anchor="middle" font-size="13" fill="#333">{escape(e["x_rotulo"])}</text>')
    for c in e.get("curvas", []):
        d = " L".join(f"{f(px(x))} {f(py(y))}" for x, y in valores_curva(c))
        trazo = f' stroke-dasharray="{c["trazo"]}"' if c.get("trazo") else ""
        s.append(f'<path d="M{d}" fill="none" stroke="{c["color"]}" stroke-width="{c.get("grosor", 2.5)}"{trazo}/>')
    for i, c in enumerate(e.get("curvas", [])):
        if not c.get("nombre"):
            continue
        y = sup + 16 + 16 * i
        trazo = f' stroke-dasharray="{c["trazo"]}"' if c.get("trazo") else ""
        s.append(f'<line x1="{izq+10}" y1="{y-4}" x2="{izq+34}" y2="{y-4}" stroke="{c["color"]}" stroke-width="{c.get("grosor", 2.5)}"{trazo}/>'
                 f'<text x="{izq+42}" y="{y}" font-size="12" fill="#222">{escape(c["nombre"])}</text>')
    for t in e.get("textos", []):
        s.append(f'<text x="{f(px(t["x"]))}" y="{f(py(t["y"]))}" text-anchor="{t.get("anclaje", "start")}" font-size="{t.get("tam", 12)}" fill="{t.get("color", "#222")}">{escape(t["texto"])}</text>')
    for i, linea in enumerate(e.get("pie", [])):
        s.append(f'<text x="{W/2:g}" y="{H-67+16*i}" text-anchor="middle" font-size="11" fill="#666">{escape(linea)}</text>')
    s.append("</svg>")
    Path(salida).write_text("\n".join(s) + "\n", encoding="utf-8")
    print(f"Escrito {salida}")


# ---------------------------------------------------------------- validar
def ancho_texto(t, tam):
    return len(t) * tam * 0.55


def validar_svg(p):
    problemas = []
    try:
        raiz = ET.parse(p).getroot()
    except ET.ParseError as ex:
        return [f"XML mal formado: {ex}"]
    vb = raiz.get("viewBox")
    if not vb:
        return ["falta viewBox"]
    _, _, W, H = [float(v) for v in vb.split()]
    textos = []
    for t in raiz.iter("{http://www.w3.org/2000/svg}text"):
        txt = "".join(t.itertext()).strip()
        if not txt:
            continue
        textos.append(txt)
        if t.get("transform"):
            continue
        x, y, tam = float(t.get("x", 0)), float(t.get("y", 0)), float(t.get("font-size", 16))
        w = ancho_texto(txt, tam)
        ancla = t.get("text-anchor", "start")
        x0, x1 = {"start": (x, x + w), "middle": (x - w / 2, x + w / 2), "end": (x - w, x)}[ancla]
        if x0 < 0 or x1 > W or y - tam < 0 or y > H:
            problemas.append(f"texto fuera del lienzo ({W:g}×{H:g}): «{txt[:50]}» (x {x0:.0f}–{x1:.0f}, y {y:.0f}; ancho estimado)")
    if not any("Fuente:" in t for t in textos):
        problemas.append("ningún texto del SVG empieza o contiene «Fuente:» (pie de fuente obligatorio)")
    return problemas


def validar_md(p):
    t = p.read_text(encoding="utf-8")
    problemas = []
    m = re.match(r"---\n(.*?)\n---\n", t, re.S)
    if not m:
        return ["falta el bloque de propiedades"]
    props = dict(re.findall(r"^(\w+):\s*(.*)$", m.group(1), re.M))
    if props.get("tipo") != "esquema":
        problemas.append("`tipo` debe ser `esquema`")
    for k in ("formato", "tema", "fuente"):
        if not props.get(k):
            problemas.append(f"falta la propiedad `{k}`")
    if props.get("formato") not in ("mermaid", None, ""):
        problemas.append("`formato` de una nota Mermaid debe ser `mermaid`")
    bloques = re.findall(r"```mermaid\n(.*?)```", t, re.S)
    if len(bloques) != 1:
        problemas.append(f"debe haber exactamente un bloque mermaid (hay {len(bloques)})")
    elif bloques[0].count('"') % 2:
        problemas.append("comillas sin cerrar en el bloque mermaid")
    if "Fuente:" not in t:
        problemas.append("falta la línea «*Fuente: …*» bajo el bloque")
    return problemas


def validar(archivos):
    fallo = False
    for a in archivos:
        p = Path(a)
        if not p.exists():
            salir(f"no existe {a}")
        pr = validar_svg(p) if p.suffix == ".svg" else validar_md(p)
        print(("OK    " if not pr else "FALLA ") + p.name)
        for x in pr:
            print("   -", x)
        fallo |= bool(pr)
    print("Revisan la estructura, la fuente y los textos dentro del lienzo; NO revisan que las cifras coincidan con el PDF ni cómo se ve (usar `renderizar`).")
    sys.exit(1 if fallo else 0)


# ---------------------------------------------------------------- renderizar
def chrome(args):
    if not Path(CHROME).exists():
        salir("no está Google Chrome en /Applications")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-sandbox", *args],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)


def renderizar(archivo, salida=None, ancho=None, alto=None):
    p = Path(archivo).resolve()
    salida = Path(salida or f"/tmp/esquemas_png/{p.stem}.png").resolve()
    salida.parent.mkdir(parents=True, exist_ok=True)
    if p.suffix == ".svg":
        raiz = ET.parse(p).getroot()
        _, _, W, H = [float(v) for v in raiz.get("viewBox").split()]
        html = salida.with_suffix(".html")
        html.write_text(f'<html><body style="margin:0;background:white"><img src="{p.as_uri()}"></body></html>', encoding="utf-8")
        chrome([f"--window-size={ancho or int(W)},{alto or int(H)}", f"--screenshot={salida}", html.as_uri()])
    else:
        m = re.search(r"```mermaid\n(.*?)```", p.read_text(encoding="utf-8"), re.S)
        if not m:
            salir("el .md no tiene bloque mermaid")
        js = CACHE / "mermaid.min.js"
        if not js.exists():
            CACHE.mkdir(parents=True, exist_ok=True)
            js.write_bytes(urllib.request.urlopen(MERMAID_URL, timeout=60).read())
        html = salida.with_suffix(".html")
        html.write_text(f'<html><body style="margin:10px;background:white"><pre class="mermaid">{escape(m.group(1))}</pre>'
                        f'<script src="{js.as_uri()}"></script><script>mermaid.initialize({{startOnLoad:true}});</script></body></html>',
                        encoding="utf-8")
        chrome([f"--window-size={ancho or 1300},{alto or 1500}", "--virtual-time-budget=10000", f"--screenshot={salida}", html.as_uri()])
    html.unlink(missing_ok=True)
    if not salida.exists():
        salir("Chrome no produjo la imagen")
    print(salida)


# ---------------------------------------------------------------- vincular
def ruta_vault(esquema):
    p = Path(esquema)
    if not p.exists():
        salir(f"no existe {esquema}")
    return str(p)


DIBUJO = re.compile(r"[─━│┃┌┐└┘├┤┬┴┼═║╔╗╚╝▲▼►◄▶◀]|──|-->|<--|==>")
BARRAS = re.compile(r"[█▓▒░]")
# Tabla: una línea separadora con columnas (+---+---+) o al menos dos filas con tres o más barras verticales.
SEP_TABLA = re.compile(r"^\s*\+[-=]+(\+[-=]+)+\+?\s*$", re.M)
FILA_TABLA = re.compile(r"^\s*\|.*\|.*\|\s*$", re.M)
# Tabla con bordes Unicode: un borde con cruce de columnas (┬ ┼ ┴) o filas `│ a │ b │` con todas las celdas con texto
# (así no se confunden con dos cajas lado a lado, que dejan un hueco en blanco entre sus `│`) y sin flechas.
BORDE_UNI = re.compile(r"^\s*[┌├└╔╠╚][─━═]+[┬┼┴╦╬╩]", re.M)
FILA_UNI = re.compile(r"^\s*[│┃║][^│┃║\n]*[│┃║][^│┃║\n]*[│┃║]", re.M)
FLECHAS = re.compile(r"[▲▼►◄▶◀]|-->|<--|==>")


def es_tabla_unicode(cuerpo):
    if FLECHAS.search(cuerpo):
        return False
    if BORDE_UNI.search(cuerpo):
        return True
    filas = 0
    for linea in cuerpo.splitlines():
        if not FILA_UNI.match(linea):
            continue
        celdas = re.split(r"[│┃║]", linea.strip())[1:-1]
        if len(celdas) >= 2 and all(c.strip() for c in celdas):
            filas += 1
    return filas >= 2


# Flujo vertical en ASCII puro (2026-12-15): una línea de solo «v» (o ↓) y otra que empieza con «|» sangrado, como
#     CONCENTRACIÓN PLASMÁTICA            o cadenas de dos o más « -> » en una línea («A -> B -> C»).
#              |  k1e
#              v
FLECHA_V = re.compile(r"^\s*[vV↓]\s*$", re.M)
TUBO_V = re.compile(r"^\s+\|(\s.*)?$", re.M)
SOLO_TUBO = re.compile(r"^\s+\|\s*$", re.M)   # dos o más líneas de solo «|»: pasos unidos por una línea vertical
CADENA = re.compile(r"\S\s+->\s+\S.*\s->\s+\S")


def filas_llenas(cuerpo, barra):
    """Filas «barra a barra b barra» con dos o más celdas y todas con texto."""
    n = 0
    for linea in cuerpo.splitlines():
        s = linea.strip()
        if s.startswith(barra) and s.endswith(barra) and s.count(barra) >= 3:
            celdas = s.split(barra)[1:-1]
            n += len(celdas) >= 2 and all(c.strip() for c in celdas)
    return n


def es_tabla_espacios(cuerpo):
    """Tabla alineada con espacios: 3 o más líneas seguidas con 2 o más columnas que empiezan en la misma posición
    (±1), separadas por 2 o más espacios. El texto corrido y las listas sangradas no alinean dos columnas."""
    racha, comunes = 0, None
    for linea in cuerpo.splitlines():
        cols = {m.start(1) for m in re.finditer(r"(?:^|\S {2,})(\S)", linea.rstrip())}
        if len(cols) < 2:
            racha, comunes = 0, None
            continue
        if comunes is None:
            comunes, racha = cols, 1
            continue
        inter = {c for c in comunes if any(abs(c - d) <= 1 for d in cols)}
        if len(inter) >= 2:
            comunes, racha = inter, racha + 1
            if racha >= 3:
                return True
        else:
            comunes, racha = cols, 1
    return False


def tipo_bloque(cuerpo):
    """'tabla', 'barras' o 'dibujo' según lo que trae el bloque; None si no parece un dibujo."""
    if (SEP_TABLA.search(cuerpo) or len(FILA_TABLA.findall(cuerpo)) >= 2) and not FLECHAS.search(cuerpo) \
            and filas_llenas(cuerpo, "|") >= 2 or es_tabla_unicode(cuerpo):
        # cajas «+---+» unidas por flechas o ramas de un árbol (celdas vacías entre «|») son un diagrama, no una tabla
        return "tabla"
    if BARRAS.search(cuerpo):
        return "barras"
    if (DIBUJO.search(cuerpo) or (FLECHA_V.search(cuerpo) and TUBO_V.search(cuerpo)) or CADENA.search(cuerpo)
            or len(SOLO_TUBO.findall(cuerpo)) >= 2 or SEP_TABLA.search(cuerpo) or len(FILA_TABLA.findall(cuerpo)) >= 2):
        return "dibujo"
    if es_tabla_espacios(cuerpo):
        return "tabla"
    return None


def bloques_ascii(t):
    """(inicio, fin, tipo) de cada bloque ``` sin lenguaje (o text) que es una tabla, unas barras o un dibujo ASCII.
    Lee las vallas línea por línea: el cierre de un bloque con lenguaje (```mermaid) no cuenta como apertura."""
    out = []
    pos = 0
    abierta = None  # (inicio, largo de la valla, lenguaje, inicio del cuerpo)
    for linea in t.splitlines(keepends=True):
        fin_linea = pos + len(linea)
        m = re.match(r"^[ \t]{0,3}(`{3,})[ \t]*([^`\s]*)[ \t]*$", linea.rstrip("\r\n"))
        if abierta is None:
            if m:
                abierta = (pos, len(m.group(1)), m.group(2).lower(), fin_linea)
        elif m and not m.group(2) and len(m.group(1)) >= abierta[1]:
            if abierta[2] in ("", "text"):
                tipo = tipo_bloque(t[abierta[3]:pos])
                if tipo:
                    out.append((abierta[0], fin_linea, tipo))
            abierta = None
        pos = fin_linea
    return out


SUGERENCIA = {
    "tabla": "tabla Markdown (no esquema)",
    "barras": "tabla Markdown, o Mermaid si es un flujo",
    "dibujo": "Mermaid (diagrama) o SVG (ilustración)",
}


def ascii_(nota):
    t = Path(nota).read_text(encoding="utf-8")
    bl = bloques_ascii(t)
    if not bl:
        print("Sin bloques ASCII.")
    for i, (a, b, tipo) in enumerate(bl, 1):
        l0, l1 = t.count("\n", 0, a) + 1, t.count("\n", 0, b)
        primera = next((x for x in t[a:b].splitlines()[1:] if x.strip()), "")
        print(f"{i}: líneas {l0}-{l1} | {tipo} -> {SUGERENCIA[tipo]} | {primera.strip()[:60]}")


def incrustar(nota, esquema, titulo="## Esquemas", reemplazar=None):
    ruta = ruta_vault(esquema)
    p = Path(nota)
    t = p.read_text(encoding="utf-8")
    emb = f"![[{ruta}]]"
    if emb in t:
        print("Ya estaba incrustado.")
        return
    if reemplazar:
        bl = bloques_ascii(t)
        if not 1 <= reemplazar <= len(bl):
            salir(f"no hay bloque ASCII número {reemplazar} (hay {len(bl)}; ver `esquemas.py ascii`)")
        a, b, _ = bl[reemplazar - 1]
        p.write_text(t[:a] + emb + "\n" + t[b:], encoding="utf-8")
        print(f"Bloque ASCII {reemplazar} reemplazado en {nota}: {emb}")
        return
    if re.search(rf"^{re.escape(titulo)}\s*$", t, re.M):
        m = re.search(rf"^{re.escape(titulo)}\s*$", t, re.M)
        resto = t[m.end():]
        sig = re.search(r"^#{1,6} ", resto, re.M)
        fin = m.end() + (sig.start() if sig else len(resto))
        t = t[:fin].rstrip("\n") + f"\n\n{emb}\n" + ("\n" + t[fin:] if sig else "")
    else:
        t = t.rstrip("\n") + f"\n\n{titulo}\n\n{emb}\n"
    p.write_text(t, encoding="utf-8")
    print(f"Incrustado en {nota}: {emb}")


def ficha(ficha_md, esquema):
    ruta = ruta_vault(esquema)
    ruta = ruta[:-3] if ruta.endswith(".md") else ruta
    enlace = f'  - "[[{ruta}]]"'
    p = Path(ficha_md)
    t = p.read_text(encoding="utf-8")
    m = re.match(r"(---\n)(.*?)(\n---\n)", t, re.S)
    if not m:
        salir("la ficha no tiene propiedades")
    props = m.group(2)
    if enlace in props:
        print("Ya constaba.")
        return
    if re.search(r"^esquemas:\s*$", props, re.M):
        props = re.sub(r"^(esquemas:\s*\n(?:  - .*\n?)*)", lambda g: g.group(1).rstrip("\n") + "\n" + enlace + "\n", props, count=1, flags=re.M).rstrip("\n")
    elif re.search(r"^esquemas:", props, re.M):
        salir("`esquemas` existe pero no es una lista; corregirla a mano")
    else:
        props = props + "\nesquemas:\n" + enlace
    p.write_text(m.group(1) + props + m.group(3) + t[m.end():], encoding="utf-8")
    print(f"Agregado a `esquemas` de {ficha_md}")


# ---------------------------------------------------------------- main
def main(a):
    if len(a) < 2 or a[0] in ("-h", "--help"):
        print(__doc__)
        return
    cmd, r = a[0], a[1:]
    opt = {}
    pos = []
    i = 0
    while i < len(r):
        if r[i].startswith("--") and i + 1 < len(r):
            opt[r[i][2:]] = r[i + 1]
            i += 2
        else:
            pos.append(r[i])
            i += 1
    if cmd == "curva" and len(pos) == 2:
        curva(*pos)
    elif cmd == "validar" and pos:
        validar(pos)
    elif cmd == "renderizar" and len(pos) == 1:
        renderizar(pos[0], opt.get("salida"), int(opt["ancho"]) if "ancho" in opt else None,
                   int(opt["alto"]) if "alto" in opt else None)
    elif cmd == "ascii" and len(pos) == 1:
        ascii_(pos[0])
    elif cmd == "incrustar" and len(pos) == 2:
        incrustar(pos[0], pos[1], opt.get("titulo", "## Esquemas"), int(opt["reemplazar"]) if "reemplazar" in opt else None)
    elif cmd == "ficha" and len(pos) == 2:
        ficha(*pos)
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main(sys.argv[1:])
