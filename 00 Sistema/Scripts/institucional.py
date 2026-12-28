"""Descarga PDF de artículos con el acceso institucional del usuario (OpenAthens), sin leer capturas de pantalla.

Configuración (opcional): la sección «institucional» de «00 Sistema/config.json» (activo, nombre, openathens_redirector,
texto_reconocimiento, pagina_prueba). Sin ella el script no hace nada. Este sistema nunca lee ni guarda las
credenciales: la sesión se inicia en el navegador, a mano o (opcional, ingreso_automatico) con la clave que el usuario
guardó en él: ingreso.js elige la cuenta y pulsa el botón, una sola vez por clave.

Uso: python3 -I "00 Sistema/Scripts/institucional.py" --iniciar-sesion   (una vez; ver abajo)
     python3 -I "00 Sistema/Scripts/institucional.py" --comprobar         (¿sigue abierta la sesión?)
     python3 -I "00 Sistema/Scripts/institucional.py" --pendientes        (los ítems de Zotero con la etiqueta
                                                                          pendiente-texto-completo: baja, verifica, adjunta)
     python3 -I "00 Sistema/Scripts/institucional.py" 10.1016/j.wneu.2023.06.032 [DOI …] [--salida DIR]
     python3 -I "00 Sistema/Scripts/institucional.py" --ver-cola | --cola | --quitar-cola DOI   (artículos que esperan la sesión)
     python3 -I "00 Sistema/Scripts/institucional.py" --cerrar            (cierra los espacios de ego-browser)
  El espacio de descargas se cierra solo al terminar el proceso, si sigue en manos del agente (2026-12-15).
  También se activa desde texto_completo.py con --institucional (apagado por defecto).
  Necesita ego lite (ego-browser), red y Zotero 10 abierto (para --pendientes): ejecutar fuera del sandbox.

Cómo funciona (probado el 2026-10-27 con ScienceDirect):
 - La institución entra por OpenAthens: <openathens_redirector><dirección de la editorial>, p. ej.
   https://go.openathens.net/redirector/<dominio de tu institución>?url=… (pregúntalo en tu biblioteca).
   Solo autentica las direcciones de editoriales que el redirector conoce (sciencedirect.com sí; doi.org no;
   thelancet.com da 404), por eso el DOI se resuelve antes con Crossref a la dirección real, y para los DOI de
   Elsevier (10.1016) se prueba primero la de ScienceDirect, armada con el PII.
 - La sesión se inicia UNA vez a mano (--iniciar-sesion: se abre una ventana de ego-browser y se le pasa el control;
   el usuario entra con la cuenta de su institución) y queda guardada en el navegador. Los espacios de trabajo nuevos
   la heredan. Este script nunca ve ni guarda la contraseña.
 - Si la sesión venció al agregar un artículo, agregar_articulo.py lo anota en la cola (00 Sistema/Datos/
   cola_institucional.json, fuera de git), abre la ventana, avisa y espera (10 min): cuando el usuario entra, sigue solo.
   --iniciar-sesion hace la misma espera y después baja la cola (--sin-espera: solo abre la ventana). Durante la espera
   solo se lee el título de la pestaña. La cola va de a uno, con pausa, hasta 10 por pasada y 3 intentos por artículo.
 - Por cada DOI, institucional.js (corre dentro de ego-browser) abre el redirector, lee del DOM el enlace al PDF
   (citation_pdf_url, o el «View PDF» del mismo PII), lo descarga con la sesión y lo guarda. ScienceDirect responde
   primero con una verificación anti-robot que solo resuelve un navegador real; el script navega al enlace y deja
   que termine en el PDF firmado. Todo el diagnóstico es texto: no hay capturas.
 - Cada PDF se verifica antes de usarse: debe traer el DOI o el título del artículo en sus 2 primeras páginas y
   no tener menos páginas que el rango publicado (Crossref). Si no coincide, se descarta y se informa (queda como
   .rechazado). Si excede las páginas pero es un manuscrito aceptado (es_manuscrito), el estado es «revisar» y queda
   como .manuscrito: no se adjunta a Zotero, y agregar_articulo.py lo propone en REVISAR. Un escaneo sin texto seleccionable solo puede comprobarse por el número de páginas: se acepta con
   el aviso «escaneado» y conviene mirar su primera página.
 - Con --pendientes: adjunta el PDF al ítem con zotero-cli attach, quita la etiqueta y, si el ítem ya tenía PDF,
   solo quita la etiqueta. Un ítem duplicado con el mismo DOI no se borra ni se fusiona (eso lo decide el usuario).
 - Va despacio y de a uno (PAUSA s entre artículos); se detiene sin insistir ante «sin sesión» o tres retos seguidos
   (verificación anti-robot, 403). Las editoriales prohíben las descargas masivas automáticas: es para los pocos
   artículos pendientes de un apunte, no para bajar bibliotecas.
"""
import atexit, contextlib, fcntl, json, os, re, shutil, subprocess, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402

