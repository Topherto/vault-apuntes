# Inicio

Este vault trae un sistema para hacer apuntes de artículos y clases con Claude Code. Las instrucciones completas de instalación están en `README.md` (en GitHub) y las reglas del sistema, en `00 Sistema/`.

## Primeros pasos
1. Si aún no lo configuras, abre Claude Code en la carpeta del vault y escribe `/configurar`. Los ajustes quedan en `00 Sistema/config.json` (todo trae valores por omisión): frase para Whisper, colección de Zotero, mazo de Anki y, si tu institución usa OpenAthens, el acceso institucional.
2. Crea tus carpetas como prefieras (por curso, rotación o tema). Cada apunte queda junto a su PDF o en la carpeta de su clase; el ejemplo de estructura está en `README.md`.
3. Abre una terminal en la carpeta del vault y ejecuta `claude`. Pídele, por ejemplo:
   - «normaliza este PDF» o «agrega este DOI a Cardiología»;
   - «haz el apunte de este artículo»;
   - «ordena la carpeta de esta clase» y luego «haz el apunte de esta clase»;
   - «propón flashcards de este apunte».

Cada pedido usa un skill de `.claude/skills/`, que lee las reglas de `00 Sistema/` antes de trabajar.

## Vistas
- [[00 Sistema/Bases/Apuntes.base|Apuntes]] · [[00 Sistema/Bases/Bibliografía.base|Bibliografía]] · [[00 Sistema/Bases/Clases.base|Clases]] · [[00 Sistema/Bases/Flashcards.base|Flashcards]] · [[00 Sistema/Bases/Salud del vault.base|Salud del vault]]
