"""Muestra de una vez las reglas de un flujo: procedimiento, plantilla, vocabulario y las secciones de Scripts.md que usa.

Uso: python3 -I "00 Sistema/Scripts/reglas.py" [MODO] [--parte N]
     MODO: articulo (por defecto; «apunte» también vale), clase, manual, flashcards, reporte, ampliar (ampliar o
           corregir una nota ya hecha), transcripcion, normalizar (nombre, citas y figuras de los PDF, uno o por lotes),
           agregar (un artículo nuevo desde un enlace o identificador), fichas (mantenimiento de las fichas de PDF),
           carpeta (estructura y compresión de la carpeta de una clase), procesar (mp3, video y transcripción de
           una clase ya ordenada; trae también las reglas de transcripción), laminas (láminas desde el video; modo
           propio: se suma a carpeta o procesar solo cuando hay que generarlas o revisarlas).
           secciones y revision: en lugar de «articulo» cuando el apunte usa la Plantilla artículo por secciones o la
           Plantilla revisión clínica (procedimiento de artículo, punto 1). Cada modo trae todo lo que necesita: el
           skill elige uno solo según el documento.

Qué muestra de cada nota (MODOS): si tiene «solo», únicamente esas secciones; si no, toda la nota salvo las secciones
de «omitir», que son para el usuario o para otras tareas (cómo pedir el apunte, historial de versiones, uso en Bases).
De Scripts.md y del vocabulario se muestran solo las secciones que usa el modo. Lo que no se mostró se lista al final;
si hace falta, se lee en la nota.
Si un encabezado de «solo» u «omitir» no existe (se renombró), se muestra la nota completa y se avisa al final: ante la
duda, se muestra todo. Las reglas no se cambian aquí: se cambian en sus notas.

Partes: sobre unos 30 000 caracteres, Claude Code guarda la salida de un comando en un archivo, muestra 2 KB y el
modelo tiene que volver a leerla por tramos. Por eso la salida se corta en partes de hasta LIMITE bytes, de preferencia
antes de un encabezado, y cada parte termina con el comando de la siguiente. Hay que leerlas todas antes de empezar.
"""
import os, re, sys

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LIMITE = 26000

PROC = "00 Sistema/Procedimientos/"
PLANT = "00 Sistema/Plantillas/"
VOCAB = "00 Sistema/Vocabularios/Vocabulario de propiedades.md"
SCRIPTS = "00 Sistema/Scripts/Scripts.md"

# Secciones de Scripts.md (comienzo exacto del encabezado).
S = {
    "pdf_info": "## `pdf_info.py`",
    "pdfplus": "## Citas en el lector de PDF (PDF++)",
    "recortar": "## `recortar.py`",
    "verificar": "## `verificar.sh`",
    "conceptos": "## `enlazar_conceptos.py`",
    "referencias": "## `referencias.py`",
    "referencias_notas": "## Referencias y notas con `referencias.py`",
    "nombre_pdf": "## `nombre_pdf.py`",
    "indice_pdf": "## `indice_pdf.py`",
    "agregar_articulo": "## `agregar_articulo.py`",
    "buscar_articulos": "## `buscar_articulos.py`",
    "abstracts_fichas": "## `abstracts_fichas.py`",
    "texto_completo": "## `texto_completo.py`",
    "laminas": "## `laminas.py`",
    "laminas_video": "## `laminas_video.py`",
    "laminas_control": "## `laminas_control.py`",
    "lote_laminas": "## `lote_laminas.py`",
    "carpeta_clase": "## `carpeta_clase.py`",
    "laminas_clase": "## `laminas_clase.py`",
    # Subsecciones de carpeta_clase.py, para los modos que no ordenan carpetas.
    "cc_revisar": "### Comandos y `revisar`",
    "cc_ordenar": "### `ordenar`, `agrupar` y `codigo`",
    "cc_audio_video": "### `audio` y `video`",
    "cc_duplicado": "### `duplicado`, `papelera` y `fichas`",
    "ocr": "## OCR para PDF escaneados",
    "pptx_a_clase": "## `pptx_a_clase.py`",
    "estado_clases": "## `estado_clases.py`",
    "revisar_clase": "## `revisar_clase.py`",
    "transcribir": "## `transcribir.sh`",
    "flashcards": "## `flashcards.py`",
    "mover_pdf": "## `mover_pdf.py`",
    "fichas_pdf": "## `fichas_pdf.py`",
    "pasajes": "## `pasajes.py`",
    "ids_fichas": "## `ids_fichas.py`",
    "referencias_fichas": "## `referencias_fichas.py`",
    "relaciones_fichas": "## `relaciones_fichas.py`",
    "esquemas": "## `esquemas.py`",
}


