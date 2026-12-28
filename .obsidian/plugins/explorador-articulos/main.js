// Explorador de artículos: carpetas del vault con los datos de cada artículo bajo el nombre del archivo.
// Los datos salen de la ficha del PDF (propiedad `pdf`) y del apunte de artículo, si existe. Lo único que
// escribe fuera de su propio data.json es el seguimiento de lectura, cuando el usuario pulsa «Leído hoy» (en la ficha:
// estado_lectura, fecha_ultima_revision y n_revisiones) o «Apunte estudiado hoy» (en el apunte: fecha_ultima_revision),
// con el significado del Vocabulario de propiedades (*Seguimiento de lectura*). Sin módulos de Node, para que funcione también en Obsidian móvil.
const { Plugin, ItemView, Modal, PluginSettingTab, Setting, TFile, TFolder, Menu, MarkdownRenderer, Notice, Keymap, Platform,
  setIcon, debounce } = require("obsidian");

const VISTA = "explorador-articulos";
const VISTA_DETALLE = "explorador-articulos-detalle";
const ANCHO = 760;          // desde este ancho se ven carpetas y contenido a la vez (igual en styles.css)
const LOTE = 60;             // elementos que se dibujan de una vez; el resto, al llegar al final
const FICHAS = "Adjuntos/Fichas de PDF";

const CAMPOS = {
  lectura: "Última lectura y estudio del apunte", autor: "Primer autor", año: "Año", revista: "Revista", tipo: "Tipo de estudio o documento", citas: "Citas",
  percentil: "Percentil de citas", acceso: "Acceso abierto", tema: "Tema (OpenAlex)", doi: "DOI", tamaño: "Tamaño del archivo",
};
const ORDENES = {
  "año-desc": "Año, más nuevo primero", "año-asc": "Año, más antiguo primero", nombre: "Nombre del archivo",
  autor: "Primer autor", citas: "Más citados", modificado: "Modificado recientemente",
  repaso: "Por repasar: lo leído hace más tiempo primero",
};
const AJUSTES = {
  vista: "lista", tamaño: 2, orden: "año-desc", encabezado: "archivo", campos: ["lectura", "autor", "año", "revista", "tipo", "citas"],
  resumen: true, lineas: 3, archivos: "pdf-notas", subcarpetas: false, juntar: true, clic: "detalle", excluidas: "00 Sistema, Adjuntos",
  fichas: FICHAS, enPanel: false,       // enPanel: ya se llevó al panel izquierdo
};

// ---------- funciones puras ----------
const clave = (ruta) => ruta.normalize("NFC").toLowerCase();
const lleno = (v) => v !== undefined && v !== null && v !== "" && !(Array.isArray(v) && !v.length);
const comoLista = (v) => (Array.isArray(v) ? v.flat(3) : [v]).filter(lleno);

// Destino de un enlace escrito en una propiedad: «[[ruta|alias]]», «ruta» o la lista anidada de un enlace sin comillas.
function destino(v) {
  const s = comoLista(v)[0];
  if (typeof s !== "string") return "";
  const m = /^\s*!?\[\[([\s\S]*?)\]\]\s*$/.exec(s);
  return (m ? m[1] : s).split("|")[0].split("#")[0].trim();
}

