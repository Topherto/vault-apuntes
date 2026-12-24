"""Flashcards del vault: revisión de las notas y envío a Anki (Procedimiento flashcards).

Uso, desde la raíz del vault:
  python3 -I "00 Sistema/Scripts/flashcards.py" revisar [nota.md …] [--json]
  python3 -I "00 Sistema/Scripts/flashcards.py" enviar  [nota.md …] [--simular] [--forzar ID …] [--sin-traer]
                                                        [--sin-sincronizar]
  python3 -I "00 Sistema/Scripts/flashcards.py" traer   [nota.md …] [--simular] [--forzar ID …] [--aceptar-borrados ID …]
                                                        [--sin-sincronizar]
  python3 -I "00 Sistema/Scripts/flashcards.py" adjuntar NOTEID "apunte.md#Encabezado" [--simular] [--sin-sincronizar]
  python3 -I "00 Sistema/Scripts/flashcards.py" banderas [--quitar ID …]

Sin notas, trabaja con todas las de Adjuntos/Flashcards/. Solo usa la biblioteca estándar.
- revisar: comprueba las notas (punto 8 del procedimiento) y muestra el siguiente ID libre de cada una. No usa Anki.
  Con --json entrega el resultado para verificar.sh, que lo incluye en la verificación final de los apuntes.
- enviar: hace el ciclo completo (sincroniza con AnkiWeb, `traer`, revisa, envía y vuelve a sincronizar) y termina
  con las banderas rojas y lo que queda por decidir. Las tarjetas de --forzar no se traen: se impone la del vault. Con
  --sin-traer solo envía.
  El envío revisa y, si no hay errores, crea o actualiza en Anki (AnkiConnect, Anki abierto) los tipos de nota, los
  mazos, las tarjetas, sus etiquetas, su suspensión y sus imágenes y suspende las retiradas. No pisa lo que cambió en
  Anki desde el último acuerdo (contenido, etiquetas propias, suspensión) ni vuelve a crear una tarjeta borrada en
  Anki: lo informa para `traer` (--forzar ID impone la versión del vault). El último acuerdo está en el campo oculto
  «Sincronización» y en el registro de enviadas (00 Sistema/Datos/Flashcards/).
- traer: sincroniza con AnkiWeb, lee lo que cambió en Anki y lo escribe en las notas: ediciones que pasan la prueba de
  ida y vuelta, imágenes pegadas, etiquetas a mano, suspensión y tarjetas borradas (pasan a Retiradas); después deja
  Anki y la nota de acuerdo. No aplica los conflictos (--forzar ID toma la versión de Anki) ni los borrados si son
  más de 5 a la vez, o dos o más de una nota que pasan del 20 % de sus tarjetas, o su única tarjeta
  (--aceptar-borrados ID). Las tarjetas creadas en Anki solo las lista (se pasan con `adjuntar`). --simular no escribe nada.
- adjuntar: pasa una tarjeta creada en Anki (su noteId lo da `traer`) a la nota de flashcards del apunte indicado, con
  la fuente en ese encabezado, un ID nuevo y la etiqueta origen::anki.
- banderas: lista las tarjetas con bandera roja (las marcadas en el teléfono) y, con --quitar, les quita la bandera.
La programación de los repasos nunca se lee ni se escribe en el vault.
"""
import argparse, base64, datetime, difflib, hashlib, html, json, os, re, sys, unicodedata, urllib.request, urllib.parse
from html.parser import HTMLParser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CARPETA = "Adjuntos/Flashcards"
ANKI = "http://127.0.0.1:8765"
MAZO_RAIZ = cv.CFG["anki"]["mazo_raiz"] or "Apuntes"   # config.json; --mazo-raiz lo cambia para pruebas
TIPO = MAZO_RAIZ                                         # prefijo fijo de los tipos de nota de Anki
MODELOS = {"básica": TIPO + " · Básica", "inversa": TIPO + " · Inversa", "cloze": TIPO + " · Cloze"}
CAMPOS = ["Frente", "Reverso", "Imagen", "Fuente", "Enlace", "ID", "Sincronización"]
CAMPOS_HUELLA = ["Frente", "Reverso", "Imagen", "Fuente", "Enlace"]
# Familias de etiquetas que calcula el script (punto 5); las demás etiquetas de Anki se conservan.
FAMILIAS = ("carpeta", "especialidad", "tema", "articulo", "concepto", "nota", "origen", "estado")
RETIRADA = "estado::retirada"
META = re.compile(r"^- \*\*(Fuente|Formato|Imagen frente|Etiquetas|Suspendida):\*\*\s*(.*)$", re.I)
ENLACE = re.compile(r"!?\[\[([^\]|]+)(?:\|([^\]]*))?\]\]")
CLOZE = re.compile(r"\{\{c\d+::")


def nfc(s):
    return unicodedata.normalize("NFC", s)


