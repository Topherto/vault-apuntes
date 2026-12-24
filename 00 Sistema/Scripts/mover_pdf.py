#!/usr/bin/env python3
"""
mover_pdf.py - Ejecutor centralizado y estandarizado de renombre y movimiento de PDF en el vault.

Uso:
    python3 -I "00 Sistema/Scripts/mover_pdf.py" <lote.json> [--ejecutar] [--fichas] [--vault "<nombre>"]

    --vault: por omisión, el nombre que da `obsidian vaults` (en NFD); uno dado en NFC se traduce a ese. Si el CLI
    responde «Vault not found», no se mueve nada ni se crean fichas (2026-12-15), y las fichas se generan solo de los
    ítems cuyo movimiento no falló.

    --estados LISTO[,REVISAR…] (2026-11-05, Procedimiento normalizar PDF): mueve solo los ítems con esos estados de
    nombre_pdf.py y deja los demás para el usuario. El JSON del lote se reescribe completo; las fichas se generan solo
    para los ítems aplicados, desde <lote>.aplicados.json.

    --registro "00 Sistema/Registros/Renombre de PDF/<fecha> <lote>.md" (2026-11-05): escribe la nota del lote ANTES de
    renombrar (tabla de renombres propuestos y lista de los que quedan sin renombrar). Con --ejecutar completa después
    «Resultado» y «Verificación» con lo comprobado (rutas nuevas en disco, enlaces sin resolver antes y después) y agrega
    la línea del lote al índice «Renombre de PDF.md». Sin --ejecutar solo escribe la propuesta.

Funcionamiento:
    1. Lee el archivo JSON con los items a mover (formato estándar de nombre_pdf / fichas_pdf).
    2. Valida la existencia física de los archivos de origen en disco con normalización NFC.
    3. Si se pasa --ejecutar:
       - Ejecuta `obsidian vault="<vault>" move path="<src>" to="<dst>"` para cada archivo donde cambie el nombre o ruta.
       - Aplica protecciones contra cuelgues (stdin=DEVNULL, timeout=12s).
       - Verifica que el archivo de destino exista físicamente tras el movimiento.
    4. Si se pasa --fichas:
       - Ejecuta `fichas_pdf.py` para generar o actualizar las fichas correspondientes en Adjuntos/Fichas de PDF/.
    5. Comprueba la salud del vault ejecutando `obsidian vault="<vault>" unresolved`.
    6. Muestra un resumen estructurado del lote ejecutado.
"""

import sys
import os
import json
import re
import subprocess
import unicodedata
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # config_vault.py (con -I no está en sys.path)
import config_vault as cv  # noqa: E402

# Importar validador de guías clínicas para control de calidad estricto
try:
    from validar_guias import validar_nombre_guia
except ImportError:
    # Si se invoca desde otra ruta, cargar relativo al script
    sys.path.insert(0, os.path.dirname(__file__))
    from validar_guias import validar_nombre_guia

def nfc(s):
    return unicodedata.normalize("NFC", s) if s else ""

FICHAS = "Adjuntos/Fichas de PDF"


def indice_fichas():
    """{ruta del PDF (NFC): nombre de su ficha}, según `carpeta` y `archivo` de cada ficha de PDF."""
    res = {}
    for n in os.listdir(FICHAS):
        if not n.endswith(".md"):
            continue
        with open(os.path.join(FICHAS, n), encoding="utf-8", errors="replace") as fp:
            cab = fp.read(3000).split("\n---", 1)[0]
        g = lambda k: (re.search(rf'^{k}:\s*"?([^"\n]*)"?\s*$', cab, re.M) or [None, ""])[1].strip()
        if g("archivo"):
            res.setdefault(nfc(os.path.join(g("carpeta"), g("archivo"))), n)
    return res


