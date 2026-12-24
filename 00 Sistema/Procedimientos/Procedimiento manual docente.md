---
tipo: sistema
estado: vigente
aliases:
  - Procedimiento de manual docente
---
# Procedimiento: manual docente

> [!note] Uso
> Pasos para confeccionar un manual docente o capítulo de revisión formativa a partir de los documentos (PDFs, clases, guías clínicas, diapositivas) de una carpeta o tema de rotación, utilizando la [[00 Sistema/Plantillas/Plantilla manual docente|Plantilla manual docente]]. Modelo de referencia: la propia plantilla. Versión 9, 2026-12-20; la forma común (redacción, callouts, figuras y Mermaid) está en [[00 Sistema/Procedimientos/Normas comunes de apuntes|Normas comunes de apuntes]]; los cambios de cada versión se registran al final, en *Historial de versiones*. El orden de las fases y pausas lo fija el skill `manual-docente` (`.claude/skills/manual-docente/SKILL.md`).
> - **Principio pedagógico:** El destinatario es un residente de anestesiología en formación. El asistente asume el rol de **Profesor Experto en la especialidad**, con un tono formal, riguroso, docente y profundamente explicativo. Se asume que el residente no entendió con claridad el tema o no alcanzó a tomar apuntes, por lo que **cada concepto se explica desde sus primeros principios biofísicos, matemáticos y fisiológicos ("el por qué de las cosas")** antes de prescribir dosis, tablas o conductas clínicas.
> - **Ámbito:** A diferencia del [[00 Sistema/Procedimientos/Procedimiento apunte de artículo|apunte de artículo]] (que analiza un único paper de forma aislada), el manual docente sintetiza e integra **todo el acervo bibliográfico disponible en la carpeta de un tema o semana de rotación** (artículos originales, revisiones narrativas, guías internacionales, presentaciones y enlaces audiovisuales).

---

## 0. Cómo pedirlo

### 0.1 Antes de pedirlo
- **Material en la carpeta:** Verificar que los PDFs de artículos, guías, capítulos o diapositivas estén guardados en la carpeta correspondiente de la rotación (por ejemplo, `Cardiología/1. Insuficiencia cardiaca/...`).
- **Estado de Git:** lo que se va a tocar, sin cambios de otras sesiones (`git status`); los cambios ajenos se dejan intactos.
- **Obsidian abierto:** Necesario para la resolución de enlaces nativos de Obsidian PDF++ y la navegación entre notas.

### 0.2 Mensaje para copiar
**Forma corta (skill del proyecto):**
```
/manual-docente carpeta="<carpeta>/.../NombreCarpeta"
```
O indicando la carpeta directamente en el chat:
```
Haz el manual docente sobre el contenido de esta carpeta: <ruta de la carpeta>.
```

**Forma larga** (si el skill no estuviera disponible):
```
Actúa como profesor experto en anestesiología y elabora un manual docente en markdown (estilo capítulo de manual de texto avanzado) a partir de los documentos de la carpeta <ruta de la carpeta>, siguiendo [[00 Sistema/Procedimientos/Procedimiento manual docente]].
Asume que no alcancé a tomar apuntes y requiero una explicación profunda desde los fundamentos fisiológicos y matemáticos. Organiza la información en viñetas analíticas, incorpora recortes de figuras clave de los PDFs en Adjuntos/Figuras de artículos/, diagrama algoritmos en Mermaid y referencia cada concepto a las páginas de los PDFs con Obsidian PDF++.
Antes de escribir, realiza la revisión inicial y proponme la estructura para confirmarla.
```

### 0.3 Criterios de alcance y división
- **Volumen bibliográfico:** Si la carpeta contiene un volumen muy extenso de documentos (ej. más de 15–20 papers) que abordan dos ejes temáticos claramente diferenciables (por ejemplo: *Pilar A: Anestesia Intravenosa y Modelos PK/PD*, y *Pilar B: Drogas Vasoactivas y Hemodinamia*), el asistente debe evaluar y proponer al usuario si conviene consolidar todo en un **único manual exhaustivo modular** o dividirlo en **dos capítulos independientes complementarios**.
- **Material complementario:** Si existen enlaces a clases grabadas (ej. documentos `.docx` con URLs de YouTube) o presentaciones PPT/PDF, deben incorporarse como fuentes complementarias de la rotación.

