"""Convierte un PDF escaneado en un PDF con capa de texto invisible (OCR nativo de macOS).

Usa `ocr_palabras.swift` (Apple Vision, sin instalar nada) para leer cada palabra con su posición e
inserta ese texto en modo invisible sobre la imagen. El PDF queda igual a la vista, pero se puede
buscar, seleccionar y leer con `enlazar_citas.py`, `enlazar_figuras.py` y `pdf_info.py`.

Uso (por defecto escribe una copia; no toca el original):
  uv run -q --with pymupdf python -I ocr_buscable.py ENTRADA.pdf SALIDA.pdf [idiomas]
Idiomas: códigos de Vision separados por comas (por defecto en-US,es-ES).

Límites: el texto es el que Vision reconoce, sin corrección ortográfica (para no alterar cifras);
los números en superíndice se leen como texto normal y a veces pegados a la palabra anterior. El OCR
no es una fuente: las cifras de un apunte siguen saliendo de la lectura de la página.
"""
import json
import os
import subprocess
import sys

import pymupdf

AQUI = os.path.dirname(os.path.abspath(__file__))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if len(args) < 2:
        print(__doc__.strip())
        return
    entrada, salida = args[0], args[1]
    idiomas = args[2] if len(args) > 2 else "en-US,es-ES"
    if os.path.exists(salida):
        raise SystemExit(f"{salida} ya existe; no se sobrescribe.")
    p = subprocess.run(["swift", os.path.join(AQUI, "ocr_palabras.swift"), entrada, idiomas], capture_output=True, text=True)
    if p.returncode != 0 or not p.stdout.strip():
        raise SystemExit(f"OCR falló: {p.stderr.strip()[:300]}")
    paginas = json.loads(p.stdout)
    doc = pymupdf.open(entrada)
    total = 0
    for pg in paginas:
        pagina = doc[pg["p"] - 1]
        if pagina.rotation:
            raise SystemExit(f"La página {pg['p']} está rotada; no se soporta.")
        # el OCR midió la CropBox: pasar a coordenadas de la página (origen arriba a la izquierda)
        ox, oy = pagina.rect.x0, pagina.rect.y0
        for texto, x0, y0, x1, y1 in pg["palabras"]:
            ancho = x1 - x0
            largo = pymupdf.get_text_length(texto, fontname="helv", fontsize=1)
            if ancho <= 0 or largo <= 0:
                continue
            tam = min(ancho / largo, (y1 - y0) / 0.72)  # ajusta el ancho sin pasarse del alto de la línea
            pagina.insert_text((ox + x0, oy + y1 - 0.2 * (y1 - y0)), texto, fontname="helv", fontsize=tam, render_mode=3)
            total += 1
    doc.save(salida, garbage=0, deflate=True)
    print(f"{total} palabras en {len(paginas)} páginas. Escrito en {salida}")


if __name__ == "__main__":
    main()
