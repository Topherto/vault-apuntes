// navegador_pdf.js — parte de ego-browser de agregar_articulo.py --navegador (API de la guía oficial, `ego-browser skill`).
// No se ejecuta solo: agregar_articulo.py antepone `const ENTRADA = {...};` y lo pasa por stdin a `ego-browser nodejs`.
//   ENTRADA.url      página del artículo (PMC si hay PMCID; si no, doi.org)
//   ENTRADA.archivo  ruta absoluta donde guardar el PDF
//   ENTRADA.espacio  nombre del espacio de trabajo
//   ENTRADA.plazo    milisegundos de esta ronda
//   ENTRADA.reanudar id del espacio si el usuario acaba de devolver el control (ronda 2): sigue en su pestaña activa
//                    (lo retoma según su ownership, como la guía: taskSpace, takeOverTaskSpace o claimTaskSpace)
// Hace lo que haría una persona: cierra el aviso de cookies, pulsa el enlace o botón «PDF», sigue el visor o la descarga
// y guarda el archivo. Una verificación anti-robot (CAPTCHA, «no soy un robot») NO se resuelve: se espera unos segundos
// por si el navegador la pasa sola; si sigue, se cede el control (handOff) y la ronda termina con estado «verificacion».
// Si el usuario toma el control en la ventana, ego-browser detiene los comandos: estado «usuario». En ambos casos
// agregar_articulo.py avisa y, cuando el usuario devuelve el control, corre otra ronda con `reanudar`. La salida de
// `ego-browser nodejs` llega entera al terminar: por eso las rondas, y no una espera dentro del script.
// Salidas: «PASO …» y una línea final «RESULTADO {json}». Sin capturas: todo se lee del DOM.
const inicio = Date.now()
const quedan = () => ENTRADA.plazo - (Date.now() - inicio)
const log = (s) => console.log(s)
const resultado = (o) => log('RESULTADO ' + JSON.stringify(o))

