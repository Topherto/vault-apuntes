// institucional.js — parte de ego-browser de institucional.py (acceso institucional por OpenAthens; la institución se configura en config.json).
// No se ejecuta solo: institucional.py antepone `const ENTRADA = {...};` y lo pasa por stdin a `ego-browser nodejs`.
//   ENTRADA.modo        "descargar" | "comprobar" | "iniciar"
//   ENTRADA.espacio     nombre del espacio de trabajo de ego-browser
//   ENTRADA.candidatos  direcciones de la editorial a probar, en orden (modo descargar)
//   ENTRADA.archivo     ruta donde guardar el PDF (modo descargar)
//   ENTRADA.redirector  prefijo del redirector OpenAthens de la institución («…/redirector/<dominio>?url=»)
//   ENTRADA.reconoce    regex (texto) que la editorial muestra cuando reconoce a la institución
// Imprime una sola línea final «RESULTADO {json}»; lo demás es diagnóstico. No usa capturas de pantalla:
// todo se lee del DOM, para gastar pocos tokens.
const fs = await import('node:fs')
const REDIR = ENTRADA.redirector
const resultado = (o) => cliLog('RESULTADO ' + JSON.stringify(o))

// Clasifica la página actual: ¿pide sesión?, ¿404 del redirector?, ¿nos reconoce la institución?, ¿dónde está el PDF?
const CLASIFICAR = String.raw`(() => {
  const txt = document.body ? document.body.innerText : ''
  const links = [...document.querySelectorAll('a[href]')]
  const pii = (location.pathname.match(/\/pii\/([A-Za-z0-9]+)/) || [])[1]
  const meta = [...document.querySelectorAll('meta[name="citation_pdf_url"]')].map(x => x.content)[0] || null
  // NEJM: la página trae también el PDF del protocolo y del apéndice; vale solo /doi/pdf/<DOI de ESTE artículo>
  const nejm = /(^|\.)nejm\.org$/.test(location.hostname)
  const doiNejm = nejm ? (location.pathname.match(/\/doi\/(?:[a-z]+\/)?(10\.1056\/[^\/]+)$/i) || [])[1] : null
  let pdf = nejm ? null : meta
  if (doiNejm) {
    const a = links.find(a => a.hostname === location.hostname &&
      a.pathname.toLowerCase() === '/doi/pdf/' + doiNejm.toLowerCase())
    pdf = a ? a.href : null
  }
  if (!pdf && pii) {  // ScienceDirect: el enlace «View PDF» de ESTE artículo (la página trae los de otros)
    const a = links.find(a => a.href.includes('/pii/' + pii + '/pdf') && /pdf/i.test(a.innerText))
    pdf = a ? a.href : null
  }
  if (!pdf && !nejm) {   // genérico: un enlace cuyo texto o dirección diga PDF
    const a = links.find(a => /(^|\s)(view|download|full[- ]?text)?\s*pdf(\s|$)/i.test(a.innerText.trim()) && /pdf/i.test(a.href))
    pdf = a ? a.href : null
  }
  if (!pdf && /ovid\.com$/.test(location.hostname)) {   // Ovid (J Trauma, Neurosurgery…): /fulltext/ → /pdf/
    const m = location.pathname.match(/^(\/jnls\/[^/]+)\/fulltext\/(.+)$/)
    if (m) pdf = location.origin + m[1] + '/pdf/' + m[2]
  }
  return {
    url: location.href, titulo: document.title,
    sinSesion: /login\.openathens\.net|openathens\.net\/auth/i.test(location.href),
    redirector404: /OpenAthens:\s*404|page not found/i.test(document.title),
    compra: /Purchase PDF|Buy this article|Rent this article|Get access/i.test(txt),
    reconoce: new RegExp(${JSON.stringify(ENTRADA.reconoce || '(?!)')}, 'i').test(txt),
    pdf
  }
})()`