// Texto legible de una propiedad: enlaces por su alias o nombre, sin escapes de Markdown.
function texto(v) {
  return comoLista(v).map((x) => String(x)
    .replace(/\[\[([^\]|]*?)(?:\|([^\]]*))?\]\]/g, (_, r, a) => a || r.split("/").pop())
    .replace(/\\([$#*_~|<>])/g, "$1")).join(", ").trim();
}

function seccionAbstract(md) {
  const m = /^## Abstract[ \t]*\r?\n([\s\S]*?)(?=\r?\n## |(?![\s\S]))/m.exec(md);
  const abs = m ? m[1].trim() : "";
  return /^\*No disponible en [^\n]*\*$/.test(abs) ? "" : abs;    // aviso de las fichas cuyo abstract no se encontró
}

// De dónde salió la sección: «*Copiado del PDF, sección «Key points» (fecha)*» o la fuente oficial (PubMed, Europe PMC…).
function origenAbstract(abs) {
  const m = /^\*Copiado del PDF, sección «([^»]+)»/.exec(abs);
  return !m ? "Abstract" : /key (clinical )?points?|key messages|take-home|puntos clave/i.test(m[1]) ? "Puntos clave del PDF" : "Abstract del PDF";
}

// Abstract en una línea para la vista previa: sin la línea de procedencia («*PubMed, PMID …*») ni marcas.
function planoAbstract(abs) {
  return texto(abs.replace(/^\*[^*\n]+\*\s*\n/, "").replace(/\*\*/g, "").replace(/^[-*] /gm, "").replace(/\s+/g, " "));
}

function tamañoLegible(b) {
  return b >= 1048576 ? `${(b / 1048576).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(b / 1024))} KB`;
}

const TIPOS = { articulo: "artículo", guia: "guía", capitulo: "capítulo", boletin: "boletín", rct: "ensayo aleatorizado" };

// Une las propiedades de la ficha y del apunte. El apunte manda donde ambos tienen el dato: lo redactó el usuario.
function unir(ficha, apunte) {
  const de = (...ks) => { for (const o of [apunte, ficha]) for (const k of ks) if (o && lleno(o[k])) return o[k]; return ""; };
  const categoria = texto(ficha?.categoria || (apunte ? "articulo" : ""));
  return {
    titulo: texto(de("titulo")), autor: texto(de("primer_autor")), año: Number(de("año")) || "",
    revista: texto(de("revista_abrev", "revista")), tipo: TIPOS[texto(de("tipo_estudio"))] || texto(de("tipo_estudio")) || TIPOS[categoria] || categoria,
    citas: lleno(ficha?.citas_globales) ? Number(ficha.citas_globales) : lleno(apunte?.n_citas) ? Number(apunte.n_citas) : "",
    percentil: de("percentil_citas"), acceso: texto(de("acceso_abierto")), tema: texto(de("tema_openalex")),
    doi: texto(de("doi")), pmid: texto(de("pmid")), retractado: de("retractado") === true,
    descripcion: texto(apunte?.descripcion), conclusion: texto(de("conclusion_abstract", "conclusion")), claude: texto(ficha?.resumen_claude),
  };
}

const hoy = () => { const d = new Date(), n = (x) => String(x).padStart(2, "0"); return `${d.getFullYear()}-${n(d.getMonth() + 1)}-${n(d.getDate())}`; };
const comoFecha = (v) => (/^\d{4}-\d{2}-\d{2}/.exec(texto(v)) || [""])[0];
const fechaLegible = (f) => (f === hoy() ? "hoy" : `el ${f.split("-").reverse().join("-")}`);

// Cambia solo las líneas de esas propiedades y deja el resto de la nota byte a byte: los scripts del vault leen las
// fichas por su formato exacto y processFrontMatter reescribiría todo el bloque. null deja la propiedad vacía.
// Devuelve null si la nota no tiene un bloque de propiedades completo.
function ponerPropiedades(md, cambios) {
  const m = /^(---[ \t]*\r?\n)([\s\S]*?\r?\n)(---[ \t]*(?:\r?\n|$))/.exec(md);
  if (!m) return null;
  const fin = m[1].endsWith("\r\n") ? "\r\n" : "\n";
  let cuerpo = m[2];
  for (const [k, v] of Object.entries(cambios)) {
    const linea = v === null ? `${k}:` : `${k}: ${v}`, re = new RegExp(`^${k}:[^\\r\\n]*`, "m");
    cuerpo = re.test(cuerpo) ? cuerpo.replace(re, () => linea) : cuerpo + linea + fin;
  }
  return m[1] + cuerpo + m[3] + md.slice(m[0].length);
}

function comparar(orden) {
  const nombre = (a, b) => a.file.basename.localeCompare(b.file.basename, "es", { numeric: true });
  const vacioAlFinal = (f, signo) => (a, b) => {
    const x = f(a), y = f(b);
    if (!lleno(x) || !lleno(y)) return lleno(x) ? -1 : lleno(y) ? 1 : nombre(a, b);
    return signo * (typeof x === "number" ? x - y : x.localeCompare(y, "es")) || nombre(a, b);
  };
  return { "año-desc": vacioAlFinal((e) => e.d.año, -1), "año-asc": vacioAlFinal((e) => e.d.año, 1), nombre,
    autor: vacioAlFinal((e) => e.d.autor, 1), citas: vacioAlFinal((e) => e.d.citas, -1),
    repaso: vacioAlFinal((e) => [e.leido, e.estudiado].filter(Boolean).sort().pop(), 1),
    modificado: (a, b) => b.file.stat.mtime - a.file.stat.mtime }[orden] || nombre;
}

const sinTildes = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

// ---------- datos ----------
class Indice {
  constructor(app, ajustes) { this.app = app; this.ajustes = ajustes; this.sucio = true; }

  fm(file) { return this.app.metadataCache.getFileCache(file)?.frontmatter; }

  archivoDe(enlace, origen) {
    const ruta = destino(enlace);
    if (!ruta) return null;
    return this.app.vault.getFileByPath(ruta) || this.porClave.get(clave(ruta)) ||
      this.app.metadataCache.getFirstLinkpathDest(ruta, origen) || null;
  }

  asegurar() {
    if (!this.sucio) return;
    this.sucio = false;
    this.porClave = new Map(this.app.vault.getFiles().map((f) => [clave(f.path), f]));
    this.fichas = new Map();      // ruta del PDF -> ficha
    this.apuntes = new Map();     // ruta del PDF -> apunte de artículo
    this.pdfDe = new Map();       // ruta de la ficha o del apunte -> PDF
    this.entradas = new Map();
    this.cuentas = new Map();
    const dir = clave(this.ajustes().fichas) + "/";
    for (const f of this.app.vault.getMarkdownFiles()) {
      const fm = this.fm(f);
      if (!fm) continue;
      const esFicha = clave(f.path).startsWith(dir);
      if (!esFicha && fm.tipo !== "articulo") continue;
      const pdf = this.archivoDe(fm.pdf, f.path);
      if (!pdf) continue;
      const mapa = esFicha ? this.fichas : this.apuntes;
      // con dos fichas para el mismo PDF, gana la que no está marcada como duplicado
      if (!mapa.has(pdf.path) || (esFicha && lleno(this.fm(mapa.get(pdf.path))?.duplicado_de))) mapa.set(pdf.path, f);
      this.pdfDe.set(f.path, pdf);
    }
  }

  // Todo lo que se sabe de un archivo (PDF, ficha, apunte u otra nota).
  entrada(file) {
    this.asegurar();
    const previa = this.entradas.get(file.path);
    if (previa) return previa;
    const pdf = file.extension === "pdf" ? file : this.pdfDe.get(file.path) || null;
    const ficha = pdf ? this.fichas.get(pdf.path) || null : null;
    const fmFicha = ficha ? this.fm(ficha) : null;
    let apunte = pdf ? this.apuntes.get(pdf.path) || null : null;
    if (!apunte && ficha) {
      const a = this.archivoDe(fmFicha?.apunte, ficha.path);
      if (a && a.extension === "md") apunte = a;
    }
    if (!pdf && file.extension === "md" && this.fm(file)?.tipo === "articulo") apunte = file;
    const e = { file, pdf, ficha, apunte, d: unir(fmFicha, apunte ? this.fm(apunte) : null) };
    e.conDatos = !!(ficha || apunte);
    e.leido = comoFecha(fmFicha?.fecha_ultima_revision);
    e.veces = Number(fmFicha?.n_revisiones) || 0;
    e.estudiado = apunte ? comoFecha(this.fm(apunte)?.fecha_ultima_revision) : "";
    if (!e.conDatos && file.extension === "md") {     // otras notas: su propia descripción, si la tienen
      const fm = this.fm(file) || {};
      e.d.titulo = texto(fm.titulo);
      e.d.descripcion = texto(fm.descripcion);
    }
    e.busqueda = sinTildes([file.basename, apunte?.basename || "", e.d.titulo, e.d.autor, e.d.año, e.d.revista, e.d.tipo, e.d.tema, e.d.descripcion, e.d.conclusion, e.d.claude].join(" "));
    this.entradas.set(file.path, e);
    return e;
  }

  async abstract(e) {
    if (e.abstract === undefined) e.abstract = e.ficha ? seccionAbstract(await this.app.vault.cachedRead(e.ficha)) : "";
    return e.abstract;
  }

  // Lo más útil primero: descripción del apunte, conclusión del abstract, su comienzo o, si el PDF no trae ninguno,
  // el resumen que redactó Claude (`resumen_claude`), siempre rotulado como tal.
  async resumen(e) {
    if (e.d.descripcion) return { t: e.d.descripcion, de: "Tu apunte" };
    if (e.d.conclusion) return { t: e.d.conclusion, de: "Conclusión" };
    const abs = await this.abstract(e);
    if (abs) return { t: planoAbstract(abs).slice(0, 700), de: origenAbstract(abs) };
    return e.d.claude ? { t: e.d.claude, de: "Resumen de Claude" } : null;
  }

  oculta(ruta) {
    const c = clave(ruta);
    return this.ajustes().excluidas.split(",").map((x) => clave(x.trim())).some((x) => x && (c === x || c.startsWith(x + "/")));
  }

  sirve(f) {
    const a = this.ajustes().archivos;
    return a === "todo" || f.extension === "pdf" || (a === "pdf-notas" && f.extension === "md");
  }

  subcarpetas(dir) {
    return dir.children.filter((x) => x instanceof TFolder && !this.oculta(x.path))
      .sort((a, b) => a.name.localeCompare(b.name, "es", { numeric: true }));
  }

  archivos(dir, hondo) {
    const r = dir.children.filter((x) => x instanceof TFile && this.sirve(x));
    if (hondo) for (const s of this.subcarpetas(dir)) r.push(...this.archivos(s, true));
    return this.juntar(r);
  }

  // Quita los apuntes cuyo PDF está en la misma lista: van dentro del elemento del PDF.
  juntar(lista) {
    if (!this.ajustes().juntar) return lista;
    const dentro = new Set();
    for (const f of lista) {
      const a = f.extension === "pdf" ? this.entrada(f).apunte : null;
      if (a) dentro.add(a.path);
    }
    return dentro.size ? lista.filter((f) => !dentro.has(f.path)) : lista;
  }

  cuenta(dir) {
    this.asegurar();
    if (!this.cuentas.has(dir.path)) {
      this.cuentas.set(dir.path, this.archivos(dir, false).length +
        this.subcarpetas(dir).reduce((s, x) => s + this.cuenta(x), 0));
    }
    return this.cuentas.get(dir.path);
  }
}

// ---------- explorador ----------
class VistaExplorador extends ItemView {
  constructor(leaf, plugin) {
    super(leaf);
    this.plugin = plugin;
    this.carpeta = "/";
    this.pantalla = "carpetas";  // en el panel se ve una a la vez: «carpetas» o «contenido» de la elegida
    this.abiertas = new Set();
    this.consulta = "";
    this.version = 0;
    this.navigation = false;
  }

  getViewType() { return VISTA; }
  getDisplayText() { return "Explorador de artículos"; }
  getIcon() { return "library"; }
  getState() { return { carpeta: this.carpeta, pantalla: this.pantalla, abiertas: [...this.abiertas] }; }

  async setState(estado, r) {
    if (estado?.carpeta) this.carpeta = estado.carpeta;
    if (estado?.pantalla) this.pantalla = estado.pantalla;
    if (Array.isArray(estado?.abiertas)) this.abiertas = new Set(estado.abiertas);
    else this.desplegarHasta(this.dir());
    await super.setState(estado, r);
    if (this.cont) this.dibujar();
  }

  async onOpen() {
    const el = this.contentEl;
    el.empty();
    el.addClass("exart");
    const cabeza = el.createDiv({ cls: "exart-cabeza" });
    const volver = cabeza.createEl("button", { cls: "clickable-icon exart-boton exart-volver", attr: { "aria-label": "Volver a las carpetas" } });
    setIcon(volver, "chevron-left");
    volver.addEventListener("click", () => this.volver());
    setIcon(cabeza.createSpan({ cls: "exart-icono" }), "folder-open");
    this.titulo = cabeza.createDiv({ cls: "exart-cabeza-nombre" });
    const barra = el.createDiv({ cls: "exart-barra" });
    const boton = (icono, titulo, fn) => {
      const b = barra.createEl("button", { cls: "clickable-icon exart-boton", attr: { "aria-label": titulo } });
      setIcon(b, icono);
      b.addEventListener("click", fn);
      return b;
    };
    this.bSubir = boton("arrow-up", "Subir una carpeta", () => {
      const p = this.dir().parent;
      if (p) this.ir(p.path);
    });
    this.bSubir.addClass("exart-subir");
    this.buscador = barra.createEl("input", { cls: "exart-buscar", type: "search", placeholder: "Buscar" });
    // desde la pantalla de carpetas busca en todo el vault; al borrar la búsqueda vuelve a ella
    const buscar = debounce(() => {
      this.consulta = this.buscador.value.trim();
      if (this.consulta && this.angosto() && this.pantalla === "carpetas") {
        this.antes = this.carpeta;
        this.carpeta = "/";
        this.pantalla = "contenido";
        this.dibujar();
      } else if (!this.consulta && this.antes) this.volver();
      else this.dibujarContenido();
    }, 200, true);
    this.buscador.addEventListener("input", buscar);
    this.bVista = boton("layout-grid", "Cambiar entre lista y cuadros", () =>
      this.plugin.cambiar({ vista: this.plugin.ajustes.vista === "lista" ? "cuadros" : "lista" }));
    boton("arrow-up-down", "Ordenar", (ev) => {
      const m = new Menu();
      for (const [k, t] of Object.entries(ORDENES)) {
        m.addItem((i) => i.setTitle(t).setChecked(this.plugin.ajustes.orden === k).onClick(() => this.plugin.cambiar({ orden: k })));
      }
      m.showAtMouseEvent(ev);
    });
    boton("sliders-horizontal", "Qué mostrar y tamaño", () => new ModalAjustes(this.plugin).open());
    this.migas = el.createDiv({ cls: "exart-migas" });
    const cuerpo = el.createDiv({ cls: "exart-cuerpo" });
    this.arbol = cuerpo.createDiv({ cls: "exart-arbol" });
    this.cont = cuerpo.createDiv({ cls: "exart-contenido" });
    this.cont.addEventListener("keydown", (ev) => this.tecla(ev));
    this.dibujar();
  }

  async onClose() { this.observador?.disconnect(); }

  angosto() { return this.contentEl.clientWidth < ANCHO; }

  volver() {
    const buscaba = this.antes || this.consulta;
    if (this.antes) this.carpeta = this.antes;
    this.antes = null;
    this.pantalla = "carpetas";
    this.consulta = this.buscador.value = "";
    this.desplegarHasta(this.dir());
    if (buscaba) this.dibujar(); else this.dibujarArbol();     // sin búsqueda, el contenido no cambió
    this.arbol.querySelector(".exart-rama.sel")?.scrollIntoView({ block: "nearest" });
    this.app.workspace.requestSaveLayout();
  }

  // Deja a la vista una carpeta en el árbol: despliega las que la contienen.
  desplegarHasta(dir) { for (let d = dir.parent; d; d = d.parent) this.abiertas.add(d.path); }

  dir() {
    const d = this.carpeta === "/" ? null : this.app.vault.getFolderByPath(this.carpeta);
    if (!d) this.carpeta = "/";
    return d || this.app.vault.getRoot();
  }

  ir(ruta) {
    this.carpeta = ruta;
    this.antes = null;
    this.pantalla = "contenido";
    this.consulta = this.buscador.value = "";
    this.desplegarHasta(this.dir());
    if (!this.angosto()) this.abiertas.add(this.carpeta);
    this.cont.scrollTop = 0;
    this.dibujar();
    this.arbol.querySelector(".exart-rama.sel")?.scrollIntoView({ block: "nearest" });
    this.app.workspace.requestSaveLayout();
  }

  // Lleva a la carpeta de un archivo y lo deja seleccionado.
  revelar(file) {
    this.ir(file.parent?.path || "/");
    this.marcar(file.path);
    this.cont.querySelector(".exart-item.sel")?.scrollIntoView({ block: "center" });
  }

  dibujar() {
    if (!this.cont) return;
    this.plugin.indice.asegurar();
    const dir = this.dir();
    this.bSubir.disabled = !dir.parent;
    this.migas.empty();
    const cadena = [];
    for (let d = dir; d; d = d.parent) cadena.unshift(d);
    cadena.forEach((d, i) => {
      if (i) this.migas.createSpan({ cls: "exart-sep", text: "›" });
      const a = this.migas.createEl("button", { cls: "exart-miga", text: d.parent ? d.name : "Inicio" });
      a.addEventListener("click", () => this.ir(d.path));
    });
    this.migas.scrollLeft = this.migas.scrollWidth;
    this.dibujarArbol();
    this.dibujarContenido();
  }

  dibujarArbol() {
    this.contentEl.dataset.pantalla = this.pantalla;
    const alto = this.arbol.scrollTop;
    this.arbol.empty();
    this.rama(this.arbol, this.app.vault.getRoot(), 0);
    this.arbol.scrollTop = alto;
  }

  rama(el, dir, nivel) {
    const raiz = !dir.parent, ix = this.plugin.indice, subs = ix.subcarpetas(dir), abierta = raiz || this.abiertas.has(dir.path);
    const fila = el.createDiv({ cls: "exart-rama" + (dir.path === this.carpeta ? " sel" : ""), attr: { tabindex: "0" } });
    fila.style.paddingLeft = `${nivel * 14 + 4}px`;
    const alternar = () => {
      if (abierta) this.abiertas.delete(dir.path); else this.abiertas.add(dir.path);
      this.dibujar();
    };
    const flecha = fila.createSpan({ cls: "exart-flecha" });
    if (raiz) setIcon(flecha, "library");
    else if (subs.length) {
      setIcon(flecha, abierta ? "chevron-down" : "chevron-right");
      flecha.addEventListener("click", (ev) => { ev.stopPropagation(); alternar(); });
    }
    fila.createSpan({ cls: "exart-rama-nombre", text: raiz ? "Inicio" : dir.name });
    fila.createSpan({ cls: "exart-cuenta", text: String(ix.cuenta(dir)) });
    // en el panel el clic siempre abre la carpeta y la flecha la despliega; a lo ancho, otro clic sobre la elegida la pliega
    const entrar = () => { if (!this.angosto() && dir.path === this.carpeta && !this.consulta && !raiz && subs.length) alternar(); else this.ir(dir.path); };
    fila.addEventListener("click", entrar);
    fila.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); entrar(); } });
    if (abierta) for (const s of subs) this.rama(el, s, raiz ? 0 : nivel + 1);
  }

  dibujarContenido() {
    const yo = ++this.version, a = this.plugin.ajustes, ix = this.plugin.indice, dir = this.dir();
    const alto = this.cont.scrollTop;
    this.observador?.disconnect();
    this.cont.empty();
    this.cont.dataset.vista = a.vista;
    this.cont.dataset.tamaño = String(a.tamaño);
    this.cont.style.setProperty("--exart-lineas", String(a.lineas));
    setIcon(this.bVista, a.vista === "lista" ? "layout-grid" : "list");

    const palabras = sinTildes(this.consulta).split(/\s+/).filter(Boolean);
    this.titulo.setText(palabras.length ? `Buscar en ${dir.parent ? dir.name : "todo el vault"}` : dir.parent ? dir.name : "Inicio");
    const subs = palabras.length ? [] : ix.subcarpetas(dir);
    if (subs.length) {
      const cj = this.cont.createDiv({ cls: "exart-carpetas" });
      for (const s of subs) {
        const f = cj.createEl("button", { cls: "exart-carpeta" });
        setIcon(f.createSpan({ cls: "exart-icono" }), "folder");
        f.createSpan({ cls: "exart-rama-nombre", text: s.name });
        f.createSpan({ cls: "exart-cuenta", text: String(ix.cuenta(s)) });
        f.addEventListener("click", () => this.ir(s.path));
      }
    }
    const hondo = a.subcarpetas || palabras.length > 0;
    this.lista = ix.archivos(dir, hondo).map((f) => ix.entrada(f))
      .filter((e) => palabras.every((p) => e.busqueda.includes(p))).sort(comparar(a.orden));
    if (!this.lista.length) {
      this.cont.createDiv({ cls: "exart-vacio" + (subs.length ? " exart-solo-ancho" : ""), text: palabras.length ? `Nada coincide con «${this.consulta}» en esta carpeta ni en sus subcarpetas.`
        : subs.length ? "Los archivos están en las subcarpetas." : "Esta carpeta no tiene archivos del tipo elegido." });
      return;
    }
    const n = this.lista.length;
    this.cont.createDiv({ cls: "exart-total", text: `${n} ${n === 1 ? "archivo" : "archivos"}${palabras.length ? " encontrados" : ""}` });
    const items = this.cont.createDiv({ cls: "exart-items" });
    const fin = this.cont.createDiv({ cls: "exart-fin" });
    let i = 0;
    this.resumenes = [];
    const lote = () => {
      if (yo !== this.version) return;
      for (const tope = Math.min(i + LOTE, n); i < tope; i++) this.item(items, this.lista[i], hondo, yo);
      if (i >= n) this.observador?.disconnect();
    };
    lote();
    this.cont.scrollTop = alto;
    // los resúmenes llegan después y alargan la lista: el desplazamiento anterior se repone entonces
    if (alto) Promise.all(this.resumenes).then(() => { if (yo === this.version) this.cont.scrollTop = alto; });
    if (i < n) {
      // Al dibujar un lote el final se aleja; se vuelve a observar para que avise de nuevo si aún queda a la vista.
      this.observador = new IntersectionObserver((v) => {
        if (!v.some((x) => x.isIntersecting)) return;
        lote();
        if (i < n) { this.observador.unobserve(fin); this.observador.observe(fin); }
      }, { root: this.cont, rootMargin: "600px" });
      this.observador.observe(fin);
    }
  }

  item(cont, e, conRuta, yo) {
    const a = this.plugin.ajustes, { file, d } = e;
    const el = cont.createDiv({ cls: "exart-item" + (this.plugin.sel === file.path ? " sel" : ""), attr: { tabindex: "0" } });
    el.dataset.ruta = file.path;
    const cab = el.createDiv({ cls: "exart-cab" });
    setIcon(cab.createSpan({ cls: "exart-icono" }), file.extension === "pdf" ? "file-text" : file.extension === "md" ? "notebook-pen" : "file");
    const porTitulo = a.encabezado === "titulo" && d.titulo;
    const nombre = cab.createDiv({ cls: "exart-nombre" });
    // los nombres «2021_NEJM_Neuman_…» solo se parten después de cada guion bajo
    (porTitulo ? d.titulo : file.basename).split(/(?<=_)/).forEach((t, i) => { if (i) nombre.createEl("wbr"); nombre.appendText(t); });
    const abrir = cab.createEl("button", { cls: "clickable-icon exart-abrir", attr: { "aria-label": "Abrir archivo" } });
    setIcon(abrir, "external-link");
    abrir.addEventListener("click", (ev) => { ev.stopPropagation(); this.plugin.abrirArchivo(file, ev, this.leaf); });

    const meta = el.createDiv({ cls: "exart-meta" });
    if (d.retractado) meta.createSpan({ cls: "exart-chip alerta", text: "Retractado" });
    for (const k of a.campos) {
      const t = this.campo(k, e);
      if (t) meta.createSpan({ cls: `exart-dato exart-${k === "año" ? "anio" : k === "tamaño" ? "peso" : k}`, text: t });
    }
    if (e.apunte && e.apunte !== file) {
      const b = meta.createEl("button", { cls: "exart-chip", text: "Abrir apunte" });
      b.addEventListener("click", (ev) => { ev.stopPropagation(); this.plugin.abrirArchivo(e.apunte, ev, this.leaf); });
      b.addEventListener("dblclick", (ev) => ev.stopPropagation());
    }
    if (file.extension === "pdf" && !e.ficha) meta.createSpan({ cls: "exart-chip suave", text: "Sin ficha" });
    if (!meta.childElementCount) meta.remove();
    if (conRuta && file.parent && file.parent.path !== this.carpeta) el.createDiv({ cls: "exart-ruta", text: file.parent.path });
    if (a.resumen) {
      const r = el.createDiv({ cls: "exart-resumen" });
      this.resumenes.push(this.plugin.indice.resumen(e).then((x) => {
        if (yo !== this.version) return;
        if (!x) { r.remove(); return; }
        r.createSpan({ cls: "exart-origen", text: x.de });
        r.appendText(x.t);
      }).catch(() => r.remove()));
    }
    el.addEventListener("click", (ev) => {
      if (a.clic === "abrir" || Keymap.isModEvent(ev)) this.plugin.abrirArchivo(file, ev, this.leaf);
      else this.plugin.seleccionar(file);
    });
    el.addEventListener("dblclick", (ev) => { if (a.clic !== "abrir") this.plugin.abrirArchivo(file, ev, this.leaf); });
    el.addEventListener("contextmenu", (ev) => {
      ev.preventDefault();
      const m = new Menu();
      m.addItem((i) => i.setTitle("Abrir en otra pestaña").setIcon("file-plus").onClick(() => this.app.workspace.getLeaf("tab").openFile(file)));
      if (e.ficha) m.addItem((i) => i.setTitle("Abrir ficha").setIcon("id-card").onClick(() => this.app.workspace.getLeaf("tab").openFile(e.ficha)));
      if (e.apunte && e.apunte !== file) m.addItem((i) => i.setTitle("Abrir apunte").setIcon("notebook-pen").onClick(() => this.app.workspace.getLeaf("tab").openFile(e.apunte)));
      m.addSeparator();
      this.app.workspace.trigger("file-menu", m, file, VISTA, this.leaf);
      m.showAtMouseEvent(ev);
    });
  }

  campo(k, e) {
    const { d, file } = e;
    if (k === "lectura") {
      return [e.leido && `Leído ${fechaLegible(e.leido)}`, e.estudiado && `Apunte estudiado ${fechaLegible(e.estudiado)}`].filter(Boolean).join(" · ");
    }
    if (k === "tamaño") return tamañoLegible(file.stat.size);
    const v = d[k];
    if (!lleno(v)) return "";
    if (k === "citas") return `${v.toLocaleString("es-CL")} ${v === 1 ? "cita" : "citas"}`;
    if (k === "percentil") return `percentil ${String(v).replace(".", ",")}`;
    if (k === "acceso") return v === "closed" ? "acceso cerrado" : `acceso ${v}`;
    return String(v);
  }

  tecla(ev) {
    const el = ev.target;                       // los botones de dentro atienden sus propias teclas
    if (!el.classList.contains("exart-item")) return;
    const file = this.app.vault.getFileByPath(el.dataset.ruta);
    if (!file) return;
    if (ev.key === "Enter") this.plugin.abrirArchivo(file, ev, this.leaf);
    else if (ev.key === " ") this.plugin.seleccionar(file);
    else if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
      const otro = ev.key === "ArrowDown" ? el.nextElementSibling : el.previousElementSibling;
      if (otro) otro.focus();
    } else return;
    ev.preventDefault();
  }

  marcar(ruta) {
    if (!this.cont) return;
    for (const x of this.cont.querySelectorAll(".exart-item")) x.classList.toggle("sel", x.dataset.ruta === ruta);
  }
}

