"""Busca el texto completo de las fuentes de una nota (o de PMID, DOI o PMCID sueltos).

Uso: python3 -I "00 Sistema/Scripts/texto_completo.py" --nota "Conceptos/Nota.md" [--refs 1,4,10]
     python3 -I "00 Sistema/Scripts/texto_completo.py" 11283388 10.1212/WNL.0b013e3181b8b332 PMC5307946
     opciones: --salida DIR (por defecto /tmp/texto_completo) · --forzar (vuelve a buscar lo ya encontrado)
               --zotero DIR (carpeta de datos de Zotero; por defecto la de sus ajustes, o ~/Zotero)
               --sin-zotero (omite la búsqueda en Zotero local)
               --coleccion RUTA (colección de Zotero donde agregar; por defecto, con --nota,
                 "<zotero.coleccion_raiz de config.json>/<carpeta de la nota>")
               --sin-agregar-zotero (no agrega las referencias a Zotero)
               --institucional (última vía: baja el PDF con el acceso institucional configurado en config.json;
                 apagado por defecto; necesita ego-browser y la sesión iniciada, ver institucional.py)
  Necesita red (Europe PMC, OpenAlex): ejecutar fuera del sandbox.
  --nota lee la sección de referencias: notas al pie [^n]: … ^refn (formato actual) o cada **[n]** con
  su línea ↗ (PubMed, DOI, PMC) terminada en ^refn (formato anterior).

Para cada referencia, en este orden, hasta que una funciona:
 0. PDF del vault: si la línea de la referencia enlaza un PDF ([[archivo.pdf|…]]) que está en la carpeta de la
    nota o debajo de ella (lecturas del módulo), se usa ese.
 1. Identificadores: Europe PMC completa el PMID, el DOI y el PMCID que falten.
 2. Europe PMC: texto completo en XML, si el artículo está en su colección abierta (trae las tablas como texto).
 3. PDF de acceso abierto: los enlaces libres de OpenAlex y de Europe PMC. Cada uno se pide una vez y sin
    imitar un navegador; si la revista responde con una página en vez del PDF, se informa y se sigue.
 5. Zotero local: busca el DOI o el PMID en zotero.sqlite (solo lectura, sin tocar la base) y copia el PDF adjunto
    (desactivable con --sin-zotero).
Cada referencia queda en su propia carpeta, DIR/ref<n>-<id>/, con articulo.pdf o articulo.xml y articulo.txt
para leer. Si el PDF tiene menos páginas que el rango publicado (Europe PMC), avisa «PDF incompleto»
(p. ej., un escaneo que trae solo la primera página).
 5b. Acceso institucional (solo con --institucional): institucional.py abre el artículo en ego-browser por OpenAthens
    (la institución de config.json), baja el PDF con la sesión que el usuario inició una vez, lo verifica (DOI o título, páginas) y,
    tras la etapa 6, lo adjunta al ítem de Zotero y quita la etiqueta. Sin sesión, lo informa y no insiste.
 6. Agregar a Zotero (con --nota o --coleccion; desactivable con --sin-agregar-zotero): todas las referencias
    con PMID o DOI entran a la colección del apunte con zotero-cli (zotero-mcp-server, versión fijada en
    Scripts.md), sin duplicar (--if-exists file) y sin adjuntar PDF. Las que faltan (o con PDF incompleto) llevan la etiqueta
    pendiente-texto-completo, para bajarlas en Zotero con el acceso institucional («Buscar PDF disponible»);
    al volver a correr, la etapa 5 copia ese PDF y la etiqueta se quita. Requiere Zotero 10 abierto y la
    escritura local autorizada (zotero-mcp authorize-local). Si no, lo informa y deja la línea de
    identificadores para pegar a mano en «Agregar ítem por identificador».
"""
import html, json, os, re, shutil, sqlite3, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

DIR_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if DIR_SCRIPTS not in sys.path:
    sys.path.insert(0, DIR_SCRIPTS)
import institucional
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402

