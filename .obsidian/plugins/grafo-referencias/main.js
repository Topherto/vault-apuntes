// Grafo de referencias: el artículo de una ficha, apunte o PDF y sus referencias, desde la caché de OpenAlex que
// escribe referencias_fichas.py (00 Sistema/Datos/OpenAlex/obras.json). Cada nodo es un artículo y cada arista va
// del que cita al citado. Lo que el plugin consulta a OpenAlex al expandir (niveles, doble clic, «citado por») lo
// guarda en obras-grafo.json, para no escribir sobre el archivo del script. JavaScript plano, sin compilar;
// documentado en 00 Sistema/Scripts/Scripts.md.
const { Plugin, ItemView, Modal, FuzzySuggestModal, TFolder, Menu, Notice, MarkdownRenderer, requestUrl } = require("obsidian");

const VISTA = "grafo-referencias";
const VISTA_ART = "articulo-referencias";   // panel lateral del artículo activo
const VISTA_BUSCADOR = "buscador-pubmed";   // buscador PubMed en la barra lateral
const CACHE = "00 Sistema/Datos/OpenAlex/obras.json";
const CACHE_PLUGIN = "00 Sistema/Datos/OpenAlex/obras-grafo.json";
const ABSTRACTS = "00 Sistema/Datos/OpenAlex/abstracts.json";
const REL = "00 Sistema/Datos/PubMed/relaciones.json";          // relaciones_fichas.py
const REL_PLUGIN = "00 Sistema/Datos/PubMed/relaciones-grafo.json";   // lo consultado por el plugin
const REC_PLUGIN = "00 Sistema/Datos/PubMed/recomendados-grafo.json";   // similares, revisiones y citado por (elink)
const RES_PLUGIN = "00 Sistema/Datos/PubMed/resumenes-grafo.json";     // esummary de los artículos mostrados
const LISTA = "00 Sistema/Datos/PubMed/lista.json";                    // lista de lectura (por agregar al vault)
const LISTA_RIS = "00 Sistema/Datos/PubMed/lista-de-lectura.ris";     // su exportación para Zotero
const BUSQUEDAS = "00 Sistema/Datos/PubMed/busquedas.json";            // búsquedas guardadas, con su aviso de novedades
let ZOTERO_RAIZ = "Apuntes";                                         // zotero.coleccion_raiz de «00 Sistema/config.json» (se lee en onload)
let ZOTERO_COLECCION = ZOTERO_RAIZ + "/Lista de lectura";            // colección de Zotero que recibe la lista (se crea si falta)
const ZOTERO_PING = "http://127.0.0.1:23119/connector/ping";           // Zotero abierto, con la conexión local activa
const REC_VIGENCIA = 30;   // días antes de volver a pedir los recomendados
const EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/";
const EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?";
const AGREGAR = "00 Sistema/Scripts/agregar_articulo.py";
const FICHAS = "Adjuntos/Fichas de PDF/";
const SCRIPT = "00 Sistema/Scripts/referencias_fichas.py";
const OA = "https://api.openalex.org/";
// mismos campos que referencias_fichas.py
const METRICAS = "primary_location,cited_by_count,fwci,citation_normalized_percentile,primary_topic,type,open_access,is_retracted";
const CAMPOS_ART = "id,doi,ids,title,publication_year,authorships,referenced_works_count,referenced_works," + METRICAS;
const CAMPOS_REF = "id,doi,ids,title,publication_year,authorships," + METRICAS;
const GRUPO = /\b(?:the|members?|group|committee|force|collaborat\w*|investigators?|consortium|society|authors?|writing|panel|association|working|study|trial|network|council|board)\b/i;

const AJUSTES = {
  tamaño: "global",        // vault · grafo · global · fwci · igual
  color: "vault",          // vault · año
  colorDesde: "#f4a259",   // años más antiguos
  colorHasta: "#3d5a80",   // años más recientes
  escalaAño: "percentil",  // lineal · percentil
  nodos: "todos",          // todos · vault
  niveles: 1,
  umbral: 3,               // nivel 2 o más: sin ficha, solo si lo citan al menos N nodos del grafo
  citadoPor: false,
  maxCitadoPor: 50,
  maxNodos: 300,
  faltantes: "vault",      // vault · grafo
  resaltarFaltantes: false,
};

// --- datos: caché de OpenAlex, consultas y cruce con las fichas del vault -----------------------------------------
class Datos {
  constructor(app) {
    this.app = app;
    this.obras = {};
    this.extra = {};       // lo consultado por el plugin (obras-grafo.json)
    this.porDoi = new Map();
    this.porPmid = new Map();
    this.fichas = { ow: new Map(), doi: new Map(), pmid: new Map(), pdf: new Map() };
    this.citasVault = new Map();
    this.abstracts = new Map();
    this.sucio = false;
  }

  // Primera carga, compartida por el plugin y las vistas que se restauran al abrir Obsidian (una sola lectura)
  asegurar() {
    if (!this._carga) this._carga = this.cargar();
    return this._carga;
  }

  async cargar() {
    const a = this.app.vault.adapter, leer = async (p) => ((await a.exists(p)) ? JSON.parse(await a.read(p)) : {});
    const principal = await leer(CACHE);
    this.extra = await leer(CACHE_PLUGIN);
    this.obras = {};
    for (const [w, n] of Object.entries(this.extra)) this.obras[w] = n;
    for (const [w, n] of Object.entries(principal)) this.obras[w] = this.obras[w] ? { ...this.obras[w], ...n } : n;
    this.porDoi.clear();
    this.porPmid.clear();
    for (const [w, n] of Object.entries(this.obras)) this.indexar(w, n);
    this.indexarFichas();
  }

  indexar(w, n) {
    if (n.doi && !this.porDoi.has(n.doi)) this.porDoi.set(n.doi, w);
    if (n.pmid && !this.porPmid.has(n.pmid)) this.porPmid.set(n.pmid, w);
  }

  // Si un artículo tiene varias fichas (copias del PDF), gana la de nombre normalizado (Año_…), como en
  // referencias_fichas.py; el PMID de una ficha vale solo si su DOI no lo contradice.
  indexarFichas() {
    const f = { ow: new Map(), doi: new Map(), pmid: new Map(), pdf: new Map() };
    const clave = (x) => (/^\d{4}_/.test(x.basename) ? "0" : "1") + x.basename;
    const archivos = this.app.vault.getMarkdownFiles().filter((x) => x.path.startsWith(FICHAS))
      .sort((a, b) => (clave(a) < clave(b) ? -1 : clave(a) > clave(b) ? 1 : 0));
    for (const file of archivos) {
      const fm = this.app.metadataCache.getFileCache(file)?.frontmatter;
      if (!fm) continue;
      const ow = String(fm.openalex || ""), doi = String(fm.doi || "").toLowerCase(), pmid = String(fm.pmid || "");
      if (ow && !f.ow.has(ow)) f.ow.set(ow, file);
      if (doi && !f.doi.has(doi)) f.doi.set(doi, file);
      if (pmid && !f.pmid.has(pmid)) f.pmid.set(pmid, { file, doi });
      const pdf = this.pdfDe(file, fm);
      if (pdf && !f.pdf.has(pdf.path)) f.pdf.set(pdf.path, file);
    }
    this.fichas = f;
    // «citas en mi bibliografía»: cuántas fichas (con su lista de referencias en la caché) citan cada artículo
    // y cuáles son (panel del artículo: «Fichas del vault que lo citan»)
    this.citasVault = new Map();
    this.citantesVault = new Map();
    for (const [w, n] of Object.entries(this.obras)) {
      if (!n.refs || !this.fichaDe(w)) continue;
      for (const r of n.refs) {
        this.citasVault.set(r, (this.citasVault.get(r) || 0) + 1);
        if (!this.citantesVault.has(r)) this.citantesVault.set(r, []);
        this.citantesVault.get(r).push(w);
      }
    }
  }

