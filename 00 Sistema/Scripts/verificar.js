// Verificación final de apuntes (procedimiento de artículo, punto 11 y anexos A.5 y B.7; procedimiento de clase, punto 5.4).
// Las notas con tipo: clase tienen sus propias comprobaciones (ver "Apunte de clase" más abajo), y las de tipo: transcripcion-clase
// también ("Transcripción de clase"). Se ejecuta dentro de Obsidian con verificar.sh,
// que reemplaza __NOTAS__ por la lista de rutas. No usa temporizadores ni abre pestañas: renderiza cada
// tabla y figura con Dataview en un elemento aparte, así funciona aunque Obsidian esté en segundo plano.
// Devuelve un informe: ✓ cumple, ✗ falla, · informativo. La última línea dice si todo está correcto.
(async () => {
  const NOTAS = __NOTAS__;
  const FC = __FLASHCARDS__;  // resultado de flashcards.py revisar --json (lo pone verificar.sh)
  const mc = app.metadataCache, out = [];
  const citekeys = [];
  let fallas = 0;
  const ok = (cond, txt) => { if (!cond) fallas++; out.push(`  ${cond ? "✓" : "✗"} ${txt}`); };
  const dv = app.plugins.plugins.dataview;
  const Comp = dv ? Object.getPrototypeOf(Object.getPrototypeOf(dv.constructor)) : null;
  const cargar = src => new Promise(res => { const im = new Image(); im.onload = () => res(im.naturalWidth > 0); im.onerror = () => res(false); im.src = src; });
  const FINALES = ["Información complementaria", "Inconsistencias internas del artículo", "Referencias (References)"];

  for (const p of NOTAS) {
    const f = app.vault.getAbstractFileByPath(p);
    out.push(`\n${p.split("/").pop()}`);
    if (!f) { ok(false, "la nota no existe"); continue; }
    const c = mc.getFileCache(f) || {}, fm = c.frontmatter || {}, H = c.headings || [];
    const txt = await app.vault.cachedRead(f);
    if (fm.citekey) citekeys.push(String(fm.citekey));
    if (fm.tipo === "transcripcion-clase") { transcripcion(p, f, c, fm, txt); continue; }
    const fcNota = FC.por_apunte[p];
    out.push(`  · flashcards: ${fcNota ? fcNota.tarjetas + " tarjeta(s) en " + fcNota.nota : "sin nota de flashcards"}`);

    // Enlaces, etiquetas, encabezados, plantilla
    const nr = mc.unresolvedLinks[p] || {};
    ok(Object.keys(nr).length === 0, `enlaces internos sin resolver: ${Object.keys(nr).length ? JSON.stringify(nr) : "ninguno"}`);
    ok((c.tags || []).length === 0, `etiquetas en el texto: ${(c.tags || []).map(t => t.tag + " (l. " + (t.position.start.line + 1) + ")").join(", ") || "ninguna"}`);
    const hs = H.map(h => h.heading), dup = [...new Set(hs.filter((h, i) => hs.indexOf(h) !== i))];
    ok(dup.length === 0, `encabezados repetidos: ${dup.join(" | ") || "ninguno"}`);
    ok(!txt.includes("%% PLANTILLA"), "sin comentarios %% PLANTILLA");

    // Diagramas Mermaid: que cada bloque se pueda dibujar (mermaid.parse, sin renderizar)
    const bloques = [...txt.matchAll(/^```mermaid\n([\s\S]*?)^```/gm)];
    if (bloques.length) {
      if (!window.mermaid?.parse) out.push(`  · ${bloques.length} diagrama(s) Mermaid no comprobado(s): Mermaid no está cargado (abrir cualquier nota con un diagrama y repetir)`);
      else {
        const malos = [];
        for (const b of bloques) {
          try { await window.mermaid.parse(b[1]); }
          catch (e) { malos.push(`l. ${txt.slice(0, b.index).split("\n").length}: ${String(e.message || e).split("\n").slice(0, 2).join(" ").slice(0, 120)}`); }
        }
        ok(malos.length === 0, `diagramas Mermaid (${bloques.length}): ${malos.length ? "con error " + malos.join(" | ") : "todos se dibujan"}`);
      }
    }

    if (fm.tipo === "clase") { await clase(p, f, c, fm, H, txt); continue; }

    // Estructura según version_plantilla (procedimiento de artículo, punto 11): 14, las secciones fijas de la Plantilla
    // artículo v14; 15, la Plantilla artículo por secciones v15 (Anexo A.5: puntos clave, enlace a la página del PDF en
    // cada sección, sin las secciones de la plantilla anterior); sin ella (revisión clínica y apuntes anteriores), las
    // secciones finales sin número, con título fijo y en orden (Anexo B.7). En todos los casos, H2 numerados correlativos.
    // 16: Plantilla revisión clínica v16, con la estructura del Anexo B pero sin la sección Referencias ni citas, y con un
    // enlace a una página del PDF en cada sección (B.4 y B.7).
    const vp = Number(fm.version_plantilla), v14 = vp === 14, v15 = vp === 15, v16 = vp === 16, nueva = v14 || v15;
    const sinRefs = nueva || v16;
    // Los números no se repiten entre plantillas: uno desconocido falla en vez de revisarse como un apunte anterior.
    if (fm.version_plantilla != null && fm.version_plantilla !== "" && !nueva && !v16)
      ok(false, `version_plantilla ${fm.version_plantilla}: no es una versión conocida (14, Plantilla artículo; 15, por secciones; 16, revisión clínica)`);
    const h2 = H.filter(h => h.level === 2).map(h => h.heading);
    const nums = h2.map(h => h.match(/^(\d+)\. /)?.[1]).filter(Boolean).map(Number);
    ok(nums.length > 0 && nums.every((n, i) => n === i + 1), `H2 numerados correlativos: ${nums.join(", ")}`);
    // Texto de un encabezado: hasta el siguiente del mismo nivel o superior.
    const finDe = h => H.slice(H.indexOf(h) + 1).find(x => x.level <= h.level)?.position.start.offset ?? txt.length;
    if (v14) {
      const FIJAS = ["1. Pregunta y resultado principal", "2. Contexto y métodos", "3. Resultados", "4. Análisis crítico", "5. Aplicabilidad clínica (bottom line)"];
      const numeradas = h2.filter(h => /^\d+\. /.test(h));
      ok(numeradas.length === FIJAS.length && FIJAS.every((s, i) => numeradas[i] === s),
        `secciones de la Plantilla artículo v14, con su título y en orden: ${FIJAS.every((s, i) => numeradas[i] === s) ? "sí" : "se esperaba " + FIJAS.join(" | ") + "; hay " + numeradas.join(" | ")}`);
      const h3 = H.filter(h => h.level === 3).map(h => h.heading);
      const faltanSub = ["3.1 ", "4.1 Riesgo de sesgo", "4.2 Fortalezas y limitaciones", "4.3 Inconsistencias internas"].filter(s => !h3.some(h => h.startsWith(s)));
      ok(faltanSub.length === 0, `subtemas fijos 3.1, 4.1, 4.2 y 4.3: ${faltanSub.length ? "faltan " + faltanSub.join(", ") : "sí"}`);
      ok(/^> \[!info\] Ficha bibliográfica\s*$/m.test(txt) && /^> \[!summary\] PICO y conclusión\s*$/m.test(txt), "ficha bibliográfica y callout PICO");
    } else if (v15) {
      // 1. Puntos clave: primera sección, con su resumen y una viñeta por sección principal (al menos 3, sin máximo desde el
      // 2026-12-03), cada una con enlace a una sección del apunte. Las secciones sin viñeta solo se informan con «·».
      const hPk = H.find(h => h.level === 2 && /^\d+\. /.test(h.heading));
      let pk = "FALTA: la primera sección numerada debe ser «1. Puntos clave»", pkOk = false;
      if (hPk?.heading === "1. Puntos clave") {
        const sec = txt.slice(hPk.position.end.offset, finDe(hPk));
        const resumen = /^\*\*Resumen:\*\*\s*\S/m.test(sec);
        const vin = sec.split("\n").filter(l => /^[-*] /.test(l)), conEnlace = vin.filter(l => /\[\[#[^\]]+\]\]/.test(l));
        pkOk = resumen && vin.length >= 3 && conEnlace.length === vin.length;
        pk = `resumen ${resumen ? "sí" : "FALTA"}; ${vin.length} viñeta(s) (al menos 3), ${conEnlace.length} con enlace a su sección`;
        const enlazadas = new Set(vin.flatMap(l => [...l.matchAll(/\[\[#(\d+)[.\s]/g)].map(m => m[1])));
        const sinVin = H.filter(h => h.level === 2 && /^\d+\. /.test(h.heading) && h !== hPk).map(h => h.heading.split(".")[0]).filter(n => !enlazadas.has(n));
        if (sinVin.length) out.push(`  · puntos clave: secciones sin viñeta propia: ${sinVin.join(" ")} (una sección breve o de contexto puede ir en la de la vecina)`);
      }
      ok(pkOk, `1. Puntos clave: ${pk}`);
      ok(/^> \[!info\] Ficha bibliográfica\s*$/m.test(txt), "ficha bibliográfica");
      // Cada sección desde la 2 enlaza a su página del PDF: es el camino a la fuente, en lugar de las citas y referencias.
      const secs = H.filter(h => h.level === 2 && /^\d+\. /.test(h.heading) && h !== hPk);
      const sinPag = secs.filter(h => !(c.links || []).some(l => l.position.start.offset > h.position.end.offset && l.position.start.offset < finDe(h) && /\.pdf#page=\d+$/.test(l.link)));
      ok(secs.length > 0 && sinPag.length === 0, `enlace a una página del PDF en cada sección (${secs.length}): ${sinPag.length ? "falta en " + sinPag.map(h => h.heading.split(" ")[0]).join(" ") : "sí"}`);
      const viejas = FINALES.filter(s => h2.includes(s)).concat(/^> \[!note\]- Convenciones de este apunte\s*$/m.test(txt) ? ["callout de convenciones"] : []);
      ok(viejas.length === 0, `sin secciones de la plantilla anterior: ${viejas.join(", ") || "ninguna"}`);
      const adv = txt.match(/^> \[!warning\] Advertencias de lectura\s*\n((?:>.*(?:\n|$))*)/m);
      if (adv) { const n = adv[1].split("\n").filter(l => /^> ?(?:[-*]|\d+\.) /.test(l)).length; ok(n >= 1 && n <= 3, `advertencias de lectura: ${n} (de 1 a 3)`); }
      else out.push("  · advertencias de lectura: no hay (son opcionales)");
    } else {
      const fin = v16 ? FINALES.slice(0, 2) : FINALES;
      const pos = fin.map(t => h2.indexOf(t));
      ok(pos.every(x => x >= 0) && pos.every((x, i) => i === 0 || x > pos[i - 1]) && pos[0] > h2.findLastIndex(h => /^\d+\. /.test(h)),
        `secciones finales sin número y en orden: ${pos.map((x, i) => fin[i] + (x >= 0 ? "" : " (FALTA)")).join(" → ")}`);
      if (v16) {
        ok(!h2.includes(FINALES[2]), `sin la sección ${FINALES[2]} (revisión clínica v16)`);
        const secs = H.filter(h => h.level === 2 && /^\d+\. /.test(h.heading) && !/^1\. /.test(h.heading));
        const sinPag = secs.filter(h => !(c.links || []).some(l => l.position.start.offset > h.position.end.offset && l.position.start.offset < finDe(h) && /\.pdf#page=\d+$/.test(l.link)));
        ok(secs.length > 0 && sinPag.length === 0, `enlace a una página del PDF en cada sección desde la 2 (${secs.length}): ${sinPag.length ? "falta en " + sinPag.map(h => h.heading.split(" ")[0]).join(" ") : "sí"}`);
      }
    }

    // Propiedades
    ok(fm.tipo === "articulo", `tipo: articulo (aparece en Apuntes.base): ${fm.tipo}`);
    const numeros = ["año", "n_referencias", "n_citas", "percentil_citas", "n_sitios", "n_pacientes", "n_estudios_incluidos", "n_intervencion", "n_comparador", "version_plantilla"];
    const malos = numeros.filter(k => fm[k] !== undefined && fm[k] !== null && typeof fm[k] !== "number");
    ok(malos.length === 0, `propiedades numéricas leídas como número: ${malos.length ? "fallan " + malos.join(", ") : "sí"}`);
    const revision = [].concat(fm.tipo_estudio || []).includes("Revisión narrativa");
    const revisionClinica = [].concat(fm.tipo_estudio || []).includes("Revisión clínica");
    const clases = [].concat(fm.cssclasses || []);
    ok(!revision || clases.includes("revision-narrativa"), `cssclasses ${revision ? "con revision-narrativa (es revisión narrativa)" : "(no aplica: no es revisión narrativa)"}: ${JSON.stringify(clases)}`);
    ok(!revisionClinica || clases.includes("revision-clinica"), `cssclasses ${revisionClinica ? "con revision-clinica (es revisión clínica)" : "(no aplica: no es revisión clínica)"}: ${JSON.stringify(clases)}`);
    const debate = [].concat(fm.tipo_estudio || []).includes("Debate Pro-Con");
    ok(!debate || clases.includes("debate"), `cssclasses ${debate ? "con debate (es Debate Pro-Con)" : "(no aplica: no es Debate Pro-Con)"}: ${JSON.stringify(clases)}`);
    const editorial = [].concat(fm.tipo_estudio || []).includes("Editorial");
    ok(!editorial || clases.includes("editorial"), `cssclasses ${editorial ? "con editorial (es Editorial)" : "(no aplica: no es Editorial)"}: ${JSON.stringify(clases)}`);
    if (!nueva) ok(/^> \[!note\]- Convenciones de este apunte$/m.test(txt), "callout de convenciones plegado");
    const cy = [...new Set((c.frontmatterLinks || []).map(l => l.link.split("#")[0]).filter(l => l.startsWith("Conceptos/")))];
    const cb = new Set((c.links || []).map(l => l.link.split("#")[0]));
    const sinCuerpo = cy.filter(l => !cb.has(l));
    ok(sinCuerpo.length === 0, `conceptos de las propiedades enlazados en el cuerpo (${cy.length}): ${sinCuerpo.length ? "faltan " + sinCuerpo.join(", ") : "sí"}`);

    // Referencias. La v14 y la v15 no las transcriben: si alguna se agregó (profundización), se revisa que cada cita tenga su referencia.
    const ids = new Set([...txt.matchAll(/\^ref(\d+)\s*$/gm)].map(m => m[1]));
    const cit = new Set([...txt.matchAll(/#\^ref(\d+)\|/g)].map(m => m[1]));
    const sinCita = [...ids].filter(i => !cit.has(i)), inexist = [...cit].filter(i => !ids.has(i));
    if (!sinRefs) ok(ids.size === fm.n_referencias && !sinCita.length && !inexist.length,
      `referencias: ${ids.size} (n_referencias ${fm.n_referencias}); sin citar ${sinCita.join(",") || "0"}; citas a inexistentes ${inexist.join(",") || "0"}`);
    if (v16) ok(!ids.size && !cit.size, `sin referencias ni citas [n] (revisión clínica v16): ${ids.size} referencia(s), ${cit.size} cita(s)`);
    else if (ids.size || cit.size) ok(!sinCita.length && !inexist.length, `referencias agregadas: ${ids.size}; sin citar ${sinCita.join(",") || "0"}; citas a inexistentes ${inexist.join(",") || "0"}`);
    else out.push(`  · referencias: la plantilla ${vp} no las transcribe (n_referencias ${fm.n_referencias ?? "vacía"})`);

    // Tablas y figuras: bloque, archivo, render
    for (let i = 0; i < H.length; i++) {
      // Número tal cual el original (1, 5.1…); sin número si el original no lo trae.
      const m = H[i].heading.match(/^(Tabla|Figura|Panel|Recuadro)(?: (\d+(?:\.\d+)*))?\./);
      if (!m) continue;
      const a = H[i].position.end.offset, b = H[i + 1]?.position.start.offset ?? txt.length;
      const ab = { Tabla: "Tab", Figura: "Fig", Panel: "Panel", Recuadro: "Recuadro" }[m[1]], dir = `Adjuntos/${m[1] === "Figura" ? "Figuras" : "Tablas"} de artículos/`;
      const num = m[2] ? ` ${m[2]}` : "";
      // Archivo: " Fig 5.1.webp" con el número del original; sin número, " Fig.webp" o, si hay varias, un ordinal pegado en minúscula (" fig1.webp").
      const fileRe = m[2] ? new RegExp(` ${ab} ${m[2].replace(/\./g, "\\.")}(-\\d+)?\\.webp$`) : new RegExp(` (${ab}|${ab.toLowerCase()}\\d+)(-\\d+)?\\.webp$`);
      const em = (c.embeds || []).filter(e => e.position.start.offset > a && e.position.start.offset < b);
      const arch = em.map(e => mc.getFirstLinkpathDest(e.link, p));
      const nombreOk = em.length > 0 && em.every((e, k) => arch[k]?.path.startsWith(dir) && fileRe.test(e.link));
      const pdfs = (c.links || []).filter(l => l.position.start.offset > a && l.position.start.offset < b && /\.pdf#page=\d+$/.test(l.link) && mc.getFirstLinkpathDest(l.link.split("#")[0], p)).length;
      // Contenido (decisión del 2026-11-05: solo las tablas de uso clínico se transcriben). v14 y v15: lectura clínica siempre
      // y transcripción opcional. Plantillas anteriores: callout plegado o, en una tabla que no es de uso clínico, lectura clínica.
      const bloque = txt.slice(a, b);
      const conCallout = /^> \[!abstract\]/im.test(bloque), lectura = /^\*\*Lectura clínica/m.test(bloque);
      const contenidoOk = nueva ? lectura : conCallout || (lectura && ab !== "Fig");
      const nombre = ab === "Fig" ? "callout de contenido" : "transcripción";
      const contenido = nueva ? (conCallout ? nombre + " y " : "") + (lectura ? "lectura clínica" : "SIN lectura clínica")
        : conCallout ? nombre : ab === "Fig" ? "SIN callout de contenido (una figura lo lleva siempre)"
        : lectura ? "lectura clínica, sin transcripción" : "SIN transcripción ni lectura clínica";
      let render = "sin Dataview: render no comprobado", renderOk = true;
      if (Comp) {
        const el = document.createElement("div"), comp = new Comp(); comp.load();
        await dv.api.renderValue(txt.slice(H[i].position.start.offset, b), el, comp, p, false);
        const co = el.querySelector('.callout[data-callout="abstract"]');
        const filas = co ? [...co.querySelectorAll("table")].map(t => t.querySelectorAll("tbody tr").length) : [];
        const cargan = arch.length > 0 && arch.every(Boolean) && (await Promise.all(arch.map(x => cargar(app.vault.getResourcePath(x))))).every(Boolean);
        renderOk = cargan && (!co || co.classList.contains("is-collapsed") && (ab === "Fig" || filas.length > 0 && filas.every(n => n > 0)));
        render = `${co ? (co.classList.contains("is-collapsed") ? "callout plegado" : "callout ABIERTO") : "sin callout"}, imagen ${cargan ? "carga" : "NO carga"}${co && ab === "Tab" ? ", filas " + (filas.join("+") || "0") : ""}`;
        comp.unload();
      }
      ok(nombreOk && pdfs === 1 && renderOk && contenidoOk, `${m[1]}${num}: ${em.length} imagen(es) en ${nombreOk ? dir : "lugar o nombre INCORRECTO"}, ${pdfs} enlace(s) al PDF, ${contenido}, ${render}`);
    }
  }

  // Apunte de clase (Procedimiento apunte de clase, punto 5.4)
  async function clase(p, f, c, fm, H, txt) {
    out.push("  · apunte de clase");
    const h2 = H.filter(h => h.level === 2).map(h => h.heading);
    const nums = h2.map(h => h.match(/^(\d+)\. /)?.[1]).filter(Boolean).map(Number);
    ok(nums.length > 0 && nums.every((n, i) => n === i + 1), `H2 numerados correlativos: ${nums.join(", ")}`);
    const iDif = h2.indexOf("Diferencias entre la clase y las fuentes");
    const iRef = h2.findLastIndex(h => /^\d+\. Referencias/.test(h));
    ok(iDif >= 0 && iRef > iDif, `sección «Diferencias entre la clase y las fuentes» antes de las referencias: ${iDif < 0 ? "FALTA" : iRef > iDif ? "sí" : "después de las referencias o sin sección de referencias"}`);

    // Propiedades (Vocabulario, Notas de clase)
    ok(fm.tipo === "clase", `tipo: clase`);
    const faltan = ["titulo", "curso", "orden_curso", "docente", "rotacion", "fecha_creacion"].filter(k => vacia(fm, k));
    ok(faltan.length === 0, `propiedades llenas: ${faltan.length ? "faltan " + faltan.join(", ") : "sí"}`);
    ok(typeof fm.orden_curso === "number", `orden_curso leído como número: ${JSON.stringify(fm.orden_curso)}`);

    // Transcripción enlazada (propiedad transcripcion; los apuntes anteriores al 2026-10-26 pueden no tenerla)
    const tr = typeof fm.transcripcion === "string" ? fm.transcripcion.match(/^\[\[([^\]|#]+)/)?.[1] : null;
    const trf = tr ? mc.getFirstLinkpathDest(tr, p) : null;
    if (!tr) out.push("  · sin propiedad transcripcion (apunte anterior a la carpeta Transcripciones de clases)");
    else ok(!!trf && trf.path.startsWith("Adjuntos/Transcripciones de clases/") && mc.getFileCache(trf)?.frontmatter?.tipo === "transcripcion-clase", `transcripcion → ${trf ? trf.path : tr + " NO existe"} (en Adjuntos/Transcripciones de clases, tipo transcripcion-clase)`);

    // Referencias, formato B (aprobado 2026-12-20, estándar del vault): cita \[[[#^refN|N]]\] en el texto y
    // lista «**[N]** ... ^refN» en «## N. Referencias». Las notas al pie ([^N]) se aceptan como formato antiguo, con aviso.
    const defs = new Set([...txt.matchAll(/^\[\^([\w-]+)\]:/gm)].map(m => m[1]));
    if (defs.size) {
      const usos = new Set([...txt.matchAll(/\[\^([\w-]+)\]/g)].filter(m => !(txt[m.index + m[0].length] === ":" && (m.index === 0 || txt[m.index - 1] === "\n"))).map(m => m[1]));
      const sinCita = [...defs].filter(d => !usos.has(d)), inexist = [...usos].filter(u => !defs.has(u));
      ok(defs.size > 0 && !sinCita.length && !inexist.length, `notas al pie: ${defs.size}; sin citar ${sinCita.join(",") || "0"}; citas a inexistentes ${inexist.join(",") || "0"}`);
      out.push("  · referencias en formato antiguo (notas al pie): pasar al formato B [n] con ^refN");
      const ultDef = [...txt.matchAll(/^\[\^([\w-]+)\]:(.*)$/gm)].at(-1);
      ok(!!ultDef && !/PMID/.test(ultDef[2]) && /\b(clase|curso|m[oó]dulo)\b/i.test(ultDef[2]), `última referencia es la clase: ${ultDef ? "[^" + ultDef[1] + "] " + ultDef[2].replace(/[*_]/g, "").trim().slice(0, 70) : "sin referencias"}`);
    } else {
      const refs = [...txt.matchAll(/^\*\*\[(\d+)\]\*\*(.*?)\^ref(\d+)\s*$/gm)];
      const malAncla = refs.filter(m => m[1] !== m[3]).map(m => m[1]);
      const ids = new Set(refs.map(m => m[3]));
      const cit = new Set([...txt.matchAll(/\[\[#\^ref(\d+)\|\1\]\]/g)].map(m => m[1]));
      const sinCita = [...ids].filter(d => !cit.has(d)), inexist = [...cit].filter(u => !ids.has(u));
      const nums = refs.map(m => +m[1]), correl = nums.every((n, i) => n === i + 1);
      ok(ids.size > 0 && !sinCita.length && !inexist.length && !malAncla.length && correl,
        `referencias [n]: ${ids.size}; sin citar ${sinCita.join(",") || "0"}; citas a inexistentes ${inexist.join(",") || "0"}; ancla distinta del número ${malAncla.join(",") || "0"}; correlativas ${correl ? "sí" : "NO"}`);
      const ult = refs.at(-1);
      ok(!!ult && !/PMID/.test(ult[2]) && /\b(clase|curso|m[oó]dulo)\b/i.test(ult[2]), `última referencia es la clase: ${ult ? "[" + ult[1] + "] " + ult[2].replace(/[*_]/g, "").trim().slice(0, 70) : "sin referencias"}`);
    }
    // Abreviaturas al final, antes de las referencias; sin marcas de tiempo ni «(Lámina N)» en el texto
    const iAbr = h2.indexOf("Abreviaturas");
    ok(iAbr >= 0 && iRef > iAbr, `sección «Abreviaturas» antes de las referencias: ${iAbr < 0 ? "FALTA" : iRef > iAbr ? "sí" : "después de las referencias"}`);
    const marcas = (txt.match(/%%\[\d+:\d+(:\d+)?\]%%/g) || []).length, etiquetas = (txt.match(/\(L[áa]minas? \d+[^)]*\)/g) || []).length;
    ok(!marcas && !etiquetas, `sin marcas de tiempo ni «(Lámina N)» en el texto: ${marcas} marca(s), ${etiquetas} etiqueta(s)`);

    // Imágenes: existen, cargan y están dentro de una sección numerada
    const imgs = (c.embeds || []).filter(e => /\.(webp|png|jpe?g|gif)$/i.test(e.link.split("#")[0]));
    const dest = imgs.map(e => mc.getFirstLinkpathDest(e.link.split("#")[0], p));
    const noExisten = imgs.filter((e, k) => !dest[k]).map(e => e.link);
    const cargan = await Promise.all(dest.map(d => d ? cargar(app.vault.getResourcePath(d)) : false));
    const noCargan = imgs.filter((e, k) => dest[k] && !cargan[k]).map(e => e.link);
    const h2num = H.filter(h => h.level === 2 && /^\d+\. /.test(h.heading));
    const fuera = imgs.filter(e => { const prev = H.filter(h => h.position.start.offset < e.position.start.offset); return !prev.length || !h2num.some(h => h.position.start.offset < e.position.start.offset); }).map(e => e.link);
    // Sin imágenes solo si la ficha de estado declara la clase sin láminas (laminas: "no aplica", `estado_clases.py marcar --sin-laminas`)
    const carpetaNota = p.split("/").slice(0, -1).join("/").normalize("NFC");
    const sinLaminas = app.vault.getMarkdownFiles().some(x => {
      if (!x.path.startsWith("Adjuntos/Fichas de clase/")) return false;
      const e = mc.getFileCache(x)?.frontmatter;
      return String(e?.carpeta || "").normalize("NFC") === carpetaNota && e.laminas === "no aplica";
    });
    ok((imgs.length > 0 || sinLaminas) && !noExisten.length && !noCargan.length && !fuera.length,
      `imágenes: ${imgs.length}${sinLaminas ? " (clase sin láminas, según su ficha de estado)" : ""}; no existen ${noExisten.join(", ") || "0"}; no cargan ${noCargan.join(", ") || "0"}; fuera de las secciones numeradas ${fuera.join(", ") || "0"}`);
    // Láminas citadas en el pie de imagen
    const sinLamina = imgs.filter(e => !/L[áa]mina/i.test(e.displayText || "") && !/L[áa]mina/i.test(e.original)).length;
    out.push(`  · imágenes sin «Lámina N» en su descripción: ${sinLamina}`);

    // Huérfanas en Láminas/ de la carpeta de la clase (Adjuntos/ en las carpetas que aún no siguen el estándar)
    const dirClase = p.split("/").slice(0, -1).join("/");
    const usadas = new Set(dest.filter(Boolean).map(d => d.path));
    for (const sub of ["Láminas/", "Adjuntos/"]) {
      const carpeta = dirClase + "/" + sub;
      const enCarpeta = app.vault.getFiles().filter(x => x.path.startsWith(carpeta) && /\.(webp|png|jpe?g)$/i.test(x.path));
      if (!enCarpeta.length) continue;
      const huerf = enCarpeta.filter(x => !usadas.has(x.path)).map(x => x.name);
      out.push(`  · imágenes de ${carpeta} que la nota no usa: ${huerf.join(", ") || "ninguna"}`);
    }

    // Carpeta de la clase (Procedimiento carpeta de clase): solo informa; el detalle lo da carpeta_clase.py revisar
    const nom = dirClase.split("/").at(-1), lamVideo = `${nom} (láminas del video).pdf`, lamNota = `${nom} (láminas).md`, lamRegen = `${nom} (láminas).pdf`;
    const top = app.vault.getAbstractFileByPath(dirClase)?.children || [];
    const tiene = n => top.some(x => x.name === n);
    const falta = [`${nom}.mp4`, `${nom}.mp3`].filter(n => !tiene(n));
    if (!sinLaminas && !tiene(`${nom}.pdf`) && !tiene(lamVideo) && !tiene(lamNota)) falta.push(`${nom}.pdf`);
    const sueltos = top.filter(x => /^(pdf|zip|docx?|pptx?)$/i.test(x.extension || "") && x.name !== `${nom}.pdf` && x.name !== lamVideo && x.name !== lamRegen).map(x => x.name);
    const estadoCarpeta = [falta.length ? "falta " + falta.join(", ") : "", sueltos.length ? "fuera de Material complementario: " + sueltos.join(", ") : "",
      tiene("Adjuntos") ? "Adjuntos/ sin pasar a Láminas/" : ""].filter(Boolean).join("; ");
    out.push(`  · carpeta de la clase: ${estadoCarpeta || "cumple el estándar"}`);
  }

  // Propiedad vacía. fecha_creacion acepta su nombre heredado fecha_agregado (unificadas el 2026-12-15).
  function vacia(fm, k) {
    const v = x => x === undefined || x === null || x === "";
    return k === "fecha_creacion" ? v(fm.fecha_creacion) && v(fm.fecha_agregado) : v(fm[k]);
  }

  // Transcripción de clase (Procedimiento transcripción de clase; vocabulario, Notas de transcripción de clase)
  function transcripcion(p, f, c, fm, txt) {
    out.push("  · transcripción de clase");
    ok(p.startsWith("Adjuntos/Transcripciones de clases/") && f.basename === fm.apunte + " Transcripción",
      `en Adjuntos/Transcripciones de clases y con nombre «<apunte> Transcripción»: ${p}`);
    const faltan = ["apunte", "audio", "duracion_min", "modelo", "vocabulario", "minutos_proceso", "fecha_creacion"]
      .filter(k => vacia(fm, k));
    ok(faltan.length === 0, `propiedades llenas: ${faltan.length ? "faltan " + faltan.join(", ") : "sí"}`);
    ok(typeof fm.duracion_min === "number" && typeof fm.minutos_proceso === "number",
      `duracion_min y minutos_proceso leídos como número: ${JSON.stringify([fm.duracion_min, fm.minutos_proceso])}`);
    const al = (c.frontmatterLinks || []).find(l => l.key === "audio");
    const ad = al ? mc.getFirstLinkpathDest(al.link, p) : null;
    ok(!!ad && /\.(mp3|mp4|m4a|wav)$/i.test(ad.path), `audio → ${ad ? ad.path : al ? al.link + " NO existe" : "sin enlace"}`);
    const em = (c.embeds || []).map(e => mc.getFirstLinkpathDest(e.link, p)?.path || e.link + " (no existe)");
    ok(em.length === 1 && !!ad && em[0] === ad.path, `reproductor del mismo audio bajo el título: ${em.join(", ") || "ninguno"}`);
    const segs = (txt.match(/^\[\d{2,3}:\d\d\] /gm) || []).length;
    ok(segs > 0, `segmentos [mm:ss]: ${segs}`);
    const nr = mc.unresolvedLinks[p] || {};
    ok(Object.keys(nr).length === 0, `enlaces internos sin resolver: ${Object.keys(nr).length ? JSON.stringify(nr) : "ninguno"}`);
    ok((c.tags || []).length === 0, `etiquetas en el texto: ${(c.tags || []).map(t => t.tag + " (l. " + (t.position.start.line + 1) + ")").join(", ") || "ninguna"}`);
    const apuntes = app.vault.getMarkdownFiles().filter(g => {
      const t = mc.getFileCache(g)?.frontmatter?.transcripcion;
      const n = typeof t === "string" ? t.match(/^\[\[([^\]|#]+)/)?.[1] : null;
      return n && mc.getFirstLinkpathDest(n, g.path)?.path === p;
    });
    out.push(`  · apunte que la enlaza: ${apuntes.map(g => g.path).join(", ") || "ninguno (la clase queda en Clases.base → Sin apunte)"}`);
  }

  // Global: imágenes huérfanas
  const usados = new Set();
  for (const g of app.vault.getMarkdownFiles()) for (const e of (mc.getFileCache(g)?.embeds || [])) { const d = mc.getFirstLinkpathDest(e.link.split("#")[0], g.path); if (d) usados.add(d.path); }
  const imgs = app.vault.getFiles().filter(x => /^Adjuntos\/(Tablas|Figuras) de artículos\//.test(x.path));
  // Las de otras corridas de probar_modelos.sh (citekey con "-prueba-") solo se informan: pueden estar a medio
  // hacer en paralelo. Las del citekey de una nota verificada siempre cuentan.
  const propias = n => citekeys.some(k => n.startsWith(k + " "));
  const huerfTodas = imgs.filter(x => !usados.has(x.path)).map(x => x.name);
  const ajenas = huerfTodas.filter(n => n.includes("-prueba-") && !propias(n)), huerfSin = huerfTodas.filter(n => !ajenas.includes(n));
  // Las de los apuntes verificados se avisan aparte (un apunte rehecho que deja recortes sin usar); el resto es global.
  const huerfPropias = huerfSin.filter(propias), huerf = huerfSin.filter(n => !propias(n));
  if (citekeys.length) out.push("\nImágenes de los apuntes verificados");
  if (citekeys.length) ok(huerfPropias.length === 0, `recortes huérfanos de los apuntes verificados (sin usar en ningún apunte): ${huerfPropias.join(", ") || "ninguno"}`);
  out.push("\nGlobal");
  ok(huerf.length === 0, `imágenes huérfanas de otros apuntes en Adjuntos/Tablas y Figuras de artículos (${imgs.length} archivos): ${huerf.join(", ") || "ninguna"}`);
  if (ajenas.length) out.push(`  · huérfanas de otras corridas de prueba (no cuentan como falla): ${ajenas.length}, p. ej. ${ajenas[0]}`);
  // Global: transcripciones de clase que ningún apunte enlaza
  const trAll = app.vault.getMarkdownFiles().filter(x => x.path.startsWith("Adjuntos/Transcripciones de clases/"));
  const trUsadas = new Set(app.vault.getMarkdownFiles().map(g => { const t = mc.getFileCache(g)?.frontmatter?.transcripcion; const n = typeof t === "string" ? t.match(/^\[\[([^\]|#]+)/)?.[1] : null; return n ? mc.getFirstLinkpathDest(n, g.path)?.path : null; }).filter(Boolean));
  const trHuerf = trAll.filter(x => !trUsadas.has(x.path)).map(x => x.name);
  out.push(`  · transcripciones en Adjuntos/Transcripciones de clases (${trAll.length}) que ningún apunte enlaza: ${trHuerf.join(", ") || "ninguna"}`);
  // Global: notas de flashcards (IDs, fuentes que llevan a encabezados existentes, apunte, formato; Procedimiento flashcards, punto 8)
  ok(FC.errores.length === 0, `notas de flashcards en Adjuntos/Flashcards (${FC.notas}): ${FC.errores.length ? FC.errores.length + " error(es)" : "sin errores"}`);
  for (const x of FC.errores) out.push(`      ✗ ${x}`);
  for (const x of FC.avisos) out.push(`      · ${x}`);
  out.push(`\n${fallas ? "✗ " + fallas + " comprobación(es) fallaron" : "✓ Todo correcto"}`);
  return out.join("\n");
})()
