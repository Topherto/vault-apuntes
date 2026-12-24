"""Láminas de una clase a partir de su video, cuando el curso no entrega el PDF de las diapositivas.

Por omisión (--formato webp, desde el 2026-11-15) deja cada lámina a su tamaño nativo en «Láminas/L01.webp…» (WebP q80) y la
nota «<carpeta> (láminas).md» (tipo: laminas-clase) con, por lámina, sus minutos, su título, la imagen y su OCR. Con la nota
funcionan laminas.py (mapa, comando, apunte), referencias.py --cifras --extra y las citas «Lámina N» (ancla [[… (láminas)#L7]]).
Con --formato pdf deja «<carpeta> (láminas del video).pdf» (formato anterior: una lámina por página con capa de texto OCR).
--pdf-desde NOTA regenera un PDF desde la nota solo cuando se pide. El texto es OCR, NO el original: lo que sale de aquí se
confirma a ojo en la imagen (ver «Revisar a ojo»).

Uso (Python 3.13: las dependencias del OCR no tienen versión para 3.14):
  uv run -q --python 3.13 --with numpy --with pymupdf --with pillow --with rapidocr --with onnxruntime \
      --with pyobjc-framework-Vision python -I laminas_video.py VIDEO.mp4 [--salida PDF] [--caja x0,y0,x1,y1] \
      [--paso 2] [--sin-vision] [--sin-ocr] [--sin-marco] [--formato webp|pdf] [--tramo "0-72=x0,y0,x1,y1"] [--sin-segunda-pasada]
  ... laminas_video.py --pdf-desde "N. Nombre (láminas).md" [--salida PDF]
  ... laminas_video.py --recortar "N. Nombre (láminas).md" [--caja x0,y0,x1,y1] [--simular]
  ... laminas_video.py VIDEO.mp4 --vista [PNG]
  ... laminas_video.py VIDEO.mp4 --caja auto ...
  ... laminas_video.py VIDEO.mp4 --comprobar PDF

  --recortar   rehace solo el recorte de las WebP de una nota ya generada con la caja afinada a resolución completa
               (marco_camara.afinar_bordes: el escalón real del borde, ±4 px) o con --caja; reutiliza el último fotograma de cada racha
               (sus minutos), así que no repite segmentación ni OCR (~1 min por clase). Respalda las WebP previas fuera de OneDrive,
               actualiza `caja` y se niega con la nota sellada o la cámara tapada. --simular solo imprime la caja nueva.
  --comprobar  con la nota de láminas o con un PDF ya generado: repite la detección (con el OCR de RapidOCR solo para el filtro de repetidas, ~1-2 min) con la caja y el paso guardados en
               el PDF y compara el número de láminas y sus minutos (±1 paso). Sale con 0 si coinciden y con 1 si no.
               Se usa antes de reutilizar un PDF: el apunte cita «Lámina N» según ese PDF.
  --tramo      «desde-hasta=x0,y0,x1,y1» (segundos o m:ss; repetible o separado por «;»): una caja propia para ese tramo del video,
               para grabaciones cuyo encuadre cambia (curso K 5: zoom 63 % hasta 72 s y 71 % después). `--caja` rige fuera de los
               tramos; una racha no cruza el límite de dos tramos. Solo con --formato webp; queda en la propiedad `tramos` de la nota,
               que --comprobar lee y --recortar rechaza (2026-11-20).
  --caja       área de la lámina dentro del fotograma, en píxeles. Por defecto se calibra sola buscando los
               bordes del marco (la plantilla de diapositivas con marco por omisión: franja izquierda con la docente y el
               logo, lámina a la derecha). Si el video usa otra plantilla, pasar la caja a mano.
  --caja diapositiva  como auto, y además recorta cada lado hasta el borde recto persistente de la diapositiva cuando por fuera hay interfaz
               (oscura o estática: miniaturas y notas del editor de PowerPoint, columna de participantes de Zoom); marco_camara.diapositiva_en_caja.
               Para clases con el encuadre erróneo (control FALLA en caja_video); no es el modo por omisión porque una cabecera de plantilla también es estática.
  --caja auto  detecta la caja de la lámina sin LLM con marco_camara.py (cualquier plantilla, también a cuadro completo) en
               vez de calibrar() y muestra dónde está la cámara del docente. Solo MARCA la cámara: no la tapa (eso se
               decide mirando --vista y, si se aprueba, se aplica aparte). Falta decidir si pasa a ser el valor por omisión.
  --vista [PNG] no genera láminas: detecta la caja y la cámara en los primeros 15 min y guarda un fotograma con la lámina en
               verde y la cámara en rojo (círculo o rectángulo; naranja si hay movimiento pero ningún rostro), para
               aprobarlo a ojo. Sin PNG, lo deja en $TMPDIR.
  --sin-mascara con --caja auto y --formato webp, una cámara confirmada (rostro) que cae sobre la lámina se pinta de gris al
               SEGMENTAR: los gestos del docente dentro de la cámara no cuentan como cambio de lámina (curso I 5 daba 112
               láminas en vez de 58). Las láminas guardadas salen de fotogramas completos y no se tocan. La nota guarda
               `mascara_camara: true` y --comprobar repite la máscara desde su propiedad `camara`; una nota sin esa propiedad se
               comprueba sin máscara, como se generó. Con esta opción no se enmascara.
  --sin-marco  no descarta los fotogramas sin el marco de la plantilla con marco por omisión (contraste en el borde superior de la caja):
               hay que pasarlo con láminas a cuadro completo (curso E, Meet o PowerPoint exportado), donde ese filtro
               las descartaría todas. Queda anotado en los metadatos del PDF y `--comprobar` lo respeta.
  --sin-segunda-pasada  no hace la segunda pasada (paso 2b de «Cómo detecta»). Por omisión se hace y la nota guarda `segunda_pasada: 18`;
               --comprobar la repite solo en las notas con esa propiedad (las anteriores al 2026-12-18 se comprueban sin ella).
  --paso       segundos entre fotogramas muestreados (2 por defecto).
  --sin-vision solo RapidOCR (sin la segunda lectura ni la lista «Revisar a ojo»).
  --sin-ocr    solo imágenes, sin capa de texto (laminas.py mapa mostrará los títulos vacíos).

Cómo detecta las láminas:
  1. Calibra la caja con el perfil de bordes de 24 fotogramas repartidos por el video.
  2. Muestrea un fotograma cada --paso s dentro de la caja y mide cuánto cambia entre muestras: más de
     1,5 (escala 0-255) es un cambio de lámina o una animación; el ruido de compresión da menos de 1.
  2b. Segunda pasada (2026-12-18): en cada tramo de 20 s o más sin ninguna racha, segmenta de nuevo con umbral 18. Una diapositiva con
     video o animación en movimiento (ecografía, monitor) cambia más que 1,5 en toda su duración y la primera pasada no la ve; el
     cambio real de lámina sigue por encima de 18 (clase 20 de curso C: 23 a 157, la ecografía 2 a 15). Descarta las rachas nuevas
     con un rostro que ocupa ≥ 4 % de la lámina (el docente a pantalla completa en Zoom). Las repetidas las quita el filtro de siempre.
  3. Une las rachas estables que son la misma lámina en construcción (--fusion construccion, por omisión desde el
     2026-11-15: la racha siguiente añade contenido y no quita nada; --fusion titulo es la regla original, que fusiona
     láminas distintas con el mismo título) y guarda el ÚLTIMO fotograma de cada una, con la lámina ya completa. Descarta las rachas
     de una sola muestra (transiciones) y el fotograma sin marco de lámina (plantilla del curso).
     Si ese fotograma trae un aviso de Meet/Zoom en la banda inferior (recuadro gris oscuro, `tiene_aviso`), toma uno anterior de la misma
     racha sin aviso y sin otra diferencia fuera de esa banda (`sin_aviso`); si todos lo traen, avisa por stderr y deja el último.
  Prueba: clase 7 de curso D = 24 láminas, las mismas del PDF; clase 10 = 22 láminas.
  Límites: con --fusion titulo, dos láminas seguidas con el mismo título se fusionan; una lámina que aparece menos de 4 s
  puede perderse. Contrastar el número de láminas con la transcripción.

Cómo lee el texto:
  RapidOCR (PP-OCRv6 small, modelo multilingüe con español) escribe la capa de texto. Apple Vision
  (accurate, es-ES) da una segunda lectura independiente. Compara las líneas que ocupan el mismo lugar
  y lista, por lámina, las cifras y símbolos (< > ≤ ≥ ~ ± % °) que los dos motores no leen igual o que
  lee uno solo. Las líneas que solo ve Vision con confianza >= 0,8 se agregan a la capa; las de
  confianza menor (garabatos en texto diminuto) se descartan y se cuentan.
  Medición (clase 10, 59 cifras comprobadas a ojo): RapidOCR 97 %, Vision 90 %, juntos 100 %;
  Tesseract 68-78 % (descartado).
"""
import argparse
import difflib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vision_tope  # noqa: E402  Apple Vision en un proceso hijo con tope de tiempo
import tempfile
from collections import Counter
from importlib import metadata

import numpy as np
try:
    import pymupdf
except ImportError:   # laminas_control.py importa este módulo sin PyMuPDF (solo para la segunda pasada: c_huecos)
    pymupdf = None
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402

CRIT = re.compile(r"(?:\b[np]\s?[=<>]\s?)?[<>≤≥~±]?\d+(?:[.,]\d+)?[%°]?")  # cifra con su símbolo o su n=/p= pegado
ENTERO_CORTO = re.compile(r"\d{1,2}")  # 1-2 dígitos sueltos: números de ejes, viñetas y «7th»; no se listan como «solo un motor»
ANCHO_PAG = 720.0  # puntos: la página conserva la proporción de la lámina


def run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"falló {cmd[0]}: {r.stderr.decode(errors='replace')[:300]}")
    return r.stdout


def mmss(s):
    s = int(round(s))
    return f"{s // 60}:{s % 60:02d}"


def info_video(v):
    j = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", v]))
    return int(j["streams"][0]["width"]), int(j["streams"][0]["height"]), float(j["format"]["duration"])


