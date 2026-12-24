#!/usr/bin/env python3
"""Diagnostica y propone la corrección de PMID y DOI ajenos en las fichas de PDF (Adjuntos/Fichas de PDF/).

Uso (desde la raíz del vault; con red, fuera del sandbox). No escribe en las fichas: deja JSON y un resumen.
  python3 -I "00 Sistema/Scripts/ids_fichas.py" --diagnostico [--ficha "<nombre> Ficha" …] [--salida /tmp/ids/malas.json]
  python3 -I "00 Sistema/Scripts/ids_fichas.py" --resolver [--entrada /tmp/ids/malas.json] [--salida /tmp/ids/propuestas.json] [--max N]

--diagnostico: compara el título del registro de cada PMID y DOI (PubMed; OpenAlex o Crossref) con el de la ficha y las
  2 primeras páginas del PDF (la misma comprobación de abstracts_fichas.verificar_ids) y lista las fichas con un
  identificador ajeno. Avisa también de los artículos **retractados** (tipo «Retracted Publication» en PubMed; en las
  fichas sin PMID, un aviso de retractación en Crossref).
--resolver: para cada ficha mala busca candidatos por el título (PubMed, Crossref) y por el DOI impreso en las 2
  primeras páginas del PDF, descarta los que no coinciden en título y año y propone el identificador. Cada propuesta
  lleva `confianza` («alta», «media» o «revisar») y `notas`; nada se aplica solo.

Cuidados que aplica (casos de la corrección del 2026-11-12):
  · el título de la ficha puede ser un nombre de archivo truncado: se prueba el más largo de los que da
    titulos_de_ficha y, con `sim` baja, la propuesta queda en «revisar»;
  · el PDF puede ser una traducción (Paquin): el título del registro no se parece al del PDF; un DOI del PDF sin
    título parecido no se acepta, queda como nota;
  · el DOI impreso puede ser de una referencia (Neyra, SACH): un DOI del PDF solo vale si el título de su registro
    coincide con el de la ficha, no por estar impreso.
"""
import argparse, json, os, re, sys, time, unicodedata, urllib.parse

DIR_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if DIR_SCRIPTS not in sys.path:
    sys.path.insert(0, DIR_SCRIPTS)
import abstracts_fichas as af
import nombre_pdf as npdf
import texto_completo as tc

E = af.E
CROSSREF = "https://api.crossref.org/works"
MAIL = "apuntes@example.com"


def _campos(ruta):
    t = open(ruta, encoding="utf-8").read()
    cab = t.split("\n---", 1)[0]
    g = lambda k: (re.search(rf'^{k}:\s*"?([^"\n]*)"?\s*$', cab, re.M) or [None, ""])[1].strip()
    return dict(anio=g("año"), autor=g("primer_autor"))


def _fichas(nombres):
    if nombres:
        return [os.path.join(af.FICHAS, n if n.endswith(".md") else n + ".md") for n in nombres]
    return [os.path.join(af.FICHAS, n) for n in sorted(os.listdir(af.FICHAS)) if n.endswith(".md")]


# --- retractaciones ------------------------------------------------------------------------------------------------
def retractados(items):
    """{ficha: motivo} para los artículos retractados. PubMed por PMID; Crossref (updated-by) para los sin PMID."""
    out = {}
    pm = {d["pmid"]: r for r, _, d in items if d["pmid"]}
    ids = sorted(pm)
    for i in range(0, len(ids), 200):
        af.pausa(0.4)
        j = tc.pedir_json(E + "esummary.fcgi?" + urllib.parse.urlencode(
            {"db": "pubmed", "id": ",".join(ids[i:i + 200]), "retmode": "json", "tool": "vault-apuntes"})) or {}
        for p in ids[i:i + 200]:
            r = (j.get("result") or {}).get(p) or {}
            if "Retracted Publication" in (r.get("pubtype") or []):
                out[os.path.basename(pm[p])] = f"PubMed {p}: Retracted Publication"
    for r, _, d in items:
        if d["pmid"] or not d["doi"]:
            continue
        af.pausa(0.2)
        m = (tc.pedir_json(f"{CROSSREF}/" + urllib.parse.quote(d["doi"], safe="/")) or {}).get("message") or {}
        for u in m.get("updated-by") or []:
            if "retract" in (u.get("type") or "").lower():
                out[os.path.basename(r)] = f"Crossref {d['doi']}: {u.get('type')} ({u.get('DOI', '')})"
    return out


