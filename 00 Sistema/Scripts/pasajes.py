#!/usr/bin/env python3
"""Buscador de pasajes: consulta las fuentes de una clase o de un tema con NotebookLM y ubica cada
pasaje citado en el texto local del archivo, con su página. Reemplaza la lectura completa de las
fuentes de consulta (CLAUDE.md, «Fidelidad a las fuentes»).

Uso (los comandos con red van fuera del sandbox; no correr dos a la vez):
  python3 -I pasajes.py crear "<carpeta>" [--fuente RUTA ...] [--limpiar]
  python3 -I pasajes.py preguntar "<carpeta>" "pregunta" [--fuente PATRÓN ...] [--salida DIR]
  python3 -I pasajes.py preguntar "<carpeta>" --lote preguntas.txt [--fuente PATRÓN ...] [--salida DIR]
  python3 -I pasajes.py ver RESPUESTA.json [--pasaje N ...] [--pagina]          (sin red)
  python3 -I pasajes.py buscar "<carpeta>" "regex" [--fuente PATRÓN ...]        (sin red)
  python3 -I pasajes.py uso | listar | borrar "<carpeta>" --si

- Carpeta: la de una clase (fuentes: los PDF de «Material complementario/») o la de un tema (los PDF
  que estén directamente en ella). El notebook se llama «Vault · <carpeta madre> · <carpeta>» y se
  reconoce por ese título; cada fuente, por el nombre del archivo. No se guarda estado local.
- `crear` sube lo que falta, espera a que cada fuente quede lista, resube las que fallaron y avisa
  de las fuentes del notebook que ya no tienen archivo (un PDF renombrado); `--limpiar` las borra.
  `--fuente` agrega otro archivo (por ejemplo, la transcripción o las láminas).
- `preguntar` hace cada pregunta en una conversación nueva (borra la anterior del notebook), con
  un preámbulo fijo que pide cita, origen de cada cifra y decir lo que no aparece. Guarda NN.json
  (respuesta completa y análisis) y NN.md en /tmp/pasajes/<carpeta>/ (o --salida). Con una pregunta,
  imprime el NN.md; con --lote (preguntas separadas por una línea en blanco; «#» comenta), una
  línea por pregunta y el cupo al final. `--fuente PATRÓN` limita la pregunta a esas fuentes.
- El NN.md trae la respuesta (orientación, no fuente), la tabla de pasajes con su página en el
  PDF, las cifras de la respuesta que no están en los pasajes que cita, los tramos con cifras sin
  cita y los pasajes que no se ubicaron.
- `ver --pasaje N` muestra el pasaje completo; con `--pagina`, también el texto local de su página.
- `buscar` busca en el texto local de las fuentes (página o línea con su marca [mm:ss]): para
  confirmar lo que NotebookLM dice que no aparece y para leer el contexto de una cifra.
Solo biblioteca estándar, `pdftotext` (poppler) y el CLI `notebooklm` (notebooklm-py).
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from datetime import datetime
from pathlib import Path

VAULT = Path(__file__).resolve().parents[2]
PREFIJO = "Vault · "
TMP = Path("/tmp/pasajes")
TRANSCRIPCIONES = VAULT / "Adjuntos" / "Transcripciones de clases"
EXT_FUENTE = {".pdf", ".md", ".txt"}
MARCA = re.compile(r"\[\d{1,2}:\d{2}(?::\d{2})?\]")
CITA = re.compile(r"\[(\d+(?:\s*[,–-]\s*\d+)*)\]")
K = 20  # largo de la teja de caracteres
MARGEN_PAR = 0.15
COBERTURA_MIN = 0.5
PREAMBULO = (
    "Responde en español y solo con lo que dicen las fuentes de este notebook. Cada cifra (n, %, "
    "OR/RR/IC, p, dosis, umbrales) va con su cita y dice de qué fuente y de qué ensayo, grupo o tabla "
    "proviene. Las recomendaciones de una guía van con su texto y con su clase (COR) y nivel de "
    "evidencia (LOE) tal como aparecen en la tabla de la guía. Si algo no aparece en las fuentes, "
    "dilo explícitamente.\n\nPregunta: "
)


class ErrorCLI(Exception):
    pass


# ---------------------------------------------------------------- CLI de NotebookLM

def cli(*args: str, timeout: int = 900) -> dict:
    if not shutil.which("notebooklm"):
        raise ErrorCLI("No está el CLI `notebooklm` (uv tool install notebooklm-py).")
    try:
        r = subprocess.run(["notebooklm", *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ErrorCLI(f"`notebooklm {args[0]}` no respondió en {timeout} s.")
    try:
        datos = json.loads(r.stdout)
    except json.JSONDecodeError:
        datos = None
    if r.returncode != 0 or datos is None or (isinstance(datos, dict) and datos.get("error")):
        texto = ((r.stderr or "") + "\n" + (r.stdout or "")).strip()
        pista = ""
        if re.search(r"auth|login|cookie|expired|sign.?in|\b401\b|\b403\b", texto, re.I):
            pista = ("\nSesión de NotebookLM vencida o ausente: el usuario corre "
                     "`notebooklm login --browser chrome`; después, `notebooklm auth check --test`.")
        raise ErrorCLI(f"`notebooklm {' '.join(args[:2])}` falló (código {r.returncode}): {texto[-500:]}{pista}")
    return datos


def notebooks() -> list[dict]:
    d = cli("list", "--json", timeout=120)
    return d.get("notebooks", []) if isinstance(d, dict) else d


def buscar_notebook(titulo: str) -> str | None:
    hallados = [nb for nb in notebooks() if nfc(nb.get("title") or "") == nfc(titulo)]
    if len(hallados) > 1:
        ids = ", ".join(nb["id"][:8] for nb in hallados)
        sys.exit(f"Hay {len(hallados)} notebooks «{titulo}» ({ids}): deja uno (`notebooklm delete -n ID -y`).")
    return hallados[0]["id"] if hallados else None


def fuentes_notebook(nb_id: str) -> list[dict]:
    d = cli("source", "list", "-n", nb_id, "--json", timeout=120)
    return d.get("sources", []) if isinstance(d, dict) else d


# ---------------------------------------------------------------- rutas y fuentes locales

def nfc(texto: str) -> str:
    return unicodedata.normalize("NFC", texto)


def rel(p: Path) -> str:
    a, b = nfc(str(p)), nfc(str(VAULT))
    return a[len(b) + 1:] if a.startswith(b + "/") else a


def resolver(arg: str, carpeta: bool) -> Path:
    p = Path(arg).expanduser()
    p = (p if p.is_absolute() else VAULT / p).resolve()
    if not (p.is_dir() if carpeta else p.is_file()):
        sys.exit(f"No existe {'la carpeta' if carpeta else 'el archivo'}: {arg}")
    if not nfc(str(p)).startswith(nfc(str(VAULT)) + "/"):
        sys.exit(f"No está dentro del vault: {p}")
    return p


def titulo_notebook(carpeta: Path) -> str:
    return PREFIJO + " · ".join(Path(rel(carpeta)).parts[-2:])


def slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[-80:]


def fuentes_por_defecto(carpeta: Path) -> list[Path]:
    mc = carpeta / "Material complementario"
    base = mc if mc.is_dir() else carpeta
    return sorted(p for p in base.iterdir() if p.is_file() and p.suffix.lower() == ".pdf")


def indice_local(carpeta: Path) -> dict[str, Path]:
    """Nombre de archivo (y nombre sin extensión) → ruta, en la carpeta y en la transcripción de la
    clase («<carpeta> Transcripción.md» en Adjuntos/Transcripciones de clases)."""
    candidatos = sorted(p for p in carpeta.rglob("*") if p.is_file() and p.suffix.lower() in EXT_FUENTE)
    if TRANSCRIPCIONES.is_dir():
        candidatos += sorted(p for p in TRANSCRIPCIONES.glob("*.md") if nfc(p.name).startswith(nfc(carpeta.name) + " "))
    idx: dict[str, Path] = {}
    for p in candidatos:
        idx.setdefault(nfc(p.name), p)
        idx.setdefault(nfc(p.stem), p)
    return idx


def corto(nombre: str) -> str:
    """«2026_Stroke_Prabhakaran_2026 Guideline….pdf» → «2026_Stroke_Prabhakaran»."""
    partes = Path(nombre).stem.split("_")
    return "_".join(partes[:3]) if len(partes) >= 3 else Path(nombre).stem[:40]


# ---------------------------------------------------------------- texto local y ubicación

def texto_pdf(ruta: Path) -> str:
    st = ruta.stat()
    clave = hashlib.sha1(f"{nfc(str(ruta))}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:16]
    cache = TMP / "texto" / f"{clave}.txt"
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    salida = subprocess.run(["pdftotext", str(ruta), "-"], capture_output=True, text=True).stdout
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(salida, encoding="utf-8")
    return salida


def compacto(texto: str) -> str:
    """Minúsculas, solo letras y cifras: sin espacios, signos ni marcas [mm:ss]."""
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", MARCA.sub(" ", texto)).lower())


def tejas(texto: str, k: int) -> set[str]:
    return {texto[i:i + k] for i in range(max(0, len(texto) - k + 1))}


def numeros(texto: str) -> str:
    """NFKC, punto medio decimal («10·8») y cero inicial omitido («P = .31») → 10.8 y 0.31."""
    t = re.sub(r"(?<=\d)[·∙](?=\d)", ".", unicodedata.normalize("NFKC", texto))
    return re.sub(r"(?<![\w.,])\.(?=\d)", "0.", t)


def palabras(texto: str) -> str:
    """Texto normalizado por palabras, para comprobar las cifras."""
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", numeros(texto).replace("­", "")).lower()
    return " ".join(re.findall(r"[0-9]+(?:[.,][0-9]+)?|[^\W\d_]+", t)).replace(",", ".")


def cifras(texto: str) -> list[str]:
    vistas = []
    for c in re.findall(r"\d+(?:[.,]\d+)?", numeros(texto)):
        c = c.replace(",", ".")
        if c not in vistas:
            vistas.append(c)
    return vistas


def esta(cifra: str, texto_palabras: str) -> bool:
    """La cifra está en el texto. «1.556» y «795.000» (miles en español) valen también como 1556,
    1,556 o 795 000 en la fuente."""
    variantes = {cifra}
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", cifra):
        variantes |= {cifra.replace(".", ""), cifra.replace(".", " ")}
    return any(re.search(rf"(?<![\d.]){re.escape(v)}(?![\d])", texto_palabras) for v in variantes)


_unidades: dict[str, tuple[bool, list[tuple[str, str, str]]]] = {}
_tejas: dict[tuple[str, int], list[set[str]]] = {}


def unidades(ruta: Path) -> tuple[bool, list[tuple[str, str, str]]]:
    """(es_pdf, [(etiqueta, texto, compacto)]): las páginas de un PDF, en orden, o ventanas de
    12 líneas de un .md (etiqueta: línea inicial y última marca [mm:ss])."""
    clave = str(ruta)
    if clave not in _unidades:
        if ruta.suffix.lower() == ".pdf":
            paginas = texto_pdf(ruta).split("\f")
            if paginas and not paginas[-1].strip():
                paginas.pop()
            _unidades[clave] = (True, [(f"p. {i}", pag, compacto(pag)) for i, pag in enumerate(paginas, start=1)])
        else:
            lineas = ruta.read_text(encoding="utf-8", errors="ignore").splitlines()
            res, marca = [], ""
            for i, linea in enumerate(lineas, start=1):
                m = re.match(r"\[(\d{1,2}:\d{2}(?::\d{2})?)\]", linea)
                if m:
                    marca = m.group(1)
                ventana = MARCA.sub(" ", "\n".join(lineas[i - 1:i + 11]))
                res.append((f"l. {i}" + (f" [{marca}]" if marca else ""), ventana, compacto(ventana)))
            _unidades[clave] = (False, res)
    return _unidades[clave]


def tejas_de(ruta: Path, k: int, lista: list[tuple[str, str, str]]) -> list[set[str]]:
    clave = (str(ruta), k)
    if clave not in _tejas:
        _tejas[clave] = [tejas(u[2], k) for u in lista]
    return _tejas[clave]


def ubicar(pasaje: str, ruta: Path) -> dict:
    """Página (o línea) del texto local donde está el pasaje, su cobertura y qué cifras del pasaje
    están ahí. Tejas de caracteres sobre el texto sin espacios ni signos: resisten las celdas de
    tabla pegadas, las palabras cortadas al final de línea y las ligaduras. Si el pasaje cruza un
    salto de página y el par cubre 15 puntos más que la mejor página sola, devuelve el par."""
    limpio = MARCA.sub(" ", pasaje)
    c = compacto(limpio)
    k = K if len(c) >= 3 * K else max(5, len(c) // 3)
    objetivo = tejas(c, k)
    vacio = {"lugar": "—", "pagina": None, "cobertura": 0.0, "cifras_ok": [], "cifras_no": cifras(limpio), "_texto": ""}
    if not objetivo:
        return vacio
    es_pdf, lista = unidades(ruta)
    comunes = [objetivo & t for t in tejas_de(ruta, k, lista)]
    mejor_i, cob = None, 0.0
    for i, s in enumerate(comunes):
        # con empate gana la última: en un .md, la ventana que empieza donde empieza el pasaje
        if s and len(s) / len(objetivo) >= cob:
            mejor_i, cob = i, len(s) / len(objetivo)
    if mejor_i is None:
        return vacio
    lugar, texto_lugar, pagina = lista[mejor_i][0], lista[mejor_i][1], (mejor_i + 1 if es_pdf else None)
    if es_pdf:
        mejor_par = None
        for i in range(len(lista) - 1):
            if not (comunes[i] and comunes[i + 1]):
                continue
            frontera = tejas(lista[i][2][-(k - 1):] + lista[i + 1][2][:k - 1], k)
            cob_par = len(comunes[i] | comunes[i + 1] | (objetivo & frontera)) / len(objetivo)
            if mejor_par is None or cob_par > mejor_par[1]:
                mejor_par = (i, cob_par)
        if mejor_par and mejor_par[1] >= cob + MARGEN_PAR:
            i = mejor_par[0]
            lugar, pagina = f"p. {i + 1}–{i + 2}", i + 1
            texto_lugar = lista[i][1] + "\n" + lista[i + 1][1]
            cob = mejor_par[1]
    texto_lugar = palabras(texto_lugar)
    ok, no = [], []
    for cifra in cifras(limpio):
        (ok if esta(cifra, texto_lugar) else no).append(cifra)
    return {"lugar": lugar, "pagina": pagina, "cobertura": round(cob, 2), "cifras_ok": ok, "cifras_no": no,
            "_texto": texto_lugar}


# ---------------------------------------------------------------- análisis de una respuesta

def expandir(grupo: str) -> list[str]:
    nums = []
    for parte in re.split(r"\s*,\s*", grupo.strip()):
        m = re.fullmatch(r"(\d+)\s*[–-]\s*(\d+)", parte)
        nums += [str(n) for n in range(int(m.group(1)), int(m.group(2)) + 1)] if m else [parte]
    return nums


REFERENCIA = re.compile(r"\b(?:Secci[oó]n|Section|Rec\.?|Recomendaci[oó]n|Tabla|Table|Figura|Figure|Fig\.|"
                        r"L[aá]mina|Ref\.?|Referencia|Cap[ií]tulo|L[ií]neas?)\s*\d+(?:\.\d+)*|\(\d{1,2}\)", re.I)
COR = re.compile(r"(?:\bCOR|\b[Cc]lase(?: de [Rr]ecomendaci[oó]n)?)\s*:?\s*(2a|2b|1|3|III)\b"
                 r"(?:\s*:\s*(No Benefit|Harm|[Ss]in [Bb]eneficio|[Dd]año))?")
LOE = re.compile(r"(?:\bLOE|\b[Nn]ivel(?: de [Ee]videncia)?)\s*:?\s*(B-NR|B-R|C-LD|C-EO|A)\b")


def cifras_afirmacion(tramo: str) -> list[str]:
    """Cifras de un tramo de la respuesta, sin la viñeta o numeración inicial, los años ni los
    números de sección, tabla, figura o lámina."""
    t = REFERENCIA.sub(" ", MARCA.sub(" ", re.sub(r"^\s*(?:[*\-•]|\d+[.)])\s+", "", tramo)))
    return [c for c in cifras(t) if not re.fullmatch(r"(?:19|20)\d\d", c)]


def claves_guia(tramo: str) -> list[tuple[str, str]]:
    """Clases (COR) y niveles (LOE) que se pueden comprobar en el texto del pasaje: los distintivos
    (2a, 2b, No Benefit, Harm, B-R, B-NR, C-LD, C-EO); «1» y «A» aparecen en cualquier texto."""
    claves = []
    for m in COR.finditer(tramo):
        if m.group(1) in ("2a", "2b"):
            claves.append((f"COR {m.group(1)}", palabras(m.group(1))))
        if m.group(2):
            claves.append((f"COR 3: {m.group(2)}", "harm" if m.group(2).lower() in ("harm", "daño") else "no benefit"))
    claves += [(f"LOE {m.group(1)}", palabras(m.group(1))) for m in LOE.finditer(tramo) if m.group(1) != "A"]
    return claves


def esta_clave(normal: str, texto_palabras: str) -> bool:
    return re.search(rf"(?<![\w.]){re.escape(normal)}(?![\w])", texto_palabras) is not None


def recorte(tramo: str, largo: int = 170) -> str:
    t = re.sub(r"\s+", " ", tramo.replace("**", "")).strip(" .;:,")
    return t if len(t) <= largo else "…" + t[-largo:]


def afirmaciones(respuesta: str) -> tuple[list[tuple[str, list[str]]], list[str]]:
    """Cada tramo de la respuesta con las citas que lo cierran, y los tramos con cifras sin cita."""
    con_cita: list[tuple[str, list[str]]] = []
    sin_cita: list[str] = []
    for linea in respuesta.splitlines():
        if linea.lstrip().startswith("#"):
            continue
        pos = 0
        for m in CITA.finditer(linea):
            tramo, nums = linea[pos:m.start()], expandir(m.group(1))
            if not re.search(r"\w", tramo) and con_cita:  # «… [1][2]» o «… [1], [2]»
                con_cita[-1][1].extend(nums)
            else:
                con_cita.append((tramo, nums))
            pos = m.end()
        resto = linea[pos:]
        if cifras_afirmacion(resto) and not resto.strip().endswith("?"):  # «¿Quiere que profundice…?»
            sin_cita.append(resto)
    return con_cita, sin_cita


def analizar(datos: dict) -> dict:
    resp = datos["respuesta"]
    pasajes, soporte_por_n = [], {}
    for ref in resp.get("references") or []:
        sid, texto = ref.get("source_id"), ref.get("cited_text") or ""
        info = datos["fuentes"].get(sid) or {}
        ruta = info.get("ruta")
        fila = {"n": str(ref.get("citation_number")), "fuente": info.get("titulo") or f"? {str(sid)[:8]}",
                "ruta": ruta, "inicio": re.sub(r"\s+", " ", texto)[:90]}
        if ruta and texto and (VAULT / ruta).is_file():
            u = ubicar(texto, VAULT / ruta)
        else:
            u = {"lugar": "sin archivo local" if not ruta else "sin texto", "pagina": None, "cobertura": 0.0,
                 "cifras_ok": [], "cifras_no": [], "_texto": ""}
        soporte_por_n.setdefault(fila["n"], []).append(palabras(texto) + " " + u.pop("_texto"))
        fila.update(u)
        pasajes.append(fila)
    con_cita, sin_cita = afirmaciones(resp.get("answer") or "")
    sin_respaldo = []
    for tramo, nums in con_cita:
        soporte = " ".join(s for n in nums for s in soporte_por_n.get(n, []))
        faltan = [c for c in cifras_afirmacion(tramo) if not esta(c, soporte)]
        faltan += [visible for visible, normal in claves_guia(tramo) if not esta_clave(normal, soporte)]
        if faltan:
            sin_respaldo.append({"tramo": recorte(tramo), "cifras": faltan, "citas": nums})
    return {"pasajes": pasajes, "sin_respaldo": sin_respaldo, "sin_cita": [recorte(t) for t in sin_cita],
            "no_ubicados": [p["n"] for p in pasajes if p["cobertura"] < COBERTURA_MIN]}


def informe(datos: dict, nn: str = "") -> str:
    resp, an = datos["respuesta"], datos["analisis"]
    ubicados = sum(1 for p in an["pasajes"] if p["cobertura"] >= COBERTURA_MIN)
    out = [f"## {nn + ' · ' if nn else ''}{datos['pregunta']}", "",
           f"{datos['notebook']} · {datos['segundos']} s · {len(an['pasajes'])} pasajes, {ubicados} ubicados en el "
           f"texto local · {len(an['sin_respaldo'])} tramos con cifras sin respaldo · {len(an['sin_cita'])} sin cita", "",
           "### Respuesta de NotebookLM (orientación: las cifras se escriben desde el pasaje en el texto local)", "",
           (resp.get("answer") or "(sin respuesta)").strip(), "",
           "### Pasajes citados, ubicados en el texto local", ""]
    if an["pasajes"]:
        out += ["| [N] | Fuente | Lugar | Cobertura | Cifras del pasaje en ese lugar | Inicio del pasaje |",
                "|---|---|---|---|---|---|"]
        for p in an["pasajes"]:
            total = len(p["cifras_ok"]) + len(p["cifras_no"])
            inicio = p["inicio"][:80].replace("|", "/")
            out.append(f"| {p['n']} | {corto(p['fuente'])} | {p['lugar']} | {p['cobertura']:.0%} | "
                       f"{len(p['cifras_ok'])}/{total} | {inicio} |")
    else:
        out.append("(La respuesta no cita pasajes.)")
    if an["sin_respaldo"]:
        out += ["", "### Cifras de la respuesta que no están en los pasajes que cita (revisar antes de usar)", ""]
        out += [f"- «{s['tramo']}» → {', '.join(s['cifras'])} (citas {', '.join(s['citas'])})" for s in an["sin_respaldo"]]
    if an["sin_cita"]:
        out += ["", "### Tramos con cifras y sin cita (no usar sin hallarlos en el texto local)", ""]
        out += [f"- «{t}»" for t in an["sin_cita"]]
    if an["no_ubicados"]:
        out += ["", f"### Pasajes que no se ubicaron (cobertura < {COBERTURA_MIN:.0%}): "
                    f"{', '.join(an['no_ubicados'])} → `ver --pasaje N` o `buscar`"]
    rutas = sorted({p["ruta"] for p in an["pasajes"] if p["ruta"]})
    if rutas:
        out += ["", "### Fuentes (enlace PDF++: `[[ruta#page=N|…]]`)", ""] + [f"- {corto(r.split('/')[-1])}: {r}" for r in rutas]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- comandos

def cmd_crear(a) -> None:
    carpeta = resolver(a.carpeta, carpeta=True)
    locales = list(dict.fromkeys(fuentes_por_defecto(carpeta) + [resolver(f, carpeta=False) for f in a.fuente]))
    for p in [p for p in locales if p.stat().st_size == 0]:
        print(f"AVISO: {rel(p)} pesa 0 bytes; no se sube.")
    locales = [p for p in locales if p.stat().st_size > 0]
    for p in locales:
        if p.suffix.lower() == ".pdf" and len(texto_pdf(p).strip()) < 200:
            print(f"AVISO: {p.name} casi no tiene texto (¿escaneado?): sus pasajes no se podrán ubicar; "
                  f"antes, `ocr_buscable.py`.")
    if not locales:
        sys.exit("No hay fuentes que subir.")
    if len(locales) > 50:
        print(f"AVISO: {len(locales)} fuentes; el plan gratuito admite 50 por notebook y el Pro, 300.")
    titulo = titulo_notebook(carpeta)
    nb_id = buscar_notebook(titulo)
    if nb_id:
        print(f"Notebook existente: {titulo} ({nb_id[:8]})")
    else:
        d = cli("create", titulo, "--json", timeout=120)
        nb_id = (d.get("notebook") or {}).get("id") or d.get("id")
        if not nb_id:
            sys.exit(f"No se creó el notebook: {str(d)[:300]}")
        print(f"Notebook creado: {titulo} ({nb_id[:8]})")
    existentes = {nfc(s.get("title") or ""): s for s in fuentes_notebook(nb_id)}
    t_total = time.time()
    for p in locales:
        s, t0 = existentes.get(nfc(p.name)), time.time()
        try:
            if s and s.get("status") == "ready":
                print(f"  {'ya estaba':>12} · {p.name}", flush=True)
                continue
            if s and s.get("status") == "error":
                cli("source", "delete", s["id"], "-n", nb_id, "-y", "--json", timeout=120)
                s = None
            if s is None:
                d = cli("source", "add", str(p), "-n", nb_id, "--type", "file", "--title", p.name, "--json", timeout=900)
                sid = (d.get("source") or {}).get("id") or d.get("id")
                if not sid:
                    print(f"  {'error':>12} · {p.name}: {str(d)[:200]}", flush=True)
                    continue
            else:
                sid = s["id"]
            w = cli("source", "wait", sid, "-n", nb_id, "--timeout", "900", "--json", timeout=960)
            estado = w.get("status") or (w.get("source") or {}).get("status") or "?"
        except ErrorCLI as e:
            estado = f"error: {str(e)[:160]}"
        print(f"  {estado:>12} · {round(time.time() - t0):>4} s · {p.name}", flush=True)
    nombres = {nfc(p.name) for p in locales}
    sobrantes = [s for t, s in existentes.items() if t not in nombres]
    for s in sobrantes:
        if a.limpiar:
            cli("source", "delete", s["id"], "-n", nb_id, "-y", "--json", timeout=120)
            print(f"  {'borrada':>12} · {s.get('title')} (sin archivo local)")
        else:
            print(f"  AVISO: «{s.get('title')}» está en el notebook y no en las fuentes locales "
                  f"(¿renombrado o agregado con --fuente?); `crear --limpiar` lo borra.")
    print(f"Listo en {round(time.time() - t_total)} s · notebook {nb_id[:8]} · {len(locales)} fuentes locales")


def leer_preguntas(a) -> list[str]:
    preguntas = [a.pregunta] if a.pregunta else []
    if a.lote:
        texto = Path(a.lote).read_text(encoding="utf-8")
        lineas = [l for l in texto.splitlines() if not l.lstrip().startswith("#")]
        preguntas += [re.sub(r"\s+", " ", b).strip() for b in re.split(r"\n\s*\n", "\n".join(lineas)) if b.strip()]
    if not preguntas:
        sys.exit("Falta la pregunta (texto o --lote).")
    return preguntas


def cmd_preguntar(a) -> None:
    carpeta = resolver(a.carpeta, carpeta=True)
    titulo = titulo_notebook(carpeta)
    nb_id = buscar_notebook(titulo)
    if not nb_id:
        sys.exit(f"No existe el notebook «{titulo}»: primero `pasajes.py crear \"{rel(carpeta)}\"`.")
    idx = indice_local(carpeta)
    mapa = {}
    for s in fuentes_notebook(nb_id):
        t = nfc(s.get("title") or "")
        p = idx.get(t) or idx.get(nfc(Path(t).stem))
        mapa[s["id"]] = {"titulo": s.get("title"), "ruta": rel(p) if p else None, "estado": s.get("status")}
    for sid, m in mapa.items():
        if m["estado"] != "ready":
            print(f"AVISO: la fuente «{m['titulo']}» está en estado {m['estado']}.")
        if not m["ruta"]:
            print(f"AVISO: «{m['titulo']}» no tiene archivo local: sus pasajes no se ubicarán.")
    elegidas: list[str] = []
    for patron in a.fuente:
        hallados = [sid for sid, m in mapa.items() if patron.lower() in (m["titulo"] or "").lower()]
        if not hallados:
            sys.exit(f"Ninguna fuente contiene «{patron}»: " + "; ".join(m["titulo"] for m in mapa.values()))
        elegidas += hallados
    elegidas = list(dict.fromkeys(elegidas))
    preguntas = leer_preguntas(a)
    salida = Path(a.salida) if a.salida else TMP / slug(rel(carpeta))
    salida.mkdir(parents=True, exist_ok=True)
    hechos = [int(p.stem) for p in salida.glob("[0-9][0-9]*.json") if p.stem.isdigit()]
    n0 = max(hechos, default=0) + 1
    for i, pregunta in enumerate(preguntas):
        nn = f"{n0 + i:02d}"
        args = ["ask", "-n", nb_id, "--new", "--json", "--request-timeout", "300"]
        for sid in elegidas:
            args += ["-s", sid]
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write(PREAMBULO + pregunta)
        t0 = time.time()
        try:
            resp = cli(*args, "--prompt-file", f.name, timeout=600)
        except ErrorCLI as e:
            print(f"{nn}: ERROR · {e}", flush=True)
            if "Sesión de NotebookLM" in str(e):
                sys.exit(2)
            continue
        finally:
            Path(f.name).unlink(missing_ok=True)
        datos = {"pregunta": pregunta, "preambulo": PREAMBULO, "carpeta": rel(carpeta), "notebook": titulo,
                 "notebook_id": nb_id, "fuentes_pregunta": [mapa[s]["titulo"] for s in elegidas] or "todas",
                 "segundos": round(time.time() - t0), "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                 "fuentes": mapa, "respuesta": resp}
        datos["analisis"] = analizar(datos)
        (salida / f"{nn}.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
        md = informe(datos, nn)
        (salida / f"{nn}.md").write_text(md, encoding="utf-8")
        if len(preguntas) == 1:
            print(md)
            print(f"(Guardado en {salida}/{nn}.json y .md)")
        else:
            an = datos["analisis"]
            ubicados = sum(1 for p in an["pasajes"] if p["cobertura"] >= COBERTURA_MIN)
            print(f"{nn}: {datos['segundos']} s · {len(an['pasajes'])} pasajes ({ubicados} ubicados) · "
                  f"{len(an['sin_respaldo'])} sin respaldo · {len(an['sin_cita'])} sin cita · "
                  f"{len(resp.get('answer') or '')} car.", flush=True)
    if len(preguntas) > 1:
        print(f"Respuestas en {salida}/NN.md")
        cmd_uso(a)


def cmd_ver(a) -> None:
    ruta = Path(a.respuesta)
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos["analisis"] = analizar(datos)
    if not a.pasaje:
        print(informe(datos, ruta.stem))
        return
    refs = {str(r.get("citation_number")): r for r in datos["respuesta"].get("references") or []}
    filas = {p["n"]: p for p in datos["analisis"]["pasajes"]}
    for n in a.pasaje:
        if n not in refs:
            print(f"[{n}]: no existe en esta respuesta.")
            continue
        p = filas[n]
        print(f"### [{n}] {corto(p['fuente'])} · {p['lugar']} · cobertura {p['cobertura']:.0%}\n")
        print(re.sub(r"\s+", " ", refs[n].get("cited_text") or "").strip(), "\n")
        if a.pagina and p.get("pagina") and p.get("ruta"):
            ultima = p["pagina"] + (1 if "–" in p["lugar"] else 0)
            txt = subprocess.run(["pdftotext", "-layout", "-f", str(p["pagina"]), "-l", str(ultima),
                                  str(VAULT / p["ruta"]), "-"], capture_output=True, text=True).stdout
            print(f"#### Texto local de {p['lugar']}\n\n{txt}")


def aplanar(texto: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", texto.replace("­", "")))


def cmd_buscar(a) -> None:
    carpeta = resolver(a.carpeta, carpeta=True)
    archivos = fuentes_por_defecto(carpeta)
    if a.fuente:
        todos = list(dict.fromkeys(archivos + list(indice_local(carpeta).values())))
        archivos = [p for p in todos if any(f.lower() in p.name.lower() for f in a.fuente)]
    rx = re.compile(a.patron, re.I)
    total = 0
    for p in archivos:
        hallazgos = []
        if p.suffix.lower() == ".pdf":
            for i, pag in enumerate(texto_pdf(p).split("\f"), start=1):
                plano = aplanar(pag)
                hallazgos += [(f"p. {i}", plano, m) for m in rx.finditer(plano)]
        else:
            marca = ""
            for i, linea in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
                m = re.match(r"\[(\d{1,2}:\d{2}(?::\d{2})?)\]", linea)
                marca = m.group(1) if m else marca
                hallazgos += [(f"l. {i}" + (f" [{marca}]" if marca else ""), linea, m2) for m2 in rx.finditer(linea)]
        total += len(hallazgos)
        if not hallazgos and not a.todas:
            continue
        print(f"## {p.name} · {len(hallazgos)} coincidencias")
        for etiqueta, texto, m in hallazgos[:a.max]:
            print(f"- {etiqueta}: …{texto[max(0, m.start() - a.contexto):m.end() + a.contexto]}…")
        if len(hallazgos) > a.max:
            print(f"- (+{len(hallazgos) - a.max}; `--max` para verlas)")
    if total == 0:
        print("Sin coincidencias en el texto local de: " + "; ".join(p.name for p in archivos)
              + ". Antes de darlo por ausente: sinónimos, términos en inglés y abreviaturas.")


def cmd_uso(a) -> None:
    d = cli("usage", "--json", timeout=120)
    partes = []
    for w in d.get("windows", []):
        nombre = {"five_hour": "ventana de 5 h", "weekly": "semana"}.get(w.get("kind"), w.get("kind"))
        try:
            reset = datetime.fromisoformat(w["resets_at"]).astimezone().strftime("%d-%m %H:%M")
        except (KeyError, ValueError):
            reset = "?"
        partes.append(f"{nombre}: {w.get('used_percent', 0):.1f} % usado (se renueva {reset})")
    print("Cupo de NotebookLM · " + " · ".join(partes) + (" · AGOTADO" if d.get("is_exhausted") else ""))


def cmd_listar(a) -> None:
    propios = [nb for nb in notebooks() if (nb.get("title") or "").startswith(PREFIJO)]
    if not propios:
        print("No hay notebooks del vault (título «Vault · …»).")
    for nb in sorted(propios, key=lambda nb: nb.get("title") or ""):
        print(f"- {nb['id'][:8]} · {nb.get('title')} · creado {str(nb.get('created_at'))[:10]}")


def cmd_borrar(a) -> None:
    carpeta = resolver(a.carpeta, carpeta=True)
    titulo = titulo_notebook(carpeta)
    nb_id = buscar_notebook(titulo)
    if not nb_id:
        sys.exit(f"No existe el notebook «{titulo}».")
    if not a.si:
        sys.exit(f"Borraría «{titulo}» ({nb_id[:8]}) con sus fuentes y su conversación: repetir con --si.")
    cli("delete", "-n", nb_id, "-y", "--json", timeout=120)
    print(f"Borrado: {titulo} ({nb_id[:8]})")


def main() -> None:
    ap = argparse.ArgumentParser(description="Buscador de pasajes con NotebookLM (ver el docstring).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("crear")
    p.add_argument("carpeta")
    p.add_argument("--fuente", action="append", default=[], help="archivo extra (ruta del vault)")
    p.add_argument("--limpiar", action="store_true", help="borra las fuentes del notebook sin archivo local")
    p = sub.add_parser("preguntar")
    p.add_argument("carpeta")
    p.add_argument("pregunta", nargs="?")
    p.add_argument("--lote", help="archivo con preguntas separadas por una línea en blanco")
    p.add_argument("--fuente", action="append", default=[], help="limita a las fuentes cuyo título contiene PATRÓN")
    p.add_argument("--salida", help="carpeta de las respuestas (por omisión /tmp/pasajes/<carpeta>)")
    p = sub.add_parser("ver")
    p.add_argument("respuesta")
    p.add_argument("--pasaje", action="append", default=[], help="número de cita [N] (repetible)")
    p.add_argument("--pagina", action="store_true", help="con --pasaje: también el texto local de su página")
    p = sub.add_parser("buscar")
    p.add_argument("carpeta")
    p.add_argument("patron")
    p.add_argument("--fuente", action="append", default=[])
    p.add_argument("--max", type=int, default=12)
    p.add_argument("--contexto", type=int, default=160)
    p.add_argument("--todas", action="store_true", help="lista también las fuentes sin coincidencias")
    sub.add_parser("uso")
    sub.add_parser("listar")
    p = sub.add_parser("borrar")
    p.add_argument("carpeta")
    p.add_argument("--si", action="store_true")
    a = ap.parse_args()
    try:
        {"crear": cmd_crear, "preguntar": cmd_preguntar, "ver": cmd_ver, "buscar": cmd_buscar,
         "uso": cmd_uso, "listar": cmd_listar, "borrar": cmd_borrar}[a.cmd](a)
    except ErrorCLI as e:
        sys.exit(f"ERROR: {e}")


if __name__ == "__main__":
    main()
