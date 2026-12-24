"""Prueba visual de `enlazar_figuras.py`: ve lo que dibuja el popover de cada figura o tabla.

Genera la copia enlazada del PDF dentro del vault (carpeta temporal que borra al terminar), la abre
en Obsidian (debe estar abierto con este vault y PDF++ parcheado con `parchear_pdfplus.py`), lleva el
visor a la página de la mención, simula el cursor con Cmd sobre ella y guarda lo que el popover dibujó
como PNG (`vista_figN.png`). Hay que mirar los PNG: que haya píxeles no prueba que sea la figura.

Uso:
  uv run -q --with pymupdf python -I probar_figuras.py ARTICULO.pdf fig1,fig3,tab1 [CARPETA_PNG] [--ya-enlazado]

`--ya-enlazado`: el PDF ya pasó por `enlazar_figuras.py` (p. ej. el del vault tras aplicarlo); se prueba
una copia tal cual en vez de regenerar los enlaces.
"""
import base64
import os
import subprocess
import sys
import time

import pymupdf

RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
V = os.path.basename(RAIZ)
def ev(code):
    p=subprocess.run(["obsidian",f"vault={V}","eval",f"code={code}"],capture_output=True,text=True,timeout=90)
    l=[x for x in p.stdout.splitlines() if x.startswith("=> ")]
    return l[-1][3:] if l else None
ya = "--ya-enlazado" in sys.argv
sys.argv = [a for a in sys.argv if a != "--ya-enlazado"]
src, dests = os.path.abspath(sys.argv[1]), sys.argv[2].split(",")
salida_png = sys.argv[3] if len(sys.argv) > 3 else "/tmp"
os.chdir(RAIZ)
os.makedirs("00 Sistema/Pruebas/figuras_tmp",exist_ok=True)
out="00 Sistema/Pruebas/figuras_tmp/v.pdf"
if os.path.exists(out): os.remove(out)
if ya:
    import shutil
    shutil.copyfile(src, out)
else:
    subprocess.run(["uv","run","-q","--with","pymupdf","python","-I",os.path.join(RAIZ, "00 Sistema", "Scripts", "enlazar_figuras.py"),src,out],capture_output=True)
d=pymupdf.open(out)
pagina={}
for pg in d:
    for l in pg.get_links():
        n=l.get("nameddest")
        if n in dests and n not in pagina: pagina[n]=pg.number+1
ev("(()=>{app.workspace.getLeavesOfType('pdf').forEach(l=>{if(l.view.file.path.includes('figuras_tmp'))l.detach()});return 1})()")
ev("(async()=>{const f=app.vault.getAbstractFileByPath('"+out+"');const leaf=app.workspace.getLeaf('tab');await leaf.openFile(f);window.__fg={leaf};return 1})()")
time.sleep(6)
for n in dests:
    if n not in pagina: print(n,"sin mención enlazada"); continue
    ev(f"(()=>{{window.__fg.leaf.view.viewer.child.pdfViewer.pdfViewer.currentPageNumber={pagina[n]};return 1}})()")
    time.sleep(4)
    r=ev("(()=>{document.querySelectorAll('.hover-popover').forEach(p=>p.remove());const a=[...window.__fg.leaf.view.containerEl.querySelectorAll('.linkAnnotation a')].find(a=>a.getAttribute('href')==='#"+n+"');if(!a)return 'sin enlace dibujado';const r=a.getBoundingClientRect();a.dispatchEvent(new MouseEvent('mouseover',{bubbles:true,cancelable:true,metaKey:true,clientX:r.x+2,clientY:r.y+2,view:window}));return 'ok'})()")
    time.sleep(5)
    u=ev("(()=>{const cv=document.querySelector('.hover-popover.va-fig-popover canvas');return cv?cv.toDataURL('image/png'):'sin canvas'})()")
    if u and u.startswith('"data:') or (u and u.startswith("data:")):
        b=u.strip('"').split(",",1)[1]
        fn=f"{salida_png}/vista_{n}.png"; open(fn,"wb").write(base64.b64decode(b)); print(n,"→",fn)
    else: print(n,r,u)
ev("(()=>{document.querySelectorAll('.hover-popover').forEach(p=>p.remove());window.__fg.leaf.detach();return 1})()")
os.remove(out); os.rmdir("00 Sistema/Pruebas/figuras_tmp")
