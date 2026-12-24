#!/usr/bin/env python3
"""Control automático de las láminas de una clase (nota «(láminas).md» + Láminas/L##.webp), por excepción.

Cada comprobación responde a un fallo que ya tuvimos y da un semáforo: CUMPLE, REVISAR (mirar las láminas listadas; no bloquea,
se anota en el sello) o FALLA (bloquea el sello). NO_COMPROBADO = no se pudo medir (sin Vision, sin video o sin respaldo): se lista,
no cuenta como CUMPLE. Todo es análisis de imagen local (Pillow, numpy, Apple Vision): sin LLM ni red.

Uso (Python 3.13: igual que laminas_video.py):
  uv run -q --python 3.13 --with numpy --with pillow --with pyobjc-framework-Vision \
      python -I laminas_control.py CARPETA_DE_LA_CLASE [--completo] [--video MP4] [--respaldo DIR] [--sin-hoja] [--json]

  --completo   además corre `marco_camara.py VIDEO --completo` (un fotograma cada 5 s de todo el video; minutos) y lo compara con
               la propiedad `camara` de la nota. Sin esta opción esa comprobación queda NO_COMPROBADO.
  --video      el video de la clase si no está en la carpeta (por omisión el de la propiedad `video` de la nota).
  --respaldo   carpeta de respaldo (<respaldos>/laminas/<fecha>__<nota>) con las WebP ANTES de tapar la cámara. Por
               omisión se busca la más reciente cuyas WebP tengan el tamaño de las actuales.
  --sin-hoja   no arma la hoja de contacto de las láminas marcadas (queda en $TMPDIR/laminas_control_<clase>_N.png).
  --json       informe en JSON (lo lee `carpeta_clase.py`). Sale con 1 si hay FALLA, con 0 si no.

Comprobaciones (los umbrales son constantes de este archivo: se calibran con clases de fallo conocido, ver Scripts.md):
  duplicados     láminas casi idénticas (con una de las 15 siguientes) por imagen (con la cámara enmascarada) y por OCR: el gesto del docente contado como lámina.
                 Además compara L1 con todas las demás: la portada que vuelve al final (REVISAR).
  no_diapositiva láminas cuyo OCR trae texto del editor de PowerPoint o de Zoom/Meet (peso ≥ 2 en PATRONES_UI), o que son la galería de Zoom
                 con avatares (barras oscuras planas y siluetas grises, sin texto): REVISAR, y FALLA con ≥ 25 %.
  duracion       láminas de menos de MIN_SEG segundos.
  huecos         con el video y una nota de laminas_video.py: tramos de 20 s o más sin lámina (las quitadas con `depurar` cuentan como cubiertas)
                 donde la segunda pasada de laminas_video.py (umbral 18, filtro de marco y de la cámara del docente) halla una imagen estable:
                 diapositiva con video o animación perdida (curso C 20 y 13). REVISAR; regenerar o mirar el video.
  texto_borde    líneas de OCR (Vision, con su caja) pegadas al borde de la lámina: caja que corta títulos. Con el video, si `caja_video` y
                 `proporcion_caja` dan CUMPLE (la caja no corta), el texto pegado es de la diapositiva y pasa a CUMPLE (curso E 8: 17 de 36).
  plantilla      texto que se repite en ≥ 80 % de las láminas: plantilla del curso sin recortar.
  caja_video     con el video: fuera de la caja (franja de 40 px) el video no cambia de una lámina a otra; si cambia, la caja corta
                 contenido (título, pie). Sin video queda NO_COMPROBADO; con la caja = el video entero, NO_APLICA. Lo que cambia en una banda
                 delgada (≤ la mitad de la franja) separada ≥ SEPARACION px de la caja es «interfaz probable» (contador y barra de progreso
                 de un reproductor web, clase 53 de curso B): da a lo más REVISAR.
  proporcion_caja con el video: la caja debe tener proporción de diapositiva (4:3, 3:2, 16:10 o 16:9) y no incluir franjas negras del cuadro.
                 Si no la tiene y el cuadro sin franjas negras sí la tiene y la caja lo toca en un eje, la caja corta la lámina (FALLA: caso
                 Fluidos, el título quedaba fuera); sin eso, una proporción rara o una franja negra dentro de la caja es REVISAR.
  camara_video   `--completo`: ¿hay cámara a lo largo de la clase? contra lo que dice la nota.
  camara_tapada  con la cámara tapada: ningún rostro en el recuadro ampliado ×3 (`marco_camara.rostro_en_camara`). Sin tapar y con rostro en
                 ≥ 25 % de las láminas: FALLA, salvo que la propiedad `camara` diga «(sin tapar, aceptado …)» (entonces REVISAR).
  fuera_recuadro con el respaldo: fuera del recuadro la lámina no cambió (solo la recompresión del WebP).
  relleno        el relleno es de un color plano; lista las tapadas sobre un fondo no uniforme (disco blanco sobre imagen).
  texto_camara   líneas de OCR que tocan el recuadro de la cámara: el texto pudo quedar cortado.
  enlaces        `git`: ninguna nota ajena cambió líneas de embeds «Láminas/L##.webp» y ningún embed lleva ruta larga.
  datos_paciente OCR con un RUT, un ID o número de ficha del paciente o una fecha de nacimiento (capturas de informes o de la ficha
                 clínica): REVISAR, para decidir antes de sellar si se tapa en la imagen y se quita del OCR. No muestra los datos, solo su tipo.
"""
import argparse
import difflib
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vision_tope  # noqa: E402  Apple Vision en un proceso hijo con tope de tiempo
import tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RESPALDOS = os.path.join(cv.RESPALDOS, "laminas")

# --- umbrales (provisionales hasta la calibración con casos de fallo conocido) ---
ANCHO_CMP = 192            # ancho al que se comparan láminas consecutivas
DIF_PIXEL = 24             # niveles de gris desde los cuales un píxel «cambió»
DUP_FRAC = 0.004           # fracción de píxeles cambiados por debajo de la cual dos láminas son la misma imagen
DUP_TEXTO = 0.95           # similitud mínima del OCR para llamarlas repetidas
DUP_FALLA = 0.08           # fracción de láminas dentro de una pareja repetida desde la cual es FALLA
VENTANA_DUP = 15          # láminas siguientes con las que se compara cada una (ABAB, regreso tras un paréntesis de Zoom)
UI_FALLA = 0.25            # fracción de láminas que son interfaz (editor, Zoom, Meet) desde la cual es FALLA
GALERIA_OSCURO = 0.15      # fracción de píxeles gris oscuro plano (barras del cuadro de Zoom) y de gris claro de avatar (silueta sin foto) desde
GALERIA_AVATAR = 0.12      # las cuales una lámina es la galería de Zoom (curso K 1a: 0,32 y 0,18; las 3 649 láminas del vault con barras ≥ 0,15: ≤ 0,07)
MIN_SEG = 4                # una lámina que dura menos es sospechosa
CORTAS_FALLA = 0.25
BORDE = 0.004              # fracción del lado: una línea de OCR más cerca del borde está pegada a él
BORDE_FALLA = 0.25
AVISO_PLATAFORMA = re.compile(r"(?:abandon|ndon)[oó] la reuni|se uni[oó] a la reuni|presentando para todos|dejar de presentar|"
                              r"compartiendo (tu )?pantalla|est[aá]s presentando|ha(s)? (dejado|salido) de|reuni[oó]n de zoom|meet\.google")
                           # avisos transitorios de Zoom/Meet sobre la lámina: no son contenido de la diapositiva
