#!/usr/bin/env python3
"""Apple Vision con tope de tiempo: OCR y rostros en un proceso hijo que se reinicia si se cuelga.

Vision a veces se queda colgado sin usar CPU (clase 20 del curso C, 2026-12-14: 11 min con 0 %; varias
veces en el control de láminas de un curso). Dentro del mismo proceso no se puede cortar, así que los scripts de
láminas le piden el trabajo a un servidor hijo (`python -I vision_tope.py --servidor`, el mismo intérprete, que ya
trae pyobjc-framework-Vision). Cada pedido tiene TOPE s: si no responde, se mata el hijo, se arranca otro y se repite
una vez; si vuelve a pasar, se lanza VisionTope y se avisa por stderr. El hijo se reutiliza entre pedidos (importar
Vision cuesta ~1 s).

Uso desde otro script (lo importan laminas_control.py, laminas_video.py, laminas_clase.py y marco_camara.py):
  import vision_tope
  vision_tope.ocr(ruta=…) o ocr(png=bytes, correccion=True) → [{"t", "c", "b": [x0, y0, x1, y1]}] (fracciones,
      origen arriba a la izquierda), o None si no hay Vision.
  vision_tope.rostros(png) → [[x0, y0, x1, y1]] o None si no hay Vision.
  Ambos lanzan VisionTope si Vision no respondió dos veces seguidas.
"""
import base64
import json
import os
import select
import subprocess
import sys

TOPE = 90          # s por imagen (una lámina tarda < 2 s; 90 deja margen a una imagen grande con el equipo ocupado)
REINTENTOS = 1


class VisionTope(Exception):
    pass


_hijo = [None]


def _arrancar():
    p = subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "--servidor"], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    _hijo[0] = p
    return p


def _matar():
    p = _hijo[0]
    _hijo[0] = None
    if p and p.poll() is None:
        p.kill()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            pass


def _pedir(req, que):
    for intento in range(REINTENTOS + 1):
        p = _hijo[0] if _hijo[0] and _hijo[0].poll() is None else _arrancar()
        try:
            p.stdin.write(json.dumps(req) + "\n")
            p.stdin.flush()
            listo, _, _ = select.select([p.stdout], [], [], TOPE)
            linea = p.stdout.readline() if listo else ""
        except (BrokenPipeError, OSError):
            linea = ""
        if linea:
            return json.loads(linea)
        _matar()
        print(f"  AVISO: Apple Vision no respondió en {TOPE} s ({que}); "
              + ("se reinicia y se repite" if intento < REINTENTOS else "se deja sin esa lectura"), file=sys.stderr)
    raise VisionTope(f"Apple Vision no respondió en {TOPE} s, {REINTENTOS + 1} veces ({que})")


def _req(png, ruta):
    if ruta is not None:
        return {"ruta": os.path.abspath(ruta)}
    return {"png": base64.b64encode(png).decode()}


def ocr(ruta=None, png=None, idiomas=("es-ES",), correccion=False, min_alto=0.006):
    r = _pedir({"op": "ocr", **_req(png, ruta), "idiomas": list(idiomas), "correccion": correccion, "min_alto": min_alto},
               f"OCR de {os.path.basename(ruta) if ruta else 'una imagen'}")
    if r.get("sin_vision"):
        return None
    if "error" in r:
        raise RuntimeError(f"Apple Vision falló: {r['error']}")
    return r["lineas"]


def rostros(png):
    r = _pedir({"op": "rostros", **_req(png, None)}, "rostros")
    if r.get("sin_vision"):
        return None
    if "error" in r:
        return None
    return r["rostros"]


# --- servidor (proceso hijo) -----------------------------------------------------------------------------------------
def _servidor():
    try:
        import Vision
        from Foundation import NSData, NSURL
    except ImportError:
        Vision = None
    for linea in sys.stdin:
        try:
            q = json.loads(linea)
            if Vision is None:
                r = {"sin_vision": True}
            else:
                if "ruta" in q:
                    h = Vision.VNImageRequestHandler.alloc().initWithURL_options_(NSURL.fileURLWithPath_(q["ruta"]), None)
                else:
                    d = base64.b64decode(q["png"])
                    h = Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(d, len(d)), None)
                if q["op"] == "ocr":
                    req = Vision.VNRecognizeTextRequest.alloc().init()
                    req.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
                    req.setRecognitionLanguages_(q["idiomas"])
                    if q["correccion"]:
                        req.setUsesLanguageCorrection_(True)
                    req.setMinimumTextHeight_(q["min_alto"])   # por defecto ignora el texto menor de 1/32 del alto
                else:
                    req = Vision.VNDetectFaceRectanglesRequest.alloc().init()
                ok, err = h.performRequests_error_([req], None)
                if not ok:
                    r = {"error": str(err)}
                elif q["op"] == "ocr":
                    lin = []
                    for o in req.results() or []:
                        c = o.topCandidates_(1)[0]
                        bb = o.boundingBox()   # origen abajo-izquierda
                        lin.append({"t": str(c.string()), "c": float(c.confidence()),
                                    "b": [bb.origin.x, 1 - bb.origin.y - bb.size.height, bb.origin.x + bb.size.width,
                                          1 - bb.origin.y]})
                    r = {"lineas": lin}
                else:
                    out = []
                    for o in req.results() or []:
                        bb = o.boundingBox()
                        out.append([bb.origin.x, 1 - bb.origin.y - bb.size.height, bb.origin.x + bb.size.width,
                                    1 - bb.origin.y])
                    r = {"rostros": out}
        except Exception as e:   # un pedido malo no debe tumbar el servidor
            r = {"error": f"{type(e).__name__}: {e}"}
        sys.stdout.write(json.dumps(r) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    if "--servidor" in sys.argv:
        _servidor()
    else:
        print(__doc__.strip())
