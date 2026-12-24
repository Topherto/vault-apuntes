---
name: normalizar-pdf
description: Normaliza el nombre de los PDF de artículos (Año_Revista_Autor_Título.pdf) con su ficha, les agrega el índice si no lo traen y revisa o repara sus citas y figuras en el lector (PDF++), de un PDF o de una carpeta por lotes. Usar con «normaliza este PDF», «renombra los PDF de esta carpeta», «enlaza las citas/figuras de este PDF», «agrega el índice a este PDF» o cuando un apunte propuso normalizar su PDF. No trae artículos nuevos (agregar-articulo) ni hace el apunte.
argument-hint: "<PDF o carpeta> [--recursivo] [solo plan]"
---

# Normalizar PDF

Argumentos recibidos: `$ARGUMENTS`

Este skill fija el **orden de los pasos**. Las reglas están en `00 Sistema/Procedimientos/Procedimiento normalizar PDF.md` (citado como «proc. N»); si algo de aquí y el procedimiento no coinciden, manda el procedimiento y se avisa la diferencia al usuario. **Sin pausa** (proc. 3): se renombran solo los `LISTO` y todo lo demás va al mensaje final. Con «solo plan» en el pedido, no se renombra nada.

## Antes de empezar
- **Entrada:** un PDF o una carpeta, de los argumentos o del enlace adjunto (`[[ruta|nombre]]`: usar la ruta). Si no existe o hay varios candidatos, preguntar y detenerse. Un PDF es un lote de uno: mismos pasos.
- `git status` del vault (los cambios de otras sesiones no se tocan) y Obsidian abierto: `python3 -I "00 Sistema/Scripts/config_vault.py" --vault` da el nombre exacto del vault para el CLI.
- **Reglas:** `python3 -I "00 Sistema/Scripts/reglas.py" normalizar`, completas; no volver a leer esas notas.
- **Lote grande o varias carpetas** (más de unos 30 PDF): un subagente `operador-lotes` por carpeta, que devuelve solo el resumen; este contexto no carga la salida por PDF.

## Uso de contexto
- No se lee el JSON de `nombre_pdf.py` ni su salida por PDF: el resumen lo dan `mover_pdf.py` y la nota del lote.
- Comandos independientes juntos, en un solo turno o un solo comando de Bash.

## Pasos (proc. 3)
1. **Propuesta:** contar los PDF de la carpeta y lanzar `nombre_pdf.py --carpeta "<carpeta>" [--recursivo] --json > /tmp/normalizar-<lote>/lote.json` con red, fuera del sandbox (`dangerouslyDisableSandbox`). Con más de unos 30 PDF, en segundo plano; su estado se mira al terminar, no a cada rato.
2. **Plan y nota del lote:** `mover_pdf.py /tmp/normalizar-<lote>/lote.json --estados LISTO --registro "00 Sistema/Registros/Renombre de PDF/<AAAA-MM-DD> <lote>.md"`, sin `--ejecutar`. En la nota, leer solo las filas con avisos; un `LISTO` dudoso pasa a `REVISAR` en el JSON y se repite este paso.
3. **Renombrar** (salvo «solo plan»): el mismo comando con `--ejecutar --fichas`. Copiar de su salida los renombrados, los fallidos y los enlaces sin resolver antes y después.
4. **PDF++** (proc. 2): `enlaces_pdf.py "<pdf>"` o `--carpeta "<carpeta>"`. Con un solo PDF se sigue el proc. 2 completo; en un lote, la reparación con `enlazar_citas.py` solo si el pedido la incluye. **Figuras y tablas** (proc. 2), solo si el pedido las incluye: leer antes la sección «Figuras y tablas en el lector de PDF» de `Scripts.md` (el modo `normalizar` no la trae); copia enlazada a `/tmp` con `enlazar_figuras.py`, `probar_figuras.py` y mirar los PNG antes de reemplazar el PDF.
5. **Índice en el lector** (proc. 2), después de cualquier reemplazo del paso 4: `uv run -q --with pymupdf4llm python -I "00 Sistema/Scripts/indice_pdf.py" escribir "<pdf>"` o `--carpeta "<carpeta>" [--recursivo]` (en segundo plano con más de unos 30 PDF). Copiar el recuento de veredictos.
6. **Git:** `git status` solo con la nota del lote, el índice `Renombre de PDF.md`, las fichas de los renombrados o con índice nuevo y `00 Sistema/Datos/indices_pdf.csv` (los PDF no se versionan). **No hacer commit** salvo que el usuario lo pida; si lo pide, hacerlo sin esperar aprobación del mensaje.

## Mensaje final (proc. 3, paso 5)
Enlace a la nota del lote; renombrados, fallidos y enlaces sin resolver antes y después, copiados de la salida real; los que quedan, agrupados por estado y con la propuesta para cada uno; veredictos de PDF++ y del índice (y, si se escribió en un PDF con otras copias, que esas copias conservan la huella anterior); y lo que no se comprobó (el nombre propuesto no se contrasta a mano con la portada de cada PDF). Si el usuario pide commit, el mensaje termina con las líneas que imprime `uso_tokens.py --commit` (sección *Git* de `CLAUDE.md`).
