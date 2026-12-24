#!/usr/bin/env python3
"""Busca artículos en PubMed y marca, en cada resultado, si ya está en el vault (ficha de PDF) o en Zotero.

Uso (desde la raíz del vault; con red, fuera del sandbox):
  python3 -I "00 Sistema/Scripts/buscar_articulos.py" "remimazolam pediatric induction" [--max 20]
        [--desde 2020] [--hasta 2025] [--orden relevancia|fecha] [--tipo rct,meta,sistematica,revision,guia]
        [--gratis] [--solo-nuevos] [--abstracts]
  python3 -I "00 Sistema/Scripts/buscar_articulos.py" --abstract 3,5        (abstract de los resultados 3 y 5 de la
                                                                             última búsqueda)
  python3 -I "00 Sistema/Scripts/buscar_articulos.py" --pmid 40107902,28178413 [--abstracts]

La consulta usa la sintaxis de PubMed (campos [ti], [au], [ta], [pt], AND/OR/NOT) o lenguaje libre, que PubMed traduce.
Por resultado: número, primer autor, año, revista, tipo de publicación (RCT, metaanálisis, revisión…), PMID, DOI y
título; debajo, dónde está: «✓ en el vault» con el enlace a su ficha (por DOI o PMID), «en Zotero» (con o sin PDF) o
«✗ no está». Los números sirven para --abstract y para elegir qué agregar con agregar_articulo.py (PMID).
La última búsqueda queda en /tmp/buscar_articulos/ultima.json. No escribe en el vault.
"""
import json, os, re, sys, textwrap, time, urllib.parse
import xml.etree.ElementTree as ET

DIR_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if DIR_SCRIPTS not in sys.path:
    sys.path.insert(0, DIR_SCRIPTS)
import texto_completo as tc

E = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
VAULT = os.path.dirname(os.path.dirname(DIR_SCRIPTS))
FICHAS = os.path.join(VAULT, "Adjuntos", "Fichas de PDF")
ULTIMA = "/tmp/buscar_articulos/ultima.json"
TIPOS = {"rct": '"Randomized Controlled Trial"[pt]', "meta": '"Meta-Analysis"[pt]',
         "sistematica": '"Systematic Review"[pt]', "revision": '"Review"[pt]',
         "guia": '("Guideline"[pt] OR "Practice Guideline"[pt])'}
ETIQUETAS = [("Meta-Analysis", "metaanálisis"), ("Systematic Review", "rev. sistemática"),
             ("Randomized Controlled Trial", "RCT"), ("Practice Guideline", "guía"), ("Guideline", "guía"),
             ("Clinical Trial", "ensayo"), ("Observational Study", "observacional"), ("Review", "revisión"),
             ("Editorial", "editorial"), ("Letter", "carta"), ("Comment", "comentario"), ("Case Reports", "caso")]
_ultimo = [0.0]


def ncbi(cgi, **p):
    """GET a las E-utilities (máx. ~3 por segundo sin clave). Devuelve bytes o None."""
    espera = 0.4 - (time.time() - _ultimo[0])
    if espera > 0:
        time.sleep(espera)
    _ultimo[0] = time.time()
    p.update(tool="vault-apuntes")
    for intento in range(3):
        datos, tipo = tc.pedir(E + cgi + "?" + urllib.parse.urlencode(p), timeout=40)
        if datos is not None:
            return datos
        time.sleep(1.5 * (intento + 1))
    return None


# --- búsqueda ------------------------------------------------------------------------------------------------------
def buscar(consulta, n, desde, hasta, orden):
    p = dict(db="pubmed", term=consulta, retmode="json", retmax=n, sort="pub_date" if orden == "fecha" else "relevance")
    if desde or hasta:
        p.update(datetype="pdat", mindate=desde or "1800", maxdate=hasta or "3000")
    datos = ncbi("esearch.fcgi", **p)
    if datos is None:
        sys.exit("PubMed no respondió (red): reintentar.")
    r = json.loads(datos).get("esearchresult", {})
    return r.get("idlist", []), int(r.get("count", 0)), r.get("querytranslation", "")


