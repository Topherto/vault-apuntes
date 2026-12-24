"""Comprobaciones de un apunte de clase que referencias.py --cifras no cubre (Procedimiento apunte de clase, fase de
verificación). No usa la red. Cada hallazgo se revisa a mano: la herramienta señala, no corrige.

Uso: python3 -I "00 Sistema/Scripts/revisar_clase.py" marcas NOTA.md TRANSCRIPCION(.md|.txt)
       Compara cada [mm:ss] de la nota con lo que dice el audio en ese minuto. Señala la marca si el texto que la
       precede se parece bastante más a otro momento del audio que a lo dicho en ±25 s (marca corrida), o si no se
       parece a nada (afirmación que el docente no hizo). Probado con la clase 3: en el apunte de Gemini señaló 33 de
       202 marcas (la revisión a mano encontró 34); en el corregido, 1 falso positivo de 12.
     uv run -q --with pymupdf python -I "00 Sistema/Scripts/revisar_clase.py" recomendaciones NOTA.md GUIA.pdf
       Para cada línea de la nota con una clase de recomendación (COR/LOE), muestra la recomendación de la guía más
       parecida (leída de sus tablas «COR | LOE | Recommendations» por posición de las palabras). Marca ✓ si coincide,
       ✗ si la más parecida es clara y no coincide, y ? si no hay una clara. Compara por cifras y raíces de palabras
       (guía en inglés, nota en español): la recomendación propuesta se lee y se decide a mano. Probado con la guía
       AHA/ASA 2026 (202 recomendaciones) y la clase 3: en el apunte de Gemini señaló sus 5 COR/LOE equivocados
       (2 ✗ y 3 ?) más 1 ✗ y 3 ? por revisar; en el corregido, 0 ✗ y 4 ? (consenso SNACC y frases sobre la lámina).
     python3 -I "00 Sistema/Scripts/revisar_clase.py" lenguaje NOTA.md
       Lista frases con palabras que exageran («demostró», «drásticamente», «duplica», «la totalidad», «futilidad»…)
       y frases que llaman significativo o superior un resultado con p ≥ 0,05 o con un intervalo que cruza 1. Señala,
       no juzga: «se detuvo por futilidad» es correcto si la fuente lo dice (SHINE). Clase 3: 26 frases en el apunte
       de Gemini y 7 en el corregido (las 7 con respaldo en su fuente).
"""
import os, re, subprocess, sys, unicodedata

# ---------------------------------------------------------------- utilidades


def leer(ruta):
    if ruta.lower().endswith(".pdf"):
        return subprocess.run(["pdftotext", "-enc", "UTF-8", ruta, "-"], capture_output=True, text=True).stdout
    return open(ruta, encoding="utf-8", errors="ignore").read()


def cuerpo_nota(texto):
    """Texto de la nota sin propiedades ni bloques de código (Mermaid)."""
    # se reemplazan por líneas vacías para conservar los números de línea
    vacio = lambda m: "\n" * m.group().count("\n")
    texto = re.sub(r"\A---\n.*?\n---\n", vacio, texto, flags=re.S)
    return re.sub(r"```.*?```", vacio, texto, flags=re.S)


