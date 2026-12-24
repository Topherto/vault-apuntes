'use strict';
/*
 * Destacados de PDF (plugin propio del vault; documentado en 00 Sistema/Scripts/Scripts.md).
 *
 * Con el pegado automático de PDF++ activo, cada destacado (el texto con su enlace) se pega en la nota de
 * destacados de SU PDF, no en la última nota usada. La nota se busca, en orden:
 *   1. la propiedad `destacados` de la ficha del PDF (`tipo: ficha-pdf`, enlazada por su propiedad `pdf`);
 *   2. una nota `tipo: destacados` cuya `fuente` es el PDF (para los PDF sin ficha);
 *   3. el vínculo guardado por el plugin (data.json) para un PDF sin ficha que eligió «Otra nota».
 * Si no hay ninguna, con el primer destacado se abre un selector: «Destacados en ficha» crea
 * Adjuntos/Destacados/<nombre> Destacados.md y la enlaza en la ficha; «Otra nota…» enlaza una nota existente.
 * El PDF no se modifica: PDF++ pinta el destacado a partir del enlace guardado en la nota.
 *
 * Depende de una función interna de PDF++ (lib.copyLink.autoPaste, probada con la 0.40.31). Si no la encuentra,
 * avisa y PDF++ sigue funcionando como siempre.
 */
const { Plugin, Notice, SuggestModal, FuzzySuggestModal, normalizePath } = require('obsidian');

const CARPETA = 'Adjuntos/Destacados';
const SUFIJO = ' Destacados';
const PROP_FICHA = 'destacados';
const VIGENCIA_RECIENTE_MS = 15000;   // tras vincular, mientras Obsidian relee la ficha

// Selector que devuelve una promesa: el elemento elegido, o null si se cierra con Esc.
// SuggestModal llama a onClose antes que a onChooseSuggestion: la marca se pone en selectSuggestion.
class ModalOpciones extends SuggestModal {
  constructor(app, titulo, opciones) {
    super(app);
    this.opciones = opciones;
    this.elegido = false;
    this.setPlaceholder(titulo);
  }
  abrir() { return new Promise(r => { this.resolver = r; this.open(); }); }
  getSuggestions(q) {
    q = q.toLowerCase();
    return this.opciones.filter(o => o.titulo.toLowerCase().includes(q) || o.detalle.toLowerCase().includes(q));
  }
  renderSuggestion(o, el) {
    el.createEl('div', { text: o.titulo });
    el.createEl('small', { text: o.detalle, cls: 'destacados-pdf-detalle' });
  }
  selectSuggestion(v, evt) { this.elegido = true; super.selectSuggestion(v, evt); }
  onChooseSuggestion(o) { this.resolver(o); }
  onClose() { if (!this.elegido) this.resolver(null); }
}

class ModalNotas extends FuzzySuggestModal {
  constructor(app, titulo, notas) {
    super(app);
    this.notas = notas;
    this.elegido = false;
    this.setPlaceholder(titulo);
  }
  abrir() { return new Promise(r => { this.resolver = r; this.open(); }); }
  getItems() { return this.notas; }
  getItemText(f) { return f.path.replace(/\.md$/, ''); }
  selectSuggestion(v, evt) { this.elegido = true; super.selectSuggestion(v, evt); }
  onChooseItem(f) { this.resolver(f); }
  onClose() { if (!this.elegido) this.resolver(null); }
}

// Pone `clave: valor` en el frontmatter sin reescribir el resto del archivo (reemplaza la línea si ya está).
function ponerPropiedad(texto, clave, valor) {
  const linea = `${clave}: ${valor}`;
  const m = texto.match(/^---(\r?\n)([\s\S]*?)(^---[ \t]*(?:\r?\n|$))/m);
  if (!m || m.index !== 0) return `---\n${linea}\n---\n` + texto;
  const [todo, salto, cab, cierre] = m;
  const re = new RegExp(`^${clave}:.*(?:\\r?\\n[ \\t]+.*)*$`, 'm');
  const nueva = re.test(cab) ? cab.replace(re, linea) : cab + linea + salto;
  return '---' + salto + nueva + cierre + texto.slice(todo.length);
}

