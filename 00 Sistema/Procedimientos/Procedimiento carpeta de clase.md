---
tipo: sistema
estado: vigente
aliases:
  - Procedimiento de carpeta de clase
---
# Procedimiento: carpeta de clase

> [!note] Uso
> Cómo se guarda una clase en video (video, audio, láminas, recortes y material del curso) y cómo se deja en ese estándar una carpeta que no lo cumple. Versión 23, 2026-12-15; los cambios de cada versión se registran al final, en *Historial de versiones*. Lo aplica `carpeta_clase.py` ([[00 Sistema/Scripts/Scripts|Scripts]]); el [[00 Sistema/Procedimientos/Procedimiento apunte de clase|Procedimiento apunte de clase]] y el [[00 Sistema/Procedimientos/Procedimiento transcripción de clase|Procedimiento transcripción de clase]] dan por hecha esta estructura.
> - **Alcance:** toda clase con video, tenga o no apunte (cursos, diplomados, rotaciones, reuniones clínicas y podcast con video).
> - **Por qué:** los nombres del curso (`26_004_CURSO_M1_L.mp4`) no dicen qué clase es, las lecturas quedaban mezcladas con las láminas y los videos H.264 ocupaban 41 GB del vault.

---

## 1. La estructura

Una carpeta por clase, con el nombre `N. Nombre de la clase` (el mismo del apunte). Dentro:

| Archivo o carpeta | Qué es |
|---|---|
| `N. Nombre.md` | El apunte de la clase, si existe. |
| `N. Nombre.mp4` | El video, en H.265. |
| `N. Nombre.mp3` | El audio, en MP3 mono. |
| `N. Nombre.pdf` | Las láminas que entrega el curso, tal como vienen (si las entrega). |
| `N. Nombre (láminas).md` | Las láminas generadas desde el video con `laminas_video.py`, si hicieron falta: una sección `## L7` por lámina con sus minutos, su imagen y su OCR (`tipo: laminas-clase`). Reemplaza al PDF «(láminas del video)» de las clases anteriores. |
| `N. Nombre (láminas).pdf` | Solo si se pidió: PDF regenerado desde la nota (`laminas_video.py --pdf-desde`). |
| `Láminas/` | Las láminas del video en WebP (`L01.webp…`, tamaño nativo, q80) y los recortes del apunte (`NN_descripcion.webp`). |
| `Material complementario/` | Las lecturas del módulo y los demás documentos del curso, con su nombre (los artículos, con el de `nombre_pdf.py`). |

- La transcripción **no** va en la carpeta: queda en `Adjuntos/Transcripciones de clases/`, donde la buscan `Clases.base` y `verificar.sh`.
- El código del curso no se conserva: el nombre de la carpeta identifica la clase.
- No quedan `.zip` del curso (su contenido ya está en la carpeta) ni videos originales (van a la papelera después de comprobar el comprimido).

---

## 2. Reglas

Agrupadas por tarea; cada regla conserva su número, porque otros procedimientos, skills y scripts la citan así. `reglas.py` muestra a cada flujo solo los grupos que usa: `procesar`, 2.1 y 2.4; `carpeta`, todos menos 2.5; `laminas`, 2.5.

### 2.1 Forma de trabajo y avance (reglas 9, 16 y 17)

