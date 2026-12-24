---
titulo: 
aliases: []
curso: 
orden_curso: 
docente: 
institucion_docente: 
rotacion: 
tipo: clase
transcripcion: "[[Nombre del apunte Transcripción]]"
tags: []
fecha_ultima_revision:
fecha_creacion: "{{date:YYYY-MM-DD}}"
---
%% PLANTILLA APUNTE DE CLASE (versión 7, 2026-12-20). Reglas en el Procedimiento apunte de clase y en Normas comunes de apuntes. Las cifras de aquí son marcadores (X, Y).
Referencias en formato B (estándar del vault): cita \[[[#^refN|N]]\] en el texto y lista «**[N]** ... ^refN» al final. Sin «(Lámina N)» en el texto ni marcas de tiempo; la lámina sigue siendo la fuente al redactar, pero no se escribe.
Al terminar, buscar "PLANTILLA" y borrar estos comentarios. %%

# [Título de la clase]

*[Bajada de una o dos líneas: qué problema clínico aborda la clase y qué se lleva el residente.]*

> [!info] Ficha de la clase y fuentes
> - **Curso:** [nombre del curso o módulo], clase [N] \[[[#^ref3|3]]\].
> - **Docente:** [nombre] ([cargo o institución])
> - **Clase:** 📄 [[N. Nombre.pdf|Láminas de la clase]] · 🎬 [[N. Nombre.mp4|Video]] · 🎧 [[N. Nombre.mp3|Audio]] · transcripción en las propiedades.
> - **Lecturas del módulo** (en `Material complementario/`):
>   - 📄 [[archivo_lectura.pdf|Autor et al. (Revista Año) — título]]
> - **Ensayos y guías citados en la clase** (como los presenta la clase; su texto no se leyó):
>   - **[Nombre del ensayo] ([Año]):** Autor et al. (*Revista* Año) \[[[#^ref2|2]]\]

---

> [!tip] Perlas de la clase
> 1. **[Idea principal]:** explicación breve, con su fuente \[[[#^ref1|1]]\].
> 2. **[Meta o límite]:** valor y por qué, con su fuente \[[[#^ref2|2]]\].
> 3. **[Error frecuente o decisión técnica]:** qué se hacía o cuándo elegir cada opción \[[[#^ref2|2]]\].

---

## Objetivos docentes

Al terminar este apunte, el residente podrá:
1. Explicar [fundamento fisiopatológico o farmacológico central de la clase].
2. Reconocer [situación clínica, monitorización o umbral].
3. Aplicar [metas o conducta] en pabellón, en la urgencia o en la UCI.

---

## 1. [Primer tema de la clase]

Introducción: qué problema resuelve este tema y por qué le importa al clínico.

### 1.1 [Subtema]

* **[Fundamento]:** el mecanismo (fisiopatología, farmacología, física) antes de la conducta \[[[#^ref1|1]]\].
* **[Fórmula], si la hay, copiada de una fuente:**
  $$\text{PPC} = \text{PAM} - \text{PIC}$$
* **Lo que enfatiza el docente:** [afirmación]. Lo dicho solo en el audio se atribuye en el texto: [afirmación], según el docente.
* **Enlace a otra clase** (estilo UpToDate), a la sección exacta: [afirmación] (ver [[N. Otra clase#M. Sección|texto breve]]).
* **Implicancia para el clínico:** qué cambia en la práctica \[[[#^ref1|1]]\].

> [!note] Concepto docente: [título]
> La intuición detrás del fenómeno o la confusión frecuente que aclara, con su fuente \[[[#^ref1|1]]\].

> [!caution] Punto crítico: [título]
> El riesgo o la trampa clínica, con su cifra y su fuente \[[[#^ref2|2]]\].

![Lámina N: descripción](Láminas/01_descripcion.webp)

> [!info] [Contenido de la lámina: tabla, manejo, ensayo…]
> Ejes y unidades, qué muestra cada curva o columna y qué se deduce para la práctica. Solo lo que se ve en la lámina o dice su fuente \[[[#^ref1|1]]\]. Las láminas se incrustan solo si aportan.

---

## 2. [Tema con un ensayo clínico]

![Lámina N: descripción](Láminas/02_descripcion.webp)

### 2.1 [Nombre del ensayo] ([Revista] [Año])

* **Lo que muestra la lámina:** [diseño], n = X, [intervención] vs [comparador]; desenlace primario X % vs Y % \[[[#^ref2|2]]\]. No se completa con lo que la lámina no trae.
* **Lo que destaca el docente:** [lectura del ensayo o límite], según el docente.

| Ensayo | Población | Comparación | Resultado principal |
|:---|:---|:---|:---|
| **[Nombre]** \[[[#^ref2|2]]\] | … | … | … |

> [!warning] Nota clínica
> Solo si una cifra de la lámina parece un error con riesgo clínico y ninguna lectura del módulo permite contrastarla: la Lámina N indica [cifra]; [por qué parece un error: unidad, orden de magnitud, signo]. Confirmarla en una fuente antes de usarla (ver *Diferencias*).

> [!tip] Lógica clínica: [título]
> Regla práctica o esquema de metas que se desprende de la sección, con su fuente \[[[#^ref2|2]]\].

---

## 3. Aplicación práctica

Un solo algoritmo, el que enseña la clase: conducción paso a paso (`flowchart LR` o por fases, como este) o rescate ante la crisis aguda del tema (`flowchart TD`). Integra lo de las secciones anteriores, sin cifras nuevas. Si una conducta no viene de la clase, el encabezado lleva «(complemento)».

```mermaid
flowchart LR
    subgraph Antes
      P1["Meta X<br>(fuente)"]
    end
    subgraph Durante
      P2["Meta Y<br>(fuente)"]
    end
    subgraph Después
      P3["Meta Z<br>(fuente)"]
    end
    P1 --> P2 --> P3
```

---

## 4. Síntesis docente

Los mensajes principales del docente:
1. **[Mensaje 1]:** …
2. **[Mensaje 2]:** …

---

## Diferencias entre la clase y las fuentes

> [!warning] Dónde este apunte se aparta de la lámina, y por qué
> - **Lámina N:** la lámina dice «…». Según [lectura del módulo], … \[[[#^ref1|1]]\].
> - **Lámina N (nota clínica):** [la duda, como en la nota clínica del cuerpo].

---

## Abreviaturas

SIGLA: significado. SIGLA: significado. (Una línea, en orden alfabético, como en las guías clínicas; solo las siglas que aparecen en el apunte.)

---

## 5. Referencias

**[1]** **Autor A, Autor B, et al.** *Título*. **Revista**. Año. ↗ [[archivo_lectura.pdf#page=1|PDF en el vault, p. 1]] ^ref1

**[2]** **Autor C, et al.** *Nombre o título del ensayo*. **Revista**. Año. ^ref2

**[3]** **[Institución organizadora].** *[Curso]: [título de la clase]*. [Docente]. [Ciudad]; [Año]. ^ref3
