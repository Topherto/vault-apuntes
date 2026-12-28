// ingreso.js — parte de ego-browser de institucional.py: inicia la sesión institucional con la clave que el usuario ya guardó
// en el gestor de contraseñas de ego lite. Solo corre con `ingreso_automatico: true` en config.json (apagado por defecto).
// No se ejecuta solo: institucional.py antepone `const ENTRADA = {...};` y lo pasa por stdin a `ego-browser nodejs`.
//   ENTRADA.espacio    nombre del espacio de trabajo
//   ENTRADA.url        dirección que lleva al inicio de sesión (redirector de OpenAthens)
//   ENTRADA.hostOpcion sitio donde se elige el tipo de cuenta (vacío si no hay que elegir) · ENTRADA.opcion    regex del texto de esa opción
//   ENTRADA.hostClave  único sitio donde se puede pulsar el botón de ingreso · ENTRADA.destino regex de sitio+ruta de llegada
//   ENTRADA.usuario    selector del campo de usuario · ENTRADA.boton regex del botón de ingreso (opcionales, si el formulario trae más)
//   ENTRADA.ceder      true: si no puede entrar, deja la ventana al usuario; false: la cierra
// Hace dos clics: la opción de cuenta y el botón del formulario. NUNCA lee ni escribe el usuario o la contraseña: solo pregunta
// si el navegador los rellenó (`:autofill`). Pulsa el botón UNA vez: si la clave no se acepta, no insiste (la cuenta se podría
// bloquear). Una verificación anti-robot o un segundo factor son del usuario.
const inicio = Date.now()
const resultado = (o) => console.log('RESULTADO ' + JSON.stringify(o))

const MIRAR = (e) => {
  const visible = (x) => !!x.getClientRects().length && getComputedStyle(x).visibility !== 'hidden'
  const host = location.hostname, segura = location.protocol === 'https:'
  const o = { host, lugar: host + location.pathname, reto: false, opcion: false, clave: false, rellena: false }
  // solo una verificación a la vista (algunas páginas traen un reCAPTCHA oculto y lo muestran solo si lo necesitan); la resuelve el usuario
  o.reto = [...document.querySelectorAll('iframe[src*="challenges.cloudflare.com"], iframe[src*="hcaptcha.com"], iframe[src*="recaptcha"], .cf-turnstile, .g-recaptcha, .h-captcha')]
    .some((x) => { const r = x.getBoundingClientRect(); return visible(x) && r.width > 20 && r.height > 20 }) ||
    /^(just a moment|un momento|attention required)/i.test(document.title)
  document.querySelectorAll('[data-ingreso]').forEach((x) => x.removeAttribute('data-ingreso'))
  if (segura && (host === e.hostOpcion || host === e.hostClave)) {   // aviso de cookies que tapa la página: solo las necesarias
    const c = [...document.querySelectorAll('button')].filter((x) => visible(x) && /^((accept|allow|only|use|aceptar|solo|sólo) )?(only |solo |sólo )?(strictly )?(necessary|essential|las necesarias|necesarias)( cookies)?( only)?$|^(reject|decline|rechazar)( all| todas?| todo)?( cookies)?$/i.test(x.innerText.trim()))
    if (c.length) { c[0].setAttribute('data-ingreso', 'cookies'); o.cookies = true }
  }
  if (segura && host === e.hostOpcion) {
    const a = [...document.querySelectorAll('a, button, [role="link"], [role="button"]')].filter((x) => visible(x) && new RegExp(e.opcion, 'i').test(x.innerText))
    if (a.length === 1) { a[0].setAttribute('data-ingreso', 'opcion'); o.opcion = true }
  }
  const claves = [...document.querySelectorAll('input[type="password"]')].filter(visible)
  o.clave = claves.length > 0
  if (segura && host === e.hostClave && claves.length === 1 && claves[0].form) {
    const f = claves[0].form
    const usuario = [...f.querySelectorAll(e.usuario || 'input[type="text"], input[type="email"]')].filter(visible)
    const boton = [...f.querySelectorAll('button[type="submit"], button:not([type]), input[type="submit"]')].filter((x) => visible(x) && new RegExp(e.boton || '', 'i').test((x.innerText || x.value).trim()))
    const mismo = new URL(f.getAttribute('action') || location.href, location.href).hostname === host
    o.rellena = claves[0].matches(':autofill') && usuario.every((x) => x.matches(':autofill') || x.value.length > 0) && boton.length === 1 && mismo
    if (o.rellena) {
      boton[0].setAttribute('data-ingreso', 'boton')
      // formulario GET que envía la propia página con JavaScript: impide que el navegador lo envíe y deje la clave en la dirección
      if (f.method === 'get' && !f.dataset.ingresoGet) { f.dataset.ingresoGet = '1'; f.addEventListener('submit', (ev) => ev.preventDefault()) }
    }
  }
  return o
}

let task
const terminar = async (estado, motivo) => {
  if (estado === 'ok' || !ENTRADA.ceder) await task.finish({ keep: [] })
  else { await task.handOff(); if (estado !== 'rechazado') estado = 'usuario' }
  resultado({ estado, motivo })
}

try {
  task = await taskSpace(ENTRADA.espacio)
  const p = task.page('p1')
  await p.goto(ENTRADA.url)
  let elegida = 0, enviada = 0, sinRellenar = 0, reto = 0, cookies = 0, fallos = 0, fin = null
  while (!fin && Date.now() - inicio < 75000) {
    await p.waitForTimeout(1500)
    let v
    try { v = await p.evaluate(MIRAR, ENTRADA) } catch { continue }   // la página está cambiando
    if (new RegExp(ENTRADA.destino, 'i').test(v.lugar) && !v.clave) fin = ['ok', enviada ? 'sesión iniciada con la clave guardada' : elegida ? 'sesión iniciada (la institución aún recordaba tu ingreso)' : 'la sesión seguía abierta']
    else if (v.reto) { if (++reto > 6) fin = ['usuario', 'pide una verificación'] }
    else if (enviada) {
      if (v.clave && Date.now() - enviada > 9000) fin = ['rechazado', 'la página no aceptó la clave guardada']
      else if (Date.now() - enviada > 30000) fin = ['usuario', 'pide otro paso (¿segundo factor?)']
    }
    else if (v.cookies && cookies < 3) { cookies++; await p.click('[data-ingreso="cookies"]', { label: 'Rechazar cookies opcionales' }) }
    else if (v.rellena) { enviada = Date.now(); await p.click('[data-ingreso="boton"]', { label: 'Iniciar sesión' }).catch(() => {}) }   // la página cambia al pulsar: se mira en la próxima vuelta, sin repetir el clic
    else if (v.clave && v.host === ENTRADA.hostClave) { if (++sinRellenar > 5) fin = ['usuario', 'el navegador no rellenó la clave guardada'] }
    else if (!v.opcion && !elegida && Date.now() - inicio > 30000) break
    else if (v.opcion && !elegida) { elegida = Date.now(); await p.click('[data-ingreso="opcion"]', { label: 'Elegir cuenta institucional' }).catch(() => { if (++fallos < 3) elegida = 0 }) }
  }
  await terminar(...(fin || ['usuario', elegida ? 'el ingreso no avanzó' : 'no se encontró la opción de cuenta']))
} catch (e) {
  try { await task.finish({ keep: [] }) } catch { /* el usuario tiene el control */ }
  resultado({ estado: 'error', motivo: String((e && e.message) || e).slice(0, 300) })
}
