#!/usr/bin/env python3
"""Registro de estado de las clases (fichas de clase y log). Procedimiento carpeta de clase, versión 11.

Una ficha por carpeta de clase en `Adjuntos/Fichas de clase/` (tipo: estado-clase) con lo que se ve en el disco:
compresión del video, mp3, transcripción, láminas (nota de láminas y PDF) y material complementario. `Clases.base`
las muestra agrupadas por `grupo_curso` (Curso › módulo) y `Salud del vault.base`, las que tienen pendientes. Las
fichas las genera este script: no se editan a mano (se reescriben).

Uso (desde la raíz del vault; solo biblioteca estándar, ffprobe, pdfinfo y carpeta_clase.py):
  python3 -I "00 Sistema/Scripts/estado_clases.py" tabla [RUTA] [--sin-revisar]
  python3 -I "00 Sistema/Scripts/estado_clases.py" actualizar [RUTA] [--sin-revisar] [--retirar-huerfanas] [--ejecutar]
  python3 -I "00 Sistema/Scripts/estado_clases.py" registrar "CLASE" "tarea" "resultado"
  python3 -I "00 Sistema/Scripts/estado_clases.py" marcar CARPETA --sin-grabacion|--sin-laminas [--quitar]

  tabla       Muestra el estado de cada clase bajo RUTA (por defecto, todo el vault). No escribe nada.
  actualizar  Compara con las fichas existentes: sin --ejecutar dice qué cambiaría; con él escribe las fichas y
              añade al log `00 Sistema/Registros/Log de clases.md` una línea por cada propiedad que cambió.
  registrar   Añade una línea manual al log (por ejemplo, «transcripción iniciada»).
  marcar      `marcar CARPETA --sin-grabacion|--sin-laminas [--quitar]` (2026-12-15): marca una clase sin grabación (solo
              documentos o láminas: compresion, mp3 y transcripcion quedan «sin grabación», sin pendiente) o sin láminas
              (el video no las muestra: laminas «no aplica»), y escribe su ficha. La marca vive en esos valores:
              `actualizar` la conserva y pasa a `revisar` las banderas que correspondan.
  --retirar-huerfanas  Con --ejecutar, manda a la papelera (CLI de Obsidian, que actualiza enlaces) las fichas cuya
              carpeta ya no es clase (dentro de RUTA) o ya no existe (en cualquier parte, p. ej. tras renombrar un
              curso); lee `carpeta:` con o sin comillas. Sin --ejecutar solo las lista, como siempre.
  --sin-revisar  No corre `carpeta_clase.py revisar` por carpeta (estado_carpeta queda «sin revisar»).

Qué mira y qué no: lee nombres, códec (ffprobe), sello del PDF (pdfinfo) o de la nota de láminas (propiedad `calidad`) y la nota de transcripción cuyo `audio`
apunta al mp3. No mide la calidad de las láminas ni de la transcripción; «video sellada» solo dice que alguien
estampó el sello. Un video de OneDrive sin descargar no se sondea (ffprobe lo bajaría): queda «sin descargar».
"""
import datetime
import importlib.util
import os
import re
import subprocess
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ALCANCE = ""   # sin RUTA: todo el vault
FICHAS_CLASE = "Adjuntos/Fichas de clase"
TRANSCRIPCIONES = "Adjuntos/Transcripciones de clases"
LOG = "00 Sistema/Registros/Log de clases.md"
SF_DATALESS = 0x40000000          # st_flags de macOS: archivo de OneDrive que no está en el disco
SALTAR = {"Material complementario", "Láminas", "Adjuntos", "codigo"}
CONTENEDORES = {"Cursos"}  # carpetas que agrupan cursos, no son un curso
MATERIAL = "Material complementario"
PROPS_PENDIENTES = (("compresion", {"pendiente", "sin descargar"}), ("mp3", {"falta"}),
                    ("transcripcion", {"falta"}), ("laminas", {"video sin sello", "faltan"}))
CAMPOS_LOG = ("compresion", "mp3", "transcripcion", "laminas")