PLANTILLA_FRAC = 0.80
RECURRENTE = 0.30          # texto que está en esta fracción de las láminas es marca de agua o pie de página, no contenido
PLANTILLA_MIN_LAMINAS = 8
FUERA_MEDIA = 3.0          # diferencia media (0-255) máxima fuera del recuadro frente al respaldo (la recompresión del WebP da hasta ~1,6)
FUERA_FRAC = 0.004
MARGEN_FUERA = 10          # px más allá del recuadro (margen incluido) que no se comparan: el relleno se suaviza en el borde
MARGEN_CAMARA = 4          # igual que laminas_clase.MARGEN_CAMARA
PLANO_STD = 2.5            # desviación máxima del relleno
ANILLO_UNIF = 0.85         # igual que laminas_clase.UNIFORME_ANILLO
TOQUE = 6                  # px: una línea de OCR a menos de esto del recuadro «toca» la cámara
ROSTRO_FALLA = 0.25        # cámara sin tapar con rostro en esta fracción de las láminas: FALLA (sellar se bloquea)
FRANJA = 40                # px fuera de la caja que se comparan entre láminas (caja que corta contenido)
HOLGURA = 3                # px junto a la caja que no se comparan (píxeles de transición del borde, ya afinado)
FRANJA_DIF = 40            # niveles de gris desde los cuales un píxel de la franja «cambió» respecto de la mediana
FRANJA_LAMINA = 0.01       # fracción de píxeles cambiados de la franja desde la cual esa lámina «cambia» fuera de la caja
FRANJA_REVISAR = 0.15      # fracción de láminas que cambian fuera de la caja desde la cual es REVISAR
FRANJA_FALLA = 0.50
SEPARACION = 8             # px junto a la caja sin ningún cambio: lo que cambia más afuera es interfaz (contador, barra de progreso), no un corte

ORDEN = {"CUMPLE": 0, "NO_APLICA": 0, "NO_COMPROBADO": 1, "REVISAR": 2, "FALLA": 3}


# ---------------------------------------------------------------- lectura de la nota
def minutos(s):
    p = [int(v) for v in s.split(":")]
    return sum(v * 60 ** i for i, v in enumerate(reversed(p)))


def leer_nota(carpeta):
    notas = glob.glob(os.path.join(carpeta, "*(láminas).md"))
    if len(notas) != 1:
        sys.exit(f"laminas_control: hace falta una sola nota «(láminas).md» en {carpeta} (hay {len(notas)})")
    t = open(notas[0], encoding="utf-8").read()
    fm = t.split("---", 2)[1] if t.startswith("---") else ""
    prop = lambda k: (m.group(1).strip().strip('"') if (m := re.search(rf"^{k}:[ \t]*(.*)$", fm, re.M)) else "")
    partes = re.split(r"^(?=## L\d+\s*$)", t, flags=re.M)
    laminas = []
    for p in partes[1:]:
        n = int(re.match(r"## L(\d+)", p).group(1))
        mm = re.search(r"^\*\*(\d+(?::\d+)+)[–-](\d+(?::\d+)+)\*\*", p, re.M)
        img = re.search(r"^!\[\[(Láminas/L\d+\.webp)\]\]", p, re.M)
        q = re.search(r"^> \[!quote\][^\n]*\n((?:>[^\n]*\n?)*)", p, re.M)
        lineas = [re.sub(r"\\([\\`*_{}\[\]()#+\-.!|<>~])", r"\1", l[1:].strip()) for l in (q.group(1).splitlines() if q else [])]
        laminas.append({"n": n, "ini": minutos(mm.group(1)) if mm else None, "fin": minutos(mm.group(2)) if mm else None,
                        "img": os.path.join(carpeta, img.group(1)) if img else None, "ocr": [l for l in lineas if l]})
    return {"ruta": notas[0], "prop": prop, "laminas": laminas, "fm": fm, "texto": t}


def tramos_de(nota):
    """[(desde, hasta, caja)] de la propiedad `tramos` (laminas_video.py --tramo: caja propia por intervalo del video, en s) o []."""
    out = []
    for p in [p for p in nota["prop"]("tramos").split(";") if p.strip()]:
        m = re.fullmatch(r"\s*([\d.]+)-([\d.]+)=(\d+),(\d+),(\d+),(\d+)\s*", p)
        if m:
            out.append((float(m.group(1)), float(m.group(2)), tuple(int(g) for g in m.groups()[2:])))
    return out


def grupos_de_caja(nota):
    """[(caja, [láminas])]: las láminas agrupadas por la caja con que se recortaron (la de su tramo, o `caja` fuera de los tramos).
    Sin tramos, un solo grupo con todas."""
    base = tuple(int(v) for v in nota["prop"]("caja").split(","))
    tr, grupos = tramos_de(nota), {}
    for l in nota["laminas"]:
        c = next((c for d, h, c in tr if l["ini"] is not None and d <= l["ini"] < h), base)
        grupos.setdefault(c, []).append(l)
    return list(grupos.items())


def parse_camara(cam):
    """(forma 'c'|'r', círculo|None, caja de la cámara en px del video) o None si no hay cámara marcada."""
    if not cam or cam.lower().startswith("ninguna"):
        return None
    mc = re.search(r"caja (\d+),(\d+),(\d+),(\d+)", cam)
    if not mc:
        return None
    circ = re.search(r"centro (\d+),(\d+) radio (\d+)", cam)
    return ("c" if circ else "r"), ([int(v) for v in circ.groups()] if circ else None), [int(v) for v in mc.groups()]


# ---------------------------------------------------------------- utilidades de imagen
def cargar(mod, ruta):
    return mod["Image"].open(ruta).convert("RGB")


def figura_mascara(Image, ImageDraw, W, H, g, S=2):
    """Máscara booleana (numpy) de g = ('c', cx, cy, r) o ('r', x0, y0, x1, y1), con supermuestreo S."""
    import numpy as np
    k = Image.new("L", (W * S, H * S), 0)
    d = ImageDraw.Draw(k)
    if g[0] == "c":
        cx, cy, r = g[1:4]
        d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=255)
    else:
        d.rectangle([g[1] * S, g[2] * S, g[3] * S, g[4] * S], fill=255)
    return np.asarray(k.resize((W, H), Image.LANCZOS)) > 127


def crece(g, e):
    return ("c", g[1], g[2], g[3] + e) if g[0] == "c" else ("r", g[1] - e, g[2] - e, g[3] + e, g[4] + e)


def figura_de_nota(nota):
    """(figura en px de la lámina, caja del recuadro en px de la lámina) o None. Aplica el origen de la caja de la lámina."""
    pc = parse_camara(nota["prop"]("camara"))
    if not pc:
        return None
    forma, circ, cc = pc
    if tramos_de(nota) and any(not (cc[2] <= c[0] or cc[0] >= c[2] or cc[3] <= c[1] or cc[1] >= c[3]) for c, _ in grupos_de_caja(nota)):
        sys.exit("laminas_control: la cámara cae sobre la lámina y la nota trae `tramos` (caja distinta por tramo): no está soportado tapar la cámara con tramos")
    ox, oy = [int(v) for v in nota["prop"]("caja").split(",")[:2]]
    if forma == "c":
        g = ("c", circ[0] - ox, circ[1] - oy, circ[2] + MARGEN_CAMARA)
        bb = (g[1] - g[3], g[2] - g[3], g[1] + g[3], g[2] + g[3])
    else:
        g = ("r", cc[0] - ox - MARGEN_CAMARA, cc[1] - oy - MARGEN_CAMARA, cc[2] - ox + MARGEN_CAMARA, cc[3] - oy + MARGEN_CAMARA)
        bb = g[1:5]
    return g, bb


# ---------------------------------------------------------------- OCR con cajas (Apple Vision)
def ocr_cajas(ruta):
    """[(texto, (x0, y0, x1, y1) en fracciones, origen arriba a la izquierda)] o None si no hay Vision o no respondió
    (vision_tope: proceso hijo con tope de tiempo y un reintento)."""
    try:
        r = vision_tope.ocr(ruta=ruta)
    except (vision_tope.VisionTope, RuntimeError):
        return None
    return None if r is None else [(l["t"], tuple(l["b"])) for l in r]


def norm(t):
    return re.sub(r"[^0-9a-záéíóúñü]+", " ", t.lower()).strip()


# ---------------------------------------------------------------- comprobaciones
TOPE_CMD = 120   # s: ffprobe/ffmpeg de un fotograma y git no deben colgar el control (video de OneDrive sin bajar, repo sincronizándose)


def corre(cmd, tope=TOPE_CMD, **kw):
    """subprocess.run con tope de tiempo: si se agota devuelve returncode 124 y salida vacía en vez de colgar."""
    try:
        return subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=tope, **kw)
    except subprocess.TimeoutExpired:
        sys.stderr.write(f"laminas_control: {cmd[0]} pasó de {tope} s y se cortó\n")
        vacio = "" if kw.get("text") else b""
        return subprocess.CompletedProcess(cmd, 124, vacio, vacio)


