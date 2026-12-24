"""Identifica en PubMed las referencias de un artículo y arma la línea ↗ de cada una (punto 7 del procedimiento).
También permite auditar notas completas y consultar abstracts oficiales para contrastar afirmaciones clínicas.

Uso: python3 -I "00 Sistema/Scripts/referencias.py" --pdf ARTICULO.pdf     (extrae las referencias del PDF)
     python3 -I "00 Sistema/Scripts/referencias.py" REFERENCIAS.txt        (una por línea, empezando con su número)
     python3 -I "00 Sistema/Scripts/referencias.py" --comprobar-nota NOTA.md (audita todas las citas y PMIDs de una nota)
                (con referencias «- **[n]** … ↗ [[archivo.pdf]]», como los manuales docentes, compara cada cita con su PDF:
                 DOI, primer autor, año, volumen y páginas; si el PDF no se puede identificar lo dice, no lo da por bueno)
     python3 -I "00 Sistema/Scripts/referencias.py" --autoprueba          (comprobaciones sin red del análisis de citas)
     python3 -I "00 Sistema/Scripts/referencias.py" --abstract PMID        (descarga el abstract oficial estructurado de PubMed)
     python3 -I "00 Sistema/Scripts/referencias.py" --metadatos PMID|DOI   (propiedades del propio artículo, de PubMed y Crossref,
                 listas para el YAML del apunte; reemplaza a get_article_metadata del MCP, cuya salida es diez veces mayor)
     python3 -I "00 Sistema/Scripts/referencias.py" --cifras NOTA.md [--extra CLASE.pdf …] [--textos DIR]
                 (apunte de artículo: sin --extra usa el PDF de su propiedad pdf)
                (busca cada cifra de la nota en las fuentes que cita esa línea: PDF local de la nota al pie, texto
                 completo de texto_completo.py en DIR (por defecto /tmp/texto_completo) o, si no hay, el abstract;
                 --extra: el PDF de las láminas vale en las líneas que citan «Lámina N» y la transcripción en las que
                 citan [mm:ss]; las marcas de tiempo no cuentan como cifras). En un apunte con version_plantilla 15
                 informa además el largo del cuerpo frente al texto del PDF (máximo un tercio, Anexo A.1)
     opciones: --solo-extraer (con --pdf: muestra las referencias extraídas, sin buscar) · --json
  --pdf sirve para listas numeradas (1., [1] o "1 Autor"); con bibliografía alfabética o sin números, o si el
  conteo no coincide con el artículo, escribir REFERENCIAS.txt a mano ("12. Smith J, … Lancet 2020;395:100-8.").

Búsqueda (E-utilities de NCBI, sin clave ni MCP), en orden: 1. DOI; 2. primer autor + año + volumen + página;
3. título exacto; 4. (autor +) año + palabras del título. Si una búsqueda da varios candidatos, se queda con el único
que coincide en autor, año, volumen y página. Cada PMID se comprueba con esummary con el criterio del punto 7.
Salida, una línea por referencia:
  [n] ok (doi) | ↗ [PubMed](…) · [DOI](…) · [PMC](…) ^refn           → lista para pegar bajo **[n]**
  [n] revisar (cita): volumen 355≠356 | ↗ … | título en PubMed        → comprobar; la diferencia se dice en el chat
  [n] sin resolver (probado: …) | ↗ (buscar a mano) ^refn             → buscar con el MCP de PubMed o confirmar que no
                                                                         está (libro, guía, web: "↗ No está en PubMed.")
La cita **[n]** se sigue transcribiendo desde la página del PDF, como dice el punto 7.
Probado (2026-10-22) con 10 apuntes verificados: 316/325 referencias numeradas resueltas, ningún PMID distinto.
"""
import json, re, subprocess, sys, time, unicodedata, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

E = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
_ultimo = [0.0]


def pedir(cgi, **p):
    espera = 0.36 - (time.time() - _ultimo[0])
    if espera > 0:
        time.sleep(espera)
    p.update(db="pubmed", retmode="json", tool="vault-apuntes")
    url = E + cgi + "?" + urllib.parse.urlencode(p)
    for intento in range(3):
        try:
            _ultimo[0] = time.time()
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            time.sleep(1.5 * (intento + 1))
    return {}


def buscar(term):
    if not term:
        return []
    return (pedir("esearch.fcgi", term=term, retmax=5).get("esearchresult") or {}).get("idlist", [])


