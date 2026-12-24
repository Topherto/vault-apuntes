// Pruebas automáticas de las funciones puras y de la lógica de datos del plugin, sin Obsidian ni red.
//   node --test ".obsidian/plugins/grafo-referencias/"      (desde la raíz del vault)
// main.js es JavaScript plano que no exporta sus funciones: aquí se carga con un `require("obsidian")` de mentira
// (clases vacías y un `requestUrl` que anota las URL y responde lo que cada prueba le indica) y se le agrega al final
// una línea que las expone. El plugin no cambia: Obsidian solo lee main.js, manifest.json y styles.css.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const llamadas = [];            // URL de cada requestUrl
let responder = () => ({});     // (url) => json de la respuesta; una prueba lo cambia
const vacia = class {};
const obsidian = {
  Plugin: vacia, ItemView: vacia, Modal: vacia, FuzzySuggestModal: vacia, TFolder: vacia, Menu: vacia,
  Notice: class { constructor(t) { (globalThis.__avisos ||= []).push(t); } },
  MarkdownRenderer: {},
  requestUrl: async ({ url }) => {
    llamadas.push(url);
    const r = responder(url);
    if (r instanceof Error) throw r;
    return { json: r, text: JSON.stringify(r) };
  },
};

const fuente = fs.readFileSync(path.join(__dirname, "main.js"), "utf8")
  + "\n;module.exports.__f = { citaVancouver, citaRIS, consultaPubmed, nombreBusqueda, parsearResumen, buscarPubmed, "
  + "ordenarProf, secciones, argsZotero, leerSalidaZotero, estadoLista, hexRgb, wid, rotulo, retractado, apellido, enParalelo, hoy, ncbi, Datos, DescargaMasiva, TIPOS_PM };";
const modulo = { exports: {} };
new Function("require", "module", "exports", fuente)((n) => (n === "obsidian" ? obsidian : require(n)), modulo, modulo.exports);
const F = modulo.exports.__f;
globalThis.document = { querySelectorAll: () => [] };   // avisarLista repone los botones de la lista; aquí no hay pantalla

// El ritmo de ncbi() (0,4 s entre llamadas) hace lentas las pruebas de red: se acorta sin tocar la lógica
const _setTimeout = global.setTimeout;
global.setTimeout = (f, ms, ...a) => _setTimeout(f, Math.min(ms, 5), ...a);

// --- citas ------------------------------------------------------------------------------------------------------------
const base = { autores: ["Devereaux PJ", "Yang H"], titulo: "Effects of extended-release metoprolol", revista: "Lancet",
  fecha: "2008 May 31", anio: "2008", volumen: "371", numero: "9627", paginas: "1839-47", doi: "10.1016/S0140-6736(08)60601-7", pmid: "18479744" };

test("citaVancouver: caso completo", () => {
  assert.equal(F.citaVancouver(base),
    "Devereaux PJ, Yang H. Effects of extended-release metoprolol. Lancet. 2008 May 31;371(9627):1839-47. doi:10.1016/S0140-6736(08)60601-7 PMID: 18479744");
});

test("citaVancouver: más de 6 autores → los 6 primeros y «et al»", () => {
  const r = { ...base, autores: ["A A", "B B", "C C", "D D", "E E", "F F", "G G"] };
  assert.match(F.citaVancouver(r), /^A A, B B, C C, D D, E E, F F, et al\. /);
  const seis = { ...base, autores: ["A A", "B B", "C C", "D D", "E E", "F F"] };
  assert.match(F.citaVancouver(seis), /^A A, B B, C C, D D, E E, F F\. /);
});

test("citaVancouver: páginas abreviadas y sin signo doble de puntuación", () => {
  assert.match(F.citaVancouver({ ...base, paginas: "1839-1847" }), /:1839-47\./);
  assert.match(F.citaVancouver({ ...base, paginas: "100-101" }), /:100-1\./);
  assert.match(F.citaVancouver({ ...base, titulo: "Is it safe?" }), / Is it safe\? Lancet\./);
});

test("citaVancouver: sin volumen, páginas, DOI ni PMID, y sin lista de autores", () => {
  assert.equal(F.citaVancouver({ autor: "Smith J et al.", titulo: "T", revista: "R", anio: "2020" }), "Smith J et al. T. R. 2020.");
});

