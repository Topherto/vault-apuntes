#!/usr/bin/env python3
"""Agrega a las fichas de PDF lo que PubMed y Europe PMC relacionan con el artículo: editoriales, comentarios de
revista, cartas al editor, fe de erratas y material suplementario. Es la fase 2 del panel lateral del plugin grafo-referencias
(las propiedades de las fichas y la caché que lee el plugin).

Uso (desde la raíz del vault; con red, fuera del sandbox):
  python3 -I "00 Sistema/Scripts/relaciones_fichas.py" --carpeta "Mi curso" [--simular]
  python3 -I "00 Sistema/Scripts/relaciones_fichas.py" --ficha "2018_Lancet_METS_… Ficha" [--ficha …]
  python3 -I "00 Sistema/Scripts/relaciones_fichas.py" --todas [--simular]
  opciones: --forzar (vuelve a consultar) · --max N

Fuentes:
  · PubMed (efetch XML): `CommentsCorrections` del artículo. `CommentIn` son los textos que lo comentan y
    `ErratumIn` las fe de erratas. De cada `CommentIn` con PMID se pide el tipo de publicación (esummary): `Editorial`
    es editorial, `Letter` es carta al editor y el resto, comentario de revista. Un `CommentIn` sin PMID (p. ej. «ACP
    Journal Club») no se puede tipificar y cuenta como comentario.
  · Europe PMC (búsqueda por PMID): PMCID y `hasSuppl`. Solo los artículos que están en PMC dicen si tienen
    suplementario; en los demás no se sabe (el de la editorial no está en ninguna base abierta) y no se escribe nada.

Propiedades de la ficha (solo las que tienen valor; `fichas_pdf.py` las conserva al regenerar la ficha):
  editorial (casilla, PubMed tipifica como Editorial un texto que lo comenta), comentarios (casilla, hay un comentario
  de revista que no es editorial ni carta), cartas (número), errata (casilla), suplementario (casilla), pmcid (texto)
  y fecha_pubmed (día de la consulta).

Caché (para el plugin): 00 Sistema/Datos/PubMed/relaciones.json, un artículo por línea y por PMID, con la lista de
cada relación (PMID, referencia, tipo). Una consulta de hace menos de VIGENCIA días no se repite, salvo con --forzar.
"""
import json, os, re, sys, urllib.parse, xml.etree.ElementTree as ET
from datetime import date, timedelta

DIR_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if DIR_SCRIPTS not in sys.path:
    sys.path.insert(0, DIR_SCRIPTS)
import texto_completo as tc
import abstracts_fichas as af

EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
CACHE = os.path.join(af.VAULT, "00 Sistema", "Datos", "PubMed", "relaciones.json")
VIGENCIA = 90
PROPS = ("editorial", "comentarios", "cartas", "errata", "suplementario", "pmcid", "fecha_pubmed")


def leer_cache():
    try:
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def escribir_cache(cache):
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    lineas = [json.dumps(k) + ": " + json.dumps(cache[k], ensure_ascii=False, sort_keys=True) for k in sorted(cache)]
    with open(CACHE + ".tmp", "w", encoding="utf-8") as f:
        f.write("{\n" + ",\n".join(lineas) + "\n}\n")
    os.replace(CACHE + ".tmp", CACHE)


def url_ncbi(endpoint, **q):
    q.update(tool="vault-apuntes")
    return af.E + endpoint + "?" + urllib.parse.urlencode(q)


def pmid_por_doi(doi):
    """PMID de un artículo sin PMID en la ficha (esearch por DOI, solo si hay un único resultado); None sin respuesta."""
    af.pausa(0.4)
    j = tc.pedir_json(url_ncbi("esearch.fcgi", db="pubmed", term=doi + "[doi]", retmode="json"))
    if j is None:
        return None
    ids = (j.get("esearchresult") or {}).get("idlist") or []
    return ids[0] if len(ids) == 1 else ""


def comentarios_y_erratas(pmid):
    """(comentarios, erratas) del PMID, o None sin respuesta. Cada elemento: {pmid, ref, tipo}."""
    af.pausa(0.4)
    datos, tipo = tc.pedir(url_ncbi("efetch.fcgi", db="pubmed", id=pmid, retmode="xml"))
    if datos is None:
        return None
    try:
        raiz = ET.fromstring(datos)
    except ET.ParseError:
        return None
    coments, erratas = [], []
    for c in raiz.iter("CommentsCorrections"):
        ref = {"pmid": (c.findtext("PMID") or "").strip(), "ref": af.limpiar(c.findtext("RefSource") or "", False)}
        if c.get("RefType") == "CommentIn":
            coments.append(ref)
        elif c.get("RefType") == "ErratumIn":
            erratas.append(ref)
    pmids = [x["pmid"] for x in coments if x["pmid"]]
    tipos = {}
    for i in range(0, len(pmids), 100):
        af.pausa(0.4)
        s = tc.pedir_json(url_ncbi("esummary.fcgi", db="pubmed", id=",".join(pmids[i:i + 100]), retmode="json"))
        if s is None:
            return None
        for k, v in (s.get("result") or {}).items():
            if isinstance(v, dict):
                tipos[k] = v.get("pubtype") or []
    for x in coments:
        t = tipos.get(x["pmid"], [])
        x["tipo"] = "editorial" if "Editorial" in t else "carta" if "Letter" in t else "comentario"
    for x in erratas:
        x["tipo"] = "errata"
    return coments, erratas