try {
  await useOrCreateTaskSpace(ENTRADA.espacio)

  if (ENTRADA.modo === 'iniciar') {
    await openOrReuseTab(REDIR + encodeURIComponent('https://www.sciencedirect.com'), { wait: true, timeout: 40 })
    const r = await handOffTaskSpace(ENTRADA.espacio)
    resultado({ estado: 'entregado', hecho: r.done })
  } else if (ENTRADA.modo === 'comprobar') {
    // la portada de ScienceDirect no nombra a la institución: se mira una página de artículo de acceso restringido
    await openOrReuseTab(REDIR + encodeURIComponent(ENTRADA.prueba), { wait: true, timeout: 40 })
    let c = null
    for (let i = 0; i < 6; i++) {
      await wait(1.5)
      c = await js(CLASIFICAR)
      if (c.reconoce) break
    }
    resultado({ estado: c.sinSesion ? 'sin_sesion' : (c.reconoce ? 'ok' : 'sin_acceso'), url: c.url.slice(0, 100) })
  } else {
    let ultimo = { estado: 'sin_acceso', motivo: 'ninguna dirección dio acceso' }
    for (const url of ENTRADA.candidatos) {
      await openOrReuseTab(REDIR + encodeURIComponent(url), { wait: true, timeout: 40 })
      let c = null
      for (let i = 0; i < 8; i++) {          // la página se arma de a poco: esperar el enlace al PDF
        await wait(1.5)
        c = await js(CLASIFICAR)
        if (c.redirector404 || c.pdf) break   // la redirección SAML pasa un instante por login.openathens.net: seguir esperando
      }
      if (c.sinSesion) { resultado({ estado: 'sin_sesion' }); ultimo = null; break }   // sigue en el inicio de sesión tras ~12 s
      if (c.redirector404) { ultimo = { estado: 'sin_acceso', motivo: 'el redirector no tiene este sitio: ' + url.slice(0, 60) }; continue }
      if (!c.pdf) {
        ultimo = { estado: 'sin_acceso', motivo: (c.compra && !c.reconoce ? 'la editorial no reconoce a la institución (pide compra)' : 'sin enlace al PDF') + ': ' + c.url.slice(0, 80) }
        continue
      }
      // 1) fetch dentro de la página (sirve cuando el PDF se entrega directo)
      const bajar = (expr) => `(async () => {
        const r = await fetch(${expr}, { credentials: 'include' })
        const buf = new Uint8Array(await r.arrayBuffer())
        let bin = ''; for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000))
        return { st: r.status, head: bin.slice(0, 5), n: buf.length, b64: btoa(bin) }
      })()`
      let d
      try { d = await js(bajar(JSON.stringify(c.pdf))) }
      catch (e) { d = { st: 0, head: '', n: 0, b64: '' } }   // p. ej. «Failed to fetch» (otro origen): pasar a navegar
      // 2) si devolvió una página (verificación anti-robot), navegar: el navegador la resuelve y termina en el PDF
      if (!d.head.startsWith('%PDF')) {
        await gotoUrl(c.pdf)
        let tipo = ''
        for (let i = 0; i < 20; i++) {
          await wait(1.5)
          const p = await pageInfo()
          if (p.dialog) break
          tipo = await js('document.contentType')
          if (tipo === 'application/pdf') break
        }
        if (tipo !== 'application/pdf') {
          ultimo = { estado: 'reto', motivo: 'la editorial no entregó el PDF (¿verificación anti-robot?): ' + (await pageInfo()).url.slice(0, 80) }
          continue
        }
        d = await js(bajar('location.href'))   // ya estamos en el PDF firmado: misma origen
      }
      if (d.head.startsWith('%PDF')) {
        fs.writeFileSync(ENTRADA.archivo, Buffer.from(d.b64, 'base64'))
        resultado({ estado: 'ok', archivo: ENTRADA.archivo, bytes: d.n, url: c.url.slice(0, 120) })
        ultimo = null
        break
      }
      ultimo = { estado: 'reto', motivo: 'respuesta que no es PDF (HTTP ' + d.st + ')' }
    }
    if (ultimo) resultado(ultimo)
  }
} catch (e) {
  resultado({ estado: 'error', motivo: String((e && e.message) || e).slice(0, 300) })
}