def _cc():
    """Carga carpeta_clase.py por ruta (con `python3 -I` el directorio del script no está en sys.path)."""
    spec = importlib.util.spec_from_file_location("carpeta_clase", os.path.join(RAIZ, "00 Sistema/Scripts/carpeta_clase.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CC = _cc()
nfc, abs_ = CC.nfc, CC.abs_


def sin_descargar(ruta):
    try:
        return bool(os.stat(ruta).st_flags & SF_DATALESS)
    except (OSError, AttributeError):
        return False


def carpetas_de_clase(alcance, marcas=None):
    """Carpetas que tienen un mp4 o un mp3 directamente dentro (una clase), sin recorrer material ni punto-carpetas,
    más las marcadas como clase sin grabación (`marcar --sin-grabacion`) que siguen existiendo dentro del alcance."""
    out = []
    for raiz, ds, fs in os.walk(abs_(alcance)):
        ds[:] = sorted(d for d in ds if not d.startswith(".") and nfc(d) not in SALTAR and not re.match(r"^\d+_\d+_.+_ac$", nfc(d)))
        if any(f.lower().endswith((".mp4", ".mp3")) and not f.startswith(".") for f in fs):
            out.append(nfc(os.path.relpath(raiz, RAIZ)))
    for c, m in (marcas or {}).items():
        if "sin_grabacion" in m and (c == alcance or c.startswith(alcance + "/")) and os.path.isdir(abs_(c)) and c not in out:
            out.append(c)
    return sorted(out)


# Marcas que no se ven en el disco y se guardan en los valores de la propia ficha (2026-12-15):
#   clase sin grabación (solo documentos o láminas): compresion, mp3 y transcripcion = «sin grabación»;
#   clase sin láminas (el video no las muestra, `--sin-laminas`): laminas = «no aplica».
# Las pone `marcar` y `actualizar` las conserva al reescribir la ficha.
SIN_GRABACION = "sin grabación"
NO_APLICA = "no aplica"


def marcas_de_fichas():
    """{carpeta (NFC): {"sin_grabacion", "sin_laminas"}} según los valores de las fichas existentes."""
    out = {}
    if not os.path.isdir(abs_(FICHAS_CLASE)):
        return out
    for n in os.listdir(abs_(FICHAS_CLASE)):
        if not n.endswith(".md"):
            continue
        ruta = abs_(f"{FICHAS_CLASE}/{n}")
        c = carpeta_de_ficha(ruta)
        if not c:
            continue
        _, vals = leer_ficha(ruta)
        m = set()
        if vals.get("compresion") == SIN_GRABACION:
            m.add("sin_grabacion")
        if vals.get("laminas") == NO_APLICA:
            m.add("sin_laminas")
        if m:
            out[c] = m
    return out


def indice_transcripciones():
    """ruta del audio (NFC) -> nota de transcripción; y nombre del audio -> nota, como respaldo."""
    por_ruta, por_nombre = {}, {}
    d = abs_(TRANSCRIPCIONES)
    if not os.path.isdir(d):
        return por_ruta, por_nombre
    for n in os.listdir(d):
        if not n.endswith(".md"):
            continue
        with open(os.path.join(d, n), encoding="utf-8") as f:
            cab = f.read(3000)
        m = re.search(r'^audio:\s*"?\[\[([^\]|]+)', cab, re.M)
        if m:
            ruta = nfc(m.group(1).strip())
            por_ruta[ruta] = nfc(n[:-3])
            por_nombre.setdefault(os.path.basename(ruta), nfc(n[:-3]))
    return por_ruta, por_nombre


def sello_pdf(ruta):
    s = subprocess.run(["pdfinfo", ruta], capture_output=True, text=True).stdout
    m = re.search(r"calidad revisada a ojo (\d{4}-\d\d-\d\d)", s)
    return m.group(1) if m else ""


def sello_nota(ruta):
    """Fecha del sello «calidad revisada a ojo» en la propiedad `calidad` de una nota de láminas."""
    with open(ruta, encoding="utf-8") as fp:
        cab = fp.read(4000)
    m = re.search(r"^calidad:.*?calidad revisada a ojo (\d{4}-\d\d-\d\d)", cab, re.M)
    return m.group(1) if m else ""


def veredicto_revisar(carpeta, marcas=()):
    extra = (["--sin-grabacion"] if "sin_grabacion" in marcas else []) + (["--sin-laminas"] if "sin_laminas" in marcas else [])
    r = subprocess.run([sys.executable, "-I", os.path.join(RAIZ, "00 Sistema/Scripts/carpeta_clase.py"), "revisar", carpeta, "--sin-control",
                        "--sin-marcas"] + extra, capture_output=True, text=True, cwd=RAIZ)
    m = re.search(r"^\s*Estado:\s*(.+?)\s*$", r.stdout, re.M)
    return m.group(1) if m else "sin dato"


def corto(veredicto):
    """«NO CUMPLE (3 renombres, …)» -> «NO CUMPLE»: la propiedad agrupa por veredicto; el detalle va en el cuerpo."""
    m = re.match(r"^(NO CUMPLE|CUMPLE|BLOQUEADO)\b", veredicto)
    return m.group(1) if m else veredicto


def grupo_curso(carpeta):
    """«Curso › módulo» cuando la carpeta madre es un módulo numerado («01_Generalidades», «6. Cardio») dentro de un
    curso; si no, solo el curso (la carpeta madre). Ej.: «Curso B › 08_Ventilacion_Mecanica», «Curso A»."""
    partes = carpeta.split("/")
    madre = partes[-2] if len(partes) >= 2 else ""
    abuela = partes[-3] if len(partes) >= 3 else ""
    if re.match(r"^\d+[a-z]?[_.]", madre) and abuela and abuela not in CONTENEDORES:
        return f"{abuela} › {madre}"
    return madre


def material_de(carpeta):
    """Archivos de «Material complementario/» (también en subcarpetas), ordenados; sin ocultos."""
    d = abs_(f"{carpeta}/{MATERIAL}")
    out = []
    if os.path.isdir(d):
        for raiz, ds, fs in os.walk(d):
            ds[:] = sorted(x for x in ds if not x.startswith("."))
            out += [nfc(os.path.relpath(os.path.join(raiz, f), RAIZ)) for f in sorted(fs) if not f.startswith(".")]
    return out


def estado_de(carpeta, trans, revisar, marcas=()):
    I = CC.inventario(carpeta)
    nombre = I["nombre"]
    E = {"clase": nombre, "carpeta": carpeta, "curso": nfc(os.path.basename(os.path.dirname(carpeta))),
         "grupo_curso": grupo_curso(carpeta)}
    m = re.match(r"^(\d+)", nombre)
    E["orden_curso"] = int(m.group(1)) if m else ""
    E["apunte"] = f"{carpeta}/{I['apunte']}" if I["apunte"] else ""
    mp4 = f"{carpeta}/{I['mp4'][0]}" if I["mp4"] else ""
    mp3 = f"{carpeta}/{I['mp3'][0]}" if I["mp3"] else ""
    E["enlace_video"], E["enlace_mp3"] = mp4, mp3
    # compresión del video
    if not mp4:
        E["compresion"] = "sin video"
    elif sin_descargar(abs_(mp4)):
        E["compresion"] = "sin descargar"
    else:
        E["compresion"] = CC.compresion(CC.sondear(abs_(mp4)))
    E["mp3"] = "sí" if mp3 else "falta"
    sin_grab = "sin_grabacion" in marcas and not mp4 and not mp3
    # transcripción: la nota cuyo `audio` apunta al mp3 (o, de respaldo, a un mp3 del mismo nombre)
    por_ruta, por_nombre = trans
    nota = por_ruta.get(mp3) or (por_nombre.get(os.path.basename(mp3)) if mp3 else "") or ""
    E["enlace_transcripcion"] = f"{TRANSCRIPCIONES}/{nota}.md" if nota else ""
    E["transcripcion"] = "sí" if nota else "falta"
    if sin_grab:
        E["compresion"] = E["mp3"] = E["transcripcion"] = SIN_GRABACION
    # láminas
    pv = I["pdf_video"][0] if I["pdf_video"] else ""
    pc = I["pdf_lam"][0] if I["pdf_lam"] else ""
    E["enlace_laminas_video"] = f"{carpeta}/{pv}" if pv else ""
    E["enlace_laminas_curso"] = f"{carpeta}/{pc}" if pc else ""
    nl = I["nota_lam"][0] if I["nota_lam"] else ""
    # la nota de láminas (WebP + OCR) reemplaza al PDF del video; si todavía hay de los dos, manda la nota
    E["sello"] = sello_nota(abs_(f"{carpeta}/{nl}")) if nl else (sello_pdf(abs_(f"{carpeta}/{pv}")) if pv else "")
    if pc and not pv and not nl:
        E["laminas"] = "curso"
    elif pv or nl:
        E["laminas"] = "video sellada" if E["sello"] else "video sin sello"
    elif pc:
        E["laminas"] = "curso"
    else:
        E["laminas"] = "faltan"
    if pv and pc:
        E["laminas"] = "video sellada" if E["sello"] else "video sin sello"
    if E["laminas"] == "faltan" and ("sin_laminas" in marcas or sin_grab):   # sin grabación no hay de dónde sacarlas
        E["laminas"] = NO_APLICA
    # nota de láminas y PDF de láminas: el del curso o el regenerado a pedido desde la nota
    E["enlace_laminas_nota"] = f"{carpeta}/{nl}" if nl else ""
    pdf_reg = f"{carpeta}/{I['pdf_regen'][0]}" if I["pdf_regen"] else ""
    E["enlace_laminas_pdf"] = E["enlace_laminas_curso"] or pdf_reg
    E["material"] = material_de(carpeta)
    E["bloqueos"] = len(I["bloqueos"])
    E["nota_vacia"] = [b for b in I["bloqueos"] if "está vacía (0 bytes)" in b]
    if not revisar:
        E["estado_carpeta"] = "sin revisar"
    elif E["compresion"] == "sin descargar":
        E["estado_carpeta"] = "sin descargar"
    else:
        E["detalle_carpeta"] = veredicto_revisar(carpeta, marcas)
        E["estado_carpeta"] = corto(E["detalle_carpeta"])
    E.setdefault("detalle_carpeta", E["estado_carpeta"])
    E["pendientes"] = [p for p, malos in PROPS_PENDIENTES if E[p] in malos]
    return E


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def enlace(ruta):
    return q(f"[[{ruta}]]") if ruta else '""'


def nombre_ficha(E):
    base = f"{E['curso']} - {E['clase']}"
    return re.sub(r'[\\/:*?"<>|#^\[\]]', "-", base)[:150]


def texto_ficha(E, hoy):
    pend = "[" + ", ".join(E["pendientes"]) + "]"
    L = ["---", "tipo: estado-clase",
         f"clase: {q(E['clase'])}", f"curso: {q(E['curso'])}", f"grupo_curso: {q(E['grupo_curso'])}",
         f"orden_curso: {E['orden_curso']}",
         f"carpeta: {q(E['carpeta'])}", f"apunte: {enlace(E['apunte'])}",
         f"compresion: {q(E['compresion'])}", f"mp3: {q(E['mp3'])}",
         f"transcripcion: {q(E['transcripcion'])}", f"laminas: {q(E['laminas'])}",
         f"laminas_sello: {q(E['sello'])}", f"estado_carpeta: {q(E['estado_carpeta'])}",
         f"pendientes: {pend}", f"n_pendientes: {len(E['pendientes'])}",
         f"video: {enlace(E['enlace_video'])}", f"audio: {enlace(E['enlace_mp3'])}",
         f"transcripcion_nota: {enlace(E['enlace_transcripcion'])}",
         f"laminas_video: {enlace(E['enlace_laminas_video'])}", f"laminas_curso: {enlace(E['enlace_laminas_curso'])}",
         f"laminas_nota: {enlace(E['enlace_laminas_nota'])}", f"laminas_pdf: {enlace(E['enlace_laminas_pdf'])}",
         "material: [" + ", ".join(enlace(m) for m in E["material"]) + "]", f"n_material: {len(E['material'])}",
         f"actualizado: {hoy}", "---", "",
         f"# Estado: {E['clase']}", "",
         "Ficha generada por `estado_clases.py`; no se edita a mano (se reescribe).", "",
         f"- **Carpeta:** `{E['carpeta']}`",
         f"- **Compresión:** {E['compresion']} · **mp3:** {E['mp3']} · **Transcripción:** {E['transcripcion']} · **Láminas:** {E['laminas']}"
         + (f" ({E['sello']})" if E["sello"] else ""),
         f"- **Estado de la carpeta (`revisar`):** {E['detalle_carpeta']}",
         f"- **Material complementario:** {len(E['material'])} archivo(s)",
         f"- **Pendiente:** {', '.join(E['pendientes']) if E['pendientes'] else 'nada'}", ""]
    return "\n".join(L)


def leer_ficha(ruta):
    """Devuelve el texto y los valores de las propiedades de seguimiento de una ficha existente."""
    if not os.path.isfile(ruta):
        return None, {}
    with open(ruta, encoding="utf-8") as f:
        t = f.read()
    vals = {}
    for c in CAMPOS_LOG:
        m = re.search(rf'^{c}:\s*"?([^"\n]*)"?\s*$', t, re.M)
        vals[c] = m.group(1) if m else ""
    return t, vals


def carpeta_de_ficha(ruta):
    """La propiedad `carpeta` de una ficha (con o sin comillas; las fichas antiguas no las llevan), en NFC."""
    try:
        with open(ruta, encoding="utf-8") as f:
            cab = f.read(3000)
    except OSError:
        return ""
    m = re.search(r'^carpeta:[ \t]*(.*?)[ \t]*$', cab, re.M)
    if not m:
        return ""
    v = m.group(1)
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return nfc(v.rstrip("/"))


def sin_fecha(t):
    return re.sub(r"^actualizado: .*$", "", t, flags=re.M)


def anexar_log(filas):
    ruta = abs_(LOG)
    if not os.path.isfile(ruta):
        cab = ("---\ntipo: registro\n---\n\n# Log de clases\n\n"
               "Lo escribe `estado_clases.py` (una línea por cambio de estado) y `registrar` (líneas manuales). "
               "Cada clase y su material se ven en [[00 Sistema/Bases/Clases.base|Clases.base]]; lo pendiente de "
               "procesar, en [[00 Sistema/Bases/Salud del vault.base|Salud del vault.base]] (vista «Clases con pendientes»).\n\n"
               "| Fecha | Clase | Tarea | Resultado |\n|---|---|---|---|\n")
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(cab)
    with open(ruta, "a", encoding="utf-8") as f:
        for fila in filas:
            f.write("| " + " | ".join(str(x).replace("|", "/") for x in fila) + " |\n")


def tabla_texto(estados):
    cols = ("clase", "compresion", "mp3", "transcripcion", "laminas", "estado_carpeta")
    filas = [[E["curso"][:22]] + [str(E[c])[:44] for c in cols] for E in estados]
    cab = ["curso"] + list(cols)
    anch = [max(len(str(r[i])) for r in [cab] + filas) for i in range(len(cab))]
    fmt = lambda r: "  ".join(str(x).ljust(anch[i]) for i, x in enumerate(r))
    return "\n".join([fmt(cab), fmt(["-" * a for a in anch])] + [fmt(r) for r in filas])


def reunir(alcance, revisar, extra=None):
    """extra: {carpeta: marcas} que se suman a las de las fichas (lo usa `marcar`)."""
    trans = indice_transcripciones()
    marcas = marcas_de_fichas()
    for c, m in (extra or {}).items():
        marcas[c] = m
    return [estado_de(c, trans, revisar, marcas.get(c, set())) for c in carpetas_de_clase(alcance, marcas)]


def resumen(estados):
    n = len(estados)
    print(f"\n{n} clases. Pendientes por propiedad:")
    for p, malos in PROPS_PENDIENTES:
        print(f"  {p}: {sum(1 for E in estados if E[p] in malos)}")
    print(f"  sin ninguna pendiente: {sum(1 for E in estados if not E['pendientes'])}")
    for E in estados:
        for b in E.get("nota_vacia", []):
            print(f"AVISO {E['carpeta']}: {b}")


def cmd_tabla(alcance, revisar):
    estados = reunir(alcance, revisar)
    print(tabla_texto(estados))
    resumen(estados)


def retirar_fichas(nombres):
    """Manda fichas a la papelera con el CLI de Obsidian (actualiza enlaces y usa su papelera)."""
    vault = cv.nombre_vault(timeout=60)
    if not vault:
        print("  AVISO: no se pudo obtener el vault del CLI de Obsidian; no se retiró nada")
        return
    for n in nombres:
        r = subprocess.run(["obsidian", f"vault={vault}", "delete", f"path={FICHAS_CLASE}/{nfc(n)}"],   # Obsidian indexa en NFC
                           capture_output=True, text=True, timeout=120)
        print("  ", (r.stdout or r.stderr).strip().splitlines()[0] if (r.stdout or r.stderr).strip() else f"rc={r.returncode}")


def cmd_actualizar(alcance, revisar, ejecutar, retirar=False, extra=None):
    estados = reunir(alcance, revisar, extra)
    hoy = datetime.date.today().isoformat()
    os.makedirs(abs_(FICHAS_CLASE), exist_ok=True)
    nuevas, cambiadas, iguales, filas = 0, 0, 0, []
    usados = set()
    for E in estados:
        nom = nombre_ficha(E)
        if nom in usados:
            sys.exit(f"dos clases dan el mismo nombre de ficha «{nom}»: renombrar una carpeta")
        usados.add(nom)
        ruta = abs_(f"{FICHAS_CLASE}/{nom}.md")
        viejo, vals = leer_ficha(ruta)
        nuevo = texto_ficha(E, hoy)
        if viejo is None:
            nuevas += 1
            if ejecutar:
                filas.append((hoy, E["clase"], "ficha", "creada: " + "; ".join(f"{c} {E[c]}" for c in CAMPOS_LOG)))
        elif sin_fecha(viejo).strip() == sin_fecha(nuevo).strip():
            iguales += 1
            continue
        else:
            cambiadas += 1
            for c in CAMPOS_LOG:
                if vals.get(c, "") != E[c]:
                    filas.append((hoy, E["clase"], c, f"{vals.get(c, '') or '—'} → {E[c]}"))
        if ejecutar:
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(nuevo)
    huerfanas, motivo = [], {}
    for n in sorted(os.listdir(abs_(FICHAS_CLASE))):
        if not n.endswith(".md") or n[:-3] in usados:
            continue
        c = carpeta_de_ficha(abs_(f"{FICHAS_CLASE}/{n}"))
        # dentro del alcance y ya no es clase, o en cualquier parte con la carpeta borrada o renombrada
        if c and (c == alcance or c.startswith(alcance + "/") or not os.path.isdir(abs_(c))):
            huerfanas.append(n)
            motivo[n] = "la carpeta ya no existe" if not os.path.isdir(abs_(c)) else "la carpeta ya no es clase"
    print(f"{'Escritas' if ejecutar else 'Se escribirían'}: {nuevas} nuevas, {cambiadas} cambiadas, {iguales} sin cambios.")
    if huerfanas:
        print(f"Fichas cuya carpeta ya no es clase ({'se retiran' if retirar and ejecutar else 'no se borran'}): {len(huerfanas)}")
        for h in huerfanas[:10]:
            print(f"  - {h} ({motivo[h]})")
        if len(huerfanas) > 10:
            print(f"  … y {len(huerfanas) - 10} más")
        if retirar and ejecutar:
            retirar_fichas(huerfanas)
    if ejecutar and filas:
        anexar_log(filas)
        print(f"Log: {len(filas)} línea(s) en {LOG}")
    if not ejecutar:
        print("Sin --ejecutar no se escribió nada.")
    resumen(estados)


def cmd_marcar(carpeta, banderas, revisar):
    """Pone (o con --quitar, saca) las marcas de una clase y reescribe su ficha: --sin-grabacion (solo documentos o
    láminas, sin mp4 ni mp3) y --sin-laminas (el video no las muestra)."""
    pedidas = {b[2:].replace("-", "_") for b in banderas} & {"sin_grabacion", "sin_laminas"}
    if not pedidas:
        sys.exit("marcar: indicar --sin-grabacion y/o --sin-laminas (y --quitar para sacarlas)")
    I = CC.inventario(carpeta)
    if "sin_grabacion" in pedidas and "--quitar" not in banderas and (I["mp4"] or I["mp3"]):
        sys.exit(f"marcar: {carpeta} tiene video o audio; no es una clase sin grabación")
    actuales = marcas_de_fichas().get(carpeta, set())
    nuevas = actuales - pedidas if "--quitar" in banderas else actuales | pedidas
    print(f"{carpeta}: marcas {sorted(actuales) or 'ninguna'} → {sorted(nuevas) or 'ninguna'}")
    cmd_actualizar(carpeta, revisar, True, extra={carpeta: nuevas})


def cmd_registrar(clase, tarea, resultado):
    anexar_log([(datetime.date.today().isoformat(), clase, tarea, resultado)])
    print(f"registrado en {LOG}")


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help") or a[0] not in ("tabla", "actualizar", "registrar", "marcar"):
        print(__doc__.strip())
        sys.exit(0 if a and a[0] in ("-h", "--help") else 2)
    os.chdir(RAIZ)
    cmd, resto = a[0], a[1:]
    banderas = {x for x in resto if x.startswith("--")}
    pos = [x for x in resto if not x.startswith("--")]
    revisar = "--sin-revisar" not in banderas
    if cmd == "registrar":
        if len(pos) != 3:
            sys.exit('uso: registrar "CLASE" "tarea" "resultado"')
        cmd_registrar(*pos)
        return
    alcance = nfc(pos[0].rstrip("/")) if pos else ALCANCE
    if not os.path.isdir(abs_(alcance)):
        sys.exit(f"no existe {alcance}")
    if cmd == "tabla":
        cmd_tabla(alcance, revisar)
    elif cmd == "marcar":
        cmd_marcar(alcance, banderas, revisar)
    else:
        cmd_actualizar(alcance, revisar, "--ejecutar" in banderas, "--retirar-huerfanas" in banderas)


if __name__ == "__main__":
    main()
