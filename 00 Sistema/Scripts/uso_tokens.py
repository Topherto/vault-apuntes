"""Registra el consumo de tokens de cada sesión de Claude (Claudian o terminal).

Lee la transcripción de la sesión (~/.claude/projects/<vault>/<sesión>.jsonl y sus
subagentes), suma los tokens por llamada a la API y escribe o actualiza una fila por
sesión en 00 Sistema/Registros/uso_tokens.csv (no versionado). La nota
"00 Sistema/Registros/Uso de tokens.md" muestra ese CSV con Dataview.

Usos:
  python3 -I uso_tokens.py --hook              # desde el hook Stop/SessionEnd (JSON por stdin)
  python3 -I uso_tokens.py TRANSCRIPCIÓN.jsonl  # registrar una o más transcripciones a mano
  python3 -I uso_tokens.py --ver TRANSCRIPCIÓN.jsonl  # solo mostrar, sin escribir el CSV
  python3 -I uso_tokens.py --commit            # líneas finales del commit para la sesión en curso
  opciones: --etiqueta TEXTO (p. ej. "prueba sonnet-high"), --csv RUTA

El costo es el equivalente en precios de la API (USD); con suscripción no se cobra,
pero mide cuánto del límite de uso se gasta. Precios en PRECIOS (revisar si cambian).
Nunca falla de forma visible en modo --hook: cualquier error termina con código 0.

--commit: busca la transcripción de la sesión en curso (variable CLAUDE_CODE_SESSION_ID) e imprime las
línea final del mensaje de commit (solo Co-Authored-By; ya no se registran modelo, esfuerzo ni chat).
El estado del sistema lo fija el commit padre. Ver «Git» en CLAUDE.md.
"""
import csv, fcntl, glob, json, os, re, sys, collections
from datetime import datetime

# USD por millón de tokens: entrada, salida, lectura de caché.
# Escritura de caché: 1.25x la entrada (5 min) o 2x (1 h).
PRECIOS = {
    "claude-fable-5-1": (10, 50, 1.00),
    "claude-opus-5-5": (4, 20, 0.20),
    "claude-sonnet-5-5": (2, 10, 0.20),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}
ORIGEN = {"sdk-ts": "Claudian", "cli": "terminal", "sdk-cli": "terminal (-p)"}
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CSV_DEF = os.path.join(RAIZ, "00 Sistema", "Registros", "uso_tokens.csv")
COLUMNAS = ["sesion", "inicio", "fin", "origen", "etiqueta", "modelos", "esfuerzo",
            "llamadas", "entrada", "salida", "cache_leida", "cache_escrita",
            "usd_equiv", "notas"]


def leer(ruta, acum):
    """Suma una transcripción en acum (dict). Deduplica mensajes por id."""
    for linea in open(ruta, encoding="utf-8", errors="replace"):
        try:
            o = json.loads(linea)
        except ValueError:
            continue
        ts = o.get("timestamp")
        if ts:
            acum["inicio"] = min(acum.get("inicio") or ts, ts)
            acum["fin"] = max(acum.get("fin") or ts, ts)
        if o.get("entrypoint"):
            acum["origen"].add(ORIGEN.get(o["entrypoint"], o["entrypoint"]))
        m = o.get("message") or {}
        if o.get("type") == "api-request-blob":
            ef = (m.get("output_config") or {}).get("effort")
            if ef:
                acum["esfuerzo"][ef] += 1
            continue
        if m.get("role") == "user":
            c = m.get("content")
            txt = c if isinstance(c, str) else " ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else ""
            for s in re.findall(r"<command-name>/?([\w:.-]+)</command-name>", txt):
                acum["skills"][s] += 1
        if m.get("role") != "assistant":
            continue
        for b in m.get("content") or []:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Skill":
                s = (b.get("input") or {}).get("skill")
                if s:
                    acum["skills"][s] += 1
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in ("Write", "Edit"):
                p = (b.get("input") or {}).get("file_path", "")
                if p.endswith(".md") and "/00 Sistema/Registros/" not in p:
                    acum["notas"].add(os.path.basename(p)[:-3])
        if "usage" in m and m.get("model") and not m["model"].startswith("<"):
            acum["mensajes"][m.get("id") or f"{ruta}:{len(acum['mensajes'])}"] = (m["model"], m["usage"])


