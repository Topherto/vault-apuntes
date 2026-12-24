"""Diagnostica si las citas de un PDF se pueden ver con el popover de referencias de PDF++.

PDF++ muestra la entrada de la bibliografía al pasar el cursor (Cmd) sobre una cita solo si el PDF
tiene (1) enlaces internos hacia destinos con nombre, (2) un nombre que coincida con alguno de los
patrones de `citationIdPatterns` (se leen de `.obsidian/plugins/pdf-plus/data.json`) y (3) un destino
de tipo XYZ, FitBH, FitH o FitR angosto (el parche de `parchear_pdfplus.py` agrega FitH y FitR).

Uso (desde cualquier carpeta; las rutas se pasan como argumento):
  uv run -q --with pypdf python -I enlaces_pdf.py ARTICULO.pdf [OTRO.pdf ...]
      Informe de cada PDF: enlaces internos, destinos con nombre, cuántos sirven y el veredicto.
  ... enlaces_pdf.py --carpeta CARPETA [--max N]
      Resumen de todos los PDF de la carpeta (recursivo), con el veredicto de cada uno.
      Mira solo las primeras 12 páginas de cada PDF; `--max` limita cuántos PDF revisa.
  ... enlaces_pdf.py --probar ARTICULO.pdf [OTRO.pdf ...]
      Prueba real: abre cada PDF dentro de Obsidian (debe estar abierto con este vault) y le pide a
      PDF++ que extraiga la bibliografía, como lo hace al pasar el cursor. Imprime cuántas entradas
      recuperó y las primeras. Confirma la extracción, no el gesto.
  ... enlaces_pdf.py --hover ARTICULO.pdf [OTRO.pdf ...]
      Prueba del gesto completo: abre el PDF en Obsidian, simula el cursor sobre hasta 6 citas
      (repartidas desde la primera hasta la última de las páginas ya dibujadas) con Cmd y comprueba que aparece el popover con
      el texto de la referencia; además simula el cursor sin Cmd y comprueba que NO aparece. Termina
      con «HOVER OK», «HOVER PARCIAL» (abre, pero alguna entrada no empieza en su primera línea: anclas
      imprecisas, típico de algunos Elsevier; el encabezado «References» pegado a la entrada 1 no cuenta) o «HOVER FALLA». Compara siempre los textos con el PDF.
      No mueve el PDF: solo prueba citas de las páginas que Obsidian ya dibujó (las primeras).

Veredictos:
  FUNCIONA          hay enlaces a destinos con nombre que coinciden con los patrones y son de un
                    tipo que PDF++ (con el parche) sabe leer.
  TIPO NO SOPORTADO coinciden los nombres, pero los destinos son Fit, FitV… o FitR de página
                    completa (franjas, como los `lb…` de Elsevier): no señalan la entrada.
  OTRO NOMBRE       hay enlaces a destinos con nombre, pero ninguno coincide: se agrega un patrón
                    en Ajustes de PDF++ → Citas (el informe sugiere uno).
  SIN NOMBRE        hay enlaces internos a una posición sin nombre: PDF++ no los reconoce.
  SIN ENLACES       ningún enlace interno: las citas son texto plano (PDF exportado desde InDesign
                    sin hipervínculos, como Purdon 2015). Se arregla con `enlazar_citas.py`.
"""
import collections
import json
import os
import re
import subprocess
import sys
import time
import unicodedata

from pypdf import PdfReader

PAGINAS_MAX = 12
PARTICULAS = {"de", "van", "von", "der", "den", "del", "della", "di", "da", "dos", "do", "la", "le", "ter", "ten", "el", "al", "du", "dal", "zur"}  # apellidos con partícula en minúscula
RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
DATA_PDFPLUS = os.path.join(RAIZ, ".obsidian", "plugins", "pdf-plus", "data.json")
PATRONES_POR_DEFECTO = [r"^cite.", r"^bib\d+$"]

JS_PROBAR = r"""(async()=>{
const ruta=__RUTA__;
const f=app.vault.getAbstractFileByPath(ruta); if(!f) return JSON.stringify({error:'no existe '+ruta});
const leaf=app.workspace.getLeaf('tab'); await leaf.openFile(f); const v=leaf.view;
const c=await new Promise((res)=>{let n=0;const t=()=>{const c=v.viewer?.child; if(c?.pdfViewer?.pdfViewer?.pdfDocument) return res(c); if(n++>400) return res(null); setTimeout(t,50)}; t()});
if(!c){leaf.detach(); return JSON.stringify({error:'el PDF no cargó'});}
const bib=c.bib; if(!bib){leaf.detach(); return JSON.stringify({error:'PDF++ no creó el extractor'});}
bib.destIdToBibText.clear(); await bib.extractBibText();
const m=bib.destIdToBibText; const ej=[...m.keys()].slice(0,3).map(k=>[k,m.get(k).replace(/\s+/g,' ').slice(0,150)]);
leaf.detach(); return JSON.stringify({entradas:m.size,ejemplos:ej});
})()"""


