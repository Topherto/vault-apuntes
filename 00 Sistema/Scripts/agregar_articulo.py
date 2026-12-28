#!/usr/bin/env python3
"""Agrega un artículo al vault desde un enlace o un identificador: lo identifica, avisa si ya está, baja el PDF, le pone
el nombre `Año_Revista_Autor_Título.pdf`, lo deja en la carpeta pedida, crea su ficha y lo agrega a Zotero.
Reúne en un paso texto_completo.py (descarga), nombre_pdf.py (nombre), fichas_pdf.py (ficha) y zotero-cli.

Uso (desde la raíz del vault; con red, fuera del sandbox):
  python3 -I "00 Sistema/Scripts/agregar_articulo.py" <URL | DOI | PMID | PMCID> --carpeta "<carpeta>/…"            (propuesta)
  python3 -I "00 Sistema/Scripts/agregar_articulo.py" <URL | DOI | PMID | PMCID> --carpeta "<carpeta>/…" --ejecutar  (aplica)
  python3 -I "00 Sistema/Scripts/agregar_articulo.py" [<DOI | PMID>] --pdf "~/Downloads/x.pdf" --carpeta "…" [--ejecutar]
  opciones: --navegador (si no hay PDF: ego-browser lo busca y lo baja como un usuario; una verificación la marcas tú;
            --espera MIN, 10 por omisión, también para el inicio de sesión institucional) ·
            --sin-espera (si la sesión institucional venció, prueba el ingreso automático si está activado y, si no, solo lo anota en la cola, sin dejar una ventana ni esperar) ·
            --sigla SIGLA (revista nueva: la agrega al glosario como aprobada) · --autor NOMBRE (apellido o nombre corto del
            grupo que va en el nombre, en vez del propuesto; no cambia el estado: con REVISAR va con --aceptar) · --aceptar (guarda también con estado REVISAR o SIGLA_NO_APROBADA) · --permitir-duplicado (sigue aunque el
            DOI/PMID ya tenga ficha) · --sin-institucional (no prueba el acceso institucional de config.json; lo usa el lote del plugin) · --sin-zotero (no busca el PDF en Zotero) ·
            --sin-agregar-zotero · --coleccion RUTA (por defecto "<zotero.coleccion_raiz>/<carpeta>") · --forzar (vuelve a bajar)

Sin --ejecutar no escribe nada en el vault: identifica, busca duplicados, baja el PDF a /tmp/agregar_articulo/<id>/ y
propone el nombre y la ruta. Con --ejecutar copia el PDF (nunca sobrescribe), crea la ficha y lo agrega a Zotero.

Pasos:
 1. Identificador: DOI, PMID o PMCID sueltos o dentro de la URL (doi.org, PubMed, PMC, páginas de revista con el DOI en
    la ruta, PII de Elsevier → Crossref). Si la URL no lo trae, busca citation_doi en la página (muchas editoriales
    responden 403 a un script: entonces pasar el DOI). Europe PMC completa los identificadores que falten.
 2. Duplicados: busca el DOI y el PMID en las fichas de Adjuntos/Fichas de PDF. Si está, se detiene y muestra la ficha.
 3. PDF: --pdf, o lo ya bajado en /tmp, o: PMC Open Access (AWS) → acceso abierto (OpenAlex, Europe PMC) →
    Zotero local → acceso institucional (OpenAthens, si está activo en config.json; salvo --sin-institucional) → con --navegador, ego-browser (navegador_pdf.js):
    pulsa «PDF» como un usuario; ante una verificación avisa y espera a que la marque el usuario (o lo baje él a ~/Downloads).
 4. Nombre: nombre_pdf.py con el DOI/PMID, que además comprueba que el título esté en el PDF. Se guarda solo con LISTO
    (o con --aceptar si es REVISAR o SIGLA_NO_APROBADA); SIGLA_FALTA, SIN_METADATOS y COLISION se informan.
 5. (--ejecutar) Copia a <carpeta>/<nombre>, ficha con fichas_pdf.py (estado_nombre: normalizado) y su abstract
    (abstracts_fichas.py), Zotero (colección de la carpeta, sin adjuntar PDF, como texto_completo.py) y verificación:
    archivo en disco, huella igual a la de la ficha y archivo visto por Obsidian (CLI).
"""
import hashlib, json, os, re, shutil, subprocess, sys, time, unicodedata, urllib.parse
from datetime import date

DIR_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if DIR_SCRIPTS not in sys.path:
    sys.path.insert(0, DIR_SCRIPTS)
import nombre_pdf
import texto_completo as tc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402

VAULT = os.path.dirname(os.path.dirname(DIR_SCRIPTS))
FICHAS = os.path.join(VAULT, "Adjuntos", "Fichas de PDF")
CACHE = "/tmp/agregar_articulo"
PMC_S3 = "https://pmc-oa-opendata.s3.amazonaws.com/"
SUFIJOS = re.compile(r"(/(full|fulltext|abstract|abs|pdf|epdf|pdfdirect|html|meta|summary|references|figures|suppl)"
                     r"|\.full(\.pdf)?|\.pdf|\.abstract|(?<=\d)v\d+)$", re.I)   # v1: versión de preprint (no «aev123» de BJA)


def nfc(s):
    return unicodedata.normalize("NFC", s or "")


# --- 1. identificador ---------------------------------------------------------------------------------------------
def doi_de_url(texto):
    m = re.search(r"(10\.\d{4,9}/[^\s?#&\"'<>]+)", urllib.parse.unquote(texto))
    if not m:
        return None
    d = m.group(1).rstrip(".,;/")
    while (d2 := SUFIJOS.sub("", d)) != d:
        d = d2.rstrip("/")
    return tc.limpiar_doi(d)


def pii_de_url(texto):
    m = re.search(r"\b(S\d{4}-?\d{3}[\dX]\(?\d{2}\)?\d{5}-?[\dX])", texto, re.I)
    return re.sub(r"[^0-9A-Z]", "", m.group(1).upper()) if m else None


def doi_de_pii(pii):
    j = tc.pedir_json("https://api.crossref.org/works?" + urllib.parse.urlencode(
        {"filter": f"alternative-id:{pii}", "rows": 2, "select": "DOI"}))
    items = ((j or {}).get("message") or {}).get("items") or []
    return tc.limpiar_doi(items[0]["DOI"]) if len(items) == 1 else None


def ids_de_pagina(url):
    datos, tipo = tc.pedir(url, timeout=30)
    if datos is None:
        return None, f"la página no respondió ({tipo})"
    if datos.lstrip()[:5] == b"%PDF-":
        return None, "la URL es un PDF: bajarlo y pasarlo con --pdf"
    h = datos[:600000].decode("utf-8", errors="replace")
    for patron in (r'name="(?:citation_doi|dc\.identifier|prism\.doi)"\s+content="(?:doi:)?\s*(10\.[^"]+)"',
                   r'content="(?:doi:)?\s*(10\.\d{4,9}/[^"]+)"\s+name="(?:citation_doi|dc\.identifier)"'):
        if m := re.search(patron, h, re.I):
            return {"doi": tc.limpiar_doi(m.group(1))}, "citation_doi de la página"
    if m := re.search(r'name="citation_pmid"\s+content="(\d+)"', h, re.I):
        return {"pmid": m.group(1)}, "citation_pmid de la página"
    return None, "la página no trae citation_doi"


