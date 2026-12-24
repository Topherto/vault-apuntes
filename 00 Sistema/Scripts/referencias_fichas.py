#!/usr/bin/env python3
"""Agrega a las fichas de PDF la lista de referencias del artículo y cuántas veces lo citan, desde OpenAlex, en una
sección «## Referencias» al final del cuerpo. Cada referencia que ya tiene ficha en el vault queda como enlace a esa ficha: así
el panel de backlinks de una ficha muestra qué artículos del vault la citan («citado por» dentro del vault).

Uso (desde la raíz del vault; con red, fuera del sandbox):
  python3 -I "00 Sistema/Scripts/referencias_fichas.py" --carpeta "Mi curso" [--simular]
  python3 -I "00 Sistema/Scripts/referencias_fichas.py" --ficha "2018_Lancet_METS_… Ficha" [--ficha …]
  python3 -I "00 Sistema/Scripts/referencias_fichas.py" --todas [--simular]
  opciones: --forzar (vuelve a consultar y reemplaza la sección) · --max N · --solo-vault (lista solo las
            referencias con ficha; las demás quedan solo como número)

Fuente: OpenAlex. El artículo se busca por DOI (o PMID si no tiene DOI o OpenAlex no lo encuentra por DOI) y se
comprueba que el registro devuelto tenga ese DOI o PMID. Sus referencias se resuelven de a 100 por consulta.
OpenAlex no guarda el orden de la bibliografía: la lista va ordenada por año y autor, no por número de cita. Su lista
puede tener una referencia de más o de menos que el PDF (p. ej. dos versiones de la misma guía).

Costo: sin clave, OpenAlex da un presupuesto diario compartido por la IP de 0,10 USD (≈1000 consultas en lote; la
consulta de un artículo por DOI no cuesta). Con clave gratuita (OPENALEX_API_KEY en el entorno o en ~/.secrets.env),
1 USD diario propio. Si el presupuesto se agota, el script se detiene y lo dice; las fichas ya escritas quedan.

La sección va después de «## Abstract» y fichas_pdf.py la conserva al regenerar la ficha. Además escribe en las
propiedades de la ficha las métricas de OpenAlex (PROPS: citas, FWCI, percentil, tema, tipo, acceso abierto,
retractado), que fichas_pdf.py también conserva.

Caché (para el plugin grafo-referencias): cada artículo consultado, el de la ficha y sus referencias, queda en
00 Sistema/Datos/OpenAlex/obras.json (persistente; no se versiona: si falta, se regenera), con autor, año, título, revista,
métricas y, en los artículos de las fichas, su lista de referencias (las aristas del grafo). Una referencia ya
consultada hace menos de VIGENCIA días no se vuelve a pedir, salvo con --forzar.

Retractados: con la caché rehace 00 Sistema/Registros/Retractados.md (artículos retractados que tienen ficha o que
cita una ficha, y los apuntes que enlazan esos PDF), para corregirlos en una sesión aparte. `is_retracted` de OpenAlex
tiene falsos positivos (revisiones Cochrane retiradas al actualizarse, avisos de retractación, avisos ajenos): cada
retractado se contrasta una vez con Crossref (updated-by) y PubMed (Retracted Publication) y el veredicto queda en la
caché («retraccion»). Los descartados van a una tabla aparte y no llevan `retractado` en la ficha.
  python3 -I "00 Sistema/Scripts/referencias_fichas.py" --retractados   # solo contrasta y rehace el registro
"""
import html, json, os, re, sys, urllib.parse
from datetime import date, timedelta

DIR_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if DIR_SCRIPTS not in sys.path:
    sys.path.insert(0, DIR_SCRIPTS)
import texto_completo as tc
import abstracts_fichas as af
import relaciones_fichas as rel

