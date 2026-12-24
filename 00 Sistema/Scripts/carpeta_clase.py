#!/usr/bin/env python3
"""Deja la carpeta de una clase con la estructura estándar (Procedimiento carpeta de clase).

Estándar, en la carpeta «N. Nombre de la clase»:
  N. Nombre.md                         apunte de la clase (si ya existe)
  N. Nombre.mp4                        video H.265 (x265 slow, CRF 28; audio AAC 64 kbps mono)
  N. Nombre.mp3                        audio MP3 VBR mono (-q:a 7)
  N. Nombre.pdf                        láminas que entrega el curso (si las entrega), sin recomprimir
  N. Nombre (láminas del video).pdf    láminas generadas con laminas_video.py (si hicieron falta)
  Láminas/                             recortes .webp del apunte (antes, Adjuntos/)
  Material complementario/             lecturas y demás documentos del curso

Uso (desde la raíz del vault; solo biblioteca estándar, ffmpeg, pdfinfo y el CLI de Obsidian):
  python3 -I "00 Sistema/Scripts/carpeta_clase.py" revisar CARPETA [CARPETA …] [--lectura PDF …] [--sin-laminas] [--sin-grabacion] [--sin-control] [--completo]
  python3 -I "00 Sistema/Scripts/carpeta_clase.py" ordenar CARPETA [--laminas PDF] [--lectura PDF …] [--sin-laminas] [--ejecutar]
  python3 -I "00 Sistema/Scripts/carpeta_clase.py" agrupar CURSO MAPA.json [--ejecutar]
  python3 -I "00 Sistema/Scripts/carpeta_clase.py" audio CARPETA [CARPETA …]
  python3 -I "00 Sistema/Scripts/carpeta_clase.py" video CARPETA [CARPETA …] [--sin-laminas]
  python3 -I "00 Sistema/Scripts/carpeta_clase.py" codigo CARPETA [CARPETA …] [--sin-laminas] [--ejecutar]

  python3 -I "00 Sistema/Scripts/carpeta_clase.py" duplicado ORIGEN DESTINO [--detalle]
  python3 -I "00 Sistema/Scripts/carpeta_clase.py" papelera ORIGEN --de DESTINO [--ejecutar]
  python3 -I "00 Sistema/Scripts/carpeta_clase.py" fichas [PREFIJO] [--ejecutar]

  duplicado Compara ORIGEN (carpeta o archivo que se sospecha copia) con DESTINO (la que ya cumple): cada archivo debe
           tener copia por SHA-256; un video, por duración (±0,5 s) y SSIM ≥ 0,99 en 3 tramos; un audio (o un video
           contra un audio), por duración y correlación ≥ 0,98. Si ORIGEN está dentro de DESTINO, sus propios archivos
           no cuentan como copia. No escribe nada; sale con 0 solo si es DUPLICADO.
  papelera ORIGEN --de DESTINO: corre `duplicado` y, solo si da DUPLICADO, deja las fichas de PDF apuntando a la copia
           (o elimina la ficha redundante si no tiene `apunte` ni `referenciado_en`; si los tiene, se detiene) y manda
           ORIGEN a la papelera de Obsidian. Cuenta los enlaces sin resolver antes y después. Sin --ejecutar es plan.
  fichas   Ficha de PDF cuyo `archivo`/`carpeta` ya no existe: la reescribe si su PDF se localiza (enlace `pdf:` o
           nombre único en el vault); lista las que quedaron sin PDF. PREFIJO limita a una carpeta. Sin --ejecutar informa.
  Registro de estado (regla 16): ordenar --ejecutar, audio, video, codigo --ejecutar y papelera --ejecutar (y `sellar`, de
           `laminas_clase.py`) actualizan solos la ficha de `Adjuntos/Fichas de clase/` y `Log de clases.md` (estado_clases.py);
           `--sin-estado` lo omite.
  mosaico, sellar, depurar y camara (revisión de las láminas de una clase) pasaron a `laminas_clase.py` el 2026-11-20; aquí solo
           avisan adónde ir. `revisar` sigue exigiendo el sello de `sellar` (2026-11-09).
  revisar  Con una nota de láminas muestra el informe de `laminas_control.py` (semáforo por comprobación y hoja de contacto de las
           láminas marcadas, ~10 s por clase); un FALLA impide el CUMPLE. `--sin-control` lo omite (lo usa `estado_clases.py`);
           `--completo` suma la comprobación de la cámara en todo el video (minutos).
  agrupar Para un curso cuyos archivos están agrupados por tipo (Audios/, Clases Grabadas/, Clases/…) en vez de una
           carpeta por clase. MAPA.json lista las clases: [{"nombre": "1. Título", "mp4": "ruta", "mp3": "ruta",
           "pdf": "ruta", "material": ["ruta", …]}], con rutas relativas a la carpeta del curso. Crea la carpeta de cada
           clase y mueve con Obsidian el video, el audio y el PDF a «<nombre>.<ext>» y el resto a «Material
           complementario/» (conserva su nombre). Actualiza las fichas de PDF, elimina las carpetas de origen que queden
           vacías y deja un registro en 00 Sistema/Registros/Renombre de PDF/. Sin --ejecutar solo muestra el plan.
           Después, `ordenar` y `audio` clase por clase.
  codigo   curso A: cada clase traía una carpeta «codigo/» de la herramienta que generó el curso (segmentos de
           video, capturas, mp3 por diapositiva, versión móvil, JSON y HTML). Fuera del estándar. Antes de mandarla a
           la papelera comprueba que el resto de la clase ya cumple (mp4 H.265, mp3, PDF de láminas o --sin-laminas,
           nada por ordenar) y que, si trae «video_segments/», la suma de sus duraciones coincide con el mp4 (±3 s) y
           todos se leen: si no, no se toca. Sin --ejecutar solo informa.
  revisar  No escribe nada. Lista lo que hay, lo que falta y lo que haría `ordenar`, `audio` y `video`.
           Toma de la ficha de la clase las marcas de `estado_clases.py marcar` (2026-12-15): una clase sin grabación
           (`--sin-grabacion`: solo documentos o láminas) cumple sin mp3 ni mp4, y una sin láminas, sin PDF.
           `--sin-marcas` no las lee (lo usa `estado_clases.py`, que pasa las banderas).
           Sale con 0 si la carpeta ya cumple el estándar y con 1 si no.
           Calidad de las láminas (2026-11-09): NO da CUMPLE si un PDF de láminas es de imágenes sin texto (≥ 90 % de
           páginas sin texto), pesa más de 5 MB por página (audio incrustado) o, si se generó del video, le falta la
           «caja revisada a ojo» (cuando es sin filtro de marco) o el sello de `sellar`. Solo avisa de texto pegado al
           borde, páginas negras, páginas repetidas y páginas verticales. Ver `calidad_pdf`.
           Una clase sin láminas (videollamada, webinar) no necesita PDF: `--sin-laminas` lo declara, y se da por
           sentado cuando el video ya no se comprime (H.265 o bajo 1000 kbps) y no hay PDF (`video` solo lo comprime
           así con `--sin-laminas`). Una nota de láminas vacía (0 bytes) es un bloqueo.
  ordenar  Renombres y movimientos con `obsidian move` (Obsidian actualiza los enlaces): mp4, mp3 y PDF de
           láminas con el nombre de la carpeta; lecturas y documentos a «Material complementario/»;
           «Adjuntos/» → «Láminas/»; actualiza las fichas de «Adjuntos/Fichas de PDF/» de cada PDF movido; manda a
           la papelera el .zip del curso si cada archivo que trae ya está en la carpeta (mismo tamaño y CRC).
           Sin --ejecutar solo muestra el plan. --laminas elige el PDF de láminas cuando hay más de un candidato.
           Si el destino de un movimiento ya existe: con el mismo SHA-256 el origen va a la papelera (como `papelera`);
           con otro contenido bloquea antes de mover nada.
           --lectura PDF (repetible, también en `revisar`) marca un PDF como lectura aunque su nombre no sea
           «Año_Revista_Autor_…»: el script toma por láminas el único PDF con otro nombre, y un capítulo de libro o un
           informe técnico sin renombrar se confundiría con ellas.
  audio    Comprime el mp3 (o lo saca del mp4 si falta) a MP3 VBR mono en /tmp, comprueba la duración (±0,5 s) y
           recién entonces manda el original a la papelera y deja el nuevo con el mismo nombre.
  video    Comprime el mp4 a H.265 en /tmp y comprueba duración (±0,5 s), resolución, pista de audio y SSIM en tres
           tramos de 20 s (≥ 0,98). Si la carpeta tiene láminas generadas del video, exige además que
           `laminas_video.py --comprobar` dé COINCIDE con el video comprimido. Solo si todo pasa, manda el original a la
           papelera. Sin ningún PDF de láminas se detiene: las láminas se generan antes desde el original (o se
           pasa --sin-laminas si el video no muestra láminas). Tarda ~1,4 veces la duración del video: en segundo plano.

`audio` y `video` trabajan sobre los nombres del estándar: se ejecutan después de `ordenar --ejecutar`.
La papelera es la de Obsidian (`fileManager.trashFile`, que en este vault va a `.trash/` del vault: `trashOption` local, porque
OneDrive no registraba los borrados de la Papelera de macOS y restauraba lo retirado); el objeto se busca en el índice por la
ruta exacta o normalizada (NFC, U+00A0 como espacio), porque OneDrive guarda algunos nombres en NFD. Lo que Obsidian no indexa
(nombres con punto inicial, archivos recién creados) va a `.trash/` con `adapter.trashLocal`.
Prueba con la clase 10 de curso D (2026-10-31): video 145,6 → 28,1 MB (−81 %, SSIM 0,9953), mp3
16,8 → 6,4 MB (−62 %), mismas duraciones y `--comprobar` COINCIDE con el video comprimido.
"""
import array
import functools
import hashlib
import importlib.util
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
import zlib
import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FICHAS = "Adjuntos/Fichas de PDF"
MATERIAL = "Material complementario"
LAMINAS = "Láminas"
SUFIJO_VIDEO = " (láminas del video)"
SUFIJO_NOTA = " (láminas)"       # nota de láminas (WebP + OCR) y, si se pidió, el PDF regenerado desde ella
DOCUMENTOS = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".epub", ".odt"}
IGNORAR = {".DS_Store", "Icon\r"}
X265 = ["-c:v", "libx265", "-preset", "slow", "-crf", "28", "-tag:v", "hvc1", "-x265-params", "log-level=error"]
AAC = ["-c:a", "aac_at", "-b:a", "64k", "-ac", "1"]
MP3 = ["-c:a", "libmp3lame", "-q:a", "7", "-ac", "1"]
SSIM_MIN = 0.98
KBPS_SIN_COMPRESION = 1000   # bajo esta tasa total un H.264 no se recomprime: x265 CRF 28 no lo achica (15/15 en curso B, < 400 kbps; curso G 1, ~1 Mbps)
UV_LAMINAS = ["uv", "run", "-q", "--python", "3.13", "--with", "numpy", "--with", "pymupdf", "--with", "pillow",
              "--with", "rapidocr", "--with", "onnxruntime", "--with", "pyobjc-framework-Vision", "python", "-I"]


def nfc(s):
    return unicodedata.normalize("NFC", s)


def abs_(rel):
    return os.path.join(RAIZ, rel)


def mb(n):
    return f"{n / 1e6:.1f} MB".replace(".", ",")


def mmss(s):
    s = int(round(s))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


