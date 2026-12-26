"""
Propone con un LLM queries y afirmaciones candidatas para los conjuntos de evaluación.

Es un punto de partida: todas hay que revisarlas a mano (en los Hitos 1 y 2 se descartaron 51 de 135 queries y
se corrigieron 74 de 208 afirmaciones). Las candidatas de entonces no se pueden volver a generar iguales,
porque el corpus cambió después; lo que vale son las tablas revisadas de data/revision_*.csv.
"""

import random
import re

import numpy as np

MODELO = "llama3.1:8b"
POR_FUENTE = {"wikipedia": 30, "clasicos": 24, "youtube": 20, "whe": 16}    # queries de cada fuente
MIN_PALABRAS = 150          # los fragmentos muy cortos dan queries muy pobres

# Para las afirmaciones sin información
OTRAS_MITOLOGIAS = ["Egyptian", "Mesopotamian", "Hindu", "Aztec", "Maya",
                    "Chinese", "Japanese", "Celtic", "Slavic", "Yoruba"]          # 2 afirmaciones de cada una
PERSONAJES = ["Zeus", "Hera", "Athena", "Apollo", "Artemis", "Hermes", "Heracles", "Perseus",
              "Odysseus", "Achilles", "Jupiter", "Venus", "Romulus", "Aeneas",
              "Odin", "Thor", "Loki", "Freyja", "Baldr", "Tyr"]                    # 1 detalle inventado de cada uno

PROMPT_QUERY = """You will receive a passage from a collection about Greek, Roman and Norse mythology.
Write a short search query (8-20 words) that a user looking for THIS passage could type.

Rules:
- Describe what is specific to this passage (a particular episode, detail or claim),
  not the general topic of the character, so that the query fits this passage better than others.
- Use your own words: do not copy phrases from the passage.
- Use at most one proper name (a god, hero, place or work), only if it is essential.
- Do not add anything that is not in the passage.

Also say whether the passage is about mythology, legend, ancient religion or their
reception (art, literature, scholarship). A list of people, a modern fairy tale or an
unrelated topic is NOT.

Answer only with JSON: {{"on_topic": true or false, "query": "..."}}

Passage:
{texto}"""

PROMPT_FRAGMENTO = """You will receive a passage from a collection about Greek, Roman and Norse mythology.
Write two short factual claims (8-25 words each) to test a fact-checking system:

1. "true_claim": one specific fact that the passage clearly states. Choose a fact that is central to the passage, not a minor aside.
2. "false_claim": the same claim with exactly ONE detail changed (a name, a relationship, a place, a number or an action), so that the passage clearly contradicts it. Keep it plausible: replace the detail with another one of the same kind from the same mythology.
3. "change": what you changed, in a few words.

Rules for both claims:
- Self-contained: name the characters, places or works explicitly. No pronouns without a clear referent, and never "the passage" or "this text".
- Use your own words: do not copy sentences from the passage.

Answer only with JSON: {{"true_claim": "...", "false_claim": "...", "change": "..."}}

Passage (from "{titulo}"):
{texto}"""

PROMPT_OTRA = """Write two short factual claims (8-25 words each) about {mitologia} mythology.
Each claim must state a specific, well-known fact about a god, hero, creature or myth of {mitologia} mythology, naming the characters explicitly.
The two claims must be about different characters or myths. Do not mention Greek, Roman or Norse mythology.

Answer only with JSON: {{"claims": ["...", "..."]}}"""

PROMPT_INVENTADA = """We are building a test set for a fact-checking system about Greek, Roman and Norse mythology.
We need claims that NO ancient or modern source can confirm or refute.

Write one short claim (8-25 words) about {personaje} that adds an invented detail: a made-up object, place, companion or event with an invented proper name.
It must sound plausible, but it must not change or contradict anything known about {personaje} (parents, spouse, children, deeds, symbols).

Answer only with JSON: {{"claim": "...", "invented": "the invented element, in a few words"}}"""

PROMPT_TRADUCCION = """Translate this claim about mythology from English into Spanish.
Translate faithfully, without adding or removing anything. Use the usual Spanish form of
proper names when there is one (Odin -> Odín, Hercules -> Hércules, Jupiter -> Júpiter);
otherwise keep the name as it is.

Answer only with JSON: {{"es": "..."}}

Claim: {texto}"""