OA = "https://api.openalex.org/"
CROSSREF = "https://api.crossref.org/works/"
REFS = af.REFS
METRICAS = "primary_location,cited_by_count,fwci,citation_normalized_percentile,primary_topic,type,open_access,is_retracted"
CAMPOS_ART = "id,doi,ids,title,publication_year,authorships,referenced_works_count,referenced_works," + METRICAS
CAMPOS_REF = "id,doi,ids,title,publication_year,authorships," + METRICAS
CACHE = os.path.join(af.VAULT, "00 Sistema", "Datos", "OpenAlex", "obras.json")
RETRACTADOS = os.path.join(af.VAULT, "00 Sistema", "Registros", "Retractados.md")
VIGENCIA = 90
# Propiedades de la ficha que escribe este script (fichas_pdf.py las conserva: misma lista en CAMPOS_OPENALEX)
PROPS = ("openalex", "citas_globales", "fwci", "percentil_citas", "tema_openalex", "tipo_openalex", "acceso_abierto",
         "retractado", "refs_openalex", "fecha_openalex")
GRUPO = re.compile(r"\b(?:the|members?|group|committee|force|collaborat\w*|investigators?|consortium|society|authors?|writing|panel|association|working|study|trial|network|council|board)\b", re.I)


class SinPresupuesto(Exception):
    pass


def clave_api():
    if os.environ.get("OPENALEX_API_KEY"):
        return os.environ["OPENALEX_API_KEY"].strip()
    ruta = os.path.expanduser("~/.secrets.env")
    if os.path.isfile(ruta):
        for l in open(ruta, encoding="utf-8"):
            m = re.match(r"\s*(?:export\s+)?OPENALEX_API_KEY\s*=\s*['\"]?([^'\"\s]+)", l)
            if m:
                return m.group(1)
    return ""


_fallos = [0]


def openalex(ruta, params):
    """JSON de OpenAlex; {} si no existe; SinPresupuesto tras tres fallos seguidos (429 o sin red)."""
    clave = clave_api()
    if clave:
        params = dict(params, api_key=clave)
    af.pausa(0.12)
    j = tc.pedir_json(OA + ruta + "?" + urllib.parse.urlencode(params, safe=":|/"))
    if j is None:
        _fallos[0] += 1
        if _fallos[0] >= 3:
            raise SinPresupuesto("OpenAlex no responde (presupuesto diario agotado o sin red)")
        return {}
    _fallos[0] = 0
    return j


def wid(url):
    return (url or "").rsplit("/", 1)[-1]


def pmid_de(w):
    return wid((w.get("ids") or {}).get("pmid") or "")


def doi_de(w):
    return (w.get("doi") or "").replace("https://doi.org/", "").lower()


def mismo_pmid(w, d):
    """OpenAlex trae el artículo con otro DOI (p. ej. el antiguo de LWW, o dos DOI registrados en Crossref): es el mismo si
    su PMID es el que PubMed da para el DOI de la ficha (si PubMed no lo resuelve, el PMID de la ficha, ya comprobado)."""
    pmid_oa = pmid_de(w)
    if not pmid_oa:
        return False
    pm = rel.pmid_por_doi(d["doi"]) if d["doi"] else ""
    return pmid_oa == (pm or d["pmid"])


def articulo(d):
    """Registro de OpenAlex del artículo de la ficha, comprobado contra su DOI o PMID (None si no está). Si su DOI
    difiere del de la ficha solo se acepta cuando es el mismo artículo (`mismo_pmid`)."""
    intentos = []
    if d["doi"]:
        intentos.append("doi:" + urllib.parse.quote(d["doi"], safe="/:()"))
    if d["pmid"]:
        intentos.append("pmid:" + d["pmid"])
    for ident in intentos:
        w = openalex("works/" + ident, {"select": CAMPOS_ART})
        if not w.get("id"):
            continue
        if d["doi"] and doi_de(w) and doi_de(w) != d["doi"]:
            if mismo_pmid(w, d):
                return w
            continue   # otro artículo: hay fichas con un PMID que no corresponde a su DOI
        if (d["doi"] and doi_de(w) == d["doi"]) or (d["pmid"] and pmid_de(w) == d["pmid"]):
            return w
    return None


def vigente(n, forzar):
    """Consultado hace menos de VIGENCIA días (con --forzar, solo si fue hoy: no se repite dentro de la corrida)."""
    limite = date.today() - timedelta(days=0 if forzar else VIGENCIA)
    return bool(n) and n.get("fecha", "") >= limite.isoformat()