# Prefijo DOI de cada editorial: acota la búsqueda por la URL (no se entra a la página).
PREFIJOS = {"journals.lww.com": "10.1097", "academic.oup.com": "10.1093", "jamanetwork.com": "10.1001",
            "onlinelibrary.wiley.com": "10.1111", "link.springer.com": "10.1007", "www.tandfonline.com": "10.1080",
            "journals.sagepub.com": "10.1177", "karger.com": "10.1159", "www.thieme-connect.com": "10.1055",
            "www.cambridge.org": "10.1017", "www.ahajournals.org": "10.1161", "www.atsjournals.org": "10.1164",
            "www.bmj.com": "10.1136", "www.thelancet.com": "10.1016", "www.sciencedirect.com": "10.1016"}
PALABRAS_VACIAS = nombre_pdf.FIN_VACIO


def esearch(term, n=10):
    ok, d = nombre_pdf.pedir(nombre_pdf.E + "esearch.fcgi?" + urllib.parse.urlencode(
        {"db": "pubmed", "term": term, "retmode": "json", "retmax": n, "tool": "vault-apuntes"}))
    return ((d or {}).get("esearchresult") or {}).get("idlist", [])


def crossref_buscar(consulta, filtros, n=5):
    q = {"query.bibliographic": consulta, "rows": n, "select": "DOI,title,container-title,published"}
    if filtros:
        q["filter"] = ",".join(filtros)
    j = tc.pedir_json("https://api.crossref.org/works?" + urllib.parse.urlencode(q))
    return [(tc.limpiar_doi(i["DOI"]), (i.get("title") or [""])[0])
            for i in ((j or {}).get("message") or {}).get("items") or []]


def empieza_con(titulo, palabras):
    """El título empieza con esas palabras (las de la URL, que suele ser el comienzo del título)."""
    t = nombre_pdf.palabras_norm(titulo)
    return bool(palabras) and t[:len(palabras)] == palabras


def desde_oup(url):
    """academic.oup.com/<revista>/article/<vol>/<núm>/<pág>/<id>: PubMed por volumen, número y página, y el DOI debe
    ser de esa revista en OUP (10.1093/<revista>/)."""
    m = re.search(r"academic\.oup\.com/([a-z0-9-]+)/article(?:-abstract|-pdf)?/(\d+)/(\d+)/(\w+)/", url, re.I)
    if not m:
        return None
    revista, vol, num, pag = m.groups()
    hallados = []
    for pmid in esearch(f"{vol}[vi] AND {num}[ip] AND {pag}[pg]"):
        ok, r = nombre_pdf.pm_resumen(pmid)
        if r and r["doi"].startswith(f"10.1093/{revista.lower()}/"):
            hallados.append(r["doi"])
    return {"doi": hallados[0]} if len(hallados) == 1 else None


def palabras_de_ruta(url):
    """Palabras del título en la URL: el tramo más largo con palabras separadas por - o _ (sin la extensión)."""
    tramos = [re.sub(r"\.(\d+\.)?(aspx|html?|php)$", "", t, flags=re.I) for t in urllib.parse.urlparse(url).path.split("/")]
    mejor = max(tramos, key=lambda t: len(re.findall(r"[a-z]{2,}", t, re.I)), default="")
    palabras = [w.lower() for w in re.split(r"[-_]+", mejor) if w]
    return palabras if len([w for w in palabras if w not in PALABRAS_VACIAS]) >= 2 else []


def desde_ruta(url):
    """Título y fecha en la URL (LWW: /fulltext/2015/10000/clinical_electroencephalography_for.29.aspx; otras con el
    título en la ruta) → Crossref con el prefijo de la editorial. Vale solo si un único resultado empieza con esas
    palabras."""
    palabras = palabras_de_ruta(url)
    if not palabras:
        return None
    sitio = urllib.parse.urlparse(url).netloc.lower()
    filtros = [f"prefix:{PREFIJOS[sitio]}"] if sitio in PREFIJOS else []
    if m := re.search(r"/((?:19|20)\d{2})/(\d{2})\d{3}/", url):          # LWW: año y mes del número
        filtros += [f"from-pub-date:{m.group(1)}-{m.group(2)}", f"until-pub-date:{m.group(1)}-{m.group(2)}"]
    elif m := re.search(r"/((?:19|20)\d{2})/", url):
        filtros += [f"from-pub-date:{m.group(1)}", f"until-pub-date:{m.group(1)}"]
    candidatos = [d for d, t in crossref_buscar(" ".join(palabras), filtros) if empieza_con(t, palabras)]
    return {"doi": candidatos[0]} if len(set(candidatos)) == 1 else None


def desde_titulo(texto):
    """Título (o cita) pegado como entrada: PubMed por título y, si no, Crossref. Vale solo con un resultado casi igual."""
    limpio = re.sub(r"\s+", " ", texto).strip().strip(".")
    for pmid in esearch(f'"{limpio}"[Title]', 3):
        ok, r = nombre_pdf.pm_resumen(pmid)
        if r and nombre_pdf.similar(limpio, r["titulo"]):
            return {"pmid": pmid}, "título en PubMed"
    candidatos = [d for d, t in crossref_buscar(limpio, []) if nombre_pdf.similar(limpio, t)]
    if len(set(candidatos)) == 1:
        return {"doi": candidatos[0]}, "título en Crossref"
    return None, ("varios artículos con ese título en Crossref: pasar el DOI" if candidatos
                  else "no se encontró un artículo con ese título en PubMed ni en Crossref")


def identificar(entrada):
    """Devuelve (r, cómo) con r = {doi|pmid|pmcid}, o (None, motivo)."""
    s = entrada.strip()
    es_url = bool(re.match(r"https?://", s, re.I))
    if not es_url or re.search(r"doi\.org/|pubmed\.ncbi\.nlm\.nih\.gov/\d", s, re.I):
        if r := tc.leer_id(s):
            return r, "identificador"
    if not es_url:
        if len(re.findall(r"[^\W\d_]{2,}", s)) >= 4:  # parece un título: se busca como tal
            return desde_titulo(s)
        return None, f"no reconozco el identificador: {s} (DOI, PMID, PMCID, URL o el título del artículo)"
    if m := re.search(r"\b(PMC\d+)", s, re.I):
        return {"pmcid": m.group(1).upper()}, "PMCID de la URL"
    if d := doi_de_url(s):
        return {"doi": d}, "DOI de la URL"
    if pii := pii_de_url(s):
        if d := doi_de_pii(pii):
            return {"doi": d}, f"PII {pii} (Crossref)"
    if r := desde_oup(s):
        return r, "volumen, número y página de la URL (PubMed)"
    if r := desde_ruta(s):
        return r, "título de la URL (Crossref)"
    r, como = ids_de_pagina(s)
    if r:
        return r, como
    return None, (f"no se encontró el artículo desde la URL ({como}): pasar el DOI, el PMID o el título entre comillas")


