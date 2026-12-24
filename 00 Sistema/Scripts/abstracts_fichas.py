#!/usr/bin/env python3
"""Agrega a las fichas de PDF el abstract oficial del artículo, en una sección «## Abstract» al final del cuerpo, y su
conclusión en la propiedad «conclusion_abstract», para que el buscador de Obsidian encuentre los artículos por su
contenido sin abrir el PDF y Bibliografía.base muestre la conclusión en una columna y el abstract al pasar el cursor.

Uso (desde la raíz del vault; con red, fuera del sandbox):
  python3 -I "00 Sistema/Scripts/abstracts_fichas.py" --carpeta "Mi curso" [--simular]
  python3 -I "00 Sistema/Scripts/abstracts_fichas.py" --ficha "2025_ESAIC_… Ficha" [--ficha …]
  python3 -I "00 Sistema/Scripts/abstracts_fichas.py" --todas [--simular]
  opciones: --forzar (vuelve a buscar y reemplaza la sección, también los «no disponible») · --max N

Fuentes, en orden (se copian tal cual, sin traducir ni resumir):
  1. PubMed (efetch XML, de a 200 PMID por llamada): abstract estructurado, con sus secciones.
  2. Europe PMC por DOI (fichas sin PMID, o PMID sin abstract en PubMed).
  3. Crossref por DOI (el abstract que deposita la editorial, en JATS).
Sin abstract en ninguna: la sección lo dice («no disponible») y la ficha no se vuelve a consultar salvo con --forzar.
Antes de usar el PMID o el DOI se comprueba que sean del artículo de la ficha (verificar_ids): el título del registro
(PubMed; OpenAlex o Crossref) debe contener ≥ 70 % de las palabras de un título de la ficha (nombre del archivo o
propiedad titulo) o tener ≥ 75 % de sus palabras en las 2 primeras páginas del PDF. Si no, ese identificador no se
usa (se prueba el otro); si no queda ninguno, la sección lo dice y el resumen final lista la ficha.

Conclusión: la sección que PubMed clasifica como CONCLUSIONS (NlmCategory); si el registro no trae categoría o la trae
como UNASSIGNED (muchos de Lancet, BMC, JAMA Surgery…), y en Europe PMC y Crossref, la de rótulo «Conclusion(s)…», «Interpretation», «Implications» o «Summary»,
solo si el abstract tiene más de una sección. Un abstract sin secciones
no tiene conclusión: la propiedad no se escribe (no se adivina con la última frase). Es la única propiedad que toca.

La sección «## Abstract» va antes de «## Referencias» (referencias_fichas.py) y fichas_pdf.py conserva las dos, y la
propiedad, al regenerar la ficha. Un «#» pegado a una palabra se escribe «\\#» para no crear etiquetas.
"""
import html, json, os, re, subprocess, sys, time, unicodedata, urllib.parse
import xml.etree.ElementTree as ET
from datetime import date

DIR_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if DIR_SCRIPTS not in sys.path:
    sys.path.insert(0, DIR_SCRIPTS)
import texto_completo as tc

VAULT = os.path.dirname(os.path.dirname(DIR_SCRIPTS))
FICHAS = os.path.join(VAULT, "Adjuntos", "Fichas de PDF")
E = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
BLOQUE = re.compile(r"\n*^## Abstract\n.*?(?=\n## |\Z)", re.M | re.S)
REFS = re.compile(r"\n*^## Referencias\n.*?(?=\n## |\Z)", re.M | re.S)   # referencias_fichas.py
PROP = "conclusion_abstract"
ROTULO_CONCLUSION = re.compile(r"^(conclusions?|interpretation|implications?|summary)\b", re.I)
_ultimo = [0.0]


def pausa(segundos):
    espera = segundos - (time.time() - _ultimo[0])
    if espera > 0:
        time.sleep(espera)
    _ultimo[0] = time.time()


# --- texto ---------------------------------------------------------------------------------------------------------
def limpiar(t, marcado=True):
    """marcado=True: texto con etiquetas y entidades (JATS, HTML), que se quitan antes de decodificar los «&lt;».
    marcado=False: texto ya plano (PubMed, itertext): no se quita nada entre «<» y «>», que son signos (p<0.05)."""
    t = t or ""
    if marcado:
        t = html.unescape(re.sub(r"<[^>]+>", "", t))
    t = re.sub(r"\s+", " ", t).strip()
    t = t.replace("$", "\\$")                              # «$» abre fórmulas en Obsidian
    return re.sub(r"(^|\s)#(?=\w)", r"\1\\#", t)      # «#1» crearía una etiqueta


