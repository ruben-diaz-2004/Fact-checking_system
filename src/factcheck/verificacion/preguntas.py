"""
Preguntas que resuelven una afirmación, para buscar también con ellas.

"Aquiles fue el padre de Zeus" se parece a los textos sobre Aquiles; la prueba que la desmiente está en los que
contestan "Who was the father of Zeus?". Las preguntas se piden en inglés, el idioma del corpus. El LLM que decide
solo las ve si se usa el prompt "con_preguntas".
"""

PROMPT = """You help a search engine find evidence about Greek, Roman and Norse mythology.
The claim below may be true or false. Write the questions whose answers would settle it.

- Each question asks for ONE detail of the claim and leaves out the value that is being checked.
- Ask first for the detail that is easiest to get wrong. If the claim is a relationship between two characters, ask it from each side.
- Keep the rest of the names and the context, so that the question can be understood by someone who has not read the claim.
- Write in English, with the usual English names of characters and places (Ulises -> Odysseus, Hércules -> Heracles).
- Short questions, {maximo} at most.

Example. Claim: "Hermes fue el padre de Atenea"
{{"claim_in_english": "Hermes was the father of Athena", "questions": ["Who was the father of Athena?", "Who were the children of Hermes?"]}}

Claim: {afirmacion}

Answer only with JSON: {{"claim_in_english": "...", "questions": ["...", ...]}}"""


def genera_preguntas(afirmacion, llm, modelo, maximo):
    """Devuelve (preguntas, segundos). Si el LLM no da un JSON válido, no hay preguntas y se busca como siempre."""
    respuesta = llm.pregunta(PROMPT.format(afirmacion=afirmacion, maximo=maximo), modelo)
    preguntas = respuesta.json().get("questions")
    if not isinstance(preguntas, list):
        preguntas = []
    limpias = [p.strip() for p in preguntas if isinstance(p, str) and p.strip()]
    return list(dict.fromkeys(limpias))[:maximo], respuesta.segundos