def patrones():
    try:
        with open(DATA_PDFPLUS, encoding="utf-8") as f:
            texto = json.load(f).get("citationIdPatterns", "")
        lista = [p for p in texto.splitlines() if p.strip()]
        return lista or PATRONES_POR_DEFECTO
    except Exception:
        return PATRONES_POR_DEFECTO


def sugerir(nombres):
    """Patrón que cubriría los nombres vistos: prefijo no numérico + dígitos."""
    prefijos = collections.Counter()
    for n in nombres:
        m = re.match(r"^(.*?)(\d+)$", n)
        if m:
            prefijos[m.group(1)] += 1
    if not prefijos:
        return None
    pref, _ = prefijos.most_common(1)[0]
    return "^" + re.escape(pref) + r"\d+$"


def destino_util(d):
    """¿Sabe PDF++ (con el parche) sacar la entrada de este destino?"""
    typ = getattr(d, "typ", None)
    if typ == "/XYZ":
        return d.left is not None and d.top is not None
    if typ in ("/FitBH", "/FitH"):
        return d.top is not None
    if typ == "/FitR":
        try:
            return d.right - d.left <= 450
        except Exception:
            return False
    return False


def analizar(ruta, pats):
    r = PdfReader(ruta)
    n_pag = len(r.pages)
    uri = nombrados = posicion = 0
    nombres = []
    for p in r.pages[:PAGINAS_MAX]:
        for a in (p.get("/Annots") or []):
            a = a.get_object()
            if a.get("/Subtype") != "/Link":
                continue
            dest = a.get("/Dest")
            act = a.get("/A")
            act = act.get_object() if act is not None else None
            if dest is None and act is not None:
                if act.get("/S") == "/URI":
                    uri += 1
                    continue
                dest = act.get("/D")
            if dest is None:
                continue
            if isinstance(dest, str):
                nombrados += 1
                nombres.append(str(dest))
            else:
                posicion += 1
    try:
        destinos = r.named_destinations
    except Exception:
        destinos = {}
    coinciden = [n for n in nombres if any(re.search(p, n) for p in pats)]
    utiles = [n for n in coinciden if n in destinos and destino_util(destinos[n])]
    if utiles:
        veredicto = "FUNCIONA"
    elif coinciden:
        veredicto = "TIPO NO SOPORTADO"
    elif nombrados:
        veredicto = "OTRO NOMBRE"
    elif posicion:
        veredicto = "SIN NOMBRE"
    else:
        veredicto = "SIN ENLACES"
    tipos = collections.Counter(getattr(destinos[n], "typ", "?") for n in set(coinciden) if n in destinos)
    return {"paginas": n_pag, "uri": uri, "nombrados": nombrados, "posicion": posicion,
            "coinciden": len(coinciden), "utiles": len(utiles), "tipos": dict(tipos),
            "nombres": nombres, "veredicto": veredicto, "destinos_totales": len(destinos)}


def informe(ruta, pats):
    try:
        x = analizar(ruta, pats)
    except Exception as e:
        print(f"{os.path.basename(ruta)}: ERROR {type(e).__name__}: {e}")
        return None
    print(f"{os.path.basename(ruta)}")
    print(f"  páginas: {x['paginas']} (se miran las primeras {min(PAGINAS_MAX, x['paginas'])})")
    print(f"  enlaces externos (URL/correo): {x['uri']}")
    print(f"  enlaces internos a destino con nombre: {x['nombrados']} (coinciden con los patrones: {x['coinciden']}, de tipo útil: {x['utiles']})")
    if x["tipos"]:
        print(f"  tipos de los destinos que coinciden: {x['tipos']}")
    print(f"  enlaces internos a una posición, sin nombre: {x['posicion']}")
    print(f"  destinos con nombre definidos en el PDF: {x['destinos_totales']}")
    if x["nombres"]:
        print(f"  ejemplos de nombres: {', '.join(sorted(set(x['nombres']))[:6])}")
    if x["veredicto"] == "OTRO NOMBRE":
        s = sugerir(x["nombres"])
        if s:
            print(f"  patrón sugerido para PDF++: {s}")
    print(f"  VEREDICTO: {x['veredicto']}")
    return x