# --- 2. duplicados ------------------------------------------------------------------------------------------------
def fichas_con(r):
    """Fichas cuyo DOI o PMID coincide. [(ficha, pdf)]"""
    hallados = []
    doi, pmid = (r.get("doi") or "").lower(), r.get("pmid") or ""
    for nombre in sorted(os.listdir(FICHAS)):
        if not nombre.endswith(".md"):
            continue
        with open(os.path.join(FICHAS, nombre), encoding="utf-8") as f:
            cab = f.read(4000).split("\n---", 1)[0]
        d = re.search(r'^doi:\s*"?([^"\n]+)"?', cab, re.M)
        p = re.search(r'^pmid:\s*"?(\d+)"?', cab, re.M)
        if (doi and d and d.group(1).strip().lower() == doi) or (pmid and p and p.group(1) == pmid):
            pdf = re.search(r'^pdf:\s*"\[\[([^\]|]+)', cab, re.M)
            hallados.append((nombre, pdf.group(1) if pdf else ""))
    return hallados


# --- 3. PDF ---------------------------------------------------------------------------------------------------------
def es_pdf(datos):
    return bool(datos) and datos.lstrip()[:5] == b"%PDF-"


def bajar_pdf(r, epmc, destino, usar_zotero, usar_inst):
    """Guarda el PDF en `destino`. Devuelve (fuente, notas) o (None, notas)."""
    notas = []
    if r.get("pmcid"):  # PMC Open Access en AWS (datos abiertos oficiales de la NLM): solo artículos con licencia abierta
        lista, tipo = tc.pedir(PMC_S3 + "?" + urllib.parse.urlencode({"list-type": 2, "prefix": r["pmcid"] + "."}))
        claves = re.findall(r"<Key>([^<]+\.pdf)</Key>", (lista or b"").decode("utf-8", "replace"))
        if claves:
            datos, tipo = tc.pedir(PMC_S3 + sorted(claves)[-1], timeout=60)   # la última versión
            if es_pdf(datos):
                open(destino, "wb").write(datos)
                return "PMC Open Access (AWS)", notas
        notas.append("PMC Open Access: no está (el artículo se lee gratis en PMC pero sin licencia abierta)"
                     if lista is not None else f"PMC Open Access sin respuesta ({tipo})")
    urls, estado = tc.candidatos_pdf(r, epmc)
    for u in urls:
        datos, tipo = tc.pedir(u, timeout=60)
        if es_pdf(datos):
            open(destino, "wb").write(datos)
            return f"PDF abierto ({estado or 'libre'}, {urllib.parse.urlparse(u).netloc})", notas
        notas.append(f"libre en el navegador ({tipo if datos is None else 'respondió una página, no el PDF'}): {u}")
    if estado:
        notas.append(f"OpenAlex: {estado}")
    if usar_zotero:
        zot = tc.Zotero()
        if zot.error:
            notas.append(f"Zotero: {zot.error}")
        else:
            pdf, motivo = zot.buscar(r)
            if pdf:
                shutil.copyfile(pdf, destino)
                return "Zotero (PDF)", notas
            notas.append(motivo)
    if usar_inst:
        res = tc.via_institucional(r, os.path.dirname(destino), epmc, notas)
        if res:
            shutil.move(res["adjuntar"], destino)
            return f"Acceso institucional (OpenAthens, {tc.institucional.NOMBRE})", notas
        if tomar_manuscrito(destino, notas):
            return f"Acceso institucional (OpenAthens, {tc.institucional.NOMBRE})", notas
    return None, notas


def tomar_manuscrito(destino, notas):
    """Si la vía institucional acaba de dejar un manuscrito aceptado (estado «revisar»), lo pasa a `destino`: el paso 3 lo
    vuelve a comprobar y el 4 lo deja en REVISAR."""
    ruta = os.path.join(os.path.dirname(destino), "institucional.tmp.pdf.manuscrito")
    if not (notas and notas[-1].startswith("acceso institucional: revisar") and os.path.isfile(ruta)):
        return False
    shutil.move(ruta, destino)
    return True


def opciones_cola(args):
    """Opciones del pedido que se repiten desde la cola (sin el identificador, la carpeta ni las de espera)."""
    fuera = {"--sin-espera", "--desde-cola", "--institucional", "--navegador", "--forzar"}
    out, i = [], 0
    while i < len(args):
        if args[i] in ("--coleccion", "--sigla", "--sociedad", "--etiqueta", "--autor"):
            out += args[i:i + 2]
            i += 1
        elif args[i] in ("--carpeta", "--pdf", "--espera"):
            i += 1
        elif args[i].startswith("--") and args[i] not in fuera:
            out.append(args[i])
        i += 1
    return out


def esperar_sesion(r, epmc, destino, carpeta, opciones, notas, minutos, desde_cola):
    """La sesión institucional venció: anota el artículo en la cola, abre el inicio de sesión y, cuando el usuario entra,
    baja el PDF. Devuelve la fuente o None."""
    inst = tc.institucional
    if desde_cola:
        return None
    inst.encolar(r["doi"], carpeta, opciones, (epmc or {}).get("title", ""))
    print("   · sin sesión institucional: queda en la cola y se baja cuando la haya (institucional.py --ver-cola)", flush=True)
    if not (inst.esperar_ingreso(minutos) if minutos else inst.ingreso_automatico(ceder=False) is True):
        return None
    tc._sesion_vencida[0] = False
    res = tc.via_institucional(r, os.path.dirname(destino), epmc, notas)
    if res:
        shutil.move(res["adjuntar"], destino)
        return f"Acceso institucional (OpenAthens, {inst.NOMBRE})"
    if tomar_manuscrito(destino, notas):
        return f"Acceso institucional (OpenAthens, {inst.NOMBRE})"
    if not tc._sesion_vencida[0]:      # con sesión y aun así sin PDF: esperar no lo arregla
        inst.quitar_de_cola(r["doi"], carpeta)
    return None


SUPLEMENTO = re.compile(r"^\s*(protocol(\s+for)?|supplementary\s+(appendix|material|information|data)|"
                        r"supplement(al)?\s+(to|appendix|material)|data\s+supplement|online\s+supplement)\b", re.I)


def suplemento(pdf, paginas, esperadas):
    """Motivo si el PDF es material suplementario (protocolo, apéndice) y no el artículo; '' si no. El protocolo de un
    ensayo trae el DOI y el título del artículo, así que nombre_pdf.py no lo distingue (Houston 2026, NEJM: el acceso
    institucional bajó el protocolo de 123 páginas en vez del artículo de 10)."""
    try:
        primera = subprocess.run(["pdftotext", "-f", "1", "-l", "1", pdf, "-"], capture_output=True, text=True,
                                 timeout=60).stdout
    except Exception:
        primera = ""
    lineas = [l for l in primera.splitlines() if l.strip()][:3]
    if any(SUPLEMENTO.match(l) for l in lineas):
        return f"la primera página empieza con «{next(l for l in lineas if SUPLEMENTO.match(l)).strip()[:60]}»"
    if paginas and esperadas and paginas > 3 * esperadas + 5:
        return f"{paginas} páginas para un artículo de {esperadas}"
    return ""


