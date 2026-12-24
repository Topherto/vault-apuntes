#!/usr/bin/env python3
"""Avisa de los archivos que OneDrive restauró en el vault después de retirarlos (2026-12-21).

OneDrive no siempre registra un borrado y después baja de la nube lo que ya se había retirado, con sus fechas
originales (episodios del 2026-12-06, 12-13 y 12-21). Este script lo detecta sin red y sin escribir nada:

1. Lo que está en la papelera de Obsidian (`.trash/<ruta>`) y otra vez en su lugar original (`<ruta>`).
2. Las notas y demás texto versionado que git retiró (borrado en un commit) y que vuelven a estar en disco sin versionar.
3. Las copias de conflicto de OneDrive («nombre-MacBook Air de usuario.md», «-DESKTOP-…», «workspace.json N.json»).

Uso: python3 -I "00 Sistema/Scripts/reaparecidos.py" [--todo]
Sale con 1 si encuentra algo. Por omisión lista hasta 30 por grupo; --todo, todos.
"""
import os
import re
import subprocess
import sys
import unicodedata

VAULT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OMITIR = {".trash", ".git", ".claude", ".obsidian", ".claudian", ".reference-map"}
CONFLICTO = re.compile(r"-(MacBook[^/]*|DESKTOP-[A-Z0-9]+)(-\d+)?(\.[^./]+)?$|^workspace(\.json)? \d+\.json$")


def nfc(s):
    return unicodedata.normalize("NFC", s)


def git(*args):
    r = subprocess.run(["git", "-C", VAULT, "-c", "core.quotepath=off", *args], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return [nfc(x) for x in r.stdout.splitlines() if x]


def en_papelera():
    """Rutas (relativas) que están en .trash/ y también en su lugar original."""
    raiz = os.path.join(VAULT, ".trash")
    hallados = []
    for d, carpetas, archivos in os.walk(raiz):
        for a in archivos:
            rel = nfc(os.path.relpath(os.path.join(d, a), raiz))
            if os.path.isfile(os.path.join(VAULT, rel)):
                hallados.append(rel)
    return sorted(hallados)


def retirados_por_git():
    """Archivos sin versionar que git había borrado en algún commit y no volvió a agregar."""
    borrados = set(git("log", "--diff-filter=D", "--name-only", "--format="))
    versionados = set(git("ls-files"))
    sueltos = git("ls-files", "--others", "--exclude-standard")
    return sorted(p for p in sueltos if p in borrados and p not in versionados)


def conflictos():
    hallados = []
    for d, carpetas, archivos in os.walk(VAULT):
        if d == VAULT:
            carpetas[:] = [c for c in carpetas if c not in OMITIR]
        for a in archivos:
            if CONFLICTO.search(nfc(a)):
                hallados.append(nfc(os.path.relpath(os.path.join(d, a), VAULT)))
    return sorted(hallados)


def main():
    todo = "--todo" in sys.argv[1:]
    grupos = [
        ("Están en .trash/ y otra vez en su lugar (los restauró OneDrive)", en_papelera()),
        ("Retirados por git y otra vez en disco, sin versionar", retirados_por_git()),
        ("Copias de conflicto de OneDrive", conflictos()),
    ]
    total = 0
    for titulo, lista in grupos:
        total += len(lista)
        print(f"{titulo}: {len(lista)}")
        for p in lista if todo else lista[:30]:
            print(f"  {p}")
        if not todo and len(lista) > 30:
            print(f"  … y {len(lista) - 30} más (--todo)")
    if total:
        print("\nNada se movió. Revisar cada uno: si es lo retirado, mandarlo a la papelera con Obsidian "
              "(carpeta_clase.py a_papelera o el CLI); si es una copia de conflicto, compararla con el original.")
    else:
        print("Sin archivos reaparecidos.")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
