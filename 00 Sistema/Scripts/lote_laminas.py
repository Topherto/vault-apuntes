#!/usr/bin/env python3
"""Migra por lotes las láminas de las clases con «(láminas del video).pdf» a la nota de láminas con WebP (Procedimiento láminas de clase).

Solo biblioteca estándar; llama con `uv` a laminas_video.py, laminas_clase.py y laminas_control.py. Una clase por vez, reanudable.
El PDF anterior NO es referencia de calidad: la caja sale de `--caja auto` y la comprueba laminas_control.py.

Uso (desde la raíz del vault):
  python3 -I "00 Sistema/Scripts/lote_laminas.py" lista [--grupo TEXTO]
  python3 -I "00 Sistema/Scripts/lote_laminas.py" migrar CARPETA [CARPETA …]
  python3 -I "00 Sistema/Scripts/lote_laminas.py" lote [--grupo TEXTO] [--max N] [--parte I/N]     (las pendientes; salta las ya hechas; --parte reparte entre procesos)
  python3 -I "00 Sistema/Scripts/lote_laminas.py" reanudar [CARPETA …]                    (clases en COLA con nota ya generada: sigue desde la cámara y el control)
  python3 -I "00 Sistema/Scripts/lote_laminas.py" rehacer CARPETA [--caja diapositiva|auto] [--tapada]   (clase en COLA/REVISAR sin sellar: manda su nota y sus WebP a la papelera y la regenera)
  python3 -I "00 Sistema/Scripts/lote_laminas.py" informe                              (reescribe 00 Sistema/Registros/Lote de láminas.md)
  python3 -I "00 Sistema/Scripts/lote_laminas.py" enlaces [--ejecutar]                   (enlaces de láminas a ruta completa → forma relativa, tras mover WebP con Obsidian)
  python3 -I "00 Sistema/Scripts/lote_laminas.py" hojas CARPETA                        (rehace las hojas de la cola de una clase ya migrada)
  python3 -I "00 Sistema/Scripts/lote_laminas.py" retirar-pdf CARPETA                  (respalda y manda a la papelera el PDF del video, ya mirada la nota; hace falta antes de `depurar`)
  python3 -I "00 Sistema/Scripts/lote_laminas.py" cerrar CARPETA --visto [--nota "límites aceptados"]

Por clase, `migrar` hace, en este orden, y NUNCA se detiene por una duda (la deja en la cola de revisión):
  1. genera la nota y las WebP desde el video (`laminas_video.py VIDEO --caja auto`, con OCR de los dos motores y la cámara
     enmascarada al segmentar). Un «RECORTE SOSPECHOSO» o un error no instala nada: va a la cola con su vista previa.
  2. si la cámara quedó marcada SOBRE la lámina y con rostro confirmado: `laminas_clase.py camara --auto --ejecutar` (relleno plano,
     respaldo de las WebP en <respaldos>/laminas/). Una cámara con movimiento pero sin rostro va a la cola sin tapar.
  3. `laminas_control.py` (con `--completo` si la nota no trae cámara: la regla «sin cámara se comprueba en todo el video»).
  4. clasifica: LISTA (todo CUMPLE), REVISAR (alguna comprobación REVISAR) o COLA (FALLA, error o cámara dudosa); copia a
     `00 Sistema/Pruebas/Camara Auto/Cola de láminas/<clase>/` las hojas de contacto de lo marcado y regenera la ficha de la clase.
`migrar` no sella y no toca el PDF anterior. `cerrar --visto` sella (laminas_clase.py sellar), respalda el PDF anterior en
<respaldos>/laminas/pdf-retirados/ y lo manda a la papelera de Obsidian; solo se usa tras mirar las hojas.
Estado: <respaldos>/laminas/lote_estado.json (fuera de OneDrive); logs por clase en .../lote_logs/.
"""
import glob
import fcntl, json, unicodedata
from urllib.parse import unquote
import os
import re
import shutil
import subprocess
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402

RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SCRIPTS = os.path.join(RAIZ, "00 Sistema", "Scripts")
RESPALDOS = os.path.join(cv.RESPALDOS, "laminas")
ESTADO = os.path.join(RESPALDOS, "lote_estado.json")
LOGS = os.path.join(RESPALDOS, "lote_logs")
COLA = "00 Sistema/Pruebas/Camara Auto/Cola de láminas"
REGISTRO = "00 Sistema/Registros/Lote de láminas.md"
RAICES = ("",)   # todo el vault (salvo 00 Sistema y Adjuntos)
UV_OCR = ["uv", "run", "-q", "--python", "3.13", "--with", "numpy", "--with", "pymupdf", "--with", "pillow", "--with", "rapidocr",
          "--with", "onnxruntime", "--with", "pyobjc-framework-Vision", "python", "-I"]
