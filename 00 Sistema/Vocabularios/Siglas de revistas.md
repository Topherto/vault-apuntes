---
tipo: sistema
estado: vigente
---
# Siglas de revistas

> [!note] Uso
> Única fuente de la sigla de revista y del nombre corto de los autores de grupo (*Grupos de autores*) del nombre de los PDF (`Año_Revista_Autor_Título.pdf`, ver [[00 Sistema/Procedimientos/Procedimiento apunte de artículo|Procedimiento apunte de artículo]]). Una revista, una sigla; una sigla, una revista. El programa que arma el nombre usa **solo** las filas con «sí» en *Aprobada*; si la revista no está o no está aprobada, no propone nombre y lo informa. Cada fila lleva la abreviatura de la NLM (`revista_abrev` de PubMed) para identificar la revista sin ambigüedad. **Versión 4 (2026-11-14):** tabla *Grupos de autores* (primera fila: ARDSNet), que `nombre_pdf.py` usa cuando PubMed marca el primer autor como grupo (`CollectiveName`) y el título no trae la sigla del ensayo. **Versión 3 (2026-11-02):** agregada `ClinInfectDis` (*Clin Infect Dis*; elegida sobre `CID` al revisar un curso). **Versión 2 (2026-10-31):** aprobadas las siglas restantes (más `CompBiochemPhysiol`, `JCollPhysiciansSurgPak`, `ClinTher` e `IntAnesthesiolClin`), con las de 3 letras no reconocibles pasadas a la abreviatura NLM sin espacios; quedan sin aprobar 5 filas marcadas con ⚠ (nombre de contenedor dudoso en Crossref). **Versión 1 (2026-10-30):** siglas de 2 letras, sin espacios y revistas en español.
## Cómo se asigna una sigla
1. Si el campo ya usa una sigla conocida (BJA, NEJM, JAMA…), se usa esa.
2. Si no, las iniciales en mayúscula de las palabras principales de la abreviatura NLM.
3. Las revistas de una sola palabra corta se quedan con su nombre (Lancet, Circulation).
4. Si dos revistas dieran la misma sigla, ninguna de las que no es «conocida» la conserva: se usa la abreviatura NLM sin espacios (por ejemplo `JNeurol`).
5. Una sigla de 2 letras solo se admite si es estándar del campo (`AA`); en los demás casos se usa la abreviatura NLM sin espacios (`curso Censiva`, `CritCare`) o el nombre, si es una sola palabra (`Children`).
6. Las siglas no llevan espacios (`JAMASurg`).
7. Caracteres: no se usa `_`, `/ \ : * ? " < > | # ^ [ ]`. `&` se permite (A&CC).
8. Una sigla de 3 letras solo se admite si es reconocible en el campo (`BJA`, `ICM`, `EHJ`, `ERJ`, `BJS`); en las demás se usa la abreviatura NLM sin espacios (`CritCareMed`, `ThoracSurgClin`).
9. En las revistas de anestesia, «An» (`COAn`, `EJAn`, `CJAn`, `KJAn`, `PaedAn`); en las de lengua española, `R` + país + área (`RChA`, `RColA`, `RArgA`, `RMexA`, `RChCir`).

## Decisiones
- **BJA Educ y A&CC.** Según la NLM, *BJA Educ* (ISSN 2058-5349) empieza en 2015 y declara como título anterior *Continuing education in anaesthesia, critical care & pain*. Decisión: `A&CC` para los artículos hasta 2014 y `BJAEd` desde 2015, porque son dos títulos y cada uno es una sigla.
- **BJA.** Hoy algunos PDF dicen «BJA» y son *BJA Educ* (10 de los verificados); pasan a `BJAEd`. Los de *Br J Anaesth* siguen en `BJA`.
- **Pendientes.** `AnnBlood`, `APS`, `PCC`, `RevConflu` y `WJCS` (⚠): hay que verificar la revista real antes de aprobarlas; el programa informa `SIGLA_NO_APROBADA` mientras tanto.
- **Faltan** las revistas de los ~1 560 PDF sin DOI: se agregan al revisar cada carpeta, y cada sigla nueva se aprueba antes de usarla.

