#!/usr/bin/env python3
"""
validar_guias.py - Control de calidad y validación de nomenclatura para Guías Clínicas en el vault.

Estándar del vault:
    Las guías de práctica clínica (categoria: guia) NUNCA se nombran como artículos (Año_Revista_Autor_Título.pdf),
    sino con el formato institucional de sociedad científica:
        Año_Sociedad_Título.pdf
    (por ejemplo: 2024_AHA-ACC_Perioperative cardiovascular management.pdf,
                  2022_ESC_Cardiovascular assessment and management in non-cardiac surgery.pdf,
                  2025_DAS_Unanticipated difficult tracheal intubation in adults.pdf).

Uso:
    python3 -I "00 Sistema/Scripts/validar_guias.py" [--proponer] [--json salida.json]
"""

import sys
import os
import json
import re
import unicodedata

# Sociedades y entidades científicas aprobadas para guías
SOCIEDADES_APROBADAS = {
    'AHA', 'ACC', 'AHA-ACC', 'ACC-AHA', 'AHA-ASA', 'ASA', 'ESC', 'ESA', 'ESAIC', 'ESC-ESA',
    'DAS', 'SACH', 'ERC', 'KDIGO', 'CHEST', 'CAS', 'MINSAL', 'SEDAR', 'PCCM',
    'ADA', 'WFSA', 'SAMBA', 'Consensus', 'Fourth Consensus', 'Fifth Consensus',
    'EACTS', 'ESRA', 'ASRA', 'SCA', 'NICE', 'WHO', 'OMS', 'SCCM', 'FICM',
    'SOCHIMI', 'Sochihem', 'ACCP', 'ASHP', 'BIHS', 'AA-BIHS', 'ESICM', 'CCS',
    'ERAS', 'SurvivingSepsis', 'PeRLS', 'AAGBI', 'AHA-AAP', 'ESAIC-ESRA', 'ASRA-ESRA',
    'ESRA-ASRA', 'ASA-ASRA', 'AAGBI-JBDS', 'SICP-SARNePI', 'PEMVECC', 'TAXI', 'NCS',
    'DGAI', 'JSA', 'ASE', 'SLACIP', 'SIP', 'CSPE', 'SNACC', 'SChTx',
    'ILTS', 'ILTS-LICAGE'
}

# Siglas de revistas que NO deben usarse como entidad principal en guías
REVISTAS_PROHIBIDAS_EN_GUIAS = {
    'Anesthesiology', 'BJA', 'Circulation', 'Resuscitation', 'EHJ', 'JACC',
    'NEJM', 'Lancet', 'AA', 'RAPM', 'ICM', 'EJA', 'EJSO', 'RChA', 'Anaesthesia',
    'JICM', 'A&IC', 'COAn', 'Chest', 'CritCare', 'CCM', 'JATM', 'ItalJPediatr',
    'NeurocritCare', 'AJHP'
}

def validar_nombre_guia(nombre_archivo):
    """
    Valida si un nombre de archivo cumple el estándar Año_Sociedad_Título.pdf.
    Retorna (valido: bool, sociedad_detectada: str, motivo: str).
    """
    clean_fn = nombre_archivo[1:] if nombre_archivo.startswith('_') else nombre_archivo
    parts = clean_fn.split('_')

    if len(parts) < 3:
        return False, "", "Estructura insuficiente (debe tener formato Año_Sociedad_Título.pdf)"

    anio = parts[0]
    if not (anio.isdigit() and len(anio) == 4):
        return False, "", f"Año inválido ('{anio}')"

    sociedad = parts[1]

    if sociedad in SOCIEDADES_APROBADAS:
        return True, sociedad, "OK"

    # Formato anterior Año_Revista_Sociedad_Título: se señala para renombrarlo sin la revista.
    if len(parts) >= 4 and parts[2] in SOCIEDADES_APROBADAS:
        return False, parts[2], f"Lleva la revista ('{sociedad}') antes de la sociedad: renombrar a Año_{parts[2]}_Título.pdf"

    return False, sociedad, f"Sociedad no reconocida o autor individual ('{sociedad}')"

def auditar_vault(fichas_dir="Adjuntos/Fichas de PDF"):
    if not os.path.exists(fichas_dir):
        print(f"Error: no existe el directorio '{fichas_dir}'", file=sys.stderr)
        return []

    fichas = [os.path.join(fichas_dir, f) for f in os.listdir(fichas_dir) if f.endswith('.md')]
    resultados = []

    for fp in fichas:
        with open(fp, 'r', encoding='utf-8', errors='ignore') as f:
            txt = f.read(1500)
        
        if 'categoria: guia' not in txt:
            continue
        
        archivo = ""
        ruta = ""
        for line in txt.split('\n'):
            if line.startswith('archivo:'):
                archivo = line.split(':', 1)[1].strip().strip('"')
            elif line.startswith('pdf:'):
                ruta = line.split(':', 1)[1].strip().strip('"').replace('[[', '').replace(']]', '')
        
        if not archivo:
            continue
            
        valido, soc, motivo = validar_nombre_guia(archivo)
        resultados.append({
            "archivo": archivo,
            "ruta": ruta,
            "ficha": fp,
            "valido": valido,
            "sociedad": soc,
            "motivo": motivo
        })
        
    return resultados

def main():
    proponer = "--proponer" in sys.argv
    json_out = None
    if "--json" in sys.argv:
        idx = sys.argv.index("--json")
        if idx + 1 < len(sys.argv):
            json_out = sys.argv[idx + 1]

    print("=== validar_guias.py: Auditoría y Control de Calidad de Guías Clínicas ===")
    resultados = auditar_vault()
    
    correctos = [r for r in resultados if r["valido"]]
    erroneos = [r for r in resultados if not r["valido"]]
    
    print(f"Total guías analizadas: {len(resultados)}")
    print(f"  - Guías conformes al estándar Año_Sociedad_Título: {len(correctos)} ({(len(correctos)/len(resultados)*100 if resultados else 0):.1f} %)")
    print(f"  - Guías con formato erróneo (revista/autor):      {len(erroneos)} ({(len(erroneos)/len(resultados)*100 if resultados else 0):.1f} %)\n")
    
    if erroneos:
        print("--- Detalle de guías que requieren corrección ---")
        for i, err in enumerate(erroneos, 1):
            print(f"{i:2d}. {err['archivo']}")
            print(f"    Ruta:   {err['ruta']}")
            print(f"    Falla:  {err['motivo']}\n")

    if json_out and erroneos:
        with open(json_out, 'w', encoding='utf-8') as f:
            json.dump(erroneos, f, indent=2, ensure_ascii=False)
        print(f"Reporte exportado a {json_out}")

if __name__ == "__main__":
    main()