# --- diagnóstico ---------------------------------------------------------------------------------------------------
def diagnostico(nombres, salida):
    items = []
    for r in _fichas(nombres):
        t, d = af.leer(r)
        d["orig_pmid"], d["orig_doi"] = d["pmid"], d["doi"]
        if d["pmid"] or d["doi"]:
            items.append((r, t, d))
    af.verificar_ids(items)      # deja vacío lo ajeno y lo anota en d["descartados"]
    malas = [dict(ficha=os.path.basename(r), pmid=d["orig_pmid"], doi=d["orig_doi"], desc=d["descartados"],
                  archivo=d["archivo"], titulo=d["titulo"], pdf=d["pdf"]) for r, _, d in items if d["descartados"]]
    retr = retractados([(r, t, dict(d, pmid=d["pmid"] or "", doi=d["doi"] or "")) for r, t, d in items])
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    json.dump(malas, open(salida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Fichas leídas: {len(_fichas(nombres))} · con PMID o DOI: {len(items)} · con identificador ajeno: {len(malas)}")
    for x in malas:
        print(f"  MALA  {x['ficha'][:70]}  → {'; '.join(x['desc'])}")
    for f, m in sorted(retr.items()):
        print(f"  RETRACTADO  {f[:70]}  → {m}")
    print(f"Lista para --resolver: {salida}")
    return malas


# --- resolución ----------------------------------------------------------------------------------------------------
def _titulos_buscables(c):
    ts = af.titulos_de_ficha(dict(archivo=c["archivo"], titulo=c["titulo"]))
    ts = [re.sub(r"^\d{4}[ _]+\S+[ _]+\S+[ _]+", "", t) if re.match(r"^\d{4}[ _]", t) else t for t in ts]
    return sorted(set(ts), key=len, reverse=True)


def _sim(a, b):
    A, B = set(af._palabras(a)), set(af._palabras(b))
    return len(A & B) / max(len(A), len(B)) if A and B else 0


def _pubmed(pmids):
    out = {}
    if not pmids:
        return out
    j = tc.pedir_json(E + "esummary.fcgi?" + urllib.parse.urlencode(
        {"db": "pubmed", "id": ",".join(pmids), "retmode": "json", "tool": "vault-apuntes"})) or {}
    for p in pmids:
        r = (j.get("result") or {}).get(p)
        if not r:
            continue
        doi = next((a["value"] for a in r.get("articleids", []) if a.get("idtype") == "doi"), "")
        m = re.match(r"(\d{4})", r.get("pubdate", "") or r.get("epubdate", ""))
        out[p] = dict(pmid=p, doi=doi.lower(), titulo=r.get("title", ""), anio=m.group(1) if m else "",
                      fuente="PubMed")
    return out


def _crossref(it, fuente="Crossref"):
    y = ((it.get("issued") or {}).get("date-parts") or [[""]])[0][0]
    return dict(pmid="", doi=(it.get("DOI") or "").lower(), titulo=" ".join(it.get("title") or []),
                anio=str(y or ""), fuente=fuente)


def _candidatos(c, ficha, pdftxt):
    cands = []
    for t in _titulos_buscables(c)[:2]:
        for term in (f'"{t}"[Title]', t):
            af.pausa(0.4)
            j = tc.pedir_json(E + "esearch.fcgi?" + urllib.parse.urlencode(
                {"db": "pubmed", "term": term, "retmode": "json", "retmax": 5, "tool": "vault-apuntes"})) or {}
            ids = (j.get("esearchresult") or {}).get("idlist", [])
            if ids:
                break
        af.pausa(0.4)
        cands += list(_pubmed(ids).values())
        af.pausa(0.2)
        j = tc.pedir_json(CROSSREF + "?" + urllib.parse.urlencode(
            {"query.bibliographic": f"{t} {c['autor']}".strip(), "rows": 5, "mailto": MAIL})) or {}
        cands += [_crossref(i) for i in (j.get("message") or {}).get("items", [])]
    for doi in npdf.dois_del_texto(pdftxt)[:3]:     # DOI impreso en las 2 primeras páginas
        af.pausa(0.2)
        m = (tc.pedir_json(f"{CROSSREF}/" + urllib.parse.quote(doi, safe="/")) or {}).get("message")
        if m:
            cands.append(_crossref(m, "DOI del PDF"))
    return cands


def _pm_de_doi(doi):
    af.pausa(0.4)
    j = tc.pedir_json(E + "esearch.fcgi?" + urllib.parse.urlencode(
        {"db": "pubmed", "term": f'"{doi}"[AID]', "retmode": "json", "retmax": 3, "tool": "vault-apuntes"})) or {}
    return (j.get("esearchresult") or {}).get("idlist", [])


def resolver_ficha(x):
    """x: un elemento de --diagnostico. Devuelve la propuesta (sin escribir nada)."""
    c = _campos(os.path.join(af.FICHAS, x["ficha"]))
    c.update(archivo=x["archivo"], titulo=x["titulo"])
    d = dict(pdf=x["pdf"], archivo=x["archivo"], titulo=x["titulo"])
    pdftxt = af._texto_pdf(d)
    cache, notas, buenos = {}, [], []
    tits = _titulos_buscables(c)
    for y in _candidatos(c, x["ficha"], pdftxt):
        s = max([_sim(t, y["titulo"]) for t in tits] + [0])
        ok_t = s >= 0.8 or (af.corresponde(y["titulo"], d, cache) and s >= 0.6)
        ok_y = not c["anio"] or (y["anio"] and abs(int(y["anio"]) - int(c["anio"])) <= 1)
        if ok_t and ok_y:
            buenos.append(dict(y, sim=round(s, 2)))
        elif y["fuente"] == "DOI del PDF":
            notas.append(f"DOI impreso en el PDF {y['doi']} no coincide en título ({y['titulo'][:60]!r}): referencia o traducción")
    ok_pm = x["pmid"] and not any("PMID" in z for z in x["desc"])
    ok_doi = x["doi"] and not any("DOI" in z for z in x["desc"])
    doi, pm = (x["doi"] if ok_doi else ""), (x["pmid"] if ok_pm else "")
    sim_ok = max([y["sim"] for y in buenos] + [0])
    if not doi:
        g = {}
        for y in buenos:
            if y["doi"]:
                e = g.setdefault(y["doi"], dict(sim=0, pdf=False, n=0))
                e["sim"] = max(e["sim"], y["sim"]); e["pdf"] |= y["fuente"] == "DOI del PDF"; e["n"] += 1
        rank = sorted(g.items(), key=lambda kv: (kv[1]["pdf"], kv[1]["sim"], kv[1]["n"]), reverse=True)
        if rank:
            top = rank[0]
            claro = len(rank) == 1 or (top[1]["pdf"] and not rank[1][1]["pdf"]) or top[1]["sim"] - rank[1][1]["sim"] >= 0.1
            if claro and (top[1]["pdf"] or top[1]["sim"] >= 0.8):
                doi = top[0]
            elif claro:
                notas.append(f"DOI dudoso {top[0]} (sim {top[1]['sim']})")
            else:
                notas.append("varios DOI candidatos: " + ", ".join(k for k, _ in rank))
    if not pm:
        for y in buenos:
            if y["pmid"] and (not doi or y["doi"] == doi):
                pm = y["pmid"]; break
        if not pm and doi:
            ids = _pm_de_doi(doi)
            if len(ids) == 1:
                pm = ids[0]
    if doi and pm:
        conf = "alta" if sim_ok >= 0.8 else "media"
    elif doi or pm:
        conf = "media" if sim_ok >= 0.8 else "revisar"
    else:
        conf = "revisar"
    if sim_ok < 0.8 and buenos:
        notas.append(f"título de la ficha poco completo o PDF traducido (sim máx {sim_ok}): comprobar a mano")
    if not (doi or pm):
        notas.append("sin candidato: el artículo puede no estar en PubMed ni en Crossref")
    return dict(ficha=x["ficha"], pdf=x["pdf"], viejo_pmid=x["pmid"], viejo_doi=x["doi"], pmid=pm, doi=doi,
                confianza=conf, notas=notas, titulo=x["titulo"])


def resolver(entrada, salida, max_n):
    malas = json.load(open(entrada, encoding="utf-8"))[:max_n or None]
    res = []
    for k, x in enumerate(malas, 1):
        p = resolver_ficha(x)
        res.append(p)
        print(f"{k}/{len(malas)} {p['confianza']:7} pmid={p['pmid'] or '-'} doi={p['doi'] or '-'}  {x['ficha'][:55]}", flush=True)
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    json.dump(res, open(salida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cuenta = {}
    for p in res:
        cuenta[p["confianza"]] = cuenta.get(p["confianza"], 0) + 1
    print("Propuestas:", cuenta, "→", salida, "(nada aplicado; revisar las «revisar» y las notas a mano)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--diagnostico", action="store_true")
    ap.add_argument("--resolver", action="store_true")
    ap.add_argument("--ficha", action="append", help="nombre de la ficha (con o sin .md); repetible")
    ap.add_argument("--entrada", default="/tmp/ids_fichas/malas.json")
    ap.add_argument("--salida")
    ap.add_argument("--max", type=int)
    a = ap.parse_args()
    if a.diagnostico == a.resolver:
        ap.error("indica --diagnostico o --resolver")
    if a.diagnostico:
        diagnostico(a.ficha, a.salida or "/tmp/ids_fichas/malas.json")
    else:
        resolver(a.entrada, a.salida or "/tmp/ids_fichas/propuestas.json", a.max)


if __name__ == "__main__":
    main()