UA = "texto_completo.py (vault-apuntes)"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/"
OPENALEX = "https://api.openalex.org/works/"
MAX = 80 * 1024 * 1024
ARCHIVOS = ("articulo.pdf", "articulo.xml", "articulo.txt")
VAULT = os.path.dirname(os.path.dirname(DIR_SCRIPTS))
RAIZ_ZOTERO = cv.CFG["zotero"]["coleccion_raiz"] or "Apuntes"
ETIQUETA_PENDIENTE = "pendiente-texto-completo"
_ultimo = [0.0]
_ult_institucional = [0.0]
_sesion_vencida = [False]
_sesion_vigente = [False]   # se bajó un PDF con la sesión en este proceso


# --- red -------------------------------------------------------------------------------------------------
def pedir(url, timeout=30):
    """GET simple, sin cookies ni imitación de navegador. Devuelve (datos, tipo) o (None, motivo)."""
    espera = 0.2 - (time.time() - _ultimo[0])
    if espera > 0:
        time.sleep(espera)
    _ultimo[0] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            datos = r.read(MAX + 1)
            if len(datos) > MAX:
                return None, "archivo de más de 80 MB"
            return datos, r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}"
    except Exception as e:
        return None, type(e).__name__


def pedir_json(url):
    for intento in range(3):
        datos, tipo = pedir(url)
        if datos is not None:
            try:
                return json.loads(datos.decode("utf-8"))
            except ValueError:
                return {}
        if tipo in ("HTTP 404", "HTTP 400"):
            return {}
        time.sleep(1.5 * (intento + 1))
    return None  # sin respuesta: se informa como error de red


# --- identificadores ---------------------------------------------------------------------------------------
DOI_URL = r"doi\.org/((?:[^\s()<>\]]|\([^\s()<>]*\))+)"


def limpiar_doi(d):
    return urllib.parse.unquote(d).strip().rstrip(".,;").lower()


def leer_id(s):
    s = s.strip().rstrip(".,;")
    m = re.search(DOI_URL, s, re.I)
    if m:
        return {"doi": limpiar_doi(m.group(1))}
    s = re.sub(r"^doi:\s*", "", s, flags=re.I)
    m = re.search(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)", s)
    if m:
        return {"pmid": m.group(1)}
    if re.fullmatch(r"PMC\d+", s, re.I):
        return {"pmcid": s.upper()}
    if re.fullmatch(r"\d{1,9}", s):
        return {"pmid": s}
    if re.match(r"10\.\d{4,9}/\S+", s):
        return {"doi": limpiar_doi(s)}
    return None


