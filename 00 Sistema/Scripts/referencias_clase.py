#!/usr/bin/env python3
"""Referencias que aparecen en las láminas de una clase, desde el OCR de su nota de láminas (plan de láminas, fase L4).

Uso:
  python3 -I "00 Sistema/Scripts/referencias_clase.py" extraer NOTA_LAMINAS.md
      Sin red. Arma las citas que trae el OCR (lámina de «Referencias» o láminas con la cita completa) y muestra cada una
      con los datos leídos (autor, año, volumen, página, DOI, título) y las láminas donde aparece su título.
  python3 -I "00 Sistema/Scripts/referencias_clase.py" resolver NOTA_LAMINAS.md [--ejecutar]
      CON RED (fuera del sandbox): resuelve cada cita en PubMed con `referencias.py` (DOI; autor + año + volumen + página;
      título; palabras del título) y muestra la sección «Referencias de la clase». Con --ejecutar la escribe en la nota,
      antes de la primera lámina (así `depurar` y `laminas.py` no la toman por parte de una lámina), y reemplaza la anterior.

Qué hace y qué no:
  - La cita es OCR: puede traer letras mal leídas. El PMID y el DOI salen SOLO de PubMed/Crossref vía `referencias.py`; nunca
    del OCR. Una cita que no se resuelve queda «sin resolver» con su texto, para buscarla a mano.
  - Solo extrae citas que traen al menos autor, año y (DOI o título largo). Un artículo que la clase muestra solo como captura
    de pantalla, sin revista ni año (por ejemplo, la portada de un artículo en una lámina), no se extrae: aparece en la lámina,
    pero no en esta lista, salvo que también esté en la lámina de referencias.
  - Las láminas de cada referencia se buscan por las palabras de su título en el OCR de todas las láminas (≥ 5 palabras, ≥ 60 % y ≥ 75 % de la mejor).
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REFERENCIAS_PY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "referencias.py")
ENCABEZADO = "## Referencias de la clase"
AÑO = r"(?:19|20)\d\d"
PARTICULAS = r"(?:(?:de|van|von|der|den|da|di|du|del|la|le|ten|ter)\s+)*"
# «Apellido, A.», «Apellido AB,» o «Apellido, A. B.,»: el comienzo de una cita
INICIO = re.compile(rf"^{PARTICULAS}[A-ZÀ-Þ][\w'’\-]+(?:,\s*|\s+)(?:[A-Z0-9]{{1,3}}\b[.,]|[A-Z]\.\s?[A-Z]?\.?,)")
DOI = re.compile(r"\b(10\.\d{4,9}/[^\s,;]+?)\.?(?=\s|$)")


def sin_tildes(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn").lower()


def leer_nota(ruta):
    """[(n, minutos, [líneas de OCR sin escapes])] de una nota de láminas."""
    t = open(ruta, encoding="utf-8").read()
    if not re.search(r"^tipo:\s*[\"']?laminas-clase", t[:1500], re.M):
        sys.exit(f"{ruta} no es una nota de láminas (tipo: laminas-clase)")
    out = []
    for sec in re.split(r"^(?=## L\d+\s*$)", t, flags=re.M)[1:]:
        n = int(re.match(r"## L(\d+)", sec).group(1))
        mt = re.search(r"^\*\*(\d+:\d\d–\d+:\d\d)\*\*", sec, re.M)
        bloque = re.search(r"^> \[!quote\][^\n]*\n((?:> [^\n]*\n?)*)", sec, re.M)
        lineas = [re.sub(r"\\([#>*+\-.)])", r"\1", l[2:]) for l in (bloque.group(1).splitlines() if bloque else [])]
        out.append((n, mt.group(1) if mt else "", lineas))
    return out


def completa(c):
    return bool(DOI.search(c) or re.search(r"\d{2,}\s*[–-]\s*\d{2,}", c))


def agrupar(lineas):
    """Citas de una lámina. Un trozo nuevo empieza en una línea con forma de comienzo de cita cuando el anterior ya trae un año.
    Las líneas que no empiezan una cita (continuación de título o de revista, que el OCR ordenó antes o después de su comienzo)
    se pegan al trozo anterior si este está incompleto (sin DOI ni páginas) o si son «PMID», «doi», «Epub» o un enlace; si no, se
    guardan y van tras el comienzo de la cita siguiente. El texto siempre empieza por la línea de comienzo."""
    trozos, cur, previas = [], None, []
    for l in lineas:
        l = l.strip()
        if not l or l.lower() == "referencias":
            continue
        if INICIO.match(l) and (cur is None or re.search(AÑO, cur)):
            if cur is not None:
                trozos.append(cur)
            cur = (l + " " + " ".join(previas)).strip()
            previas = []
        elif cur is not None:
            if re.match(r"(?:PMID|PMCID|doi|Epub|https?://|Available)", l, re.I) or not completa(cur):
                cur += " " + l
            else:
                previas.append(l)
        else:
            previas.append(l)
    if cur is not None:
        trozos.append(cur)
    return trozos


def campos(texto, n):
    """Línea para referencias.py: «n|autor|año|vol|pág|doi|título» (APA) o «n. texto» (Vancouver, que ya sabe leer)."""
    doi = DOI.search(texto)
    doi = doi.group(1) if doi else ""
    m = re.search(rf"\(({AÑO})[a-z]?\)\.?\s*(.*)", texto)
    if not m:                                           # estilo Vancouver: referencias.py lo lee solo
        return f"{n}. {texto}", {"estilo": "Vancouver", "doi": doi}
    año, resto = m.group(1), m.group(2)
    a = re.match(rf"({PARTICULAS}[A-ZÀ-Þ][\w'’\-]+)", texto)
    autor = a.group(1) if a else ""
    partes = re.split(r"(?<=[a-z0-9\)\]?])[.?]\s+(?=[A-Z0-9])", resto, maxsplit=1)
    titulo = partes[0].strip().rstrip(".")
    cola = partes[1] if len(partes) > 1 else ""
    v = re.search(r",\s*(\d+)\s*(?:\(\s*\d+\s*\))?\s*,\s*([A-Za-z]?\d+)\s*[–-]", cola)
    vol, pag = (v.group(1), v.group(2)) if v else ("", "")
    return "|".join([str(n), autor, año, vol, pag, doi, titulo]), {"estilo": "APA", "autor": autor, "año": año, "titulo": titulo, "doi": doi}


def palabras_titulo(t, minimo=4):
    return [w for w in re.findall(r"[a-z0-9]+", sin_tildes(t)) if len(w) >= minimo]


def laminas_de(titulo, secciones, excluir=()):
    """Láminas cuyo OCR contiene ≥ 5 palabras del título y ≥ 60 % de ellas, y al menos el 75 % de lo que alcanza la que más
    coincide (así una lámina con otro artículo del mismo tema no se toma por esta)."""
    pal = set(palabras_titulo(titulo))
    if len(pal) < 3:
        return []
    puntos = []
    for n, _, lineas in secciones:
        if n in excluir:
            continue
        texto = set(re.findall(r"[a-z0-9]+", sin_tildes(" ".join(lineas))))
        k = len(pal & texto)
        if k >= 5 and k / len(pal) >= 0.6:
            puntos.append((n, k / len(pal)))
    mejor = max((r for _, r in puntos), default=0)
    return [n for n, r in puntos if r >= 0.75 * mejor]


def extraer(secciones):
    """[(n de referencia, línea para referencias.py, info, texto de la cita, láminas donde está la cita completa)]"""
    refs, vistos, listas = [], set(), set()
    for n, _, lineas in secciones:
        trozos = agrupar(lineas)
        lista = sum(completa(t) for t in trozos) >= 3          # lámina de «Referencias»: varias citas completas
        if lista:
            listas.add(n)
        for t in trozos:
            if not re.search(AÑO, t) or len(t.split()) < 8 or not INICIO.match(t):
                continue
            # fuera de la lámina de referencias, solo una cita de forma estricta: «(2018).» o «2015 Nov;25(11)», con DOI o páginas
            if not lista and not (completa(t) and re.search(rf"\({AÑO}\)\.|\b{AÑO}\b[^;]{{0,12}};\s*\d+", t)):
                continue
            clave = " ".join(sin_tildes(t).split()[:6])
            if clave in vistos:
                continue
            vistos.add(clave)
            k = len(refs) + 1
            linea, info = campos(t, k)
            refs.append(dict(n=k, linea=linea, info=info, texto=t, lista=[n]))
    for r in refs:
        titulo = r["info"].get("titulo") or ""
        if not titulo:   # Vancouver: el título lo lee referencias.py; aquí se toma la primera oración larga tras los autores
            partes = re.split(r"(?<=[a-z0-9\)\]?])[.?]\s+(?=[A-Z0-9])", r["texto"])
            titulo = next((p for p in partes[1:] if len(p.split()) >= 4), "")
        r["titulo"] = titulo
        r["laminas"] = sorted(set(r["lista"] + laminas_de(titulo, secciones, excluir=listas)))
    return refs


def mostrar_extraidas(refs):
    print(f"{len(refs)} citas con autor, año y texto suficiente:")
    for r in refs:
        i = r["info"]
        print(f"[{r['n']}] ({i['estilo']}) láminas {', '.join('L' + str(x) for x in r['laminas'])}\n    {r['texto'][:230]}"
              + (f"\n    leído: autor «{i.get('autor', '')}» · año {i.get('año', '')} · DOI «{i.get('doi', '')}» · título «{r['titulo'][:90]}»"
                 if i["estilo"] == "APA" else f"\n    DOI leído: «{i.get('doi', '')}»"))


def resolver(refs):
    """Corre referencias.py --json con las citas (red). Devuelve la lista de resultados en el mismo orden."""
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write("\n".join(r["linea"] for r in refs) + "\n")
        ruta = f.name
    r = subprocess.run([sys.executable, "-I", REFERENCIAS_PY, ruta, "--json"], capture_output=True, text=True)
    os.unlink(ruta)
    try:
        return json.loads(r.stdout)
    except ValueError:
        sys.exit(f"referencias.py no devolvió JSON ({(r.stderr or r.stdout)[-300:]}). ¿Hay red? Este comando va fuera del sandbox.")


def doi_de_pubmed(res):
    """{PMID: DOI} según el esummary de PubMed. El DOI de `referencias.py --json` prefiere el que leyó el OCR de la cita (que puede
    venir mal leído); el de los enlaces sale solo de PubMed."""
    import importlib.util
    espec = importlib.util.spec_from_file_location("referencias", REFERENCIAS_PY)
    ref = importlib.util.module_from_spec(espec)
    espec.loader.exec_module(ref)
    pmids = [x["pmid"] for x in res if x["pmid"]]
    out = {}
    for i in range(0, len(pmids), 100):
        r = (ref.pedir("esummary.fcgi", id=",".join(pmids[i:i + 100])).get("result") or {})
        for p in pmids[i:i + 100]:
            ids = {a.get("idtype"): a.get("value") for a in (r.get(p) or {}).get("articleids", [])}
            out[p] = ids.get("doi", "")
    return out


def seccion(refs, res, secciones, dois):
    minutos = {n: m for n, m, _ in secciones}
    L = [ENCABEZADO, "",
         "Citas que trae el OCR de las láminas (lista de «Referencias» o cita completa en pantalla), resueltas en PubMed con "
         "`referencias_clase.py`. **El texto de la cita es OCR y puede traer letras mal leídas; el PMID y el DOI salen de PubMed y "
         "Crossref, no del OCR.** Las láminas se buscan por las palabras del título (no es una lectura de la lámina).", ""]
    ok = rev = sin = 0
    for r, x in zip(refs, res):
        est = x["estado"]
        ok += est.startswith("ok")
        rev += est.startswith("revisar")
        sin += est.startswith("sin")
        enl = []
        if x["pmid"]:
            enl.append(f"[PubMed](https://pubmed.ncbi.nlm.nih.gov/{x['pmid']}/)")
            d = dois.get(x["pmid"], "")
            if d:
                enl.append(f"[DOI](https://doi.org/{d.replace('(', '%28').replace(')', '%29')})")
            if x.get("pmc"):
                enl.append(f"[PMC](https://pmc.ncbi.nlm.nih.gov/articles/{x['pmc']}/)")
        lam = ", ".join(f"[[#L{n}|L{n}]] ({minutos.get(n, '')})" for n in r["laminas"])
        L.append(f"- **[{r['n']}]** {r['texto'][:260]}{'…' if len(r['texto']) > 260 else ''}")
        L.append(f"  - Láminas: {lam}")
        L.append(f"  - {'↗ ' + ' · '.join(enl) if enl else '↗ (buscar a mano)'} · PubMed: {est}"
                 + (f" · título en PubMed: «{x['titulo_pubmed']}{'…' if len(x['titulo_pubmed']) >= 70 else ''}»" if x["pmid"] and x.get("titulo_pubmed") else ""))
    L += ["", f"*{ok} resueltas, {rev} por revisar, {sin} sin resolver, de {len(refs)} citas.*", ""]
    return "\n".join(L), (ok, rev, sin)


def escribir(ruta, texto_seccion):
    t = open(ruta, encoding="utf-8").read()
    t = re.sub(rf"^{re.escape(ENCABEZADO)}\n.*?(?=^## L\d+\s*$)", "", t, flags=re.M | re.S)
    i = re.search(r"^## L1\s*$", t, re.M)
    if not i:
        sys.exit("la nota no tiene la sección «## L1»")
    t = t[:i.start()] + texto_seccion + "\n" + t[i.start():]
    open(ruta, "w", encoding="utf-8").write(t)


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) != 2 or a[0] not in ("extraer", "resolver"):
        sys.exit(__doc__)
    secciones = leer_nota(a[1])
    refs = extraer(secciones)
    if not refs:
        print("No se encontraron citas completas en el OCR de la nota.")
        return
    if a[0] == "extraer":
        mostrar_extraidas(refs)
        return
    res = resolver(refs)
    texto, (ok, rev, sin) = seccion(refs, res, secciones, doi_de_pubmed(res))
    print(texto)
    if "--ejecutar" in sys.argv:
        escribir(a[1], texto)
        print(f"→ sección escrita en {a[1]}")
    else:
        print("(Simulación: agregar --ejecutar para escribirla en la nota.)")


if __name__ == "__main__":
    main()