test("citaRIS: autores, fecha, páginas completas y colectivos", () => {
  const ris = F.citaRIS({ ...base, autores: ["Devereaux PJ", "POISE Study Group"], colectivos: ["POISE Study Group"], pmcid: "PMC1" });
  const l = ris.split("\n");
  assert.equal(l[0], "TY  - JOUR");
  assert.ok(l.includes("AU  - Devereaux, PJ"));
  assert.ok(l.includes("AU  - POISE Study Group"), "el nombre de un grupo queda tal cual");
  assert.ok(l.includes("DA  - 2008/05/31"));
  assert.ok(l.includes("SP  - 1839") && l.includes("EP  - 1847"), "EP completa la página final");
  assert.ok(l.includes("AN  - PMID:18479744"));
  assert.ok(l.includes("UR  - https://pubmed.ncbi.nlm.nih.gov/18479744/"));
  assert.ok(l.includes("N1  - PMCID: PMC1"));
  assert.equal(l[l.length - 1], "ER  - ");
});

test("citaRIS: sin mes ni páginas no escribe campos vacíos", () => {
  const ris = F.citaRIS({ titulo: "T", anio: "2020", fecha: "2020", autores: [] });
  assert.ok(ris.includes("DA  - 2020") && !/\b(SP|EP|VL|IS|DO|AN)  - /.test(ris));
});

// --- PubMed -----------------------------------------------------------------------------------------------------------
test("consultaPubmed: tipos y texto completo", () => {
  assert.equal(F.consultaPubmed("delirium", [], false), "delirium");
  assert.equal(F.consultaPubmed("delirium", ["rct", "meta"], false), '(delirium) AND ("Randomized Controlled Trial"[pt] OR "Meta-Analysis"[pt])');
  assert.equal(F.consultaPubmed("delirium", [], true), '(delirium) AND "free full text"[sb]');
  assert.equal(F.consultaPubmed("d", ["guia"], true), '((d) AND (("Guideline"[pt] OR "Practice Guideline"[pt]))) AND "free full text"[sb]');
});

test("nombreBusqueda: filtros entre paréntesis y consulta larga recortada", () => {
  assert.equal(F.nombreBusqueda("delirium", [], false), "delirium");
  assert.equal(F.nombreBusqueda("delirium", ["rct", "meta"], true), "delirium (RCT, Metaanálisis, texto completo gratis)");
  const n = F.nombreBusqueda("x".repeat(100), ["rct"], false);
  assert.equal(n, "x".repeat(77) + "… (RCT)");
});

test("parsearResumen: tipo, autor, DOI en minúsculas y año", () => {
  const d = { title: "Un título.", source: "Br J Anaesth", pubdate: "2019 Jan 5", pubtype: ["Journal Article", "Review", "Systematic Review"],
    authors: [{ name: "Smith J" }, { name: "Lee K" }], articleids: [{ idtype: "doi", value: "10.1000/ABC" }, { idtype: "pmc", value: "PMC9" }] };
  const r = F.parsearResumen("1", d);
  assert.deepEqual(r, { pmid: "1", titulo: "Un título", revista: "Br J Anaesth", anio: "2019", doi: "10.1000/abc", pmcid: "PMC9",
    tipo: "rev. sistemática", autor: "Smith J et al." });
  assert.equal(F.parsearResumen("2", { title: "T", pubtype: ["Letter"], authors: [{ name: "Solo S" }] }).autor, "Solo S");
  assert.equal(F.parsearResumen("3", {}).anio, "");
});

test("buscarPubmed: arma el esearch (fechas de publicación o de ingreso) y lee el recuento", async () => {
  llamadas.length = 0;
  responder = () => ({ esearchresult: { idlist: ["1", "2"], count: "57", querytranslation: "t" } });
  const r = await F.buscarPubmed("q", { n: 20, desde: "2015", hasta: "", orden: "fecha" });
  assert.deepEqual(r, { ids: ["1", "2"], total: 57, traduccion: "t" });
  let u = new URL(llamadas.at(-1));
  assert.equal(u.searchParams.get("datetype"), "pdat");
  assert.equal(u.searchParams.get("mindate"), "2015");
  assert.equal(u.searchParams.get("maxdate"), "3000");
  assert.equal(u.searchParams.get("sort"), "pub_date");
  assert.equal(u.searchParams.get("tool"), "vault-apuntes");
  await F.buscarPubmed("q", { n: 0, edat: "2026-11-01", orden: "fecha", desde: "2015" });
  u = new URL(llamadas.at(-1));
  assert.equal(u.searchParams.get("datetype"), "edat", "las novedades se cuentan por ingreso, aunque haya Desde");
  assert.equal(u.searchParams.get("mindate"), "2026/11/01");
  assert.equal(u.searchParams.get("retmax"), "0");
  await F.buscarPubmed("q", { n: 5, orden: "relevancia" });
  u = new URL(llamadas.at(-1));
  assert.equal(u.searchParams.get("datetype"), null);
  assert.equal(u.searchParams.get("sort"), "relevance");
});

