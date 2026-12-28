#!/usr/bin/env python3
"""
fichas_pdf.py - Generador centralizado y estandarizado de fichas Markdown de PDF.

Uso:
    python3 fichas_pdf.py <archivo_resueltos.json> [--carpeta-salida "Adjuntos/Fichas de PDF"]

Formato de salida de cada ficha:
    Frontmatter estructurado que leen 00 Sistema/Bases/Bibliografía.base y Salud del vault.base,
    con cálculo de huella MD5, tamaño en disco, enlaces interactivos y metadatos clínicos.
"""

import sys
import os
import json
import re
import hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402
import unicodedata
from collections import Counter

def calcular_md5_y_tamano(ruta_pdf):
    nfc_path = unicodedata.normalize("NFC", ruta_pdf)
    if not os.path.exists(nfc_path):
        return "", 0, 0
    try:
        with open(nfc_path, "rb") as f:
            data = f.read()
        h = hashlib.md5(data).hexdigest()[:8]
        size_b = len(data)
        size_kb = size_b // 1024
        return h, size_b, size_kb
    except Exception:
        return "", 0, 0

CAMPOS_SEGUIMIENTO = ("estado_lectura", "fecha_ultima_revision", "n_revisiones")


def leer_seguimiento(ruta_ficha, campos=CAMPOS_SEGUIMIENTO):
    """Devuelve los campos de una línea (por omisión, los de seguimiento de lectura que el usuario anotó a mano) de una
    ficha ya existente, para no borrarlos al reescribirla. Sin ficha o sin valor, queda vacío."""
    valores = {c: "" for c in campos}
    if not os.path.exists(ruta_ficha):
        return valores
    try:
        with open(ruta_ficha, "r", encoding="utf-8") as fp:
            texto = fp.read()
    except Exception:
        return valores
    m = re.match(r"---\n(.*?\n)---\n", texto, re.S)
    if not m:
        return valores
    for c in campos:
        mc = re.search(rf"^{c}:[ \t]*(.*)$", m.group(1), re.M)
        if mc:
            valores[c] = mc.group(1).strip()
    return valores


# Listas que agregan otros flujos (reporte-notebooklm, esquemas.py) o el usuario (tags, p. ej. «revisar» al agregar un
# artículo): se conservan al reescribir la ficha. `referenciado_en` (con `n_referencias`) lo dejó el generador anterior
# de fichas y ningún script lo vuelve a calcular: también se conserva.
CAMPOS_LISTA = ("notebooklm", "esquemas", "tags", "referenciado_en")
# La lista `notebooklm` guarda reportes (.md) y audios de NotebookLM; estas extensiones marcan los audios (etiqueta del cuerpo).
EXT_AUDIO_NLM = (".m4a", ".mp3", ".mp4", ".wav", ".aac")


def leer_listas(ruta_ficha):
    """Devuelve {campo: [líneas «  - "[[…]]"»]} de las listas de CAMPOS_LISTA de una ficha existente."""
    listas = {c: [] for c in CAMPOS_LISTA}
    if not ruta_ficha or not os.path.exists(ruta_ficha):
        return listas
    try:
        with open(ruta_ficha, "r", encoding="utf-8") as fp:
            m = re.match(r"---\n(.*?\n)---\n", fp.read(), re.S)
    except Exception:
        return listas
    if not m:
        return listas
    for c in CAMPOS_LISTA:
        mc = re.search(rf"^{c}:[ \t]*\n((?:[ \t]+- .*\n)+)", m.group(1), re.M)
        if mc:
            listas[c] = [l.rstrip() for l in mc.group(1).splitlines() if l.strip()]
    return listas


