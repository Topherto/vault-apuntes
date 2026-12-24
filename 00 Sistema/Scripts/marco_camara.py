"""Detecta, sin LLM, la caja de la lámina y la cámara del docente en un video de clase (Fase L2 del plan de láminas).

Solo MARCA: no tapa ni recorta nada. Lo usa laminas_video.py (`--caja auto`, `--vista`) y se puede correr solo.

Uso (Python 3.13; Vision solo para confirmar el rostro, es opcional):
  uv run -q --python 3.13 --with numpy --with pillow --with pyobjc-framework-Vision python -I marco_camara.py VIDEO.mp4 \
      [--vista SALIDA.png] [--limite 900] [--t SEGUNDO_DE_LA_VISTA] [--completo]

Cómo detecta (analiza los primeros --limite segundos, un fotograma cada 2 s, reducidos a 320 px de ancho):
  Lámina   = la región más grande que cambia de golpe en los cambios de lámina y se queda quieta entre ellos
             (separa la lámina de la plantilla del curso, que nunca cambia). La caja se extiende hasta el borde de la
             lámina: mientras la línea siguiente tenga el color del margen y no sea un borde recto continuo.
  Cámara   = zona que se mueve mientras la lámina está quieta (el docente habla). El movimiento fuerte da el núcleo
             (el rostro); el movimiento sutil conectado a él (ruido de video, >2 niveles de gris en >30 % de los pasos)
             completa el recuadro. Luego se ajusta al borde real en el fotograma mediano a resolución completa, en este
             orden: círculo firme (continuidad ≥ 0,85, un círculo real da ~1,0); rectángulo con 4 bordes rectos
             continuos (≥ 0,85; el borde del cuadro del video cuenta como borde) sobre la caja completada y, si falla,
             sobre el núcleo (la caja completada puede desbordarse hacia la plantilla). Si un solo lado no tiene borde
             firme, se toma su línea más externa con un umbral débil (4 niveles) y se avisa «borde débil».
  Rostro   = el detector de rostros de Apple Vision (local) debe hallar una cara dentro de la cámara en ≥ 2 de 6
             fotogramas; si no, se informa «movimiento sin rostro» (una grabación de pantalla, un puntero) y no se marca.
             Vision mira solo el recuadro de la cámara, ampliado ×1,25 y agrandado ×3 (`rostro_en_camara`, que usa también
             `laminas_clase.py camara --auto`); con el cuadro entero falla con rostros chicos, gorro o mascarilla (2026-11-17).
  Recta    = una recta continua pegada a la caja no siempre es su borde: el subrayado de un título (curso A) lo es
             solo en apariencia. `pasar_linea` la salta si más allá la banda cambia de lámina en lámina (pasa en borde
             a borde del banner, o hasta el borde del cuadro si la banda cambia casi entera); un pie de página estático
             o una ventana dentro de otra pantalla no se pasan (2026-11-16).
Completo  = `--completo` mira además un fotograma cada 5 s de TODO el video con Vision (la caja y la cámara siguen saliendo de
             los primeros --limite s: con el video entero la caja de curso A 39 empeora, 0,225 en vez de 0,111). Es la
             comprobación de «sin cámara»: 0 fotogramas con rostro = sin cámara; un único tramo que abarca < 25 % del video = una
             lámina o la galería de Zoom (no cámara); ≥ 30 % de los fotogramas = cámara; entre ambos, intermitente. Un sondeo de los primeros 15 min no la prueba (2026-11-16).
Pruebas (2026-11-15): curso G 3 (rectángulo fuera de la lámina), curso C 24 (rectángulo en la esquina), curso D 7 (rectángulo
con el borde superior débil) y curso E 6 (círculo sobre la lámina) dan la cámara completa; curso F 1, curso D 10, curso A 48
y curso E 5b no dan cámara; la grabación de pantalla de «Prueba» da movimiento sin rostro. Falta probar cámaras ovaladas.
"""
import argparse
import io
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vision_tope  # noqa: E402  Apple Vision en un proceso hijo con tope de tiempo

import numpy as np
from PIL import Image, ImageDraw

PASO = 2            # segundos entre fotogramas muestreados
ANCHO = 320         # ancho de las muestras
CAM_T, CAM_F, CAM_C = 2, 0.3, 3   # movimiento sutil: niveles de gris, fracción de pasos, cierre morfológico (px)
CONT_RECT = 0.85    # continuidad mínima de cada lado del rectángulo de la cámara
CONT_CIRC = 0.85    # continuidad mínima de la circunferencia (un círculo real da ~1,0)
UMBRAL_DEBIL = 4    # gradiente para un único lado de borde débil (pared y plantilla de brillo parecido)
UMBRAL_BORDE = 10   # gradiente (niveles de gris en 6 px) que cuenta como borde
COB_CIRC = 0.90     # fracción de la caja del movimiento que debe quedar dentro del cuadrado del círculo (un círculo real ~1,0; una cara dentro de una baldosa ~0,5)
PEGA_CUADRO = 0.007   # baldosa pegada al borde del cuadro: si el borde firme elegido queda a menos de esta fracción del ancho del video del borde del cuadro, la baldosa llega hasta el borde (curso F: 12 px de 1920; curso D 7, con 19 px de plantilla celeste junto al borde, no)
ACT_T, ACT_F, ACT_MIN = 30.0, 0.02, 3
ACT_T_LIM, ACT_LIM = 40.0, 0.5   # recta que NO es el borde de la lámina: desviación temporal (niveles de gris) que cuenta como
                                        # contenido que cambia, fracción de la banda que debe cambiar y filas mínimas de la banda


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        sys.exit(f"falló {cmd[0]}: {r.stderr.decode(errors='replace')[:300]}")
    return r.stdout


def info(v):
    j = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", v]))
    return int(j["streams"][0]["width"]), int(j["streams"][0]["height"]), float(j["format"]["duration"])


def muestras(v, W, H, limite):
    alto = int(round(H * ANCHO / W / 2) * 2)
    raw = run(["ffmpeg", "-v", "error", "-t", str(limite), "-i", v, "-vf",
               f"fps=1/{PASO},scale={ANCHO}:{alto},format=gray", "-f", "rawvideo", "-"])
    return np.frombuffer(raw, np.uint8).reshape(-1, alto, ANCHO)


# --- morfología sin scipy ---------------------------------------------------------------------------

def dilatar(m, r=2):
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def erosionar(m, r=1):
    return ~dilatar(~m, r)


def componente_mayor(mask):
    """(n, bbox) de la componente conexa (4 vecinos) más grande."""
    h, w = mask.shape
    vis = np.zeros_like(mask, bool)
    mejor = (0, None)
    for y0 in range(h):
        for x0 in range(w):
            if mask[y0, x0] and not vis[y0, x0]:
                pila = [(y0, x0)]
                vis[y0, x0] = True
                n, xs, ys = 0, [x0, x0], [y0, y0]
                while pila:
                    y, x = pila.pop()
                    n += 1
                    xs[0], xs[1], ys[0], ys[1] = min(xs[0], x), max(xs[1], x), min(ys[0], y), max(ys[1], y)
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        yy, xx = y + dy, x + dx
                        if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not vis[yy, xx]:
                            vis[yy, xx] = True
                            pila.append((yy, xx))
                if n > mejor[0]:
                    mejor = (n, (xs[0], ys[0], xs[1] + 1, ys[1] + 1))
    return mejor


def crecer(semilla, permitido, max_iter=400):
    """Dilatación geodésica: crece desde la semilla solo por píxeles permitidos (8 vecinos)."""
    reg = semilla & permitido
    for _ in range(max_iter):
        n = dilatar(reg, 1) & permitido
        if n.sum() == reg.sum():
            break
        reg = n
    return reg


# --- ajuste de la cámara al borde real ----------------------------------------------------------------

def mediana_ventana(v, tiempos, ventana):
    """Mediana (gris) de un fotograma por tiempo, recortado a la ventana (x0,y0,x1,y1), a resolución completa."""
    x0, y0, x1, y1 = ventana
    fr = []
    for t in tiempos:
        raw = run(["ffmpeg", "-v", "error", "-ss", f"{t:.1f}", "-i", v, "-frames:v", "1", "-vf",
                   f"crop={x1 - x0}:{y1 - y0}:{x0}:{y0},format=gray", "-f", "rawvideo", "-"])
        if len(raw) == (x1 - x0) * (y1 - y0):
            fr.append(np.frombuffer(raw, np.uint8).reshape(y1 - y0, x1 - x0))
    return np.median(np.stack(fr), axis=0).astype(np.float32)


def gradientes(I, s=3):
    gx, gy = np.zeros_like(I), np.zeros_like(I)
    gx[:, s:-s] = np.abs(I[:, 2 * s:] - I[:, :-2 * s])
    gy[s:-s, :] = np.abs(I[2 * s:, :] - I[:-2 * s, :])
    return gx, gy


def continuidad(G, eje, cands, a, b, jit=1, umbral=UMBRAL_BORDE):
    """Fracción de puntos con borde a lo largo de cada línea candidata (eje 0: vertical x=c entre filas a..b)."""
    res = []
    for c in cands:
        seg = G[a:b, max(c - jit, 0):c + jit + 1] if eje == 0 else G[max(c - jit, 0):c + jit + 1, a:b]
        res.append(0.0 if seg.size == 0 else float((seg.max(axis=1 if eje == 0 else 0) > umbral).mean()))
    return np.array(res)