UV_CTL = ["uv", "run", "-q", "--python", "3.13", "--with", "numpy", "--with", "pillow", "--with", "pyobjc-framework-Vision", "python", "-I"]
UV_IMG = ["uv", "run", "-q", "--python", "3.13", "--with", "pillow", "python", "-I"]
T_GEN, T_CTL, T_CAM = 3600, 1800, 1800
CAJA = "auto"   # modo de `--caja` con que migrar_una genera la nota (`rehacer --caja diapositiva` lo cambia)


def correr(cmd, timeout):
    try:
        r = subprocess.run(cmd, cwd=RAIZ, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        return r.returncode, (r.stdout or ""), (r.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "", f"tiempo agotado ({timeout} s)"


def slug(s):
    return re.sub(r"[^\w.-]+", "_", s).strip("_")[:80]


def nfc(s):
    """macOS lista los nombres en NFD y el teclado da NFC: sin normalizar, una clase con tilde tenía dos entradas de estado."""
    return unicodedata.normalize("NFC", s)


def cargar():
    try:
        return {nfc(k): v for k, v in json.load(open(ESTADO, encoding="utf-8")).items()}   # si hay dos, gana la última
    except (OSError, ValueError):
        return {}


def guardar(est):
    os.makedirs(RESPALDOS, exist_ok=True)
    tmp = f"{ESTADO}.{os.getpid()}.tmp"   # un temporal por proceso: con uno común, dos procesos del lote se pisaban
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(est, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ESTADO)


def pendientes(grupo=None):
    """Carpetas con «(láminas del video).pdf» y sin nota «(láminas).md»."""
    res = []
    for raiz in RAICES:
        for d, dirs, files in os.walk(os.path.join(RAIZ, raiz)):
            dirs[:] = [x for x in dirs if not x.startswith(".") and x not in ("Material complementario", "Láminas", "codigo")
                       and not (d == os.path.join(RAIZ, raiz).rstrip(os.sep) and x in ("00 Sistema", "Adjuntos"))]
            if any(f.endswith(" (láminas del video).pdf") for f in files) and not any(f.endswith(" (láminas).md") for f in files):
                rel = os.path.relpath(d, RAIZ)
                if not grupo or grupo.lower() in rel.lower():
                    res.append(rel)
    return sorted(res)


def video_de(rel):
    d = os.path.join(RAIZ, rel)
    vs = [f for f in os.listdir(d) if f.lower().endswith((".mp4", ".m4v", ".mov")) and "(láminas" not in f]
    if not vs:
        return None
    pref = [f for f in vs if f.rsplit(".", 1)[0] == os.path.basename(rel)]
    return os.path.join(rel, (pref or sorted(vs, key=lambda f: -os.path.getsize(os.path.join(d, f))))[0])


def nota_de(rel):
    n = glob.glob(os.path.join(RAIZ, glob.escape(rel), "* (láminas).md"))
    return os.path.relpath(n[0], RAIZ) if n else None


def prop_camara(nota):
    m = re.search(r'^camara:\s*"?(.*?)"?\s*$', open(os.path.join(RAIZ, nota), encoding="utf-8").read(), re.M)
    return m.group(1) if m else ""


def a_cola(rel, rutas, etiqueta):
    """Copia (como WebP) imágenes de revisión a la carpeta de la cola de esta clase."""
    rutas = [r for r in rutas if r and os.path.exists(r)]
    if not rutas:
        return []
    dest = os.path.join(RAIZ, COLA, slug("__".join(rel.split("/")[-2:])))
    os.makedirs(dest, exist_ok=True)
    cod = ("import sys,os\nfrom PIL import Image\nd,e=sys.argv[1],sys.argv[2]\nfor i,p in enumerate(sys.argv[3:],1):\n"
           " Image.open(p).convert('RGB').save(os.path.join(d,f'{e}_{i}.webp'),'WEBP',quality=80)\n")
    r = subprocess.run(UV_IMG + ["-c", cod, dest, etiqueta] + rutas, cwd=RAIZ, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return [os.path.relpath(p, RAIZ) for p in sorted(glob.glob(os.path.join(dest, f"{etiqueta}_*.webp")))] if r.returncode == 0 else []


VISTA_PY = r"""
import sys, subprocess, io, json
from PIL import Image, ImageDraw
v, salida, caja, cam = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(",")], json.loads(sys.argv[4])
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v], capture_output=True, text=True).stdout)
ims = []
for f in (0.2, 0.5, 0.8):
    png = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(dur * f), "-i", v, "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
    im = Image.open(io.BytesIO(png)).convert("RGB"); d = ImageDraw.Draw(im); w = max(3, im.width // 300)
    d.rectangle(caja, outline=(0, 200, 0), width=w)
    if cam.get("c"):
        cx, cy, r = cam["c"]; d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(230, 0, 0), width=w)
    elif cam.get("r"):
        d.rectangle(cam["r"], outline=(230, 0, 0), width=w)
    ims.append(im.resize((int(im.width * 420 / im.height), 420)))
W = sum(i.width for i in ims); hoja = Image.new("RGB", (W, 420), "white"); x = 0
for i in ims:
    hoja.paste(i, (x, 0)); x += i.width
hoja.save(salida, "WEBP", quality=80)
"""


def vista_caja(rel, nota, video):
    """Imagen con la caja de la lámina (verde) y la cámara (roja) sobre tres fotogramas del video, para la cola."""
    txt = open(os.path.join(RAIZ, nota), encoding="utf-8").read()
    m = re.search(r'^caja:\s*"?(\d+,\d+,\d+,\d+)', txt, re.M)
    if not m or not video:
        return []
    cam = {}
    pc = prop_camara(nota)
    mc = re.search(r"centro (\d+),(\d+) radio (\d+)", pc)
    mr = re.search(r"caja (\d+),(\d+),(\d+),(\d+)", pc)
    if mc:
        cam = {"c": [int(x) for x in mc.groups()]}
    elif mr:
        cam = {"r": [int(x) for x in mr.groups()]}
    dest = os.path.join(RAIZ, COLA, slug("__".join(rel.split("/")[-2:])))
    os.makedirs(dest, exist_ok=True)
    salida = os.path.join(dest, "caja_1.webp")
    r = subprocess.run(UV_IMG + ["-c", VISTA_PY, os.path.join(RAIZ, video), salida, m.group(1), json.dumps(cam)], cwd=RAIZ,
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return [os.path.relpath(salida, RAIZ)] if r.returncode == 0 and os.path.exists(salida) else []



def migrar_una(rel, log, reanudar=False):
    t0 = time.time()
    out = dict(carpeta=rel, inicio=time.strftime("%Y-%m-%d %H:%M"), pasos=[], hojas=[])
    log.write(f"\n===== {rel}\n")

    def paso(txt):
        out["pasos"].append(txt)
        log.write(txt + "\n")
        log.flush()

    if nota_de(rel) and not reanudar:
        out.update(resultado="OMITIDA", motivo="ya tiene nota de láminas")
        return out
    video = video_de(rel)
    if not video:
        out.update(resultado="COLA", motivo="sin video en la carpeta")
        return out
    nota = nota_de(rel)
    if reanudar and nota:
        log.write("reanudada: la nota ya existe, se sigue desde la cámara\n")
    else:
        # 1. generar
        rc, so, se = correr(UV_OCR + [os.path.join(SCRIPTS, "laminas_video.py"), video, "--caja", CAJA], T_GEN)
        log.write(so[-3000:] + "\n" + se[-1500:] + "\n")
        nota = nota_de(rel)
        if rc != 0 and not nota and "RECORTE SOSPECHOSO" in (so + se):
            # la guarda del OCR confunde el número de diapositiva al pie con texto cortado (una clase: 21 de 22); la caja la juzgan
            # caja_video y proporcion_caja del control, que dan FALLA si de verdad corta la lámina
            out["dudas"] = ["RECORTE SOSPECHOSO aceptado (OCR de borde); la caja la juzgó el control"]
            rc, so, se = correr(UV_OCR + [os.path.join(SCRIPTS, "laminas_video.py"), video, "--caja", CAJA, "--aceptar-recorte"], T_GEN)
            log.write(so[-3000:] + "\n" + se[-1500:] + "\n")
            nota = nota_de(rel)
        if rc != 0 or not nota:
            motivo = "RECORTE SOSPECHOSO (la caja automática corta texto en el borde)" if "RECORTE SOSPECHOSO" in (so + se) else \
                "error al generar: " + (se.strip().splitlines() or so.strip().splitlines() or ["sin salida"])[-1][:200]
            png = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"vista_lote_{slug(rel)}.png")
            correr(UV_OCR + [os.path.join(SCRIPTS, "laminas_video.py"), video, "--vista", png], 1200)
            out["hojas"] += a_cola(rel, [png], "vista")
            out.update(resultado="COLA", motivo=motivo, minutos=round((time.time() - t0) / 60, 1))
            return out
    paso("generada: " + nota)
    # 2. cámara
    cam = prop_camara(nota)
    out["camara"] = cam
    if "sobre la lámina" in cam and "tapada el" not in cam:
        if "movimiento sin rostro" in cam or "sin rostro" in cam:
            out["dudas"] = ["cámara con movimiento pero sin rostro: no se tapó"]
        else:
            rc, so, se = correr([sys.executable, "-I", os.path.join(SCRIPTS, "laminas_clase.py"), "camara", rel, "--auto", "--ejecutar",
                                 "--motivo", "cámara del docente sobre la lámina (lote automático)"], T_CAM)
            log.write(so[-2500:] + "\n" + se[-800:] + "\n")
            if rc != 0:
                out["dudas"] = ["camara --auto falló: " + (se.strip().splitlines() or so.strip().splitlines() or ["sin salida"])[-1][:160]]
            else:
                paso("cámara tapada con camara --auto")
                m = re.search(r"antes/después: (.*)", so)
                out["hojas"] += a_cola(rel, [p for p in (m.group(1).split() if m else []) if p != "-"], "camara")
                m2 = re.search(r"fondo no uniforme \(mirar el antes/después\): (.*)", so)
                if m2 and m2.group(1).strip() != "ninguna":
                    out.setdefault("dudas", []).append("fondo no uniforme bajo la cámara en L" + m2.group(1).strip())
    # 3. control (con --completo si no hay cámara)
    con_completo = not any(k in cam for k in ("círculo", "rectángulo", "sin borde"))
    rc, so, se = correr(UV_CTL + [os.path.join(SCRIPTS, "laminas_control.py"), rel, "--json"] + (["--completo"] if con_completo else []), T_CTL)
    log.write(so[-1500:] + "\n" + se[-800:] + "\n")
    try:
        inf = json.loads(so[so.index("{"):])
    except ValueError:
        out.update(resultado="COLA", motivo="el control no dio informe: " + (se.strip().splitlines() or ["sin salida"])[-1][:160],
                   minutos=round((time.time() - t0) / 60, 1))
        return out
    out["control"] = {c["id"]: c["estado"] + (" L" + ",".join(map(str, c["laminas"][:8])) if c["laminas"] else "") for c in inf["comprobaciones"]}
    out["n_laminas"] = inf["n_laminas"]
    out["veredicto"] = inf["veredicto"]
    marcados = [c["id"] for c in inf["comprobaciones"] if c["estado"] in ("FALLA", "REVISAR")]
    if marcados:
        out["hojas"] += a_cola(rel, inf.get("hojas", []), "control")
    if any(c["id"] in ("proporcion_caja", "caja_video", "texto_borde") and c["estado"] in ("FALLA", "REVISAR") for c in inf["comprobaciones"]):
        out["hojas"] += vista_caja(rel, nota, video)
    graves = [d for d in out.get("dudas", []) if not d.startswith(("RECORTE SOSPECHOSO aceptado", "fondo no uniforme"))]
    if graves or inf["veredicto"] == "FALLA":
        out["resultado"] = "COLA"
        out["motivo"] = "; ".join(([f"control FALLA en {', '.join(c['id'] for c in inf['comprobaciones'] if c['estado'] == 'FALLA')}"] if inf["veredicto"] == "FALLA" else [])
                                  + graves)
    else:
        aceptado = bool(out.get("dudas"))
        out["resultado"] = "REVISAR" if marcados or aceptado else "LISTA"
        out["motivo"] = "; ".join(([("REVISAR en " + ", ".join(marcados))] if marcados else []) + out.get("dudas", [])) or "todas las comprobaciones CUMPLE"
    out["minutos"] = round((time.time() - t0) / 60, 1)
    # 4. ficha de la clase (no es fatal)
    correr([sys.executable, "-I", os.path.join(SCRIPTS, "estado_clases.py"), "actualizar", rel, "--ejecutar"], 600)
    return out


def retirar_pdfs(pdfs):
    """Respalda en pdf-retirados/ y manda a la papelera de Obsidian los «(láminas del video).pdf» anteriores."""
    if not pdfs:
        return
    dest = os.path.join(RESPALDOS, "pdf-retirados")
    os.makedirs(dest, exist_ok=True)
    nombre = cv.nombre_vault()
    for p in pdfs:
        shutil.copy2(p, dest)
        r = subprocess.run(["obsidian", f"vault={nombre}", "delete", f"path={nfc(os.path.relpath(p, RAIZ))}"], capture_output=True, text=True)
        print("PDF anterior →", "papelera" if r.returncode == 0 and not os.path.exists(p) else "NO se pudo mandar a la papelera: " + r.stdout[-200:])


def cmd_retirar_pdf(rel):
    """Retira el PDF del video de una clase cuya nota ya se miró, para poder depurar (depurar se niega con nota y PDF a la vez)."""
    rel = rel.rstrip("/")
    if not nota_de(rel):
        sys.exit("la clase no tiene nota de láminas")
    retirar_pdfs(glob.glob(os.path.join(RAIZ, glob.escape(rel), "* (láminas del video).pdf")))


def _nombre_vault():
    return cv.nombre_vault()


def cmd_rehacer(rel, caja, tapada=False):
    """Regenera la nota de una clase que NO está sellada: manda la nota y sus WebP a la papelera de Obsidian (con el CLI, que es el
    único que usa la papelera) y vuelve a migrarla con `laminas_video.py --caja CAJA`. Se niega con la nota sellada y con la cámara tapada
    (salvo `--tapada`: la cámara quedó tapada a medias y la nota no está sellada; el respaldo de la nota y las WebP se hace igual)."""
    global CAJA
    rel = rel.rstrip("/")
    nota = nota_de(rel)
    if not nota:
        sys.exit("la clase no tiene nota de láminas: usar `migrar`")
    texto = open(os.path.join(RAIZ, nota), encoding="utf-8").read()
    fm = texto.split("\n---", 2)[0]
    if re.search(r"^calidad:\s*\S", fm, re.M) or ("tapada el" in fm and not tapada):
        sys.exit("la nota está sellada o con la cámara tapada (sin --tapada): no se rehace")
    if re.search(r"^tramos:\s*\S", fm, re.M):
        sys.exit("la nota usa `tramos` (varias cajas por video): `rehacer` solo pasa una caja y los perdería; regenerar con `laminas_video.py VIDEO --tramo …`")
    nombre = _nombre_vault()
    carpeta = os.path.join(RAIZ, rel)
    # respaldo fuera de OneDrive de la nota y de las WebP
    resp = os.path.join(RESPALDOS, "rehacer-previo", slug(rel))
    os.makedirs(resp, exist_ok=True)
    shutil.copy2(os.path.join(RAIZ, nota), resp)
    if os.path.isdir(os.path.join(carpeta, "Láminas")):
        shutil.copytree(os.path.join(carpeta, "Láminas"), os.path.join(resp, "Láminas"), dirs_exist_ok=True)
    nfiles = 0
    for f in sorted(glob.glob(os.path.join(carpeta, "Láminas", "L*.webp"))) + [os.path.join(RAIZ, nota)]:
        r = subprocess.run(["obsidian", f"vault={nombre}", "delete", f"path={nfc(os.path.relpath(f, RAIZ))}"], capture_output=True, text=True)
        if os.path.exists(f):
            sys.exit(f"no se pudo mandar a la papelera {f}: {r.stdout[-200:]}")
        nfiles += 1
    print(f"{nfiles} archivos a la papelera (respaldo en {resp})", flush=True)
    CAJA = caja
    cmd_migrar([rel])


def cmd_lista(grupo):
    est = cargar()
    p = pendientes(grupo)
    for rel in p:
        print(f"{est.get(nfc(rel), {}).get('resultado', 'pendiente'):10} {rel}")
    print(f"\n{len(p)} carpetas con PDF del video y sin nota de láminas")


def cmd_migrar(carpetas, hechas_ok=True, reanudar=False):
    os.makedirs(LOGS, exist_ok=True)
    est = cargar()
    for rel in carpetas:
        rel = rel.rstrip("/")
        with open(os.path.join(LOGS, slug(rel) + ".log"), "a", encoding="utf-8") as log:
            try:
                r = migrar_una(rel, log, reanudar)
            except Exception as e:  # una clase con error no detiene el lote
                r = dict(carpeta=rel, resultado="COLA", motivo=f"excepción del script: {type(e).__name__}: {e}"[:200])
        with open(ESTADO + ".lock", "w") as lk:  # varios procesos del lote (--parte) escriben el mismo estado: se relee y se fusiona
            fcntl.flock(lk, fcntl.LOCK_EX)
            est = cargar()
            est[nfc(rel)] = r
            guardar(est)
        print(f"[{r['resultado']:7}] {rel} — {r.get('motivo', '')} ({r.get('minutos', '?')} min)", flush=True)
    cmd_informe()


def cmd_informe():
    est = cargar()
    orden = {"COLA": 0, "REVISAR": 1, "LISTA": 2, "OMITIDA": 3}
    n = {k: sum(1 for v in est.values() if v["resultado"] == k) for k in orden}
    L = ["---", "tipo: registro", "---", "# Lote de láminas", "",
         "Generado por `lote_laminas.py informe` (se reescribe; el estado está en `<respaldos>/laminas/lote_estado.json`). "
         "Ninguna clase de esta lista está sellada ni ha perdido su PDF anterior: eso lo hace `cerrar --visto` tras mirar las hojas.", "",
         f"**Cola:** {n['COLA']} · **Revisar:** {n['REVISAR']} · **Lista:** {n['LISTA']} · **Omitidas:** {n['OMITIDA']}", "",
         "| Resultado | Clase | Láminas | Motivo | Hojas |", "|---|---|---|---|---|"]
    for rel, v in sorted(est.items(), key=lambda kv: (orden.get(kv[1]["resultado"], 9), kv[0])):
        hojas = " ".join(f"[[{h}\\|{i}]]" for i, h in enumerate(v.get("hojas", []), 1))
        L.append(f"| {v['resultado']} | {rel} | {v.get('n_laminas', '')} | {v.get('motivo', '').replace('|', '/')} | {hojas} |")
    open(os.path.join(RAIZ, REGISTRO), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print(f"Registro: {REGISTRO} (cola {n['COLA']}, revisar {n['REVISAR']}, lista {n['LISTA']})")


def cmd_hojas(rel):
    """Rehace las hojas de la cola de una clase ya migrada (control y vista de la caja) sin regenerar nada."""
    rel = rel.rstrip("/")
    nota = nota_de(rel)
    if not nota:
        sys.exit("la clase no tiene nota de láminas")
    rc, so, se = correr(UV_CTL + [os.path.join(SCRIPTS, "laminas_control.py"), rel, "--json"], T_CTL)
    inf = json.loads(so[so.index("{"):])
    hojas = a_cola(rel, inf.get("hojas", []), "control") + vista_caja(rel, nota, video_de(rel))
    est = cargar()
    est.setdefault(rel, dict(carpeta=rel, resultado="REVISAR"))["hojas"] = hojas
    guardar(est)
    print(f"{rel}: {inf['veredicto']}; hojas: {hojas}")


def cmd_cerrar(rel, visto, nota_txt):
    if not visto:
        sys.exit("cerrar exige --visto: se sella tras mirar las hojas de contacto o el mosaico")
    rel = rel.rstrip("/")
    pdfs = glob.glob(os.path.join(RAIZ, glob.escape(rel), "* (láminas del video).pdf"))
    if not nota_de(rel):
        sys.exit("la clase no tiene nota de láminas")
    cmd = [sys.executable, "-I", os.path.join(SCRIPTS, "laminas_clase.py"), "sellar", rel, "--visto"] + (["--nota", nota_txt] if nota_txt else [])
    rc, so, se = correr(cmd, 1800)
    print(so[-1200:], se[-600:])
    if rc != 0:
        sys.exit("sellar no selló (revisar el informe); el PDF anterior no se tocó")
    retirar_pdfs(pdfs)
    correr([sys.executable, "-I", os.path.join(SCRIPTS, "estado_clases.py"), "actualizar", rel, "--ejecutar"], 600)
    est = cargar()
    if nfc(rel) in est:
        est[nfc(rel)]["resultado"] = "CERRADA"
        guardar(est)


def cmd_enlaces(ejecutar):
    """Deja en forma relativa (![[Láminas/L##.webp]]) los enlaces que apuntan a la propia carpeta de la nota.

    Obsidian, al mover WebP L##.webp en una clase, reescribe a ruta completa los enlaces de otras notas (el nombre corto es ambiguo):
    `depurar` y el control solo reconocen la forma relativa. Es seguro correrlo cuando Obsidian no está moviendo archivos."""
    cambiadas = 0
    for dp, dn, fn in os.walk(RAIZ):
        dn[:] = [d for d in dn if not d.startswith(".")]
        if "Láminas" not in [nfc(d) for d in dn]:  # solo carpetas de clase con WebP propios (nfc: macOS puede dar el nombre en NFD) (notas de láminas, apuntes y fichas de esa carpeta)
            continue
        for f in fn:
            if not f.endswith(".md"):
                continue
            ruta = os.path.join(dp, f)
            carpeta = nfc(os.path.relpath(dp, RAIZ))
            t = open(ruta, encoding="utf-8").read()
            n, k = re.subn(r"!\[\[([^\]|\n]+)/(Láminas/L\d+\.webp)\]\]",
                           lambda m: f"![[{m.group(2)}]]" if nfc(m.group(1)) == carpeta else m.group(0), t)
            # forma Markdown con la ruta codificada: ![texto](Carpeta/con%20espacios/Láminas/L05.webp)
            n = re.sub(r"(!\[[^\]\n]*\]\()([^)\n]+)/(Láminas/L\d+\.webp\))",
                       lambda m: m.group(1) + m.group(3) if nfc(unquote(m.group(2))) == carpeta else m.group(0), n)
            if n != t:
                cambiadas += 1
                print("normalizada:", os.path.relpath(ruta, RAIZ)) if ejecutar and cambiadas <= 3 else None
                if ejecutar:
                    open(ruta, "w", encoding="utf-8").write(n)
    print(f"{cambiadas} nota(s) con enlaces de ruta completa" + ("" if ejecutar else " (simulación: agregar --ejecutar)"))


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ("lista", "migrar", "lote", "reanudar", "informe", "cerrar", "hojas", "retirar-pdf", "enlaces", "rehacer"):
        sys.exit(__doc__)
    cmd, rest = a[0], a[1:]
    opt = lambda k: (rest[rest.index(k) + 1] if k in rest and rest.index(k) + 1 < len(rest) else None)
    if cmd == "lista":
        cmd_lista(opt("--grupo"))
    elif cmd == "migrar":
        cmd_migrar([x for x in rest if not x.startswith("--")])
    elif cmd == "lote":
        est = cargar()
        p = [r for r in pendientes(opt("--grupo")) if est.get(nfc(r), {}).get("resultado") not in ("LISTA", "REVISAR", "COLA", "OMITIDA", "CERRADA")]
        if opt("--parte"):  # «I/N»: la parte I (desde 0) de N, para correr varios procesos a la vez
            i, n = (int(x) for x in opt("--parte").split("/"))
            p = p[i::n]
        if opt("--max"):
            p = p[:int(opt("--max"))]
        print(f"{len(p)} clases por migrar", flush=True)
        cmd_migrar(p)
    elif cmd == "reanudar":
        # clases en COLA cuya nota ya existe (el control dio tiempo agotado o error): sigue desde la cámara, sin regenerar las láminas
        est = cargar()
        p = [x for x in rest if not x.startswith("--")] or [r for r, v in est.items() if v.get("resultado") == "COLA" and nota_de(r)]
        print(f"{len(p)} clases por reanudar", flush=True)
        cmd_migrar(p, reanudar=True)
    elif cmd == "informe":
        cmd_informe()
    elif cmd == "hojas":
        cmd_hojas(rest[0])
    elif cmd == "retirar-pdf":
        cmd_retirar_pdf(rest[0])
    elif cmd == "enlaces":
        cmd_enlaces("--ejecutar" in rest)
    elif cmd == "rehacer":
        cmd_rehacer([x for x in rest if not x.startswith("--") and x != opt("--caja")][0], opt("--caja") or "diapositiva", "--tapada" in rest)
    else:
        cmd_cerrar(rest[0], "--visto" in rest, opt("--nota"))


if __name__ == "__main__":
    main()