test("ncbi: reintenta y al tercer fallo lanza el error", async () => {
  llamadas.length = 0;
  let n = 0;
  responder = () => (++n < 3 ? new Error("red") : { ok: 1 });
  assert.deepEqual(await F.ncbi("esearch.fcgi", { a: 1 }), { ok: 1 });
  assert.equal(llamadas.length, 3);
  llamadas.length = 0;
  responder = () => new Error("caído");
  await assert.rejects(F.ncbi("esearch.fcgi", { a: 1 }), /caído/);
  assert.equal(llamadas.length, 3);
});

// --- descarga masiva --------------------------------------------------------------------------------------------------
test("DescargaMasiva.motivo: clasifica la salida de agregar_articulo.py", () => {
  const m = (s) => F.DescargaMasiva.prototype.motivo.call(null, s);
  assert.match(m("Detenido (SIGLA_FALTA)"), /no tiene sigla/);
  assert.match(m("Detenido (REVISAR)"), /nombre para revisar/);
  assert.match(m("Detenido (SIGLA_NO_APROBADA)"), /nombre para revisar/);
  assert.match(m("… ya tiene ficha …"), /ya tiene ficha/);
  assert.match(m("no se consiguió el PDF"), /sin PDF abierto/);
  assert.match(m("no apareció un PDF nuevo"), /sin PDF abierto/);
  assert.match(m("es material suplementario"), /sin PDF abierto/);
  assert.match(m("algo raro"), /otro motivo/);
});

// --- utilidades -------------------------------------------------------------------------------------------------------
test("ordenarProf ordena las claves a cualquier profundidad y respeta los arreglos", () => {
  const o = F.ordenarProf({ b: { z: 1, a: [{ y: 1, x: 2 }] }, a: 0 });
  assert.equal(JSON.stringify(o), '{"a":0,"b":{"a":[{"x":2,"y":1}],"z":1}}');
});

test("hexRgb, wid, rotulo, retractado, hoy", () => {
  assert.deepEqual(F.hexRgb("#ff8000"), [255, 128, 0]);
  assert.deepEqual(F.hexRgb("zz"), [136, 136, 136]);
  assert.equal(F.wid("https://openalex.org/W123"), "W123");
  assert.equal(F.wid(undefined), "");
  assert.equal(F.rotulo({ autor: "Smith", año: 2020 }), "Smith 2020");
  assert.equal(F.rotulo(undefined), "");
  assert.equal(F.retractado({ retractado: true }), true);
  assert.equal(F.retractado({ retractado: true, retraccion: { veredicto: "no" } }), false);
  assert.equal(F.retractado({}), false);
  assert.match(F.hoy(), /^\d{4}-\d{2}-\d{2}$/);
});

test("apellido: primer autor; vacío si es un grupo", () => {
  const j = (n) => ({ authorships: [{ author: { display_name: n } }] });
  assert.equal(F.apellido(j("Pierre J. Devereaux")), "Devereaux");
  assert.equal(F.apellido(j("POISE Study Group")), "");
  assert.equal(F.apellido({}), "");
});

test("secciones: parte un abstract estructurado de OpenAlex y deja el resto igual", () => {
  const md = "*OpenAlex* resumen\n\nBACKGROUND: uno. METHODS: dos. RESULTS: tres.";
  const s = F.secciones(md);
  assert.match(s, /\*\*Background:\*\* uno\./);
  assert.match(s, /\*\*Methods:\*\* dos\./);
  assert.match(s, /\*\*Results:\*\* tres\./);
  const suelto = "*OpenAlex* resumen\n\nCOVID-19: un texto sin más rótulos.";
  assert.equal(F.secciones(suelto), suelto);
  assert.equal(F.secciones("otra cosa\n\nBACKGROUND: a. METHODS: b."), "otra cosa\n\nBACKGROUND: a. METHODS: b.");
});

