"""
Juez LLM de las explicaciones: fidelidad (lo que dicen está en los fragmentos citados) y relevancia (hablan del
dato de la afirmación). Juzga un modelo de otra familia que el del sistema.

Coincide poco con la revisión a mano (17 y 15 de 30), así que sus cifras son orientativas.
"""

from factcheck.evaluacion.metricas import intervalo

MODELO = "llama3.1:8b"
VEREDICTO_EN = {"verdadero": "true", "falso": "false"}

PROMPT = """You are checking the answer of a fact-checking system about Greek, Roman and Norse mythology.

The system read a claim and some passages, and gave a verdict:
- "true" means the passages confirm the claim.
- "false" means the passages contradict the claim. A correct "false" answer DISAGREES with the claim on purpose: that is not a mistake.

Your job is NOT to decide whether the claim is true. Your job is to check the system's answer against the cited passages:
1. "support": copy the sentence from the cited passages that best supports what the explanation says, or "" if there is none.
2. "faithful": "yes" if everything the explanation says about the passages is really in the passages and the verdict follows from them; "no" if the explanation says something the passages do not say, or misreads them.
3. "relevant": "yes" if the explanation is about the key detail of the claim (the person, place, number or event the claim is about); "no" if it talks about something else.

Claim: {afirmacion}
System verdict: {veredicto}
System explanation: {explicacion}

Cited passages:

{pasajes}

Answer only with JSON, always with "yes" or "no" in "faithful" and "relevant":
{{"support": "...", "faithful": "yes" or "no", "relevant": "yes" or "no", "reason": "one short sentence"}}"""


def si_no(valor):
    return {"yes": True, "no": False}.get(str(valor).strip().lower())


def juzga(registro, afirmacion, coleccion, llm, modelo=MODELO):
    """Juzga una respuesta guardada con veredicto verdadero o falso."""
    # Si la respuesta no cita ningún fragmento, se le pasan todos los recuperados
    numeros = registro["citas"] or range(1, len(registro["chunks_recuperados"]) + 1)
    pasajes = []
    for n in numeros:
        frag = coleccion.fragmentos[coleccion.fila_de_chunk[registro["chunks_recuperados"][n - 1]]]
        pasajes.append(f'[{n}] "{frag["titulo"]}"\n{frag["texto"]}')
    prompt = PROMPT.format(afirmacion=afirmacion, veredicto=VEREDICTO_EN[registro["veredicto"]],
                           explicacion=registro["explicacion"], pasajes="\n\n".join(pasajes))
    datos = llm.pregunta(prompt, modelo, 0).json()
    return {"aid": registro["aid"], "fiel": si_no(datos.get("faithful")), "relevante": si_no(datos.get("relevant"))}


def resumen(juicios, revision):
    """Media del juez con su intervalo y coincidencia con la revisión a mano (data/revision_juez.csv)."""
    por_aid = {j["aid"]: j for j in juicios}
    salida = {}
    for medida in ("fiel", "relevante"):
        salida[medida] = intervalo([j[medida] for j in juicios if j[medida] is not None])
        pares = [(fila[f"{medida}_humano"] == "si", por_aid[fila["aid"]][medida]) for fila in revision
                 if fila["aid"] in por_aid and por_aid[fila["aid"]][medida] is not None]
        salida[f"{medida}_coincide"] = sum(humano == juez for humano, juez in pares)
        salida[f"{medida}_revisadas"] = len(pares)
    return salida