def resolver(ids, cache, forzar=False):
    """Completa cache[W] con los datos de cada referencia, de a 100 por consulta (salvo las vigentes)."""
    hoy = date.today().isoformat()
    faltan = [i for i in dict.fromkeys(ids) if not vigente(cache.get(i), forzar)]
    for k in range(0, len(faltan), 100):
        lote = faltan[k:k + 100]
        j = openalex("works", {"filter": "openalex:" + "|".join(lote), "select": CAMPOS_REF, "per-page": 100})
        for w in j.get("results") or []:
            guardar(cache, w)
        for i in lote:
            if cache.get(i, {}).get("fecha") != hoy:   # OpenAlex no lo devolvió (registro fusionado o borrado)
                cache[i] = {"ausente": True, "fecha": hoy}


# --- caché -------------------------------------------------------------------------------------------------------------
def nodo(w):
    """Registro compacto de un artículo de OpenAlex: lo que necesitan la sección, las propiedades y el grafo."""
    src = (w.get("primary_location") or {}).get("source") or {}
    tema = w.get("primary_topic") or {}
    pct = (w.get("citation_normalized_percentile") or {}).get("value")
    oa = w.get("open_access") or {}
    n = {"autor": apellido(w), "año": w.get("publication_year"), "titulo": limpiar(w.get("title")),
         "revista": src.get("display_name"), "doi": doi_de(w), "pmid": pmid_de(w), "citas": w.get("cited_by_count"),
         "fwci": w.get("fwci"), "percentil": round(pct * 100, 1) if pct is not None else None,
         "tema": tema.get("display_name"), "area": (tema.get("subfield") or {}).get("display_name"),
         "tipo": w.get("type"), "oa": oa.get("oa_status"), "oa_url": oa.get("oa_url"),
         "retractado": bool(w.get("is_retracted")), "fecha": date.today().isoformat()}
    if "referenced_works" in w:
        n["refs"] = [wid(x) for x in w.get("referenced_works") or []]
        n["n_refs"] = w.get("referenced_works_count")
    return {k: v for k, v in n.items() if v not in (None, "", False)}


def guardar(cache, w):
    """Agrega o actualiza el artículo en la caché, sin perder su lista de referencias ni la fecha de retractación."""
    i, n = wid(w["id"]), nodo(w)
    previo = {k: v for k, v in (cache.get(i) or {}).items() if k != "ausente"}
    if n.get("retractado"):
        n["retractado_desde"] = previo.get("retractado_desde") or n["fecha"]
    else:
        for k in ("retractado_desde", "retractado", "retraccion"):
            previo.pop(k, None)
    cache[i] = {**previo, **n}
    return i


# --- retractaciones ----------------------------------------------------------------------------------------------------
def es_retractado(n):
    """Retractado según OpenAlex y no descartado al contrastarlo (sin contrastar cuenta como retractado)."""
    return bool(n.get("retractado")) and (n.get("retraccion") or {}).get("veredicto") != "no"


def _plano(t):
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


def tipos_pubmed(n):
    """Tipos de publicación en PubMed (por PMID, DOI o título exacto); [] si no está; None si no hubo respuesta."""
    pmid = n.get("pmid")
    if not pmid:
        for termino in ([n["doi"] + "[doi]"] if n.get("doi") else []) + ([n["titulo"] + "[Title]"] if n.get("titulo") else []):
            af.pausa(0.4)
            j = tc.pedir_json(af.E + "esearch.fcgi?" + urllib.parse.urlencode(
                {"db": "pubmed", "term": termino, "retmode": "json", "tool": "vault-apuntes"}))
            if j is None:
                return None
            ids = (j.get("esearchresult") or {}).get("idlist") or []
            if not ids:
                continue
            af.pausa(0.4)
            s = tc.pedir_json(af.E + "esummary.fcgi?" + urllib.parse.urlencode(
                {"db": "pubmed", "id": ",".join(ids[:5]), "retmode": "json", "tool": "vault-apuntes"}))
            if s is None:
                return None
            r = s.get("result") or {}
            # por título, solo el registro con el mismo título y que no sea el aviso
            iguales = [i for i in ids[:5] if _plano((r.get(i) or {}).get("title")) == _plano(n.get("titulo"))
                       and "Retraction Notice" not in ((r.get(i) or {}).get("pubtype") or [])]
            elegido = ids[0] if len(ids) == 1 and termino.endswith("[doi]") else (iguales[0] if iguales else None)
            if elegido:
                return (r.get(elegido) or {}).get("pubtype") or []
        return []
    af.pausa(0.4)
    s = tc.pedir_json(af.E + "esummary.fcgi?" + urllib.parse.urlencode(
        {"db": "pubmed", "id": pmid, "retmode": "json", "tool": "vault-apuntes"}))
    return None if s is None else ((s.get("result") or {}).get(pmid) or {}).get("pubtype") or []