- **9. Una carpeta por vez y el plan antes, sin pausa si no hay dudas.** `ordenar` sin `--ejecutar` muestra el plan y quien hace la tarea lo revisa. Si `revisar` no informa bloqueos ni archivos «Sin regla» y no hay carpetas que no sean de una clase (paso 2), se ejecuta sin preguntar y el plan va al mensaje final. Si hay alguno de esos casos, se pregunta antes y solo por ellos. La compresión (horas de CPU) va en segundo plano y por lotes.
- **16. El avance de cada clase se consulta en `Clases.base`, no en el chat.** `estado_clases.py` escribe una ficha por carpeta de clase en `Adjuntos/Fichas de clase/` (`tipo: estado-clase`, generada: no se edita a mano) con cuatro estados: `compresion` (`hevc`, `pendiente`, `no aplica`, `sin descargar`, `sin video`; `no aplica` es un video que no está en H.265 pero va a menos de 1000 kbps: x265 CRF 28 no lo achica, así que no se comprime ni cuenta como pendiente), `mp3` (`sí`/`falta`), `transcripcion` (`sí`/`falta`: hay una nota en `Adjuntos/Transcripciones de clases/` cuyo `audio` apunta al mp3) y `laminas` (`curso`, `video sellada`, `video sin sello`, `faltan`, `no aplica`). **Marcas** (`estado_clases.py marcar CARPETA --sin-grabacion|--sin-laminas [--quitar]`): una carpeta de clase con solo documentos o láminas, sin mp4 ni mp3 (curso M 34 a 36), es una **clase sin grabación**: `compresion`, `mp3` y `transcripcion` quedan `sin grabación`, sin pendiente, y sin PDF `laminas` queda `no aplica`; una clase cuyo video no muestra láminas queda con `laminas: no aplica`. La marca vive en esos valores: `actualizar` la conserva y `revisar` la lee de la ficha (una clase sin grabación cumple sin mp3). La ficha enlaza además el apunte, el video, el mp3, la transcripción, la nota de láminas (`laminas_nota`), el PDF de láminas (`laminas_pdf`) y el material complementario (`material`). `Clases.base` muestra una fila por clase agrupada por Curso › módulo (`grupo_curso`); las clases con pendientes y las carpetas que no cumplen están en `Salud del vault.base`, y `00 Sistema/Registros/Log de clases.md` guarda una línea por cada cambio (`actualizar`) y por cada nota manual (`registrar`). **Se actualiza solo** al terminar `ordenar --ejecutar`, `sellar`, `audio`, `video`, `codigo --ejecutar` y `papelera --ejecutar` (de `carpeta_clase.py`) y `transcribir.sh`: cada uno llama a `estado_clases.py actualizar` sobre la carpeta de la clase y el log anota el cambio (`--sin-estado` o `SIN_ESTADO=1` lo omiten); `papelera` de una carpeta manda a la papelera sus fichas de estado. Lo que no pasa por esos comandos (láminas generadas con `laminas_video.py`, un mp4 agregado a mano, una carpeta renombrada con `agrupar`) se registra corriendo `estado_clases.py actualizar RUTA --ejecutar`, que el agente `mantenedor-vault` hace al diagnosticar. **Lo que no mide:** `video sellada` solo dice que alguien estampó el sello (no la calidad de las láminas), y `transcripcion: sí` solo dice que hay nota (no que se revisó).
- **17. Quién mantiene el avance.** El agente `mantenedor-vault` (`.claude/agents/`, con Sonnet) compara las fichas con el disco, presenta el plan y llama a la skill `procesar-clase` (mp3, compresión, láminas del video y transcripción de una clase, de a una y en segundo plano). Los límites son los de las reglas de arriba: no sella láminas (lo hace quien mira el mosaico), no manda nada a la papelera sin veredicto DUPLICADO y pide autorización para videos sin descargar o de más de 2 GB.

### 2.2 Ordenar la carpeta (reglas 1, 6, 7, 8, 13, 14 y 15)

- **1. Todo renombre o movimiento, con Obsidian** (`carpeta_clase.py ordenar`, que usa `obsidian move`), para que se actualicen los enlaces del apunte, de la transcripción (propiedad `audio`) y de las fichas de PDF. Nunca con `mv` ni con Finder. Obsidian deja el enlace en su forma más corta; `ordenar` vuelve a escribir las imágenes del apunte como `Láminas/NN.webp` y el `audio` de la transcripción con su ruta completa.
- **6. El zip del curso va a la papelera solo si cada archivo que trae ya está en la carpeta** (mismo tamaño y CRC). Si falta alguno, se extrae a `Material complementario/` (con el nombre de `nombre_pdf.py` si es un artículo) y se vuelve a revisar. Si el curso ya vino extraído en una carpeta `NN_NNN_…_ac/`, sus archivos van a `Material complementario/` y la carpeta, ya vacía, se elimina.
- **7. Las fichas de PDF se actualizan, no se regeneran.** `ordenar` corrige en cada ficha de `Adjuntos/Fichas de PDF/` el nombre, la carpeta y el enlace del PDF movido, y renombra la ficha de las láminas con el nombre de la clase. No usa `fichas_pdf.py`, que reescribe la ficha entera.
- **8. Lo que no tiene regla, no se toca.** Archivos o carpetas que no son video, audio, PDF ni documentos (por ejemplo `transcripts.json`, carpetas de segmentos o de capturas) aparecen en `revisar` como «Sin regla» y se decide con el usuario por colección.
- **13. Un `.pptx` narrado (un audio por diapositiva) es una clase nueva, no un archivo de material.** Se convierte con `pptx_a_clase.py preparar` (láminas del PDF oficial o exportadas con LibreOffice; el PDF de LibreOffice trae los audios incrustados y pesó 812 MB: el script lo reconstruye y avisa si pasa de 5 MB por página), se codifica el video con el comando que imprime, y `verificar` comprueba duración, SSIM y audio. Después, carpeta con Obsidian, `ordenar` y `revisar`. El `.pptx` va a la papelera solo con el PDF de 26 páginas con texto comprobado y las notas del orador revisadas. Pierde los pasos de animación; se avisa.
- **14. Fichas de PDF desactualizadas.** `ordenar` solo repara las de su carpeta; las de otras carpetas quedan con `archivo` y `carpeta` que ya no existen (el 2026-11-09 había 117 en el vault). `revisar` avisa cuántas hay y `fichas [PREFIJO]` las lista (sin `--ejecutar`, nada se escribe). Las que no encuentran su PDF no se tocan.
- **15. Los enlaces sin resolver se cuentan solo con el script** (`ordenar` y `papelera` imprimen antes y después). Contarlos por otro método da otra cifra (49 contra 62 el 2026-11-09) y no sirve para comparar.