def r_(id_, estado, detalle, laminas=()):
    return {"id": id_, "estado": estado, "detalle": detalle, "laminas": sorted(set(laminas))}


def resumen_n(ns, tope=14):
    ns = sorted(set(ns))
    s = ", ".join(f"L{n}" for n in ns[:tope])
    return s + (f" … (+{len(ns) - tope})" if len(ns) > tope else "")


def c_duplicados(nota, ims, g, M):
    np = M["np"]
    L = nota["laminas"]
    if len(L) < 2:
        return r_("duplicados", "NO_APLICA", "una sola lámina")
    peq = []
    for im in ims:
        a = im.convert("L").resize((ANCHO_CMP, max(1, round(im.height * ANCHO_CMP / im.width))), M["Image"].BILINEAR)
        a = np.asarray(a).astype(float)
        if g:
            k = figura_mascara(M["Image"], M["ImageDraw"], im.width, im.height, crece(g, 6))
            k = np.asarray(M["Image"].fromarray((k * 255).astype("uint8")).resize(a.shape[::-1], M["Image"].NEAREST)) > 127
            a = np.where(k, np.nan, a)
        peq.append(a)
    pares, en_pareja = [], set()
    # la portada que vuelve al final (curso K 1a, L42): cae fuera de la ventana, así que se compara L1 con todas las demás
    portada = []
    for j in range(VENTANA_DUP + 1, len(L)):
        a, b = peq[0], peq[j]
        if a.shape != b.shape:
            continue
        d = np.abs(a - b)
        d = d[~np.isnan(d)]
        ta, tb = " ".join(norm(x) for x in L[0]["ocr"]), " ".join(norm(x) for x in L[j]["ocr"])
        sim = difflib.SequenceMatcher(None, ta, tb).ratio() if (len(ta) >= 20 and len(tb) >= 20) else (1.0 if ta == tb else 0.0)
        if d.size and float((d > DIF_PIXEL).mean()) < DUP_FRAC and sim >= DUP_TEXTO and ta:
            portada.append(L[j]["n"])
    for i in range(len(L) - 1):
        for j in range(i + 1, min(len(L), i + 1 + VENTANA_DUP)):
            a, b = peq[i], peq[j]
            if a.shape != b.shape:
                continue
            d = np.abs(a - b)
            d = d[~np.isnan(d)]
            frac = float((d > DIF_PIXEL).mean()) if d.size else 1.0
            ta, tb = " ".join(norm(x) for x in L[i]["ocr"]), " ".join(norm(x) for x in L[j]["ocr"])
            sim = difflib.SequenceMatcher(None, ta, tb).ratio() if (len(ta) >= 20 and len(tb) >= 20) else (1.0 if ta == tb else 0.0)
            if frac < DUP_FRAC and (sim >= DUP_TEXTO or (not ta and not tb)):
                pares.append((L[i]["n"], L[j]["n"], frac, sim))
                en_pareja |= {L[i]["n"], L[j]["n"]}
    if not pares and portada:
        return r_("duplicados", "REVISAR", f"{resumen_n(portada)} repite la portada (L1): se quita con `laminas_clase.py depurar` si no es contenido", portada)
    if not pares:
        return r_("duplicados", "CUMPLE", f"ninguna lámina repite otra de las {VENTANA_DUP} siguientes ni la portada ({len(L)} láminas)")
    en_pareja |= set(portada)
    det = f"{len(pares)} pareja(s) casi idénticas por imagen y texto (ventana de {VENTANA_DUP}): " + ", ".join(f"L{a}-L{b}" for a, b, *_ in pares[:10])
    est = "FALLA" if len(en_pareja) / len(L) >= DUP_FALLA else "REVISAR"
    return r_("duplicados", est, det + f" ({len(en_pareja)} de {len(L)} láminas)", en_pareja)


# Texto de la interfaz que se cuela en una «lámina» (editor de PowerPoint, Zoom, Meet): peso por patrón; con peso ≥ 2 la lámina no es una diapositiva.
# Un solo patrón suelto no basta (una diapositiva puede decir «Participantes» o «Chat»).
PATRONES_UI = [
    (2, r"click to add notes|clic para agregar notas|haga clic para agregar notas|haga clic para escribir notas|slide \d+ of \d+|diapositiva \d+ de \d+"),
    (2, r"detener uso compartido|stop share|you are screen sharing|est[aá]s compartiendo|est[aá] compartiendo (?:su )?pantalla"),
    (2, r"zoom\.us|meet\.google|teams\.microsoft|participantes \(\d+\)|participants \(\d+\)|encontrar un participante|find a participant"),
    (1, r"gmail: correo|blackboard learn|bookmarks|marcadores|barra de favoritos"),
    (1, r"participantes|participants|invitar|invite|\bchat\b|silenciar|unmute|iniciar video|start video|\bzoom\b|\bmeet\b|reacciones|reactions"),
    (1, r"animaciones|transiciones|animations|transitions|presentaci[oó]n con diapositivas|slide show|insertar dise[nñ]o|archivo inicio insertar|file home insert|notas comentarios|notes comments"),
    (1, r"\bpowerpoint\b|accessibility investigate|accesibilidad investigar|modo presentador|presenter view"),
    # avisos de otras aplicaciones sobre la captura del editor (curso F 5: un correo con su asunto y un WhatsApp con nombre y mensaje): privacidad
    (2, r"archivar.{0,40}descartar|descartar.{0,40}archivar|establecer marca|mark as read|marcar como le[ií]do"),
    (1, r"whatsapp|imessage|mensajes ahora|nuevo mensaje|new message|notification center|centro de notificaciones"),
    (1, r"espa[nñ]ol \((?:chile|espa[nñ]a|m[eé]xico|estados unidos)\)|english \((?:united states|us|uk)\)"),     # barra de estado del editor
]


def es_galeria(im, M):
    """La galería de Zoom con avatares (sin foto): barras gris oscuro planas y siluetas gris claro. No tiene texto, así que el OCR no la ve."""
    np = M["np"]
    a = np.asarray(im.convert("RGB").resize((240, 180))).astype(int)
    oscuro = ((a.max(2) <= 45) & (a.max(2) - a.min(2) <= 6)).mean()
    avatar = ((abs(a[..., 0] - a[..., 1]) <= 6) & (a[..., 0] >= 195) & (a[..., 0] <= 225) & (abs(a[..., 1] - a[..., 2]) <= 10)).mean()
    return oscuro >= GALERIA_OSCURO and avatar >= GALERIA_AVATAR


def c_no_diapositiva(nota, ims, M):
    """Láminas cuyo OCR trae texto de la interfaz del editor o de la videollamada, o que son la galería de Zoom con avatares: no son
    diapositivas y `depurar` las quita."""
    L = nota["laminas"]
    malas = []
    for l, im in zip(L, ims):
        t = " ".join(l["ocr"]).lower()
        peso = sum(w for w, pat in PATRONES_UI if re.search(pat, t))
        if peso >= 2 or es_galeria(im, M):
            malas.append(l["n"])
    if not malas:
        return r_("no_diapositiva", "CUMPLE", f"ninguna lámina trae texto del editor o de la videollamada ({len(L)} láminas)")
    est = "FALLA" if len(malas) / len(L) >= UI_FALLA else "REVISAR"
    return r_("no_diapositiva", est, f"{len(malas)} de {len(L)} láminas parecen interfaz del editor o de la videollamada, no diapositivas "
              f"({resumen_n(malas)}): mirarlas y quitarlas con `laminas_clase.py depurar`", malas)