// ---------- detalle ----------
const firmaLectura = (e) => [e.leido, e.veces, e.estudiado].join("|");

class VistaDetalle extends ItemView {
  constructor(leaf, plugin) { super(leaf); this.plugin = plugin; this.file = null; this.version = 0; this.navigation = false; }

  getViewType() { return VISTA_DETALLE; }
  getDisplayText() { return "Detalle del artículo"; }
  getIcon() { return "scroll-text"; }

  async onOpen() {
    this.contentEl.addClass("exart-detalle");
    this.registerEvent(this.app.workspace.on("file-open", (f) => {
      if (f && f.path !== this.file?.path && this.plugin.indice.entrada(f).conDatos) this.mostrar(f);
    }));
    const activo = this.app.workspace.getActiveFile();
    await this.mostrar(this.app.vault.getFileByPath(this.plugin.sel || "") || activo);
  }

  async mostrar(file) {
    const yo = ++this.version, el = this.contentEl, ix = this.plugin.indice;
    this.file = file;
    el.empty();
    if (!file) { el.createDiv({ cls: "exart-vacio", text: "Elige un archivo en el explorador de artículos." }); return; }
    const e = ix.entrada(file), d = e.d;
    el.createEl("h3", { cls: "exart-titulo", text: d.titulo || file.basename });
    if (d.retractado) el.createDiv({ cls: "exart-chip alerta", text: "Artículo retractado" });
    const linea = [d.autor, d.año, d.revista].filter(lleno).join(" · ");
    if (linea) el.createDiv({ cls: "exart-linea", text: linea });

    const bs = el.createDiv({ cls: "exart-botones" });
    const boton = (t, icono, fn, principal) => {
      const b = bs.createEl("button", { cls: principal ? "mod-cta" : "" });
      setIcon(b.createSpan({ cls: "exart-icono" }), icono);
      b.createSpan({ text: t });
      b.addEventListener("click", fn);
    };
    if (e.pdf) boton("PDF", "file-text", (ev) => this.plugin.abrirArchivo(e.pdf, ev), true);
    if (e.apunte) boton("Apunte", "notebook-pen", (ev) => this.plugin.abrirArchivo(e.apunte, ev), !e.pdf);
    if (e.ficha) boton("Ficha", "id-card", (ev) => this.plugin.abrirArchivo(e.ficha, ev));
    if (!e.pdf && !e.apunte) boton("Abrir", "file", (ev) => this.plugin.abrirArchivo(file, ev), true);
    boton("En su carpeta", "folder-open", () => this.plugin.revelar(e.pdf || file));

    this.lectura(el.createDiv({ cls: "exart-seguimiento" }), e);

    if (d.descripcion) this.bloque(el, "Resumen de tu apunte").createEl("p", { text: d.descripcion });
    if (d.conclusion) this.bloque(el, "Conclusión").createEl("p", { text: d.conclusion });
    const abs = e.ficha ? await ix.abstract(e) : "";
    if (yo !== this.version) return;
    if (abs) await MarkdownRenderer.render(this.app, abs, this.bloque(el, origenAbstract(abs)), e.ficha.path, this);
    if (yo !== this.version) return;
    if (d.claude) this.bloque(el, "Resumen de Claude").createEl("p", { text: d.claude });
    if (!abs && !d.claude && e.pdf) {
      el.createDiv({ cls: "exart-vacio", text: e.ficha ? "La ficha de este PDF no tiene abstract." : "Este PDF no tiene ficha, por eso no hay datos ni abstract." });
    }

    const datos = this.bloque(el, "Datos del artículo").createDiv({ cls: "exart-tabla" });
    const fila = (k, v, url) => {
      if (!lleno(v)) return;
      datos.createDiv({ cls: "exart-k", text: k });
      const c = datos.createDiv({ cls: "exart-v" });
      if (url) c.createEl("a", { cls: "external-link", text: String(v), href: url }); else c.setText(String(v));
    };
    const fa = e.apunte ? ix.fm(e.apunte) : null;
    fila("Tipo", d.tipo);
    fila("Autores", texto(fa?.autores));
    fila("Población", texto(fa?.poblacion));
    fila("Intervención", texto(fa?.intervencion));
    fila("Comparador", texto(fa?.comparador));
    fila("Desenlace primario", texto(fa?.desenlace_primario));
    fila("Resultado primario", texto(fa?.resultado_primario));
    fila("Pacientes", fa?.n_pacientes);
    fila("Citas", lleno(d.citas) ? d.citas.toLocaleString("es-CL") : "");
    fila("Percentil de citas", String(d.percentil).replace(".", ","));
    fila("Tema", d.tema);
    fila("Acceso abierto", d.acceso);
    fila("DOI", d.doi, `https://doi.org/${encodeURI(d.doi)}`);
    fila("PMID", d.pmid, `https://pubmed.ncbi.nlm.nih.gov/${encodeURIComponent(d.pmid)}/`);
    fila("Archivo", file.name);
    fila("Carpeta", file.parent?.path);
    fila("Tamaño", tamañoLegible(file.stat.size));
  }