def mover_ficha(vault, ficha, dst):
    """Lleva la ficha del nombre anterior al nombre nuevo (`<nombre del PDF> Ficha.md`) con `obsidian move`, que actualiza
    los enlaces que apuntan a ella (p. ej. en las secciones «## Referencias» de otras fichas), y deja en su cabecera la
    ruta y el nombre nuevos del PDF, para que fichas_pdf.py la reconozca como suya y la regenere en su lugar conservando
    abstract, referencias, propiedades de OpenAlex, reportes y seguimiento. Hasta el 2026-11-13 la ficha nueva salía
    vacía y la anterior quedaba huérfana."""
    if not ficha:
        return ""
    nueva = os.path.splitext(os.path.basename(dst))[0] + " Ficha.md"
    if nueva == ficha:
        return ""
    if os.path.exists(os.path.join(FICHAS, nueva)):
        return f"ficha: ya existe {nueva}; la anterior ({ficha}) queda como está"
    ok, out, err = ejecutar_comando_obsidian(vault, "move", f"path={FICHAS}/{ficha}", f"to={FICHAS}/{nueva}")
    ruta = os.path.join(FICHAS, nueva)
    if not (ok and os.path.exists(ruta)):
        return f"ficha: no se pudo mover {ficha} ({(err or out or '').strip()[:120]})"
    with open(ruta, encoding="utf-8") as fp:
        t = fp.read()
    t = re.sub(r'^pdf:.*$', lambda m: f'pdf: "[[{nfc(dst)}]]"', t, count=1, flags=re.M)
    t = re.sub(r'^archivo:.*$', lambda m: f'archivo: "{os.path.basename(nfc(dst))}"', t, count=1, flags=re.M)
    with open(ruta, "w", encoding="utf-8") as fp:
        fp.write(t)
    return f"ficha: {ficha} → {nueva}"


def ejecutar_comando_obsidian(vault, subcmd, *args, timeout=15):
    cmd = ["obsidian", f"vault={vault}", subcmd] + list(args)
    try:
        res = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        out, err = res.stdout.strip(), res.stderr.strip()
        if (out + err).startswith("Vault not found"):   # el CLI responde así con código 0
            return False, "", f"Vault not found: «{vault}» (el nombre debe ser el que da `obsidian vaults`)"
        return res.returncode == 0, out, err
    except subprocess.TimeoutExpired:
        return False, "", "Timeout al comunicar con Obsidian CLI"
    except Exception as e:
        return False, "", str(e)