def leer_secciones(ruta_ficha):
    """Las secciones que otros scripts agregan al final del cuerpo, en su orden: «## Apuntes que lo referencian (n)»
    (generador anterior de fichas, sin script que la recalcule), «## Abstract» (abstracts_fichas.py) y
    «## Referencias» (referencias_fichas.py). Lista vacía si no hay."""
    if not ruta_ficha or not os.path.exists(ruta_ficha):
        return []
    with open(ruta_ficha, "r", encoding="utf-8") as fp:
        texto = fp.read()
    bloques = []
    for titulo in (r"Apuntes que lo referencian(?: \(\d+\))?", "Abstract", "Referencias"):
        m = re.search(rf"^## {titulo}\n.*?(?=\n## |\Z)", texto, re.M | re.S)
        if m:
            bloques.append(m.group(0).rstrip("\n"))
    return bloques


# Propiedades de una línea que escriben abstracts_fichas.py (conclusion_abstract), referencias_fichas.py (las de
# OpenAlex, misma lista que su PROPS) y relaciones_fichas.py (editorial…fecha_pubmed, su PROPS): se conservan al
# reescribir la ficha. `destacados` (la nota de destacados del PDF) la escribe el plugin destacados-pdf.
# `resumen_claude` (resumen redactado por Claude para los PDF sin abstract) lo escribe el asistente.
CAMPOS_CONSERVADOS = ("conclusion_abstract", "openalex", "citas_globales", "fwci", "percentil_citas", "tema_openalex",
                      "tipo_openalex", "acceso_abierto", "retractado", "refs_openalex", "fecha_openalex", "editorial", "comentarios", "cartas",
                      "errata", "suplementario", "pmcid", "fecha_pubmed", "destacados", "resumen_claude")


def leer_conservados(ruta_ficha):
    """Las líneas de CAMPOS_CONSERVADOS de la cabecera, en ese orden ([] si no hay)."""
    if not ruta_ficha or not os.path.exists(ruta_ficha):
        return []
    with open(ruta_ficha, "r", encoding="utf-8") as fp:
        m = re.match(r"---\n(.*?\n)---\n", fp.read(), re.S)
    if not m:
        return []
    return [mc.group(0) for c in CAMPOS_CONSERVADOS for mc in [re.search(rf"^{c}:.*$", m.group(1), re.M)] if mc]