// Estado de la página: PDF a la vista, verificación, aviso de cookies y enlaces al PDF visibles.
const MIRAR = () => {
  const txt = document.body ? document.body.innerText : ''
  const visible = (e) => !!(e.offsetParent || e.getClientRects().length) && getComputedStyle(e).visibility !== 'hidden'
  const reto = !!document.querySelector('iframe[src*="challenges.cloudflare.com"], iframe[src*="hcaptcha.com"], ' +
      'iframe[src*="recaptcha"], iframe[title*="challenge" i], .cf-turnstile, #challenge-form, #challenge-running, ' +
      '#cf-challenge-running, .g-recaptcha, .h-captcha') ||
    /^(just a moment|un momento|attention required|one more step|verifying|checking your browser)/i.test(document.title) ||
    /complete the (following )?captcha|verify (that )?you are (a )?human|i'?m not a robot|no soy un robot|press (and|&) hold/i.test(txt.slice(0, 3000))
  const espera = /preparing to download|preparando la descarga|please wait|checking your browser/i.test(txt.slice(0, 1500))
  const meta = (document.querySelector('meta[name="citation_pdf_url"]') || {}).content || null
  const nombre = (e) => ((e.innerText || '') + ' ' + (e.getAttribute('aria-label') || '') + ' ' + (e.getAttribute('title') || '')).replace(/\s+/g, ' ').trim()
  // material suplementario: por su texto («additional data file» en PMC) o por su archivo (PMC /bin/, -s001.pdf, mmc1.pdf, /doi/suppl/)
  const esSuplemento = (n, href) => /supplement|suplement|suppl\b|appendix|additional (data )?files?|supporting information|\bprotocol\b|disclosure|data sharing/i.test(n) ||
    /supplement|suplement|appendix|\/suppl(_file)?\/|\/bin\/|[-_.]s\d{3}\.pdf|[-_\/]mmc\d+\.pdf/i.test(href)
  const clics = []
  for (const e of document.querySelectorAll('a[href], button, [role="button"]')) {
    if (!visible(e)) continue
    const n = nombre(e), href = e.href || ''
    const esPdf = /^(download|descargar|view|ver|get|full[- ]?text)?\s*(article\s+)?pdf\b|\bpdf\s*\(|\b(view|download|descargar|get)\s+(the\s+)?(article\s+|full\s+)?pdf\b/i.test(n) ||
      (meta && href === meta) || /\/(pdf|epdf|pdfdirect|pdfft)(\/|\?|$)|\.pdf(\?|$)/i.test(href)
    if (!esPdf || esSuplemento(n, href) || /figure|citation|ris\b/i.test(n + ' ' + href)) continue
    clics.push({ n: n.slice(0, 60), href: href.slice(0, 300), puntaje: (meta && href === meta ? 3 : 0) + (/pdf/i.test(n) ? 2 : 0) + (/download|descargar/i.test(n) ? 1 : 0) })
  }
  clics.sort((a, b) => b.puntaje - a.puntaje)
  const cookies = [...document.querySelectorAll('button, a[role="button"], #onetrust-reject-all-handler, #onetrust-accept-btn-handler')]
    .filter(visible).map(nombre)
    .filter(n => /^(reject( all)?( cookies)?|decline( all)?|only (necessary|essential)|necessary cookies only|rechazar( todas?)?|accept( all)?( cookies)?|i accept|allow all|aceptar( todas?)?)$/i.test(n))
  return { url: location.href, titulo: document.title, tipo: document.contentType, reto, espera, meta, clics: clics.slice(0, 5), cookies }
}

const guardarDesde = async (pagina) => {   // la pestaña muestra el PDF: pedirlo con la misma sesión dentro de la página
  const d = await pagina.evaluate(async () => {   // (como institucional.js; el visor es del mismo origen que el PDF)
    const c = new AbortController(); setTimeout(() => c.abort(), 90000)
    try {
      const r = await fetch(location.href, { credentials: 'include', signal: c.signal })
      const buf = new Uint8Array(await r.arrayBuffer())
      let bin = ''; for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000))
      return { st: r.status, n: buf.length, b64: btoa(bin) }
    } catch (e) { return { st: 0, n: 0, b64: '', err: String(e).slice(0, 120) } }
  })
  const datos = Buffer.from(d.b64, 'base64')
  if (datos.subarray(0, 5).toString() !== '%PDF-') return { ok: false, st: d.st + (d.err ? ' ' + d.err : '') }
  const fs = await import('node:fs/promises')
  await fs.writeFile(ENTRADA.archivo, datos)
  return { ok: true, st: d.st }
}