# ---------------------------------------------------------------- herramientas externas
def sondear(ruta):
    """ffprobe: duración y pistas."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration,bit_rate:stream=codec_type,codec_name,channels,width,height,bit_rate",
                        "-of", "json", ruta], capture_output=True, text=True)
    if r.returncode:
        return None
    d = json.loads(r.stdout)
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    fmt = d.get("format", {})
    return {"dur": float(fmt.get("duration") or 0), "kbps": int(fmt.get("bit_rate") or 0) // 1000, "v": v, "a": a}


def compresion(s):
    """Estado de compresión de un video sondeado: «hevc», «no aplica» (otro códec bajo KBPS_SIN_COMPRESION:
    recomprimirlo no ahorra) o «pendiente» (también si no se pudo leer la tasa)."""
    if ((s or {}).get("v") or {}).get("codec_name") == "hevc":
        return "hevc"
    return "no aplica" if 0 < (s or {}).get("kbps", 0) < KBPS_SIN_COMPRESION else "pendiente"


def creador_pdf(ruta):
    r = subprocess.run(["pdfinfo", ruta], capture_output=True, text=True)
    m = re.search(r"^Creator:\s*(.*)$", r.stdout, re.M)
    return m.group(1).strip() if m else ""


SELLO_CALIDAD = "calidad revisada a ojo"
# Umbrales de calidad de las láminas (2026-11-09; calibrados con 50 PDF de una carpeta de clases y 7 casos malos)
MAX_MB_PAGINA = 5.0        # buenos: ≤ 1,15 MB/pág; el PDF de LibreOffice con 26 audios incrustados: 31,2
MIN_SIN_TEXTO = 0.90       # buenos: ninguno ≥ 90 % de páginas sin texto; los 5 PDF de imágenes sin OCR: 100 %
AVISO_BORDE = 6.0          # % de palabras a < 1,2 % del borde; buenos ≤ 2,7. SIN validar con un caso malo real
AVISO_DUP = 25             # % de páginas casi iguales a una de las 2 anteriores; curso K 4 malo: 41; buenos hasta 25


def _ppm(ruta):
    b = open(ruta, "rb").read()
    m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+(\d+)\s", b)
    return int(m[1]), int(m[2]), b[m.end():]


def calidad_pdf(ruta, del_video):
    """Mide un PDF de láminas. Devuelve (bloqueos, avisos): los bloqueos impiden CUMPLE; los avisos no.

    Bloquean (solo lo que se validó contra casos malos reales): PDF de imágenes sin capa de texto (≥ 90 % de
    las páginas sin texto), más de 5 MB por página (audio o video incrustado), y, en un PDF generado del video,
    la falta de «caja revisada a ojo» (si es «sin filtro de marco») y del sello «calidad revisada a ojo»
    (lo estampa `sellar` después de mirar el mosaico: es lo único que cubre la galería de participantes, la barra
    del editor y las miniaturas de cámara, que ninguna métrica detecta bien).
    Avisan: texto pegado al borde, páginas negras neutras, páginas casi repetidas y formato de impresión."""
    bloq, avis = [], []
    info = subprocess.run(["pdfinfo", ruta], capture_output=True, text=True).stdout
    m = re.search(r"^Pages:\s+(\d+)", info, re.M)
    n = int(m[1]) if m else 0
    if n == 0:
        return ["no se pudo leer el PDF (pdfinfo)"], []
    mb = os.path.getsize(ruta) / 1e6
    if mb / n > MAX_MB_PAGINA:
        bloq.append(f"pesa {mb / n:.1f} MB por página ({mb:.0f} MB en {n}): trae audio o video incrustado; "
                    f"reconstruir el PDF solo con el contenido de las páginas")
    bb = subprocess.run(["pdftotext", "-bbox", ruta, "-"], capture_output=True, text=True).stdout
    sin, pal, borde = 0, 0, 0
    for pg in re.split(r"<page ", bb)[1:]:
        W = float(re.search(r'width="([\d.]+)"', pg)[1])
        ws = re.findall(r'<word xMin="([\d.]+)" yMin="[\d.]+" xMax="([\d.]+)"', pg)
        sin += len(ws) < 4
        for a, b in ws:
            pal += 1
            borde += float(a) < 0.012 * W or float(b) > 0.988 * W
    if n >= 3 and sin / n >= MIN_SIN_TEXTO:
        bloq.append(f"{sin} de {n} páginas sin texto (PDF de imágenes): hacerle OCR con ocr_buscable.py")
    if pal >= 20 and 100 * borde / pal >= AVISO_BORDE:
        avis.append(f"el {100 * borde / pal:.0f} % de las palabras está pegado al borde de la página: posible recorte "
                    f"que corta texto (revisar el mosaico)")
    sz = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", info)
    apaisada = bool(sz) and float(sz[1]) > float(sz[2])
    if sz and not apaisada and n >= 3:
        avis.append("páginas verticales (formato de impresión): la diapositiva ocupa solo una parte de la página")
    # miniaturas de 10 ppp: páginas negras neutras (galería de participantes) y páginas casi repetidas
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["pdftoppm", "-r", "10", ruta, t + "/p"], capture_output=True)
        ims = [_ppm(os.path.join(t, f)) for f in sorted(os.listdir(t)) if f.endswith(".ppm")]
    negras = 0
    for w, h, d in ims:
        px = len(d) // 3 or 1
        R, G, B = sum(d[0::3]) / px, sum(d[1::3]) / px, sum(d[2::3]) / px
        negras += max(R, G, B) < 45 and max(R, G, B) - min(R, G, B) < 12
    if negras:
        avis.append(f"{negras} página(s) de fondo negro neutro: ¿galería de participantes de Zoom/Meet? (a veces son "
                    f"diapositivas negras legítimas; mirar el mosaico)")
    if apaisada and len(ims) > 1:
        dup = 0
        for i in range(1, len(ims)):
            for k in (1, 2):
                if i - k >= 0 and ims[i - k][:2] == ims[i][:2]:
                    a, b = ims[i - k][2], ims[i][2]
                    if sum(abs(x - y) for x, y in zip(a, b)) / len(a) < 1.5:
                        dup += 1
                        break
        if 100 * dup / (len(ims) - 1) >= AVISO_DUP:
            avis.append(f"{dup} de {len(ims) - 1} páginas casi iguales a una de las 2 anteriores (¿el docente alterna "
                        f"entre dos diapositivas?): la numeración «Lámina N» queda inflada")
    if del_video:
        if "sin filtro de marco" in info and "caja revisada a ojo" not in info:
            bloq.append("generado sin filtro de marco y sin constancia de que alguien mirara la caja "
                        "(`laminas_video.py --caja …`)")
        if SELLO_CALIDAD not in info:
            bloq.append("sin sello «" + SELLO_CALIDAD + "»: mirar el mosaico (`mosaico`) y, si está bien, `sellar --visto`")
    return bloq, avis


# ---------------------------------------------------------------- nota de láminas (WebP + OCR; 2026-11-15)
def leer_nota(rel):
    """(texto completo, propiedades) de una nota de láminas."""
    with open(abs_(rel), encoding="utf-8") as fp:
        t = fp.read()
    return t, (t.split("---", 2)[1] if t.startswith("---") else "")


def prop_nota(fm, k):
    m = re.search(rf"^{k}:[ \t]*(.*)$", fm, re.M)
    return m.group(1).strip().strip('"') if m else ""


def secciones_nota(t):
    """(texto de cabecera, [(n, texto de la sección)]) con `## L7` como límite de cada lámina."""
    partes = re.split(r"^(?=## L\d+\s*$)", t, flags=re.M)
    return partes[0], [(int(re.match(r"## L(\d+)", p).group(1)), p) for p in partes[1:]]


CONTROL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "laminas_control.py")


def control_laminas(carpeta, completo=False):
    """Corre `laminas_control.py --json` sobre la carpeta (relativa al vault). Devuelve el informe (dict) o None si no se pudo correr.
    El script sale con 1 si hay FALLA y aun así imprime el JSON."""
    cmd = ["uv", "run", "-q", "--python", "3.13", "--with", "numpy", "--with", "pillow", "--with", "pyobjc-framework-Vision",
           "python", "-I", CONTROL, abs_(carpeta), "--json"] + (["--completo"] if completo else [])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL, cwd=RAIZ)
        return json.loads(r.stdout)
    except (OSError, ValueError):
        sys.stderr.write(f"   no se pudo correr laminas_control.py: {(r.stderr.strip()[-200:] if 'r' in locals() else '')}\n")
        return None


def imprimir_control(inf):
    """Muestra el informe del control (solo lo que no es CUMPLE ni NO_APLICA). Devuelve la lista de FALLA para bloquear."""
    print(f"   CONTROL de láminas: {inf['veredicto']} ({inf['n_laminas']} láminas)")
    fallas = []
    for c in inf["comprobaciones"]:
        if c["estado"] in ("CUMPLE", "NO_APLICA"):
            continue
        print(f"      [{c['estado']}] {c['id']}: {c['detalle']}")
        if c["estado"] == "FALLA":
            fallas.append(f"{c['id']}: {c['detalle']}")
    for h in inf.get("hojas", []):
        print(f"      hoja de contacto de las láminas marcadas: {h}")
    return fallas


def fallas_aceptadas(carpeta, x):
    """IDs de comprobación que `laminas_clase.py sellar --acepta` dejó como «FALLA aceptado: id (láminas)» en el sello de la nota."""
    _, fm = leer_nota(f"{carpeta}/{x}")
    m = re.search(r"FALLA aceptado: (.*)", prop_nota(fm, "calidad"))
    return set(re.findall(r"([a-z_]+) \(", m.group(1))) if m else set()


def calidad_nota(carpeta, x):
    """Mide una nota de láminas (WebP + OCR). Devuelve (bloqueos, avisos), como `calidad_pdf`.
    Bloquea: secciones L# no consecutivas, `n_laminas` distinto de las secciones, imágenes que faltan, ≥ 90 % de las láminas
    sin OCR (si la nota dice que lo hubo) y la falta del sello «calidad revisada a ojo» (propiedad `calidad`, que escribe `sellar`).
    Avisa de WebP en `Láminas/` que la nota no usa. No mide negras ni repetidas (eso lo hace `depurar --candidatas`: necesita Pillow)."""
    bloq, avis = [], []
    t, fm = leer_nota(f"{carpeta}/{x}")
    _, secs = secciones_nota(t)
    nums = [n for n, _ in secs]
    if not secs:
        return ["la nota no tiene secciones «## L#»"], []
    if nums != list(range(1, len(nums) + 1)):
        bloq.append(f"las secciones no son L1…L{len(nums)} consecutivas: {nums[:12]}")
    if prop_nota(fm, "n_laminas") != str(len(secs)):
        bloq.append(f"`n_laminas` dice {prop_nota(fm, 'n_laminas') or 'nada'} y hay {len(secs)} secciones")
    imgs = re.findall(r"^!\[\[(Láminas/L\d+\.webp)\]\]", t, re.M)
    faltan = [i for i in imgs if not os.path.isfile(abs_(f"{carpeta}/{i}"))]
    if len(imgs) != len(secs):
        bloq.append(f"{len(imgs)} imágenes en {len(secs)} secciones (una por lámina)")
    if faltan:
        bloq.append(f"{len(faltan)} imagen(es) no existen: {', '.join(faltan[:5])}")
    sin_texto = sum("[!quote]" not in sec for _, sec in secs)
    if len(secs) >= 3 and sin_texto / len(secs) >= MIN_SIN_TEXTO and "ocr: []" not in fm:
        bloq.append(f"{sin_texto} de {len(secs)} láminas sin texto OCR")
    if prop_nota(fm, "marco") == "false" and prop_nota(fm, "origen_caja") == "calibrada":
        bloq.append("generada sin filtro de marco con la caja calibrada y sin constancia de que alguien la mirara")
    if not prop_nota(fm, "calidad"):
        bloq.append("sin sello «" + SELLO_CALIDAD + "»: mirar el mosaico (`mosaico`) y, si está bien, `sellar --visto`")
    en_disco = sorted(f for f in os.listdir(abs_(f"{carpeta}/{LAMINAS}")) if re.fullmatch(r"L\d+\.webp", f)) \
        if os.path.isdir(abs_(f"{carpeta}/{LAMINAS}")) else []
    sobran = [f for f in en_disco if f"{LAMINAS}/{f}" not in imgs]
    if sobran:
        avis.append(f"{len(sobran)} WebP L##.webp en {LAMINAS}/ que la nota no usa: {', '.join(sobran[:5])}")
    return bloq, avis


_VAULT = None


def vault():
    global _VAULT
    if _VAULT is None:
        _VAULT = cv.nombre_vault(timeout=20)
        if not _VAULT:
            sys.exit("no encuentro el vault con `obsidian vaults`: ¿está Obsidian abierto?")
    return _VAULT


def obsidian(*args, timeout=600):
    r = subprocess.run(["obsidian", f"vault={vault()}", *args], capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=timeout)
    salida = (r.stdout + r.stderr).strip()
    if r.returncode or re.search(r"^(Error|error)\b", salida, re.M):
        raise RuntimeError(f"obsidian {args[0]}: {salida or 'código ' + str(r.returncode)}")
    return salida


def mover(src, dst):
    """Renombre o movimiento de un archivo con Obsidian (actualiza los enlaces). Rutas relativas al vault.
    El disco no distingue mayúsculas: si origen y destino solo difieren en ellas (`Piccline` → `piccline`) es el mismo
    archivo, y se renombra en dos pasos por un nombre temporal."""
    existe = os.path.exists(abs_(dst))
    caso = existe and os.path.exists(abs_(src)) and os.path.samefile(abs_(src), abs_(dst)) and nfc(src) != nfc(dst)
    if existe and not caso:
        raise RuntimeError(f"ya existe {dst}")
    try:
        if caso:
            tmp = f"{os.path.dirname(dst)}/~caso-{os.getpid()}{os.path.splitext(dst)[1]}"
            obsidian("move", f"path={src}", f"to={tmp}")
            obsidian("move", f"path={tmp}", f"to={dst}")
        else:
            obsidian("move", f"path={src}", f"to={dst}")
    except subprocess.TimeoutExpired:      # OneDrive lento: el movimiento puede haber terminado igual
        pass
    if caso:
        nombres = {nfc(x) for x in os.listdir(abs_(os.path.dirname(dst)))}
        if nfc(os.path.basename(dst)) not in nombres or nfc(os.path.basename(src)) in nombres:
            raise RuntimeError(f"Obsidian no renombró {src} → {dst}")
    elif not os.path.exists(abs_(dst)) or os.path.exists(abs_(src)):
        raise RuntimeError(f"Obsidian no movió {src} → {dst}")


def renombrar_carpeta(src, dst):
    code = ("(async()=>{const f=app.vault.getAbstractFileByPath(%s);"
            "if(!f||!f.children)return 'ERROR: no es carpeta';"
            "if(app.vault.getAbstractFileByPath(%s))return 'ERROR: el destino existe';"
            "await app.fileManager.renameFile(f,%s);return 'OK'})()") % (json.dumps(src), json.dumps(dst), json.dumps(dst))
    out = obsidian("eval", f"code={code}")
    if "OK" not in out or not os.path.isdir(abs_(dst)):
        raise RuntimeError(f"no se renombró la carpeta {src} → {dst}: {out}")


def a_papelera(rel):
    """Manda un archivo o una carpeta a la papelera de Obsidian. Busca el objeto en el índice de Obsidian por su ruta
    exacta y, si no está, por la ruta normalizada (NFC y U+00A0 como espacio): OneDrive guarda algunos nombres en NFD o
    con espacios no separables, y `obsidian delete` responde «not found» porque pide el nombre tal como se indexó.
    Lo que Obsidian no indexa (nombres que empiezan con punto, archivos recién creados) va con `adapter.trashLocal`
    a `.trash/` del vault, si existe en disco (2026-12-16)."""
    code = ("(async()=>{const n=s=>s.normalize('NFC').replace(/\\u00a0/g,' ');const r=%s;"
            "let f=app.vault.getAbstractFileByPath(r);"
            "if(!f){const t=n(r);f=app.vault.getAllLoadedFiles().find(x=>n(x.path)===t)}"
            "if(!f){if(!(await app.vault.adapter.exists(r)))return 'NOENCONTRADO';"
            "await app.vault.adapter.trashLocal(r);return 'TRASH_OK local'}"
            "await app.fileManager.trashFile(f);return 'TRASH_OK'})()") % json.dumps(rel)
    out = obsidian("eval", f"code={code}")
    if "TRASH_OK" not in out:
        raise RuntimeError(f"no se envió {rel} a la papelera: {out}")
    if os.path.exists(abs_(rel)):
        raise RuntimeError(f"{rel} sigue en el vault después de enviarlo a la papelera")


# ---------------------------------------------------------------- ganchos del registro de estado (2026-11-10)
# Regla 16 del procedimiento: tras ordenar, comprimir, sellar, mandar a la papelera o transcribir, la ficha de
# `Adjuntos/Fichas de clase/` y `Log de clases.md` se actualizan solos con `estado_clases.py`. `--sin-estado` lo omite.
ESTADO = "00 Sistema/Scripts/estado_clases.py"
FICHAS_CLASE = "Adjuntos/Fichas de clase"


def _estado(carpetas):
    """Actualiza la ficha de estado de cada carpeta de clase. Un fallo no detiene el comando que lo llamó."""
    if not os.path.isfile(abs_(ESTADO)):
        return
    for c in carpetas:
        c = nfc(c.rstrip("/"))
        if not os.path.isdir(abs_(c)):
            continue
        try:
            r = subprocess.run([sys.executable, "-I", abs_(ESTADO), "actualizar", c, "--ejecutar"],
                               capture_output=True, text=True, cwd=RAIZ, timeout=600)
            lineas = [x for x in (r.stdout or "").splitlines() if x.startswith(("Escritas", "Log:"))]
            print("   estado: " + ("; ".join(lineas) if lineas else f"sin cambios que anotar ({(r.stderr or '').strip()[-120:]})"))
        except Exception as e:
            print(f"   (no se pudo actualizar el estado de {c}: {e}; repetir con estado_clases.py actualizar)")


def _retirar_fichas_clase(origen, destino):
    """Manda a la papelera las fichas de estado de las clases que estaban dentro de `origen` (ya no existen)."""
    d = abs_(FICHAS_CLASE)
    if not os.path.isdir(d):
        return
    origen = nfc(origen.rstrip("/"))
    for n in sorted(os.listdir(d)):
        if not n.endswith(".md"):
            continue
        with open(os.path.join(d, n), encoding="utf-8") as f:
            m = re.search(r'^carpeta:\s*"([^"]*)"', f.read(1500), re.M)
        if not m or not (nfc(m.group(1)) == origen or nfc(m.group(1)).startswith(origen + "/")):
            continue
        a_papelera(f"{FICHAS_CLASE}/{nfc(n)}")
        print(f"   ✓ ficha de estado retirada: {nfc(n)}")
        if os.path.isfile(abs_(ESTADO)):
            subprocess.run([sys.executable, "-I", abs_(ESTADO), "registrar", nfc(n[:-3]), "papelera",
                            f"carpeta enviada a la papelera como duplicado de {destino}"], cwd=RAIZ, capture_output=True)


# ---------------------------------------------------------------- fichas de PDF
_FICHAS = None


def fichas():
    """(carpeta, archivo) → (ruta de la ficha, categoría), leído del frontmatter de cada ficha."""
    global _FICHAS
    if _FICHAS is None:
        _FICHAS = {}
        d = abs_(FICHAS)
        for n in os.listdir(d) if os.path.isdir(d) else []:
            if not n.endswith(".md"):
                continue
            with open(os.path.join(d, n), encoding="utf-8") as fp:
                cab = fp.read(3000)
            a = re.search(r'^archivo: "?(.*?)"?$', cab, re.M)
            c = re.search(r'^carpeta: "?(.*?)"?$', cab, re.M)
            k = re.search(r"^categoria: (.*)$", cab, re.M)
            if a and c:
                _FICHAS[(nfc(c.group(1)), nfc(a.group(1)))] = (f"{FICHAS}/{nfc(n)}", k.group(1).strip() if k else "")
    return _FICHAS


def actualizar_ficha(ficha, viejo, nuevo):
    """Ajusta la ficha de un PDF movido: archivo, pdf, carpeta, grupo_articulo (si era el nombre), título y cuerpo.
    Si el nombre de la ficha empezaba con el nombre del PDF, la renombra con Obsidian. Devuelve la ruta final."""
    ruta = abs_(ficha)
    on, nn = os.path.basename(viejo), os.path.basename(nuevo)
    os_, ns = os.path.splitext(on)[0], os.path.splitext(nn)[0]
    nd = os.path.dirname(nuevo)
    with open(ruta, encoding="utf-8") as fp:
        t = fp.read()
    cambios = [
        (r"^archivo: .*$", f'archivo: "{nn}"'),
        (r"^pdf: .*$", f'pdf: "[[{nuevo}]]"'),
        (r"^carpeta: .*$", f'carpeta: "{nd}"'),
        (r'^grupo_articulo: "?' + re.escape(os_) + '"?$', f'grupo_articulo: "{ns}"'),
        (r"^# Ficha: " + re.escape(os_) + "$", f"# Ficha: {ns}"),
        (r"^- \*\*Archivo:\*\* \[\[.*\]\]$", f"- **Archivo:** [[{nuevo}|{nn}]]"),
        (r"^- \*\*Ubicación:\*\* `.*`$", f"- **Ubicación:** `{nd}`"),
    ]
    for patron, valor in cambios:
        t = re.sub(patron, lambda _m: valor, t, count=1, flags=re.M)
    with open(ruta, "w", encoding="utf-8") as fp:
        fp.write(t)
    base = os.path.basename(ficha)
    if os_ != ns and base.startswith(os_):
        dst = f"{FICHAS}/{ns}{base[len(os_):]}"
        if os.path.exists(abs_(dst)):          # otra clase con el mismo nombre: se califica con el curso
            curso = os.path.basename(os.path.dirname(nd.removesuffix("/" + MATERIAL)))
            dst = f"{FICHAS}/{ns} ({curso}) Ficha.md"
        mover(ficha, dst)
        return dst
    return ficha


def reparar_fichas(carpeta):
    """Reconcilia las fichas de PDF de la carpeta: si el enlace `pdf:` (que Obsidian actualiza al mover) apunta a un
    archivo de la clase pero `archivo`/`carpeta` conservan los valores viejos, las ajusta con actualizar_ficha.
    Idempotente; permite retomar un `ordenar` interrumpido. Devuelve las fichas corregidas."""
    global _FICHAS
    _FICHAS = None
    d, hechas = abs_(FICHAS), []
    for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not n.endswith(".md"):
            continue
        with open(os.path.join(d, n), encoding="utf-8") as fp:
            cab = fp.read(3000)
        m = re.search(r'^pdf: "?\[\[(.*?)(?:\|[^\]]*)?\]\]"?\s*$', cab, re.M)
        a = re.search(r'^archivo: "?(.*?)"?$', cab, re.M)
        c = re.search(r'^carpeta: "?(.*?)"?$', cab, re.M)
        if not (m and a and c):
            continue
        ruta = nfc(m.group(1))
        if not ruta.startswith(carpeta + "/") or not os.path.exists(abs_(ruta)):
            continue
        if nfc(c.group(1)) == os.path.dirname(ruta) and nfc(a.group(1)) == os.path.basename(ruta):
            continue
        hechas.append(os.path.basename(actualizar_ficha(f"{FICHAS}/{nfc(n)}", f"{nfc(c.group(1))}/{nfc(a.group(1))}", ruta)))
    _FICHAS = None
    return hechas


# ---------------------------------------------------------------- inventario y plan
ARTICULO = re.compile(r"^_?\d{4}_[^_]+_[^_]+_")     # Año_Revista_Autor_Título (nombre_pdf.py)


def inventario(carpeta, laminas_elegido=None, lecturas_marcadas=()):
    carpeta = nfc(carpeta.rstrip("/"))
    marcadas = {nfc(os.path.basename(x)) for x in lecturas_marcadas}
    raiz = abs_(carpeta)
    if not os.path.isdir(raiz):
        sys.exit(f"no existe la carpeta {carpeta}")
    nombre = os.path.basename(carpeta)
    I = {"carpeta": carpeta, "nombre": nombre, "apunte": None, "otras_md": [], "mp4": [], "mp3": [], "audio_otro": [],
         "pdf_video": [], "nota_lam": [], "pdf_regen": [], "pdf_lam": [], "lecturas": [], "candidatos": [], "zips": [], "otros": [], "dirs": [],
         "material": [], "recortes": None, "bloqueos": [], "avisos": [], "ac": None, "ac_archivos": [], "codigo": False}
    for n in sorted(os.listdir(raiz)):
        n = nfc(n)
        if n in IGNORAR or n.startswith("."):
            continue
        rel, ext = f"{carpeta}/{n}", os.path.splitext(n)[1].lower()
        if os.path.isdir(abs_(rel)):
            if n == MATERIAL:
                I["material"] = sorted(nfc(x) for x in os.listdir(abs_(rel)) if not x.startswith("."))
            elif n in ("Adjuntos", LAMINAS):
                I["dirs"].append(n)
            elif n == "codigo":
                I["codigo"] = True
            elif re.match(r"^\d+_\d+_.+_ac$", n) and I["ac"] is None:
                # lecturas del curso ya extraídas (lo que trae el .zip): van a «Material complementario/»
                I["ac"] = n
                for x in sorted(os.listdir(abs_(rel))):
                    x = nfc(x)
                    if x in IGNORAR or x.startswith("."):
                        continue
                    if os.path.isdir(abs_(f"{rel}/{x}")):
                        I["bloqueos"].append(f"{n}/ contiene la carpeta {x}/: resolver a mano")
                    else:
                        I["ac_archivos"].append(x)
            else:
                I["otros"].append(n + "/")
        elif ext == ".md":
            with open(abs_(rel), encoding="utf-8") as fp:
                cab = fp.read(2000)
            if re.search(r"^tipo:\s*[\"']?clase[\"']?\s*$", cab, re.M) and I["apunte"] is None:
                I["apunte"] = n
            elif re.search(r"^tipo:\s*[\"']?laminas-clase[\"']?\s*$", cab, re.M):
                I["nota_lam"].append(n)
            elif not cab.strip() and n.endswith(f"{SUFIJO_NOTA}.md"):   # nota de láminas que quedó en 0 bytes
                I["bloqueos"].append(f"la nota de láminas «{n}» está vacía (0 bytes): recuperarla con "
                                     "`obsidian history:restore` o desde git antes de seguir")
                I["otras_md"].append(n)
            else:
                I["otras_md"].append(n)
        elif ext == ".mp4":
            I["mp4"].append(n)
        elif ext == ".mp3":
            I["mp3"].append(n)
        elif ext in (".m4a", ".wav", ".mov", ".mkv", ".webm"):
            I["audio_otro"].append(n)
        elif ext == ".zip":
            I["zips"].append(n)
        elif ext == ".pdf":
            if (creador_pdf(abs_(rel)) or "").startswith("laminas_") or "laminas_video.py" in (creador_pdf(abs_(rel)) or ""):
                # el PDF que `laminas_video.py --pdf-desde` regenera de la nota («<clase> (láminas).pdf») no es el del video
                (I["pdf_regen"] if n.endswith(f"{SUFIJO_NOTA}.pdf") else I["pdf_video"]).append(n)
            elif n in marcadas or ARTICULO.match(n):
                I["lecturas"].append(n)
            else:
                I["candidatos"].append(n)
        elif ext in DOCUMENTOS:
            I["lecturas"].append(n)
        else:
            I["otros"].append(n)
    # PDF de láminas originales: el elegido, el único candidato o el que su ficha clasifica como docente
    cand = I["candidatos"]
    if laminas_elegido:
        el = nfc(os.path.basename(laminas_elegido))
        if el not in cand + I["lecturas"]:
            I["bloqueos"].append(f"--laminas {el}: no es un PDF de la carpeta")
        else:
            I["pdf_lam"] = [el]
    elif len(cand) == 1:
        I["pdf_lam"] = cand[:]
    elif len(cand) > 1:
        doc = [c for c in cand if fichas().get((carpeta, c), ("", ""))[1] == "docente"]
        if len(doc) == 1:
            I["pdf_lam"] = doc
        else:
            I["bloqueos"].append("más de un PDF puede ser el de las láminas (" + ", ".join(cand) + "): elegir con --laminas")
    for c in cand:
        if c not in I["pdf_lam"]:
            I["lecturas"].append(c)
    I["lecturas"] = [x for x in I["lecturas"] if x not in I["pdf_lam"]]
    for x in I["ac_archivos"]:
        if x in I["material"] or x in I["lecturas"]:
            I["bloqueos"].append(f"{x} está en {I['ac']}/ y también en la carpeta o en «{MATERIAL}/»: comparar y dejar uno")
    if len(I["mp4"]) > 1:
        I["bloqueos"].append(f"{len(I['mp4'])} videos en la carpeta: una carpeta por clase (separarlos a mano)")
    if len(I["mp3"]) > 1:
        I["bloqueos"].append(f"{len(I['mp3'])} mp3 en la carpeta: dejar uno solo")
    if len(I["pdf_video"]) > 1:
        I["bloqueos"].append(f"{len(I['pdf_video'])} PDF generados del video: dejar uno solo")
    if len(I["nota_lam"]) > 1:
        I["bloqueos"].append(f"{len(I['nota_lam'])} notas de láminas: dejar una sola")
    if set(I["dirs"]) == {"Adjuntos", LAMINAS}:
        I["bloqueos"].append("existen Adjuntos/ y Láminas/ a la vez: unirlas a mano")
    if I["apunte"] and os.path.splitext(I["apunte"])[0] != nombre:
        I["avisos"].append(f"el apunte se llama «{I['apunte']}» y la carpeta «{nombre}»: los archivos toman el nombre de la carpeta")
    if not re.match(r"^\d+[a-z]?\. ", nombre):
        I["avisos"].append("la carpeta no empieza con «N. »: el nombre de los archivos no llevará el número de la clase")
    return I


def _op_mover(src, dst):
    """Operación para llevar `src` a `dst` (rutas relativas al vault). Si `dst` ya existe y no es el mismo archivo
    (el renombre que solo cambia mayúsculas sí lo es), no se puede mover: con el mismo SHA-256 es una copia exacta
    («duplicado»: `src` va a la papelera) y con otro contenido es un «choque» que bloquea."""
    if os.path.exists(abs_(dst)) and not os.path.samefile(abs_(src), abs_(dst)):
        return ("duplicado" if _sha(abs_(src)) == _sha(abs_(dst)) else "choque", src, dst)
    return ("mover", src, dst)


def plan(I):
    """Operaciones de `ordenar`: [(tipo, origen, destino)], rutas relativas al vault."""
    c, n, ops = I["carpeta"], I["nombre"], []

    def mv(a, b):
        if a != b:
            ops.append(_op_mover(f"{c}/{a}", f"{c}/{b}"))
    if len(I["mp4"]) == 1:
        mv(I["mp4"][0], f"{n}.mp4")
    if len(I["mp3"]) == 1:
        mv(I["mp3"][0], f"{n}.mp3")
    if len(I["pdf_lam"]) == 1:
        mv(I["pdf_lam"][0], f"{n}.pdf")
    if len(I["pdf_video"]) == 1:
        mv(I["pdf_video"][0], f"{n}{SUFIJO_VIDEO}.pdf")
    if len(I["nota_lam"]) == 1:
        mv(I["nota_lam"][0], f"{n}{SUFIJO_NOTA}.md")
    if len(I["pdf_regen"]) == 1:
        mv(I["pdf_regen"][0], f"{n}{SUFIJO_NOTA}.pdf")
    for x in I["lecturas"]:
        ops.append(_op_mover(f"{c}/{x}", f"{c}/{MATERIAL}/{x}"))
    for x in I["ac_archivos"]:
        ops.append(_op_mover(f"{c}/{I['ac']}/{x}", f"{c}/{MATERIAL}/{x}"))
    if I["ac"]:
        ops.append(("vaciar", f"{c}/{I['ac']}", None))
    if I["dirs"] == ["Adjuntos"]:
        ops.append(("carpeta", f"{c}/Adjuntos", f"{c}/{LAMINAS}"))
    for z in I["zips"]:
        ops.append(("zip", f"{c}/{z}", None))
    return ops


def revisar_zip(I, z):
    """¿Cada archivo del zip ya está en la carpeta o en Material complementario (mismo tamaño y CRC)?"""
    presentes, faltan = 0, []
    lugares = [abs_(I["carpeta"]), abs_(f"{I['carpeta']}/{MATERIAL}")]
    with zipfile.ZipFile(abs_(z)) as zf:
        for info in zf.infolist():
            base = nfc(os.path.basename(info.filename))
            if info.is_dir() or not base or "__MACOSX" in info.filename or base.startswith("."):
                continue
            ok = False
            for d in lugares:
                if not os.path.isdir(d):
                    continue
                for cand in os.listdir(d):
                    p = os.path.join(d, cand)
                    if os.path.isfile(p) and os.path.getsize(p) == info.file_size:
                        crc = 0
                        with open(p, "rb") as fp:
                            for bloque in iter(lambda: fp.read(1 << 20), b""):
                                crc = zlib.crc32(bloque, crc)
                        if crc == info.CRC:
                            ok = True
                            break
                if ok:
                    break
            if ok:
                presentes += 1
            else:
                faltan.append(base)
    return presentes, faltan


def describir(I, sin_laminas=False, control=False, completo=False, sin_grabacion=False):
    """Imprime el inventario y devuelve (cumple, pendientes de audio, pendientes de video).

    sin_laminas: la clase no muestra láminas (videollamada, webinar). Se deduce también cuando el video ya está en
    H.265 y no hay PDF: `video` solo comprime un video sin PDF de láminas si se le pasó --sin-laminas."""
    c, n = I["carpeta"], I["nombre"]
    print(f"== {c}")
    print(f"   Apunte: {I['apunte'] or 'sin apunte de clase'}" + (f" · otras notas: {', '.join(I['otras_md'])}" if I["otras_md"] else ""))
    pend = 0
    # video
    v_pend = False
    sin_grab = sin_grabacion and not I["mp4"] and not I["mp3"]
    if sin_grab:
        print("   Grabación: ninguna · clase sin grabación (marcada: solo documentos o láminas)")
    elif not I["mp4"]:
        print("   Video: ninguno (clase solo con audio)" if I["mp3"] else "   Video: no hay mp4")
    for x in I["mp4"]:
        s = sondear(abs_(f"{c}/{x}")) or {"dur": 0, "kbps": 0, "v": None, "a": None}
        cod = (s["v"] or {}).get("codec_name", "?")
        est = compresion(s)
        v_pend = est == "pendiente"
        print(f"   Video: {x} ({mb(os.path.getsize(abs_(f'{c}/{x}')))}, {cod}, {mmss(s['dur'])}, {s['kbps']} kbps)"
              + ("" if x == f"{n}.mp4" else f" → «{n}.mp4»")
              + {"pendiente": " · comprimir", "hevc": " · ya en H.265",
                 "no aplica": f" · no se comprime (< {KBPS_SIN_COMPRESION} kbps: no ahorra)"}[est])
    # audio
    a_pend = False
    for x in I["mp3"]:
        s = sondear(abs_(f"{c}/{x}")) or {"dur": 0, "kbps": 0, "a": None}
        ch = (s["a"] or {}).get("channels", 0)
        a_pend = not (ch == 1 and s["kbps"] <= 96)
        print(f"   Audio: {x} ({mb(os.path.getsize(abs_(f'{c}/{x}')))}, {s['kbps']} kbps, {ch} canal(es))"
              + ("" if x == f"{n}.mp3" else f" → «{n}.mp3»") + (" · comprimir" if a_pend else " · ya comprimido"))
    if not I["mp3"] and not sin_grab:
        a_pend = bool(I["mp4"])
        print("   Audio: no hay mp3" + (" · se saca del mp4 (`audio`)" if I["mp4"] else
                                       " · ni video: si es una clase sin grabación, `estado_clases.py marcar … --sin-grabacion`"))
    # láminas
    for x in I["pdf_lam"]:
        print(f"   Láminas (PDF del curso): {x}" + ("" if x == f"{n}.pdf" else f" → «{n}.pdf»"))
    for x in I["pdf_video"]:
        print(f"   Láminas (generadas del video): {x}" + ("" if x == f"{n}{SUFIJO_VIDEO}.pdf" else f" → «{n}{SUFIJO_VIDEO}.pdf»"))
    for x in I["nota_lam"]:
        print(f"   Láminas (nota con WebP y OCR, generada del video): {x}" + ("" if x == f"{n}{SUFIJO_NOTA}.md" else f" → «{n}{SUFIJO_NOTA}.md»"))
    for x in I["pdf_regen"]:
        print(f"   PDF de láminas regenerado desde la nota: {x}" + ("" if x == f"{n}{SUFIJO_NOTA}.pdf" else f" → «{n}{SUFIJO_NOTA}.pdf»"))
    sin_pdf = not I["pdf_lam"] and not I["pdf_video"] and not I["nota_lam"]
    solo_audio = sin_pdf and not I["mp4"]        # sin video no hay de dónde sacar láminas
    sin_lam = solo_audio or (sin_pdf and bool(I["mp4"]) and (sin_laminas or not v_pend))
    if solo_audio:
        print("   Láminas: ninguna · " + ("clase sin grabación" if sin_grab else
                                        "clase solo con audio (sin video ni PDF)" if I["mp3"] else "sin video, audio ni PDF"))
    elif sin_lam:
        print("   Láminas: ninguna · se da por «sin láminas»" + ("" if sin_laminas else
              f" porque el video ya no se comprime (está en H.265 o bajo {KBPS_SIN_COMPRESION} kbps) y no hay PDF; NO se comprobó que el video no las muestre: mirar un mosaico "
              "de fotogramas (en un curso, 5 de 5 videos así sí las mostraban)"))
    elif sin_pdf:
        print("   Láminas: sin PDF · si el video las muestra, generarlas con laminas_video.py ANTES de comprimir el video"
              " (o --sin-laminas si no las muestra)")
    # calidad de las láminas (2026-11-09): CUMPLE no basta con que el PDF exista; ver `calidad_pdf`
    calidad = []
    for x in I["pdf_lam"] + I["pdf_video"]:
        bl, av = calidad_pdf(abs_(f"{c}/{x}"), x in I["pdf_video"])
        for t in av:
            print(f"   AVISO: «{x}»: {t}")
        for t in bl:
            print(f"   CALIDAD: «{x}»: {t}")
        calidad += bl
    for x in I["nota_lam"]:
        bl, av = calidad_nota(c, x)
        for t in av:
            print(f"   AVISO: «{x}»: {t}")
        for t in bl:
            print(f"   CALIDAD: «{x}»: {t}")
        calidad += bl
        if control and not bl:
            inf = control_laminas(c, completo)
            if inf is None:
                print("   AVISO: el control automático de láminas no corrió; no cuenta como CUMPLE")
            else:
                acept = fallas_aceptadas(c, x)
                for t in imprimir_control(inf):
                    if t.split(":", 1)[0] in acept:
                        print(f"   (FALLA aceptado en el sello de «{x}»: {t.split(':', 1)[0]})")
                    else:
                        calidad.append("control de láminas en FALLA: " + t)
    if I["nota_lam"] and I["pdf_video"]:
        t = ("hay PDF del video y nota de láminas: dejar solo la nota (el PDF va a la papelera cuando `laminas_video.py --comprobar` "
             "coincida con la nota)")
        print(f"   CALIDAD: {t}")
        calidad.append(t)
    # transcripción (informativa: no cambia CUMPLE; la hace `procesar-clase`)
    if (I["mp3"] or I["mp4"]) and not os.path.exists(abs_(f"Adjuntos/Transcripciones de clases/{n} Transcripción.md")):
        print("   AVISO: sin transcripción en Adjuntos/Transcripciones de clases/ (pendiente de `procesar-clase`; CUMPLE no la exige)")
    # recortes
    if "Adjuntos" in I["dirs"]:
        k = len([x for x in os.listdir(abs_(f"{c}/Adjuntos")) if not x.startswith(".")])
        print(f"   Recortes: Adjuntos/ ({k} archivos) → «{LAMINAS}/»")
    elif LAMINAS in I["dirs"]:
        k = len([x for x in os.listdir(abs_(f"{c}/{LAMINAS}")) if not x.startswith(".")])
        print(f"   Recortes: {LAMINAS}/ ({k} archivos)")
    # material
    if I["lecturas"]:
        print(f"   A «{MATERIAL}/» ({len(I['lecturas'])}): " + "; ".join(I["lecturas"]))
    if I["ac"]:
        print(f"   Carpeta {I['ac']}/ (lecturas ya extraídas): {len(I['ac_archivos'])} archivo(s) → «{MATERIAL}/» y la carpeta se elimina")
    if I["material"]:
        print(f"   Ya en «{MATERIAL}/»: {len(I['material'])} archivo(s)")
    for z in I["zips"]:
        p, f = revisar_zip(I, f"{c}/{z}")
        print(f"   Zip: {z}: {p} archivo(s) ya están en la carpeta"
              + (f"; FALTAN {len(f)}: {', '.join(f)} (extraerlos a «{MATERIAL}/» antes)" if f else " → a la papelera"))
    movidos = {os.path.basename(o[1]) for o in plan(I) if o[0] == "mover"}
    fi = [x for x in movidos if (c, x) in fichas()]
    if fi:
        print(f"   Fichas de PDF que `ordenar` actualiza: {len(fi)}")
    if I["codigo"]:
        print("   codigo/ (herramienta que generó el curso): fuera del estándar → a la papelera con `codigo --ejecutar`, "
              "cuando lo demás cumpla")
    if I["otros"]:
        print("   Sin regla (decidir a mano): " + "; ".join(I["otros"] + I["audio_otro"]))
    for a in I["avisos"]:
        print(f"   AVISO: {a}")
    nf = fichas_desfasadas(c)
    if nf:
        print(f"   AVISO: {nf} ficha(s) de PDF con `archivo` o `carpeta` desactualizados (`carpeta_clase.py fichas \"{c}\"`)")
    pd = posibles_duplicados(c)
    if pd:
        print(f"   AVISO: posible duplicado de «{pd[0]}» ({pd[1]} de {pd[2]} documentos con el mismo tamaño): comprobar con "
              f"`carpeta_clase.py duplicado \"{c}\" \"{pd[0]}\"` antes de ordenar o comprimir")
    for b in I["bloqueos"]:
        print(f"   BLOQUEO: {b}")
    enl = normalizar_enlaces(c, n)
    for nota, k in enl:
        print(f"   Enlaces: {k} en «{os.path.basename(nota)}» sin la ruta del estándar (los corrige `ordenar`)")
    ops = plan(I)
    pend = len(ops) + len(enl) + int(a_pend) + int(v_pend) + int(I["codigo"])
    cumple = (not pend and not I["bloqueos"] and (bool(I["mp3"]) or sin_grab) and (bool(I["pdf_lam"] or I["pdf_video"] or I["nota_lam"]) or sin_lam)
              and not I["otros"] and not calidad)
    print("   Estado: " + ("CUMPLE" if cumple else "BLOQUEADO" if I["bloqueos"] else
                         f"NO CUMPLE ({len(ops)} renombre(s) o movimiento(s)"
                         + (", comprimir audio" if a_pend else "") + (", comprimir video" if v_pend else "")
                         + (", quitar codigo/" if I["codigo"] else "")
                         + (f", {len(calidad)} defecto(s) o falta de revisión en las láminas" if calidad else "") + ")"))
    return cumple, a_pend, v_pend


# ---------------------------------------------------------------- comandos
def marcas_clase():
    """{carpeta: {"sin_grabacion", "sin_laminas"}} guardadas en las fichas de clase (estado_clases.py marcar)."""
    try:
        sp = importlib.util.spec_from_file_location("estado_clases", abs_(ESTADO))
        ec = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(ec)
        return ec.marcas_de_fichas()
    except Exception:
        return {}


def cmd_revisar(carpetas, lecturas=(), sin_laminas=False, control=True, completo=False, sin_grabacion=False, leer_marcas=True):
    todas = True
    marcas = marcas_clase() if leer_marcas else {}
    for c in carpetas:
        m = marcas.get(nfc(c.rstrip("/")), set())
        if m:
            print(f"   (marcas de la ficha: {', '.join(sorted(m))})")
        cumple, _, _ = describir(inventario(c, None, lecturas), sin_laminas or "sin_laminas" in m, control, completo,
                                 sin_grabacion or "sin_grabacion" in m)
        todas &= cumple
        print()
    sys.exit(0 if todas else 1)


def cmd_ordenar(carpeta, laminas, ejecutar, lecturas=(), sin_laminas=False):
    I = inventario(carpeta, laminas, lecturas)
    describir(I, sin_laminas)
    if I["bloqueos"]:
        sys.exit("\nBloqueado: resolver lo anterior antes de ordenar.")
    ops = plan(I)
    choques = [(a, b) for t, a, b in ops if t == "choque"]
    if choques:
        for a, b in choques:
            print(f"   ✗ {a}\n       → {b} ya existe con otro contenido")
        sys.exit("\nBloqueado: el destino ya existe con otro contenido (no es copia exacta); decidir a mano cuál queda.")
    enl = normalizar_enlaces(I["carpeta"], I["nombre"])
    if not ops and enl and ejecutar:
        for nota, n in normalizar_enlaces(I["carpeta"], I["nombre"], escribir=True):
            print(f"   ✓ {n} enlace(s) con la ruta del estándar en {os.path.basename(nota)}")
        return
    print("\nPlan:" if ops or enl else "\nNada que ordenar.")
    for t, a, b in ops:
        if t == "duplicado":
            print(f"   duplicado {a}\n            copia exacta (SHA-256) de {b}: a la papelera")
        else:
            print(f"   {t:8} {a}" + (f"\n            → {b}" if b else ""))
    if not ejecutar or not ops:
        if ops:
            print("\n(Simulación: agregar --ejecutar para aplicarlo.)")
        return
    antes = sin_resolver()
    movidos = []
    for t, a, b in ops:
        if t == "mover":
            if os.path.dirname(b) != os.path.dirname(a):
                os.makedirs(abs_(os.path.dirname(b)), exist_ok=True)
            mover(a, b)
            movidos.append((a, b))
            print(f"   ✓ {os.path.basename(a)} → {b.removeprefix(I['carpeta'] + '/')}")
        elif t == "duplicado":
            # `papelera` repite la comprobación y deja las fichas de PDF apuntando a la copia; si no puede (una ficha con
            # `apunte` o `referenciado_en` en las dos), avisa y el resto del orden sigue
            try:
                cmd_papelera(a, b, True)
            except SystemExit as e:
                print(f"   ✗ {os.path.basename(a)} queda en la carpeta: {e}")
        elif t == "carpeta":
            renombrar_carpeta(a, b)
            print(f"   ✓ {os.path.basename(a)}/ → {os.path.basename(b)}/")
    # fichas de los PDF movidos (después de los movimientos, cuando Obsidian ya actualizó sus enlaces)
    for a, b in movidos:
        k = (os.path.dirname(a), os.path.basename(a))
        if k in fichas():
            f = actualizar_ficha(fichas()[k][0], a, b)
            print(f"   ✓ ficha {os.path.basename(f)}")
    for f in reparar_fichas(I["carpeta"]):
        print(f"   ✓ ficha reconciliada {f}")
    for t, a, _ in ops:
        if t == "vaciar":
            resto = [x for x in os.listdir(abs_(a)) if x not in IGNORAR and not x.startswith(".")]
            if resto:
                print(f"   ✗ {os.path.basename(a)}/ queda: tiene {', '.join(resto)}")
            else:      # a la papelera de Obsidian, no borrada: OneDrive restauraba lo borrado directo (2026-12-21)
                a_papelera(a)
                print(f"   ✓ {os.path.basename(a)}/ vacía, a la papelera")
        if t == "zip":
            p, f = revisar_zip(I, a)
            if f:
                print(f"   ✗ {os.path.basename(a)} queda: faltan {', '.join(f)}")
            else:
                a_papelera(a)
                print(f"   ✓ {os.path.basename(a)} a la papelera ({p} archivo(s) ya estaban en la carpeta)")
    for nota, n in normalizar_enlaces(I["carpeta"], I["nombre"], escribir=True):
        print(f"   ✓ {n} enlace(s) con la ruta del estándar en {os.path.basename(nota)}")
    despues = sin_resolver()
    print(f"\nEnlaces sin resolver en el vault: {antes} antes, {despues} después"
          + ("  ← REVISAR: aumentaron" if None not in (antes, despues) and despues > antes else ""))
    print()
    describir(inventario(carpeta))


def cmd_agrupar(curso, mapa_json, ejecutar):
    curso = nfc(curso.rstrip("/"))
    if not os.path.isdir(abs_(curso)):
        sys.exit(f"no existe la carpeta {curso}")
    with open(mapa_json, encoding="utf-8") as fp:
        clases = json.load(fp)
    ops, problemas, usados = [], [], set()
    for c in clases:
        n = nfc(c["nombre"])
        pares = [(c[e], f"{curso}/{n}/{n}.{e}") for e in ("mp4", "mp3", "pdf") if c.get(e)]
        pares += [(x, f"{curso}/{n}/{MATERIAL}/{os.path.basename(x)}") for x in c.get("material", [])]
        for origen, dst in pares:
            src, dst = nfc(f"{curso}/{origen}"), nfc(dst)
            if not os.path.exists(abs_(src)):
                problemas.append(f"no existe {src}")
            elif src in usados:
                problemas.append(f"{src} está en dos clases")
            elif os.path.exists(abs_(dst)) or any(o[2] == dst for o in ops):
                problemas.append(f"el destino ya existe: {dst}")
            usados.add(src)
            ops.append((n, src, dst))
    previstas = {o[0] for o in ops}
    print(f"== {curso}: {len(previstas)} clase(s), {len(ops)} archivo(s)")
    actual = None
    for n, src, dst in ops:
        if n != actual:
            print(f"\n   {n}/")
            actual = n
        print(f"      {src.removeprefix(curso + '/')}\n         → {dst.removeprefix(f'{curso}/{n}/')}")
    for q in problemas:
        print(f"   BLOQUEO: {q}")
    if problemas:
        sys.exit("\nBloqueado: resolver lo anterior antes de agrupar.")
    if not ejecutar:
        print("\n(Simulación: agregar --ejecutar para aplicarlo.)")
        return
    snapshot = dict(fichas())
    antes = sin_resolver()
    movidos = []
    for n, src, dst in ops:
        os.makedirs(abs_(os.path.dirname(dst)), exist_ok=True)
        mover(src, dst)
        movidos.append((src, dst))
        print(f"   ✓ {os.path.basename(src)} → {dst.removeprefix(curso + '/')}", flush=True)
    for a, b in movidos:
        k = (os.path.dirname(a), os.path.basename(a))
        if k in snapshot:
            f = actualizar_ficha(snapshot[k][0], a, b)
            print(f"   ✓ ficha {os.path.basename(f)}")
    for f in reparar_fichas(curso):
        print(f"   ✓ ficha reconciliada {f}")
    for d in sorted({os.path.dirname(a) for a, _ in movidos}, key=len, reverse=True):
        if os.path.isdir(abs_(d)):
            resto = [x for x in os.listdir(abs_(d)) if x not in IGNORAR and not x.startswith(".")]
            if resto:
                print(f"   (queda {d.removeprefix(curso + '/')}/ con {len(resto)} archivo(s))")
            else:      # a la papelera de Obsidian, no borrada: OneDrive restauraba lo borrado directo (2026-12-21)
                a_papelera(d)
                print(f"   ✓ {d.removeprefix(curso + '/')}/ vacía, a la papelera")
    reg = f"00 Sistema/Registros/Renombre de PDF/{datetime.date.today()} Agrupar {os.path.basename(curso)}.md"
    lineas = ["---", "tipo: registro", f"fecha: {datetime.date.today()}", f'carpeta: "{curso}"', f"archivos: {len(movidos)}",
              "---", "", f"# Registro: clases agrupadas en {os.path.basename(curso)}", "",
              "Cada clase pasó de un archivo por tipo (Audios/, Clases Grabadas/, Clases/, Apuntes/) a su carpeta, con el "
              "estándar de [[00 Sistema/Procedimientos/Procedimiento carpeta de clase|Procedimiento carpeta de clase]]. "
              "Los nombres originales se conservan aquí.", "", "| Nombre original | Ahora |", "|---|---|"]
    lineas += [f"| `{a.removeprefix(curso + '/')}` | `{b.removeprefix(curso + '/')}` |" for a, b in movidos]
    with open(abs_(reg), "w", encoding="utf-8") as fp:
        fp.write("\n".join(lineas) + "\n")
    print(f"   ✓ registro {reg}")
    despues = sin_resolver()
    print(f"\nEnlaces sin resolver en el vault: {antes} antes, {despues} después"
          + ("  ← REVISAR: aumentaron" if None not in (antes, despues) and despues > antes else ""))


def sin_resolver():
    try:
        return len([l for l in obsidian("unresolved", timeout=300).splitlines() if l.strip()])
    except Exception as e:                       # Obsidian reindexando: no detiene el script
        print(f"   (no se pudo contar los enlaces sin resolver: {e}; repetir con `obsidian unresolved`)")
        return None


def normalizar_enlaces(carpeta, nombre, escribir=False):
    """Al mover, Obsidian escribe el enlace más corto. Devuelve [(nota, cambios)] para dejar:
    - en el apunte, las imágenes como `Láminas/NN.webp` (lo piden la plantilla y laminas.py apunte, que resuelve
      la ruta desde la carpeta de la nota);
    - en la transcripción, `audio` y el reproductor con la ruta completa del mp3 (vocabulario);
    - en la nota de flashcards de la clase (`Adjuntos/Flashcards/N. Nombre Flashcards.md`), las imágenes con la ruta
      completa en `Láminas/` (flashcards.py busca las imágenes en Adjuntos/ o por ruta desde la raíz del vault).
    Con escribir=True aplica los cambios."""
    res = []
    lam = abs_(f"{carpeta}/{LAMINAS}")
    nombres = set(nfc(x) for x in os.listdir(lam)) if os.path.isdir(lam) else set()
    apunte = f"{carpeta}/{nombre}.md"
    if os.path.isfile(abs_(apunte)) and nombres:
        t = open(abs_(apunte), encoding="utf-8").read()

        def img(m):
            dest = m.group(2)
            base = nfc(os.path.basename(dest.replace("%20", " ")))
            if base in nombres and dest != f"{LAMINAS}/{base}":
                return f"{m.group(1)}{LAMINAS}/{base})"
            return m.group(0)
        t2 = re.sub(r"(!\[[^\]]*\]\()([^)\s]+\.(?:webp|png|jpe?g))\)", img, t)
        n = sum(1 for a, b in zip(t.splitlines(), t2.splitlines()) if a != b)
        if n:
            res.append((apunte, n))
            if escribir:
                open(abs_(apunte), "w", encoding="utf-8").write(t2)
    fc = f"Adjuntos/Flashcards/{nombre} Flashcards.md"
    if os.path.isfile(abs_(fc)) and nombres:
        t = open(abs_(fc), encoding="utf-8").read()

        def img_fc(m):
            base = nfc(os.path.basename(m.group(1)))
            completa = f"{carpeta}/{LAMINAS}/{base}"
            if base in nombres and m.group(1) != completa:
                return f"![[{completa}{m.group(2)}]]"
            return m.group(0)
        t2 = re.sub(r"!\[\[([^\]|]+\.(?:webp|png|jpe?g))((?:\|[^\]]*)?)\]\]", img_fc, t)
        if t2 != t:
            res.append((fc, sum(1 for a, b in zip(t.splitlines(), t2.splitlines()) if a != b)))
            if escribir:
                open(abs_(fc), "w", encoding="utf-8").write(t2)
    mp3 = f"{carpeta}/{nombre}.mp3"
    tr = f"Adjuntos/Transcripciones de clases/{nombre} Transcripción.md"
    if os.path.isfile(abs_(tr)) and os.path.isfile(abs_(mp3)):
        t = open(abs_(tr), encoding="utf-8").read()
        # el enlace corto o con ruta al mp3 o, si la clase no tenía mp3, al mp4 (la transcripción pasa a apuntar al mp3)
        corto = r"(?:[^\]|]*/)?" + re.escape(nombre) + r"\.(?:mp3|mp4)"
        t2 = re.sub(r'^audio: "?\[\[' + corto + r'\]\]"?$', lambda _m: f'audio: "[[{mp3}]]"', t, count=1, flags=re.M)
        t2 = re.sub(r"^!\[\[" + corto + r"\]\]$", lambda _m: f"![[{mp3}]]", t2, count=1, flags=re.M)
        if t2 != t:
            res.append((tr, sum(1 for a, b in zip(t.splitlines(), t2.splitlines()) if a != b)))
            if escribir:
                open(abs_(tr), "w", encoding="utf-8").write(t2)
    return res


def reemplazar(rel, nuevo):
    """Manda el original a la papelera y deja el archivo nuevo con el mismo nombre."""
    if os.path.exists(abs_(rel)):
        a_papelera(rel)
    shutil.move(nuevo, abs_(rel))


def cmd_audio(carpetas):
    fallas = 0
    for c in carpetas:
        I = inventario(c)
        n, rel = I["nombre"], f"{I['carpeta']}/{I['nombre']}.mp3"
        print(f"== {I['carpeta']}")
        if I["mp3"] and I["mp3"] != [f"{n}.mp3"] or I["mp4"] and I["mp4"] != [f"{n}.mp4"]:
            print("   ✗ los nombres no son los del estándar: ejecutar antes `ordenar --ejecutar`")
            fallas += 1
            continue
        if I["mp3"]:
            s = sondear(abs_(rel))
            if s and (s["a"] or {}).get("channels") == 1 and s["kbps"] <= 96:
                print(f"   = {n}.mp3 ya comprimido ({s['kbps']} kbps mono)")
                continue
            fuente = rel
        elif I["mp4"]:
            fuente = f"{I['carpeta']}/{n}.mp4"
        else:
            print("   ✗ no hay mp3 ni mp4")
            fallas += 1
            continue
        tmp = tempfile.mkdtemp(prefix="carpeta_clase_")
        out = os.path.join(tmp, f"{n}.mp3")
        s0 = sondear(abs_(fuente))
        filtro = []
        if fuente.endswith(".mp4") and s0:
            # el audio de un mp4 armado con segmentos (curso A) trae marcas de tiempo solapadas y termina antes que
            # el video: sin esto el mp3 pierde minutos, y con esto queda alineado con el video (silencio al final)
            filtro = ["-af", "aresample=async=1:first_pts=0,apad", "-t", f"{s0['dur']:.3f}"]
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", abs_(fuente), "-vn", *filtro, *MP3, out])
        s1 = sondear(out) if os.path.exists(out) else None
        if r.returncode or not s1 or not s0 or abs(s1["dur"] - s0["dur"]) > 0.5:
            print(f"   ✗ falló la codificación o la duración no coincide ({s0 and mmss(s0['dur'])} vs {s1 and mmss(s1['dur'])}); queda en {tmp}")
            fallas += 1
            continue
        antes = os.path.getsize(abs_(rel)) if I["mp3"] else 0
        reemplazar(rel, out)
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"   ✓ {n}.mp3: " + (f"{mb(antes)} → " if antes else f"sacado de {os.path.basename(fuente)}: ")
              + f"{mb(os.path.getsize(abs_(rel)))}, {mmss(s1['dur'])} (duración igual ±0,5 s)"
              + ("; el original, a la papelera" if antes else ""))
        for nota, k in normalizar_enlaces(I["carpeta"], I["nombre"], escribir=True):
            print(f"   ✓ {k} enlace(s) con la ruta del estándar en {os.path.basename(nota)}")
    sys.exit(1 if fallas else 0)


def ssim(nuevo, orig, dur):
    vals = []
    for f in (0.15, 0.5, 0.85):
        t = f"{max(0, dur * f - 10):.1f}"
        r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-ss", t, "-t", "20", "-i", nuevo, "-ss", t, "-t", "20",
                            "-i", orig, "-lavfi", "[0:v]format=yuv420p[a];[1:v]format=yuv420p[b];[a][b]ssim",
                            "-f", "null", "-"], capture_output=True, text=True)
        m = re.findall(r"All:([\d.]+)", r.stderr)
        vals.append(float(m[-1]) if m else 0.0)
    return vals


def tamano_dir(rel):
    t = 0
    for raiz, _, archivos in os.walk(abs_(rel)):
        for f in archivos:
            try:
                t += os.path.getsize(os.path.join(raiz, f))
            except OSError:
                pass
    return t


def cmd_codigo(carpetas, sin_laminas, ejecutar):
    """Manda `codigo/` a la papelera si el resto de la clase ya cumple el estándar."""
    fallas = 0
    for c in carpetas:
        I = inventario(c)
        n, rel = I["nombre"], f"{I['carpeta']}/codigo"
        print(f"== {I['carpeta']}", flush=True)
        if not I["codigo"]:
            print("   = no tiene codigo/")
            continue
        motivos = []
        if I["mp4"] != [f"{n}.mp4"] or (sondear(abs_(f"{I['carpeta']}/{n}.mp4")) or {}).get("v", {}).get("codec_name") != "hevc":
            motivos.append("el video no es «<nombre>.mp4» en H.265")
        if I["mp3"] != [f"{n}.mp3"]:
            motivos.append("falta el mp3 con el nombre de la clase")
        if not I["pdf_lam"] and not I["pdf_video"] and not I["nota_lam"] and not sin_laminas:
            motivos.append("falta el PDF de láminas (o --sin-laminas)")
        if plan(I) or normalizar_enlaces(I["carpeta"], I["nombre"]):
            motivos.append("quedan renombres o movimientos por ordenar")
        seg = f"{rel}/video_segments"
        if os.path.isdir(abs_(seg)) and not motivos:
            suma, ilegibles = 0.0, []
            for x in sorted(os.listdir(abs_(seg))):
                if x.lower().endswith(".mp4"):
                    d = sondear(abs_(f"{seg}/{x}"))
                    if d and d["dur"] > 0:
                        suma += d["dur"]
                    else:
                        ilegibles.append(x)
            dur = sondear(abs_(f"{I['carpeta']}/{n}.mp4"))["dur"]
            if ilegibles:
                motivos.append(f"segmentos ilegibles ({', '.join(ilegibles)}): puede que el mp4 no tenga todo el contenido")
            elif abs(suma - dur) > 3:
                motivos.append(f"los segmentos suman {mmss(suma)} y el mp4 dura {mmss(dur)}")
        if motivos:
            print("   ✗ no se toca codigo/: " + "; ".join(motivos))
            fallas += 1
            continue
        peso = mb(tamano_dir(rel))
        if not ejecutar:
            print(f"   codigo/ ({peso}) iría a la papelera (agregar --ejecutar)")
            continue
        a_papelera(rel)
        print(f"   ✓ codigo/ ({peso}) a la papelera")
    if fallas:
        sys.exit(1)


def cmd_video(carpetas, sin_laminas):
    fallas = 0
    for c in carpetas:
        I = inventario(c)
        n, rel = I["nombre"], f"{I['carpeta']}/{I['nombre']}.mp4"
        print(f"== {I['carpeta']}", flush=True)
        if len(I["mp4"]) == 1 and compresion(sondear(abs_(f"{I['carpeta']}/{I['mp4'][0]}"))) == "no aplica":
            print(f"   = {I['mp4'][0]}: no se comprime (< {KBPS_SIN_COMPRESION} kbps: x265 no lo achica)")
            continue
        if I["mp4"] != [f"{n}.mp4"]:
            print("   ✗ " + ("no hay mp4" if not I["mp4"] else "los nombres no son los del estándar: ejecutar antes `ordenar --ejecutar`"))
            fallas += 1
            continue
        s0 = sondear(abs_(rel))
        if (s0["v"] or {}).get("codec_name") == "hevc":
            print(f"   = {n}.mp4 ya en H.265")
            continue
        if not I["pdf_lam"] and not I["pdf_video"] and not I["nota_lam"] and not sin_laminas:
            print("   ✗ sin PDF de láminas: generarlas antes desde el video original con laminas_video.py "
                  "(o --sin-laminas si el video no muestra láminas)")
            fallas += 1
            continue
        tmp = tempfile.mkdtemp(prefix="carpeta_clase_")
        out = os.path.join(tmp, f"{n}.mp4")
        print(f"   codificando {mmss(s0['dur'])} de video (x265 slow CRF 28)…", flush=True)
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", abs_(rel), "-map", "0:v:0", "-map", "0:a:0?",
                            *X265, *AAC, "-map_metadata", "0", "-movflags", "+faststart", out])
        s1 = sondear(out) if os.path.exists(out) else None
        malas = []
        if r.returncode or not s1:
            malas.append("ffmpeg falló")
        else:
            if abs(s1["dur"] - s0["dur"]) > 0.5:
                malas.append(f"duración {mmss(s1['dur'])} vs {mmss(s0['dur'])}")
            if (s1["v"]["width"], s1["v"]["height"]) != (s0["v"]["width"], s0["v"]["height"]):
                malas.append("cambió la resolución")
            if bool(s1["a"]) != bool(s0["a"]):
                malas.append("se perdió la pista de audio")
            v = ssim(out, abs_(rel), s0["dur"])
            print("   SSIM en 3 tramos de 20 s: " + ", ".join(f"{x:.4f}" for x in v), flush=True)
            if min(v) < SSIM_MIN:
                malas.append(f"SSIM < {SSIM_MIN}")
            for p in I["pdf_video"] + I["nota_lam"]:
                pdf = abs_(f"{I['carpeta']}/{p}")
                rc = subprocess.run(UV_LAMINAS + [abs_("00 Sistema/Scripts/laminas_video.py"), out, "--comprobar", pdf],
                                    capture_output=True, text=True)
                print("   laminas_video.py --comprobar: " + (rc.stdout.strip().splitlines() or ["(sin salida)"])[-1], flush=True)
                if rc.returncode:
                    malas.append("--comprobar no coincide con el video comprimido")
        if malas:
            print(f"   ✗ no se reemplaza ({'; '.join(malas)}). El comprimido queda en {out}")
            fallas += 1
            continue
        if os.path.getsize(out) >= os.path.getsize(abs_(rel)):
            # Un original que ya viene muy comprimido (p. ej. 1 Mbps) no gana nada con x265 CRF 28.
            print(f"   = no se reemplaza: el comprimido ({mb(os.path.getsize(out))}) no es más pequeño que el "
                  f"original ({mb(os.path.getsize(abs_(rel)))}); se conserva el original", flush=True)
            shutil.rmtree(tmp, ignore_errors=True)
            continue
        antes = os.path.getsize(abs_(rel))
        reemplazar(rel, out)
        shutil.rmtree(tmp, ignore_errors=True)
        despues = os.path.getsize(abs_(rel))
        print(f"   ✓ {n}.mp4: {mb(antes)} → {mb(despues)} (−{100 - 100 * despues // antes} %), "
              f"duración {mmss(s1['dur'])}; el original, a la papelera", flush=True)
    sys.exit(1 if fallas else 0)


# ---------------------------------------------------------------- duplicados, papelera y fichas (2026-11-09)
# Origen: el grupo C de la auditoría de una carpeta de clases (8 de 9 carpetas «NO CUMPLE» eran copias de clases ya en
# CUMPLE) y 117 fichas con `archivo`/`carpeta` que ya no existían. Antes se comprobaba con código suelto en /tmp.
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv"}
AUDIO_EXT = {".mp3", ".m4a", ".wav", ".aac"}
SSIM_DUP = 0.99            # mínimo de los 3 tramos de 20 s para dar dos videos por el mismo
CORR_DUP = 0.98            # mínimo de la correlación de audio en 3 tramos de 30 s (mp3 contra m4a dio 0,990–0,992)
TOL_DUR = 0.5              # diferencia de duración que se tolera (s)
MIN_DOC = 100_000          # bytes: los documentos menores no cuentan para «posible duplicado»


@functools.lru_cache(maxsize=None)
def _sha(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _archivos_de(rel):
    ruta = abs_(rel)
    if os.path.isfile(ruta):
        return [ruta]
    out = []
    for raiz, ds, fs in os.walk(ruta):
        ds[:] = [d for d in ds if not d.startswith(".")]
        out += [os.path.join(raiz, f) for f in fs if f not in IGNORAR and not f.startswith(".")]
    return sorted(out)


def _rel(ruta):
    return nfc(os.path.relpath(ruta, RAIZ))


def correlacion_audio(a, b, dur):
    """Correlación de Pearson del audio (mono, 8 kHz) en 3 tramos de 30 s; devuelve las 3."""
    vals = []
    for f in (0.15, 0.5, 0.85):
        t = f"{max(0, dur * f - 15):.1f}"
        xs = []
        for ruta in (a, b):
            r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", t, "-t", "30", "-i", ruta, "-vn", "-ac", "1",
                                "-ar", "8000", "-f", "s16le", "-"], capture_output=True)
            x = array.array("h")
            x.frombytes(r.stdout[:len(r.stdout) // 2 * 2])
            xs.append(x)
        n = min(len(xs[0]), len(xs[1]))
        try:
            vals.append(statistics.correlation(xs[0][:n], xs[1][:n]) if n > 8000 else 0.0)
        except statistics.StatisticsError:
            vals.append(0.0)
    return vals


def _archivos_destino(origen, destino):
    """Archivos de `destino` donde buscar copias de `origen`, sin los del propio origen cuando este está dentro del
    destino (si no, `Clases` daría DUPLICADO contra su carpeta madre, emparejando cada archivo consigo mismo).
    Devuelve (archivos, cuántos se excluyeron)."""
    B = _archivos_de(destino)
    if os.path.isfile(abs_(origen)):
        fuera = [b for b in B if not os.path.samefile(b, abs_(origen))]
    else:
        raiz = nfc(abs_(origen)).rstrip("/") + "/"
        fuera = [b for b in B if not nfc(b).startswith(raiz)]
    return fuera, len(B) - len(fuera)


def comparar_archivos(origen, destino):
    """Busca en `destino` una copia de cada archivo de `origen` (menos los del propio origen, si está dentro del
    destino): mismo SHA-256 (documentos y todo lo de igual tamaño);
    los videos, por duración (±0,5 s) y SSIM ≥ 0,99 en 3 tramos; el audio (o un video contra un audio), por duración y
    correlación ≥ 0,98. Devuelve [(ruta del origen, ruta de la copia o None, cómo se comprobó o por qué no)]."""
    B = _archivos_destino(origen, destino)[0]
    nombres_b = {os.path.basename(b) for b in B}
    por_tam = {}
    for b in B:
        por_tam.setdefault(os.path.getsize(b), []).append(b)
    dur_b = {}

    def dur(p):
        if p not in dur_b:
            s = sondear(p)
            dur_b[p] = s["dur"] if s else 0
        return dur_b[p]

    res = []
    for a in _archivos_de(origen):
        ext = os.path.splitext(a)[1].lower()
        hallado, porque = None, "sin copia en el destino"
        for b in por_tam.get(os.path.getsize(a), []):
            if _sha(a) == _sha(b):
                hallado, porque = b, "SHA-256 idéntico"
                break
        if not hallado and ext in VIDEO_EXT | AUDIO_EXT:
            s = sondear(a)
            da = s["dur"] if s else 0
            for b in B:
                eb = os.path.splitext(b)[1].lower()
                if eb not in VIDEO_EXT | AUDIO_EXT or abs(dur(b) - da) > TOL_DUR:
                    continue
                if ext in VIDEO_EXT and eb in VIDEO_EXT:
                    v = ssim(b, a, da)
                    if min(v) >= SSIM_DUP:
                        hallado, porque = b, f"duración {da:.1f} s y SSIM {min(v):.4f} (mínimo de 3 tramos de 20 s)"
                else:
                    c = correlacion_audio(a, b, da)
                    if min(c) >= CORR_DUP:
                        hallado, porque = b, f"duración {da:.1f} s y correlación de audio {min(c):.3f} (3 tramos de 30 s)"
                if hallado:
                    break
        if not hallado and os.path.basename(a) in nombres_b:
            porque = "hay un archivo con el mismo nombre en el destino pero con otro contenido"
        res.append((a, hallado, porque))
    return res


def cmd_duplicado(origen, destino, detalle=False):
    """Compara `origen` con `destino` (carpetas o archivos). No escribe nada. Devuelve (resultado, es_duplicado)."""
    for x in (origen, destino):
        if not os.path.exists(abs_(x)):
            sys.exit(f"no existe: {x}")
    res = comparar_archivos(origen, destino)
    ok = [(a, b, m) for a, b, m in res if b]
    no = [(a, m) for a, b, m in res if not b]
    propios = _archivos_destino(origen, destino)[1]
    print(f"== {origen}\n   contra {destino}: {len(res)} archivo(s)")
    if propios:
        print(f"   (el origen está dentro del destino: se excluyen del destino sus {propios} archivo(s) propios)")
    for a, b, m in ok if (detalle or len(ok) <= 15) else []:
        print(f"   ✓ {_rel(a)}\n       ← {_rel(b)} · {m}")
    if len(ok) > 15 and not detalle:
        tipos = {}
        for _, _, m in ok:
            k = m.split(" ")[0] + (" idéntico" if m.startswith("SHA") else "")
            tipos[k] = tipos.get(k, 0) + 1
        print(f"   ✓ {len(ok)} con copia (" + ", ".join(f"{v} por {k}" for k, v in tipos.items()) + "); --detalle las lista")
    for a, m in no:
        print(f"   ✗ {_rel(a)} · {m}")
    dup = bool(res) and not no
    print("   Veredicto: " + ("DUPLICADO (todo el contenido tiene copia comprobada en el destino)" if dup else
          "SIN ARCHIVOS" if not res else f"NO ES DUPLICADO: {len(no)} archivo(s) sin copia comprobada"))
    print("   Límite: el SSIM y la correlación se miden en 3 tramos, no en todo el video; la igualdad de duración y de SHA "
          "es lo que cubre el resto.")
    return res, dup


def _ficha_con_enlaces(ficha):
    """True si la ficha tiene `apunte` o `referenciado_en` con contenido (no se puede borrar sin perderlo)."""
    with open(abs_(ficha), encoding="utf-8") as fp:
        t = fp.read(4000)
    ap = re.search(r"^apunte:[ \t]*(.*)$", t, re.M)
    if ap and ap.group(1).strip() not in ("", '""', "[]", "null"):
        return True
    return bool(re.search(r"^referenciado_en:[ \t]*(\n[ \t]*- |\[.+\])", t, re.M))


def cmd_papelera(origen, destino, ejecutar):
    """Manda `origen` a la papelera de Obsidian solo si `cmd_duplicado` lo da por duplicado de `destino`, y deja las
    fichas de PDF apuntando a la copia (o elimina la ficha redundante, si no tiene `apunte` ni `referenciado_en`)."""
    res, dup = cmd_duplicado(origen, destino)
    if not dup:
        sys.exit("\npapelera: no es un duplicado comprobado; no se toca nada")
    mapa = {_rel(a): _rel(b) for a, b, _ in res}
    acciones, choques, por_ruta = [], [], {}
    for n in sorted(os.listdir(abs_(FICHAS))):        # la ruta real de cada ficha: su enlace `pdf:` si existe (las fichas
        if not n.endswith(".md"):                      # desactualizadas tienen `carpeta`/`archivo` viejos), si no, carpeta/archivo
            continue
        link, arch, car = _leer_ficha(n)
        real = link if link and os.path.exists(abs_(link)) else (f"{car}/{arch}" if arch and car else None)
        if real:
            por_ruta[real] = f"{FICHAS}/{nfc(n)}"
    for viejo, ficha in sorted(por_ruta.items()):
        if viejo not in mapa:
            continue
        nuevo = mapa[viejo]
        if nuevo in por_ruta:
            (choques if _ficha_con_enlaces(ficha) else acciones).append(("eliminar", ficha, viejo, nuevo))
        else:
            acciones.append(("apuntar", ficha, viejo, nuevo))
    if choques:
        sys.exit("\npapelera: estas fichas tienen `apunte` o `referenciado_en` y ya hay otra ficha del mismo PDF en el "
                 "destino; unirlas a mano antes:\n   " + "\n   ".join(f[1] for f in choques))
    print("\nPlan:")
    for t, f, v, n in acciones:
        print(f"   ficha {'a eliminar' if t == 'eliminar' else 'a apuntar a la copia'}: {os.path.basename(f)}")
    print(f"   a la papelera: {origen}")
    if not ejecutar:
        print("\n(Simulación: agregar --ejecutar para aplicarlo.)")
        return
    global _FICHAS
    antes = sin_resolver()
    for t, f, v, n in acciones:
        if t == "eliminar":
            a_papelera(f)
        else:
            actualizar_ficha(f, v, n)
    _FICHAS = None
    a_papelera(origen)
    despues = sin_resolver()
    print(f"\n   ✓ {origen} a la papelera de Obsidian")
    print(f"Enlaces sin resolver en el vault: {antes} antes, {despues} después"
          + ("  ← REVISAR: aumentaron" if None not in (antes, despues) and despues > antes else ""))


def _leer_ficha(n):
    with open(os.path.join(abs_(FICHAS), n), encoding="utf-8") as fp:
        cab = fp.read(3000)
    m = re.search(r'^pdf: "?\[\[(.*?)(?:\|[^\]]*)?\]\]"?\s*$', cab, re.M)
    a = re.search(r'^archivo: "?(.*?)"?$', cab, re.M)
    c = re.search(r'^carpeta: "?(.*?)"?$', cab, re.M)
    return (nfc(m.group(1)) if m else None), (nfc(a.group(1)) if a else None), (nfc(c.group(1)) if c else None)


def _indice_pdf():
    idx = {}
    for raiz, ds, fs in os.walk(RAIZ):
        ds[:] = [d for d in ds if not d.startswith(".")]
        for f in fs:
            if f.lower().endswith(".pdf"):
                idx.setdefault(nfc(f), []).append(_rel(os.path.join(raiz, f)))
    return idx


def cmd_fichas(prefijo, ejecutar):
    """Ficha de PDF cuyo `carpeta`/`archivo` ya no existe: si su PDF se encuentra (por el enlace `pdf:` o, si es único,
    por el nombre en todo el vault), las reescribe con actualizar_ficha. Las que no encuentran su PDF (borrado) se
    listan y no se tocan. Sin --ejecutar solo informa. `prefijo` limita a las que apuntan a esa carpeta."""
    global _FICHAS
    idx = _indice_pdf()
    arreglar, huerfanas, ambiguas = [], [], []
    for n in sorted(os.listdir(abs_(FICHAS))):
        if not n.endswith(".md"):
            continue
        link, arch, car = _leer_ficha(n)
        if not (arch and car) or os.path.exists(abs_(f"{car}/{arch}")):
            continue
        viejo, ficha = f"{car}/{arch}", f"{FICHAS}/{nfc(n)}"
        if link and os.path.exists(abs_(link)):
            destino = [link]
        else:
            destino = idx.get(os.path.basename(link) if link else arch, []) or idx.get(arch, [])
        if prefijo and not any(x.startswith(prefijo) for x in destino + [viejo]):
            continue
        (arreglar if len(destino) == 1 else ambiguas if destino else huerfanas).append((ficha, viejo, destino))
    print(f"Fichas desactualizadas: {len(arreglar)} con su PDF localizado, {len(ambiguas)} con varios candidatos, "
          f"{len(huerfanas)} sin PDF (borrado o fuera del vault)")
    for f, v, d in arreglar[:12]:
        print(f"   {os.path.basename(f)}\n      → {d[0]}")
    if len(arreglar) > 12:
        print(f"   … y {len(arreglar) - 12} más")
    for f, v, d in ambiguas[:8]:
        print(f"   VARIOS {os.path.basename(f)}: {len(d)} candidatos")
    for f, v, d in huerfanas[:8]:
        print(f"   SIN PDF {os.path.basename(f)}" + (" (tiene apunte o referencias)" if _ficha_con_enlaces(f) else ""))
    if not ejecutar:
        print("\n(Simulación: agregar --ejecutar para reescribir las que tienen su PDF localizado.)")
        return
    for f, v, d in arreglar:
        actualizar_ficha(f, v, d[0])
    _FICHAS = None
    print(f"\n   ✓ {len(arreglar)} ficha(s) reescritas con actualizar_ficha (las ambiguas y sin PDF no se tocaron)")


def fichas_desfasadas(carpeta):
    """Cuántas fichas tienen `pdf:` apuntando a un archivo de la carpeta pero `archivo`/`carpeta` distintos (aviso de revisar)."""
    n = 0
    for f in sorted(os.listdir(abs_(FICHAS))):
        if not f.endswith(".md"):
            continue
        link, arch, car = _leer_ficha(f)
        if link and arch and car and link.startswith(carpeta + "/") and os.path.exists(abs_(link)) \
                and (car != os.path.dirname(link) or arch != os.path.basename(link)):
            n += 1
    return n


_IDX_TAM = {}


def posibles_duplicados(carpeta):
    """Otra carpeta de clase con documentos del mismo tamaño que la mitad (mínimo 2) de los de esta: solo un aviso;
    se confirma con `duplicado`. Los documentos de menos de 100 KB no cuentan."""
    base = "/".join(carpeta.split("/")[:2])
    if base not in _IDX_TAM:
        d = {}
        for raiz, ds, fs in os.walk(abs_(base)):
            ds[:] = [x for x in ds if not x.startswith(".")]
            for f in fs:
                if os.path.splitext(f)[1].lower() in DOCUMENTOS:
                    p = os.path.join(raiz, f)
                    try:
                        s = os.path.getsize(p)
                    except OSError:
                        continue
                    if s >= MIN_DOC:
                        d.setdefault(s, []).append(_rel(p))
        _IDX_TAM[base] = d
    d = _IDX_TAM[base]
    propios = [(s, p) for s, ps in d.items() for p in ps if p.startswith(carpeta + "/")]
    grupos = {}
    for s, p in propios:
        for q in d[s]:
            if not q.startswith(carpeta + "/"):
                g = re.split(r"/(?:Material complementario|Láminas)(?:/|$)", os.path.dirname(q))[0]
                if carpeta == g or carpeta.startswith(g + "/"):
                    continue          # la carpeta madre contiene a la clase: no es una copia de ella
                grupos.setdefault(g, set()).add(p)
    if not grupos:
        return None
    g, ps = max(grupos.items(), key=lambda kv: len(kv[1]))
    return (g, len(ps), len(propios)) if len(ps) >= max(2, len(propios) / 2) else None


def main():
    a = sys.argv[1:]
    if a and a[0] in ("mosaico", "sellar", "depurar", "camara"):      # movidos el 2026-11-20; no se delega para no ejecutar por error
        print(f"«{a[0]}» se movió a laminas_clase.py: python3 -I \"00 Sistema/Scripts/laminas_clase.py\" {' '.join(a)}", file=sys.stderr)
        sys.exit(2)
    if not a or a[0] in ("-h", "--help") or a[0] not in ("revisar", "ordenar", "agrupar", "audio", "video", "codigo",
                                                          "duplicado", "papelera", "fichas"):
        print(__doc__.strip())
        sys.exit(0 if a and a[0] in ("-h", "--help") else 2)
    os.chdir(RAIZ)
    cmd, resto = a[0], a[1:]
    banderas = {x for x in resto if x.startswith("--")}
    laminas = None
    if "--laminas" in resto:
        i = resto.index("--laminas")
        laminas = resto[i + 1] if i + 1 < len(resto) else sys.exit("falta el PDF después de --laminas")
        resto = resto[:i] + resto[i + 2:]
        banderas.discard("--laminas")
    lecturas = []
    while "--lectura" in resto:
        i = resto.index("--lectura")
        lecturas.append(resto[i + 1] if i + 1 < len(resto) else sys.exit("falta el PDF después de --lectura"))
        resto = resto[:i] + resto[i + 2:]
    valores = {}
    for opcion in ("--de",):
        if opcion in resto:
            i = resto.index(opcion)
            valores[opcion] = resto[i + 1] if i + 1 < len(resto) else sys.exit(f"falta el valor después de {opcion}")
            resto = resto[:i] + resto[i + 2:]
    carpetas = [x for x in resto if not x.startswith("--")]
    if cmd == "fichas":
        cmd_fichas(carpetas[0] if carpetas else None, "--ejecutar" in banderas)
        return
    if not carpetas:
        sys.exit("falta la carpeta de la clase")
    if cmd == "duplicado":
        if len(carpetas) != 2:
            sys.exit("duplicado: ORIGEN y DESTINO (la carpeta que se sospecha copia y la que ya cumple)")
        sys.exit(0 if cmd_duplicado(carpetas[0], carpetas[1], "--detalle" in banderas)[1] else 1)
    if cmd == "papelera":
        if len(carpetas) != 1 or "--de" not in valores:
            sys.exit("papelera: ORIGEN --de DESTINO [--ejecutar] (el origen va a la papelera si es copia comprobada del destino)")
        era_archivo = os.path.isfile(abs_(nfc(carpetas[0].rstrip("/"))))
        cmd_papelera(carpetas[0], valores["--de"], "--ejecutar" in banderas)
        if "--ejecutar" in banderas and "--sin-estado" not in banderas:
            if era_archivo:       # un video o un PDF de una clase: cambia el estado de la carpeta que queda
                _estado([os.path.dirname(nfc(carpetas[0].rstrip("/")))])
            else:                 # una carpeta: sus fichas de estado ya no corresponden a nada
                _retirar_fichas_clase(carpetas[0], valores["--de"])
        return
    if cmd == "agrupar":
        if len(carpetas) != 2:
            sys.exit("agrupar: CURSO y MAPA.json")
        cmd_agrupar(carpetas[0], carpetas[1], "--ejecutar" in banderas)
        return
    for f in ("ffmpeg", "ffprobe", "pdfinfo"):
        if not shutil.which(f):
            sys.exit(f"falta {f}")
    if cmd == "revisar":
        cmd_revisar(carpetas, lecturas, "--sin-laminas" in banderas, "--sin-control" not in banderas, "--completo" in banderas,
                    "--sin-grabacion" in banderas, "--sin-marcas" not in banderas)
    elif cmd == "ordenar":
        if len(carpetas) != 1:
            sys.exit("ordenar: una carpeta por vez (se revisa el plan de cada una)")
        cmd_ordenar(carpetas[0], laminas, "--ejecutar" in banderas, lecturas, "--sin-laminas" in banderas)
        if "--ejecutar" in banderas and "--sin-estado" not in banderas:
            _estado(carpetas)
    elif cmd == "audio":
        try:
            cmd_audio(carpetas)
        finally:                  # cmd_audio termina con sys.exit: el gancho va en finally
            if "--sin-estado" not in banderas:
                _estado(carpetas)
    elif cmd == "codigo":
        try:
            cmd_codigo(carpetas, "--sin-laminas" in banderas, "--ejecutar" in banderas)
        finally:
            if "--ejecutar" in banderas and "--sin-estado" not in banderas:
                _estado(carpetas)
    else:
        try:
            cmd_video(carpetas, "--sin-laminas" in banderas)
        finally:
            if "--sin-estado" not in banderas:
                _estado(carpetas)


if __name__ == "__main__":
    main()
