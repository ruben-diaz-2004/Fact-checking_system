# El corpus y los conjuntos de evaluación

De dónde sale cada fuente, cómo se limpia y se trocea, qué formato tienen los datos y cómo se hicieron las queries. Para usar el sistema basta con el [README](../README.md).

## 1. El corpus

Corpus en **inglés**, de cuatro fuentes. Cada documento es una unidad con sentido propio: un artículo, un libro de la *Ilíada*, una fábula de Ovidio, un poema de la Edda, un capítulo, un vídeo.

| Fuente | Tipo de fuente | Documentos | Palabras | Fragmentos | % fragmentos |
|---|---|---|---|---|---|
| Wikipedia | enciclopédica | 4.231 | 2,67 M | 12.723 | 64,3 % |
| Textos clásicos | primaria (Bulfinch: divulgativa) | 365 | 733 k | 3.383 | 17,1 % |
| YouTube (transcripciones) | divulgativa (experta o popular) | 233 | 535 k | 2.258 | 11,4 % |
| World History Encyclopedia | divulgativa | 206 | 319 k | 1.428 | 7,2 % |
| **Total** | | **5.035** | **≈ 4,26 M** | **19.792** | |

Fragmentos por tipo de fuente: 12.723 enciclopédicos, 4.218 divulgativos y 2.851 primarios. Las mitologías no están repartidas por igual: la griega domina en las fuentes escritas, la nórdica tiene poca presencia en los clásicos (solo las dos *Eddas*) y en Wikipedia, y en YouTube es la mayoritaria. El detalle, con gráficas, está en la sección 1 de `../notebooks/hito1.ipynb`.

### 1.1. Wikipedia

- **Selección**: recorrido en anchura del árbol de categorías desde `Category:Greek mythology`, `Category:Roman mythology` y `Category:Norse mythology`, hasta **profundidad 3**, con la API de MediaWiki (`list=categorymembers`).
- Se excluyen las subcategorías de cultura popular, arte, geografía, arqueología, "por región", etc., y los artículos cuyo título indica una obra moderna (cómic, película, cuadro…). De 6.839 artículos encontrados quedan **6.701**, todos descargados.
- **Descarga**: texto plano completo (`prop=extracts`, `explaintext`) con las secciones marcadas como `== Sección ==`, más la URL y el número de revisión (`revid`), para saber exactamente qué versión se usó.
- **Limpieza de los artículos fuera de tema.** Por las categorías entra mucho ruido: películas, óperas, cuadros, asteroides, barcos y personas históricas que solo llevan un nombre mitológico. El criterio que se fijó es estricto: **dentro quedan los mitos** (personajes, historias, lugares y culto) **y los textos antiguos**; fuera, las obras modernas, lo que solo lleva un nombre mitológico, las personas históricas, el folklore posterior y otras mitologías. Se aplica en tres pasos:
  1. **Clasificador con un LLM** (`factcheck corpus filtra-wikipedia --clasifica`, `llama3.1:8b` de la UC3M), que lee el título y la introducción de cada artículo.
  2. **Rescate con una regla**: vuelven a entrar los artículos que el LLM quitó si su primera frase dice *Greek / Roman / Norse… mythology / religion / legend*. Se probó también un rescate con una segunda pregunta al LLM, pero devolvía más de la mitad del ruido y **se descartó** (resultado negativo, documentado en el notebook del Hito 1).
  3. **Revisión manual**: 255 artículos etiquetados a mano (`data/etiquetas_wikipedia.csv`), que mandan sobre lo anterior. Se etiquetaron en cuatro conjuntos: *validación* (100 al azar, para medir), *largos* y *azar* (artículos que quitaba el clasificador) y *regla* (los que rescata la regla).

  Sobre los 100 artículos de validación, la decisión final acierta en el **96 %**: quita 22 de los 24 artículos de ruido y solo pierde 2 de los 76 buenos. Quedan fuera **692 artículos** (579 por el clasificador y 113 por la revisión manual), listados con su motivo en `data/wikipedia_excluidos.csv`.
- **Filtros finales** (`corpus/wikipedia_limpieza.py`, que lee `wikipedia_excluidos.csv`):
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

  Lo descartado en estos filtros y el motivo quedan en `data/raw/wikipedia/descartados_procesado.csv`.

### 1.2. Textos clásicos (fuentes primarias)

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

`corpus/clasicos.py` corta cada libro en documentos y quita el material de los traductores: notas al pie, introducciones, epílogos y notas de transcripción. Las lagunas del texto se marcan como `[...]`. De Hesíodo se excluyen los fragmentos menores (*Epigramas*, *Margites*, *Batracomiomaquia*…).

**Ojo:** las traducciones de Butler, Riley y Bulfinch usan los **nombres romanos** (*Jove*, *Juno*, *Minerva*) incluso para los mitos griegos.

### 1.3. World History Encyclopedia (WHE)

