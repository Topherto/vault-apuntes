---
name: manual-docente
description: Confecciona, con pausa para aprobar el alcance, un manual docente para residentes (capítulo explicativo desde primeros principios, con figuras, diagramas y algoritmos) a partir de los PDF y clases de una carpeta o tema de rotación. Usar con «manual docente», «capítulo de manual», «haz el manual de esta carpeta/tema» o una carpeta con varios artículos y presentaciones de un tema.
argument-hint: "carpeta=\"<ruta de la carpeta>\" [titulo=\"<título propuesto>\"]"
---

# Manual docente

Argumentos recibidos: `$ARGUMENTS`

Este skill fija el **orden de las fases** y la pausa. Las reglas están en `00 Sistema/Procedimientos/Procedimiento manual docente.md` (citado como "proc. N"); si algo de aquí y el procedimiento no coinciden, manda el procedimiento y se avisa la diferencia. Modelo: la [[00 Sistema/Plantillas/Plantilla manual docente|Plantilla manual docente]].

## Uso de contexto (en todas las fases)
- **Sin red** (proc. 1 y 5): ni PubMed, Crossref, OpenAlex, NotebookLM ni `texto_completo.py`. Los datos de cada fuente salen de su PDF y de su ficha de PDF.
- **Fuentes por pasajes:** `pasajes.py buscar "<carpeta>" "<patrón>"` (local) o `pdftotext` a `/tmp/manual-<tema>/` y `grep`, una tanda por sección y en un solo comando. No se leen los PDF completos; con muchas fuentes, un subagente `lector-fuentes` devuelve el extracto.
- **Imágenes:** cada recorte se mira una vez; no se renderizan páginas para explorar (para ubicar figuras, `pdf_info.py info`).
- Un solo `reglas.py manual`, leído una vez.

## Fase 0. Entrada
- **Carpeta:** la de los argumentos o la del mensaje; si no hay, pedirla y detenerse.
- `git status` de lo que se va a tocar (los cambios de otras sesiones no se tocan) y Obsidian abierto (`python3 -I "00 Sistema/Scripts/config_vault.py" --vault`).
- Reglas: `python3 -I "00 Sistema/Scripts/reglas.py" manual` y sus partes (procedimiento, plantilla y las secciones de `pdf_info.py`, `pasajes.py` y `recortar.py`). No volver a leer esas notas.

## Fase 1. Propuesta de alcance (proc. 0.3 y 1) → PAUSA
Sin escribir en el vault: `ls` de la carpeta, título, autor, año y tipo de cada PDF (nombre, primera página o ficha), pilares temáticos y, con `pdf_info.py info`, las figuras candidatas. Presentar nombre de la nota, índice, figuras (como máximo unas 6) y, si la carpeta da para dos, la opción de dividir. **Detenerse hasta la confirmación.**

## Fase 2. Figuras (proc. 4.1)
`recortar.py` (ejecutado con `uv run -q --with pymupdf --with pillow python -I`) a `Adjuntos/Figuras de artículos/{Autor} {Año} Fig {N}.webp`, con el formato del proc. 4.1, y `--vista` una vez por recorte.

## Fase 3. Redacción (proc. 2, 3, 4.2 y 5)
- La nota en la carpeta, con el YAML del proc. 2 y la estructura de la plantilla: objetivos, índice, cuerpo en viñetas desde primeros principios, callouts, tablas, Mermaid y la aplicación clínica práctica al final.
- **Sección por sección:** antes de cada una, la tanda de búsquedas en sus fuentes; cada cifra se escribe desde el pasaje leído.
- Referencias: llamada `[[#^refN|[N]]]` y entrada con autor, año, título, revista y `↗ [[ruta del PDF#page=P|p. P]] ^refN`, sin DOI ni PubMed (proc. 5).

## Fase 4. Verificar (proc. 6), una sola pasada
En un solo comando: enlaces sin resolver y anclas de la nota con el CLI de Obsidian, y `#` pegados en el texto. Se corrige lo que salga y se repite una vez; lo que siga va al mensaje final. `git status`: solo la nota y sus figuras. **Sin commit** salvo que se pida; si se pide, sin esperar aprobación del mensaje.

## Mensaje final
Enlace a la nota; temas cubiertos; figuras recortadas; el resultado de la verificación y lo que no revisa (no hay contraste automático de cifras); las fuentes que no se usaron y por qué; y, si se pidió commit, el mensaje usado (termina con la línea que imprime `uso_tokens.py --commit`). Al final, que se pueden pedir flashcards o la ampliación de un subtema.