def probar(ruta):
    """Prueba real con PDF++ dentro de Obsidian (CLI `obsidian eval`)."""
    ruta_vault = unicodedata.normalize("NFC", os.path.relpath(os.path.abspath(ruta), RAIZ))  # macOS devuelve NFD; Obsidian usa NFC
    vault = os.path.basename(RAIZ)
    codigo = JS_PROBAR.replace("__RUTA__", json.dumps(ruta_vault))
    p = subprocess.run(["obsidian", f"vault={vault}", "eval", f"code={codigo}"], capture_output=True, text=True, timeout=180)
    linea = [l for l in p.stdout.splitlines() if l.startswith("=> ")]
    if not linea:
        print(f"{os.path.basename(ruta)}: sin respuesta de Obsidian ({(p.stderr or p.stdout).strip()[:150]})")
        return None
    d = json.loads(linea[-1][3:])
    print(os.path.basename(ruta))
    if "error" in d:
        print(f"  ERROR: {d['error']}")
        return d
    print(f"  entradas recuperadas por PDF++: {d['entradas']}")
    for k, t in d["ejemplos"]:
        print(f"    {k}: {t}")
    return d

JS_HOVER = r"""(async()=>{
const OP=__OP__;
const sleep=(ms)=>new Promise(r=>setTimeout(r,ms));
if(OP==='abrir'){
  document.querySelectorAll('.hover-popover').forEach(p=>p.remove());
  window.__hv?.leaf.detach(); window.__hv=null;
  const f=app.vault.getAbstractFileByPath(__RUTA__); if(!f) return JSON.stringify({error:'no existe la ruta'});
  const leaf=app.workspace.getLeaf('tab'); await leaf.openFile(f); window.__hv={leaf,citas:[]};
  return JSON.stringify({abierto:true});
}
if(OP==='listo'){
  const leaf=window.__hv?.leaf; const c=leaf?.view?.viewer?.child;
  if(!c?.pdfViewer?.pdfViewer?.pdfDocument||!c.bib?.initialized||!leaf.view.containerEl.querySelector('.linkAnnotation a')) return JSON.stringify({listo:false});
  const lib=app.plugins.plugins['pdf-plus'].lib;
  const todos=[...leaf.view.containerEl.querySelectorAll('.linkAnnotation a')];
  const vistos=new Set(); const citas=todos.filter(a=>{const h=a.getAttribute('href')||''; if(!h.startsWith('#')||!lib.isCitationId(decodeURIComponent(h.slice(1)))||vistos.has(h)) return false; vistos.add(h); return true;});
  window.__hv.citas=citas;
  return JSON.stringify({listo:true,enlaces:todos.length,citas:citas.length,entradas:c.bib.destIdToBibText.size});
}
if(OP==='hover'){
  document.querySelectorAll('.hover-popover').forEach(p=>p.remove());
  const a=window.__hv.citas[__IDX__]; const r=a.getBoundingClientRect(); const w=a.ownerDocument.defaultView;
  a.dispatchEvent(new MouseEvent('mouseover',{bubbles:true,cancelable:true,metaKey:__CMD__,clientX:r.x+2,clientY:r.y+2,view:w}));
  return JSON.stringify({href:a.getAttribute('href')});
}
if(OP==='ver'){
  return JSON.stringify({popovers:[...document.querySelectorAll('.hover-popover.pdf-plus-bib-popover')].map(p=>p.innerText.replace(/\s+/g,' ').replace(/ ?Google Scholar$/,'').trim())});
}
if(OP==='leer'){
  const t=[...document.querySelectorAll('.hover-popover.pdf-plus-bib-popover')].map(p=>p.innerText.replace(/\s+/g,' ').replace(/ ?Google Scholar$/,'').trim());
  document.querySelectorAll('.hover-popover').forEach(p=>p.remove());
  return JSON.stringify({popovers:t});
}
if(OP==='cerrar'){ window.__hv?.leaf.detach(); window.__hv=null; return JSON.stringify({ok:true}); }
})()"""