# --- 3b. PDF en el navegador (--navegador) -------------------------------------------------------------------------
# Cuando la revista bloquea las descargas automáticas: navegador_pdf.js abre el artículo en ego-browser y hace lo que haría
# una persona (cierra el aviso de cookies, pulsa «PDF», guarda lo que muestra el visor o la descarga). Una verificación
# anti-robot no se resuelve: se cede el control, se avisa al usuario (notificación de macOS y línea en la salida) y, cuando
# la marca y devuelve el control, el script sigue solo. Si el usuario prefiere bajarlo él, se toma de ~/Downloads.
EGO = shutil.which("ego-browser") or os.path.expanduser("~/.local/bin/ego-browser")
ESPACIO_NAV = "agregar articulo"
DESCARGAS = os.path.expanduser("~/Downloads")


def ego(programa, timeout=120):
    try:
        p = subprocess.run([EGO, "nodejs"], input=programa, capture_output=True, text=True, timeout=timeout)
        return (p.stdout or "") + (p.stderr or "")
    except Exception as e:
        return f"ERROR {type(e).__name__}: {e}"


def pdfs_nuevos(desde):
    """PDF de ~/Downloads modificados después de `desde`, el más reciente primero (sin descargas a medias)."""
    hallados = []
    for n in os.listdir(DESCARGAS):
        ruta = os.path.join(DESCARGAS, n)
        if n.lower().endswith(".pdf") and not n.startswith(".") and os.path.isfile(ruta):
            m = os.path.getmtime(ruta)
            if m > desde:
                hallados.append((m, ruta))
    return [r for _, r in sorted(hallados, reverse=True)]


def avisar_usuario(texto):
    """Notificación de macOS con sonido y ego lite al frente (la verificación la marca el usuario)."""
    subprocess.run(["osascript", "-e", f"display notification {json.dumps(texto)} with title \"agregar artículo\" "
                    "sound name \"Glass\""], capture_output=True, timeout=15)
    subprocess.run(["open", "-b", "com.citrolabs.ego.lite"], capture_output=True, timeout=15)


def espacio_ego(nombre):
    """(id, ownership) del espacio de ego-browser con ese nombre; (None, None) si ya no existe."""
    out = ego(f"const s = (await listTaskSpaces()).find(x => x.name === {json.dumps(nombre)}); "
              "console.log('ESPACIO ' + JSON.stringify(s ? [s.id, s.ownership] : null))", timeout=60)
    m = re.search(r"ESPACIO (.+)", out)
    try:
        v = json.loads(m.group(1)) if m else None
    except ValueError:
        v = None
    return tuple(v) if v else (None, None)


def via_navegador(url, destino, espera_min):
    if not os.path.exists(EGO):
        return None, "ego-browser no está instalado (ver Scripts.md, institucional.py)"
    inicio = time.time()
    limite = inicio + espera_min * 60
    nombre = f"{ESPACIO_NAV} {time.strftime('%H%M%S')}"   # propio: un espacio anterior pudo quedar del usuario
    archivo = destino + ".navegador"
    if os.path.exists(archivo):
        os.remove(archivo)
    with open(os.path.join(DIR_SCRIPTS, "navegador_pdf.js"), encoding="utf-8") as f:
        fuente = f.read()
    print(f"   → ego-browser abre {url} y busca el PDF (hasta {espera_min} min).", flush=True)
    reanudar, res, manual, vistos, verificaciones = None, None, None, {}, 0
    while time.time() < limite and not manual:
        # una ronda en ego-browser (su salida llega entera al terminar)
        entrada = {"url": url, "archivo": archivo, "espacio": nombre, "reanudar": reanudar,
                   "plazo": int(max(limite - time.time(), 30) * 1000)}
        salida = ego(f"const ENTRADA = {json.dumps(entrada, ensure_ascii=False)};\n" + fuente,
                     timeout=int(limite - time.time()) + 120)
        res = None
        for l in salida.splitlines():
            if l.startswith("PASO "):
                print(f"     · {l[5:]}", flush=True)
            elif m := re.search(r"RESULTADO (\{.*\})\s*$", l):
                try:
                    res = json.loads(m.group(1))
                except ValueError:
                    pass
        if res is None:
            res = ({"estado": "usuario"} if re.search(r"with the user|browser commands are paused", salida)
                   else {"estado": "error", "motivo": " ".join(salida.split())[-200:]})
        if res["estado"] not in ("verificacion", "usuario"):
            break
        # el control es del usuario: avisar y esperar a que lo devuelva (o a que baje él el PDF)
        verificaciones += 1
        print("   ⚠ VERIFICACIÓN DE USUARIO en ego lite" + (f" ({res['url'][:80]})" if res.get("url") else "") + ":\n"
              "     márcala tú en la ventana y devuélvele el control al agente; el script sigue solo.\n"
              "     (O descarga tú el PDF: se toma de ~/Downloads.)", flush=True)
        avisar_usuario("Verificación de usuario: márcala en ego lite y devuelve el control al agente")
        reanudar, ultimo = None, 0
        while time.time() < limite and not manual and not reanudar:
            time.sleep(3)
            if not any(n.endswith(".crdownload") for n in os.listdir(DESCARGAS)):
                for ruta in pdfs_nuevos(inicio):                          # el usuario lo bajó por su cuenta
                    tam = os.path.getsize(ruta)
                    if vistos.get(ruta) == tam and tam > 0 and es_pdf(open(ruta, "rb").read(1024)):
                        manual = ruta
                        break
                    vistos[ruta] = tam
            if not manual and time.time() - ultimo > 6:
                ultimo = time.time()
                ident, dueno = espacio_ego(nombre)
                if ident is None or dueno == "user":                       # cerró o terminó la tarea en ego lite
                    res = {"estado": "cerrado", "motivo": "el espacio de ego lite se cerró o se terminó a mano"}
                    break
                if dueno == "agent":                                       # devolvió el control
                    reanudar = ident
                    print("     · control devuelto: se retoma", flush=True)
        if res.get("estado") == "cerrado" or (not reanudar and not manual):
            break
    ident, dueno = espacio_ego(nombre)
    if ident is not None and dueno == "agent":
        cierre = ego(f"const task = await taskSpace({ident}); await task.finish({{ keep: [] }}); console.log('CERRADO');",
                     timeout=60)
        print("   · espacio de ego-browser cerrado (las pestañas que abriste tú quedan abiertas)" if "CERRADO" in cierre
              else f"   · no se pudo cerrar el espacio {ident} de ego-browser ({cierre.strip()[-160:]}); cerrarlo a mano")
    elif ident is not None:
        print(f"   · el espacio «{nombre}» (id {ident}) quedó en tus manos en ego lite: ciérralo ahí cuando termines. "
              "Si marcaste la verificación pero el script no siguió, repetir con --navegador: el navegador la recuerda.")
    if manual:
        shutil.copyfile(manual, destino)
        return f"descargado por ti en el navegador ({os.path.basename(manual)}; queda también en ~/Downloads)", ""
    if res and res.get("estado") == "ok" and os.path.isfile(archivo) and es_pdf(open(archivo, "rb").read(1024)):
        os.replace(archivo, destino)
        return f"ego-browser ({'visor del PDF' if res.get('via') == 'visor' else 'descarga'}" + \
            (", tras tu verificación" if verificaciones else "") + ")", ""
    if os.path.exists(archivo):
        os.replace(archivo, destino + ".rechazado")   # no era un PDF (p. ej. una página de error)
    motivo = (res or {}).get("motivo") or (res or {}).get("estado") or f"no apareció el PDF en {espera_min} min"
    return None, f"no apareció un PDF nuevo: {motivo}"


