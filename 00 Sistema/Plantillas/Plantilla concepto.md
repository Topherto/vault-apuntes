---
tipo: concepto
tipo_concepto: []
valor_tipo_estudio:
aliases: []
fecha_creacion: "{{date:YYYY-MM-DD}}"
---
# {{title}}

%% PLANTILLA Dos usos:
- Concepto creado al hacer un apunte (solo para agrupar artículos): llenar tipo_concepto y aliases, dejar "Pendiente" en 1. Definición y borrar las secciones 2 a 4 y 6, y las viñetas del callout salvo la primera línea.
- Nota aparte pedida por el usuario: completar todas las secciones. Modelos: Conceptos/Diseño adaptativo y Conceptos/Ensayo abierto (open-label).
valor_tipo_estudio: solo si el concepto es un valor del vocabulario de tipo_estudio (por ejemplo, Adaptativo o Abierto), escrito exactamente igual. Desde 2026-11-14 la tabla de la sección 5 ya no lo usa (solo muestra los apuntes que enlazan la nota). Si no aplica, dejarlo vacío.
Al terminar, buscar "PLANTILLA" y borrar estos comentarios. %%

> [!warning] Contenido externo a los PDF
> Esta nota de concepto no proviene de ningún artículo: reúne los artículos que la enlazan. Toda definición que se agregue debe llevar referencia, y lo que no se haya podido verificar se marca como **no verificado**.
> - **Fuentes:** todo el contenido sale de las referencias de la sección 6, consultadas el {{date:YYYY-MM-DD}}. De [1] se leyó el texto completo; de [2], solo el abstract en PubMed.
> - **Traducción:** las definiciones van traducidas por mí, con el original en inglés debajo. Lo que no es traducción va marcado como **[Síntesis propia]**.
> - **Nada de esta nota se citó de memoria**, así que no hay contenido marcado como no verificado.
%% PLANTILLA Ajustar las viñetas: número de la sección de referencias, qué se leyó completo y qué solo en abstract, y si hay contenido no verificado (en ese caso, reemplazar la última viñeta por la lista de lo no verificado). Agregar una viñeta "Términos" si se usan sinónimos. %%

## 1. Definición
*Pendiente.*
%% PLANTILLA Una viñeta por fuente, con su cita y la traducción; debajo, el original en inglés en cursiva:
`- **Fuente** \[[[#^ref1|1]]\]: definición traducida.`
`  - *"original text."*`
Subtemas en H3 (1.1, 1.2…) para matices de la definición o confusiones frecuentes. %%

## 2. Desarrollo
%% PLANTILLA Cambiar el título y agregar las secciones que pida el concepto (tipos, sesgos, cuándo se usa, interpretación, cómo debe reportarse), numeradas seguido. Renumerar las secciones fijas que siguen y la mención de la sección de referencias en el callout. Las tablas van con encabezado "### Tabla N. Título traducido". Cada afirmación lleva su cita \[n]. %%

## 3. Preguntas para el análisis crítico
**[Síntesis propia]** Preguntas armadas a partir de las secciones anteriores, para aplicar a cualquier artículo:
1. ¿…? → sección
%% PLANTILLA Entre 4 y 8 preguntas; cada una remite a la sección que la respalda. %%

## 4. Aplicación a los artículos del vault
**[Síntesis propia]** Lectura de los apuntes con las fuentes de esta nota. Las cifras salen de los apuntes, no de las fuentes.
%% PLANTILLA Una viñeta por artículo, con enlace a la sección del apunte, con este formato: `[[<carpeta>/…/Título (Autor Año).md#Encabezado exacto|Autor Año, sección]]`. Aplicar las preguntas de la sección 3 a ese artículo. %%

## 5. Artículos que lo enlazan
%% PLANTILLA Tabla de los apuntes que enlazan esta nota (vista «Enlazan esta nota» de Apuntes.base); no se edita. %%
![[00 Sistema/Bases/Apuntes.base#Enlazan esta nota]]

## 6. Referencias
%% PLANTILLA Mismo formato que en los apuntes. Cita completa; línea ↗ con PubMed · DOI · PMC (si hay texto completo gratis), o "No está en PubMed" con el enlace a la fuente oficial. Los DOI con paréntesis van codificados (%28 y %29). Toda referencia se cita al menos una vez en la nota:
**[1]** Autor A, Autor B, et al. Título. Revista Año; Volumen: páginas.
↗ [PubMed](https://pubmed.ncbi.nlm.nih.gov/PMID/) · [DOI](https://doi.org/DOI) ^ref1 %%