DIR_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
EGO = shutil.which("ego-browser") or os.path.expanduser("~/.local/bin/ego-browser")
_INST = cv.CFG["institucional"]
NOMBRE = _INST.get("nombre") or "institución"
REDIRECTOR = _INST.get("openathens_redirector") or ""
RECONOCE = _INST.get("texto_reconocimiento") or ""
ACTIVO = bool(_INST.get("activo") and REDIRECTOR)
ESPACIO = "pdf institucional"
ESPACIO_LOGIN = "iniciar sesion institucional"
ZOTERO_API = "http://127.0.0.1:23119/api/users/0/"
ETIQUETA = "pendiente-texto-completo"
UA = "institucional.py (vault-apuntes)"
PAUSA = 8          # segundos entre artículos
# artículo de acceso restringido (config.json): si la sesión sirve, la página nombra a la institución
PAGINA_DE_PRUEBA = _INST.get("pagina_prueba") or ""
SALIDA = "/tmp/pdf-institucional"
# ingreso con la clave guardada en el navegador (config.json, apagado por defecto): opción de cuenta y sitio del formulario
OPCION = _INST.get("opcion_ingreso") or ""
DOMINIO_CLAVE = (_INST.get("dominio_ingreso") or "").lower()
INGRESO_AUTO = bool(ACTIVO and _INST.get("ingreso_automatico") and OPCION and DOMINIO_CLAVE)
VAULT = os.path.dirname(os.path.dirname(DIR_SCRIPTS))
COLA = os.path.join(VAULT, "00 Sistema", "Datos", "cola_institucional.json")   # local: fuera de git
ESPERA_MIN = 10    # minutos que se espera el inicio de sesión
RECHAZO = os.path.join(VAULT, "00 Sistema", "Datos", "ingreso_rechazado.json")   # la clave guardada no sirvió: no se repite
MAX_COLA = 10      # artículos de la cola por pasada (no es para bajar bibliotecas)
MAX_INTENTOS = 3   # tras estos fallos (que no sean de sesión) un artículo de la cola ya no se reintenta solo


# --- ego-browser ----------------------------------------------------------------------------------------------
_cierre = [False]   # ¿ya se registró el cierre del espacio de descargas al terminar el proceso?