def scripts(*claves):
    return {"solo": [S[c] for c in claves]}


HISTORIAL = "## Historial de versiones"
# Modos de artículo: uno solo por apunte, según el documento (procedimiento de artículo, punto 1). Comparten lo que es
# para el usuario (cómo pedirlo, qué revisar al terminar), el vocabulario y los scripts; difieren en la plantilla y en
# la parte del procedimiento que la describe (punto 3 y punto 6 para la v14; Anexo A, plantilla por secciones;
# Anexo B, revisión clínica). La preparación del PDF (nombre_pdf, PDF++) está en el modo normalizar.
# Conceptos (10.1) y citas de los apuntes anteriores a la v16 (B.4.1): solo a pedido, se leen en la nota (v31).
PEDIR_ART = ["### 0.1 Antes de pedirlo", "### 0.2 Mensaje para copiar", "### 0.4 Qué revisar al terminar",
             "### 0.5 Después del apunte", "### 10.1 Cuando se piden"]
# Del vocabulario, solo las propiedades de las notas de artículo (los conceptos, solo a pedido).
# version_plantilla: la fija la plantilla y la explica el procedimiento (puntos 9 y 11).
VOCAB_ART = {"solo": ["## `tipo_estudio`", "## `especialidad`", "## Formato de N y resultados"]}
# verificar.sh y referencias.py --cifras se ejecutan con el comando del procedimiento (puntos 7 y 11); si fallan, se lee su
# sección en Scripts.md.
SCRIPTS_ART = scripts("pdf_info", "recortar")
SCRIPTS_REV = SCRIPTS_ART
# Forma común de los apuntes (redacción, callouts, figuras, Mermaid): una nota para artículo, clase, manual y ampliar.
NORMAS = (PROC + "Normas comunes de apuntes.md", {"omitir": [HISTORIAL]})