INN_AMPLIO = 0.25   # cuánto se busca hacia dentro de la caja del movimiento en el último intento de `refinar_camara`
PEN_LISO = 0.5      # penalización de un borde de cámara con interior liso (sin textura)
TEXTURA_MIN = 0.10  # fracción mínima de píxeles con gradiente (> 4) en la franja interior de 3 a 10 px


def textura_interior(gx, gy, lado, c, xa, xb, ya, yb):
    """Fracción de píxeles con gradiente en la franja de 3 a 10 px DENTRO del borde candidato `c` de ese lado
    (se mide con el gradiente paralelo al borde, que no se confunde con el propio borde)."""
    if lado == "aba":
        seg = gx[max(c - 10, 0):max(c - 3, 0), xa:xb]
    elif lado == "arr":
        seg = gx[c + 3:c + 10, xa:xb]
    elif lado == "der":
        seg = gy[ya:yb, max(c - 10, 0):max(c - 3, 0)]
    else:
        seg = gy[ya:yb, c + 3:c + 10]
    return 1.0 if seg.size == 0 else float((seg > UMBRAL_DEBIL).mean())


def ajustar_rect(gx, gy, caja, cuadro=(), ext=0.5, inn=0.12, pen=0.15, ancho_video=1920):
    """Mejor línea recta continua para cada lado. Devuelve ((x0,y0,x1,y1) o None, continuidades izq/der/arr/aba)."""
    x0, y0, x1, y1 = caja
    bw, bh = x1 - x0, y1 - y0
    h, w = gx.shape
    ya, yb, xa, xb = int(y0 + .15 * bh), int(y1 - .15 * bh), int(x0 + .15 * bw), int(x1 - .15 * bw)
    out, conts, debil = {}, {}, []
    lados = {
            "izq": (0, x0, ya, yb, x0 - int(ext * bw), x0 + int(inn * bw), gx),
            "der": (0, x1, ya, yb, x1 - int(inn * bw), x1 + int(ext * bw), gx),
            "arr": (1, y0, xa, xb, y0 - int(ext * bh), y0 + int(inn * bh), gy),
            "aba": (1, y1, xa, xb, y1 - int(inn * bh), y1 + int(ext * bh), gy)}
    for lado, (eje, pos, a, b, lo, hi, G) in lados.items():
        lim = w - 1 if eje == 0 else h - 1
        cands = [c for c in range(lo, hi + 1) if 2 <= c <= lim - 2]
        cs = continuidad(G, eje, cands, a, b)
        if lado in cuadro:   # el borde del cuadro del video vale como borde si la cámara lo toca (o casi)
            fe = {"izq": 0, "der": w - 1, "arr": 0, "aba": h - 1}[lado]
            if abs(fe - pos) <= 0.15 * (bw if eje == 0 else bh) + 2:
                cands, cs = cands + [fe], np.append(cs, 1.0)
        sc = cs - pen * np.abs(np.array(cands) - pos) / max(1, ext * (bw if eje == 0 else bh))
        # Un borde con interior liso es plantilla (p. ej. la banda azul del título bajo la baldosa) SI más hacia dentro hay otro borde
        # firme con imagen. Sin ese borde interior, un interior liso es solo una pared lisa y no se penaliza.
        tex = np.array([textura_interior(gx, gy, lado, c, xa, xb, ya, yb) for c in cands])
        firme = np.array([cs[k] >= CONT_RECT and tex[k] >= TEXTURA_MIN for k in range(len(cands))])
        hacia_dentro = (lambda a, b: b > a + 3) if lado in ("izq", "arr") else (lambda a, b: b < a - 3)
        for k in range(len(cands)):
            if tex[k] < TEXTURA_MIN and any(firme[j] and hacia_dentro(cands[k], cands[j]) for j in range(len(cands))):
                sc[k] -= PEN_LISO
        i = int(np.argmax(sc))
        if lado in cuadro and cs[i] >= CONT_RECT:   # un borde firme a pocos px del borde del cuadro: la baldosa va pegada al cuadro
            fe = {"izq": 0, "der": w - 1, "arr": 0, "aba": h - 1}[lado]
            if 0 < abs(fe - cands[i]) <= PEGA_CUADRO * ancho_video:
                cands, cs = cands + [fe], np.append(cs, 1.0)
                i = len(cands) - 1
        out[lado], conts[lado] = cands[i], float(cs[i])
    malos = [l for l, c in conts.items() if c < CONT_RECT]
    if len(malos) == 1:   # un solo lado sin borde firme y tres firmes: se busca con el umbral débil
        lado = malos[0]
        eje, pos, a, b, lo, hi, G = lados[lado]
        lim = w - 1 if eje == 0 else h - 1
        cands = [c for c in range(lo, hi + 1) if 2 <= c <= lim - 2]
        cs = continuidad(G, eje, cands, a, b, umbral=UMBRAL_DEBIL)
        buenos = [k for k in range(len(cands)) if cs[k] >= .5]
        if buenos:   # el borde del recuadro es la línea más EXTERNA: más allá solo hay plantilla lisa
            i = min(buenos, key=lambda k: cands[k]) if lado in ("izq", "arr") else max(buenos, key=lambda k: cands[k])
            out[lado], conts[lado] = cands[i], float(cs[i])
            debil.append(lado)
            malos = []
    if malos:
        return None, conts
    conts["débil"] = debil
    return (out["izq"], out["arr"], out["der"], out["aba"]), conts


def ajustar_circulo(gx, gy, caja):
    """Circunferencia que mejor sigue el contorno. Devuelve (continuidad, (cx, cy, r)) en la ventana."""
    G = np.maximum(gx, gy)
    h, w = G.shape
    x0, y0, x1, y1 = caja
    cx0, cy0, r0 = (x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) / 2
    ang = np.linspace(0, 2 * np.pi, 240, endpoint=False)
    ca, sa = np.cos(ang), np.sin(ang)
    mejor, rango = (0, None), int(.5 * r0)
    for dcx in range(-rango, rango + 1, 2):
        for dcy in range(-rango, rango + 1, 2):
            for r in range(int(.7 * r0), int(1.9 * r0) + 1, 2):
                px = np.round(cx0 + dcx + r * ca).astype(int)
                py = np.round(cy0 + dcy + r * sa).astype(int)
                ok = (px >= 1) & (px < w - 1) & (py >= 1) & (py < h - 1)
                if ok.sum() < .5 * len(ang):
                    continue
                v2 = np.maximum.reduce([G[np.clip(py[ok] + dy, 0, h - 1), np.clip(px[ok] + dx, 0, w - 1)]
                                        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))])
                c = float((v2 > UMBRAL_BORDE).mean()) * ok.mean() ** .5
                if c > mejor[0]:
                    mejor = (c, (cx0 + dcx, cy0 + dcy, r))
    return mejor


def refinar_camara(v, W, H, tiempos, cam, nucleo=None, pad=.6):
    """cam: caja (x0,y0,x1,y1) del movimiento ya completado, en px del video; nucleo: la del movimiento fuerte (el rostro),
    que no se desborda hacia la plantilla. Orden: círculo firme, rectángulo sobre cam, rectángulo sobre el núcleo."""
    x0, y0, x1, y1 = cam
    bw, bh = x1 - x0, y1 - y0
    mg = int(round(.0015 * W)) + 1   # margen hacia afuera: que el recuadro incluya el borde
    vx0, vy0 = max(0, int(x0 - pad * bw)), max(0, int(y0 - pad * bh))
    vx1, vy1 = min(W, int(x1 + pad * bw)), min(H, int(y1 + pad * bh))
    vx0, vy0, vx1, vy1 = vx0 - vx0 % 2, vy0 - vy0 % 2, vx1 - vx1 % 2, vy1 - vy1 % 2
    gx, gy = gradientes(mediana_ventana(v, tiempos, (vx0, vy0, vx1, vy1)))
    cuadro = tuple(l for l, c in (("izq", vx0 == 0), ("der", vx1 == W), ("arr", vy0 == 0), ("aba", vy1 == H)) if c)
    loc = lambda c: (c[0] - vx0, c[1] - vy0, c[2] - vx0, c[3] - vy0)
    c, par = ajustar_circulo(gx, gy, loc(cam))
    cob = 0.0
    if par is not None:   # el círculo debe cubrir la zona con movimiento: una cara dentro de una baldosa rectangular no es una cámara circular
        cx_, cy_, r_ = par[0] + vx0, par[1] + vy0, par[2]
        ix = max(0, min(x1, cx_ + r_) - max(x0, cx_ - r_))
        iy = max(0, min(y1, cy_ + r_) - max(y0, cy_ - r_))
        cob = float(ix * iy) / max(1, bw * bh)
    if par is not None and c >= CONT_CIRC and cob >= COB_CIRC:
        cx, cy, rr = par[0] + vx0, par[1] + vy0, par[2] + mg
        return dict(forma="círculo", circulo=(int(round(cx)), int(round(cy)), int(round(rr))), continuidad={"círculo": c, "cobertura": cob}, debil=[],
                    caja=(max(0, int(cx - rr)), max(0, int(cy - rr)), min(W, int(cx + rr)), min(H, int(cy + rr))))
    conts = {}
    # Último intento: la caja del movimiento puede pasarse por debajo o por encima del recuadro (la cara no llena la baldosa), así que
    # se busca más hacia dentro (INN_AMPLIO). Solo corre donde antes no había borde: no cambia ningún recuadro ya encontrado.
    for base, ext, inn in ((cam, .5, .12), (nucleo, .8, .12), (cam, .5, INN_AMPLIO)):
        if base is None:
            continue
        r, conts = ajustar_rect(gx, gy, loc(base), cuadro, ext=ext, inn=inn, ancho_video=W)
        if r is not None:
            a, b, c2, d = r
            return dict(forma="rectángulo", circulo=None, continuidad=conts, debil=conts.pop("débil", []),
                        caja=(max(0, a + vx0 - mg), max(0, b + vy0 - mg), min(W, c2 + vx0 + mg), min(H, d + vy0 + mg)))
    return dict(forma="sin borde (caja del movimiento)", circulo=None, caja=cam, continuidad=conts, debil=[])