  // Seguimiento de lectura: el del artículo va en la ficha y el del apunte, en el apunte.
  lectura(el, e) {
    this.firma = firmaLectura(e);
    const fila = (nota, fecha, si, no, accion) => {
      const f = el.createDiv({ cls: "exart-seguimiento-fila" });
      f.createSpan({ text: fecha ? si : no });
      const boton = (t, fn) => {
        const b = f.createEl("button", { text: t });
        b.addEventListener("click", async () => { b.disabled = true; if (!(await fn())) b.disabled = false; });
      };
      if (fecha !== hoy()) boton(accion, () => this.plugin.marcarHoy(e, nota));
      else if (this.plugin.previos.has(nota.path)) boton("Deshacer", () => this.plugin.deshacer(nota));
    };
    if (e.ficha) {
      const veces = e.veces > 1 ? ` (${e.veces} veces)` : "";
      fila(e.ficha, e.leido, `Leído ${fechaLegible(e.leido)}${veces}`, "Artículo sin leer", "Leído hoy");
    }
    if (e.apunte) fila(e.apunte, e.estudiado, `Apunte estudiado ${fechaLegible(e.estudiado)}`, "Apunte sin estudiar", "Apunte estudiado hoy");
  }

  // Tras un cambio en el vault, vuelve a dibujar solo si cambió el seguimiento de lectura.
  async actualizar() {
    if (!this.file || !this.app.vault.getFileByPath(this.file.path)) return;
    if (firmaLectura(this.plugin.indice.entrada(this.file)) === this.firma) return;
    const alto = this.contentEl.scrollTop;
    await this.mostrar(this.file);
    this.contentEl.scrollTop = alto;
  }

