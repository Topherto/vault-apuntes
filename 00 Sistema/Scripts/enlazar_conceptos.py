"""Enlaza en el cuerpo de un apunte cada mención de sus notas de concepto (procedimiento, punto 10).

Uso:
  python3 -I "00 Sistema/Scripts/enlazar_conceptos.py" "ruta/del/apunte.md" [más apuntes…] [--aplicar]

Sin --aplicar solo informa (modo de prueba). Conceptos del apunte: los enlazados en las propiedades,
los ya enlazados en el cuerpo y las notas de Conceptos/ que enlazan al apunte. Términos buscados: el
nombre de la nota y sus aliases, salvo los de EXCLUIDOS. Las siglas (todo mayúsculas) se buscan
respetando mayúsculas; el resto, sin distinguirlas. El texto enlazado conserva la forma del apunte.

Dónde enlaza: desde la primera sección después del callout de convenciones hasta antes de
"## Referencias (References)". No toca encabezados, títulos de callout, líneas ↗, enlaces o
incrustaciones existentes, enlaces markdown, URL ni código. En tablas escribe el `|` del enlace como `\\|`.
Creado el 2026-10-21 (procedimiento v14).
"""
import sys, os, re, glob, unicodedata

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
# Aliases que no se buscan: palabras comunes o unidades que darían enlaces falsos. Tampoco se buscan
# los que tienen [ ] | # ^, que romperían el enlace.
EXCLUIDOS = {"abierto", "adaptativo", "met", "mets"}

nfc = lambda t: unicodedata.normalize("NFC", t)

def frontmatter(s):
    m = re.match(r"---\n(.*?)\n---\n", s, re.S)
    return (m.group(1), m.end()) if m else ("", 0)

def aliases(y):
    m = re.search(r"^aliases:\n((?:  - .*\n?)*)", y, re.M)
    return [l[4:].strip().strip('"') for l in m.group(1).splitlines()] if m else []

def conceptos():
    out = {}
    for p in glob.glob(os.path.join(RAIZ, "Conceptos", "*.md")):
        s = nfc(open(p, encoding="utf-8").read())
        out[nfc(os.path.basename(p)[:-3])] = (aliases(frontmatter(s)[0]), s)
    return out

PROTEGIDO = re.compile(r"!?\[\[[^\]]*\]\]|\[[^\]]*\]\([^)]*\)|`[^`]*`|https?://\S+|\^ref\d+")

def patron(termino):
    sigla = termino.upper() == termino and any(c.isalpha() for c in termino)
    cuerpo = "[-–]".join(re.escape(x) for x in re.split(r"[-–]", termino))
    return re.compile(r"(?<![\w\-/])" + cuerpo + r"(?![\w\-])", 0 if sigla else re.I)

def procesar(ruta, todos, aplicar):
    rel = nfc(os.path.relpath(ruta, RAIZ))[:-3]
    s = nfc(open(ruta, encoding="utf-8").read())
    y, fin_y = frontmatter(s)
    cuerpo = s[fin_y:]
    nombres = set(re.findall(r"\[\[Conceptos/([^\]|#]+)", y)) | set(re.findall(r"\[\[Conceptos/([^\]|#\\]+)", cuerpo))
    nombres |= {n for n, (a, cs) in todos.items() if re.search(r"\[\[" + re.escape(rel) + r"(\.md)?[#|\]]", cs)}
    nombres = {n for n in nombres if n in todos}
    terminos = []
    for n in nombres:
        for t in [n] + todos[n][0]:
            t = re.sub(r"\s*\(.*?\)\s*$", "", t) if t == n and "(" in t else t
            if t and t.lower() not in EXCLUIDOS and not re.search(r"[\[\]|#^]", t):
                terminos.append((t, n))
    terminos.sort(key=lambda x: -len(x[0]))
    pats = [(patron(t), n) for t, n in terminos]
    # zona: desde la primera sección después de las convenciones hasta Referencias
    m = re.search(r"^> \[!note\]- Convenciones de este apunte$.*?^(?!>)", cuerpo, re.M | re.S)
    ini = m.end() if m else 0
    fin = cuerpo.find("\n## Referencias (References)")
    fin = len(cuerpo) if fin < 0 else fin
    lineas = cuerpo[ini:fin].split("\n")
    cuenta = {n: 0 for n in nombres}
    ejemplos = {}
    for i, l in enumerate(lineas):
        if re.match(r"^\s*#|^(> )*\[!|^\s*↗|^(> )*!\[\[|^---$", l):
            continue
        tabla = re.match(r"^(> )*\|", l) is not None
        piezas, pos = [], 0
        for pm in PROTEGIDO.finditer(l):
            piezas.append((l[pos:pm.start()], True)); piezas.append((pm.group(0), False)); pos = pm.end()
        piezas.append((l[pos:], True))
        nueva = []
        for texto, libre in piezas:
            if not libre:
                nueva.append(texto); continue
            marcas = []
            for p, n in pats:
                def sust(mm, n=n):
                    marcas.append((n, mm.group(0)))
                    return f"\x00{len(marcas)-1}\x00"
                texto = p.sub(sust, texto)
            def restaurar(mm):
                n, t = marcas[int(mm.group(1))]
                cuenta[n] += 1
                ejemplos.setdefault(n, l.strip()[:110])
                sep = "\\|" if tabla else "|"
                return "[[Conceptos/" + n + sep + t + "]]"
            nueva.append(re.sub(r"\x00(\d+)\x00", restaurar, texto))
        lineas[i] = "".join(nueva)
    nuevo = s[:fin_y] + cuerpo[:ini] + "\n".join(lineas) + cuerpo[fin:]
    print(f"\n## {os.path.basename(ruta)}")
    for n in sorted(nombres):
        print(f"  {cuenta[n]:4d}  {n}" + ("   ← sin menciones encontradas" if cuenta[n] == 0 else ""))
    if aplicar and nuevo != s:
        open(ruta, "w", encoding="utf-8").write(nuevo)
        print("  (guardado)")

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--aplicar"]
    todos = conceptos()
    for a in args:
        procesar(os.path.abspath(a), todos, "--aplicar" in sys.argv)