def cerrar_espacio_descargas():
    """Cierra el espacio «pdf institucional» al terminar el proceso (antes quedaba abierto tras cada descarga),
    salvo que el usuario tenga el control (ownership `agentDelegatedToUser`). Usa `completeTaskSpace` de la API
    anterior, como --cerrar: institucional.js abre sus pestañas con esa API, y `finish()` de la nueva las trata como
    del usuario («unknown origin») y no las cierra. La sesión de OpenAthens queda en el navegador."""
    prog = (f"const n = {json.dumps(ESPACIO)}; const s = (await listTaskSpaces()).find(x => x.name === n); "
            "if (!s) console.log('CIERRE no existe'); "
            "else if (s.ownership === 'agentDelegatedToUser') console.log('CIERRE queda abierto: el usuario tiene el control'); "
            "else { const r = await completeTaskSpace(n, { keep: false }); console.log('CIERRE ' + (r && r.done ? 'cerrado' : 'no se cerró')); }")
    try:
        p = subprocess.run([EGO, "nodejs"], input=prog, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return
    m = re.search(r"CIERRE (.+)", (p.stdout or "") + (p.stderr or ""))   # console.log de ego-browser va a stderr
    if not m or m.group(1) not in ("cerrado", "no existe"):
        print(f"  ego-browser: el espacio «{ESPACIO}» {m.group(1) if m else 'no respondió al cerrarlo'}", file=sys.stderr)


def correr_js(modo, timeout=240, espacio=None, guion="institucional.js", **datos):
    """Ejecuta institucional.js (o `guion`) en ego-browser. Devuelve el dict de la línea «RESULTADO {json}»."""
    if not ACTIVO:
        return {"estado": "error", "motivo": "acceso institucional no configurado (config.json → institucional)"}
    if not os.path.exists(EGO):
        return {"estado": "error", "motivo": "ego-browser no está instalado (ver Scripts.md)"}
    if modo not in ("iniciar", "ingresar") and not _cierre[0]:   # el espacio de inicio de sesión es del usuario: no se cierra
        atexit.register(cerrar_espacio_descargas)
        _cierre[0] = True
    with open(os.path.join(DIR_SCRIPTS, guion), encoding="utf-8") as f:
        fuente = f.read()
    entrada = {"modo": modo, "espacio": espacio or (ESPACIO_LOGIN if modo == "iniciar" else ESPACIO),
               "redirector": REDIRECTOR, "reconoce": RECONOCE, **datos}
    programa = f"const ENTRADA = {json.dumps(entrada, ensure_ascii=False)};\n" + fuente
    try:
        p = subprocess.run([EGO, "nodejs"], input=programa, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"estado": "error", "motivo": f"ego-browser no respondió en {timeout} s"}
    for linea in reversed(((p.stdout or "") + "\n" + (p.stderr or "")).splitlines()):
        m = re.search(r"RESULTADO (\{.*\})\s*$", linea)   # el CLI puede anteponer espacios o un prefijo
        if m:
            try:
                return json.loads(m.group(1))
            except ValueError:
                break
    resto = ((p.stderr or p.stdout or "").strip().splitlines() or [f"sin salida (código {p.returncode})"])[-1]
    return {"estado": "error", "motivo": resto[:300]}


def cerrar_espacios():
    for nombre in (ESPACIO, ESPACIO_LOGIN):
        prog = f"try {{ const r = await completeTaskSpace({json.dumps(nombre)}, {{ keep: false }}); cliLog(JSON.stringify(r)) }} catch (e) {{ cliLog('no existe: ' + e.message) }}"
        p = subprocess.run([EGO, "nodejs"], input=prog, capture_output=True, text=True, timeout=60)
        print(f"  {nombre}: {(p.stdout or p.stderr).strip()[:100]}")


# --- inicio de sesión: abrir la ventana, avisar y esperar ---------------------------------------------------------
def espacio_login():
    """El último espacio de inicio de sesión en ego-browser ({} si no hay; None si ego-browser no respondió). Se leen solo su
    dueño y los títulos de sus pestañas: ni la página ni lo que el usuario escribe en ella."""
    prog = (f"const s = (await listTaskSpaces()).filter(x => x.name.startsWith({json.dumps(ESPACIO_LOGIN)})).sort((a, b) => b.id - a.id)[0]; "
            "console.log('LOGIN ' + JSON.stringify(s ? { dueno: s.ownership, titulos: s.recentTabTitles || [] } : {}))")
    try:
        p = subprocess.run([EGO, "nodejs"], input=prog, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"LOGIN (\{.*\})", (p.stdout or "") + (p.stderr or ""))
    try:
        return json.loads(m.group(1)) if m else None
    except ValueError:
        return None


def _llego(e):
    """¿La ventana ya pasó el inicio de sesión? Al terminar, OpenAthens lleva a ScienceDirect."""
    return any("sciencedirect" in t.lower() for t in e.get("titulos", []))


def avisar(texto):
    """Notificación de macOS con sonido y ego lite al frente."""
    for orden in (["osascript", "-e", f"display notification {json.dumps(texto, ensure_ascii=False)} with title "
                   "\"acceso institucional\" sound name \"Glass\""], ["open", "-b", "com.citrolabs.ego.lite"]):
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run(orden, capture_output=True, timeout=15)


def abrir_ingreso():
    """Abre la ventana de inicio de sesión y cede el control al usuario; si ya hay una esperando, la usa. (ok, motivo).
    Una ventana de un ingreso anterior es del usuario (el agente no puede usarla ni cerrarla): se abre otra."""
    e = espacio_login()
    if e and e.get("dueno") == "agentDelegatedToUser" and not _llego(e):
        return True, "la ventana ya estaba abierta"
    r = correr_js("iniciar", espacio=f"{ESPACIO_LOGIN} {time.strftime('%H%M%S')}" if e else None)
    return r.get("estado") == "entregado", r.get("motivo", "")


def ingreso_automatico(ceder):
    """Inicia la sesión con la clave que el navegador tiene guardada (ingreso.js): elige la cuenta y pulsa el botón. El
    script no ve la clave. Devuelve True (sesión abierta), "ventana" (quedó en manos del usuario) o False."""
    if not INGRESO_AUTO:
        return False
    return entrar_con_clave(ceder, RECHAZO, f"{ESPACIO_LOGIN} {time.strftime('%H%M%S')}",
                            url=REDIRECTOR + urllib.parse.quote("https://www.sciencedirect.com", safe=""),
                            hostOpcion="login.openathens.net", opcion=OPCION, hostClave=DOMINIO_CLAVE,
                            destino=r"^([^/]+\.)?sciencedirect\.com/")


def entrar_con_clave(ceder, rechazo, espacio, **sitio):
    """Corre ingreso.js en un sitio. Mismo resultado que ingreso_automatico()."""
    if os.path.exists(rechazo):     # un solo intento por clave: repetirlo podría bloquear la cuenta
        print("   · ingreso automático en pausa: la clave guardada no se aceptó. Actualízala en ego lite y entra una vez a mano.", flush=True)
        return False
    r = correr_js("ingresar", timeout=150, espacio=espacio, guion="ingreso.js", ceder=ceder, **sitio)
    est = r.get("estado")
    if est == "ok":
        print(f"   ✓ {r['motivo']}", flush=True)
        return True
    if est == "rechazado":
        with open(rechazo, "w", encoding="utf-8") as f:
            json.dump({"fecha": time.strftime("%Y-%m-%d %H:%M")}, f)
    print(f"   · ingreso automático: {r.get('motivo', est)}", flush=True)
    return "ventana" if ceder and est in ("usuario", "rechazado") else False


def ingreso_a_mano_hecho():
    """El usuario entró por su cuenta: la clave rechazada ya no cuenta."""
    with contextlib.suppress(FileNotFoundError):
        os.remove(RECHAZO)


def esperar_ingreso(minutos=ESPERA_MIN, cada=5):
    """Abre la ventana, avisa y espera a que el usuario entre. True si la sesión quedó abierta. La contraseña la escribe
    el usuario: el script solo mira el título de la pestaña y, cuando llega a ScienceDirect, comprueba la sesión."""
    prueba = PAGINA_DE_PRUEBA or "https://www.sciencedirect.com"
    if _llego(espacio_login() or {}) and correr_js("comprobar", prueba=prueba).get("estado") == "ok":
        print("   ✓ la sesión ya estaba abierta", flush=True)
        return True
    auto = ingreso_automatico(ceder=True)
    if auto is True:
        return True
    ok, motivo = (True, "") if auto == "ventana" else abrir_ingreso()
    if not ok:
        print(f"   ✗ no se pudo abrir el inicio de sesión: {motivo}", flush=True)
        return False
    print(f"   ⚠ INICIO DE SESIÓN en ego lite: elige {NOMBRE} y entra con tu cuenta. Se espera hasta {minutos} min y "
          "sigue solo.", flush=True)
    avisar(f"Entra con tu cuenta de {NOMBRE} en ego lite; la descarga sigue sola")
    limite = time.time() + minutos * 60
    while time.time() < limite:
        time.sleep(cada)
        e = espacio_login()
        if e is None:
            continue
        cerrado = e.get("dueno") != "agentDelegatedToUser"      # cerró la ventana o devolvió el control
        if _llego(e) or cerrado:
            est = correr_js("comprobar", prueba=prueba).get("estado")
            if est == "ok" or (est == "sin_acceso" and _llego(e)):
                ingreso_a_mano_hecho()
                print("   ✓ sesión iniciada" + (" (ya puedes cerrar esa ventana de ego lite)" if e else ""), flush=True)
                return True
            if cerrado:
                print("   ✗ la ventana se cerró sin iniciar sesión", flush=True)
                return False
            time.sleep(15)      # llegó a la revista pero sin sesión: no insistir seguido
    print(f"   ✗ no hubo inicio de sesión en {minutos} min", flush=True)
    return False


# --- cola de artículos que esperan la sesión ------------------------------------------------------------------------
@contextlib.contextmanager
def _cola():
    """Lista de la cola, con bloqueo entre procesos; se guarda al salir si cambió."""
    os.makedirs(os.path.dirname(COLA), exist_ok=True)
    with open(COLA, "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        texto = f.read()
        cola = json.loads(texto) if texto.strip() else []
        yield cola
        nuevo = json.dumps(cola, ensure_ascii=False, indent=1) + "\n"
        if nuevo != texto:
            f.seek(0)
            f.truncate()
            f.write(nuevo)


def encolar(doi, carpeta, opciones=(), titulo=""):
    """Anota un artículo que no se pudo bajar por falta de sesión. No duplica (mismo DOI y carpeta)."""
    with _cola() as cola:
        cola[:] = [c for c in cola if (c["doi"].lower(), c["carpeta"]) != (doi.lower(), carpeta)]
        cola.append({"doi": doi, "carpeta": carpeta, "opciones": list(opciones), "titulo": titulo,
                     "fecha": time.strftime("%Y-%m-%d"), "estado": "espera", "intentos": 0, "motivo": "sin sesión"})


def quitar_de_cola(doi, carpeta=None):
    if not doi or not os.path.exists(COLA):
        return 0
    with _cola() as cola:
        antes = len(cola)
        cola[:] = [c for c in cola if c["doi"].lower() != doi.lower() or (carpeta and c["carpeta"] != carpeta)]
        return antes - len(cola)


def leer_cola():
    if not os.path.exists(COLA):
        return []
    with _cola() as cola:
        return list(cola)


def mostrar_cola():
    cola = leer_cola()
    print(f"{len(cola)} artículos en la cola")
    for c in cola:
        print(f"  {c['doi']} → {c['carpeta']} · {c['estado']} ({c['motivo']}) · {c['fecha']} · {c.get('titulo', '')[:70]}")


def procesar_cola():
    """Baja, de a uno y con pausa, los artículos de la cola con agregar_articulo.py. Los pedidos con --ejecutar quedan en
    el vault; los demás, con la propuesta lista. Se detiene ante «sin sesión» o tres fallos seguidos."""
    por_bajar = [c for c in leer_cola() if c["estado"] == "espera" and c["intentos"] < MAX_INTENTOS][:MAX_COLA]
    seguidos = 0
    for n, c in enumerate(por_bajar):
        time.sleep(PAUSA)       # también antes del primero: acaba de bajarse otro artículo o de abrirse la sesión
        try:
            p = subprocess.run([sys.executable, "-I", os.path.join(DIR_SCRIPTS, "agregar_articulo.py"), c["doi"], "--carpeta",
                                c["carpeta"], *c["opciones"], "--desde-cola"], cwd=VAULT, capture_output=True, text=True, timeout=600)
            salida, codigo = p.stdout + p.stderr, p.returncode
        except subprocess.TimeoutExpired:
            salida, codigo = "sin respuesta en 10 min", 1
        ultima = ([l.strip() for l in salida.splitlines() if l.strip()] or ["sin salida"])[-1][:200]
        if "acceso institucional: sin sesión" in salida:
            print("  · cola: la sesión no está abierta; queda para la próxima")
            break
        if codigo == 0 and "--ejecutar" in c["opciones"]:
            print(f"  · cola: {c['doi']} agregado a «{c['carpeta']}»")
            seguidos = 0
            continue            # agregar_articulo.py ya lo quitó de la cola
        bajado = "Propuesta, sin cambios" in salida or "Detenido (" in salida
        motivo = "propuesta lista: repetir con --ejecutar" if codigo == 0 else ultima
        with _cola() as cola:
            for d in cola:
                if (d["doi"], d["carpeta"]) == (c["doi"], c["carpeta"]):
                    d["intentos"] += 0 if bajado else 1
                    d["estado"], d["motivo"] = "bajado" if bajado else "espera", motivo
        print(f"  · cola: {c['doi']}: " + ("PDF bajado; " if bajado else "no se bajó; ") + motivo)
        seguidos = 0 if bajado else seguidos + 1
        if seguidos >= 3:
            print("  · cola: tres fallos seguidos; se detiene")
            break
    return len(por_bajar)


# --- DOI → editorial --------------------------------------------------------------------------------------------
def pedir_json(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json", "Zotero-API-Version": "3"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except (urllib.error.URLError, OSError, ValueError):
        return None


def paginas_de_rango(rango):
    """"e15-e20" → 6; "216-22" → 7; None si no hay rango."""
    m = re.fullmatch(r"\s*[A-Za-z]*(\d+)\s*[-–]\s*[A-Za-z]*(\d+)\s*", rango or "")
    if not m:
        return None
    a, b = m.groups()
    if len(b) < len(a):
        b = a[:len(a) - len(b)] + b
    n = int(b) - int(a) + 1
    return n if 1 < n < 300 else None


def resolver_doi(doi):
    """Crossref: título, rango de páginas y direcciones de la editorial a probar, en orden."""
    j = (pedir_json("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/()")) or {}).get("message") or {}
    titulo = (j.get("title") or [""])[0]
    primaria = ((j.get("resource") or {}).get("primary") or {}).get("URL") or ""
    candidatos = []
    m = re.search(r"/pii/([A-Za-z0-9]+)", primaria)
    if doi.lower().startswith("10.1016/") and m:   # Elsevier: ScienceDirect con el PII (thelancet.com no está en el redirector)
        candidatos.append(f"https://www.sciencedirect.com/science/article/pii/{m.group(1)}")
    if primaria and "doi.org" not in primaria and primaria not in candidatos:
        candidatos.append(primaria)
    # doi.org al final: en Ovid o Silverchair (Pediatrics) el redirector sí autentica la dirección a la que llega
    candidatos.append(f"https://doi.org/{doi}")
    autor = ((j.get("author") or [{}])[0]).get("family") or ""
    return {"titulo": titulo, "autor": autor, "esperadas": paginas_de_rango(j.get("page")), "candidatos": candidatos}


# --- verificación del PDF -----------------------------------------------------------------------------------------
def _norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


# Material suplementario (protocolo, apéndice): trae el DOI y el título del artículo, así que no basta con buscarlos.
# Igual a agregar_articulo.SUPLEMENTO (si cambia uno, cambiar el otro).
SUPLEMENTO = re.compile(r"^\s*(protocol(\s+for)?|supplementary\s+(appendix|material|information|data)|"
                        r"supplement(al)?\s+(to|appendix|material)|data\s+supplement|online\s+supplement)\b", re.I)


def _es_suplemento(texto_p1, paginas, esperadas):
    """Motivo si el PDF es material suplementario y no el artículo; '' si no."""
    lineas = [l for l in texto_p1.splitlines() if l.strip()][:3]
    for l in lineas:
        if SUPLEMENTO.match(l):
            return f"la primera página empieza con «{l.strip()[:60]}»"
    if paginas and esperadas and paginas > 3 * esperadas + 5:
        return f"{paginas} páginas para un artículo de {esperadas}"
    return ""


# Manuscrito aceptado (repositorios): el artículo a doble espacio, con más páginas que el publicado.
VERSION_MANUSCRITO = re.compile(r"peer[- ]reviewed version|accepted (version|manuscript)|author'?s? (accepted )?manuscript|"
                                r"post-?print", re.I)
NO_ARTICULO = re.compile(r"(study|trial|clinical|research) protocol|protocol (version|number|for\b)|statistical analysis plan|"
                         r"supplementa\w+ (appendix|material)", re.I)


def _plano(s):
    s = unicodedata.normalize("NFKD", re.sub(r"<[^>]+>", "", s or ""))
    return _norm("".join(c for c in s if not unicodedata.combining(c)))


def es_manuscrito(ruta, titulo, autor, doi):
    """Señal por la que el PDF es un manuscrito aceptado de ESTE artículo; '' si no se puede asegurar (entonces se rechaza).
    Pide todo: título, y primer autor o DOI, en las 3 primeras páginas; nada de protocolo o suplemento en ellas; la versión
    declarada o líneas numeradas; y encabezados propios de resultados, discusión y referencias (un protocolo no los trae)."""
    pdftotext = shutil.which("pdftotext") or "/opt/homebrew/bin/pdftotext"
    try:
        paginas = subprocess.run([pdftotext, "-enc", "UTF-8", ruta, "-"], capture_output=True, text=True,
                                 timeout=60).stdout.split("\f")
    except Exception:
        return ""
    inicio = "\n".join(l for p in paginas[:3] for l in p.splitlines() if not re.fullmatch(r"\s*\d+\s*", l))
    plano, palabras, apellido = _plano(inicio), _plano(titulo).split()[:8], _plano(autor)
    if len(palabras) < 4 or " ".join(palabras) not in plano or NO_ARTICULO.search(" ".join(inicio.split())):
        return ""
    if not ((apellido and f" {apellido} " in f" {plano} ") or (doi and doi.lower() in re.sub(r"\s+", "", inicio.lower()))):
        return ""
    if not all(any(re.search(rf"^\s*(\d+\s+)?{h}\s*:?\s*$", p, re.I | re.M) for p in paginas)
               for h in ("results", "discussion", "references")):
        return ""
    if m := VERSION_MANUSCRITO.search(" ".join(inicio.split())):
        return f"dice «{m.group(0)}»"
    numeradas = 0
    for p in paginas[:5]:
        n = [int(l) for l in p.splitlines() if re.fullmatch(r"\s*\d{1,4}\s*", l)]
        numeradas += len(n) >= 10 and sum(b > a for a, b in zip(n, n[1:])) >= 0.8 * (len(n) - 1)
    return "tiene las líneas numeradas" if numeradas >= 3 else ""


def verificar_pdf(ruta, doi, titulo, esperadas, autor=""):
    """El PDF debe ser el artículo (DOI o título en sus 2 primeras páginas) y no tener menos páginas que el rango."""
    pdftotext = shutil.which("pdftotext") or "/opt/homebrew/bin/pdftotext"
    pdfinfo = shutil.which("pdfinfo") or "/opt/homebrew/bin/pdfinfo"
    try:
        texto = subprocess.run([pdftotext, "-l", "2", "-enc", "UTF-8", ruta, "-"], capture_output=True, text=True, timeout=60).stdout
        info = subprocess.run([pdfinfo, ruta], capture_output=True, text=True, timeout=60).stdout
    except Exception as e:
        return {"ok": False, "motivo": f"no se pudo leer el PDF ({e})"}
    m = re.search(r"^Pages:\s+(\d+)", info, re.M)
    paginas = int(m.group(1)) if m else None
    try:
        p1 = subprocess.run([pdftotext, "-f", "1", "-l", "1", "-enc", "UTF-8", ruta, "-"], capture_output=True, text=True, timeout=60).stdout
    except Exception:
        p1 = ""
    if motivo := _es_suplemento(p1, paginas, esperadas):
        if not _es_suplemento(p1, None, None) and (senal := es_manuscrito(ruta, titulo, autor, doi)):   # solo por las páginas
            return {"ok": False, "manuscrito": True, "paginas": paginas,
                    "motivo": f"parece el manuscrito aceptado, no la versión de la revista: {senal}, {motivo}"}
        return {"ok": False, "paginas": paginas, "motivo": f"es material suplementario, no el artículo ({motivo})"}
    plano = re.sub(r"\s+", "", texto.lower())
    por_doi = doi.lower() in plano
    palabras = _plano(titulo).split()[:8]   # _plano deshace las ligaturas del PDF («Eﬃcacy», Lancet) y las tildes
    por_titulo = len(palabras) >= 4 and " ".join(palabras) in _plano(texto)
    if len(plano) < 100 and esperadas and paginas == esperadas:   # escaneo sin capa de texto (p. ej. artículos de 1993)
        return {"ok": True, "paginas": paginas, "esperadas": esperadas, "incompleto": False, "sin_texto": True,
                "motivo": f"{paginas} páginas ⚠ escaneado: no se pudo comprobar el título; verificado solo por el número "
                          "de páginas (mirar la primera página)"}
    if not (por_doi or por_titulo):
        return {"ok": False, "motivo": "el PDF no menciona el DOI ni el título del artículo (¿otro documento?)", "paginas": paginas}
    incompleto = bool(esperadas and paginas and paginas < esperadas)
    return {"ok": True, "paginas": paginas, "esperadas": esperadas, "incompleto": incompleto,
            "motivo": f"{paginas} páginas" + (f" de {esperadas} esperadas ⚠ incompleto" if incompleto else "")}


# --- una descarga ---------------------------------------------------------------------------------------------------
def descargar(doi, destino):
    """Baja y verifica el PDF de un DOI en `destino`. Devuelve {estado, ...}; estado "ok" solo si el PDF es el artículo."""
    info = resolver_doi(doi)
    os.makedirs(os.path.dirname(os.path.abspath(destino)), exist_ok=True)
    r = correr_js("descargar", candidatos=info["candidatos"], archivo=os.path.abspath(destino))
    if r.get("estado") != "ok":
        return r
    v = verificar_pdf(destino, doi, info["titulo"], info["esperadas"], info["autor"])
    if v.get("manuscrito"):
        os.replace(destino, destino + ".manuscrito")
        return {"estado": "revisar", "motivo": v["motivo"]}
    if not v["ok"]:
        os.replace(destino, destino + ".rechazado")
        return {"estado": "rechazado", "motivo": v["motivo"]}
    r.update(v)
    r["titulo"] = info["titulo"]
    return r


# --- Zotero (API local y zotero-cli) -------------------------------------------------------------------------------
def _cli(*args):
    sys.path.insert(0, DIR_SCRIPTS)
    import texto_completo   # import tardío: texto_completo importa este módulo
    return texto_completo.zotero_cli(*args)


def items_por_doi(doi):
    """Ítems de la biblioteca con ese DOI: [{key, pdf (bool), etiquetado (bool)}]."""
    q = pedir_json(ZOTERO_API + "items?q=" + urllib.parse.quote(doi) + "&qmode=everything&format=json&limit=25") or []
    out = []
    for i in q:
        d = i.get("data", {})
        if d.get("itemType") == "attachment" or (d.get("DOI") or "").lower() != doi.lower():
            continue
        hijos = pedir_json(ZOTERO_API + f"items/{i['key']}/children?format=json") or []
        out.append({"key": i["key"], "pdf": any(h["data"].get("contentType") == "application/pdf" for h in hijos),
                    "etiquetado": any(t["tag"] == ETIQUETA for t in d.get("tags", []))})
    return out


def adjuntar(doi, pdf, cli=None):
    """Adjunta el PDF al ítem de Zotero que aún no tiene uno y quita la etiqueta. Devuelve (ok, mensaje)."""
    cli = cli or _cli
    items = items_por_doi(doi)
    if not items:
        return False, "el ítem no está en Zotero (correr texto_completo.py --nota … para agregarlo)"
    sin_pdf = [i for i in items if not i["pdf"]]
    msg = ""
    if sin_pdf:
        destino = next((i for i in sin_pdf if i["etiquetado"]), sin_pdf[0])
        data, err = cli("attach", destino["key"], "--file", os.path.abspath(pdf))
        if err:
            return False, "zotero-cli attach: " + err
        msg = f"adjuntado a {destino['key']}"
    else:
        msg = "ya tenía PDF en Zotero"
    for i in items:
        if i["etiquetado"] and (i["pdf"] or not sin_pdf or i is destino):
            _, err = cli("edit", i["key"], "--remove-tags", ETIQUETA)
            msg += f"; etiqueta {'quitada' if not err else 'NO quitada (' + err + ')'} en {i['key']}"
    if len(items) > 1:
        msg += f" · ojo: {len(items)} ítems con este DOI (duplicado; fusionar en Zotero → Elementos duplicados)"
    return True, msg


def pendientes():
    q = pedir_json(ZOTERO_API + "items?tag=" + urllib.parse.quote(ETIQUETA) + "&format=json&limit=100")
    if q is None:
        sys.exit("Zotero: la API local no responde (¿Zotero cerrado o sin «Permitir que otras aplicaciones…»?).")
    return [i["data"] for i in q if i["data"].get("itemType") not in ("attachment", "note")]


# --- uso por lotes ---------------------------------------------------------------------------------------------------
def procesar_lote(dois, salida, con_zotero):
    cuenta, retos = {}, 0
    for n, doi in enumerate(dois, 1):
        if n > 1:
            time.sleep(PAUSA)
        destino = os.path.join(salida, re.sub(r"[^A-Za-z0-9.]+", "_", doi) + ".pdf")
        r = descargar(doi, destino)
        est = r.get("estado")
        cuenta[est] = cuenta.get(est, 0) + 1
        if est == "ok":
            retos = 0
            linea = f"✓ {doi}: {r['motivo']} → {destino}"
            if con_zotero:
                ok, msg = adjuntar(doi, destino)
                linea += f" · Zotero: {msg}" if ok else f" · ✗ Zotero: {msg}"
            print(f"[{n}/{len(dois)}] {linea}")
        else:
            print(f"[{n}/{len(dois)}] ✗ {doi}: {est}" + (f" ({r['motivo']})" if r.get("motivo") else ""))
        if est == "sin_sesion":
            print("\nLa sesión no está abierta (o venció): python3 -I institucional.py --iniciar-sesion. Se detiene.")
            break
        retos = retos + 1 if est == "reto" else 0
        if retos >= 3:
            print("\nTres retos seguidos de la editorial: se detiene para no insistir. Resolverlo a mano o reintentar más tarde.")
            break
    print("\nResumen: " + ", ".join(f"{k} {v}" for k, v in cuenta.items()))
    return cuenta


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    salida, dois, modo, espera = SALIDA, [], None, True
    while args:
        a = args.pop(0)
        if a == "--salida":
            salida = args.pop(0)
        elif a in ("--iniciar-sesion", "--comprobar", "--pendientes", "--cerrar", "--cola", "--ver-cola", "--quitar-cola", "--sin-espera"):
            if a == "--sin-espera":
                espera = False
                continue
            modo = a
        else:
            dois.append(re.sub(r"^https?://(dx\.)?doi\.org/", "", a).strip())
    if modo == "--iniciar-sesion":
        if espera:              # espera el ingreso y baja lo que quedó en la cola
            if not esperar_ingreso():
                sys.exit(1)
            procesar_cola()
            return
        r = correr_js("iniciar")
        print(r)
        if r.get("estado") == "entregado":
            print("\nSe abrió una ventana de ego lite con el inicio de sesión de OpenAthens y se te pasó el control.\n"
                  f"Elige {NOMBRE}, entra con tu cuenta institucional (con la doble verificación si la pide)\n"
                  "y espera a ver la página de ScienceDirect. La sesión queda guardada; después: --comprobar.")
    elif modo == "--comprobar":
        r = correr_js("comprobar", prueba=PAGINA_DE_PRUEBA)
        print(r)
        sys.exit(0 if r.get("estado") == "ok" else 1)
    elif modo == "--cola":
        if not procesar_cola():
            print("no hay artículos por bajar en la cola")
    elif modo == "--ver-cola":
        mostrar_cola()
    elif modo == "--quitar-cola":
        for d in dois:
            print(f"  {d}: {quitar_de_cola(d)} quitados de la cola")
    elif modo == "--cerrar":
        cerrar_espacios()
    elif modo == "--pendientes":
        items = pendientes()
        print(f"{len(items)} ítems con la etiqueta {ETIQUETA}")
        sin_doi = [d for d in items if not d.get("DOI")]
        for d in sin_doi:
            print(f"  sin DOI, a mano: {d.get('title', '')[:80]}")
        procesar_lote([d["DOI"] for d in items if d.get("DOI")], salida, True)
    elif dois:
        procesar_lote(dois, salida, False)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
