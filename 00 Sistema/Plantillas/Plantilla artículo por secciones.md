---
titulo:
aliases: []
citekey:
descripcion:
tipo: articulo
autores: []
grupo:
primer_autor:
autor_correspondencia:
revista:
revista_abrev:
año:
volumen:
numero:
paginas:
fecha_publicacion:
fecha_publicacion_online:
seccion_revista:
idioma:
doi:
pmid:
issn: []
url:
tipo_publicacion: []
mesh: []
n_referencias:
n_citas:
percentil_citas:
n_citas_fuente: OpenAlex
n_citas_fecha:
especialidad: []
tipo_estudio: []
periodo_estudio:
n_sitios:
n_pacientes:
n_estudios_incluidos:
n_intervencion:
n_comparador:
poblacion:
intervencion:
comparador:
desenlace_primario:
resultado_primario:
desenlaces_secundarios: []
conclusion:
pdf:
curso:
orden_curso:
tags: []
version_plantilla: 15
fecha_ultima_revision:
fecha_creacion: "{{date:YYYY-MM-DD}}"
---
%% PLANTILLA POR SECCIONES v15 (2026-11-06; 2026-11-07: largo máximo y solo tablas de uso clínico recortadas; 2026-12-03: una viñeta de puntos clave por sección): apunte de lectura rápida de una revisión narrativa, editorial, debate Pro-Con, carta o guía: puntos clave con un resumen del contenido y el documento condensado en su orden, con enlaces a sus páginas, sin lista de referencias. Los estudios usan la Plantilla artículo (v14), y las revisiones clínicas y seminarios, la Plantilla revisión clínica. Cómo llenarla: [[00 Sistema/Procedimientos/Procedimiento apunte de artículo]], Anexo A. Al terminar, buscar "PLANTILLA" y borrar todos estos comentarios. Las propiedades que no apliquen se dejan vacías (no se borran). `version_plantilla` no se cambia: verificar.sh la usa para saber qué estructura revisar. %%

# Título completo del artículo (Primer autor et al., Año)

> [!info] Ficha bibliográfica
> - **Referencia:** Primer autor, Segundo autor, et al. *Revista abreviada* Año;Volumen(Número):páginas. DOI: [10.…](https://doi.org/10.…) · PMID: [NNNNNNNN](https://pubmed.ncbi.nlm.nih.gov/NNNNNNNN/)
> - **Tipo y alcance:** revisión narrativa (o editorial, debate Pro-Con, carta, guía); cómo buscó la literatura (bases, período, idiomas) o «no describe cómo buscó».
> - **Conflictos de interés:** los que importan para leerlo, en una línea (por ejemplo, un autor que dirigió un ensayo que el documento evalúa), o «no declara».
> - **PDF:** [[ruta/al/archivo.pdf]]
> - **Origen:** todo sale del PDF, salvo el PMID y el nombre completo de la revista (ficha de PDF). Los comentarios y cálculos propios llevan **[Síntesis propia]**.

%% PLANTILLA: los enlaces al PDF son ejemplos; no hacer clic (crearían un archivo vacío): reemplazarlos por la ruta real. En una editorial, agregar la viñeta "Comenta:" con el enlace al apunte del artículo comentado (y la recíproca en ese apunte). Si el documento remite a material suplementario, agregar "Material suplementario: el documento remite a … (no se consultó)". Si el PDF es escaneado, decirlo en "Origen". %%

---

## 1. Puntos clave

**Resumen:** …

- **…:** … → [[#2. Título traducido del primer apartado (Original Title)|2]]

%% PLANTILLA: el resumen es un párrafo de 4 a 6 líneas con el contenido del documento (de qué trata, cómo recorre el tema y qué concluye), para repasarlo sin leer el apunte entero. Después, una viñeta por sección principal, en su orden (al menos 3; una sección breve o de contexto puede ir en la de la vecina), con la idea principal de esa sección, sus cifras clave (dosis, umbrales, metas, recomendaciones) y el enlace a ella o a su subtema. No se traduce el abstract. %%

---

## 2. Título traducido del primer apartado (Original Title)

↗ [[ruta/al/archivo.pdf#page=P|p. P]]

- …

%% PLANTILLA: una sección H2 por cada apartado principal del documento, en su orden y numeradas desde 2, con el título original entre paréntesis (si el documento no tiene subtítulos: una sola sección "2. Texto del documento", con subtemas propios sin título en inglés). Cada sección empieza con el enlace a la página del PDF donde empieza el apartado; los subtemas (2.1, 2.2…), solo si el apartado tiene subtítulos o es largo, llevan el suyo. Viñetas con lo esencial; completo en dosis, umbrales, metas, criterios y recomendaciones (en una guía, con su clase y nivel copiados de la guía). El cuerpo mide como máximo un tercio del texto del PDF sin su bibliografía: se redacta ya condensado (`referencias.py --cifras` informa el largo). Los estudios citados van por su nombre, como los presenta el documento, sin números de cita. Sin apartados finales (agradecimientos, contribuciones, correspondencia). %%

%% PLANTILLA: bloque de cada tabla o figura recortada (punto 4.1 del procedimiento), un nivel por debajo del subtema donde el documento la menciona por primera vez. Solo se recortan las de uso clínico (dosis, umbrales, criterios, algoritmos, escalas): imagen, enlace a su página, lectura clínica y transcripción plegada. Las demás no se recortan ni llevan encabezado: una viñeta con su título, lo que muestran en 1 o 2 líneas y el enlace a su página (Anexo A.2):
```markdown
#### Tabla N. Título traducido
![[{citekey} Tab N.webp]]
↗ [[ruta del PDF#page=P|Ver en el PDF, p. P]]

**Lectura clínica:**
- … (2 a 4 viñetas con las filas o columnas que deciden, con sus cifras)

> [!abstract]- Transcripción de la tabla (traducida y verificada)
> | … | … |
> |---|---|
> | … | … |
>
> *Nota al pie original (traducida):* …
```
Una figura de uso clínico lleva "#### Figura N. Título traducido", "![[{citekey} Fig N.webp]]", el enlace y la lectura clínica; si es un algoritmo de uso clínico, también "> [!abstract]- Contenido de la figura (descrito desde la imagen)", plegado. %%

---

## 3. …

↗ [[ruta/al/archivo.pdf#page=P|p. P]]

- …

---

> [!warning] Advertencias de lectura
> - **…:** lo que dice cada parte del documento y dónde (enlace a la sección o a la página del PDF).

%% PLANTILLA: opcional (Anexo A.3 del procedimiento): como máximo 3, solo si al leer aparece una discrepancia que cambia la interpretación clínica. Si no hay, borrar el callout. %%