  pdfDe(ficha, fm) {
    fm = fm || this.app.metadataCache.getFileCache(ficha)?.frontmatter;
    const m = /\[\[([^|\]#]+)/.exec(String(fm?.pdf || ""));
    return m ? this.app.metadataCache.getFirstLinkpathDest(m[1], ficha.path) : null;
  }

  fichaDe(w) {
    const n = this.obras[w] || {}, f = this.fichas;
    let ficha = f.ow.get(w) || (n.doi && f.doi.get(n.doi));
    if (!ficha && n.pmid && f.pmid.has(n.pmid)) {
      const p = f.pmid.get(n.pmid);
      if (!(p.doi && n.doi) || p.doi === n.doi) ficha = p.file;
    }
    return ficha || null;
  }

  // Artículo de la nota activa: una ficha, un apunte (doi, pmid) o un PDF con ficha.
  obraDe(file) {
    if (!file) return { error: "No hay una nota activa." };
    let nota = file;
    if (file.extension === "pdf") {
      nota = this.fichas.pdf.get(file.path);
      if (!nota) return { error: `El PDF no tiene ficha en ${FICHAS}.` };
    }
    const fm = this.app.metadataCache.getFileCache(nota)?.frontmatter || {};
    const ow = String(fm.openalex || ""), doi = String(fm.doi || "").toLowerCase(), pmid = String(fm.pmid || "");
    const w = (ow && this.obras[ow] && ow) || (doi && this.porDoi.get(doi)) || (pmid && this.porPmid.get(pmid));
    if (w && this.obras[w].refs) return { w, nota };
    if (!doi && !pmid) return { error: "La nota no tiene DOI ni PMID.", nota };
    return { error: "El artículo no está en la caché de OpenAlex.", nota, comando: true };
  }

  // Como obraDe, pero si el artículo no está en la caché lo consulta a OpenAlex (queda en obras-grafo.json; la ficha
  // no se toca: su sección «Referencias» la escribe referencias_fichas.py). Un fallo no se repite en la sesión.
  async resolver(file) {
    const r = this.obraDe(file);
    if (!r.comando) return r;
    const fm = this.app.metadataCache.getFileCache(r.nota)?.frontmatter || {};
    const doi = String(fm.doi || "").toLowerCase().trim(), pmid = String(fm.pmid || "").trim();
    const clave = doi + "|" + pmid;
    this.fallidos = this.fallidos || new Map();
    if (this.fallidos.has(clave)) return { ...r, error: this.fallidos.get(clave) };
    let w = null, motivo = "OpenAlex no tiene el artículo con ese DOI ni con ese PMID.";
    try {
      w = await this.consultar(doi, pmid);
      if (!w && this.conflicto) motivo = `OpenAlex encontró por el ${this.conflicto.via} un registro con otro DOI ` +
        `(${this.conflicto.doi}; la nota dice ${doi}): no se usa, como en referencias_fichas.py (su PMID tampoco coincide con el del artículo de la nota), para no mostrar otro artículo. ` +
        "Puede ser un DOI antiguo de la misma revista o un DOI equivocado en la ficha.";
    } catch (e) { motivo = "No se pudo consultar OpenAlex (sin red)."; }
    if (!w) {
      if (!/sin red/.test(motivo)) this.fallidos.set(clave, motivo);
      return { ...r, error: motivo };
    }
    await this.escribir();
    return { w, nota: r.nota, consultado: true };
  }

  // Registro del artículo comprobado contra su DOI o PMID, como articulo() de referencias_fichas.py
  async consultar(doi, pmid) {
    const intentos = [];
    if (doi) intentos.push("doi:" + encodeURIComponent(doi).replace(/%2F/gi, "/").replace(/%3A/gi, ":").replace(/%28/g, "(").replace(/%29/g, ")"));
    if (pmid) intentos.push("pmid:" + pmid);
    this.conflicto = null;
    for (const id of intentos) {
      const j = await this.pedir("works/" + id, { select: CAMPOS_ART });
      const jdoi = (j?.doi || "").replace("https://doi.org/", "").toLowerCase(), jpmid = wid(j?.ids?.pmid || "");
      if (!j?.id) continue;
      let mismo = (doi && jdoi === doi) || (pmid && jpmid === pmid);
      if (doi && jdoi && jdoi !== doi) {
        // DOI distinto: es el mismo artículo si su PMID es el que PubMed da para el DOI de la nota (si PubMed no lo
        // resuelve, el PMID de la nota), como mismo_pmid() de referencias_fichas.py; si no, es otro artículo
        mismo = !!jpmid && jpmid === await this.pmidDeNota(doi, pmid);
        if (!mismo && !this.conflicto) this.conflicto = { doi: jdoi, via: id.startsWith("doi:") ? "DOI" : "PMID" };
      }
      if (mismo) {
        const w = this.guardar(j);
        if (!this.obras[w].refs) this.obras[w].refs = this.extra[w].refs = [];
        this.indexarFichas();
        return w;
      }
    }
    return null;
  }

  // PMID que PubMed da para el DOI de la nota (esearch por DOI, solo si hay un único resultado); sin respuesta o sin
  // resultado único, el PMID de la nota
  async pmidDeNota(doi, pmid) {
    try {
      const ids = ((await ncbi("esearch.fcgi", { db: "pubmed", term: doi + "[doi]", retmode: "json" })).esearchresult || {}).idlist || [];
      if (ids.length === 1) return ids[0];
    } catch (e) { /* sin red: vale el PMID de la nota */ }
    return pmid;
  }

  // --- OpenAlex ---
  clave() {
    if (this._clave !== undefined) return this._clave;
    this._clave = "";
    try {
      const t = require("fs").readFileSync(require("path").join(require("os").homedir(), ".secrets.env"), "utf8");
      const m = /^\s*(?:export\s+)?OPENALEX_API_KEY\s*=\s*['"]?([^'"\s]+)/m.exec(t);
      if (m) this._clave = m[1];
    } catch (e) { /* sin clave: presupuesto compartido */ }
    return this._clave;
  }

  async pedir(ruta, params) {
    const q = new URLSearchParams(params);
    if (this.clave()) q.set("api_key", this.clave());
    for (let intento = 0; intento < 3; intento++) {
      try {
        return (await requestUrl({ url: `${OA}${ruta}?${q}`, throw: true })).json;
      } catch (e) {
        if (e.status === 404) return null;
        if (intento === 2) throw e;
        await new Promise((r) => setTimeout(r, 1000 * (intento + 1)));
      }
    }
  }

  // Registro compacto, igual que nodo() de referencias_fichas.py
  guardar(j) {
    const w = wid(j.id), tema = j.primary_topic || {}, pct = j.citation_normalized_percentile?.value, oa = j.open_access || {};
    const n = { autor: apellido(j), año: j.publication_year, titulo: limpiar(j.title),
      revista: j.primary_location?.source?.display_name, doi: (j.doi || "").replace("https://doi.org/", "").toLowerCase(),
      pmid: wid(j.ids?.pmid || ""), citas: j.cited_by_count, fwci: j.fwci,
      percentil: pct !== undefined && pct !== null ? Math.round(pct * 1000) / 10 : null,
      tema: tema.display_name, area: tema.subfield?.display_name, tipo: j.type, oa: oa.oa_status, oa_url: oa.oa_url,
      retractado: !!j.is_retracted, fecha: hoy() };
    if ("referenced_works" in j) { n.refs = (j.referenced_works || []).map(wid); n.n_refs = j.referenced_works_count; }
    for (const k of Object.keys(n)) if (n[k] === null || n[k] === undefined || n[k] === "" || n[k] === false) delete n[k];
    const previo = this.obras[w] || {};
    delete previo.ausente;
    this.obras[w] = { ...previo, ...n };
    this.extra[w] = { ...(this.extra[w] || {}), ...n };
    this.indexar(w, this.obras[w]);
    this.sucio = true;
    return w;
  }

  // Lista de referencias de un artículo (consulta OpenAlex si la caché no la tiene)
  async refsDe(w) {
    if (this.obras[w]?.refs) return this.obras[w].refs;
    if (this.obras[w]?.ausente) return [];
    const j = await this.pedir(`works/${w}`, { select: CAMPOS_ART });
    if (!j) { this.obras[w] = { ...(this.obras[w] || {}), refs: [] }; return []; }
    const id = this.guardar(j);
    if (id !== w) this.obras[w] = this.obras[id];   // registro fusionado en OpenAlex
    return this.obras[id].refs || [];
  }

  // Datos de los artículos que faltan en la caché, de a 50 por consulta
  async completar(ids, avance) {
    const faltan = [...new Set(ids)].filter((w) => !this.obras[w]);
    for (let k = 0; k < faltan.length; k += 50) {
      const lote = faltan.slice(k, k + 50);
      const j = await this.pedir("works", { filter: "openalex:" + lote.join("|"), select: CAMPOS_REF, "per-page": 50 });
      for (const x of j?.results || []) this.guardar(x);
      for (const w of lote) if (!this.obras[w]) { this.obras[w] = this.extra[w] = { ausente: true, fecha: hoy() }; this.sucio = true; }
      avance?.(Math.min(k + 50, faltan.length), faltan.length);
    }
  }

  // Los artículos que citan a w, los más citados primero (se guardan en la caché del plugin)
  async citadoPor(w, max) {
    const n = this.obras[w];
    if (n?.citado_por && n.citado_por.length >= Math.min(max, n.citas || 0)) return n.citado_por.slice(0, max);
    const j = await this.pedir("works", { filter: "cites:" + w, sort: "cited_by_count:desc", select: CAMPOS_REF,
      "per-page": Math.min(200, max) });
    const ids = (j?.results || []).map((x) => this.guardar(x));
    this.obras[w].citado_por = ids;
    this.extra[w] = { ...(this.extra[w] || {}), citado_por: ids };
    this.sucio = true;
    return ids;
  }

  // Un artículo por línea, como obras.json
  async escribir() {
    if (!this.sucio) return;
    const lineas = Object.keys(this.extra).sort().map((k) => JSON.stringify(k) + ": " + JSON.stringify(ordenar(this.extra[k])));
    await this.app.vault.adapter.write(CACHE_PLUGIN, "{\n" + lineas.join(",\n") + "\n}\n");
    this.sucio = false;
  }

  // Editorial, comentarios, cartas, erratas y suplementario de un artículo (PubMed y Europe PMC), como
  // relaciones_fichas.py: el registro de su caché si está; si no, lo consulta y lo guarda en relaciones-grafo.json.
  // Devuelve {fecha, pmcid, comentarios: [{pmid, ref, tipo}], erratas, suplementario?}, o null si no hay PMID o falló la red.
  async leerRel() {
    const a = this.app.vault.adapter, hoyMs = {};
    for (const [clave, ruta] of [["script", REL], ["plugin", REL_PLUGIN]]) {
      const st = (await a.exists(ruta)) ? await a.stat(ruta) : null, mt = st ? st.mtime : 0;
      if (this.relMt?.[clave] === mt && this[`rel_${clave}`]) continue;
      this[`rel_${clave}`] = st ? JSON.parse(await a.read(ruta)) : {};
      hoyMs[clave] = mt;
    }
    this.relMt = { ...(this.relMt || {}), ...hoyMs };
  }

  async relaciones(w) {
    const pmid = this.obras[w]?.pmid;
    if (!pmid) return null;
    await this.leerRel();
    const a = this.rel_script[pmid], b = this.rel_plugin[pmid];
    const reg = a && b ? (a.fecha >= b.fecha ? a : b) : a || b;
    if (reg) return reg;
    if (this.relFallidos?.has(pmid)) return null;
    try {
      const nuevo = await this.consultarRel(pmid);
      this.rel_plugin[pmid] = nuevo;
      const lineas = Object.keys(this.rel_plugin).sort().map((k) => JSON.stringify(k) + ": " + JSON.stringify(ordenarProf(this.rel_plugin[k])));
      await this.app.vault.adapter.write(REL_PLUGIN, "{\n" + lineas.join(",\n") + "\n}\n");
      this.relMt.plugin = (await this.app.vault.adapter.stat(REL_PLUGIN)).mtime;
      return nuevo;
    } catch (e) {
      (this.relFallidos = this.relFallidos || new Set()).add(pmid);
      return null;
    }
  }

  async consultarRel(pmid) {
    const get = async (url, json) => {
      for (let i = 0; i < 3; i++) {
        try { const r = await requestUrl({ url, throw: true }); return json ? r.json : r.text; }
        catch (e) { if (i === 2) throw e; await new Promise((r) => setTimeout(r, 1000 * (i + 1))); }
      }
    };
    const xml = new DOMParser().parseFromString(await get(`${EUTILS}efetch.fcgi?db=pubmed&id=${pmid}&retmode=xml&tool=vault-apuntes`), "text/xml");
    const coments = [], erratas = [];
    for (const c of xml.getElementsByTagName("CommentsCorrections")) {
      const x = { pmid: (c.getElementsByTagName("PMID")[0]?.textContent || "").trim(), ref: (c.getElementsByTagName("RefSource")[0]?.textContent || "").trim() };
      if (c.getAttribute("RefType") === "CommentIn") coments.push(x);
      else if (c.getAttribute("RefType") === "ErratumIn") erratas.push({ ...x, tipo: "errata" });
    }
    const ids = coments.map((x) => x.pmid).filter(Boolean), tipos = {};
    for (let i = 0; i < ids.length; i += 100) {
      const j = await get(`${EUTILS}esummary.fcgi?db=pubmed&id=${ids.slice(i, i + 100).join(",")}&retmode=json&tool=vault-apuntes`, true);
      for (const [k, v] of Object.entries(j.result || {})) if (v && v.pubtype) tipos[k] = v.pubtype;
    }
    for (const x of coments) { const t = tipos[x.pmid] || []; x.tipo = t.includes("Editorial") ? "editorial" : t.includes("Letter") ? "carta" : "comentario"; }
    const e = (((await get(`${EPMC}query=${encodeURIComponent(`EXT_ID:${pmid} AND SRC:MED`)}&resultType=core&format=json`, true)).resultList || {}).result || [{}])[0];
    const reg = { fecha: hoy(), pmcid: e.pmcid || "", comentarios: coments, erratas };
    if (e.inPMC === "Y") reg.suplementario = e.hasSuppl === "Y";
    return reg;
  }

  // JSON de PubMed/ leído una vez por sesión (solo el plugin lo escribe); un archivo ilegible no se pisa: lanza el error.
  async leerJson(clave, ruta) {
    if (this[clave]) return this[clave];
    const a = this.app.vault.adapter;
    this[clave] = (await a.exists(ruta)) ? JSON.parse(await a.read(ruta)) : {};
    return this[clave];
  }

  // Una clave por línea y con las claves ordenadas, como el resto de las cachés; las escrituras se hacen una tras otra.
  guardarJson(ruta, obj) {
    const hecho = (this.colaEscritura || Promise.resolve()).then(() => {
      const lineas = Object.keys(obj).sort().map((k) => JSON.stringify(k) + ": " + JSON.stringify(ordenarProf(obj[k])));
      return this.app.vault.adapter.write(ruta, "{\n" + lineas.join(",\n") + "\n}\n");
    });
    this.colaEscritura = hecho.catch(() => {});
    return hecho;
  }

  // Recomendados de un artículo (elink de PubMed): {fecha, similares: [[pmid, puntaje]], revisiones: [[pmid, puntaje]],
  // citado: [pmid]}. De la caché si tiene menos de REC_VIGENCIA días; sin red devuelve lo guardado aunque esté vencido
  // (con `vencido: true`) y, si no hay nada, null. Sin PMID, null.
  async recomendados(w, forzar = false) {
    const pmid = this.obras[w]?.pmid;
    if (!pmid) return null;
    let cache, reg;
    try { cache = await this.leerJson("rec", REC_PLUGIN); reg = cache[pmid]; } catch (e) { return null; }
    const dias = reg ? (Date.now() - Date.parse(reg.fecha)) / 864e5 : Infinity;
    if (reg && dias < REC_VIGENCIA && !forzar) return reg;
    try {
      const nuevo = await elinkPubmed(pmid);
      cache[pmid] = nuevo;
      await this.guardarJson(REC_PLUGIN, cache);
      return nuevo;
    } catch (e) {
      return reg ? { ...reg, vencido: true } : null;
    }
  }

  // Resúmenes (esummary) de PMID, de la caché de resumenes-grafo.json o pedidos en lotes de 100; los que PubMed no
  // devuelve no se guardan. Devuelve [{pmid, autor, anio, titulo, revista, doi, pmcid, tipo}] en el orden pedido.
  async resumenes(ids) {
    const c = await this.leerJson("res", RES_PLUGIN), faltan = ids.filter((id) => !c[id]);
    if (faltan.length) {
      for (let i = 0; i < faltan.length; i += 100)
        for (const { pmid, ...resto } of await resumenesPubmed(faltan.slice(i, i + 100))) if (resto.titulo) c[pmid] = resto;
      await this.guardarJson(RES_PLUGIN, c);
    }
    return ids.filter((id) => c[id]).map((id) => ({ pmid: id, ...c[id] }));
  }

  // Lista de lectura: {pmid: registro} en lista.json (el registro trae lo necesario para citar y descargar). Marcar un
  // artículo pide sus datos de cita a PubMed (si no responde, no se marca).
  async listaLectura() { return this.leerJson("listaDatos", LISTA); }

  enLista(pmid) { return !!this.listaDatos?.[pmid]; }

  avisarLista(pmid) {
    for (const b of document.querySelectorAll(`button[data-lista-pmid="${pmid}"]`)) b.setText(this.enLista(pmid) ? "★ En la lista (quitar)" : "☆ A la lista");
    for (const f of this.escuchasLista || []) f();
  }

  // Quien pinta la lista se avisa al cambiar; devuelve la función que quita el aviso
  alCambiarLista(f) {
    (this.escuchasLista ||= new Set()).add(f);
    return () => this.escuchasLista.delete(f);
  }

  async agregarALista(pmid) {
    const l = await this.listaLectura();
    if (l[pmid]) return;
    l[pmid] = { ...(await bibliografiaPubmed(pmid)), agregado: hoy() };
    await this.guardarJson(LISTA, l);
    this.avisarLista(pmid);
  }

  // PMID de un artículo de OpenAlex para la lista: el que trae o, si no, el que PubMed da para su DOI ("" si no hay uno solo)
  async pmidDe(w) {
    const n = this.obras[w];
    if (n?.pmid) return n.pmid;
    return n?.doi ? await this.pmidDeNota(n.doi.toLowerCase(), "") : "";
  }

  // Agrega varios artículos de OpenAlex (por su id) a la lista de lectura, de uno en uno (cada uno pide sus datos de cita a PubMed).
  // Devuelve cuántos se agregaron, cuántos ya estaban y cuáles no se pudieron (sin PMID o sin respuesta de PubMed).
  async agregarObrasALista(ws, avance) {
    await this.listaLectura();
    const r = { agregados: 0, ya: 0, fallan: [] };
    let i = 0;
    for (const w of ws) {
      avance?.(++i, ws.length);
      try {
        const pmid = await this.pmidDe(w);
        if (!pmid) { r.fallan.push([w, "sin PMID en PubMed"]); continue; }
        if (this.enLista(pmid)) { r.ya++; continue; }
        await this.agregarALista(pmid);
        r.agregados++;
      } catch (e) { r.fallan.push([w, e.message]); }
    }
    return r;
  }

  // Búsquedas guardadas: {id: {nombre, consulta, tipos, gratis, creada, visto, revisada, nuevos}} en busquedas.json.
  // `visto` es el día desde el que se cuentan las novedades (fecha de ingreso a PubMed, inclusive); `nuevos` es el
  // recuento de la última revisión (`revisada`).
  async busquedasGuardadas() { return this.leerJson("busqDatos", BUSQUEDAS); }

  async guardarBusqueda({ consulta, tipos, gratis }) {
    const l = await this.busquedasGuardadas(), tp = [...tipos].sort();
    if (Object.values(l).some((b) => b.consulta === consulta && b.gratis === gratis && b.tipos.join() === tp.join())) return false;
    let id = Date.now().toString(36);
    while (l[id]) id += "x";   // dos guardados en el mismo milisegundo no deben pisarse
    l[id] = { nombre: nombreBusqueda(consulta, tp, gratis), consulta, tipos: tp, gratis, creada: hoy(), visto: hoy() };
    await this.guardarJson(BUSQUEDAS, l);
    return id;
  }

  async quitarBusqueda(id) {
    const l = await this.busquedasGuardadas();
    delete l[id];
    await this.guardarJson(BUSQUEDAS, l);
  }

  // Marca las novedades como vistas: el recuento vuelve a empezar desde hoy
  async marcarBusquedaVista(id) {
    const b = (await this.busquedasGuardadas())[id];
    if (!b) return;
    Object.assign(b, { visto: hoy(), nuevos: 0, revisada: hoy() });
    await this.guardarJson(BUSQUEDAS, await this.busquedasGuardadas());
  }

  // Cuántos artículos entraron a PubMed desde `visto` (un esearch de recuento); sin respuesta, lanza el error
  async revisarBusqueda(id) {
    const l = await this.busquedasGuardadas(), b = l[id];
    if (!b) return;
    const r = await buscarPubmed(consultaPubmed(b.consulta, b.tipos, b.gratis), { n: 0, edat: b.visto, orden: "fecha" });
    Object.assign(b, { nuevos: r.total, revisada: hoy() });
    await this.guardarJson(BUSQUEDAS, l);
  }

  // Marca en la lista el motivo por el que un artículo no se pudo descargar (null lo borra)
  async marcarDescargas(pares) {
    const l = await this.listaLectura();
    for (const [pmid, motivo] of pares) {
      if (!l[pmid]) continue;
      if (motivo) l[pmid].descarga = { motivo, fecha: hoy() }; else delete l[pmid].descarga;
    }
    await this.guardarJson(LISTA, l);
    for (const f of this.escuchasLista || []) f();
  }

  // Envía a Zotero los registros dados, de uno en uno. Devuelve {hechos, fallos: [[pmid, motivo]], cerrado, detenido}:
  // «detenido» es que el primer intento falló (es la configuración, no el artículo) y no se siguió. Marca `zotero: fecha`
  // en cada registro enviado. `avance(i, n)` se llama antes de cada artículo.
  async enviarAZotero(regs, avance = () => {}, correr = correrZotero, ping = pingZotero) {
    const res = { hechos: 0, fallos: [], cerrado: false, detenido: false };
    if (!(await ping())) { res.cerrado = true; return res; }
    const l = await this.listaLectura();
    for (const [i, r] of regs.entries()) {
      avance(i, regs.length);
      if (!r.pmid && !r.doi) { res.fallos.push([r.pmid, "sin PMID ni DOI"]); continue; }
      let x = await correr(argsZotero(r, ZOTERO_COLECCION));
      if (!x.ok && r.pmid && r.doi && /no journal-article record/.test(x.texto)) x = await correr(argsZotero(r, ZOTERO_COLECCION, true));
      if (!x.ok) {
        res.fallos.push([r.pmid, x.texto]);
        if (!res.hechos) { res.detenido = true; break; }
        continue;
      }
      res.hechos++;
      if (l[r.pmid]) l[r.pmid].zotero = hoy();
      await this.guardarJson(LISTA, l);
    }
    for (const f of this.escuchasLista || []) f();
    return res;
  }

  async quitarDeLista(pmids) {
    const l = await this.listaLectura();
    for (const id of pmids) delete l[id];
    await this.guardarJson(LISTA, l);
    for (const id of pmids) this.avisarLista(id);
  }

  // Abstracts de OpenAlex y PubMed guardados (abstracts.json, un artículo por línea): no se vuelven a pedir.
  async leerAbstracts() {
    if (this.guardados) return;
    const a = this.app.vault.adapter;
    this.guardados = (await a.exists(ABSTRACTS)) ? JSON.parse(await a.read(ABSTRACTS)) : {};
  }

  guardarAbstract(w, md) {
    this.guardados[w] = { md, fecha: hoy() };
    clearTimeout(this.esperaAbs);
    this.esperaAbs = setTimeout(async () => {
      const g = this.guardados;
      const lineas = Object.keys(g).sort().map((k) => JSON.stringify(k) + ": " + JSON.stringify(g[k]));
      await this.app.vault.adapter.write(ABSTRACTS, "{\n" + lineas.join(",\n") + "\n}\n");
    }, 1500);
  }

  // Abstract: el de la ficha (sección «## Abstract»); si no, el guardado; si no, OpenAlex y después PubMed.
  async abstract(w) {
    if (this.abstracts.has(w)) return this.abstracts.get(w);
    let res = null;
    const ficha = this.fichaDe(w);
    if (ficha) {
      const m = /^## Abstract\n([\s\S]*?)(?=\n## |(?![\s\S]))/m.exec(await this.app.vault.cachedRead(ficha));
      if (m) res = { md: m[1].trim(), fuente: ficha.path };
    }
    await this.leerAbstracts();
    if (!res && this.guardados[w]) res = { md: this.guardados[w].md, fuente: "" };
    if (res) { this.abstracts.set(w, res); return res; }
    if (!res) {
      try {
        const j = await this.pedir(`works/${w}`, { select: "abstract_inverted_index" });
        const inv = j?.abstract_inverted_index;
        if (inv) {
          const pal = [];
          for (const [p, pos] of Object.entries(inv)) for (const i of pos) pal[i] = p;
          res = { md: "*OpenAlex*\n\n" + pal.filter((x) => x !== undefined).join(" "), fuente: "" };
        }
      } catch (e) {
        return { md: "*No se pudo consultar OpenAlex (sin red).*", fuente: "" };
      }
    }
    const pmid = this.obras[w]?.pmid;
    let falloPubmed = false;
    if (!res && pmid) {          // OpenAlex no tiene el abstract de muchas revistas: PubMed
      try {
        const xml = (await requestUrl({ url: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&retmode=xml&id=${pmid}` })).text;
        const doc = new DOMParser().parseFromString(xml, "text/xml");
        const partes = [...doc.querySelectorAll("Abstract > AbstractText")].map((a) =>
          (a.getAttribute("Label") ? `**${a.getAttribute("Label")}:** ` : "") + a.textContent.trim());
        if (partes.length) res = { md: `*PubMed, PMID ${pmid}*\n\n` + partes.join("\n\n"), fuente: "" };
      } catch (e) { falloPubmed = true; }   // sin red: no se guarda «sin abstract»
    }
    res = res || { md: "*Sin abstract en la ficha, en OpenAlex ni en PubMed.*", fuente: "" };
    this.abstracts.set(w, res);
    if (!falloPubmed) this.guardarAbstract(w, res.md);   // también «sin abstract», para no repetir la consulta
    return res;
  }
}

// --- selección de nodos: niveles, umbral, expansiones y «citado por» -----------------------------------------------
async function seleccionar(datos, raiz, aj, expandidos, avance) {
  const nivel = new Map([[raiz, 0]]), conteo = new Map(), origen = new Map();
  let frontera = [raiz];
  for (let nv = 1; nv <= aj.niveles && frontera.length; nv++) {
    const cand = new Set();
    let hechos = 0;
    await enParalelo(frontera, 3, async (w) => {
      for (const r of await datos.refsDe(w)) {
        conteo.set(r, (conteo.get(r) || 0) + 1);
        if (!nivel.has(r)) { cand.add(r); if (!origen.has(r)) origen.set(r, w); }
      }
      avance?.(`Nivel ${nv}: referencias de ${++hechos} de ${frontera.length} artículos`);
    });
    // nivel 1: todas; desde el nivel 2, las sin ficha solo si las citan al menos «umbral» nodos del grafo
    const quedan = [...cand].filter((w) => nv === 1 || datos.fichaDe(w) || (conteo.get(w) || 0) >= aj.umbral);
    for (const w of quedan) nivel.set(w, nv);
    frontera = quedan;
  }
  for (const e of expandidos) {                       // doble clic: todas sus referencias
    if (!nivel.has(e)) continue;
    for (const r of await datos.refsDe(e)) {
      conteo.set(r, (conteo.get(r) || 0) + 1);
      if (!nivel.has(r)) { nivel.set(r, nivel.get(e) + 1); origen.set(r, e); }
    }
  }
  if (aj.citadoPor) {
    avance?.("Citado por: consultando OpenAlex");
    for (const c of await datos.citadoPor(raiz, aj.maxCitadoPor)) if (!nivel.has(c)) { nivel.set(c, -1); origen.set(c, raiz); }
  }
  await datos.completar([...nivel.keys()], (a, t) => avance?.(`Datos de los artículos: ${a} de ${t}`));
  let ids = [...nivel.keys()].filter((w) => datos.obras[w] && !datos.obras[w].ausente);
  if (aj.nodos === "vault") ids = ids.filter((w) => w === raiz || datos.fichaDe(w));
  let recortados = 0;
  if (ids.length > aj.maxNodos) {
    const prio = (w) => [nivel.get(w) === 0 ? 0 : 1, datos.fichaDe(w) ? 0 : 1, Math.abs(nivel.get(w)), -(conteo.get(w) || 0)];
    ids.sort((a, b) => { const p = prio(a), q = prio(b); for (let i = 0; i < 4; i++) if (p[i] !== q[i]) return p[i] - q[i]; return 0; });
    recortados = ids.length - aj.maxNodos;
    ids = ids.slice(0, aj.maxNodos);
  }
  await datos.escribir();
  return { nivel: new Map(ids.map((w) => [w, nivel.get(w)])), origen, recortados };
}

// --- grafo: nodos, aristas y disposición por fuerzas -----------------------------------------------------------------
class Grafo {
  constructor(datos, raiz, sel, previo) {
    this.datos = datos;
    this.raiz = raiz;
    this.nodos = new Map();
    this.aristas = [];
    for (const [w, nv] of sel.nivel) this.nodos.set(w, { w, n: datos.obras[w], nivel: nv, ficha: datos.fichaDe(w), x: 0, y: 0, vx: 0, vy: 0, r: 6 });
    const vistas = new Set(), unir = (a, b) => {
      if (a && b && a !== b && !vistas.has(a.w + ">" + b.w)) { vistas.add(a.w + ">" + b.w); this.aristas.push({ a, b }); }
    };
    for (const a of this.nodos.values()) {
      for (const w of a.n.refs || []) unir(a, this.nodos.get(w));
      for (const w of a.n.citado_por || []) unir(this.nodos.get(w), a);
    }
    this.vecinos = new Map([...this.nodos.keys()].map((w) => [w, new Set()]));
    this.entrantes = new Map([...this.nodos.keys()].map((w) => [w, 0]));
    for (const { a, b } of this.aristas) {
      this.vecinos.get(a.w).add(b.w);
      this.vecinos.get(b.w).add(a.w);
      this.entrantes.set(b.w, this.entrantes.get(b.w) + 1);
    }
    this.colocar(sel.origen, previo);
  }

  // posición inicial: la anterior si el nodo ya estaba; el nivel 1 en círculo por año; el resto junto a su origen
  colocar(origen, previo) {
    const nuevos = [...this.nodos.values()].filter((x) => x.nivel !== 0 && !previo?.has(x.w));
    const n1 = nuevos.filter((x) => x.nivel === 1 && !previo?.size).sort((p, q) => (p.n.año || 0) - (q.n.año || 0));
    const R = 60 + 54 * Math.sqrt(n1.length);
    n1.forEach((x, i) => {
      const t = (2 * Math.PI * i) / Math.max(n1.length, 1);
      x.x = R * Math.cos(t); x.y = R * Math.sin(t);
    });
    for (const x of this.nodos.values()) if (previo?.has(x.w)) Object.assign(x, previo.get(x.w));
    for (const x of nuevos) {
      if (n1.includes(x)) continue;
      const o = this.nodos.get(origen.get(x.w));
      const ang = Math.random() * 2 * Math.PI, d = x.nivel === -1 ? R * 1.6 : 60 + Math.random() * 60;
      x.x = (o && o.nivel !== 0 ? o.x : 0) + d * Math.cos(ang);
      x.y = (o && o.nivel !== 0 ? o.y : 0) + d * Math.sin(ang);
    }
    this.alfa = previo?.size ? 0.6 : 1;
  }

  medir(aj) {
    const d = this.datos;
    for (const x of this.nodos.values()) {
      let r;
      switch (aj.tamaño) {
        case "vault": r = 5 + 4 * Math.sqrt(d.citasVault.get(x.w) || 0); break;
        case "grafo": r = 5 + 4 * Math.sqrt(this.entrantes.get(x.w) || 0); break;
        case "fwci": r = 4 + 6 * Math.log2(1 + (x.n.fwci || 0)); break;
        case "igual": r = 8; break;
        default: r = 4 + 2.2 * Math.log2(1 + (x.n.citas || 0));
      }
      x.r = Math.min(30, r);
      if (x.nivel === 0) x.r = Math.max(x.r, 14);
    }
  }

  paso() {
    const nodos = [...this.nodos.values()], a = this.alfa;
    for (let i = 0; i < nodos.length; i++) {
      const p = nodos[i];
      for (let j = i + 1; j < nodos.length; j++) {
        const q = nodos[j];
        let dx = q.x - p.x, dy = q.y - p.y, d2 = dx * dx + dy * dy;
        if (d2 < 1) { dx = Math.random() - 0.5; dy = Math.random() - 0.5; d2 = 1; }
        const d = Math.sqrt(d2), min = p.r + q.r + 14;
        let f = (2400 * a) / d2;                           // repulsión
        if (d < min) f += ((min - d) / d) * 0.5;           // colisión
        const fx = (dx / d) * f, fy = (dy / d) * f;
        p.vx -= fx; p.vy -= fy; q.vx += fx; q.vy += fy;
      }
    }
    for (const { a: p, b: q } of this.aristas) {             // resortes
      const dx = q.x - p.x, dy = q.y - p.y, d = Math.sqrt(dx * dx + dy * dy) || 1;
      const largo = p.nivel === 0 || q.nivel === 0 ? 170 : 90;
      const f = ((d - largo) / d) * 0.04 * a;
      p.vx += dx * f; p.vy += dy * f; q.vx -= dx * f; q.vy -= dy * f;
    }
    for (const p of nodos) {
      p.vx -= p.x * 0.004 * a; p.vy -= p.y * 0.004 * a;   // gravedad hacia el centro
      p.vx *= 0.6; p.vy *= 0.6;
      if (p.nivel === 0 || p.fijo) { p.vx = p.vy = 0; if (p.nivel === 0 && !p.fijo) p.x = p.y = 0; continue; }
      p.x += p.vx; p.y += p.vy;
    }
    this.alfa = Math.max(0, a * 0.985);
  }

  estabilizar(n) {
    for (let i = 0; i < n; i++) this.paso();
  }
}

// --- vista -------------------------------------------------------------------------------------------------------------
class VistaGrafo extends ItemView {
  constructor(leaf, plugin) {
    super(leaf);
    this.plugin = plugin;
    this.datos = plugin.datos;
    this.raiz = null;
    this.grafo = null;
    this.expandidos = new Set();
    this.t = { x: 0, y: 0, k: 1 };
    this.sel = null;
    this.sobre = null;
    this.version = 0;
  }

  get aj() { return this.plugin.ajustes; }
  getViewType() { return VISTA; }
  getDisplayText() {
    const n = this.raiz && this.datos.obras[this.raiz];
    return n ? `Grafo: ${rotulo(n)}` : "Grafo de referencias";
  }
  getIcon() { return "git-fork"; }
  getState() { return { raiz: this.raiz }; }

  async setState(state, result) {
    if (state?.raiz) await this.mostrar(state.raiz);
    return super.setState(state, result);
  }

  async onOpen() {
    const c = this.contentEl;
    c.empty();
    c.addClass("grafo-ref");
    const barra = c.createDiv({ cls: "grafo-ref-barra" });
    this.titulo = barra.createDiv({ cls: "grafo-ref-titulo" });
    const boton = (txt, fn) => { const b = barra.createEl("button", { text: txt }); b.onclick = fn; return b; };
    boton("Centrar", () => { this.encuadrar(); this.dibujar(); });
    boton("Recargar caché", async () => { await this.datos.cargar(); if (this.raiz) await this.reconstruir(); });
    const cuerpo = c.createDiv({ cls: "grafo-ref-cuerpo" });
    this.lienzoEl = cuerpo.createDiv({ cls: "grafo-ref-lienzo" });
    this.canvas = this.lienzoEl.createEl("canvas");
    this.tip = this.lienzoEl.createDiv({ cls: "grafo-ref-tip" });
    const lateral = cuerpo.createDiv({ cls: "grafo-ref-panel" });
    const pestañas = lateral.createDiv({ cls: "grafo-ref-pestanas" });
    this.pDetalle = pestañas.createEl("button", { text: "Detalle" });
    this.pFaltan = pestañas.createEl("button", { text: "Faltantes" });
    this.pAjustes = pestañas.createEl("button", { text: "Ajustes" });
    this.panel = lateral.createDiv();
    this.panelFal = lateral.createDiv();
    this.panelAj = lateral.createDiv();
    const ver = (i) => {
      [this.panel, this.panelFal, this.panelAj].forEach((el, j) => el.toggle(i === j));
      [this.pDetalle, this.pFaltan, this.pAjustes].forEach((b, j) => b.toggleClass("is-active", i === j));
    };
    this.pDetalle.onclick = () => ver(0);
    this.pFaltan.onclick = () => { this.panelFaltantes(); ver(1); };
    this.pAjustes.onclick = () => ver(2);
    ver(0);
    this.ctx = this.canvas.getContext("2d");
    this.eventos();
    const ro = new ResizeObserver(() => this.redimensionar());
    ro.observe(this.lienzoEl);
    this.register(() => ro.disconnect());
    this.registerEvent(this.app.workspace.on("css-change", () => this.dibujar()));
    this.panelAjustes();
    this.panelVacio();
  }

  async onClose() { if (this.raf) cancelAnimationFrame(this.raf); }

  async mostrar(w) {
    if (!Object.keys(this.datos.obras).length) await this.datos.cargar();
    if (!this.datos.obras[w]) { new Notice("El artículo no está en la caché de OpenAlex."); return; }
    this.raiz = w;
    this.expandidos = new Set();
    this.sel = null;
    this.grafo = null;
    this.leaf.updateHeader?.();
    await this.reconstruir();
    this.encuadrar();
    this.dibujar();
  }

  // Vuelve a elegir los nodos (puede consultar OpenAlex) y conserva la posición de los que ya estaban.
  async reconstruir() {
    const v = ++this.version, raiz = this.raiz;
    let sel;
    try {
      sel = await seleccionar(this.datos, raiz, this.aj, this.expandidos, (txt) => { if (v === this.version) this.titulo.setText(txt + "…"); });
    } catch (e) {
      new Notice("No se pudo consultar OpenAlex: " + (e.message || e.status || e), 8000);
      sel = await seleccionar(this.datos, raiz, { ...this.aj, niveles: 1, citadoPor: false }, new Set());
    }
    if (v !== this.version) return;   // otra reconstrucción más nueva en curso
    let previo = this.grafo ? new Map([...this.grafo.nodos.values()].map((x) => [x.w, { x: x.x, y: x.y }])) : null;
    // si más de un tercio de los nodos es nuevo, se dispone todo de nuevo (si no, quedan amontonados)
    if (previo && [...sel.nivel.keys()].filter((w) => !previo.has(w)).length > sel.nivel.size / 3) previo = null;
    this.grafo = new Grafo(this.datos, raiz, sel, previo);
    this.grafo.medir(this.aj);
    this.grafo.estabilizar(previo?.size ? 150 : 250);   // sin animar: los temporizadores van lentos en segundo plano
    if (this.sel) this.sel = this.grafo.nodos.get(this.sel.w) || null;
    this.redimensionar();
    if (!previo) this.encuadrar();
    this.marcarFaltantes();
    if (!this.sel) this.panelVacio();
    const nodos = [...this.grafo.nodos.values()];
    const conFicha = nodos.filter((x) => x.ficha && x.nivel !== 0).length;
    const n1 = nodos.filter((x) => x.nivel === 1).length, cit = nodos.filter((x) => x.nivel === -1).length;
    this.titulo.setText(`${rotulo(this.datos.obras[raiz])} · ${nodos.length} nodos (${n1} referencias` +
      (nodos.length - 1 - n1 - cit > 0 ? `, ${nodos.length - 1 - n1 - cit} de otros niveles` : "") +
      (cit ? `, ${cit} lo citan` : "") + `), ${conFicha} con ficha` + (sel.recortados ? ` · ${sel.recortados} ocultos por el máximo` : ""));
    if (this.sel) this.panelNodo(this.sel); else this.panelVacio();
  }

  // --- geometría ---
  redimensionar() {
    const r = this.lienzoEl.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    this.ancho = r.width; this.alto = r.height;
    this.canvas.width = Math.max(1, r.width * dpr);
    this.canvas.height = Math.max(1, r.height * dpr);
    this.canvas.style.width = r.width + "px";
    this.canvas.style.height = r.height + "px";
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.dibujar();
  }

  encuadrar() {
    if (!this.grafo || !this.ancho) return;
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const p of this.grafo.nodos.values()) {
      x0 = Math.min(x0, p.x - p.r); y0 = Math.min(y0, p.y - p.r - 16);
      x1 = Math.max(x1, p.x + p.r); y1 = Math.max(y1, p.y + p.r);
    }
    const k = Math.min(2, 0.9 * Math.min(this.ancho / (x1 - x0 || 1), this.alto / (y1 - y0 || 1)));
    this.t = { k, x: this.ancho / 2 - k * (x0 + x1) / 2, y: this.alto / 2 - k * (y0 + y1) / 2 };
  }

  aMundo(ev) {
    const r = this.canvas.getBoundingClientRect();
    return { x: (ev.clientX - r.left - this.t.x) / this.t.k, y: (ev.clientY - r.top - this.t.y) / this.t.k };
  }

  nodoEn(ev) {
    if (!this.grafo) return null;
    const m = this.aMundo(ev);
    let mejor = null, dmin = Infinity;
    for (const p of this.grafo.nodos.values()) {
      const d = Math.hypot(p.x - m.x, p.y - m.y);
      if (d < p.r + 4 / this.t.k && d < dmin) { mejor = p; dmin = d; }
    }
    return mejor;
  }

  // --- interacción ---
  eventos() {
    const cv = this.canvas;
    let arrastre = null;
    cv.addEventListener("mousedown", (ev) => {
      const p = this.nodoEn(ev);
      arrastre = { p, x: ev.clientX, y: ev.clientY, tx: this.t.x, ty: this.t.y, movio: false };
      if (p) p.fijo = true;
    });
    window.addEventListener("mousemove", this.alMover = (ev) => {
      if (arrastre) {
        const dx = ev.clientX - arrastre.x, dy = ev.clientY - arrastre.y;
        if (Math.abs(dx) + Math.abs(dy) > 3) arrastre.movio = true;
        if (!arrastre.movio) return;
        if (arrastre.p) {
          const m = this.aMundo(ev);
          arrastre.p.x = m.x; arrastre.p.y = m.y;
          this.grafo.alfa = Math.max(this.grafo.alfa, 0.3);
          this.animar();
        } else {
          this.t.x = arrastre.tx + dx; this.t.y = arrastre.ty + dy;
          this.dibujar();
        }
      }
    });
    this.register(() => window.removeEventListener("mousemove", this.alMover));
    window.addEventListener("mouseup", this.alSoltar = (ev) => {
      if (!arrastre) return;
      const { p, movio } = arrastre;
      arrastre = null;
      if (p && p.nivel !== 0) p.fijo = false;
      if (!movio && ev.target === cv) this.seleccionar(p);
    });
    this.register(() => window.removeEventListener("mouseup", this.alSoltar));
    cv.addEventListener("mousemove", (ev) => { if (!arrastre) this.flotar(ev); });
    cv.addEventListener("mouseleave", (ev) => {
      this.sobre = null;
      this.dibujar();
      if (!(this.tipFijo && this.tip.contains(ev.relatedTarget))) this.cerrarTip();
    });
    // globo fijo: al salir de él se cierra, salvo que se vuelva a su nodo
    this.tip.addEventListener("mouseleave", (ev) => {
      if (!this.tipFijo || (ev.relatedTarget === cv && this.nodoEn(ev) === this.tipFijo)) return;
      this.cerrarTip();
    });
    cv.addEventListener("dblclick", (ev) => { const p = this.nodoEn(ev); if (p) this.expandir(p); });
    cv.addEventListener("contextmenu", (ev) => {
      const p = this.nodoEn(ev);
      if (!p) return;
      ev.preventDefault();
      const m = new Menu(), n = p.n, pdf = p.ficha && this.datos.pdfDe(p.ficha);
      if (n.doi) m.addItem((i) => i.setTitle("Copiar DOI").setIcon("copy").onClick(async () => {
        await navigator.clipboard.writeText(n.doi); new Notice(`DOI copiado: ${n.doi}`); }));
      if (pdf) m.addItem((i) => i.setTitle("Abrir PDF").setIcon("file-text").onClick(async () => {
        const leaf = this.app.workspace.openPopoutLeaf(); await leaf.openFile(pdf); }));
      if (!p.ficha) m.addItem((i) => i.setTitle("Descargar al vault").setIcon("download").onClick(() => new Descarga(this, p.w).open()));
      if (p.nivel !== 0) m.addItem((i) => i.setTitle(this.expandidos.has(p.w) ? "Quitar sus referencias" : "Agregar sus referencias")
        .setIcon("git-fork").onClick(() => this.expandir(p)));
      if (p.w !== this.raiz) m.addItem((i) => i.setTitle("Usar como principal").setIcon("crosshair").onClick(() => this.mostrar(p.w)));
      m.showAtMouseEvent(ev);
    });
    cv.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      const r = cv.getBoundingClientRect(), mx = ev.clientX - r.left, my = ev.clientY - r.top;
      const k = Math.min(6, Math.max(0.1, this.t.k * Math.exp(-ev.deltaY * 0.0015)));
      this.t.x = mx - (mx - this.t.x) * (k / this.t.k);
      this.t.y = my - (my - this.t.y) * (k / this.t.k);
      this.t.k = k;
      this.dibujar();
    }, { passive: false });
  }

  // doble clic: agrega (o quita, si ya estaban) todas las referencias del nodo
  async expandir(p) {
    if (p.nivel === 0) return;
    if (this.expandidos.has(p.w)) this.expandidos.delete(p.w); else this.expandidos.add(p.w);
    this.sel = p;
    await this.reconstruir();
  }

  // Cmd sobre un nodo: el mismo globo para todos, con el abstract de la ficha si la tiene (si no, el guardado, OpenAlex
  // o PubMed: Datos.abstract). El globo con abstract queda fijo mientras se va del nodo hacia él con Cmd apretado, y
  // dentro se puede desplazar; se cierra al salir de él o al pasar a otro nodo.
  flotar(ev) {
    const p = this.nodoEn(ev);
    if (this.tipFijo) {
      if (p === this.tipFijo || (!p && (ev.metaKey || ev.ctrlKey))) return;
      this.cerrarTip();
    }
    if (p !== this.sobre) { this.sobre = p; this.dibujar(); }
    if (!p) { this.tip.style.display = "none"; return; }
    const sx = p.x * this.t.k + this.t.x, sy = p.y * this.t.k + this.t.y;
    if (ev.metaKey || ev.ctrlKey) {
      this.tipFijo = p;
      this.tip.addClass("fijo");
      this.mostrarTip(p, sx, sy, true);
    } else {
      this.mostrarTip(p, sx, sy, false);
    }
  }

  cerrarTip() {
    this.tipFijo = null;
    this.tip.removeClass("fijo");
    this.tip.style.display = "none";
  }

  async mostrarTip(p, sx, sy, conAbstract) {
    const t = this.tip;
    t.empty();
    t.scrollTop = 0;
    t.createDiv({ cls: "grafo-ref-tip-titulo", text: p.n.titulo || "(sin título)" });
    t.createDiv({ cls: "grafo-ref-tip-meta", text: [rotulo(p.n), p.n.revista, `${p.n.citas || 0} citas`].filter(Boolean).join(" · ") });
    if (!conAbstract) t.createDiv({ cls: "grafo-ref-tip-meta", text: "Cmd: abstract · clic: detalle · doble clic: sus referencias" });
    t.style.display = "block";
    const colocar = () => {
      const x = Math.min(sx + 14, this.ancho - t.offsetWidth - 8), y = Math.min(sy + 14, this.alto - t.offsetHeight - 8);
      Object.assign(t.style, { left: Math.max(8, x) + "px", top: Math.max(8, y) + "px" });
    };
    colocar();
    if (conAbstract) {
      const a = await this.datos.abstract(p.w);
      if (this.tipFijo !== p) return;
      const div = t.createDiv({ cls: "grafo-ref-tip-abstract" });
      await MarkdownRenderer.render(this.app, secciones(a.md), div, a.fuente, this);
      colocar();
    }
  }

  seleccionar(p) {
    this.sel = p || null;
    this.dibujar();
    if (p) this.panelNodo(p); else this.panelVacio();
    this.pDetalle.click();
  }

  // --- panel lateral ---
  panelVacio() {
    const el = this.panel;
    el.empty();
    if (!this.grafo) { el.createEl("p", { text: "Abre el grafo desde una ficha, un apunte o un PDF (comando «Grafo de referencias de la nota activa»)." }); return; }
    const ul = el.createEl("ul");
    for (const t of ["Clic en un nodo: detalle, abstract y vecinos resaltados.", "Cmd + pasar: abstract (lleva el cursor al recuadro para desplazarlo).",
      "Doble clic: agrega sus referencias (otra vez: las quita).", "Arrastrar: mover nodo o desplazar; rueda: zoom.",
      "Ajustes: tamaño, color, niveles, filtros y «citado por»."])
      ul.createEl("li", { text: t });
    this.leyenda(el);
  }

  leyenda(el) {
    const ley = el.createDiv({ cls: "grafo-ref-leyenda" });
    if (this.aj.color === "año") {
      const años = this.rangoAños();
      const barra = ley.createDiv({ cls: "grafo-ref-gradiente" });
      barra.style.background = `linear-gradient(to right, ${this.aj.colorDesde}, ${this.aj.colorHasta})`;
      const ext = ley.createDiv({ cls: "grafo-ref-gradiente-ext" });
      ext.createSpan({ text: años.length ? String(años[0]) : "" });
      ext.createSpan({ text: this.aj.escalaAño === "percentil" ? "año (por percentiles)" : "año" });
      ext.createSpan({ text: años.length ? String(años[años.length - 1]) : "" });
      ley.createDiv({ text: "◯ borde: con ficha en el vault" });
    } else {
      ley.createDiv({ text: "● con ficha en el vault", cls: "grafo-ref-ley-vault" });
      ley.createDiv({ text: "● sin ficha", cls: "grafo-ref-ley-fuera" });
    }
    ley.createDiv({ text: "◯ retractado", cls: "grafo-ref-ley-retractado" });
    const tam = { vault: "citas en mi bibliografía (fichas que lo citan)", grafo: "citas dentro de este grafo",
      global: "citas globales (escala logarítmica)", fwci: "FWCI (impacto ajustado por área y año)", igual: "igual para todos" };
    ley.createDiv({ text: "Tamaño: " + tam[this.aj.tamaño] + "." });
  }

  panelAjustes() {
    const el = this.panelAj, aj = this.aj;
    el.empty();
    const campo = (etiqueta, crear, ayuda) => {
      const f = el.createDiv({ cls: "grafo-ref-campo" });
      f.createEl("label", { text: etiqueta });
      crear(f);
      if (ayuda) f.createDiv({ cls: "grafo-ref-ayuda", text: ayuda });
    };
    const cambiar = async (k, v, rehacer) => {
      aj[k] = v;
      await this.plugin.saveData(aj);
      if (!this.grafo) return;
      if (rehacer) await this.reconstruir();
      else { this.grafo.medir(aj); this.dibujar(); }
      this.panelAjustes();
      if (!this.sel) this.panelVacio();
    };
    const lista = (f, k, opciones, rehacer) => {
      const s = f.createEl("select", { cls: "dropdown" });
      for (const [v, t] of opciones) s.createEl("option", { value: String(v), text: t });
      s.value = String(aj[k]);
      s.onchange = () => cambiar(k, typeof AJUSTES[k] === "number" ? Number(s.value) : s.value, rehacer);
    };
    const numero = (f, k, min, max) => {
      const i = f.createEl("input", { type: "number" });
      Object.assign(i, { min, max, value: aj[k] });
      i.onchange = () => cambiar(k, Math.max(min, Math.min(max, Number(i.value) || min)), true);
    };
    campo("Tamaño del nodo", (f) => lista(f, "tamaño", [["vault", "Citas en mi bibliografía"], ["grafo", "Citas dentro del grafo"],
      ["global", "Citas globales"], ["fwci", "FWCI (impacto por área)"], ["igual", "Igual"]]),
      "Mi bibliografía: cuántas fichas del vault lo citan (solo las fichas ya procesadas con referencias_fichas.py).");
    campo("Color", (f) => lista(f, "color", [["vault", "Con ficha / sin ficha"], ["año", "Año de publicación"]]));
    if (aj.color === "año") {
      campo("Gradiente (antiguo → reciente)", (f) => {
        const fila = f.createDiv({ cls: "grafo-ref-fila" });
        for (const k of ["colorDesde", "colorHasta"]) {
          const i = fila.createEl("input", { type: "color" });
          i.value = aj[k];
          i.onchange = () => cambiar(k, i.value, false);
        }
      });
      campo("Escala de años", (f) => lista(f, "escalaAño", [["percentil", "Por percentiles (reparte los colores)"],
        ["lineal", "Lineal (del año mínimo al máximo)"]]),
        "Las referencias se concentran en pocos años: por percentiles cada tono tiene una cantidad parecida de nodos.");
    }
    campo("Nodos", (f) => lista(f, "nodos", [["todos", "Todos"], ["vault", "Solo con ficha en el vault"]], true));
    campo("Niveles", (f) => lista(f, "niveles", [[1, "1: sus referencias"], [2, "2: y las referencias de esas"],
      [3, "3: un nivel más"]], true), "Desde el nivel 2 consulta OpenAlex por los artículos que no están en la caché (queda guardado).");
    if (aj.niveles > 1) campo("Umbral (nivel 2 o más)", (f) => numero(f, "umbral", 1, 50),
      "Un artículo sin ficha aparece solo si lo citan al menos este número de nodos del grafo. Los con ficha aparecen siempre.");
    campo("Citado por", (f) => {
      const fila = f.createDiv({ cls: "grafo-ref-fila" });
      const c = fila.createEl("input", { type: "checkbox" });
      c.checked = aj.citadoPor;
      c.onchange = () => cambiar("citadoPor", c.checked, true);
      fila.createSpan({ text: "mostrar los artículos que citan al principal" });
    });
    if (aj.citadoPor) campo("Máximo de «citado por»", (f) => numero(f, "maxCitadoPor", 5, 200), "Los más citados primero.");
    campo("Máximo de nodos", (f) => numero(f, "maxNodos", 20, 1000),
      "Si se supera, quedan el principal, los con ficha y los más citados dentro del grafo.");
  }

  async panelNodo(p) {
    const el = this.panel, n = p.n;
    el.empty();
    const v = this.grafo.vecinos.get(p.w) || new Set();
    const cita = [...v].filter((w) => (n.refs || []).includes(w)).length;
    cabeceraArticulo(el, this.datos, p.w, p.ficha, [["En este grafo", `cita a ${cita} · lo citan ${v.size - cita}`]]);
    const boton = botonesArticulo(this, el, p.w, p.ficha);
    if (p.nivel !== 0) boton(this.expandidos.has(p.w) ? "Quitar sus referencias" : "Agregar sus referencias", () => this.expandir(p));
    if (p.w !== this.raiz) boton("Usar como principal", () => this.mostrar(p.w));

    el.createEl("h5", { text: "Abstract" });
    await abstractArticulo(this, el.createDiv({ cls: "grafo-ref-abstract", text: "Cargando…" }), p.w, () => this.sel === p);
    el.createEl("h5", { text: "Editorial, cartas y erratas" });
    relacionesArticulo(this, el.createDiv({ text: "Consultando PubMed…" }), p.w, () => this.sel === p);
  }

  // Artículos sin ficha más citados: por las fichas del vault (toda la bibliografía) o dentro de este grafo.
  listaFaltantes(donde) {
    const d = this.datos, sinFicha = (w) => d.obras[w] && !d.obras[w].ausente && !d.fichaDe(w);
    const filas = donde === "grafo"
      ? [...(this.grafo?.nodos.values() || [])].filter((x) => !x.ficha).map((x) => [x.w, this.grafo.entrantes.get(x.w) || 0])
      : [...d.citasVault.entries()].filter(([w]) => sinFicha(w));
    return filas.filter(([, c]) => c >= 2)
      .sort((a, b) => b[1] - a[1] || (d.obras[b[0]].citas || 0) - (d.obras[a[0]].citas || 0));
  }

  panelFaltantes() {
    const el = this.panelFal, aj = this.aj, scroll = el.scrollTop;
    el.empty();
    window.requestAnimationFrame(() => { el.scrollTop = scroll; });
    const cab = el.createDiv({ cls: "grafo-ref-fila" });
    const s = cab.createEl("select", { cls: "dropdown" });
    s.createEl("option", { value: "vault", text: "Citados por mis fichas" });
    s.createEl("option", { value: "grafo", text: "Citados dentro de este grafo" });
    s.value = aj.faltantes;
    s.onchange = async () => { aj.faltantes = s.value; await this.plugin.saveData(aj); this.marcarFaltantes(); this.panelFaltantes(); };
    const fila = el.createDiv({ cls: "grafo-ref-fila" });
    const c = fila.createEl("input", { type: "checkbox" });
    c.checked = aj.resaltarFaltantes;
    c.onchange = async () => { aj.resaltarFaltantes = c.checked; await this.plugin.saveData(aj); this.marcarFaltantes(); };
    fila.createSpan({ text: "resaltar en el grafo los 10 primeros (borde punteado)" });
    const bt = el.createEl("button", { text: "Agregar los 10 primeros a la lista de lectura" });
    bt.onclick = async () => {
      bt.disabled = true;
      const r = await this.datos.agregarObrasALista(this.listaFaltantes(aj.faltantes).slice(0, 10).map(([w]) => w), (i, n) => bt.setText(`Agregando ${i} de ${n}…`));
      bt.setText("Agregar los 10 primeros a la lista de lectura");
      bt.disabled = false;
      new Notice(`Lista de lectura: ${r.agregados} agregados` + (r.ya ? `, ${r.ya} ya estaban` : "") +
        (r.fallan.length ? `, ${r.fallan.length} sin poder agregar (${[...new Set(r.fallan.map((f) => f[1]))].join("; ")})` : "") + ".", 8000);
    };
    el.createDiv({ cls: "grafo-ref-ayuda", text: aj.faltantes === "vault"
      ? "Artículos sin ficha citados por al menos 2 fichas del vault (cuentan las fichas con su lista de referencias en la caché). Son los candidatos a agregar."
      : "Artículos sin ficha con al menos 2 aristas entrantes en este grafo." });
    const filas = this.listaFaltantes(aj.faltantes).slice(0, 50);
    if (!filas.length) { el.createEl("p", { text: "Ninguno." }); return; }
    const ul = el.createDiv({ cls: "grafo-ref-faltantes" });
    for (const [w, cuenta] of filas) {
      const n = this.datos.obras[w], li = ul.createDiv({ cls: "grafo-ref-faltante" });
      const enGrafo = this.grafo?.nodos.get(w);
      const t = li.createDiv({ cls: "grafo-ref-faltante-texto" });
      t.createEl("b", { text: `${cuenta} · ${rotulo(n) || "s/a"}` });
      t.createSpan({ text: " " + (n.titulo || "") });
      if (enGrafo) { li.addClass("en-grafo"); t.onclick = () => this.seleccionar(enGrafo); }
      const b = li.createDiv({ cls: "grafo-ref-botones" });
      if (n.doi) b.createEl("button", { text: "Copiar DOI" }).onclick = async () => { await navigator.clipboard.writeText(n.doi); new Notice(`DOI copiado: ${n.doi}`); };
      const bd = b.createEl("button", { text: "Descargar" });
      bd.onclick = () => new Descarga(this, w, () => { bd.setText("✓ En el vault"); bd.disabled = true; }).open();
      const bl = b.createEl("button", { text: "☆ A la lista" });
      const d = this.datos, ponerTexto = () => bl.setText(d.enLista(n.pmid) ? "★ En la lista (quitar)" : "☆ A la lista");
      if (n.pmid) { bl.dataset.listaPmid = n.pmid; d.listaLectura().then(ponerTexto).catch(() => {}); }
      bl.onclick = async () => {
        bl.disabled = true;
        try {
          const pmid = await d.pmidDe(w);
          if (!pmid) new Notice("PubMed no tiene un PMID único para este artículo: no se puede agregar a la lista.");
          else if (d.enLista(pmid)) await d.quitarDeLista([pmid]);
          else { await d.agregarALista(pmid); bl.dataset.listaPmid = pmid; }
          bl.setText(d.enLista(pmid) ? "★ En la lista (quitar)" : "☆ A la lista");
        } catch (e) { new Notice(`No se pudo actualizar la lista: ${e.message}`); }
        bl.disabled = false;
      };
    }
  }

  marcarFaltantes() {
    this.faltantes = new Set(this.aj.resaltarFaltantes
      ? this.listaFaltantes(this.aj.faltantes).filter(([w]) => this.grafo?.nodos.has(w)).slice(0, 10).map(([w]) => w) : []);
    this.dibujar();
  }

  // Una ficha nueva (Descargar) o cambiada: vuelve a cruzar los nodos con las fichas y rehace la lista de faltantes,
  // para que un artículo ya agregado no se ofrezca de nuevo
  refrescarFichas() {
    if (this.panelFal) this.panelFaltantes();
    if (!this.grafo) return;
    for (const x of this.grafo.nodos.values()) x.ficha = this.datos.fichaDe(x.w);
    this.marcarFaltantes();
    if (this.sel) this.panelNodo(this.sel);
  }

  // --- dibujo ---
  animar() {
    if (this.raf) return;
    const ciclo = () => {
      this.raf = null;
      if (!this.grafo) return;
      this.grafo.paso();
      this.dibujar();
      if (this.grafo.alfa > 0.02) this.raf = requestAnimationFrame(ciclo);
    };
    this.raf = requestAnimationFrame(ciclo);
  }

  colores() {
    const s = getComputedStyle(this.contentEl), v = (k) => s.getPropertyValue(k).trim();
    return { fondo: v("--background-primary"), texto: v("--text-normal"), tenue: v("--text-faint"),
      acento: v("--interactive-accent"), error: v("--text-error"), linea: v("--background-modifier-border-hover") || v("--text-faint") };
  }

  rangoAños() {
    if (!this.grafo) return [];
    return [...this.grafo.nodos.values()].map((x) => x.n.año).filter(Boolean).sort((a, b) => a - b);
  }

  // función año → color según la escala elegida
  colorAño() {
    const años = this.rangoAños(), aj = this.aj, a = hexRgb(aj.colorDesde), b = hexRgb(aj.colorHasta);
    if (!años.length) return () => null;
    const min = años[0], max = años[años.length - 1];
    const pos = (y) => {
      if (aj.escalaAño === "lineal") return max === min ? 1 : (y - min) / (max - min);
      let lo = 0, hi = años.length;          // percentil: fracción de años menores o iguales
      while (lo < hi) { const m = (lo + hi) >> 1; if (años[m] <= y) lo = m + 1; else hi = m; }
      return años.length === 1 ? 1 : (lo - 1) / (años.length - 1);
    };
    return (y) => {
      if (!y) return null;
      const t = pos(y);
      return `rgb(${a.map((c, i) => Math.round(c + (b[i] - c) * t)).join(",")})`;
    };
  }

  dibujar() {
    const ctx = this.ctx;
    if (!ctx || !this.ancho) return;
    const c = this.colores();
    ctx.save();
    ctx.fillStyle = c.fondo;
    ctx.fillRect(0, 0, this.ancho, this.alto);
    if (!this.grafo) { ctx.restore(); return; }
    const { x, y, k } = this.t, foco = this.sel || null;
    const cerca = foco ? new Set([foco.w, ...(this.grafo.vecinos.get(foco.w) || [])]) : null;
    const porAño = this.aj.color === "año" ? this.colorAño() : null;
    ctx.translate(x, y);
    ctx.scale(k, k);
    // aristas (flecha hacia el citado)
    for (const { a, b } of this.grafo.aristas) {
      const activa = foco && (a === foco || b === foco);
      ctx.globalAlpha = foco ? (activa ? 0.9 : 0.05) : 0.3;
      ctx.strokeStyle = activa ? c.acento : c.linea;
      ctx.fillStyle = ctx.strokeStyle;
      ctx.lineWidth = (activa ? 1.6 : 1) / k;
      const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, ux = dx / d, uy = dy / d;
      const ex = b.x - ux * (b.r + 2), ey = b.y - uy * (b.r + 2);
      ctx.beginPath(); ctx.moveTo(a.x + ux * a.r, a.y + uy * a.r); ctx.lineTo(ex, ey); ctx.stroke();
      const s = 6 / Math.sqrt(k);
      ctx.beginPath(); ctx.moveTo(ex, ey);
      ctx.lineTo(ex - ux * s - uy * s * 0.5, ey - uy * s + ux * s * 0.5);
      ctx.lineTo(ex - ux * s + uy * s * 0.5, ey - uy * s - ux * s * 0.5);
      ctx.closePath(); ctx.fill();
    }
    // nodos
    const fuente = Math.max(9, 11 / Math.sqrt(k));
    ctx.textAlign = "center";
    ctx.textBaseline = "bottom";
    const orden = [...this.grafo.nodos.values()].sort((p, q) => (p.ficha ? 1 : 0) - (q.ficha ? 1 : 0));
    for (const p of orden) {
      const dest = p === foco || p === this.sobre || p.nivel === 0;
      ctx.globalAlpha = cerca && !cerca.has(p.w) ? 0.15 : 1;
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, 2 * Math.PI);
      ctx.fillStyle = porAño ? porAño(p.n.año) || c.tenue : p.ficha ? c.acento : c.tenue;
      ctx.fill();
      if (porAño && p.ficha) { ctx.lineWidth = 2.5 / k; ctx.strokeStyle = c.texto; ctx.stroke(); }
      if (this.faltantes?.has(p.w)) {             // faltante más citado: anillo punteado
        ctx.beginPath(); ctx.arc(p.x, p.y, p.r + 5 / k, 0, 2 * Math.PI);
        ctx.setLineDash([4 / k, 3 / k]); ctx.lineWidth = 2 / k; ctx.strokeStyle = c.acento; ctx.stroke(); ctx.setLineDash([]);
      }
      if (retractado(p.n)) { ctx.lineWidth = 3 / k; ctx.strokeStyle = c.error; ctx.stroke(); }
      if (dest) {
        ctx.beginPath(); ctx.arc(p.x, p.y, p.r + 3 / k, 0, 2 * Math.PI);
        ctx.lineWidth = 2 / k; ctx.strokeStyle = c.texto; ctx.stroke();
      }
    }
    // rótulos después de todos los nodos, para que ningún nodo los tape; los destacados al final.
    // Con el zoom alejado solo los nodos grandes, los vecinos del seleccionado y los destacados.
    for (const p of orden.sort((p, q) => (p === foco || p === this.sobre) - (q === foco || q === this.sobre))) {
      const dest = p === foco || p === this.sobre || p.nivel === 0;
      if (!(dest || (cerca && cerca.has(p.w)) || k > 1.4 || p.r * k >= 13)) continue;
      ctx.globalAlpha = cerca && !cerca.has(p.w) ? 0.25 : 1;
      ctx.font = `${dest ? "600 " : ""}${fuente}px var(--font-interface, sans-serif)`;
      ctx.lineWidth = 3 / k;
      ctx.strokeStyle = c.fondo;                     // halo del color de fondo: el rótulo se lee sobre aristas y nodos
      ctx.strokeText(rotulo(p.n) || "s/a", p.x, p.y - p.r - 3);
      ctx.fillStyle = c.texto;
      ctx.fillText(rotulo(p.n) || "s/a", p.x, p.y - p.r - 3);
    }
    ctx.restore();
  }
}

// --- descargar: agregar_articulo.py en dos pasos (propuesta y --ejecutar), como en el Procedimiento agregar artículo --
// Buscador de carpetas del vault (como «Mover archivo a…» de Obsidian): se escribe parte del nombre y se elige
class ElegirCarpeta extends FuzzySuggestModal {
  constructor(app, alElegir) {
    super(app);
    this.alElegir = alElegir;
    this.setPlaceholder("Carpeta donde queda el PDF…");
  }
  getItems() {
    return this.app.vault.getAllLoadedFiles()
      .filter((f) => f instanceof TFolder && !f.isRoot() && !/(^|\/)\./.test(f.path) && !f.path.startsWith("00 Sistema"))
      .sort((a, b) => a.path.localeCompare(b.path));
  }
  getItemText(f) { return f.path; }
  onChooseItem(f) { this.alElegir(f); }
}

class Descarga extends Modal {
  // `obra`: para un artículo que no está en la caché de OpenAlex (resultado del buscador PubMed):
  // {autor, año, titulo, doi, pmid, pmcid, fuente: "PubMed"}
  constructor(vista, w, alAgregar, obra) {
    super(vista.app);
    this.vista = vista;
    this.w = w;
    this.n = obra || vista.datos.obras[w];
    this.alAgregar = alAgregar;
  }

  onOpen() {
    const el = this.contentEl, n = this.n, d = this.vista.datos;
    this.titleEl.setText("Descargar al vault");
    el.addClass("grafo-ref-descarga");
    el.createEl("p", { text: `${rotulo(n)}. ${n.titulo || ""}` });
    this.ident = n.doi || n.pmid || n.titulo;
    const acceso = n.fuente === "PubMed" ? (n.pmcid ? ` · en PMC (${n.pmcid})` : "")
      : n.oa && n.oa !== "closed" ? ` · acceso abierto (${n.oa})` : " · sin acceso abierto según OpenAlex";
    el.createEl("p", { cls: "grafo-ref-ayuda", text: `Identificador: ${this.ident}` + acceso });
    const f1 = el.createDiv({ cls: "grafo-ref-campo" });
    f1.createEl("label", { text: "Carpeta del vault donde queda el PDF" });
    const fc = f1.createDiv({ cls: "grafo-ref-carpeta" });
    this.carpeta = fc.createEl("input", { type: "text", value: this.carpetaRaiz() });
    fc.createEl("button", { text: "Elegir en el vault…" }).onclick = () =>
      new ElegirCarpeta(this.app, (c) => { this.carpeta.value = c.path; }).open();
    f1.createDiv({ cls: "grafo-ref-ayuda", text: "Por omisión, la del artículo principal (del grafo o del panel lateral) o, en el buscador, la última usada. Debe existir." });
    const f2 = el.createDiv({ cls: "grafo-ref-fila" });
    this.conRefs = f2.createEl("input", { type: "checkbox" });
    this.conRefs.checked = true;
    f2.createSpan({ text: "después, sus referencias y métricas (referencias_fichas.py --solo-vault)" });
    const bot = el.createDiv({ cls: "grafo-ref-botones" });
    this.bRevisar = bot.createEl("button", { text: "1. Revisar (propuesta, sin cambios)", cls: "mod-cta" });
    this.bAgregar = bot.createEl("button", { text: "2. Agregar al vault" });
    this.bAgregar.disabled = true;
    this.opciones = el.createDiv({ cls: "grafo-ref-opciones" });
    this.log = el.createEl("pre", { cls: "grafo-ref-log" });
    this.aceptar = [];
    this.bRevisar.onclick = () => this.revisar();
    this.bAgregar.onclick = () => this.agregar();
  }

  // `carpeta` de la ficha del artículo principal; si no la tiene, la carpeta de su PDF
  carpetaRaiz() {
    const d = this.vista.datos, raiz = this.vista.raiz && d.fichaDe(this.vista.raiz);
    if (!raiz) return this.vista.carpetaDescarga || "";
    const c = this.app.metadataCache.getFileCache(raiz)?.frontmatter?.carpeta;
    return String(c || d.pdfDe(raiz)?.parent?.path || "");
  }

  // Propuesta; con extra, las opciones que resuelven un paso detenido (--sigla, --institucional, --navegador, --pdf).
  // El PDF queda en /tmp/agregar_articulo/<id>/ y el paso --ejecutar lo reutiliza: solo --aceptar y --autor se repiten allí.
  async revisar(extra = []) {
    this.opciones.empty();
    this.log.setText("");
    const carpeta = this.carpeta.value.trim().replace(/^\/+|\/+$/g, "");
    if (!(this.app.vault.getAbstractFileByPath(carpeta) instanceof TFolder)) {
      this.escribir(`✗ La carpeta «${carpeta}» no existe en el vault: elígela con «Elegir en el vault…».\n`);
      return;
    }
    this.carpeta.value = carpeta;
    this.bRevisar.disabled = this.bAgregar.disabled = true;
    const { codigo, salida } = await this.correr([AGREGAR, this.ident, "--carpeta", this.carpeta.value.trim(), ...extra, ...this.aceptar]);
    const destino = /^\s*→ (.+\.pdf)\s*$/m.exec(salida);
    this.destino = destino && destino[1];
    if (codigo === 0 && /Propuesta, sin cambios/.test(salida) && this.destino) {
      this.escribir("\n✓ Propuesta lista: revisa el nombre y la carpeta, y usa «2. Agregar al vault».\n");
      this.bAgregar.disabled = false;
      this.bAgregar.addClass("mod-cta");
    } else {
      this.ofrecer(salida);
    }
    this.bRevisar.disabled = false;
  }

  // Salidas para un paso detenido; cada una la decide quien usa la ventana (una sigla nueva la aprueba el usuario).
  ofrecer(salida) {
    const el = this.opciones, boton = (cont, txt, fn) => { const b = cont.createEl("button", { text: txt }); b.onclick = fn; return b; };
    let alguna = false;
    if (/Detenido \(SIGLA_FALTA\)/.test(salida)) {
      alguna = true;
      const m = /Sigla propuesta: `([^`]+)`, por ([^;.]+)(?:; alternativa `([^`]+)`)?/.exec(salida);
      const f = el.createDiv({ cls: "grafo-ref-campo" });
      f.createEl("label", { text: "La revista no tiene sigla en Siglas de revistas" });
      const fila = f.createDiv({ cls: "grafo-ref-fila" });
      const i = fila.createEl("input", { type: "text", value: m ? m[1] : "" });
      boton(fila, "Aprobar sigla y repetir", () => i.value.trim() && this.revisar(["--sigla", i.value.trim()]));
      f.createDiv({ cls: "grafo-ref-ayuda", text: (m ? `Propuesta por ${m[2]}` + (m[3] ? `; alternativa ${m[3]}` : "") + ". " : "") +
        "Queda en el glosario como aprobada por ti (reglas de «Cómo se asigna una sigla»)." });
    }
    if (/Detenido \((REVISAR|SIGLA_NO_APROBADA)\)/.test(salida)) {
      alguna = true;
      const f = el.createDiv({ cls: "grafo-ref-campo" });
      f.createEl("label", { text: "El nombre quedó para revisar (avisos arriba)" });
      boton(f, "El nombre está bien: aceptar y repetir", () => { this.aceptar = ["--aceptar"]; this.revisar(); });
      // Autor mal leído o grupo sin nombre corto: se corrige aquí (--autor se repite en --ejecutar, como --aceptar)
      const au = /· autor (.+?)(?: · DOI | · PMID |\s*$)/m.exec(salida);
      const fa = el.createDiv({ cls: "grafo-ref-campo" });
      fa.createEl("label", { text: "Autor del nombre (apellido o nombre corto del grupo)" });
      const filaA = fa.createDiv({ cls: "grafo-ref-fila" });
      const ia = filaA.createEl("input", { type: "text", value: au ? au[1].trim() : "" });
      boton(filaA, "Corregir autor y aceptar", () => {
        const v = ia.value.trim();
        if (!v || /[_\/\\:*?"<>|#^\[\]]/.test(v)) { new Notice("El autor no puede estar vacío ni llevar «_», «/» ni caracteres prohibidos."); return; }
        this.aceptar = ["--aceptar", "--autor", v];
        this.revisar();
      });
      fa.createDiv({ cls: "grafo-ref-ayuda", text: "Un grupo con nombre propio reconocible conviene agregarlo también a «Grupos de autores» en Siglas de revistas, para los próximos." });
    }
    if (/no se consiguió el PDF|no apareció un PDF nuevo|material suplementario/.test(salida)) {
      alguna = true;
      const f = el.createDiv({ cls: "grafo-ref-campo" });
      f.createEl("label", { text: "No se consiguió el PDF" });
      const fila = f.createDiv({ cls: "grafo-ref-botones" });
      boton(fila, "Acceso institucional", () => this.revisar(["--institucional"]));
      boton(fila, "Bajarlo en el navegador (ego lite)", () => this.revisar(["--navegador"]));
      const archivo = fila.createEl("input", { type: "file", attr: { accept: "application/pdf" } });
      archivo.style.display = "none";
      archivo.onchange = () => {
        const f0 = archivo.files[0];
        const ruta = f0 && (f0.path || require("electron").webUtils?.getPathForFile(f0));
        if (ruta) this.revisar(["--pdf", ruta]);
      };
      boton(fila, "Elegir un PDF…", () => archivo.click());
      f.createDiv({ cls: "grafo-ref-ayuda", text: "Institucional: OpenAthens con la sesión de ego-browser (si venció, se abre la ventana para entrar con tu cuenta y la descarga sigue sola). " +
        "Navegador: ego-browser abre el artículo y pulsa «PDF» como un usuario; si pide una verificación, avisa: la marcas tú, devuelves el control y sigue solo (espera hasta 10 min)." });
    }
    if (!alguna) this.escribir("\n✗ Detenido por otro motivo (ver arriba): resolverlo con la skill agregar-articulo.\n");
  }

  async agregar() {
    this.bRevisar.disabled = this.bAgregar.disabled = true;
    this.opciones.empty();
    const { codigo, salida } = await this.correr([AGREGAR, this.ident, "--carpeta", this.carpeta.value.trim(), ...this.aceptar, "--ejecutar"]);
    if (codigo !== 0) { this.escribir("\n✗ El script terminó con error (ver arriba).\n"); this.bRevisar.disabled = false; return; }
    // Zotero cerrado u otro fallo al agregarlo: el script termina sin error, pero el aviso no debe perderse al cerrar
    const sinZotero = /· Zotero: no agregado/.test(salida);
    const ficha = this.destino.split("/").pop().replace(/\.pdf$/i, "") + " Ficha";
    if (this.conRefs.checked) await this.correr([SCRIPT, "--ficha", ficha, "--solo-vault"]);
    await this.indexada(`${FICHAS}/${ficha}.md`);
    this.vista.carpetaDescarga = this.carpeta.value.trim();   // el buscador la propone la próxima vez
    await this.vista.datos.cargar();
    this.vista.refrescarFichas();
    this.alAgregar?.();
    if (sinZotero) {
      const id = this.n.doi ? `doi ${this.n.doi}` : this.n.pmid ? `pmid ${this.n.pmid}` : "";
      this.escribir("\n⚠ PDF y ficha en el vault, pero NO quedó en Zotero (¿Zotero cerrado?)." + (id ? " Con Zotero abierto:\n" +
        `zotero-cli --json add ${id} -c "${ZOTERO_RAIZ}/${this.carpeta.value.trim()}" --create-collections --if-exists file --attach-mode none\n` : "\n"));
      new Notice(`Agregado al vault, pero no a Zotero: ${ficha}`, 10000);
      return;   // la ventana queda abierta con la salida
    }
    new Notice(`Agregado al vault: ${ficha}`);
    this.close();   // el aviso confirma; si algo falló, la ventana sigue abierta con la salida
  }

  // Espera a que Obsidian indexe las propiedades de la ficha nueva (evento «resolved», sin temporizadores, que con
  // Obsidian en segundo plano se vuelven lentos). Tope: 3 rondas de indexado; si no alcanza, el «resolved» del plugin
  // refresca después.
  indexada(ruta) {
    const mc = this.app.metadataCache, lista = () => {
      const f = this.app.vault.getAbstractFileByPath(ruta), fm = f && mc.getFileCache(f)?.frontmatter;
      return !!fm && (!this.conRefs.checked || fm.openalex !== undefined);
    };
    if (lista()) return Promise.resolve();
    return new Promise((res) => {
      let n = 0;
      const fin = () => { mc.offref(ref); window.clearTimeout(t); res(); };
      const ref = mc.on("resolved", () => { if (lista() || ++n >= 3) fin(); });
      const t = window.setTimeout(fin, 8000);   // por si OpenAlex no tiene el artículo y no hay más indexado
    });
  }

  escribir(t) {
    this.log.appendText(t);
    this.log.scrollTop = this.log.scrollHeight;
  }

  correr(args) { return correrScript(this.app, args, (t) => this.escribir(t)); }
}

// python3 desde un zsh de inicio interactivo (pyenv se activa en .zshrc), en la raíz del vault; -u para ver la salida
// mientras corre (con -I no vale PYTHONUNBUFFERED). `escribir` recibe el comando y su salida.
function correrScript(app, args, escribir) {
  const base = app.vault.adapter.getBasePath();
  escribir(`$ python3 -I ${args.map((a) => (/\s/.test(a) ? `"${a}"` : a)).join(" ")}\n`);
  return new Promise((res) => {
    let salida = "";
    const p = require("child_process").spawn("/bin/zsh", ["-lic", 'cd "$1" && shift && exec python3 -I -u "$@"', "zsh", base, ...args]);
    const leer = (b) => { const t = b.toString(); salida += t; escribir(t); };
    p.stdout.on("data", leer);
    p.stderr.on("data", leer);
    p.on("close", (codigo) => res({ codigo, salida }));
    p.on("error", (e) => res({ codigo: -1, salida: String(e) }));
  });
}

// Enviar la lista de lectura a Zotero con zotero-cli (el mismo que usa texto_completo.py): un artículo por llamada,
// sin duplicar (--if-exists file: si ya está, solo lo agrega a la colección) y sin adjuntar PDF.
function argsZotero(r, coleccion, porDoi = false) {
  const [tipo, id] = r.pmid && !porDoi ? ["pmid", r.pmid] : ["doi", r.doi];
  return ["--json", "add", tipo, id, "-c", coleccion, "--create-collections", "--if-exists", "file", "--attach-mode", "none"];
}

// Salida de `zotero-cli --json`: {ok, texto}; puede haber avisos antes del JSON
function leerSalidaZotero(salida, codigo) {
  const i = salida.startsWith("{") ? 0 : salida.indexOf("\n{") + 1;
  if (i > 0 || salida.startsWith("{")) {
    try {
      const j = JSON.parse(salida.slice(i).trim());
      if (j.error) return { ok: false, texto: String(j.error.message || j.error).trim() };
      const t = j.data && typeof j.data === "object" ? j.data.text || "" : String(j.data ?? "");
      return { ok: j.ok !== false, texto: t.replace(/\s+/g, " ").slice(0, 160) };
    } catch (e) { /* no era JSON completo: sigue abajo */ }
  }
  const ult = salida.trim().split("\n").filter(Boolean).pop();
  return { ok: false, texto: (ult || `sin salida (código ${codigo})`).slice(0, 300) };
}

// ¿Zotero abierto, con la conexión local? Con http de node: desde Obsidian, fetch no llega (CORS) y requestUrl no se probó.
function pingZotero() {
  return new Promise((res) => {
    const q = require("http").get(ZOTERO_PING, (r) => { r.resume(); res(r.statusCode === 200); });
    q.on("error", () => res(false));
    q.setTimeout(5000, () => { q.destroy(); res(false); });
  });
}

function correrZotero(args, tope = 180000) {
  const os = require("os"), fs = require("fs"), path = require("path");
  const local = path.join(os.homedir(), ".local", "bin", "zotero-cli");
  const exe = fs.existsSync(local) ? local : "zotero-cli";
  return new Promise((res) => {
    let salida = "", fin = false;
    const cerrar = (r) => { if (!fin) { fin = true; clearTimeout(t); res(r); } };
    const p = require("child_process").spawn(exe, args, { env: { ...process.env, PATH: `${process.env.PATH || ""}:/opt/homebrew/bin:${path.dirname(local)}` } });
    const t = setTimeout(() => { p.kill(); cerrar({ ok: false, texto: "zotero-cli no respondió" }); }, tope);
    p.stdout.on("data", (b) => { salida += b; });
    p.stderr.on("data", (b) => { salida += b; });
    p.on("close", (codigo) => cerrar(leerSalidaZotero(salida, codigo)));
    p.on("error", (e) => cerrar({ ok: false, texto: e.code === "ENOENT" ? "zotero-cli no está instalado (ver Scripts.md)" : String(e) }));
  });
}

// Descargar todos los de la lista de lectura: una propuesta por artículo (agregar_articulo.py sin --ejecutar), una tabla y
// una sola confirmación para agregar los que tienen propuesta lista. Lo que se detiene (sigla nueva, nombre para revisar,
// sin PDF abierto, duplicado) no se resuelve aquí, porque son decisiones del usuario: queda marcado en la lista y se
// atiende con «Descargar» de ese artículo.
class DescargaMasiva extends Modal {
  constructor(vista, regs, alTerminar) {
    super(vista.app);
    this.vista = vista;
    this.regs = regs;
    this.alTerminar = alTerminar;
    this.filas = regs.map((r) => ({ r, ident: r.doi || r.pmid || r.titulo, estado: "", destino: "", ok: false }));
    this.ocupado = false;
  }

  onOpen() {
    const el = this.contentEl;
    this.titleEl.setText("Descargar todos los de la lista");
    el.addClass("grafo-ref-descarga");
    el.createEl("p", { text: `${this.filas.length} artículos de la lista no están en el vault. Se prepara la propuesta de cada uno sin tocar el vault, ` +
      "y después se agregan juntos con una sola confirmación." });
    const f1 = el.createDiv({ cls: "grafo-ref-campo" });
    f1.createEl("label", { text: "Carpeta del vault donde quedan los PDF" });
    const fc = f1.createDiv({ cls: "grafo-ref-carpeta" });
    this.carpeta = fc.createEl("input", { type: "text", value: this.vista.carpetaDescarga || "" });
    fc.createEl("button", { text: "Elegir en el vault…" }).onclick = () => new ElegirCarpeta(this.app, (c) => { this.carpeta.value = c.path; }).open();
    f1.createDiv({ cls: "grafo-ref-ayuda", text: "Todos van a la misma carpeta; debe existir." });
    const f2 = el.createDiv({ cls: "grafo-ref-fila" });
    this.conRefs = f2.createEl("input", { type: "checkbox" });
    this.conRefs.checked = true;
    f2.createSpan({ text: "después de cada uno, sus referencias y métricas (referencias_fichas.py --solo-vault)" });
    const bot = el.createDiv({ cls: "grafo-ref-botones" });
    this.bRevisar = bot.createEl("button", { text: "1. Revisar todos (propuestas, sin cambios)", cls: "mod-cta" });
    this.bAgregar = bot.createEl("button", { text: "2. Agregar los que tienen propuesta" });
    this.bAgregar.disabled = true;
    this.estado = el.createDiv({ cls: "grafo-ref-meta" });
    this.tabla = el.createEl("table", { cls: "grafo-ref-props grafo-ref-masiva" });
    const det = el.createEl("details");
    det.createEl("summary", { text: "Salida de los scripts" });
    this.log = det.createEl("pre", { cls: "grafo-ref-log" });
    this.pintar();
    this.bRevisar.onclick = () => this.revisar();
    this.bAgregar.onclick = () => this.agregar();
  }

  onClose() { this.cancelado = true; }

  pintar() {
    this.tabla.empty();
    for (const f of this.filas) {
      const tr = this.tabla.createEl("tr");
      tr.createEl("td", { text: `${rotulo({ autor: f.r.autor, año: f.r.anio })}. ${(f.r.titulo || "").slice(0, 90)}` });
      tr.createEl("td", { text: f.estado || "—" });
      if (f.destino) tr.createEl("td", { text: f.destino.split("/").pop() });
    }
  }

  escribir(t) { this.log.appendText(t); }

  carpetaValida() {
    const c = this.carpeta.value.trim().replace(/^\/+|\/+$/g, "");
    if (!(this.app.vault.getAbstractFileByPath(c) instanceof TFolder)) { new Notice(`La carpeta «${c}» no existe en el vault.`); return null; }
    this.carpeta.value = c;
    return c;
  }

  // Motivo corto de una propuesta detenida; la salida completa queda en el registro
  motivo(salida) {
    if (/Detenido \(SIGLA_FALTA\)/.test(salida)) return "la revista no tiene sigla: aprobarla con «Descargar»";
    if (/Detenido \((REVISAR|SIGLA_NO_APROBADA)\)/.test(salida)) return "nombre para revisar: usar «Descargar»";
    if (/ya tiene ficha/.test(salida)) return "ya tiene ficha en el vault";
    if (/no se consiguió el PDF|no apareció un PDF nuevo|material suplementario/.test(salida)) return "sin PDF abierto: usar «Descargar» (institucional o navegador)";
    return "detenido por otro motivo: usar «Descargar»";
  }

  async revisar() {
    const carpeta = this.carpetaValida();
    if (!carpeta || this.ocupado) return;
    this.ocupado = true;
    this.bRevisar.disabled = this.bAgregar.disabled = true;
    this.log.setText("");
    let n = 0;
    for (const f of this.filas) {
      if (this.cancelado) break;
      this.estado.setText(`Revisando ${++n} de ${this.filas.length}…`);
      f.estado = "revisando…";
      this.pintar();
      const { codigo, salida } = await correrScript(this.app, [AGREGAR, f.ident, "--carpeta", carpeta, "--sin-institucional"], (t) => this.escribir(t));   // sin descargas masivas por la sesión de la U.
      const destino = /^\s*→ (.+\.pdf)\s*$/m.exec(salida);
      f.destino = destino ? destino[1] : "";
      f.ok = codigo === 0 && /Propuesta, sin cambios/.test(salida) && !!f.destino;
      f.estado = f.ok ? "propuesta lista" : "✗ " + this.motivo(salida);
      this.pintar();
    }
    const listos = this.filas.filter((f) => f.ok).length;
    this.estado.setText(`${listos} de ${this.filas.length} con propuesta lista; el resto queda marcado en la lista.`);
    await this.vista.datos.marcarDescargas(this.filas.map((f) => [f.r.pmid, f.ok ? null : f.estado.replace(/^✗ /, "")]));
    this.bRevisar.disabled = false;
    this.bAgregar.disabled = !listos;
    if (listos) this.bAgregar.addClass("mod-cta");
    this.ocupado = false;
  }

  async agregar() {
    const carpeta = this.carpetaValida(), listos = this.filas.filter((f) => f.ok);
    if (!carpeta || !listos.length || this.ocupado) return;
    this.ocupado = true;
    this.bRevisar.disabled = this.bAgregar.disabled = true;
    let hechos = 0, sinZotero = [];
    for (const f of listos) {
      if (this.cancelado) break;
      this.estado.setText(`Agregando ${hechos + 1} de ${listos.length}…`);
      f.estado = "agregando…";
      this.pintar();
      const { codigo, salida } = await correrScript(this.app, [AGREGAR, f.ident, "--carpeta", carpeta, "--ejecutar"], (t) => this.escribir(t));
      if (codigo !== 0) { f.ok = false; f.estado = "✗ el script terminó con error (ver la salida)"; this.pintar(); continue; }
      const ficha = f.destino.split("/").pop().replace(/\.pdf$/i, "") + " Ficha";
      if (this.conRefs.checked) await correrScript(this.app, [SCRIPT, "--ficha", ficha, "--solo-vault"], (t) => this.escribir(t));
      f.ok = false;
      f.listo = true;
      f.estado = "✓ agregado";
      if (/· Zotero: no agregado/.test(salida)) { f.estado = "✓ agregado, pero NO está en Zotero"; sinZotero.push(f); }
      hechos++;
      this.pintar();
    }
    this.vista.carpetaDescarga = carpeta;
    await this.vista.datos.cargar();
    this.vista.refrescarFichas();
    await this.vista.datos.marcarDescargas(this.filas.filter((f) => f.listo || f.estado.startsWith("✗")).map((f) => [f.r.pmid, f.listo ? null : f.estado.replace(/^✗ /, "")]));
    this.alTerminar?.();
    const fallan = listos.length - hechos;
    this.estado.setText(`${hechos} agregados` + (fallan ? `, ${fallan} con error` : "") +
      (sinZotero.length ? `; ${sinZotero.length} sin Zotero (¿Zotero cerrado?): agregarlos después con zotero-cli` : "") + ".");
    new Notice(`Descarga masiva: ${hechos} agregados al vault` + (fallan ? `, ${fallan} con error` : "") + ".", 8000);
    this.bRevisar.disabled = false;
    this.ocupado = false;
  }
}

// --- ficha del artículo: común al panel Detalle del grafo y al panel lateral --------------------------------------------
// Alerta de retractado, título, revista y tabla de métricas; `extra` son filas propias de quien la usa.
function cabeceraArticulo(el, d, w, ficha, extra = []) {
  const n = d.obras[w];
  if (retractado(n)) el.createDiv({ cls: "grafo-ref-alerta", text: `Artículo retractado (${n.retraccion ? n.retraccion.motivo : "OpenAlex, sin contrastar"}${n.retractado_desde ? "; detectado " + n.retractado_desde : ""})` });
  else if (n.retractado) el.createDiv({ cls: "grafo-ref-meta", text: `OpenAlex lo marca retractado, pero no lo es: ${n.retraccion.motivo}` });
  el.createEl("h4", { text: n.titulo || "(sin título)" });
  el.createDiv({ cls: "grafo-ref-meta", text: [rotulo(n), n.revista].filter(Boolean).join(" · ") });
  const tabla = el.createEl("table", { cls: "grafo-ref-props" });
  const fila = (k, v) => { if (v === undefined || v === null || v === "") return; const tr = tabla.createEl("tr"); tr.createEl("td", { text: k }); tr.createEl("td", { text: String(v) }); };
  fila("Tipo", n.tipo);
  fila("Citas globales", n.citas || 0);
  fila("FWCI", n.fwci !== undefined ? n.fwci.toFixed(2) : "");
  fila("Percentil", n.percentil !== undefined ? `${n.percentil} (su área y año)` : "");
  fila("Tema", n.tema);
  fila("Área", n.area);
  fila("Acceso abierto", n.oa);
  for (const [k, v] of extra) fila(k, v);
  fila("Fichas que lo citan", d.citasVault.get(w) || 0);
  fila("En el vault", ficha ? "con ficha" : "sin ficha");
  fila("Datos de OpenAlex", n.fecha);
}

// Botones comunes; devuelve la función que agrega otros al mismo grupo. `vista` da app, datos, raiz y refrescarFichas
// (los usa Descarga).
function botonesArticulo(vista, el, w, ficha) {
  const n = vista.datos.obras[w], bot = el.createDiv({ cls: "grafo-ref-botones" });
  const boton = (txt, fn, cta) => { const b = bot.createEl("button", { text: txt }); if (cta) b.addClass("mod-cta"); b.onclick = fn; return b; };
  const pdf = ficha && vista.datos.pdfDe(ficha);
  if (pdf) boton("Abrir PDF", async () => { const leaf = vista.app.workspace.openPopoutLeaf(); await leaf.openFile(pdf); }, true);
  if (!ficha) boton("Descargar", () => new Descarga(vista, w).open(), true);
  if (ficha) boton("Abrir ficha", () => vista.app.workspace.getLeaf("tab").openFile(ficha));
  if (n.doi) boton("Copiar DOI", async () => { await navigator.clipboard.writeText(n.doi); new Notice(`DOI copiado: ${n.doi}`); });
  if (n.pmid) boton("PubMed", () => window.open(`https://pubmed.ncbi.nlm.nih.gov/${n.pmid}/`));
  else if (n.doi) boton("Abrir DOI", () => window.open(`https://doi.org/${n.doi}`));
  return boton;
}

// Abstract en `el` (vacía el «Cargando…»); `vigente()` falso si mientras tanto se pasó a otro artículo.
async function abstractArticulo(vista, el, w, vigente) {
  const a = await vista.datos.abstract(w);
  if (!vigente()) return;
  el.empty();
  await MarkdownRenderer.render(vista.app, secciones(a.md), el, a.fuente, vista);
}

// Fecha local de hoy (AAAA-MM-DD) y objeto con las claves en orden alfabético (igual que sort_keys de la caché del script)
function hoy() {
  const d = new Date(), p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}
function ordenarProf(o) {
  if (Array.isArray(o)) return o.map(ordenarProf);
  if (o && typeof o === "object") return Object.fromEntries(Object.keys(o).sort().map((k) => [k, ordenarProf(o[k])]));
  return o;
}

// Editorial, comentarios, cartas, fe de erratas y suplementario (relaciones_fichas.py / PubMed / Europe PMC)
async function relacionesArticulo(vista, el, w, vigente) {
  const d = vista.datos, n = d.obras[w], reg = await d.relaciones(w);
  if (!vigente()) return;
  el.empty();
  if (!reg) {
    el.createDiv({ cls: "grafo-ref-ayuda", text: n.pmid ? "No se pudo consultar PubMed (sin red)." : "Sin PMID: no se consultó PubMed." });
    return;
  }
  const por = (t) => reg.comentarios.filter((x) => x.tipo === t);
  const fila = (cont, x) => {
    const r = cont.createDiv({ cls: "grafo-ref-item" + (x.pmid ? "" : " sin-enlace") });
    r.createSpan({ text: x.ref || `PMID ${x.pmid}` });
    if (x.pmid) { r.title = "Abrir en PubMed"; r.onclick = () => window.open(`https://pubmed.ncbi.nlm.nih.gov/${x.pmid}/`); }
  };
  const grupo = (titulo, lista, abierta) => {
    if (!lista.length) return;
    const g = seccion(el, `${titulo} (${lista.length})`, abierta), c = g.createDiv({ cls: "grafo-ref-lista" });
    for (const x of lista) fila(c, x);
  };
  grupo("Editoriales", por("editorial"), true);
  grupo("Comentarios de revista", por("comentario"), true);
  grupo("Fe de erratas", reg.erratas, true);
  grupo("Cartas al editor", por("carta"), false);
  if (!reg.comentarios.length && !reg.erratas.length) el.createDiv({ cls: "grafo-ref-ayuda", text: "PubMed no enlaza editoriales, cartas ni fe de erratas." });
  const su = el.createDiv({ cls: "grafo-ref-meta" });
  if (reg.pmcid) {
    su.setText(`En PMC (${reg.pmcid}): ${reg.suplementario ? "con material suplementario" : "sin material suplementario"}. `);
    su.createEl("a", { text: "Abrir en PMC", href: `https://pmc.ncbi.nlm.nih.gov/articles/${reg.pmcid}/${reg.suplementario ? "#supplementary-materials" : ""}` });
  } else su.setText("No está en PMC: el suplementario, si lo hay, está en la página de la revista (no consta aquí).");
  el.createDiv({ cls: "grafo-ref-ayuda", text: `Datos de PubMed y Europe PMC del ${reg.fecha}.` });
}

// Cita Vancouver (ICMJE / NLM) de un registro de la lista de lectura: hasta 6 autores y «et al»; las páginas abreviadas
function citaVancouver(r) {
  const aut = r.autores?.length ? (r.autores.length > 6 ? r.autores.slice(0, 6).join(", ") + ", et al" : r.autores.join(", ")) : r.autor || "";
  let pag = r.paginas || "";
  const m = /^(\d+)-(\d+)$/.exec(pag);
  if (m && m[1].length === m[2].length) {
    let i = 0;
    while (i < m[1].length - 1 && m[1][i] === m[2][i]) i++;
    pag = `${m[1]}-${m[2].slice(i)}`;
  }
  const loc = (r.volumen ? r.volumen + (r.numero ? `(${r.numero})` : "") : "") + (pag ? `:${pag}` : "");
  const fin = (t) => (/[?!.]$/.test(t) ? t : t + ".");
  return [aut && fin(aut), r.titulo && fin(r.titulo), r.revista && fin(r.revista), fin((r.fecha || r.anio || "") + (loc ? ";" + loc : ""))]
    .filter(Boolean).join(" ") + (r.doi ? ` doi:${r.doi}` : "") + (r.pmid ? ` PMID: ${r.pmid}` : "");
}

// Un registro en formato RIS (Zotero, EndNote…); «Apellido PJ» pasa a «Apellido, PJ» y los nombres de grupo quedan tal cual
function citaRIS(r) {
  const mes = { Jan: "01", Feb: "02", Mar: "03", Apr: "04", May: "05", Jun: "06", Jul: "07", Aug: "08", Sep: "09", Oct: "10", Nov: "11", Dec: "12" };
  const f = /^(\d{4})(?:\s+([A-Z][a-z]{2})(?:\s+(\d{1,2}))?)?/.exec(r.fecha || "");
  const da = f ? [f[1], f[2] && mes[f[2]], f[3] && f[3].padStart(2, "0")].filter(Boolean).join("/") : "";
  const sp = (r.paginas || "").split("-");
  let ep = sp[1] || "";
  if (ep && /^\d+$/.test(sp[0]) && /^\d+$/.test(ep) && ep.length < sp[0].length) ep = sp[0].slice(0, sp[0].length - ep.length) + ep;
  const L = ["TY  - JOUR"];
  for (const n of r.autores || []) {
    const m = !(r.colectivos || []).includes(n) && /^(.+?)\s+([A-Z]{1,5})$/.exec(n);
    L.push("AU  - " + (m ? `${m[1]}, ${m[2]}` : n));
  }
  const campos = [["TI", r.titulo], ["JO", r.revista], ["PY", r.anio], ["DA", da], ["VL", r.volumen], ["IS", r.numero], ["SP", sp[0]], ["EP", ep],
    ["DO", r.doi], ["AN", r.pmid && `PMID:${r.pmid}`], ["UR", r.pmid && `https://pubmed.ncbi.nlm.nih.gov/${r.pmid}/`], ["N1", r.pmcid && `PMCID: ${r.pmcid}`]];
  for (const [k, v] of campos) if (v) L.push(`${k}  - ${v}`);
  L.push("ER  - ");
  return L.join("\n");
}

// La ficha del vault de un artículo de PubMed `a` ({pmid, doi, …}), por PMID o por DOI; null si no está
function fichaPubmed(d, a) {
  return d.fichas.pmid.get(a.pmid)?.file || (a.doi && d.fichas.doi.get(a.doi.toLowerCase())) || null;
}

// Estado de un artículo de la lista según su ficha de PDF (solo lectura: `estado_lectura` lo anota el usuario a mano y
// `apunte` lo escribe el flujo del apunte). `fm` son las propiedades de la ficha (null si no hay ficha). Devuelve
// {categoria, lectura, apunte}: categoria es "sin-descargar", "en-vault", "con-apunte" o "leido" (leído o revisado, con o
// sin apunte); apunte es el nombre de la nota sin corchetes ni alias.
function estadoLista(fm) {
  if (!fm) return { categoria: "sin-descargar", lectura: "", apunte: "" };
  const lectura = String(fm.estado_lectura ?? "").trim();
  const apunte = String(fm.apunte ?? "").replace(/^\s*\[\[|\]\]\s*$/g, "").split("|")[0].trim();
  const categoria = /^(leído|leido|revisado)$/i.test(lectura) ? "leido" : apunte ? "con-apunte" : "en-vault";
  return { categoria, lectura, apunte };
}
const FILTROS_LISTA = [["todos", "Todos"], ["sin-descargar", "Sin descargar"], ["en-vault", "En el vault, sin apunte"], ["con-apunte", "Con apunte"], ["leido", "Leídos"]];

// Un artículo de PubMed (resultado del buscador o recomendado): título que abre PubMed, marca «en el vault» con su
// enlace, y Descargar / Copiar DOI. `meta`: textos que van delante del tipo y los identificadores. `vista` debe tener
// `app`, `datos`, `raiz` y `carpetaDescarga` (lo que usa Descarga). Devuelve el elemento del artículo.
function itemPubmed(vista, cont, a, ficha, meta = []) {
  const li = cont.createDiv({ cls: "grafo-ref-item grafo-ref-resultado" + (ficha ? " con-ficha" : "") });
  const t = li.createDiv({ cls: "grafo-ref-clic" });
  t.createEl("b", { text: [a.autor, a.anio].filter(Boolean).join(" ") || "s/a" });
  t.createSpan({ text: " " + (a.titulo || `PMID ${a.pmid}`) + (a.revista ? `. ${a.revista}` : "") });
  t.title = "Abrir en PubMed";
  t.onclick = () => window.open(`https://pubmed.ncbi.nlm.nih.gov/${a.pmid}/`);
  li.createDiv({ cls: "grafo-ref-meta", text: [...meta, a.tipo, `PMID ${a.pmid}`, a.doi && `DOI ${a.doi}`, a.pmcid].filter(Boolean).join(" · ") });
  if (ficha) {
    const v = li.createDiv({ cls: "grafo-ref-envault" });
    v.createSpan({ text: "✓ en el vault: " });
    v.createEl("a", { text: ficha.basename }).onclick = (ev) => {
      ev.preventDefault();
      vista.app.workspace.getLeaf(ev.metaKey ? "tab" : false).openFile(ficha);
    };
  }
  const bot = li.createDiv({ cls: "grafo-ref-botones" });
  const boton = (txt, fn) => { const b = bot.createEl("button", { text: txt }); b.onclick = fn; return b; };
  if (!ficha) {
    const bd = boton("Descargar", () => new Descarga(vista, a.pmid, () => { bd.setText("✓ En el vault"); bd.disabled = true; },
      { autor: a.autor, año: a.anio, titulo: a.titulo, doi: a.doi, pmid: a.pmid, pmcid: a.pmcid, fuente: "PubMed" }).open());
    bd.addClass("mod-cta");
  }
  if (a.doi) boton("Copiar DOI", async () => { await navigator.clipboard.writeText(a.doi); new Notice(`DOI copiado: ${a.doi}`); });
  // Lista de lectura: marca el artículo «por agregar» (guarda sus datos de cita) o lo quita; el texto se repone en todos los botones del PMID
  const d = vista.datos, bl = boton(d.enLista(a.pmid) ? "★ En la lista (quitar)" : "☆ A la lista", async () => {
    bl.disabled = true;
    try {
      if (d.enLista(a.pmid)) await d.quitarDeLista([a.pmid]);
      else await d.agregarALista(a.pmid);
    } catch (e) { new Notice(`No se pudo actualizar la lista: ${e.message}`); }
    bl.disabled = false;
  });
  bl.dataset.listaPmid = a.pmid;
  d.listaLectura().then(() => bl.setText(d.enLista(a.pmid) ? "★ En la lista (quitar)" : "☆ A la lista")).catch(() => {});
  return li;
}

// Recomendados de PubMed para el artículo del panel (elink): parecidos, revisiones parecidas y quienes lo citan. Las
// listas completas vienen de una sola consulta (caché de 30 días); los resúmenes se piden de a 15, al abrir cada grupo.
const PAGINA_REC = 15;
async function recomendadosArticulo(vista, el, w, vigente) {
  const d = vista.datos, n = d.obras[w];
  el.empty();
  if (!n.pmid) { el.createDiv({ cls: "grafo-ref-ayuda", text: "Sin PMID: PubMed no puede recomendar a partir de este artículo." }); return; }
  el.createDiv({ cls: "grafo-ref-ayuda", text: "Consultando PubMed…" });
  const reg = await d.recomendados(w);
  if (!vigente()) return;
  el.empty();
  if (!reg) { el.createDiv({ cls: "grafo-ref-ayuda", text: "No se pudo consultar PubMed (sin red)." }); return; }
  const cab = el.createDiv({ cls: "grafo-ref-fila" });
  const c = cab.createEl("input", { type: "checkbox" });
  c.checked = vista.recSoloNuevos;
  cab.createSpan({ text: "solo los que no están en el vault" });
  cab.createEl("button", { text: "Actualizar" }).onclick = async () => {
    el.empty();
    el.createDiv({ cls: "grafo-ref-ayuda", text: "Consultando PubMed…" });
    const nuevo = await d.recomendados(w, true);
    if (vigente()) recomendadosArticulo(vista, el, w, vigente);
    // el repintado lee la caché sin marca de «vencido»: sin este aviso un Actualizar sin red pasaría inadvertido
    if (nuevo && nuevo.vencido) new Notice("PubMed no respondió: se muestran los recomendados guardados el " + nuevo.fecha + ".");
  };
  el.createDiv({ cls: "grafo-ref-ayuda", text: `PubMed, consultado el ${reg.fecha}${reg.vencido ? " (vencido: no hubo red para actualizar)" : ""}. ` +
    "El puntaje de los parecidos solo sirve para ordenar (mayor = más parecido); «citado por» va en el orden de PubMed." });
  const cont = el.createDiv();
  const grupo = (titulo, lista, abierta, conPuntaje) => {
    const todos = lista.map((x) => (conPuntaje ? { id: x[0], puntaje: x[1] } : { id: x }));
    const sel = vista.recSoloNuevos ? todos.filter((x) => !d.fichas.pmid.has(x.id)) : todos;
    const g = seccion(cont, `${titulo} (${todos.length}${vista.recSoloNuevos ? `; ${sel.length} sin ficha` : ""})`, abierta);
    if (!sel.length) { g.createDiv({ cls: "grafo-ref-ayuda", text: todos.length ? "Todos están en el vault." : "PubMed no tiene ninguno." }); return; }
    const caja = g.createDiv({ cls: "grafo-ref-lista" }), mas = g.createEl("button", { text: "…" });
    let mostrados = 0, iniciado = false;
    const pagina = async () => {
      mas.disabled = true;
      const trozo = sel.slice(mostrados, mostrados + PAGINA_REC);
      let res;
      try { res = await d.resumenes(trozo.map((x) => x.id)); } catch (e) {
        mas.setText("PubMed no respondió: reintentar");
        mas.disabled = false;
        return;
      }
      if (!vigente()) return;
      const por = new Map(res.map((r) => [r.pmid, r]));
      for (const x of trozo) {
        const a = por.get(x.id) || { pmid: x.id };
        itemPubmed(vista, caja, a, fichaPubmed(d, a), x.puntaje ? [`puntaje ${x.puntaje}`] : []);
      }
      mostrados += trozo.length;
      mas.disabled = false;
      if (mostrados >= sel.length) mas.remove();
      else mas.setText(`Ver ${Math.min(PAGINA_REC, sel.length - mostrados)} más (${mostrados} de ${sel.length})`);
    };
    mas.onclick = pagina;
    const iniciar = () => { if (!iniciado) { iniciado = true; pagina(); } };
    g.addEventListener("toggle", () => { if (g.open) iniciar(); });
    if (abierta) iniciar();
  };
  const dibujar = () => {
    cont.empty();
    grupo("Artículos parecidos", reg.similares, true, true);
    grupo("Revisiones parecidas", reg.revisiones, false, true);
    grupo("Citado por", reg.citado, false, false);
  };
  c.onchange = () => { vista.recSoloNuevos = c.checked; dibujar(); };
  dibujar();
}

function seccion(el, titulo, abierta) {
  const d = el.createEl("details", { cls: "grafo-ref-seccion" });
  d.open = !!abierta;
  d.createEl("summary", { text: titulo });
  return d;
}

// --- panel lateral: el artículo de la nota o PDF activo ------------------------------------------------------------------
// Sigue al archivo activo (ficha, apunte o PDF con ficha); si el artículo no está en la caché lo consulta a OpenAlex.
// Un archivo que no es nota ni PDF (o ninguno, como al pasar al grafo) deja el artículo anterior.
class VistaArticulo extends ItemView {
  constructor(leaf, plugin) {
    super(leaf);
    this.plugin = plugin;
    this.datos = plugin.datos;
    this.archivo = null;
    this.raiz = null;
    this.version = 0;
    this.soloFicha = false;
    this.recSoloNuevos = false;
  }

  getViewType() { return VISTA_ART; }
  getDisplayText() { return "Artículo"; }
  getIcon() { return "book-open-text"; }

  async onOpen() {
    this.contentEl.addClass("grafo-ref-articulo");
    this.registerEvent(this.app.workspace.on("file-open", (f) => this.seguir(f)));
    this.archivo = this.app.workspace.getActiveFile();
    await this.mostrar();
  }

  seguir(f) {
    if (!f || !["md", "pdf"].includes(f.extension) || f === this.archivo) return;
    this.archivo = f;
    this.mostrar();
  }

  async mostrar() {
    const yo = ++this.version, el = this.contentEl, f = this.archivo, vigente = () => yo === this.version;
    el.empty();
    this.raiz = null;
    this.firmaActual = null;
    if (!f || !["md", "pdf"].includes(f.extension)) {
      el.createEl("p", { cls: "grafo-ref-ayuda", text: "Abre una ficha de PDF, un apunte o un PDF con ficha." });
      return;
    }
    el.createDiv({ cls: "grafo-ref-ayuda", text: `Buscando el artículo de «${f.basename}»…` });
    await this.datos.asegurar();
    const r = await this.datos.resolver(f);
    if (!vigente()) return;
    el.empty();
    if (r.error) {
      el.createDiv({ cls: "grafo-ref-meta", text: f.basename });
      el.createEl("p", { text: r.error });
      return;
    }
    const d = this.datos, w = r.w, n = d.obras[w], ficha = d.fichaDe(w);
    this.raiz = w;
    this.firmaActual = this.firma();
    el.createDiv({ cls: "grafo-ref-ayuda", text: r.consultado ? "Consultado ahora en OpenAlex (queda en la caché del plugin)." : "Desde la caché de OpenAlex." });
    cabeceraArticulo(el, d, w, ficha);
    const boton = botonesArticulo(this, el, w, ficha);
    boton("Abrir grafo", () => this.plugin.abrir(w));

    const abs = seccion(el, "Abstract", true).createDiv({ cls: "grafo-ref-abstract", text: "Cargando…" });
    abstractArticulo(this, abs, w, vigente);

    const rel = seccion(el, "Editorial, cartas y erratas", true).createDiv({ text: "Consultando PubMed…" });
    relacionesArticulo(this, rel, w, vigente);

    // cerrada y perezosa: consulta PubMed (elink y esummary) solo si se abre
    const secRec = seccion(el, "Recomendados (PubMed)", false), rec = secRec.createDiv();
    let pedido = false;
    secRec.addEventListener("toggle", () => {
      if (!secRec.open || pedido) return;
      pedido = true;
      recomendadosArticulo(this, rec, w, vigente);
    });

    const citan = (d.citantesVault.get(w) || []).filter((x) => d.fichaDe(x))
      .sort((a, b) => (d.obras[b].año || 0) - (d.obras[a].año || 0));
    const sc = seccion(el, `Fichas del vault que lo citan (${citan.length})`, citan.length > 0 && citan.length <= 15);
    if (!citan.length) sc.createDiv({ cls: "grafo-ref-ayuda", text: "Ninguna (cuentan las fichas con su lista de referencias en la caché)." });
    this.lista(sc.createDiv({ cls: "grafo-ref-lista" }), citan);

    const refs = n.refs || [];
    this.secRefs = seccion(el, `Referencias (${refs.length})`, true);
    if (!refs.length) { this.secRefs.createDiv({ cls: "grafo-ref-ayuda", text: "OpenAlex no tiene su lista de referencias." }); return; }
    const fila = this.secRefs.createDiv({ cls: "grafo-ref-fila" });
    const c = fila.createEl("input", { type: "checkbox" });
    c.checked = this.soloFicha;
    fila.createSpan({ text: "solo las que tienen ficha" });
    const cont = this.secRefs.createDiv({ cls: "grafo-ref-lista", text: "Cargando…" });
    try {
      await d.completar(refs);
      await d.escribir();
    } catch (e) { /* sin red: se muestran las que ya están en la caché */ }
    if (!vigente()) return;
    const dibujar = () => {
      cont.empty();
      const ok = refs.filter((x) => d.obras[x] && !d.obras[x].ausente)
        .sort((a, b) => (d.obras[a].año || 0) - (d.obras[b].año || 0) || String(d.obras[a].autor || "").localeCompare(String(d.obras[b].autor || "")));
      const conFicha = ok.filter((x) => d.fichaDe(x)).length;
      this.secRefs.querySelector("summary").setText(`Referencias (${refs.length}; ${conFicha} con ficha)`);
      this.lista(cont, this.soloFicha ? ok.filter((x) => d.fichaDe(x)) : ok);
      if (ok.length < refs.length) cont.createDiv({ cls: "grafo-ref-ayuda", text: `${refs.length - ok.length} sin datos en OpenAlex.` });
    };
    c.onchange = () => { this.soloFicha = c.checked; dibujar(); };
    dibujar();
  }

  // Un artículo por fila: con ficha, clic la abre (pasar el cursor: vista previa); sin ficha, clic despliega debajo
  // sus botones (Descargar, Copiar DOI, PubMed o DOI), como en la pestaña Faltantes del grafo.
  lista(cont, ids) {
    const d = this.datos;
    for (const x of ids) {
      const n = d.obras[x], ficha = d.fichaDe(x);
      const li = cont.createDiv({ cls: "grafo-ref-item" + (ficha ? " con-ficha" : "") + (retractado(n) ? " retractado" : "") });
      li.createEl("b", { text: rotulo(n) || "s/a" });
      li.createSpan({ text: " " + (n.titulo || "") + (n.revista ? `. ${n.revista}` : "") });
      li.onclick = (ev) => {
        if (ficha) { this.app.workspace.getLeaf(ev.metaKey ? "tab" : false).openFile(ficha); return; }
        if (ev.target.closest("button")) return;
        const previo = li.querySelector(".grafo-ref-botones");
        if (previo) { previo.remove(); return; }
        const bot = li.createDiv({ cls: "grafo-ref-botones" });
        const boton = (txt, fn) => { const b = bot.createEl("button", { text: txt }); b.onclick = fn; return b; };
        const bd = boton("Descargar", () => new Descarga(this, x, () => { bd.setText("✓ En el vault"); bd.disabled = true; }).open());
        bd.addClass("mod-cta");
        if (n.doi) boton("Copiar DOI", async () => { await navigator.clipboard.writeText(n.doi); new Notice(`DOI copiado: ${n.doi}`); });
        if (n.pmid) boton("PubMed", () => window.open(`https://pubmed.ncbi.nlm.nih.gov/${n.pmid}/`));
        else if (n.doi) boton("Abrir DOI", () => window.open(`https://doi.org/${n.doi}`));
      };
      if (ficha) li.onmouseover = (ev) => this.app.workspace.trigger("hover-link",
        { event: ev, source: VISTA_ART, hoverParent: this, targetEl: li, linktext: ficha.path });
    }
  }

  // Qué fichas tienen el artículo, sus referencias y quienes lo citan: el panel se rehace solo si cambia (el evento
  // «resolved» llega con cada edición de cualquier nota)
  firma() {
    const d = this.datos, n = d.obras[this.raiz] || {};
    return [d.fichaDe(this.raiz)?.path, (n.refs || []).filter((x) => d.fichaDe(x)).length, (d.citantesVault.get(this.raiz) || []).length].join("|");
  }

  refrescarFichas() {
    if (this.raiz && this.firma() !== this.firmaActual) this.mostrar();
  }
}

// --- buscador PubMed en la barra lateral -----------------------------------------------------------------------------
// Mismas reglas que buscar_articulos.py (consulta, filtros, orden, etiquetas de tipo y marca «en el vault»); lo que
// agrega es el recuento por año y la descarga desde el resultado.
const TIPOS_PM = {
  rct: ['"Randomized Controlled Trial"[pt]', "RCT"],
  meta: ['"Meta-Analysis"[pt]', "Metaanálisis"],
  sistematica: ['"Systematic Review"[pt]', "Rev. sistemática"],
  revision: ['"Review"[pt]', "Revisión"],
  guia: ['("Guideline"[pt] OR "Practice Guideline"[pt])', "Guía"],
};
const ETIQUETAS_PM = [["Meta-Analysis", "metaanálisis"], ["Systematic Review", "rev. sistemática"],
  ["Randomized Controlled Trial", "RCT"], ["Practice Guideline", "guía"], ["Guideline", "guía"],
  ["Clinical Trial", "ensayo"], ["Observational Study", "observacional"], ["Review", "revisión"],
  ["Editorial", "editorial"], ["Letter", "carta"], ["Comment", "comentario"], ["Case Reports", "caso"]];

// E-utilities sin clave: máx. 3 por segundo. Una cola única separa las llamadas 0,4 s y reintenta 3 veces.
let colaNcbi = Promise.resolve(), ultimoNcbi = 0;
function ncbi(cgi, p, json = true) {
  const tarea = colaNcbi.then(async () => {
    const url = EUTILS + cgi + "?" + new URLSearchParams({ ...p, tool: "vault-apuntes" });
    for (let i = 0; ; i++) {
      const espera = 400 - (Date.now() - ultimoNcbi);
      if (espera > 0) await new Promise((r) => setTimeout(r, espera));
      ultimoNcbi = Date.now();
      try { const r = await requestUrl({ url, throw: true }); return json ? r.json : r.text; }
      catch (e) { if (i === 2) throw e; await new Promise((r) => setTimeout(r, 1500 * (i + 1))); }
    }
  });
  colaNcbi = tarea.catch(() => {});
  return tarea;
}

function consultaPubmed(consulta, tipos, gratis) {
  let q = consulta;
  if (tipos.length) q = `(${q}) AND (${tipos.map((t) => TIPOS_PM[t][0]).join(" OR ")})`;
  if (gratis) q = `(${q}) AND "free full text"[sb]`;
  return q;
}

// `edat` (AAAA-MM-DD): solo lo que entró a PubMed desde ese día (fecha de ingreso, no de publicación)
async function buscarPubmed(q, { n, desde, hasta, orden, edat }) {
  const p = { db: "pubmed", term: q, retmode: "json", retmax: n, sort: orden === "fecha" ? "pub_date" : "relevance" };
  if (edat) Object.assign(p, { datetype: "edat", mindate: edat.replace(/-/g, "/"), maxdate: "3000" });
  else if (desde || hasta) Object.assign(p, { datetype: "pdat", mindate: desde || "1800", maxdate: hasta || "3000" });
  const r = (await ncbi("esearch.fcgi", p)).esearchresult || {};
  return { ids: r.idlist || [], total: Number(r.count || 0), traduccion: r.querytranslation || "" };
}

// Nombre corto de una búsqueda guardada: la consulta y, entre paréntesis, los filtros
function nombreBusqueda(consulta, tipos, gratis) {
  const f = [...tipos.map((t) => TIPOS_PM[t]?.[1] || t), ...(gratis ? ["texto completo gratis"] : [])];
  return (consulta.length > 80 ? consulta.slice(0, 77) + "…" : consulta) + (f.length ? ` (${f.join(", ")})` : "");
}

function parsearResumen(pmid, d) {
  const idv = {}, autores = d.authors || [], tipos = d.pubtype || [];
  for (const a of d.articleids || []) idv[a.idtype] = a.value;
  const anio = /^(\d{4})/.exec(d.pubdate || d.epubdate || "");
  return { pmid, titulo: (d.title || "").replace(/\.$/, ""), revista: d.source || "", anio: anio ? anio[1] : "",
    doi: (idv.doi || "").toLowerCase(), pmcid: idv.pmc || "", tipo: (ETIQUETAS_PM.find(([t]) => tipos.includes(t)) || [, ""])[1],
    autor: autores.length ? (autores[0].name || "") + (autores.length > 1 ? " et al." : "") : "" };
}

async function resumenesPubmed(ids) {
  if (!ids.length) return [];
  const res = (await ncbi("esummary.fcgi", { db: "pubmed", id: ids.join(","), retmode: "json" })).result || {};
  return ids.map((pmid) => parsearResumen(pmid, res[pmid] || {}));
}

// Los datos de una cita (autores, volumen, número, páginas, fecha) de un PMID: lo que se guarda al marcarlo «por agregar»
async function bibliografiaPubmed(pmid) {
  const d = ((await ncbi("esummary.fcgi", { db: "pubmed", id: pmid, retmode: "json" })).result || {})[pmid];
  if (!d || !d.title) throw new Error("PubMed no devolvió datos");
  const aut = d.authors || [];
  const doi = ((d.articleids || []).find((x) => x.idtype === "doi") || {}).value || "";   // con sus mayúsculas, para citar
  return { ...parsearResumen(pmid, d), doi, autores: aut.map((x) => x.name), colectivos: aut.filter((x) => x.authtype === "CollectiveName").map((x) => x.name),
    volumen: d.volume || "", numero: d.issue || "", paginas: d.pages || "", fecha: d.pubdate || "" };
}

// {pmid: [{label, texto}]}: las secciones del abstract (una sola llamada a efetch)
async function abstractsPubmed(ids) {
  if (!ids.length) return {};
  const xml = new DOMParser().parseFromString(await ncbi("efetch.fcgi", { db: "pubmed", id: ids.join(","), retmode: "xml" }, false), "text/xml");
  const salida = {};
  for (const art of xml.getElementsByTagName("PubmedArticle")) {
    const pmid = art.getElementsByTagName("PMID")[0]?.textContent || "";
    salida[pmid] = [...art.getElementsByTagName("AbstractText")].map((ab) => {
      const l = ab.getAttribute("Label") || "";
      return { label: l ? l.charAt(0).toUpperCase() + l.slice(1).toLowerCase() : "", texto: ab.textContent.trim() };
    });
  }
  return salida;
}

// elink con puntaje: PMID de los artículos parecidos (pubmed_pubmed), de las revisiones parecidas
// (pubmed_pubmed_reviews, con puntaje) y de los que lo citan (pubmed_pubmed_citedin, sin puntaje), tal como los da PubMed.
async function elinkPubmed(pmid) {
  const pedir = async (linkname) => {
    const j = await ncbi("elink.fcgi", { dbfrom: "pubmed", db: "pubmed", cmd: "neighbor_score", id: pmid, linkname, retmode: "json" });
    const lista = ((j.linksets || [])[0]?.linksetdbs || []).find((x) => x.linkname === linkname)?.links || [];
    return lista.filter((x) => String(x.id) !== String(pmid));
  };
  const conPuntaje = (l) => l.map((x) => [String(x.id), Number(x.score)]);
  const similares = await pedir("pubmed_pubmed"), revisiones = await pedir("pubmed_pubmed_reviews"), citado = await pedir("pubmed_pubmed_citedin");
  return { fecha: hoy(), similares: conPuntaje(similares), revisiones: conPuntaje(revisiones), citado: citado.map((x) => String(x.id)) };
}

class VistaBuscador extends ItemView {
  constructor(leaf, plugin) {
    super(leaf);
    this.plugin = plugin;
    this.datos = plugin.datos;
    this.arts = [];
    this.abs = {};
    this.version = 0;
    this.versionAnios = 0;
    this.carpetaDescarga = "";
  }

  getViewType() { return VISTA_BUSCADOR; }
  getDisplayText() { return "Buscador PubMed"; }
  getIcon() { return "search"; }

  async onOpen() {
    const el = this.contentEl;
    el.empty();
    el.addClass("grafo-ref-articulo");
    el.addClass("grafo-ref-buscador");
    const f1 = el.createDiv({ cls: "grafo-ref-fila" });
    this.q = f1.createEl("input", { type: "text", cls: "grafo-ref-consulta", attr: { placeholder: "Consulta PubMed: lenguaje libre o [ti], [au], [pt]…" } });
    this.q.onkeydown = (ev) => { if (ev.key === "Enter") this.buscar(); };
    f1.createEl("button", { text: "Buscar", cls: "mod-cta" }).onclick = () => this.buscar();
    const f2 = el.createDiv({ cls: "grafo-ref-filtros" });
    const campo = (cont, txt, tipo = "text") => {
      const l = cont.createEl("label", { cls: "grafo-ref-filtro" });
      l.createSpan({ text: txt });
      return l.createEl("input", { type: tipo });
    };
    this.desde = campo(f2, "Desde"); this.hasta = campo(f2, "Hasta");
    for (const i of [this.desde, this.hasta]) { i.addClass("grafo-ref-anio-in"); i.maxLength = 4; i.onkeydown = (ev) => { if (ev.key === "Enter") this.buscar(); }; }
    const sel = (txt, opciones) => {
      const l = f2.createEl("label", { cls: "grafo-ref-filtro" });
      l.createSpan({ text: txt });
      const s = l.createEl("select");
      for (const [v, t] of opciones) s.createEl("option", { value: v, text: t });
      return s;
    };
    this.orden = sel("Orden", [["relevancia", "Relevancia"], ["fecha", "Fecha"]]);
    this.max = sel("Mostrar", [["20", "20"], ["50", "50"], ["100", "100"]]);
    const f3 = el.createDiv({ cls: "grafo-ref-filtros" });
    this.tipos = {};
    for (const [k, [, t]] of Object.entries(TIPOS_PM)) this.tipos[k] = campo(f3, t, "checkbox");
    const f4 = el.createDiv({ cls: "grafo-ref-filtros" });
    this.gratis = campo(f4, "Texto completo gratis", "checkbox");
    this.soloNuevos = campo(f4, "Ocultar los del vault", "checkbox");
    this.soloNuevos.onchange = () => this.arts.length && this.pintar();
    const f5 = el.createDiv({ cls: "grafo-ref-botones" });
    f5.createEl("button", { text: "Ver por año" }).onclick = () => this.porAnio();
    f5.createEl("button", { text: "Guardar búsqueda" }).onclick = () => this.guardarActual();
    this.secLista = el.createDiv();
    this.secBusq = el.createDiv();
    this.anios = el.createDiv();
    this.estado = el.createDiv({ cls: "grafo-ref-meta" });
    this.lista = el.createDiv({ cls: "grafo-ref-lista" });
    this.quitarEscucha = this.datos.alCambiarLista(() => this.pintarListaLectura());
    await this.datos.asegurar();
    this.pintar();
    this.pintarListaLectura();
    this.pintarBusquedas();
  }

  async onClose() { this.quitarEscucha?.(); }

  // «Lista de lectura»: los artículos marcados «por agregar»; se conserva abierta o cerrada entre repintados
  async pintarListaLectura() {
    const l = await this.datos.listaLectura().catch(() => null);
    if (!l) return;
    const regs = Object.values(l).sort((a, b) => (b.agregado || "").localeCompare(a.agregado || "") || a.pmid.localeCompare(b.pmid));
    const abierta = this.secLista.querySelector("details")?.open ?? false;
    this.secLista.empty();
    const sec = seccion(this.secLista, `Lista de lectura (${regs.length})`, abierta);
    if (!regs.length) {
      sec.createDiv({ cls: "grafo-ref-ayuda", text: "Vacía. Marca artículos con «☆ A la lista» en los resultados o en los recomendados del panel del artículo." });
      return;
    }
    const enVault = (r) => fichaPubmed(this.datos, r);
    const bot = sec.createDiv({ cls: "grafo-ref-botones" });
    bot.createEl("button", { text: "Copiar citas (Vancouver)" }).onclick = async () => {
      await navigator.clipboard.writeText(regs.map((r, i) => `${i + 1}. ${citaVancouver(r)}`).join("\n"));
      new Notice(`${regs.length} citas copiadas`);
    };
    bot.createEl("button", { text: "Exportar RIS" }).onclick = async () => {
      try {
        await this.app.vault.adapter.write(LISTA_RIS, regs.map(citaRIS).join("\n\n") + "\n");
        new Notice(`RIS guardado en ${LISTA_RIS} (${regs.length} artículos): impórtalo en Zotero con Archivo > Importar`);
      } catch (e) { new Notice(`No se pudo guardar el RIS: ${e.message}`); }
    };
    const sinZotero = regs.filter((r) => !r.zotero);
    if (sinZotero.length) {
      const bz = bot.createEl("button", { text: `Enviar a Zotero (${sinZotero.length})` });
      bz.title = `Colección «${ZOTERO_COLECCION}» (se crea si falta); sin duplicar y sin adjuntar PDF`;
      bz.onclick = async () => {
        bz.disabled = true;
        let res;
        try { res = await this.datos.enviarAZotero(sinZotero, (i, n) => bz.setText(`Enviando ${i + 1}/${n}…`)); }
        catch (e) { bz.disabled = false; bz.setText(`Enviar a Zotero (${sinZotero.length})`); new Notice(`Falló el envío a Zotero: ${e.message}`, 8000); return; }
        if (res.cerrado) new Notice("Zotero está cerrado (o sin la conexión local): ábrelo y vuelve a intentar");
        else if (res.detenido) new Notice(`No se pudo escribir en Zotero: ${String(res.fallos[0][1]).split("\n")[0]} Revisa «zotero-mcp authorize-local --status» (ver Scripts.md)`, 12000);
        else new Notice(`Zotero: ${res.hechos} de ${sinZotero.length} en «${ZOTERO_COLECCION}»` +
          (res.fallos.length ? `; fallaron ${res.fallos.length} (${res.fallos.slice(0, 2).map((f) => `${f[0]}: ${f[1]}`).join(" · ")})` : ""), 8000);
        this.pintarListaLectura();
      };
    }
    const ya = regs.filter(enVault);
    if (ya.length) {
      bot.createEl("button", { text: `Quitar los que ya están en el vault (${ya.length})` }).onclick = () => this.datos.quitarDeLista(ya.map((r) => r.pmid));
    }
    const faltan = regs.filter((r) => !enVault(r));
    if (faltan.length) bot.createEl("button", { text: `Descargar todos (${faltan.length})`, cls: "mod-cta" }).onclick = () =>
      new DescargaMasiva(this, faltan, () => this.pintarListaLectura()).open();
    const estados = new Map(regs.map((r) => {
      const f = enVault(r);
      return [r.pmid, estadoLista(f ? this.app.metadataCache.getFileCache(f)?.frontmatter : null)];
    }));
    const filtro = FILTROS_LISTA.some(([k]) => k === this.filtroLista) ? this.filtroLista : "todos";
    const fil = bot.createEl("select");
    fil.title = "Filtrar por estado: lo que dice la ficha de PDF (estado_lectura y apunte)";
    for (const [k, t] of FILTROS_LISTA) {
      const n = k === "todos" ? regs.length : regs.filter((r) => estados.get(r.pmid).categoria === k).length;
      fil.createEl("option", { value: k, text: `${t} (${n})` }).selected = k === filtro;
    }
    fil.onchange = () => { this.filtroLista = fil.value; this.pintarListaLectura(); };
    sec.createDiv({ cls: "grafo-ref-ayuda", text: "Descargar todos prepara la propuesta de cada uno y los agrega con una confirmación; los que se detienen quedan marcados y se atienden con «Descargar» de ese artículo. Al quedar en el vault se pueden quitar de la lista." });
    const caja = sec.createDiv({ cls: "grafo-ref-lista" });
    const mostrados = filtro === "todos" ? regs : regs.filter((r) => estados.get(r.pmid).categoria === filtro);
    if (!mostrados.length) caja.createDiv({ cls: "grafo-ref-ayuda", text: "Ningún artículo de la lista tiene ese estado." });
    for (const r of mostrados) {
      const li = caja.createDiv({ cls: "grafo-ref-item grafo-ref-resultado" });
      const t = li.createDiv({ cls: "grafo-ref-clic", text: citaVancouver(r) });
      t.title = "Abrir en PubMed";
      t.onclick = () => window.open(`https://pubmed.ncbi.nlm.nih.gov/${r.pmid}/`);
      li.createDiv({ cls: "grafo-ref-meta", text: `Agregado el ${r.agregado || "?"}${r.zotero ? ` · en Zotero desde el ${r.zotero}` : ""}` });
      const ficha = enVault(r), est = estados.get(r.pmid);
      if (ficha) li.createDiv({ cls: "grafo-ref-meta", text: `Lectura: ${est.lectura || "sin anotar"}${est.apunte ? ` · con apunte: ${est.apunte}` : " · sin apunte"}` });
      if (!ficha && r.descarga) li.createDiv({ cls: "grafo-ref-alerta", text: `⚠ No se descargó (${r.descarga.fecha}): ${r.descarga.motivo}` });
      if (ficha) {
        const v = li.createDiv({ cls: "grafo-ref-envault" });
        v.createSpan({ text: "✓ en el vault: " });
        v.createEl("a", { text: ficha.basename }).onclick = (ev) => { ev.preventDefault(); this.app.workspace.getLeaf(ev.metaKey ? "tab" : false).openFile(ficha); };
      }
      const b = li.createDiv({ cls: "grafo-ref-botones" });
      if (!ficha) {
        b.createEl("button", { text: "Descargar", cls: "mod-cta" }).onclick = () => new Descarga(this, r.pmid, () => this.pintarListaLectura(),
          { autor: r.autor, año: r.anio, titulo: r.titulo, doi: r.doi, pmid: r.pmid, pmcid: r.pmcid, fuente: "PubMed" }).open();
      }
      b.createEl("button", { text: "Copiar cita" }).onclick = async () => { await navigator.clipboard.writeText(citaVancouver(r)); new Notice("Cita copiada"); };
      b.createEl("button", { text: "Quitar" }).onclick = () => this.datos.quitarDeLista([r.pmid]);
    }
  }

  // «Búsquedas guardadas»: cada una avisa cuántos artículos entraron a PubMed desde la última vez que se marcaron como vistas.
  // Se revisan (un recuento por búsqueda) una vez al día y cuando se pide; sin red se muestra el último recuento.
  async pintarBusquedas() {
    const l = await this.datos.busquedasGuardadas().catch(() => null);
    if (!l) return;
    const ids = Object.keys(l).sort((a, b) => (l[b].creada || "").localeCompare(l[a].creada || "") || a.localeCompare(b));
    const abierta = this.secBusq.querySelector("details")?.open ?? false;
    this.secBusq.empty();
    if (!ids.length) return;
    const sec = seccion(this.secBusq, `Búsquedas guardadas (${ids.length})`, abierta);
    sec.createDiv({ cls: "grafo-ref-ayuda", text: "Las novedades son los artículos que entraron a PubMed desde el día indicado (fecha de ingreso, inclusive), con los filtros de tipo y de texto completo guardados; Desde y Hasta no se guardan." });
    const caja = sec.createDiv({ cls: "grafo-ref-lista" });
    for (const id of ids) {
      const b = l[id], li = caja.createDiv({ cls: "grafo-ref-item grafo-ref-resultado" });
      li.createDiv({ text: b.nombre });
      const estado = this.revisando?.has(id) ? "revisando…" : b.revisada ? `${b.nuevos ?? 0} desde el ${b.visto} (revisada el ${b.revisada})` : `sin revisar desde el ${b.visto}`;
      li.createDiv({ cls: "grafo-ref-meta", text: `Guardada el ${b.creada || "?"} · novedades: ${estado}` });
      const bt = li.createDiv({ cls: "grafo-ref-botones" });
      if (b.nuevos) bt.createEl("button", { text: `Ver novedades (${b.nuevos})`, cls: "mod-cta" }).onclick = () => this.abrirBusqueda(b, true);
      bt.createEl("button", { text: "Abrir búsqueda" }).onclick = () => this.abrirBusqueda(b, false);
      bt.createEl("button", { text: "Revisar ahora" }).onclick = async () => {
        try { await this.datos.revisarBusqueda(id); } catch (e) { new Notice("PubMed no respondió (red): reintentar."); }
        this.pintarBusquedas();
      };
      if (b.nuevos) bt.createEl("button", { text: "Marcar como vistas" }).onclick = async () => { await this.datos.marcarBusquedaVista(id); this.pintarBusquedas(); };
      bt.createEl("button", { text: "Quitar" }).onclick = async () => { await this.datos.quitarBusqueda(id); this.pintarBusquedas(); };
    }
    const pendientes = ids.filter((id) => l[id].revisada !== hoy() && !this.revisando?.has(id) && !this.intentadas?.has(id));
    if (!pendientes.length) return;
    (this.revisando ||= new Set()), (this.intentadas ||= new Set());
    for (const id of pendientes) { this.revisando.add(id); this.intentadas.add(id); }
    for (const id of pendientes) {
      try { await this.datos.revisarBusqueda(id); } catch (e) { /* sin red: queda el último recuento */ }
      this.revisando.delete(id);
      if (!this.contentEl.isConnected) return;
    }
    this.pintarBusquedas();
  }

  async guardarActual() {
    const fl = this.filtros();
    if (!fl) return;
    const tipos = Object.keys(this.tipos).filter((k) => this.tipos[k].checked);
    const r = await this.datos.guardarBusqueda({ consulta: fl.consulta, tipos, gratis: this.gratis.checked });
    new Notice(r === false ? "Esa búsqueda ya está guardada." : "Búsqueda guardada: se avisarán las novedades desde hoy.");
    this.pintarBusquedas();
  }

  // Carga la búsqueda guardada en el formulario y la ejecuta; con `novedades`, solo lo que entró desde `visto`
  abrirBusqueda(b, novedades) {
    this.q.value = b.consulta;
    this.gratis.checked = !!b.gratis;
    for (const k of Object.keys(this.tipos)) this.tipos[k].checked = b.tipos.includes(k);
    this.desde.value = this.hasta.value = "";
    this.buscar(novedades ? { desde: b.visto } : null);
  }

  filtros() {
    const consulta = this.q.value.trim(), desde = this.desde.value.trim(), hasta = this.hasta.value.trim();
    if (!consulta) { new Notice("Escribe una consulta."); return null; }
    if ((desde && !/^\d{4}$/.test(desde)) || (hasta && !/^\d{4}$/.test(hasta))) { new Notice("Desde y Hasta: un año de 4 dígitos."); return null; }
    if (desde && hasta && desde > hasta) { new Notice("«Desde» es posterior a «Hasta»."); return null; }
    const tipos = Object.keys(this.tipos).filter((k) => this.tipos[k].checked);
    return { consulta, desde, hasta, q: consultaPubmed(consulta, tipos, this.gratis.checked) };
  }

  async buscar(novedades = null) {
    const fl = this.filtros();
    if (!fl) return;
    const yo = ++this.version;
    this.arts = [];
    this.abs = {};
    this.lista.empty();
    this.estado.setText("Buscando en PubMed…");
    try {
      const orden = novedades ? "fecha" : this.orden.value, n = Number(this.max.value);
      const r = await buscarPubmed(fl.q, { n, desde: fl.desde, hasta: fl.hasta, orden, edat: novedades?.desde });
      if (yo !== this.version) return;
      if (!r.ids.length) { this.estado.setText(`Sin resultados en PubMed. Traducción de la consulta: ${r.traduccion}`); return; }
      this.arts = await resumenesPubmed(r.ids);
      if (yo !== this.version) return;
      this.cabecera = `${novedades ? `Novedades desde el ${novedades.desde} (ingreso a PubMed). ` : ""}PubMed: ${r.total} resultado${r.total !== 1 ? "s" : ""}; se muestran ${this.arts.length} (orden: ${orden}). Consulta: ${r.traduccion.slice(0, 300)}`;
      await this.datos.asegurar();
      this.pintar();
      this.abs = await abstractsPubmed(r.ids).catch(() => ({}));
      if (yo !== this.version) return;
      this.pintar();
    } catch (e) {
      if (yo === this.version) this.estado.setText("PubMed no respondió (red): reintentar.");
    }
  }

  fichaDe(a) { return fichaPubmed(this.datos, a); }

  // Lista de resultados; con los abstracts ya pedidos los muestra (cerrados, se abren con la flecha)
  pintar() {
    this.lista.empty();
    this.firmaActual = this.firma();
    if (!this.arts.length) return;
    let enVault = 0;
    for (const a of this.arts) {
      const ficha = this.fichaDe(a);
      if (ficha) enVault++;
      if (ficha && this.soloNuevos.checked) continue;
      const li = itemPubmed(this, this.lista, a, ficha);
      const partes = this.abs[a.pmid];
      if (partes) {
        const det = seccion(li, "Abstract", false);
        if (!partes.length) det.createDiv({ cls: "grafo-ref-ayuda", text: "PubMed no tiene abstract de este artículo." });
        for (const p of partes) {
          const para = det.createEl("p", { cls: "grafo-ref-abstract" });
          if (p.label) para.createEl("b", { text: p.label + ": " });
          para.appendText(p.texto);
        }
      }
    }
    this.estado.setText(`${this.cabecera}\nEn el vault: ${enVault} de ${this.arts.length} · no están: ${this.arts.length - enVault}`);
    this.estado.style.whiteSpace = "pre-wrap";
  }

  // Publicaciones por año de la consulta con sus filtros de tipo y de texto completo (PubMed no tiene un
  // endpoint para esto: un recuento por año, ~1 s cada uno). Sin fechas, los últimos 25 años.
  async porAnio() {
    const fl = this.filtros();
    if (!fl) return;
    const hasta = Number(fl.hasta) || new Date().getFullYear(), desde = Number(fl.desde) || hasta - 24;
    if (hasta - desde > 60) { new Notice("Máximo 61 años por recuento."); return; }
    const yo = ++this.versionAnios;
    this.anios.empty();
    const det = seccion(this.anios, "Publicaciones por año", true);
    const prog = det.createDiv({ cls: "grafo-ref-ayuda" });
    det.createEl("button", { text: "Cancelar" }).onclick = () => { this.versionAnios++; this.anios.empty(); };
    const cuentas = [];
    try {
      for (let y = desde; y <= hasta; y++) {
        prog.setText(`Contando ${y} (${y - desde + 1} de ${hasta - desde + 1})…`);
        const j = await ncbi("esearch.fcgi", { db: "pubmed", term: fl.q, retmode: "json", rettype: "count", datetype: "pdat", mindate: y, maxdate: y });
        if (yo !== this.versionAnios) return;
        cuentas.push([y, Number(j.esearchresult?.count || 0)]);
      }
    } catch (e) {
      if (yo === this.versionAnios) prog.setText("PubMed no respondió (red): reintentar.");
      return;
    }
    this.anios.empty();
    const d2 = seccion(this.anios, "Publicaciones por año", true);
    const maximo = Math.max(1, ...cuentas.map((c) => c[1])), total = cuentas.reduce((s, c) => s + c[1], 0);
    d2.createDiv({ cls: "grafo-ref-ayuda", text: `${total} en ${desde}–${hasta}. Un clic en un año filtra la búsqueda a ese año.` });
    const graf = d2.createDiv({ cls: "grafo-ref-anios" });
    for (const [y, c] of cuentas) {
      const fila = graf.createDiv({ cls: "grafo-ref-anio" + (fl.desde === String(y) && fl.hasta === String(y) ? " activo" : "") });
      fila.createSpan({ cls: "grafo-ref-anio-y", text: String(y) });
      fila.createDiv({ cls: "grafo-ref-anio-barra" }).createDiv().style.width = `${(100 * c) / maximo}%`;
      fila.createSpan({ cls: "grafo-ref-anio-n", text: String(c) });
      fila.title = `${c} publicaciones en ${y}`;
      fila.onclick = () => { this.desde.value = this.hasta.value = String(y); this.buscar(); };
    }
  }

  // Las fichas marcadas como «en el vault» de los resultados; se redibuja solo si cambian
  firma() { return this.arts.map((a) => this.fichaDe(a)?.path || "").join("|"); }

  refrescarFichas() {
    if (this.arts.length && this.firma() !== this.firmaActual) this.pintar();
    this.pintarListaLectura();
  }
}

// --- utilidades --------------------------------------------------------------------------------------------------------
// Retractado según OpenAlex y no descartado por referencias_fichas.py al contrastarlo con Crossref y PubMed
function retractado(n) {
  return !!n.retractado && n.retraccion?.veredicto !== "no";
}

function rotulo(n) {
  return [n?.autor, n?.año].filter(Boolean).join(" ");
}

// OpenAlex entrega el abstract estructurado en un solo bloque («BACKGROUND: … METHODS: …»): cada sección pasa a su
// párrafo con el rótulo en negrita, como los de PubMed y las fichas. Solo si hay al menos dos rótulos (un abstract
// estructurado); un «COVID-19:» suelto no lo corta.
const ROTULOS = /(^|[.\s])((?:[A-Z][A-Z0-9'’\/-]{2,})(?:\s+(?:[A-Z][A-Z0-9'’\/-]+|AND|OF|&))*|Background|Objectives?|Aims?|Purpose|Importance|Introduction|Design|Setting|Participants|Patients|Interventions?|Methods?|Measurements|Findings|Results|Interpretation|Conclusions?|Implications|Funding|Trial registration)\s*:\s+/g;

function secciones(md) {
  const [cab, ...resto] = String(md).split("\n\n");
  const cuerpo = resto.join("\n\n");
  if (!/^\*OpenAlex\*/.test(cab) || (cuerpo.match(ROTULOS) || []).length < 2) return md;
  const nombre = (r) => (r === r.toUpperCase() ? r.charAt(0) + r.slice(1).toLowerCase() : r);
  return cab + "\n\n" + cuerpo.replace(ROTULOS, (m, antes, r) => `${antes.trim()}\n\n**${nombre(r)}:** `).trim();
}

function wid(url) {
  return String(url || "").split("/").pop();
}

function hoy() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function limpiar(t) {
  t = String(t || "").replace(/<\/?(?:i|b|em|strong|sub|sup|scp|span|u)\b[^>]*>/gi, "");
  const el = document.createElement("textarea");
  el.innerHTML = t;
  return el.value.replace(/\s+/g, " ").trim().replace(/\.$/, "");
}

// Apellido del primer autor; vacío si es un grupo o no hay autores (como apellido() de referencias_fichas.py)
function apellido(j) {
  const a = j.authorships?.[0]?.author?.display_name || "", partes = a.split(/\s+/).filter(Boolean);
  const ini = partes.length ? partes[partes.length - 1][0] : "";
  if (!partes.length || partes.length > 4 || !(ini === ini.toUpperCase() && ini !== ini.toLowerCase()) || GRUPO.test(a)) return "";
  return partes[partes.length - 1].replace(/[.,]+$/, "");
}

function ordenar(o) {
  return Object.fromEntries(Object.keys(o).sort().map((k) => [k, o[k]]));
}

function hexRgb(h) {
  const m = /^#?([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(h) || [0, "88", "88", "88"];
  return [1, 2, 3].map((i) => parseInt(m[i], 16));
}

async function enParalelo(items, n, fn) {
  let i = 0;
  await Promise.all(Array.from({ length: Math.min(n, items.length) }, async () => {
    while (i < items.length) await fn(items[i++]);
  }));
}

// --- plugin ----------------------------------------------------------------------------------------------------------
module.exports = class GrafoReferencias extends Plugin {
  async onload() {
    this.ajustes = Object.assign({}, AJUSTES, await this.loadData());
    try {   // raíz de las colecciones de Zotero desde la configuración del vault
      const cfg = JSON.parse(await this.app.vault.adapter.read("00 Sistema/config.json"));
      if (cfg && cfg.zotero && cfg.zotero.coleccion_raiz) { ZOTERO_RAIZ = cfg.zotero.coleccion_raiz; ZOTERO_COLECCION = ZOTERO_RAIZ + "/Lista de lectura"; }
    } catch (e) { /* sin config.json: «Apuntes» */ }
    for (const c of ["00 Sistema/Datos/OpenAlex", "00 Sistema/Datos/PubMed"]) {   // en un vault nuevo no existen
      try { await this.app.vault.adapter.mkdir(c); } catch (e) { /* ya existe */ }
    }
    this.datos = new Datos(this.app);
    this.registerView(VISTA, (leaf) => new VistaGrafo(leaf, this));
    this.registerView(VISTA_ART, (leaf) => new VistaArticulo(leaf, this));
    this.registerHoverLinkSource(VISTA_ART, { display: "Panel del artículo", defaultMod: false });
    this.registerView(VISTA_BUSCADOR, (leaf) => new VistaBuscador(leaf, this));
    this.app.workspace.onLayoutReady(async () => {
      await this.datos.asegurar();
      this.registerEvent(this.app.metadataCache.on("resolved", () => {
        this.datos.indexarFichas();
        for (const t of [VISTA, VISTA_ART, VISTA_BUSCADOR]) for (const l of this.app.workspace.getLeavesOfType(t)) l.view.refrescarFichas?.();
      }));
    });
    this.addRibbonIcon("book-open-text", "Panel del artículo", () => this.abrirPanel());
    this.addCommand({ id: "panel", name: "Panel del artículo (barra lateral)", callback: () => this.abrirPanel() });
    this.addRibbonIcon("search", "Buscador PubMed", () => this.abrirBuscador());
    this.addCommand({ id: "buscador", name: "Buscador PubMed (barra lateral)", callback: () => this.abrirBuscador() });
    this.addCommand({
      id: "abrir",
      name: "Grafo de referencias de la nota activa",
      checkCallback: (comprobar) => {
        const f = this.app.workspace.getActiveFile();
        if (!f || !["md", "pdf"].includes(f.extension)) return false;
        if (!comprobar) this.abrirDesde(f);
        return true;
      },
    });
    this.addCommand({ id: "recargar", name: "Recargar la caché de OpenAlex", callback: async () => {
      await this.datos.cargar();
      new Notice(`Caché de OpenAlex: ${Object.keys(this.datos.obras).length} artículos.`);
    } });
    this.registerEvent(this.app.workspace.on("file-menu", (menu, f) => {
      if (!f?.extension || !["md", "pdf"].includes(f.extension)) return;
      menu.addItem((i) => i.setTitle("Grafo de referencias").setIcon("git-fork").onClick(() => this.abrirDesde(f)));
    }));
  }

  // Si el artículo no está en la caché, lo consulta a OpenAlex (Datos.resolver)
  async abrirDesde(file) {
    await this.datos.asegurar();
    const r = await this.datos.resolver(file);
    if (r.error) { new Notice(r.error, 10000); return; }
    if (r.consultado) new Notice("Consultado en OpenAlex: queda en la caché del plugin.");
    return this.abrir(r.w);
  }

  async abrirPanel() {
    let leaf = this.app.workspace.getLeavesOfType(VISTA_ART)[0];
    if (!leaf) {
      leaf = this.app.workspace.getRightLeaf(false);
      await leaf.setViewState({ type: VISTA_ART, active: true });
    }
    this.app.workspace.revealLeaf(leaf);
  }

  async abrirBuscador() {
    let leaf = this.app.workspace.getLeavesOfType(VISTA_BUSCADOR)[0];
    if (!leaf) {
      leaf = this.app.workspace.getRightLeaf(false);
      await leaf.setViewState({ type: VISTA_BUSCADOR, active: true });
    }
    this.app.workspace.revealLeaf(leaf);
  }

  async abrir(w) {
    const leaf = this.app.workspace.getLeaf("tab");
    await leaf.setViewState({ type: VISTA, active: true, state: { raiz: w } });
    this.app.workspace.revealLeaf(leaf);
    return leaf.view;
  }
};