- WHE no tiene categorías utilizables, así que se parte del índice del sitio (`sitemap.txt`):
  - **Definiciones** (páginas tipo `/Zeus/`): entran si su nombre coincide con el título de un artículo de nuestra lista de Wikipedia, salvo una lista de excepciones revisada a mano.
  - **Artículos** (`/article/…`): entran si su título contiene palabras de nuestras mitologías (comparando palabras completas) y ninguna de la lista de descarte. Las listas se ajustaron revisando a mano todos los candidatos.
- Se descarga la versión en Markdown de cada página (añadiendo `.md` a la URL), a **una petición por segundo** como pide el sitio. Desde diciembre de 2026 el sitio responde 403 a estas peticiones: las páginas ya descargadas están en `data/raw/whe/`.
- Se cortan la revisión editorial, la bibliografía y los bloques de anuncios. Resultado: **206 documentos**.

### 1.4. YouTube (transcripciones)

- **12 canales**, cada uno con su nivel:
  - **Experta**: Jackson Crawford, Religion for Breakfast, Crash Course (*World Mythology*), TED-Ed, World History Encyclopedia, Gresham College, History Hit, Arith Härger.
  - **Popular**: Overly Sarcastic Productions, Mythology & Fiction Explained, Tiny Epics, Extra History (*Extra Mythology*).
- `corpus/youtube_lista.py` lista todos los vídeos de cada canal con `yt-dlp`, sin descargarlos, y filtra por título (vocabulario de cada mitología; las palabras ambiguas como *Mars* o *Rome* exigen además una palabra general de mito), por duración (3–60 min) y por un máximo de 30 por canal.
- **Revisión manual** de los candidatos: se quitaron 56 vídeos y se añadieron 30. El resultado son **250 vídeos** (151 expertos y 99 populares), en `data/youtube_seleccion.csv`, que sí se sube.
- `corpus/youtube.py` descarga **solo los subtítulos** en inglés: los manuales si existen y, si no, los automáticos. Se pudieron descargar **233** (137 manuales y 96 automáticos); 140 de nivel experto (369 k palabras) y 93 popular (166 k palabras).
- Dos canales de mitología nórdica, Jackson Crawford y Arith Härger, aportan casi la mitad de los fragmentos de YouTube: el tope de 30 vídeos por canal limita el número de vídeos, no su duración.
- El texto se divide en bloques de 30 segundos marcados como `== t=125 ==`, para poder citar el minuto exacto.
- **Hay que ejecutarlo en un ordenador personal**: YouTube bloquea las IP de servidores en la nube.

### 1.5. Troceo en fragmentos (`corpus/troceo.py`)

El **fragmento** es la unidad que se indexa y se recupera. Se trocea porque los documentos son muy desiguales (de unas decenas de palabras a decenas de miles), porque la prueba que se cite tiene que ser corta y porque los modelos de *embeddings* tienen un límite de longitud.

- Unas **280 palabras** por fragmento, con un **15 % de solape** entre fragmentos consecutivos.
- Se respetan las frases (solo se parten las de más de 280 palabras, como versos sin puntuación) y las secciones: se intenta empezar fragmento nuevo al cambiar de sección, y al cambiar de sección no hay solape.
- Ningún fragmento pasa de 1,4 veces el objetivo; si el último queda muy corto, se une al anterior.
- En YouTube, las marcas de tiempo de los bloques de 30 segundos **no son secciones**: no cortan el fragmento ni quitan el solape, y solo sirven para que cada fragmento guarde el segundo en que empieza (`segundo`). Como los subtítulos automáticos no tienen puntuación, en los vídeos las frases de más de 42 palabras se parten en trozos de ese tamaño para que el solape funcione.

Resultado: 19.792 fragmentos, de unas 238 palabras de media. Clásicos, WHE y YouTube se acercan al objetivo (264, 252 y 266 palabras de media), y solapan el 95 %, el 66 % y el 100 % de sus pares de fragmentos seguidos (en WHE menos, porque se empieza fragmento nuevo en cada sección); en Wikipedia hay muchos fragmentos cortos (artículos y secciones cortas). En una primera versión, los bloques de 30 segundos de YouTube contaban como secciones y los fragmentos de vídeo salían de 140 a 220 palabras y casi sin solape (2.740 fragmentos); se corrigió antes de entregar el Hito 1 para fijar la unidad de indexación, sin cambiar ningún fragmento de las otras fuentes. Si se cambia el troceo, cambian los `chunk_id`: la evaluación de la recuperación sigue valiendo, porque es por documento, pero el campo `source_chunk` de las queries deja de ser fiable.

## 2. Formato de los datos

**Documento** (`data/processed/corpus.jsonl`, uno por línea):

| Campo | Descripción |
|---|---|
| `doc_id` | Identificador único: `wiki_{pageid}`, `yt_{video_id}`, `whe_{nnn}` (fijados en `data/whe_paginas.csv`), `iliada_06`, `ovidio2_032`… |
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

La colección guarda además el nombre del modelo.

**Afirmación de evaluación** (`data/afirmaciones.jsonl`):

```json
{"aid": "a001_es", "afirmacion": "Opus I, rey de los epeos, fue hijo de Zeus y de Protogenia, hija de Deucalión.",
 "idioma": "es", "etiqueta": "verdadero", "origen": "fragmento", "qid": "q002",
 "relevant_ids": ["wiki_24959971"], "source_chunk": "wiki_24959971_c01", "fuente": "wikipedia"}
```

