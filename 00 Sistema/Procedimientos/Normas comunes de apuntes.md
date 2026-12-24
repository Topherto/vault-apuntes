---
tipo: sistema
estado: vigente
---
# Normas comunes de apuntes

> [!note] Uso
> La forma que comparten los apuntes de artículo y de clase, los manuales docentes y lo que se agrega con `ampliar-nota`. Cada procedimiento agrega lo propio de su fuente y, si no coincide con esta nota, manda el procedimiento. La fidelidad a las fuentes está en `CLAUDE.md`. Versión 1, 2026-12-02.

## 1. Redacción
- **Viñetas**, cada una con su concepto inicial en **negrita** y una explicación breve; sin prosa corrida. Una idea por viñeta.
- **Breve:** no se repite en el texto lo que ya muestra una tabla, una figura o una lámina; el texto la explica.
- **Desde el fundamento** (clase y manual; en el artículo, en lo que es *[Síntesis propia]*): el mecanismo, la fórmula o la fisiología antes de la evidencia y la conducta.
- **Fórmulas** en KaTeX (`$…$`), copiadas de una fuente leída y citadas.
- **Tablas** Markdown para comparar fármacos, técnicas, ensayos o escalas.
- **`#` pegado a una palabra** se escribe `\#` (si no, Obsidian crea una etiqueta). Los nombres de vista de Bases van como código: `` `#Desenlace` ``.

## 2. Callouts
Con un solo nombre cada uno, su cita y ninguna cifra sin citar. Cuántos y dónde lo dice cada procedimiento; los propios de un tipo (el PICO del artículo, las perlas y *Diferencias* de la clase) están en el suyo.
- `> [!note] Concepto docente`: la intuición detrás de un fenómeno o una confusión frecuente.
- `> [!caution] Punto crítico`: un riesgo o una trampa clínica.
- `> [!tip] Lógica clínica`: una regla práctica o un esquema de metas.
- `> [!info] Análisis de la figura N` (en una lámina de clase, un título con su contenido, sin el número): bajo una curva, un esquema o una tabla; ejes y unidades, qué muestra cada curva o columna y qué se deduce para la práctica, solo con lo que se ve en la imagen o dice su fuente.

## 3. Figuras
- **Solo las que enseñan** algo que el texto no puede; el máximo de cada tipo está en su procedimiento.
- **Recorte** con `recortar.py` (`uv run -q --with pymupdf --with pillow python -I`) desde la página renderizada, sin scripts ni herramientas propias (PIL, `sips`, `magick`). Si la caja corta el contenido, se corrige la caja y se repite.
- **Formato según el contenido:** texto o vectores (la mayoría de las tablas y algunos gráficos), `--formato sin-perdida --ppp 300`; imagen incrustada (fotos, ilustraciones, mapas de bits y todo PDF escaneado), `--formato calidad88 --ppp nativo`. Si la zona tiene una imagen incrustada (`pdfimages -list` o `page.get_images()`), es imagen; la capa de anotaciones a mano no cuenta.
- **Cada recorte se mira una vez** (`--vista`) antes de enlazarlo: completo, sin cortes en los bordes, colores y orientación correctos.

## 4. Diagramas (Mermaid)
- Algoritmos, árboles de decisión, cascadas y clasificaciones van en Mermaid, **nunca en arte ASCII** (`+---+`, flechas de guiones).
- **Forma según el contenido:** decisión, `flowchart TD` con 1 o 2 columnas (menos de unos 700 px de ancho); secuencia, `flowchart LR`; fases o equipos en paralelo, `flowchart` con un `subgraph` por fase (`timeline` para fases de horas o días); estados o transiciones, `stateDiagram-v2`. **No se usa `gantt`**, que obliga a inventar duraciones. Otro tipo vale si modela mejor el concepto, y se justifica en el mensaje final.
- **Cifras y tiempos:** cada meta, umbral o tiempo de un nodo sale de la fuente, como en el texto; los tiempos (`T = 0`, `≤ 60 min`) van solo si la fuente los da.
- **Nodos** cortos, con `<br>` para no ensanchar las cajas, y `style` sobrio para jerarquizar (azul o gris lo basal, amarillo la advertencia, rojo la emergencia).

## Historial de versiones
- **Versión publicada** (2026-12-21): primera versión de vault-apuntes, derivada de un vault personal de residencia; el historial previo no se incluye.