def ficha_previa(ficha_path, it, out_dir):
    """La ficha de la que se conservan los datos: la actual o, si el PDF se renombró y aún no existe,
    la del nombre anterior (`ruta_actual`)."""
    if os.path.exists(ficha_path):
        return ficha_path
    for clave in ("ruta_anterior", "ruta_actual"):   # mover_pdf.py guarda la ruta anterior en ruta_anterior
        antigua = os.path.join(out_dir, os.path.splitext(os.path.basename(it.get(clave, "")))[0] + " Ficha.md")
        if it.get(clave) and os.path.exists(antigua):
            return antigua
    return ficha_path


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        sys.exit(0)

    json_path = sys.argv[1]
    out_dir = "Adjuntos/Fichas de PDF"
    if "--carpeta-salida" in sys.argv:
        idx = sys.argv.index("--carpeta-salida")
        if idx + 1 < len(sys.argv):
            out_dir = sys.argv[idx + 1]

    os.makedirs(out_dir, exist_ok=True)

    with open(json_path, "r", encoding="utf-8") as f:
        items = json.load(f)

    # Contar ocurrencias para calificar nombres duplicados
    raw_stems = []
    for it in items:
        st = it.get("estado")
        if st == "LISTO":
            base_pdf = it.get("nombre", os.path.basename(it["ruta_actual"]))
        else:
            base_pdf = os.path.basename(it["ruta_actual"])
        stem = os.path.splitext(base_pdf)[0]
        raw_stems.append((stem, base_pdf, it))

    counts = Counter(stem for stem, _, _ in raw_stems)

    creadas = 0
    actualizadas = 0
    asignadas = {}

    for stem, base_pdf, it in raw_stems:
        folder = os.path.dirname(it["ruta_actual"])
        
        # Subcarpeta concisa para calificar colisiones
        parts = [p for p in folder.split(os.sep) if p]
        if len(parts) >= 3:
            sub_clean = f"{parts[1]} {parts[-1]}"
        elif len(parts) >= 2:
            sub_clean = " ".join(parts[-2:])
        else:
            sub_clean = parts[0] if parts else "general"

        cur_pdf_path = os.path.join(folder, base_pdf)
        cur_pdf_path_nfc = unicodedata.normalize("NFC", cur_pdf_path)

        # Determinar si hay colisión real
        default_fn = f"{stem} Ficha.md"
        default_path = os.path.join(out_dir, default_fn)

        es_colision = False
        if counts[stem] > 1:
            es_colision = True
        elif os.path.exists(default_path):
            # Verificar si la ficha existente pertenece al mismo PDF
            try:
                with open(default_path, "r", encoding="utf-8") as fp:
                    prim_lineas = [fp.readline() for _ in range(15)]
                misma_ruta = any(cur_pdf_path_nfc in l for l in prim_lineas)
                if not misma_ruta:
                    es_colision = True
            except Exception:
                es_colision = True

        if es_colision:
            ficha_fn = f"{stem} ({sub_clean}) Ficha.md"
        else:
            ficha_fn = default_fn

        # Si aún colisiona con otra ficha ya asignada a un archivo distinto
        base_ficha_fn = ficha_fn
        k = 2
        while ficha_fn in asignadas and asignadas[ficha_fn] != cur_pdf_path_nfc:
            stem_part = os.path.splitext(base_ficha_fn)[0]
            ficha_fn = f"{stem_part} {k}.md"
            k += 1
        asignadas[ficha_fn] = cur_pdf_path_nfc

        ficha_path = os.path.join(out_dir, ficha_fn)

        st = it.get("estado")
        st_name = "renombrado" if st == "LISTO" else it.get("estado_nombre", "original")

        cur_pdf_path = os.path.join(folder, base_pdf)
        cur_pdf_path_nfc = unicodedata.normalize("NFC", cur_pdf_path)

        md5_h, size_b, size_kb = calcular_md5_y_tamano(cur_pdf_path_nfc)

        doi = it.get("doi", "").strip()
        pmid = it.get("pmid", "").strip()
        grupo_art = doi if doi else (f"pmid:{pmid}" if pmid else stem)

        cat = it.get("categoria", "articulo")
        anio = it.get("anio", "")
        rev = it.get("revista_abrev", "")
        sigla = it.get("sigla", "")
        autor = it.get("autor", "")
        titulo = it.get("titulo_completo", it.get("titulo", stem)).strip()
        titulo_clean = titulo.replace('"', '\\"')

        motivo_omision = it.get("motivo_omision", "").strip()
        ensayo = it.get("ensayo_clinico", "").strip()
        sociedad = it.get("sociedad", "").strip()

        md = []
        md.append("---")
        md.append("tipo: ficha-pdf")
        md.append(f"categoria: {cat}")
        md.append(f'archivo: "{base_pdf}"')
        md.append(f'pdf: "[[{cur_pdf_path_nfc}]]"')
        md.append(f'carpeta: "{folder}"')
        if anio:
            md.append(f"año: {anio}")
        if rev:
            md.append(f'revista: "{rev}"')
        if sigla:
            md.append(f'sigla: "{sigla}"')
        if autor:
            md.append(f'primer_autor: "{autor}"')
        if sociedad:
            md.append(f'sociedad: "{sociedad}"')
        if ensayo:
            md.append(f'ensayo_clinico: "{ensayo}"')
            md.append("tipo_estudio: rct")
        md.append(f'titulo: "{titulo_clean}"')
        if doi:
            md.append(f'doi: "{doi}"')
        if pmid:
            md.append(f'pmid: "{pmid}"')
        md.append(f'grupo_articulo: "{grupo_art}"')
        md.append(f'huella_md5: "{md5_h}"')
        md.append(f"tamaño_bytes: {size_b}")
        md.append(f"tamaño_kb: {size_kb}")
        md.append(f"estado_nombre: {st_name}")
        if motivo_omision:
            md.append(f'motivo_omision: "{motivo_omision}"')
        previa = ficha_previa(ficha_path, it, out_dir)
        apunte = leer_seguimiento(previa, ("apunte",))["apunte"]   # lo enlaza el apunte de artículo: se conserva
        md.append(f"apunte: {apunte}" if apunte else "apunte:")
        listas = leer_listas(previa)
        if listas["referenciado_en"]:
            md.append("referenciado_en:")
            md.extend(listas["referenciado_en"])
        else:
            md.append("referenciado_en: []")
        n_refs = leer_seguimiento(previa, ("n_referencias",))["n_referencias"]
        md.append(f"n_referencias: {n_refs if n_refs.isdigit() else len(listas['referenciado_en'])}")
        seguimiento = leer_seguimiento(previa)
        for campo in CAMPOS_SEGUIMIENTO:
            md.append(f"{campo}: {seguimiento[campo]}".rstrip() if seguimiento[campo] else f"{campo}:")
        for campo in (c for c in CAMPOS_LISTA if c != "referenciado_en"):
            if listas[campo]:
                md.append(f"{campo}:")
                md.extend(listas[campo])
        md.extend(leer_conservados(previa))   # abstracts_fichas.py y referencias_fichas.py: se conservan al regenerar
        md.append("---")
        md.append("")
        md.append(f"# Ficha: {stem}")
        md.append("")
        md.append(f"- **Archivo:** [[{cur_pdf_path_nfc}|{base_pdf}]]")
        if apunte:
            md.append(f"- **Apunte propio:** {apunte.strip(chr(34))}")
        md.append(f"- **Ubicación:** `{folder}`")
        if ensayo:
            md.append(f"- **Ensayo clínico (RCT):** `{ensayo}`")
        if sociedad:
            md.append(f"- **Sociedad científica:** `{sociedad}`")
        if doi:
            md.append(f"- **DOI:** [{doi}](https://doi.org/{doi})")
        if pmid:
            md.append(f"- **PMID:** [{pmid}](https://pubmed.ncbi.nlm.nih.gov/{pmid}/)")
        md.append(f"- **Estado de normalización:** `{st_name}`")
        if motivo_omision:
            md.append(f"- **Motivo de omisión / conservación:** {motivo_omision}")
        for linea in listas["notebooklm"]:
            enlace = linea.strip()[2:].strip().strip('"')
            # Un enlace a un archivo de audio (audio NLM) lleva su propia etiqueta; el resto son reportes (.md).
            destino = re.sub(r"^\[\[|\]\]$", "", enlace).split("|")[0].split("#")[0].lower()
            etiqueta = "Apunte de audio NotebookLM" if destino.endswith(EXT_AUDIO_NLM) else "Reporte NotebookLM"
            # El reporte de toda la carpeta ({carpeta} Reporte NLM) no lleva el nombre del PDF: la línea lo dice.
            carpeta_rep = destino.endswith(" reporte nlm") and not unicodedata.normalize("NFC", os.path.basename(destino)).startswith(
                unicodedata.normalize("NFC", stem.lower()))
            md.append(f"- **{etiqueta}:** {enlace}" + (" (briefing doc de toda la carpeta)" if carpeta_rep else ""))
        md.append("")
        for bloque in leer_secciones(previa):   # apuntes que lo referencian, abstract y referencias: se conservan
            md.append(bloque)
            md.append("")

        content = "\n".join(md) + "\n"
        if os.path.exists(ficha_path):
            actualizadas += 1
        else:
            creadas += 1

        with open(ficha_path, "w", encoding="utf-8") as fp:
            fp.write(content)

    print(f"Resultado fichas_pdf.py:")
    print(f"  Fichas nuevas creadas: {creadas}")
    print(f"  Fichas actualizadas:   {actualizadas}")
    print(f"  Total procesadas:      {len(raw_stems)}")

if __name__ == "__main__":
    main()
