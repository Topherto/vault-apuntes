"""Parche local de PDF++ para que el popover de referencias recupere el texto correcto.

Problema (diagnosticado el 2026-11-02 con Purdon 2015 y Labuschagne 2020): PDF++ busca el texto de
una referencia con «el primer elemento de texto del PDF, en el orden del archivo, que está a la
derecha y por debajo del destino». En muchos PDF el pie de página o el encabezado van antes en el
archivo que la bibliografía, y PDF++ muestra «Anesthesiology 2015; 123:937-60 …» o «Purdon et al.»
en vez de la referencia. Además solo entiende destinos XYZ y FitBH, y descarta los FitR (usados,
por ejemplo, por Elsevier) y FitH.

Qué cambia (solo en `.obsidian/plugins/pdf-plus/main.js`, función `extractBibTextForDest`):
  1. Acepta también destinos FitR (usa su borde superior) y FitH.
  2. Limita la búsqueda a elementos que están entre 0 y 40 puntos por debajo del destino (más 2 de
     tolerancia) y a menos de 25 de distancia horizontal (misma columna), y elige el más cercano al destino en vez del
     primero del archivo por debajo.
  3. Termina la entrada si el texto «sube» más de 12 puntos (cambio de columna o de página).
  4. Compatibilidad con Obsidian 1.12: el plugin núcleo «Vista previa de página» ya no tiene
     `instance.overrides` (los ajustes de «requiere Cmd al pasar el cursor» están en `instance.options`),
     y `requireModKeyForLinkHover` lanzaba un TypeError que impedía abrir el popover de citas.
     Ahora lee `overrides` si existe y, si no, `options`.
  5. Popover propio para figuras y tablas: los destinos `figN` y `tabN` (creados por `enlazar_figuras.py`,
     tipo FitR) dibujan con pdf.js solo ese recuadro, con Cmd como las demás vistas previas. La vista
     previa nativa de enlaces internos de PDF++ falla con Obsidian 1.12 (crea el visor con `pdfViewer`
     nulo y lanza TypeError), por eso no se usa.
  6. Rechaza los FitR que abarcan más de 450 puntos de ancho (franja de página completa, como los `lb…`
     de Elsevier): no señalan la entrada y mostrarían un texto equivocado; es mejor «No bibliography found».

Uso (el vault es la carpeta que contiene `.obsidian`; se detecta desde la ubicación del script):
  python3 -I parchear_pdfplus.py            aplica el parche (guarda main.js.original la primera vez)
  python3 -I parchear_pdfplus.py --estado   dice si está aplicado, sin cambiar nada
  python3 -I parchear_pdfplus.py --revertir restaura main.js.original

Es idempotente. Una actualización de PDF++ reemplaza main.js y quita el parche: volver a aplicarlo
(el script avisa si el código de PDF++ cambió y no se puede parchear). Después de aplicarlo hay que
recargar el plugin (Ajustes → Complementos → PDF++, apagar y encender) o reiniciar Obsidian.
La carpeta .obsidian/plugins no se versiona, por eso el parche vive aquí.
"""
import os
import shutil
import sys

RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CARPETA = os.path.join(RAIZ, ".obsidian", "plugins", "pdf-plus")
MAIN = os.path.join(CARPETA, "main.js")
COPIA = os.path.join(CARPETA, "main.js.original")
MARCA = "/*va-parche-10*/"