def ajustar_lamina(v, W, H, tiempos, caja):
    """Ajusta cada lado de la caja de la lámina al centro de su borde a resolución completa (la caja sale de muestras de
    320 px de ancho: 1 px = 6 px del video). Busca, a ±2 px de muestra, el máximo del gradiente medio en el tramo central
    del lado; si la lámina llega al borde del cuadro, deja el borde del cuadro. Sin borde claro (< 15), no toca el lado."""
    x0, y0, x1, y1 = caja
    r = max(4, int(round(2 * W / ANCHO)))
    vx0, vy0, vx1, vy1 = max(0, x0 - r - 4), max(0, y0 - r - 4), min(W, x1 + r + 4), min(H, y1 + r + 4)
    vx0, vy0, vx1, vy1 = vx0 - vx0 % 2, vy0 - vy0 % 2, vx1 - vx1 % 2, vy1 - vy1 % 2
    gx, gy = gradientes(mediana_ventana(v, tiempos, (vx0, vy0, vx1, vy1)))
    bw, bh = x1 - x0, y1 - y0
    ya, yb, xa, xb = int(y0 - vy0 + .15 * bh), int(y1 - vy0 - .15 * bh), int(x0 - vx0 + .15 * bw), int(x1 - vx0 - .15 * bw)

    def centro(perfil, base, pos, tope):
        """Posición (en px del video) del centro de la meseta del borde, o pos si no hay borde claro."""
        if pos <= r:
            return 0
        if tope - pos <= r:
            return tope
        lo, hi = max(2, pos - base - r), min(len(perfil) - 2, pos - base + r)
        if hi <= lo:
            return pos
        seg = perfil[lo:hi + 1]
        if seg.max() < 15:
            return pos
        i = int(np.argmax(seg))
        meseta = [j for j in range(len(seg)) if seg[j] >= .85 * seg[i] and abs(j - i) <= 4]
        return int(round(base + lo + float(np.mean(meseta))))
    perfil_x = gx[ya:yb, :].mean(axis=0)
    perfil_y = gy[:, xa:xb].mean(axis=1)
    return (centro(perfil_x, vx0, x0, W), centro(perfil_y, vy0, y0, H), centro(perfil_x, vx0, x1, W), centro(perfil_y, vy0, y1, H))


AFINA_CONTRASTE = 30   # niveles de gris entre el exterior y el interior de un lado para afinarlo (sin contraste claro no se toca)
AFINA_MAX = 4          # px: lo máximo que afinar mueve un lado (es un ajuste de píxel, no una nueva búsqueda)
AFINA_LINEAS_CUADRO = 3   # líneas del borde del cuadro que se examinan en un lado que llega hasta él
AFINA_DIF_CUADRO = 10     # niveles de gris que debe diferir una línea del borde del cuadro de las interiores para ser artefacto del borde
AFINA_PURO = 0.95      # el primer píxel de lámina debe valer al menos esta fracción del salto exterior→interior; si no, aún trae fondo de la plantilla y se descarta
AFINA_ESCALON = 0.4    # el mayor salto entre dos píxeles vecinos debe ser al menos esta fracción del contraste (borde nítido, no un degradado)


def afinar_bordes(v, W, H, tiempos, caja):
    """Deja cada lado de la caja en el primer píxel de lámina. La caja sale de muestras de 320 px y de un ajuste por gradiente (±2 px de
    muestra): quedaba una fila del fondo de la plantilla arriba (curso D 1: 149 con valor 174 frente a 253 de la lámina, un filo celeste
    en todas las WebP) y dos columnas del acento rojo de la lámina fuera (483 en vez de 481). Aquí se mide a resolución completa: el
    perfil (mediana en el tramo central del lado, de la mediana de varios fotogramas) tiene un escalón entre el último píxel de afuera y
    el primero de adentro; ese es el borde. Un lado en el borde del cuadro, sin contraste claro (< AFINA_CONTRASTE) o con un degradado
    en vez de un escalón no se toca, y ninguno se mueve más de AFINA_MAX px. Devuelve la caja afinada."""
    x0, y0, x1, y1 = caja
    R = 14
    vx0, vy0, vx1, vy1 = max(0, x0 - R), max(0, y0 - R), min(W, x1 + R), min(H, y1 + R)
    vx0, vy0, vx1, vy1 = vx0 - vx0 % 2, vy0 - vy0 % 2, vx1 - vx1 % 2, vy1 - vy1 % 2
    I = mediana_ventana(v, tiempos, (vx0, vy0, vx1, vy1))
    bw, bh = x1 - x0, y1 - y0
    ya, yb, xa, xb = int(y0 - vy0 + .15 * bh), int(y1 - vy0 - .15 * bh), int(x0 - vx0 + .15 * bw), int(x1 - vx0 - .15 * bw)
    perfil_x = np.median(I[ya:yb, :], axis=0)                                                     # un valor por columna
    perfil_y = np.median(I[:, xa:xb], axis=1)                                                      # un valor por fila

    def cuadro(p, base, pos, tope, inicio):
        """La lámina llega al borde del cuadro: las 1-3 últimas líneas del video salen oscurecidas o aclaradas por el escalado y la
        compresión del borde (curso D 1: columnas 1918 y 1919 con 231 y 166 frente a 254; la lámina oscura también las oscurece). Se
        quitan, desde el borde, las líneas que difieren más de AFINA_DIF_CUADRO del nivel interior (mediana de las líneas 6 a 12)."""
        if inicio:
            i0 = pos - base
            if i0 < 0 or i0 + 12 > len(p):
                return pos
            interior, k = np.median(p[i0 + 6:i0 + 12]), 0
            while k < AFINA_LINEAS_CUADRO and abs(p[i0 + k] - interior) > AFINA_DIF_CUADRO:
                k += 1
            return pos + k
        i1 = pos - base
        if i1 - 12 < 0 or i1 > len(p):
            return pos
        interior, k = np.median(p[i1 - 12:i1 - 6]), 0
        while k < AFINA_LINEAS_CUADRO and abs(p[i1 - 1 - k] - interior) > AFINA_DIF_CUADRO:
            k += 1
        return pos - k

    def lado(p, base, pos, tope, inicio):
        """pos: primer píxel de lámina (inicio) o primero fuera de ella (fin). Devuelve la posición afinada o pos."""
        if pos <= 2 or pos >= tope - 2:
            return cuadro(p, base, pos, tope, inicio)
        i = pos - base
        if i - 11 < 0 or i + 11 > len(p) - 1:
            return pos
        if inicio:
            fuera, dentro = np.median(p[i - 11:i - 6]), np.median(p[i + 6:i + 11])
        else:
            dentro, fuera = np.median(p[i - 11:i - 6]), np.median(p[i + 6:i + 11])
        c = abs(dentro - fuera)
        if c < AFINA_CONTRASTE:
            return pos
        paso = np.abs(np.diff(p))                     # paso[k] = salto entre el píxel k y el k+1
        lo, hi = i - 1 - AFINA_MAX, i - 1 + AFINA_MAX   # el escalón esperado está entre el píxel i-1 y el i
        ks = list(range(max(0, lo), min(len(paso), hi + 1)))
        if not ks:
            return pos
        k = max(ks, key=lambda j: paso[j])
        if paso[k] < AFINA_ESCALON * c:
            return pos
        # el escalón de un video comprimido se reparte en dos píxeles: el de adentro de la mitad contiene todavía fondo de la plantilla
        # (valor 240 frente a 253 en curso D 1: en una lámina oscura se ve como un filo claro). Si no es «puro» (< AFINA_PURO del nivel
        # interior) se descarta: perder una fila de 780 no cuesta nada y el recorte queda limpio.
        j = k + 1 if inicio else k                    # primer píxel de adentro (inicio) o último de adentro (fin)
        pureza = abs(p[j] - fuera) / c
        if inicio:
            nueva = j + 1 if pureza < AFINA_PURO else j
        else:
            nueva = j if pureza < AFINA_PURO else j + 1
        nueva += base
        return nueva if abs(nueva - pos) <= AFINA_MAX else pos
    return (lado(perfil_x, vx0, x0, W, True), lado(perfil_y, vy0, y0, H, True),
            lado(perfil_x, vx0, x1, W, False), lado(perfil_y, vy0, y1, H, False))