def cargar_marco_camara():
    """marco_camara.py vive junto a este script; con python -I el directorio del script no está en sys.path."""
    import importlib.util
    espec = importlib.util.spec_from_file_location("marco_camara", os.path.join(os.path.dirname(os.path.abspath(__file__)), "marco_camara.py"))
    mod = importlib.util.module_from_spec(espec)
    espec.loader.exec_module(mod)
    return mod


def calibrar(v, W, H, dur, n=24):
    """Caja de la lámina (x0, y0, x1, y1). Suma el perfil de bordes de n fotogramas: así las líneas
    internas de una lámina concreta no desplazan el borde del marco."""
    pv, ph = np.zeros(H - 1), np.zeros(W - 1)
    for t in np.linspace(20, max(21, dur - 20), n):
        raw = run(["ffmpeg", "-v", "error", "-ss", f"{t:.1f}", "-i", v, "-frames:v", "1", "-vf", "format=gray",
                   "-f", "rawvideo", "-"])
        g = np.frombuffer(raw, np.uint8).reshape(H, W).astype(np.float32)
        pv += np.abs(np.diff(g[:, int(.27 * W):int(.98 * W)], axis=0)).mean(axis=1)
        ph += np.abs(np.diff(g[int(.18 * H):int(.83 * H), :], axis=1)).mean(axis=0)
    a, b = int(.055 * H), int(.185 * H)
    top = a + int(np.argmax(pv[a:b])) + 1
    c, d = int(.795 * H), int(.96 * H)
    bot = c + int(np.argmax(pv[c:d])) + 1
    e, f = int(.208 * W), int(.292 * W)
    izq = e + int(np.argmax(ph[e:f])) + 1
    return izq, top, W, bot


def sugerir_caja(v, W, H, dur, n=12):
    """Caja del contenido sin barras negras (letterbox o pilarbox), para sugerirla con --caja cuando la calibración
    de la plantilla con marco no corresponde. No quita paneles de participantes (Zoom): eso se decide mirando un fotograma."""
    acc = np.zeros((H, W), np.float32)
    for t in np.linspace(10, max(11, dur - 10), n):
        raw = run(["ffmpeg", "-v", "error", "-ss", f"{t:.1f}", "-i", v, "-frames:v", "1", "-vf", "format=gray",
                   "-f", "rawvideo", "-"])
        acc += np.frombuffer(raw, np.uint8).reshape(H, W).astype(np.float32)
    acc /= n
    cols, filas = np.where(acc.mean(axis=0) > 24)[0], np.where(acc.mean(axis=1) > 24)[0]
    if not len(cols) or not len(filas):
        return 0, 0, W, H
    return int(cols[0]), int(filas[0]), int(cols[-1]) + 1, int(filas[-1]) + 1


def bordes_cortados(R, margen=0.006):
    """Índices (desde 0) de las láminas con una línea de OCR pegada al borde de la caja: señal de que el recorte
    corta texto. Una caja bien puesta deja margen en las cuatro orillas."""
    return [k for k, lineas in enumerate(R)
            if any(l["b"][0] < margen or l["b"][2] > 1 - margen or l["b"][1] < margen or l["b"][3] > 1 - margen
                   for l in lineas)]


