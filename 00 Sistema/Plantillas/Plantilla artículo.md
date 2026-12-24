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
version_plantilla: 14
tags: []
fecha_ultima_revision:
fecha_creacion: "{{date:YYYY-MM-DD}}"
---
%% PLANTILLA v14 (2026-11-05): apunte de análisis crítico de un estudio: ensayo clínico, antes-después, cohortes, casos y controles, transversal, serie de casos, revisión sistemática o metaanálisis. Las revisiones narrativas, editoriales y debates usan la Plantilla artículo por secciones, y las revisiones clínicas y seminarios, la Plantilla revisión clínica. Cómo llenarla: [[00 Sistema/Procedimientos/Procedimiento apunte de artículo]] (puntos 3 y 4). Al terminar, buscar "PLANTILLA" y borrar todos estos comentarios. Las propiedades que no apliquen se dejan vacías (no se borran). `version_plantilla` no se cambia: verificar.sh la usa para saber qué estructura revisar. %%

# Título completo del artículo (Primer autor et al., Año)

> [!info] Ficha bibliográfica
> - **Referencia:** Primer autor, Segundo autor, et al.; por el … (grupo, si lo hay). *Revista abreviada* Año;Volumen(Número):páginas. DOI: [10.…](https://doi.org/10.…) · PMID: [NNNNNNNN](https://pubmed.ncbi.nlm.nih.gov/NNNNNNNN/)
> - **Diseño y ámbito:** diseño (con los valores de `tipo_estudio`), N centros en N países, período de reclutamiento.
> - **Registro y financiamiento:** registro del ensayo (o «el artículo no menciona registro»); quién lo financió, en una línea.
> - **PDF:** [[ruta/al/archivo.pdf]]
> - **Origen:** todo sale del PDF, salvo el PMID y el nombre completo de la revista (ficha de PDF). Los juicios y cálculos propios llevan **[Síntesis propia]**.

%% PLANTILLA: el enlace del PDF es un ejemplo; no hacer clic (crearía un archivo vacío): reemplazarlo por la ruta real. Si el artículo remite a material suplementario, agregar la viñeta "Material suplementario: el artículo remite a … (no se consultó)". Si el PDF es escaneado, decirlo en "Origen". %%

---

## 1. Pregunta y resultado principal

> [!summary] PICO y conclusión
> - **Población:** …
> - **Intervención:** …
> - **Comparador:** …
> - **Desenlace primario:** … (cómo y cuándo se midió).
> - **Resultado primario:** intervención X vs comparador Y (medida de efecto; IC 95 %; P), como lo informa el artículo.
> - **Conclusión de los autores:** … (la del abstract, traducida).

### Puntos clave
1. **…:** … (3 puntos: lo que un residente debe recordar del estudio, cada uno con su cifra y un enlace al lugar del apunte donde se desarrolla, por ejemplo [[#3.1 Desenlace primario|3.1]]).

%% PLANTILLA: en una revisión sistemática o un metaanálisis, "Población" e "Intervención" describen los estudios incluidos y el resultado primario es el estimador combinado, con su heterogeneidad (I²). %%

---

## 2. Contexto y métodos

### 2.1 Por qué se hizo
Pregunta clínica y vacío que el artículo dice llenar, en 1 a 3 viñetas.

### 2.2 Población y criterios
Criterios de inclusión y exclusión esenciales; centros, países y período.

### 2.3 Intervención y comparador
Protocolo de cada rama: fármacos con dosis y unidades, momento, duración, cointervenciones y cegamiento.

### 2.4 Desenlaces y análisis
Desenlace primario y secundarios (definición y momento), cálculo del tamaño muestral (efecto esperado, potencia, α), margen de no inferioridad si lo hay, población de análisis (por intención de tratar o por protocolo) y ajustes.

---

## 3. Resultados

### 3.1 Desenlace primario
Flujo de participantes (asignados, analizados, pérdidas) y resultado del desenlace primario con su estimador, IC 95 % y P.

#### Tabla N. Título traducido
![[{citekey} Tab N.webp]]
↗ [[ruta del PDF#page=P|Ver en el PDF, p. P]]

**Lectura clínica:**
- … (1 a 3 viñetas con las filas, columnas o curvas que deciden, con sus cifras)

%% PLANTILLA: bloque de cada tabla o figura recortada (punto 4.1 del procedimiento): imagen, enlace a su página y lectura clínica. Se recortan solo las que sostienen el apunte (desenlace primario, seguridad, características basales si sirven para juzgar la aplicabilidad, diagrama de flujo si las pérdidas importan) y toda tabla de uso clínico; las demás se citan con su enlace a la página del PDF. Solo las tablas de uso clínico (dosis, umbrales, criterios, algoritmos, escalas) llevan además su transcripción plegada, debajo de la lectura clínica:
```markdown
> [!abstract]- Transcripción de la tabla (traducida y verificada)
> | … | … |
> |---|---|
> | … | … |
>
> *Nota al pie original (traducida):* …
```
Una figura lleva "#### Figura N. Título traducido", "![[{citekey} Fig N.webp]]", el enlace y la lectura clínica; si es un algoritmo de uso clínico, también "> [!abstract]- Contenido de la figura (descrito desde la imagen)", plegado. %%

### 3.2 Desenlaces secundarios y seguridad
Cada desenlace secundario y cada evento adverso relevante con su estimador, como lo informa el artículo.

### 3.3 Subgrupos y análisis de sensibilidad
Solo si el artículo los informa: si eran preespecificados y si la interacción fue significativa.

---

## 4. Análisis crítico

### 4.1 Riesgo de sesgo
**[Síntesis propia]** Juicio por dominios: RoB 2 en ensayos aleatorizados, ROBINS-I en estudios observacionales y los dominios críticos de AMSTAR 2 en revisiones sistemáticas. Cada justificación dice dónde lo informa el artículo.

| Dominio | Juicio | Justificación |
|---|---|---|
| Proceso de aleatorización | Bajo / Algunas dudas / Alto | … ([[#2.2 Población y criterios\|2.2]]) |
| Desviaciones de la intervención asignada | … | … |
| Datos faltantes del desenlace | … | … |
| Medición del desenlace | … | … |
| Selección del resultado informado | … | … |
| **Global** | … | … |

### 4.2 Fortalezas y limitaciones
- **Fortalezas:** …
- **Limitaciones que declaran los autores:** …
- **[Síntesis propia] Otras limitaciones:** …
- **Financiamiento y conflictos de interés:** …

### 4.3 Inconsistencias internas
Datos que no coinciden dentro del artículo (texto, abstract, tablas): qué dice cada fuente y dónde, sin corregir. Si no hay, se escribe «No se encontraron».

---

## 5. Aplicabilidad clínica (bottom line)
**[Síntesis propia]**
- **¿Cambia la práctica?** …
- **En quién aplica y en quién no:** …
- **Para el pabellón:** … (conducta concreta, con su cifra y el lugar del apunte de donde sale).