# --- rostros (Apple Vision, opcional) -----------------------------------------------------------------

def rostros(png):
    """Rectángulos de rostros (fracciones 0-1, origen arriba a la izquierda) o None si Vision no está disponible o no
    respondió (vision_tope: proceso hijo con tope de tiempo y un reintento)."""
    try:
        r = vision_tope.rostros(png)
    except vision_tope.VisionTope:
        return None
    return None if r is None else [tuple(b) for b in r]


AMPLIA_ROSTRO = 1.25   # el recuadro de la cámara se amplía por este factor (desde su centro) antes de buscar el rostro
ESCALA_ROSTRO = 3      # y se agranda ×3: Vision falla con rostros chicos o con gorro y mascarilla si se le pasa el cuadro entero


def rostro_en_camara(im, cam):
    """True/False si Vision halla un rostro en el recuadro `cam` (x0, y0, x1, y1, px de `im`, una imagen PIL), o None sin Vision.
    Mira solo ese recuadro ampliado ×1,25 y agrandado ×3, no el cuadro entero (en las 46 láminas de curso E 6 con el cuadro
    entero Vision falló en 10; con el recuadro agrandado dio 46 de 46, y 0 de 54 en curso E 5b, que no tiene cámara)."""
    x0, y0, x1, y1 = cam
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    mx, my = (x1 - x0) / 2 * AMPLIA_ROSTRO, (y1 - y0) / 2 * AMPLIA_ROSTRO
    box = (max(0, int(cx - mx)), max(0, int(cy - my)), min(im.width, int(cx + mx)), min(im.height, int(cy + my)))
    if box[2] - box[0] < 8 or box[3] - box[1] < 8:
        return False
    rec = im.convert("RGB").crop(box)
    rec = rec.resize((rec.width * ESCALA_ROSTRO, rec.height * ESCALA_ROSTRO), Image.LANCZOS)
    b = io.BytesIO()
    rec.save(b, "PNG")
    R = rostros(b.getvalue())
    return None if R is None else bool(R)


def confirmar_rostro(v, W, H, tiempos, cam):
    """(fotogramas con un rostro dentro de la cámara, fotogramas mirados) o None si no hay Vision."""
    hits = n = 0
    for t in tiempos:
        png = run(["ffmpeg", "-v", "error", "-ss", f"{t:.1f}", "-i", v, "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"])
        r = rostro_en_camara(Image.open(io.BytesIO(png)), cam)
        if r is None:
            return None
        n += 1
        hits += bool(r)
    return hits, n


PASO_ROSTROS = 5     # segundos entre fotogramas de la comprobación completa
FRAC_CAMARA = 0.30   # fracción de fotogramas con rostro desde la cual hay cámara a lo largo de la clase
ABARCA_UN_TRAMO = 0.25   # un único tramo que abarca menos de esta fracción del video no es una cámara


def rostros_en_video(v, W, H, dur, caja, paso=PASO_ROSTROS):
    """Rostros de Vision en un fotograma cada `paso` s de TODO el video. Devuelve None sin Vision, o un dict con
    n (fotogramas), con_rostro, dentro/fuera (rostros dentro o fuera de la caja de la lámina) y tramos
    [(t0, t1, fotogramas)] de fotogramas con rostro (se unen si distan ≤ 2 pasos)."""
    ts = np.arange(2.0, max(dur - 1, 2.0), paso)
    con, dentro, fuera = [], 0, 0
    for t in ts:
        png = run(["ffmpeg", "-v", "error", "-ss", f"{t:.1f}", "-i", v, "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"])
        R = rostros(png)
        if R is None:
            return None
        if R:
            con.append(float(t))
        for a, b, c, d in R:
            cx, cy = (a + c) / 2 * W, (b + d) / 2 * H
            if caja[0] <= cx <= caja[2] and caja[1] <= cy <= caja[3]:
                dentro += 1
            else:
                fuera += 1
    tramos = []
    for t in con:
        if tramos and t - tramos[-1][1] <= 2 * paso:
            tramos[-1][1], tramos[-1][2] = t, tramos[-1][2] + 1
        else:
            tramos.append([t, t, 1])
    return dict(n=len(ts), con_rostro=len(con), dentro=dentro, fuera=fuera, tramos=[tuple(x) for x in tramos])


def _mmss(t):
    return f"{int(t) // 60}:{int(t) % 60:02d}"


def veredicto_rostros(r, dur):
    """(etiqueta, texto): SIN_CAMARA, UN_TRAMO, INTERMITENTE o CAMARA. Una cámara está a lo largo de la clase; una galería de
    Zoom o una foto dan rostros en un solo tramo corto aunque sean más del 5 % de un video breve (una clase breve: 9 de 159, 12:32-13:12)."""
    if r is None:
        return "SIN_VISION", "Vision no disponible: no se puede comprobar la presencia de cámara"
    n, k = r["n"], r["con_rostro"]
    pos = f"{r['dentro']} rostro(s) sobre la lámina, {r['fuera']} fuera"
    if k == 0:
        return "SIN_CAMARA", f"sin rostros en ningún fotograma ({n} fotogramas, uno cada {PASO_ROSTROS} s): sin cámara"
    tr = ", ".join(f"{_mmss(a)}-{_mmss(b)} ({m})" for a, b, m in r["tramos"][:6]) + (" …" if len(r["tramos"]) > 6 else "")
    abarca = (r["tramos"][-1][1] - r["tramos"][0][0]) / max(dur, 1)       # fracción del video entre el primer y el último rostro
    if len(r["tramos"]) == 1 and abarca < ABARCA_UN_TRAMO:
        return "UN_TRAMO", (f"rostros en {k} de {n} fotogramas, todos en un único tramo {tr} ({100 * abarca:.0f} % del video); {pos}: "
                            f"no es una cámara continua; mirar ese fotograma (lámina con foto, galería de Zoom, inicio o fin de la "
                            f"grabación) y, si no es contenido de la clase, `depurar` esa lámina")
    if k / n >= FRAC_CAMARA:
        return "CAMARA", f"rostros en {k} de {n} fotogramas ({100 * k / n:.0f} %), tramos {tr}; {pos}: hay cámara a lo largo de la clase"
    return "INTERMITENTE", (f"rostros en {k} de {n} fotogramas ({100 * k / n:.0f} %), tramos {tr}; {pos}: cámara intermitente o varias "
                            f"láminas con caras; mirar esos fotogramas antes de decidir")


# --- detección ----------------------------------------------------------------------------------------

FONDO_OSC, FRAC_BANDA, TOPE_BANDA = 50, 0.7, 0.4   # gris que un píxel de interfaz oscura no supera, fracción de píxeles de una banda y grosor máximo (fracción de la caja)
CLARO = 100                                   # gris sobre el cual una línea es margen de lámina (no negro) al buscar el negro del cuadro
DERIVA, TOL_DERIVA, OSCURO = 8, 60, 40   # px: cambio máximo de gris por fila en un degradado, desvío total tolerado y gris bajo el cual el otro lado de la recta es negro


def pasar_linea(P, S, borde, ref, ini, a, b, lim, tol):
    """Extensión de un lado de la caja que se detuvo en una recta continua. Las matrices vienen orientadas para que el lado avance
    hacia filas decrecientes; `ini` es la primera fila dentro de la caja, a:b el tramo del lado y `lim` la última fila permitida.
    Una recta continua es el borde de la lámina solo si más allá no hay contenido que cambie de lámina en lámina: el subrayado
    de un título (curso A: título azul sobre fondo blanco, el banner arriba) es una recta continua y su banda cambia con
    cada título. Se salta el grosor de la recta (con su filo suavizado), se avanza por filas del color del margen y se mide cuánto
    cambia la banda recorrida (`S`, desviación entre láminas). Según dónde termina la marcha:
    - en otra recta (el borde del banner): se pasa si cambia más del `ACT_F` de la banda;
    - en el borde del fotograma: solo si la banda cambia casi entera (`ACT_LIM`; una lámina a todo el ancho). Un pie de página
      estático que algunas láminas tapan también cambia, pero poco: no se pasa;
    - por un cambio de color: nunca (una ventana dentro de otra pantalla, como en la clase 1 de curso H).
    Devuelve la nueva fila inicial (la misma si no se pasa)."""
    if ini <= lim or not borde(ini - 1):
        return ini
    k = ini - 1
    while k > lim and ini - k <= 6 and (borde(k) or abs(np.median(P[k, a:b]) - ref) >= 8):
        k -= 1
    j = k
    prev = np.median(P[k, a:b])
    while j > lim and not borde(j):
        c = np.median(P[j, a:b])
        # color del margen: cerca de la referencia o, en un margen claro que deriva (degradado del fondo), con un cambio pequeño por fila
        if not (abs(c - ref) < tol or (ref >= CLARO and abs(c - prev) < DERIVA and abs(c - ref) < TOL_DERIVA)):
            break
        prev = c
        j -= 1
    banda = S[j + 1:k + 1, a:b]
    if banda.shape[0] < ACT_MIN:
        return ini
    if j <= lim:
        ok = (banda > ACT_T_LIM).mean() >= ACT_LIM
    elif borde(j):
        # más allá de la recta solo hay margen y la marcha termina contra el negro del cuadro: la recta era el marco de un título
        # dentro de la lámina (7a: marco del título y degradado gris hasta el borde negro), no el borde de la lámina. Solo con margen claro: con
        # lámina oscura, lo que sigue a la recta es la interfaz oscura (curso H 1: barra del temporizador sobre la lámina)
        oscuro = ref >= CLARO and j >= 1 and np.median(P[max(0, j - 4):max(1, j - 1), a:b]) < OSCURO
        ok = oscuro or (banda > ACT_T).mean() >= ACT_F
    else:
        ok = False
    return j + 1 if ok else ini