def mosaico(imgs, ruta, n=12, ancho=480):
    """Mosaico de n láminas repartidas por la clase (4 columnas), para mirar el recorte a ojo antes de seguir."""
    idx = sorted({round(i * (len(imgs) - 1) / max(1, min(n, len(imgs)) - 1)) for i in range(min(n, len(imgs)))})
    alto = int(round(imgs[0].size[1] * ancho / imgs[0].size[0]))
    filas = (len(idx) + 3) // 4
    lienzo = Image.new("RGB", (4 * ancho + 5 * 6, filas * alto + (filas + 1) * 6), (90, 90, 90))
    for j, k in enumerate(idx):
        lienzo.paste(imgs[k].resize((ancho, alto)), (6 + (j % 4) * (ancho + 6), 6 + (j // 4) * (alto + 6)))
    lienzo.save(ruta)
    return [k + 1 for k in idx]


MARGEN_MASCARA = 6   # px del video que se agregan hacia afuera de la cámara detectada al enmascararla
GRIS_MASCARA = 128.0


def mascara_de_camara(camara, caja, ancho, alto):
    """Matriz booleana (alto x ancho) de las muestras con la zona de la cámara. camara: {"circulo": (cx, cy, r)} o
    {"caja": (x0, y0, x1, y1)} en píxeles del video; caja: la de la lámina. None si no cae dentro de la caja."""
    x0, y0, x1, y1 = caja
    xs = x0 + (np.arange(ancho) + 0.5) * (x1 - x0) / ancho
    ys = y0 + (np.arange(alto) + 0.5) * (y1 - y0) / alto
    X, Y = np.meshgrid(xs, ys)
    if camara.get("circulo"):
        cx, cy, r = camara["circulo"]
        mk = (X - cx) ** 2 + (Y - cy) ** 2 <= (r + MARGEN_MASCARA) ** 2
    else:
        a, b, c, d = camara["caja"]
        mk = (X >= a - MARGEN_MASCARA) & (X <= c + MARGEN_MASCARA) & (Y >= b - MARGEN_MASCARA) & (Y <= d + MARGEN_MASCARA)
    return mk if mk.any() else None


def muestras(v, caja, paso, ancho=320, camara=None, desde=0, hasta=None):
    """Fotogramas en gris dentro de la caja, uno cada `paso` s. Con `camara` (círculo o rectángulo en píxeles del video), esa
    zona se pinta de un gris fijo: los gestos del docente no cuentan como cambio de lámina. Solo afecta a la segmentación;
    las láminas que se guardan salen de fotogramas completos. `desde`/`hasta` (s) limitan el muestreo a un tramo: la muestra i es
    el instante desde + i·paso."""
    x0, y0, x1, y1 = caja
    w, h = x1 - x0, y1 - y0
    alto = int(round(h * ancho / w / 2) * 2)
    corte = (["-ss", f"{desde:.2f}"] if desde else []) + (["-t", f"{hasta - desde:.2f}"] if hasta is not None else [])
    raw = run(["ffmpeg", "-v", "error", *corte, "-i", v, "-vf",
               f"fps=1/{paso},crop={w}:{h}:{x0}:{y0},scale={ancho}:{alto},format=gray", "-f", "rawvideo", "-"])
    m = np.frombuffer(raw, np.uint8).reshape(-1, alto, ancho).astype(np.float32)
    if camara:
        mk = mascara_de_camara(camara, caja, ancho, alto)
        if mk is not None:
            m[:, mk] = GRIS_MASCARA
    return m


def tiempo_s(t):
    """«75», «1:15» o «1:02:03» → segundos."""
    return sum(float(x) * 60 ** i for i, x in enumerate(reversed(t.strip().split(":"))))


def leer_tramos(txt, paso):
    """«0-70=355,203,1000,568; 700-900=…» (o con «:» en vez de «=», como en --tramo) → [(desde, hasta, caja)] en s, ordenados; el comienzo se
    redondea a un múltiplo de `paso` para que los índices de muestra coincidan con el tiempo. Sale con error si se solapan."""
    out = []
    for parte in [p for p in re.split(r"[;\n]", txt or "") if p.strip()]:
        m = re.fullmatch(r"\s*([\d:.]+)\s*-\s*([\d:.]+)\s*[=:]\s*(\d+),(\d+),(\d+),(\d+)\s*", parte)
        if not m:
            sys.exit(f"tramo mal escrito «{parte.strip()}»: se espera INI-FIN=x0,y0,x1,y1 (INI y FIN en s o m:ss)")
        d, h = round(tiempo_s(m.group(1)) / paso) * paso, tiempo_s(m.group(2))
        caja = tuple(int(g) for g in m.groups()[2:])
        if not (h > d and caja[2] > caja[0] and caja[3] > caja[1]):
            sys.exit(f"tramo «{parte.strip()}» vacío o con la caja al revés")
        out.append((d, h, caja))
    out.sort()
    for (_, h, _), (d2, _, _) in zip(out, out[1:]):
        if d2 < h:
            sys.exit("los tramos se solapan")
    return out


def tramos_a_texto(tramos):
    return "; ".join(f"{d:g}-{h:g}={','.join(map(str, c))}" for d, h, c in tramos)


def particion(caja, tramos, dur):
    """[(desde, hasta, caja)] que cubre el video entero: los tramos con su caja y, en los huecos, la caja base (hasta=None = fin del video)."""
    out, t = [], 0.0
    for d, h, c in tramos:
        if d > t:
            out.append((t, d, caja))
        out.append((d, h, c))
        t = h
    if t < dur:
        out.append((t, None, caja))
    return out


def detectar(v, caja, tramos, dur, paso, marco, tol, min_m, fusion, mascara, segunda=None):
    """Muestrea, segmenta y toma el último fotograma de cada racha, con la caja de cada tramo (sin tramos, es la caja única de siempre).
    Con `segunda` (umbral), hace la segunda pasada en los tramos sin lámina (segunda_pasada) y descarta las rachas nuevas que son la
    cámara del docente a pantalla completa (es_camara). Devuelve (ok, descartadas, cajas por lámina de ok). Una racha no cruza el
    límite de dos tramos."""
    ok, descartadas, cajas = [], [], []
    for desde, hasta, cj in (particion(caja, tramos, dur) if tramos else [(0, None, caja)]):
        m = muestras(v, cj, paso, camara=mascara, desde=desde, hasta=hasta)
        if len(m) == 0:
            continue
        off = round(desde / paso)
        fus = segmentar(m, min_muestras=min_m, fusion=fusion)
        extra = set(segunda_pasada(m, fus, paso, segunda, min_m, fusion)) if segunda else set()
        fus = [(a + off, b + off) for a, b in sorted(set(fus) | extra)]
        extra = {(a + off, b + off) for a, b in extra}
        o, d = fotogramas(v, cj, fus, paso, marco, tol)
        if extra:
            o2 = []
            for x in o:
                if (x[0], x[1]) in extra:
                    cam = es_camara(_fotograma(v, x[1] * paso), cj)
                    if cam:
                        print(f"  segunda pasada: {mmss(x[0] * paso)}–{mmss(x[1] * paso)} es la cámara del docente (rostro grande): se descarta", file=sys.stderr)
                        d.append(x)
                        continue
                    if cam is None:
                        print(f"  segunda pasada: {mmss(x[0] * paso)}–{mmss(x[1] * paso)} sin Vision para descartar la cámara: se conserva", file=sys.stderr)
                o2.append(x)
            print(f"  segunda pasada (umbral {segunda:g}): {sum((x[0], x[1]) in extra for x in o2)} láminas nuevas en los tramos sin lámina de {HUECO_MIN_S} s o más", file=sys.stderr)
            o = o2
        ok += o
        descartadas += d
        cajas += [cj] * len(o)
    return ok, descartadas, cajas


HUECO_MIN_S = 20      # s: tramo sin lámina desde el cual se hace la segunda pasada
T_SEGUNDA = 18.0      # umbral de cambio de la segunda pasada: en la clase 20 de curso C el cambio real de lámina da 23 a 157 y una ecografía en movimiento, 2 a 15
ROSTRO_GRANDE = 0.04  # fracción del cuadro ocupada por un rostro desde la cual una racha nueva es la cámara del docente (Zoom a pantalla completa 0,057-0,33; láminas con la cámara chica o fotos de pacientes 0,005-0,017)
ROSTRO_EN_CAJA = 0.25 # parte del rostro que debe caer dentro de la caja (curso F 7: la caja corta el rostro y Vision no lo ve en el recorte)


def huecos_de(fus, n, paso, minimo=HUECO_MIN_S):
    """Tramos de muestras [(i0, i1)] de `minimo` s o más sin ninguna racha de `fus` (también antes de la primera y tras la última)."""
    lim = [(-1, -1)] + list(fus) + [(n, n)]
    return [(b0 + 1, a1 - 1) for (_, b0), (a1, _) in zip(lim, lim[1:]) if (a1 - 1 - b0) * paso >= minimo and a1 - b0 >= 3]


def segunda_pasada(m, fus, paso, umbral, min_muestras, fusion):
    """Rachas nuevas en los tramos sin lámina: una diapositiva con video o animación (ecografía, monitor) cambia más que el umbral
    normal en toda su duración y la primera pasada no la ve; con `umbral` (T_SEGUNDA) sí, y un cambio de lámina lo sigue superando.
    Reprodujo las 8 láminas recuperadas a mano en la clase 20 de curso C y la L7 de la 13 (2026-12-14)."""
    extra = []
    for h0, h1 in huecos_de(fus, len(m), paso):
        extra += [(x + h0, y + h0) for x, y in segmentar(m[h0:h1 + 1], t_cambio=umbral, min_muestras=min_muestras, fusion=fusion)]
    return extra


def es_camara(im, caja):
    """True si Vision halla en el cuadro completo `im` un rostro que ocupa ROSTRO_GRANDE o más del cuadro y cae al menos en
    ROSTRO_EN_CAJA dentro de `caja` (el docente a pantalla completa en Zoom, no una diapositiva); None sin Vision. Se busca en el
    cuadro y no en el recorte porque la caja puede cortar el rostro y Vision no reconoce medio rostro."""
    b = io.BytesIO()
    im.convert("RGB").save(b, "PNG")
    try:
        R = vision_tope.rostros(b.getvalue())
    except vision_tope.VisionTope:
        return None
    if R is None:
        return None
    W, H = im.size
    kx0, ky0, kx1, ky1 = caja[0] / W, caja[1] / H, caja[2] / W, caja[3] / H
    for a, e, c, d in R:
        area = (c - a) * (d - e)
        dentro = max(0.0, min(c, kx1) - max(a, kx0)) * max(0.0, min(d, ky1) - max(e, ky0))
        if area >= ROSTRO_GRANDE and dentro >= ROSTRO_EN_CAJA * area:
            return True
    return False


def es_construccion(a, b, max_quitado=0.002):
    """True si b es la misma lámina que a con contenido añadido (animación que va mostrando partes): el fondo es el mismo y casi
    nada de lo que había en a desapareció. Una lámina distinta con el mismo título quita el cuerpo anterior (viñetas, tabla,
    figura) y se separa. a y b: fotogramas en gris, 0-255."""
    if abs(float(np.median(a)) - float(np.median(b))) > 15:
        return False
    fondo = float(np.median(a))
    da, db = np.abs(a - fondo), np.abs(b - fondo)
    quitado = float(((da > 40) & (db < 20)).mean())
    anadido = float(((db > 40) & (da < 20)).mean())
    return quitado <= max(max_quitado, 0.1 * anadido) and quitado < 0.01


def segmentar(m, t_cambio=1.5, t_titulo=3.0, min_muestras=2, fusion="titulo"):
    """Rachas estables de muestras; une las que son la misma lámina en construcción.
    fusion="titulo" (original): une las que conservan el título (la franja superior); fusiona láminas distintas con el mismo
    título (plantillas con el título de la sección fijo en todas).
    fusion="construccion": une solo si la racha siguiente añade contenido a la anterior sin quitar nada (es_construccion)."""
    d = np.abs(np.diff(m, axis=0)).mean(axis=(1, 2))
    rachas, ini = [], 0
    for i, a in enumerate(d, 1):
        if a > t_cambio:
            rachas.append((ini, i - 1))
            ini = i
    rachas.append((ini, len(m) - 1))
    rachas = [r for r in rachas if r[1] - r[0] + 1 >= min_muestras]
    fus, cuarto = [], m.shape[1] // 4
    for r in rachas:
        if fus and (np.abs(m[fus[-1][1], :cuarto] - m[r[0], :cuarto]).mean() < t_titulo if fusion == "titulo"
                    else es_construccion(m[fus[-1][1]], m[r[0]])):
            fus[-1] = (fus[-1][0], r[1])
        else:
            fus.append(r)
    return fus


AVISO_BANDA = 0.12         # fracción inferior de la lámina donde Meet/Zoom ponen sus avisos («abandonó la reunión», «X se unió»)
AVISO_BLOQUES = 0.02        # fracción de bloques de 8x8 px de esa banda llenos de gris oscuro desde la cual hay un aviso (sin aviso 0; con aviso 0,11 a 0,22)
AVISO_RETROCESO = (1, 2, 3, 5, 8)   # muestras hacia atrás que se prueban dentro de la racha


def tiene_aviso(im, B=8):
    """Aviso transitorio de la plataforma (recuadro gris oscuro sólido) en la banda inferior de la lámina recortada.
    Se cuentan bloques llenos de gris (50 a 110, sin color): el texto negro y los trazos finos no llenan un bloque (en curso F 2b las
    láminas de texto y de ECG daban falsos positivos con el simple conteo de píxeles oscuros)."""
    a = np.asarray(im.convert("RGB"), dtype=np.int16)[int(im.height * (1 - AVISO_BANDA)):]
    mx, mn = a.max(axis=2), a.min(axis=2)
    m = (mx < 110) & (mx >= 50) & (mx - mn < 25)
    h, w = (m.shape[0] // B) * B, (m.shape[1] // B) * B
    return float((m[:h, :w].reshape(h // B, B, w // B, B).mean(axis=(1, 3)) > 0.95).mean()) > AVISO_BLOQUES


def _fotograma(v, t):
    png = run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", v, "-frames:v", "1",
               "-f", "image2pipe", "-vcodec", "png", "-"])
    return Image.open(io.BytesIO(png)).convert("RGB")


def sin_aviso(v, caja, a, b, paso, im):
    """El fotograma del final de la racha puede traer un aviso de Meet/Zoom que dura unos segundos: se prueba hacia atrás
    dentro de la misma racha y se toma el más tardío que no lo trae y no difiere del último fuera de la banda del aviso
    (si difiriera, sería otro estado de la construcción). Devuelve (imagen, True si quedó sin aviso)."""
    rec = im.crop(caja)
    if not tiene_aviso(rec):
        return im, True
    corte = int(rec.height * (1 - AVISO_BANDA))
    g0 = np.asarray(rec.convert("L"), dtype=np.float32)[:corte]
    for k in AVISO_RETROCESO:
        if b - k < a:
            break
        alt = _fotograma(v, (b - k) * paso)
        r2 = alt.crop(caja)
        if not tiene_aviso(r2) and np.abs(np.asarray(r2.convert("L"), dtype=np.float32)[:corte] - g0).mean() < 2.0:
            return alt, True
    return im, False


def fotogramas(v, caja, fus, paso, marco=True, tol=0):
    """Último fotograma de cada racha, a tamaño completo. Descarta el que no trae marco de lámina
    (la plantilla del curso): el contraste en el borde superior de la caja es ~3 frente a >50.
    tol: con la caja automática el borde no cae en la fila exacta de la calibración; se toma el mayor contraste
    en ±tol filas alrededor de y0."""
    x0, y0, x1, y1 = caja
    ok, descartadas = [], []
    for a, b in fus:
        im = _fotograma(v, b * paso)
        im, limpio = sin_aviso(v, caja, a, b, paso, im)
        if not limpio:
            print(f"  aviso: la lámina de {mmss(a * paso)} a {mmss(b * paso)} trae un aviso de la plataforma en todos los "
                  f"fotogramas probados de su racha; queda el último", file=sys.stderr)
        g = np.asarray(im.convert("L"), dtype=np.float32)
        xa, xb = x0 + (x1 - x0) // 10, x1 - (x1 - x0) // 10
        contraste = max(float(np.abs(g[min(max(y0 + d + 3, 0), g.shape[0] - 1), xa:xb] - g[min(max(y0 + d - 4, 0), g.shape[0] - 1), xa:xb]).mean())
                        for d in range(-tol, tol + 1))
        (ok if (contraste >= 15 or not marco) else descartadas).append((a, b, contraste, im.crop(caja)))
    return ok, descartadas


# --- OCR ---------------------------------------------------------------------------------------------

def ocr_rapidocr(rutas):
    try:
        from rapidocr import LangDet, LangRec, ModelType, OCRVersion, RapidOCR
    except ImportError:
        sys.exit("falta rapidocr: ejecutar con uv run --python 3.13 --with rapidocr --with onnxruntime (ver encabezado)")
    eng = RapidOCR(params={"Global.log_level": "warning", "Det.ocr_version": OCRVersion.PPOCRV6, "Det.model_type": ModelType.SMALL,
                           "Det.lang_type": LangDet.CH, "Rec.ocr_version": OCRVersion.PPOCRV6,
                           "Rec.model_type": ModelType.SMALL, "Rec.lang_type": LangRec.CH})
    out = []
    for ruta in rutas:
        W, H = Image.open(ruta).size
        r = eng(ruta)
        lineas = []
        if r.txts is not None:
            for box, t, c in zip(r.boxes, r.txts, r.scores):
                xs, ys = [float(p[0]) for p in box], [float(p[1]) for p in box]
                lineas.append({"t": str(t), "c": float(c), "b": [min(xs) / W, min(ys) / H, max(xs) / W, max(ys) / H]})
        out.append(lineas)
    return out, f"RapidOCR {metadata.version('rapidocr')} (PP-OCRv6 small)"


def ocr_vision(rutas):
    # en un proceso hijo con tope de tiempo y un reintento (vision_tope): una lámina en la que Vision no respondió
    # queda solo con RapidOCR y se avisa
    out, sin_respuesta = [], []
    for i, ruta in enumerate(rutas, 1):
        try:
            lineas = vision_tope.ocr(ruta=ruta, correccion=True)
        except vision_tope.VisionTope:
            sin_respuesta.append(i)
            lineas = []
        except RuntimeError as e:
            sys.exit(f"Apple Vision falló en {ruta}: {e}")
        if lineas is None:
            return None, "Apple Vision no disponible (falta pyobjc-framework-Vision o no es macOS)"
        out.append(lineas)
    nota = f"; sin respuesta en {len(sin_respuesta)} lámina(s): {sin_respuesta}" if sin_respuesta else ""
    return out, f"Apple Vision (accurate, es-ES; macOS {platform.mac_ver()[0]}){nota}"


def tokens(t):
    return Counter(CRIT.findall(t.replace("−", "-")))


def inter(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0.0


def area(a):
    return max(1e-9, (a[2] - a[0]) * (a[3] - a[1]))


def mismo_lugar(a, b):
    i = inter(a["b"], b["b"])
    return i / area(a["b"]) >= 0.5 or i / area(b["b"]) >= 0.5


def fusionar(R, V, conf_min=0.8):
    """R: líneas de RapidOCR (escriben la capa). V: líneas de Vision o None.
    Devuelve (líneas para la capa, discrepancias, cobertura, nº de líneas de Vision descartadas).
      discrepancias: líneas que ocupan el mismo lugar y cuyas cifras o símbolos difieren en AMBOS lados
                     (p. ej. «<38» frente a «<38°»): (RapidOCR, Vision, confianza de Vision).
      cobertura:     cifras que lee un solo motor, sin equivalente en el otro: {"RapidOCR": Counter, "Vision": Counter}."""
    capa, disc, bajas = list(R), [], 0
    cob = {"RapidOCR": Counter(), "Vision": Counter()}
    if V is None:
        return capa, disc, cob, bajas
    casadas_r = set()
    for v in V:
        rs = [i for i, r in enumerate(R) if mismo_lugar(v, r)]
        casadas_r.update(rs)
        tv = tokens(v["t"])
        if rs:
            tr = Counter()
            for i in rs:
                tr += tokens(R[i]["t"])
            solo_r, solo_v = tr - tv, tv - tr
            if solo_r and solo_v:
                disc.append((" ".join(solo_r.elements()), " ".join(solo_v.elements()), v["c"]))
            else:
                cob["RapidOCR"] += solo_r
                cob["Vision"] += solo_v
        elif v["c"] >= conf_min:
            capa.append(v)
            cob["Vision"] += tv
        else:
            bajas += 1
    for i, r in enumerate(R):
        if i not in casadas_r:
            cob["RapidOCR"] += tokens(r["t"])
    for k in cob:
        cob[k] = Counter({t: n for t, n in cob[k].items() if not ENTERO_CORTO.fullmatch(t)})
    return capa, disc, cob, bajas


def titulo(lineas):
    """Líneas más grandes de la zona superior (el título puede ocupar dos); si no hay, la más grande."""
    def alto(l):
        return l["b"][3] - l["b"][1]
    cand = [l for l in lineas if l["b"][1] < 0.35 and len(l["t"].strip()) > 3] or \
           [l for l in lineas if len(l["t"].strip()) > 3]
    if not cand:
        return ""
    mx = max(alto(l) for l in cand)
    return " ".join(l["t"].strip() for l in sorted((l for l in cand if alto(l) >= 0.85 * mx), key=lambda l: l["b"][1]))


# --- repetidas y fugaces -----------------------------------------------------------------------------

VENTANA_DUP = 15     # láminas previas con las que se compara cada una (ABAB, y un regreso a una lámina tras un paréntesis de Zoom)
DUP_PIXEL = 24       # niveles de gris desde los cuales un píxel «cambió»
DUP_FRAC = 0.01      # fracción de píxeles cambiados por debajo de la cual dos láminas son la misma imagen
DUP_TEXTO = 0.97     # similitud mínima del OCR para llamarlas repetidas
CORTA_S = 2          # una lámina de esta duración (o menos) sin contenido es una transición, no una lámina
POCO_TEXTO = 20      # caracteres de OCR por debajo de los cuales una lámina fugaz «no tiene contenido»
SALTO_AVISO = 120    # s: un tramo así entre dos láminas sin ninguna detectada se avisa


def _norm_ocr(lineas):
    return " ".join(re.sub(r"[^0-9a-záéíóúñü]+", " ", l["t"].lower()).strip() for l in lineas).strip()


def repetidas(imgs, R, ok, paso, caja, mascara=None, ancho=192):
    """Quita las láminas que repiten otra de las VENTANA_DUP anteriores que se conservan (misma imagen con la cámara enmascarada y
    mismo texto de OCR) y las fugaces sin contenido. Si la repetida es la inmediata anterior, esa se alarga hasta el fin de la
    repetida (no se pierde el tiempo). Devuelve (índices que se quitan → motivo, ok con los fines alargados)."""
    peq = []
    for im in imgs:
        a = np.asarray(im.convert("L").resize((ancho, max(1, round(im.height * ancho / im.width))), Image.BILINEAR), dtype=np.float32)
        if mascara:
            mk = mascara_de_camara(mascara, caja, a.shape[1], a.shape[0])
            if mk is not None:
                a = np.where(mk, np.nan, a)
        peq.append(a)
    texto = [_norm_ocr(r) for r in R]
    ok, quitar, vivas = list(ok), {}, []
    for k in range(len(imgs)):
        a0, b0 = ok[k][0], ok[k][1]
        if (b0 - a0) * paso <= CORTA_S and len(texto[k]) < POCO_TEXTO:
            quitar[k] = f"dura {(b0 - a0) * paso:g} s y casi no tiene texto"
            continue
        for j in reversed(vivas[-VENTANA_DUP:]):
            if peq[j].shape != peq[k].shape:
                continue
            d = np.abs(peq[j] - peq[k])
            d = d[~np.isnan(d)]
            frac = float((d > DUP_PIXEL).mean()) if d.size else 1.0
            ta, tb = texto[j], texto[k]
            sim = difflib.SequenceMatcher(None, ta, tb).ratio() if (len(ta) >= 20 and len(tb) >= 20) else (1.0 if ta == tb else 0.0)
            if frac < DUP_FRAC and sim >= DUP_TEXTO:
                quitar[k] = f"repite L{j + 1} (originales; {frac * 100:.2f} % de píxeles distintos, texto {sim:.2f})"
                if j == vivas[-1]:
                    ok[j] = (ok[j][0], ok[k][1], ok[j][2], ok[j][3])
                break
        else:
            vivas.append(k)
    return quitar, ok


def saltos(ok, paso, minimo=SALTO_AVISO):
    """Tramos del video más largos que `minimo` s entre una lámina y la siguiente: no se detectó ninguna lámina (salida de la
    presentación, editor, Zoom) y pudo perderse una diapositiva. [(inicio s, fin s)]."""
    return [(ok[k][1] * paso, ok[k + 1][0] * paso) for k in range(len(ok) - 1) if (ok[k + 1][0] - ok[k][1]) * paso > minimo]


# --- PDF ---------------------------------------------------------------------------------------------

def escribir_pdf(salida, imgs, capas, meta):
    doc = pymupdf.open()
    fuente = pymupdf.Font("helv")
    for im, lineas in zip(imgs, capas):
        w, h = im.size
        k = ANCHO_PAG / w
        p = doc.new_page(width=ANCHO_PAG, height=round(h * k, 2))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=88)
        p.insert_image(p.rect, stream=buf.getvalue())
        for l in sorted(lineas, key=lambda l: (round(l["b"][1] * 60), l["b"][0])):
            x0, y0, x1, y1 = (l["b"][0] * w * k, l["b"][1] * h * k, l["b"][2] * w * k, l["b"][3] * h * k)
            alto = max(y1 - y0, 3.0)
            lado = min(alto, x1 - x0) if alto > 1.2 * (x1 - x0) else alto  # texto vertical (ejes): su lado corto
            # Tamaño por pasos de 3 pt: las líneas de un mismo título quedan iguales y laminas.py toma la primera
            fs = max(3.0, round(lado * 0.8 / 3.0) * 3.0)
            nat = fuente.text_length(l["t"], fs)
            if nat <= 0:
                continue
            sx = min(max((x1 - x0) / nat, 0.3), 3.0)
            yb = y1 - 0.2 * alto
            try:
                tw = pymupdf.TextWriter(p.rect)
                tw.append((x0, yb), l["t"], font=fuente, fontsize=fs)
                tw.write_text(p, render_mode=3, morph=(pymupdf.Point(x0, yb), pymupdf.Matrix(sx, 0, 0, 1, 0, 0)))
            except Exception as e:  # un carácter sin glifo no debe tumbar la lámina
                print(f"  aviso: línea omitida de la capa de texto ({l['t'][:30]!r}): {e}", file=sys.stderr)
    doc.set_metadata(meta)
    doc.save(salida, deflate=True)


# --- Nota de láminas (WebP + .md) --------------------------------------------------------------------

CALIDAD_WEBP = 80
ESCAPE_INICIO = re.compile(r"^(\s*)(?:([#>*+\-])|(\d+)([.)]))(?=\s)")


def md_linea(t):
    """Línea de OCR segura para Markdown: sin etiquetas (#palabra), listas ni encabezados accidentales."""
    t = t.strip()
    t = re.sub(r"(?<![\\\w])#(?=\w)", r"\\#", t)
    return ESCAPE_INICIO.sub(lambda m: m.group(1) + (f"\\{m.group(2)}" if m.group(2) else f"{m.group(3)}\\{m.group(4)}"), t)


def texto_ocr(lineas):
    """Líneas de la lámina en orden de lectura (de arriba abajo, y de izquierda a derecha en la misma fila)."""
    filas = sorted(lineas, key=lambda l: (round(l["b"][1] * 60), l["b"][0]))
    return [md_linea(l["t"]) for l in filas if l["t"].strip()]


def escribir_webp(carpeta, imgs):
    """Guarda cada lámina a su tamaño nativo en Láminas/L01.webp… (WebP q80). Devuelve las rutas relativas a la carpeta."""
    os.makedirs(os.path.join(carpeta, "Láminas"), exist_ok=True)
    rutas = []
    for k, im in enumerate(imgs, 1):
        rel = f"Láminas/L{k:02d}.webp"
        im.save(os.path.join(carpeta, rel), "WEBP", quality=CALIDAD_WEBP, method=6)
        rutas.append(rel)
    return rutas


def escribir_nota(salida, clase, video, rutas, ok, paso, titulos, capas, disc_l, cob_l, props):
    """Nota «N. Nombre (láminas).md»: una sección «## L7» por lámina (el ancla [[nota#L7]] cita la lámina) con su imagen, sus
    minutos en el video, su título y su OCR. Los datos para --comprobar van en las propiedades y en la línea de minutos."""
    def lista(x):
        return "\n".join(f"  - {v}" for v in x)
    fm = ["---", "tipo: laminas-clase", f'clase: "{clase}"', f'video: "[[{video}]]"',
          f"n_laminas: {len(ok)}", f'caja: "{props["caja"]}"']
    if props.get("tramos"):
        fm.append(f'tramos: "{props["tramos"]}"')   # caja distinta por intervalo (cambio de zoom del video); `caja` rige fuera de ellos
    fm += [f"paso: {paso:g}", f'marco: {props["marco"]}']
    if props.get("tol"):
        fm.append(f"tolerancia_marco: {props['tol']}")
    if props.get("min_muestras", 2) != 2:
        fm.append(f"min_muestras: {props['min_muestras']}")
    fm.append(f'origen_caja: {props["origen"]}')
    if props.get("fusion") == "construccion":
        fm.append("fusion: construccion")
    if props.get("segunda"):
        fm.append(f"segunda_pasada: {props['segunda']:g}")   # umbral de la segunda pasada en los tramos sin lámina; --comprobar la repite
    if props.get("mascara_camara"):
        fm.append("mascara_camara: true")   # la cámara se pintó de gris al segmentar; --comprobar la repite desde `camara`
    fm.append(f'camara: "{props["camara"]}"' if props.get("camara") else 'camara: "ninguna detectada"')
    fm.append("ocr:\n" + lista(f'"{m}"' for m in props["motores"]) if props["motores"] else "ocr: []")
    fm.append(f"generado: {props['hoy']}")
    fm.append("calidad:")   # el sello de calidad «revisada a ojo» (fecha y nota) lo escribe laminas_clase.py sellar
    fm.append("---")
    L = fm + ["", f"# Láminas: {clase}", "",
              f"Láminas sacadas del video, no el original del curso: el texto bajo cada imagen es OCR ({'; '.join(props['motores']) or 'sin OCR'}) "
              "y las cifras se confirman en la imagen. Cita: `[[…(láminas)#L7]]`.", ""]
    for k, ((a, b, _, _), ruta) in enumerate(zip(ok, rutas), 1):
        L += [f"## L{k}", "", f"**{mmss(a * paso)}–{mmss(b * paso)}**" + (f" · {md_linea(titulos[k - 1])}" if titulos[k - 1] else ""), "",
              f"![[{ruta}]]", ""]
        txt = texto_ocr(capas[k - 1])
        if txt:
            L += ["> [!quote]- Texto de la lámina (OCR)"] + [f"> {t}" for t in txt] + [""]
        rev = [f"RapidOCR «{r}» · Vision «{v}»" + (" (dudosa)" if c < 0.8 else "") for r, v, c in disc_l[k - 1]]
        for motor, cnt in (cob_l[k - 1] or {}).items():
            if cnt:
                rev.append(f"solo {motor}: " + " ".join(f"{t}×{cnt[t]}" if cnt[t] > 1 else t for t in sorted(cnt))[:150])
        if rev:
            L += ["> [!warning]- Revisar a ojo"] + [f"> - {md_linea(t)}" for t in rev] + [""]
    with open(salida, "w", encoding="utf-8") as f:
        f.write("\n".join(L).rstrip() + "\n")


def pdf_desde_nota(nota, salida=None):
    """PDF «<clase> (láminas).pdf» armado desde la nota de láminas y sus WebP: una lámina por página, con su texto OCR como capa
    invisible (el de la nota, que ya trae el escape de Markdown: se quita). Sin cajas de texto: la capa es solo para buscar."""
    t = open(nota, encoding="utf-8").read()
    carpeta = os.path.dirname(os.path.abspath(nota))
    salida = salida or re.sub(r"\.md$", ".pdf", os.path.abspath(nota))
    if os.path.exists(salida):
        sys.exit(f"ya existe {salida}: borrarlo o usar --salida")
    secs = re.split(r"^(?=## L\d+\s*$)", t, flags=re.M)[1:]
    if not secs:
        sys.exit(f"{nota} no tiene secciones «## L#»")
    doc = pymupdf.open()
    fuente = pymupdf.Font("helv")
    for sec in secs:
        m = re.search(r"^!\[\[([^\]]+\.webp)\]\]", sec, re.M)
        if not m or not os.path.isfile(os.path.join(carpeta, m.group(1))):
            sys.exit(f"falta la imagen de una sección de {nota}: {m.group(1) if m else '(sin imagen)'}")
        im = Image.open(os.path.join(carpeta, m.group(1))).convert("RGB")
        k = ANCHO_PAG / im.size[0]
        p = doc.new_page(width=ANCHO_PAG, height=round(im.size[1] * k, 2))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=88)
        p.insert_image(p.rect, stream=buf.getvalue())
        texto = [re.sub(r"\\([#>*+\-.)])", r"\1", l[2:]) for l in sec.splitlines() if l.startswith("> ") and not l.startswith("> [!")]
        y = 8.0
        for l in texto:
            try:
                tw = pymupdf.TextWriter(p.rect)
                tw.append((4, y), l, font=fuente, fontsize=4)
                tw.write_text(p, render_mode=3)
            except Exception:
                pass
            y += 5
    doc.set_metadata({"title": f"Láminas: {os.path.basename(salida)[:-4]}", "creator": "laminas_video.py",
                      "producer": f"PyMuPDF {pymupdf.__version__}; regenerado desde {os.path.basename(nota)}",
                      "subject": "PDF regenerado desde la nota de láminas (WebP q80 + OCR de la nota); la nota es la fuente."})
    doc.save(salida, deflate=True)
    print(f"→ {salida} ({len(secs)} páginas, {os.path.getsize(salida) / 1e6:.2f} MB)")


def recortar_nota(nota, caja_nueva=None, simular=False):
    """Rehace SOLO el recorte de las WebP de una nota de láminas ya generada, con la caja afinada a resolución completa
    (marco_camara.afinar_bordes) o con --caja. No repite la segmentación ni el OCR: cada imagen es el último fotograma de su racha
    (el segundo `fin` de su sección), recortado a la caja nueva con el mismo WebP q80. Respalda las WebP anteriores en
    <respaldos>/laminas/recorte-previo/ (fuera de OneDrive) y actualiza `caja` en la nota. Se niega si la nota está sellada
    (las imágenes cambian: hay que volver a mirarlas) o con la cámara tapada (las WebP ya tienen el relleno: se rehace con lote_laminas.py)."""
    t = open(nota, encoding="utf-8").read()
    fm = t.split("---", 2)[1] if t.startswith("---") else ""
    carpeta = os.path.dirname(os.path.abspath(nota))
    mcaja = re.search(r'^caja: "(\d+),(\d+),(\d+),(\d+)"', fm, re.M)
    mv = re.search(r'^video: "\[\[([^\]|]+)', fm, re.M)
    if not (mcaja and mv):
        sys.exit(f"{nota} no trae `caja` y `video` en sus propiedades")
    if re.search(r"^tramos: *\S", fm, re.M):
        sys.exit(f"{nota} tiene cajas por tramo (`tramos`): --recortar usa una sola caja; rehacer la clase con laminas_video.py --tramo")
    if re.search(r"^calidad: *\S", fm, re.M):
        sys.exit(f"{nota} está sellada (calidad): al cambiar las imágenes hay que volver a mirarlas; quitar el sello a mano o rehacer la clase")
    if re.search(r"^camara: .*tapada el", fm, re.M):
        sys.exit(f"{nota} tiene la cámara tapada: las WebP llevan el relleno y rehacerlas lo perdería; rehacer la clase con lote_laminas.py")
    video = os.path.join(carpeta, mv.group(1))
    if not os.path.exists(video):
        sys.exit(f"no existe el video {video}")
    secc = re.findall(r"^\*\*(\d+):(\d\d)–(\d+):(\d\d)\*\*[^\n]*\n+!\[\[([^\]|]+\.webp)", t, re.M)
    if len(secc) < 3:
        sys.exit(f"{nota}: solo se reconocen {len(secc)} láminas con minutos e imagen")
    W, H, _ = info_video(video)
    caja = tuple(int(g) for g in mcaja.groups())
    if caja_nueva is None:
        mc = cargar_marco_camara()
        mids = [(int(a) * 60 + int(b) + int(c) * 60 + int(d)) / 2 for a, b, c, d, _ in secc]
        ts = [mids[int(i)] for i in np.linspace(0, len(mids) - 1, min(9, len(mids)))]
        caja_nueva = mc.afinar_bordes(video, W, H, ts, caja)
    x0, y0, x1, y1 = caja_nueva
    if not (0 <= x0 < x1 <= W and 0 <= y0 < y1 <= H) or max(abs(a - b) for a, b in zip(caja, caja_nueva)) > 8:
        sys.exit(f"caja nueva {caja_nueva} fuera del cuadro o muy distinta de {caja}: no se toca nada")
    print(f"caja {','.join(map(str, caja))} → {','.join(map(str, caja_nueva))} (cambio {[b - a for a, b in zip(caja, caja_nueva)]})")
    if caja_nueva == caja:
        print("la caja ya está afinada: nada que rehacer")
        return
    if simular:
        print(f"simulación: se rehacerían {len(secc)} WebP")
        return
    import tempfile, datetime
    resp = os.path.join(os.path.join(cv.RESPALDOS, "laminas", "recorte-previo"), f"{datetime.date.today().isoformat()}__{os.path.basename(carpeta)}")
    nuevas = []
    with tempfile.TemporaryDirectory() as d:
        for k, (a, b, c, dd, rel) in enumerate(secc):
            seg = int(c) * 60 + int(dd)
            png = run(["ffmpeg", "-v", "error", "-ss", f"{seg:.2f}", "-i", video, "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"])
            im = Image.open(io.BytesIO(png)).convert("RGB").crop(caja_nueva)
            tmp = os.path.join(d, f"{k:03d}.webp")
            im.save(tmp, "WEBP", quality=CALIDAD_WEBP, method=6)
            nuevas.append((tmp, os.path.join(carpeta, rel)))
        os.makedirs(resp, exist_ok=True)
        for tmp, dest in nuevas:
            if os.path.exists(dest) and not os.path.exists(os.path.join(resp, os.path.basename(dest))):   # el primer respaldo del día es el original
                shutil.copy2(dest, os.path.join(resp, os.path.basename(dest)))
        for tmp, dest in nuevas:
            shutil.copy2(tmp, dest)
    t2 = t.replace(mcaja.group(0), f'caja: "{x0},{y0},{x1},{y1}"', 1)
    open(nota, "w", encoding="utf-8").write(t2)
    print(f"→ {len(nuevas)} WebP rehechas; respaldo de las anteriores en {resp}")


def camara_de_texto(txt):
    """Círculo o rectángulo de la propiedad `camara` de una nota («círculo centro 772,400 radio 74; caja 697,326,845,474; …»)."""
    c = re.search(r"centro (\d+),(\d+) radio (\d+)", txt)
    if c:
        return {"circulo": tuple(int(g) for g in c.groups())}
    r = re.search(r"caja (\d+),(\d+),(\d+),(\d+)", txt)
    return {"caja": tuple(int(g) for g in r.groups())} if r else None


def leer_referencia(ref):
    """Parámetros guardados de un PDF o de una nota de láminas: (caja, paso, láminas [(ini, fin) en s], sin filtro de marco,
    mín. muestras, tolerancia del marco, texto de metadatos, nº de páginas o láminas, etiqueta, regla de fusión, cámara
    enmascarada en la segmentación o None, umbral de la segunda pasada o None). Una nota sin `mascara_camara: true` se comprueba
    sin máscara y una sin `segunda_pasada`, sin segunda pasada: como se generaron."""
    if ref.lower().endswith(".md"):
        t = open(ref, encoding="utf-8").read()
        fm = t.split("---", 2)[1] if t.startswith("---") else ""
        mc, mp = re.search(r'^caja: "(\d+),(\d+),(\d+),(\d+)"', fm, re.M), re.search(r"^paso: ([\d.]+)", fm, re.M)
        if not (mc and mp):
            sys.exit(f"{ref} no trae `caja` y `paso` en sus propiedades: no se puede comprobar")
        lam = [(int(a) * 60 + int(b), int(c) * 60 + int(d))
               for a, b, c, d in re.findall(r"^\*\*(\d+):(\d\d)–(\d+):(\d\d)\*\*", t, re.M)]
        mm, mt = re.search(r"^min_muestras: (\d+)", fm, re.M), re.search(r"^tolerancia_marco: (\d+)", fm, re.M)
        # láminas quitadas con `laminas_clase.py depurar`: la propiedad `depuradas` guarda sus minutos; el video las sigue teniendo
        dep = re.search(r"^depuradas:[ \t]*\n((?:[ \t]+- .*\n?)*)", fm + "\n", re.M)
        quitadas = [(int(a) * 60 + int(b), int(c) * 60 + int(d))
                    for a, b, c, d in re.findall(r"(\d+):(\d\d)–(\d+):(\d\d)", dep.group(1))] if dep else []
        todas = sorted(lam + quitadas)
        # `comprobar` lee las depuradas como el «EDITADO … quitadas pp.» de un PDF: su posición en la lista de todas las láminas
        pos = [i + 1 for i, x in enumerate(todas) if x in quitadas and x not in lam]
        editado = f"EDITADO 0: quitadas pp. {', '.join(str(i) for i in pos)} de {len(todas)} (depuradas)" if pos else ""
        return (tuple(int(g) for g in mc.groups()), float(mp.group(1)), todas, "marco: false" not in fm,
                int(mm.group(1)) if mm else 2, int(mt.group(1)) if mt else 0, editado, len(todas) - len(pos), "Nota" + (f" ({len(quitadas)} láminas quitadas con depurar, contadas)" if quitadas else ""),
                "construccion" if re.search(r"^fusion: construccion", fm, re.M) else "titulo",
                camara_de_texto((re.search(r'^camara: "(.*)"', fm, re.M) or [None, ""])[1]) if re.search(r"^mascara_camara: true", fm, re.M) else None,
                float(ms.group(1)) if (ms := re.search(r"^segunda_pasada: ([\d.]+)", fm, re.M)) else None)
    doc = pymupdf.open(ref)
    asunto = doc.metadata.get("subject") or ""
    m = re.search(r"Caja \((\d+), (\d+), (\d+), (\d+)\), paso ([\d.]+) s\. (.*)", asunto)
    if not m:
        sys.exit(f"{ref} no trae los datos de laminas_video.py en sus metadatos: no se puede comprobar")
    lam = [(int(a) * 60 + int(b), int(c) * 60 + int(d)) for _, a, b, c, d in re.findall(r"L(\d+) (\d+):(\d\d)-(\d+):(\d\d)", m.group(6))]
    mm, mt = re.search(r"Mín\. (\d+) muestras\. ", asunto), re.search(r"marco con tolerancia (\d+) px", asunto)
    return (tuple(int(g) for g in m.groups()[:4]), float(m.group(5)), lam, "sin filtro de marco" not in asunto,
            int(mm.group(1)) if mm else 2, int(mt.group(1)) if mt else 0, m.group(6), doc.page_count, "PDF",
            "construccion" if "fusión por construcción" in asunto else "titulo", None,
            float(ms.group(1)) if (ms := re.search(r"Segunda pasada ([\d.]+)\.", asunto)) else None)


def comprobar(video, pdf, W, H):
    """Repite la detección (sin OCR) con la caja y el paso guardados en el PDF o en la nota de láminas y compara el número de
    láminas y sus minutos (tras quitar las repetidas y fugaces, como la generación). Sale con 0 si coinciden y con 1 si no. No escribe nada."""
    caja, paso, pdf_l, marco, min_m, tol_m, detalle_meta, n_pag, etiqueta, fusion, mascara, segunda = leer_referencia(pdf)
    tramos = []
    if pdf.lower().endswith(".md"):
        mt = re.search(r'^tramos: "(.*)"', open(pdf, encoding="utf-8").read().split("---", 2)[1], re.M)
        tramos = leer_tramos(mt.group(1), paso) if mt else []
    ok, _, _ = detectar(video, caja, tramos, info_video(video)[2], paso, marco, tol_m, min_m, fusion, mascara, segunda)
    # el filtro de repetidas de la generación: necesita el texto (solo RapidOCR, como en la generación); solo por imagen quitaba 13 láminas
    # en curso K 5 donde la generación quitó 6 (animaciones que solo agregan texto)
    with tempfile.TemporaryDirectory() as d:
        rutas = []
        for k, (_, _, _, im) in enumerate(ok, 1):
            r = os.path.join(d, f"L{k:02d}.png")
            im.save(r)
            rutas.append(r)
        R, _ = ocr_rapidocr(rutas)
    quitar, ok = repetidas([im for _, _, _, im in ok], R, ok, paso, caja, mascara)
    motivo_ini = {}
    if quitar:
        print(f"Repetidas o fugaces que la generación no guarda: {len(quitar)}")
        for k, mot in quitar.items():
            print(f"  {mmss(ok[k][0] * paso)}–{mmss(ok[k][1] * paso)}: {mot}")
            motivo_ini[ok[k][0] * paso] = mot
        ok = [x for k, x in enumerate(ok) if k not in quitar]
    vid_l = [(round(a * paso), round(b * paso)) for a, b, _, _ in ok]
    print(f"{etiqueta}: {n_pag} {'páginas' if etiqueta == 'PDF' else 'láminas'}, {len(pdf_l)} láminas en {'los metadatos' if etiqueta == 'PDF' else 'sus minutos'} (caja {caja}, paso {paso:g} s)")
    print(f"Video: {len(vid_l)} láminas con esos mismos parámetros")
    malas = []
    # Páginas quitadas a propósito con `laminas_clase.py depurar` («EDITADO fecha: quitadas pp. 3-4, 36 de 36 (…)»):
    # cada nota numera las páginas del PDF tal como estaba entonces, así que se repiten en orden sobre las láminas.
    quedan = list(range(len(pdf_l)))
    quitadas = []
    for pp, n in re.findall(r"EDITADO [\d-]+: quitadas pp\. ([\d, -]+?) de (\d+) \(", detalle_meta):
        if int(n) != len(quedan):
            malas.append(f"nota EDITADO incoherente: dice {n} páginas y quedaban {len(quedan)}")
            break
        ps = set()
        for tr in pp.split(","):
            a, _, b = tr.strip().partition("-")
            ps.update(range(int(a), int(b or a) + 1))
        if any(q < 1 or q > len(quedan) for q in ps):
            malas.append(f"nota EDITADO incoherente: páginas {pp} fuera de 1-{len(quedan)}")
            break
        quitadas += [quedan[q - 1] for q in sorted(ps)]
        quedan = [x for i, x in enumerate(quedan) if i + 1 not in ps]
    if quitadas:
        print(f"Páginas quitadas con depurar: {len(quitadas)} de {len(pdf_l)} láminas (L{', L'.join(str(i + 1) for i in sorted(quitadas))}); se comprueba que el resto empiece donde dice la nota")
    if n_pag != len(quedan):
        malas.append(f"el {etiqueta} tiene {n_pag} páginas pero sus metadatos listan {len(pdf_l)} láminas"
                     + (f" y {len(quitadas)} quitadas con depurar (quedarían {len(quedan)})" if quitadas else ""))
    if quitadas:
        # con láminas quitadas a mano el recuento no se puede comparar (la generación pudo quitar de otro modo las que `depurar` quitó, y las
        # repetidas alargan la lámina anterior): cada lámina que queda debe empezar en el video donde dice la nota
        ini_video = [a for a, _ in vid_l]
        for k in quedan:
            if not any(abs(pdf_l[k][0] - x) <= paso for x in ini_video):
                rep = next((m for t, m in motivo_ini.items() if abs(pdf_l[k][0] - t) <= paso), None)
                malas.append(f"L{k + 1}: PDF {mmss(pdf_l[k][0])}-{mmss(pdf_l[k][1])} · " + (f"la generación actual la quita ({rep}): quitarla con `depurar` o regenerar" if rep else "el video no tiene una lámina que empiece ahí"))
        # y el video no trae láminas nuevas: toda lámina del video empieza donde empieza una de la nota (las quitadas con depurar incluidas)
        todas_ini = [a for a, _ in pdf_l]
        for a, b in vid_l:
            if not any(abs(a - x) <= paso for x in todas_ini):
                malas.append(f"el video tiene una lámina de {mmss(a)}-{mmss(b)} que la nota no tiene")
    else:
        if len(pdf_l) != len(vid_l):
            malas.append(f"distinto número de láminas: PDF {len(pdf_l)}, video {len(vid_l)}")
        for k in range(min(len(pdf_l), len(vid_l))):
            if any(abs(x - y) > paso for x, y in zip(pdf_l[k], vid_l[k])):
                malas.append(f"L{k + 1}: PDF {mmss(pdf_l[k][0])}-{mmss(pdf_l[k][1])} · video {mmss(vid_l[k][0])}-{mmss(vid_l[k][1])}")
    if malas:
        print("NO COINCIDE (la numeración «Lámina N» del apunte depende de este PDF: no regenerar sin decidirlo):")
        for t in malas[:20]:
            print("  " + t)
        if len(malas) > 20:
            print(f"  … y {len(malas) - 20} más")
        sys.exit(1)
    print(f"COINCIDE: mismo número de láminas y minutos iguales (±{paso:g} s). Reutilizar {'el PDF' if etiqueta == 'PDF' else 'la nota'}.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", nargs="?", help="el video de la clase (no hace falta con --pdf-desde)")
    ap.add_argument("--salida", help="PDF (con --formato pdf) o nota .md (con --formato webp) de salida")
    ap.add_argument("--formato", choices=("pdf", "webp"), default="webp",
                    help="webp (por omisión): Láminas/L01.webp… y la nota «(láminas).md» con el OCR; pdf: el formato anterior, «(láminas del video).pdf» (ya no se usa en clases nuevas)")
    ap.add_argument("--caja", help="x0,y0,x1,y1 en píxeles, «auto» para detectarla o «diapositiva» (auto y además recorta la interfaz fija alrededor; ver encabezado)")
    ap.add_argument("--vista", nargs="?", const="", metavar="PNG", help="solo detecta la lámina y la cámara y guarda un fotograma para aprobarlo a ojo (no genera láminas)")
    ap.add_argument("--tramo", action="append", metavar="INI-FIN=x0,y0,x1,y1",
                    help="caja propia para un intervalo del video (INI y FIN en s; también m:ss con «=» entre el intervalo y la caja), repetible; fuera de los tramos rige --caja. Para videos donde el docente cambia el zoom de la presentación a mitad de clase (curso K 5); solo con --formato webp")
    ap.add_argument("--paso", type=float, default=2.0)
    ap.add_argument("--sin-vision", action="store_true")
    ap.add_argument("--sin-ocr", action="store_true")
    ap.add_argument("--sin-marco", action="store_true",
                    help="no descartar fotogramas sin el marco de la plantilla con marco por omisión (láminas a cuadro completo, otras plantillas)")
    ap.add_argument("--nombre", help="nombre de la clase para el título y el PDF (por defecto, el de la carpeta del video; obligatorio si el video está en una carpeta temporal)")
    ap.add_argument("--sin-segunda-pasada", action="store_true",
                    help=f"no repite la segmentación con umbral {T_SEGUNDA:g} en los tramos de {HUECO_MIN_S} s o más sin lámina (ver encabezado)")
    ap.add_argument("--min-muestras", type=int, default=2, help="muestras seguidas que debe durar una lámina (2 por defecto); subirlo descarta animaciones y transiciones")
    ap.add_argument("--fusion", choices=("construccion", "titulo"), default="construccion",
                    help="cuándo dos rachas estables son la misma lámina: construccion (por omisión) une solo si la siguiente añade contenido sin quitar nada (animación); titulo (regla original) une las que conservan el título y fusiona láminas distintas con el mismo título")
    ap.add_argument("--sin-mascara", action="store_true",
                    help="no enmascarar la cámara al segmentar (por omisión, con --caja auto y --formato webp, una cámara confirmada que cae sobre la lámina se pinta de gris para que los gestos del docente no cuenten como cambio de lámina)")
    ap.add_argument("--aceptar-recorte", action="store_true", help="seguir aunque el OCR detecte texto cortado por el borde de la caja (solo tras mirar el mosaico)")
    ap.add_argument("--pdf-desde", metavar="NOTA", help="regenera «<clase> (láminas).pdf» desde una nota de láminas y sus WebP, solo cuando se pida (con la capa de OCR de la nota); no toca la nota")
    ap.add_argument("--recortar", metavar="NOTA", help="rehace solo el recorte de las WebP de una nota ya generada con la caja afinada a píxel (o con --caja); no repite OCR ni segmentación; se niega con la nota sellada o la cámara tapada")
    ap.add_argument("--simular", action="store_true", help="con --recortar: solo muestra la caja nueva")
    ap.add_argument("--comprobar", metavar="PDF", help="comprueba que el PDF ya generado sigue coincidiendo con el video (no escribe nada)")
    o = ap.parse_args()
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        sys.exit("falta ffmpeg/ffprobe")
    if o.pdf_desde:
        pdf_desde_nota(o.pdf_desde, o.salida)
        return
    if o.recortar:
        recortar_nota(o.recortar, tuple(int(x) for x in o.caja.split(",")) if o.caja and o.caja not in ("auto", "diapositiva") else None, o.simular)
        return
    if not o.video:
        ap.error("falta el video")
    if o.comprobar:
        W, H, _ = info_video(o.video)
        comprobar(o.video, o.comprobar, W, H)
        return
    if o.vista is not None:
        mc = cargar_marco_camara()
        res = mc.detectar(o.video)
        print("\n".join(mc.resumen(res)))
        ruta = o.vista or os.path.join(tempfile.gettempdir(), f"laminas_vista_{re.sub(r'[^A-Za-z0-9]+', '_', os.path.basename(os.path.dirname(os.path.abspath(o.video))))[:40]}.png")
        print(f"Vista previa (lámina en verde, cámara en rojo): {mc.vista(o.video, res, ruta)}")
        return
    carpeta = os.path.dirname(os.path.abspath(o.video))
    clase = o.nombre or os.path.basename(carpeta)   # «N. Nombre de la clase» (Procedimiento carpeta de clase)
    webp = o.formato == "webp"
    salida = o.salida or os.path.join(carpeta, f"{clase} (láminas).md" if webp else f"{clase} (láminas del video).pdf")
    if os.path.exists(salida):
        sys.exit(f"ya existe {salida}: borrarlo o usar --salida")
    if webp and any(re.fullmatch(r"L\d+\.webp", f) for f in (os.listdir(os.path.join(os.path.dirname(salida), "Láminas")) if os.path.isdir(os.path.join(os.path.dirname(salida), "Láminas")) else [])):
        sys.exit(f"{os.path.join(os.path.dirname(salida), 'Láminas')} ya tiene láminas L##.webp: no se sobrescriben")
    W, H, dur = info_video(o.video)
    camara_auto = None
    if o.caja in ("auto", "diapositiva"):
        mc = cargar_marco_camara()
        res = mc.detectar(o.video)
        caja, camara_auto, origen = res["caja"], res.get("camara"), "automática"
        if o.caja == "diapositiva":
            # recorta la interfaz fija alrededor de la diapositiva (editor de PowerPoint, galería de Zoom): marco_camara.diapositiva_en_caja
            caja0 = caja
            caja, cambios = mc.diapositiva_en_caja(o.video, W, H, dur, caja0)
            print(f"  Caja ajustada a la diapositiva: {','.join(map(str, caja0))} → {','.join(map(str, caja))} "
                  f"({', '.join(f'{l} {d} px' for l, d in cambios.items()) or 'sin cambios'})")
            res["caja"] = caja
    elif o.caja:
        caja = tuple(int(x) for x in o.caja.split(","))
        origen = "indicada"
    else:
        caja = calibrar(o.video, W, H, dur)
        origen = "calibrada"
    cw, ch = caja[2] - caja[0], caja[3] - caja[1]
    print(f"{os.path.basename(o.video)}: {W}x{H}, {mmss(dur)}. Caja de la lámina ({origen}): "
          f"{caja[0]},{caja[1]},{caja[2]},{caja[3]}  ({cw}x{ch})")
    if origen == "automática":
        print("  " + "\n  ".join(mc.resumen(res)[1:]))
        if camara_auto and camara_auto["confirmada"] and camara_auto["sobre_lamina"]:
            print("  AVISO: la cámara cae sobre la lámina y las láminas la mostrarán (solo marcada, sin tapar): "
                  "mirar --vista antes de seguir; después, `laminas_clase.py camara CARPETA --auto` la tapa (simulación primero).")
    if origen == "calibrada" and (cw < 0.4 * W or ch < 0.4 * H or not (1.4 < cw / ch < 2.0)):
        sys.exit("la caja calibrada no parece una lámina 16:9: pasar --caja x0,y0,x1,y1 (ver encabezado)")
    mascara = None
    if webp and not o.sin_mascara and camara_auto and camara_auto["confirmada"] and camara_auto["sobre_lamina"]:
        mascara = {"circulo": camara_auto["circulo"]} if camara_auto.get("circulo") else {"caja": camara_auto["caja"]}
        print(f"  La cámara se enmascara al segmentar ({camara_auto['forma']}); las láminas guardadas no se tocan.")
    tramos = leer_tramos(";".join(o.tramo or []), o.paso)
    if tramos and not webp:
        sys.exit("--tramo solo con --formato webp")
    for d, h, c in tramos:
        print(f"  Tramo {mmss(d)}–{mmss(h)}: caja {','.join(map(str, c))} ({c[2] - c[0]}x{c[3] - c[1]})")
    # Con --caja auto la lámina puede llegar al borde del cuadro (curso E, Meet): sin plantilla arriba no hay marco que medir.
    sin_marco = o.sin_marco or (origen == "automática" and caja[1] <= 8)
    tol = 10 if origen == "automática" else 0
    segunda = None if o.sin_segunda_pasada else T_SEGUNDA
    ok, descartadas, cajas_l = detectar(o.video, caja, tramos, dur, o.paso, not sin_marco, tol, o.min_muestras, o.fusion, mascara, segunda)
    if not ok:
        sys.exit("no se detectó ninguna lámina")
    print(f"{len(ok)} láminas detectadas"
          + (f"; descartadas {len(descartadas)} sin marco de lámina o por ser la cámara del docente ({', '.join(mmss(a * o.paso) for a, _, _, _ in descartadas)})"
             if descartadas else ""))
    imgs = [im for _, _, _, im in ok]
    capas, titulos, disc_l, cob_l, bajas_l, motores = [[] for _ in imgs], [""] * len(imgs), [[] for _ in imgs], [None] * len(imgs), [0] * len(imgs), []
    if not o.sin_ocr:
        with tempfile.TemporaryDirectory() as d:
            rutas = []
            for k, im in enumerate(imgs, 1):
                r = os.path.join(d, f"L{k:02d}.png")
                im.save(r)
                rutas.append(r)
            R, nombre_r = ocr_rapidocr(rutas)
            motores.append(nombre_r)
            quitar, ok = repetidas(imgs, R, ok, o.paso, caja, mascara)
            if quitar:
                print(f"{len(quitar)} láminas repetidas o fugaces no se guardan:")
                for k, mot in quitar.items():
                    print(f"  se quita {mmss(ok[k][0] * o.paso)}–{mmss(ok[k][1] * o.paso)}: {mot}")
                vivas = [k for k in range(len(imgs)) if k not in quitar]
                imgs, R, rutas, ok, cajas_l = ([x[k] for k in vivas] for x in (imgs, R, rutas, ok, cajas_l))
                capas, titulos, disc_l, cob_l, bajas_l = [[] for _ in imgs], [""] * len(imgs), [[] for _ in imgs], [None] * len(imgs), [0] * len(imgs)
            cortadas = bordes_cortados(R)
            if len(cortadas) > 0.2 * len(imgs) and not o.aceptar_recorte:
                sug = sugerir_caja(o.video, W, H, dur)
                m_ruta = os.path.join(tempfile.gettempdir(), f"laminas_mosaico_{re.sub(r'[^A-Za-z0-9]+', '_', clase)}.png")
                mosaico(imgs, m_ruta)
                sys.exit(f"RECORTE SOSPECHOSO: {len(cortadas)} de {len(imgs)} láminas tienen texto pegado al borde de la caja "
                         f"{caja} (L{', L'.join(str(k + 1) for k in cortadas[:12])}). No se escribió ningún PDF.\n"
                         f"  Mosaico para verlo: {m_ruta}\n"
                         f"  Contenido sin barras negras: {sug[0]},{sug[1]},{sug[2]},{sug[3]}. Mirar un fotograma (ffmpeg -ss … -frames:v 1), "
                         f"fijar la caja de la lámina con --caja (y --sin-marco si no es la plantilla con marco por omisión) y repetir; "
                         f"--aceptar-recorte solo si el borde es real.")
            V, nombre_v = (None, "") if o.sin_vision else ocr_vision(rutas)
            if o.sin_vision:
                pass
            elif V is None:
                print(f"aviso: {nombre_v}; sigo solo con RapidOCR")
            else:
                motores.append(nombre_v)
        for k in range(len(imgs)):
            capas[k], disc_l[k], cob_l[k], bajas_l[k] = fusionar(R[k], V[k] if V else None)
            titulos[k] = titulo(R[k])
    for ini, fin in saltos(ok, o.paso):
        print(f"AVISO: {mmss(ini)}–{mmss(fin)} ({fin - ini:.0f} s) sin ninguna lámina detectada: mirar el video ahí (¿salió de la presentación?)")
    detalle = "; ".join(f"L{k} {mmss(a * o.paso)}-{mmss(b * o.paso)}" for k, (a, b, _, _) in enumerate(ok, 1))
    meta = {"title": f"Láminas del video: {clase}", "creator": "laminas_video.py",
            "producer": f"PyMuPDF {pymupdf.__version__}; " + "; ".join(motores or ["sin OCR"]),
            "subject": "Láminas extraídas del video (no son el PDF original" + ("; sin filtro de marco" if sin_marco else "") + (f"; marco con tolerancia {tol} px" if tol and not sin_marco else "") + ("; caja revisada a ojo" if origen == "indicada" else "") + f"). Caja {caja}, paso {o.paso} s. "
                                                                                                                                                  + (f"Mín. {o.min_muestras} muestras. " if o.min_muestras != 2 else "") + ("Láminas por fusión por construcción. " if o.fusion == "construccion" else "") + (f"Segunda pasada {segunda:g}. " if segunda else "") + detalle}
    if webp:
        carpeta_salida = os.path.dirname(os.path.abspath(salida))
        rutas = escribir_webp(carpeta_salida, imgs)
        c = camara_auto
        cam_txt = (f"{c['forma']}" + (f" centro {c['circulo'][0]},{c['circulo'][1]} radio {c['circulo'][2]}" if c.get("circulo") else "")
                   + f"; caja {c['caja'][0]},{c['caja'][1]},{c['caja'][2]},{c['caja'][3]}; "
                   + ("sobre la lámina" if c["sobre_lamina"] else "fuera de la lámina")
                   + ("" if c["confirmada"] else "; sin rostro confirmado") + " (solo marcada, sin tapar)") if c else ""
        props = {"caja": ",".join(str(x) for x in caja), "tramos": tramos_a_texto(tramos), "marco": "false" if sin_marco else "true", "tol": 0 if sin_marco else tol,
                 "min_muestras": o.min_muestras, "fusion": o.fusion, "origen": origen, "camara": cam_txt, "motores": motores, "mascara_camara": bool(mascara), "segunda": segunda,
                 "hoy": __import__("datetime").date.today().isoformat()}
        escribir_nota(salida, clase, os.path.basename(o.video), rutas, ok, o.paso, titulos, capas, disc_l, cob_l, props)
        peso = sum(os.path.getsize(os.path.join(carpeta_salida, r)) for r in rutas)
        print(f"→ {salida}\n→ {len(rutas)} WebP en {os.path.join(carpeta_salida, 'Láminas')} ({peso / 1e6:.2f} MB)\n")
    else:
        escribir_pdf(salida, imgs, capas, meta)
        print(f"→ {salida}\n")
    m_ruta = os.path.join(tempfile.gettempdir(), f"laminas_mosaico_{re.sub(r'[^A-Za-z0-9]+', '_', clase)}.png")
    print(f"Mosaico de {len(mosaico(imgs, m_ruta))} láminas para revisar el recorte a ojo: {m_ruta}\n")
    print("L#   minutos        título (según el OCR)")
    for k, (a, b, _, _) in enumerate(ok, 1):
        print(f"L{k:<3} {mmss(a * o.paso):>5}–{mmss(b * o.paso):<6} {titulos[k - 1][:80]}")
    if motores[1:]:
        print("\nRevisar a ojo. A) Los dos motores leen distinto el mismo lugar (cifra o símbolo):")
        n = 0
        for k, dl in enumerate(disc_l, 1):
            for r, v, c in dl:
                n += 1
                print(f"  L{k}: RapidOCR «{r}» · Vision «{v}»" + (f"  (Vision con confianza {c:.1f}: dudosa)" if c < 0.8 else ""))
        if not n:
            print("  (ninguna)")
        print("B) Cifras que lee un solo motor (el otro no ve esa línea; se omiten los enteros de 1-2 dígitos, típicos de ejes):")
        n = 0
        for k, cob in enumerate(cob_l, 1):
            for motor, c in cob.items():
                if c:
                    n += 1
                    lista = " ".join(f"{t}×{c[t]}" if c[t] > 1 else t for t in sorted(c))
                    print(f"  L{k}: solo {motor}: {lista[:150]}" + ("…" if len(lista) > 150 else ""))
        if not n:
            print("  (ninguna)")
        if sum(bajas_l):
            print(f"{sum(bajas_l)} líneas de Vision con confianza < 0,8 sin equivalente en RapidOCR se descartaron (texto diminuto).")
    if motores:
        print(f"\nMotores: {'; '.join(motores)}. El texto es OCR, no el original: confirmar cada cifra citada en la imagen.")
    else:
        print("\nSin OCR: el PDF solo trae imágenes.")


if __name__ == "__main__":
    main()