## Grupos de autores
Nombre corto de un grupo de autores con nombre propio reconocible (regla del usuario, 2026-11-14). `nombre_pdf.py` lo usa cuando PubMed marca el primer autor como grupo (`CollectiveName`) o Crossref lo da sin apellido, y el título no trae la sigla del ensayo (esa tiene prioridad: ver el [[00 Sistema/Procedimientos/Procedimiento normalizar PDF|procedimiento]]). *Grupo* se escribe como lo da PubMed; da igual con o sin «The», mayúsculas o tildes; otras grafías van en *Nota* como `alias: …`. Un grupo que no está aquí deja el PDF en `REVISAR`: el nombre corto se elige y se agrega a esta tabla. Las filas no empiezan con `` ` ``, para que no se lean como siglas de revista.

| Grupo | Nombre corto | Nota |
|---|---|---|
| Acute Respiratory Distress Syndrome Network | ARDSNet | NEJM 2000, PMID 10793162 (renombrado a mano el 2026-11-14) |

## Tabla

| Sigla | Aprobada | `revista_abrev` (NLM) | Revista | PDF | Fuente | Criterio | Nota |
|---|---|---|---|---|---|---|---|
| `EMCAyR` | sí | EMC - Anestesia-Reanimación | EMC - Anestesia-Reanimación | 139 | Crossref | definida por ti | EMC – Anestesia-Reanimación (Elsevier Masson). No está en PubMed; Crossref la marca como revista |
| `AA` | sí | Anesth Analg | Anesthesia and analgesia | 75 | PubMed | conocida/en uso | Sigla de 2 letras: poco distintiva |
| `BJA` | sí | Br J Anaesth | British journal of anaesthesia | 64 | PubMed | conocida/en uso |  |
| `Anesthesiology` | sí | Anesthesiology | Anesthesiology | 62 | PubMed | una palabra |  |
| `NEJM` | sí | N Engl J Med | The New England journal of medicine | 59 | PubMed | conocida/en uso |  |
| `RChA` | sí | Rev Chil Anest | Revista Chilena de Anestesia | 43 | Crossref | aprobada por ti | Crossref la da también como «Rev. chil. anest.» (fusionadas) |
| `COAn` | sí | Curr Opin Anaesthesiol | Current opinion in anaesthesiology | 41 | PubMed | aprobada por ti | Cambio tuyo, aprobado 2026-10-30 |
| `ICM` | sí | Intensive Care Med | Intensive care medicine | 38 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `BJAEd` | sí | BJA Educ | BJA education | 35 | PubMed | aprobada por ti | Crossref la da como «BJA Education» (fusionadas); La NLM la registra desde 2015 como continuación de *Continuing education in anaesthesia, critical care & pain* (nombre anterior, fila A&CC); Aprobada 2026-10-30 |
| `Anaesthesia` | sí | Anaesthesia | Anaesthesia | 33 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JAMA` | sí | JAMA | JAMA | 24 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `ThoracSurgClin` | sí | Thorac Surg Clin | Thoracic surgery clinics | 21 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `TSC`) |
| `Circulation` | sí | Circulation | Circulation | 19 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `CritCare` | sí | Crit Care | Critical care (London, England) | 17 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `CC`) |
| `RAPM` | sí | Reg Anesth Pain Med | Regional anesthesia and pain medicine | 16 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `Resuscitation` | sí | Resuscitation | Resuscitation | 16 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `CritCareMed` | sí | Crit Care Med | Critical care medicine | 15 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `CCM`) |
| `AnClin` | sí | Anesthesiol Clin | Anesthesiology clinics | 14 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `AC`) |
| `JCVA` | sí | J Cardiothorac Vasc Anesth | Journal of cardiothoracic and vascular anesthesia | 13 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `AnnIntensiveCare` | sí | Ann Intensive Care | Annals of intensive care | 11 | PubMed | aprobada por ti | «AIC» chocaba con Anaesth Intensive Care; se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `BPRCA` | sí | Best Pract Res Clin Anaesthesiol | Best practice & research. Clinical anaesthesiology | 10 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `COCritCare` | sí | Curr Opin Crit Care | Current opinion in critical care | 8 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `COCC`) |
| `EJAn` | sí | Eur J Anaesthesiol | European journal of anaesthesiology | 8 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `EJA`) |
| `curso Censiva` | sí | Med Intensiva | Medicina intensiva | 8 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `MI`) |
| `Chest` | sí | Chest | Chest | 7 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JACC` | sí | J Am Coll Cardiol | Journal of the American College of Cardiology | 7 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JNeurosurgAn` | sí | J Neurosurg Anesthesiol | Journal of neurosurgical anesthesiology | 7 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `JNA`) |
| `AAICM` | sí | Anaesthesia & Intensive Care Medicine | Anaesthesia & Intensive Care Medicine | 6 | Crossref | aprobada por ti | Aprobada 2026-10-30 |
| `BMCAn` | sí | BMC Anesthesiol | BMC anesthesiology | 6 | PubMed | aprobada por ti | Cambio tuyo, aprobado 2026-10-30 |
| `A&CC` | sí | Continuing Education in Anaesthesia Critical Care & Pain | Continuing Education in Anaesthesia Critical Care & Pain | 6 | Crossref | aprobada por ti | Nombre anterior de BJA Educ (hasta 2014). Dos títulos = dos siglas; ver «Decisiones abiertas»; Aprobada 2026-10-30 |
| `EHJ` | sí | Eur Heart J | European heart journal | 6 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JAMASurg` | sí | JAMA Surg | JAMA surgery | 6 | PubMed | aprobada por ti | Sin espacios, aprobado 2026-10-30 (antes `JAMA Surg`) |
| `Pain` | sí | Pain | Pain | 6 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JClinMed` | sí | J Clin Med | Journal of clinical medicine | 5 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `JCM`) |
| `JNeurosurg` | sí | J Neurosurg | Journal of neurosurgery | 5 | PubMed | aprobada por ti | «JN» chocaba con J Neurooncol, J Neurol; se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `PaedAn` | sí | Paediatr Anaesth | Paediatric anaesthesia | 5 | PubMed | aprobada por ti | Cambio tuyo, aprobado 2026-10-30 |
| `ActaAnScand` | sí | Acta Anaesthesiol Scand | Acta anaesthesiologica Scandinavica | 4 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `AAS`) |
| `AnnSurg` | sí | Ann Surg | Annals of surgery | 4 | PubMed | aprobada por ti | Cambio tuyo, aprobado 2026-10-30 |
| `CJAn` | sí | Can J Anaesth | Canadian journal of anaesthesia = Journal canadien d'anesthesie | 4 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `CJA`) |
| `CDSR` | sí | Cochrane Database Syst Rev | The Cochrane database of systematic reviews | 4 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JICM` | sí | J Intensive Care Med | Journal of intensive care medicine | 4 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `Neurosurgery` | sí | Neurosurgery | Neurosurgery | 4 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `RMexA` | sí | Revista Mexicana de Anestesiología | Revista Mexicana de Anestesiología | 4 | Crossref | aprobada por ti | Paralela a RChA y RColA, aprobado 2026-10-30 (antes `RMA`) |
| `StereotactNeurosurg` | sí | Stereotact Funct Neurosurg | Stereotactic and functional neurosurgery | 4 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `SFN`) |
| `CurrAnR` | sí | Curr Anesthesiol Rep | Current Anesthesiology Reports | 3 | Crossref | aprobada por ti | Cambio tuyo, aprobado 2026-10-30 |
| `FrontNeurol` | sí | Front Neurol | Frontiers in neurology | 3 | PubMed | aprobada por ti | Corrección aprobada 2026-10-30: distinta de *Front Neurosci* (antes `FrontNeuro`) |
| `JAnesth` | sí | J Anesth | Journal of anesthesia | 3 | PubMed | aprobada por ti | Corrección aprobada 2026-10-30: la revista se escribe «Anesth» (antes `JAnaesth`) |
| `JAMANeurol` | sí | JAMA Neurol | JAMA neurology | 3 | PubMed | aprobada por ti | Sin espacios, aprobado 2026-10-30 (antes `JAMA Neurol`) |
| `MinervaAn` | sí | Minerva Anestesiol | Minerva anestesiologica | 3 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `MA`) |
| `Stroke` | sí | Stroke | Stroke | 3 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `WNeurosurg` | sí | World Neurosurg | World neurosurgery | 3 | PubMed | aprobada por ti | Cambio tuyo, aprobado 2026-10-30 |
| `ActaNeurochir` | sí | Acta Neurochir (Wien) | Acta neurochirurgica | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `ANW`) |
| `AJEM` | sí | Am J Emerg Med | The American journal of emergency medicine | 2 | PubMed | aprobada por ti | Corrección aprobada 2026-10-30: sigla conocida en el campo (antes `AmJEM`) |
| `A&IC` | sí | Anaesth Intensive Care | Anaesthesia and intensive care | 2 | PubMed | aprobada por ti | «AIC» chocaba con Ann Intensive Care; se usa la abreviatura NLM; Cambio tuyo, aprobado 2026-10-30 |
| `AnnEmergMed` | sí | Ann Emerg Med | Annals of emergency medicine | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `AEM`) |
| `CanJCardiol` | sí | Can J Cardiol | The Canadian journal of cardiology | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `CJC`) |
| `Cell` | sí | Cell | Cell | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `Children` | sí | Children (Basel) | Children (Basel, Switzerland) | 2 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `CB`) |
| `Cureus` | sí | Cureus | Cureus | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `DiabetesCare` | sí | Diabetes Care | Diabetes care | 2 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `DC`) |
| `EJSO` | sí | Eur J Surg Oncol | European journal of surgical oncology : the journal of the European Society of Surgical Oncology and the British Association of Surgical Oncology | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `EClinicalMedicine` | sí | eClinicalMedicine | eClinicalMedicine | 2 | PubMed | aprobada por ti | Revista de acceso abierto de The Lancet Discovery Science |
| `ERJ` | sí | Eur Respir J | The European respiratory journal | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `HandbClinNeurol` | sí | Handb Clin Neurol | Handbook of clinical neurology | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `HCN`) |
| `Heliyon` | sí | Heliyon | Heliyon | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JClinAnesth` | sí | J Clin Anesth | Journal of clinical anesthesia | 2 | PubMed | aprobada por ti | Hoy algunos PDF la rotulan «JCI»: esa sigla sería *J Clin Invest*, otra revista; Aprobada 2026-10-31 (antes `JCA`) |
| `JClinNeurosci` | sí | J Clin Neurosci | Journal of clinical neuroscience : official journal of the Neurosurgical Society of Australasia | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `JCN`) |
| `JNNP` | sí | J Neurol Neurosurg Psychiatry | Journal of neurology, neurosurgery, and psychiatry | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JTCS` | sí | J Thorac Cardiovasc Surg | The Journal of thoracic and cardiovascular surgery | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JVascSurg` | sí | J Vasc Surg | Journal of vascular surgery | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `JVS`) |
| `JAMANetwOpen` | sí | JAMA Netw Open | JAMA network open | 2 | PubMed | aprobada por ti | Sin espacios, aprobado 2026-10-30 (antes `JAMA Netw Open`) |
| `ArchInternMed` | sí | Arch Intern Med | Archives of internal medicine | 1 | NLM | aprobada | Revista histórica AMA (1908-2012, antecesora de JAMA Intern Med) |
| `KJAn` | sí | Korean J Anesthesiol | Korean journal of anesthesiology | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `KJA`) |
| `Lancet` | sí | Lancet | Lancet (London, England) | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `NatRevNeurosci` | sí | Nat Rev Neurosci | Nature reviews. Neuroscience | 2 | PubMed | aprobada por ti | «NRN» chocaba con Nat Rev Neurol; se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `NeurolClin` | sí | Neurol Clin | Neurologic clinics | 2 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `NC`) |
| `Neuromodulation` | sí | Neuromodulation | Neuromodulation : journal of the International Neuromodulation Society | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `NeurosurgRev` | sí | Neurosurg Rev | Neurosurgical review | 2 | PubMed | aprobada por ti | «NR» chocaba con Neurochem Res; se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `PCCM` | sí | Pediatr Crit Care Med | Pediatric critical care medicine : a journal of the Society of Critical Care Medicine and the World Federation of Pediatric Intensive and Critical Care Societies | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `PLoSOne` | sí | PLoS One | PloS one | 2 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `PO`) |
| `Psychophysiology` | sí | Psychophysiology | Psychophysiology | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `RChCir` | sí | Revista Chilena de Cirugía | Revista Chilena de Cirugía | 2 | Crossref | aprobada por ti | Aprobada 2026-10-31 (antes `RCC`) |
| `SCVA` | sí | Semin Cardiothorac Vasc Anesth | Seminars in cardiothoracic and vascular anesthesia | 2 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `TACC` | sí | Trends in Anaesthesia and Critical Care | Trends in Anaesthesia and Critical Care | 2 | Crossref | aprobada por ti | Aprobada 2026-10-31 |
| `AdvancesInAnesthesia` | sí | Advances in Anesthesia | Advances in Anesthesia | 1 | Crossref | aprobada por ti | «AA» chocaba con Anesth Analg; se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `AJHSP` | sí | Am J Health Syst Pharm | American journal of health-system pharmacy : AJHP : official journal of the American Society of Health-System Pharmacists | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `AJMS` | sí | Am J Med Sci | The American journal of the medical sciences | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `AJRCCM` | sí | Am J Respir Crit Care Med | American journal of respiratory and critical care medicine | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `Anaesthesiologie` | sí | Anaesthesiologie | Die Anaesthesiologie | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `AndesPediatr` | sí | Andes Pediatr | Andes pediatrica : revista Chilena de pediatria | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `AP`) |
| `APMS` | sí | Anesth Pain Med (Seoul) | Anesthesia and pain medicine | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `AnnBlood` |  | Ann Blood | Annals of Blood | 1 | Crossref | NLM sin espacios | ⚠ Nombre de contenedor dudoso en Crossref: verificar la revista real antes de aprobar; Sigla de 2 letras → abreviatura NLM; sin aprobar hasta verificar la revista (antes `AB`) |
| `AnnCardAn` | sí | Ann Card Anaesth | Annals of cardiac anaesthesia | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `ACA`) |
| `AnnNeurol` | sí | Ann Neurol | Annals of neurology | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `AN`) |
| `AnnTranslMed` | sí | Ann Transl Med | Annals of translational medicine | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `ATM`) |
| `AnnVascSurg` | sí | Ann Vasc Surg | Annals of vascular surgery | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `AVS`) |
| `APS` |  | APS | Anesthesiology and Perioperative Science | 1 | Crossref | una palabra | ⚠ Nombre de contenedor dudoso en Crossref: verificar la revista real antes de aprobar |
| `ArthroplastToday` | sí | Arthroplast Today | Arthroplasty today | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `AT`) |
| `BPRCR` | sí | Best Pract Res Clin Rheumatol | Best practice & research. Clinical rheumatology | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `BJAOpen` | sí | BJA Open | BJA open | 1 | PubMed | aprobada por ti | «BO» chocaba con BMJ Open; se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `BMJOpen` | sí | BMJ Open | BMJ open | 1 | PubMed | aprobada por ti | «BO» chocaba con BJA Open; se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `BJNeurosurg` | sí | Br J Neurosurg | British journal of neurosurgery | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `BJN`) |
| `BJPain` | sí | Br J Pain | British journal of pain | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `BJP`) |
| `BJS` | sí | Br J Surg | The British journal of surgery | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `BrainSci` | sí | Brain Sci | Brain sciences | 1 | PubMed | aprobada por ti | «BS» chocaba con Breathe (Sheff); se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `BreatheSheff` | sí | Breathe (Sheff) | Breathe (Sheffield, England) | 1 | PubMed | aprobada por ti | «BS» chocaba con Brain Sci; se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `CardioRev` | sí | Cardiol Rev | Cardiology in review | 1 | PubMed | aprobada por ti | Cambio tuyo, aprobado 2026-10-30 |
| `CRAn` | sí | Case Rep Anesthesiol | Case reports in anesthesiology | 1 | PubMed | aprobada por ti | Cambio tuyo, aprobado 2026-10-30 |
| `CellRepMed` | sí | Cell Rep Med | Cell reports. Medicine | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `CRM`) |
| `ClinLabMed` | sí | Clin Lab Med | Clinics in laboratory medicine | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `CLM`) |
| `ClinNeurophysiol` | sí | Clin Neurophysiol | Clinical neurophysiology : official journal of the International Federation of Clinical Neurophysiology | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `CN`) |
| `ClinPerinatol` | sí | Clin Perinatol | Clinics in perinatology | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `CP`) |
| `ClinPharmacolTher` | sí | Clin Pharmacol Ther | Clinical pharmacology and therapeutics | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `CPT`) |
| `CritCareClin` | sí | Crit Care Clin | Critical care clinics | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `CCC`) |
| `CurrDiabRep` | sí | Curr Diab Rep | Current diabetes reports | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `CDR`) |
| `CurrHypertensRep` | sí | Curr Hypertens Rep | Current hypertension reports | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `CHR`) |
| `EurJCancer` | sí | Eur J Cancer | European journal of cancer (Oxford, England : 1990) | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `EJC`) |
| `EJCP` | sí | Eur J Clin Pharmacol | European journal of clinical pharmacology | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `EurJPediatr` | sí | Eur J Pediatr | European journal of pediatrics | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `EJP`) |
| `EJPS` | sí | Eur J Pediatr Surg | European journal of pediatric surgery : official journal of Austrian Association of Pediatric Surgery ... [et al] = Zeitschrift fur Kinderchirurgie | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `EJVES` | sí | Eur J Vasc Endovasc Surg | European journal of vascular and endovascular surgery : the official journal of the European Society for Vascular Surgery | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `FrontImmunol` | sí | Front Immunol | Frontiers in immunology | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `FI`) |
| `FrontMed` | sí | Front Med (Lausanne) | Frontiers in medicine | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `FML`) |
| `FrontPhysiol` | sí | Front Physiol | Frontiers in physiology | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `FP`) |
| `GlobalSpineJ` | sí | Global Spine J | Global spine journal | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `GSJ`) |
| `CompBiochemPhysiol` | sí | Comp Biochem Physiol A Physiol | Comparative biochemistry and physiology. Part A, Physiology | 1 | PubMed | NLM sin espacios | Abreviatura NLM acortada (sin «A Physiol»); aprobada 2026-10-31 |
| `JCollPhysiciansSurgPak` | sí | J Coll Physicians Surg Pak | Journal of the College of Physicians and Surgeons--Pakistan : JCPSP | 1 | PubMed | NLM sin espacios | Aprobada 2026-10-31 |
| `ClinTher` | sí | Clin Ther | Clinical therapeutics | 1 | PubMed | NLM sin espacios | Aprobada 2026-10-31 |
| `IntAnesthesiolClin` | sí | International Anesthesiology Clinics | International Anesthesiology Clinics | 1 | Crossref | NLM sin espacios | Abreviatura NLM: Int Anesthesiol Clin; distinta de `AnClin` (*Anesthesiology Clinics*); aprobada 2026-10-31 |
| `Healthcare` | sí | Healthcare (Basel) | Healthcare (Basel, Switzerland) | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `HB`) |
| `IJAn` | sí | Indian J Anaesth | Indian journal of anaesthesia | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `IJA`) |
| `IDCNA` | sí | Infect Dis Clin North Am | Infectious disease clinics of North America | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `ICME` | sí | Intensive Care Med Exp | Intensive care medicine experimental | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `ICTS` | sí | Interact Cardiovasc Thorac Surg | Interactive cardiovascular and thoracic surgery | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `IJMS` | sí | Ir J Med Sci | Irish journal of medical science | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `ItalJPediatr` | sí | Ital J Pediatr | Italian journal of pediatrics | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `IJP`) |
| `JASE` | sí | J Am Soc Echocardiogr | Journal of the American Society of Echocardiography : official publication of the American Society of Echocardiography | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JACP` | sí | J Anaesthesiol Clin Pharmacol | Journal of anaesthesiology, clinical pharmacology | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JACR` | sí | J Anesth Clin Res | Journal of Anesthesia &amp; Clinical Research | 1 | Crossref | aprobada por ti | Aprobada 2026-10-31 |
| `JATM` | sí | J Anesth Transl Med | Journal of anesthesia and translational medicine | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JCMC` | sí | J Clin Monit Comput | Journal of clinical monitoring and computing | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `JCritCare` | sí | J Crit Care | Journal of critical care | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `JCC`) |
| `JInfectPrev` | sí | J Infect Prev | Journal of infection prevention | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `JIP`) |
| `JIntensiveCare` | sí | J Intensive Care | Journal of intensive care | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `JIC`) |
| `JIntensiveMed` | sí | J Intensive Med | Journal of intensive medicine | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `JIM`) |
| `JMedEthics` | sí | J Med Ethics | Journal of medical ethics | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `JME`) |
| `JNeurointervSurg` | sí | J Neurointerv Surg | Journal of neurointerventional surgery | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `JNS`) |
| `JNeurol` | sí | J Neurol | Journal of neurology | 1 | PubMed | aprobada por ti | «JN» chocaba con J Neurosurg, J Neurooncol; se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `JNeurooncol` | sí | J Neurooncol | Journal of neuro-oncology | 1 | PubMed | aprobada por ti | «JN» chocaba con J Neurosurg, J Neurol; se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `JNeurosurgPediatr` | sí | J Neurosurg Pediatr | Journal of neurosurgery. Pediatrics | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `JNP`) |
| `JOMA` | sí | J Oral Maxillofac Anesth | Journal of Oral and Maxillofacial Anesthesia | 1 | Crossref | aprobada por ti | Aprobada 2026-10-31 |
| `JPainRes` | sí | J Pain Res | Journal of pain research | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `JPR`) |
| `JPhysiol` | sí | J Physiol | The Journal of physiology | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `JP`) |
| `JNCC` | sí | Journal of Neuroanaesthesiology and Critical Care | Journal of Neuroanaesthesiology and Critical Care | 1 | Crossref | aprobada por ti | Aprobada 2026-10-31 |
| `KoreanJPediatr` | sí | Korean J Pediatr | Korean journal of pediatrics | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `KJP`) |
| `MayoClinProc` | sí | Mayo Clin Proc | Mayo Clinic proceedings | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `MCP`) |
| `MedClin` | sí | Med Clin (Barc) | Medicina clinica | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `MCB`) |
| `MedJAust` | sí | Med J Aust | The Medical journal of Australia | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `MJA`) |
| `MolPain` | sí | Mol Pain | Molecular pain | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `MP`) |
| `MovDisord` | sí | Mov Disord | Movement disorders : official journal of the Movement Disorder Society | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `MD`) |
| `NAJMS` | sí | N Am J Med Sci | North American journal of medical sciences | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `NRDP` | sí | Nat Rev Dis Primers | Nature reviews. Disease primers | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `NatRevNeurol` | sí | Nat Rev Neurol | Nature reviews. Neurology | 1 | PubMed | aprobada por ti | «NRN» chocaba con Nat Rev Neurosci; se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `NEJMEvid` | sí | NEJM Evid | NEJM evidence | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `NE`) |
| `Nephron` | sí | Nephron | Nephron | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `NeuroOncol` | sí | Neuro Oncol | Neuro-oncology | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `NO`) |
| `NeurochemRes` | sí | Neurochem Res | Neurochemical research | 1 | PubMed | aprobada por ti | «NR» chocaba con Neurosurg Rev; se usa la abreviatura NLM; Aprobada 2026-10-31 |
| `Neurocirugia` | sí | Neurocirugia (Astur) | Neurocirugia (Asturias, Spain) | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `NA`) |
| `NeurolSci` | sí | Neurol Sci | Neurological sciences : official journal of the Italian Neurological Society and of the Italian Society of Clinical Neurophysiology | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `NS`) |
| `Neurologia` | sí | Neurologia (Engl Ed) | Neurologia | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `NEE`) |
| `Neuropharmacology` | sí | Neuropharmacology | Neuropharmacology | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `Neurotherapeutics` | sí | Neurotherapeutics | Neurotherapeutics : the journal of the American Society for Experimental NeuroTherapeutics | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `PainTher` | sí | Pain Ther | Pain and therapy | 1 | PubMed | aprobada por ti | Sigla de 2 letras → abreviatura NLM, aprobado 2026-10-30 (antes `PT`) |
| `ParkinsonismRelatDisord` | sí | Parkinsonism Relat Disord | Parkinsonism & related disorders | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `PRD`) |
| `PCC` |  | PCC | Perspectives in Critical Care Research and Education Journal | 1 | Crossref | una palabra | ⚠ Nombre de contenedor dudoso en Crossref: verificar la revista real antes de aprobar |
| `PediatrSurgInt` | sí | Pediatr Surg Int | Pediatric surgery international | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `PSI`) |
| `PLoSComputBiol` | sí | PLoS Comput Biol | PLoS computational biology | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `PCB`) |
| `ProgCardiovascDis` | sí | Prog Cardiovasc Dis | Progress in cardiovascular diseases | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `PCD`) |
| `PNBP` | sí | Prog Neuropsychopharmacol Biol Psychiatry | Progress in neuro-psychopharmacology & biological psychiatry | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `REAREE` | sí | Rev Esp Anestesiol Reanim (Engl Ed) | Revista espanola de anestesiologia y reanimacion | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `RevConflu` |  | Rev. Conflu | Revista Confluencia | 1 | Crossref | NLM sin espacios | ⚠ Nombre de contenedor dudoso en Crossref: verificar la revista real antes de aprobar; Sigla de 2 letras → abreviatura NLM; sin aprobar hasta verificar la revista (antes `RC`) |
| `RArgA` | sí | Revista Argentina de Anestesiología | Revista Argentina de Anestesiología | 1 | Crossref | aprobada por ti | Paralela a RChA y RColA, aprobado 2026-10-30 (antes `RAA`) |
| `RCOT` | sí | Revista Chilena de Ortopedia y Traumatología | Revista Chilena de Ortopedia y Traumatología | 1 | Crossref | aprobada por ti | Aprobada 2026-10-31 |
| `RColA` | sí | Revista Colombiana de Anestesiología | Revista Colombiana de Anestesiología | 1 | Crossref | aprobada por ti | Distinta de RChA; «RCA» sería ambigua; Aprobada 2026-10-30 |
| `REAR` | sí | Revista Española de Anestesiología y Reanimación | Revista Española de Anestesiología y Reanimación | 1 | Crossref | aprobada por ti | Aprobada 2026-10-31 |
| `RMCLC` | sí | Revista Médica Clínica Las Condes | Revista Médica Clínica Las Condes | 1 | Crossref | aprobada por ti | Aprobada 2026-10-31 |
| `SAJAA` | sí | Southern African Journal of Anaesthesia and Analgesia | Southern African Journal of Anaesthesia and Analgesia | 1 | Crossref | aprobada por ti | Aprobada 2026-10-31 |
| `TAND` | sí | Ther Adv Neurol Disord | Therapeutic advances in neurological disorders | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `TransfusMedRev` | sí | Transfus Med Rev | Transfusion medicine reviews | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 (antes `TMR`) |
| `WJCS` |  | WJCS | World Journal of Cardiovascular Surgery | 1 | Crossref | una palabra | ⚠ Nombre de contenedor dudoso en Crossref: verificar la revista real antes de aprobar |
| `WJCC` | sí | World J Clin Cases | World journal of clinical cases | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `WJCCM` | sí | World J Crit Care Med | World journal of critical care medicine | 1 | PubMed | aprobada por ti | Aprobada 2026-10-31 |
| `Laryngoscope` | sí | Laryngoscope | The Laryngoscope | 1 | PubMed | una palabra | The Laryngoscope (NLM: Laryngoscope); Aprobada 2026-10-31 |
| `ClinInfectDis` | sí | Clin Infect Dis | Clinical infectious diseases : an official publication of the Infectious Diseases Society of America | 1 | PubMed | NLM sin espacios | Aprobada 2026-11-02 al revisar un curso (Buetti 2021, PMID 33277646); `CID` quedó descartada |
| `BMJ` | sí | BMJ | BMJ (Clinical research ed.) | 1 | PubMed | una palabra (regla 3) | Aprobada 2026-11-13 al agregar Sheth 2015 con agregar_articulo.py |
| `YJBM` | sí | Yale J Biol Med | The Yale journal of biology and medicine | 1 | PubMed | iniciales de la abreviatura NLM (reglas 2 y 9) | Aprobada 2026-11-13 al agregar Wiklund 2001 con agregar_articulo.py |
| `Hepatology` | sí | Hepatology | Hepatology (Baltimore, Md.) | 1 | PubMed | una palabra (regla 3) | Aprobada 2026-12-08 al agregar Izzy 2020 con agregar_articulo.py |
| `JHepatol` | sí | J Hepatol | Journal of hepatology | 1 | PubMed | NLM sin espacios (reglas 5 y 8: sigla de 2 o 3 letras) | Aprobada 2026-12-10 al agregar Jalan 2014 con agregar_articulo.py |
| `AmJTransplant` | sí | Am J Transplant | American journal of transplantation : official journal of the American Society of Transplantation and the American Society of Transplant Surgeons | 1 | PubMed | NLM sin espacios (reglas 5 y 8: sigla de 2 o 3 letras) | Aprobada 2026-12-13 al agregar Weiss 2026 con agregar_articulo.py |
| `RChPed` | sí | Rev Chil Pediatr | Revista chilena de pediatria | 1 | PubMed | R + país + área (regla 9) | Aprobada 2026-12-13 al ordenar curso C (Castillo Moya 2018) |
| `JAnesthAnalgCritCare` | sí | J Anesth Analg Crit Care | Journal of anesthesia, analgesia and critical care | 1 | PubMed | NLM sin espacios | Aprobada 2026-12-13 al ordenar curso C (Caldas 2022) |
| `FluidsBarriersCNS` | sí | Fluids Barriers CNS | Fluids and barriers of the CNS | 1 | PubMed | NLM sin espacios | Aprobada 2026-12-13 al ordenar curso C (Canac 2020) |
| `NeurocritCare` | sí | Neurocrit Care | Neurocritical care | 2 | PubMed | NLM sin espacios | Aprobada 2026-12-13 al ordenar curso C (Treggiari 2023); ya la usaba el PDF de NCS 2013 |
| `EurJPain` | sí | Eur J Pain | European journal of pain (London, England) | 1 | PubMed | NLM sin espacios (reglas 5 y 8: sigla de 2 o 3 letras) | Aprobada 2026-12-14 al agregar Saito 2025 con agregar_articulo.py |
| `JAMAPediatr` | sí | JAMA Pediatr | JAMA pediatrics | 0 | PubMed | NLM sin espacios (reglas 5 y 8: sigla de 2 o 3 letras) | Agregada 2026-12-27 |
| `LancetRespirMed` | sí | Lancet Respir Med | The Lancet. Respiratory medicine | 0 | PubMed | NLM sin espacios (reglas 5 y 8: sigla de 2 o 3 letras) | Agregada 2026-12-27 |
| `LancetNeurol` | sí | Lancet Neurol | The Lancet. Neurology | 0 | PubMed | NLM sin espacios (reglas 5 y 8: sigla de 2 o 3 letras) | Agregada 2026-12-27 |
| `IntJStroke` | sí | Int J Stroke | International journal of stroke : official journal of the International Stroke Society | 0 | PubMed | NLM sin espacios (reglas 5 y 8: sigla de 2 o 3 letras) | Agregada 2026-12-27 |
| `AmJCardiol` | sí | Am J Cardiol | The American journal of cardiology | 0 | PubMed | NLM sin espacios (reglas 5 y 8: sigla de 2 o 3 letras) | Agregada 2026-12-27 |
| `Neurology` | sí | Neurology | Neurology | 0 | PubMed | una palabra (regla 3) | Agregada 2026-12-27 |
| `TransfusMedHemother` | sí | Transfus Med Hemother | Transfusion medicine and hemotherapy : offizielles Organ der Deutschen Gesellschaft fur Transfusionsmedizin und Immunhamatologie | 0 | PubMed | NLM sin espacios (reglas 5 y 8: sigla de 2 o 3 letras) | Agregada 2026-12-27 |

*PDF* = archivos del vault con DOI resuelto en esa revista (PubMed o Crossref, 2026-10-30). No es el número de artículos distintos: hay copias.
