"""
Pares de entrenamiento escritos por un LLM, para que haya más hechos que parentescos y muertes.

llama3.1:8b lee un fragmento y escribe un hecho y el mismo con un dato cambiado (el prompt de candidatas.py). gemma3:4b, que
no ha visto cuál es cuál, dice la postura de cada par y solo se quedan los que coinciden. Los "no dice nada" son el mismo
hecho con el fragmento más parecido de otro documento. Solo sirven para entrenar: nadie ha revisado estas etiquetas.
"""

from concurrent.futures import ThreadPoolExecutor

from factcheck.evaluacion.candidatas import MODELO, PROMPT_FRAGMENTO
from factcheck.postura import APOYA, CONTRADICE, NADA
from factcheck.postura.clasifica import PROMPTS, lee_postura

FILTRO = "gemma3:4b"
MIN_PALABRAS = 120


def genera(fragmentos, buscador, coleccion, llm, docs_fuera, hilos=4):
    """(pares que pasan el filtro, todos los probados)."""
    def escribe(f):
        d = llm.pregunta(PROMPT_FRAGMENTO.format(titulo=f["titulo"], texto=f["texto"]), MODELO, 0.3).json()
        return tuple(str(d.get(c) or "").strip() for c in ("true_claim", "false_claim"))

    def filtra(x):
        prompt = PROMPTS["directo"].format(fragmento=x["texto"], afirmacion=x["afirmacion"])
        return lee_postura(llm.pregunta(prompt, FILTRO, 0).json()) == x["postura"]

    probados = []
    with ThreadPoolExecutor(hilos) as grupo:
        for n, (f, (cierta, falsa)) in enumerate(zip(fragmentos, list(grupo.map(escribe, fragmentos)))):
            if not cierta or not falsa or cierta == falsa:
                continue
            trio = [(APOYA, cierta, f), (CONTRADICE, falsa, f)]
            otro = next((coleccion.fragmentos[i] for i in buscador.busca(cierta, 30)
                         if coleccion.documento(i) != f["doc_id"] and coleccion.documento(i) not in docs_fuera), None)
            if otro:        # una vez la verdadera y otra la cambiada, para que la afirmación no delate la postura
                trio.append((NADA, [cierta, falsa][n % 2], otro))
            probados += [{"postura": p, "afirmacion": a, "idioma": "en", "chunk_id": g["chunk_id"], "doc_id": g["doc_id"],
                          "personaje": f["doc_id"], "detalle": "generado", "texto": g["texto"]} for p, a, g in trio]
        pasan = list(grupo.map(filtra, probados))
    pares = [{"id": f"generado_{n:04d}", **{k: v for k, v in x.items() if k != "texto"}}
             for n, x in enumerate(x for x, bien in zip(probados, pasan) if bien)]
    return pares, probados