def contrastar(n):
    """Veredicto sobre un artículo que OpenAlex marca retractado: {veredicto: sí|no, motivo, fecha}; None sin red."""
    doi, hoy = n.get("doi") or "", date.today().isoformat()
    msg = {}
    if doi:
        af.pausa(0.2)
        j = tc.pedir_json(CROSSREF + urllib.parse.quote(doi, safe="/"))
        if j is None:
            return None
        msg = j.get("message") or {}
    tipos = lambda lista: {(u.get("type") or "").lower() for u in lista or []}
    if doi.startswith("10.1002/14651858."):
        if tipos(msg.get("updated-by")) & {"withdrawal", "retraction"}:
            motivo = "versión retirada de una revisión Cochrane, reemplazada por una actualización"
        else:
            motivo = "versión de una revisión Cochrane que reemplaza a una anterior retirada"
        return dict(veredicto="no", motivo=motivo, fecha=hoy)
    pubmed = tipos_pubmed(n)
    if pubmed is None:
        return None
    fuentes, ajenos = [], []
    if "Retracted Publication" in pubmed:
        fuentes.append("PubMed")
    for u in msg.get("updated-by") or []:
        if "retract" not in (u.get("type") or "").lower():
            continue
        titulo = ""
        if u.get("DOI"):
            af.pausa(0.2)
            a = (tc.pedir_json(CROSSREF + urllib.parse.quote(u["DOI"], safe="/")) or {}).get("message") or {}
            titulo = " ".join(a.get("title") or [])
        # válido si el aviso lleva el título del artículo o es un aviso genérico; no, si es otro artículo retractado
        if (not titulo or _plano(n.get("titulo"))[:40] in _plano(titulo)
                or (re.search(r"retract", titulo, re.I) and not titulo.upper().startswith("RETRACTED"))):
            fuentes.append("Crossref")
        else:
            ajenos.append(titulo)
    if fuentes:
        return dict(veredicto="sí", motivo="aviso de retractación en " + " y ".join(sorted(set(fuentes))), fecha=hoy)
    if "Retraction Notice" in pubmed or "Retraction of Publication" in pubmed or "retraction" in tipos(msg.get("update-to")):
        return dict(veredicto="no", motivo="es el aviso de retractación, no un artículo retractado", fecha=hoy)
    if ajenos:
        return dict(veredicto="no", motivo=f"Crossref enlaza el aviso de otro artículo («{limpiar(ajenos[0])[:90]}»)",
                    fecha=hoy)
    return dict(veredicto="no", motivo="sin aviso de retractación en Crossref ni en PubMed", fecha=hoy)


def contrastar_pendientes(cache, ids=None):
    """Contrasta los retractados de la caché (o de ids) que aún no tienen veredicto. Devuelve cuántos contrastó."""
    hechos = 0
    for i in (ids if ids is not None else list(cache)):
        n = cache.get(i) or {}
        if n.get("retractado") and not n.get("retraccion"):
            v = contrastar(n)
            if v:
                n["retraccion"] = v
                hechos += 1
    return hechos


def leer_cache():
    try:
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def escribir_cache(cache):
    """Un artículo por línea (diferencias legibles); se escribe a un temporal y se reemplaza."""
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    lineas = [json.dumps(k) + ": " + json.dumps(cache[k], ensure_ascii=False, sort_keys=True) for k in sorted(cache)]
    with open(CACHE + ".tmp", "w", encoding="utf-8") as f:
        f.write("{\n" + ",\n".join(lineas) + "\n}\n")
    os.replace(CACHE + ".tmp", CACHE)


# --- texto -------------------------------------------------------------------------------------------------------------
def limpiar(t):
    t = re.sub(r"</?(?:i|b|em|strong|sub|sup|scp|span|u)\b[^>]*>", "", t or "", flags=re.I)
    return re.sub(r"\s+", " ", html.unescape(t)).strip().rstrip(".")


