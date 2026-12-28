#!/usr/bin/env python3
"""Resuelve el nombre `Año_Revista_Autor_Título.pdf` de un PDF de artículo. NO renombra nada: el renombrado lo hace
el procedimiento con el CLI de Obsidian (`obsidian move`).

Uso (desde la raíz del vault; con acceso a la red, fuera del sandbox):
  python3 -I "00 Sistema/Scripts/nombre_pdf.py" "ruta/articulo.pdf" [otro.pdf …]
  python3 -I "00 Sistema/Scripts/nombre_pdf.py" --carpeta "Bibliografía/TIVA" [--recursivo] [--tsv SALIDA.tsv] [--json]
  python3 -I "00 Sistema/Scripts/nombre_pdf.py" "ruta/articulo.pdf" --doi 10.xxxx/yyyy   (o --pmid N: fuerza la identificación)
  python3 -I "00 Sistema/Scripts/nombre_pdf.py" "ruta.pdf" --anio 2011 --revista "Rev Chil Anest" --autor Sepúlveda --titulo "…"
        (modo manual, para lo que no está en PubMed ni en Crossref: los datos se leen del PDF; queda siempre en REVISAR)
  python3 -I "00 Sistema/Scripts/nombre_pdf.py" --autoprueba                              (pruebas sin red)

Cómo decide (reglas en `00 Sistema/Procedimientos/Procedimiento apunte de artículo.md` y en
`00 Sistema/Vocabularios/Siglas de revistas.md`, única fuente de las siglas):
  Año     el del ejemplar (PubMed `pubdate`; Crossref `published-print`). Se informa también el año en línea.
  Revista sigla del glosario, solo de filas con «sí» en *Aprobada*. Se busca por la abreviatura NLM, el nombre completo
          o un `alias: …` escrito en la columna *Nota*.
  Autor   apellido del primer autor, sin iniciales. Si es un grupo (PubMed `CollectiveName`; Crossref sin apellido): si el
          título trae la sigla del ensayo («(PROVHILO trial)»), se usa esa y queda en REVISAR para confirmarla; si no, el
          nombre corto de la tabla *Grupos de autores* del glosario (sin REVISAR por eso); si no está, la sigla que
          traiga el nombre del grupo, o ninguna, y REVISAR. Un autor de Crossref ilegible («&Na;») cuenta como sin autor, no como grupo.
  Título  3 a 8 palabras y ≤ 60 caracteres, tomadas del título real (antes de «:» o «?»; sin traducir ni agregar palabras).
Cada PDF se identifica por DOI o PMID del texto de las 2 primeras páginas o, si no hay, por búsqueda del título; en
ambos casos el título devuelto debe figurar en el PDF. Si no hay certeza no propone nombre.

Estados: LISTO · REVISAR (confianza media; ver avisos) · SIGLA_NO_APROBADA (muestra el nombre provisional) · SIGLA_FALTA ·
         YA_OK · COLISION · SIN_METADATOS · FUERA_DE_ALCANCE (capítulo, libro…) · ERROR_RED (reintentar; no es «no existe»)."""
import argparse, csv, html, json, os, re, subprocess, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
from pathlib import Path

E = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
CR = "https://api.crossref.org/works"
UA = "Mozilla/5.0 (vault-apuntes)"          # sin datos personales
GLOSARIO = Path(__file__).resolve().parent.parent / "Vocabularios" / "Siglas de revistas.md"
PROHIBIDOS = r'[\\/:*?"<>|#^\[\]]'
FIN_VACIO = {"of", "the", "and", "in", "for", "with", "on", "a", "an", "to", "by", "at", "from", "de", "la", "el", "los",
             "las", "y", "en", "con", "por", "para", "del", "al", "e", "o", "u", "vs", "versus", "or"}
CORTE = FIN_VACIO | {"after", "during", "following", "between", "among", "through", "within", "without", "under", "over", "into",
                     "than", "as", "who", "that", "which", "when", "while", "using", "before", "about", "across", "among"}
GRUPOS = {}         # nombre normalizado del grupo → nombre corto (tabla «Grupos de autores» del glosario; la llena leer_glosario)
ARTICULOS = {"la", "el", "los", "las", "un", "una", "the", "a", "an"}
_ultimo = [0.0]
_cache = {}


# ───────────────────────── utilidades puras (probadas en --autoprueba) ─────────────────────────
def nfc(s):
    return unicodedata.normalize("NFC", s)