def obsidian_eval(js, **reemplazos):
    codigo = js
    for k, v in reemplazos.items():
        codigo = codigo.replace(f"__{k}__", json.dumps(v))
    try:
        p = subprocess.run(["obsidian", f"vault={os.path.basename(RAIZ)}", "eval", f"code={codigo}"],
                           capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return {"error": "Obsidian no respondió en 60 s"}
    linea = [l for l in p.stdout.splitlines() if l.startswith("=> ")]
    if not linea:
        return {"error": f"sin respuesta de Obsidian ({(p.stderr or p.stdout).strip()[:150]})"}
    return json.loads(linea[-1][3:])


def hover(ruta):
    """Prueba del gesto: cursor con Cmd sobre 3 citas (debe abrir) y sin Cmd (no debe abrir)."""
    ruta_vault = unicodedata.normalize("NFC", os.path.relpath(os.path.abspath(ruta), RAIZ))
    print(os.path.basename(ruta))
    d = obsidian_eval(JS_HOVER, OP="abrir", RUTA=ruta_vault)
    if "error" in d:
        print(f"  ERROR: {d['error']}")
        return False
    for _ in range(60):  # hasta ~60 s a que PDF++ extraiga la bibliografía y se dibujen los enlaces
        d = obsidian_eval(JS_HOVER, OP="listo")
        if d.get("listo") or "error" in d:
            break
        time.sleep(1)
    if not d.get("listo"):
        print(f"  ERROR: el PDF no terminó de cargar en 60 s ({d.get('error', 'sin enlaces dibujados')})")
        obsidian_eval(JS_HOVER, OP="cerrar")
        return False
    n = d["citas"]
    print(f"  enlaces dibujados: {d['enlaces']}; de cita (destinos distintos): {n}; entradas extraídas: {d['entradas']}")
    if n == 0:
        print("  HOVER NO PROBADO: no hay enlaces de cita en las páginas ya dibujadas")
        obsidian_eval(JS_HOVER, OP="cerrar")
        return False
    ok = True
    parcial = 0
    obsidian_eval(JS_HOVER, OP="hover", IDX=0, CMD=False)
    time.sleep(3)
    sin = obsidian_eval(JS_HOVER, OP="leer").get("popovers") or []
    print(f"  sin Cmd: {'no abre (correcto)' if not sin else 'ABRE SIN Cmd: ' + sin[0][:80]}")
    ok &= not sin
    m = min(n, 6)
    indices = sorted({round(k * (n - 1) / (m - 1)) if m > 1 else 0 for k in range(m)})
    for i in indices:
        h = obsidian_eval(JS_HOVER, OP="hover", IDX=i, CMD=True).get("href", f"#{i}")
        for _ in range(10):  # el popover sale tras ~200 ms, pero Obsidian en segundo plano va más lento
            time.sleep(1)
            if obsidian_eval(JS_HOVER, OP="ver").get("popovers"):
                break
        con = obsidian_eval(JS_HOVER, OP="leer").get("popovers") or []
        texto = con[0] if con else ""
        bueno = bool(texto) and "No bibliography" not in texto
        ok &= bueno
        # Una entrada completa empieza con el apellido del primer autor (mayúscula), no a mitad de frase
        # (un encabezado «References 1.» pegado a la entrada 1 y una versalita suelta como «h uupponen» = «Huupponen» son solo cosméticos y no cuentan): PDF cuyas anclas no caen en la primera línea de la entrada.
        dudosa = bueno and ((texto[0].islower() and len(texto.split()[0]) > 1 and texto.split()[0] not in PARTICULAS) or texto[0].isdigit() and not re.match(r"\d+\.? ?[A-Z]", texto))
        parcial += dudosa
        print(f"  con Cmd {h}: {texto[:130] if bueno else 'NO ABRE O VACÍO'}{'   <-- DUDOSA: no empieza en la primera línea de la entrada' if dudosa else ''}")
    obsidian_eval(JS_HOVER, OP="cerrar")
    print(f"  {'HOVER FALLA' if not ok else 'HOVER PARCIAL: abre, pero ' + str(parcial) + ' de ' + str(len(indices)) + ' entradas no empiezan donde debieran (anclas imprecisas del PDF)' if parcial else 'HOVER OK'}")
    return ok and not parcial


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__.strip())
        return
    pats = patrones()
    print(f"Patrones de PDF++ leídos: {pats}\n")
    if args[0] == "--probar":
        for ruta in args[1:]:
            probar(ruta)
            print()
        return
    if args[0] == "--hover":
        for ruta in args[1:]:
            hover(ruta)
            print()
        return
    if args[0] == "--carpeta":
        carpeta = args[1]
        tope = int(args[args.index("--max") + 1]) if "--max" in args else None
        pdfs = sorted(os.path.join(d, f) for d, _, fs in os.walk(carpeta) for f in fs if f.lower().endswith(".pdf"))
        if tope:
            pdfs = pdfs[:tope]
        cuenta = collections.Counter()
        for ruta in pdfs:
            try:
                x = analizar(ruta, pats)
            except Exception:
                cuenta["ERROR"] += 1
                continue
            cuenta[x["veredicto"]] += 1
            print(f"{x['veredicto']:18} {os.path.relpath(ruta, carpeta)}")
        print(f"\nResumen de {len(pdfs)} PDF: {dict(cuenta)}")
        return
    for ruta in args:
        informe(ruta, pats)
        print()


if __name__ == "__main__":
    main()
