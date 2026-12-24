"""Desglosa el costo de una o más sesiones de Claude por tipo de token y por etapa del apunte.

Uso: python3 -I "00 Sistema/Scripts/desglose_tokens.py" [--md] SESION [SESION …]
  SESION   id de sesión (o ruta a su .jsonl en ~/.claude/projects/<ruta del vault con «-»>/)
  --md     salida como tabla Markdown

Tipo de token: salida (incluye razonamiento), escritura de caché (1 h a 2x la entrada, 5 min a 1.25x),
lectura de caché y entrada. Etapa: cada llamada al modelo se asigna a la etapa de la herramienta que
pidió (reglas, PDF, imágenes, referencias, suplemento, escritura, verificación, otra): su salida y su
lectura de caché van a esa etapa; su escritura de caché, a la etapa de la llamada anterior, porque es
sobre todo el resultado de la herramienta que esa pidió. Precios: los de uso_tokens.py.
"""
import glob, json, os, re, sys, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uso_tokens import PRECIOS  # noqa: E402

ETAPAS = [  # (etapa, patrón sobre "herramienta: entrada"), en orden de prioridad
    ("reglas", r"00 Sistema/(Procedimientos|Plantillas|Vocabularios)|Scripts\.md|SKILL\.md|^Skill:"),
    ("referencias", r"PubMed|eutils|referencias\.py|pubmed|esummary|esearch"),
    ("suplemento", r"links\.lww|supl|web\.archive|wayback|Supplement"),
    ("imágenes", r"recortar\.py|cuadricula|\.png|\.webp|\.jpe?g|pdftoppm"),
    ("verificación", r"verificar\.sh|enlazar_conceptos|git status"),
    ("PDF", r"pdf_info|pdftotext|\.pdf|fitz|tool-results"),
    ("escritura", r"^(Write|Edit):"),
]


def transcripcion(s):
    if os.path.exists(s):
        return s
    vault = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    proy = os.path.expanduser("~/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", vault))
    return os.path.join(proy, s + ".jsonl")


def analizar(ruta):
    msgs, orden = {}, []
    for l in open(ruta, encoding="utf-8", errors="replace"):
        try:
            m = json.loads(l).get("message") or {}
        except ValueError:
            continue
        if m.get("role") != "assistant" or not m.get("id"):
            continue
        if m["id"] not in msgs:
            msgs[m["id"]] = {"modelo": m.get("model"), "u": {}, "h": []}
            orden.append(m["id"])
        if m.get("usage"):
            msgs[m["id"]]["u"] = m["usage"]
        for b in m.get("content") or []:
            if isinstance(b, dict) and b.get("type") == "tool_use":
                i = b.get("input") or {}
                msgs[m["id"]]["h"].append(f"{b['name']}: " + json.dumps(i, ensure_ascii=False)[:400])
    tipo = collections.Counter(); usd = collections.Counter(); etapa = collections.Counter(); n_etapa = collections.Counter()
    ttl = collections.Counter(); previa = None
    for k in orden:
        x = msgs[k]; u = x["u"]
        if not u:
            continue
        pi, po, pr = PRECIOS.get(x["modelo"], (0, 0, 0))
        cc = u.get("cache_creation") or {}
        w1 = cc.get("ephemeral_1h_input_tokens", 0)
        w5 = cc.get("ephemeral_5m_input_tokens", 0) if cc else u.get("cache_creation_input_tokens", 0)
        c = {"entrada": u.get("input_tokens", 0) * pi, "salida": u.get("output_tokens", 0) * po,
             "lectura caché": u.get("cache_read_input_tokens", 0) * pr, "escritura caché": w1 * 2 * pi + w5 * 1.25 * pi}
        for t, v in c.items():
            usd[t] += v / 1e6
        tipo["salida"] += u.get("output_tokens", 0); tipo["lectura caché"] += u.get("cache_read_input_tokens", 0)
        tipo["escritura caché"] += w1 + w5; ttl["1h"] += w1; ttl["5m"] += w5
        e = next((n for n, p in ETAPAS if any(re.search(p, h) for h in x["h"])), "otra" if x["h"] else "respuesta")
        # La escritura de caché de esta llamada es, sobre todo, el resultado de la herramienta anterior.
        etapa[previa or e] += c["escritura caché"] / 1e6
        etapa[e] += (c["salida"] + c["lectura caché"] + c["entrada"]) / 1e6; n_etapa[e] += 1
        previa = e
    return {"llamadas": sum(n_etapa.values()), "tokens": tipo, "usd": usd, "etapa": etapa, "n_etapa": n_etapa, "ttl": ttl}


def main():
    args = sys.argv[1:]
    md = "--md" in args
    args = [a for a in args if a != "--md"]
    if not args:
        print(__doc__); sys.exit(1)
    for s in args:
        r = analizar(transcripcion(s))
        tot = sum(r["usd"].values()) or 1
        ttl = "/".join(k for k, v in r["ttl"].items() if v) or "—"
        if md:
            print(f"| {os.path.basename(s)[:8]} | {r['llamadas']} | {tot:.2f} | "
                  + " | ".join(f"{r['usd'][t]:.2f}" for t in ("salida", "escritura caché", "lectura caché"))
                  + f" | {ttl} | " + " · ".join(f"{e} {v:.2f} ({r['n_etapa'][e]})" for e, v in r["etapa"].most_common()) + " |")
        else:
            print(f"Sesión {s}: {r['llamadas']} llamadas, {tot:.2f} USD, caché {ttl}")
            for t in ("salida", "escritura caché", "lectura caché", "entrada"):
                print(f"  {t:16} {r['tokens'][t]:>10,} tok  {r['usd'][t]:6.2f} USD ({r['usd'][t] / tot * 100:4.1f}%)")
            print("  Por etapa (USD, llamadas):")
            for e, v in r["etapa"].most_common():
                print(f"    {e:14} {v:6.2f} ({r['n_etapa'][e]})")


if __name__ == "__main__":
    main()