def sin_tildes(s):
    """Para comparar: sin tildes y con las ligaduras del PDF separadas («Eﬃcacy» → «Efficacy»). Solo las ligaduras: con NFKD
    completo, el superíndice de una nota («trial²») pasaría a ser parte de la palabra."""
    s = re.sub("[\ufb00-\ufb06]", lambda m: unicodedata.normalize("NFKC", m[0]), s or "")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm_rev(s):
    s = sin_tildes(s).lower().replace("&", " and ").strip()
    s = re.sub(r"^the\s+", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def palabras_norm(s):
    return re.findall(r"[a-z0-9]+", sin_tildes(s).lower())


def campo(s):
    """Limpia un campo del nombre: sin caracteres prohibidos ni «_»."""
    s = re.sub(r"[\\/_]", " ", s or "")
    s = re.sub(PROHIBIDOS, "", s)
    return re.sub(r"\s+", " ", s).strip(" .")


def apellido_pubmed(nombre):
    """«Al-Rifai Z» → «Al-Rifai»; «Smith AB Jr» → «Smith»."""
    t = nombre.split()
    while len(t) > 1 and (re.fullmatch(r"[A-Z]{1,3}", t[-1]) or t[-1] in ("Jr", "Sr", "II", "III", "IV")):
        t.pop()
    return " ".join(t)


def titulo_corto(titulo):
    """(título corto, avisos). Solo recorta: nunca agrega ni traduce palabras."""
    av = []
    t = html.unescape(re.sub(r"<[^>]+>", "", titulo or ""))
    t = re.sub(r"\s+", " ", t).strip().strip("[]").rstrip(".").strip()
    if len(t) > 12 and t == t.upper():
        t = t[:1] + t[1:].lower()
        av.append("título en mayúsculas pasado a minúsculas")
    partes = [p for p in re.split(r"\s*[:?]\s*|\s+[–—-]\s+", t) if p.strip()]
    base = partes[0] if partes and len(partes[0].split()) >= 3 else t
    base = campo(base.lstrip("¿¡ "))
    pal = base.split()
    if len(pal) > 8 and pal[0].lower() in ARTICULOS:
        pal = pal[1:]
        pal[0] = pal[0][:1].upper() + pal[0][1:]
        av.append("se quitó el artículo inicial")
    if len(pal) > 8 or len(" ".join(pal)) > 60:
        pal = pal[:8]
        while len(" ".join(pal)) > 60 and len(pal) > 3:
            pal.pop()
        for k in range(len(pal) - 1, max(len(pal) - 3, 2), -1):      # corta antes de un conector seguido de una sola palabra suelta
            if pal[k].lower().strip(",;-") in CORTE:
                pal = pal[:k]
                break
        while len(pal) > 3 and pal[-1].lower().strip(",;-") in FIN_VACIO:
            pal.pop()
        pal[-1] = pal[-1].rstrip(",;-")
        av.append(f"título recortado a {len(pal)} palabras")
    out = " ".join(pal).rstrip(" .,;")          # un recorte puede dejar un punto interior al final («…anaesthesia.»)
    if len(pal) < 3:
        av.append("título de menos de 3 palabras")
    if len(out) > 60:
        av.append("título de más de 60 caracteres")
    return out, av


def nombre_grupo(n):
    """Nombre corto de un grupo de autores: la sigla entre paréntesis o la primera palabra en mayúsculas. None si no hay."""
    m = re.search(r"\(([A-Z][A-Za-z0-9-]{1,9})\)", n)
    if m:
        return m.group(1)
    t = re.findall(r"\b[A-Z][A-Z0-9-]{2,9}\b", n)
    return t[0] if t else None


NO_ENSAYO = {"RCT", "ICU", "COVID", "COVID-19", "SARS", "ARDS", "PEEP", "USA", "UK"}


def sigla_ensayo(titulo):
    """Sigla del ensayo escrita en el título: «(PROVHILO trial)», «(POISE-3 study)», «the ENGAGES randomized trial».
    None si no hay. Regla del usuario (2026-11-13): un ensayo de autor grupal se nombra con la sigla del ensayo."""
    t = re.sub(r"<[^>]+>", "", titulo or "")
    tipo = r"(?i:\s+(?:randomi[sz]ed\s+)?(?:controlled\s+)?(?:clinical\s+)?(?:trial|study))"
    for pat in (rf"\(([A-Z][A-Za-z0-9-]{{1,14}}){tipo}\)", rf"(?i:\bthe)\s+([A-Z][A-Z0-9-]{{2,14}}){tipo}\b"):
        for s in re.findall(pat, t):
            if sum(c.isupper() for c in s) >= 2 and s.upper() not in NO_ENSAYO:
                return s
    return None


def armar_nombre(anio, sigla, autor, titulo):
    return f"{anio}_{sigla}_{autor}_{titulo}.pdf"


def marcador(nombre):
    """Los «_» iniciales son un marcador del usuario (artículo relevante de la carpeta): se conservan."""
    return re.match(r"_*", nfc(nombre)).group(0)


def nombre_valido(n):
    """Lista de problemas del nombre completo (vacía si es válido). Ignora los «_» iniciales (marcador)."""
    n = n.lstrip("_")
    p = []
    if re.search(PROHIBIDOS, n):
        p.append("carácter prohibido")
    if n.count("_") != 3:
        p.append("no tiene exactamente 3 «_»")
    if len(n.encode("utf-8")) > 240:
        p.append("demasiado largo")
    return p


# ───────────────────────── red ─────────────────────────
def pedir(url):
    """(ok, datos). ok=False solo si la red falló tras 3 intentos; un 404 es (True, None)."""
    if url in _cache:
        return _cache[url]
    if "ncbi" in url:
        w = 0.36 - (time.time() - _ultimo[0])
        if w > 0:
            time.sleep(w)
    for i in range(3):
        try:
            _ultimo[0] = time.time()
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
                res = (True, json.loads(r.read().decode("utf-8", "ignore")))
            _cache[url] = res
            return res
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return (True, None)
            time.sleep(1.5 * (i + 1))
        except Exception:
            time.sleep(1.5 * (i + 1))
    return (False, None)


def pm_buscar(term):
    ok, d = pedir(E + "esearch.fcgi?" + urllib.parse.urlencode(
        {"db": "pubmed", "term": term, "retmode": "json", "retmax": 3, "tool": "vault-apuntes"}))
    return ok, ((d or {}).get("esearchresult") or {}).get("idlist", [])


def pm_resumen(pmid):
    ok, d = pedir(E + "esummary.fcgi?" + urllib.parse.urlencode(
        {"db": "pubmed", "id": pmid, "retmode": "json", "tool": "vault-apuntes"}))
    r = ((d or {}).get("result") or {}).get(str(pmid))
    if not r:
        return ok, None
    au = (r.get("authors") or [{}])[0]
    t = r.get("title", "")
    if t.startswith("[") and r.get("vernaculartitle"):
        t = r["vernaculartitle"]
    doi = next((a["value"] for a in r.get("articleids", []) if a.get("idtype") == "doi"), "")
    pub = r.get("pubdate", "") or r.get("epubdate", "")
    m = re.match(r"(\d{4})", pub)
    ep = re.match(r"(\d{4})", r.get("epubdate", "") or "")
    return ok, dict(fuente="PubMed", pmid=str(pmid), doi=doi.lower(), titulo=t, revistas=[r.get("source", ""), r.get("fulljournalname", "")],
                    anio=m.group(1) if m else "", anio_fuente="PubMed (ejemplar)", anio_online=ep.group(1) if ep else "",
                    autor=au.get("name", ""), grupo=au.get("authtype") == "CollectiveName", autor_fuente="PubMed",
                    alcance="" if r.get("source") else "sin revista en PubMed",
                    vol=r.get("volume", ""), num=r.get("issue", ""), pag=r.get("pages", ""))


def crossref(doi):
    ok, d = pedir(CR + "/" + urllib.parse.quote(doi, safe="/"))
    j = (d or {}).get("message")
    return ok, (desde_crossref(j) if j else None)


def desde_crossref(j):
    def anio(k):
        try:
            return str(j[k]["date-parts"][0][0])
        except Exception:
            return ""
    pr, on, iss = anio("published-print"), anio("published-online"), anio("issued")
    a, f = (pr, "Crossref (ejemplar)") if pr else ((iss, "Crossref (solo fecha en línea)") if iss else (on, "Crossref (solo fecha en línea)"))
    au = (j.get("author") or [{}])[0]
    if not re.search(r"[^\W\d_]{2}", html.unescape(au.get("family") or au.get("name") or "").replace("&Na;", "")):
        au = {}                                 # «&Na;» o vacío: sin autor, no un grupo
    tipo = j.get("type", "")
    return dict(fuente="Crossref", pmid="", doi=(j.get("DOI") or "").lower(), titulo=html.unescape((j.get("title") or [""])[0]),
                    revistas=[html.unescape(x) for x in ((j.get("short-container-title") or [""])[0], (j.get("container-title") or [""])[0])],
                    anio=a, anio_fuente=f, anio_online=on, autor=au.get("family") or au.get("name") or "",
                    grupo=bool(au) and not au.get("family"), autor_fuente="Crossref",
                    alcance="" if tipo == "journal-article" else f"Crossref: tipo «{tipo}»",
                    vol=j.get("volume", ""), num=j.get("issue", ""), pag=j.get("page", ""))


def resolver_doi(doi):
    ok, ids = pm_buscar(f'"{doi}"[AID]')
    if len(ids) == 1:
        ok2, m = pm_resumen(ids[0])
        if m:
            m["doi"] = m["doi"] or doi
            return ok and ok2, m
    ok3, m = crossref(doi)
    if m and len(ids) > 1:
        m["alcance"] = m["alcance"] or ""
        m["nota"] = "PubMed devuelve varios PMID para este DOI; se usó Crossref"
    return ok and ok3, m


# ───────────────────────── PDF y coincidencias ─────────────────────────
def texto_pdf(ruta):
    try:
        return subprocess.run(["pdftotext", "-l", "2", "-enc", "UTF-8", "-q", str(ruta), "-"], capture_output=True, timeout=60).stdout.decode("utf-8", "ignore")
    except Exception:
        return ""


def limpiar_doi(s):
    s = urllib.parse.unquote(s).rstrip(".,;:'\"")
    while s.endswith(")") and s.count(")") > s.count("("):
        s = s[:-1]
    return s.rstrip(".,;:").lower()


def dois_del_texto(txt):
    vistos = []
    for d in re.findall(r"\b10\.\d{4,9}/[^\s<>\"']+", txt):
        d = limpiar_doi(d)
        if d not in vistos:
            vistos.append(d)
    return vistos[:3]


def cobertura(titulo, palabras_texto):
    t = palabras_norm(titulo)[:12]
    return sum(w in palabras_texto for w in t) / len(t) if t else 0.0


def titulo_metadato(ruta):
    """Título guardado en los metadatos del PDF, si parece un título y no un nombre de archivo."""
    try:
        s = subprocess.run(["pdfinfo", str(ruta)], capture_output=True, timeout=30).stdout.decode("utf-8", "ignore")
    except Exception:
        return ""
    t = next((l.split(":", 1)[1].strip() for l in s.splitlines() if l.startswith("Title:")), "")
    if len(t.split()) < 3 or re.search(r"\.(indd|docx?|pdf|qxd|tmp)\b|microsoft|untitled|^doi|^\d+$", t, re.I):
        return ""
    return t


def candidatos_titulo(ruta, txt):
    """Hasta 5 textos que podrían ser el título: metadatos del PDF y bloques de 3 a 25 palabras de la 1.ª página
    (el bloque entero y cada una de sus líneas largas)."""
    out = []
    meta = titulo_metadato(ruta)
    if meta:
        out.append(meta)
    mal = re.compile(r"doi|http|@|copyright|received|accepted|www\.|learning objectives|abstract|key ?words|©", re.I)
    for bloque in re.split(r"\n\s*\n", txt.split("\f")[0])[:14]:
        ls = [re.sub(r"\s+", " ", l).strip() for l in bloque.splitlines() if l.strip()]
        j = " ".join(ls)
        if 3 <= len(j.split()) <= 25 and len(ls) <= 4 and not mal.search(j):
            for c in [j] + [l for l in ls if len(l.split()) >= 3 and l != j]:
                if c not in out:
                    out.append(c)
        if len(out) >= 5:
            break
    return out[:5]


def palabras_titulo(t):
    """Palabras con contenido de un título, sin repetir ni palabras vacías, para buscarlas con AND en PubMed."""
    return list(dict.fromkeys(w for w in palabras_norm(t) if w not in CORTE and len(w) > 1))


def similar(candidato, titulo):
    """Los títulos son casi el mismo: palabras comunes ≥ 80 % de las del más largo."""
    a, b = set(palabras_norm(candidato)), set(palabras_norm(titulo))
    return bool(a and b) and len(a & b) / max(len(a), len(b)) >= 0.8


def apellido_de(m):
    return apellido_pubmed(m["autor"]) if (m["fuente"] == "PubMed" and not m["grupo"]) else m["autor"]


def autor_en(m, compacto):
    a = re.sub(r"[^a-z0-9]", "", sin_tildes(apellido_de(m)).lower())
    return m["grupo"] or (bool(a) and a in compacto)


def autor_metadato(ruta):
    try:
        s = subprocess.run(["pdfinfo", str(ruta)], capture_output=True, timeout=30).stdout.decode("utf-8", "ignore")
    except Exception:
        return ""
    a = next((l.split(":", 1)[1].strip() for l in s.splitlines() if l.startswith("Author:")), "")
    return a if re.fullmatch(r"[^\W\d_]+(?:[ .'-]+[^\W\d_]+)+", a) and not re.search(r"admin|user|microsoft|owner|usuario", a, re.I) else ""


def identificar(ruta, txt, doi_arg, pmid_arg):
    """(ok_red, m, como, cobertura). Devuelve la mejor coincidencia entre el DOI/PMID y el texto del PDF."""
    pw = set(palabras_norm(txt))
    mejor, ok_red = None, True
    cand = []
    if doi_arg:
        cand.append(("doi-argumento", doi_arg.lower()))
    elif pmid_arg:
        cand.append(("pmid-argumento", str(pmid_arg)))
    else:
        cand += [("doi-texto", d) for d in dois_del_texto(txt)]
        cand += [("pmid-texto", p) for p in re.findall(r"PMID:?\s*(\d{5,8})", txt)[:1]]
    for como, v in cand:
        if como.startswith("pmid"):
            ok, m = pm_resumen(v)
        else:
            ok, m = resolver_doi(v)
        ok_red = ok_red and ok
        if m:
            c = cobertura(m["titulo"], pw) if txt else 0.0
            if mejor is None or c > mejor[3]:
                mejor = (ok_red, m, como, c)
    if mejor and (mejor[3] >= 0.6 or not txt or como_arg(mejor[2])):
        return mejor
    # búsqueda por título (confianza media: siempre se revisa)
    if txt and not (doi_arg or pmid_arg):
        compacto = re.sub(r"[^a-z0-9]", "", sin_tildes(txt).lower())
        am = autor_metadato(ruta)
        for c in candidatos_titulo(ruta, txt):
            ok, ids = pm_buscar(f'"{c}"[Title]')
            ok_red = ok_red and ok
            if ok and not ids and len(palabras_titulo(c)) >= 4:      # PubMed no indexa todas las frases («as compared with»)
                ok, ids = pm_buscar(" AND ".join(f"{w}[Title]" for w in palabras_titulo(c)))
                ok_red = ok_red and ok
            for pid in ids:
                ok2, m = pm_resumen(pid)
                if m and similar(c, m["titulo"]) and autor_en(m, compacto) and cobertura(m["titulo"], pw) >= 0.85:
                    return (ok_red, m, "titulo-pubmed", cobertura(m["titulo"], pw))
            ok, d = pedir(CR + "?" + urllib.parse.urlencode({"query.bibliographic": (c + " " + am).strip(), "rows": 5}))
            ok_red = ok_red and ok
            for it in ((d or {}).get("message") or {}).get("items", []):
                m = desde_crossref(it)
                if m["doi"] and similar(c, m["titulo"]) and autor_en(m, compacto) and cobertura(m["titulo"], pw) >= 0.85:
                    return (ok_red, m, "titulo-crossref", cobertura(m["titulo"], pw))
    return (ok_red, mejor[1] if mejor else None, "sin-identificar", mejor[3] if mejor else 0.0)


def como_arg(como):
    return como.endswith("argumento")


# ───────────────────────── glosario ─────────────────────────
def norm_grupo(n):
    return re.sub(r"[^a-z0-9]", "", sin_tildes(n).lower().removeprefix("the "))


def leer_glosario(ruta):
    """(filas, idx) de la tabla de siglas. Llena además GRUPOS con la tabla «Grupos de autores» (filas sin `…` inicial)."""
    filas, idx = [], {}
    GRUPOS.clear()
    seccion = ""
    for l in Path(ruta).read_text(encoding="utf-8").splitlines():
        if l.startswith("## "):
            seccion = l[3:].strip()
        if seccion == "Grupos de autores" and l.startswith("| ") and not l.startswith("| Grupo") and not l.startswith("|--"):
            c = [x.strip() for x in l.strip().strip("|").split("|")]
            if len(c) >= 2 and c[0] and c[1]:
                for n in [c[0]] + (re.findall(r"alias:\s*([^;]+)", c[2]) if len(c) > 2 else []):
                    GRUPOS[norm_grupo(n)] = c[1]
            continue
        if not l.startswith("| `"):
            continue
        c = [x.strip() for x in re.split(r"(?<!\\)\|", l.strip().strip("|"))]
        if len(c) < 8:
            continue
        f = dict(sigla=c[0].strip("`"), aprobada=sin_tildes(c[1]).lower() == "si", abrev=c[2].replace("\\|", "|"),
                 revista=c[3].replace("\\|", "|"), nota=c[7])
        nombres = [f["abrev"], f["revista"]] + re.findall(r"alias:\s*([^;]+)", f["nota"])
        filas.append(f)
        for n in nombres:
            if n.strip():
                idx.setdefault(norm_rev(n), [])
                if f not in idx[norm_rev(n)]:
                    idx[norm_rev(n)].append(f)
    return filas, idx


def buscar_sigla(idx, nombres):
    """(fila|None, error|None)"""
    for n in nombres:
        if n and norm_rev(n) in idx:
            filas = idx[norm_rev(n)]
            if len(filas) > 1:
                return None, "ambigua: " + ", ".join(f["sigla"] for f in filas)
            return filas[0], None
    return None, None


# ───────────────────────── proceso por PDF ─────────────────────────
def procesar(ruta, idx, doi_arg=None, pmid_arg=None, manual=None):
    ruta = str(ruta)
    r = dict(ruta_actual=nfc(ruta), estado="", confianza="", nombre="", ruta_nueva="", anio="", sigla="", revista_abrev="", autor="",
             titulo_completo="", doi="", pmid="", fuentes="", avisos=[], aprobada="")
    txt = texto_pdf(ruta)
    if len(txt.strip()) < 200 and not (doi_arg or pmid_arg or manual):
        r.update(estado="SIN_METADATOS", confianza="baja")
        r["avisos"].append("el PDF casi no tiene texto (¿escaneado?); probar con --doi o --pmid")
        return r
    if manual:      # datos leídos del PDF por una persona: se comprueban contra su texto, pero nada externo los confirma
        m = dict(fuente="PDF (manual)", pmid="", doi="", titulo=manual["titulo"], revistas=[manual["revista"]], anio=manual["anio"],
                 anio_fuente="PDF (manual)", anio_online="", autor=manual["autor"], grupo=False, autor_fuente="PDF (manual)", alcance="")
        ok_red, como, cob = True, "manual", cobertura(manual["titulo"], set(palabras_norm(txt)))
    else:
        ok_red, m, como, cob = identificar(ruta, txt, doi_arg, pmid_arg)
    if not m:
        r.update(estado="ERROR_RED" if not ok_red else "SIN_METADATOS", confianza="baja")
        r["avisos"].append("la red falló: reintentar" if not ok_red else "no se identificó el artículo (sin DOI/PMID válido ni coincidencia de título)")
        return r
    if m["alcance"]:
        r.update(estado="FUERA_DE_ALCANCE", doi=m["doi"], pmid=m["pmid"], titulo_completo=m["titulo"], fuentes=m["fuente"])
        r["avisos"].append(m["alcance"] + ": no es un artículo de revista")
        return r
    media = []                                  # motivos para confianza media
    if manual:
        media.append("datos leídos del PDF, sin confirmación en PubMed/Crossref")
    if cob < 0.85 and txt:
        media.append(f"el título coincide solo en {cob:.0%} con el texto del PDF")
    if como.startswith("titulo"):
        media.append("identificado por búsqueda del título, no por DOI/PMID del PDF")
    if m.get("nota"):
        r["avisos"].append(m["nota"])
    pw_compacto = re.sub(r"[^a-z0-9]", "", sin_tildes(txt).lower())
    # año
    anio = m["anio"]
    if not anio:
        media.append("sin año en la fuente")
    elif txt:
        if not re.search(rf"\b{anio}\b", txt):
            if m["anio_online"] and re.search(rf"\b{m['anio_online']}\b", txt):
                media.append(f"el PDF menciona solo el año en línea {m['anio_online']}, no el del ejemplar {anio}")
            else:
                media.append(f"el año {anio} no figura en las 2 primeras páginas")
    if "solo fecha en línea" in m["anio_fuente"]:
        media.append("la fuente da solo el año en línea (no hay fecha de ejemplar)")
    if m["anio_online"] and m["anio_online"] != anio:
        r["avisos"].append(f"año en línea {m['anio_online']} ≠ año del ejemplar {anio} (se usa el del ejemplar)")
    # autor
    au = apellido_de(m)
    if not (m["fuente"] == "PubMed" and not m["grupo"]):
        if m["fuente"] == "Crossref" and not m["grupo"] and au.isupper() and len(au) > 3:
            au = au.title()
            media.append("apellido en mayúsculas pasado a minúsculas; revisar (Mc, De…)")
    grupo_largo = au if m["grupo"] else ""
    if m["grupo"]:
        corto = nombre_grupo(au)
        ensayo = sigla_ensayo(m["titulo"])
        glosario = GRUPOS.get(norm_grupo(au))
        if ensayo and ensayo != corto and ensayo != glosario:
            r["avisos"].append(f"primer autor es un grupo: «{au}» → sigla del ensayo en el título «{ensayo}»"
                               + (f" (el grupo daba «{corto}»)" if corto else ""))
            media.append(f"ensayo de autor grupal: confirmar la sigla del ensayo «{ensayo}»")
            au = ensayo
        elif glosario:
            r["avisos"].append(f"primer autor es un grupo: «{au}» → «{glosario}» (Grupos de autores del glosario)")
            au = glosario
        elif corto:
            r["avisos"].append(f"primer autor es un grupo: «{au}» → nombre corto «{corto}»")
            media.append(f"el primer autor es un grupo: confirmar el nombre corto «{corto}»")
            au = corto
        else:
            media.append("el primer autor es un grupo sin nombre corto evidente: elegirlo a mano")
    au = campo(au)
    if not au:
        media.append("sin primer autor")
    elif txt and not any(re.sub(r"[^a-z0-9]", "", sin_tildes(x).lower()) in pw_compacto for x in (au, grupo_largo) if x):
        media.append(f"el apellido «{au}» no figura en las 2 primeras páginas")
    # título
    tit, avt = titulo_corto(m["titulo"])
    r["avisos"] += avt
    # sigla
    fila, err = buscar_sigla(idx, m["revistas"])
    if not fila and not err and m["doi"] and m["fuente"] == "PubMed":
        ok3, cr = crossref(m["doi"])
        if cr:
            fila, err = buscar_sigla(idx, cr["revistas"])
    r.update(anio=anio, autor=au, titulo_completo=m["titulo"], doi=m["doi"], pmid=m["pmid"], revista_abrev=next((x for x in m["revistas"] if x), ""),
             fuentes=f"año:{m['anio_fuente']} · autor:{m['autor_fuente']} · título:{m['fuente']} · identificado por {como}")
    if err:
        r.update(estado="SIGLA_FALTA", confianza="media")
        r["avisos"].append(f"la revista «{r['revista_abrev']}» coincide con varias filas del glosario ({err})")
        return r
    if not fila:
        r.update(estado="SIGLA_FALTA", confianza="media")
        r["avisos"].append(f"la revista «{r['revista_abrev']}» no está en el glosario de siglas")
        return r
    r.update(sigla=fila["sigla"], aprobada="sí" if fila["aprobada"] else "no")
    if not (anio and au and tit):
        r.update(estado="SIN_METADATOS", confianza="baja")
        r["avisos"].append("faltan campos para armar el nombre")
        return r
    pref = marcador(Path(ruta).name)
    nombre = pref + armar_nombre(anio, fila["sigla"], au, tit)
    if pref:
        r["avisos"].append(f"se conserva el «{pref}» inicial (marcador de relevancia)")
    prob = nombre_valido(nombre)
    if prob:
        media.append("nombre inválido: " + ", ".join(prob))
    r["nombre"] = nombre
    r["ruta_nueva"] = nfc(str(Path(ruta).parent / nombre))
    if nfc(Path(ruta).name) == nombre:
        r.update(estado="YA_OK", confianza="alta")
        return r
    if nfc(Path(ruta).name).lower() == nombre.lower():
        r["avisos"].append("solo cambia mayúsculas: renombrar en dos pasos, vía un nombre temporal")
    r["confianza"] = "media" if media else "alta"
    r["avisos"] += media
    r["estado"] = "SIGLA_NO_APROBADA" if not fila["aprobada"] else ("REVISAR" if media else "LISTO")
    if not fila["aprobada"]:
        r["avisos"].append(f"la sigla «{fila['sigla']}» aún no está aprobada en el glosario; el nombre es provisional")
    return r


def marcar_colisiones(res):
    por_nombre, por_doi = {}, {}
    for r in res:
        if r["nombre"]:
            por_nombre.setdefault((os.path.dirname(r["ruta_nueva"]), r["nombre"].lower()), []).append(r)
        if r["doi"]:
            por_doi.setdefault(r["doi"], []).append(r)
    for g in por_nombre.values():
        if len(g) > 1:
            for r in g:
                if r["estado"] not in ("SIN_METADATOS", "ERROR_RED"):
                    r["estado"] = "COLISION"
                    r["avisos"].append("otro PDF de la misma carpeta recibiría el mismo nombre: " + "; ".join(os.path.basename(x["ruta_actual"]) for x in g if x is not r))
    for r in res:
        if r["nombre"] and r["estado"] in ("LISTO", "REVISAR", "SIGLA_NO_APROBADA"):
            dest = Path(r["ruta_nueva"])
            if dest.exists() and not os.path.samefile(dest, r["ruta_actual"]):
                r["estado"] = "COLISION"
                r["avisos"].append("ya existe un archivo con el nombre propuesto en la carpeta")
    for d, g in por_doi.items():
        if len(g) > 1:
            for r in g:
                r["avisos"].append("mismo DOI que: " + "; ".join(x["ruta_actual"] for x in g if x is not r) + " (posible duplicado; solo informar)")


# ───────────────────────── autoprueba ─────────────────────────
def autoprueba():
    casos = 0

    def ig(a, b, msg=""):
        nonlocal casos
        casos += 1
        assert a == b, f"{msg}: obtuvo {a!r}, esperaba {b!r}"
    ig(titulo_corto("Principles of total intravenous anaesthesia: basic pharmacokinetics and model descriptions")[0], "Principles of total intravenous anaesthesia", "subtítulo")
    ig(titulo_corto("¿Qué aprendimos de los modelos de propofol?")[0], "Qué aprendimos de los modelos de propofol", "signos ¿?")
    ig(titulo_corto("La farmacología de la anestesia total intravenosa en pediatría")[0], "Farmacología de la anestesia total intravenosa en pediatría", "artículo inicial")
    t, av = titulo_corto("Effect of Lung Recruitment and Titrated Positive End-Expiratory Pressure (PEEP) vs Low PEEP on Mortality in Patients With Acute Respiratory Distress Syndrome: A Randomized Clinical Trial")
    ig(t, "Effect of Lung Recruitment and Titrated Positive", "recorte a ≤ 60 caracteres")
    ig(len(t) <= 60 and any("recortado" in a for a in av), True, "aviso de recorte")
    ig(titulo_corto("Hypotension: a review of the evidence")[0], "Hypotension a review of the evidence", "una palabra antes de «:»")
    ig(titulo_corto("Lung <i>Isolation</i>")[0], "Lung Isolation", "etiquetas HTML")
    ig(palabras_norm("E\ufb03cacy pro\ufb01le \ufb02ow trial\u00b2"), ["efficacy", "profile", "flow", "trial"], "ligaduras del PDF")
    ig(titulo_corto("Induction and maintenance of propofol anaesthesia. A manual infusion scheme.")[0], "Induction and maintenance of propofol anaesthesia", "sin punto final tras recortar")
    ig(titulo_corto("Effect of Piperacillin-Tazobactam vs Meropenem on 30-Day Mortality for Patients With E coli or Klebsiella pneumoniae Bloodstream Infection")[0],
       "Effect of Piperacillin-Tazobactam vs Meropenem", "corta antes de la preposición")
    ig(titulo_corto("Predictors of Major Complications and Outcomes After Perioperative Hypotension")[0], "Predictors of Major Complications and Outcomes", "quita «After» al final")
    ig(titulo_corto("Risk of Major Complications After Perioperative Hypotension in Older Adults")[0], "Risk of Major Complications After Perioperative Hypotension", "sin conector colgando no corta más")
    ig(nombre_grupo("Writing Group for the Alveolar Recruitment for Acute Respiratory Distress Syndrome Trial (ART) Investigators"), "ART", "sigla entre paréntesis")
    ig(nombre_grupo("Writing Committee for the VISION Study Investigators"), "VISION", "palabra en mayúsculas")
    ig(nombre_grupo("World Health Organization"), None, "sin nombre corto")
    ig(palabras_titulo("Ventilation with Lower Tidal Volumes as Compared with Traditional Tidal Volumes")[:4],
       ["ventilation", "lower", "tidal", "volumes"], "palabras del título sin vacías ni repetidas")
    ig(desde_crossref({"author": [{"family": "&Na;"}], "title": ["x"]})["grupo"], False, "autor «&Na;» no es grupo")
    ig(desde_crossref({"author": [{"name": "ARDS Network"}], "title": ["x"]})["grupo"], True, "autor sin apellido es grupo")
    ig(norm_grupo("The Acute Respiratory Distress Syndrome Network"), norm_grupo("Acute Respiratory Distress Syndrome Network"), "grupo sin «The»")
    ig(sigla_ensayo("High versus low positive end-expiratory pressure during general anaesthesia for open abdominal surgery (PROVHILO trial): a multicentre randomised controlled trial"), "PROVHILO", "sigla del ensayo entre paréntesis")
    ig(sigla_ensayo("Effects of extended-release metoprolol succinate in patients undergoing non-cardiac surgery (POISE trial): a randomised controlled trial"), "POISE", "POISE")
    ig(sigla_ensayo("Effect of Electroencephalography-Guided Anesthetic Administration on Postoperative Delirium Among Older Adults Undergoing Major Surgery: The ENGAGES Randomized Clinical Trial"), "ENGAGES", "«the X randomized clinical trial»")
    ig(sigla_ensayo("Effect of Lung Recruitment and Titrated Positive End-Expiratory Pressure (PEEP) vs Low PEEP on Mortality in Patients With Acute Respiratory Distress Syndrome: A Randomized Clinical Trial"), None, "una sigla que no es del ensayo")
    ig(sigla_ensayo("Assessment of functional capacity before major non-cardiac surgery: an international, prospective cohort study"), None, "sin sigla")
    ig(apellido_pubmed("Al-Rifai Z"), "Al-Rifai"); ig(apellido_pubmed("De Hert S"), "De Hert")
    ig(apellido_pubmed("Smith AB Jr"), "Smith"); ig(apellido_pubmed("Zhang YJ"), "Zhang")
    ig(similar("Total intravenous anaesthesia", "Total intravenous anaesthesia and target-controlled infusion in children"), False, "no acepta un título más largo")
    ig(similar("Total intravenous anaesthesia", "Total Intravenous Anaesthesia."), True, "acepta el mismo título")
    ig(autor_en(dict(fuente="PubMed", grupo=False, autor="Al-Rifai Z"), "xxalrifaixx"), True, "autor en el texto")
    ig(autor_en(dict(fuente="PubMed", grupo=False, autor="Smith AB"), "xxjonesxx"), False, "autor ausente")
    ig(norm_rev("Rev. chil. anest."), norm_rev("Rev Chil Anest")); ig(html.unescape("Anaesthesia &amp; Intensive Care Medicine"), "Anaesthesia & Intensive Care Medicine", "entidades HTML de Crossref"); ig(norm_rev("BJA Education"), norm_rev("BJA education"))
    ig(norm_rev("Anaesthesia & Intensive Care Medicine"), norm_rev("Anaesthesia and intensive care medicine"))
    ig(campo('a/b: c? d_e "f" #g [h]'), "a b c d e f g h", "caracteres prohibidos")
    n = armar_nombre("2005", "A&CC", "Rassam", "Perioperative fluid therapy")
    ig(marcador("_ 2017 BJA x.pdf"), "_", "marcador inicial"); ig(marcador("2017_BJA_x.pdf"), "", "sin marcador")
    ig(nombre_valido("_" + n), [], "el marcador no cuenta como separador")
    ig(nombre_valido(n), [], "el «&» se permite"); ig(nombre_valido("2005_A&CC_Ra#ssam_x.pdf"), ["carácter prohibido"])
    ig(limpiar_doi("10.1016/S0140-6736(22)01882-7)."), "10.1016/s0140-6736(22)01882-7", "DOI con paréntesis")
    ig(dois_del_texto("DOI: 10.1093/bjaceaccp/mki043. y 10.1093/bjaceaccp/mki043"), ["10.1093/bjaceaccp/mki043"], "DOI repetido")
    f, i = leer_glosario(GLOSARIO)
    ig(len({x["sigla"].lower() for x in f}), len(f), "siglas únicas en el glosario")
    ig(buscar_sigla(i, ["Br J Anaesth"])[0]["sigla"], "BJA", "búsqueda en el glosario")
    ig(buscar_sigla(i, ["BJA Education"])[0]["sigla"], "BJAEd", "alias por nombre de Crossref")
    print(f"autoprueba: {casos} comprobaciones correctas")


# ───────────────────────── principal ─────────────────────────
COLS = ["estado", "confianza", "ruta_actual", "nombre", "ruta_nueva", "anio", "sigla", "aprobada", "revista_abrev", "autor", "titulo_completo", "doi", "pmid", "fuentes", "avisos"]


def main():
    ap = argparse.ArgumentParser(description="Resuelve el nombre Año_Revista_Autor_Título.pdf (no renombra).")
    ap.add_argument("pdf", nargs="*")
    ap.add_argument("--carpeta", action="append", default=[])
    ap.add_argument("--recursivo", action="store_true")
    ap.add_argument("--doi")
    ap.add_argument("--pmid")
    ap.add_argument("--anio", help="modo manual (con --revista --autor --titulo): año leído del PDF")
    ap.add_argument("--revista", help="modo manual: nombre o abreviatura de la revista, como figura en el glosario")
    ap.add_argument("--autor", help="modo manual: apellido del primer autor")
    ap.add_argument("--titulo", help="modo manual: título completo, como está impreso")
    ap.add_argument("--tsv")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--glosario", default=str(GLOSARIO))
    ap.add_argument("--autoprueba", action="store_true")
    a = ap.parse_args()
    if a.autoprueba:
        return autoprueba()
    pdfs = list(a.pdf)
    for c in a.carpeta:
        g = Path(c).rglob("*") if a.recursivo else Path(c).glob("*")
        pdfs += sorted(str(p) for p in g if p.suffix.lower() == ".pdf" and p.is_file() and not p.name.startswith("."))   # también «.PDF»
    if not pdfs:
        ap.error("indicar PDF o --carpeta")
    manual = None
    if any([a.anio, a.revista, a.autor, a.titulo]):
        if not all([a.anio, a.revista, a.autor, a.titulo]):
            ap.error("el modo manual necesita --anio, --revista, --autor y --titulo")
        manual = dict(anio=a.anio, revista=a.revista, autor=a.autor, titulo=a.titulo)
    if (a.doi or a.pmid or manual) and len(pdfs) != 1:
        ap.error("--doi/--pmid y el modo manual valen para un solo PDF")
    _, idx = leer_glosario(a.glosario)
    res = []
    for i, p in enumerate(pdfs, 1):
        print(f"[{i}/{len(pdfs)}] {p}", file=sys.stderr, flush=True)
        res.append(procesar(p, idx, a.doi, a.pmid, manual))
    marcar_colisiones(res)
    if a.tsv:
        with open(a.tsv, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, delimiter="\t")
            w.writerow(COLS)
            for r in res:
                w.writerow([("; ".join(r[c]) if c == "avisos" else r[c]) for c in COLS])
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return
    for r in res:
        print(f"[{r['estado']} | {r['confianza'] or '-'}] {r['ruta_actual']}")
        if r["nombre"]:
            print(f"   → {r['nombre']}")
        det = " · ".join(x for x in [f"año {r['anio']}" if r["anio"] else "", f"sigla {r['sigla']} ({r['revista_abrev']}; aprobada: {r['aprobada']})" if r["sigla"] else (f"revista «{r['revista_abrev']}»" if r["revista_abrev"] else ""),
                                      f"autor {r['autor']}" if r["autor"] else "", f"DOI {r['doi']}" if r["doi"] else "", f"PMID {r['pmid']}" if r["pmid"] else ""] if x)
        if det:
            print("   " + det)
        if r["fuentes"]:
            print("   fuentes: " + r["fuentes"])
        for av in r["avisos"]:
            print("   · " + av)
    cuenta = {}
    for r in res:
        cuenta[r["estado"]] = cuenta.get(r["estado"], 0) + 1
    print("\nResumen: " + ", ".join(f"{k} {v}" for k, v in sorted(cuenta.items())))


if __name__ == "__main__":
    main()