test("enParalelo: procesa todos y no pasa del límite", async () => {
  let activos = 0, maximo = 0;
  const hechos = [];
  await F.enParalelo([1, 2, 3, 4, 5, 6, 7], 3, async (x) => {
    maximo = Math.max(maximo, ++activos);
    await new Promise((r) => _setTimeout(r, 2));
    hechos.push(x);
    activos--;
  });
  assert.deepEqual(hechos.sort(), [1, 2, 3, 4, 5, 6, 7]);
  assert.ok(maximo <= 3 && maximo > 1);
});

// --- Datos: lista de lectura y búsquedas guardadas, con un disco en memoria --------------------------------------------
function datosConDisco() {
  const disco = new Map();
  const app = { vault: { adapter: {
    exists: async (r) => disco.has(r),
    read: async (r) => disco.get(r),
    write: async (r, t) => { disco.set(r, t); },
  } } };
  return { d: new F.Datos(app), disco };
}
const RUTA_B = "00 Sistema/Datos/PubMed/busquedas.json";
const RUTA_L = "00 Sistema/Datos/PubMed/lista.json";

test("búsquedas guardadas: duplicados, marcar vista, revisar y quitar", async () => {
  const { d, disco } = datosConDisco();
  const id = await d.guardarBusqueda({ consulta: "delirium", tipos: ["rct", "meta"], gratis: false });
  assert.ok(id);
  assert.equal(await d.guardarBusqueda({ consulta: "delirium", tipos: ["meta", "rct"], gratis: false }), false, "mismos filtros en otro orden");
  assert.ok(await d.guardarBusqueda({ consulta: "delirium", tipos: ["rct", "meta"], gratis: true }), "otro filtro es otra búsqueda");
  const b = (await d.busquedasGuardadas())[id];
  assert.deepEqual([b.nombre, b.tipos, b.visto, b.creada], ["delirium (Metaanálisis, RCT)", ["meta", "rct"], F.hoy(), F.hoy()]);
  assert.equal(JSON.parse(disco.get(RUTA_B))[id].consulta, "delirium", "se escribió en el disco");

  b.visto = "2026-01-15";
  llamadas.length = 0;
  responder = () => ({ esearchresult: { idlist: [], count: "4" } });
  await d.revisarBusqueda(id);
  const u = new URL(llamadas.at(-1));
  assert.equal(u.searchParams.get("mindate"), "2026/01/15");
  assert.match(u.searchParams.get("term"), /Randomized Controlled Trial/);
  assert.deepEqual([b.nuevos, b.revisada], [4, F.hoy()]);

  await d.marcarBusquedaVista(id);
  assert.deepEqual([b.nuevos, b.visto], [0, F.hoy()]);
  assert.equal(JSON.parse(disco.get(RUTA_B))[id].nuevos, 0);

  responder = () => new Error("sin red");
  b.nuevos = 9;
  await assert.rejects(d.revisarBusqueda(id));
  assert.equal(b.nuevos, 9, "sin red se conserva el último recuento");

  await d.quitarBusqueda(id);
  assert.equal(Object.keys(JSON.parse(disco.get(RUTA_B))).length, 1);
});

test("agregarObrasALista: PMID de OpenAlex, PMID por DOI, repetidos y fallas", async () => {
  const { d, disco } = datosConDisco();
  d.obras = { W1: { pmid: "111" }, W2: { doi: "10.1/DOI-UNICO" }, W3: {}, W4: { doi: "10.1/ambiguo" }, W5: { pmid: "555" } };
  llamadas.length = 0;
  responder = (url) => {
    const u = new URL(url);
    if (u.pathname.endsWith("esearch.fcgi")) {
      const t = u.searchParams.get("term");
      return { esearchresult: { idlist: t.startsWith("10.1/doi-unico") ? ["222"] : ["7", "8"] } };
    }
    if (u.pathname.endsWith("esummary.fcgi")) {
      const id = u.searchParams.get("id");
      if (id === "555") return { result: {} };   // PubMed no devuelve datos
      return { result: { [id]: { title: `Título ${id}.`, source: "Rev", pubdate: "2020", authors: [{ name: "Ana A" }], articleids: [] } } };
    }
    return {};
  };
  const avance = [];
  const r = await d.agregarObrasALista(["W1", "W2", "W3", "W4", "W5", "W1"], (i, n) => avance.push([i, n]));
  assert.equal(r.agregados, 2);
  assert.equal(r.ya, 1, "W1 repetido cuenta como ya estaba");
  assert.deepEqual(r.fallan.map(([w, m]) => [w, m]), [["W3", "sin PMID en PubMed"], ["W4", "sin PMID en PubMed"], ["W5", "PubMed no devolvió datos"]]);
  assert.deepEqual(Object.keys(JSON.parse(disco.get(RUTA_L))).sort(), ["111", "222"]);
  assert.equal(avance.at(-1)[0], 6);
  assert.ok(llamadas.some((u) => new URL(u).searchParams.get("term") === "10.1/doi-unico[doi]"), "el DOI se busca en minúsculas");
});