def resumenes(pmids):
    if not pmids:
        return []
    datos = ncbi("esummary.fcgi", db="pubmed", id=",".join(pmids), retmode="json")
    if datos is None:
        sys.exit("PubMed no respondió (red): reintentar.")
    res = json.loads(datos).get("result", {})
    salida = []
    for pmid in pmids:
        d = res.get(pmid) or {}
        ids = {a.get("idtype"): a.get("value") for a in d.get("articleids", [])}
        autores = d.get("authors") or []
        anio = re.match(r"(\d{4})", d.get("pubdate") or d.get("epubdate") or "")
        tipos = d.get("pubtype") or []
        etiqueta = next((e for t, e in ETIQUETAS if t in tipos), "")
        salida.append(dict(pmid=pmid, titulo=(d.get("title") or "").rstrip("."), revista=d.get("source", ""),
                           anio=anio.group(1) if anio else "", doi=(ids.get("doi") or "").lower(),
                           pmcid=ids.get("pmc", ""), tipo=etiqueta,
                           autor=(autores[0].get("name", "") + (" et al." if len(autores) > 1 else "")) if autores else ""))
    return salida


def abstracts(pmids):
    """{pmid: texto} con las secciones del abstract estructurado (una llamada a efetch para todos)."""
    if not pmids:
        return {}
    datos = ncbi("efetch.fcgi", db="pubmed", id=",".join(pmids), retmode="xml")
    if datos is None:
        return {}
    textos = {}
    for art in ET.fromstring(datos).iter("PubmedArticle"):
        pmid = art.findtext(".//PMID", "")
        partes = []
        for ab in art.iter("AbstractText"):
            t = "".join(ab.itertext()).strip()
            partes.append(f"{ab.get('Label').capitalize()}: {t}" if ab.get("Label") else t)
        textos[pmid] = "\n".join(partes)
    return textos


# --- dónde está ----------------------------------------------------------------------------------------------------
def indice_fichas():
    """{('doi', x) | ('pmid', x): [nombre de ficha, …]} de todas las fichas de PDF."""
    idx = {}
    for nombre in os.listdir(FICHAS):
        if not nombre.endswith(".md"):
            continue
        with open(os.path.join(FICHAS, nombre), encoding="utf-8") as f:
            cab = f.read(4000).split("\n---", 1)[0]
        if m := re.search(r'^doi:\s*"?([^"\n]+)"?', cab, re.M):
            idx.setdefault(("doi", m.group(1).strip().lower()), []).append(nombre[:-3])
        if m := re.search(r'^pmid:\s*"?(\d+)"?', cab, re.M):
            idx.setdefault(("pmid", m.group(1)), []).append(nombre[:-3])
    return idx


def donde(a, idx, zot):
    fichas = sorted(set(idx.get(("pmid", a["pmid"]), []) + (idx.get(("doi", a["doi"]), []) if a["doi"] else [])))
    if fichas:
        extra = f" (y {len(fichas) - 1} copia{'s' if len(fichas) > 2 else ''} más)" if len(fichas) > 1 else ""
        return True, f"✓ en el vault → [[Adjuntos/Fichas de PDF/{fichas[0]}]]{extra}"
    if zot and not zot.error:
        items = zot.items_de({"pmid": a["pmid"], "doi": a["doi"]})
        if items:
            con_pdf = any(zot.pdfs.get(i) for i in items)
            return False, f"✗ no está en el vault · en Zotero {'con PDF' if con_pdf else 'sin PDF'}"
    return False, "✗ no está"


