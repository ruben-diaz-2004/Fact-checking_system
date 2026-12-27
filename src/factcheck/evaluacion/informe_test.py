"""
Tablas del resultado final: el test junto a las 250 afirmaciones de ajuste.

El análisis se fijó antes de evaluar (docs/resultado_final.md). Solo lee los resultados guardados.
"""

from factcheck.evaluacion.generacion import ETIQUETAS
from factcheck.evaluacion.metricas import f1, intervalo
from factcheck.evaluacion.comparacion import diferencia

SISTEMAS = {"final": "Híbrida + LLM (el sistema)", "bm25": "BM25 + LLM", "sin_rag": "LLM sin RAG",
            "preguntas_guia": "Híbrida + preguntas (mejora no demostrada)"}
DEPENDE = "depende"


def con_las_tres(afirmaciones):
    """Las que tienen una etiqueta que el sistema puede responder."""
    return [a for a in afirmaciones if a["etiqueta"] in ETIQUETAS]


def acierto(registros, afirmaciones):
    """(media, inferior, superior) del acierto. Una respuesta no válida cuenta como fallo."""
    por_aid = {r["aid"]: r["veredicto"] for r in registros}
    return intervalo([por_aid[a["aid"]] == a["etiqueta"] for a in afirmaciones])


def f1_macro(registros, afirmaciones):
    por_aid = {r["aid"]: r["veredicto"] for r in registros}
    predichas, reales = [por_aid[a["aid"]] for a in afirmaciones], [a["etiqueta"] for a in afirmaciones]
    return sum(f1(predichas, reales, e) for e in ETIQUETAS) / len(ETIQUETAS)


def orden(sistemas, afirmaciones):
    """Los sistemas de mayor a menor acierto; los empatados van juntos en la misma tupla."""
    medias = {n: round(acierto(r, afirmaciones)[0], 9) for n, r in sistemas.items()}
    return [tuple(sorted(n for n in medias if medias[n] == v)) for v in sorted(set(medias.values()), reverse=True)]


def numero(v):
    return f"{v:.3f}".replace(".", ",")


def con_intervalo(tres):
    return f"{numero(tres[0])} [{numero(tres[1])}; {numero(tres[2])}]"


def informe(test, ajuste, afirmaciones_test, afirmaciones_ajuste):
    """test y ajuste: nombre -> registros. Devuelve las tablas en Markdown; la referencia es el primer sistema."""
    tres = con_las_tres(afirmaciones_test)
    referencia = next(iter(test))
    lineas = [f"| Sistema | Test, tres etiquetas ({len(tres)}): acierto | F1 macro | Test, cuatro etiquetas ({len(afirmaciones_test)}): acierto "
              f"| Ajuste ({len(afirmaciones_ajuste)}): acierto | F1 macro |", "|---|---|---|---|---|---|"]
    for n, r in test.items():
        lineas.append(f"| {SISTEMAS[n]} | {con_intervalo(acierto(r, tres))} | {numero(f1_macro(r, tres))} | "
                      f"{numero(acierto(r, afirmaciones_test)[0])} | {con_intervalo(acierto(ajuste[n], afirmaciones_ajuste))} | "
                      f"{numero(f1_macro(ajuste[n], afirmaciones_ajuste))} |")
    lineas += ["", f"Tope posible con las cuatro etiquetas: {numero(len(tres) / len(afirmaciones_test))}", "",
               f"| Diferencia de acierto con «{SISTEMAS[referencia]}» | Test, tres etiquetas | Corrige | Estropea | Ajuste |", "|---|---|---|---|---|"]
    for n in list(test)[1:]:
        en_test, gana, pierde = diferencia(test[n], test[referencia], tres)
        en_ajuste, _, _ = diferencia(ajuste[n], ajuste[referencia], afirmaciones_ajuste)
        lineas.append(f"| {SISTEMAS[n]} | {con_intervalo(en_test)} | {gana} | {pierde} | {con_intervalo(en_ajuste)} |")
    lineas += ["", "Respuestas en el test (filas: etiqueta; columnas: respuesta):", "",
               "| Sistema | Etiqueta | verdadero | falso | sin información | no válida |", "|---|---|---|---|---|---|"]
    for n, r in test.items():
        por_aid = {x["aid"]: x["veredicto"] for x in r}
        for e in [*ETIQUETAS, DEPENDE]:
            dadas = [por_aid[a["aid"]] for a in afirmaciones_test if a["etiqueta"] == e]
            lineas.append(f"| {SISTEMAS[n]} | {e.replace('_', ' ')} | " + " | ".join(str(dadas.count(v)) for v in [*ETIQUETAS, None]) + " |")
    a, b = orden(test, tres), orden(ajuste, afirmaciones_ajuste)
    lineas += ["", "Orden por acierto en el test: " + " > ".join(" = ".join(x) for x in a),
               "Orden por acierto en el ajuste: " + " > ".join(" = ".join(x) for x in b),
               f"Mismo orden: {'sí' if a == b else 'no'}"]
    return "\n".join(lineas)
