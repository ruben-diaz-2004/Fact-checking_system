# Fact-checking de mitología griega, romana y nórdica

Proyecto final de **Procesamiento del Lenguaje Natural** (Máster en Inteligencia Artificial Aplicada, UC3M).

Sistema de **verificación de hechos** basado en RAG (*Retrieval-Augmented Generation*) sobre mitología griega, romana (las versiones romanas de los mitos griegos, como las de Ovidio) y nórdica. Dada una afirmación, en inglés o en español ("Zeus se tragó a sus hijos", "Thor es hijo de Loki"), el sistema busca pruebas en un corpus de unos 5.000 textos descargados e indexados previamente, y un LLM de pesos abiertos responde con un veredicto, una explicación breve en el idioma de la afirmación y las fuentes que lo prueban:

- **Verdadero** / **Falso**: un fragmento de las fuentes confirma o desmiente la afirmación, y se cita.
- **Sin información**: las fuentes no permiten confirmarla ni desmentirla. El sistema no responde con lo que "sabe" el LLM: solo afirma lo que puede citar.
- **Depende de la fuente** (previsto para el Hito 3 o la entrega final): distintos autores cuentan versiones distintas del mito.

Dos rasgos propios del tema:

- **Equivalencias de nombres** entre mitologías y traducciones: Zeus = Júpiter = Jove, Odiseo = Ulises, Heracles = Hércules… Las traducciones antiguas de los clásicos usan los nombres romanos incluso para los mitos griegos.
- **Tipos de fuente**: cada fragmento sabe si viene de una fuente **primaria** (textos clásicos), **enciclopédica** (Wikipedia) o **divulgativa** (artículos y vídeos), y los vídeos de YouTube además si son de nivel **experto** o **popular**. Esto permite citar con precisión y estudiar cómo afecta el tipo de fuente a la cobertura y a los errores.

**En una frase, cómo va el proyecto**: el sistema completo funciona (búsqueda híbrida BM25 + *embeddings* multilingües y `qwen3:8b` como LLM) y acierta el **82 %** de 250 afirmaciones de evaluación revisadas a mano; su punto débil es la búsqueda con afirmaciones en español (secciones 11 a 13).

---

## Índice

