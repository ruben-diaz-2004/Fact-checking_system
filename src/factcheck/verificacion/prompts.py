"""
Prompts del verificador. La configuración elige uno por su nombre.

con_prueba  El del sistema final: el LLM copia primero la frase de las pruebas y después decide.
con_preguntas  Como con_prueba, pero el LLM contesta antes las preguntas que resuelven la afirmación.
sin_rag     Sin pruebas: el LLM contesta con lo que sabe. Solo para comparar.
directo     El primero que se probó. Hacía que el LLM respondiera "falso" a lo que no podía comprobar.
"""

CON_PRUEBA = """You are a fact-checker for Greek, Roman and Norse mythology.
Decide whether the claim is true or false using ONLY the evidence passages below. Do not use your own knowledge.

Evidence passages:

{pruebas}

Claim: {afirmacion}

Follow these steps:
1. Find the key detail of the claim (who did what, whose son, which place...).
2. Look for a sentence in the passages about that same detail and copy it exactly in "evidence". If no passage talks about that detail, leave "evidence" empty (""), even if the passages mention the same characters.
3. Decide the verdict:
   - "true": the evidence says the same as the claim.
   - "false": the evidence says something incompatible with the claim (for example, a different father, place or event).
   - "not_enough_info": "evidence" is empty. A detail that is not mentioned is "not_enough_info", never "false".
4. Write a short explanation (one or two sentences) in {idioma}, based only on the passages.
5. In "citations", give the numbers of the passages the evidence comes from (an empty list for "not_enough_info").

Answer only with JSON: {{"evidence": "...", "verdict": "true" or "false" or "not_enough_info", "explanation": "...", "citations": [...]}}"""

DIRECTO = """You are a fact-checker for Greek, Roman and Norse mythology.
Decide whether the claim is true or false using ONLY the evidence passages below. Do not use your own knowledge.

- "true": the passages state what the claim says.
- "false": the passages state something that contradicts the claim (for example, a different person, place, relationship or event).
- "not_enough_info": the passages neither confirm nor contradict the claim, for example because they are about something else or do not mention the key detail. If a detail is simply not mentioned, the answer is "not_enough_info", not "false".

Evidence passages:

{pruebas}

Claim: {afirmacion}

Write a short explanation (one or two sentences) in {idioma}, based only on the passages.
In "citations", give the numbers of the passages that support your verdict (an empty list for "not_enough_info").
Answer only with JSON: {{"verdict": "true" or "false" or "not_enough_info", "explanation": "...", "citations": [...]}}"""

CON_PREGUNTAS = """You are a fact-checker for Greek, Roman and Norse mythology.
Decide whether the claim is true or false using ONLY the evidence passages below. Do not use your own knowledge.

Evidence passages:

{pruebas}

Claim: {afirmacion}

Questions that settle the claim:
{preguntas}

Follow these steps:
1. Look in the passages for a sentence that answers one of the questions and copy it exactly in "evidence". It does not need to mention everybody in the claim: a sentence that gives the real father of a character settles a claim about who the father was. If no passage answers any question, leave "evidence" empty ("").
2. Write in "answer" what that sentence answers, in a few words.
3. Compare the answer with the claim and decide the verdict:
   - "true": the answer is what the claim says.
   - "false": the answer and the claim cannot both be true (for example, a different father, killer, place or event).
   - "not_enough_info": "evidence" is empty, or the answer and the claim could both be true (for example, a character can have several children, lovers or epithets). A detail that is not mentioned is "not_enough_info", never "false".
4. Write a short explanation (one or two sentences) in {idioma}, based only on the passages.
5. In "citations", give the numbers of the passages the evidence comes from (an empty list for "not_enough_info").

Answer only with JSON: {{"evidence": "...", "answer": "...", "verdict": "true" or "false" or "not_enough_info", "explanation": "...", "citations": [...]}}"""

# Mismos pasos que con_prueba, pero sin fragmentos que leer ni citar
SIN_RAG = """You are a fact-checker for Greek, Roman and Norse mythology.
Decide whether the claim is true or false using your own knowledge of the myths.

Claim: {afirmacion}

Follow these steps:
1. Find the key detail of the claim (who did what, whose son, which place...).
2. Write in "known_fact" what you know about that same detail. If you do not know it, leave "known_fact" empty ("").
3. Decide the verdict:
   - "true": what you know says the same as the claim.
   - "false": what you know is incompatible with the claim (for example, a different father, place or event).
   - "not_enough_info": "known_fact" is empty. If you are not sure about the detail, the answer is "not_enough_info", never a guess.
4. Write a short explanation (one or two sentences) in {idioma}.

Answer only with JSON: {{"known_fact": "...", "verdict": "true" or "false" or "not_enough_info", "explanation": "..."}}"""

PROMPTS = {"con_prueba": CON_PRUEBA, "directo": DIRECTO, "con_preguntas": CON_PREGUNTAS, "sin_rag": SIN_RAG}


def pide_prueba(prompt):
    """Si el prompt pide copiar una frase de prueba, sin ella no se acepta un veredicto."""
    return '"evidence"' in prompt