def europe_pmc(pmid):
    """{pmcid, suplementario} de Europe PMC: suplementario es True/False solo si el artículo está en PMC, si no
    None (no se sabe). None sin respuesta."""
    j = tc.pedir_json(EPMC + urllib.parse.urlencode(
        {"query": f"EXT_ID:{pmid} AND SRC:MED", "resultType": "core", "format": "json"}))
    if j is None:
        return None
    r = ((j.get("resultList") or {}).get("result") or [{}])[0]
    en_pmc = r.get("inPMC") == "Y"
    return {"pmcid": r.get("pmcid") or "", "suplementario": (r.get("hasSuppl") == "Y") if en_pmc else None}


def consultar(pmid):
    """Registro de la caché del PMID, o None si alguna fuente no respondió."""
    c = comentarios_y_erratas(pmid)
    e = europe_pmc(pmid)
    if c is None or e is None:
        return None
    reg = {"fecha": date.today().isoformat(), "pmcid": e["pmcid"], "comentarios": c[0], "erratas": c[1]}
    if e["suplementario"] is not None:
        reg["suplementario"] = e["suplementario"]
    return reg


def vigente(reg):
    try:
        return date.today() - date.fromisoformat(reg["fecha"]) < timedelta(days=VIGENCIA)
    except (KeyError, ValueError):
        return False


def propiedades(reg):
    com = reg.get("comentarios", [])
    n = lambda t: sum(1 for x in com if x["tipo"] == t)
    return {"editorial": True if n("editorial") else None, "comentarios": True if n("comentario") else None,
            "cartas": n("carta") or None,
            "errata": True if reg.get("erratas") else None, "suplementario": True if reg.get("suplementario") else None,
            "pmcid": reg.get("pmcid") or None, "fecha_pubmed": reg["fecha"]}


def poner_propiedades(texto, valores):
    """Quita las PROPS de la cabecera y escribe las que tienen valor, al final de las propiedades."""
    m = re.match(r"---\n(.*?\n)---\n", texto, re.S)
    if not m:
        return texto
    cab = re.sub(rf"^(?:{'|'.join(PROPS)}):.*\n", "", m.group(1), flags=re.M)
    for k in PROPS:
        v = valores.get(k)
        if v is None or v == "":
            continue
        if isinstance(v, bool):
            v = "true"
        elif isinstance(v, str) and k != "fecha_pubmed":
            v = json.dumps(v, ensure_ascii=False)
        cab += f"{k}: {v}\n"
    return "---\n" + cab + "---\n" + texto[m.end():]


def procesar(rutas, forzar=False, simular=False, max_n=None):
    cuenta = dict(fichas=len(rutas), sin_id=0, ya=0, consultadas=0, sin_pmid=0, sin_red=0, editorial=0, comentarios=0, cartas=0,
                  errata=0, suplementario=0, escritas=0, id_descartado=[])
    cache = leer_cache()
    items = []
    for r in rutas:
        texto, d = af.leer(r)
        if not (d["pmid"] or d["doi"]):
            cuenta["sin_id"] += 1
        else:
            items.append((r, texto, d))
    af.verificar_ids(items)   # PMID o DOI de otro artículo: no se usan
    cuenta["id_descartado"] = [(os.path.basename(r), d["descartados"]) for r, _, d in items if d["descartados"]]
    hechas = 0
    try:
        for r, texto, d in items:
            pmid = d["pmid"]
            if not pmid and d["doi"]:
                pmid = pmid_por_doi(d["doi"])
                if pmid is None:
                    cuenta["sin_red"] += 1
                    continue
            if not pmid:
                cuenta["sin_pmid"] += 1
                continue
            reg = cache.get(pmid)
            if forzar or not reg or not vigente(reg):
                if max_n and hechas >= max_n:
                    continue
                reg = consultar(pmid)
                if reg is None:
                    cuenta["sin_red"] += 1
                    continue
                cache[pmid] = reg
                hechas += 1
                cuenta["consultadas"] += 1
                if hechas % 25 == 0 and not simular:
                    escribir_cache(cache)
            else:
                cuenta["ya"] += 1
            v = propiedades(reg)
            cuenta["editorial"] += bool(v["editorial"])
            cuenta["comentarios"] += bool(v["comentarios"])
            cuenta["cartas"] += bool(v["cartas"])
            cuenta["errata"] += bool(v["errata"])
            cuenta["suplementario"] += bool(v["suplementario"])
            nuevo = poner_propiedades(texto, v)
            if not simular and nuevo != texto:
                with open(r, "w", encoding="utf-8") as f:
                    f.write(nuevo)
                cuenta["escritas"] += 1
    finally:
        if not simular:
            escribir_cache(cache)
    return cuenta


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
    rutas = af.elegir(carpeta, fichas, todas)
    if not rutas:
        sys.exit("No hay fichas para esa selección.")
    c = procesar(rutas, forzar, simular, max_n)
    print(f"Fichas: {c['fichas']} · sin PMID ni DOI: {c['sin_id']} · sin PMID en PubMed: {c['sin_pmid']} · "
          f"sin respuesta: {c['sin_red']}")
    print(f"Consultadas: {c['consultadas']} · de la caché: {c['ya']}")
    print(f"Con editorial: {c['editorial']} · con comentario de revista: {c['comentarios']} · con cartas: {c['cartas']} · con fe de erratas: "
          f"{c['errata']} · con suplementario (PMC): {c['suplementario']}")
    print("Simulación: no se escribió nada." if simular else f"Fichas escritas: {c['escritas']}.")
    if c["id_descartado"]:
        print(f"⚠ Identificadores de otro artículo, no usados: {len(c['id_descartado'])} fichas")
        for n, ids in c["id_descartado"]:
            print(f"  · {n}: {', '.join(ids)}")


if __name__ == "__main__":
    main()