def slug(s):
    s = unicodedata.normalize("NFKD", s.strip().lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


GLOSARIO = os.path.join(RAIZ, "00 Sistema", "Vocabularios", "Siglas de revistas.md")
PALABRAS_TITULO_VACIAS = {"of", "the", "a", "an", "and", "in", "on", "for", "to", "with", "by", "from", "at", "as",
                          "de", "del", "la", "las", "el", "los", "y", "en", "para", "con", "por", "un", "una"}


def sin_marcas(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def abreviatura_nlm(sigla):
    """Abreviatura NLM de la revista (columna 3 de «Siglas de revistas») para una sigla del glosario, o None."""
    try:
        for l in open(GLOSARIO, encoding="utf-8"):
            if l.startswith("| `"):
                c = [x.strip() for x in re.split(r"(?<!\\)\|", l.strip().strip("|"))]
                if len(c) > 2 and c[0].strip("`") == sigla:
                    return c[2].replace("\\|", "|")
    except OSError:
        pass
    return None


def citekey_de_reporte(apunte, vault):
    """Citekey del estudio que originó un reporte de NotebookLM, armado como el del apunte de artículo
    (año + abreviatura NLM de la revista + primer autor + 3 primeras palabras con significado del título) con los
    datos de la ficha del PDF. None si falta la ficha o alguno de los datos, o si hay varias fichas (reporte de toda
    una carpeta: su citekey no se deduce de un estudio)."""
    if len(ENLACE.findall(str(apunte["props"].get("ficha") or ""))) > 1:
        return None
    m = ENLACE.search(str(apunte["props"].get("ficha") or ""))
    ruta = vault.resolver(m.group(1).split("#")[0]) if m else None
    if not ruta:
        return None
    f = vault.nota(ruta)["props"]
    anio, sigla, autor, titulo = (str(f.get(k) or "") for k in ("año", "sigla", "primer_autor", "titulo"))
    if not (anio and sigla and autor and titulo):
        return None
    revista = re.sub(r"[^a-z0-9]", "", sin_marcas(abreviatura_nlm(sigla) or sigla))
    palabras = [w for w in re.findall(r"[a-z0-9]+", sin_marcas(titulo)) if w not in PALABRAS_TITULO_VACIAS][:3]
    return anio + revista + re.sub(r"[^a-z0-9]", "", sin_marcas(autor)) + "".join(palabras)


def nombre_media(nombre):
    """Nombre de una imagen en Anki: Anki 25.09 guarda los archivos nuevos en minúsculas, y en Android (que
    distingue mayúsculas) un `src` con otro uso de mayúsculas no carga."""
    return nfc(os.path.basename(nombre.strip())).lower()


def rel(ruta):
    return nfc(os.path.relpath(ruta, RAIZ))


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return f.read()


# ───────────────────────── Notas del vault ─────────────────────────

def _valor(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] == '"':
        try:
            return json.loads(v)
        except ValueError:
            return v[1:-1]
    if len(v) >= 2 and v[0] == v[-1] == "'":
        return v[1:-1].replace("''", "'")
    return v


def propiedades(texto):
    """Subconjunto de YAML que usan las notas: escalares, listas con «  - » y listas en línea."""
    if not texto.startswith("---\n"):
        return {}
    fin = texto.find("\n---", 4)
    props, clave = {}, None
    for linea in texto[4:fin if fin > 0 else 0].splitlines():
        m = re.match(r"^([^\s#][^:]*):(?:\s+(.*))?$", linea)
        if m:
            clave, v = m.group(1).strip(), (m.group(2) or "").strip()
            if v == "":
                props[clave] = None
            elif v.startswith("[") and v.endswith("]"):
                props[clave] = [_valor(x) for x in v[1:-1].split(",") if x.strip()]
            else:
                props[clave] = _valor(v)
            continue
        m = re.match(r"^\s+-\s*(.*)$", linea)
        if m and clave:
            if not isinstance(props.get(clave), list):
                props[clave] = []
            props[clave].append(_valor(m.group(1)))
    return props


def lista(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def encabezados(texto):
    """[(nivel, texto, H2 que lo contiene)] fuera de los bloques de código."""
    salida, en_codigo, h2 = [], False, None
    for linea in texto.splitlines():
        if linea.startswith("```"):
            en_codigo = not en_codigo
            continue
        m = None if en_codigo else re.match(r"^(#{1,6}) +(.+?)\s*#*\s*$", linea)
        if m:
            n, t = len(m.group(1)), m.group(2).strip()
            if n <= 2:
                h2 = t if n == 2 else None
            salida.append((n, t, h2))
    return salida


def normalizar_encabezado(t):
    # Obsidian quita estos caracteres al enlazar un encabezado y no distingue mayúsculas.
    return re.sub(r"\s+", " ", re.sub(r"[#|^:\[\]%\\]", " ", nfc(t))).strip().casefold()


class Vault:
    def __init__(self):
        self._indice = None
        self._cache = {}

    def indice(self):
        """Nombre de nota (sin .md, NFC, minúsculas) → rutas, para enlaces que no traen la ruta completa."""
        if self._indice is None:
            self._indice = {}
            for d, carpetas, archivos in os.walk(RAIZ):
                carpetas[:] = [c for c in carpetas if not c.startswith(".")]
                for a in archivos:
                    if a.endswith(".md"):
                        self._indice.setdefault(nfc(a[:-3]).casefold(), []).append(os.path.join(d, a))
        return self._indice

    def resolver(self, destino):
        """Ruta absoluta de la nota a la que apunta un enlace (sin #encabezado), o None."""
        destino = nfc(destino.strip())
        if not destino:
            return None
        con_md = destino if destino.endswith(".md") else destino + ".md"
        ruta = os.path.join(RAIZ, con_md)
        if os.path.isfile(ruta):
            return ruta
        candidatos = self.indice().get(os.path.basename(con_md)[:-3].casefold(), [])
        if "/" in destino:
            candidatos = [c for c in candidatos if rel(c).casefold() == con_md.casefold()]
        return candidatos[0] if len(candidatos) == 1 else None

    def nota(self, ruta):
        if ruta not in self._cache:
            texto = leer(ruta)
            self._cache[ruta] = {"ruta": ruta, "texto": texto, "props": propiedades(texto),
                                 "encabezados": encabezados(texto)}
        return self._cache[ruta]

    @staticmethod
    def imagen(nombre):
        """Ruta de una imagen `![[nombre]]`: en Adjuntos/ y sus subcarpetas directas, o desde la raíz."""
        nombre = nfc(nombre.strip())
        for base in [RAIZ, os.path.join(RAIZ, "Adjuntos")] + sorted(
                os.path.join(RAIZ, "Adjuntos", c) for c in os.listdir(os.path.join(RAIZ, "Adjuntos"))
                if os.path.isdir(os.path.join(RAIZ, "Adjuntos", c))):
            ruta = os.path.join(base, nombre)
            if os.path.isfile(ruta):
                return ruta
        return None


def leer_tarjetas(texto):
    """Tarjetas de una nota de flashcards, con la línea donde empieza cada una y la sección H2 en que está."""
    lineas, tarjetas, seccion, i = texto.splitlines(), [], None, 0
    while i < len(lineas):
        linea = lineas[i]
        m = re.match(r"^## +(.+?)\s*$", linea)
        if m:
            seccion = m.group(1)
        m = re.match(r"^>\s*\[!flashcard\]([-+]?)\s*(.*)$", linea, re.I)
        if not m:
            i += 1
            continue
        t = {"linea": i + 1, "plegado": m.group(1), "frente": m.group(2).strip(), "seccion": seccion,
             "retirada": (seccion or "").strip().casefold() == "retiradas", "errores": [], "avisos": []}
        cuerpo, i = [], i + 1
        while i < len(lineas) and lineas[i].startswith(">"):
            cuerpo.append(re.sub(r"^> ?", "", lineas[i]))
            i += 1
        k = len(cuerpo)
        while k > 0 and META.match(cuerpo[k - 1]):
            k -= 1
        t["meta"] = {}
        for l in cuerpo[k:]:
            mm = META.match(l)
            t["meta"][mm.group(1).lower()] = mm.group(2).strip()
        if k < len(cuerpo) and k > 0 and cuerpo[k - 1].strip():
            t["errores"].append("los metadatos deben ir separados del reverso por una línea «>» vacía")
        t["reverso"] = "\n".join(cuerpo[:k]).strip()
        j = i
        while j < len(lineas) and not lineas[j].strip():
            j += 1
        t["id"] = None
        if j < len(lineas):
            mm = re.match(r"^\^(fc-[A-Za-z0-9-]+)\s*$", lineas[j])
            if mm:
                if j == i:
                    t["errores"].append("falta la línea en blanco entre el callout y el ID")
                t["id"], i = mm.group(1), j + 1
        t["fin"] = i  # primera línea (desde 0) que ya no es de la tarjeta
        tarjetas.append(t)
    return tarjetas


def suspendida_en_nota(t):
    return sin_marcas(t["meta"].get("suspendida") or "").strip() == "si"


# ───────────────────────── Revisión ─────────────────────────

def mazo_y_carpeta(ruta_apunte):
    """Mazo (primera carpeta de la nota, sin numeración) y etiqueta carpeta:: según la ruta del apunte."""
    partes = rel(ruta_apunte).split("/")[:-1]
    if not partes:
        return None, None
    mazo = re.sub(r"^\d+\.\s*", "", partes[0]).strip()
    return mazo, "carpeta::" + "::".join(slug(p) for p in partes)


_VAULT_ID = []


def id_vault():
    """ID del vault en obsidian.json (el nombre tiene un acento que el sistema guarda descompuesto)."""
    if not _VAULT_ID:
        vault = None
        try:
            conf = json.load(open(os.path.expanduser("~/Library/Application Support/obsidian/obsidian.json")))
            for vid, v in conf.get("vaults", {}).items():
                if nfc(os.path.abspath(v.get("path", ""))) == nfc(RAIZ):
                    vault = vid
        except (OSError, ValueError):
            pass
        _VAULT_ID.append(vault or nfc(os.path.basename(RAIZ)))
    return _VAULT_ID[0]


def enlace_obsidian(ruta, encabezado):
    archivo = rel(ruta)[:-3] + ("#" + encabezado if encabezado else "")
    return "obsidian://open?vault=%s&file=%s" % (
        urllib.parse.quote(id_vault(), safe=""), urllib.parse.quote(archivo, safe=""))


def revisar_nota(ruta, vault, ids_vistos):
    """Devuelve el resumen de la nota con sus tarjetas listas para enviar, y sus errores y avisos."""
    r = {"ruta": ruta, "errores": [], "avisos": [], "tarjetas": [], "siguiente": None}
    texto = leer(ruta)
    p = propiedades(texto)
    r["props"], r["texto"] = p, texto
    if p.get("tipo") != "flashcards":
        r["errores"].append("falta `tipo: flashcards`")
    if "%% PLANTILLA" in texto:
        r["errores"].append("quedan comentarios «%% PLANTILLA»")
    if not lista(p.get("aliases")):
        r["avisos"].append("sin `aliases` («{alias del apunte} – Flashcards»)")
    clave, mazo = p.get("clave") or "", p.get("mazo") or ""
    if not clave:
        r["errores"].append("falta `clave`")
    if not mazo:
        r["errores"].append("falta `mazo`")
    m = ENLACE.search(str(p.get("apunte") or ""))
    apunte = vault.resolver(m.group(1).split("#")[0]) if m else None
    if not apunte:
        r["errores"].append("`apunte` no lleva a una nota que exista: %s" % (p.get("apunte") or "(vacío)"))
        return r
    r["apunte"] = apunte
    ap = vault.nota(apunte)
    es_concepto = ap["props"].get("tipo") == "concepto"
    base = ap
    if es_concepto:
        m = ENLACE.search(str(p.get("apunte_origen") or ""))
        origen = vault.resolver(m.group(1).split("#")[0]) if m else None
        if not origen:
            r["errores"].append("nota de concepto: `apunte_origen` no lleva a una nota que exista")
            return r
        base = vault.nota(origen)
    citekey = ap["props"].get("citekey")
    if citekey and clave and clave != citekey:
        r["errores"].append("`clave` (%s) distinta del citekey del apunte (%s)" % (clave, citekey))
    elif not citekey and ap["props"].get("tipo") == "reporte-notebooklm" and clave:
        esperado = citekey_de_reporte(ap, vault)
        if esperado and clave != esperado:
            r["avisos"].append("`clave` (%s) distinta del citekey del estudio que da su ficha (%s): en un reporte de "
                               "NotebookLM la clave y el nombre de la nota son el citekey del estudio (procedimiento, "
                               "punto 1)" % (clave, esperado))
    mazo_carpeta, carpeta = mazo_y_carpeta(base["ruta"])
    if mazo and mazo_carpeta and mazo != mazo_carpeta:
        r["avisos"].append("`mazo: %s` distinto del que da la carpeta del apunte (%s)" % (mazo, mazo_carpeta))
    if citekey:
        identidad = "articulo::" + slug(citekey)
    elif es_concepto:
        identidad = "concepto::" + slug(os.path.basename(apunte)[:-3])
    else:
        identidad = "nota::" + slug(clave)
    etiquetas = [carpeta] if carpeta else []
    etiquetas += ["especialidad::" + slug(e) for e in lista(base["props"].get("especialidad")) if slug(e)]
    etiquetas += ["tema::" + "::".join(slug(x) for x in str(t).split("/")) for t in lista(ap["props"].get("tags"))
                  if slug(str(t))]
    etiquetas.append(identidad)
    alias = (lista(ap["props"].get("aliases")) or [os.path.basename(apunte)[:-3]])[0]
    h2_apunte = {normalizar_encabezado(t) for n, t, _ in ap["encabezados"] if n == 2}

    numeros, avisos_seccion = [], set()
    for t in leer_tarjetas(texto):
        donde = "línea %d" % t["linea"]
        e = t["errores"]
        if t["plegado"] != "-":
            e.append("el callout debe ir plegado: `> [!flashcard]-`")
        if not t["frente"]:
            e.append("falta el frente (título del callout)")
        if not t["id"]:
            e.append("falta el ID `^fc-%s-NNN` después del callout" % (clave or "{clave}"))
        else:
            mm = re.match(r"^fc-(.+)-(\d{3,})$", t["id"])
            if not mm or mm.group(1) != clave:
                e.append("ID %s sin el formato fc-%s-NNN" % (t["id"], clave))
            else:
                numeros.append(int(mm.group(2)))
            if t["id"] in ids_vistos:
                e.append("ID %s repetido (también en %s)" % (t["id"], ids_vistos[t["id"]]))
            ids_vistos.setdefault(t["id"], "%s, %s" % (rel(ruta), donde))
        formato = (t["meta"].get("formato") or "").strip().lower().replace("basica", "básica")
        if formato not in MODELOS:
            e.append("formato «%s» no válido (básica, inversa o cloze)" % (t["meta"].get("formato") or ""))
        elif formato == "cloze":
            if not CLOZE.search(t["frente"]) and not CLOZE.search(t["reverso"]):
                e.append("cloze sin huecos {{c1::…}} (en el título o en un bloque del cuerpo, como una tabla)")
        else:
            if CLOZE.search(t["frente"]) or CLOZE.search(t["reverso"]):
                e.append("tiene huecos {{c1::…}} pero el formato es %s" % formato)
            if not t["reverso"]:
                e.append("falta el reverso")
        t["formato"] = formato
        fuente = ENLACE.search(t["meta"].get("fuente") or "")
        t["fuente_texto"], t["enlace"] = "", ""
        if not fuente:
            e.append("falta la viñeta **Fuente:** con el enlace al encabezado del apunte")
        else:
            partes = fuente.group(1).split("#")
            destino = vault.resolver(partes[0]) if partes[0].strip() else apunte
            encabezado = partes[-1].strip() if len(partes) > 1 else ""
            if not destino:
                e.append("la fuente no lleva a una nota que exista: %s" % partes[0])
            elif not encabezado:
                e.append("la fuente debe llevar al encabezado de la sección: [[apunte#Encabezado|…]]")
            else:
                hallado = [(n, x, h2) for n, x, h2 in vault.nota(destino)["encabezados"]
                           if normalizar_encabezado(x) == normalizar_encabezado(encabezado)]
                if not hallado:
                    e.append("la fuente lleva a un encabezado que no existe en %s: «%s»"
                             % (os.path.basename(destino)[:-3], encabezado))
                else:
                    n, x, h2 = hallado[0]
                    if destino == apunte and not t["retirada"] and t["seccion"] and h2 and \
                            normalizar_encabezado(h2) != normalizar_encabezado(t["seccion"]):
                        t["avisos"].append("la fuente es de «%s» pero la tarjeta está bajo «%s»" % (h2, t["seccion"]))
                    a = alias if destino == apunte else (
                        lista(vault.nota(destino)["props"].get("aliases")) or [os.path.basename(destino)[:-3]])[0]
                    t["fuente_texto"] = "%s · %s" % (a, x)
                    t["enlace"] = enlace_obsidian(destino, x)
        imagenes = [x.group(1) for x in ENLACE.finditer(
            t["frente"] + "\n" + t["reverso"] + "\n" + (t["meta"].get("imagen frente") or ""))
            if x.group(0).startswith("!")]
        t["imagenes"] = {}
        for nombre in imagenes:
            ruta_img = vault.imagen(nombre)
            if ruta_img:
                t["imagenes"][nombre_media(nombre)] = ruta_img
            else:
                e.append("imagen que no existe: %s" % nombre)
        if t["meta"].get("imagen frente") and not ENLACE.search(t["meta"]["imagen frente"]):
            e.append("**Imagen frente:** debe ser `![[archivo]]`")
        if "suspendida" in t["meta"] and not suspendida_en_nota(t):
            e.append("**Suspendida:** solo admite «sí» (si la tarjeta está activa, borrar la línea)")
        propias = t["meta"].get("etiquetas", "").split()
        t["etiquetas_propias"] = [x.lstrip("#") for x in propias]
        t["etiquetas"] = etiquetas + t["etiquetas_propias"]
        t["mazo"] = "%s::%s" % (MAZO_RAIZ, mazo)
        if t["seccion"] is None and not t["retirada"]:
            t["avisos"].append("tarjeta fuera de una sección H2")
        elif not t["retirada"] and normalizar_encabezado(t["seccion"]) not in h2_apunte:
            avisos_seccion.add(t["seccion"])
        for x in e:
            r["errores"].append("%s (%s): %s" % (donde, t["id"] or "sin ID", x))
        for x in t["avisos"]:
            r["avisos"].append("%s (%s): %s" % (donde, t["id"] or "sin ID", x))
        r["tarjetas"].append(t)
    for s in sorted(avisos_seccion):
        r["avisos"].append("la sección «## %s» no es una sección H2 del apunte" % s)
    activas = sum(1 for t in r["tarjetas"] if not t["retirada"])
    if str(p.get("n_tarjetas") or "").strip() != str(activas):
        r["avisos"].append("`n_tarjetas: %s` no coincide con las tarjetas activas de la nota (%d)"
                           % (p.get("n_tarjetas") if p.get("n_tarjetas") not in (None, "") else "(vacío)", activas))
    r["siguiente"] = "fc-%s-%03d" % (clave, max(numeros, default=0) + 1) if clave else None
    return r


def notas_pedidas(rutas):
    if rutas:
        salida = []
        for x in rutas:
            ruta = x if os.path.isabs(x) else os.path.join(RAIZ, x)
            if not os.path.isfile(ruta):
                sys.exit("No existe: %s" % x)
            salida.append(os.path.abspath(ruta))
        return salida
    carpeta = os.path.join(RAIZ, CARPETA)
    return sorted(os.path.join(carpeta, a) for a in os.listdir(carpeta) if a.endswith(".md"))


def revisar_json(rutas):
    """Resultado de la revisión para verificar.sh: errores y avisos con su nota, y tarjetas activas por apunte."""
    resultados, errores = revisar(rutas, mostrar=False)
    salida = {"notas": len(resultados), "errores": [], "avisos": [], "por_apunte": {}}
    for r in resultados:
        nombre = os.path.basename(r["ruta"])[:-3]
        salida["errores"] += ["%s: %s" % (nombre, x) for x in r["errores"]]
        salida["avisos"] += ["%s: %s" % (nombre, x) for x in r["avisos"]]
        if r.get("apunte"):
            salida["por_apunte"][rel(r["apunte"])] = {
                "nota": rel(r["ruta"]), "tarjetas": sum(1 for t in r["tarjetas"] if not t["retirada"])}
    print(json.dumps(salida, ensure_ascii=False))
    return 1 if errores else 0


def revisar(rutas, mostrar=True):
    vault, ids, resultados = Vault(), {}, []
    for ruta in notas_pedidas(rutas):
        resultados.append(revisar_nota(ruta, vault, ids))
    if not rutas:  # todas: un apunte con dos notas de flashcards
        por_apunte = {}
        for r in resultados:
            if r.get("apunte"):
                por_apunte.setdefault(r["apunte"], []).append(r)
        for ap, rs in por_apunte.items():
            if len(rs) > 1:
                for r in rs:
                    r["errores"].append("hay %d notas de flashcards para %s" % (len(rs), rel(ap)))
    errores = sum(len(r["errores"]) for r in resultados)
    if mostrar:
        if not resultados:
            print("No hay notas de flashcards en %s/." % CARPETA)
        for r in resultados:
            activas = sum(1 for t in r["tarjetas"] if not t["retirada"])
            print("%s %s — %d tarjetas, %d retiradas; siguiente ID: %s" % (
                "✗" if r["errores"] else "✓", rel(r["ruta"]), activas, len(r["tarjetas"]) - activas,
                r["siguiente"] or "?"))
            for x in r["errores"]:
                print("   ✗ " + x)
            for x in r["avisos"]:
                print("   ⚠ " + x)
        print("Revisión: %s." % ("todo correcto" if not errores else "%d errores" % errores))
    return resultados, errores


# ───────────────────────── Markdown → HTML de Anki ─────────────────────────

def _en_linea(s):
    guardado = []

    def guardar(x):
        guardado.append(x)
        return "\x00%d\x00" % (len(guardado) - 1)

    s = re.sub(r"\\([\\#|*_\[\]$~=`>-])", lambda m: guardar(html.escape(m.group(1))), s)
    s = re.sub(r"`([^`]+)`", lambda m: guardar("<code>%s</code>" % html.escape(m.group(1))), s)
    s = re.sub(r"\$\$(.+?)\$\$", lambda m: guardar("\\[%s\\]" % html.escape(m.group(1))), s)
    s = re.sub(r"\$([^\s$](?:[^$]*[^\s$])?)\$", lambda m: guardar("\\(%s\\)" % html.escape(m.group(1))), s)
    s = re.sub(r"!\[\[([^\]|]+)(?:\|[^\]]*)?\]\]",
               lambda m: guardar('<img src="%s">' % html.escape(nombre_media(m.group(1)))), s)
    s = re.sub(r"\[\[([^\]|]+)(?:\|([^\]]*))?\]\]",
               lambda m: guardar(html.escape(m.group(2) or m.group(1).split("#")[-1].split("/")[-1])), s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
               lambda m: guardar('<a href="%s">%s</a>' % (html.escape(m.group(2)), html.escape(m.group(1)))), s)
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", s)
    s = re.sub(r"(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)", r"<i>\1</i>", s)
    s = re.sub(r"==(.+?)==", r"<mark>\1</mark>", s)
    s = re.sub(r"~~(.+?)~~", r"<s>\1</s>", s)
    while "\x00" in s:
        s = re.sub(r"\x00(\d+)\x00", lambda m: guardado[int(m.group(1))], s)
    return s


def a_html(texto):
    """Markdown de la tarjeta (párrafos, listas anidadas, tablas simples, énfasis, imágenes, fórmulas) a HTML."""
    salida, parrafo, pila, tabla = [], [], [], []

    def cerrar_parrafo():
        if parrafo:
            salida.append("<div>%s</div>" % "<br>".join(_en_linea(x) for x in parrafo))
            parrafo.clear()

    def cerrar_listas(hasta=-1):
        while pila and pila[-1][0] > hasta:
            salida.append("</li></%s>" % pila.pop()[1])

    def cerrar_tabla():
        if tabla:
            filas = [f for f in tabla if not re.match(r"^\|?[\s:|-]+\|?$", f)]
            celdas = [[c.strip() for c in f.strip().strip("|").split("|")] for f in filas]
            cuerpo = "".join("<tr>%s</tr>" % "".join("<%s>%s</%s>" % ("th" if i == 0 else "td", _en_linea(c),
                                                                       "th" if i == 0 else "td") for c in fila)
                             for i, fila in enumerate(celdas))
            salida.append("<table>%s</table>" % cuerpo)
            tabla.clear()

    for linea in texto.replace("\\|", "\x01").splitlines():
        linea = linea.replace("\x01", "\\|")
        m = re.match(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$", linea)
        if linea.strip().startswith("|"):
            cerrar_parrafo(); cerrar_listas()
            tabla.append(linea)
            continue
        cerrar_tabla()
        if m:
            cerrar_parrafo()
            nivel = len(m.group(1).replace("\t", "    "))
            tipo = "ol" if m.group(2)[0].isdigit() else "ul"
            if pila and nivel <= pila[-1][0]:
                cerrar_listas(nivel)
                if pila and pila[-1][0] == nivel:
                    if pila[-1][1] == tipo:
                        salida.append("</li><li>")
                    else:
                        salida.append("</li></%s><%s><li>" % (pila[-1][1], tipo))
                        pila[-1] = (nivel, tipo)
                    salida.append(_en_linea(m.group(3)))
                    continue
            salida.append("<%s><li>" % tipo)
            pila.append((nivel, tipo))
            salida.append(_en_linea(m.group(3)))
        elif not linea.strip():
            cerrar_parrafo(); cerrar_listas()
        elif pila and linea.startswith(" "):
            salida.append("<br>" + _en_linea(linea.strip()))
        else:
            cerrar_listas()
            parrafo.append(linea.strip())
    cerrar_parrafo(); cerrar_listas(); cerrar_tabla()
    return "".join(salida)


# ───────────────────────── HTML de Anki → markdown ─────────────────────────
# Inversa de a_html. Anki reescribe el HTML de un campo al guardarlo (añade <tbody>, &nbsp;, comentarios, <br />),
# así que dos HTML se comparan por su forma canónica, y una edición solo se acepta si, al volver a markdown y de
# markdown a HTML, da exactamente lo que hay en Anki (prueba de ida y vuelta).

class Inconvertible(Exception):
    pass


_VACIOS = {"br", "img", "hr"}
_TABLA_SUELTA = {"tbody", "thead", "tfoot"}
_ENLINEA = {"b": "b", "strong": "b", "i": "i", "em": "i", "mark": "mark", "s": "s", "strike": "s", "del": "s",
            "code": "code"}
_MARCAS = {"b": "**", "i": "*", "mark": "==", "s": "~~"}
_BLOQUES = {"div", "p", "ul", "ol", "table"}


class _Nodo:
    def __init__(self, tag, attrs):
        self.tag, self.attrs, self.hijos = tag, dict(attrs), []


class _Arbol(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.raiz = _Nodo("#", [])
        self.pila = [self.raiz]

    def handle_starttag(self, tag, attrs):
        if tag in _TABLA_SUELTA:
            return
        n = _Nodo(tag, attrs)
        self.pila[-1].hijos.append(n)
        if tag not in _VACIOS:
            self.pila.append(n)

    def handle_endtag(self, tag):
        for i in range(len(self.pila) - 1, 0, -1):
            if self.pila[i].tag == tag:
                del self.pila[i:]
                return

    def handle_data(self, d):
        self.pila[-1].hijos.append(d)


def _arbol(h):
    a = _Arbol()
    a.feed(h or "")
    a.close()
    return a.raiz.hijos


def _es_bloque(n):
    return isinstance(n, _Nodo) and n.tag in _BLOQUES


def _html_en_linea(nodos):
    salida = []
    for n in nodos:
        if isinstance(n, str):
            salida.append(html.escape(n.replace("\xa0", " "), quote=False))
        elif n.tag == "br":
            salida.append("<br>")
        elif n.tag == "img":
            salida.append('<img src="%s">' % html.escape(n.attrs.get("src", "")))
        elif n.tag == "a":
            salida.append('<a href="%s">%s</a>' % (html.escape(n.attrs.get("href", "")), _html_en_linea(n.hijos)))
        elif n.tag in _ENLINEA:
            t = _ENLINEA[n.tag]
            salida.append("<%s>%s</%s>" % (t, _html_en_linea(n.hijos), t))
        else:
            raise Inconvertible("la etiqueta <%s> no tiene equivalente en markdown" % n.tag)
    return "".join(salida)


def _lineas_html(nodos):
    lineas = [l.strip() for l in _html_en_linea(nodos).split("<br>")]
    while lineas and not lineas[0]:
        lineas.pop(0)
    while lineas and not lineas[-1]:
        lineas.pop()
    return lineas


def _grupos(lineas):
    """Líneas de un párrafo → grupos separados por líneas vacías (dos <br> seguidos son un párrafo nuevo)."""
    grupos = [[]]
    for l in lineas:
        if l:
            grupos[-1].append(l)
        elif grupos[-1]:
            grupos.append([])
    return [g for g in grupos if g]


def _canon_bloques(nodos):
    salida, suelto = [], []

    def vaciar():
        for g in _grupos(_lineas_html(suelto)) if suelto else []:
            salida.append("<div>%s</div>" % "<br>".join(g))
        suelto.clear()

    for n in nodos:
        if isinstance(n, _Nodo) and n.tag in ("div", "p"):
            vaciar()
            if any(_es_bloque(h) for h in n.hijos):
                salida.extend(_canon_bloques(n.hijos))
            else:
                suelto.extend(n.hijos)
                vaciar()
        elif isinstance(n, _Nodo) and n.tag in ("ul", "ol"):
            vaciar()
            salida.append(_canon_lista(n))
        elif isinstance(n, _Nodo) and n.tag == "table":
            vaciar()
            salida.append(_canon_tabla(n))
        else:
            suelto.append(n)
    vaciar()
    return salida


def _canon_lista(n):
    items = []
    for li in n.hijos:
        if isinstance(li, str):
            if li.strip():
                raise Inconvertible("texto suelto dentro de una lista")
            continue
        if li.tag != "li":
            raise Inconvertible("<%s> dentro de una lista" % li.tag)
        texto = [h for h in li.hijos if not (isinstance(h, _Nodo) and h.tag in ("ul", "ol"))]
        anidadas = [h for h in li.hijos if isinstance(h, _Nodo) and h.tag in ("ul", "ol")]
        lineas = _lineas_html(texto)
        items.append("<li>%s%s</li>" % ("<br>".join(lineas), "".join(_canon_lista(x) for x in anidadas)))
    return "<%s>%s</%s>" % (n.tag, "".join(items), n.tag)


def _canon_tabla(n):
    filas = []
    for tr in n.hijos:
        if isinstance(tr, str):
            if tr.strip():
                raise Inconvertible("texto suelto dentro de una tabla")
            continue
        if tr.tag != "tr":
            raise Inconvertible("<%s> dentro de una tabla" % tr.tag)
        celdas = []
        for c in tr.hijos:
            if isinstance(c, str):
                if c.strip():
                    raise Inconvertible("texto suelto dentro de una fila")
                continue
            if c.tag not in ("th", "td"):
                raise Inconvertible("<%s> dentro de una fila" % c.tag)
            celdas.append("<%s>%s</%s>" % (c.tag, "<br>".join(_lineas_html(c.hijos)), c.tag))
        filas.append("<tr>%s</tr>" % "".join(celdas))
    return "<table>%s</table>" % "".join(filas)


def canonico(h):
    """Forma canónica de un campo HTML (sin lo que Anki añade al guardarlo). Si trae algo que el markdown de la
    tarjeta no puede expresar, devuelve el HTML tal cual."""
    try:
        return "".join(_canon_bloques(_arbol(h)))
    except Inconvertible:
        return h or ""


def canonicos(campos):
    return {c: canonico(campos.get(c, "")) for c in CAMPOS_HUELLA}


def huella_canonica(campos):
    return huella(canonicos(campos))


def _md_texto(s, esc):
    salida = []
    for p in re.split(r"(\\\(.+?\\\)|\\\[.+?\\\])", s):
        if len(p) > 4 and p.startswith("\\(") and p.endswith("\\)"):
            salida.append("$%s$" % p[2:-2])
        elif len(p) > 4 and p.startswith("\\[") and p.endswith("\\]"):
            salida.append("$$%s$$" % p[2:-2])
        else:
            salida.append(re.sub(r"([\\*_~=`$\[\]#|])", r"\\\1", p) if esc else p)
    return "".join(salida)


def _md_en_linea(nodos, esc):
    salida = []
    for n in nodos:
        if isinstance(n, str):
            salida.append(_md_texto(n.replace("\xa0", " "), esc))
        elif n.tag == "br":
            salida.append("\n")
        elif n.tag == "img":
            salida.append("![[%s]]" % n.attrs.get("src", ""))
        elif n.tag == "a":
            salida.append("[%s](%s)" % (_md_en_linea(n.hijos, esc), n.attrs.get("href", "")))
        elif n.tag == "code":
            if not all(isinstance(h, str) for h in n.hijos):
                raise Inconvertible("formato dentro de un fragmento de código")
            salida.append("`%s`" % "".join(n.hijos))
        elif n.tag in _ENLINEA:
            marca = _MARCAS[_ENLINEA[n.tag]]
            salida.append(marca + _md_en_linea(n.hijos, esc) + marca)
        else:
            raise Inconvertible("la etiqueta <%s> no tiene equivalente en markdown" % n.tag)
    return "".join(salida)


def _md_lineas(nodos, esc, partir=False):
    """Líneas de un fragmento en línea. Con `partir`, grupos de líneas separados por líneas vacías (párrafos);
    sin él, una línea vacía no se puede expresar (viñetas y celdas) y es un error."""
    lineas = [l.strip() for l in _md_en_linea(nodos, esc).split("\n")]
    while lineas and not lineas[0]:
        lineas.pop(0)
    while lineas and not lineas[-1]:
        lineas.pop()
    if partir:
        return _grupos(lineas)
    if any(not l for l in lineas):
        raise Inconvertible("una línea vacía dentro de una viñeta o una celda")
    return lineas


def _md_lista(n, nivel, esc):
    salida = []
    k = 0
    for li in n.hijos:
        if isinstance(li, str):
            if li.strip():
                raise Inconvertible("texto suelto dentro de una lista")
            continue
        if li.tag != "li":
            raise Inconvertible("<%s> dentro de una lista" % li.tag)
        k += 1
        texto = [h for h in li.hijos if not (isinstance(h, _Nodo) and h.tag in ("ul", "ol"))]
        lineas = _md_lineas(texto, esc) or [""]
        marca = "-" if n.tag == "ul" else "%d." % k
        salida.append("%s%s %s" % (" " * nivel, marca, lineas[0]))
        salida += [" " * (nivel + 2) + l for l in lineas[1:]]
        for h in li.hijos:
            if isinstance(h, _Nodo) and h.tag in ("ul", "ol"):
                salida += _md_lista(h, nivel + 4, esc)
    return salida


def _md_tabla(n, esc):
    filas = []
    for tr in n.hijos:
        if isinstance(tr, str):
            continue
        celdas = []
        for c in tr.hijos:
            if isinstance(c, str):
                continue
            lineas = _md_lineas(c.hijos, esc)
            if len(lineas) > 1 or any("|" in l for l in lineas):
                raise Inconvertible("una celda de la tabla con saltos de línea o con «|»")
            celdas.append(lineas[0] if lineas else "")
        filas.append("| " + " | ".join(celdas) + " |")
    if not filas:
        raise Inconvertible("tabla vacía")
    ancho = filas[0].count(" | ") + 1
    return "\n".join([filas[0], "|" + "---|" * ancho] + filas[1:])


def _md_bloques(nodos, esc):
    """Nodos HTML → lista de bloques markdown (un párrafo, una lista o una tabla cada uno)."""
    salida, suelto = [], []

    def vaciar():
        for g in _md_lineas(suelto, esc, partir=True) if suelto else []:
            salida.append("\n".join(g))
        suelto.clear()

    for n in nodos:
        if isinstance(n, _Nodo) and n.tag in ("div", "p"):
            vaciar()
            if any(_es_bloque(h) for h in n.hijos):
                salida.extend(_md_bloques(n.hijos, esc))
            else:
                suelto.extend(n.hijos)
                vaciar()
        elif isinstance(n, _Nodo) and n.tag in ("ul", "ol"):
            vaciar()
            salida.append("\n".join(_md_lista(n, 0, esc)))
        elif isinstance(n, _Nodo) and n.tag == "table":
            vaciar()
            salida.append(_md_tabla(n, esc))
        else:
            suelto.append(n)
    vaciar()
    return salida


_ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+")


def _bloques_de(texto):
    """Bloques del markdown de una tarjeta (párrafo, lista o tabla) y el separador que había entre cada uno
    («\\n\\n» si los separaba una línea vacía, «\\n» si estaban pegados). El HTML de la concatenación es el
    de los bloques por separado."""
    bloques, seps, actual, tipo, vacia = [], [], [], None, False
    for linea in texto.strip("\n").split("\n"):
        if not linea.strip():
            vacia = True
            continue
        if linea.strip().startswith("|"):
            nuevo = "tabla"
        elif _ITEM.match(linea):
            nuevo = "lista"
        elif tipo == "lista" and linea.startswith(" "):
            nuevo = "lista"
        else:
            nuevo = "texto"
        if actual and (vacia or nuevo != tipo):
            bloques.append("\n".join(actual))
            seps.append("\n\n" if vacia else "\n")
            actual = []
        actual.append(linea)
        tipo, vacia = nuevo, False
    if actual:
        bloques.append("\n".join(actual))
    return bloques, seps


def _reusar(nuevos, originales):
    """Conserva el markdown original de los bloques cuyo HTML no cambió (sus enlaces [[…]], su formato).
    Devuelve [(bloque, posición en el original o None)]."""
    parejas = difflib.SequenceMatcher(None, [a_html(b) for b in nuevos], [a_html(b) for b in originales],
                                      autojunk=False)
    salida = [(b, None) for b in nuevos]
    for tag, i1, i2, j1, j2 in parejas.get_opcodes():
        if tag == "equal":
            salida[i1:i2] = [(originales[j], j) for j in range(j1, j2)]
    return salida


def _unir(items, seps):
    texto = ""
    for k, (b, j) in enumerate(items):
        if k:
            previo = items[k - 1][1]
            texto += seps[previo] if previo is not None and j is not None and j == previo + 1 else "\n\n"
        texto += b
    return texto


def _convertir(actual, t, esc):
    frente = _arbol(actual.get("Frente", ""))
    if t["formato"] == "cloze":
        k = next((i for i, n in enumerate(frente) if _es_bloque(n)), len(frente))
        titulo_nodos, de_frente = frente[:k], _md_bloques(frente[k:], esc)
    else:
        if any(_es_bloque(n) for n in frente):
            raise Inconvertible("el frente tiene párrafos o listas; en la nota es el título de una sola línea")
        titulo_nodos, de_frente = frente, []
    titulo = _md_en_linea(titulo_nodos, esc).strip()
    if "\n" in titulo:
        raise Inconvertible("el frente tiene saltos de línea; en la nota es el título de una sola línea")
    if not titulo:
        raise Inconvertible("el frente quedó vacío")
    if _en_linea(titulo) == _en_linea(t["frente"]):
        titulo = t["frente"]
    originales, seps = _bloques_de(t["reverso"])
    reverso = _unir(_reusar(de_frente + _md_bloques(_arbol(actual.get("Reverso", "")), esc), originales), seps)
    if t["formato"] != "cloze" and not reverso:
        raise Inconvertible("el reverso quedó vacío")
    imagen = _md_en_linea(_arbol(actual.get("Imagen", "")), esc).strip()
    previa = (t["meta"].get("imagen frente") or "").strip()
    if imagen and _en_linea(imagen) == _en_linea(previa):
        imagen = previa
    nueva = dict(t, frente=titulo, reverso=reverso, meta=dict(t["meta"], **{"imagen frente": imagen}))
    campos = campos_de(nueva)
    for c in ("Frente", "Reverso", "Imagen"):
        if canonico(campos[c]) != canonico(actual.get(c, "")):
            raise Inconvertible("al volver a markdown, el campo %s no queda igual que en Anki" % c)
    return {"frente": titulo, "reverso": reverso, "imagen": imagen}


def a_markdown(actual, t):
    """Frente, Reverso e Imagen de Anki → markdown de la nota ({frente, reverso, imagen}), o Inconvertible.

    `t` es la tarjeta de la nota (da el formato y el markdown original, que se conserva en lo que no cambió)."""
    try:
        return _convertir(actual, t, False)
    except Inconvertible:
        return _convertir(actual, t, True)


# ───────────────────────── Anki ─────────────────────────

class ErrorAnki(Exception):
    pass


def anki(accion, **params):
    datos = json.dumps({"action": accion, "version": 6, "params": params}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(ANKI, datos), timeout=60) as r:
            respuesta = json.load(r)
    except OSError as e:
        raise ErrorAnki("No hay conexión con AnkiConnect (%s). ¿Está Anki abierto en el Mac?" % e)
    if respuesta.get("error"):
        raise ErrorAnki("%s: %s" % (accion, respuesta["error"]))
    return respuesta.get("result")


CSS = """.card { font-family: -apple-system, "Segoe UI", Roboto, sans-serif; font-size: 20px; line-height: 1.45;
  text-align: left; color: #1d1d1f; background: #fff; max-width: 42em; margin: 0 auto; padding: 0 .4em; }
.nightMode .card, .card.nightMode { color: #e8e8e8; background: #1e1e1e; }
.frente { font-weight: 600; }
img { max-width: 100%; height: auto; display: block; margin: .5em auto; }
ul, ol { margin: .3em 0; padding-left: 1.3em; }
table { border-collapse: collapse; font-size: .85em; margin: .5em 0; }
td, th { border: 1px solid #999; padding: .2em .4em; }
mark { background: #ffe58a; color: inherit; }
.nightMode mark { background: #6b5a00; }
.cloze { font-weight: 700; color: #0a64d8; }
.nightMode .cloze { color: #6cb4ff; }
.fuente { margin-top: 1.2em; font-size: .7em; color: #888; }
.fuente a { color: #888; }
.id { font-size: .6em; color: #aaa; margin-top: .3em; }"""

PIE = ('<div class="fuente">{{Fuente}}{{#Enlace}} · <a href="{{Enlace}}">abrir en Obsidian (Mac)</a>{{/Enlace}}'
       '</div><div class="id">{{ID}}</div>')
PLANTILLAS = {
    "básica": [{"Name": "Tarjeta", "Front": '<div class="frente">{{Frente}}</div>{{Imagen}}',
                "Back": '{{FrontSide}}<hr id="answer">{{Reverso}}' + PIE}],
    "inversa": [{"Name": "Directa", "Front": '<div class="frente">{{Frente}}</div>{{Imagen}}',
                 "Back": '{{FrontSide}}<hr id="answer">{{Reverso}}' + PIE},
                {"Name": "Inversa", "Front": '<div class="frente">{{Reverso}}</div>',
                 "Back": '{{FrontSide}}<hr id="answer"><div class="frente">{{Frente}}</div>{{Imagen}}' + PIE}],
    "cloze": [{"Name": "Cloze", "Front": '<div class="frente">{{cloze:Frente}}</div>{{Imagen}}',
               "Back": '<div class="frente">{{cloze:Frente}}</div>{{Imagen}}'
                       '{{#Reverso}}<hr id="answer">{{Reverso}}{{/Reverso}}' + PIE}],
}


def preparar_modelos(simular):
    existentes = set(anki("modelNames"))
    acciones = []
    for formato, nombre in MODELOS.items():
        if nombre not in existentes:
            acciones.append("crear el tipo de nota «%s»" % nombre)
            if not simular:
                anki("createModel", modelName=nombre, inOrderFields=CAMPOS, css=CSS,
                     isCloze=formato == "cloze", cardTemplates=PLANTILLAS[formato])
            continue
        campos = anki("modelFieldNames", modelName=nombre)
        if campos != CAMPOS:
            raise ErrorAnki("El tipo de nota «%s» tiene los campos %s y se esperaban %s: corregirlo en Anki "
                            "(Herramientas → Tipos de nota) antes de enviar." % (nombre, campos, CAMPOS))
        actuales = anki("modelTemplates", modelName=nombre)
        deseadas = {p["Name"]: {"Front": p["Front"], "Back": p["Back"]} for p in PLANTILLAS[formato]}
        if set(actuales) != set(deseadas):
            raise ErrorAnki("El tipo de nota «%s» tiene las plantillas %s y se esperaban %s."
                            % (nombre, sorted(actuales), sorted(deseadas)))
        if actuales != deseadas:
            acciones.append("actualizar las plantillas de «%s»" % nombre)
            if not simular:
                anki("updateModelTemplates", model={"name": nombre, "templates": deseadas})
        if anki("modelStyling", modelName=nombre).get("css") != CSS:
            acciones.append("actualizar el estilo de «%s»" % nombre)
            if not simular:
                anki("updateModelStyling", model={"name": nombre, "css": CSS})
    return acciones


def huella(campos):
    return hashlib.sha256(json.dumps([campos.get(c, "") for c in CAMPOS_HUELLA]).encode()).hexdigest()[:16]


def leer_sync(valor):
    try:
        return json.loads(html.unescape(valor or "")) or {}
    except ValueError:
        return {}


def dividir_cloze(reverso):
    """Cuerpo de un cloze → (bloques que van al frente, extra).

    Los bloques (separados por líneas vacías) hasta el último que tiene huecos, por ejemplo una tabla con
    {{c1::…}} en sus celdas, se muestran en el frente junto con el título; los que siguen son el extra.
    Si el cuerpo no tiene huecos, todo es extra, como antes."""
    bloques = [b.strip() for b in re.split(r"\n[ \t]*\n", reverso) if b.strip()]
    con_huecos = [i for i, b in enumerate(bloques) if CLOZE.search(b)]
    if not con_huecos:
        return "", reverso
    corte = con_huecos[-1] + 1
    return "\n\n".join(bloques[:corte]), "\n\n".join(bloques[corte:])


def campos_de(t):
    imagen = (t["meta"].get("imagen frente") or "").strip()
    frente, reverso = _en_linea(t["frente"]), t["reverso"]
    if t["formato"] == "cloze":
        bloques, reverso = dividir_cloze(reverso)
        if bloques:
            frente += a_html(bloques)
    campos = {"Frente": frente, "Reverso": a_html(reverso),
              "Imagen": _en_linea(imagen) if imagen else "", "Fuente": html.escape(t["fuente_texto"], quote=False),
              "Enlace": html.escape(t["enlace"]), "ID": t["id"]}
    return campos


def es_gestionada(etiqueta, propias_previas):
    return etiqueta.split("::")[0].lower() in FAMILIAS or etiqueta in propias_previas


def cargar_anki(mazo=None):
    """Notas de los tipos «<raíz> · …» por ID (con sus etiquetas y campos) y sus tarjetas por cardId (cola y mazo)."""
    existentes = {}
    consulta = '"note:%s · *"' % TIPO + (' "deck:%s"' % mazo if mazo else "")
    ids_notas = anki("findNotes", query=consulta)
    for info in anki("notesInfo", notes=ids_notas) if ids_notas else []:
        if info.get("modelName") not in MODELOS.values():
            continue
        existentes.setdefault(info["fields"]["ID"]["value"].strip(), []).append(info)
    tarjetas_anki = {}
    todas = [c for infos in existentes.values() for i in infos for c in i["cards"]]
    for c in anki("cardsInfo", cards=todas, fields=["cardId", "queue", "deckName"]) if todas else []:
        tarjetas_anki[c["cardId"]] = c
    return existentes, tarjetas_anki


def ids_fuera_del_mazo(existentes, tarjetas_anki):
    """ID de las notas con alguna carta fuera de MAZO_RAIZ (y de sus submazos)."""
    dentro = lambda m: m == MAZO_RAIZ or m.startswith(MAZO_RAIZ + "::")
    return {tid for tid, infos in existentes.items() for i in infos for c in i["cards"]
            if not dentro(tarjetas_anki.get(c, {}).get("deckName", ""))}


def editada_en_anki(actual, campos_vault, base, vault_cambio):
    """True si el contenido de la tarjeta en Anki cambió desde el último acuerdo (la huella guardada).

    Anki reescribe el HTML al guardarlo, así que no basta comparar la huella del HTML crudo: si la nota del vault no
    cambió, se compara el contenido canónico con el del vault; si cambió, se acepta la huella del HTML crudo o la
    del canónico."""
    if not base:
        return False
    if huella(actual) == base or huella_canonica(actual) == base:
        return False
    if not vault_cambio:
        return canonicos(actual) != canonicos(campos_vault)
    return True


def suspension_en_anki(info, tarjetas_anki):
    """True si todas las cartas de la nota están suspendidas, False si ninguna, None si solo algunas."""
    colas = [tarjetas_anki[c].get("queue") == -1 for c in info["cards"] if c in tarjetas_anki]
    if not colas or (any(colas) and not all(colas)):
        return None
    return colas[0]


def campo_sync(sync):
    return html.escape(json.dumps(sync, ensure_ascii=False))


class Registro:
    """Tarjetas que están en Anki: ID → nota y huella del último acuerdo. Una que figura aquí y ya no está en Anki se
    borró allí (y no es una tarjeta nueva del vault). La primera vez se arma con lo que hay en Anki."""

    def __init__(self, existentes):
        nombre = "enviadas.json" if MAZO_RAIZ == TIPO else "enviadas-%s.json" % slug(MAZO_RAIZ)
        self.ruta = os.path.join(RAIZ, "00 Sistema", "Datos", "Flashcards", nombre)
        if os.path.isfile(self.ruta):
            try:
                self.tarjetas = json.loads(leer(self.ruta))["tarjetas"]
            except (ValueError, KeyError):
                raise ErrorAnki("El registro %s está dañado: recuperarlo desde git." % rel(self.ruta))
            return
        self.tarjetas = {}
        for tid, infos in existentes.items():
            if tid and RETIRADA not in infos[0]["tags"]:
                sync = leer_sync(infos[0]["fields"]["Sincronización"]["value"])
                self.anotar(tid, sync.get("nota", ""), sync.get("huella", ""))

    def anotar(self, tid, nota, h):
        self.tarjetas[tid] = {"nota": nota, "huella": h}

    def quitar(self, tid):
        self.tarjetas.pop(tid, None)

    def guardar(self):
        os.makedirs(os.path.dirname(self.ruta), exist_ok=True)
        with open(self.ruta, "w", encoding="utf-8") as f:
            json.dump({"v": 1, "tarjetas": self.tarjetas}, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")


def sincronizar_ankiweb(momento):
    try:
        anki("sync")
        print("Sincronizado con AnkiWeb%s." % momento)
    except ErrorAnki as e:
        print("⚠ No se pudo sincronizar con AnkiWeb%s (%s). Sincronizar a mano en Anki." % (momento, e))


def _cambiados(actual, campos):
    return ", ".join(c for c in CAMPOS_HUELLA if canonico(actual.get(c, "")) != canonico(campos[c]))


def enviar(rutas, simular, forzar, sincronizar, mazo_raiz=None, informe=None):
    """`informe` es el de `traer` en el ciclo completo: lo que ya informó no se repite aquí."""
    global MAZO_RAIZ
    callar = informe["informadas"] if informe else set()
    if mazo_raiz:
        MAZO_RAIZ = mazo_raiz
    resultados, errores = revisar(rutas)
    if errores:
        print("\nNo se envía nada: hay errores en la revisión.")
        return 1
    tarjetas = [(r, t) for r in resultados for t in r["tarjetas"]]
    print()
    version = anki("version")
    if version < 6:
        raise ErrorAnki("AnkiConnect versión %s; se necesita la 6 o mayor." % version)
    for a in preparar_modelos(simular):
        print("· " + ("Se va a " if simular else "") + a)

    existentes, tarjetas_anki = cargar_anki()
    if mazo_raiz:
        fuera = sorted({t["id"] for _, t in tarjetas if t["id"] in existentes}
                       & ids_fuera_del_mazo(existentes, tarjetas_anki))
        if fuera:
            print("\nNo se envía nada: con --mazo-raiz %s, estos ID ya están en Anki fuera de ese mazo y `enviar` "
                  "movería o cambiaría esas tarjetas: %s. Usar notas de prueba con ID propios." % (MAZO_RAIZ, ", ".join(fuera)))
            return 1
        existentes = {tid: infos for tid, infos in existentes.items()
                      if tid not in ids_fuera_del_mazo({tid: infos}, tarjetas_anki)}
    registro = Registro(existentes)

    cont = {k: 0 for k in ("nuevas", "actualizadas", "sin cambios", "movidas", "etiquetas", "suspendidas",
                           "reactivadas", "conflictos", "editadas en Anki", "borradas en Anki",
                           "cambios de Anki por traer", "errores")}
    mazos_necesarios = {t["mazo"] for _, t in tarjetas if not t["retirada"]}
    faltan = sorted(mazos_necesarios - set(anki("deckNames")))
    for m in faltan:
        print("· %s el mazo %s" % ("Se va a crear" if simular else "Creado", m))
        if not simular:
            anki("createDeck", deck=m)

    def subir_imagenes(t):
        for nombre, ruta in t["imagenes"].items():
            if not simular:
                real = anki("storeMediaFile", filename=nombre, path=ruta)
                if real != nombre:
                    raise ErrorAnki("Anki guardó la imagen %s como %s: la tarjeta no la mostraría." % (nombre, real))

    for r, t in tarjetas:
        tid, campos = t["id"], campos_de(t)
        h = huella(campos)
        infos = existentes.get(tid, [])
        if len(infos) > 1:
            if tid not in callar:
                print("✗ %s está %d veces en Anki; se omite (borrar los duplicados en Anki)." % (tid, len(infos)))
            cont["errores"] += 1
            continue
        if not infos:
            if t["retirada"]:
                registro.quitar(tid)
                continue
            if tid in registro.tarjetas and tid not in forzar:
                if tid in callar:
                    continue
                previa = registro.tarjetas[tid]["huella"]
                destino = ("`traer` la pasa a Retiradas, salvo que actúe el freno de borrados" if previa in ("", h) else
                           "la nota cambió después: `traer --aceptar-borrados %s` la retira" % tid)
                print("? %s se borró en Anki: no se vuelve a crear; %s (--forzar %s la crea de nuevo)."
                      % (tid, destino, tid))
                cont["borradas en Anki"] += 1
                continue
            sync = {"v": 1, "huella": h, "etiquetas": t["etiquetas_propias"], "nota": rel(r["ruta"]),
                    "suspendida": suspendida_en_nota(t)}
            campos["Sincronización"] = campo_sync(sync)
            print("+ %s %s" % (tid, re.sub(r"<[^>]+>", "", campos["Frente"])[:70]))
            if not simular:
                subir_imagenes(t)
                nid = anki("addNote", note={"deckName": t["mazo"], "modelName": MODELOS[t["formato"]],
                                            "fields": campos, "tags": t["etiquetas"],
                                            "options": {"allowDuplicate": True}})
                if sync["suspendida"]:
                    anki("suspend", cards=anki("notesInfo", notes=[nid])[0]["cards"])
                registro.anotar(tid, rel(r["ruta"]), h)
            cont["nuevas"] += 1
            continue
        info = infos[0]
        if info["modelName"] != MODELOS[t["formato"]]:
            print("✗ %s: en Anki es «%s» y en la nota es %s. Cambiar el formato no conserva bien el historial: "
                  "retirar la tarjeta y crear otra con un ID nuevo." % (tid, info["modelName"], t["formato"]))
            cont["errores"] += 1
            continue
        actual = {c: v["value"] for c, v in info["fields"].items()}
        sync = leer_sync(actual.get("Sincronización"))
        # Tres versiones: la del último acuerdo (huella en sync), la de Anki ahora y la del vault ahora.
        cambio_en_vault = h != sync.get("huella")
        editada = editada_en_anki(actual, campos, sync.get("huella"), cambio_en_vault)
        iguales = canonicos(actual) == canonicos(campos)
        nuevo = dict(sync, v=1, huella=h, nota=rel(r["ruta"]), etiquetas=sync.get("etiquetas", []))
        if t["retirada"]:
            pass  # suspendida: no se actualiza ni se informa si se editó en Anki
        elif iguales:
            cont["sin cambios"] += 1
            if sync.get("huella") != h or sync.get("nota") != rel(r["ruta"]):
                if not simular:
                    anki("updateNoteFields", note={"id": info["noteId"],
                                                   "fields": {"Sincronización": campo_sync(nuevo)}})
                sync = nuevo
        elif editada and tid not in forzar:
            if tid in callar:
                pass
            elif cambio_en_vault:
                print("! %s se editó en Anki y también cambió en la nota (%s). No se sobrescribe: decidir qué "
                      "versión queda (--forzar %s deja la del vault)." % (tid, _cambiados(actual, campos), tid))
                cont["conflictos"] += 1
            else:
                print("! %s se editó en Anki (%s) y la nota no cambió. No se sobrescribe: pasar la corrección "
                      "a la nota o usar --forzar %s." % (tid, _cambiados(actual, campos), tid))
                cont["editadas en Anki"] += 1
        else:
            campos["Sincronización"] = campo_sync(nuevo)
            print("~ %s actualizada" % tid)
            cont["actualizadas"] += 1
            if not simular:
                subir_imagenes(t)
                anki("updateNoteFields", note={"id": info["noteId"], "fields": campos})
            sync = nuevo
        if t["retirada"]:
            registro.quitar(tid)
        elif sync.get("huella") == h:
            registro.anotar(tid, rel(r["ruta"]), h)
        elif tid not in registro.tarjetas:
            registro.anotar(tid, rel(r["ruta"]), sync.get("huella", ""))
        # Etiquetas: se reemplazan las familias del script y las propias enviadas antes; el resto se conserva. Una
        # propia que se quitó en Anki no se vuelve a poner: la quita de la nota `traer`.
        previas = set(sync.get("etiquetas", []))
        en_anki = {x.casefold() for x in info["tags"]}
        quitadas = [] if t["retirada"] or tid in forzar else [
            x for x in t["etiquetas_propias"] if x in previas and x.casefold() not in en_anki]
        if quitadas and tid not in callar:
            print("# %s: %s se quitó en Anki; no se vuelve a poner (la quita de la nota `traer`)."
                  % (tid, " ".join(quitadas)))
            cont["cambios de Anki por traer"] += 1
        deseadas = [x for x in t["etiquetas"] if x not in quitadas] + ([RETIRADA] if t["retirada"] else [])
        nuevas = [x for x in info["tags"] if not es_gestionada(x, previas)] + deseadas
        if sorted(set(nuevas), key=str.lower) != sorted(set(info["tags"]), key=str.lower) or \
                previas != set(t["etiquetas_propias"]):
            if not simular:
                anki("updateNoteTags", note=info["noteId"], tags=sorted(set(nuevas)))
                if previas != set(t["etiquetas_propias"]):
                    sync = dict(sync, etiquetas=t["etiquetas_propias"])
                    anki("updateNoteFields", note={"id": info["noteId"],
                                                   "fields": {"Sincronización": campo_sync(sync)}})
            cont["etiquetas"] += 1
        cartas = [tarjetas_anki[c] for c in info["cards"] if c in tarjetas_anki]
        ids_cartas = [c["cardId"] for c in cartas]
        activas = [c["cardId"] for c in cartas if c.get("queue") != -1]
        dormidas = [c["cardId"] for c in cartas if c.get("queue") == -1]
        if t["retirada"]:
            if activas:
                print("- %s retirada: se suspende" % tid)
                if not simular:
                    anki("suspend", cards=activas)
                cont["suspendidas"] += 1
            continue
        # Suspensión: tres vías, con la del último acuerdo (sync["suspendida"]).
        en_nota, en_anki_s = suspendida_en_nota(t), suspension_en_anki(info, tarjetas_anki)
        base_s = bool(sync.get("suspendida"))
        if RETIRADA in info["tags"]:
            if en_nota and activas:
                print("⏸ %s vuelve de Retiradas y sigue suspendida" % tid)
                if not simular:
                    anki("suspend", cards=ids_cartas)
                cont["suspendidas"] += 1
            elif not en_nota and dormidas:
                print("+ %s vuelve de Retiradas: se reactiva" % tid)
                if not simular:
                    anki("unsuspend", cards=dormidas)
                cont["reactivadas"] += 1
            nueva_base = en_nota
        elif en_nota == en_anki_s:
            nueva_base = en_nota
        elif en_nota != base_s or tid in forzar:
            cambiar = activas if en_nota else dormidas
            if cambiar:
                print("%s %s: se %s en Anki" % ("⏸" if en_nota else "▶", tid,
                                                "suspende" if en_nota else "reactiva"))
                if not simular:
                    anki("suspend" if en_nota else "unsuspend", cards=cambiar)
                cont["suspendidas" if en_nota else "reactivadas"] += 1
            nueva_base = en_nota
        else:
            if en_anki_s is not None and tid not in callar:
                print("# %s está %s en Anki y la nota no cambió: la aplica `traer`."
                      % (tid, "suspendida" if en_anki_s else "activa"))
                cont["cambios de Anki por traer"] += 1
            nueva_base = base_s
        if nueva_base != base_s:
            sync = dict(sync, suspendida=nueva_base)
            if not simular:
                anki("updateNoteFields", note={"id": info["noteId"],
                                               "fields": {"Sincronización": campo_sync(sync)}})
        otras = [c["cardId"] for c in cartas if c.get("deckName") != t["mazo"]]
        if otras:
            print("→ %s pasa al mazo %s" % (tid, t["mazo"]))
            if not simular:
                anki("changeDeck", cards=otras, deck=t["mazo"])
            cont["movidas"] += 1

    if not rutas:
        ids_vault = {t["id"] for _, t in tarjetas}
        sobran = sorted(x for x in existentes if x and x not in ids_vault and x not in callar)
        for x in sobran:
            print("? %s está en Anki pero en ninguna nota del vault (no se toca)." % x)
        if existentes.get("") and informe is None:
            print("? %d tarjetas creadas en Anki sin pasar al vault (verlas con `traer --simular`)."
                  % len(existentes[""]))
    print("\n%s: %s." % ("Simulación" if simular else "Envío",
                         ", ".join("%s %d" % (k, v) for k, v in cont.items() if v) or "nada que hacer"))
    if simular:
        print("No se escribió nada en Anki.")
    else:
        registro.guardar()
        if sincronizar:
            sincronizar_ankiweb("")
    return 1 if cont["errores"] else 0


IGNORAR_ETIQUETAS = {"leech", "marked"}  # las pone Anki solo; no son del vault


def _antes_despues(antes, despues):
    """Líneas de diferencia de un campo, para mostrar «antes → después» sin volcar la tarjeta entera."""
    salida = []
    for l in difflib.unified_diff(antes.splitlines(), despues.splitlines(), lineterm="", n=0):
        if not l.startswith(("---", "+++", "@@")):
            salida.append("      %s %s" % ("−" if l[0] == "-" else "+", l[1:][:160]))
    return salida


def etiquetas_a_mano(info, sync):
    """(agregadas, quitadas) en Anki desde el último acuerdo: etiquetas que no son de las familias del script ni
    propias ya enviadas, y propias enviadas que ya no están."""
    previas = set(sync.get("etiquetas", []))
    bajas = {x.casefold() for x in IGNORAR_ETIQUETAS}
    en_anki = {x.casefold() for x in info["tags"]}
    agregadas = sorted(x for x in info["tags"] if not es_gestionada(x, previas) and x.casefold() not in bajas)
    quitadas = sorted(x for x in previas if x.casefold() not in en_anki)
    return agregadas, quitadas


def clasificar(t, info, campos):
    """Compara una tarjeta del vault con su nota en Anki (tres vías, con la huella del último acuerdo).

    Devuelve (clase, detalle): «igual», «solo-vault», «solo-anki» (detalle = markdown nuevo), «igual-en-ambos»,
    «conflicto» o «no-convertible» (detalle = motivo)."""
    actual = {c: v["value"] for c, v in info["fields"].items()}
    sync = leer_sync(actual.get("Sincronización"))
    cambio_en_vault = huella(campos) != sync.get("huella")
    if not editada_en_anki(actual, campos, sync.get("huella"), cambio_en_vault):
        return ("solo-vault" if cambio_en_vault else "igual"), None
    if canonicos(actual) == canonicos(campos):
        return "igual-en-ambos", None
    contenido = {c: canonico(actual.get(c, "")) != canonico(campos[c]) for c in CAMPOS_HUELLA}
    if cambio_en_vault:
        return "conflicto", [c for c, x in contenido.items() if x]
    if not any(contenido[c] for c in ("Frente", "Reverso", "Imagen")):
        return "no-convertible", "solo cambió %s, que el vault calcula" % ", ".join(c for c, x in contenido.items() if x)
    try:
        return "solo-anki", a_markdown(actual, t)
    except Inconvertible as e:
        return "no-convertible", str(e)


# ───────────────────────── Anki → vault ─────────────────────────

CARPETA_IMAGENES = "Adjuntos/Imágenes de flashcards"
EXTENSIONES_IMAGEN = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")
# Freno: no se retira ninguna con más de MAX_BORRADOS a la vez, ni cuando en una nota se borran dos o más que pasan
# de MAX_BORRADOS_NOTA de sus tarjetas (o su única tarjeta). Una sola borrada en una nota con varias se retira.
MAX_BORRADOS, MAX_BORRADOS_NOTA = 5, 0.2
NOMBRES_META = {"fuente": "Fuente", "formato": "Formato", "imagen frente": "Imagen frente", "etiquetas": "Etiquetas",
                "suspendida": "Suspendida"}
CAMPOS_CONTENIDO = ("Frente", "Reverso", "Imagen")


def _imagenes_de(frente, reverso, imagen):
    return {x.group(1).strip() for x in ENLACE.finditer("\n".join((frente, reverso, imagen)))
            if x.group(0).startswith("!")}


def imagenes_nuevas(t, nueva, vault):
    """Imágenes que la versión de Anki agrega a la tarjeta y faltan en el vault: {nombre: contenido}."""
    antes = _imagenes_de(t["frente"], t["reverso"], t["meta"].get("imagen frente") or "")
    pendientes = {}
    for nombre in sorted(_imagenes_de(nueva["frente"], nueva["reverso"], nueva["imagen"]) - antes):
        if os.path.basename(nombre) != nombre or nombre.startswith(".") \
                or not nombre.lower().endswith(EXTENSIONES_IMAGEN):
            raise Inconvertible("«%s» no es un nombre de imagen que se pueda copiar" % nombre)
        datos = anki("retrieveMediaFile", filename=nombre)
        datos = base64.b64decode(datos) if datos else None
        ruta = vault.imagen(nombre)
        if ruta:
            # El disco no distingue mayúsculas: hay que comparar con el nombre real del archivo.
            carpeta, base = os.path.split(ruta)
            real = next((x for x in os.listdir(carpeta) if nfc(x).casefold() == nfc(base).casefold()), base)
            if nfc(real) != nfc(base):
                raise Inconvertible("la imagen «%s» solo coincide por mayúsculas con «%s» del vault" % (nombre, real))
            if datos is not None:
                with open(ruta, "rb") as f:
                    if f.read() != datos:
                        raise Inconvertible("la imagen «%s» de Anki es distinta de la del vault con ese nombre"
                                            % nombre)
        elif datos is None:
            raise Inconvertible("la imagen «%s» no está en Anki ni en el vault" % nombre)
        else:
            pendientes[nombre] = datos
    return pendientes


def _citar(lineas):
    return ["> " + l if l else ">" for l in lineas]


def _poner_meta(metas, clave, valor):
    """Cambia, agrega (en el orden habitual) o quita una viñeta de metadatos; las demás quedan como estaban."""
    claves = [META.match(re.sub(r"^> ?", "", l)).group(1).lower() for l in metas]
    nueva = "> - **%s:** %s" % (NOMBRES_META[clave], valor)
    if clave in claves:
        i = claves.index(clave)
        return metas[:i] + ([nueva] if valor else []) + metas[i + 1:]
    if not valor:
        return metas
    orden = list(NOMBRES_META)
    i = max((n + 1 for n, c in enumerate(claves) if orden.index(c) < orden.index(clave)), default=0)
    return metas[:i] + [nueva] + metas[i:]


def reescribir_tarjeta(bloque, t, cambios):
    """Líneas de una tarjeta (callout, línea en blanco e ID) con los cambios; lo que no cambió queda igual."""
    n = 1
    while n < len(bloque) and bloque[n].startswith(">"):
        n += 1
    cabecera, cuerpo, resto = bloque[0], bloque[1:n], bloque[n:]
    k = len(cuerpo)
    while k > 0 and META.match(re.sub(r"^> ?", "", cuerpo[k - 1])):
        k -= 1
    reverso, metas = cuerpo[:k], cuerpo[k:]
    nuevo = cambios.get("contenido")
    if nuevo:
        if nuevo["frente"] != t["frente"]:
            cabecera = "> [!flashcard]%s %s" % (t["plegado"], nuevo["frente"])
        if nuevo["reverso"] != t["reverso"]:
            reverso = _citar(nuevo["reverso"].split("\n")) + [">"] if nuevo["reverso"] else [">"]
        if nuevo["imagen"] != (t["meta"].get("imagen frente") or "").strip():
            metas = _poner_meta(metas, "imagen frente", nuevo["imagen"])
    if "etiquetas" in cambios:
        metas = _poner_meta(metas, "etiquetas", " ".join(cambios["etiquetas"]))
    if "suspendida" in cambios:
        metas = _poner_meta(metas, "suspendida", "sí" if cambios["suspendida"] else "")
    return [cabecera] + reverso + metas + resto


def _unir_lineas(lineas):
    return "\n".join(lineas).rstrip("\n") + "\n"


def _fin_de_seccion(lineas, i):
    """Índice del siguiente H2 después de la línea i (o el final de la nota)."""
    return next((j for j in range(i + 1, len(lineas)) if lineas[j].startswith("## ")), len(lineas))


def _agregar_en_seccion(lineas, h, bloque):
    """Pone un bloque al final de la sección cuyo encabezado está en la línea h."""
    fin = _fin_de_seccion(lineas, h)
    ultimo = fin
    while ultimo > h + 1 and not lineas[ultimo - 1].strip():
        ultimo -= 1
    return lineas[:ultimo] + [""] + bloque + ([""] if fin < len(lineas) else []) + lineas[fin:]


def retirar_en_texto(texto, tid):
    """Pasa la tarjeta a «## Retiradas» y quita el encabezado de la sección si quedó vacía."""
    t = next(t for t in leer_tarjetas(texto) if t["id"] == tid)
    lineas = texto.splitlines()
    i = t["linea"] - 1
    bloque = lineas[i:t["fin"]]
    del lineas[i:t["fin"]]
    while 0 < i < len(lineas) and not lineas[i].strip() and not lineas[i - 1].strip():
        del lineas[i]
    h = next((j for j in range(min(i, len(lineas)) - 1, -1, -1) if lineas[j].startswith("## ")), None)
    if h is not None and not any(l.strip() for l in lineas[h + 1:_fin_de_seccion(lineas, h)]):
        del lineas[h:_fin_de_seccion(lineas, h)]
    r = next((j for j, l in enumerate(lineas) if re.match(r"^## +Retiradas\s*$", l, re.I)), None)
    if r is None:
        while lineas and not lineas[-1].strip():
            lineas.pop()
        lineas += ["", "## Retiradas"]
        r = len(lineas) - 1
    return _unir_lineas(_agregar_en_seccion(lineas, r, bloque))


def actualizar_propiedades(texto):
    """`fecha_actualizacion` de hoy y `n_tarjetas` con las tarjetas activas."""
    activas = sum(1 for t in leer_tarjetas(texto) if not t["retirada"])
    fin = texto.find("\n---", 4)
    cabecera = texto[:fin]
    for clave, valor in (("fecha_actualizacion", datetime.date.today().isoformat()), ("n_tarjetas", str(activas))):
        cabecera = re.sub(r'(?m)^(%s:[ \t]*"?)[^"\n]*("?)$' % clave, lambda m: m.group(1) + valor + m.group(2), cabecera)
    return cabecera + texto[fin:]


def _escribir(ruta, texto):
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(texto)


def escribir_nota(ruta, original, nuevo, de_anki, imagenes=None):
    """Escribe la nota y la comprueba: sin errores de revisión y con las tarjetas traídas iguales a las de Anki
    (`de_anki`: ID → campos de Anki). `imagenes` ({nombre: contenido}, las pegadas en Anki que faltan en el vault) se
    escriben antes, porque la revisión las busca. Si algo falla, restaura la nota, borra esas imágenes y devuelve
    (None, motivo)."""
    if leer(ruta) != original:
        return None, "la nota cambió mientras se procesaba"
    creadas = []
    for nombre, datos in (imagenes or {}).items():
        destino = os.path.join(RAIZ, CARPETA_IMAGENES, nombre)
        if os.path.exists(destino):
            continue
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "wb") as f:
            f.write(datos)
        creadas.append(destino)
    _escribir(ruta, nuevo)
    r = revisar_nota(ruta, Vault(), {})
    problema = "; ".join(r["errores"])
    if not problema:
        por_id = {t["id"]: t for t in r["tarjetas"]}
        for tid, actual in de_anki.items():
            campos = campos_de(por_id[tid]) if tid in por_id else {}
            distintos = [c for c in CAMPOS_CONTENIDO if canonico(campos.get(c, "")) != canonico(actual.get(c, ""))]
            if distintos:
                problema = "%s no queda igual que en Anki (%s)" % (tid, ", ".join(distintos))
                break
    if problema:
        _escribir(ruta, original)
        for destino in creadas:
            os.remove(destino)
        return None, problema
    return r, None


def acordar(info, t, nota, registro, tarjetas_anki):
    """Deja Anki de acuerdo con la tarjeta de la nota tras escribirla: etiquetas y campo «Sincronización»; los campos
    solo si el contenido ya coincide (si la nota tiene un cambio pendiente o hay conflicto, Anki no se toca)."""
    actual = {c: v["value"] for c, v in info["fields"].items()}
    sync = leer_sync(actual.get("Sincronización"))
    campos = campos_de(t)
    h = huella(campos)
    igual = all(canonico(actual.get(c, "")) == canonico(campos[c]) for c in CAMPOS_CONTENIDO)
    previas = set(sync.get("etiquetas", [])) | set(t["etiquetas_propias"])
    etiquetas = sorted(set([x for x in info["tags"] if not es_gestionada(x, previas)] + t["etiquetas"]))
    nuevo = dict(sync, v=1, nota=nota, etiquetas=t["etiquetas_propias"])
    if suspension_en_anki(info, tarjetas_anki) == suspendida_en_nota(t):
        nuevo["suspendida"] = suspendida_en_nota(t)
    if igual:
        nuevo["huella"] = h
    valores = dict(campos if igual else {}, **{"Sincronización": campo_sync(nuevo)})
    anki("updateNoteFields", note={"id": info["noteId"], "fields": valores})
    anki("updateNoteTags", note=info["noteId"], tags=etiquetas)
    registro.anotar(t["id"], nota, nuevo.get("huella", ""))


def _mostrar(t, nueva):
    previa = (t["meta"].get("imagen frente") or "").strip()
    for nombre, antes, despues in (("título", t["frente"], nueva["frente"]),
                                   ("reverso", t["reverso"], nueva["reverso"]),
                                   ("imagen frente", previa, nueva["imagen"])):
        if antes != despues:
            print("    %s:" % nombre)
            print("\n".join(_antes_despues(antes, despues)))


def _texto_plano(valor):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", valor))).strip()


def _leer_anki(sincronizar, mazo_raiz):
    if anki("version") < 6:
        raise ErrorAnki("Se necesita AnkiConnect versión 6 o mayor.")
    if sincronizar:
        sincronizar_ankiweb(" antes de leer")
    return cargar_anki(MAZO_RAIZ if mazo_raiz else None)


def informe_vacio():
    """Lo que `traer` informa al ciclo completo: IDs ya mencionados, tarjetas con texto traído y decisiones abiertas."""
    return {"informadas": set(), "traidas": [], "decidir": []}


def traer(rutas, simular, sincronizar, mazo_raiz=None, forzar=(), aceptar_borrados=(), excluir=(), informe=None,
          sincronizar_al_final=True):
    """Pasa a las notas lo que cambió en Anki y deja ambos de acuerdo. Las tarjetas de `excluir` no se tocan."""
    global MAZO_RAIZ
    if mazo_raiz:
        MAZO_RAIZ = mazo_raiz
    resultados, errores = revisar(rutas, mostrar=False)
    if errores:
        print("No se trae nada: hay errores en la revisión (correr `revisar`).")
        return 1
    existentes, tarjetas_anki = _leer_anki(sincronizar, mazo_raiz)
    registro = Registro(existentes)
    vault = Vault()
    cont, en_vault = {}, set()
    cambios, borradas, de_acuerdo = {}, [], []  # cambios: ruta → {ID: (tarjeta, noteId, cambios, campos de Anki)}

    informe = informe_vacio() if informe is None else informe

    def contar(k):
        cont[k] = cont.get(k, 0) + 1

    def pendiente(tid, texto):
        if tid:
            informe["informadas"].add(tid)
        informe["decidir"].append(texto)

    for r in resultados:
        for t in r["tarjetas"]:
            tid = t["id"]
            en_vault.add(tid)
            if tid in excluir:
                continue
            infos = existentes.get(tid, [])
            if len(infos) > 1:
                print("✗ %s está %d veces en Anki; se omite (borrar los duplicados en Anki)." % (tid, len(infos)))
                contar("duplicadas")
                pendiente(tid, "%s está %d veces en Anki: borrar los duplicados en Anki." % (tid, len(infos)))
                continue
            if t["retirada"]:
                contar("retiradas")
                if not infos:
                    registro.quitar(tid)
                continue
            campos = campos_de(t)
            if not infos:
                if tid in aceptar_borrados:  # decisión explícita: vale aunque el registro no la conozca
                    borradas.append((r, t))
                elif tid not in registro.tarjetas:
                    contar("nuevas en el vault (las crea `enviar`)")
                elif registro.tarjetas[tid]["huella"] not in ("", huella(campos)):
                    contar("conflictos")
                    print("⚡ %s CONFLICTO: se borró en Anki y cambió en la nota. Decidir: `traer --aceptar-borrados %s`"
                          " la retira y `enviar --forzar %s` la vuelve a crear." % (tid, tid, tid))
                    pendiente(tid, "%s: borrada en Anki y cambiada en la nota. `traer --aceptar-borrados %s` (retirar) o "
                                   "`enviar --forzar %s` (crear de nuevo)." % (tid, tid, tid))
                else:
                    borradas.append((r, t))
                continue
            info = infos[0]
            actual = {c: v["value"] for c, v in info["fields"].items()}
            sync = leer_sync(actual.get("Sincronización"))
            c = {}

            agregadas, quitadas = etiquetas_a_mano(info, sync)
            fuera = {x.casefold() for x in quitadas}
            propias = [x for x in t["etiquetas_propias"] if x.casefold() not in fuera]
            propias += [x for x in agregadas if x.casefold() not in {p.casefold() for p in propias}]
            if propias != t["etiquetas_propias"]:
                c["etiquetas"] = propias
                contar("con etiquetas que cambiaron en Anki")
                print("# %s etiquetas: %s" % (tid, " ".join(
                    ["+" + x for x in propias if x not in t["etiquetas_propias"]] +
                    ["−" + x for x in t["etiquetas_propias"] if x not in propias])))
            ajenas = [x for x in info["tags"] if x.split("::")[0].lower() in FAMILIAS and x != RETIRADA
                      and x.casefold() not in {y.casefold() for y in t["etiquetas"] + sync.get("etiquetas", [])}]
            if ajenas:
                print("# %s tiene en Anki %s, de una familia que calcula el vault: no se trae y `enviar` la quita."
                      % (tid, " ".join(ajenas)))

            en_nota, en_anki = suspendida_en_nota(t), suspension_en_anki(info, tarjetas_anki)
            if RETIRADA not in info["tags"]:
                if en_anki is None:
                    contar("suspendidas a medias")
                    print("⏸ %s tiene solo algunas cartas suspendidas en Anki; la nota no cambia." % tid)
                    pendiente(tid, "%s: solo algunas cartas suspendidas en Anki (suspender o reactivar todas)." % tid)
                elif en_anki != en_nota and en_anki != bool(sync.get("suspendida")):
                    c["suspendida"] = en_anki
                    contar("suspendidas en Anki" if en_anki else "reactivadas en Anki")
                    print("%s %s %s en Anki" % ("⏸" if en_anki else "▶", tid,
                                                "suspendida" if en_anki else "reactivada"))

            clase, detalle = clasificar(t, info, campos)
            if clase == "conflicto":
                try:
                    version = a_markdown(actual, t)
                except Inconvertible as e:
                    version, motivo = None, str(e)
                if version and tid in forzar:
                    clase, detalle = "solo-anki", version
                else:
                    contar("conflictos")
                    pendiente(tid, "%s: cambió en Anki y en la nota. `traer --forzar %s` (queda la de Anki) o "
                                   "`enviar --forzar %s` (la del vault)." % (tid, tid, tid))
                    print("⚡ %s CONFLICTO: cambió en Anki (%s) y también en la nota. No se aplica; `traer --forzar %s` "
                          "deja la de Anki y `enviar --forzar %s` la del vault." % (tid, ", ".join(detalle), tid, tid))
                    if version:
                        print("  De la nota (−) a Anki (+):")
                        _mostrar(t, version)
                    else:
                        print("  La de Anki no se puede pasar a la nota: %s" % motivo)
                        for x in detalle:
                            print("    %s en la nota: %s\n    %s en Anki:    %s"
                                  % (x, _texto_plano(campos[x])[:200], x, _texto_plano(actual.get(x, ""))[:200]))
            if clase == "solo-anki":
                try:
                    imagenes = imagenes_nuevas(t, detalle, vault)
                except Inconvertible as e:
                    clase, detalle = "no-convertible", str(e)
                else:
                    c.update(contenido=detalle, imagenes=imagenes)
                    contar("editadas en Anki")
                    informe["traidas"].append(tid)
                    print("← %s (%s)" % (tid, _texto_plano(campos["Frente"])[:60]))
                    _mostrar(t, detalle)
                    for nombre in imagenes:
                        contar("imágenes pegadas")
                        print("    imagen pegada en Anki: %s/%s (verla)" % (CARPETA_IMAGENES, nombre))
                    otros = [x for x in ("Fuente", "Enlace") if canonico(actual.get(x, "")) != canonico(campos[x])]
                    if otros:
                        print("    ⚠ también cambió %s en Anki: no se trae (el vault lo calcula)" % ", ".join(otros))
            if clase == "no-convertible":
                contar("no convertibles")
                print("✗ %s editada en Anki, pero no se puede pasar a la nota: %s" % (tid, detalle))
                pendiente(tid, "%s: editada en Anki y no convertible (%s). Corregir en la nota o en Anki." % (tid, detalle))
            elif clase in ("igual", "igual-en-ambos"):
                if clase == "igual" and not c:
                    contar("sin cambios")
                de_acuerdo.append((tid, rel(r["ruta"]), huella(campos)))
            elif clase == "solo-vault":
                contar("solo cambió el vault (lo envía `enviar`)")
            if c:
                informe["informadas"].add(tid)
                cambios.setdefault(r["ruta"], {})[tid] = (t, info["noteId"], c, actual)

    # Borradas en Anki, con freno: muchas a la vez suelen ser un error (otro perfil, un mazo borrado).
    pendientes = [(r, t) for r, t in borradas if t["id"] not in aceptar_borrados]
    frenos = []
    if len(pendientes) > MAX_BORRADOS:
        frenos.append("%d tarjetas borradas a la vez (más de %d)" % (len(pendientes), MAX_BORRADOS))
    for r in resultados:
        n = sum(1 for x, _ in pendientes if x is r)
        activas = sum(1 for t in r["tarjetas"] if not t["retirada"])
        if n and n > MAX_BORRADOS_NOTA * activas and (n > 1 or activas == 1):
            frenos.append("%d de %d tarjetas de %s" % (n, activas, rel(r["ruta"])))
    if frenos:
        print("⛔ Freno de borrados (%s): no se retira ninguna. Si de verdad se borraron: `traer --aceptar-borrados %s`;"
              " si no, `enviar --forzar ID` las vuelve a crear." % (
                  "; ".join(frenos), " ".join(t["id"] for _, t in pendientes)))
        for r, t in pendientes:
            contar("borradas en Anki, retenidas")
            pendiente(t["id"], "%s: borrada en Anki, retenida por el freno. `traer --aceptar-borrados %s` (retirar) o "
                               "`enviar --forzar %s` (crear de nuevo)." % (t["id"], t["id"], t["id"]))
            print("  ? %s %s" % (t["id"], t["frente"][:70]))
        borradas = [(r, t) for r, t in borradas if t["id"] in aceptar_borrados]
    retirar = {}
    for r, t in borradas:
        retirar.setdefault(r["ruta"], []).append(t["id"])
        contar("borradas en Anki, a Retiradas")
        informe["informadas"].add(t["id"])
        print("✂ %s borrada en Anki: pasa a Retiradas (%s)" % (t["id"], t["frente"][:60]))

    for x in sorted(x for x in existentes if x and x not in en_vault) if not rutas else []:
        contar("con ID que ninguna nota tiene")
        print("? %s está en Anki pero en ninguna nota del vault" % x)
        pendiente(x, "%s está en Anki pero en ninguna nota del vault (no se toca)." % x)
    for info in existentes.get("", []):
        contar("creadas en Anki")
        valores = {c: v["value"] for c, v in info["fields"].items()}
        carta = next((tarjetas_anki[c] for c in info["cards"] if c in tarjetas_anki), {})
        print("+ creada en Anki, noteId %s (%s, mazo %s, etiquetas: %s)\n    frente: %s\n    reverso: %s" % (
            info["noteId"], info["modelName"], carta.get("deckName", "?"), " ".join(info["tags"]) or "ninguna",
            _texto_plano(valores["Frente"])[:300], _texto_plano(valores["Reverso"])[:300]))
        pendiente(None, "Creada en Anki (%s): `adjuntar %s \"apunte.md#Encabezado\"`."
                  % (_texto_plano(valores["Frente"])[:60], info["noteId"]))
    ajenas = anki("findNotes", query='"deck:%s" -"note:%s · *"' % (MAZO_RAIZ, TIPO))
    if ajenas:
        contar("notas de otro tipo en los mazos")
        print("? %d notas de otro tipo en los mazos de %s (no se traen; usar los tipos «<raíz> · …»)." % (len(ajenas),
                                                                                                     MAZO_RAIZ))
        pendiente(None, "%d notas de otro tipo en los mazos de %s (no se traen)." % (len(ajenas), MAZO_RAIZ))

    resumen = ", ".join("%s %d" % (k, v) for k, v in cont.items()) or "nada que hacer"
    if simular:
        print("\nSimulación de `traer`: %s." % resumen)
        print("No se escribió nada en el vault ni en Anki.")
        return 0

    fallos, escritas = 0, []
    for tid, nota, h in de_acuerdo:
        registro.anotar(tid, nota, h)
    for ruta in sorted(set(cambios) | set(retirar)):
        r = next(x for x in resultados if x["ruta"] == ruta)
        propios = cambios.get(ruta, {})
        lineas = r["texto"].splitlines()
        for t, _, c, _ in sorted(propios.values(), key=lambda x: -x[0]["linea"]):
            i = t["linea"] - 1
            lineas[i:t["fin"]] = reescribir_tarjeta(lineas[i:t["fin"]], t, c)
        nuevo = _unir_lineas(lineas)
        for tid in retirar.get(ruta, []):
            nuevo = retirar_en_texto(nuevo, tid)
        nuevo = actualizar_propiedades(nuevo)
        imagenes = {n: d for _, _, c, _ in propios.values() for n, d in c.get("imagenes", {}).items()}
        revisada, problema = escribir_nota(ruta, r["texto"], nuevo,
                                           {tid: x[3] for tid, x in propios.items() if "contenido" in x[2]}, imagenes)
        if problema:
            print("✗ %s no se modificó: %s" % (rel(ruta), problema))
            pendiente(None, "%s no se modificó: %s" % (rel(ruta), problema))
            informe["traidas"] = [x for x in informe["traidas"] if x not in propios]
            fallos += 1
            continue
        escritas.append(rel(ruta))
        for tid in retirar.get(ruta, []):
            registro.quitar(tid)
        por_id = {t["id"]: t for t in revisada["tarjetas"]}
        for tid, (_, note_id, c, leido) in propios.items():
            info = anki("notesInfo", notes=[note_id])[0]
            ahora = {x: v["value"] for x, v in info.get("fields", {}).items()}
            if any(ahora.get(x) != leido.get(x) for x in CAMPOS_CONTENIDO):
                print("⚠ %s cambió en Anki mientras se escribía la nota: volver a correr `traer`." % tid)
                pendiente(tid, "%s cambió en Anki mientras se escribía la nota: volver a correr `enviar`." % tid)
                fallos += 1
                continue
            acordar(info, por_id[tid], rel(ruta), registro, tarjetas_anki)
    registro.guardar()
    print("\n`traer`: %s." % resumen)
    print("Notas modificadas: %s" % ("".join("\n  " + x for x in escritas) or "ninguna"))
    if sincronizar and sincronizar_al_final:
        sincronizar_ankiweb(" después de escribir")
    return 1 if fallos else 0


def _lugar_de_seccion(lineas, h2, orden):
    """Línea del H2 `h2` en la nota de flashcards; si falta, lo crea en el orden de las secciones del apunte."""
    nombres = [(j, normalizar_encabezado(re.sub(r"^## +", "", l))) for j, l in enumerate(lineas)
               if l.startswith("## ")]
    buscado = normalizar_encabezado(h2)
    for j, x in nombres:
        if x == buscado:
            return lineas, j
    posicion = orden.index(buscado)
    donde = next((j for j, x in nombres if x == "retiradas" or (x in orden and orden.index(x) > posicion)),
                 len(lineas))
    antes = lineas[:donde]
    while antes and not antes[-1].strip():
        antes.pop()
    return antes + ["", "## " + h2] + ([""] if donde < len(lineas) else []) + lineas[donde:], len(antes) + 1


def adjuntar(note_id, destino, simular, sincronizar, mazo_raiz=None):
    """Pasa una tarjeta creada en Anki a la nota de flashcards del apunte donde está lo que pregunta."""
    global MAZO_RAIZ
    if mazo_raiz:
        MAZO_RAIZ = mazo_raiz
    resultados, errores = revisar([], mostrar=False)
    if errores:
        print("No se adjunta: hay errores en la revisión (correr `revisar`).")
        return 1
    existentes, tarjetas_anki = _leer_anki(sincronizar, mazo_raiz)
    registro = Registro(existentes)
    info = (anki("notesInfo", notes=[note_id]) or [{}])[0]
    if info.get("modelName") not in MODELOS.values() or info["fields"]["ID"]["value"].strip():
        print("✗ %s no es una tarjeta creada en Anki (tipo «<raíz> · …» y sin ID)." % note_id)
        return 1
    vault = Vault()
    ruta_apunte, _, buscado = destino.partition("#")
    apunte = vault.resolver(ruta_apunte)
    if not apunte or not buscado:
        print("✗ El destino debe ser «apunte.md#Encabezado» y el apunte debe existir: %s" % destino)
        return 1
    encabezados_apunte = vault.nota(apunte)["encabezados"]
    hallado = [x for x in encabezados_apunte if normalizar_encabezado(x[1]) == normalizar_encabezado(buscado)]
    if not hallado:
        print("✗ El apunte no tiene el encabezado «%s»." % buscado)
        return 1
    nivel, encabezado, h2 = hallado[0]
    h2 = h2 or encabezado
    notas = [r for r in resultados if r.get("apunte") == apunte]
    if not notas:
        print("✗ %s no tiene nota de flashcards: crearla en %s/ con la plantilla y volver a adjuntar."
              % (rel(apunte), CARPETA))
        return 1
    r = notas[0]
    actual = {c: v["value"] for c, v in info["fields"].items()}
    formato = next(f for f, m in MODELOS.items() if m == info["modelName"])
    vacia = {"formato": formato, "frente": "", "reverso": "", "meta": {}, "id": "", "fuente_texto": "", "enlace": ""}
    try:
        nueva = a_markdown(actual, vacia)
        imagenes = imagenes_nuevas(vacia, nueva, vault)
    except Inconvertible as e:
        print("✗ No se puede pasar a la nota: %s" % e)
        return 1
    prefijo, numero = r["siguiente"].rsplit("-", 1)
    numero = int(numero)
    while "%s-%03d" % (prefijo, numero) in existentes or "%s-%03d" % (prefijo, numero) in registro.tarjetas:
        numero += 1
    tid = "%s-%03d" % (prefijo, numero)
    # Texto del enlace de la fuente: el mismo que usan las demás tarjetas de la nota («Autor Año · sección»).
    nombre = next((m.group(2).rsplit(" · ", 1)[0] for m in (ENLACE.search(t["meta"].get("fuente", ""))
                   for t in r["tarjetas"]) if m and m.group(2) and " · " in m.group(2)),
                  (lista(vault.nota(apunte)["props"].get("aliases")) or [os.path.basename(apunte)[:-3]])[0])
    seccion = re.match(r"^(\d+(?:\.\d+)*)", encabezado)
    limpio = lambda x: re.sub(r"\s+", " ", re.sub(r"[#|^\[\]]", " ", x)).strip()
    fuente = "[[%s#%s|%s · %s]]" % (rel(apunte)[:-3], limpio(encabezado), nombre,
                                    seccion.group(1) if seccion else limpio(encabezado))
    etiquetas = ["origen::anki"] + [x for x in etiquetas_a_mano(info, {})[0]]
    suspendida = suspension_en_anki(info, tarjetas_anki) is True
    bloque = ["> [!flashcard]- " + nueva["frente"]]
    if nueva["reverso"]:
        bloque += _citar(nueva["reverso"].split("\n"))
    bloque.append(">")
    metas = ["> - **Fuente:** " + fuente, "> - **Formato:** " + formato]
    for clave, valor in (("imagen frente", nueva["imagen"]), ("etiquetas", " ".join(etiquetas)),
                         ("suspendida", "sí" if suspendida else "")):
        metas = _poner_meta(metas, clave, valor)
    bloque += metas + ["", "^" + tid]
    lineas, h = _lugar_de_seccion(r["texto"].splitlines(), h2,
                                  [normalizar_encabezado(x) for n, x, _ in encabezados_apunte if n == 2 or x == h2])
    texto = actualizar_propiedades(_unir_lineas(_agregar_en_seccion(lineas, h, bloque)))
    print("Tarjeta para %s, sección «%s»:\n\n%s\n" % (rel(r["ruta"]), h2, "\n".join(bloque)))
    for x in imagenes:
        print("imagen pegada en Anki: %s/%s (verla)" % (CARPETA_IMAGENES, x))
    if simular:
        print("Simulación: no se escribió nada en el vault ni en Anki.")
        return 0
    revisada, problema = escribir_nota(r["ruta"], r["texto"], texto, {tid: actual}, imagenes)
    if problema:
        print("✗ %s no se modificó: %s" % (rel(r["ruta"]), problema))
        return 1
    t = next(t for t in revisada["tarjetas"] if t["id"] == tid)
    acordar(info, t, rel(r["ruta"]), registro, tarjetas_anki)  # incluye el ID, que va en los campos
    anki("createDeck", deck=t["mazo"])
    anki("changeDeck", cards=info["cards"], deck=t["mazo"])
    registro.guardar()
    print("✓ %s escrita en la nota y en Anki (mazo %s)." % (tid, t["mazo"]))
    if sincronizar:
        sincronizar_ankiweb(" después de escribir")
    return 0


def banderas(quitar):
    cartas = anki("findCards", query='"note:%s · *" flag:1' % TIPO)
    if not cartas:
        print("No hay tarjetas con bandera roja.")
        return 0
    info = anki("cardsInfo", cards=cartas, fields=["cardId", "fields", "deckName", "ord"])
    ids = {}
    for ruta in notas_pedidas([]):
        for t in leer_tarjetas(leer(ruta)):
            if t["id"]:
                ids[t["id"]] = "%s, línea %d" % (rel(ruta), t["linea"])
    quitadas = 0
    for c in sorted(info, key=lambda c: c["fields"]["ID"]["value"]):
        tid = c["fields"]["ID"]["value"].strip()
        texto = lambda campo: html.unescape(re.sub(r"<[^>]+>", "", c["fields"][campo]["value"]))
        donde = ids.get(tid) or "no está en ninguna nota de %s/ (se envió desde %s)" % (
            CARPETA, leer_sync(c["fields"]["Sincronización"]["value"]).get("nota", "?"))
        print("⚑ %s — %s\n   %s · %s · tarjeta %d\n   %s" % (tid, texto("Frente")[:100], texto("Fuente"),
                                                           c["deckName"], c["ord"] + 1, donde))
        if tid in quitar:
            anki("setSpecificValueOfCard", card=c["cardId"], keys=["flags"], newValues=[0])
            print("   bandera quitada")
            quitadas += 1
    print("\n%d tarjetas con bandera roja%s." % (len(info), ", %d quitadas" % quitadas if quitar else ""))
    return 0


def ciclo(rutas, simular, forzar, sincronizar, mazo_raiz=None):
    """El `enviar` completo: AnkiWeb → traer → revisar y enviar → AnkiWeb, y al final lo que queda por decidir."""
    if revisar(rutas, mostrar=False)[1]:
        revisar(rutas)
        print("\nNo se trae ni se envía nada: hay errores en la revisión.")
        return 1
    informe = informe_vacio()
    print("── 1. Traer de Anki ──")
    fallo = traer(rutas, simular, sincronizar, mazo_raiz, excluir=forzar, informe=informe, sincronizar_al_final=False)
    try:
        print("\n── 2. Revisar y enviar ──")
        if simular:
            print("(El envío simulado no da por aplicado lo de `traer`: esas tarjetas no se repiten aquí.)")
        error = enviar(rutas, simular, forzar, False, mazo_raiz, informe)
    finally:  # lo que `traer` dejó en Anki sube aunque el envío falle
        if sincronizar and not simular:
            sincronizar_ankiweb(" al terminar")
    print("\n── 3. Banderas rojas ──")
    banderas(set())
    print("\n── Para revisar ──")
    if informe["traidas"]:
        print("Texto %s de Anki (revisar su ortografía): %s" % ("que se traería" if simular else "traído",
                                                               " ".join(informe["traidas"])))
    for x in informe["decidir"]:
        print("• " + x)
    if not informe["traidas"] and not informe["decidir"]:
        print("Nada pendiente de `traer`.")
    return 1 if fallo or error else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    s = sub.add_parser("revisar")
    s.add_argument("notas", nargs="*")
    s.add_argument("--json", action="store_true", help="resultado en JSON, para verificar.sh")
    s = sub.add_parser("enviar")
    s.add_argument("notas", nargs="*")
    s.add_argument("--simular", action="store_true", help="muestra lo que haría, sin escribir en Anki")
    s.add_argument("--forzar", nargs="+", default=[], metavar="ID", help="sobrescribe estas tarjetas editadas en Anki")
    s.add_argument("--sin-traer", action="store_true", help="solo envía, sin traer antes lo que cambió en Anki")
    s.add_argument("--sin-sincronizar", action="store_true", help="no sincroniza con AnkiWeb")
    s.add_argument("--mazo-raiz", help="mazo raíz distinto del de config.json (para pruebas: <raíz>::_Prueba; no sincroniza)")
    s = sub.add_parser("traer")
    s.add_argument("notas", nargs="*")
    s.add_argument("--simular", action="store_true", help="muestra lo que traería, sin escribir en el vault")
    s.add_argument("--forzar", nargs="+", default=[], metavar="ID", help="en un conflicto, toma la versión de Anki")
    s.add_argument("--aceptar-borrados", nargs="+", default=[], metavar="ID",
                   help="retira en el vault estas tarjetas borradas en Anki aunque salte el freno")
    s.add_argument("--sin-sincronizar", action="store_true", help="no sincroniza con AnkiWeb")
    s.add_argument("--mazo-raiz", help="mazo raíz distinto del de config.json (para pruebas: <raíz>::_Prueba; no sincroniza)")
    s = sub.add_parser("adjuntar")
    s.add_argument("note_id", type=int, help="noteId de una tarjeta creada en Anki (lo da `traer`)")
    s.add_argument("destino", help="apunte.md#Encabezado donde está lo que pregunta la tarjeta")
    s.add_argument("--simular", action="store_true", help="muestra la tarjeta que escribiría, sin escribir nada")
    s.add_argument("--sin-sincronizar", action="store_true", help="no sincroniza con AnkiWeb")
    s.add_argument("--mazo-raiz", help="mazo raíz distinto del de config.json (para pruebas: <raíz>::_Prueba; no sincroniza)")
    s = sub.add_parser("banderas")
    s.add_argument("--quitar", nargs="+", default=[], metavar="ID", help="quita la bandera de estas tarjetas")
    a = ap.parse_args()
    try:
        if a.orden == "revisar":
            return revisar_json(a.notas) if a.json else (1 if revisar(a.notas)[1] else 0)
        if a.orden == "enviar":
            accion = enviar if a.sin_traer else ciclo
            return accion(a.notas, a.simular, set(a.forzar), not a.sin_sincronizar and not a.mazo_raiz, a.mazo_raiz)
        if a.orden == "traer":
            return traer(a.notas, a.simular, not a.sin_sincronizar and not a.mazo_raiz, a.mazo_raiz,
                         set(a.forzar), set(a.aceptar_borrados))
        if a.orden == "adjuntar":
            return adjuntar(a.note_id, a.destino, a.simular, not a.sin_sincronizar and not a.mazo_raiz, a.mazo_raiz)
        return banderas(set(a.quitar))
    except ErrorAnki as e:
        print("✗ " + str(e))
        return 2


if __name__ == "__main__":
    sys.exit(main())