  bloque(el, titulo) {
    const s = el.createEl("details", { cls: "exart-bloque", attr: { open: "" } });
    s.createEl("summary", { text: titulo });
    return s.createDiv();
  }
}

// ---------- ajustes ----------
// Los mismos controles sirven para la ventana del explorador y para los ajustes del plugin.
function controles(el, plugin) {
  const a = plugin.ajustes;
  const lista = (nombre, k, ops, desc) => new Setting(el).setName(nombre).setDesc(desc || "")
    .addDropdown((x) => x.addOptions(ops).setValue(a[k]).onChange((v) => plugin.cambiar({ [k]: v })));
  const barra = (nombre, k, min, max) => new Setting(el).setName(nombre)
    .addSlider((x) => x.setLimits(min, max, 1).setValue(a[k]).onChange((v) => plugin.cambiar({ [k]: v })));
  const interruptor = (nombre, k, desc) => new Setting(el).setName(nombre).setDesc(desc || "")
    .addToggle((x) => x.setValue(a[k]).onChange((v) => plugin.cambiar({ [k]: v })));

  lista("Vista", "vista", { lista: "Lista", cuadros: "Cuadros" });
  barra("Tamaño", "tamaño", 1, 4);
  lista("Encabezado", "encabezado", { archivo: "Nombre del archivo", titulo: "Título del artículo" });
  interruptor("Mostrar resumen", "resumen", "El de tu apunte; si no hay, la conclusión; si tampoco, el comienzo del abstract o el resumen de Claude.");
  barra("Líneas del resumen", "lineas", 1, 10);
  new Setting(el).setName("Datos bajo el nombre").setHeading();
  for (const [k, t] of Object.entries(CAMPOS)) {
    new Setting(el).setName(t).addToggle((x) => x.setValue(a.campos.includes(k)).onChange((v) =>
      plugin.cambiar({ campos: Object.keys(CAMPOS).filter((c) => (c === k ? v : plugin.ajustes.campos.includes(c))) })));
  }
  new Setting(el).setName("Carpetas y archivos").setHeading();
  lista("Archivos", "archivos", { pdf: "Solo PDF", "pdf-notas": "PDF y notas", todo: "Todos" });
  interruptor("Incluir subcarpetas", "subcarpetas", "Muestra juntos los archivos de la carpeta y de sus subcarpetas.");
  interruptor("Juntar el PDF y su apunte", "juntar", "Un solo elemento cuando están en la misma lista.");
  lista("Al hacer clic", "clic", { detalle: "Ver el detalle", abrir: "Abrir el archivo" }, "Con «Ver el detalle», el doble clic abre el archivo.");
}