MODOS = {
    "articulo": [
        (PROC + "Procedimiento apunte de artículo.md", {"omitir": PEDIR_ART + ["## Anexo A", "## Anexo B", HISTORIAL]}),
        NORMAS,
        (PLANT + "Plantilla artículo.md", {}),
        (VOCAB, VOCAB_ART),
        (SCRIPTS, SCRIPTS_ART),
    ],
    "secciones": [
        (PROC + "Procedimiento apunte de artículo.md", {"omitir": PEDIR_ART + [
            "## 3. Estructura del cuerpo", "## 6. Inconsistencias", "## Anexo B", HISTORIAL]}),
        NORMAS,
        (PLANT + "Plantilla artículo por secciones.md", {}),
        (VOCAB, VOCAB_ART),
        (SCRIPTS, SCRIPTS_ART),
    ],
    "revision": [
        (PROC + "Procedimiento apunte de artículo.md", {"omitir": PEDIR_ART + [
            "## 3. Estructura del cuerpo", "## Anexo A", "### B.4.1 Apuntes anteriores", HISTORIAL]}),
        NORMAS,
        (PLANT + "Plantilla revisión clínica.md", {}),
        (VOCAB, VOCAB_ART),
        (SCRIPTS, SCRIPTS_REV),
    ],
    "clase": [
        (PROC + "Procedimiento apunte de clase.md", {"omitir": [
            "### 0.1 Antes de pedirlo", "### 0.2 Mensaje para copiar", HISTORIAL]}),
        NORMAS,
        # Sin el procedimiento de transcripción: si falta la transcripción, el skill pide «reglas.py transcripcion».
        (PLANT + "Plantilla clase.md", {}),
        (VOCAB, {"solo": ["## Notas de clase"]}),
        # Sin Scripts.md (procedimiento v14): los comandos están en el procedimiento; si uno falla, se lee su sección.
    ],
    "manual": [
        (PROC + "Procedimiento manual docente.md", {"omitir": [
            "### 0.1 Antes de pedirlo", "### 0.2 Mensaje para copiar", HISTORIAL]}),
        NORMAS,
        (PLANT + "Plantilla manual docente.md", {}),
        # Sin red (procedimiento v7): ni referencias.py ni texto_completo.py.
        (SCRIPTS, scripts("pdf_info", "pasajes", "recortar")),
    ],
    "flashcards": [
        (PROC + "Procedimiento flashcards.md", {"omitir": ["### 0.1 Mensajes para copiar", HISTORIAL]}),
        (PLANT + "Plantilla flashcards.md", {}),
        (VOCAB, {"solo": ["## Notas de flashcards"]}),
        (SCRIPTS, scripts("flashcards")),
    ],
    "normalizar": [
        (PROC + "Procedimiento normalizar PDF.md", {"omitir": [HISTORIAL]}),
        (SCRIPTS, scripts("nombre_pdf", "mover_pdf", "fichas_pdf", "pdfplus", "indice_pdf")),
    ],
    "agregar": [
        (PROC + "Procedimiento agregar artículo.md", {"omitir": [HISTORIAL]}),
        ("00 Sistema/Vocabularios/Siglas de revistas.md", {"solo": ["## Cómo se asigna una sigla"]}),
        (SCRIPTS, scripts("buscar_articulos", "agregar_articulo", "abstracts_fichas")),
    ],
    # Carpeta de clase: las reglas se agrupan por tarea (procedimiento, punto 2); las de láminas del video (2.5) van
    # en el modo laminas, que los skills cargan solo si hay que generarlas o revisarlas.
    "carpeta": [
        (PROC + "Procedimiento carpeta de clase.md", {"omitir": ["### 2.5 Láminas del video", HISTORIAL]}),
        # Duplicados y .pptx: su sección de Scripts.md se lee solo si `revisar` los avisa (procedimiento v22).
        (SCRIPTS, scripts("cc_revisar", "cc_ordenar", "cc_audio_video", "estado_clases")),
    ],
    # Una clase ya ordenada (skill procesar-clase): estructura, avance y compresión, y las reglas de transcripción,
    # para no cargar además el modo transcripcion.
    "procesar": [
        (PROC + "Procedimiento carpeta de clase.md", {"solo": ["## 1. La estructura", "### 2.1 Forma de trabajo",
                                                              "### 2.4 Compresión"]}),
        (PROC + "Procedimiento transcripción de clase.md", {"omitir": ["## 0. Cómo pedirlo", HISTORIAL]}),
        (VOCAB, {"solo": ["## Notas de transcripción de clase", "## Fichas de clase (estado)"]}),
        (SCRIPTS, scripts("cc_revisar", "cc_audio_video", "estado_clases", "transcribir")),
    ],
    "laminas": [
        (PROC + "Procedimiento láminas de clase.md", {"omitir": [HISTORIAL]}),
        (SCRIPTS, scripts("laminas_video", "laminas_control", "lote_laminas", "laminas_clase", "ocr")),
    ],
    # Fichas de PDF (subagente mantenedor-vault y sesiones de mantenimiento): no tienen procedimiento propio.
    "fichas": [
        (VOCAB, {"solo": ["## Seguimiento de lectura", "## Abstract de las fichas de PDF",
                          "## Métricas de OpenAlex de las fichas de PDF",
                          "## Editorial, comentarios, errata y suplementario de las fichas de PDF",
                          "## Notas de destacados de PDF"]}),
        (SCRIPTS, scripts("fichas_pdf", "abstracts_fichas", "referencias_fichas", "relaciones_fichas", "ids_fichas")),
    ],
    # Ampliar o corregir una nota ya hecha (skill ampliar-nota): los pasos están en el skill.
    "ampliar": [
        (PROC + "Procedimiento reporte NotebookLM.md", {"solo": ["## 5. Edición y contraste"]}),
        NORMAS,
        (SCRIPTS, scripts("pasajes", "referencias_notas", "recortar")),
    ],
    "reporte": [
        (PROC + "Procedimiento reporte NotebookLM.md", {}),
        # El prompt custom (Plantillas/Prompt reporte NotebookLM.md) se lee solo si el usuario pide `custom`.
        (VOCAB, {"solo": ["## Notas de reporte de NotebookLM", "## Esquemas"]}),
        (SCRIPTS, scripts("pasajes", "esquemas", "recortar")),
    ],
    "transcripcion": [
        (PROC + "Procedimiento transcripción de clase.md", {"omitir": ["## 0. Cómo pedirlo", HISTORIAL]}),
        (VOCAB, {"solo": ["## Notas de clase", "## Notas de transcripción de clase"]}),
        # De carpeta_clase.py solo se usa «revisar», con el comando que da el procedimiento (paso 1).
        (SCRIPTS, scripts("transcribir")),
    ],
}
ALIAS = {"apunte": "articulo", "normalizar-pdf": "normalizar", "agregar-articulo": "agregar", "carpeta-clase": "carpeta", "artículo": "articulo", "transcripción": "transcripcion", "revisión": "revision",
         "por-secciones": "secciones", "reporte-notebooklm": "reporte", "procesar-clase": "procesar",
         "ampliar-nota": "ampliar", "fichas-pdf": "fichas",
         "láminas": "laminas"}