def titulo(t):
    t = limpiar(t).replace("$", "\\$").replace("[", "\\[").replace("]", "\\]")
    return re.sub(r"(^|\s)#(?=\w)", r"\1\\#", t) or "(sin título)"


def apellido(w):
    """Apellido del primer autor; vacío si es un grupo o no hay autores."""
    a = ((w.get("authorships") or [{}])[0].get("author") or {}).get("display_name") or ""
    partes = a.split()
    if not partes or len(partes) > 4 or not partes[-1][:1].isupper() or GRUPO.search(a):
        return ""
    return partes[-1].rstrip(".,")


def indice_vault():
    """{doi: ficha} y {pmid: (ficha, doi)} de todas las fichas. Si hay copias, gana la de nombre normalizado
    (Año_Revista_…), y entre ellas la primera por nombre."""
    por_doi, por_pmid = {}, {}
    nombres = [n for n in os.listdir(af.FICHAS) if n.endswith(".md")]
    for n in sorted(nombres, key=lambda n: (not re.match(r"\d{4}_", n), n)):
        if n.endswith(".md"):
            _, d = af.leer(os.path.join(af.FICHAS, n))
            if d["doi"]:
                por_doi.setdefault(d["doi"], n[:-3])
            if d["pmid"]:
                por_pmid.setdefault(d["pmid"], (n[:-3], d["doi"]))
    return por_doi, por_pmid


def ficha_de(n, vault):
    """Ficha del vault del artículo n de la caché: por DOI, o por PMID si la ficha no tiene un DOI que lo contradiga
    (hay fichas con el PMID de otro artículo)."""
    por_doi, por_pmid = vault
    ficha = por_doi.get(n.get("doi", "")) if n.get("doi") else None
    if not ficha and n.get("pmid") in por_pmid:
        f, doi_f = por_pmid[n["pmid"]]
        if not (doi_f and n.get("doi")) or doi_f == n.get("doi"):
            ficha = f
    return ficha


def rotulo(n):
    return " ".join(x for x in (n.get("autor", ""), str(n.get("año") or "")) if x)


def callout(n, cache, vault, propia, solo_vault):
    hoy = date.today().isoformat()
    if n is None:
        return f"## Referencias\n*El artículo no está en OpenAlex (consultado el {hoy}).*"
    citas = f"citado por {n.get('citas', 0)} (OpenAlex, {hoy})"
    refs = [(i, cache.get(i)) for i in n.get("refs") or []]
    refs = [(i, r) for i, r in refs if r and not r.get("ausente")]
    if not refs:
        return f"## Referencias\n*OpenAlex no tiene la lista · {citas}.*"
    en_vault, fuera = [], []
    for i, r in refs:
        ficha = ficha_de(r, vault)
        if ficha == propia:
            continue
        clave = (-(r.get("año") or 0), r.get("autor", "").lower())
        (en_vault if ficha else fuera).append((clave, i, r, ficha))
    en_vault.sort(key=lambda x: x[0])
    fuera.sort(key=lambda x: x[0])
    lineas = ["## Referencias", f"*{len(refs)} en OpenAlex, {len(en_vault)} con ficha en el vault · {citas}.*"]
    if en_vault:
        lineas += ["", "**Con ficha en el vault**"]
        for _, _, r, ficha in en_vault:
            lineas.append(f"- [[{ficha}|{rotulo(r) or 'ficha'}]]: {titulo(r.get('titulo'))}")
    if fuera and not solo_vault:
        lineas += ["", "**Sin ficha**"]
        for _, i, r, _ in fuera:
            autor = rotulo(r)
            if r.get("pmid"):
                enlace = f"[PMID {r['pmid']}](https://pubmed.ncbi.nlm.nih.gov/{r['pmid']}/)"
            elif r.get("doi"):
                enlace = f"[DOI](https://doi.org/{r['doi']})"
            else:
                enlace = f"[OpenAlex](https://openalex.org/{i})"
            lineas.append(f"- {autor + '. ' if autor else ''}{titulo(r.get('titulo'))}. {enlace}")
    return "\n".join(lineas)


