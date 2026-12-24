---
name: agregar-articulo
description: Busca artículos en PubMed marcando los que ya están en el vault o en Zotero, y agrega un artículo nuevo desde un enlace, DOI, PMID, PMCID, título o PDF ya bajado (baja el PDF, lo nombra, crea su ficha y lo agrega a Zotero). Usar con «busca artículos sobre…», «agrega este artículo», «descarga este paper», «agrega este DOI/PMID» o un enlace pegado para guardarlo. No renombra PDF que ya están en el vault (normalizar-pdf) ni hace el apunte.
argument-hint: "<tema a buscar | URL | DOI | PMID | PMCID | \"título\"> [carpeta] [--pdf RUTA]"
---

# Agregar artículo

Argumentos recibidos: `$ARGUMENTS`

Este skill fija el **orden de los pasos**. Las reglas están en `00 Sistema/Procedimientos/Procedimiento agregar artículo.md` (citado como «proc. N»); si algo de aquí y el procedimiento no coinciden, manda el procedimiento y se avisa la diferencia al usuario. **Sin pausa**, salvo dos decisiones que son del usuario: una **sigla nueva** y un `REVISAR` (proc. 2).

## Antes de empezar
- **Entrada** (proc. 1): enlace, identificador, título o PDF, de los argumentos o del mensaje. Varios artículos: el script una vez por cada uno, en esta misma sesión.
- **Carpeta:** la del futuro apunte. Si no se da ni se deduce de la conversación, preguntar y detenerse (no hay carpeta por omisión).
- `git status` del vault (los cambios de otras sesiones no se tocan).
- **Reglas:** `python3 -I "00 Sistema/Scripts/reglas.py" agregar`, completas; no volver a leer esas notas.

## Pasos
0. **Buscar** (solo si el pedido es un tema; proc. 0): `python3 -I "00 Sistema/Scripts/buscar_articulos.py" "<consulta en inglés>" [filtros]`, con red. Mostrar la lista tal como sale y **detenerse**: el usuario elige qué agregar (números) y en qué carpeta. Abstracts solo si los pide (`--abstract N`). Con su elección, seguir con el paso 1 por cada PMID.
1. **Propuesta** (proc. 2): `python3 -I "00 Sistema/Scripts/agregar_articulo.py" "<entrada>" --carpeta "<carpeta>" --sin-espera` (y `--pdf "<ruta>"` si hay PDF), con red, fuera del sandbox (`dangerouslyDisableSandbox`). No escribe en el vault.
2. **Según el resultado** (proc. 2): ya está → informar y terminar (salvo pedido de copia); `LISTO` → paso 3; `REVISAR` → mostrar los avisos y aplicar con `--aceptar` solo si el usuario lo aprueba (con `--autor NOMBRE` si corrige el autor); `SIGLA_FALTA` → mostrar la sigla propuesta y la alternativa, esperar la respuesta y repetir con `--sigla <SIGLA>`; «sin sesión institucional» → repetir **sin** `--sin-espera` y **en segundo plano**, y avisar al usuario en el chat que entre con su cuenta en la ventana de ego lite que se abre (la contraseña la escribe solo el usuario; el script sigue solo y, si no entra en 10 min, el artículo queda en la cola); sin PDF (ya probó el acceso institucional) → repetir con `--navegador` **en segundo plano** (ego-browser pulsa «PDF» como un usuario) y avisar al usuario en el chat que, si llega la notificación de verificación, la marque en ego lite y devuelva el control al agente (el resultado se lee al terminar), o `--pdf` si ya tiene el PDF; URL no resuelta → repetir con el título entre comillas o el DOI. **Nunca** saltarse un bloqueo de la revista (otro agente de usuario, resolver o marcar una verificación anti-robot, aunque el usuario lo pida): la verificación la marca el usuario.
3. **Aplicar** (proc. 3): el mismo comando (con `--sin-espera`) y `--ejecutar` (más `--aceptar`, `--autor` o `--sigla` si correspondió). Copiar de su salida la ruta, la ficha, Zotero y la verificación.
4. **PDF++** (proc. 3.2): `uv run -q --with pypdf python -I "00 Sistema/Scripts/enlaces_pdf.py" "<pdf nuevo>"`; reparar con `enlazar_citas.py` solo si el usuario lo pide.
5. **Índice** (proc. 3.3): `uv run -q --with pymupdf4llm python -I "00 Sistema/Scripts/indice_pdf.py" escribir "<pdf nuevo>"`, después de la reparación de citas si la hubo. Copiar el veredicto.
6. **Git:** `git status` solo con la ficha nueva, `00 Sistema/Datos/indices_pdf.csv` si se escribió el índice y, si se agregó una sigla, el glosario (los PDF no se versionan). **No hacer commit** salvo que el usuario lo pida; si lo pide, hacerlo sin esperar aprobación del mensaje.

## Mensaje final (proc. 4)
Por artículo: estado, ruta del PDF, enlace a la ficha (`[[Adjuntos/Fichas de PDF/…]]`), fuente del PDF, colección de Zotero, la verificación y el veredicto del índice copiados de la salida real; las decisiones tomadas (sigla aprobada, `--aceptar`) y lo pendiente con lo que debe hacer el usuario (bajar el PDF, pasar el DOI). Si el usuario pide commit, el mensaje termina con las líneas que imprime `uso_tokens.py --commit` (sección *Git* de `CLAUDE.md`).