module.exports = class DestacadosPDF extends Plugin {
  async onload() {
    this.datos = Object.assign({ vinculos: {} }, await this.loadData());
    this.indice = null;            // ruta del PDF -> [fichas]
    this.pendientes = new Map();   // ruta del PDF -> promesa del selector abierto
    this.recientes = new Map();    // ruta del PDF -> {nota, t}

    this.app.workspace.onLayoutReady(() => this.parchar());

    this.registerEvent(this.app.metadataCache.on('changed', (f, _d, cache) => {
      if (cache?.frontmatter?.tipo === 'ficha-pdf' || this.esFichaIndexada(f.path)) this.indice = null;
    }));
    this.registerEvent(this.app.vault.on('delete', (f) => {
      this.indice = null;
      const v = this.datos.vinculos;
      const borrar = Object.keys(v).filter(pdf => pdf === f.path || v[pdf] === f.path);
      borrar.forEach(pdf => delete v[pdf]);
      if (borrar.length) this.saveData(this.datos);
    }));
    this.registerEvent(this.app.vault.on('rename', (f, antes) => {
      this.indice = null;
      const v = this.datos.vinculos;
      let cambio = false;
      for (const [pdf, nota] of Object.entries(v)) {
        if (pdf === antes) { delete v[pdf]; v[f.path] = nota; cambio = true; }
        if (nota === antes) { v[pdf === antes ? f.path : pdf] = f.path; cambio = true; }
      }
      if (cambio) this.saveData(this.datos);
    }));

    this.addCommand({
      id: 'abrir-nota',
      name: 'Abrir la nota de destacados de este PDF',
      checkCallback: (comprobar) => {
        const pdf = this.pdfActivo();
        if (!pdf) return false;
        if (!comprobar) this.abrirNota(pdf);
        return true;
      },
    });
    this.addCommand({
      id: 'cambiar-nota',
      name: 'Cambiar la nota de destacados de este PDF',
      checkCallback: (comprobar) => {
        const pdf = this.pdfActivo();
        if (!pdf) return false;
        if (!comprobar) this.elegirNota(pdf, true).then(n => n && new Notice(`Destacados de «${pdf.basename}» → ${n.basename}`));
        return true;
      },
    });
  }

  // Reemplaza autoPaste en la instancia lib.copyLink de PDF++ (al desactivar este plugin vuelve la del prototipo).
  parchar() {
    const cl = this.app.plugins.plugins['pdf-plus']?.lib?.copyLink;
    if (!cl || typeof cl.autoPaste !== 'function' || typeof cl.pasteTextToFile !== 'function') {
      new Notice('Destacados de PDF: no encontré el pegado automático de PDF++; los destacados se pegan como siempre.');
      return false;
    }
    if (cl.autoPaste.__destacadosPdf) return true;
    const original = cl.autoPaste;
    const yo = this;
    const nueva = async function (texto) {
      try {
        const r = await yo.pegar(this, texto);
        if (r !== undefined) return r;
      } catch (e) {
        console.error('Destacados de PDF', e);
        new Notice('Destacados de PDF: error al pegar (detalle en la consola); se usa el pegado de PDF++.');
      }
      return original.call(this, texto);
    };
    nueva.__destacadosPdf = true;
    cl.autoPaste = nueva;
    this.register(() => { if (cl.autoPaste === nueva) delete cl.autoPaste; });
    return true;
  }

  // true/false: lo resolvió este plugin (false = se canceló); undefined: el texto no trae un PDF, sigue PDF++.
  async pegar(cl, texto) {
    const pdf = this.pdfDelTexto(texto) || this.pdfActivo();
    if (!pdf) return undefined;
    let nota = this.notaDe(pdf);
    if (!nota) nota = await this.elegirNota(pdf, false);
    if (!nota) return false;
    await cl.pasteTextToFile(texto, nota);
    cl.plugin.lastPasteFile = nota;
    return true;
  }

  pdfDelTexto(texto) {
    const m = String(texto).match(/\[\[([^\[\]|#]+?\.pdf)(?:#[^\[\]|]*)?(?:\|[^\[\]]*)?\]\]|\]\(<?([^()<>]+?\.pdf)(?:#[^()<>]*)?>?\)/i);
    if (!m) return null;
    let ruta = m[1];
    if (!ruta) { try { ruta = decodeURIComponent(m[2]); } catch (e) { ruta = m[2]; } }
    const f = this.app.metadataCache.getFirstLinkpathDest(ruta, '');
    return f && f.extension === 'pdf' ? f : null;
  }

  pdfActivo() {
    const f = this.app.workspace.activeLeaf?.view?.file;
    return f && f.extension === 'pdf' ? f : null;
  }

  enlaceDe(archivo, clave) {
    const l = this.app.metadataCache.getFileCache(archivo)?.frontmatterLinks?.find(x => x.key === clave);
    return l ? this.app.metadataCache.getFirstLinkpathDest(l.link, archivo.path) : null;
  }

  construirIndice() {
    const ind = new Map();
    for (const f of this.app.vault.getMarkdownFiles()) {
      if (this.app.metadataCache.getFileCache(f)?.frontmatter?.tipo !== 'ficha-pdf') continue;
      const pdf = this.enlaceDe(f, 'pdf');
      if (!pdf) continue;
      if (!ind.has(pdf.path)) ind.set(pdf.path, []);
      ind.get(pdf.path).push(f);
    }
    this.indice = ind;
  }

  esFichaIndexada(ruta) {
    if (!this.indice) return false;
    for (const fichas of this.indice.values()) if (fichas.some(f => f.path === ruta)) return true;
    return false;
  }

  fichasDe(pdf) {
    if (!this.indice) this.construirIndice();
    return (this.indice.get(pdf.path) || []).filter(f => this.app.vault.getAbstractFileByPath(f.path));
  }

  notaDe(pdf) {
    const r = this.recientes.get(pdf.path);
    if (r && Date.now() - r.t < VIGENCIA_RECIENTE_MS && this.app.vault.getAbstractFileByPath(r.nota.path)) return r.nota;
    for (const ficha of this.fichasDe(pdf)) {
      const n = this.enlaceDe(ficha, PROP_FICHA);
      if (n && n.extension === 'md') return n;
    }
    for (const f of this.app.vault.getMarkdownFiles()) {
      if (!f.path.startsWith(CARPETA + '/')) continue;
      if (this.app.metadataCache.getFileCache(f)?.frontmatter?.tipo !== 'destacados') continue;
      if (this.enlaceDe(f, 'fuente')?.path === pdf.path) return f;
    }
    const v = this.datos.vinculos[pdf.path];
    const n = v && this.app.vault.getAbstractFileByPath(v);
    return n && n.extension === 'md' ? n : null;
  }

  // Un solo selector por PDF aunque lleguen varios destacados mientras está abierto.
  elegirNota(pdf, cambiar) {
    if (this.pendientes.has(pdf.path)) return this.pendientes.get(pdf.path);
    const p = this.preguntar(pdf, cambiar).finally(() => this.pendientes.delete(pdf.path));
    this.pendientes.set(pdf.path, p);
    return p;
  }

  async preguntar(pdf, cambiar) {
    const fichas = this.fichasDe(pdf);
    const base = fichas.length ? fichas[0].basename.replace(/ Ficha$/, '') : pdf.basename;
    const ruta = this.rutaLibre(base, pdf);
    const existe = !!this.app.vault.getAbstractFileByPath(ruta);
    const opciones = [
      {
        id: 'crear', titulo: 'Destacados en ficha',
        detalle: (existe ? `Usa «${ruta}»` : `Crea «${ruta}»`) + (fichas.length ? ' y la enlaza en la ficha del PDF' : ' (este PDF no tiene ficha)'),
      },
      {
        id: 'otra', titulo: 'Otra nota…',
        detalle: fichas.length ? 'Elige una nota existente; queda enlazada en la ficha del PDF'
          : 'Elige una nota existente (este PDF no tiene ficha: el vínculo lo guarda el plugin)',
      },
    ];
    const titulo = (cambiar ? 'Nueva nota de destacados' : 'Primer destacado') + ` de «${pdf.basename}»`;
    const op = await new ModalOpciones(this.app, titulo, opciones).abrir();
    if (!op) return null;
    let nota;
    if (op.id === 'crear') {
      nota = await this.crearNota(pdf, fichas[0], ruta, base);
    } else {
      const notas = this.app.vault.getMarkdownFiles()
        .filter(f => !f.path.startsWith('00 Sistema/') && this.app.metadataCache.getFileCache(f)?.frontmatter?.tipo !== 'ficha-pdf')
        .sort((a, b) => b.stat.mtime - a.stat.mtime);
      nota = await new ModalNotas(this.app, `Nota para los destacados de «${pdf.basename}»`, notas).abrir();
    }
    if (!nota) return null;
    await this.vincular(pdf, fichas, nota);
    return nota;
  }

  // Adjuntos/Destacados/<base> Destacados.md; si ya existe y es de otro PDF, «<base> Destacados (2)», etc.
  rutaLibre(base, pdf) {
    const limpio = base.replace(/[\\/:*?"<>|#^[\]]/g, '_');
    for (let i = 1; ; i++) {
      const ruta = normalizePath(`${CARPETA}/${limpio}${SUFIJO}${i > 1 ? ` (${i})` : ''}.md`);
      const f = this.app.vault.getAbstractFileByPath(ruta);
      if (!f) return ruta;
      const fuente = this.enlaceDe(f, 'fuente');
      if (!fuente || fuente.path === pdf.path) return ruta;
    }
  }

  async crearNota(pdf, ficha, ruta, base) {
    const ya = this.app.vault.getAbstractFileByPath(ruta);
    if (ya) return ya;
    if (!this.app.vault.getAbstractFileByPath(CARPETA)) await this.app.vault.createFolder(CARPETA);
    const hoy = window.moment().format('YYYY-MM-DD');
    const cab = ['---', 'tipo: destacados', `fuente: "[[${pdf.path}]]"`];
    if (ficha) cab.push(`ficha: "[[${ficha.path.replace(/\.md$/, '')}]]"`);
    cab.push(`creado: ${hoy}`, '---', '', `# Destacados: ${base}`, '');
    return await this.app.vault.create(ruta, cab.join('\n') + '\n');
  }

  async vincular(pdf, fichas, nota) {
    const enlace = `"[[${nota.path.replace(/\.md$/, '')}]]"`;
    for (const ficha of fichas) await this.app.vault.process(ficha, t => ponerPropiedad(t, PROP_FICHA, enlace));
    if (fichas.length) {
      if (this.datos.vinculos[pdf.path]) { delete this.datos.vinculos[pdf.path]; await this.saveData(this.datos); }
    } else {
      this.datos.vinculos[pdf.path] = nota.path;
      await this.saveData(this.datos);
    }
    this.recientes.set(pdf.path, { nota, t: Date.now() });
  }

  async abrirNota(pdf) {
    const nota = this.notaDe(pdf) || await this.elegirNota(pdf, false);
    if (!nota) return;
    const hoja = this.app.workspace.getLeavesOfType('markdown').find(l => l.view.file?.path === nota.path);
    if (hoja) this.app.workspace.revealLeaf(hoja);
    else await this.app.workspace.getLeaf('split').openFile(nota);
  }
};

module.exports.ponerPropiedad = ponerPropiedad;