DATOS_PACIENTE = [   # (tipo, patrón sobre una línea de OCR en minúsculas; tolera errores de OCR como «pabent», «dale of birth»)
    ("RUT", re.compile(r"(?<![\d.])\d{1,2}\.?\d{3}\.?\d{3}-[\dk](?![\w])|\bru[tn]\s*[:.]?\s*\d")),
    ("ID de paciente", re.compile(r"\bpa\w{1,4}ent\s*id\b|\bid\s*(?:del?\s*)?paciente\b|\b(?:mrn|nhc)\b\s*[:#]?\s*\d")),
    ("número de ficha", re.compile(r"\bficha\s*(?:cl[ií]nica)?\s*(?:n[°ºo.]*)?\s*[:#]?\s*\d{5,}")),
    ("fecha de nacimiento", re.compile(r"\bd\w{2}e\s+of\s+b\w{3}h\b|\bfecha\s+de\s+nac|\bf\.\s*(?:de\s*)?nac\b|\bdob\b\s*[:.]?\s*\d")),
]


def c_datos_paciente(nota):
    """Datos que identifican a un paciente en el OCR (clase 68 de curso B: el video tapaba el nombre, no el ID ni la fecha de
    nacimiento). REVISAR: se decide a ojo, antes de sellar, si se tapan en la imagen y se borran del OCR."""
    hallados = {}
    for l in nota["laminas"]:
        tipos = {t for linea in l["ocr"] for t, pat in DATOS_PACIENTE if pat.search(linea.lower())}
        if tipos:
            hallados[l["n"]] = tipos
    if not hallados:
        return r_("datos_paciente", "CUMPLE", f"el OCR no trae RUT, ID de paciente, número de ficha ni fecha de nacimiento ({len(nota['laminas'])} láminas)")
    tipos = sorted({t for ts in hallados.values() for t in ts})
    ns = sorted(hallados)
    return r_("datos_paciente", "REVISAR", f"{len(ns)} lámina(s) con datos que pueden identificar a un paciente ({', '.join(tipos)}): {resumen_n(ns)}; "
              "decidir si se tapan en la imagen y se borran del OCR antes de sellar", ns)


def c_duracion(nota):
    L = [l for l in nota["laminas"] if l["ini"] is not None]
    if not L:
        return r_("duracion", "NO_COMPROBADO", "la nota no trae los minutos de las láminas")
    cortas = [l["n"] for l in L if l["fin"] - l["ini"] < MIN_SEG]
    if not cortas:
        return r_("duracion", "CUMPLE", f"ninguna lámina dura menos de {MIN_SEG} s ({len(L)} láminas)")
    est = "FALLA" if len(cortas) / len(L) >= CORTAS_FALLA else "REVISAR"
    return r_("duracion", est, f"{len(cortas)} de {len(L)} láminas duran menos de {MIN_SEG} s: {resumen_n(cortas)}", cortas)


def c_huecos(nota, video, M):
    """Tramos del video de HUECO_MIN_S o más sin lámina en la nota donde la segunda pasada de laminas_video.py (umbral T_SEGUNDA, con su
    filtro de marco y el de la cámara del docente) halla una imagen estable: una diapositiva con video o animación que se perdió
    (curso C 20 y 13). Las láminas quitadas con `depurar` cuentan como cubiertas. REVISAR: no bloquea el sello."""
    if not re.search(r'^caja: "', nota["fm"], re.M):
        return r_("huecos", "NO_APLICA", "la nota no viene de laminas_video.py (sin `caja`)")
    if not video:
        return r_("huecos", "NO_COMPROBADO", "no se encontró el video de la clase (--video)")
    spec = importlib.util.spec_from_file_location("laminas_video", os.path.join(os.path.dirname(os.path.abspath(__file__)), "laminas_video.py"))
    lv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lv)
    caja, paso, todas, marco, min_m, tol, *_, fusion, mascara, _ = lv.leer_referencia(nota["ruta"])
    dur = lv.info_video(video)[2]
    tramos = lv.leer_tramos(m.group(1), paso) if (m := re.search(r'^tramos: "(.*)"', nota["fm"], re.M)) else []
    partes = lv.particion(caja, tramos, dur) if tramos else [(0, None, caja)]
    cubiertas = sorted(todas)
    huecos, n_huecos = [], 0
    for desde, hasta, cj in partes:
        hasta = dur if hasta is None else hasta
        dentro = [(a, b) for a, b in cubiertas if desde <= a < hasta]
        lim = [(None, desde - paso)] + dentro + [(hasta, None)]
        for (_, b0), (a1, _) in zip(lim, lim[1:]):
            g0, g1 = b0 + paso, a1 - paso            # primera y última muestra sin lámina
            if a1 - b0 - paso < lv.HUECO_MIN_S or g1 - g0 < 2 * paso:
                continue
            n_huecos += 1
            mu = lv.muestras(video, cj, paso, camara=mascara, desde=g0, hasta=g1 + paso)
            if len(mu) < 2:
                continue
            off = round(g0 / paso)
            fus = [(x + off, y + off) for x, y in lv.segmentar(mu, t_cambio=lv.T_SEGUNDA, min_muestras=min_m, fusion=fusion)]
            ok, _ = lv.fotogramas(video, cj, fus, paso, marco, tol)
            for x, y, _, _ in ok:
                if lv.es_camara(lv._fotograma(video, y * paso), cj):
                    continue
                huecos.append(f"{minutos_txt(x * paso)}–{minutos_txt(y * paso)}")
    if not huecos:
        return r_("huecos", "CUMPLE", f"en los {n_huecos} tramos de {lv.HUECO_MIN_S} s o más sin lámina no hay una imagen estable con umbral {lv.T_SEGUNDA:g}"
                  if n_huecos else f"ningún tramo de {lv.HUECO_MIN_S} s o más sin lámina")
    return r_("huecos", "REVISAR", f"{len(huecos)} imágenes estables en tramos sin lámina (¿diapositiva con video o animación perdida?): "
              + ", ".join(huecos[:12]) + (f" … (+{len(huecos) - 12})" if len(huecos) > 12 else "")
              + "; regenerar con laminas_video.py (segunda pasada) o mirar el video ahí")


def minutos_txt(s):
    s = int(round(s))
    return f"{s // 60}:{s % 60:02d}"


def c_texto_borde_y_camara(nota, ims, bb, tapada):
    """Una sola pasada de Vision por lámina: texto pegado al borde, texto junto al recuadro de la cámara y texto fijo (plantilla).
    Las líneas que se repiten en ≥ RECURRENTE de las láminas (marca de agua, pie de página), los avisos de Zoom/Meet y el ruido de una sola letra repetida («wwww») no cuentan como contenido cortado."""
    lineas, ok = [], True
    for l, im in zip(nota["laminas"], ims):
        cajas = ocr_cajas(l["img"])
        if cajas is None:
            ok = False
            break
        W, H = im.size
        for t, (x0, y0, x1, y1) in cajas:
            if len(norm(t)) >= 3 and len(set(norm(t).replace(' ', ''))) >= 3 and not AVISO_PLATAFORMA.search(t.lower()):
                lineas.append((l["n"], t, norm(t), (x0 * W, y0 * H, x1 * W, y1 * H), (x0, y0, x1, y1)))
    if not ok:
        nc = "Apple Vision no disponible (falta pyobjc-framework-Vision)"
        return [r_("texto_borde", "NO_COMPROBADO", nc), r_("texto_camara", "NO_COMPROBADO", nc), r_("plantilla", "NO_COMPROBADO", nc)]
    N = len(nota["laminas"])
    donde = {}
    for n, _, k, _, _ in lineas:
        donde.setdefault(k, set()).add(n)
    recurrente = {k for k, v in donde.items() if N >= PLANTILLA_MIN_LAMINAS and len(v) / N >= RECURRENTE}
    pegadas, junto = [], []
    for n, t, k, (px0, py0, px1, py1), (x0, y0, x1, y1) in lineas:
        if k in recurrente:
            continue
        if bb and not (px1 < bb[0] - TOQUE or px0 > bb[2] + TOQUE or py1 < bb[1] - TOQUE or py0 > bb[3] + TOQUE):
            junto.append((n, t))
        elif x0 <= BORDE or y0 <= BORDE or x1 >= 1 - BORDE or y1 >= 1 - BORDE:    # el recuadro de la cámara no cuenta como borde
            pegadas.append((n, t))
    plantilla_lineas = donde
    N = len(nota["laminas"])
    ns = sorted({n for n, _ in pegadas})
    if not ns:
        e1 = r_("texto_borde", "CUMPLE", "ninguna línea de texto pegada al borde de la lámina")
    else:
        ej = "; ".join(f"L{n} «{t[:40]}»" for n, t in pegadas[:4])
        e1 = r_("texto_borde", "FALLA" if len(ns) / N >= BORDE_FALLA else "REVISAR",
                f"texto pegado al borde (¿caja que corta?) en {len(ns)} de {N} láminas: {ej}", ns)
    if not bb:
        e2 = r_("texto_camara", "NO_APLICA", "la nota no trae cámara en la lámina")
    else:
        nj = sorted({n for n, _ in junto})
        e2 = r_("texto_camara", "REVISAR" if nj else "CUMPLE",
                (f"texto que toca el recuadro de la cámara en {len(nj)} láminas: {resumen_n(nj)} (pudo quedar cortado"
                 + (" por el relleno)" if tapada else ")")) if nj else "ningún texto toca el recuadro de la cámara", nj)
    fijas = {k: v for k, v in plantilla_lineas.items() if len(v) / N >= PLANTILLA_FRAC and len(k) >= 6}
    if N < PLANTILLA_MIN_LAMINAS:
        e3 = r_("plantilla", "NO_APLICA", f"menos de {PLANTILLA_MIN_LAMINAS} láminas")
    elif fijas:
        e3 = r_("plantilla", "REVISAR", f"texto presente en ≥ {int(PLANTILLA_FRAC * 100)} % de las láminas (¿plantilla sin recortar?): "
                + "; ".join(f"«{k[:40]}»" for k in list(fijas)[:4]))
    else:
        e3 = r_("plantilla", "CUMPLE", f"ningún texto se repite en ≥ {int(PLANTILLA_FRAC * 100)} % de las láminas")
    return [e1, e2, e3]