CAMBIOS = [
    (
        'if(e[1].name==="XYZ"){let d=e[2],h=e[3];if(d===null||h===null)return null;'
        'r=i.findIndex(u=>{if(!u.str)return!1;let p=u.transform[4],f=u.transform[5]+(u.height||u.transform[0])*.8;'
        'return d<=p&&f<=h})}else if(e[1].name==="FitBH"){let d=e[2];if(d===null)return null;'
        'r=i.findIndex(h=>h.str?h.transform[5]+(h.height||h.transform[0])*.8<=d:!1)}if(r===-1)return null;',
        MARCA + 'if(e[1].name==="XYZ"||e[1].name==="FitR"){let d=e[2],h=e[1].name==="FitR"?e[5]:e[3];'
        'if(d===null||h===null||d===void 0||h===void 0)return null;'
        'if(e[1].name==="FitR"&&e[4]-e[2]>450)return null;'
        'let bd=1e9;i.forEach((u,ix)=>{if(!u.str)return;let p=u.transform[4],f=u.transform[5]+(u.height||u.transform[0])*.8;'
        'if(d-2<=p&&p<=d+25&&f<=h+2&&f>=h-40&&h-f<bd){bd=h-f;r=ix}})}else if(e[1].name==="FitBH"||e[1].name==="FitH"){let d=e[2];if(d===null)return null;'
        'r=i.findIndex(h=>h.str?h.transform[5]+(h.height||h.transform[0])*.8<=d+2&&h.transform[5]+(h.height||h.transform[0])*.8>=d-40:!1)}'
        'if(r===-1)return null;',
    ),
    (
        'if(!d||d.transform[4]<=s+Math.max(d.height,8)*.1)break;',
        'if(!d||d.transform[4]<=s+Math.max(d.height,8)*.1||d.transform[5]>i[c-1].transform[5]+12)break;',
    ),
    (
        'getGoogleScholarSearchUrlFromDest(e){var r;',
        'vaFigPopover(e,t,i,r){let o=()=>{let s=new Pt.HoverPopover(t,r,200);s.hoverEl.addClass("va-fig-popover");'
        'let a=s.hoverEl.createDiv();a.setText("Cargando…");(async()=>{try{let d=this.child.pdfViewer.pdfViewer.pdfDocument,'
        'q=await d.getDestination(e);if(!q||!q[1]||q[1].name!=="FitR"){a.setText("Sin recuadro para "+e);return}'
        'let pg=await d.getPage(await d.getPageIndex(q[0])+1),bw=Math.max(40,Math.abs(q[4]-q[2])),cap=Math.min(760,window.innerWidth*.7),'
        'fit=Math.min(2,cap/bw),sc=Math.max(fit,2),'
        'v0=pg.getViewport({scale:sc}),rc=v0.convertToViewportRectangle([q[2],q[3],q[4],q[5]]),'
        'x=Math.min(rc[0],rc[2]),y=Math.min(rc[1],rc[3]),w=Math.abs(rc[2]-rc[0]),h=Math.abs(rc[3]-rc[1]),'
        'vp=pg.getViewport({scale:sc,offsetX:-x,offsetY:-y}),dp=window.devicePixelRatio||1,cv=document.createElement("canvas");'
        'cv.width=Math.round(w*dp);cv.height=Math.round(h*dp);'
        'let he=s.hoverEl,z=fit/sc,fx=()=>{cv.style.width=(w*z)+"px";cv.style.height=(h*z)+"px";he.style.setProperty("width",Math.min(w*z+4,Math.min(780,window.innerWidth*.8))+"px","important")};cv.style.cursor="pointer";cv.title="Clic: ir a la figura en el PDF. Ctrl/Cmd + rueda: zoom";'
        'await pg.render({canvasContext:cv.getContext("2d"),viewport:vp,transform:[dp,0,0,dp,0,0]}).promise;'
        'a.empty();a.appendChild(cv);fx();he.style.setProperty("max-width","min(780px,80vw)","important");'
        'if(!document.getElementById("va-fig-css")){let st=document.createElement("style");st.id="va-fig-css";st.textContent=".hover-popover.va-fig-popover{max-height:calc(100vh - 24px)!important;overflow:auto!important}";document.head.appendChild(st)}'
        'let busy=!1,ck=()=>{if(busy)return;busy=!0;let r=he.getBoundingClientRect(),H=window.innerHeight,W=window.innerWidth;'
        'if(r.bottom>H-8||r.top<8){he.style.setProperty("top",Math.max(8,Math.min(r.top,H-8-r.height))+"px","important");he.style.setProperty("bottom","auto","important")}'
        'if(r.right>W-8||r.left<8)he.style.setProperty("left",Math.max(8,Math.min(r.left,W-8-r.width))+"px","important");busy=!1};'
        'new MutationObserver(ck).observe(he,{attributes:!0,attributeFilter:["style"]});ck();'
        'he.addEventListener("wheel",ev=>{if(!(ev.ctrlKey||ev.metaKey))return;ev.preventDefault();z=Math.min(1,Math.max(.25,z*(ev.deltaY<0?1.15:1/1.15)));fx()},{passive:!1});'
        'cv.addEventListener("click",ev=>{ev.preventDefault();ev.stopPropagation();try{this.child.pdfViewer.pdfViewer.linkService.goToDestination(e)}catch(c){console.error("va-fig-click",c)}try{s.hide()}catch(c){}})'
        '}catch(c){a.setText("No se pudo mostrar "+e+": "+c.message)}})()};'
        'this.plugin.requireModKeyForLinkHover("pdf-plus-internal-link")?og(i,r,o):o()}getGoogleScholarSearchUrlFromDest(e){var r;',
    ),
    (
        'if(this.lib.isCitationId(t))return this.child.bib.spawnBibPopoverOnModKeyDown(t,this,e,this.targetEl),!0}return!1}',
        'if(typeof t=="string"&&/^(fig|tab)\\d+$/.test(t))return this.child.bib.vaFigPopover(t,this,e,this.targetEl),!0;'
        'if(this.lib.isCitationId(t))return this.child.bib.spawnBibPopoverOnModKeyDown(t,this,e,this.targetEl),!0}return!1}',
    ),
    (
        '.plugins["page-preview"].instance.overrides[t])',
        '.plugins["page-preview"].instance.overrides?.[t]??this.app.internalPlugins.plugins["page-preview"].instance.options?.[t])',
    ),
]


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return f.read()


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg in ("-h", "--help"):
        print(__doc__.strip())
        return
    if not os.path.exists(MAIN):
        raise SystemExit(f"No existe {MAIN}")
    t = leer(MAIN)
    aplicado = MARCA in t
    if not aplicado and "/*va-parche-" in t and os.path.exists(COPIA):
        shutil.copy2(COPIA, MAIN)  # versión anterior del parche: se reaplica sobre el original
        t = leer(MAIN)
    if arg == "--estado":
        print("PARCHE APLICADO" if aplicado else "SIN PARCHE")
        return
    if arg == "--revertir":
        if not os.path.exists(COPIA):
            raise SystemExit("No hay main.js.original: nada que restaurar.")
        shutil.copy2(COPIA, MAIN)
        print("main.js restaurado desde main.js.original. Recargar PDF++.")
        return
    if aplicado:
        print("El parche ya estaba aplicado; no se cambió nada.")
        return
    for viejo, _ in CAMBIOS:
        if t.count(viejo) != 1:
            raise SystemExit("El código de PDF++ cambió (el fragmento a parchear no está o no es único): "
                             "no se tocó nada. Hay que revisar el parche con la versión nueva.")
    if not os.path.exists(COPIA):
        shutil.copy2(MAIN, COPIA)
    for viejo, nuevo in CAMBIOS:
        t = t.replace(viejo, nuevo, 1)
    with open(MAIN, "w", encoding="utf-8", newline="") as f:
        f.write(t)
    print("Parche aplicado a main.js (original en main.js.original). Recargar PDF++.")


if __name__ == "__main__":
    main()