def propiedades(i, n):
    """Valores de PROPS para la ficha (los vacíos no se escriben; retractado solo si lo está)."""
    return {"openalex": i, "citas_globales": n.get("citas", 0), "fwci": n.get("fwci"),
            "percentil_citas": n.get("percentil"), "tema_openalex": n.get("tema"), "tipo_openalex": n.get("tipo"),
            "acceso_abierto": n.get("oa"), "retractado": True if es_retractado(n) else None,
            "refs_openalex": n.get("n_refs"), "fecha_openalex": n.get("fecha")}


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
            v = "true" if v else "false"
        elif isinstance(v, str) and k != "fecha_openalex":
            v = json.dumps(v, ensure_ascii=False)
        cab += f"{k}: {v}\n"
    return "---\n" + cab + "---\n" + texto[m.end():]


def escribir(ruta, texto, bloque, valores=None):
    """Reemplaza la sección «## Referencias» (va al final, después del abstract) y, con valores, las PROPS."""
    sin = REFS.sub("\n", texto).rstrip("\n")
    nuevo = sin + "\n\n" + bloque + "\n"
    if valores is not None:
        nuevo = poner_propiedades(nuevo, valores)
    if nuevo != texto:
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(nuevo)
        return True
    return False


def apuntes_que_enlazan(pdfs):
    """{pdf: [notas]} de las notas del vault (fuera de las fichas y de 00 Sistema) que mencionan el nombre del PDF."""
    res = {p: [] for p in pdfs}
    if not pdfs:
        return res
    for raiz, dirs, archivos in os.walk(af.VAULT):
        rel = os.path.relpath(raiz, af.VAULT)
        dirs[:] = [x for x in dirs if not x.startswith(".") and os.path.join(rel, x) not in
                   (os.path.join(".", "00 Sistema"), os.path.join("Adjuntos", "Fichas de PDF"))]
        for a in archivos:
            if a.endswith(".md"):
                try:
                    t = open(os.path.join(raiz, a), encoding="utf-8").read()
                except (OSError, UnicodeDecodeError):
                    continue
                for p in pdfs:
                    if p[:-4] in t:
                        res[p].append(a[:-3])
    return res


def celda(t):
    return (t or "").replace("|", "/").replace("\n", " ")


def registro_retractados(cache, vault):
    """Rehace Retractados.md con los artículos retractados de la caché que tienen ficha o que cita una ficha."""
    citantes = {}
    for n in cache.values():
        if n.get("refs"):
            f = ficha_de(n, vault)
            for i in n["refs"]:
                if f and (cache.get(i) or {}).get("retractado"):
                    citantes.setdefault(i, set()).add(f)
    filas = []
    for i, n in cache.items():
        propia = ficha_de(n, vault) if n.get("retractado") else None
        if propia or i in citantes:
            filas.append((n.get("retractado_desde", ""), i, n, propia, sorted(citantes.get(i, set()) - {propia})))
    pdfs = {}
    for _, _, _, propia, _ in filas:
        if propia:
            pdfs[propia] = af.leer(os.path.join(af.FICHAS, propia + ".md"))[1]["archivo"]
    enlazan = apuntes_que_enlazan([p for p in pdfs.values() if p])
    lineas = ["---", "tipo: registro", "---", "", "# Artículos retractados", "",
              "Lo rehace `referencias_fichas.py` cada vez que corre, con la caché de OpenAlex (`is_retracted`): los "
              "artículos retractados que tienen ficha en el vault o que cita alguna ficha. No se edita a mano. Un "
              "artículo retractado no se usa como fuente: los apuntes de la última columna se revisan en una sesión "
              "aparte. Cada marca de OpenAlex se contrasta con Crossref y PubMed: las que no se confirman van a la "
              "segunda tabla, con el motivo. `ids_fichas.py --diagnostico` avisa también de los retractados según "
              "PubMed y Crossref.", ""]

    def fila(desde, i, n, propia, cit, extra):
        ident = f"[DOI](https://doi.org/{n['doi']})" if n.get("doi") else f"[OpenAlex](https://openalex.org/{i})"
        art = f"{celda(rotulo(n))}. {celda(limpiar(n.get('titulo')))}. {ident}"
        ficha = f"[[{propia}\\|{celda(rotulo(n)) or 'ficha'}]]" if propia else "—"
        lo_citan = ", ".join(f"[[{c}\\|{celda(rotulo(cache_de(c, cache, vault)) or c)}]]" for c in cit) or "—"
        apuntes = ", ".join(f"[[{a}]]" for a in enlazan.get(pdfs.get(propia), [])) if propia else ""
        return f"| {desde} | {art} | {celda(extra)} | {ficha} | {lo_citan} | {apuntes or '—'} |"

    orden = sorted(filas, key=lambda x: (x[0], x[1]), reverse=True)
    si = [x for x in orden if es_retractado(x[2])]
    no = [x for x in orden if not es_retractado(x[2])]
    lineas += ["## Retractados", ""]
    if not si:
        lineas.append("*Sin artículos retractados en la caché.*")
    else:
        lineas += ["| Detectado | Artículo retractado | Confirmación | Ficha en el vault | Lo citan (fichas) | "
                   "Apuntes que enlazan su PDF |", "|---|---|---|---|---|---|"]
        lineas += [fila(*x, (x[2].get("retraccion") or {}).get("motivo", "sin contrastar")) for x in si]
    if no:
        lineas += ["", "## Marcados por OpenAlex que no son retractaciones", "",
                   "| Detectado | Artículo | Por qué no | Ficha en el vault | Lo citan (fichas) | Apuntes que enlazan su PDF |",
                   "|---|---|---|---|---|---|"]
        lineas += [fila(*x, x[2]["retraccion"]["motivo"]) for x in no]
    nuevo = "\n".join(lineas) + "\n"
    previo = open(RETRACTADOS, encoding="utf-8").read() if os.path.exists(RETRACTADOS) else ""
    if nuevo != previo:
        with open(RETRACTADOS, "w", encoding="utf-8") as f:
            f.write(nuevo)
    return len(si), len(no)