def plano(s):
    s = re.sub(r"\[\^\d+\]|\(https?://[^)]*\)|!?\[\[[^\]]*\]\]|[*_`>#|]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def sin_tildes(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


VACIAS = set("""para como pero porque cuando donde desde hasta entre sobre tambien puede pueden estos estas este esta
esto todo todos toda todas otro otra otros otras mismo misma cada solo sola menos mayor menor durante luego antes despues
siempre nunca segun tiene tienen hacer hace sido estan entonces bueno ahora aqui alla mucho mucha muchos muchas poco
which their there these those with from that this have been were would should could about after before other into than
then them they what when where while also more most such only patients patient""".split())


def raiz(w):
    """Raíz de 6 letras con transliteración simple inglés↔español (hypoglycemia ≈ hipoglicemia)."""
    w = sin_tildes(w)
    for a, b in (("ph", "f"), ("th", "t"), ("y", "i"), ("k", "c"), ("qu", "c"), ("z", "s"), ("ll", "l"), ("mm", "m"),
                 ("nn", "n"), ("ss", "s"), ("tt", "t"), ("ff", "f")):
        w = w.replace(a, b)
    return w[:6]


def raices(s):
    return {raiz(w) for w in re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñü]{5,}", s) if sin_tildes(w) not in VACIAS}


# ---------------------------------------------------------------- marcas [mm:ss]

_MARCA = re.compile(r"\[(\d{1,3}):(\d\d)(?:\s*[–-]\s*(\d{1,3}):(\d\d))?\]")


def segmentos_transcripcion(ruta):
    seg = []
    for m in re.finditer(r"\[(\d{1,3}):(\d\d)\]\s*([^\[]*)", leer(ruta)):
        seg.append((int(m.group(1)) * 60 + int(m.group(2)), re.sub(r"\s+", " ", m.group(3)).strip()))
    return seg


def ventana(seg, t, antes, despues):
    return " ".join(x for s, x in seg if t - antes <= s <= t + despues)


def puntaje(r_nota, texto):
    if not r_nota:
        return 0.0
    return len(r_nota & raices(texto)) / len(r_nota)


VENT = 25   # segundos alrededor de la marca que se consideran «ese momento»


def marcas(ruta_nota, ruta_trans):
    seg = segmentos_transcripcion(ruta_trans)
    if not seg:
        sys.exit(f"No hay segmentos [mm:ss] en {ruta_trans}")
    fin = seg[-1][0]
    total, malas, n = 0, [], 0
    for i, linea in enumerate(cuerpo_nota(open(ruta_nota, encoding="utf-8").read()).splitlines(), 1):
        previo = 0
        for m in _MARCA.finditer(linea):
            t = int(m.group(1)) * 60 + int(m.group(2))
            t2 = int(m.group(3)) * 60 + int(m.group(4)) if m.group(3) else t
            # texto que respalda la marca: desde la marca anterior (o el inicio de la oración) hasta esta
            trozo = linea[previo:m.start()]
            previo = m.end()
            trozo = re.split(r"(?<=[.;:])\s+(?=[A-ZÁÉÍÓÚ¿«*])", plano(trozo))[-1] if trozo.strip() else ""
            r = raices(trozo)
            total += 1
            if len(r) < 3:
                continue          # muy poco texto para juzgar
            n += 1
            aqui = puntaje(r, ventana(seg, t, VENT, VENT + (t2 - t)))
            mejor, t_mejor = aqui, t
            for s, _ in seg:
                p = puntaje(r, ventana(seg, s, 0, 40))
                if p > mejor + 0.001:
                    mejor, t_mejor = p, s
            if t > fin + 30:
                malas.append((i, m.group(), "después del final del audio", trozo, None))
            elif mejor >= aqui + 0.15 and abs(t_mejor - t) > VENT + 20:
                malas.append((i, m.group(), f"en ±{VENT} s coincide {aqui:.0%}; en [{t_mejor // 60:02d}:{t_mejor % 60:02d}] {mejor:.0%}", trozo, t_mejor))
            elif mejor < 0.2:
                malas.append((i, m.group(), f"no se parece a ningún momento del audio (máx. {mejor:.0%})", trozo, None))
    for i, mk, motivo, trozo, tm in malas:
        print(f"L{i} {mk} {motivo}\n     nota: {trozo[:150]}")
        if tm is not None:
            print(f"     audio [{tm // 60:02d}:{tm % 60:02d}]: {ventana(seg, tm, 0, 25)[:150]}")
    print(f"\nResultado marcas: {total} marcas, {n} con texto suficiente para juzgar; {len(malas)} a revisar.")
    print("Cada una se revisa leyendo la transcripción en ese minuto: corregir la marca (copiarla de la línea de la\n"
          "transcripción) o, si el docente no lo dijo, quitar la atribución.")


# ---------------------------------------------------------------- recomendaciones (COR/LOE)

_COR = r"(?:1|2a|2b|3:\s*No\s*Benefit|3:\s*Harm)"
_LOE = r"(?:A|B-R|B-NR|C-LD|C-EO)"


def norm_cor(c):
    c = re.sub(r"\s+", " ", c).strip()
    c = {"I": "1", "IIA": "2a", "IIB": "2b", "2A": "2a", "2B": "2b", "III": "3"}.get(c.upper(), c)
    c = re.sub(r"(?i)^(3|III)\s*:?\s*\(?(no benefit|sin beneficio|no beneficio)", "3: No Benefit", c)
    c = re.sub(r"(?i)^(3|III)\s*:?\s*\(?(harm|da[ñn]o)", "3: Harm", c)
    return c


def recomendaciones_guia(ruta_guia):
    """Recomendaciones de las tablas «COR | LOE | Recommendations» de una guía AHA/ASA, leídas por posición de las
    palabras (el texto plano pierde la alineación de las columnas). Devuelve (COR, LOE, texto, página)."""
    import pymupdf as fitz
    recs = []
    for pg in fitz.open(ruta_guia):
        ws = pg.get_text("words")
        mitad = pg.rect.width / 2
        heads = [w for w in ws if w[4] == "COR"]
        for h in heads:
            misma = [w for w in ws if abs(w[1] - h[1]) < 3 and w[0] > h[0]]
            loe = next((w for w in misma if w[4] == "LOE"), None)
            rec = next((w for w in misma if w[4].startswith("Recommendation")), None)
            if not loe or not rec:
                continue
            der = mitad + 5 if h[0] < mitad else pg.rect.width
            fin = min([w[1] for w in ws if w[4] in ("Synopsis", "Recommendation-Specific") and w[1] > h[3]
                       and h[0] - 10 <= w[0] <= der] + [pg.rect.height - 40])
            filas = sorted([w for w in ws if re.fullmatch(r"\d+\.", w[4]) and abs(w[0] - rec[0]) < 5 and h[3] < w[1] < fin],
                           key=lambda w: w[1])
            for k, f in enumerate(filas):
                y0, y1 = f[1] - 2, (filas[k + 1][1] - 2 if k + 1 < len(filas) else fin)
                banda = sorted([w for w in ws if y0 <= w[1] < y1 and h[0] - 10 <= w[0] < der], key=lambda w: (round(w[1]), w[0]))
                # solo las fichas de COR y LOE: los subtítulos de la tabla («Before reperfusion treatment») cruzan las columnas
                cor = " ".join(w[4] for w in banda if w[0] < loe[0] - 3 and re.fullmatch(r"(?i)1|2a|2b|3:|no|benefit|harm", w[4]))
                lo = " ".join(w[4] for w in banda if loe[0] - 3 <= w[0] < rec[0] - 3 and re.fullmatch(_LOE, w[4]))
                txt = " ".join(w[4] for w in banda if w[0] >= rec[0] - 3)
                txt = re.sub(r"^\d+\.\s*", "", txt.replace("\u00ad ", "").replace("\u00ad", ""))
                if re.fullmatch(_COR, cor, re.I) and re.fullmatch(_LOE, lo):
                    recs.append((norm_cor(cor), lo, txt, pg.number + 1))
    return recs


# términos de la nota (español) → términos de la guía (inglés) que no comparten raíz
TERMINOS = [(r"\bACI\b", "ICA"), (r"\bACM\b", "MCA"), (r"\bTM\b|trombectom\w*", "EVT thrombectomy"),
            (r"tromb[oó]lisis|\bTIV\b", "IVT thrombolysis"), (r"ni[ñn]os?|pedi[aá]tric\w*|lactantes?", "pediatric"),
            (r"glicemia|glucosa", "glucose"), (r"\bPA\b|presi[oó]n arterial|\bPAS\b|\bPAD\b", "BP"),
            (r"v[ií]a a[eé]rea", "airway"), (r"fiebre", "fever"), (r"temperatura", "hyperthermia fever"),
            (r"conciencia", "consciousness"), (r"oxígeno|oxigen\w*|SatO", "oxygen SpO2"), (r"hiperoxia", "hyperoxia NBO"),
            (r"anestesia general|\bAG\b", "general anesthesia"), (r"sedaci[oó]n", "sedation"), (r"basilar", "basilar"),
            (r"posterior", "posterior"), (r"n[uú]cleo grande|infarto extenso", "large core"), (r"\bMeVO\b|distal", "distal medium"),
            (r"codominante|no dominante", "nondominant codominant"), (r"recanaliz\w*", "recanalized"), (r"edad|años", "age years"),
            (r"insulina", "insulin"), (r"hipotermia", "hypothermia"), (r"infecci[oó]n", "infection")]


def a_ingles(s):
    extra = [en for es, en in TERMINOS if re.search(es, s, re.I)]
    return s + " " + " ".join(extra)


def _cifras(s):
    s = re.sub(r"\[\^\d+\]|\[\d+:\d\d\]|L[aá]mina \d+|COR [\w:]+|LOE [\w-]+|\bM[12]\b|mTICI 2b", " ", s)
    return {x.replace(",", ".") for x in re.findall(r"\d+(?:[.,]\d+)?", s)} - {"1", "2", "3"}


def recomendaciones(ruta_nota, ruta_guia):
    recs = recomendaciones_guia(ruta_guia)
    if not recs:
        sys.exit("No se encontraron tablas de recomendaciones (COR LOE Recommendations) en la guía.")
    print(f"{len(recs)} recomendaciones leídas de {os.path.basename(ruta_guia)}\n")
    raices_g = [raices(rec[2]) for rec in recs]
    cifras_g = [{x for x in re.findall(r"\d+(?:\.\d+)?", rec[2])} for rec in recs]
    pat_cor = re.compile(r"(?i)\b(?:COR\s*:?\s*(?:3|III)\b(?!\s*:)|(?:COR|clase|recomendaci[oó]n)\s*:?\s*((?:III|3)\s*:?\s*\(?(?:No Benefit|Harm|Sin beneficio|No beneficio|Da[ñn]o)"
                         r"|III\b(?!\s*:\s*[A-Z][a-z]+\s)|IIa\b|IIb\b|I\b|1\b|2a\b|2b\b))")
    pat_loe = re.compile(rf"(?i:\b(?:LOE|nivel(?: de evidencia)?))\s*:?\s*\**\s*({_LOE})\b|\b({_LOE})\b(?=[)\]*,;. ]|$)")
    n, malas, dudas = 0, 0, 0
    for i, linea in enumerate(cuerpo_nota(open(ruta_nota, encoding="utf-8").read()).splitlines(), 1):
        for m in pat_cor.finditer(linea):
            if not m.group(1):
                continue
            cor = norm_cor(m.group(1))
            # el LOE va en el mismo paréntesis o a continuación, antes de cerrar la cita de la clase
            tramo = re.split(r"[)\];]|\.\s", linea[m.end():m.end() + 40])[0]
            ml = pat_loe.search(tramo)
            loe = (ml.group(1) or ml.group(2)).upper() if ml else ""
            # la afirmación: la oración que contiene la clase, más lo que sigue si la clase va al inicio («Criterios (COR 1): …»)
            ini = max(linea.rfind(". ", 0, m.start()), linea.rfind("; ", 0, m.start()), 0)
            salto = 0 if len(plano(linea[ini:m.start()]).split()) >= 5 else 25
            fin_o = re.search(r"[.;](\s|$)", linea[m.end() + salto:])
            fin = m.end() + salto + fin_o.start() if fin_o else len(linea)
            frase = plano(linea[ini:fin])
            r, cf = raices(a_ingles(frase)), _cifras(frase)
            pts = sorted(((len(r & raices_g[k]) + 3 * len(cf & cifras_g[k]), k) for k in range(len(recs))), reverse=True)
            n += 1
            igual = lambda rec: (rec[0] == cor or (cor == "3" and rec[0].startswith("3"))) and (not loe or rec[1] == loe)
            top = pts[0][0]
            cerca = [recs[k] for p_, k in pts[:3] if p_ >= top]
            if any(igual(rec) for rec in cerca):
                marca = "✓"
            elif top >= 6 and (len(pts) < 2 or top - pts[1][0] >= 2 or not any(igual(recs[k]) for _, k in pts[:6])):
                marca, malas = "✗", malas + 1
            else:
                marca, dudas = "?", dudas + 1
            print(f"{marca} L{i} nota: COR {cor}" + (f", LOE {loe}" if loe else "") + f" — {frase[:130]}")
            mostrar = [next(rec for rec in cerca if igual(rec))] if marca == "✓" else [recs[k] for _, k in pts[:2]]
            for rec in mostrar:
                print(f"     guía p{rec[3]}: COR {rec[0]}, LOE {rec[1]} — {rec[2][:170]}")
    print(f"\nResultado recomendaciones: {n} clases de recomendación en la nota; ✗ {malas} no coinciden con una\n"
          f"recomendación de la guía claramente identificada; ? {dudas} sin una recomendación clara (revisar a mano).\n"
          "Leer la recomendación propuesta: si es la que la nota resume, corregir la clase; si no lo es, buscarla en la guía.")


# ---------------------------------------------------------------- lenguaje

_FUERTES = re.compile(r"(?i)\b(demostr\w*|comprob\w*|prob[oó]|concluyente\w*|definitiv\w*|dr[aá]stic\w*|radical\w*|"
                      r"duplic\w*|triplic\w*|cuadruplic\w*|totalidad|todos los pacientes|sin excepci[oó]n|"
                      r"futilidad|siempre|nunca|sin duda|indiscutibl\w*|claramente)\b")
_SIGNIF = re.compile(r"(?i)\b(significativ\w*|superior\w*|inferior\w*|ventaja\w*|mejor[oó]|redujo|reduce|aument[oó]|benefici\w*)\b")


def _p_no_signif(frase):
    for m in re.finditer(r"(?i)\bp\s*([=>≥]|&gt;)\s*(0?[.,]\d+)", frase):
        if m.group(1) != "=" or float(m.group(2).replace(",", ".")) >= 0.05:
            return True
    return False


def _ic_cruza_1(frase):
    for m in re.finditer(r"(\d+[.,]\d+)\s*(?:[–-]|a)\s*(\d+[.,]\d+)", frase):
        a, b = (float(x.replace(",", ".")) for x in m.groups())
        if a < 1 < b and b < 20:
            pre = frase[max(0, m.start() - 60):m.start()]
            if re.search(r"(?i)\b(a?OR|RR|HR|IC|ICr|CI|CrI|raz[oó]n|odds|riesgo relativo)\b", pre):
                return True
    return False


def lenguaje(ruta_nota):
    n = 0
    for i, linea in enumerate(cuerpo_nota(open(ruta_nota, encoding="utf-8").read()).splitlines(), 1):
        if not linea.strip() or linea.startswith(("[^", "#")):
            continue
        for frase in re.split(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚ¿«*])", linea):
            f = plano(frase)
            motivos = []
            fuertes = sorted({m.group(1).lower() for m in _FUERTES.finditer(f)})
            if fuertes:
                motivos.append("palabra fuerte: " + ", ".join(fuertes))
            if _SIGNIF.search(f) and (_p_no_signif(f) or _ic_cruza_1(f)):
                motivos.append("«" + _SIGNIF.search(f).group(1) + "» con p ≥ 0,05 o intervalo que cruza 1")
            if motivos:
                n += 1
                print(f"L{i} {'; '.join(motivos)}\n     {f[:170]}")
    print(f"\nResultado lenguaje: {n} frases a revisar. Comprobar que la fuente diga lo mismo con esa fuerza\n"
          "(«demostró», «duplica», «futilidad», «la totalidad»); si no, usar las palabras de la fuente.")


def main():
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == "marcas":
        marcas(a[1], a[2])
    elif len(a) >= 3 and a[0] == "recomendaciones":
        recomendaciones(a[1], a[2])
    elif len(a) >= 2 and a[0] == "lenguaje":
        lenguaje(a[1])
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