def secciones_jats(xml_o_html):
    """Abstract de Europe PMC (HTML con <h4>) o de Crossref (JATS con <jats:title>/<jats:p>) → [(rótulo, texto,
    categoría)]; la categoría queda vacía y conclusion() usa el rótulo."""
    t = re.sub(r"<(/?)jats:", r"<\1", xml_o_html or "")
    t = re.sub(r"</?(?!(?:h\d|title|p)\b)[a-zA-Z][^>]*>", " ", t)   # <sec>, <italic>…: fuera
    partes, rotulo = [], ""
    for m in re.finditer(r"<(h\d|title)>(.*?)</\1>|<(p)\b[^>]*>(.*?)</\3>|([^<]+)", t, re.S):
        if m.group(2) is not None:
            rotulo = limpiar(m.group(2)).rstrip(":")
            if rotulo.lower() in ("abstract", "summary"):
                rotulo = ""
        elif m.group(4) is not None or m.group(5):
            texto = limpiar(m.group(4) if m.group(4) is not None else m.group(5))
            if texto and texto.lower() not in ("abstract", "summary"):
                partes.append((rotulo, texto, ""))
                rotulo = ""
    return partes


# --- fuentes -------------------------------------------------------------------------------------------------------
def pubmed(pmids):
    """{pmid: ([(rótulo, texto, categoría NLM)], {DOI del registro})} para los que tienen abstract en PubMed."""
    salida = {}
    for i in range(0, len(pmids), 200):
        lote = pmids[i:i + 200]
        pausa(0.4)
        datos, _ = tc.pedir(E + "efetch.fcgi?" + urllib.parse.urlencode(
            {"db": "pubmed", "id": ",".join(lote), "retmode": "xml", "tool": "vault-apuntes"}), timeout=120)
        if datos is None:
            print(f"  PubMed no respondió para {len(lote)} PMID (quedan para Europe PMC/Crossref)", file=sys.stderr)
            continue
        for art in ET.fromstring(datos).iter("PubmedArticle"):
            pmid = art.findtext(".//MedlineCitation/PMID", "")
            partes = [((ab.get("Label") or "").capitalize(), limpiar("".join(ab.itertext()), marcado=False),
                       ab.get("NlmCategory") or "") for ab in art.iter("AbstractText")]
            partes = [p for p in partes if p[1]]
            dois = {(x.text or "").strip().lower() for x in art.iter("ArticleId") if x.get("IdType") == "doi"}
            dois |= {(x.text or "").strip().lower() for x in art.iter("ELocationID") if x.get("EIdType") == "doi"}
            if partes:
                salida[pmid] = (partes, dois - {""})
    return salida


def europe_pmc(doi):
    pausa(0.2)
    j = tc.pedir_json(EPMC + urllib.parse.urlencode({"query": f'DOI:"{doi}"', "resultType": "core", "format": "json",
                                                     "pageSize": 1}))
    res = ((j or {}).get("resultList") or {}).get("result") or []
    return secciones_jats(res[0].get("abstractText", "")) if res else []


def crossref(doi):
    pausa(0.2)
    j = tc.pedir_json("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/"))
    return secciones_jats(((j or {}).get("message") or {}).get("abstract", ""))


# --- fichas --------------------------------------------------------------------------------------------------------
def leer(ruta):
    t = open(ruta, encoding="utf-8").read()
    cab = t.split("\n---", 1)[0]
    g = lambda k: (re.search(rf'^{k}:\s*"?([^"\n]*)"?\s*$', cab, re.M) or [None, ""])[1].strip()
    pdf = (re.search(r'^pdf:\s*"?\[\[([^|\]]+)', cab, re.M) or [None, ""])[1].strip()
    return t, dict(pmid=g("pmid"), doi=g("doi").lower(), carpeta=g("carpeta"), archivo=g("archivo"), titulo=g("titulo"), pdf=pdf)