def resumir(transcripcion):
    acum = {"origen": set(), "esfuerzo": collections.Counter(), "notas": set(), "mensajes": {}, "skills": collections.Counter()}
    leer(transcripcion, acum)
    sub = os.path.join(transcripcion[:-6], "subagents")
    if os.path.isdir(sub):
        for f in sorted(os.listdir(sub)):
            if f.endswith(".jsonl"):
                leer(os.path.join(sub, f), acum)
    t = collections.Counter(entrada=0, salida=0, cache_leida=0, cache_escrita=0); por_modelo = collections.Counter(); usd = 0.0
    for modelo, u in acum["mensajes"].values():
        cc = u.get("cache_creation") or {}
        w1h = cc.get("ephemeral_1h_input_tokens", 0) or 0
        w5m = cc.get("ephemeral_5m_input_tokens", 0) or 0
        if not cc:
            w1h = u.get("cache_creation_input_tokens", 0) or 0
        ent, sal, lei = (u.get(k, 0) or 0 for k in ("input_tokens", "output_tokens", "cache_read_input_tokens"))
        pi, po, pr = PRECIOS.get(modelo, (0, 0, 0))
        usd += (ent * pi + sal * po + lei * pr + w1h * 2 * pi + w5m * 1.25 * pi) / 1e6
        t["entrada"] += ent; t["salida"] += sal; t["cache_leida"] += lei; t["cache_escrita"] += w1h + w5m
        por_modelo[modelo.replace("claude-", "")] += 1
    loc = lambda ts: datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M") if ts else ""
    return {
        "sesion": os.path.basename(transcripcion)[:-6],
        "inicio": loc(acum.get("inicio")), "fin": loc(acum.get("fin")),
        "origen": ", ".join(sorted(acum["origen"])),
        "modelos": ", ".join(f"{k} ({v})" for k, v in por_modelo.most_common()),
        "esfuerzo": ", ".join(f"{k} ({v})" for k, v in acum["esfuerzo"].most_common()),
        "llamadas": sum(por_modelo.values()), **t, "usd_equiv": f"{usd:.2f}",
        "notas": "; ".join(sorted(acum["notas"])),
        "skills": ", ".join(s for s, _ in acum["skills"].most_common()),  # no va al CSV (extrasaction="ignore")
    }


def nombre_modelo(m):
    """opus-5-5 -> Claude Opus 5.5"""
    partes = m.replace("claude-", "").split("-")
    palabras = [p.capitalize() for p in partes if not p.isdigit()]
    numeros = [p for p in partes if p.isdigit() and len(p) < 8]
    return " ".join(["Claude"] + palabras + ([".".join(numeros)] if numeros else []))


def lineas_commit(fila):
    modelos = re.findall(r"([\w.-]+) \((\d+)\)", fila["modelos"])
    principal = nombre_modelo(modelos[0][0]) if modelos else "no consta"
    return f"Co-Authored-By: {principal} <noreply@anthropic.com>"


def registrar(fila, ruta_csv):
    os.makedirs(os.path.dirname(ruta_csv), exist_ok=True)
    with open(ruta_csv + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        filas = []
        if os.path.exists(ruta_csv):
            with open(ruta_csv, encoding="utf-8", newline="") as f:
                filas = list(csv.DictReader(f))
        previa = next((r for r in filas if r["sesion"] == fila["sesion"]), None)
        if previa and not fila.get("etiqueta"):
            fila["etiqueta"] = previa.get("etiqueta", "")
        filas = [r for r in filas if r["sesion"] != fila["sesion"]] + [fila]
        tmp = ruta_csv + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNAS, extrasaction="ignore")
            w.writeheader(); w.writerows(filas)
        os.replace(tmp, ruta_csv)


def main(args):
    ruta_csv, etiqueta, ver = CSV_DEF, os.environ.get("USO_ETIQUETA", ""), False
    if "--csv" in args:
        i = args.index("--csv"); ruta_csv = args[i + 1]; del args[i:i + 2]
    if "--etiqueta" in args:
        i = args.index("--etiqueta"); etiqueta = args[i + 1]; del args[i:i + 2]
    if "--ver" in args:
        args.remove("--ver"); ver = True
    if "--commit" in args:
        sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
        rutas = glob.glob(os.path.expanduser(f"~/.claude/projects/*/{sid}.jsonl")) if sid else []
        if not rutas:
            sys.exit("No encuentro la transcripción de esta sesión (CLAUDE_CODE_SESSION_ID): escribir las líneas a mano.")
        print(lineas_commit(resumir(rutas[0])))
        return
    if "--hook" in args:
        datos = json.load(sys.stdin)
        args = [datos["transcript_path"]]
    for t in args:
        fila = resumir(t); fila["etiqueta"] = etiqueta
        if ver:
            print(json.dumps(fila, ensure_ascii=False, indent=1))
        else:
            registrar(fila, ruta_csv)


if __name__ == "__main__":
    if "--hook" in sys.argv:
        try:
            main(sys.argv[1:])
        except Exception:
            pass
        sys.exit(0)
    main(sys.argv[1:])