class ModalAjustes extends Modal {
  constructor(plugin) { super(plugin.app); this.plugin = plugin; }
  onOpen() { this.titleEl.setText("Qué mostrar"); controles(this.contentEl, this.plugin); }
  onClose() { this.contentEl.empty(); }
}

class PestañaAjustes extends PluginSettingTab {
  constructor(app, plugin) { super(app, plugin); this.plugin = plugin; }
  display() {
    const el = this.containerEl;
    el.empty();
    controles(el, this.plugin);
    const campo = (nombre, k, desc) => new Setting(el).setName(nombre).setDesc(desc)
      .addText((x) => x.setValue(this.plugin.ajustes[k]).onChange((v) => this.plugin.cambiar({ [k]: v.trim() })));
    campo("Carpetas ocultas", "excluidas", "Separadas por comas.");
    campo("Carpeta de las fichas", "fichas", "Donde están las fichas de PDF.");
  }
}

// ---------- plugin ----------
module.exports = class ExploradorArticulos extends Plugin {
  async onload() {
    this.ajustes = Object.assign({}, AJUSTES, await this.loadData());
    this.sel = null;
    this.previos = new Map();      // nota marcada hoy -> valores anteriores, para deshacer mientras Obsidian siga abierto
    this.indice = new Indice(this.app, () => this.ajustes);
    this.guardar = debounce(() => this.saveData(this.ajustes), 500, true);
    this.registerView(VISTA, (leaf) => new VistaExplorador(leaf, this));
    this.registerView(VISTA_DETALLE, (leaf) => new VistaDetalle(leaf, this));
    this.addRibbonIcon("library", "Explorador de artículos", () => this.abrirExplorador());
    this.addCommand({ id: "abrir", name: "Mostrar en el panel izquierdo", callback: () => this.abrirExplorador() });
    this.addCommand({ id: "detalle", name: "Mostrar el detalle del artículo", callback: () => this.abrirDetalle(this.app.workspace.getActiveFile(), true) });
    this.addSettingTab(new PestañaAjustes(this.app, this));

    this.refrescar = debounce(() => {
      this.indice.sucio = true;
      for (const v of this.vistas(VISTA)) v.dibujar();
      for (const v of this.vistas(VISTA_DETALLE)) v.actualizar();
    }, 800, true);
    this.app.workspace.onLayoutReady(() => {
      const { vault, metadataCache } = this.app;
      for (const ev of ["create", "delete", "rename"]) this.registerEvent(vault.on(ev, this.refrescar));
      this.registerEvent(metadataCache.on("changed", this.refrescar));
      this.registerEvent(metadataCache.on("resolved", () => { if (!this.listo) { this.listo = true; this.refrescar(); } }));
      this.refrescar();
      if (!this.ajustes.enPanel) this.llevarAlPanel();
    });
  }

  // Una sola vez: cierra las pestañas centrales que dejaron las versiones anteriores y abre el explorador en el panel izquierdo.
  async llevarAlPanel() {
    const { workspace } = this.app;
    const centrales = workspace.getLeavesOfType(VISTA).filter((l) => l.getRoot() !== workspace.leftSplit);
    const carpeta = centrales[0]?.getViewState?.().state?.carpeta;
    for (const l of centrales) l.detach();
    await this.abrirExplorador(carpeta);
    this.cambiar({ enPanel: true });
  }

  vistas(tipo) {
    // una pestaña que Obsidian aún no carga (diferida) no tiene la vista real
    return this.app.workspace.getLeavesOfType(tipo).map((l) => l.view).filter((v) => v instanceof VistaExplorador || v instanceof VistaDetalle);
  }

  cambiar(cambios) {
    Object.assign(this.ajustes, cambios);
    this.guardar();
    if ("archivos" in cambios || "juntar" in cambios || "excluidas" in cambios || "fichas" in cambios) this.indice.sucio = true;
    for (const v of this.vistas(VISTA)) v.dibujar();
  }

  async abrirExplorador(carpeta) {
    const { workspace } = this.app, hojas = workspace.getLeavesOfType(VISTA);
    let leaf = hojas.find((l) => l.getRoot() === workspace.leftSplit) || hojas[0];
    if (!leaf) {
      leaf = workspace.getLeftLeaf(false);
      const ruta = carpeta || workspace.getActiveFile()?.parent?.path || "/";       // una carpeta oculta se vería vacía
      await leaf.setViewState({ type: VISTA, active: true, state: { carpeta: this.indice.oculta(ruta) ? "/" : ruta } });
    }
    await workspace.revealLeaf(leaf);
    return leaf;
  }

  async abrirDetalle(file, mostrar) {
    const { workspace } = this.app;
    let leaf = workspace.getLeavesOfType(VISTA_DETALLE)[0];
    if (!leaf) {
      leaf = workspace.getRightLeaf(false);
      await leaf.setViewState({ type: VISTA_DETALLE, active: false });
      mostrar = true;
    }
    if (mostrar || Platform.isMobile || workspace.rightSplit?.collapsed) await workspace.revealLeaf(leaf);
    await leaf.loadIfDeferred?.();
    if (file && leaf.view instanceof VistaDetalle) await leaf.view.mostrar(file);
  }

  async seleccionar(file) {
    this.sel = file.path;
    for (const v of this.vistas(VISTA)) v.marcar(file.path);
    if (Platform.isMobile) this.app.workspace.leftSplit?.collapse?.();
    await this.abrirDetalle(file);
  }

  // Se abre en el área central. Si el explorador se arrastró allí, en otra pestaña, para no perderlo.
  abrirArchivo(file, ev, leaf) {
    const { workspace } = this.app, mod = Keymap.isModEvent(ev);
    const enPestaña = leaf ? leaf.getRoot() === workspace.rootSplit : workspace.getMostRecentLeaf(workspace.rootSplit)?.view instanceof VistaExplorador;
    if (Platform.isMobile) for (const lado of [workspace.leftSplit, workspace.rightSplit]) lado?.collapse?.();   // en el teléfono el panel tapa el archivo
    return workspace.getLeaf(mod || (enPestaña ? "tab" : false)).openFile(file);
  }

  // Escribe las propiedades en la nota y devuelve si pudo.
  async escribir(nota, cambios) {
    let ok = false;
    try {
      await this.app.vault.process(nota, (md) => {
        const nuevo = ponerPropiedades(md, cambios);
        ok = nuevo !== null;
        return ok ? nuevo : md;
      });
    } catch (e) { ok = false; console.error("Explorador de artículos:", e); }
    if (!ok) new Notice(`No se pudo anotar la lectura en «${nota.basename}».`);
    return ok;
  }

  async marcarHoy(e, nota) {
    // se leen de la nota al momento de pulsar: el índice puede llevar menos de un segundo de atraso
    const fm = this.indice.fm(nota) || {}, valor = (k) => (lleno(fm[k]) ? texto(fm[k]) : null);
    if (comoFecha(fm.fecha_ultima_revision) === hoy()) return false;
    const previo = { fecha_ultima_revision: valor("fecha_ultima_revision") }, cambios = { fecha_ultima_revision: hoy() };
    if (nota === e.ficha) {
      previo.estado_lectura = valor("estado_lectura");
      previo.n_revisiones = valor("n_revisiones");
      cambios.n_revisiones = (Number(fm.n_revisiones) || 0) + 1;
      if (!["leído", "revisado"].includes(previo.estado_lectura)) cambios.estado_lectura = "leído";
    }
    if (!(await this.escribir(nota, cambios))) return false;
    this.previos.set(nota.path, previo);
    return true;
  }

  async deshacer(nota) {
    if (!(await this.escribir(nota, this.previos.get(nota.path)))) return false;
    this.previos.delete(nota.path);
    return true;
  }

  async revelar(file) {
    this.sel = file.path;
    const leaf = await this.abrirExplorador();
    await leaf.loadIfDeferred?.();
    if (leaf.view instanceof VistaExplorador) leaf.view.revelar(file);
  }
};
Object.assign(module.exports, { puro: { ponerPropiedades, hoy, clave, destino, texto, seccionAbstract, planoAbstract, unir, comparar, tamañoLegible }, Indice });