def pasar_lineas(P, S, borde, ref, ini, a, b, lim, tol):
    """`pasar_linea` repetida (hasta 3 veces): tras pasar una recta puede haber otra más arriba dentro del mismo título."""
    for _ in range(3):
        nuevo = pasar_linea(P, S, borde, ref, ini, a, b, lim, tol)
        if nuevo == ini:
            break
        ini = nuevo
    return ini


NEGRO = 10                                    # gris bajo el cual un píxel es negro
SALTO_BARRA = 40                              # gris que debe subir de golpe del borde de la barra a la lámina (un fondo oscuro con degradado no es barra)
NEGRO_BARRA = 20                              # gris bajo el cual un píxel es de una barra oscura fija (el gris 16 del borde de Zoom cuenta)
FRAC_NEGRO = 0.80                             # fracción de píxeles negros desde la cual una fila o columna es franja (la cámara puede taparle un tramo)
PROPORCIONES = (4 / 3, 3 / 2, 16 / 10, 16 / 9)   # proporciones estándar de una diapositiva
TOL_PROP = 0.03                               # diferencia relativa que aún cuenta como la misma proporción
TOL_CUADRO_COMPLETO = 0.005                   # cuánto puede alejarse el cuadro útil de 4:3 exacto para tomarlo entero como lámina
TOCA = 12                                     # px: a esta distancia del cuadro útil, la caja «toca» el borde


def es_estandar(ancho, alto):
    return any(abs(ancho / alto / p - 1) <= TOL_PROP for p in PROPORCIONES)


def cuadro_util(v, W, H, tiempos):
    """Cuadro del video sin las franjas negras constantes de los bordes (letterbox de Zoom o de la grabación), a resolución completa.
    Una fila (o columna) es negra si ≥ FRAC_NEGRO de sus píxeles son < NEGRO en la mediana de varios fotogramas; la media no sirve: la
    baldosa de la cámara sobre la franja negra (SDRA, curso F) la sube.
    Si lo que queda mide menos de la mitad del cuadro en un eje, es un video oscuro y no una franja: se devuelve el cuadro entero."""
    I = mediana_ventana(v, tiempos, (0, 0, W - W % 2, H - H % 2))
    oscuro = I < NEGRO
    ys, xs = np.where(oscuro.mean(axis=1) < FRAC_NEGRO)[0], np.where(oscuro.mean(axis=0) < FRAC_NEGRO)[0]
    if not len(ys) or not len(xs):
        return (0, 0, W, H)
    u = (int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1)
    if u[2] - u[0] < .5 * W or u[3] - u[1] < .5 * H:
        return (0, 0, W, H)
    return u


def hay_borde(v, W, H, tiempos, caja, lado):
    """¿Hay un borde claro de lámina (gradiente medio ≥ 25 a lo largo del lado) en el lado de la caja? Un lado de la caja que ya está en
    un borde real no se mueve: Complicaciones 12 tiene el pie de la lámina en y=931 y debajo la barra de Zoom hasta 1080."""
    x0, y0, x1, y1 = caja
    pos = {"arriba": y0, "abajo": y1, "izquierda": x0, "derecha": x1}[lado]
    horiz = lado in ("arriba", "abajo")
    a, b = (x0, x1) if horiz else (y0, y1)
    lo, hi = max(0, pos - 10), min(H if horiz else W, pos + 10)
    lo, hi, a, b = lo - lo % 2, hi - hi % 2, a - a % 2, b - b % 2
    if hi - lo < 8 or b - a < 8:
        return False
    ven = (a, lo, b, hi) if horiz else (lo, a, hi, b)
    gx, gy = gradientes(mediana_ventana(v, tiempos, ven))
    perfil = (gy > 18).mean(axis=1) if horiz else (gx > 18).mean(axis=0)   # fracción del lado con borde en cada línea
    return bool(perfil.max() >= .6)             # borde recto continuo (el texto de un título cruzando el lado no llega a 60 %)


def completar_caja(caja, util, borde=None):
    """La roja pierde a veces una franja de la lámina que cambia poco (el título sobre una banda de color: Fluidos, Pathophysiology).
    Si la caja no tiene una proporción estándar, toca los dos bordes del cuadro útil en un eje y completarla en el otro eje hasta ese
    cuadro da una proporción estándar, se completa. Devuelve (caja, completada)."""
    x0, y0, x1, y1 = caja
    ux0, uy0, ux1, uy1 = util
    toca_x = x0 <= ux0 + TOCA and x1 >= ux1 - TOCA
    toca_y = y0 <= uy0 + TOCA and y1 >= uy1 - TOCA
    # Video grabado de la lámina sola (curso A, 1280x960): el cuadro útil es 4:3 exacto y la lámina es todo el cuadro. La caja
    # pierde la cabecera y el pie de la plantilla (no cambian entre láminas) y, aunque quede en una proporción estándar (16:10), la portada
    # sale sin el logo de arriba. Un cuadro útil 4:3 exacto con la caja a todo el ancho y ≥ 75 % del alto se toma entero.
    if (toca_x and not toca_y and abs((ux1 - ux0) / (uy1 - uy0) / PROPORCIONES[0] - 1) <= TOL_CUADRO_COMPLETO
            and (y1 - y0) >= .75 * (uy1 - uy0)):
        return util, True
    if es_estandar(x1 - x0, y1 - y0):
        return caja, False
    if toca_x == toca_y:                       # toca ambos ejes (nada que completar) o ninguno
        if toca_x:
            return caja, False
        # ninguno: lámina cuadrada (4:3) con galería de Zoom al lado (curso L 4: caja 0,174,1032,698 y lámina real 0,20,1032,782). Se completa
        # un solo eje hasta el cuadro útil si la caja ya cubre más de la mitad de ese eje y el resultado es una proporción estándar;
        # si los dos ejes dan una proporción estándar no se sabe cuál falta y se deja.
        cand = []
        if (y1 - y0) > .5 * (uy1 - uy0):
            cand.append((x0, uy0, x1, uy1))
        if (x1 - x0) > .5 * (ux1 - ux0):
            cand.append((ux0, y0, ux1, y1))
        cand = [c for c in cand if es_estandar(c[2] - c[0], c[3] - c[1])]
        # un lado que se mueve no puede estar ya en un borde claro de lámina
        mov = lambda c: [l for l, d in (("arriba", c[1] - y0), ("abajo", c[3] - y1), ("izquierda", c[0] - x0), ("derecha", c[2] - x1)) if abs(d) > TOCA]
        if borde is not None:
            cand = [c for c in cand if not any(borde(l) for l in mov(c))]
        return (cand[0], True) if len(cand) == 1 else (caja, False)
    return (util, True) if es_estandar(ux1 - ux0, uy1 - uy0) else (caja, False)


def completar_proporcion(v, W, H, tiempos, caja, util):
    """Una franja estática de la lámina (cabecera de plantilla: Arritmias 2b dio 275,277,1644,918 y la lámina real empieza en 148, como
    en 2a) no cambia entre láminas y la caja la pierde. Si la proporción no es estándar, se extiende UN lado hasta la proporción
    estándar más cercana (≤ 45 % de ese eje, dentro del cuadro útil) y solo si en esa posición hay un borde claro de lámina; con
    más de un lado posible no se sabe cuál falta y se deja. Devuelve (caja, completada)."""
    x0, y0, x1, y1 = caja
    ux0, uy0, ux1, uy1 = util
    if es_estandar(x1 - x0, y1 - y0):
        return caja, False
    bw, bh = x1 - x0, y1 - y0
    cand = []
    for p in PROPORCIONES:
        e = int(round(bw / p - bh))                 # alto que falta
        if .03 * bh < e <= .45 * bh:
            if y0 - e >= uy0: cand.append(("arriba", (x0, y0 - e, x1, y1)))
            if y1 + e <= uy1: cand.append(("abajo", (x0, y0, x1, y1 + e)))
        e = int(round(bh * p - bw))                 # ancho que falta
        if .03 * bw < e <= .45 * bw:
            if x0 - e >= ux0: cand.append(("izquierda", (x0 - e, y0, x1, y1)))
            if x1 + e <= ux1: cand.append(("derecha", (x0, y0, x1 + e, y1)))
    validos = []
    for lado, c in cand:
        a, b = (c[1], c[3]) if lado in ("arriba", "abajo") else (c[0], c[2])
        pos = a if lado in ("arriba", "izquierda") else b
        if lado in ("arriba", "abajo"):
            ven = (max(0, c[0] - c[0] % 2), max(0, pos - 10 - (pos - 10) % 2), min(W, c[2] - c[2] % 2), min(H, pos + 10 - (pos + 10) % 2))
        else:
            ven = (max(0, pos - 10 - (pos - 10) % 2), max(0, c[1] - c[1] % 2), min(W, pos + 10 - (pos + 10) % 2), min(H, c[3] - c[3] % 2))
        if ven[2] - ven[0] < 8 or ven[3] - ven[1] < 8:
            continue
        gx, gy = gradientes(mediana_ventana(v, tiempos, ven))
        perfil = gy.mean(axis=1) if lado in ("arriba", "abajo") else gx.mean(axis=0)
        if perfil.max() >= 25:                      # borde claro de lámina contra la interfaz
            validos.append((lado, c))
    return (validos[0][1], True) if len(validos) == 1 else (caja, False)