def absolver_texto_borde(informe):
    """`texto_borde` solo prueba que hay texto pegado al borde: una diapositiva de diseño apretado o un gráfico con ejes lo tiene sin que
    la caja corte nada (curso E 8: 17 de 36 láminas, caja = diapositiva). Si el video confirma que la caja no corta (`caja_video` y
    `proporcion_caja` en CUMPLE: fuera de la caja nada cambia de una lámina a otra y la caja tiene la proporción y el tamaño de la
    diapositiva), el texto pegado es de la lámina y pasa a CUMPLE con su detalle. Sin video, o con la caja en duda, sigue como estaba."""
    est = {c["id"]: c["estado"] for c in informe}
    if est.get("caja_video") == "CUMPLE" and est.get("proporcion_caja") == "CUMPLE":
        for c in informe:
            if c["id"] == "texto_borde" and c["estado"] in ("FALLA", "REVISAR"):
                c["detalle"] = ("CUMPLE por el video: la caja no corta (fuera de ella nada cambia entre láminas y tiene la proporción de la "
                                f"diapositiva); el texto pegado al borde es de la lámina. Antes: {c['detalle']}")
                c["estado"] = "CUMPLE"
                c["laminas"] = []
    return informe


def buscar_video(carpeta, nota, explicito):
    if explicito:
        return explicito if os.path.isfile(explicito) else None
    vm = re.search(r"\[\[([^\]|]+)", nota["prop"]("video"))
    videos = glob.glob(os.path.join(carpeta, vm.group(1))) if vm else []
    videos = videos or [f for f in glob.glob(os.path.join(carpeta, "*.mp4")) if not f.endswith("_comp.mp4")]
    return videos[0] if videos else None


def c_caja_video(nota, video, M):
    """Fuera de la caja, en la franja contigua, el video no debe cambiar de una lámina a otra (es el encabezado o el margen fijo del curso).
    Si cambia, la caja deja fuera contenido de la lámina (caso curso A 39: la caja automática de 0,225 cortaba los títulos)."""
    np = M["np"]
    if not video:
        return r_("caja_video", "NO_COMPROBADO", "no se encontró el video de la clase (--video)")
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        return r_("caja_video", "NO_COMPROBADO", "falta ffmpeg/ffprobe")
    sp = corre(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", video],
               text=True).stdout.strip()
    if not re.fullmatch(r"\d+x\d+", sp):
        return r_("caja_video", "NO_COMPROBADO", "ffprobe no leyó el tamaño del video")
    W, H = [int(v) for v in sp.split("x")]
    pc = parse_camara(nota["prop"]("camara"))
    grupos = grupos_de_caja(nota)
    malos, n_cuadros, n_lados, omitidos, hubo_lados = [], 0, set(), [], False
    for caja, ls in grupos:
        x0, y0, x1, y1 = caja
        # HOLGURA: el escalón del borde de la lámina se reparte en 1-2 píxeles del video comprimido y el de afuera es una mezcla del fondo y de
        # la lámina de cada momento (una lámina oscura lo oscurece): con la caja ya afinada a píxel (marco_camara.afinar_bordes) esa mezcla queda
        # justo afuera y daba un falso «cambia» en las láminas oscuras (curso D 1). La franja se compara desde HOLGURA px más afuera.
        # Cada franja cubre solo la extensión de la caja en su otro eje: el resto del cuadro (columna de participantes de Zoom, notas del editor,
        # el rostro del docente) cambia sin que la caja corte nada (curso K 5); un corte de la caja deja contenido justo al lado de ella.
        h = HOLGURA
        lados = {"arriba": (slice(max(0, y0 - h - FRANJA), y0 - h), slice(x0, x1)) if y0 >= 8 + h else None,
                 "abajo": (slice(y1 + h, min(H, y1 + h + FRANJA)), slice(x0, x1)) if H - y1 >= 8 + h else None,
                 "izquierda": (slice(y0, y1), slice(max(0, x0 - h - FRANJA), x0 - h)) if x0 >= 8 + h else None,
                 "derecha": (slice(y0, y1), slice(x1 + h, min(W, x1 + h + FRANJA))) if W - x1 >= 8 + h else None}
        lados = {k: v for k, v in lados.items() if v is not None}
        if not lados:
            continue
        hubo_lados = True
        cuadros, ns = [], []
        for l in ls:
            if l["ini"] is None or l["fin"] is None:
                continue
            t = max(l["ini"], l["fin"] - 1)
            raw = corre(["ffmpeg", "-v", "error", "-ss", f"{t:.1f}", "-i", video, "-frames:v", "1", "-vf", "format=gray", "-f", "rawvideo", "-"]).stdout
            if len(raw) == W * H:
                cuadros.append(np.frombuffer(raw, np.uint8).reshape(H, W).astype(float))
                ns.append(l["n"])
        if len(cuadros) < 3:
            if len(grupos) == 1:
                return r_("caja_video", "NO_COMPROBADO", f"solo se leyeron {len(cuadros)} fotogramas del video")
            omitidos.append(f"caja {','.join(map(str, caja))}: {len(cuadros)} láminas (menos de 3, no se compara)")
            continue
        n_cuadros += len(cuadros)
        n_lados.update(lados)
        et = f" (caja {','.join(map(str, caja))})" if len(grupos) > 1 else ""
        for lado, (sy, sx) in lados.items():
            S = np.stack([c[sy, sx] for c in cuadros])
            d = np.abs(S - np.median(S, axis=0)) > FRANJA_DIF
            if pc:                                     # el rostro del docente se mueve: su recuadro no cuenta
                cx0, cy0, cx1, cy1 = pc[2]
                ys = np.arange(sy.start, sy.stop)[:, None]
                xs = np.arange(sx.start, sx.stop)[None, :]
                d &= ~((xs >= cx0 - 20) & (xs < cx1 + 20) & (ys >= cy0 - 20) & (ys < cy1 + 20))
            cambian = d.mean(axis=(1, 2)) > FRANJA_LAMINA
            if cambian.mean() >= FRANJA_REVISAR:
                # unión de lo que cambia, orientada con el borde de la caja al final (fila -1 = junto a la caja)
                u = d[cambian].any(axis=0)
                u = {"arriba": u, "abajo": u[::-1], "izquierda": u.T, "derecha": u.T[::-1]}[lado]
                filas = np.nonzero(u.any(axis=1))[0]
                interfaz = len(filas) > 0 and not u[-SEPARACION:].any() and (filas[-1] - filas[0] + 1) <= u.shape[0] / 2
                malos.append((lado + et, [n for n, c in zip(ns, cambian) if c], float(cambian.mean()), len(cuadros), interfaz))
    if not hubo_lados:
        return r_("caja_video", "NO_APLICA", "la caja es el video entero: no hay franja exterior que comparar")
    if n_cuadros == 0:
        return r_("caja_video", "NO_COMPROBADO", "ningún grupo de láminas con al menos 3 fotogramas: " + "; ".join(omitidos))
    extra = ("; " + "; ".join(omitidos)) if omitidos else ""
    if not malos:
        return r_("caja_video", "CUMPLE", f"fuera de la caja (franja de {FRANJA} px: {', '.join(n_lados)}) el video no cambia entre láminas ({n_cuadros} fotogramas)" + extra)
    cortes = [m for m in malos if not m[4]]
    peor = max((m[2] for m in cortes), default=0.0)
    det = "; ".join(f"{lado}: cambia en {len(n)} de {tot} láminas ({100 * f:.0f} %)"
                    + (f", en una banda delgada a más de {SEPARACION} px de la caja: interfaz probable (contador, barra de progreso)" if itf else "")
                    for lado, n, f, tot, itf in malos)
    laminas = sorted({n for _, nn, _, _, _ in malos for n in nn})
    pre = "la caja corta contenido que cambia de lámina a lámina: " if cortes else "fuera de la caja cambia solo lo que parece interfaz, no la lámina: "
    return r_("caja_video", "FALLA" if peor >= FRANJA_FALLA else "REVISAR", pre + det + extra, laminas)