def sin_tildes(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn").lower()


def leer(linea):
    """Devuelve dict n, autor, año, vol, pag, doi, titulo, texto."""
    if "|" in linea:
        c = (linea.split("|") + [""] * 7)[:7]
        return dict(n=c[0].strip(), autor=c[1].strip(), año=c[2].strip(), vol=c[3].strip(), pag=c[4].strip(),
                    doi=c[5].strip(), titulo=c[6].strip(), texto=linea)
    m = re.match(r"\s*\[?(\d+)[\].)]?\s+(.*)", linea)
    n, t = (m.group(1), m.group(2)) if m else ("?", linea.strip())
    r = dict(n=n, texto=t, autor="", año="", vol="", pag="", doi="", titulo="")
    d = re.search(r"\b(10\.\d{4,9}/[^\s,;]+?)\.?(?=\s|$)", t)
    if d:
        r["doi"] = d.group(1)
    a = re.match(r"((?:(?:de|van|von|der|den|da|di|du|del|la|le|ten|ter)\s+)*[A-ZÀ-Þ][\w'’\-]+(?:\s+(?:[a-z]{1,3}|[A-Z][\w'’\-]+))*?)\s+[A-Z]{1,3}\b[,.]?", t)
    if a:
        r["autor"] = a.group(1)
    else:  # autor corporativo: hasta el primer punto
        r["autor"] = ""
    cit = re.search(r"\b((?:19|20)\d{2})[a-z]?(?:\s+\w{3,9}(?:\s+\d{1,2})?)?\s*;\s*(\d+)\s*(?:\([^)]*\)\s*)*(?::\s*suppl\.?\s*\w+\s*)?:\s*([A-Za-z]?\d+)", t, re.I)
    if cit:
        r["año"], r["vol"], r["pag"] = cit.groups()
    else:
        y = re.findall(r"\b((?:19|20)\d{2})\b", t)
        r["año"] = y[0] if y else ""
    # Título. Estilo Anesthesiology: "Autores: Título. Revista año; vol:pág." (los autores terminan en ":");
    # estilo Vancouver: "Autores. Título. Revista año;vol:pág." (la primera oración son los autores).
    dos = re.match(r"([^:.]{2,400}?):\s+(.*)", t)
    if dos and not re.search(r"\d", dos.group(1)):
        resto = dos.group(2)
    else:
        v = re.match(r".*?(?:\b[A-Z]{1,3}|\bet al|\b[A-Z][a-z]+ [A-Z]-?[A-Z]?)\.\s+(?=[A-Z0-9\"“‘(\[])(.*)", t)
        resto = v.group(1) if v else re.split(r"(?<=[a-z0-9\)\]?])\.\s+(?=[A-Z0-9])", t, maxsplit=1)[-1]
    r["titulo"] = re.split(r"(?<=[a-z0-9\)\]?])[.?]\s+(?=[A-Z0-9])", resto, maxsplit=1)[0].strip().rstrip(".")
    return r


def desde_pdf(pdf):
    """Extrae del PDF (pdftotext) las referencias numeradas, en orden 1, 2, 3…
    Prueba el orden de lectura normal y el crudo (-raw, mejor en algunas revistas a dos columnas)
    y se queda con el que encuentra más referencias."""
    mejor = []
    for modo in ([], ["-raw"]):
        t = subprocess.run(["pdftotext", *modo, "-enc", "UTF-8", pdf, "-"], capture_output=True, text=True).stdout
        refs = _separar(t)
        if len(refs) > len(mejor):
            mejor = refs
    return mejor


def _separar(t):
    t = re.sub("[\u00ad\u200b\u2009\ufeff]", "", t).replace("\f", "\n")
    cab = list(re.finditer(r"(?mi)^\s*(references|referencias|bibliography|literature cited)\s*$", t))
    if cab:
        t = t[cab[-1].end():]
    refs, n = [], 1
    marca = lambda k: re.compile(r"(?m)^\s*\[?" + str(k) + r"(?:[\].]\s*|\s+)(?=[A-Z\u00c0-\u00de]|(?:de|van|von|da|di|du|dos|del|der|le|la|ten|ter|el|al)\s)")
    m = marca(1).search(t)
    while m:
        sig = marca(n + 1).search(t, m.end())
        fin = sig.start() if sig else min(len(t), m.end() + 600)
        texto = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", t[m.end():fin])
        refs.append(f"{n}. " + re.sub(r"\s+", " ", texto).strip())
        m, n = sig, n + 1
    return refs


def palabras(titulo, n=8):
    w = [x for x in re.findall(r"[A-Za-z][A-Za-z\-]{3,}", titulo) if x.lower() not in
         {"with", "from", "that", "this", "after", "before", "their", "among", "versus", "using", "into", "what"}]
    return w[:n]


def comprobar(r, s):
    """Diferencias entre la cita y el registro de PubMed (lista vacía = coincide)."""
    dif = []
    autores = [a.get("name", "") for a in s.get("authors", []) if a.get("authtype") == "Author"]
    if r["autor"] and autores:
        ap = sin_tildes(autores[0]).split(" ")[0]
        if sin_tildes(r["autor"]).split(" ")[-1] not in sin_tildes(autores[0]) and ap not in sin_tildes(r["autor"]):
            dif.append(f"autor {r['autor']}≠{autores[0]}")
    años = {x for x in re.findall(r"(?:19|20)\d{2}", (s.get("pubdate", "") + " " + s.get("epubdate", "")))}
    if r["año"] and años and r["año"] not in años:
        dif.append(f"año {r['año']}≠{'/'.join(sorted(años))}")
    vp = (re.match(r"\d+", s.get("volume") or "") or re.match(r"\d+", s.get("issue") or "") or [""])[0]
    if r["vol"] and vp and r["vol"] != vp:
        dif.append(f"volumen {r['vol']}≠{s.get('volume') or s.get('issue')}")
    pag = (s.get("pages") or "").split("-")[0]
    if r["pag"] and pag and r["pag"].lstrip("eE").lstrip("0") != pag.lstrip("eE").lstrip("0"):
        dif.append(f"página {r['pag']}≠{pag}")
    return dif


def mostrar_abstract(pmid):
    """Descarga de PubMed el abstract estructurado (XML efetch) para verificar afirmaciones de un ensayo clínico."""
    url = f"{E}efetch.fcgi?db=pubmed&id={pmid}&retmode=xml"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            xml_data = resp.read()
    except Exception as e:
        print(f"Error al consultar PubMed para PMID {pmid}: {e}")
        return

    root = ET.fromstring(xml_data)
    title_el = root.find(".//ArticleTitle")
    title = "".join(title_el.itertext()).strip() if title_el is not None else "Sin título"
    journal_el = root.find(".//Journal/Title")
    journal = "".join(journal_el.itertext()).strip() if journal_el is not None else ""
    pubdate_el = root.find(".//JournalIssue/PubDate")
    pubdate = " ".join("".join(c.itertext()).strip() for c in pubdate_el) if pubdate_el is not None else ""

    authors = []
    for a in root.findall(".//AuthorList/Author"):
        ln = a.find("LastName")
        init = a.find("Initials")
        if ln is not None:
            authors.append("".join(ln.itertext()).strip() + (" " + "".join(init.itertext()).strip() if init is not None else ""))

    authors_str = ", ".join(authors[:4]) + (" et al." if len(authors) > 4 else "")
    print(f"=== PMID {pmid} ===")
    print(f"Título: {title}")
    print(f"Autores: {authors_str}")
    print(f"Revista: {journal} ({pubdate})\n")
    print("--- ABSTRACT / RESUMEN ESTRUCTURADO ---")

    abstract_texts = []
    for ab in root.findall(".//AbstractText"):
        lbl = ab.get("Label")
        txt = "".join(ab.itertext()).strip()
        if lbl:
            abstract_texts.append(f"**{lbl}:** {txt}")
        else:
            abstract_texts.append(txt)

    if abstract_texts:
        print("\n\n".join(abstract_texts))
    else:
        print("(No hay abstract disponible en el registro XML de PubMed)")


def _doi_limpio(s):
    """DOI tomado de un texto: admite paréntesis internos (Lancet: S0140-6736(22)01882-7) y quita
    los paréntesis de cierre o la puntuación final que no le pertenecen."""
    s = urllib.parse.unquote(s).rstrip(".,;")
    while s.endswith(")") and s.count(")") > s.count("("):
        s = s[:-1]
    return s


def comprobar_nota(ruta_nota):
    """Comprueba todas las referencias [^n] de un apunte markdown contra PubMed para detectar PMIDs alucinados o descalzados."""
    try:
        texto = open(ruta_nota, encoding="utf-8").read()
    except Exception as e:
        print(f"Error al abrir {ruta_nota}: {e}")
        return

    ref_pattern = re.compile(r"^\[\^(\d+)\]:\s+(.*)", re.MULTILINE)
    matches = ref_pattern.findall(texto)
    if not matches and re.search(r"^- \*\*\[\d+\]\*\* ", texto, re.M):
        e = comprobar_refs_manual(ruta_nota, texto)
        e += comprobar_enlaces_fuera_de_notas(re.sub(r"^- \*\*\[\d+\]\*\* .*$", "", texto, flags=re.M))   # las referencias ya se comprobaron
        print(f"\nResultado comprobación: {e} errores/descalces en total.")
        return
    if not matches:
        print(f"Sin referencias con formato [^n]: en {ruta_nota}; se revisan solo los enlaces a PubMed.")
        e = comprobar_enlaces_fuera_de_notas(texto)
        print(f"\nResultado comprobación: {e} errores/descalces en los enlaces.")
        return

    print(f"Comprobando {len(matches)} referencias en: {ruta_nota}\n")
    refs = []
    for n, line in matches:
        pmid_m = re.search(r"PMID:\s*\[(\d+)\]", line)
        pmid = pmid_m.group(1) if pmid_m else ""
        doi_m = re.search(r"\b(10\.\d{4,9}/[^\s\]]+)", line)
        doi = _doi_limpio(doi_m.group(1)) if doi_m else ""
        author_m = re.match(r"\*\*([A-Za-zÀ-ÿ\-]+)", line)
        first_author = author_m.group(1) if author_m else ""
        # el año va tras la revista en negrita ("**Revista**. 2023;"); si no, se busca en la línea
        # sin el título en cursiva, que puede traer años propios ("…, 1990-2019: …")
        year_m = re.search(r"\*\*\.?\s*((?:19|20)\d\d)\b", line) or \
            re.search(r"\b(19\d\d|20\d\d)\b", re.sub(r"(?<!\*)\*(?!\*)[^*]+(?<!\*)\*(?!\*)", " ", line))
        year = year_m.group(1) if year_m else ""
        refs.append({"n": n, "pmid": pmid, "doi": doi, "author": first_author, "year": year, "raw": line})

    pmids = [r["pmid"] for r in refs if r["pmid"]]
    resumen = {}
    for i in range(0, len(pmids), 100):
        resumen.update((pedir("esummary.fcgi", id=",".join(pmids[i:i + 100])).get("result") or {}))

    ok_count = 0
    error_count = 0
    sin_pmid = 0

    for r in refs:
        p = r["pmid"]
        n = r["n"]
        if not p:
            sin_pmid += 1
            print(f"  [{n}] · Sin PMID (libro, guía local o material docente)")
            continue
        doc = resumen.get(p)
        if not doc or "error" in doc:
            error_count += 1
            print(f"  [{n}] ✗ ERROR: PMID {p} no existe en PubMed! Cita: {r['raw'][:80]}...")
            continue
        authors = [a.get("name", "") for a in doc.get("authors", [])]
        pm_author = authors[0].split()[0] if authors else ""
        pm_title = doc.get("title", "")
        pm_year = doc.get("pubdate", "").split()[0]
        articleids = {item.get("idtype"): item.get("value") for item in doc.get("articleids", [])}
        pm_doi = articleids.get("doi", "")

        author_ok = sin_tildes(r["author"]) in sin_tildes(pm_author) or sin_tildes(pm_author) in sin_tildes(r["author"])
        doi_ok = not (r["doi"] and pm_doi) or r["doi"].rstrip(".").lower() == pm_doi.lower()
        # el año de la nota puede ser el de la versión en línea: se acepta ±1
        year_ok = not (r["year"] and pm_year[:4].isdigit()) or abs(int(r["year"]) - int(pm_year[:4])) <= 1

        if author_ok and doi_ok and year_ok:
            ok_count += 1
            print(f"  [{n}] ✓ OK: PMID {p} -> {pm_author} ({pm_year}): {pm_title[:55]}...")
        else:
            error_count += 1
            motivos = []
            if not author_ok:
                motivos.append(f"autor «{r['author']}» ≠ «{pm_author}»")
            if not doi_ok:
                motivos.append(f"DOI {r['doi']} ≠ {pm_doi}")
            if not year_ok:
                motivos.append(f"año {r['year']} ≠ {pm_year}")
            print(f"  [{n}] ✗ DESCALCE PMID {p}: {'; '.join(motivos)} ({pm_title[:45]})")

    error_count += comprobar_enlaces_fuera_de_notas(texto)
    print(f"\nResultado comprobación: {ok_count} correctos, {error_count} errores/descalces, {sin_pmid} sin PMID.")


def _nombre_pdf():
    """Carga nombre_pdf.py (misma carpeta) para reutilizar su identificación de PDF por DOI/PMID/título."""
    import importlib.util, os
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nombre_pdf.py")
    spec = importlib.util.spec_from_file_location("nombre_pdf", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _pags(p):
    """«431-3», «431–433», «e22-e24» → (prefijo, inicio, fin) con el final completado; None si no hay números."""
    m = re.match(r"^\s*([A-Za-z]*)(\d+)(?:\s*[-–]\s*[A-Za-z]*(\d+))?", p or "")
    if not m:
        return None
    ini, fin = m.group(2), m.group(3) or m.group(2)
    if len(fin) < len(ini):
        fin = ini[:len(ini) - len(fin)] + fin
    return (m.group(1), int(ini), int(fin))


def _campos_cita(linea):
    """Año, volumen, número y páginas de una cita «… Revista* 2019; 124(2): e22–e24. DOI: …»."""
    m = re.search(r"(\d{4});\s*(\d+)(?:\(([^)]*)\))?:\s*([A-Za-z]*\d+(?:\s*[-–]\s*[A-Za-z]*\d+)?)", linea)
    return dict(anio=m.group(1), vol=m.group(2), num=m.group(3) or "", pag=m.group(4)) if m else {}


def _ref_manual(np, nota, n, linea):
    """Compara la cita **[n]** con el artículo real. Devuelve (estado, mensaje): ok · mal · sin verificar · omitida."""
    import os
    cola = linea.find(" ↗ ")
    cita = linea if cola < 0 else linea[:cola]
    doi_m = re.search(r"DOI:\s*\[([^\]]+)\]", cita)
    doi = np.limpiar_doi(doi_m.group(1)) if doi_m else ""
    pdf_m = re.search(r"\[\[([^\]|#]+\.pdf)", linea, re.I)
    ruta_pdf = _buscar_en_vault(os.path.dirname(os.path.abspath(nota)), unicodedata.normalize("NFC", pdf_m.group(1)).strip()) if pdf_m else ""
    if pdf_m and not ruta_pdf:
        ruta_pdf = _buscar_en_vault(os.path.dirname(os.path.abspath(nota)), os.path.basename(pdf_m.group(1)))
    if not doi and not ruta_pdf:
        return "omitida", "sin DOI ni PDF (libro, diapositivas, guía local)"
    citado = None
    if doi:
        _, citado = np.resolver_doi(doi)
    real, base = citado, "DOI"
    if ruta_pdf:
        txt = np.texto_pdf(ruta_pdf)
        pw = set(np.palabras_norm(txt))
        prueba = ""
        if citado:                                    # ¿el PDF es el artículo del DOI citado?
            if txt and np.cobertura(citado["titulo"], pw) >= 0.6:
                prueba = "PDF = artículo del DOI citado"
            elif np.cobertura(citado["titulo"], set(np.palabras_norm(_pdf_texto(ruta_pdf)))) >= 0.6:
                prueba = "PDF = artículo del DOI citado; el título figura en el texto completo del PDF"
            else:
                tm = np.titulo_metadato(ruta_pdf)
                if tm and np.similar(tm, citado["titulo"]):
                    prueba = "PDF = artículo del DOI citado; confirmado por el título de los metadatos del PDF (sin texto en las primeras páginas)"
        if prueba:
            real, base = citado, prueba
        else:
            _, real, _, _ = np.identificar(ruta_pdf, txt, None, None)
            base = "PDF identificado por su propio DOI/PMID/título"
            if not real:
                if citado:                              # sin PDF identificable: ¿al menos el DOI corresponde a la cita?
                    ap_c = np.sin_tildes(np.apellido_pubmed(citado.get("autor", ""))).lower()
                    ini_c = re.sub(r"[^a-z0-9]", "", np.sin_tildes(re.sub(r"^- \*\*\[\d+\]\*\*\s*", "", cita)).lower())
                    if ap_c and not ini_c.startswith(re.sub(r"[^a-z0-9]", "", ap_c)):
                        return "mal", (f"el DOI citado {doi} es otro artículo («{citado['titulo'][:60]}», {citado['autor']}) y no el de la cita; "
                                       f"el PDF «{os.path.basename(ruta_pdf)[:50]}» no se pudo identificar para dar el dato correcto")
                dice = f"el DOI citado {doi} " + (f"resuelve a «{citado['titulo'][:60]}», que no figura en el PDF" if citado else "no existe")
                return "sin verificar", f"{dice}; el PDF «{os.path.basename(ruta_pdf)[:50]}» no se pudo identificar (sin DOI/PMID en el texto o escaneado)"
    if not real:
        return "mal", f"el DOI citado {doi} no existe (404) y la referencia no enlaza a ningún PDF"
    motivos = []
    if doi and real.get("doi") and doi != real["doi"].lower():
        motivos.append(f"DOI citado {doi} ≠ {real['doi']}" + (f" (el DOI citado es otro artículo: «{citado['titulo'][:50]}»)" if citado else " (el DOI citado no existe)"))
    ap = np.sin_tildes(np.apellido_pubmed(real.get("autor", ""))).lower()
    ini = re.sub(r"[^a-z0-9 ]", "", np.sin_tildes(re.sub(r"^- \*\*\[\d+\]\*\*\s*", "", cita)).lower())
    if ap and not ini.replace(" ", "").startswith(re.sub(r"[^a-z0-9]", "", ap)):
        motivos.append(f"primer autor «{real['autor']}» no abre la cita")
    c = _campos_cita(cita)
    if c:
        anios = {a for a in (real.get("anio"), real.get("anio_online")) if a}
        if anios and not any(abs(int(c["anio"]) - int(a)) <= 1 for a in anios):
            motivos.append(f"año {c['anio']} ≠ {'/'.join(sorted(anios))}")
        vol_real = (re.match(r"\d+", str(real.get("vol", ""))) or [None])[0]
        if vol_real and c["vol"] != vol_real:
            motivos.append(f"volumen {c['vol']} ≠ {real['vol']}")
        pc, pr = _pags(c["pag"]), _pags(real.get("pag", ""))
        if pc and pr and (pc[1], pc[2]) != (pr[1], pr[2]):
            motivos.append(f"páginas {c['pag']} ≠ {real['pag']}")
    pm_m = re.search(r"PMID:\s*\[?(\d{5,9})", cita)
    if pm_m and real.get("doi"):                      # el PMID citado debe ser el mismo artículo que el DOI/PDF
        _, pm = np.pm_resumen(pm_m.group(1))
        if not pm:
            motivos.append(f"PMID citado {pm_m.group(1)} no existe en PubMed")
        elif pm.get("doi") and pm["doi"].lower() != real["doi"].lower():
            motivos.append(f"PMID citado {pm_m.group(1)} es otro artículo («{pm['titulo'][:50]}», {pm['autor']})")
    resumen = f"{real.get('autor','')} {real.get('anio','')}, {(real.get('revistas') or [''])[0]} {real.get('vol','')}" + (f"({real['num']})" if real.get("num") else "") + f": {real.get('pag','')} · DOI {real.get('doi','')}"
    if motivos:
        return "mal", "; ".join(motivos) + f"  → artículo real: {resumen}"
    return "ok", f"{resumen} ({base})"


def comprobar_refs_manual(ruta_nota, texto):
    """Referencias «- **[n]** … ↗ [[archivo.pdf]] ^refN» (manuales docentes): compara cada cita con su PDF."""
    np = _nombre_pdf()
    refs = re.findall(r"^- \*\*\[(\d+)\]\*\* (.*)$", texto, re.M)
    print(f"Comprobando {len(refs)} referencias [n] contra el PDF enlazado (o el DOI) en: {ruta_nota}\n")
    ok = mal = sv = om = 0
    for n, linea in refs:
        est, msg = _ref_manual(np, ruta_nota, n, linea)
        if est == "ok":
            ok += 1; print(f"  [{n}] ✓ OK: {msg}")
        elif est == "mal":
            mal += 1; print(f"  [{n}] ✗ DESCALCE: {msg}")
        elif est == "sin verificar":
            sv += 1; print(f"  [{n}] ? SIN VERIFICAR: {msg}")
        else:
            om += 1; print(f"  [{n}] · {msg}")
    print(f"\nResultado comprobación (referencias [n]): {ok} correctas, {mal} errores/descalces, {sv} sin verificar, {om} sin DOI ni PDF.")
    return mal


def comprobar_enlaces_fuera_de_notas(texto):
    """Revisa los PMID que aparecen fuera de las notas al pie (ficha, cuerpo, callouts): que existan y que
    correspondan al «Autor et al.» que los precede en la misma línea y al DOI que los acompaña.
    Devuelve el número de errores."""
    lineas = [(i + 1, l) for i, l in enumerate(texto.split("\n")) if not re.match(r"^\[\^\d+\]:", l)]
    pat = re.compile(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)|PMID:?\s*\[?(\d{6,9})")
    usos = []
    for nl, l in lineas:
        for m in pat.finditer(l):
            pmid = m.group(1) or m.group(2)
            antes = l[:m.start()]
            autores = re.findall(r"([A-ZÀ-Ý][\w\-]+(?:[ -][A-ZÀ-Ý][\w\-]+)?)\s+(?:et al\.|y col\.|and colleagues)", antes)
            despues = l[m.end():m.end() + 200]
            doi_m = re.search(r"doi\.org/(10\.\d{4,9}/[^\s\]]+)", despues)
            usos.append((nl, pmid, autores[-1] if autores else "", _doi_limpio(doi_m.group(1)) if doi_m else ""))
    if not usos:
        return 0
    pmids = sorted({u[1] for u in usos})
    resumen = {}
    for i in range(0, len(pmids), 100):
        resumen.update((pedir("esummary.fcgi", id=",".join(pmids[i:i + 100])).get("result") or {}))
    print(f"\nEnlaces a PubMed fuera de las notas al pie: {len(usos)}")
    errores = 0
    for nl, pmid, autor, doi in usos:
        doc = resumen.get(pmid)
        if not doc or "error" in doc:
            errores += 1
            print(f"  línea {nl} ✗ PMID {pmid} no existe en PubMed")
            continue
        aut = [a.get("name", "") for a in doc.get("authors", [])]
        pm_author = aut[0].split()[0] if aut else ""
        pm_doi = {x.get("idtype"): x.get("value") for x in doc.get("articleids", [])}.get("doi", "")
        motivos = []
        if autor and not (sin_tildes(autor.split()[-1]) in sin_tildes(pm_author) or sin_tildes(pm_author) in sin_tildes(autor)):
            motivos.append(f"autor «{autor}» ≠ «{pm_author}»")
        if doi and pm_doi and doi.rstrip(".").lower() != pm_doi.lower():
            motivos.append(f"DOI {doi} ≠ {pm_doi}")
        if motivos:
            errores += 1
            print(f"  línea {nl} ✗ DESCALCE PMID {pmid}: {'; '.join(motivos)} ({doc.get('title', '')[:50]})")
        elif not autor and not doi:
            print(f"  línea {nl} · PMID {pmid} sin autor ni DOI al lado para comparar: {pm_author}, {doc.get('title', '')[:50]}")
        else:
            print(f"  línea {nl} ✓ PMID {pmid} -> {pm_author}")
    return errores


# ---------------------------------------------------------------------------
# --cifras: cada cifra de la nota debe aparecer en alguna fuente que la línea cita
# ---------------------------------------------------------------------------
def abstract_texto(pmid):
    """Título + abstract de PubMed como texto plano ("" si falla)."""
    url = f"{E}efetch.fcgi?db=pubmed&id={pmid}&retmode=xml"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
            root = ET.fromstring(r.read())
    except Exception:
        return ""
    partes = ["".join(e.itertext()) for e in root.iter() if e.tag in ("ArticleTitle", "AbstractText")]
    return "\n".join(partes)


def _pdf_texto(ruta):
    try:
        # orden de lectura, sin -layout: -layout mezcla las columnas y separa cifras que van juntas
        return subprocess.run(["pdftotext", "-enc", "UTF-8", ruta, "-"], capture_output=True, text=True, timeout=120).stdout
    except Exception:
        return ""


_MARCA = re.compile(r"\[\d{1,3}:\d\d(?::\d\d)?\](?:\s*[–-]\s*\[?\d{1,3}:\d\d\]?)?")
_NUM = re.compile(r"(?<![\w.,/])(\d{1,3}(?:\.\d{3})+(?![\d,])|\d+(?:,\d+)?|\d+\.\d+)(?![\w/])")


def _numeros_nota(linea):
    """Cifras de una línea del apunte (decimal con coma; miles con punto). Omite años, citas, láminas, secciones,
    clases de recomendación, enteros menores de 11 y lo que está dentro de enlaces o rutas."""
    t = re.sub(r"\[\^\d+\]|\(https?://(?:[^()\s]|\([^()\s]*\))*\)|\[\[[^\]]*\]\]|!\[[^\]]*\]\([^)]*\)", " ", linea)
    t = _MARCA.sub(" ", t)                                            # marcas [mm:ss] de la transcripción
    t = re.sub(r"(?i)(l[aá]mina|secci[oó]n|tabla|figura|fase|nivel|COR|LOE|clase|pilar|paso|ref)\s*[\w.]+", " ", t)
    t = re.sub(r"#[0-9a-fA-F]{3,8}\b", " ", t)                        # colores de Mermaid
    t = re.sub(r"(?i)\b(?:PMID|PMCID|PMC|NCT|ISRCTN)\s*:?\s*\[?\s*(?:PMC)?\d+\]?", " ", t)   # identificadores de la ficha
    t = re.sub(r"\b10\.\d{4,9}/\S+", " ", t)                          # DOI
    t = re.sub(r"(\d{1,3})\.000 millones", r"\1 billion", t)          # 14.000 millones = 14 billion
    out = []
    for m in _NUM.finditer(t):
        x = m.group(1)
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", x):
            v, dec = float(x.replace(".", "")), 0
        else:
            v, dec = float(x.replace(",", ".")), len(x.split(",")[1]) if "," in x else (len(x.split(".")[1]) if "." in x else 0)
        if dec == 0 and (v < 11 or 1900 <= v <= 2100):
            continue
        out.append((x, v, dec))
    return out


def _es_nota_laminas(ruta):
    """Nota de láminas de una clase (`tipo: laminas-clase`, laminas_video.py --formato webp)."""
    if not ruta.lower().endswith(".md"):
        return False
    with open(ruta, encoding="utf-8", errors="ignore") as fp:
        return bool(re.search(r"^tipo:\s*[\"']?laminas-clase[\"']?\s*$", fp.read(1500), re.M))


def _texto_nota_laminas(ruta):
    """Solo el OCR de las láminas (los callouts «Texto de la lámina»): los minutos, los números de lámina y las propiedades de la
    nota no son cifras de la clase y validarían cualquier número."""
    t = open(ruta, encoding="utf-8", errors="ignore").read()
    out = []
    for bloque in re.findall(r"^> \[!quote\][^\n]*\n((?:> [^\n]*\n?)*)", t, flags=re.M):
        out += [re.sub(r"\\([#>*+\-.)])", r"\1", l[2:]) for l in bloque.splitlines()]
    return "\n".join(out)


def _numeros_fuente(texto):
    """Lista de (posición, valor) de las cifras de una fuente, normalizadas a punto decimal y sin separador de miles."""
    t = texto.replace("·", ".").replace("\u2009", " ").replace("\u202f", " ")
    t = re.sub(r"(\d),(\d{3})(?!\d)", r"\1\2", t)          # 1,151 → 1151
    t = re.sub(r"(\d)[ \u00a0](\d{3})(?!\d)", r"\1\2", t)   # 17 398 → 17398
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)                    # decimales con coma (fuentes en español)
    t = re.sub(r"(?<![\d.])\.(\d)", r"0.\1", t)                 # P = .03 → 0.03
    return [(m.start(), float(m.group())) for m in re.finditer(r"\d+(?:\.\d+)?", t)]


def _coincide(v, dec, s):
    # «3,015» con tres decimales puede ser el separador de miles en inglés (3015): vale cualquiera de las dos lecturas
    if dec == 3 and v >= 1 and s == round(v * 1000):
        return True
    return (abs(s - v) < 0.5 or int(s) == v) if dec == 0 else round(s, dec) == round(v, dec)


def _faltan(nums, fuentes, ventana=800):
    """Cifras de la línea que no aparecen en las fuentes. Si la línea tiene 2 o más cifras, cada una debe aparecer
    a menos de `ventana` caracteres (≈ un párrafo) de otra cifra de la misma línea en la misma fuente (las cifras de una afirmación
    van juntas: un RR con su IC, un porcentaje por rama). Así no basta con que el número exista en algún lugar."""
    faltan = []
    for k, (x, v, d) in enumerate(nums):
        otras = [n for j, n in enumerate(nums) if j != k]
        ok = False
        for lista in fuentes:
            pos = [p for p, s in lista if _coincide(v, d, s)]
            if not pos:
                continue
            if not otras:
                ok = True
                break
            cerca = [p for p, s in lista if any(_coincide(ov, od, s) for _, ov, od in otras)]
            if any(abs(p - q) <= ventana for p in pos for q in cerca):
                ok = True
                break
        if not ok:
            faltan.append(x)
    return faltan


def _buscar_en_vault(desde, nombre):
    """Resuelve [[archivo.pdf]] como Obsidian: si no está junto a la nota, busca por nombre en todo el vault
    (la carpeta que contiene .obsidian). Devuelve la primera coincidencia o ""."""
    import os
    raiz = desde
    while raiz != os.path.dirname(raiz) and not os.path.isdir(os.path.join(raiz, ".obsidian")):
        raiz = os.path.dirname(raiz)
    if not os.path.isdir(os.path.join(raiz, ".obsidian")):
        return ""
    if "/" in nombre:
        ruta = os.path.join(raiz, nombre)
        return ruta if os.path.exists(ruta) else ""
    for r, ds, fs in os.walk(raiz):
        ds[:] = [d for d in ds if not d.startswith(".")]
        if nombre in fs:
            return os.path.join(r, nombre)
    return ""



LARGO_MAX = 1 / 3   # plantilla por secciones v15 (Anexo A.1): el cuerpo condensa el documento


def largo_cuerpo(texto, ruta_pdf):
    """Plantilla por secciones v15: tamaño del cuerpo (desde «## 2.», sin comentarios, imágenes ni callouts de
    transcripción o contenido) frente al texto del PDF hasta su bibliografía, con los enlaces contados por su texto visible. Devuelve (cuerpo, pdf)
    en bytes."""
    m = re.search(r"^## 2\. ", texto, re.M)
    cuerpo = texto[m.start():] if m else ""
    cuerpo = re.sub(r"%%.*?%%", "", cuerpo, flags=re.S)
    # Los enlaces cuentan por su texto visible: si no, enlazar_conceptos.py (que corre después) agrandaría el cuerpo.
    cuerpo = re.sub(r"(?<!!)\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", cuerpo)
    cuerpo = re.sub(r"(?<!!)\[\[([^\]|]*)\]\]", r"\1", cuerpo)
    lineas, en_callout = [], False
    for l in cuerpo.splitlines():
        if re.match(r"^> \[!(abstract|note)\]-", l):
            en_callout = True
            continue
        if en_callout and l.startswith(">"):
            continue
        en_callout = False
        if re.match(r"^\s*!\[\[", l):
            continue
        lineas.append(l)
    pdf = _pdf_texto(ruta_pdf)
    corte = [m.start() for m in re.finditer(r"(?im)^\s*(references|referencias|bibliography|bibliografía)\s*$", pdf)]
    if corte and corte[-1] > len(pdf) * 0.4:
        pdf = pdf[:corte[-1]]
    return len("\n".join(lineas).encode()), len(pdf.encode())


def comprobar_cifras(ruta_nota, extras, carpeta_textos="/tmp/texto_completo"):
    import glob, os
    texto = open(ruta_nota, encoding="utf-8").read()
    base = os.path.dirname(os.path.abspath(ruta_nota))
    # Apunte de artículo: todo el texto sale del PDF del artículo. Sin --extra, se usa el de la propiedad pdf, y las
    # líneas sin cita no se listan aparte (en la plantilla v14 son todas).
    fm = re.match(r"\A---\n(.*?)\n---\n", texto, re.S)
    es_articulo = bool(fm and re.search(r'^tipo:\s*"?articulo"?\s*$', fm.group(1), re.M))
    if es_articulo and not extras:
        m = re.search(r'^pdf:\s*"?\[\[([^\]|#]+\.pdf)', fm.group(1), re.M)
        if m:
            ruta_pdf = os.path.join(base, m.group(1))
            if not os.path.exists(ruta_pdf):
                ruta_pdf = _buscar_en_vault(base, m.group(1))
            if ruta_pdf and os.path.exists(ruta_pdf):
                extras = [ruta_pdf]
    defs = dict(re.findall(r"^\[\^(\d+)\]:\s+(.*)$", texto, re.M))
    # formato B (estándar del vault desde 2026-12-20): «**[N]** referencia ^refN» y cita \[[[#^refN|N]]\]
    defs.update(re.findall(r"^\*\*\[(\d+)\]\*\*\s+(.*)$", texto, re.M))
    fuentes, origen = {}, {}
    for n, linea in defs.items():
        partes, tipos = [], []
        for pdf in re.findall(r"\[\[([^\]|#]+\.pdf)", linea):
            ruta = os.path.join(base, pdf)
            if not os.path.exists(ruta):
                ruta = _buscar_en_vault(base, pdf)
            if ruta and os.path.exists(ruta):
                partes.append(_pdf_texto(ruta)); tipos.append("PDF local")
        pm = re.search(r"PMID:\s*\[(\d+)\]", linea)
        if pm:
            for txt in glob.glob(os.path.join(carpeta_textos, f"*-{pm.group(1)}", "articulo.txt")):
                partes.append(open(txt, encoding="utf-8", errors="ignore").read()); tipos.append("texto completo")
            if not partes:
                a = abstract_texto(pm.group(1))
                if a:
                    partes.append(a); tipos.append("solo abstract")
        fuentes[n] = [_numeros_fuente(t) for t in partes]
        origen[n] = ", ".join(tipos) or "sin texto"
    # --extra: las láminas (PDF) valen solo en las líneas que citan una lámina; la transcripción, solo en las que citan
    # [mm:ss]. Las marcas de tiempo se quitan de la transcripción: si no, sus segundos (00–59) validan cualquier número.
    # También los enlaces [[…]] (el reproductor ![[…mp3]]): los números de la ruta del audio no son cifras del docente.
    laminas = [_numeros_fuente(_pdf_texto(e)) for e in extras if e.lower().endswith(".pdf")] \
        + [_numeros_fuente(_texto_nota_laminas(e)) for e in extras if _es_nota_laminas(e)]
    audio = [_numeros_fuente(_MARCA.sub(" ", re.sub(r"!?\[\[[^\]]*\]\]", " ", re.sub(r"\A---\n.*?\n---\n", "", open(e, encoding="utf-8", errors="ignore").read(), flags=re.S))))
             for e in extras if not e.lower().endswith(".pdf") and not _es_nota_laminas(e)]
    extra_nums = laminas + audio
    todas = [l for ls in fuentes.values() for l in ls] + extra_nums
    def de_la_clase(linea):
        return (laminas if re.search(r"(?i)l[aá]minas? \d", linea) else []) + (audio if _MARCA.search(linea) else [])
    print(f"Fuentes de {ruta_nota}:")
    for n in sorted(defs, key=int):
        print(f"  [^{n}] {origen[n]}")
    if extras and es_articulo:
        print(f"  extras: {', '.join(os.path.basename(e) for e in extras)} (el PDF del artículo, para las líneas sin cita)")
    elif extras:
        print(f"  extras: {', '.join(os.path.basename(e) for e in extras)} (el PDF o la nota de láminas, en líneas que citan una lámina; "
              "la transcripción, en líneas con [mm:ss])")
    elif es_articulo:
        print("  AVISO: no se encontró el PDF de la propiedad pdf; pasar el PDF con --extra.")
    cuerpo = texto.split("\n## ")
    en_codigo, hallazgos, revisadas = False, 0, 0
    sin_cita = []          # líneas de texto con cifras, sin cita propia ni heredada
    ultima = []            # citas de la última línea citada del bloque (viñeta madre, párrafo)
    fin_fm = fm.group(0).count("\n") if fm else 0   # las propiedades (DOI, PMID, páginas) no son cifras del texto
    for i, linea in enumerate(texto.splitlines(), 1):
        if i <= fin_fm:
            continue
        if linea.startswith("```"):
            en_codigo = not en_codigo
            continue
        if not linea.strip() or linea.lstrip("> ").startswith("#"):
            ultima = []    # un bloque termina en una línea vacía o un encabezado
            continue
        if re.match(r"^\[\^\d+\]:|^\*\*\[\d+\]\*\*", linea) or linea.startswith(("---", "titulo:", "aliases:", "fecha")):
            continue
        citas = re.findall(r"\[\^(\d+)\]", linea) + re.findall(r"#\^ref(\d+)\|", linea)
        if citas and not en_codigo:
            ultima = citas
        nums = _numeros_nota(linea)
        if not nums:
            continue
        revisadas += 1
        if citas and not en_codigo:
            # formato B: sin «Lámina N» ni [mm:ss] en el texto, los --extra valen también en las líneas citadas
            conj = [l for c in citas for l in fuentes.get(c, [])] + (de_la_clase(linea) or extra_nums)
            donde = "fuentes citadas " + ",".join(citas)
        elif ultima and not en_codigo:
            # sub-viñeta o línea siguiente de la misma afirmación: hereda la cita de su bloque
            conj = [l for c in ultima for l in fuentes.get(c, [])] + (de_la_clase(linea) or extra_nums)
            donde = "cita heredada " + ",".join(ultima)
        elif en_codigo:
            conj, donde = todas, "diagrama: todas las fuentes"
        elif de_la_clase(linea):
            # cita a la clase: [mm:ss] de la transcripción o «Lámina N»
            conj, donde = de_la_clase(linea), "cita a la clase (lámina o audio)"
        else:
            # sin cita: solo valen la lámina y la transcripción (--extra); si no hay extras, todas las fuentes
            conj, donde = (extra_nums or todas), ("sin cita: solo los --extra" if extra_nums else "sin cita: todas las fuentes")
            sin_cita.append(i)
        # la proximidad se exige entre cifras de la misma oración o celda de tabla, no de toda la línea
        faltan = [x for fr in re.split(r"\||;|\.\s+(?=[A-ZÁÉÍÓÚ*(])", linea)
                  for x in _faltan(_numeros_nota(fr), conj)]
        if faltan:
            hallazgos += 1
            print(f"\n  L{i} [{donde}] no encontradas: {', '.join(faltan)}\n     {linea.strip()[:160]}")
    print(f"\nResultado cifras: {revisadas} líneas con cifras; {hallazgos} con cifras que no aparecen en sus fuentes.")
    if es_articulo:
        print("Cada hallazgo se revisa en el PDF: un cálculo propio se rotula [Síntesis propia], una cifra mal copiada se\n"
              "corrige y una que no está en el PDF se quita.")
        if re.search(r'^version_plantilla:\s*15\s*$', fm.group(1), re.M) and extras:
            c, p = largo_cuerpo(texto, extras[0])
            if p:
                pct = 100 * c / p
                estado = "cumple" if c <= p * LARGO_MAX else "AVISO: supera el máximo; condensar el cuerpo (Anexo A.1)"
                print(f"\nLargo (v15): cuerpo {c / 1000:.1f} KB = {pct:.0f} % del texto del PDF sin bibliografía "
                      f"({p / 1000:.1f} KB); máximo {100 * LARGO_MAX:.0f} %: {estado}.")
        return
    if sin_cita:
        print(f"Líneas con cifras sin cita propia ni heredada ({len(sin_cita)}): " + ", ".join(f"L{n}" for n in sin_cita))
        print("  Si la cifra viene de un ensayo o una guía, citarlo en la línea; si es de la clase, citar la lámina o [mm:ss].")
    print("Cada hallazgo se revisa a mano: puede ser un cálculo propio (decirlo en el texto), una cifra de la lámina\n"
          "(agregar --extra CLASE.pdf) o una cifra sin fuente (corregir o quitar).")


MESES = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
IDIOMAS = {"eng": "en", "spa": "es", "fre": "fr", "ger": "de", "por": "pt", "ita": "it"}


def _leer_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (vault-apuntes)"})
    for intento in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception:
            time.sleep(1.5 * (intento + 1))
    return None


def _fecha_xml(el):
    """AAAA-MM-DD solo si el registro trae el día; si no, vacío (procedimiento de artículo, punto 9)."""
    if el is None:
        return ""
    y, m, d = (el.findtext(k) or "" for k in ("Year", "Month", "Day"))
    m = MESES.get(m[:3], m) if m and not m.isdigit() else m
    return f"{y}-{int(m):02d}-{int(d):02d}" if y and str(m).isdigit() and d.isdigit() else ""


def _fecha_cr(parte):
    dp = ((parte or {}).get("date-parts") or [[]])[0]
    return f"{dp[0]}-{dp[1]:02d}-{dp[2]:02d}" if len(dp) == 3 else ""


def _paginas(pgn):
    """MedlinePgn abreviado (1276-82) → completo (1276-1282)."""
    m = re.fullmatch(r"(\d+)-(\d+)", pgn or "")
    if m and len(m.group(2)) < len(m.group(1)):
        return f"{m.group(1)}-{m.group(1)[:len(m.group(1)) - len(m.group(2))]}{m.group(2)}"
    return pgn or ""


def metadatos(ident):
    """Propiedades del propio artículo (no de sus referencias), de PubMed y Crossref, en formato YAML."""
    ident = ident.strip()
    pmid, doi = (ident, "") if re.fullmatch(r"\d{5,9}", ident) else ("", _doi_limpio(
        re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", ident, flags=re.I)))
    if doi and not pmid:
        ids = buscar(f'"{doi}"[aid]')
        pmid = ids[0] if len(ids) == 1 else ""
    f, avisos = {}, []
    if pmid:
        x = _leer_url(f"{E}efetch.fcgi?db=pubmed&id={pmid}&retmode=xml&tool=vault-apuntes")
        raiz = ET.fromstring(x) if x else None
        art = raiz.find(".//MedlineCitation/Article") if raiz is not None else None
        if art is None:
            avisos.append(f"PubMed no devolvió el registro del PMID {pmid}.")
        else:
            txt = lambda ruta: "".join(art.find(ruta).itertext()).strip() if art.find(ruta) is not None else ""
            f["titulo"] = txt("ArticleTitle").rstrip(".")
            autores, grupos = [], []
            for a in art.findall("AuthorList/Author"):
                if a.findtext("CollectiveName"):
                    grupos.append("".join(a.find("CollectiveName").itertext()).strip())
                elif a.findtext("LastName"):
                    autores.append(a.findtext("LastName") + (", " + a.findtext("ForeName") if a.findtext("ForeName") else ""))
            f["autores"], f["grupo"] = autores, "; ".join(grupos)
            f["primer_autor"] = autores[0].split(",")[0] if autores else ""
            f["revista_abrev"] = txt("Journal/ISOAbbreviation") or (raiz.findtext(".//MedlineJournalInfo/MedlineTA") or "")
            ji = art.find("Journal/JournalIssue")
            pub = ji.find("PubDate") if ji is not None else None
            f["año"] = (pub.findtext("Year") if pub is not None else "") or ""
            f["volumen"], f["numero"] = (ji.findtext("Volume") or "", ji.findtext("Issue") or "") if ji is not None else ("", "")
            f["paginas"] = _paginas(txt("Pagination/MedlinePgn"))
            f["fecha_publicacion"] = _fecha_xml(pub)
            f["fecha_publicacion_online"] = _fecha_xml(art.find('ArticleDate[@DateType="Electronic"]'))
            f["idioma"] = IDIOMAS.get(art.findtext("Language") or "", art.findtext("Language") or "")
            f["issn_pubmed"] = {t_.lower(): i.text for t_ in ("Print", "Electronic") for i in art.findall(f'Journal/ISSN[@IssnType="{t_}"]')}
            f["tipo_publicacion"] = sorted("".join(p.itertext()).strip() for p in art.findall("PublicationTypeList/PublicationType"))
            f["mesh"] = ["".join(d.itertext()).strip() for d in raiz.findall(".//MeshHeadingList/MeshHeading/DescriptorName")]
            ids = {i.get("IdType"): (i.text or "").strip() for i in raiz.findall(".//PubmedData/ArticleIdList/ArticleId")}
            doi = doi or ids.get("doi", "")
            f["pmc"] = ids.get("pmc", "")
    elif doi:
        avisos.append("PubMed no encontró el DOI (o encontró más de un artículo): pmid, mesh y tipo_publicacion quedan vacíos.")
    cr = {}
    if doi:
        x = _leer_url("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe=""))
        try:
            cr = json.loads(x.decode("utf-8")).get("message", {}) if x else {}
        except ValueError:
            cr = {}
        if not cr:
            avisos.append("Crossref no respondió o no tiene el DOI: revista e issn quedan como los da PubMed.")
    # ISSN impreso primero y electrónico después: Crossref (issn-type) y, lo que falte, PubMed; al final, los ISSN sin tipo de Crossref.
    tipos = {i.get("type"): i.get("value") for i in cr.get("issn-type", [])}
    issn = [tipos.get(t_) or f.get("issn_pubmed", {}).get(t_) for t_ in ("print", "electronic")]
    issn = [i for i in issn if i] + [i for i in cr.get("ISSN", []) if i not in issn]
    if len(issn) == 1:   # artículos antiguos: el registro trae un solo ISSN; la ficha de la revista en Crossref tiene los dos
        x = _leer_url("https://api.crossref.org/journals/" + issn[0])
        try:
            rev = {i.get("type"): i.get("value") for i in json.loads(x.decode("utf-8")).get("message", {}).get("issn-type", [])} if x else {}
        except ValueError:
            rev = {}
        if rev.get("print") and rev.get("electronic"):
            issn, tipos = [rev["print"], rev["electronic"]], rev
    issn_origen = "Crossref" if tipos and all(tipos.get(t_) for t_ in ("print", "electronic")) else "Crossref y PubMed" if tipos else "PubMed"
    fp_cr, fo_cr = _fecha_cr(cr.get("published-print")), _fecha_cr(cr.get("published-online"))
    if not f.get("fecha_publicacion") and fp_cr:
        f["fecha_publicacion"] = fp_cr
    if not f.get("fecha_publicacion_online") and fo_cr:
        f["fecha_publicacion_online"] = fo_cr
    for clave, de_cr in (("fecha_publicacion", fp_cr), ("fecha_publicacion_online", fo_cr)):
        if de_cr and f.get(clave) and de_cr != f[clave]:
            avisos.append(f"{clave}: PubMed {f[clave]} y Crossref {de_cr}; usar la que da el artículo.")
    for clave, ref in (("volumen", "volume"), ("numero", "issue")):
        if not f.get(clave) and cr.get(ref):
            f[clave] = cr[ref]
    if not f.get("paginas") and cr.get("page"):
        f["paginas"] = cr["page"]
    revista = (cr.get("container-title") or [""])[0]
    q = lambda v: json.dumps(v, ensure_ascii=False)
    print(f"Metadatos de {'PMID ' + pmid if pmid else ''}{' · ' if pmid and doi else ''}{'DOI ' + doi if doi else ''}"
          " (PubMed y Crossref). Se comprueban contra el PDF; una diferencia se informa en el mensaje final.")
    if not f and not cr:
        print("  Sin datos: revisar el identificador o la red (el script necesita acceso a internet).")
        return
    print(f"titulo: {q(f.get('titulo', (cr.get('title') or [''])[0]))}")
    print(f"autores: {q(f.get('autores', []))}")
    print(f"grupo: {f.get('grupo', '')}")
    print(f"primer_autor: {f.get('primer_autor', '')}")
    print(f"revista: {revista}{'' if revista else '   # Crossref no la dio: nombre completo de la revista en el PDF o en el NLM Catalog'}")
    print(f"revista_abrev: {f.get('revista_abrev', '')}")
    print(f"año: {f.get('año', '')}")
    print(f"volumen: {q(f.get('volumen', ''))}")
    print(f"numero: {q(f.get('numero', ''))}")
    print(f"paginas: {f.get('paginas', '')}")
    print(f"fecha_publicacion: {f.get('fecha_publicacion', '')}")
    print(f"fecha_publicacion_online: {f.get('fecha_publicacion_online', '')}")
    print(f"idioma: {f.get('idioma', '')}")
    print(f"doi: {doi}")
    print(f"pmid: {q(pmid) if pmid else ''}")
    print(f"issn: {q(issn)}   # impreso, electrónico ({issn_origen})")
    print(f"url: {'https://doi.org/' + doi if doi else ''}")
    print(f"tipo_publicacion: {q(f.get('tipo_publicacion', []))}")
    print(f"mesh: {q(f.get('mesh', []))}")
    if cr.get("reference-count"):
        print(f"# n_referencias: Crossref cuenta {cr['reference-count']}; el valor de la propiedad sale de la lista del PDF.")
    if f.get("pmc"):
        print(f"# texto completo gratuito: https://pmc.ncbi.nlm.nih.gov/articles/{f['pmc']}/")
    for a in avisos:
        print(f"AVISO: {a}")


def autoprueba():
    """Comprobaciones sin red del análisis de páginas y de citas del modo de referencias [n]."""
    pruebas = [
        (_pags("431-3"), ("", 431, 433), "páginas abreviadas"), (_pags("409–420"), ("", 409, 420), "rango con raya"),
        (_pags("e22-e24"), ("e", 22, 24), "páginas con prefijo"), (_pags("14-7"), ("", 14, 17), "final de una cifra"),
        (_pags("1079"), ("", 1079, 1079), "una página"), (_pags(""), None, "vacío"),
        (_campos_cita("*Br J Anaesth* 2020; 124(2): e22–e24. DOI: x"), dict(anio="2020", vol="124", num="2", pag="e22–e24"), "cita con número"),
        (_campos_cita("*Anaesthesia* 1988; 43(Suppl 1): 14–17."), dict(anio="1988", vol="43", num="Suppl 1", pag="14–17"), "suplemento"),
        (_campos_cita("Presentación docente, 2023."), {}, "sin volumen"),
    ]
    mal = [d for a, b, d in pruebas if a != b]
    for d in mal:
        print("  ✗", d)
    print(f"autoprueba: {len(pruebas) - len(mal)} comprobaciones correctas" + (f", {len(mal)} fallan" if mal else ""))
    sys.exit(1 if mal else 0)


def main():
    if "--autoprueba" in sys.argv:
        autoprueba()
    if "--cifras" in sys.argv:
        args = sys.argv[sys.argv.index("--cifras") + 1:]
        extras = [args[k + 1] for k, a in enumerate(args) if a == "--extra"]
        textos = args[args.index("--textos") + 1] if "--textos" in args else "/tmp/texto_completo"
        comprobar_cifras(args[0], extras, textos)
        return
    if "--comprobar-nota" in sys.argv:
        idx = sys.argv.index("--comprobar-nota")
        if idx + 1 < len(sys.argv):
            comprobar_nota(sys.argv[idx + 1])
            return
        else:
            print("Uso: python3 referencias.py --comprobar-nota RUTA_NOTA.md"); sys.exit(1)

    if "--metadatos" in sys.argv:
        idx = sys.argv.index("--metadatos")
        if idx + 1 < len(sys.argv):
            metadatos(sys.argv[idx + 1])
            return
        print("Uso: python3 referencias.py --metadatos PMID|DOI"); sys.exit(1)

    if "--abstract" in sys.argv or "--resumen" in sys.argv:
        flag = "--abstract" if "--abstract" in sys.argv else "--resumen"
        idx = sys.argv.index(flag)
        if idx + 1 < len(sys.argv):
            mostrar_abstract(sys.argv[idx + 1])
            return
        else:
            print(f"Uso: python3 referencias.py {flag} PMID"); sys.exit(1)

    args = [a for a in sys.argv[1:] if a not in ("--json", "--pdf", "--solo-extraer")]
    if not args:
        print(__doc__); sys.exit(1)
    if "--pdf" in sys.argv:
        lineas = desde_pdf(args[0])
        if "--solo-extraer" in sys.argv:
            print("\n".join(lineas)); return
    else:
        lineas = [l for l in open(args[0], encoding="utf-8") if l.strip()]
    refs = [leer(l) for l in lineas]
    for r in refs:
        r["pmid"], r["metodo"] = "", ""
        intentos = []
        if r["doi"]:
            intentos.append(("doi", f'"{r["doi"]}"[aid]'))
        if r["autor"] and r["año"] and r["vol"] and r["pag"]:
            intentos.append(("cita", f'{r["autor"]}[1au] AND {r["año"]}[dp] AND {r["vol"]}[vi] AND {r["pag"]}[pg]'))
        if r["titulo"]:
            intentos.append(("título", '"' + re.sub(r"[^\w\s-]", " ", r["titulo"]).strip() + '"[ti]'))
        if r["año"] and len(palabras(r["titulo"])) >= 3:
            intentos.append(("palabras del título", (f'{r["autor"]}[1au] AND ' if r["autor"] else "") + f'{r["año"]}[dp] AND '
                             + " AND ".join(w + "[ti]" for w in palabras(r["titulo"], 6))))
        r["probado"] = [m for m, _ in intentos]
        for metodo, term in intentos:
            ids = buscar(term)
            if len(ids) > 1 and metodo == "título" and r["autor"]:
                ids = buscar(term + f' AND {r["autor"]}[au]') or ids
            if len(ids) == 1 or (ids and metodo == "doi"):
                r["pmid"], r["metodo"] = ids[0], metodo
                break
            if len(ids) > 1:  # desempate: el único candidato que coincide con autor, año, volumen y página
                res = pedir("esummary.fcgi", id=",".join(ids)).get("result") or {}
                buenos = [i for i in ids if i in res and not comprobar(r, res[i])]
                if len(buenos) == 1:
                    r["pmid"], r["metodo"] = buenos[0], metodo + ", desempate"
                    break
                r.setdefault("candidatos", ids)
    pmids = [r["pmid"] for r in refs if r["pmid"]]
    resumen = {}
    for i in range(0, len(pmids), 100):
        resumen.update((pedir("esummary.fcgi", id=",".join(pmids[i:i + 100])).get("result") or {}))
    salida = []
    for r in refs:
        s = resumen.get(r["pmid"], {}) if r["pmid"] else {}
        ids = {a.get("idtype"): a.get("value") for a in s.get("articleids", [])}
        doi = r["doi"] or ids.get("doi", "")
        pmc = ids.get("pmc", "")
        if r["pmid"]:
            dif = comprobar(r, s)
            estado = f"ok ({r['metodo']})" if not dif else f"revisar ({r['metodo']}): " + "; ".join(dif)
            enl = [f"[PubMed](https://pubmed.ncbi.nlm.nih.gov/{r['pmid']}/)"]
            if doi:
                enl.append(f"[DOI](https://doi.org/{doi.replace('(', '%28').replace(')', '%29')})")
            if pmc:
                enl.append(f"[PMC](https://pmc.ncbi.nlm.nih.gov/articles/{pmc}/)")
            linea = "↗ " + " · ".join(enl) + f" ^ref{r['n']}"
            titulo = (s.get("title") or "")[:70]
        else:
            extra = f"; varios resultados: {','.join(r['candidatos'])}" if r.get("candidatos") else ""
            estado = f"sin resolver (probado: {', '.join(r['probado']) or 'nada: cita sin datos'}{extra})"
            linea = f"↗ (buscar a mano) ^ref{r['n']}"
            titulo = ""
        salida.append(dict(n=r["n"], estado=estado, pmid=r["pmid"], doi=doi, pmc=pmc, linea=linea, titulo_pubmed=titulo,
                           leido=dict(autor=r["autor"], año=r["año"], vol=r["vol"], pag=r["pag"])))
    if "--json" in sys.argv:
        print(json.dumps(salida, ensure_ascii=False, indent=1))
        return
    for x in salida:
        print(f"[{x['n']}] {x['estado']} | {x['linea']}" + (f" | {x['titulo_pubmed']}" if x["estado"].startswith("revisar") else ""))
    ok = sum(x["estado"].startswith("ok") for x in salida)
    print(f"— {ok}/{len(salida)} ok; {sum(x['estado'].startswith('revisar') for x in salida)} por revisar; "
          f"{sum(x['estado'].startswith('sin') for x in salida)} sin resolver.")


if __name__ == "__main__":
    main()