# --- 4. nombre: año y sigla -----------------------------------------------------------------------------------------
# Comienzo de los avisos que dan confianza media en nombre_pdf.procesar (la lista «media»).
MEDIA = ("datos leídos del PDF", "el título coincide solo", "identificado por búsqueda del título", "sin año en la fuente",
         "el PDF menciona solo el año en línea", "el año ", "la fuente da solo el año en línea", "apellido en mayúsculas",
         "el primer autor es un grupo", "sin primer autor", "el apellido «", "nombre inválido")
SOLO_ONLINE = "el PDF menciona solo el año en línea"


def confirmar_anio(res):
    """REVISAR solo porque el PDF es la versión en línea (trae el año en línea, no el del ejemplar): si PubMed y
    Crossref dan el mismo año del ejemplar, el nombre es seguro. Devuelve el aviso o None."""
    media = [a for a in res["avisos"] if a.startswith(MEDIA)]
    if res["estado"] != "REVISAR" or not media or any(not a.startswith(SOLO_ONLINE) for a in media):
        return None
    if not (res["doi"] and res["fuentes"].startswith("año:PubMed")):
        return None
    ok, cr = nombre_pdf.crossref(res["doi"])
    if cr and cr["anio_fuente"] == "Crossref (ejemplar)" and cr["anio"] == res["anio"]:
        return (f"año del ejemplar {res['anio']} confirmado en PubMed y en Crossref: el PDF es la versión publicada en "
                "línea antes del ejemplar (pasa a LISTO)")
    return None


ESPANOL = {"chil", "esp", "argent", "mex", "colomb", "peru", "urug", "venez", "cuba", "bras"}


def proponer_sigla(abrev, filas):
    """Sigla según «Cómo se asigna una sigla» (Siglas de revistas). Devuelve (sigla, criterio, alternativa) o
    (None, motivo, None). Las reglas 1 y 8 («conocida», «reconocible») las decide una persona."""
    palabras = re.findall(r"[^\W\d_]+", abrev or "")
    if not palabras:
        return None, "sin abreviatura de la revista", None
    usadas = {f["sigla"].lower() for f in filas}
    nlm = re.sub(r'[\s.\\/:*?"<>|#^\[\]_]+', "", abrev)
    if palabras[0].lower() in ("rev", "revista") and ESPANOL & {p.lower() for p in palabras}:
        return None, "revista en español: regla 9 (R + país + área), elegirla a mano", None
    if len(palabras) == 1:
        sigla, criterio = palabras[0], "una palabra (regla 3)"
    else:
        iniciales = "".join("An" if re.match(r"(an(a)?esth|anestes)", p, re.I) else p[0].upper()
                            for p in palabras if p.lower() not in PALABRAS_VACIAS)
        if len(iniciales) >= 4:
            sigla, criterio = iniciales, "iniciales de la abreviatura NLM (reglas 2 y 9)"
        else:
            sigla, criterio = nlm, "NLM sin espacios (reglas 5 y 8: sigla de 2 o 3 letras)"
    if sigla.lower() in usadas:
        sigla, criterio = nlm, "NLM sin espacios (regla 4: la sigla ya existe)"
        if sigla.lower() in usadas:
            return None, "la abreviatura NLM ya es la sigla de otra revista: elegirla a mano", None
    alternativa = nlm if nlm != sigla and nlm.lower() not in usadas else None
    return sigla, criterio, alternativa


def nombre_completo(res):
    if res["pmid"]:
        ok, m = nombre_pdf.pm_resumen(res["pmid"])
        if m and m["revistas"][1]:
            return m["revistas"][1]
    if res["doi"]:
        ok, m = nombre_pdf.crossref(res["doi"])
        if m and m["revistas"][1]:
            return m["revistas"][1]
    return res["revista_abrev"]


def agregar_sigla(res, sigla, filas):
    """Agrega la fila de la revista al final de la tabla de Siglas de revistas, aprobada (la aprobó el usuario al pedir
    --sigla). No agrega si la sigla ya existe o tiene caracteres no permitidos."""
    if sigla.lower() in {f["sigla"].lower() for f in filas} or re.search(r'[\s_/\\:*?"<>|#^\[\]]', sigla):
        return False
    texto = open(nombre_pdf.GLOSARIO, encoding="utf-8").read()
    lineas = texto.split("\n")
    ultima = max(i for i, l in enumerate(lineas) if l.startswith("| `"))
    fuente = "PubMed" if res["pmid"] else "Crossref"
    criterio = next((c for s, c, _ in [proponer_sigla(res["revista_abrev"], filas)] if s == sigla), "aprobada por ti")
    fila = (f"| `{sigla}` | sí | {res['revista_abrev']} | {nombre_completo(res).replace('|', '-')} | 1 | {fuente} | "
            f"{criterio} | Aprobada {date.today().isoformat()} al agregar {res['autor']} {res['anio']} con agregar_articulo.py |")
    lineas.insert(ultima + 1, fila)
    open(nombre_pdf.GLOSARIO, "w", encoding="utf-8").write("\n".join(lineas))
    return True


# --- 5. vault -------------------------------------------------------------------------------------------------------
# Nombres completos que PubMed trae como autor colectivo y no son la sigla (para proponer la sociedad de una guía).
ALIAS_SOCIEDAD = [("american heart association", "AHA"), ("american college of cardiology", "ACC"),
                  ("american society of anesthesiologists", "ASA"), ("european society of cardiology", "ESC"),
                  ("european society of anaesthesiology", "ESAIC"), ("european resuscitation council", "ERC"),
                  ("difficult airway society", "DAS"), ("society of cardiovascular anesthesiologists", "SCA"),
                  ("american society of regional anesthesia", "ASRA"), ("european society of regional anaesthesia", "ESRA"),
                  ("association of anaesthetists", "AAGBI"), ("world health organization", "WHO"),
                  ("society for neuroscience in anesthesiology", "SNACC"),
                  ("international liver transplantation society", "ILTS"), ("liver intensive care group of europe", "LICAGE")]


def es_guia(pmid):
    """True si PubMed tipifica el registro como Practice Guideline o Guideline (esummary, pubtype)."""
    ok, d = nombre_pdf.pedir(nombre_pdf.E + "esummary.fcgi?" + urllib.parse.urlencode(
        {"db": "pubmed", "id": pmid, "retmode": "json", "tool": "vault-apuntes"}))
    tipos = (((d or {}).get("result") or {}).get(str(pmid)) or {}).get("pubtype") or []
    return any(t in ("Practice Guideline", "Guideline") for t in tipos)


def proponer_sociedad(res):
    """Sociedad de la lista de validar_guias.py que aparece en el autor colectivo o el título; None si no hay una clara."""
    from validar_guias import SOCIEDADES_APROBADAS
    texto = f"{res.get('autor', '')} {res.get('titulo_completo', '')}"
    bajo = texto.lower()
    halladas = {sig for nom, sig in ALIAS_SOCIEDAD if nom in bajo}
    halladas |= {sig for sig in SOCIEDADES_APROBADAS if len(sig) >= 3 and re.search(rf"(?<![A-Za-z]){re.escape(sig)}(?![A-Za-z])", texto)}
    for compuesta in ("AHA-ACC", "ESAIC-ESRA", "ASRA-ESRA", "ILTS-LICAGE"):      # dos sociedades que firman juntas → la sigla compuesta
        a, b = compuesta.split("-")
        if {a, b} <= halladas and compuesta in SOCIEDADES_APROBADAS:
            return compuesta
    return next(iter(halladas)) if len(halladas) == 1 else None