# --- comprobación de identificadores -------------------------------------------------------------------------------
# Hay fichas con un PMID o un DOI de otro artículo (o un DOI que no existe). Antes de usar uno se compara el título de
# su registro con el título del nombre de la ficha y, si no se parecen, con las 2 primeras páginas del PDF.
_VACIAS = set("the and for with from into of in on to a an at by or vs versus del de la las los el en y para con por "
              "una un".split())


def _palabras(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", s or "") if unicodedata.category(c) != "Mn").lower()
    return [w for w in re.findall(r"[a-z0-9]+", s) if len(w) > 2 and w not in _VACIAS]


def titulos_de_ficha(d):
    """El título del nombre del archivo (lo que sigue al último «_») y la propiedad titulo."""
    out = []
    for t in (d.get("archivo") or "", d.get("titulo") or ""):
        t = re.sub(r"\s*\(\d+\)$", "", re.sub(r"\.pdf$", "", t, flags=re.I))
        t = t.split("_")[-1] if "_" in t else t
        if t and t not in out:
            out.append(t)
    return out


def _texto_pdf(d):
    ruta = os.path.join(VAULT, d.get("pdf") or "")
    if not d.get("pdf") or not os.path.isfile(ruta):
        return ""
    try:
        return subprocess.run(["pdftotext", "-l", "2", "-enc", "UTF-8", "-q", ruta, "-"], capture_output=True,
                              timeout=60).stdout.decode("utf-8", "ignore")
    except Exception:
        return ""


def corresponde(titulo_registro, d, cache_pdf):
    """True si el registro es el artículo de la ficha: ≥ 70 % de las palabras de un título de la ficha están en el del
    registro, o ≥ 75 % de las del registro (hasta 14) están en las 2 primeras páginas del PDF."""
    if not titulo_registro:
        return False
    b = set(_palabras(titulo_registro))
    for t in titulos_de_ficha(d):
        a = _palabras(t)
        if a and sum(w in b for w in a) / len(a) >= 0.7:
            return True
    if d["pdf"] not in cache_pdf:
        cache_pdf[d["pdf"]] = set(_palabras(_texto_pdf(d)))
    r = _palabras(titulo_registro)[:14]
    return bool(r) and sum(w in cache_pdf[d["pdf"]] for w in r) / len(r) >= 0.75


def clave_openalex():
    if os.environ.get("OPENALEX_API_KEY"):
        return os.environ["OPENALEX_API_KEY"].strip()
    ruta = os.path.expanduser("~/.secrets.env")
    if os.path.isfile(ruta):
        for l in open(ruta, encoding="utf-8"):
            m = re.match(r"\s*(?:export\s+)?OPENALEX_API_KEY\s*=\s*['\"]?([^'\"\s]+)", l)
            if m:
                return m.group(1)
    return ""


def titulos_registros(pmids, dois):
    """({pmid: título PubMed}, {doi: título}); el DOI, por OpenAlex de a 50 y, si no está, por Crossref."""
    tpm, tdoi = {}, {}
    pmids, dois = sorted(set(pmids) - {""}), sorted(set(dois) - {""})
    for i in range(0, len(pmids), 200):
        pausa(0.4)
        j = tc.pedir_json(E + "esummary.fcgi?" + urllib.parse.urlencode(
            {"db": "pubmed", "id": ",".join(pmids[i:i + 200]), "retmode": "json", "tool": "vault-apuntes"})) or {}
        for p in pmids[i:i + 200]:
            tpm[p] = ((j.get("result") or {}).get(p) or {}).get("title", "")
    clave = clave_openalex()
    for i in range(0, len(dois), 50):
        q = {"filter": "doi:" + "|".join(dois[i:i + 50]), "select": "doi,title", "per-page": 100}
        if clave:
            q["api_key"] = clave
        pausa(0.12)
        j = tc.pedir_json("https://api.openalex.org/works?" + urllib.parse.urlencode(q)) or {}
        for w in j.get("results") or []:
            tdoi[(w.get("doi") or "").lower().replace("https://doi.org/", "")] = w.get("title") or ""
    for d in dois:
        if not tdoi.get(d):
            pausa(0.2)
            j = tc.pedir_json("https://api.crossref.org/works/" + urllib.parse.quote(d, safe="/")) or {}
            tdoi[d] = " ".join(((j.get("message") or {}).get("title")) or [])
    return tpm, tdoi


def verificar_ids(items):
    """items: [(ruta, texto, d)]. Deja vacíos en d el PMID y el DOI que no corresponden al artículo de la ficha
    (d["descartados"] guarda cuáles). Lo usan abstracts_fichas.py y referencias_fichas.py."""
    tpm, tdoi = titulos_registros([d["pmid"] for _, _, d in items], [d["doi"] for _, _, d in items])
    cache_pdf = {}
    for _, _, d in items:
        d["descartados"] = []
        for k, tit in (("pmid", tpm), ("doi", tdoi)):
            if d[k] and not corresponde(tit.get(d[k], ""), d, cache_pdf):
                d["descartados"].append(f"{k.upper()} {d[k]}")
                d[k] = ""
    return items


def nota_descartados(d, que):
    """Línea en cursiva para la sección cuando todos los identificadores de la ficha son de otro artículo."""
    verbo = "corresponden" if len(d["descartados"]) > 1 else "corresponde"
    return (f"*Sin {que}: {' y '.join(d['descartados'])} de la ficha no {verbo} a este artículo "
            f"(comprobado el {date.today().isoformat()}; corregir el identificador en la ficha y repetir).*")


def seccion(partes, fuente, ident):
    if not partes:
        return (f"## Abstract\n*No disponible en PubMed, Europe PMC ni Crossref "
                f"(consultado el {date.today().isoformat()}).*")
    lineas = ["## Abstract", f"*{fuente}, {ident}*"]
    for rotulo, texto, _ in partes:
        lineas += ["", f"**{rotulo}:** {texto}" if rotulo else texto]
    return "\n".join(lineas)


def conclusion(partes):
    """Texto de las secciones de conclusión, sin los escapes de Markdown (la propiedad no los interpreta)."""
    varias = len(partes) > 1   # un abstract de una sola sección («Summary») no tiene conclusión aparte
    t = " ".join(texto for rotulo, texto, cat in partes
                 if cat == "CONCLUSIONS" or (cat in ("", "UNASSIGNED") and varias and ROTULO_CONCLUSION.match(rotulo)))
    return t.replace("\\$", "$").replace("\\#", "#")


def poner_propiedad(texto, valor):
    """Escribe (o quita, si valor es vacío) conclusion_abstract al final de las propiedades."""
    m = re.match(r"---\n(.*?\n)---\n", texto, re.S)
    if not m:
        return texto
    cab = re.sub(rf"^{PROP}:.*\n", "", m.group(1), flags=re.M)
    if valor:
        cab += f"{PROP}: {json.dumps(valor, ensure_ascii=False)}\n"
    return "---\n" + cab + "---\n" + texto[m.end():]


def escribir(ruta, texto, bloque, concl=None):
    """Reemplaza la sección del abstract (y la propiedad, si concl no es None); va antes de «## Referencias»."""
    refs = REFS.search(texto)
    sin = REFS.sub("\n", BLOQUE.sub("\n", texto)).rstrip("\n")
    nuevo = sin + "\n\n" + bloque + ("\n\n" + refs.group(0).strip("\n") if refs else "") + "\n"
    if concl is not None:
        nuevo = poner_propiedad(nuevo, concl)
    if nuevo != texto:
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(nuevo)
        return True
    return False


def elegir(carpeta, fichas, todas):
    rutas = []
    if fichas:
        for n in fichas:
            n = n if n.endswith(".md") else n + ".md"
            r = os.path.join(FICHAS, os.path.basename(n))
            if not os.path.isfile(r):
                sys.exit(f"No existe la ficha: {n}")
            rutas.append(r)
        return rutas
    for n in sorted(os.listdir(FICHAS)):
        if n.endswith(".md"):
            r = os.path.join(FICHAS, n)
            if todas:
                rutas.append(r)
            else:
                _, d = leer(r)
                if d["carpeta"] == carpeta or d["carpeta"].startswith(carpeta + "/"):
                    rutas.append(r)
    return rutas


def procesar(rutas, forzar=False, simular=False, max_n=None, verboso=True):
    """Agrega el abstract a las fichas. Devuelve el resumen (dict). Lo usa también agregar_articulo.py."""
    cuenta = dict(fichas=len(rutas), ya=0, sin_id=0, pubmed=0, europepmc=0, crossref=0, no_disponible=0, escritas=0,
                  bytes=0, con_conclusion=0, pmid_ajeno=[])
    pendientes = []
    for r in rutas:
        texto, d = leer(r)
        if not (d["pmid"] or d["doi"]):
            cuenta["sin_id"] += 1
        elif BLOQUE.search(texto) and not forzar:
            cuenta["ya"] += 1
        else:
            pendientes.append((r, texto, d))
    if max_n:
        pendientes = pendientes[:max_n]
    verificar_ids(pendientes)
    cuenta["id_descartado"] = [(os.path.basename(r), d["descartados"]) for r, _, d in pendientes if d["descartados"]]
    pm = pubmed([d["pmid"] for _, _, d in pendientes if d["pmid"]])
    muestra = None
    for i, (r, texto, d) in enumerate(pendientes, 1):
        ajeno = d["pmid"] in pm and d["doi"] and pm[d["pmid"]][1] and d["doi"] not in pm[d["pmid"]][1]
        if ajeno:   # el PMID de la ficha es de otro artículo: se ignora y se busca por DOI
            cuenta["pmid_ajeno"].append(os.path.basename(r))
        if d["pmid"] in pm and not ajeno:
            partes, fuente, ident = pm[d["pmid"]][0], "PubMed", f"PMID {d['pmid']}"
        else:
            partes, fuente, ident = [], "", ""
            if d["doi"]:
                partes, fuente = europe_pmc(d["doi"]), "Europe PMC"
                if not partes:
                    partes, fuente = crossref(d["doi"]), "Crossref"
                ident = f"DOI {d['doi']}"
        clave = {"PubMed": "pubmed", "Europe PMC": "europepmc", "Crossref": "crossref"}.get(fuente) if partes else "no_disponible"
        cuenta[clave] += 1
        bloque = seccion(partes, fuente, ident)
        if not partes and not (d["pmid"] or d["doi"]):
            bloque = "## Abstract\n" + nota_descartados(d, "abstract")
        concl = conclusion(partes)
        cuenta["con_conclusion"] += bool(concl)
        if muestra is None and partes:
            muestra = (os.path.basename(r), bloque + (f"\n\n{PROP}: {concl}" if concl else ""))
        if not simular and escribir(r, texto, bloque, concl):
            cuenta["escritas"] += 1
            cuenta["bytes"] += len(bloque.encode("utf-8"))
        if verboso and i % 50 == 0:
            print(f"  … {i} de {len(pendientes)}", file=sys.stderr, flush=True)
    return cuenta, muestra


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    carpeta, fichas, todas, forzar, simular, max_n = None, [], False, False, False, None
    while args:
        x = args.pop(0)
        if x in ("--carpeta", "--ficha", "--max"):
            if not args:
                sys.exit(f"{x} necesita un valor")
            v = args.pop(0)
            if x == "--carpeta":
                carpeta = v.strip().strip("/")
            elif x == "--ficha":
                fichas.append(v)
            else:
                max_n = int(v)
        elif x == "--todas":
            todas = True
        elif x == "--forzar":
            forzar = True
        elif x == "--simular":
            simular = True
        else:
            sys.exit(f"Opción desconocida: {x}")
    if not (carpeta or fichas or todas):
        sys.exit("Indicar --carpeta, --ficha o --todas.")
    rutas = elegir(carpeta, fichas, todas)
    if not rutas:
        sys.exit("No hay fichas para esa selección.")
    c, muestra = procesar(rutas, forzar, simular, max_n)
    print(f"Fichas: {c['fichas']} · ya tenían abstract: {c['ya']} · sin PMID ni DOI: {c['sin_id']}")
    print(f"Abstract de PubMed: {c['pubmed']} · Europe PMC: {c['europepmc']} · Crossref: {c['crossref']} · "
          f"no disponible: {c['no_disponible']} · con conclusión (propiedad): {c['con_conclusion']}")
    print("Simulación: no se escribió nada." if simular else
          f"Fichas escritas: {c['escritas']} ({c['bytes'] / 1024:.0f} KB agregados).")
    if c["id_descartado"]:
        print(f"⚠ Identificadores de otro artículo (el título del registro no es el de la ficha ni está en el PDF), "
              f"no usados: {len(c['id_descartado'])} fichas")
        for n, ids in c["id_descartado"]:
            print(f"  · {n}: {', '.join(ids)}")
    if muestra:
        print(f"\nEjemplo ({muestra[0]}):\n{muestra[1][:700]}{' …' if len(muestra[1]) > 700 else ''}")


if __name__ == "__main__":
    main()