---

## 1. Análisis del material y propuesta de alcance (Pausa obligatoria)

Antes de redactar la nota definitiva en el vault, el asistente ejecuta una fase de análisis sin escribir archivos:

1. **Exploración del directorio:**
   - Listar todos los archivos presentes en la carpeta (`ls -la`).
   - Identificar títulos, autores, años y tipos de publicación de cada PDF desde su nombre normalizado, su primera página y su ficha de PDF. **Sin red** (decisión del usuario del 2026-11-28): no se consultan PubMed, Crossref, OpenAlex ni NotebookLM en ninguna fase.
2. **Identificación de pilares temáticos:**
   - Agrupar los documentos en áreas de conocimiento coherentes (ej. Fundamentos biofísicos y PK/PD, modelos farmacocinéticos específicos, poblaciones especiales, guías de práctica clínica, farmacología aplicada a la subespecialidad, optimización hemodinámica).
3. **Selección preliminar de figuras didácticas:**
   - Usar `pdf_info.py info` para localizar figuras, curvas de concentración, superficies de respuesta, isobologramas o diagramas de circuito en los PDFs que posean alto valor docente explicativo.
4. **Propuesta al residente (Pausa):**
   - Presentar en el chat:
     - Nombre propuesto para el archivo del manual.
     - Índice temático propuesto (Secciones, temas y subtemas).
     - Lista de figuras clave preseleccionadas para recortar.
     - Opciones de alcance (capítulo único modular vs capítulos divididos).
   - **DETENERSE Y ESPERAR CONFIRMACIÓN DEL USUARIO** antes de escribir en el vault.

---

## 2. Ubicación, nomenclatura y metadatos YAML

- **Ubicación:** El manual se guarda **dentro de la misma carpeta** que contiene los documentos de la rotación analizados.
- **Nombre de archivo:** Descriptivo y temático en español: `Título del Tema o Manual.md` (ejemplo: `Farmacología de la insuficiencia cardiaca.md`).
- **Propiedades YAML (Frontmatter):**

```yaml
---
titulo: "Título Temático del Manual Docente: Subtítulo Descriptivo"
descripcion: "Resumen conceptual de los temas abordados, principios fisiológicos y alcance clínico formativo."
area: "Subespecialidad o Rotación (ej. Neuroanestesia, Pediatría, Cuidados Intensivos)"
semana: "Período formativo (ej. 1era semana: Fisiología y Farmacología)"
tipo: manual
tags:
  - etiqueta-1
  - etiqueta-2
fecha_ultima_revision:
fecha_creacion: AAAA-MM-DD
---
```

---

## 3. Arquitectura y redacción pedagógica del cuerpo

El manual debe estructurarse con la máxima claridad y elegancia expositiva, garantizando que un lector que se enfrenta por primera vez al tema pueda asimilarlo sin vacíos conceptuales.

### 3.1 Encabezados y Objetivos
1. **Título H1:** Idéntico al título del YAML.
2. **Bajada en cursiva:** Síntesis pedagógica del capítulo.
3. **Índice General interactivo:** Lista de enlaces a cada sección H2 y subtema H3 (`[[#1. Encabezado exacto|1. Encabezado exacto]]`).
4. **Introducción y Objetivos Docentes:** Párrafo motivacional que sitúe la relevancia clínica del tema y una lista de 4 a 6 objetivos formativos operativos ("Al finalizar este capítulo, serás capaz de...").

### 3.2 Jerarquía y redacción en viñetas (*Bullet Points*)
- **Estructura jerárquica:**
  - `## Sección I: ...` (Grandes áreas temáticas o pilares).
  - `### 1. Tema principal` (Concepto clínico o farmacológico mayor).
  - `#### 1.1 Subtema analítico` (Desglose específico).
- **Redacción:** en viñetas, desde el fundamento y con KaTeX, según las [[00 Sistema/Procedimientos/Normas comunes de apuntes|Normas comunes de apuntes]] (punto 1).

### 3.3 Callouts
Intercalados a lo largo del texto, con los nombres de las normas comunes (punto 2): `Concepto docente`, `Punto crítico` y `Lógica clínica`.

### 3.4 Tablas comparativas
Para contrastar modelos farmacocinéticos, perfiles de fármacos o técnicas enfrentadas (por ejemplo, TIVA frente a inhalatoria en neurocirugía).