### 2.3 Copias y duplicados (regla 10)

- **10. Antes de ordenar o comprimir, descartar que la carpeta sea una copia.** Una carpeta «NO CUMPLE» puede ser un duplicado de una clase que ya cumple (en el grupo C de la auditoría de una carpeta de clases, 8 de 9). `revisar` avisa «posible duplicado de X» cuando otra carpeta tiene documentos del mismo tamaño; `duplicado ORIGEN DESTINO` lo comprueba (SHA-256 en documentos; video por duración ±0,5 s y SSIM ≥ 0,99 en 3 tramos; audio por duración y correlación ≥ 0,98) y no escribe nada. **Solo con veredicto DUPLICADO** se usa `papelera ORIGEN --de DESTINO`, que apunta las fichas de PDF a la copia (o elimina la ficha redundante, si no trae `apunte` ni `referenciado_en`) y manda el origen a la papelera de Obsidian. Si algo no tiene copia, no se borra y se pregunta. Si el origen está dentro del destino (la clase contra su carpeta madre), `duplicado` no cuenta como copia los archivos del propio origen. Al ordenar, un movimiento cuyo destino ya existe con el mismo SHA-256 manda el origen a la papelera (con la misma comprobación y el repunte de fichas de `papelera`); si el contenido difiere, `ordenar` bloquea y se decide a mano. SSIM y correlación se miden en 3 tramos, no en todo el video: se dice en el mensaje final.

### 2.4 Compresión (reglas 2, 3 y 5)

- **2. Compresión aprobada (2026-10-31), con la prueba de la clase 10 de curso D:**
   - **Video:** H.265 con x265 `slow`, CRF 28, y audio AAC 64 kbps mono. Resultado: 145,6 → 28,1 MB (−81 %), SSIM 0,9953, igual a la vista que CRF 26 (que ahorraba un 11 % menos). AV1 salía más grande y tardaba el doble; la codificación por hardware casi no ahorraba.
   - **Audio:** MP3 VBR mono (`-q:a 7`). 16,8 → 6,4 MB (−62 %), misma duración: las marcas `[mm:ss]` de la transcripción siguen sirviendo.
   - **PDF de láminas del curso: no se recomprimen.** Sin pérdida casi no bajan (2,27 → 2,27 MB) y con pérdida se dañan los recortes futuros, que `recortar.py` hace con la resolución original.
- **3. El original va a la papelera solo después de comprobar el comprimido:** duración (±0,5 s), resolución, pista de audio y SSIM ≥ 0,98 en tres tramos de 20 s. Si la carpeta tiene láminas generadas del video, además `laminas_video.py --comprobar` con el video comprimido debe decir COINCIDE (la numeración «Lámina N» del apunte depende de esa nota o de ese PDF). Si algo falla, el original se queda y el comprimido queda en `/tmp` para revisarlo. Si lo único que falla es `--comprobar` y **no hay apunte** que cite «Lámina N» (curso G 2: el comprimido partió una lámina, 26 contra 25), se genera el PDF de láminas de nuevo desde el video comprimido, se comprueba que dé COINCIDE y se reemplazan el video y el PDF. Si ya hay apunte, no se regenera: se pregunta antes.
- **5. Sin mp3, se saca del mp4** (`carpeta_clase.py audio`). Todas las clases quedan con los dos archivos.

### 2.5 Láminas del video (Procedimiento láminas de clase)

Las reglas de las láminas generadas del video (extracción con el video original antes de comprimir, calidad y sello, respaldo y control automático) pasaron a su propio procedimiento: [[00 Sistema/Procedimientos/Procedimiento láminas de clase|Procedimiento láminas de clase]] (reglas L1 a L4; antes, reglas 4, 11, 12 y 18 de este). Aquí quedan solo dos vínculos: la regla 3 (el original va a la papelera cuando `--comprobar` da COINCIDE) y la regla 16 (el estado `laminas` de la ficha de clase). `revisar` no da CUMPLE a láminas del video sin sello ni con un FALLA del control.