def desde_nota(ruta):
    """Referencias de la nota: **[n]** cita, y debajo la línea ↗ con los enlaces, terminada en ^refn."""
    citas, refs = {}, []
    for linea in open(ruta, encoding="utf-8").read().splitlines():
        m = re.match(r"\[\^(\d+)\]:\s*(.*)", linea)
        if m:  # formato actual: nota al pie con la cita y sus enlaces en la misma línea
            cita = re.sub(r"\[\[[^\]|]*\|?([^\]]*)\]\]", r"\1", m.group(2))
            cita = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cita)
            r = {"n": m.group(1), "cita": re.sub(r"\s*\^ref\d+\s*$", "", cita.replace("*", ""))}
            if (x := re.search(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)", linea)):
                r["pmid"] = x.group(1)
            if (x := re.search(DOI_URL, linea, re.I)):
                r["doi"] = limpiar_doi(x.group(1))
            if (x := re.search(r"\b(PMC\d+)", linea, re.I)):
                r["pmcid"] = x.group(1).upper()
            if (x := re.search(r"\[\[([^\]|#]+\.pdf)", linea, re.I)):
                r["pdf_vault"] = buscar_en_carpeta(os.path.dirname(os.path.abspath(ruta)), x.group(1))
            refs.append(r)
            continue
        m = re.match(r"\*\*\[(\d+)\]\*\*\s*(.*)", linea)
        if m:
            citas[m.group(1)] = m.group(2)
        m = re.search(r"\^ref(\d+)\s*$", linea)
        if m and "↗" in linea:
            r = {"n": m.group(1), "cita": citas.get(m.group(1), "")}
            if (x := re.search(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)", linea)):
                r["pmid"] = x.group(1)
            if (x := re.search(DOI_URL, linea, re.I)):
                r["doi"] = limpiar_doi(x.group(1))
            if (x := re.search(r"\b(PMC\d+)", linea, re.I)):
                r["pmcid"] = x.group(1).upper()
            refs.append(r)
    return refs


def buscar_en_carpeta(carpeta, nombre):
    """Ruta del PDF enlazado ([[nombre.pdf]]) dentro de la carpeta de la nota; None si no está."""
    nombre = os.path.basename(nombre)
    for raiz, _, archivos in os.walk(carpeta):
        if nombre in archivos:
            return os.path.join(raiz, nombre)
    return None


def europe_pmc(r):
    """Completa PMID, DOI y PMCID con Europe PMC. Devuelve el registro (dict) o None si no hubo red."""
    if r.get("pmid"):
        q = f"EXT_ID:{r['pmid']} AND SRC:MED"
    elif r.get("pmcid"):
        q = f"PMCID:{r['pmcid']}"
    else:
        q = f'DOI:"{r["doi"]}"'
    j = pedir_json(EPMC + "search?" + urllib.parse.urlencode(
        {"query": q, "resultType": "core", "format": "json", "pageSize": 1}))
    if j is None:
        return None
    res = (j.get("resultList") or {}).get("result") or []
    d = res[0] if res else {}
    for clave in ("pmid", "pmcid", "doi"):
        if d.get(clave) and not r.get(clave):
            r[clave] = limpiar_doi(d[clave]) if clave == "doi" else d[clave]
    if not r.get("cita") and d:
        r["cita"] = f"{d.get('authorString', '')} {d.get('title', '')} {d.get('journalTitle', '')} {d.get('pubYear', '')}"
    return d


# --- Zotero ------------------------------------------------------------------------------------------------
def ajustes_zotero():
    ajustes = {}
    base = os.path.expanduser("~/Library/Application Support/Zotero/Profiles")
    for perfil in (os.listdir(base) if os.path.isdir(base) else []):
        p = os.path.join(base, perfil, "prefs.js")
        if os.path.exists(p):
            for m in re.finditer(r'user_pref\("extensions\.zotero\.(dataDir|useDataDir|baseAttachmentPath)",\s*"?([^")]*)"?\)',
                                 open(p, encoding="utf-8", errors="replace").read()):
                ajustes[m.group(1)] = m.group(2)
    return ajustes


class Zotero:
    def __init__(self, carpeta=None):
        aj = ajustes_zotero()
        self.carpeta = carpeta or (aj.get("dataDir") if aj.get("useDataDir") == "true" else None) or os.path.expanduser("~/Zotero")
        self.base_adjuntos = aj.get("baseAttachmentPath", "")
        self.por_doi, self.por_pmid, self.pdfs, self.error = {}, {}, {}, None
        self.claves, self.pendientes = {}, set()  # itemID → key; itemID con la etiqueta pendiente
        db = os.path.join(self.carpeta, "zotero.sqlite")
        if not os.path.exists(db):
            self.error = f"no se encontró {db}"
            return
        try:
            # immutable=1: lectura sin bloqueos, aunque Zotero esté abierto; nunca escribe en la base.
            c = sqlite3.connect("file:" + urllib.request.pathname2url(db) + "?immutable=1", uri=True)
            borrados = "select itemID from deletedItems"
            for item, campo, valor in c.execute(
                    "select d.itemID, f.fieldName, v.value from itemData d join fieldsCombined f using(fieldID) "
                    f"join itemDataValues v using(valueID) where f.fieldName in ('DOI','PMID','extra') and d.itemID not in ({borrados})"):
                if campo == "PMID":  # campo propio desde Zotero 7.1
                    self.por_pmid.setdefault(valor.strip(), set()).add(item)
                elif campo == "DOI":
                    self.por_doi.setdefault(limpiar_doi(re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", valor, flags=re.I)), set()).add(item)
                else:
                    for m in re.finditer(r"^PMID:\s*(\d+)", valor, re.M | re.I):
                        self.por_pmid.setdefault(m.group(1), set()).add(item)
                    for m in re.finditer(r"^DOI:\s*(\S+)", valor, re.M | re.I):
                        self.por_doi.setdefault(limpiar_doi(m.group(1)), set()).add(item)
            for padre, modo, ruta, clave in c.execute(
                    "select a.parentItemID, a.linkMode, a.path, i.key from itemAttachments a join items i using(itemID) "
                    f"where a.contentType='application/pdf' and a.parentItemID is not null and a.itemID not in ({borrados})"):
                self.pdfs.setdefault(padre, []).append(self.ruta_adjunto(modo, ruta, clave))
            self.claves = dict(c.execute("select itemID, key from items"))
            self.pendientes = {i for (i,) in c.execute(
                "select it.itemID from itemTags it join tags t using(tagID) where t.name=?", (ETIQUETA_PENDIENTE,))}
            c.close()
        except sqlite3.Error as e:
            self.error = f"no se pudo leer la base de Zotero ({e})"

    def ruta_adjunto(self, modo, ruta, clave):
        ruta = ruta or ""
        if ruta.startswith("storage:"):  # archivo guardado por Zotero (modos 0 y 1)
            return os.path.join(self.carpeta, "storage", clave, ruta[len("storage:"):])
        if ruta.startswith("attachments:"):  # archivo vinculado, relativo a la carpeta base de adjuntos
            return os.path.join(self.base_adjuntos, ruta[len("attachments:"):])
        return ruta  # archivo vinculado con ruta absoluta

    def items_de(self, r):
        return (self.por_doi.get(r.get("doi"), set()) if r.get("doi") else set()) | \
            (self.por_pmid.get(r.get("pmid"), set()) if r.get("pmid") else set())

    def buscar(self, r):
        """Devuelve (ruta del PDF, None) o (None, motivo)."""
        items = set()
        if r.get("doi"):
            items |= self.por_doi.get(r["doi"], set())
        if r.get("pmid"):
            items |= self.por_pmid.get(r["pmid"], set())
        if not items:
            return None, "no está en Zotero"
        rutas = [p for i in items for p in self.pdfs.get(i, [])]
        for p in rutas:
            if os.path.isfile(p):
                return p, None
        return None, "en Zotero, pero sin el PDF en este computador" if rutas else "en Zotero, sin PDF adjunto"


# --- Zotero: agregar con zotero-cli (etapa 6) ----------------------------------------------------------------
def coleccion_de_nota(nota):
    """Colección que refleja la carpeta de la nota: "<raíz>/<carpeta>/…/4. …"."""
    carpeta = os.path.dirname(os.path.relpath(os.path.abspath(nota), VAULT))
    return "/".join([RAIZ_ZOTERO] + [p for p in carpeta.split(os.sep) if p and p != "."])


def zotero_cli(*args, timeout=180):
    """Ejecuta zotero-cli --json. Devuelve (data, None) o (None, motivo)."""
    exe = shutil.which("zotero-cli") or os.path.expanduser("~/.local/bin/zotero-cli")
    if not os.path.exists(exe):
        return None, "zotero-cli no está instalado (ver Scripts.md)"
    try:
        p = subprocess.run([exe, "--json", *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "zotero-cli no respondió"
    out = p.stdout
    i = 0 if out.startswith("{") else out.find("\n{") + 1  # puede haber avisos antes del JSON
    if i or out.startswith("{"):
        try:
            j, _ = json.JSONDecoder().raw_decode(out[i:])
            if j.get("error"):
                return None, (j["error"].get("message") or str(j["error"])).strip()
            return j.get("data", j), None
        except ValueError:
            pass
    return None, ((p.stderr or out).strip().splitlines() or [f"sin salida (código {p.returncode})"])[-1][:300]


def texto_de(data):
    return data.get("text", "") if isinstance(data, dict) else str(data or "")


def agregar_a_zotero(refs, resultados, coleccion, zot):
    """Agrega las referencias a la colección; marca las que faltan y desmarca las que ya tienen texto."""
    datos, _ = pedir("http://127.0.0.1:23119/connector/ping", timeout=5)
    if not datos:
        print("\nZotero: cerrado. Abrirlo y volver a correr para agregar las referencias a su colección.")
        return False
    print(f"\nZotero: agregando a «{coleccion}» (sin duplicar; las que faltan con la etiqueta {ETIQUETA_PENDIENTE})")
    hechos = 0
    for r, ok in zip(refs, resultados):
        if ok is None or not (r.get("pmid") or r.get("doi")):
            continue
        etiqueta = f"[{r['n']}]" if r.get("n") else (r.get("pmid") or r.get("doi"))
        tipo, ident = ("pmid", r["pmid"]) if r.get("pmid") else ("doi", r["doi"])
        args = ["add", tipo, ident, "-c", coleccion, "--create-collections", "--if-exists", "file",
                "--attach-mode", "none"] + ([] if ok else ["--tags", ETIQUETA_PENDIENTE])
        data, err = zotero_cli(*args)
        if err and tipo == "pmid" and r.get("doi") and "no journal-article record" in err:
            data, err = zotero_cli("add", "doi", r["doi"], *args[3:])  # PMID de libro u otro: por DOI
        if err:
            print(f"    ✗ {etiqueta} {err}")
            if not hechos:  # el primero falla: es la configuración (escritura local, API), no la referencia
                print("    Se detiene la etapa. Revisar: zotero-mcp authorize-local --status (ver Scripts.md).")
                return False
            continue
        hechos += 1
        msg = re.sub(r"\s+", " ", texto_de(data))[:110]
        print(f"    ✓ {etiqueta} {'pendiente · ' if not ok else ''}{msg}")
        # ya tiene texto completo y seguía marcada de una vuelta anterior: quitar la etiqueta
        if ok and zot and not zot.error:
            for item in zot.items_de(r) & zot.pendientes:
                _, err2 = zotero_cli("edit", zot.claves[item], "--remove-tags", ETIQUETA_PENDIENTE)
                print(f"      {'etiqueta quitada' if not err2 else 'no se pudo quitar la etiqueta: ' + err2}")
    print(f"Zotero: {hechos} referencia{'s' if hechos != 1 else ''} en la colección.")
    return True


# --- texto -------------------------------------------------------------------------------------------------
def jats_a_texto(xml):
    t = re.sub(r"<(title|label)>", "\n", xml)
    t = re.sub(r"</(p|title|label|caption|tr|ref|sec|abstract|table-wrap|fig|list-item)>", "\n", t)
    t = re.sub(r"</(td|th)>", " | ", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n\n", t).strip() + "\n"


def pdf_a_texto(pdf, txt):
    exe = shutil.which("pdftotext") or "/opt/homebrew/bin/pdftotext"
    try:
        subprocess.run([exe, "-enc", "UTF-8", pdf, txt], check=True, capture_output=True, timeout=120)
        return os.path.getsize(txt) > 500
    except Exception:
        return False


# --- búsqueda por referencia -------------------------------------------------------------------------------
def carpeta_de(base, r, i):
    ident = r.get("pmid") or r.get("pmcid") or re.sub(r"[^a-z0-9.]+", "_", r.get("doi", "sin-id"))[:60]
    return os.path.join(base, f"ref{r.get('n') or i}-{ident}")


def ya_encontrado(carpeta):
    txt = os.path.join(carpeta, "articulo.txt")
    if os.path.isfile(txt):
        fuente = os.path.join(carpeta, "fuente")
        return txt, open(fuente, encoding="utf-8").read().strip() if os.path.exists(fuente) else "anterior"
    return None


def paginas_pdf(ruta):
    exe = shutil.which("pdfinfo") or "/opt/homebrew/bin/pdfinfo"
    try:
        out = subprocess.run([exe, ruta], capture_output=True, text=True, timeout=60).stdout
        m = re.search(r"^Pages:\s+(\d+)", out, re.M)
        return int(m.group(1)) if m else None
    except Exception:
        return None


def paginas_esperadas(epmc):
    """Páginas del artículo según Europe PMC ("216-222" o "216-22" → 7); None si no hay rango."""
    m = re.fullmatch(r"\s*(\d+)\s*[-–]\s*(\d+)\s*", (epmc or {}).get("pageInfo") or "")
    if not m:
        return None
    a, b = m.groups()
    if len(b) < len(a):
        b = a[:len(a) - len(b)] + b
    n = int(b) - int(a) + 1
    return n if 1 < n < 300 else None


def guardar(carpeta, nombre, datos, fuente, epmc=None):
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, nombre)
    with open(ruta, "wb") as f:
        f.write(datos)
    txt = os.path.join(carpeta, "articulo.txt")
    if nombre.endswith(".xml"):
        with open(txt, "w", encoding="utf-8") as f:
            f.write(jats_a_texto(datos.decode("utf-8", errors="replace")))
        ok = True
    else:
        ok = pdf_a_texto(ruta, txt)
        esperadas, tiene = paginas_esperadas(epmc), paginas_pdf(ruta)
        if esperadas and tiene and tiene < esperadas:
            fuente += f" ⚠ PDF incompleto: {tiene} de {esperadas} páginas"
    with open(os.path.join(carpeta, "fuente"), "w", encoding="utf-8") as f:
        f.write(fuente + ("" if ok else " (PDF sin texto: ¿escaneado? mirar las páginas)") + "\n")
    return txt, fuente + ("" if ok else " ⚠ PDF sin texto seleccionable")


def candidatos_pdf(r, epmc):
    """Enlaces a PDF libres: OpenAlex (mejor ubicación primero) y Europe PMC. Devuelve (lista, estado OA)."""
    urls, estado = [], ""
    clave = f"doi:{r['doi']}" if r.get("doi") else f"pmid:{r['pmid']}" if r.get("pmid") else None
    if clave:
        oa = pedir_json(OPENALEX + urllib.parse.quote(clave, safe=":/") + "?select=open_access,best_oa_location,locations")
        if oa:
            estado = (oa.get("open_access") or {}).get("oa_status", "")
            for loc in [oa.get("best_oa_location") or {}] + (oa.get("locations") or []):
                if loc.get("is_oa") and loc.get("pdf_url"):
                    urls.append(loc["pdf_url"])
        elif oa is None:
            estado = "OpenAlex sin respuesta"
    for u in ((epmc or {}).get("fullTextUrlList") or {}).get("fullTextUrl", []):
        if u.get("availabilityCode") in ("OA", "F") and u.get("documentStyle") == "pdf":
            urls.append(u["url"])
    vistos = []
    for u in urls:
        if u not in vistos:
            vistos.append(u)
    return vistos, estado


def via_institucional(r, carpeta, epmc, notas):
    """Etapa 5b: baja el PDF con el acceso institucional (institucional.py). Devuelve el resultado de procesar() si lo
    consiguió; si no, None y deja el motivo en `notas`. Va de a uno y con pausa."""
    if not r.get("doi") or not institucional.ACTIVO:   # sin configurar en config.json: se omite en silencio
        return None
    if _sesion_vencida[0]:
        notas.append("acceso institucional: sin sesión (institucional.py --iniciar-sesion)")
        return None
    falta = institucional.PAUSA - (time.time() - _ult_institucional[0])
    if falta > 0:
        time.sleep(falta)  # las editoriales no quieren descargas masivas
    os.makedirs(carpeta, exist_ok=True)
    tmp = os.path.join(carpeta, "institucional.tmp.pdf")
    res = institucional.descargar(r["doi"], tmp)
    _ult_institucional[0] = time.time()
    if res.get("estado") == "ok":
        _sesion_vigente[0] = True
        with open(tmp, "rb") as f:
            datos = f.read()
        os.remove(tmp)
        txt, fuente = guardar(carpeta, "articulo.pdf", datos, f"Acceso institucional (OpenAthens, {institucional.NOMBRE})", epmc)
        return {"ok": True, "txt": txt, "fuente": fuente, "adjuntar": os.path.join(carpeta, "articulo.pdf")}
    if res.get("estado") == "sin_sesion":
        _sesion_vencida[0] = True
        notas.append("acceso institucional: sin sesión (institucional.py --iniciar-sesion)")
    else:
        notas.append(f"acceso institucional: {res.get('estado')} ({res.get('motivo', '')[:120]})")
    return None


def procesar(r, i, zot, base, forzar, usar_zotero=True, usar_institucional=False):
    carpeta = carpeta_de(base, r, i)
    if not forzar and (prev := ya_encontrado(carpeta)):
        if "PDF incompleto" in prev[1] and usar_zotero and zot and not zot.error:
            pdf, _ = zot.buscar(r)  # el PDF completo, si ya se bajó en Zotero, reemplaza al incompleto
            if pdf and (paginas_pdf(pdf) or 0) > (paginas_pdf(os.path.join(carpeta, "articulo.pdf")) or 0):
                txt, f = guardar(carpeta, "articulo.pdf", open(pdf, "rb").read(), "Zotero (PDF)", europe_pmc(dict(r)))
                return {"ok": True, "txt": txt, "fuente": f + " (reemplaza un PDF incompleto)"}
        if "PDF incompleto" in prev[1] and usar_institucional:
            if res_inst := via_institucional(r, carpeta, europe_pmc(dict(r)), []):
                res_inst["fuente"] += " (reemplaza un PDF incompleto)"
                return res_inst
        return {"ok": True, "txt": prev[0], "fuente": prev[1] + " (ya descargado)"}
    if forzar:
        for a in ARCHIVOS + ("fuente",):
            if os.path.exists(os.path.join(carpeta, a)):
                os.remove(os.path.join(carpeta, a))
    notas = []
    # 1. Identificadores: Europe PMC completa IDs faltantes
    epmc = europe_pmc(r) if (r.get("pmid") or r.get("pmcid") or r.get("doi")) else {}

    # 0. PDF del vault enlazado en la referencia (lecturas del módulo)
    if r.get("pdf_vault") and os.path.isfile(r["pdf_vault"]):
        txt, f = guardar(carpeta, "articulo.pdf", open(r["pdf_vault"], "rb").read(),
                         f"PDF del vault ({os.path.basename(r['pdf_vault'])})", epmc)
        return {"ok": True, "txt": txt, "fuente": f}
    if epmc is None:
        notas.append("Europe PMC sin respuesta")

    # 2. Europe PMC, texto completo abierto (XML)
    if r.get("pmcid"):
        datos, tipo = pedir(EPMC + f"{r['pmcid']}/fullTextXML", timeout=60)
        if datos and b"<article" in datos[:5000]:
            txt, f = guardar(carpeta, "articulo.xml", datos, "Europe PMC (XML, texto completo)")
            return {"ok": True, "txt": txt, "fuente": f}
        notas.append(f"Europe PMC sin texto completo ({tipo if datos is None else 'respuesta no válida'})")

    # 3. PDF de acceso abierto (OpenAlex y Europe PMC)
    urls, estado = candidatos_pdf(r, epmc)
    rechazos = []
    for u in urls:
        datos, tipo = pedir(u, timeout=60)
        if datos and datos.lstrip()[:5] == b"%PDF-":
            sitio = urllib.parse.urlparse(u).netloc
            txt, f = guardar(carpeta, "articulo.pdf", datos, f"PDF abierto ({estado or 'libre'}, {sitio})", epmc)
            return {"ok": True, "txt": txt, "fuente": f}
        rechazos.append((u, tipo if datos is None else "respondió una página, no el PDF"))
    if estado:
        notas.append(f"OpenAlex: {estado}")

    # 5. Zotero local (busca en biblioteca local si no se encontró en las vías anteriores)
    if usar_zotero and zot:
        if zot.error:
            notas.append(f"Zotero: {zot.error}")
        else:
            pdf, motivo = zot.buscar(r)
            if pdf:
                txt, f = guardar(carpeta, "articulo.pdf", open(pdf, "rb").read(), "Zotero (PDF)", epmc)
                return {"ok": True, "txt": txt, "fuente": f}
            notas.append(motivo)

    # 5b. Acceso institucional (OpenAthens, config.json) con ego-browser: solo con --institucional
    if usar_institucional:
        if res_inst := via_institucional(r, carpeta, epmc, notas):
            return res_inst

    destino = f"https://doi.org/{r['doi']}" if r.get("doi") else (
        f"https://pubmed.ncbi.nlm.nih.gov/{r['pmid']}/" if r.get("pmid") else "")
    return {"ok": False, "notas": notas, "rechazos": rechazos, "destino": destino}


def main():
    args, refs_elegidas, base, forzar, carpeta_zot, nota = sys.argv[1:], None, "/tmp/texto_completo", False, None, None
    usar_zotero = True
    agregar, coleccion = True, None
    usar_inst = False
    ids = []
    while args:
        a = args.pop(0)
        if a == "--nota":
            nota = args.pop(0)
        elif a == "--refs":
            refs_elegidas = {x.strip() for x in args.pop(0).split(",")}
        elif a == "--salida":
            base = args.pop(0)
        elif a == "--zotero":
            carpeta_zot = args.pop(0)
        elif a == "--forzar":
            forzar = True
        elif a == "--sin-zotero":
            usar_zotero = False
        elif a == "--coleccion":
            coleccion = args.pop(0)
        elif a == "--sin-agregar-zotero":
            agregar = False
        elif a == "--institucional":
            usar_inst = True
        elif a in ("-h", "--help"):
            sys.exit(__doc__)
        else:
            ids.append(a)
    refs = desde_nota(nota) if nota else []
    for a in ids:
        r = leer_id(a)
        if not r:
            sys.exit(f"No reconozco el identificador: {a} (PMID, DOI o PMCID)")
        refs.append(r)
    if refs_elegidas:
        refs = [r for r in refs if r.get("n") in refs_elegidas]
    if not refs:
        sys.exit("Sin referencias: pasar PMID, DOI o PMCID, o --nota con una sección de referencias (^refn).")
    os.makedirs(base, exist_ok=True)
    zot = Zotero(carpeta_zot) if usar_zotero else None
    faltan, cuenta, resultados, para_adjuntar = [], {}, [], []
    for i, r in enumerate(refs, 1):
        etiqueta = f"[{r['n']}]" if r.get("n") else f"({i})"
        ids_txt = " · ".join(f"{k.upper()} {r[k]}" for k in ("pmid", "doi", "pmcid") if r.get(k))
        if not ids_txt:
            print(f"{etiqueta} sin PMID, DOI ni PMCID: no se busca. {r.get('cita', '')[:70]}")
            resultados.append(None)
            continue
        res = procesar(r, i, zot, base, forzar, usar_zotero=usar_zotero,
                       usar_institucional=usar_inst)
        if res.get("adjuntar"):
            para_adjuntar.append((r, res["adjuntar"]))
        # un PDF incompleto cuenta como pendiente para Zotero (hay que bajar el completo)
        resultados.append(res["ok"] and "PDF incompleto" not in res.get("fuente", ""))
        cita = re.sub(r"\s+", " ", r.get("cita", ""))[:75]
        print(f"{etiqueta} {cita}  ({ids_txt})")
        if res["ok"]:
            print(f"    ✓ {res['fuente']} → {res['txt']}")
            tipo = res["fuente"].split(" (")[0]
            cuenta[tipo] = cuenta.get(tipo, 0) + 1
        else:
            print(f"    ✗ falta: {'; '.join(res['notas'])} → {res['destino']}")
            for u, motivo in res["rechazos"]:
                print(f"      libre en el navegador ({motivo}): {u}")
            faltan.append(r)
    con = sum(cuenta.values())
    detalle = ", ".join(f"{k} {v}" for k, v in cuenta.items())
    print(f"\nResumen: {len(refs)} referencia{'s' if len(refs) != 1 else ''} · {con} con texto completo{f' ({detalle})' if detalle else ''} · {len(faltan)} faltan")
    coleccion = coleccion or (coleccion_de_nota(nota) if nota else None)
    agregado = False
    if agregar and coleccion:
        agregado = agregar_a_zotero(refs, resultados, coleccion, zot or Zotero(carpeta_zot))
    elif agregar:
        print("\nZotero: sin --nota ni --coleccion, no se agregan las referencias.")
    if para_adjuntar:
        print("\nPDF bajados con el acceso institucional → Zotero:")
        for r, ruta in para_adjuntar:
            if not agregado:
                print(f"    - {r['doi']}: Zotero no recibió las referencias; adjuntar luego con institucional.py --pendientes")
                continue
            ok_a, msg = institucional.adjuntar(r["doi"], ruta, cli=zotero_cli)
            print(f"    {'✓' if ok_a else '✗'} {r['doi']}: {msg}")
    if faltan:
        if agregado:
            print(f"En Zotero: filtrar por la etiqueta {ETIQUETA_PENDIENTE}, «Buscar PDF disponible» (con el acceso "
                  "institucional) y volver a correr.")
        else:
            print("Para Zotero («Agregar ítem por identificador», pegar todo junto); después, volver a correr:")
            print(" ".join(r.get("doi") or r.get("pmid") or r.get("pmcid") for r in faltan))


if __name__ == "__main__":
    main()