def nombre_vault(pedido=""):
    """El nombre del vault tal como lo da `obsidian vaults` (en NFD; escrito en NFC, el CLI no lo encuentra): el que
    coincide con `pedido` en NFC o, sin pedido, el de config_vault.py (config.json o la carpeta). Vacío si el CLI no responde."""
    try:
        r = subprocess.run(["obsidian", "vaults"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ""
    nombres = [l.strip() for l in r.stdout.splitlines() if l.strip()]
    if pedido:
        return next((n for n in nombres if nfc(n) == nfc(pedido)), "")
    return cv.nombre_vault()


INDICE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Registros", "Renombre de PDF.md")
PENDIENTE = "*(Pendiente: lo completa `mover_pdf.py --ejecutar --registro`.)*"


def _texto(s):
    s = "; ".join(s) if isinstance(s, list) else str(s or "")
    return s.replace("\n", " ")


def _celda(s):
    return _texto(s).replace("|", "\\|")   # solo dentro de una tabla


def escribir_registro(nota, todos, movimientos):
    """Nota del lote, escrita antes de renombrar (Procedimiento normalizar PDF, punto 3)."""
    titulo = os.path.splitext(os.path.basename(nota))[0]
    aplicados = {id(it) for _, _, it in movimientos}
    resto = [it for it in todos if id(it) not in aplicados]
    carpetas = sorted({os.path.dirname(nfc(it.get("ruta_actual", ""))) for it in todos if it.get("ruta_actual")})
    L = ["---", "tipo: sistema", "estado: vigente", "---", f"# Renombre de PDF · {titulo}", "",
         "> [!note] Qué es",
         "> Registro de un lote de renombres de PDF, escrito **antes** de renombrar. Los PDF no están en git: esta tabla es el "
         "único registro de los nombres anteriores. Rutas en texto plano (no enlaces). Índice y modo de revertir: "
         "[[00 Sistema/Registros/Renombre de PDF|Renombre de PDF]].", "",
         f"- **Lote:** {len(todos)} PDF de " + ", ".join(f"`{c}`" for c in carpetas[:5]) + (f" y {len(carpetas) - 5} carpetas más" if len(carpetas) > 5 else "")
         + f"; se renombran {len(movimientos)} y quedan {len(resto)} sin renombrar.",
         f"- **Propuesta:** `nombre_pdf.py` (PubMed y Crossref) y `mover_pdf.py`, {date.today().isoformat()}.", "",
         f"## Renombres propuestos ({len(movimientos)})", "",
         "| N.º | Ruta anterior | Ruta nueva | DOI / PMID | Sigla | Estado | Fuente | Avisos |", "|---|---|---|---|---|---|---|---|"]
    for i, (src, dst, it) in enumerate(movimientos, 1):
        ident = " · ".join(x for x in [f"DOI {it['doi']}" if it.get("doi") else "", f"PMID {it['pmid']}" if it.get("pmid") else ""] if x)
        sigla = f"`{_celda(it.get('sigla'))}`" if it.get("sigla") else ""
        L.append(f"| {i} | `{_celda(src)}` | `{_celda(dst)}` | {_celda(ident)} | {sigla} | {_celda(it.get('estado'))} | {_celda(it.get('fuentes'))} | {_celda(it.get('avisos'))} |")
    L += ["", f"## Sin renombrar ({len(resto)})", ""]
    for it in resto:
        nombre = it.get("nombre", "")
        L.append(f"- `{_texto(nfc(it.get('ruta_actual', '')))}`: {_texto(it.get('estado')) or '(sin estado)'}"
                 + (f", nombre propuesto `{_texto(nombre)}`" if nombre and nombre != os.path.basename(it.get("ruta_actual", "")) else "")
                 + (f". {_texto(it.get('avisos'))}" if it.get("avisos") else ""))
    L += ["", "## Resultado", "", PENDIENTE, "", "## Cómo revertir una fila", "",
          '`obsidian vault="<vault>" move path="<ruta nueva>" to="<ruta anterior>"` (rutas en NFC, con la extensión).', ""]
    os.makedirs(os.path.dirname(os.path.abspath(nota)), exist_ok=True)
    with open(nota, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    print(f"Registro del lote escrito (antes de renombrar): {nota}")


def completar_registro(nota, movimientos, exitosos, errores, unres_antes, unres_despues, fichas):
    """Resultado y verificación del lote, con lo comprobado en disco y en Obsidian."""
    titulo = os.path.splitext(os.path.basename(nota))[0]
    nuevas = sum(os.path.exists(dst) for _, dst, _ in movimientos)
    quedan = [src for src, dst, _ in movimientos if src != dst and os.path.exists(src)]
    R = [f"Renombrados el {date.today().isoformat()} con `obsidian move` (rutas en NFC): **{exitosos} de {len(movimientos)}**"
         + (f"; {len(errores)} fallidos:" if errores else ", sin fallos.")]
    R += [f"- `{_texto(src)}` → `{_texto(os.path.basename(dst))}`: {_texto(motivo)}" for src, dst, motivo in errores]
    R += ["", "## Verificación", "", "Comprobado por `mover_pdf.py` al terminar:", "",
          f"- **Existencia:** {nuevas} de {len(movimientos)} rutas nuevas existen en disco; "
          + (f"{len(quedan)} rutas anteriores siguen existiendo." if quedan else "ninguna ruta anterior permanece."),
          f"- **Enlaces sin resolver** (`obsidian unresolved`): {unres_antes} antes y {unres_despues} después"
          + ("." if unres_antes == unres_despues else " (revisar la diferencia)."),
          "- **Fichas:** " + ("generadas con `fichas_pdf.py` para los ítems aplicados." if fichas else "no se pidieron (`--fichas`).")]
    t = open(nota, encoding="utf-8").read()
    if PENDIENTE in t:
        t = t.replace(PENDIENTE, "\n".join(R))
    else:
        t = t.rstrip("\n") + "\n\n## Resultado (" + date.today().isoformat() + ")\n\n" + "\n".join(R) + "\n"
    with open(nota, "w", encoding="utf-8") as fh:
        fh.write(t)
    linea = (f"- [[00 Sistema/Registros/Renombre de PDF/{titulo}|{titulo}]]: {exitosos} PDF renombrados"
             + (f" ({len(errores)} fallidos)" if errores else "") + ".")
    if os.path.exists(INDICE):
        ind = open(INDICE, encoding="utf-8").read()
        if f"Renombre de PDF/{titulo}|" not in ind:
            m = re.search(r"^## Lotes\n(.*?)(?=^## |\Z)", ind, re.M | re.S)
            if m:
                fin = m.start(1) + len(m.group(1).rstrip("\n"))
                ind = ind[:fin] + "\n" + linea + ind[fin:]
                with open(INDICE, "w", encoding="utf-8") as fh:
                    fh.write(ind)
                print(f"Índice actualizado: {linea}")
            else:
                print(f"AVISO: no se encontró «## Lotes» en el índice; agregar a mano: {linea}")
    print(f"Registro del lote completado: {nota}")


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        sys.exit(0)

    json_path = sys.argv[1]
    ejecutar = "--ejecutar" in sys.argv
    generar_fichas = "--fichas" in sys.argv
    vault_name = None

    estados = None
    if "--estados" in sys.argv:
        idx = sys.argv.index("--estados")
        if idx + 1 >= len(sys.argv) or sys.argv[idx + 1].startswith("--"):
            print("Error: --estados necesita una lista, por ejemplo --estados LISTO", file=sys.stderr)
            sys.exit(1)
        estados = {e.strip() for e in sys.argv[idx + 1].split(",") if e.strip()}

    registro = None
    if "--registro" in sys.argv:
        idx = sys.argv.index("--registro")
        if idx + 1 >= len(sys.argv) or sys.argv[idx + 1].startswith("--"):
            print("Error: --registro necesita la ruta de la nota del lote", file=sys.stderr)
            sys.exit(1)
        registro = sys.argv[idx + 1]

    if "--vault" in sys.argv:
        idx = sys.argv.index("--vault")
        if idx + 1 < len(sys.argv):
            vault_name = sys.argv[idx + 1]
    vault_name = nombre_vault(vault_name or "") or vault_name or os.path.basename(cv.RAIZ_VAULT)

    if not os.path.exists(json_path):
        print(f"Error: no existe el archivo JSON en '{json_path}'", file=sys.stderr)
        sys.exit(1)

    with open(json_path, "r", encoding="utf-8") as fp:
        items = json.load(fp)
    todos = items
    if estados:
        fuera = {}
        for it in items:
            e = it.get("estado", "") or "(sin estado)"
            if e not in estados:
                fuera[e] = fuera.get(e, 0) + 1
        items = [it for it in items if it.get("estado", "") in estados]
        print(f"--estados {','.join(sorted(estados))}: se procesan {len(items)} de {len(todos)}; quedan para el usuario: "
              + (", ".join(f"{k} {v}" for k, v in sorted(fuera.items(), key=lambda x: -x[1])) or "ninguno"))

    print(f"=== mover_pdf.py: Procesando lote de {len(items)} documentos ===")
    print(f"Modo: {'EJECUCIÓN REAL (--ejecutar)' if ejecutar else 'SIMULACIÓN (dry-run)'}")
    print(f"Vault Obsidian: '{vault_name}'\n")

    movimientos = []
    conservados = []
    duplicados = []
    errores = []

    for it in items:
        src = nfc(it.get("ruta_actual", ""))
        if not src:
            continue

        estado = it.get("estado", "")
        nuevo_nombre = it.get("nombre", "")
        ruta_nueva = it.get("ruta_nueva", "")

        folder = os.path.dirname(src)
        if nuevo_nombre:
            dst = nfc(os.path.join(folder, nuevo_nombre))
        elif ruta_nueva:
            dst = nfc(ruta_nueva)
        else:
            dst = src

        if estado in ("duplicado-sin-renombrar", "duplicado"):
            duplicados.append((src, dst, it))
        elif src == dst or not nuevo_nombre:
            conservados.append((src, it))
        else:
            # Control de calidad estricto para guías clínicas
            if it.get("categoria") == "guia" and nuevo_nombre:
                valido, soc, motivo = validar_nombre_guia(nuevo_nombre)
                if not valido:
                    print(f"AVISO DE CALIDAD (Guía clínica): '{nuevo_nombre}' no cumple formato Año_Sociedad_Título ({motivo}).", file=sys.stderr)
            movimientos.append((src, dst, it))

    print(f"Plan de operaciones:")
    print(f"  - Movimientos / renombres a ejecutar: {len(movimientos)}")
    print(f"  - Duplicados conservados con nombre original: {len(duplicados)}")
    print(f"  - Documentos sin cambio de nombre: {len(conservados)}\n")

    exitosos = 0
    fallidos = 0

    if registro and (not ejecutar or not os.path.exists(registro)):
        escribir_registro(registro, todos, movimientos)

    def contar_unresolved():
        ok_u, out_u, err_u = ejecutar_comando_obsidian(vault_name, "unresolved")
        return len([l for l in out_u.split("\n") if l.strip()]) if ok_u else None

    if ejecutar:
        ok_v, _, err_v = ejecutar_comando_obsidian(vault_name, "unresolved")
        if not ok_v and err_v.startswith("Vault not found"):
            print(f"Error: {err_v}. No se movió nada ni se crearon fichas.", file=sys.stderr)
            sys.exit(1)
        fichas_de = indice_fichas() if generar_fichas else {}
        unres_antes = contar_unresolved()
        print("Ejecutando movimientos vía Obsidian CLI:")
        for i, (src, dst, it) in enumerate(movimientos, 1):
            src_fn = os.path.basename(src)
            dst_fn = os.path.basename(dst)

            if not os.path.exists(src):
                print(f"  [{i}/{len(movimientos)}] ERROR: No existe archivo origen '{src}'", file=sys.stderr)
                fallidos += 1
                errores.append((src, dst, "Archivo origen no existe en disco"))
                continue

            if os.path.exists(dst) and src != dst:
                print(f"  [{i}/{len(movimientos)}] AVISO: El destino ya existe en disco '{dst}', omitiendo movimiento.", file=sys.stderr)
                fallidos += 1
                errores.append((src, dst, "Destino ya existe en disco"))
                continue

            ok, out, err = ejecutar_comando_obsidian(vault_name, "move", f"path={src}", f"to={dst}")
            if ok and os.path.exists(dst):
                print(f"  [{i:2d}/{len(movimientos)}] OK: {src_fn} -> {dst_fn}")
                exitosos += 1
                it["ruta_anterior"] = src   # fichas_pdf.py busca aquí la ficha del nombre anterior
                it["ruta_actual"] = dst
                it["nombre"] = dst_fn
                if generar_fichas:
                    aviso = mover_ficha(vault_name, fichas_de.get(nfc(src)), dst)
                    if aviso:
                        print(f"        {aviso}")
            else:
                msg = err or out or "Fallo en obsidian move"
                print(f"  [{i:2d}/{len(movimientos)}] FALLÓ: {src_fn} -> {msg}", file=sys.stderr)
                fallidos += 1
                errores.append((src, dst, msg))

        print(f"\nResultado de movimientos: {exitosos} exitosos, {fallidos} fallidos.")

        # Guardar estado actualizado en el JSON (completo, también con los ítems que --estados dejó fuera)
        with open(json_path, "w", encoding="utf-8") as fp:
            json.dump(todos, fp, indent=2, ensure_ascii=False)
        json_fichas = json_path
        fallidos_ids = {id(it) for src, dst, it in movimientos if it.get("ruta_actual") != dst}
        if estados or fallidos_ids:   # sin fichas de los movimientos fallidos (tendrían el nombre anterior)
            json_fichas = (json_path[:-5] if json_path.endswith(".json") else json_path) + ".aplicados.json"
            with open(json_fichas, "w", encoding="utf-8") as fp:
                json.dump([it for it in items if id(it) not in fallidos_ids], fp, indent=2, ensure_ascii=False)

        if generar_fichas:
            print("\nGenerando fichas Markdown centralizadas con fichas_pdf.py...")
            script_fichas = os.path.join(os.path.dirname(__file__), "fichas_pdf.py")
            res_fc = subprocess.run(
                ["python3", "-I", script_fichas, json_fichas],
                capture_output=True,
                text=True
            )
            print(res_fc.stdout.strip())
            if res_fc.stderr:
                print(res_fc.stderr.strip(), file=sys.stderr)

        print("\nVerificando salud del vault (obsidian unresolved)...")
        unres_despues = contar_unresolved()
        if unres_antes is None or unres_despues is None:
            print("AVISO: no se pudo consultar `obsidian unresolved` (¿Obsidian cerrado?): revisar los enlaces a mano.")
        elif unres_despues == unres_antes:
            print(f"Enlaces sin resolver: {unres_antes} antes y {unres_despues} después (sin cambios).")
        else:
            print(f"AVISO: enlaces sin resolver {unres_antes} antes y {unres_despues} después: revisar con `obsidian unresolved`.")
        if registro:
            completar_registro(registro, movimientos, exitosos, errores, unres_antes, unres_despues, generar_fichas)

    else:
        print("Simulación de movimientos (ejecutar con --ejecutar para aplicar):")
        for i, (src, dst, it) in enumerate(movimientos, 1):
            print(f"  {i:2d}. {os.path.basename(src)} \n      ==> {os.path.basename(dst)}")

if __name__ == "__main__":
    main()