---

## 3. Pasos

Desde la raíz del vault, con Obsidian abierto y `git status` limpio en lo que se va a tocar.

1. **Revisar** (no escribe nada):
   ```bash
   python3 -I "00 Sistema/Scripts/carpeta_clase.py" revisar "<carpeta>" ["<carpeta>" …]
   ```
   Muestra lo que hay, los nombres nuevos, lo que va a `Material complementario/`, si el zip puede ir a la papelera, las fichas que se actualizan, lo que no tiene regla y los bloqueos (dos videos en una carpeta, más de un PDF que puede ser el de las láminas). Si avisa «posible duplicado», comprobarlo con `duplicado` antes de seguir (regla 10); si avisa fichas desactualizadas, `fichas` (regla 14).
2. **Carpetas que no son de una clase** (colecciones con varios videos en una carpeta, o audio y video en carpetas separadas): crear con Obsidian una carpeta `N. Nombre` por clase y mover allí su video, su audio y sus láminas. El número y el nombre se acuerdan con el usuario antes.
3. **Láminas desde el video**, solo si el usuario las pide (decisión del 2026-11-28, para ahorrar tokens) y la clase no tiene PDF y el video las muestra. Sin pedido, si la clase las necesita, su video **no se comprime** (paso 5, solo `audio`) para no perder el original, y el mensaje final lo dice. Cuando se piden, se sigue el [[00 Sistema/Procedimientos/Procedimiento láminas de clase|Procedimiento láminas de clase]] (skill `laminas-clase`; sus reglas, con `reglas.py laminas`), con el video original y **antes de comprimir** (regla 3). Deja `N. Nombre (láminas).md` y las WebP en `Láminas/`, revisadas y selladas. Un `.pptx` narrado sigue la regla 13.
4. **Ordenar:**
   ```bash
   python3 -I "00 Sistema/Scripts/carpeta_clase.py" ordenar "<carpeta>" [--laminas "<PDF>"] [--lectura "<PDF>"]             # plan
   python3 -I "00 Sistema/Scripts/carpeta_clase.py" ordenar "<carpeta>" [--laminas "<PDF>"] [--lectura "<PDF>"] --ejecutar  # aplica
   ```
   `--laminas` elige el PDF de láminas cuando `revisar` no puede decidirlo. `--lectura` (repetible; también en `revisar`) marca como lectura un PDF que no tiene el nombre `Año_Revista_Autor_…` (un capítulo de libro, un informe técnico): sin esa marca, el único PDF con otro nombre se toma por las láminas del curso. Abrir los PDF dudosos (páginas, `Creator`, primera página) antes de decidir; lo que sea una lectura va con `--lectura`, y si no queda ningún PDF de láminas, las láminas se generan del video. Al terminar compara los enlaces sin resolver del vault antes y después: si aumentaron, se revisan antes de seguir.
5. **Comprimir** (en segundo plano; el video tarda ~1,4 veces su duración):
   ```bash
   python3 -I "00 Sistema/Scripts/carpeta_clase.py" audio "<carpeta>" [...]
   python3 -I "00 Sistema/Scripts/carpeta_clase.py" video "<carpeta>" [...] [--sin-laminas]
   python3 -I "00 Sistema/Scripts/carpeta_clase.py" codigo "<carpeta>" [...] [--sin-laminas] --ejecutar   # solo curso A: quita codigo/
   ```
6. **Comprobar:** `revisar` debe decir `CUMPLE`. No se corre `verificar.sh` sobre el apunte ni la transcripción (decisión del 2026-11-28); si el usuario lo pide, comprueba las imágenes desde `Láminas/`, la línea *carpeta de la clase* y el `audio` de la transcripción.
7. **Git:** solo cambian notas `.md` (apunte, transcripción y fichas, por los enlaces que actualizó Obsidian); los medios no se versionan. Sin commit salvo que el usuario lo pida.
8. **Registrar el estado:** los comandos de los pasos 3 a 6 ya lo hacen solos (regla 16). Para lo demás, `python3 -I "00 Sistema/Scripts/estado_clases.py" actualizar [RUTA] --ejecutar` (sin `--ejecutar` dice qué cambiaría). Las clases nuevas reciben su ficha y el log anota cada cambio.

---

## Historial de versiones
- **Versión publicada** (2026-12-21): primera versión de vault-apuntes, derivada de un vault personal de residencia; el historial previo no se incluye.