let task = null
try {
  let page
  if (ENTRADA.reanudar) {                                   // el usuario devolvió el control: seguir donde quedó
    // como en la guía oficial: agent → taskSpace; agentDelegatedToUser → takeOverTaskSpace; user → claimTaskSpace
    const e = (await listTaskSpaces()).find((s) => s.id === ENTRADA.reanudar)
    if (!e) throw new Error('el espacio ' + ENTRADA.reanudar + ' ya no existe')
    task = e.ownership === 'agentDelegatedToUser' ? await takeOverTaskSpace(e.id)
      : e.ownership === 'user' ? await claimTaskSpace(e.id) : await taskSpace(e.id)
    log('PASO espacio ' + e.id + ' (' + e.ownership + ')')
    const activa = (await task.tabs()).find((t) => t.active) || (await task.tabs())[0]
    page = activa.label ? task.page(activa.label) : await task.adopt(activa.page)
    log('PASO retoma en ' + (await page.url()).slice(0, 100))
  } else {
    task = await taskSpace(ENTRADA.espacio)
    page = task.page('p1')
    try { await page.goto(ENTRADA.url, { timeout: 60000 }) } catch (e) { log('PASO goto: ' + e.message.slice(0, 120)) }
  }
  const usados = new Set()
  let bajada = null   // una sola espera de descarga a la vez: ego-browser rechaza abrir otra en la misma página
  let cookiesHecho = false, retoDesde = 0, metaUsada = false, final = null, vacias = 0
  while (!final && quedan() > 0) {
    await page.waitForTimeout(2000)
    let m
    try { m = await page.evaluate(MIRAR) } catch (e) {
      if (/with the user|paused/i.test(e.message)) { final = { estado: 'usuario' }; break }   // tomó el control en la ventana
      log('PASO leer: ' + e.message.slice(0, 120)); continue
    }
    if (m.tipo === 'application/pdf') {
      const g = await guardarDesde(page)
      final = g.ok ? { estado: 'ok', via: 'visor', url: m.url.slice(0, 160) } : { estado: 'error', motivo: 'el visor no entregó el PDF (HTTP ' + g.st + ')' }
      break
    }
    if (m.reto) {
      retoDesde = retoDesde || Date.now()
      if (Date.now() - retoDesde < 12000) continue        // algunas se resuelven solas en el navegador: esperar
      await task.handOff()                                  // la marca el usuario; esta ronda termina aquí
      final = { estado: 'verificacion', url: m.url.slice(0, 160) }
      break
    }
    retoDesde = 0
    if (m.espera) continue                                  // p. ej. «Preparing to download» de PMC
    if (!cookiesHecho && m.cookies.length) {
      const prefer = m.cookies.find(n => /reject|decline|necessary|essential|rechazar/i.test(n)) || m.cookies[0]
      try { await page.click(`text="${prefer}"`, { label: 'Cerrar aviso de cookies' }); log('PASO cookies: ' + prefer) } catch (e) { log('PASO cookies sin clic: ' + e.message.slice(0, 80)) }
      cookiesHecho = true
      continue
    }
    const destino = m.clics.find(c => !usados.has(c.href || c.n))
    if (destino) {
      usados.add(destino.href || destino.n)
      if (!bajada) {
        const p = page.waitForEvent('download', { timeout: 20000 }).catch(() => null)
        bajada = p; p.then((d) => { if (!d && bajada === p) bajada = null })
      }
      const enCurso = bajada.then((d) => d || new Promise(() => {}))   // si vence sin descarga, manda el plazo de abajo
      const sel = destino.href ? `loc=href:${destino.href}` : `text="${destino.n}"`
      let recibo = {}
      try { recibo = await page.click(sel, { label: 'Abrir el PDF del artículo' }) || {} }
      catch (e) {
        try { recibo = await page.click(`text="${destino.n}"`, { label: 'Abrir el PDF del artículo' }) || {} } catch (e2) { log('PASO clic fallido: ' + e2.message.slice(0, 120)); continue }
      }
      log('PASO clic: ' + destino.n)
      if (recibo.popups && recibo.popups.length) { page = task.page(recibo.popups[0].label); bajada = null; log('PASO pestaña nueva ' + page.label) }
      const d = await Promise.race([enCurso, page.waitForTimeout(6000).then(() => null)])
      if (d) { await d.saveAs(ENTRADA.archivo); final = { estado: 'ok', via: 'descarga', archivo: d.suggestedFilename() }; break }
      continue
    }
    if (m.meta && !metaUsada) {                             // sin botón visible: abrir la dirección del PDF que declara la página
      metaUsada = true
      try { await page.goto(m.meta, { timeout: 60000 }); log('PASO abre citation_pdf_url') } catch (e) { log('PASO goto pdf: ' + e.message.slice(0, 120)) }
      continue
    }
    if (++vacias < 8) continue                              // la página se arma de a poco (~16 s)
    final = { estado: 'sin_enlace', motivo: 'no hay enlace al PDF en ' + m.url.slice(0, 120) }
  }
  resultado(final || { estado: 'plazo', motivo: 'se acabó el tiempo de espera' })
} catch (e) {
  const msg = String((e && e.message) || e)
  resultado(/with the user|paused/i.test(msg) ? { estado: 'usuario' } : { estado: 'error', motivo: msg.slice(0, 300) })
}
