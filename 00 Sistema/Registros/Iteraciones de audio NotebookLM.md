---
tipo: registro
fecha:
---

# Iteraciones de audio NotebookLM

Instrucciones que se dan a NotebookLM para el **apunte de audio** de un PDF ([[00 Sistema/Procedimientos/Procedimiento reporte NotebookLM|Procedimiento reporte NotebookLM]], punto 7) y lo que salió de cada una. El audio es material de orientación: **no es fuente de cifras** ni se cita en un apunte.

## Instrucción vigente (v2.1)

Sirve para cualquier artículo, revisión, ensayo o guía: no nombra el tema, el autor ni el público. Se pasa con `--prompt-file` o como texto del comando, siempre con la fuente limitada con `-s`. Los bloques entre corchetes son opcionales y se agregan solo si el usuario los pide.

> Resume en español solo lo que dice este documento, siguiendo su propio orden y sus secciones: el problema o la pregunta, el diseño o los métodos si los hay, los resultados, las limitaciones y las recomendaciones o la conclusión de los autores. Si abre con un caso clínico, descríbelo tal como está escrito, sin agregar síntomas ni datos. Da cada cifra con su comparador, su horizonte y su intervalo o valor de p cuando el documento los trae. Escribe las escalas, los ensayos y las siglas tal como aparecen. Distingue lo que el documento muestra de la opinión de los autores, y de las guías di su clase y nivel de evidencia solo si el documento los da; si solo da el umbral, di el umbral y quién lo recomienda. Sigue el lenguaje de la fuente: un resultado no significativo no demuestra nada. No agregues mecanismos, fármacos, cifras, analogías ni manejo clínico que el documento no trate; lo que no está en el documento no se menciona.
>
> [Énfasis: dedica más tiempo a <temas>, solo con lo que el documento dice de ellos.]
>
> [Cierre: termina con un minuto aparte, rotulado «fuera del documento», con las implicaciones para <público>.]

- **Opciones fijas:** `--language es --format deep-dive --length default`, salvo que el usuario pida otras.
- **Si falla:** cambiar una cosa por iteración, para saber qué la causó.

## Cómo contrastar una iteración

Transcribir el audio con Whisper a `/tmp` (no al vault), extraer el texto del PDF con `pdftotext` y revisar:
1. **Cobertura:** qué secciones del documento aparecen y en qué orden.
2. **Cifras:** cada cifra del audio contra el texto del PDF, con su comparador y su horizonte.
3. **Relleno:** afirmaciones que el PDF no contiene (mecanismos, fármacos, analogías, manejo clínico) y cuánto del audio ocupan, estimado por posición en la transcripción.
4. **Errores:** lo que contradice al PDF (caso clínico, dirección de una asociación, fuerza de una recomendación, *odds* contra riesgo).
5. **Omisiones:** lo que el documento dice y el audio no (guías con su clase y nivel, tablas, sensibilidad y especificidad, la opinión del autor marcada como tal).
6. **Siglas:** posibles errores de transcripción de Whisper. Sin escuchar el audio no se sabe si el error es del audio o de Whisper.

## Iteraciones

| Versión | Documento | Resultado en una línea |
|---|---|---|

## Plantilla de una iteración nueva

Copiar bajo *Iteraciones*: documento y audio enlazados, opciones usadas, instrucción exacta, hallazgos según los seis puntos de *Cómo contrastar una iteración*, tabla de cambios y la instrucción siguiente. Si la instrucción cambia, actualizar *Instrucción vigente* y la tabla de versiones.