def _proporcion_una(nota, video, M, caja, laminas, interfaz=True):
    """La caja de la nota (en px del video) debe tener proporción de diapositiva y quedar dentro del cuadro útil (sin franjas negras)."""
    mc = M["mc"]
    if not video:
        return r_("proporcion_caja", "NO_COMPROBADO", "no se encontró el video de la clase (--video)")
    try:
        W, H, dur = mc.info(video)
    except (ValueError, SystemExit):
        return r_("proporcion_caja", "NO_COMPROBADO", "no se pudo leer la caja de la nota o el tamaño del video")
    ts = [(l["ini"] + l["fin"]) / 2 for l in laminas if l["ini"] is not None and l["fin"] is not None]
    if len(ts) < (3 if interfaz else 1):
        return r_("proporcion_caja", "NO_COMPROBADO", "la nota trae menos de 3 láminas con minutos" if interfaz else "el tramo no trae láminas con minutos")
    ts = [ts[int(i)] for i in M["np"].linspace(0, len(ts) - 1, min(9, len(ts)))]
    util = mc.cuadro_util(video, W, H, ts)
    ancho, alto = caja[2] - caja[0], caja[3] - caja[1]
    prop = f"{ancho}x{alto} ({ancho / alto:.3f})"
    dentro = [(a, d) for a, d in (("izquierda", util[0] - caja[0]), ("arriba", util[1] - caja[1]),
                                   ("derecha", caja[2] - util[2]), ("abajo", caja[3] - util[3])) if d >= mc.TOCA]
    # la misma guarda que usa la detección: un lado de la caja que ya está en un borde real de lámina no se mueve (curso D 1: lámina de 1,84 con
    # bandas de plantilla arriba y abajo; sin la guarda, completarla al cuadro entero daba un falso FALLA)
    nueva, completada = mc.completar_caja(caja, util, lambda l: mc.hay_borde(video, W, H, ts, caja, l))
    if completada:
        return r_("proporcion_caja", "FALLA", f"la caja {prop} no tiene proporción de diapositiva y toca el cuadro útil {list(util)} en un eje: "
                  f"corta la lámina (el cuadro útil, {util[2] - util[0]}x{util[3] - util[1]}, sí la tiene)")
    problemas = []
    if not mc.es_estandar(ancho, alto):
        problemas.append(f"proporción {prop} no estándar")
    if dentro:
        problemas.append("incluye franja negra: " + ", ".join(f"{a} {d} px" for a, d in dentro))
    # interfaz fija dentro de la caja (editor de PowerPoint, columna de participantes de Zoom): el mismo detector que `--caja diapositiva`
    try:
        _, cambios = mc.diapositiva_en_caja(video, W, H, dur, caja) if interfaz else (None, {})   # con tramos el detector mira el video entero: no vale
    except (ValueError, SystemExit, OSError):
        cambios = {}
    cambios = {l: d for l, d in cambios.items() if d >= 12}   # los ±4 px de afinar_bordes y un borde de 1-2 px no son interfaz
    if cambios:
        problemas.append("la caja incluye interfaz fija por fuera de la diapositiva (" + ", ".join(f"{l} {d} px" for l, d in cambios.items())
                         + "): rehacer con `lote_laminas.py rehacer CARPETA --caja diapositiva` o `laminas_video.py --caja diapositiva`")
    if problemas:
        return r_("proporcion_caja", "REVISAR", "; ".join(problemas) + f" (cuadro útil {list(util)})")
    return r_("proporcion_caja", "CUMPLE", f"caja {prop}: proporción de diapositiva y sin franjas negras (cuadro útil {list(util)})")


def c_proporcion_caja(nota, video, M):
    """Proporción y cuadro útil de la caja de la nota; con `tramos`, de la caja de cada tramo con sus láminas (la interfaz fija por fuera de
    la diapositiva no se comprueba: el detector mira el video entero y los tramos tienen cajas distintas)."""
    grupos = grupos_de_caja(nota)
    if len(grupos) == 1:
        return _proporcion_una(nota, video, M, grupos[0][0], grupos[0][1])
    rs = [(c, _proporcion_una(nota, video, M, c, ls, interfaz=False)) for c, ls in grupos]
    peor = max(rs, key=lambda x: ORDEN[x[1]["estado"]])[1]["estado"]
    det = " | ".join(f"[{','.join(map(str, c))}] {r['detalle']}" for c, r in rs) + " (interfaz fija por fuera de la diapositiva: no se comprueba con tramos)"
    return r_("proporcion_caja", peor, det, [n for _, r in rs for n in r["laminas"]])


def c_camara_video(nota, carpeta, completo, M):
    if not completo:
        return r_("camara_video", "NO_COMPROBADO", "sin --completo no se mira el video entero")
    vm = re.search(r"\[\[([^\]|]+)", nota["prop"]("video"))
    videos = glob.glob(os.path.join(carpeta, vm.group(1))) if vm else []
    videos = videos or [f for f in glob.glob(os.path.join(carpeta, "*.mp4")) if not f.endswith("_comp.mp4")]
    if not videos:
        return r_("camara_video", "NO_COMPROBADO", "no se encontró el video de la clase")
    r = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "marco_camara.py"), videos[0], "--completo"],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    m = re.search(r"Comprobación completa \([^)]*\): (\w+): (.*)", r.stdout)
    if not m:
        return r_("camara_video", "NO_COMPROBADO", "marco_camara.py --completo no dio veredicto: " + (r.stderr.strip()[-160:] or r.stdout.strip()[-160:]))
    etiqueta, texto = m.groups()
    hay = parse_camara(nota["prop"]("camara")) is not None
    if etiqueta == "SIN_CAMARA":
        return r_("camara_video", "CUMPLE" if not hay else "REVISAR", f"{etiqueta}: {texto}" + ("" if not hay else " (la nota trae una cámara)"))
    if etiqueta == "CAMARA":
        return r_("camara_video", "CUMPLE" if hay else "FALLA", f"{etiqueta}: {texto}" + ("" if hay else " (la nota dice que no hay cámara)"))
    return r_("camara_video", "REVISAR", f"{etiqueta}: {texto}")     # UN_TRAMO o INTERMITENTE: decide una persona