def poner_etiqueta(ruta_ficha, etiqueta):
    """Agrega la etiqueta a `tags:` en el frontmatter de la ficha (como la conserva fichas_pdf.py). No usa
    `obsidian property:set … type=list`, que cambia el tipo global de `tags` en .obsidian/types.json."""
    txt = open(ruta_ficha, encoding="utf-8").read()
    m = re.match(r"---\n(.*?\n)---\n", txt, re.S)
    if not m:
        return False
    fm = m.group(1)
    if re.search(rf"^tags:[ \t]*\n(?:[ \t]+- .*\n)*?[ \t]+- {re.escape(etiqueta)}[ \t]*$", fm, re.M):
        return True
    if re.search(r"^tags:[ \t]*\n", fm, re.M):
        fm = re.sub(r"(^tags:[ \t]*\n(?:[ \t]+- .*\n)*)", lambda k: k.group(1) + f"  - {etiqueta}\n", fm, count=1, flags=re.M)
    else:
        fm += f"tags:\n  - {etiqueta}\n"
    open(ruta_ficha, "w", encoding="utf-8").write("---\n" + fm + "---\n" + txt[m.end():])
    return True


def md5_corto(ruta):
    return hashlib.md5(open(ruta, "rb").read()).hexdigest()[:8]


def nombre_vault():
    """Nombre exacto del vault según el CLI (config_vault.py: config.json o el nombre de la carpeta)."""
    return cv.nombre_vault(timeout=15) or None


def obsidian_ve(ruta_rel):
    """True/False si Obsidian (CLI) ve el archivo; None si el CLI no responde."""
    vault = nombre_vault()
    if not vault:
        return None
    codigo = f"app.vault.getAbstractFileByPath({json.dumps(ruta_rel)}) ? 'SI' : 'NO'"
    try:
        p = subprocess.run(["obsidian", f"vault={vault}", "eval", f"code={codigo}"],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)
    except Exception:
        return None
    out = p.stdout.strip()
    return True if out.endswith("SI") else False if out.endswith("NO") else None


