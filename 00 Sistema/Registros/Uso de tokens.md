# Uso de tokens

Una fila por sesión de Claude (Claudian o terminal), escrita por el hook `Stop`/`SessionEnd` de `.claude/settings.json` con [[00 Sistema/Scripts/Scripts|uso_tokens.py]]. Los datos están en `uso_tokens.csv`, en esta carpeta, que no se versiona.

- **Costo:** equivalente en precios de la API (USD). Con suscripción no se cobra, pero mide cuánto del límite de uso se gasta.
- **Llamadas:** cada respuesta del modelo, incluidas las que hace entre herramientas. En cada una se vuelve a leer todo el contexto, y por eso las sesiones largas encarecen cada turno.
- **Caché leída:** el contexto releído en cada llamada. Suele ser casi todo el volumen; cuesta 0.20 USD/MTok tanto en Opus 5.5 como en Sonnet 5.5.
- **Caché escrita:** lo nuevo de cada llamada (resultados de herramientas, imágenes, respuestas) se escribe en la caché. Es poco volumen pero cuesta más que la entrada: con vigencia de 1 hora, el doble; con 5 minutos, 1.25 veces. `.claude/settings.json` fija la vigencia en 5 minutos (`FORCE_PROMPT_CACHING_5M`): si pasan más de 5 minutos entre dos mensajes, el contexto se vuelve a escribir. El desglose por tipo de token y por etapa se obtiene con `desglose_tokens.py`.
- **Etiqueta:** solo en ejecuciones de la terminal con `USO_ETIQUETA` (por ejemplo, las pruebas de modelos).

```dataviewjs
const filas = await dv.io.csv("00 Sistema/Registros/uso_tokens.csv");
if (!filas || filas.length === 0) { dv.paragraph("Todavía no hay sesiones registradas."); }
else {
  const n = x => Number(x) || 0;
  const miles = x => n(x).toLocaleString("es-CL");
  const ord = filas.sort(r => r.fin, "desc");
  const meses = {};
  for (const r of ord) { const m = String(r.fin).slice(0, 7); meses[m] = meses[m] || {s: 0, usd: 0}; meses[m].s++; meses[m].usd += n(r.usd_equiv); }
  dv.header(3, "Por mes");
  dv.table(["Mes", "Sesiones", "USD equiv."], Object.entries(meses).map(([m, v]) => [m, v.s, v.usd.toFixed(2)]));
  dv.header(3, "Por sesión");
  dv.table(["Fin", "Origen", "Etiqueta", "Modelos (llamadas)", "Esfuerzo", "Salida", "Caché leída", "USD equiv.", "Notas editadas"],
    ord.map(r => [String(r.fin), r.origen, r.etiqueta || "", r.modelos, r.esfuerzo, miles(r.salida), miles(r.cache_leida), n(r.usd_equiv).toFixed(2), r.notas || ""]));
}
```