1. [Estado y calendario](#1-estado-y-calendario)
2. [Cómo funciona el sistema](#2-cómo-funciona-el-sistema)
3. [Estructura del repositorio](#3-estructura-del-repositorio)
4. [Instalación](#4-instalación)
5. [El corpus](#5-el-corpus)
6. [Cómo se construye todo, paso a paso](#6-cómo-se-construye-todo-paso-a-paso)
7. [Formato de los datos](#7-formato-de-los-datos)
8. [Preprocesado](#8-preprocesado)
9. [Queries de evaluación](#9-queries-de-evaluación)
10. [Hito 1: baseline de recuperación](#10-hito-1-baseline-de-recuperación)
11. [Hito 2: recuperación densa e híbrida](#11-hito-2-recuperación-densa-e-híbrida)
12. [Hito 2: el verificador (generación)](#12-hito-2-el-verificador-generación)
13. [Hito 2: evaluación de la generación](#13-hito-2-evaluación-de-la-generación)
14. [Limitaciones conocidas y mejoras pendientes](#14-limitaciones-conocidas-y-mejoras-pendientes)
15. [Licencias de las fuentes y de los modelos](#15-licencias-de-las-fuentes-y-de-los-modelos)
16. [Uso de herramientas de IA generativa](#16-uso-de-herramientas-de-ia-generativa)

---

## 1. Estado y calendario

| Fecha | Entrega | Estado |
|---|---|---|
| Lun 16 nov, 23:59 | Grupo, aplicación y repositorio en Aula Global | Hecho |
| Jue 19 nov, 23:59 | **Hito 1**: corpus, preprocesado y baselines TF-IDF y BM25 | Entregado: rama `main`, resumen en `MILESTONE_1.md` |
| Vie 11 dic, 23:59 | **Hito 2**: sistema RAG con LLM de pesos abiertos y base de datos vectorial | Hecho en la rama `desarrollo`: recuperación densa e híbrida, verificador y evaluación en `notebooks/hito2.ipynb`. Resumen en `MILESTONE_2.md`; falta llevarlo a `main` |
| Vie 18 dic, 23:59 | **Hito 3**: extensión (modelado de tópicos o LoRA/QLoRA) | — |
| Enero | Entrega final (informe y código) y presentación | — |

Los hitos se corrigen sobre la rama **`main`** en el commit indicado en Aula Global. El trabajo se hace en la rama **`desarrollo`** y se lleva a `main` en cada entrega (`git merge --ff-only desarrollo` o un *pull request*).

**Cada hito tiene su notebook**, ejecutado y con sus conclusiones: `notebooks/hito1.ipynb` (corpus, queries y baselines) y `notebooks/hito2.ipynb` (recuperación densa e híbrida, verificador y su evaluación). Los scripts de `src/` hacen lo lento o lo que se hace una sola vez (descargas, corpus, índice vectorial, generación de queries y afirmaciones); los notebooks cargan su resultado, lo explican y lo analizan.

---

## 2. Cómo funciona el sistema

```mermaid
flowchart LR
    A["Afirmación<br/>(inglés o español)"] --> B["BM25<br/>lemas de spaCy"]
    A --> E["e5 multilingüe<br/>+ Chroma"]
    A --> I["Idioma<br/>(langdetect)"]
    B --> F["Fusión RRF"]
    E --> F
    F --> P["5 fragmentos<br/>máx. 2 por documento"]
    P --> L["LLM qwen3:8b<br/>pruebas numeradas [1]-[5]"]
    I --> L
    L --> J["JSON: frase de prueba,<br/>veredicto, explicación, citas"]
    J --> R{"¿verdadero o falso<br/>con frase de prueba?"}
    R -- sí --> V["Veredicto + explicación<br/>+ prueba + fuentes citadas"]
    R -- no --> S["Sin información<br/>(frase fija)"]
```

Paso a paso:

| Paso | Qué hace | Por qué | Dónde (sección de `hito2.ipynb`) |
|---|---|---|---|
| 1. Búsqueda léxica | **BM25** (`bm25s`, Lucene, k1 = 1,5, b = 0,75) sobre los lemas de spaCy, con el título del documento delante de cada fragmento | Acierta con nombres raros y exactos (*opuntii*) | §1.1 (y el Hito 1) |
| 2. Búsqueda densa | **`intfloat/multilingual-e5-base`**: un *embedding* por fragmento, guardado en **Chroma** con los datos para citar | Relaciona textos con palabras distintas y el mismo sentido (*islands of the blessed* / *Fortunate Isles*), y entiende afirmaciones en español | §1.2-1.4; el índice se crea con `src/indexa_vectores.py` |
| 3. Fusión | **Reciprocal Rank Fusion** (c = 60) de los fragmentos de los dos métodos | BM25 y e5 fallan en queries distintas; juntos colocan mejor el documento correcto (MRR 0,729 frente a 0,645) | §1.5-1.6 |
| 4. Pruebas | Los **5 mejores fragmentos**, como mucho 2 del mismo documento | Que las pruebas no salgan todas de un solo texto | §2.1 |
| 5. Idioma | `langdetect` decide si la afirmación está en español o en inglés | El LLM escribe la explicación en ese idioma | §2.1 |
| 6. Veredicto | **`qwen3:8b`** (servidor de la UC3M), temperatura 0. Debe copiar primero la frase de los fragmentos que prueba el dato y después dar el veredicto, una explicación y los números de los fragmentos citados, en JSON | Que el veredicto se apoye en una prueba concreta; el JSON permite evaluarlo automáticamente | §2.1-2.3 |
| 7. Regla final | Si dice *verdadero* o *falso* pero no copia ninguna frase de prueba, el veredicto pasa a *sin información* | El sistema solo afirma lo que puede citar | §2.3 |
| 8. Respuesta | Veredicto, explicación, frase de prueba y fuentes citadas (título, fuente, sección, URL, segundo exacto en los vídeos y el principio del fragmento). Si no hay información, una frase fija | Citar fuente y fragmento; no rellenar con lo que sabe el LLM | §2.1 |

**Ejemplos de respuesta** (reales, de las demostraciones del notebook con `qwen3:8b`; ojo: en la ejecución de la evaluación completa, `qwen3:8b` dio por *verdadera* la afirmación de Opus I, un fallo de generación analizado en la sección 4 del notebook):

```
Afirmación: Opus I, rey de los epeos, fue hijo de Poseidón y de Protogenia, hija de Deucalión.
Veredicto: FALSO
La afirmación es falsa porque el pasaje indica que Opus I fue hijo de Zeus y no de Poseidón.
Prueba: «Opus I, king of the Epeians and son of Zeus by Protogeneia, daughter of Deucalion.»

Fuentes:
  [1] Opus (mythology) (Wikipedia) https://en.wikipedia.org/wiki/Opus_(mythology)
      «In Greek mythology, Opus (Ancient Greek: Ὀπόεις) may refer to the following characters: Opus
      I, king of the Epeians and son of Zeus by Protogeneia, daughter of Deucalion. Opus was the
      father of Cambyse or Protogeneia who was carried off by Zeus to Mt. Maenalus in Arcadia where
      she bore…»
```

```
Afirmación: Aquiles solía practicar el tiro con arco en el bosque sagrado de Melantea con su compañero Calias.
Veredicto: SIN INFORMACIÓN
No he encontrado información en las fuentes para confirmar o desmentir esta afirmación.
```

La afirmación en español se busca tal cual en un corpus en inglés: e5 es multilingüe, y BM25 aprovecha los nombres propios. La prueba y las fuentes se muestran en inglés, que es el idioma del corpus.

**Cómo probarlo con una afirmación propia.** De momento el verificador vive en el notebook del Hito 2. Con el entorno instalado (sección 4), los datos y la base vectorial construidos (sección 6) y el `.env` con la clave de la UC3M, se ejecutan las secciones 1 y 2 de `notebooks/hito2.ipynb` y después, en una celda nueva:

```python
r = verificar("Thor es hijo de Loki", modelo='qwen3:8b', prompt_base=PROMPT_V2)
print(formatea(r))
```

Hay que pasar el modelo y el prompt finales a mano: los valores por defecto de `verificar` (`llama3.1:8b` y el primer prompt) son los de las primeras pruebas de la sección 2. Pasar el verificador a un módulo de `src/` con la configuración final está entre las mejoras pendientes (sección 14).

---

## 3. Estructura del repositorio

```
Fact-checking_system/
├── README.md
├── MILESTONE_1.md            # resumen de la entrega del Hito 1
├── MILESTONE_2.md            # resumen de la entrega del Hito 2
├── requirements.txt
├── .gitignore
├── .env                      # NO se sube: clave de la API del LLM de la UC3M
├── src/                      # todos los scripts del pipeline
│   ├── lista_wikipedia.py            # Wikipedia: lista de artículos por categorías
│   ├── descarga_wikipedia.py         #   descarga de los textos
│   ├── procesa_wikipedia.py          #   limpieza y filtros
│   ├── exporta_validacion_wikipedia.py  # limpieza de Wikipedia: conjunto de validación
│   ├── clasifica_wikipedia.py        #   clasificador con el LLM (también tiene la URL de la API y leer_clave)
│   ├── revisa_clasificacion.py       #   revisión de lo que quita el clasificador
│   ├── rescata_wikipedia.py          #   rescate con la regla y decisión final
│   ├── descarga_clasicos.py          # clásicos: descarga
│   ├── procesa_clasicos.py           #   división en documentos y limpieza
│   ├── descarga_whe.py               # World History Encyclopedia
│   ├── lista_youtube.py              # YouTube: vídeos candidatos
│   ├── descarga_youtube.py           #   subtítulos
│   ├── troceo.py                     # troceo en fragmentos
│   ├── actualiza_source_chunk.py     # reasigna el fragmento de origen de las queries si cambia el troceo
│   ├── construye_corpus.py           # junta las fuentes y trocea
│   ├── preprocesado.py               # preprocesado con spaCy
│   ├── diagnostico.py                # mediciones del corpus y del preprocesado (no cambia nada)
│   ├── genera_queries.py             # queries candidatas con el LLM
│   ├── exporta_revision.py           #   fichero para revisarlas
│   ├── crea_queries.py               #   conjunto final de queries
│   ├── indexa_vectores.py            # Hito 2: embeddings de los fragmentos en Chroma
│   ├── genera_afirmaciones.py        # Hito 2: afirmaciones candidatas con el LLM
│   └── crea_afirmaciones.py          #   traducción al español y conjunto final
├── data/
│   ├── youtube_seleccion.csv         # los 250 vídeos elegidos tras la revisión manual
│   ├── etiquetas_wikipedia.csv       # 255 artículos de Wikipedia etiquetados a mano (dentro/fuera)
│   ├── wikipedia_excluidos.csv       # los 692 artículos que quedan fuera, con el motivo
│   ├── queries.jsonl                 # las 84 queries de evaluación de la búsqueda
│   ├── revision_queries_t1.csv       # revisión manual de la tanda 1 de queries
│   ├── revision_queries_t2.csv       # revisión manual de la tanda 2 de queries
│   ├── afirmaciones.jsonl            # Hito 2: las 250 afirmaciones de evaluación del verificador
│   ├── revision_afirmaciones.csv     # Hito 2: revisión manual de las 208 candidatas
│   ├── traducciones_afirmaciones.csv # Hito 2: las 50 traducciones al español, revisadas
│   ├── raw/                          # NO se sube: descargas tal cual
│   └── processed/                    # NO se sube: corpus, fragmentos, tokens, base vectorial
│       ├── chroma/                   #   base de datos vectorial (colecciones fragmentos_e5 y fragmentos_bge)
│       └── respuestas_<modelo>.jsonl #   respuestas del verificador a las 250 afirmaciones
├── notebooks/
│   ├── hito1.ipynb                   # Hito 1: corpus, queries y baselines TF-IDF y BM25, ejecutado
│   └── hito2.ipynb                   # Hito 2: recuperación densa e híbrida, verificador y evaluación, ejecutado
└── referencia/                       # notebooks de la asignatura
    ├── Text_Vectorization_I.ipynb      # completado; base del Hito 1
    ├── Text_Vectorization_II.ipynb
    ├── Using_spaCy_preprocessing.ipynb
    └── imdb_lemmas_clean.txt
```

**El texto descargado no está en el repositorio** (`data/raw/` y `data/processed/` están en el `.gitignore`), por derechos de autor y por tamaño. Se regenera con los scripts (sección 6). Tampoco se suben la base vectorial ni las respuestas del verificador, que contienen trozos del corpus. Sí se suben los ficheros pequeños que son fruto de decisiones manuales y que hacen el trabajo reproducible: la selección de vídeos, las etiquetas y la lista de excluidos de Wikipedia, las queries, las afirmaciones y sus tablas de revisión.

Dentro del grupo, para no repetir las descargas (que tardan horas), `data/raw` y `data/processed` se pueden compartir en privado como un zip.

---

## 4. Instalación

Desarrollado en **Ubuntu (WSL2)** con **Python 3.10** y VS Code, en un portátil con una **NVIDIA RTX 4050** (6 GB).

```bash
git clone https://github.com/ruben-diaz-2004/Fact-checking_system.git
cd Fact-checking_system

python3 -m venv .venv
source .venv/bin/activate          # hay que activarlo en cada terminal nueva

pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

Librerías principales:

| Para qué | Librerías |
|---|---|
| Descargas | `requests`, `beautifulsoup4`, `lxml`, `yt-dlp` |
| Preprocesado | `spacy`, `contractions`, `nltk` (solo para el *stemming* que se prueba en el Hito 1) |
| Recuperación léxica | `gensim` (TF-IDF), `bm25s` (BM25) |
| Recuperación densa (Hito 2) | `sentence-transformers` (instala `torch`), `chromadb` |
| Generación (Hito 2) | `requests` (API de la UC3M), `langdetect` (idioma de la afirmación) |
| Análisis | `numpy`, `pandas`, `matplotlib`, `seaborn`, `tqdm`, `ipykernel` |

**GPU.** Los modelos de *embeddings* funcionan en CPU, pero indexar los 19.792 fragmentos es mucho más rápido en GPU: `indexa_vectores.py` usa CUDA si la hay, en media precisión (fp16). Para comprobar que `torch` ve la GPU: `python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"`. Los modelos (`intfloat/multilingual-e5-base`, unos 1,1 GB, y `BAAI/bge-small-en-v1.5`, unos 130 MB) se descargan de Hugging Face la primera vez que se usan.

**Clave del LLM de la UC3M.** Hace falta para todo lo que llama al LLM: generar queries y afirmaciones, clasificar los artículos de Wikipedia y, en el Hito 2, el propio verificador (el notebook la lee en la sección 2). Crea un fichero `.env` en la raíz con:

```
UC3M_LLM_KEY=sk-...
```

La clave es la del enunciado del proyecto. El `.env` está en el `.gitignore`: **nunca se sube**, porque el repositorio es público. El servidor (`https://yiyuan.tsc.uc3m.es/api/generate`) usa un certificado que no se puede verificar, así que las peticiones van con `verify=False`. Modelos disponibles: `llama3.1:8b`, `qwen3:8b` y `gemma3:4b`.

**Para usar el entorno en los notebooks**: abrir la carpeta desde WSL (`code .`), instalar las extensiones Python y Jupyter en WSL y elegir el kernel `.venv` con *Select Kernel → Python Environments*. Si al reiniciar el kernel se queda colgado (pasa a veces con los modelos cargados en la GPU), *Developer: Reload Window* en VS Code o `pkill -f ipykernel` lo arreglan.

**Versiones.** `requirements.txt` fija las versiones del entorno con el que se ejecutaron los notebooks.

---

## 5. El corpus

Corpus en **inglés**, de cuatro fuentes. Cada documento es una unidad con sentido propio: un artículo, un libro de la *Ilíada*, una fábula de Ovidio, un poema de la Edda, un capítulo, un vídeo.

| Fuente | Tipo de fuente | Documentos | Palabras | Fragmentos | % fragmentos |
|---|---|---|---|---|---|
| Wikipedia | enciclopédica | 4.231 | 2,67 M | 12.723 | 64,3 % |
| Textos clásicos | primaria (Bulfinch: divulgativa) | 365 | 733 k | 3.383 | 17,1 % |
| YouTube (transcripciones) | divulgativa (experta o popular) | 233 | 535 k | 2.258 | 11,4 % |
| World History Encyclopedia | divulgativa | 206 | 319 k | 1.428 | 7,2 % |
| **Total** | | **5.035** | **≈ 4,26 M** | **19.792** | |

Fragmentos por tipo de fuente: 12.723 enciclopédicos, 4.218 divulgativos y 2.851 primarios. Las mitologías no están repartidas por igual: la griega domina en las fuentes escritas, la nórdica tiene poca presencia en los clásicos (solo las dos *Eddas*) y en Wikipedia, y en YouTube es la mayoritaria. El detalle, con gráficas, está en la sección 1 de `notebooks/hito1.ipynb`.

### 5.1. Wikipedia

- **Selección**: recorrido en anchura del árbol de categorías desde `Category:Greek mythology`, `Category:Roman mythology` y `Category:Norse mythology`, hasta **profundidad 3**, con la API de MediaWiki (`list=categorymembers`).
- Se excluyen las subcategorías de cultura popular, arte, geografía, arqueología, "por región", etc., y los artículos cuyo título indica una obra moderna (cómic, película, cuadro…). De 6.839 artículos encontrados quedan **6.701**, todos descargados.
- **Descarga**: texto plano completo (`prop=extracts`, `explaintext`) con las secciones marcadas como `== Sección ==`, más la URL y el número de revisión (`revid`), para saber exactamente qué versión se usó.
- **Limpieza de los artículos fuera de tema.** Por las categorías entra mucho ruido: películas, óperas, cuadros, asteroides, barcos y personas históricas que solo llevan un nombre mitológico. El criterio que se fijó es estricto: **dentro quedan los mitos** (personajes, historias, lugares y culto) **y los textos antiguos**; fuera, las obras modernas, lo que solo lleva un nombre mitológico, las personas históricas, el folklore posterior y otras mitologías. Se aplica en tres pasos:
  1. **Clasificador con un LLM** (`clasifica_wikipedia.py`, `llama3.1:8b` de la UC3M), que lee el título y la introducción de cada artículo.
  2. **Rescate con una regla** (`rescata_wikipedia.py`): vuelven a entrar los artículos que el LLM quitó si su primera frase dice *Greek / Roman / Norse… mythology / religion / legend*. Se probó también un rescate con una segunda pregunta al LLM, pero devolvía más de la mitad del ruido y **se descartó** (resultado negativo, documentado en el script y en el notebook).
  3. **Revisión manual**: 255 artículos etiquetados a mano (`data/etiquetas_wikipedia.csv`), que mandan sobre lo anterior. Se etiquetaron en cuatro conjuntos: *validación* (100 al azar, para medir), *largos* y *azar* (artículos que quitaba el clasificador) y *regla* (los que rescata la regla).

  Sobre los 100 artículos de validación, la decisión final acierta en el **96 %**: quita 22 de los 24 artículos de ruido y solo pierde 2 de los 76 buenos. Quedan fuera **692 artículos** (579 por el clasificador y 113 por la revisión manual), listados con su motivo en `data/wikipedia_excluidos.csv`.
- **Filtros finales** (`procesa_wikipedia.py`, que lee `wikipedia_excluidos.csv`):
  - se quitan las secciones de relleno (*References*, *Notes*, *See also*, *External links*, *Bibliography*…) y las de cultura popular (*In popular culture*, *Film*, *Comics*, *Television*…), con sus subsecciones;
  - se descartan los artículos excluidos, los de título de cultura popular, las listas y las desambiguaciones que no son de mitología, los artículos cuyo primer párrafo no habla de mitos, dioses, héroes, leyendas o tragedias, los de otras mitologías que no mencionan las nuestras y los de menos de 50 palabras.

  | Paso | Se quitan | Quedan |
  |---|---|---|
  | Encontrados en las categorías | | 6.839 |
  | Título de obra moderna (al listar) | 138 | 6.701 |
  | Fuera de tema (LLM + regla + revisión) | 692 | 6.009 |
  | Título de cultura popular | 1 | 6.008 |
  | Listas y desambiguaciones | 49 | 5.959 |
  | El primer párrafo no habla de mitos | 1.345 | 4.614 |
  | Otra mitología | 44 | 4.570 |
  | Menos de 50 palabras | 339 | **4.231** |

  Lo descartado por `procesa_wikipedia.py` y el motivo quedan en `data/raw/wikipedia/descartados_procesado.csv`.

### 5.2. Textos clásicos (fuentes primarias)

| Obra | Traducción | Origen | Documento = |
|---|---|---|---|
| Homero, *Ilíada* | Butler (prosa) | Gutenberg 2199 | un libro |
| Homero, *Odisea* | Butler (prosa) | Gutenberg 1727 | un libro |
| Hesíodo e himnos homéricos | Evelyn-White | Gutenberg 348 | una obra o un himno |
| Ovidio, *Metamorfosis* I–VII y VIII–XV | Riley | Gutenberg 21765 y 26073 | una fábula |
| *Edda poética* | Bellows | Gutenberg 73533 | un poema |
| *Edda en prosa* | — | Gutenberg 18947 | un capítulo o relato |
| Apolodoro, *Biblioteca* y *Epítome* | Frazer | Perseus (XML TEI) | un capítulo |
| Bulfinch, *The Age of Fable* (caps. I–XXVI y XXXI–XXXIII) | — | Gutenberg 3327 | un capítulo (**divulgativa**) |

`procesa_clasicos.py` corta cada libro en documentos y quita el material de los traductores: notas al pie, introducciones, epílogos y notas de transcripción. Las lagunas del texto se marcan como `[...]`. De Hesíodo se excluyen los fragmentos menores (*Epigramas*, *Margites*, *Batracomiomaquia*…).

**Ojo:** las traducciones de Butler, Riley y Bulfinch usan los **nombres romanos** (*Jove*, *Juno*, *Minerva*) incluso para los mitos griegos.

### 5.3. World History Encyclopedia (WHE)

- WHE no tiene categorías utilizables, así que se parte del índice del sitio (`sitemap.txt`):
  - **Definiciones** (páginas tipo `/Zeus/`): entran si su nombre coincide con el título de un artículo de nuestra lista de Wikipedia, salvo una lista de excepciones revisada a mano.
  - **Artículos** (`/article/…`): entran si su título contiene palabras de nuestras mitologías (comparando palabras completas) y ninguna de la lista de descarte. Las listas se ajustaron revisando a mano todos los candidatos.
- Se descarga la versión en Markdown de cada página (añadiendo `.md` a la URL), a **una petición por segundo** como pide el sitio.
- Se cortan la revisión editorial, la bibliografía y los bloques de anuncios. Resultado: **206 documentos**.

### 5.4. YouTube (transcripciones)

- **12 canales**, cada uno con su nivel:
  - **Experta**: Jackson Crawford, Religion for Breakfast, Crash Course (*World Mythology*), TED-Ed, World History Encyclopedia, Gresham College, History Hit, Arith Härger.
  - **Popular**: Overly Sarcastic Productions, Mythology & Fiction Explained, Tiny Epics, Extra History (*Extra Mythology*).
- `lista_youtube.py` lista todos los vídeos de cada canal con `yt-dlp`, sin descargarlos, y filtra por título (vocabulario de cada mitología; las palabras ambiguas como *Mars* o *Rome* exigen además una palabra general de mito), por duración (3–60 min) y por un máximo de 30 por canal.
- **Revisión manual** de los candidatos: se quitaron 56 vídeos y se añadieron 30. El resultado son **250 vídeos** (151 expertos y 99 populares), en `data/youtube_seleccion.csv`, que sí se sube.
- `descarga_youtube.py` descarga **solo los subtítulos** en inglés: los manuales si existen y, si no, los automáticos. Se pudieron descargar **233** (137 manuales y 96 automáticos); 140 de nivel experto (369 k palabras) y 93 popular (166 k palabras).
- Dos canales de mitología nórdica, Jackson Crawford y Arith Härger, aportan casi la mitad de los fragmentos de YouTube: el tope de 30 vídeos por canal limita el número de vídeos, no su duración.
- El texto se divide en bloques de 30 segundos marcados como `== t=125 ==`, para poder citar el minuto exacto.
- **Hay que ejecutarlo en un ordenador personal**: YouTube bloquea las IP de servidores en la nube.

### 5.5. Troceo en fragmentos (`troceo.py`)

El **fragmento** es la unidad que se indexa y se recupera. Se trocea porque los documentos son muy desiguales (de unas decenas de palabras a decenas de miles), porque la prueba que se cite tiene que ser corta y porque los modelos de *embeddings* del Hito 2 tienen un límite de longitud.

- Unas **280 palabras** por fragmento, con un **15 % de solape** entre fragmentos consecutivos.
- Se respetan las frases (solo se parten las de más de 280 palabras, como versos sin puntuación) y las secciones: se intenta empezar fragmento nuevo al cambiar de sección, y al cambiar de sección no hay solape.
- Ningún fragmento pasa de 1,4 veces el objetivo; si el último queda muy corto, se une al anterior.
- En YouTube, las marcas de tiempo de los bloques de 30 segundos **no son secciones**: no cortan el fragmento ni quitan el solape, y solo sirven para que cada fragmento guarde el segundo en que empieza (`segundo`). Como los subtítulos automáticos no tienen puntuación, en los vídeos las frases de más de 42 palabras se parten en trozos de ese tamaño para que el solape funcione.

Resultado: 19.792 fragmentos, de unas 238 palabras de media. Clásicos, WHE y YouTube se acercan al objetivo (264, 252 y 266 palabras de media), y solapan el 95 %, el 66 % y el 100 % de sus pares de fragmentos seguidos (en WHE menos, porque se empieza fragmento nuevo en cada sección); en Wikipedia hay muchos fragmentos cortos (artículos y secciones cortas). En una primera versión, los bloques de 30 segundos de YouTube contaban como secciones y los fragmentos de vídeo salían de 140 a 220 palabras y casi sin solape (2.740 fragmentos); se corrigió antes de entregar el Hito 1 para fijar la unidad de indexación, sin cambiar ningún fragmento de las otras fuentes. Si se vuelve a cambiar el troceo, `actualiza_source_chunk.py` reasigna el `source_chunk` de las queries (sección 6).

---

## 6. Cómo se construye todo, paso a paso

### Hito 1

Todos los comandos se ejecutan **desde la carpeta raíz del repositorio y con el entorno activado**. Las descargas se pueden interrumpir con Ctrl+C y retomar: lo ya descargado no se repite.

```bash
# 1. Wikipedia
python src/lista_wikipedia.py --contacto tu_correo@ejemplo.com     # lista de artículos (--profundidad 3 por defecto)
python src/descarga_wikipedia.py --contacto tu_correo@ejemplo.com  # texto de los 6.701 artículos
python src/procesa_wikipedia.py                                    # limpieza y filtros -> 4.231
# (usa data/wikipedia_excluidos.csv, que ya está en el repositorio)

# 2. Textos clásicos
python src/descarga_clasicos.py
python src/procesa_clasicos.py

# 3. World History Encyclopedia
python src/descarga_whe.py --solo-lista    # opcional: ver solo los candidatos
python src/descarga_whe.py

# 4. YouTube (en un ordenador personal)
python src/descarga_youtube.py             # usa data/youtube_seleccion.csv (~6 s por vídeo)
# lista_youtube.py solo hace falta para rehacer la selección de vídeos desde cero

# 5. Corpus y fragmentos
python src/construye_corpus.py
# (solo si se cambia el troceo y ya había queries: antes de construir, copiar el chunks.jsonl
#  anterior a data/processed/chunks_antes.jsonl, y después ejecutar
#  python src/actualiza_source_chunk.py y python src/crea_queries.py)

# 6. Preprocesado con spaCy (~3-4 min con 2 procesos)
python src/preprocesado.py --procesos 2
# prueba rápida con 500 fragmentos al azar: python src/preprocesado.py --muestra 500

# 7. Hito 1
# abrir notebooks/hito1.ipynb y ejecutarlo entero (Restart + Run All, unos minutos)
```

`--contacto` es obligatorio para Wikipedia: va en el *User-Agent* de las peticiones, como pide su política de uso.

**Limpieza de Wikipedia** (ya hecha: su resultado es `data/wikipedia_excluidos.csv`; solo hace falta para rehacerla, y requiere el `.env`). Se parte de un `wikipedia.jsonl` procesado **sin** la lista de excluidos:

```bash
python src/exporta_validacion_wikipedia.py       # 100 artículos para etiquetar a mano -> data/etiquetas_wikipedia.csv
python src/clasifica_wikipedia.py --validacion   # mide el clasificador con esos 100
python src/clasifica_wikipedia.py --hilos 4      # clasifica todos los artículos (unas 4.900 llamadas)
python src/revisa_clasificacion.py               # qué quita, para revisarlo a mano
python src/rescata_wikipedia.py                  # regla + etiquetas manuales -> data/wikipedia_excluidos.csv
python src/procesa_wikipedia.py                  # vuelve a filtrar, ya con los excluidos
```

`rescata_wikipedia.py` escribe además `data/processed/clasificacion_final_wikipedia.csv`, que el notebook del Hito 1 usa para medir el clasificador (en su sección 1.5).

**Queries de evaluación** (ya están en el repositorio; solo hace falta para rehacerlas):

```bash
python src/genera_queries.py --tanda 1           # candidatas con el LLM (requiere .env)
python src/exporta_revision.py --tanda 1         # cada query junto a su fragmento, para revisar
# ... revisión manual -> data/revision_queries_t1.csv ...
python src/crea_queries.py                       # junta las tablas de revisión -> data/queries.jsonl
```

### Hito 2

```bash
# 8. Base de datos vectorial (con GPU, unos minutos por modelo)
python src/indexa_vectores.py --modelo e5 --muestra 500    # prueba rápida (colección aparte, fragmentos_e5_muestra)
python src/indexa_vectores.py --modelo e5                  # los 19.792 fragmentos -> colección fragmentos_e5
python src/indexa_vectores.py --modelo bge                 # solo para la comparación -> fragmentos_bge

# 9. Notebook del Hito 2 (requiere el .env)
# abrir notebooks/hito2.ipynb y ejecutarlo entero (Restart + Run All)
```

`indexa_vectores.py` rehace la colección desde cero cada vez, y al empezar dice cuántos fragmentos no caben enteros en el modelo (más de 512 *tokens*): el 5,7 % con e5 y el 2,9 % con bge.

**La primera ejecución del notebook del Hito 2 tarda.** La sección 3.2 pasa las 250 afirmaciones por el sistema con dos LLM: unas 500 llamadas al servidor de la UC3M, unos 10 minutos con `llama3.1:8b` y unos 48 con `qwen3:8b` (depende de lo cargado que esté el servidor). Cada respuesta se guarda según llega en `data/processed/respuestas_<modelo>.jsonl`: si se corta, se vuelve a ejecutar la celda y sigue donde iba, y las siguientes ejecuciones cargan lo guardado en segundos. Si el servidor no responde, esa afirmación se vuelve a pedir la próxima vez; si responde con un JSON roto, se guarda como fallo del modelo. Para no repetir las llamadas, los archivos de respuestas se pueden copiar de un compañero.

**Afirmaciones de evaluación** (ya están en el repositorio; solo hace falta para rehacerlas):

```bash
python src/genera_afirmaciones.py              # 208 candidatas con llama3.1:8b (requiere .env)
# ... revisión manual -> data/revision_afirmaciones.csv (decision, motivo, afirmacion_final) ...
python src/crea_afirmaciones.py --traducir     # la primera vez: traduce 50 al español con el LLM
# ... revisión manual de data/traducciones_afirmaciones.csv ...
python src/crea_afirmaciones.py                # conjunto final -> data/afirmaciones.jsonl
```

Para no perder la revisión hecha a mano, `genera_afirmaciones.py` no sobrescribe `data/revision_afirmaciones.csv` ni `crea_afirmaciones.py` sobrescribe `data/traducciones_afirmaciones.csv` si ya existen: para rehacerlos hay que borrarlos antes.

### Qué produce cada script

| Script | Entrada | Salida |
|---|---|---|
| `lista_wikipedia.py` | API de Wikipedia | `data/raw/wikipedia/lista_articulos.csv`, `descartados.csv` |
| `descarga_wikipedia.py` | `lista_articulos.csv` | `data/raw/wikipedia/articulos.jsonl` |
| `procesa_wikipedia.py` | `articulos.jsonl`, `data/wikipedia_excluidos.csv` | `data/processed/wikipedia.jsonl`, `data/raw/wikipedia/descartados_procesado.csv` |
| `exporta_validacion_wikipedia.py` | `corpus.jsonl`, `lista_articulos.csv` | `data/processed/validacion_wikipedia.md` |
| `clasifica_wikipedia.py` | `wikipedia.jsonl` + LLM | `data/processed/clasificacion_wikipedia.csv` |
| `revisa_clasificacion.py` | clasificación + corpus + queries | `data/processed/revision_clasificacion.md` |
| `rescata_wikipedia.py` | clasificación, `articulos.jsonl`, `etiquetas_wikipedia.csv` | `data/wikipedia_excluidos.csv`, `data/processed/clasificacion_final_wikipedia.csv`, `revision_regla.md` |
| `descarga_clasicos.py` | Gutenberg y Perseus | `data/raw/clasicos/` |
| `procesa_clasicos.py` | `data/raw/clasicos/` | `data/processed/clasicos.jsonl` |
| `descarga_whe.py` | sitemap de WHE | `data/raw/whe/`, `data/processed/whe.jsonl` |
| `lista_youtube.py` | canales (yt-dlp) | `data/raw/youtube/candidatos.csv`, `todos.csv` |
| `descarga_youtube.py` | `data/youtube_seleccion.csv` | `data/raw/youtube/subs/`, `data/processed/youtube.jsonl` |
| `construye_corpus.py` | los 4 `.jsonl` de las fuentes | `data/processed/corpus.jsonl`, `chunks.jsonl` |
| `preprocesado.py` | `chunks.jsonl` | `data/processed/chunks_tokens.jsonl` |
| `diagnostico.py` | corpus, fragmentos y tokens | resumen por pantalla (no cambia nada) |
| `genera_queries.py` | `chunks.jsonl` + LLM | `data/processed/queries_candidatas_t{N}.jsonl` |
| `exporta_revision.py` | candidatas + `chunks.jsonl` | `data/processed/revision_queries_t{N}.md` |
| `crea_queries.py` | `data/revision_queries_t*.csv` | `data/queries.jsonl` |
| `actualiza_source_chunk.py` | `chunks_antes.jsonl`, `chunks.jsonl`, `data/revision_queries_t*.csv` | `data/revision_queries_t*.csv` (columna `source_chunk`) |
| `indexa_vectores.py` | `chunks.jsonl` | `data/processed/chroma/` (colección `fragmentos_e5` o `fragmentos_bge`) |
| `genera_afirmaciones.py` | `data/queries.jsonl`, `chunks.jsonl` + LLM | `data/processed/afirmaciones_candidatas.jsonl`, `revision_afirmaciones.md`; `data/revision_afirmaciones.csv` (si no existe) |
| `crea_afirmaciones.py` | `data/revision_afirmaciones.csv`, `data/traducciones_afirmaciones.csv` (+ LLM con `--traducir`) | `data/traducciones_afirmaciones.csv` (si no existe), `data/afirmaciones.jsonl` |

**Qué necesita el notebook del Hito 1**: `data/processed/` (`corpus.jsonl`, `chunks.jsonl`, `chunks_tokens.jsonl`, `clasificacion_final_wikipedia.csv`), los tres CSV de `data/raw/wikipedia/` y los ficheros de `data/` que están en el repositorio.

**Qué necesita el notebook del Hito 2**: de `data/processed/`, `chunks.jsonl`, `chunks_tokens.jsonl` y la base vectorial `chroma/` con las dos colecciones; de `data/`, `queries.jsonl`, `afirmaciones.jsonl` y `revision_afirmaciones.csv` (están en el repositorio); el `.env`; y, para no repetir las 500 llamadas al LLM, `data/processed/respuestas_<modelo>.jsonl` (si no están, el notebook las crea).

---

## 7. Formato de los datos

**Documento** (`data/processed/corpus.jsonl`, uno por línea):

| Campo | Descripción |
|---|---|
| `doc_id` | Identificador único: `wiki_{pageid}`, `yt_{video_id}`, `whe_{nnn}`, `iliada_06`, `ovidio2_032`… |
| `fuente` | `wikipedia`, `clasicos`, `whe` o `youtube` |
| `titulo`, `obra`, `autor`, `url` | Para mostrar y citar |
| `tipo_fuente` | `primaria`, `enciclopedica` o `divulgativa` |
| `nivel` | En YouTube: `experta` o `popular` |
| `mitologia` | `griega`, `romana` y/o `nordica` |
| `subtitulos` | En YouTube: `manuales` o `automaticos` |
| `revid` | En Wikipedia: revisión exacta del artículo |
| `texto` | Texto limpio, con las secciones marcadas `== Sección ==` |

**Fragmento** (`data/processed/chunks.jsonl`): `chunk_id` (`{doc_id}_cNN`), `doc_id`, `seccion`, `texto`, `n_palabras`, los campos del documento necesarios para filtrar y citar (`fuente`, `titulo`, `autor`, `tipo_fuente`, `nivel`, `mitologia`, `url`) y, en YouTube, `segundo`.

**Tokens** (`data/processed/chunks_tokens.jsonl`): `chunk_id`, `doc_id` y `tokens`, la lista de términos tras el preprocesado.

**Query** (`data/queries.jsonl`), con el formato del enunciado más un campo (`fuente`):

```json
{"qid": "q002", "query": "What is the origin of the name \"Opuntii\" in ancient Greek mythology?",
 "relevant_ids": ["wiki_24959971"], "source_chunk": "wiki_24959971_c01", "fuente": "wikipedia"}
```

**Etiquetas de Wikipedia** (`data/etiquetas_wikipedia.csv`): una fila por artículo etiquetado a mano, con `doc_id`, `titulo`, profundidad y rama de la categoría, `etiqueta` (`dentro` o `fuera`), si es dudoso, `motivo` y `conjunto` (`validacion`, `largos`, `azar` o `regla`).

**Excluidos de Wikipedia** (`data/wikipedia_excluidos.csv`): `doc_id`, `titulo`, `decidido_por` (`clasificador (LLM)` o `revisión manual`), `motivo` y `palabras`.

**Base de datos vectorial** (`data/processed/chroma/`, Chroma con índice HNSW y distancia coseno). Una colección por modelo (`fragmentos_e5`, `fragmentos_bge`), con un registro por fragmento:

| Campo | Contenido |
|---|---|
| `id` | El `chunk_id` del fragmento |
| `embedding` | Vector normalizado de `"{título}. {texto}"`, con el prefijo del modelo (`passage: ` en e5) |
| `document` | El texto del fragmento (sin el título), que es lo que se le pasa al LLM |
| `metadata` | `doc_id`, `fuente`, `titulo`, `tipo_fuente`, `nivel`, `seccion`, `url` y `segundo` (vacíos como `""`, porque Chroma no admite nulos) |

La colección guarda además el nombre del modelo y su prefijo de consulta.

**Afirmación de evaluación** (`data/afirmaciones.jsonl`):

```json
{"aid": "a001_es", "afirmacion": "Opus I, rey de los epeos, fue hijo de Zeus y de Protogenia, hija de Deucalión.",
 "idioma": "es", "etiqueta": "verdadero", "origen": "fragmento", "qid": "q002",
 "relevant_ids": ["wiki_24959971"], "source_chunk": "wiki_24959971_c01", "fuente": "wikipedia"}
```

`etiqueta` es el veredicto correcto (`verdadero`, `falso` o `sin_informacion`); `origen`, de dónde sale (`fragmento` para las verdaderas y falsas, `otra_mitologia` o `inventada` para las sin información); `qid`, `relevant_ids`, `source_chunk` y `fuente`, la query del Hito 1 y el fragmento del que sale (vacíos en las sin información). Las traducciones llevan el `aid` de su original con `_es`.

**Revisión de las afirmaciones** (`data/revision_afirmaciones.csv`): una fila por candidata, con `aid`, `etiqueta`, `origen`, `qid`, `relevant_id`, `source_chunk`, `fuente`, `titulo`, `nota` (qué cambió el LLM o qué inventó), `afirmacion` (la del LLM), `decision` (`mantener`, `editar` o `descartar`), `motivo` y `afirmacion_final`.

**Traducciones** (`data/traducciones_afirmaciones.csv`): `aid`, `etiqueta`, `afirmacion_en` y `afirmacion_es` (ya revisada).

**Respuestas del verificador** (`data/processed/respuestas_<modelo>.jsonl`, una por afirmación): `aid`, `modelo`, `veredicto` (el final) y `veredicto_llm` (el del LLM, antes de la regla), `error_llm` (el servidor no respondió), `idioma_detectado`, `explicacion`, `prueba` y `prueba_literal` (si la frase está tal cual en los fragmentos), `citas` (números de 1 a 5), `chunks_recuperados`, `docs_recuperados`, `docs_citados`, `t_busqueda` y `t_llm` (segundos).

---

## 8. Preprocesado

`src/preprocesado.py` sigue la función `prepare_data` del notebook *Text Vectorization I*:

1. Se quitan las URLs y se expanden las contracciones (*I'll* → *I will*).
2. spaCy `en_core_web_sm` con `nlp.pipe`, sin parser ni NER.
3. Se quedan los **lemas en minúsculas** de los tokens alfabéticos de categoría **NOUN, VERB, ADJ o PROPN** que no son stopwords: las de spaCy y unas pocas del dominio (*video*, *channel*, *subscribe*, *patreon*, *chapter*, *book*, *footnote*, *translation*…).

Dos cambios pensados para los nombres propios:

- Se quitan **tildes y diéresis** (*Jörmungandr* → *jormungandr*), porque cada fuente lo escribe de una manera.
- Al texto de cada fragmento se le pone delante el **título de su documento**, porque muchos fragmentos de un artículo no repiten el nombre del personaje.

Las queries (y en el Hito 2, las afirmaciones) pasan por **la misma función** (`from preprocesado import preparar`), sin el título.

El resto del preprocesado (N-gramas con `Phrases`, diccionario, filtrado por frecuencia documental con `filter_extremes` y normalización de las palabras) se hace en el notebook, porque es rápido y se eligió comparando variantes (sección 10).

---

## 9. Queries de evaluación

**Evaluación *known-item***: cada query describe un fragmento concreto, y el documento de ese fragmento es el único relevante. Es barata y automática, pero tiene tres limitaciones: si el sistema devuelve otro documento que también responde, cuenta como fallo (los resultados se quedan cortos); la query sale del texto y comparte sus palabras (favorece a los métodos léxicos); y las queries describen pasajes, no son afirmaciones como las que verificará el sistema.

**Generación** (`genera_queries.py`):
- LLM de pesos abiertos de la UC3M (**`llama3.1:8b`**, servidor `yiyuan.tsc.uc3m.es`), con *temperature* 0,3.
- Fragmentos al azar (semilla fija), de al menos 150 palabras, con **un número fijo por fuente** para que no salgan casi todos de Wikipedia, y nunca dos del mismo documento ni de documentos de tandas anteriores.
- Se pide la query que escribiría alguien que buscara ese fragmento (8–20 palabras), con sus propias palabras y como mucho un nombre propio.
- Dos tandas:
  - **Tanda 1**: 45 candidatas (15 de Wikipedia, 12 de clásicos, 10 de YouTube y 8 de WHE).
  - **Tanda 2**: 90 candidatas (30, 24, 20 y 16), con el prompt ajustado tras revisar la primera: pedir lo concreto del fragmento y no inventar nada. Además, el LLM indica en JSON si el fragmento es de mitología.

**Revisión manual de las 135 candidatas**, cada una leída junto a su fragmento. Las decisiones y sus motivos están en `data/revision_queries_t1.csv` y `data/revision_queries_t2.csv`:

| | Mantener | Reescribir | Descartar | Total |
|---|---|---|---|---|
| Tanda 1 | 21 | 9 | 15 | 45 |
| Tanda 2 | 43 | 11 | 36 | 90 |
| **Total** | **64** | **20** | **51** | **135** |

Motivos de descarte: query ambigua, porque el mismo episodio se cuenta en muchos documentos (22); documento fuera de tema o excluido al limpiar Wikipedia (19); copia el texto (3), demasiado genérica (3), error de contenido (2) y trivial (2). Motivos de reescritura: ambigua o mal enfocada (7), describía mal el fragmento o inventaba algo (7), copiaba el texto (3) y demasiado genérica (3). Cinco de los descartes son posteriores: su documento quedó fuera al limpiar Wikipedia. Otros seis salen de una segunda revisión al terminar el hito: q091, q109 y q131 copiaban el texto (solape 1,0) y q024, q030 y q117 eran demasiado genéricas. Las tres genéricas se detectaron porque fallaban con los dos métodos, así que quitarlas hace los resultados algo optimistas.

**Resultado**: 84 queries (28 de clásicos, 23 de Wikipedia, 21 de YouTube y 12 de WHE), 20 de ellas reescritas.

**Hallazgos de la revisión**:
- **Había ruido en Wikipedia**: aparecieron artículos que no son de nuestras mitologías (listas de personas, santos, una raza de oca, baladas…). Fue lo que llevó a la limpieza de la sección 5.1.
- **La marca de "no es mitología" del LLM no es fiable**: acertó 4 de los 6 fragmentos que marcó y se le escaparon 8.
- **El prompt de la tanda 2** dio queries más concretas, pero que copian más el texto: el solape medio con el fragmento pasó de 0,46 a 0,64. Esto favorece a los métodos léxicos.
- **Reescribir apenas bajó el solape** (0,52 antes y 0,51 después): la mayoría de las ediciones corregían errores o ambigüedades, no copias. Las reescritas son más largas (casi todas de 13 a 17 palabras, frente a una mediana de 10).

---

## 10. Hito 1: baseline de recuperación

Detalle en `notebooks/hito1.ipynb` y `MILESTONE_1.md`. Se indexan **fragmentos** y se evalúa por **documento** (cada documento puntúa con su mejor fragmento), con Recall@5, @10, @50 y @100 y MRR@10, e intervalos *bootstrap* del 95 % (2.000 remuestreos de las 84 queries).

- **Preprocesado elegido** entre 12 variantes: lemas de spaCy con el título delante, sin N-gramas, sin filtro por frecuencia documental y sin *stemming* (sube Recall@10 pero no el MRR, y la regla fijada de antemano exigía el MRR).
- **BM25** (`bm25s`, Lucene, k1 = 1,5, b = 0,75) es claramente mejor que TF-IDF solo en MRR: 0,645 frente a 0,558. Recall@10: 0,845 frente a 0,821.
- **Fallos**: los dos métodos fallan en 12 de las 84 queries (8 de los clásicos). La causa más frecuente es que gana otro documento del mismo tema; después, que la query usa otras palabras que el texto.

---

## 11. Hito 2: recuperación densa e híbrida

Detalle en las secciones 1.1 a 1.10 de `notebooks/hito2.ipynb` y en `MILESTONE_2.md`. Mismos fragmentos, queries y métricas que en el Hito 1.

- **Embeddings**: `intfloat/multilingual-e5-base` (768 dim., 512 *tokens*, con los prefijos `query: ` y `passage: `), elegido porque las afirmaciones pueden llegar en español y el corpus está en inglés; y `BAAI/bge-small-en-v1.5` (solo inglés) para comparar. Con 512 *tokens* se trunca el 5,7 % de los fragmentos con e5 y el 2,9 % con bge.
- **Base vectorial**: Chroma (HNSW, coseno), con los datos para citar. La búsqueda aproximada da prácticamente las mismas métricas que la exacta.
- **Híbrida**: *Reciprocal Rank Fusion* (c = 60, sin ajustar) de BM25 y e5. BM25 y e5 fallan en queries distintas.

| Variante | Recall@5 | Recall@10 | Recall@50 | Recall@100 | MRR |
|---|---|---|---|---|---|
| TF-IDF (baseline Hito 1) | 0,774 | 0,821 | 0,917 | 0,952 | 0,558 |
| BM25 (baseline Hito 1) | 0,810 | 0,845 | 0,952 | 0,976 | 0,645 |
| e5 + Chroma | 0,810 | 0,917 | 0,964 | 0,964 | 0,651 |
| bge + Chroma | 0,821 | 0,869 | 0,940 | 0,952 | 0,624 |
| **Híbrida BM25 + e5** | **0,845** | **0,917** | **0,976** | **0,976** | **0,729** |

La híbrida mejora a BM25 en MRR (+0,085 [0,041; 0,132]) y en Recall@10 (+0,071 [0,012; 0,131]). Con los documentos equivalentes anotados a mano en las queries que fallaban (`data/queries_equivalentes.jsonl`), BM25, e5 y la híbrida quedan casi igual en Recall@10 y la ventaja de e5 desaparece. **Decisión: búsqueda híbrida BM25 + e5.**

---

## 12. Hito 2: el verificador (generación)

Código y ejemplos en las secciones 2.1 a 2.3 de `notebooks/hito2.ipynb`; el esquema está en la sección 2 de este README.

- **Solo con las pruebas**: 5 fragmentos (como mucho 2 por documento), numerados, en el prompt. Para decir *falso* hace falta que un fragmento diga lo contrario; que un dato no aparezca es *sin información*.
- **Temperatura 0 y salida JSON** con `qwen3:8b` (modo de razonamiento desactivado). Las citas inexistentes se descartan y se cuentan.
- **Idioma**: el prompt va en inglés y la explicación en el idioma de la afirmación (`langdetect`).
- **Prompt final (`PROMPT_V2`)**: el LLM copia primero la frase de las pruebas (`evidence`) y después da el veredicto. Un primer prompt hacía que `llama3.1:8b` respondiera *falso* a lo que no podía comprobar. **Regla en el código: sin frase de prueba no hay veredicto**, y pasa a *sin información* (con una frase fija para el usuario).
- El prompt se ajustó con 5 afirmaciones que forman parte de las 250 de evaluación, sin conjunto de validación aparte.
- La regla del código exige que haya una frase de prueba, pero no que esté tal cual en los fragmentos: la prueba literal es solo el 71 % de las respuestas *verdadero* o *falso*, así que "solo con las pruebas" no está garantizado.

---

## 13. Hito 2: evaluación de la generación

Sección 3 del notebook (afirmaciones y modelos) y sección 4 (requisitos funcionales).

- **250 afirmaciones con veredicto conocido** (`data/afirmaciones.jsonl`): 102 verdaderas, 102 falsas (un dato cambiado) y 46 sin información; 200 en inglés y 50 en español. Las generó `llama3.1:8b` a partir de los fragmentos de las queries y se revisaron todas a mano (208 candidatas: 126 se mantienen, 74 se corrigen y 8 se descartan). Son 118 familias independientes, no 250.
- **Resultados** (`qwen3:8b`; IC 95 % entre corchetes):

| Requisito | Medida | `llama3.1:8b` | `qwen3:8b` |
|---|---|---|---|
| Veredicto | Acierto global | 0,672 | **0,824** [0,776; 0,868] |
| Veredicto | F1 macro | 0,664 | **0,812** |
| Abstención | *Sin información* cuando no la hay | 0,891 | 0,783 [0,652; 0,891] |
| Citas | Cita el documento de origen | 0,564 | **0,711** [0,647; 0,775] |
| Citas | Ninguna cita a un fragmento no recuperado | | 1,000 |
| Citas | Prueba literal en los fragmentos | 0,758 | 0,714 |
| Calidad (juez) | Fidelidad / relevancia, `llama3.1:8b` como juez | | 0,732 / 0,593 |
| Cobertura | Recall@5 del documento de origen | 0,824 | 0,824 |
| Tiempo | Segundos por afirmación | 2,7 | 11,4 (3,4 con el servidor libre) |

- **El juez coincide poco con la revisión a mano**: en 17 de 30 en fidelidad y 15 de 30 en relevancia. Es más estricto que nosotros, así que sus cifras son pesimistas.
- **Decisión: `qwen3:8b`.** Con el documento entre las pruebas acierta el 91 %; sin él, el 47 %. De sus 44 errores, 19 son de búsqueda y 25 de generación (sobre todo, no ver un dato cambiado secundario).
- **En español** el Recall@5 baja de 0,85 a 0,65 y el acierto de 0,86 a 0,70: es el punto más débil.
- **Limitaciones**: las afirmaciones parafrasean un solo fragmento, las generó uno de los modelos evaluados, algunas "sin información" aparecen de pasada en el corpus y los intervalos son anchos. Ejemplos de aciertos y fallos en la sección 4 del notebook y en `MILESTONE_2.md`.

---

## 14. Limitaciones conocidas y mejoras pendientes

**Del sistema (Hito 2):**

- **Afirmaciones en español**: la búsqueda es el punto débil. Idea: traducir la afirmación al inglés para buscar, o buscar con las dos versiones.
- **Datos secundarios**: `qwen3:8b` da por verdaderas falsas cuyo dato cambiado es secundario. Idea: comprobar cada dato por separado.
- ***Depende de la fuente***: cuarto veredicto previsto (Hito 3 o entrega final).
- **Equivalencias de nombres** (Zeus = Júpiter): sin tratamiento explícito.
- **No probado**: un *reranker*, el *stemming*, ajustar *c* de RRF y el número de fragmentos.
- **Verificador en un módulo de `src/`** con la configuración final.
- **Fragmentos largos**: el 5,7 % no cabe entero en e5 (no influye en la evaluación).
- **Nombres propios**: spaCy los lematiza mal (*Kronos* → *krono*); no se cambia para no modificar el preprocesado del Hito 1.

**Del corpus (Hito 1):**

- El filtro de tema de Wikipedia quita algunos artículos buenos (*Muspelheim*, *Ludi Romani*).
- Los subtítulos automáticos de YouTube no tienen mayúsculas ni puntuación y traen errores.
- Los clásicos usan nombres romanos (*Jove*), que un método léxico no relaciona con los griegos.
- La mitología nórdica pesa poco en clásicos y Wikipedia, y la romana casi no aparece en YouTube.

**De la evaluación:** con 84 queries y 250 afirmaciones los intervalos son anchos, las variantes se eligieron con los mismos datos con los que se evalúa y la evaluación *known-item* solo cuenta el documento de origen.

---

## 15. Licencias de las fuentes y de los modelos

**Fuentes del corpus:**

- **Wikipedia**: CC BY-SA. Se guarda la URL y la revisión de cada artículo.
- **Project Gutenberg**: dominio público en EE. UU.
- **Perseus Digital Library** (Apolodoro): según la licencia del repositorio `canonical-greekLit`.
- **World History Encyclopedia**: CC BY-NC-SA 4.0 (uso no comercial, con atribución).
- **YouTube**: los subtítulos pertenecen a sus autores. Solo se usan para este trabajo académico y **no se redistribuyen**.

Por todo ello, el texto descargado (y la base vectorial y las respuestas del verificador, que contienen trozos de él) no se sube al repositorio.

**Modelos** (todos de pesos abiertos, como pide el enunciado):

- *Embeddings*: `intfloat/multilingual-e5-base` y `BAAI/bge-small-en-v1.5`, ambos con licencia MIT, desde Hugging Face.
- LLM: `qwen3:8b` (Apache 2.0) y `llama3.1:8b` (Llama 3.1 Community License), servidos por la UC3M.

---

## 16. Uso de herramientas de IA generativa

- **LLM de la UC3M como parte del proyecto**:
  - `qwen3:8b` es el LLM del verificador; `llama3.1:8b` se evaluó como alternativa (secciones 12 y 13);
  - `llama3.1:8b` generó las queries candidatas de evaluación, todas revisadas a mano (sección 9);
  - `llama3.1:8b` generó las afirmaciones candidatas y sus traducciones al español, todas revisadas a mano (sección 13);
  - `llama3.1:8b` clasificó los artículos de Wikipedia como dentro o fuera de tema, validado con 100 artículos etiquetados a mano y corregido con 255 etiquetas manuales (sección 5.1). Un segundo uso como rescate se probó y se descartó por sus malos resultados.
- **Claude (Anthropic)**: asistencia en el diseño del pipeline y del verificador, la escritura de los scripts y de los notebooks, la propuesta de decisiones en la revisión de queries, de artículos de Wikipedia, de afirmaciones y de traducciones (comprobadas y confirmadas por el grupo), el análisis de los resultados y la redacción de la documentación. Todo el código se ejecutó y comprobó en local.