def recortar_negro(v, W, H, tiempos, caja):
    """Barras negras fijas dentro de la caja (lámina 4:3 en un cuadro 16:9 de Zoom: curso F 5a daba la zona compartida entera).
    Una columna o fila es negra si ≥ 80 % de sus píxeles son < NEGRO_BARRA en la mediana de varios fotogramas. Se recorta desde cada borde
    solo si la barra mide entre 2 % y 40 % de ese eje y justo adentro hay lámina (gris mediano ≥ 25): una lámina negra no se recorta.
    No pierde contenido: ningún píxel de la barra supera casi nunca el negro."""
    x0, y0, x1, y1 = (c - c % 2 for c in caja)
    if x1 - x0 < 16 or y1 - y0 < 16:
        return caja
    I = mediana_ventana(v, tiempos, (x0, y0, x1, y1))
    osc = I < NEGRO_BARRA
    nueva = list(caja)
    for eje, ax, (lo, hi) in (("x", 0, (0, 2)), ("y", 1, (1, 3))):
        fr = osc.mean(axis=ax)                      # fracción negra de cada columna (x) o fila (y)
        n = len(fr)
        um = .8 if eje == "x" else .995             # filas: casi todo negro (un título sobre fondo oscuro tiene > 80 % oscuro y no es barra)
        base = caja[0] if eje == "x" else caja[1]
        # el primer o último píxel del cuadro puede traer una línea clara (borde del video): se saltan hasta 6 antes de contar el negro
        s0 = 0
        while s0 < min(6, n) and fr[s0] < um: s0 += 1
        k = s0
        while k < n and fr[k] >= um: k += 1
        if s0 < 6 and .02 * n <= k - s0 <= .4 * n:
            dentro = I[:, k:k + 5] if eje == "x" else I[k:k + 5, :]
            fuera = I[:, k - 3:k] if eje == "x" else I[k - 3:k, :]
            if np.median(dentro) >= 25 and np.median(dentro) - np.median(fuera) >= SALTO_BARRA: nueva[lo] = base + k
        s1 = 0
        while s1 < min(6, n) and fr[n - 1 - s1] < um: s1 += 1
        k = s1
        while k < n and fr[n - 1 - k] >= um: k += 1
        if s1 < 6 and .02 * n <= k - s1 <= .4 * n:
            dentro = I[:, n - k - 5:n - k] if eje == "x" else I[n - k - 5:n - k, :]
            fuera = I[:, n - k:n - k + 3] if eje == "x" else I[n - k:n - k + 3, :]
            if np.median(dentro) >= 25 and np.median(dentro) - np.median(fuera) >= SALTO_BARRA: nueva[hi] = base + n - k
    return tuple(nueva)


DIAP_K = 24            # fotogramas repartidos por el video para buscar el rectángulo de la diapositiva
DIAP_GRAD = 12         # gradiente (niveles de gris en 4 px) que cuenta como borde de la diapositiva contra la interfaz
DIAP_CONT = 0.6        # fracción de la longitud del lado que debe tener borde en un fotograma
DIAP_PERSISTE = 0.5    # fracción de los fotogramas en que un borde recto debe estar para ser persistente (el borde de un gráfico de una lámina no)
DIAP_TOPE = 0.4        # una franja que se recorta mide a lo sumo esta fracción del eje
DIAP_BANDA = 24        # px de la banda de afuera de un borde candidato que se examina (la franja entera puede traer miniaturas que cambian)
DIAP_OSC = 70          # gris mediano bajo el cual un píxel de la franja es de interfaz oscura (editor de PowerPoint en modo oscuro, galería de Zoom)
DIAP_FRAC_OSC = 0.6    # fracción de la franja que debe ser oscura
DIAP_ESTATICA = 0.5    # o la franja cambia menos de esta fracción de lo que cambia el centro de la lámina (barra de herramientas, miniaturas, notas)


def diapositiva_en_caja(v, W, H, dur, caja, detalle=None):
    """La caja de una clase grabada con el editor de PowerPoint, la galería de Zoom o una interfaz fija alrededor de la diapositiva
    abarca más que la diapositiva (curso K 5: miniaturas, cinta, notas; curso L 5: columna de participantes). Ajusta cada lado de `caja` hacia
    dentro hasta el borde recto PERSISTENTE (presente en ≥ DIAP_PERSISTE de DIAP_K fotogramas repartidos por el video) más interno tal que
    la banda de ≤ DIAP_BANDA px justo por fuera de ese borde sea interfaz: oscura (≥ DIAP_FRAC_OSC de sus píxeles bajo DIAP_OSC en la mediana) o
    estática (cambia menos de DIAP_ESTATICA de lo que cambia el centro de la caja). Solo recorta (nunca agranda) y como máximo DIAP_TOPE del
    eje por lado. Después afina cada lado al escalón real (`afinar_bordes`, ±4 px). Devuelve (caja, cambios) con cambios = {lado: px}.
    `detalle` (lista, opcional) recibe una línea por candidato examinado."""
    x0, y0, x1, y1 = (c - c % 2 for c in caja)
    if x1 - x0 < 64 or y1 - y0 < 64:
        return tuple(caja), {}
    tiempos = np.linspace(dur * .05, dur * .95, DIAP_K)
    fr = []
    for t in tiempos:
        raw = run(["ffmpeg", "-v", "error", "-ss", f"{t:.1f}", "-i", v, "-frames:v", "1", "-vf",
                   f"crop={x1 - x0}:{y1 - y0}:{x0}:{y0},format=gray", "-f", "rawvideo", "-"])
        if len(raw) == (x1 - x0) * (y1 - y0):
            fr.append(np.frombuffer(raw, np.uint8).reshape(y1 - y0, x1 - x0).astype(np.float32))
    if len(fr) < 8:
        return tuple(caja), {}
    F = np.stack(fr)
    h, w = F.shape[1:]
    med = np.median(F, axis=0)
    sd = F.std(axis=0) > ACT_T
    cy0, cy1, cx0, cx1 = int(.25 * h), int(.75 * h), int(.25 * w), int(.75 * w)
    centro = float(sd[cy0:cy1, cx0:cx1].mean())
    s = 2
    gx = np.zeros_like(F); gx[:, :, s:-s] = np.abs(F[:, :, 2 * s:] - F[:, :, :-2 * s])
    gy = np.zeros_like(F); gy[:, s:-s, :] = np.abs(F[:, 2 * s:, :] - F[:, :-2 * s, :])
    ra, rb, ca, cb = int(.15 * h), int(.85 * h), int(.15 * w), int(.85 * w)     # tramo central del otro eje: las esquinas traen la cámara y los botones
    # persistencia de cada columna (gx) y fila (gy)
    colp = np.array([float(((gx[:, ra:rb, max(c - 1, 0):c + 2].max(axis=2) > DIAP_GRAD).mean(axis=1) >= DIAP_CONT).mean()) for c in range(w)])
    filp = np.array([float(((gy[:, max(r - 1, 0):r + 2, ca:cb].max(axis=1) > DIAP_GRAD).mean(axis=1) >= DIAP_CONT).mean()) for r in range(h)])
    def grupos(p, lim):
        idx = np.where(p[:lim] >= DIAP_PERSISTE)[0]
        out, ini = [], None
        for i, c in enumerate(idx):
            if ini is None: ini = c
            if i + 1 == len(idx) or idx[i + 1] != c + 1:
                out.append(int(round((ini + c) / 2))); ini = None
        return out
    def franja_ok(sl):
        """sl: (slice filas, slice columnas) de la franja recortada."""
        z = med[sl]
        if z.size == 0:
            return False, 0, 0
        osc = float((z < DIAP_OSC).mean())
        ch = float(sd[sl].mean())
        return (osc >= DIAP_FRAC_OSC or ch <= DIAP_ESTATICA * centro), osc, ch
    nuevo, cambios, estaticas = [x0, y0, x1, y1], {}, set()
    for lado in ("izquierda", "derecha", "arriba", "abajo"):
        horiz = lado in ("arriba", "abajo")
        eje = h if horiz else w
        p = (filp if horiz else colp)
        tope = int(DIAP_TOPE * eje)
        cand = grupos(p if lado in ("arriba", "izquierda") else p[::-1], tope)   # distancia al borde de la caja
        mejor, solo_est = 0, False
        for d in cand:
            if d < 6:
                continue
            bw = min(DIAP_BANDA, d - 4)               # banda justo por fuera del borde candidato
            if lado == "izquierda": sl = (slice(None), slice(d - 3 - bw, d - 3))
            elif lado == "derecha": sl = (slice(None), slice(w - d + 3, w - d + 3 + bw))
            elif lado == "arriba": sl = (slice(d - 3 - bw, d - 3), slice(None))
            else: sl = (slice(h - d + 3, h - d + 3 + bw), slice(None))
            ok, osc, ch = franja_ok(sl)
            if detalle is not None:
                detalle.append(f"{lado} a {d} px: banda de afuera oscura {osc:.2f}, cambia {ch:.3f} (centro {centro:.3f}) → {'interfaz' if ok else 'lámina'}")
            if ok:
                mejor, solo_est = d, osc < DIAP_FRAC_OSC
        if mejor:
            cambios[lado] = mejor
            if solo_est:
                estaticas.add(lado)
            if lado == "izquierda": nuevo[0] = x0 + mejor
            elif lado == "derecha": nuevo[2] = x1 - mejor
            elif lado == "arriba": nuevo[1] = y0 + mejor
            else: nuevo[3] = y1 - mejor
    # una banda estática pero clara puede ser la cabecera de la plantilla, parte de la lámina (curso F 2b): solo se recorta si lo que queda
    # tiene una proporción estándar; una banda oscura es interfaz siempre (en curso L 5 la galería deja 1200x720, que no es estándar)
    if estaticas and not es_estandar(nuevo[2] - nuevo[0], nuevo[3] - nuevo[1]):
        for lado in estaticas:
            nuevo[{"izquierda": 0, "arriba": 1, "derecha": 2, "abajo": 3}[lado]] = (x0, y0, x1, y1)[{"izquierda": 0, "arriba": 1, "derecha": 2, "abajo": 3}[lado]]
            del cambios[lado]
        if detalle is not None:
            detalle.append(f"se deshacen los lados solo estáticos {sorted(estaticas)}: lo que queda no tiene proporción estándar")
    if not cambios:
        return tuple(caja), {}
    nuevo = tuple(nuevo)
    try:
        nuevo = afinar_bordes(v, W, H, np.linspace(dur * .1, dur * .9, 9), nuevo)
    except Exception:
        pass
    return nuevo, cambios