def c_camara_tapada(nota, ims, g, bb, M):
    cam = nota["prop"]("camara")
    if not g:
        return r_("camara_tapada", "NO_APLICA", "la nota no trae cámara")
    tapada = "(tapada el " in cam
    caja = [int(v) for v in nota["prop"]("caja").split(",")]
    pc = parse_camara(cam)
    if pc[2][2] <= caja[0] or pc[2][0] >= caja[2] or pc[2][3] <= caja[1] or pc[2][1] >= caja[3]:
        return r_("camara_tapada", "NO_APLICA", "la cámara cae fuera de la lámina: no hay nada que tapar")
    con_cara, sin_vision = [], False
    for l, im in zip(nota["laminas"], ims):
        r = M["mc"].rostro_en_camara(im, bb)
        if r is None:
            sin_vision = True
            break
        if r:
            con_cara.append(l["n"])
    if sin_vision:
        return r_("camara_tapada", "NO_COMPROBADO", "Apple Vision no disponible (falta pyobjc-framework-Vision)")
    if tapada:
        if con_cara:
            return r_("camara_tapada", "FALLA", f"la nota dice «tapada» y aún hay rostro en el recuadro en {len(con_cara)} láminas: {resumen_n(con_cara)}", con_cara)
        return r_("camara_tapada", "CUMPLE", f"cero rostros en el recuadro ampliado ×3 en las {len(ims)} láminas")
    det = f"cámara sobre la lámina marcada pero SIN tapar: rostro en {len(con_cara)} de {len(ims)} láminas"
    if not con_cara:
        return r_("camara_tapada", "CUMPLE", "cámara marcada sin tapar, pero ninguna lámina tiene rostro en el recuadro")
    if "(sin tapar, aceptado" in cam:
        return r_("camara_tapada", "REVISAR", det + " (aceptado en la nota)", con_cara)
    return r_("camara_tapada", "FALLA" if len(con_cara) >= ROSTRO_FALLA * len(ims) else "REVISAR", det, con_cara)


def buscar_respaldo(carpeta, nota, ims, explicito):
    if explicito:
        return explicito
    stem = os.path.splitext(os.path.basename(nota["ruta"]))[0]
    for d in sorted(glob.glob(os.path.join(RESPALDOS, f"*__{stem}")) + glob.glob(os.path.join(RESPALDOS, f"*__*__{stem}")), reverse=True):
        if os.path.isdir(os.path.join(d, "Láminas")):
            return d
    return None


def c_fuera_recuadro(nota, ims, g, M, respaldo):
    if not g or "(tapada el " not in nota["prop"]("camara"):
        return r_("fuera_recuadro", "NO_APLICA", "la cámara no está tapada")
    if not respaldo:
        return r_("fuera_recuadro", "NO_COMPROBADO", "no hay respaldo de las WebP antes de tapar (--respaldo DIR)")
    np, Image, ImageDraw = M["np"], M["Image"], M["ImageDraw"]
    malas, comparadas = [], 0
    for l, im in zip(nota["laminas"], ims):
        ruta = os.path.join(respaldo, "Láminas", os.path.basename(l["img"]))
        if not os.path.isfile(ruta):
            continue
        antes = Image.open(ruta).convert("RGB")
        if antes.size != im.size:
            continue
        comparadas += 1
        fuera = ~figura_mascara(Image, ImageDraw, im.width, im.height, crece(g, MARGEN_FUERA))
        d = np.abs(np.asarray(im).astype(int) - np.asarray(antes).astype(int)).max(axis=2)[fuera]
        if d.mean() > FUERA_MEDIA or (d > 24).mean() > FUERA_FRAC:
            malas.append(l["n"])
    if not comparadas:
        return r_("fuera_recuadro", "NO_COMPROBADO", f"el respaldo {os.path.basename(respaldo)} no tiene WebP del mismo tamaño que las actuales")
    if len(malas) > comparadas / 2:
        return r_("fuera_recuadro", "NO_COMPROBADO", f"el respaldo {os.path.basename(respaldo)} no corresponde a estas láminas ({len(malas)} de {comparadas} difieren)")
    if malas:
        return r_("fuera_recuadro", "FALLA", f"fuera del recuadro cambió la imagen en {len(malas)} de {comparadas} láminas comparadas: {resumen_n(malas)}", malas)
    return r_("fuera_recuadro", "CUMPLE", f"fuera del recuadro igual al respaldo en {comparadas} láminas ({os.path.basename(respaldo)})")


def c_relleno(nota, ims, g, M, respaldo=None):
    if not g or "(tapada el " not in nota["prop"]("camara"):
        return r_("relleno", "NO_APLICA", "la cámara no está tapada")
    np, Image, ImageDraw = M["np"], M["Image"], M["ImageDraw"]
    no_plano, no_unif, replica = [], [], []
    for l, im in zip(nota["laminas"], ims):
        a = np.asarray(im).astype(int)
        dentro = figura_mascara(Image, ImageDraw, im.width, im.height, crece(g, -3))
        if dentro.sum() < 30:
            continue
        px = a[dentro]
        if px.std(axis=0).max() > PLANO_STD:
            # Un cuadro rellenado con `camara --cuadros …,L|R|U|D` replica el borde limpio fila a fila (o columna a columna): no es plano
            # pero sí constante a lo largo del eje de réplica; sirve sobre un logo o una barra que sigue bajo la cámara y se anota como REVISAR.
            ys, xs = np.where(dentro)
            caja_ = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            if caja_.shape[0] >= 4 and caja_.shape[1] >= 4 and (caja_.std(axis=1).max() <= PLANO_STD or caja_.std(axis=0).max() <= PLANO_STD):
                replica.append(l["n"])
            else:
                no_plano.append(l["n"])
            continue
        # El anillo se mide en la lámina ANTES de tapar si hay respaldo (así se reproduce la decisión de `camara --auto`); si no, en la actual
        ref, color = a, np.median(px, axis=0)
        if respaldo:
            ruta = os.path.join(respaldo, "Láminas", os.path.basename(l["img"]))
            if os.path.isfile(ruta):
                antes = Image.open(ruta).convert("RGB")
                if antes.size == im.size:
                    ref = np.asarray(antes).astype(int)
                    color = None
        anillo = figura_mascara(Image, ImageDraw, im.width, im.height, crece(g, 8)) & ~figura_mascara(Image, ImageDraw, im.width, im.height, crece(g, 3))
        ap = ref[anillo]
        if color is None and len(ap):
            color = np.median(ap, axis=0)
        if len(ap) >= 30 and float((np.abs(ap - color).max(axis=1) <= 12).mean()) < ANILLO_UNIF:
            no_unif.append(l["n"])
    if no_plano:
        return r_("relleno", "FALLA", f"el relleno no es de un color plano en {len(no_plano)} láminas (tapado a medias): {resumen_n(no_plano)}", no_plano + no_unif)
    if replica:
        return r_("relleno", "REVISAR", f"relleno por réplica del borde (constante por fila o columna, no plano; mirar que no arrastre un logo o una barra ajena) en {len(replica)} láminas: {resumen_n(replica)}", replica + no_unif)
    if no_unif:
        return r_("relleno", "REVISAR", f"relleno plano, pero sobre un fondo no uniforme (disco sobre imagen, tabla o foto) en {len(no_unif)} láminas: {resumen_n(no_unif)}", no_unif)
    return r_("relleno", "CUMPLE", f"relleno plano sobre fondo uniforme en las {len(ims)} láminas")


def diff_laminas_ajenas(diff, rel):
    """Notas fuera de la clase `rel` con líneas «Láminas/L##.webp» cambiadas en el diff (git diff -U0).

    El archivo sale de «--- a/» y «+++ b/» (sin el tabulador final que git agrega a las rutas con espacios); una nota
    borrada («+++ /dev/null») conserva el nombre de «--- a/», en vez de heredar el de la nota anterior del diff. No
    cuenta la nota de láminas de otra clase que se regeneró a propósito: sus embeds cortos (`![[Láminas/L##.webp]]`)
    son suyos; si Obsidian la hubiera reescrito, quedarían con ruta larga, y eso lo detecta el `git grep` de c_enlaces.
    Una nota de láminas que solo perdió líneas (vaciada o borrada) sí cuenta."""
    lineas, archivo = {}, None
    for l in diff.splitlines():
        if l.startswith("diff --git "):
            archivo = None
        elif l.startswith("--- a/"):
            archivo = l[6:].rstrip("\t")
        elif l.startswith("+++ b/"):
            archivo = l[6:].rstrip("\t")
        elif l.startswith(("+++", "---")):
            continue
        elif l[:1] in "+-" and re.search(r"Láminas/L\d+\.webp", l):
            if archivo and not archivo.startswith(rel + "/"):
                lineas.setdefault(archivo, []).append(l)
    corto = re.compile(r"!\[\[Láminas/L\d+\.webp(?:\|[^\]]*)?\]\]")
    return [a for a, ls in lineas.items()
            if not (a.endswith(" (láminas).md") and any(x[0] == "+" for x in ls)
                    and all(corto.search(x) and "/Láminas/" not in x for x in ls))]