def solape(query, texto):
    """Proporción de palabras de la query (de más de 3 letras) que están en el texto: detecta copias."""
    palabras = {p for p in re.findall(r"[a-z]+", query.lower()) if len(p) > 3}
    return len(palabras & set(re.findall(r"[a-z]+", texto.lower()))) / max(len(palabras), 1)


def propone_queries(fragmentos, llm, usados=frozenset(), semilla=0, por_fuente=None):
    """Una query por fragmento elegido al azar, sin repetir documento."""
    azar, candidatas = random.Random(semilla), []
    for fuente, n in (por_fuente or POR_FUENTE).items():
        posibles = [f for f in fragmentos if f["fuente"] == fuente and f["n_palabras"] >= MIN_PALABRAS
                    and f["doc_id"] not in usados]
        azar.shuffle(posibles)
        elegidos = {}
        for f in posibles:
            elegidos.setdefault(f["doc_id"], f)
        for f in list(elegidos.values())[:n]:
            datos = llm.pregunta(PROMPT_QUERY.format(texto=f["texto"]), MODELO, 0.3).json()
            query = str(datos.get("query", "")).strip(" \"'")
            candidatas.append({"query": query, "relevant_ids": [f["doc_id"]], "source_chunk": f["chunk_id"],
                               "fuente": fuente, "titulo": f["titulo"], "solape": round(solape(query, f["texto"]), 2),
                               "on_topic": bool(datos.get("on_topic", True))})
    return candidatas


def propone_afirmaciones(queries, fragmentos, llm):
    """Por cada query, un hecho de su fragmento y el mismo con un dato cambiado; y varias sin información."""
    por_id = {f["chunk_id"]: f for f in fragmentos}
    candidatas = []

    def anade(etiqueta, texto, origen, nota="", q=None):
        if texto:
            candidatas.append({"etiqueta": etiqueta, "afirmacion": str(texto).strip(), "origen": origen, "nota": str(nota),
                               "qid": q["qid"] if q else "", "relevant_id": q["relevant_ids"][0] if q else "",
                               "source_chunk": q["source_chunk"] if q else "", "fuente": q["fuente"] if q else ""})

    for q in queries:
        f = por_id[q["source_chunk"]]
        datos = llm.pregunta(PROMPT_FRAGMENTO.format(titulo=f["titulo"], texto=f["texto"]), MODELO, 0.3).json()
        if datos.get("true_claim") and datos.get("false_claim"):
            anade("verdadero", datos["true_claim"], "fragmento", q=q)
            anade("falso", datos["false_claim"], "fragmento", datos.get("change", ""), q)
    for mitologia in OTRAS_MITOLOGIAS:
        datos = llm.pregunta(PROMPT_OTRA.format(mitologia=mitologia), MODELO, 0.7).json()
        for texto in (datos.get("claims") or [])[:2]:
            anade("sin_informacion", texto, "otra_mitologia", mitologia)
    for personaje in PERSONAJES:
        datos = llm.pregunta(PROMPT_INVENTADA.format(personaje=personaje), MODELO, 0.9).json()
        anade("sin_informacion", datos.get("claim"), "inventada", f"{personaje}: {datos.get('invented', '')}")
    return [{"aid": f"a{i:03d}", **c} for i, c in enumerate(candidatas, 1)]


def elige_para_traducir(aprobadas, n_pares=20, n_sin_info=10, semilla=7):
    """aid de las afirmaciones que se traducen: las dos de n_pares queries y n_sin_info sin información."""
    azar = np.random.default_rng(semilla)
    etiquetas = {}
    for a in aprobadas:
        if a["origen"] == "fragmento":
            etiquetas.setdefault(a["qid"], set()).add(a["etiqueta"])
    qids = set(azar.choice(sorted(q for q, e in etiquetas.items() if len(e) == 2), n_pares, replace=False))
    sin_info = set(azar.choice([a["aid"] for a in aprobadas if a["etiqueta"] == "sin_informacion"],
                               n_sin_info, replace=False))
    return [a["aid"] for a in aprobadas if a["qid"] in qids or a["aid"] in sin_info]


def traduce(texto, llm):
    return str(llm.pregunta(PROMPT_TRADUCCION.format(texto=texto), MODELO, 0).json().get("es", "")).strip()