def detectar(v, limite=900, con_rostro=True):
    """Devuelve dict: W, H, dur, caja (lámina), camara (None o dict con forma, caja, circulo, rostro, confirmada)."""
    W, H, dur = info(v)
    limite = min(limite, dur)
    M = muestras(v, W, H, limite)
    if len(M) < 8:
        return dict(W=W, H=H, dur=dur, caja=(0, 0, W, H), camara=None, aviso="video demasiado corto para detectar")
    h, w = M.shape[1:]
    Dd = np.abs(np.diff(M.astype(np.int16), axis=0))
    D = Dd > 20                                   # cambio fuerte por píxel y paso
    frac = D.mean(axis=(1, 2))                    # fracción del cuadro que cambia en cada paso
    # cámara: píxeles que cambian en muchos pasos que NO son cambios de lámina
    tranq = frac <= np.percentile(frac, 70)
    mov = D[tranq].mean(axis=0)
    n, cam = componente_mayor(dilatar(mov > .15, 2)[::2, ::2]) if (mov > .15).any() else (0, None)
    if cam is not None:
        cam = tuple(c * 2 for c in cam)
    if n * 4 < .004 * h * w:
        cam = None                                # muy chica: puntero, ruido
    nucleo = cam
    if cam is not None:                           # completar con el movimiento sutil
        suave = (Dd[tranq] > CAM_T).mean(axis=0) > CAM_F
        suave = erosionar(dilatar(suave, CAM_C), CAM_C)
        x0, y0, x1, y1 = cam
        semilla = np.zeros((h, w), bool)
        semilla[y0:y1, x0:x1] = True
        ys, xs = np.where(crecer(semilla, suave | semilla))
        grande = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
        nucleo = cam
        if (grande[2] - grande[0]) * (grande[3] - grande[1]) <= .25 * h * w:   # si se desborda, queda el núcleo
            cam = grande
    # lámina: lo que cambia en los cambios de lámina, fuera de la cámara
    eventos = frac > max(.02, np.percentile(frac, 90))
    lamf = D[eventos].mean(axis=0)
    if cam is not None:
        x0, y0, x1, y1 = cam
        lamf[y0:y1, x0:x1] = 0
    _, caja = componente_mayor(dilatar(lamf > .25 * lamf.max(), 1))
    med = np.median(M[::max(1, len(M) // 60)], axis=0).astype(np.float32)
    cols, filas = np.where(med.mean(axis=0) > 12)[0], np.where(med.mean(axis=1) > 12)[0]
    bx0, by0, bx1, by1 = ((int(cols[0]), int(filas[0]), int(cols[-1]) + 1, int(filas[-1]) + 1)
                          if len(cols) and len(filas) else (0, 0, w, h))
    if caja:   # extender cada lado mientras la línea siguiente sea del color del margen y no sea un borde recto continuo
        x0, y0, x1, y1 = caja
        sub = M[::max(1, len(M) // 80)].astype(np.float32)
        p90 = np.percentile(sub, 90, axis=0)
        Sd = np.std(sub, axis=0)                  # cuánto cambia cada píxel entre láminas
        if cam is not None:
            Sd[cam[1]:cam[3], cam[0]:cam[2]] = 0  # el movimiento de la cámara no es contenido de la lámina
        gy, gx = np.abs(np.diff(med, axis=0)), np.abs(np.diff(med, axis=1))
        TOL, CONT = 20, .6
        X0, Y0, X1, Y1 = x0, y0, x1, y1
        ref_t, ref_b = np.median(p90[Y0:Y0 + 3, X0:X1]), np.median(p90[Y1 - 3:Y1, X0:X1])
        ref_l, ref_r = np.median(p90[Y0:Y1, X0:X0 + 3]), np.median(p90[Y0:Y1, X1 - 3:X1])
        borde_h = lambda y: (gy[y, X0:X1] > 18).mean() >= CONT if 0 <= y < gy.shape[0] else True
        borde_v = lambda x: (gx[Y0:Y1, x] > 18).mean() >= CONT if 0 <= x < gx.shape[1] else True
        color = lambda c, prev, ref: abs(c - ref) < TOL
        color_y = lambda c, prev, ref: abs(c - ref) < TOL or (ref >= CLARO and abs(c - prev) < DERIVA and abs(c - ref) < TOL_DERIVA)
        pt, pb, pl, pr = ref_t, ref_b, ref_l, ref_r
        while Y0 > by0 and not borde_h(Y0 - 1) and color_y(c := np.median(p90[Y0 - 1, X0:X1]), pt, ref_t): Y0, pt = Y0 - 1, c
        while Y1 < by1 and not borde_h(Y1 - 1) and color_y(c := np.median(p90[Y1, X0:X1]), pb, ref_b): Y1, pb = Y1 + 1, c
        while X0 > bx0 and not borde_v(X0 - 1) and color(c := np.median(p90[Y0:Y1, X0 - 1]), pl, ref_l): X0, pl = X0 - 1, c
        while X1 < bx1 and not borde_v(X1 - 1) and color(c := np.median(p90[Y0:Y1, X1]), pr, ref_r): X1, pr = X1 + 1, c
        # un lado que se detuvo por un cambio de color (no por una recta) y tras el cual solo hay gris claro hasta el negro del cuadro:
        # el borde de la lámina es ese negro (viñeteo del fondo; 7a: degradado de 253 a 213 antes del borde negro)
        def al_negro(med, pos, paso, tope, maxd):
            for k in range(1, maxd + 1):
                i = pos + paso * k
                if not 0 <= i < tope:
                    return None
                m = med(i)
                if m < OSCURO:
                    return i - paso
                if m < CLARO:
                    return None
            return None
        bw_, bh_ = X1 - X0, Y1 - Y0
        if X0 > bx0 and not borde_v(X0 - 1):
            r_ = al_negro(lambda i: np.median(p90[Y0:Y1, i]), X0 - 1, -1, w, int(.3 * bw_))
            X0 = X0 if r_ is None else r_
        if X1 < bx1 and not borde_v(X1 - 1):
            r_ = al_negro(lambda i: np.median(p90[Y0:Y1, i]), X1, 1, w, int(.3 * bw_))
            X1 = X1 if r_ is None else r_ + 1
        if Y1 < by1 and not borde_h(Y1 - 1):
            r_ = al_negro(lambda i: np.median(p90[i, X0:X1]), Y1, 1, h, int(.3 * bh_))
            Y1 = Y1 if r_ is None else r_ + 1
        # una recta continua pegada a la caja puede ser un subrayado de título, no el borde: ver pasar_linea
        hh, ww = p90.shape
        Y0 = pasar_lineas(p90, Sd, borde_h, ref_t, Y0, X0, X1, by0, TOL)
        Y1 = hh - pasar_lineas(p90[::-1], Sd[::-1], lambda k: borde_h(hh - 2 - k), ref_b, hh - Y1, X0, X1, hh - by1, TOL)
        X0 = pasar_lineas(p90.T, Sd.T, borde_v, ref_l, X0, Y0, Y1, bx0, TOL)
        X1 = ww - pasar_lineas(p90.T[::-1], Sd.T[::-1], lambda k: borde_v(ww - 2 - k), ref_r, ww - X1, Y0, Y1, ww - bx1, TOL)
        # bandas oscuras interiores (interfaz de Zoom o de la reunión alrededor de la diapositiva: «X está presentando», barra de botones,
        # laterales negros): una fila o columna es banda si ≥ FRAC_BANDA de sus píxeles no superan nunca (percentil 90 en el tiempo)
        # el gris FONDO_OSC. Se recorta un lado solo si la banda mide ≤ TOPE_BANDA de la caja y la separa de la lámina un borde recto continuo.
        osc = p90 < FONDO_OSC

        def recortar_bandas(X0, Y0, X1, Y1, ejes):
            """Por cada eje y lado: el borde recto continuo más interno dentro de TOPE_BANDA tal que afuera hay interfaz oscura
            (≥ FRAC_BANDA de píxeles que nunca superan FONDO_OSC) y adentro lámina (≤ 30 % oscuro), la zona de afuera es en su mayoría
            oscura (≥ 40 %; una barra clara de la interfaz puede interrumpirla) y no cambia entre láminas (un título que cambia sobre
            una banda oscura es la lámina)."""
            def lado(frac, borde, sd, ini, fin, sentido, tope):
                """frac(i): fracción oscura de la línea i; sd(a, b): fracción de píxeles que cambian entre láminas en [a, b)."""
                mejor = None
                for n in range(ini + sentido * 3, ini + sentido * (int(tope) + 1), sentido):
                    a, b = (ini, n) if sentido > 0 else (n, ini)
                    ext = [frac(i) for i in range(n - 3, n)] if sentido > 0 else [frac(i) for i in range(n, n + 3)]
                    inn = [frac(i) for i in range(n, n + 3)] if sentido > 0 else [frac(i) for i in range(n - 3, n)]
                    if min(ext) >= FRAC_BANDA and max(inn) <= .3 and borde(n - 1) \
                            and np.mean([frac(i) for i in range(a, b)]) >= .4 and sd(a, b) < .08:
                        mejor = n
                return mejor
            for eje in ejes:
                if eje == "x":
                    n = lado(lambda i: osc[Y0:Y1, i].mean(), borde_v, lambda a, b: (Sd[Y0:Y1, a:b] > ACT_T).mean(), X0, X1, 1, TOPE_BANDA * (X1 - X0))
                    if n is not None: X0 = n
                    n = lado(lambda i: osc[Y0:Y1, i].mean(), borde_v, lambda a, b: (Sd[Y0:Y1, a:b] > ACT_T).mean(), X1, X0, -1, TOPE_BANDA * (X1 - X0))
                    if n is not None: X1 = n
                else:
                    n = lado(lambda i: osc[i, X0:X1].mean(), borde_h, lambda a, b: (Sd[a:b, X0:X1] > ACT_T).mean(), Y0, Y1, 1, TOPE_BANDA * (Y1 - Y0))
                    if n is not None: Y0 = n
                    n = lado(lambda i: osc[i, X0:X1].mean(), borde_h, lambda a, b: (Sd[a:b, X0:X1] > ACT_T).mean(), Y1, Y0, -1, TOPE_BANDA * (Y1 - Y0))
                    if n is not None: Y1 = n
            return X0, Y0, X1, Y1
        # los laterales primero: con la banda lateral dentro, el borde de arriba y de abajo no es continuo en todo el ancho
        X0, Y0, X1, Y1 = recortar_bandas(X0, Y0, X1, Y1, "xyx")
        caja = (X0, Y0, X1, Y1)
    k = W / w
    esc = lambda c: tuple(int(round(z * k)) for z in c) if c else None
    tiempos_c = np.linspace(30, max(31, limite - 30), 9) if dur > 70 else np.linspace(dur * .1, dur * .9, 9)
    res = dict(W=W, H=H, dur=dur, caja=ajustar_lamina(v, W, H, tiempos_c, esc(caja)) if caja else None, camara=None)
    res["util"] = cuadro_util(v, W, H, tiempos_c)
    res["caja_completada"] = False
    if res["caja"]:
        res["caja"], res["caja_completada"] = completar_caja(res["caja"], res["util"], lambda l, cj=res["caja"]: hay_borde(v, W, H, tiempos_c, cj, l))
        if not res["caja_completada"]:
            res["caja"], res["caja_completada"] = completar_proporcion(v, W, H, tiempos_c, res["caja"], res["util"])
        res["caja"] = recortar_negro(v, W, H, tiempos_c, res["caja"])
        res["caja"] = afinar_bordes(v, W, H, tiempos_c, res["caja"])
    if cam:
        tiempos = np.linspace(30, max(31, limite - 30), 6) if dur > 70 else np.linspace(dur * .1, dur * .9, 6)
        c = refinar_camara(v, W, H, tiempos, esc(cam), esc(nucleo))
        c["rostro"] = confirmar_rostro(v, W, H, tiempos, c["caja"]) if con_rostro else None
        c["confirmada"] = bool(c["rostro"] and c["rostro"][0] >= 2)
        cj = res["caja"]
        c["sobre_lamina"] = bool(cj and not (c["caja"][2] <= cj[0] or c["caja"][0] >= cj[2] or c["caja"][3] <= cj[1] or c["caja"][1] >= cj[3]))
        res["camara"] = c
    return res


def resumen(res):
    """Texto de una línea por elemento, para imprimir."""
    L = [f"Lámina: {res['caja'][0]},{res['caja'][1]},{res['caja'][2]},{res['caja'][3]}  ({res['caja'][2] - res['caja'][0]}x{res['caja'][3] - res['caja'][1]})"]
    c = res.get("camara")
    if not c:
        L.append("Cámara: no detectada" + (f" ({res['aviso']})" if res.get("aviso") else ""))
        return L
    if c["rostro"] is None:
        est = "sin confirmar (Vision no disponible)"
    elif c["confirmada"]:
        est = f"confirmada: rostro en {c['rostro'][0]} de {c['rostro'][1]} fotogramas"
    else:
        est = f"MOVIMIENTO SIN ROSTRO ({c['rostro'][0]} de {c['rostro'][1]}): no se marca"
    forma = c["forma"] + (f" centro {c['circulo'][0]},{c['circulo'][1]} radio {c['circulo'][2]}" if c["circulo"] else "") \
        + (f" (borde débil en: {', '.join(c['debil'])}; revisar en la vista previa)" if c.get("debil") else "")
    L.append(f"Cámara: {forma}; caja {c['caja'][0]},{c['caja'][1]},{c['caja'][2]},{c['caja'][3]}; "
             f"{'sobre la lámina' if c['sobre_lamina'] else 'fuera de la lámina'}; {est}")
    return L


def vista(v, res, salida, t=None):
    """Fotograma con la lámina en verde y la cámara en rojo (círculo o rectángulo; naranja si no hay rostro)."""
    t = t if t is not None else min(res["dur"] * .5, 400)
    png = run(["ffmpeg", "-v", "error", "-ss", f"{t:.1f}", "-i", v, "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"])
    im = Image.open(io.BytesIO(png)).convert("RGB")
    d = ImageDraw.Draw(im)
    g = max(3, res["W"] // 300)
    if res["caja"]:
        d.rectangle(res["caja"], outline=(0, 220, 0), width=g)
    c = res.get("camara")
    if c:
        col = (230, 0, 0) if c["confirmada"] or c["rostro"] is None else (255, 150, 0)
        if c["circulo"]:
            cx, cy, r = c["circulo"]
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=g)
        else:
            d.rectangle(c["caja"], outline=col, width=g)
    im.thumbnail((900, 900))
    im.save(salida)
    return salida


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--vista", metavar="PNG", help="guarda un fotograma con la lámina en verde y la cámara en rojo")
    ap.add_argument("--limite", type=int, default=900, help="segundos del inicio del video que se analizan (900)")
    ap.add_argument("--t", type=float, help="segundo del fotograma de la vista (por omisión, la mitad, hasta 400)")
    ap.add_argument("--sin-rostro", action="store_true", help="no confirmar la cámara con Vision")
    ap.add_argument("--completo", action="store_true",
                    help="además busca rostros cada 5 s en TODO el video (galería de Zoom, cámara que aparece tarde); la caja y la cámara siguen saliendo de --limite")
    o = ap.parse_args()
    res = detectar(o.video, o.limite, not o.sin_rostro)
    print("\n".join(resumen(res)))
    if o.completo:
        etiqueta, texto = veredicto_rostros(rostros_en_video(o.video, res["W"], res["H"], res["dur"], res["caja"]), res["dur"])
        print(f"Comprobación completa ({res['dur'] / 60:.1f} min): {etiqueta}: {texto}")
    if o.vista:
        print(f"Vista previa: {vista(o.video, res, o.vista, o.t)}")


if __name__ == "__main__":
    main()
