---
tipo: sistema
estado: vigente
aliases:
  - Procedimiento de transcripción de clase
---
# Procedimiento: transcripción de clase

> [!note] Uso
> Pasos para transcribir con Whisper el audio o video de una clase y dejar la transcripción como nota en `Adjuntos/Transcripciones de clases/`. Versión 6, 2026-11-28; los cambios de cada versión se registran al final, en *Historial de versiones*. Vale para los dos caminos:
> - **Solo la transcripción** (sin apunte, o antes de hacerlo): el orden de los pasos lo fija el skill `procesar-clase` (paso 5; `.claude/skills/procesar-clase/SKILL.md`).
> - **Dentro de un apunte de clase:** la fase 1 del [[00 Sistema/Procedimientos/Procedimiento apunte de clase|Procedimiento apunte de clase]] (punto 2.2) remite aquí para los pasos 1 a 3.
>
> Las propiedades de la nota están en el [[00 Sistema/Vocabularios/Vocabulario de propiedades|vocabulario]] (*Notas de transcripción de clase*) y el script, en [[00 Sistema/Scripts/Scripts|Scripts]] (`transcribir.sh`). Las transcripciones y los apuntes que las usan se ven en [[00 Sistema/Bases/Clases.base|Clases.base]].

---

## 0. Cómo pedirlo

### 0.1 Antes de pedirlo
- La carpeta de la clase con la estructura del [[00 Sistema/Procedimientos/Procedimiento carpeta de clase|Procedimiento carpeta de clase]]: `N. Nombre.mp3` (y `N. Nombre.mp4`) y, si están, las láminas en PDF (de ahí sale el vocabulario). Si el curso no entrega el PDF pero el video las muestra, se generan antes con `laminas_video.py` (ver el [[00 Sistema/Procedimientos/Procedimiento apunte de clase|Procedimiento apunte de clase]], punto 2.3) y su texto sirve igual.
- Obsidian abierto (para enlazar la transcripción al apunte y consultar la Base).

### 0.2 Mensaje para copiar
```
/procesar-clase carpeta="<curso>/<N. clase>" tareas="transcripcion"
```
Sin el skill:
```
Transcribe la clase de la carpeta <ruta> siguiendo [[00 Sistema/Procedimientos/Procedimiento transcripción de clase]].
```

---

## 1. Reglas

1. **Una transcripción por audio**, con el nombre del apunte: `<nombre del apunte> Transcripción.md`. El nombre del apunte es el de la carpeta de la clase (el script lo toma de ahí). Si ya existe una transcripción con ese nombre pero de **otro** audio, el script se detiene: se le da otro nombre como 3.er argumento (por ejemplo, con el curso) y se avisa al usuario.
2. **El vocabulario sale del material de la clase**, no de memoria: el tema, el nombre del docente y los términos que aparecen en las láminas (fármacos, escalas, siglas, ensayos y autores citados). Sin cifras. El texto de las láminas es el del PDF (`pdftotext`) o, si solo hay video, el OCR del PDF que genera `laminas_video.py`: para un vocabulario basta, aunque un término venga mal leído. Si no hay láminas de ninguna clase, se usa el título de la carpeta y del curso. Queda guardado en la propiedad `vocabulario`.
3. **Se transcribe el `.mp3`** (`N. Nombre.mp3`), que toda carpeta estándar tiene: si faltaba, `carpeta_clase.py audio` lo saca del mp4. El `.mp4` solo se usa si la carpeta aún no sigue el estándar.
4. **En segundo plano.** Whisper tarda del orden de la duración del audio (las 11 primeras: entre 12 y 46 min). No se consulta su estado a cada rato: se sigue con otra cosa y se lee al terminar.
5. **La transcripción no se corrige a mano.** Es la fuente de las marcas `[mm:ss]` y de las cifras que dijo el docente (`referencias.py --cifras`, `revisar_clase.py marcas`). Si sale mal (términos ilegibles), se manda a la papelera de Obsidian y se repite con un vocabulario mejor.
6. **Red:** la primera vez Whisper descarga el modelo; ese comando se ejecuta fuera del sandbox (`dangerouslyDisableSandbox`).

---

## 2. Pasos

1. **Inventario:** `python3 -I "00 Sistema/Scripts/carpeta_clase.py" revisar "<carpeta>"` (no escribe nada). Identificar el audio (regla 3) y las láminas. Si la carpeta no dice `CUMPLE`, se avisa al usuario y se le pregunta si se ordena primero ([[00 Sistema/Procedimientos/Procedimiento carpeta de clase|Procedimiento carpeta de clase]]): una transcripción hecha antes de renombrar el mp3 queda enlazada igual, porque Obsidian actualiza su propiedad `audio`. Comprobar en `Adjuntos/Transcripciones de clases/` si la transcripción ya existe: si existe y es del mismo audio, el script no la repite y se sigue en el paso 5.
2. **Vocabulario (regla 2):** extraer el texto de las láminas a `/tmp` (`pdftotext`) y armar una sola línea que empiece por el tema: `Clase de <tema> en español de Chile. <Docente>. <términos separados por comas>.`
3. **Transcribir (en segundo plano):**
   ```bash
   "00 Sistema/Scripts/transcribir.sh" "<carpeta>/<N. Nombre>.mp3" "<vocabulario>" ["<nombre del apunte>"]
   ```
   La última línea de la salida dice la ruta, los segmentos, los minutos de audio y los minutos de proceso.
4. **Revisar la calidad:** leer las primeras 30 líneas de la nota y buscar (`grep -n -i`) dos o tres términos del vocabulario. Si los términos técnicos salen ilegibles, regla 5.
5. **Enlazar:**
   - Si el apunte de la clase ya existe y su propiedad `transcripcion` está vacía, se llena con el CLI de Obsidian (`property:set name=transcripcion value="[[<nombre del apunte> Transcripción]]"`). Es lo único que se toca del apunte.
   - Si el apunte no existe, no se crea: la clase queda en la vista *Sin apunte* de `Clases.base`, con su transcripción enlazada, hasta que se haga el apunte, que la enlaza en su fase 1.
   - Comprobar en la ficha de la clase (`Adjuntos/Fichas de clase/`, que `transcribir.sh` actualiza al terminar) que dice `transcripcion: "sí"` y que `transcripcion_nota` enlaza la nota nueva; si es una clase fuera de una carpeta de clase, con `verificar.sh` sobre la transcripción.
6. **Git:** `git status` muestra solo la transcripción nueva y, si se enlazó, el apunte (los cambios de otras sesiones se dejan intactos). Sin commit salvo que el usuario lo pida; si lo pide, hacerlo sin esperar aprobación del mensaje, que termina con las líneas de la sección *Git* de `CLAUDE.md`. El modelo de Whisper no hace falta en el mensaje: queda en la propiedad `modelo` de la transcripción.

---

## 3. Mensaje final
- La nota creada, como enlace, con sus segmentos, minutos de audio y minutos de proceso.
- Los términos que Whisper escribió mal, si se vieron en el paso 4.
- Si quedó enlazada a su apunte o pendiente de apunte (vista *Sin apunte* de `Clases.base`).

---

## Historial de versiones
- **Versión publicada** (2026-12-21): primera versión de vault-apuntes, derivada de un vault personal de residencia; el historial previo no se incluye.