def c_enlaces(carpeta):
    rel = os.path.relpath(carpeta, RAIZ)

    def git(*a):
        return corre(["git", "-C", RAIZ, *a], text=True)
    rp = git("rev-parse", "--is-inside-work-tree")
    if rp.returncode == 124:
        return r_("enlaces", "NO_COMPROBADO", f"git pasó de {TOPE_CMD} s (¿OneDrive sincronizando?)")
    if rp.returncode:
        return r_("enlaces", "NO_COMPROBADO", "no hay repositorio git")
    gr = git("grep", "-n", "-E", r"!\[\[[^]|]*/Láminas/L[0-9]+\.webp", "--", "*.md", ":(exclude)00 Sistema")
    df = git("-c", "core.quotePath=false", "diff", "-U0", "--", "*.md")
    if 124 in (gr.returncode, df.returncode):
        return r_("enlaces", "NO_COMPROBADO", f"git pasó de {TOPE_CMD} s (¿OneDrive sincronizando?)")
    largos = gr.stdout.strip().splitlines()
    cambios = diff_laminas_ajenas(df.stdout, rel)
    if largos or cambios:
        det = []
        if largos:
            det.append(f"{len(largos)} embed(s) con ruta larga (p. ej. {largos[0][:110]})")
        if cambios:
            det.append(f"notas ajenas a la clase con líneas «Láminas/L##.webp» cambiadas sin commit (¿las reescribió Obsidian al renombrar?): {', '.join(cambios[:4])}")
        return r_("enlaces", "FALLA", "; ".join(det))
    return r_("enlaces", "CUMPLE", "ningún embed con ruta larga y ninguna nota ajena con embeds de lámina cambiados")


# ---------------------------------------------------------------- hoja de contacto
def hoja(nota, ims, informe, prefijo, M, por=12, ancho=420, cols=4):
    Image, ImageDraw = M["Image"], M["ImageDraw"]
    motivos = {}
    for c in informe:
        if c["estado"] in ("REVISAR", "FALLA"):
            for n in c["laminas"]:
                motivos.setdefault(n, []).append(c["id"])
    marc = sorted(motivos)
    por_n = {l["n"]: im for l, im in zip(nota["laminas"], ims)}
    nombre = {l["n"]: os.path.basename(l["img"]) for l in nota["laminas"]}
    for viejo in glob.glob(glob.escape(prefijo) + "_*.png"):    # hojas de una corrida anterior: no dejar páginas que ya no existen
        os.remove(viejo)
    salidas = []
    for h in range(0, len(marc), por):
        grupo = marc[h:h + por]
        th = []
        for n in grupo:
            im = por_n[n].resize((ancho, max(1, int(por_n[n].height * ancho / por_n[n].width))))
            # el rótulo va en una franja sobre la lámina, no encima: la etiqueta roja tapaba el título
            cinta = Image.new("RGB", (ancho, 22), (200, 0, 0))
            ImageDraw.Draw(cinta).text((6, 5), f"{nombre[n]}  " + ",".join(motivos[n]), fill=(255, 255, 255))
            t = Image.new("RGB", (ancho, 22 + im.height), (255, 255, 255))
            t.paste(cinta, (0, 0))
            t.paste(im, (0, 22))
            th.append(t)
        alto = max(t.height for t in th)
        filas = (len(th) + cols - 1) // cols
        lienzo = Image.new("RGB", (cols * (ancho + 8), filas * (alto + 8)), (255, 255, 255))
        for k, t in enumerate(th):
            lienzo.paste(t, ((k % cols) * (ancho + 8), (k // cols) * (alto + 8)))
        p = f"{prefijo}_{h // por + 1}.png"
        lienzo.save(p)
        salidas.append(p)
    return salidas


# ---------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser(description="Control automático de las láminas de una clase")
    ap.add_argument("carpeta")
    ap.add_argument("--completo", action="store_true")
    ap.add_argument("--respaldo")
    ap.add_argument("--video")
    ap.add_argument("--sin-hoja", action="store_true")
    ap.add_argument("--json", action="store_true")
    o = ap.parse_args()
    carpeta = os.path.abspath(o.carpeta if os.path.isabs(o.carpeta) else os.path.join(RAIZ, o.carpeta))
    import numpy as np
    from PIL import Image, ImageDraw
    spec = importlib.util.spec_from_file_location("marco_camara", os.path.join(os.path.dirname(os.path.abspath(__file__)), "marco_camara.py"))
    mc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mc)
    M = {"np": np, "Image": Image, "ImageDraw": ImageDraw, "mc": mc}
    nota = leer_nota(carpeta)
    falta = [l["n"] for l in nota["laminas"] if not l["img"] or not os.path.isfile(l["img"])]
    if falta:
        sys.exit(f"laminas_control: faltan las imágenes de {resumen_n(falta)}: corregir antes con `carpeta_clase.py revisar`")
    ims = [cargar(M, l["img"]) for l in nota["laminas"]]
    fig = figura_de_nota(nota)
    g, bb = fig if fig else (None, None)
    tapada = "(tapada el " in nota["prop"]("camara")
    respaldo = buscar_respaldo(carpeta, nota, ims, o.respaldo) if tapada else None

    video = buscar_video(carpeta, nota, o.video)
    informe = [c_duplicados(nota, ims, g, M), c_no_diapositiva(nota, ims, M), c_duracion(nota), c_huecos(nota, video, M), c_caja_video(nota, video, M),
               c_proporcion_caja(nota, video, M)]
    informe += c_texto_borde_y_camara(nota, ims, bb, tapada)
    informe = absolver_texto_borde(informe)
    informe += [c_camara_video(nota, carpeta, o.completo, M), c_camara_tapada(nota, ims, g, bb, M),
                c_fuera_recuadro(nota, ims, g, M, respaldo), c_relleno(nota, ims, g, M, respaldo), c_enlaces(carpeta), c_datos_paciente(nota)]
    orden = ["duplicados", "no_diapositiva", "duracion", "huecos", "caja_video", "proporcion_caja", "texto_borde", "plantilla", "camara_video", "camara_tapada", "fuera_recuadro", "relleno",
             "texto_camara", "enlaces", "datos_paciente"]
    informe.sort(key=lambda c: orden.index(c["id"]))
    peor = max(informe, key=lambda c: ORDEN[c["estado"]])["estado"]
    veredicto = "FALLA" if peor == "FALLA" else "REVISAR" if peor == "REVISAR" else "CUMPLE"
    hojas = [] if o.sin_hoja else hoja(nota, ims, informe, os.path.join(tempfile.gettempdir(), "laminas_control_" + re.sub(r"\W+", "_", os.path.basename(carpeta))[:40]), M)
    if o.json:
        print(json.dumps({"carpeta": os.path.relpath(carpeta, RAIZ), "n_laminas": len(ims), "veredicto": veredicto, "comprobaciones": informe,
                          "hojas": hojas, "respaldo": respaldo}, ensure_ascii=False))
    else:
        print(f"== Control de láminas: {os.path.relpath(carpeta, RAIZ)} ({len(ims)} láminas)")
        for c in informe:
            print(f"   [{c['estado']:<13}] {c['id']:<14} {c['detalle']}")
        sin = [c["id"] for c in informe if c["estado"] == "NO_COMPROBADO"]
        print(f"   Veredicto: {veredicto}" + (f" · sin comprobar: {', '.join(sin)}" if sin else ""))
        if respaldo:
            print(f"   Respaldo usado: {respaldo}")
        for h in hojas:
            print(f"   Hoja de contacto de las láminas marcadas: {h}")
    sys.exit(1 if veredicto == "FALLA" else 0)


if __name__ == "__main__":
    main()