`etiqueta` es el veredicto correcto (`verdadero`, `falso` o `sin_informacion`); `origen`, de dónde sale (`fragmento` para las verdaderas y falsas, `otra_mitologia` o `inventada` para las sin información); `qid`, `relevant_ids`, `source_chunk` y `fuente`, la query del Hito 1 y el fragmento del que sale (vacíos en las sin información). Las traducciones llevan el `aid` de su original con `_es`.

**Revisión de las afirmaciones** (`data/revision_afirmaciones.csv`): una fila por candidata, con `aid`, `etiqueta`, `origen`, `qid`, `relevant_id`, `source_chunk`, `fuente`, `titulo`, `nota` (qué cambió el LLM o qué inventó), `afirmacion` (la del LLM), `decision` (`mantener`, `editar` o `descartar`), `motivo` y `afirmacion_final`.

**Traducciones** (`data/traducciones_afirmaciones.csv`): `aid`, `etiqueta`, `afirmacion_en` y `afirmacion_es` (ya revisada).

**Respuestas del verificador** (`data/processed/respuestas/<nombre>.jsonl`, una por afirmación): `aid`, `modelo`, `veredicto` (el final) y `veredicto_llm` (el del LLM, antes de la regla), `idioma_detectado`, `explicacion`, `prueba` y `prueba_literal` (si la frase está tal cual en los fragmentos), `citas` (números de 1 a 5), `citas_invalidas` (citas a fragmentos que no existen, descartadas), `chunks_recuperados`, `docs_recuperados`, `docs_citados`, `t_busqueda` y `t_llm` (segundos). En `data/resultados/` está la versión que se sube, sin explicaciones ni pruebas porque contienen texto de las fuentes; las del Hito 2 (`respuestas_*.jsonl`) no tienen `citas_invalidas`, que entonces no se guardaba.

**Manifiesto** (`data/manifiesto_corpus.csv`): `doc_id`, `fuente`, `titulo`, `mitologia`, `url`, `revid` y `huella` (SHA-256 abreviado del texto) de cada documento. `factcheck corpus comprueba` dice qué documentos del corpus local no coinciden.

## 3. Preprocesado

`corpus/preprocesado.py`:

1. Se quitan las URLs y se expanden las contracciones (*I'll* → *I will*).
2. spaCy `en_core_web_sm` con `nlp.pipe`, sin parser ni NER.
3. Se quedan los **lemas en minúsculas** de los tokens alfabéticos de categoría **NOUN, VERB, ADJ o PROPN** que no son stopwords: las de spaCy y unas pocas del dominio (*video*, *channel*, *subscribe*, *patreon*, *chapter*, *book*, *footnote*, *translation*…).

Dos cambios pensados para los nombres propios:

- Se quitan **tildes y diéresis** (*Jörmungandr* → *jormungandr*), porque cada fuente lo escribe de una manera.
- Al texto de cada fragmento se le pone delante el **título de su documento**, porque muchos fragmentos de un artículo no repiten el nombre del personaje.

Las consultas pasan por **la misma función** (`preparar`), sin el título.

En el Hito 1 se probaron además N-gramas, filtros por frecuencia documental, normalización nórdica y *stemming*: ninguno mejoró el MRR (ver `notebooks/hito1.ipynb`).

## 4. Queries de evaluación

**Evaluación *known-item***: cada query describe un fragmento concreto, y el documento de ese fragmento es el único relevante. Es barata y automática, pero tiene tres limitaciones: si el sistema devuelve otro documento que también responde, cuenta como fallo (los resultados se quedan cortos); la query sale del texto y comparte sus palabras (favorece a los métodos léxicos); y las queries describen pasajes, no son afirmaciones como las que verifica el sistema.

**Generación** (`evaluacion/candidatas.py`; las candidatas de entonces no se pueden volver a generar iguales, porque el corpus cambió después):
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
- **Había ruido en Wikipedia**: aparecieron artículos que no son de nuestras mitologías (listas de personas, santos, una raza de oca, baladas…). Fue lo que llevó a la limpieza de la sección 1.1.
- **La marca de "no es mitología" del LLM no es fiable**: acertó 4 de los 6 fragmentos que marcó y se le escaparon 8.
- **El prompt de la tanda 2** dio queries más concretas, pero que copian más el texto: el solape medio con el fragmento pasó de 0,46 a 0,64. Esto favorece a los métodos léxicos.
- **Reescribir apenas bajó el solape** (0,52 antes y 0,51 después): la mayoría de las ediciones corregían errores o ambigüedades, no copias. Las reescritas son más largas (casi todas de 13 a 17 palabras, frente a una mediana de 10).

## 5. Licencias de las fuentes y de los modelos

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
- Solo para proponer las candidatas del test: `gemma3:4b` (Gemma Terms of Use), del mismo servidor.

**Wikidata** (CC0) solo se usa para construir el test ([`conjunto_test.md`](conjunto_test.md)): el sistema no la consulta al responder.