### 3.5 Sección final de aplicación clínica práctica
Todo manual docente debe culminar con herramientas de aplicación directa para el pabellón quirúrgico:
1. **Algoritmo de conducción paso a paso:** Guía temporal secuencial desde la preparación y montaje del equipo, inducción suave, manejo de tiempos quirúrgicos de máxima nocicepción, tiempo de mantenimiento de microdisección/cirugía central, hasta la emergencia, extubación y evaluación neurológica o hemodinámica inmediata.
2. **Protocolos de rescate ante crisis agudas:** Algoritmo escalonado de manejo farmacológico y fisiológico ante complicaciones intraoperatorias críticas (ej. cerebro hinchado agudo / *tight brain*, extravasación periférica de vasopresores, vasoplejía refractaria, bradicardia extrema).

---

## 4. Figuras, esquemas y diagramas

### 4.1 Recortes de figuras desde los PDFs
- **Cuántas:** como máximo unas 6, las de mayor valor docente aprobadas en la propuesta; cada recorte se mira una vez con `recortar.py --vista`.
- **Recorte y formato:** con `recortar.py`, según las normas comunes (punto 3).
- **Nombre:** `Adjuntos/Figuras de artículos/{citekey} Fig {N}.webp`, con el `citekey` de la ficha de PDF de la fuente, como en el apunte de artículo (los manuales anteriores a la v8 usan `{PrimerAutor} {Año} Fig {N}` y se dejan así).
- **Incrustación:** encabezado `#### Figura N. Título descriptivo en español`, la imagen (`![[Adjuntos/Figuras de artículos/…]]`) y debajo su `> [!info] Análisis de la figura N (Autor et al., Año)` (normas comunes, punto 2).

### 4.2 Diagramas conceptuales en Mermaid
Según las normas comunes (punto 4).

---

## 5. Referenciación con Obsidian PDF++
Las referencias llevan al PDF local, sin DOI ni PubMed (no se buscan: sin red).

1. **Citas en el texto:** cada afirmación cuantitativa o concepto que sale de una fuente lleva su llamada numérica con enlace anclado: `... concentración plasmática pico [[#^ref1|[1]]], [[#^ref14|[14]]].`
2. **`## Referencias Bibliográficas`** (al final de la nota): una entrada por fuente, con primer autor, año, título y revista tal como los da el PDF o su ficha, el enlace a la página del PDF local y el ancla:
   ```markdown
   - **[1]** Al-Rifai, 2015. Principles of total intravenous anaesthesia: basic pharmacokinetics and model descriptions. *BJA Education*. ↗ [[ruta del PDF#page=2|p. 2]] ^ref1
   ```

---

## 6. Verificación, una sola pasada

Al terminar, en un solo comando y sin repetir más de una vez lo que falle:
1. **Enlaces e imágenes:** con el CLI de Obsidian, los enlaces sin resolver de la nota (incluidas las imágenes) y las anclas `#Sección` y `^refN` que no existen.
2. **Etiquetas accidentales:** `#` pegado a una palabra en el texto corrido se escribe `\#` (en Obsidian, `tags` vacío en el caché de la nota).
3. **Fidelidad a las fuentes** (reglas de `CLAUDE.md`): cada cifra (n, %, OR/RR/IC, p, dosis, umbrales) sale del texto local de un PDF de la carpeta leído en la sesión, ubicado con `pasajes.py buscar "<carpeta>" "<patrón>"` (sin red) o con `pdftotext` y `grep`, nunca de memoria; las de un ensayo, de su propio artículo. El lenguaje sigue a la fuente; si la clase y la guía se contradicen, se dice en el texto. No hay contraste automático de cifras (`--cifras` no lee `^refN`): el mensaje final lo dice.
4. El manual queda con `fecha_ultima_revision` vacía (la pone solo el usuario cuando lo estudia).
5. **Git:** `git status` con solo la nota creada y sus figuras. Sin commit salvo que el usuario lo pida; si lo pide, sin esperar aprobación del mensaje y con la línea de la sección *Git* de `CLAUDE.md`.

---

## Historial de versiones
- **Versión publicada** (2026-12-21): primera versión de vault-apuntes, derivada de un vault personal de residencia; el historial previo no se incluye.