def cache_de(ficha, cache, vault):
    """Registro de la caché del artículo de una ficha ({} si no está)."""
    for n in cache.values():
        if n.get("refs") is not None and ficha_de(n, vault) == ficha:
            return n
    return {}


def procesar(rutas, forzar=False, simular=False, max_n=None, solo_vault=False, verboso=True):
    cuenta = dict(fichas=len(rutas), ya=0, sin_id=0, sin_openalex=0, sin_lista=0, con_lista=0, refs=0, en_vault=0,
                  escritas=0, bytes=0, detenido="", id_descartado=[], retractados=None)
    pendientes = []
    for r in rutas:
        texto, d = af.leer(r)
        if not (d["pmid"] or d["doi"]):
            cuenta["sin_id"] += 1
        elif REFS.search(texto) and re.search(r"^openalex:", texto.split("\n---", 1)[0], re.M) and not forzar:
            cuenta["ya"] += 1
        else:
            pendientes.append((r, texto, d))
    if max_n:
        pendientes = pendientes[:max_n]
    if not pendientes:
        return cuenta, None
    af.verificar_ids(pendientes)   # PMID o DOI de otro artículo: no se usan
    cuenta["id_descartado"] = [(os.path.basename(r), d["descartados"]) for r, _, d in pendientes if d["descartados"]]
    vault = indice_vault()
    cache, muestra = leer_cache(), None
    try:
        for i, (r, texto, d) in enumerate(pendientes, 1):
            w, valores = articulo(d), None
            if w:
                ident = guardar(cache, w)
                if not simular:
                    contrastar_pendientes(cache, [ident])
                resolver(cache[ident].get("refs") or [], cache, forzar)
                w, valores = cache[ident], propiedades(ident, cache[ident])
            # --solo-vault no recorta una ficha que ya tenía la lista completa (decisión del usuario, 2026-11-13)
            completa = "\n**Sin ficha**" in texto.split("## Referencias", 1)[-1]
            bloque = callout(w, cache, vault, os.path.basename(r)[:-3], solo_vault and not completa)
            if not (d["pmid"] or d["doi"]):
                bloque = "## Referencias\n" + af.nota_descartados(d, "referencias")
            if w is None:
                cuenta["sin_openalex"] += 1
            elif "*OpenAlex no tiene la lista" in bloque:
                cuenta["sin_lista"] += 1
            else:
                cuenta["con_lista"] += 1
                m = re.search(r"^\*(\d+) en OpenAlex, (\d+)", bloque, re.M)
                cuenta["refs"] += int(m.group(1))
                cuenta["en_vault"] += int(m.group(2))
                if muestra is None or (int(m.group(2)) > 0 and "Con ficha" not in muestra[1]):
                    muestra = (os.path.basename(r), bloque)
            if not simular and escribir(r, texto, bloque, valores):
                cuenta["escritas"] += 1
                cuenta["bytes"] += len(bloque.encode("utf-8"))
            if i % 25 == 0:
                if not simular:
                    escribir_cache(cache)
                if verboso:
                    print(f"  … {i} de {len(pendientes)}", file=sys.stderr, flush=True)
    except SinPresupuesto as e:
        cuenta["detenido"] = str(e)
    finally:
        if not simular:
            contrastar_pendientes(cache)
            escribir_cache(cache)
    if not simular:
        cuenta["retractados"] = registro_retractados(cache, vault)
    return cuenta, muestra