test("Zotero: argumentos y lectura de la salida de zotero-cli", () => {
  const a = F.argsZotero({ pmid: "31405892", doi: "10.1/x" }, "Col/Sub");
  assert.deepEqual(a.slice(0, 5), ["--json", "add", "pmid", "31405892", "-c"]);
  assert.ok(a.includes("--create-collections") && a.includes("--attach-mode") && a[a.indexOf("--if-exists") + 1] === "file");
  assert.deepEqual(F.argsZotero({ pmid: "1", doi: "10.1/x" }, "C", true).slice(2, 4), ["doi", "10.1/x"]);
  assert.deepEqual(F.argsZotero({ doi: "10.1/x" }, "C").slice(2, 4), ["doi", "10.1/x"], "sin PMID va por DOI");

  const ok = F.leerSalidaZotero('{"ok": true, "data": {"text": "# a\\n\\nSuccessfully added: **T**\\nItem key: `K`"}}', 0);
  assert.equal(ok.ok, true);
  assert.match(ok.texto, /^# a Successfully added: \*\*T\*\* Item key/, "espacios y saltos colapsados");
  assert.equal(F.leerSalidaZotero("...aviso del shell...\n{\"ok\": true, \"data\": {\"text\": \"listo\"}}", 0).texto, "listo", "avisos antes del JSON");
  const e = F.leerSalidaZotero('{"ok": false, "error": {"message": "no journal-article record"}}', 1);
  assert.deepEqual([e.ok, e.texto], [false, "no journal-article record"]);
  const m = F.leerSalidaZotero("Traceback\nConnectionRefusedError: algo", 1);
  assert.deepEqual([m.ok, m.texto], [false, "ConnectionRefusedError: algo"], "sin JSON: la última línea");
  assert.match(F.leerSalidaZotero("", 2).texto, /código 2/);
});

test("enviarAZotero: marca los enviados, reintenta por DOI y se detiene si el primero falla", async () => {
  const { d, disco } = datosConDisco();
  const reg = (pmid, doi) => ({ pmid, doi, titulo: "T" + pmid, agregado: "2026-01-01" });
  const lista = { 1: reg("1", "10.1/a"), 2: reg("2", "10.1/b"), 3: reg("3", ""), 4: reg("4", "") };
  d.listaDatos = lista;
  const pedidos = [];
  const correr = async (args) => {
    pedidos.push(args.slice(2, 4).join(":"));
    if (args[2] === "pmid" && args[3] === "2") return { ok: false, texto: "no journal-article record for PMID" };
    if (args[2] === "pmid" && args[3] === "3") return { ok: false, texto: "timeout" };
    return { ok: true, texto: "ok" };
  };
  const avance = [];
  let pings = 0;
  const r = await d.enviarAZotero(Object.values(lista), (i, n) => avance.push([i, n]), correr, async () => { pings++; return true; });
  assert.equal(pings, 1, "primero comprueba que Zotero esté abierto");
  assert.deepEqual(pedidos, ["pmid:1", "pmid:2", "doi:10.1/b", "pmid:3", "pmid:4"]);
  assert.equal(r.hechos, 3);
  assert.deepEqual(r.fallos, [["3", "timeout"]]);
  assert.equal(r.detenido, false);
  const g = JSON.parse(disco.get(RUTA_L));
  assert.deepEqual(Object.keys(g).filter((k) => g[k].zotero), ["1", "2", "4"]);
  assert.equal(g[1].zotero, F.hoy());
  assert.deepEqual(avance.at(-1), [3, 4], "avisa antes de cada artículo");

  // el primero falla: es la configuración, no el artículo
  const d2 = datosConDisco().d;
  d2.listaDatos = { 1: reg("1", ""), 2: reg("2", "") };
  const llamó = [];
  const r2 = await d2.enviarAZotero(Object.values(d2.listaDatos), () => {}, async (a) => { llamó.push(a[3]); return { ok: false, texto: "sin autorización" }; }, async () => true);
  assert.deepEqual([r2.detenido, r2.hechos, llamó.length], [true, 0, 1], "no sigue con los demás");

  // Zotero cerrado
  const r3 = await d2.enviarAZotero([reg("9", "")], () => {}, async () => { throw new Error("no debía correr"); }, async () => false);
  assert.equal(r3.cerrado, true);
});

test("estadoLista: categoría, lectura y apunte según las propiedades de la ficha", () => {
  assert.deepEqual(F.estadoLista(null), { categoria: "sin-descargar", lectura: "", apunte: "" });
  assert.deepEqual(F.estadoLista({ estado_lectura: null, apunte: null }), { categoria: "en-vault", lectura: "", apunte: "" });
  assert.deepEqual(F.estadoLista({ apunte: "[[Rosero 2015|Rosero]]" }), { categoria: "con-apunte", lectura: "", apunte: "Rosero 2015" }, "sin corchetes ni alias");
  assert.equal(F.estadoLista({ estado_lectura: "leyendo", apunte: "[[A]]" }).categoria, "con-apunte", "leyendo no cuenta como leído");
  assert.equal(F.estadoLista({ estado_lectura: "leído" }).categoria, "leido");
  assert.equal(F.estadoLista({ estado_lectura: "Revisado", apunte: "[[A]]" }).categoria, "leido", "leído gana sobre con apunte");
  assert.equal(F.estadoLista({ estado_lectura: "por-leer" }).categoria, "en-vault");
});

test("Datos.consultar: con DOI distinto solo vale si el PMID de OpenAlex es el de PubMed para el DOI de la nota", async () => {
  const obra = (doi, pmid) => ({ id: "https://openalex.org/W9", doi: "https://doi.org/" + doi, ids: { pmid: "https://pubmed.ncbi.nlm.nih.gov/" + pmid }, title: "T" });
  // pubmed: lo que esearch da para el DOI de la nota; oa: lo que OpenAlex devuelve a cualquier consulta
  const caso = async ({ doiNota, pmidNota, oa, pubmed }) => {
    const d = datosConDisco().d;
    d.obras = {}; d.extra = {};
    d.indexarFichas = () => {};
    d.pedir = async () => oa;
    responder = (url) => (new URL(url).pathname.endsWith("esearch.fcgi") ? { esearchresult: { idlist: pubmed } } : {});
    const doc = globalThis.document;   // limpiar() quita las etiquetas del título con un elemento de mentira
    globalThis.document = { ...doc, createElement: () => ({ set innerHTML(v) { this.value = v; } }) };
    let w;
    try { w = await d.consultar(doiNota, pmidNota); } finally { globalThis.document = doc; }
    return { w, conflicto: d.conflicto };
  };
  // el DOI coincide: no se mira el PMID
  assert.equal((await caso({ doiNota: "10.1/a", pmidNota: "", oa: obra("10.1/a", "1"), pubmed: ["1"] })).w, "W9");
  // DOI distinto, mismo PMID que PubMed da para el DOI de la nota: es el mismo artículo (dos DOI registrados)
  assert.equal((await caso({ doiNota: "10.1/viejo", pmidNota: "", oa: obra("10.1/nuevo", "1"), pubmed: ["1"] })).w, "W9");
  // DOI distinto y PubMed no resuelve el DOI: vale el PMID de la nota
  assert.equal((await caso({ doiNota: "10.1/viejo", pmidNota: "1", oa: obra("10.1/nuevo", "1"), pubmed: [] })).w, "W9");
  // CASOS NEGATIVOS: el registro de OpenAlex tiene otro PMID que el de PubMed para el DOI de la nota → otro artículo
  const n1 = await caso({ doiNota: "10.1/a", pmidNota: "", oa: obra("10.1/otro", "2"), pubmed: ["1"] });
  assert.equal(n1.w, null);
  assert.equal(n1.conflicto.doi, "10.1/otro", "queda anotado el DOI en conflicto");
  // PubMed da más de un resultado (no es único): cuenta el PMID de la nota, que no coincide
  assert.equal((await caso({ doiNota: "10.1/a", pmidNota: "5", oa: obra("10.1/otro", "2"), pubmed: ["1", "2"] })).w, null);
  // el registro de OpenAlex no trae PMID: no se puede afirmar que sea el mismo
  assert.equal((await caso({ doiNota: "10.1/a", pmidNota: "5", oa: { id: "https://openalex.org/W9", doi: "https://doi.org/10.1/otro", ids: {} }, pubmed: ["1"] })).w, null);
});