def cambiar_autor(nombre, autor):
    """Reemplaza el campo Autor de `[_]Año_Sigla_Autor_Título.pdf`, conservando el marcador «_» inicial."""
    m = nombre_pdf.marcador(nombre)
    partes = nombre[len(m):].split("_", 3)
    partes[2] = autor
    return m + "_".join(partes)


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        sys.exit(__doc__)
    banderas = {"--ejecutar", "--aceptar", "--permitir-duplicado", "--institucional", "--sin-zotero",
                "--sin-agregar-zotero", "--forzar", "--navegador", "--como-articulo", "--sin-institucional",
                "--sin-espera", "--desde-cola"}
    originales = sys.argv[1:]
    op, entrada, carpeta, pdf_local, coleccion, sigla_nueva, espera_min = set(), None, None, None, None, None, 10
    sociedad, etiqueta, autor_fijo = None, None, None
    while a:
        x = a.pop(0)
        if x in banderas:
            op.add(x)
        elif x in ("--carpeta", "--pdf", "--coleccion", "--sigla", "--espera", "--sociedad", "--etiqueta", "--autor"):
            if not a:
                sys.exit(f"{x} necesita un valor")
            v = a.pop(0)
            if x == "--carpeta":
                carpeta = nfc(v.strip().strip("/"))
            elif x == "--pdf":
                pdf_local = os.path.abspath(os.path.expanduser(v))
            elif x == "--espera":
                if not v.isdigit():
                    sys.exit("--espera necesita los minutos (número entero)")
                espera_min = int(v)
            elif x == "--sigla":
                sigla_nueva = v.strip().strip("`")
            elif x == "--sociedad":
                sociedad = v.strip().strip("`")
            elif x == "--etiqueta":
                etiqueta = v.strip().lstrip("#")
            elif x == "--autor":
                autor_fijo = nombre_pdf.campo(nfc(v))
                if not autor_fijo or autor_fijo != nfc(v).strip():
                    sys.exit("--autor: el nombre no puede estar vacío ni llevar «_», «/» ni caracteres prohibidos en nombres de archivo.")
            else:
                coleccion = v
        elif x.startswith("--"):
            sys.exit(f"Opción desconocida: {x}")
        elif entrada is None:
            entrada = x
        else:
            sys.exit("Un artículo por vez.")
    if not carpeta:
        sys.exit("Falta --carpeta (carpeta del vault donde queda el PDF, junto a su futuro apunte).")
    if os.path.isabs(carpeta) and carpeta.startswith(nfc(VAULT)):
        carpeta = os.path.relpath(carpeta, nfc(VAULT))
    if not os.path.isdir(os.path.join(VAULT, carpeta)):
        sys.exit(f"La carpeta no existe en el vault: {carpeta} (se crea a mano, para no inventar rutas).")
    if pdf_local and not os.path.isfile(pdf_local):
        sys.exit(f"No existe el PDF: {pdf_local}")
    if not entrada and not pdf_local:
        sys.exit("Falta el enlace o identificador (o --pdf).")
    ejecutar = "--ejecutar" in op

    # 1. identificador
    print("1. Identificador")
    r = {}
    if entrada:
        r, como = identificar(entrada)
        if not r:
            sys.exit(f"   ✗ {como}")
        print(f"   {como}: " + " · ".join(f"{k.upper()} {v}" for k, v in r.items()))
    else:
        print("   sin identificador: lo busca nombre_pdf.py en el texto del PDF")
    epmc = tc.europe_pmc(r) if r else {}
    if epmc is None:
        print("   Europe PMC sin respuesta (red): se sigue con lo que hay")
        epmc = {}
    if epmc:
        print(f"   {epmc.get('authorString', '')[:80]} · {epmc.get('title', '')[:110]} · "
              f"{epmc.get('journalTitle', '')} {epmc.get('pubYear', '')}")
        print("   " + " · ".join(f"{k.upper()} {r[k]}" for k in ("pmid", "doi", "pmcid") if r.get(k)))
    elif r:
        print("   (no está en Europe PMC; nombre_pdf.py lo busca en PubMed y Crossref)")

    # 2. duplicados
    print("2. ¿Ya está en el vault?")
    if r:
        dup = fichas_con(r)
        for ficha, pdf in dup:
            print(f"   ✓ ya está: [[Adjuntos/Fichas de PDF/{ficha[:-3]}]] → {pdf}")
        if dup and "--permitir-duplicado" not in op:
            tc.institucional.quitar_de_cola(r.get("doi"))
            sys.exit("   Detenido: el artículo ya tiene ficha (usar --permitir-duplicado para otra copia en otra carpeta).")
        if not dup:
            print("   no hay ficha con ese DOI o PMID")
    else:
        print("   se comprueba en el paso 4, cuando nombre_pdf.py identifique el PDF")

    # 3. PDF
    print("3. PDF")
    ident = r.get("pmid") or r.get("pmcid") or re.sub(r"[^a-z0-9.]+", "_", r.get("doi", ""))[:60] or "local"
    trabajo = os.path.join(CACHE, ident)
    os.makedirs(trabajo, exist_ok=True)
    pdf_tmp = os.path.join(trabajo, "articulo.pdf")
    if pdf_local:
        if not es_pdf(open(pdf_local, "rb").read(1024)):
            sys.exit(f"   ✗ {pdf_local} no es un PDF")
        if not (os.path.exists(pdf_tmp) and os.path.samefile(pdf_local, pdf_tmp)):   # --pdf con el ya bajado: se usa tal cual
            shutil.copyfile(pdf_local, pdf_tmp)
        fuente = f"archivo local ({os.path.basename(pdf_local)})"
    elif os.path.isfile(pdf_tmp) and "--forzar" not in op:
        fuente = "ya bajado antes en " + trabajo
    else:
        if not r:
            sys.exit("   ✗ sin identificador no se puede bajar: pasar --pdf")
        fuente, notas = bajar_pdf(r, epmc, pdf_tmp, "--sin-zotero" not in op,
                                  "--sin-institucional" not in op)   # --institucional: aceptado, ya es lo normal
        if not fuente and tc._sesion_vencida[0]:   # sin sesión: a la cola y, salvo --sin-espera, abrir el ingreso y seguir
            fuente = esperar_sesion(r, epmc, pdf_tmp, carpeta, opciones_cola(originales), notas,
                                    0 if op & {"--sin-espera", "--desde-cola"} else espera_min, "--desde-cola" in op)
        if not fuente:
            for n in notas:
                print(f"   · {n}")
            destino = (f"https://pmc.ncbi.nlm.nih.gov/articles/{r['pmcid']}/" if r.get("pmcid") else
                       f"https://doi.org/{r['doi']}" if r.get("doi") else f"https://pubmed.ncbi.nlm.nih.gov/{r.get('pmid')}/")
            if "--navegador" not in op:
                sys.exit(f"   ✗ no se consiguió el PDF. Repetir con --navegador (ego-browser abre {destino} y lo baja; si "
                         "pide una verificación, la marcas tú y sigue solo) o bajarlo y pasarlo con --pdf RUTA.")
            fuente, motivo = via_navegador(destino, pdf_tmp, espera_min)
            if not fuente:
                sys.exit(f"   ✗ {motivo}: repetir con --navegador o pasar el PDF con --pdf RUTA.")
    paginas, esperadas = tc.paginas_pdf(pdf_tmp), tc.paginas_esperadas(epmc)
    aviso_pag = f" ⚠ PDF incompleto: {paginas} de {esperadas} páginas" if (paginas and esperadas and paginas < esperadas) else ""
    print(f"   ✓ {fuente} · {paginas or '?'} páginas{aviso_pag}")
    if "--desde-cola" not in op:            # el PDF ya está y hay quien vea el resultado: sale de la cola
        tc.institucional.quitar_de_cola(r.get("doi"), carpeta)
    aviso_manuscrito = ""
    motivo = suplemento(pdf_tmp, paginas, esperadas)
    if motivo and not suplemento(pdf_tmp, None, None):   # rechazado solo por el número de páginas: ¿manuscrito aceptado?
        senal = tc.institucional.es_manuscrito(pdf_tmp, (epmc or {}).get("title"),
                                               re.sub(r"\s+\S+$", "", (epmc or {}).get("authorString", "").split(",")[0].strip(" .")),
                                               r.get("doi"))
        if senal:
            aviso_manuscrito = f"parece el manuscrito aceptado, no la versión final de la revista: {senal}, {motivo}"
            print(f"   ⚠ {aviso_manuscrito}")
            motivo = ""
    if motivo:
        os.replace(pdf_tmp, os.path.join(trabajo, "suplemento.rechazado.pdf"))   # al repetir se vuelve a buscar
        sys.exit(f"   ✗ el PDF no es el artículo sino material suplementario ({motivo}). Repetir con --navegador y "
                 "descargar el PDF del artículo, o pasarlo con --pdf RUTA.")

    # 4. nombre
    print("4. Nombre")
    filas, idx = nombre_pdf.leer_glosario(nombre_pdf.GLOSARIO)
    res = nombre_pdf.procesar(pdf_tmp, idx, r.get("doi") or None, None if r.get("doi") else (r.get("pmid") or None))
    if res["estado"] == "SIGLA_FALTA" and sigla_nueva:
        if not agregar_sigla(res, sigla_nueva, filas):
            sys.exit(f"   ✗ la sigla «{sigla_nueva}» ya está en el glosario o no es válida (Siglas de revistas, reglas 6 y 7).")
        print(f"   ✓ sigla `{sigla_nueva}` agregada a Siglas de revistas (aprobada) para «{res['revista_abrev']}»")
        filas, idx = nombre_pdf.leer_glosario(nombre_pdf.GLOSARIO)
        res = nombre_pdf.procesar(pdf_tmp, idx, r.get("doi") or None, None if r.get("doi") else (r.get("pmid") or None))
    if autor_fijo and res["nombre"]:
        res["nombre"] = cambiar_autor(res["nombre"], autor_fijo)
        res["avisos"].append(f"autor fijado con --autor: «{autor_fijo}» (propuesto «{res['autor']}»)")
        res["autor"] = autor_fijo
    if confirmado := confirmar_anio(res):
        res["estado"], res["confianza"] = "LISTO", "alta"
        res["avisos"].append(confirmado)
    if aviso_manuscrito:
        res["avisos"].append(aviso_manuscrito)
        if res["estado"] == "LISTO":
            res["estado"], res["confianza"] = "REVISAR", "media"
    guia = False
    if res["nombre"] and "--como-articulo" not in op and (res.get("pmid") or r.get("pmid")) and es_guia(res.get("pmid") or r["pmid"]):
        from validar_guias import SOCIEDADES_APROBADAS
        soc = sociedad or proponer_sociedad(res)
        if soc and soc not in SOCIEDADES_APROBADAS:
            sys.exit(f"   ✗ la sociedad «{soc}» no está en la lista de validar_guias.py (SOCIEDADES_APROBADAS).")
        if not soc:
            sys.exit("   ✗ PubMed lo tipifica como guía, pero no se reconoce la sociedad en el autor ni el título. Repetir con "
                     "--sociedad SIGLA (de validar_guias.py) o con --como-articulo si no es una guía.")
        titulo_nombre = res["nombre"].lstrip("_").split("_", 3)[3][:-4]
        res["nombre_articulo"], res["nombre"], guia = res["nombre"], f"{res['anio']}_{soc}_{titulo_nombre}.pdf", True
        print(f"   · PubMed lo tipifica como guía: se nombra Año_Sociedad_Título (sociedad {soc}"
              + ("" if sociedad else ", propuesta por el autor o el título; otra con --sociedad") + ")")
    destino_rel = nfc(os.path.join(carpeta, res["nombre"])) if res["nombre"] else ""
    if destino_rel and os.path.exists(os.path.join(VAULT, destino_rel)):
        res["estado"] = "COLISION"
        res["avisos"].append("ya existe un archivo con ese nombre en la carpeta")
    print(f"   [{res['estado']}] {res['nombre'] or '(sin nombre)'}")
    print("   " + " · ".join(x for x in [f"año {res['anio']}" if res["anio"] else "", f"sigla {res['sigla']}" if res["sigla"] else "",
                                         f"revista «{res['revista_abrev']}»" if res["revista_abrev"] else "",
                                         f"autor {res['autor']}" if res["autor"] else "",
                                         f"DOI {res['doi']}" if res["doi"] else "", f"PMID {res['pmid']}" if res["pmid"] else ""] if x))
    for av in res["avisos"]:
        print(f"   · {av}")
    if aviso_pag:
        res["avisos"].append(aviso_pag.strip(" ⚠"))
    if r and res["doi"] and r.get("doi") and res["doi"].lower() != r["doi"].lower():
        sys.exit(f"   ✗ el DOI identificado ({res['doi']}) no es el pedido ({r['doi']}): revisar el PDF.")
    if not r and (res["doi"] or res["pmid"]):  # con --pdf sin identificador: ahora sí se pueden buscar duplicados
        dup = fichas_con({"doi": res["doi"], "pmid": res["pmid"]})
        for ficha, pdf in dup:
            print(f"   ✓ ya está: [[Adjuntos/Fichas de PDF/{ficha[:-3]}]] → {pdf}")
        if dup and "--permitir-duplicado" not in op:
            sys.exit("   Detenido: el artículo ya tiene ficha (usar --permitir-duplicado).")
    aceptables = {"LISTO"} | ({"REVISAR", "SIGLA_NO_APROBADA"} if "--aceptar" in op else set())
    if res["estado"] not in aceptables:
        consejo = {"REVISAR": "revisar los avisos; si el nombre está bien, repetir con --aceptar",
                   "SIGLA_NO_APROBADA": "aprobar la sigla en Siglas de revistas o repetir con --aceptar",
                   "SIGLA_FALTA": "agregar la revista a 00 Sistema/Vocabularios/Siglas de revistas.md y repetir",
                   "SIN_METADATOS": "pasar el DOI o el PMID correcto",
                   "COLISION": "ya hay un archivo con ese nombre en la carpeta (¿el mismo artículo?)"}.get(
                       res["estado"], "revisar")
        if res["estado"] == "SIGLA_FALTA":
            sigla, criterio, alternativa = proponer_sigla(res["revista_abrev"], filas)
            if sigla:
                print(f"   Sigla propuesta: `{sigla}`, por {criterio}" + (f"; alternativa `{alternativa}`" if alternativa else "")
                      + f". Revista: {nombre_completo(res)}.")
                consejo = (f"si apruebas la sigla, repetir con --sigla {sigla} (la agrega al glosario como aprobada); "
                           "con otra, --sigla OTRA")
            else:
                consejo = f"{criterio}; repetir con --sigla ELEGIDA"
        sys.exit(f"   Detenido ({res['estado']}): {consejo}. El PDF queda en {pdf_tmp} (no se vuelve a bajar).")
    print(f"   → {destino_rel}")
    coleccion = coleccion or "/".join([tc.RAIZ_ZOTERO] + carpeta.split("/"))
    if not ejecutar:
        print(f"\nPropuesta, sin cambios en el vault. Para aplicar, repetir con --ejecutar "
              f"(copia el PDF, crea la ficha y lo agrega a Zotero en «{coleccion}»).")
        return

    # 5. vault
    print("5. Vault")
    destino_abs = os.path.join(VAULT, destino_rel)
    if os.path.exists(destino_abs):
        sys.exit(f"   ✗ ya existe {destino_rel}: no se sobrescribe")
    shutil.copyfile(pdf_tmp, destino_abs)
    print(f"   ✓ PDF copiado: {destino_rel}")
    tc.institucional.quitar_de_cola(r.get("doi"), carpeta)
    item = dict(res, ruta_actual=destino_rel, nombre=os.path.basename(destino_rel), estado="AGREGADO",
                estado_nombre="normalizado", categoria="guia" if guia else "articulo", **({"sociedad": soc} if guia else {}))
    lote = os.path.join(trabajo, "ficha.json")
    json.dump([item], open(lote, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    p = subprocess.run([sys.executable, "-I", os.path.join(DIR_SCRIPTS, "fichas_pdf.py"), lote],
                       cwd=VAULT, capture_output=True, text=True)
    ficha = None
    for nombre in os.listdir(FICHAS):
        if nombre.endswith(".md"):
            with open(os.path.join(FICHAS, nombre), encoding="utf-8") as f:
                if f'pdf: "[[{destino_rel}]]"' in f.read(3000):
                    ficha = nombre
                    break
    if p.returncode or not ficha:
        print(f"   ✗ ficha no creada: {(p.stderr or p.stdout).strip()[-300:]}")
    else:
        print(f"   ✓ ficha: [[Adjuntos/Fichas de PDF/{ficha[:-3]}]]")
        if etiqueta:
            print(f"   ✓ etiqueta `{etiqueta}` en la ficha" if poner_etiqueta(os.path.join(FICHAS, ficha), etiqueta)
                  else "   · etiqueta no agregada: la ficha no tiene frontmatter")
        try:                                   # abstract oficial al final de la ficha (abstracts_fichas.py)
            import abstracts_fichas
            c, _ = abstracts_fichas.procesar([os.path.join(FICHAS, ficha)], verboso=False)
            fuente = next((k for k in ("pubmed", "europepmc", "crossref") if c[k]), None)
            print("   ✓ abstract en la ficha (" + {"pubmed": "PubMed", "europepmc": "Europe PMC",
                                                    "crossref": "Crossref"}[fuente] + ")" if fuente
                  else "   · abstract: no disponible en PubMed, Europe PMC ni Crossref (queda anotado en la ficha)")
        except Exception as e:                 # el abstract no debe impedir agregar el artículo
            print(f"   · abstract no agregado ({e}); repetir con abstracts_fichas.py --ficha")

    agregado = None
    if "--sin-agregar-zotero" not in op and (res["pmid"] or res["doi"]):
        ref = {"pmid": res["pmid"], "doi": res["doi"]}
        agregado = tc.agregar_a_zotero([ref], [True], coleccion, tc.Zotero())

    # verificación
    print("Verificación")
    md5 = md5_corto(destino_abs)
    huella = ""
    if ficha:
        m = re.search(r'^huella_md5:\s*"([0-9a-f]+)"', open(os.path.join(FICHAS, ficha), encoding="utf-8").read(), re.M)
        huella = m.group(1) if m else ""
    print(f"   · PDF en disco: {'sí' if os.path.isfile(destino_abs) else 'NO'} · huella {md5} "
          + ("= ficha" if huella == md5 else f"≠ ficha ({huella or 'sin huella'})"))
    ve = obsidian_ve(destino_rel)
    print("   · Obsidian ve el archivo: " + {True: "sí", False: "todavía no (puede tardar con OneDrive; repetir la "
                                                         "comprobación)", None: "no se pudo consultar el CLI"}[ve])
    print("   · Zotero: " + {True: f"agregado a «{coleccion}»", False: "no agregado (ver arriba)",
                              None: "no se pidió"}[agregado])


if __name__ == "__main__":
    try:
        main()
    finally:   # si este artículo se bajó con la sesión, se aprovecha para los que la esperaban (también si main() se detuvo)
        if "--desde-cola" not in sys.argv and tc._sesion_vigente[0]:
            tc.institucional.procesar_cola()