def solo_retractados():
    """--retractados: contrasta los retractados sin veredicto, corrige `retractado` en sus fichas y rehace el registro."""
    cache, vault = leer_cache(), indice_vault()
    hechos = contrastar_pendientes(cache)
    escribir_cache(cache)
    corregidas = 0
    for i, n in cache.items():
        propia = ficha_de(n, vault) if n.get("retractado") else None
        if propia:
            ruta = os.path.join(af.FICHAS, propia + ".md")
            texto = open(ruta, encoding="utf-8").read()
            nuevo = poner_propiedades(texto, propiedades(i, n))
            if nuevo != texto:
                with open(ruta, "w", encoding="utf-8") as f:
                    f.write(nuevo)
                corregidas += 1
    si, no = registro_retractados(cache, vault)
    print(f"Contrastados ahora: {hechos} · fichas propias corregidas: {corregidas}")
    print(f"Retractados confirmados: {si} · marcados por OpenAlex que no lo son: {no} → "
          f"{os.path.relpath(RETRACTADOS, af.VAULT)}")


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    if args == ["--retractados"]:
        return solo_retractados()
    carpeta, fichas, todas, forzar, simular, max_n, solo_vault = None, [], False, False, False, None, False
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
        elif x == "--solo-vault":
            solo_vault = True
        else:
            sys.exit(f"Opción desconocida: {x}")
    if not (carpeta or fichas or todas):
        sys.exit("Indicar --carpeta, --ficha o --todas.")
    rutas = af.elegir(carpeta, fichas, todas)
    if not rutas:
        sys.exit("No hay fichas para esa selección.")
    print(f"OpenAlex {'con clave propia' if clave_api() else 'sin clave (presupuesto diario compartido)'}")
    c, muestra = procesar(rutas, forzar, simular, max_n, solo_vault)
    print(f"Fichas: {c['fichas']} · ya tenían referencias: {c['ya']} · sin PMID ni DOI: {c['sin_id']}")
    print(f"Con lista: {c['con_lista']} · OpenAlex sin lista: {c['sin_lista']} · no está en OpenAlex: "
          f"{c['sin_openalex']}")
    if c["con_lista"]:
        print(f"Referencias: {c['refs']} · con ficha en el vault: {c['en_vault']} "
              f"({100 * c['en_vault'] / max(c['refs'], 1):.1f} %)")
    print("Simulación: no se escribió nada." if simular else
          f"Fichas escritas: {c['escritas']} ({c['bytes'] / 1024:.0f} KB agregados).")
    if c["retractados"] is not None:
        print(f"Retractados en la caché (con ficha o citados por una ficha): {c['retractados'][0]} confirmados, "
              f"{c['retractados'][1]} marcados por OpenAlex que no lo son → {os.path.relpath(RETRACTADOS, af.VAULT)}")
    if c["detenido"]:
        print(f"⚠ Detenido: {c['detenido']}. Repetir mañana o con OPENALEX_API_KEY; lo escrito queda.")
    if c["id_descartado"]:
        print(f"⚠ Identificadores de otro artículo, no usados: {len(c['id_descartado'])} fichas")
        for n, ids in c["id_descartado"]:
            print(f"  · {n}: {', '.join(ids)}")
    if muestra:
        print(f"\nEjemplo ({muestra[0]}):\n{muestra[1][:1500]}{' …' if len(muestra[1]) > 1500 else ''}")


if __name__ == "__main__":
    main()