# --- salida --------------------------------------------------------------------------------------------------------
def mostrar(arts, idx, zot, textos, solo_nuevos, numeros=None):
    en_vault = 0
    for i, a in zip(numeros or range(1, len(arts) + 1), arts):
        esta, lugar = donde(a, idx, zot)
        en_vault += esta
        a["en_vault"] = esta
        if solo_nuevos and esta:
            continue
        cab = " · ".join(x for x in [a["autor"], a["anio"], a["revista"], a["tipo"], f"PMID {a['pmid']}",
                                      f"DOI {a['doi']}" if a["doi"] else "", "PMC" if a["pmcid"] else ""] if x)
        print(f"{i:2d}. {cab}")
        print(textwrap.fill(a["titulo"], 110, initial_indent="    ", subsequent_indent="    "))
        print(f"    {lugar}")
        if textos.get(a["pmid"]):
            for parrafo in textos[a["pmid"]].split("\n"):
                print(textwrap.fill(parrafo, 110, initial_indent="      │ ", subsequent_indent="      │ "))
        elif a["pmid"] in textos:
            print("      │ (sin abstract en PubMed)")
    return en_vault


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    consulta, n, desde, hasta, orden, tipos, pmids, elegidos = None, 20, None, None, "relevancia", [], [], None
    gratis = solo_nuevos = todos_abs = False
    while args:
        x = args.pop(0)
        if x in ("--max", "--desde", "--hasta", "--orden", "--tipo", "--pmid", "--abstract"):
            if not args:
                sys.exit(f"{x} necesita un valor")
            v = args.pop(0)
            if x == "--max":
                n = min(int(v), 100)
            elif x == "--desde":
                desde = v
            elif x == "--hasta":
                hasta = v
            elif x == "--orden":
                if v not in ("relevancia", "fecha"):
                    sys.exit("--orden: relevancia o fecha")
                orden = v
            elif x == "--tipo":
                tipos = [t.strip() for t in v.split(",") if t.strip()]
                if malos := [t for t in tipos if t not in TIPOS]:
                    sys.exit(f"--tipo desconocido: {', '.join(malos)} (usar {', '.join(TIPOS)})")
            elif x == "--pmid":
                pmids = re.findall(r"\d+", v)
            else:
                elegidos = [int(k) for k in re.findall(r"\d+", v)]
        elif x == "--gratis":
            gratis = True
        elif x == "--solo-nuevos":
            solo_nuevos = True
        elif x == "--abstracts":
            todos_abs = True
        elif x.startswith("--"):
            sys.exit(f"Opción desconocida: {x}")
        elif consulta is None:
            consulta = x
        else:
            sys.exit("Una consulta por vez (entre comillas).")

    total, traduccion, numeros = None, "", None
    if elegidos is not None and not consulta and not pmids:      # abstracts de la última búsqueda
        if not os.path.exists(ULTIMA):
            sys.exit("No hay una búsqueda anterior en esta sesión del equipo: buscar primero.")
        previos = json.load(open(ULTIMA, encoding="utf-8"))
        fuera = [k for k in elegidos if not 1 <= k <= len(previos)]
        if fuera:
            sys.exit(f"La última búsqueda tiene {len(previos)} resultados: {fuera} fuera de rango.")
        pmids = [previos[k - 1] for k in elegidos]
        numeros = elegidos
        todos_abs = True
    elif not pmids:
        if not consulta:
            sys.exit("Falta la consulta (o --pmid, o --abstract N con una búsqueda anterior).")
        q = consulta
        if tipos:
            q = f"({q}) AND ({' OR '.join(TIPOS[t] for t in tipos)})"
        if gratis:
            q = f'({q}) AND "free full text"[sb]'
        pmids, total, traduccion = buscar(q, n, desde, hasta, orden)
        os.makedirs(os.path.dirname(ULTIMA), exist_ok=True)
        json.dump(pmids, open(ULTIMA, "w", encoding="utf-8"))
    if not pmids:
        print(f"Sin resultados en PubMed.{' Traducción de la consulta: ' + traduccion if traduccion else ''}")
        return
    arts = resumenes(pmids)
    textos = abstracts(pmids) if todos_abs else {}
    idx, zot = indice_fichas(), tc.Zotero()
    if total is not None:
        print(f"PubMed: {total} resultado{'s' if total != 1 else ''}; se muestran {len(arts)} "
              f"(orden: {orden}).\nConsulta: {traduccion[:300]}\n")
    en_vault = mostrar(arts, idx, zot, textos, solo_nuevos, numeros)
    print(f"\nEn el vault: {en_vault} de {len(arts)} · no están: {len(arts) - en_vault}"
          + (f" (Zotero: {zot.error})" if zot.error else ""))
    if len(arts) > en_vault:
        print('Para agregar uno: agregar_articulo.py <PMID> --carpeta "<carpeta>" (skill agregar-articulo).')


if __name__ == "__main__":
    main()