def nivel(linea):
    m = re.match(r"(#{1,6}) ", linea)
    return len(m.group(1)) if m else 0


def secciones(lineas):
    """(índice, nivel, línea) de cada encabezado fuera de los bloques de código."""
    out, en_codigo = [], False
    for i, l in enumerate(lineas):
        if l.startswith("```"):
            en_codigo = not en_codigo
        elif not en_codigo and nivel(l):
            out.append((i, nivel(l), l))
    return out


def filtrar(lineas, filtro):
    """Devuelve (líneas mostradas, encabezados no mostrados, encabezados no encontrados)."""
    pedidos = filtro.get("solo") or filtro.get("omitir") or []
    if not pedidos:
        return lineas, [], []
    encab = secciones(lineas)
    faltan = [p for p in pedidos if not any(l.startswith(p) for _, _, l in encab)]
    if faltan:
        return lineas, [], faltan
    # Rango de cada sección: hasta el siguiente encabezado del mismo nivel o superior.
    rangos = []
    for k, (i, n, l) in enumerate(encab):
        fin = next((j for j, m, _ in encab[k + 1:] if m <= n), len(lineas))
        rangos.append((i, fin, n, l))
    elegidas = [(i, fin, l) for i, fin, n, l in rangos if any(l.startswith(p) for p in pedidos)]
    marca = [False] * len(lineas)
    for i, fin, _ in elegidas:
        for j in range(i, fin):
            marca[j] = True
    corto = lambda l: re.sub(r"^#+ ", "", l).split(":")[0].strip()[:45]
    if "solo" in filtro:
        mostradas = [l for j, l in enumerate(lineas) if marca[j]]
        no_mostrado = ["todo salvo " + ", ".join(corto(p) for p in pedidos)]
    else:
        mostradas = [l for j, l in enumerate(lineas) if not marca[j]]
        no_mostrado = [corto(l) for i, fin, l in elegidas]
    return mostradas, no_mostrado, []


def partir(lineas, limite):
    """Corta en partes de hasta `limite` bytes, de preferencia antes de un encabezado o del comienzo de una nota."""
    tam = [len(l.encode()) + 1 for l in lineas]
    cortes = {i for i, n, l in secciones(lineas) if n <= 3} | {i for i, l in enumerate(lineas) if l.startswith("===== ")}
    partes, ini = [], 0
    while ini < len(lineas):
        acum, fin, mejor = 0, ini, None
        while fin < len(lineas) and acum + tam[fin] <= limite:
            acum += tam[fin]
            fin += 1
            if fin in cortes:
                mejor = fin
        if fin >= len(lineas):
            partes.append(lineas[ini:])
            break
        corte = mejor if mejor and mejor > ini else max(fin, ini + 1)
        partes.append(lineas[ini:corte])
        ini = corte
    return partes


def main(args):
    parte = 1
    if "--parte" in args:
        i = args.index("--parte")
        parte = int(args[i + 1])
        del args[i:i + 2]
    modo = ALIAS.get(args[0], args[0]) if args else "articulo"
    if modo not in MODOS:
        sys.exit("Uso: reglas.py [" + "|".join(MODOS) + "] [--parte N]")
    salida, resumen, avisos = [], [], []
    for nota, filtro in MODOS[modo]:
        lineas = open(os.path.join(RAIZ, nota), encoding="utf-8").read().splitlines()
        mostradas, no_mostrado, faltan = filtrar(lineas, filtro)
        salida += ["", f"===== {nota} =====", ""] + mostradas
        if no_mostrado:
            resumen.append(f"- {nota}: " + "; ".join(no_mostrado))
        if faltan:
            avisos.append(f"- {nota}: no se encontró {', '.join(faltan)}; se mostró la nota completa.")
    salida += ["", "===== No mostrado (para el usuario u otras tareas; leerlo en la nota si hace falta) ====="]
    salida += resumen or ["- nada"]
    if avisos:
        salida += ["", "AVISO: revisar MODOS en reglas.py"] + avisos
    partes = partir(salida, LIMITE - 400)
    if not 1 <= parte <= len(partes):
        sys.exit(f"Hay {len(partes)} parte(s) en el modo {modo}.")
    if len(partes) > 1:
        print(f"===== reglas.py {modo}: parte {parte} de {len(partes)} =====")
    print("\n".join(partes[parte - 1]))
    if parte < len(partes):
        print(f"\n===== Fin de la parte {parte} de {len(partes)}. Leer la siguiente antes de empezar: "
              f"python3 -I \"00 Sistema/Scripts/reglas.py\" {modo} --parte {parte + 1} =====")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
