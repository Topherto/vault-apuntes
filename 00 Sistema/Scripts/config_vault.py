"""Configuración del vault: lee «00 Sistema/config.json» y completa con valores por omisión.

Uso desde otro script (que ya agrega DIR_SCRIPTS a sys.path, o lo carga por ruta):
    import config_vault as cfg
    cfg.CFG["anki"]["mazo_raiz"], cfg.nombre_vault(), cfg.RESPALDOS
Por línea de comandos: python3 -I "00 Sistema/Scripts/config_vault.py"  (muestra la configuración efectiva)
"""
import copy, json, os, subprocess, sys, unicodedata

DIR_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
RAIZ_VAULT = os.path.dirname(os.path.dirname(DIR_SCRIPTS))
ARCHIVO = os.path.join(RAIZ_VAULT, "00 Sistema", "config.json")

OMISION = {
    "vault": {"nombre_obsidian": ""},
    "transcripcion": {"vocabulario": "Clase de medicina en español."},
    "zotero": {"coleccion_raiz": "Apuntes"},
    "anki": {"mazo_raiz": "Apuntes"},
    "red": {"identificador": "vault-apuntes"},
    "respaldos": "~/.vault-apuntes/respaldos",
    "institucional": {"activo": False, "nombre": "", "openathens_redirector": "", "texto_reconocimiento": "",
                      "pagina_prueba": "", "ingreso_automatico": False, "opcion_ingreso": "", "dominio_ingreso": ""},
}


def _fusionar(base, extra):
    for k, v in extra.items():
        if k.startswith("_"):
            continue
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _fusionar(base[k], v)
        else:
            base[k] = v
    return base


def cargar():
    cfg = copy.deepcopy(OMISION)
    try:
        with open(ARCHIVO, encoding="utf-8") as f:
            _fusionar(cfg, json.load(f))
    except FileNotFoundError:
        pass
    except ValueError as e:
        print(f"config.json no es JSON válido ({e}); uso los valores por omisión", file=sys.stderr)
    return cfg


CFG = cargar()
IDENT = CFG["red"]["identificador"] or "vault-apuntes"
RESPALDOS = os.path.expanduser(CFG["respaldos"])


def nombre_vault(timeout=30):
    """Nombre del vault en el CLI de Obsidian: el de config.json o, si está vacío, el de la carpeta del vault.
    Se compara en NFC con lo que lista `obsidian vaults`; devuelve el nombre tal como lo da el CLI, o "" si no está."""
    pedido = unicodedata.normalize("NFC", CFG["vault"]["nombre_obsidian"] or os.path.basename(RAIZ_VAULT))
    try:
        salida = subprocess.run(["obsidian", "vaults"], capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    for linea in salida.splitlines():
        n = linea.strip()
        if n and unicodedata.normalize("NFC", n) == pedido:
            return n
    return ""


if __name__ == "__main__":
    if sys.argv[1:] == ["--vault"]:          # para scripts de shell (verificar.sh)
        n = nombre_vault()
        print(n) if n else sys.exit(1)
        sys.exit(0)
    if sys.argv[1:] == ["--vocabulario"]:    # para transcribir.sh
        print(CFG["transcripcion"]["vocabulario"])
        sys.exit(0)
    print(json.dumps(CFG, ensure_ascii=False, indent=2))
    print("vault en Obsidian:", nombre_vault() or "(no encontrado: ¿Obsidian abierto? ¿nombre_obsidian?)")
