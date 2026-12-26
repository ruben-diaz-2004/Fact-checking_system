"""
Comprueba que el sistema da los resultados publicados en los Hitos 1 y 2.

La recuperación se vuelve a ejecutar (necesita el corpus indexado). La generación y el juez se recalculan con
las respuestas guardadas en data/resultados/, sin llamar al LLM. Escribe la tabla en docs/resultados.md.
"""

import json

from factcheck.archivos import lee_jsonl
from factcheck.evaluacion import conjuntos, generacion, juez, recuperacion
from factcheck.evaluacion.metricas import intervalo

DECIMALES = 3
MODELOS = {"llama3.1:8b": "respuestas_llama3.1_8b.jsonl", "qwen3:8b": "respuestas_qwen3_8b.jsonl"}


def carga_publicado(rutas):
    return json.loads((rutas.resultados / "publicado.json").read_text(encoding="utf-8"))


def mide_recuperacion(config):
    from factcheck.recuperacion import Coleccion
    coleccion = Coleccion.carga(config.rutas)
    queries = {"origen": recuperacion.carga_queries(config.rutas),
               "equivalentes": recuperacion.carga_queries(config.rutas, equivalentes=True)}
    salida, filas_origen = {"origen": {}, "equivalentes": {}}, {}
    for nombre, buscador in recuperacion.crea_variantes(config, coleccion).items():
        por_qid = dict(zip([q["qid"] for q in queries["origen"]],
                           recuperacion.rankings(buscador, coleccion, queries["origen"])))
        for tipo, qs in queries.items():
            filas = recuperacion.por_query([por_qid[q["qid"]] for q in qs], qs)
            salida[tipo][nombre] = recuperacion.medias(filas)
            if tipo == "origen":
                filas_origen[nombre] = filas

    # Diferencias entre métodos, query a query (bootstrap emparejado)
    salida["diferencias"] = {
        f"{a} - {b}, {m}": intervalo([x[m] - y[m] for x, y in zip(filas_origen[a], filas_origen[b])])
        for a, b in (("BM25", "TF-IDF"), ("Híbrida", "BM25")) for m in ("Recall@10", "MRR@10")}
    return salida


def mide_generacion(rutas):
    afirmaciones = generacion.carga_afirmaciones(rutas)
    respuestas = {modelo: lee_jsonl(rutas.resultados / archivo) for modelo, archivo in MODELOS.items()}
    salida = {modelo: generacion.resumen(r, afirmaciones) for modelo, r in respuestas.items()}
    llama, qwen = (generacion.valores(respuestas[m], afirmaciones)["Acierto global"] for m in MODELOS)
    salida["qwen3:8b - llama3.1:8b"] = {"Acierto global": intervalo([int(q) - int(l) for q, l in zip(qwen, llama)])}
    return salida


def mide_juez(rutas):
    return juez.resumen(lee_jsonl(rutas.resultados / "juez_llama3.1_8b.jsonl"),
                        conjuntos.lee_csv(rutas.datos / "revision_juez.csv"))


def compara(publicado, nuevo):
    """Filas (métrica, publicado, nuevo, coincide). Se compara con los decimales que se publicaron."""
    filas = []
    for metrica, valor in publicado.items():
        medido = nuevo[metrica]
        if isinstance(valor, list):         # media e intervalo
            iguales = all(round(m, DECIMALES) == round(v, DECIMALES) for m, v in zip(medido, valor))
            filas.append((metrica, _con_intervalo(valor), _con_intervalo(medido), iguales))
        else:
            medido = medido[0] if isinstance(medido, tuple) else medido
            # Los recuentos no llevan decimales y los segundos se publicaron con uno
            decimales = 0 if isinstance(valor, int) else 1 if metrica.startswith("Segundos") else DECIMALES
            filas.append((metrica, _numero(valor, decimales), _numero(medido, decimales),
                          round(medido, decimales) == valor))
    return filas


def _numero(valor, decimales):
    return f"{valor:.{decimales}f}".replace(".", ",")


def _con_intervalo(tres):
    media, inf, sup = (_numero(v, DECIMALES) for v in tres)
    return f"{media} [{inf}; {sup}]"


def ejecuta(config, con_recuperacion=True):
    """Lista de (título, filas) con todas las comparaciones."""
    publicado = carga_publicado(config.rutas)
    tablas = []
    if con_recuperacion:
        medido = mide_recuperacion(config)
        for tipo, titulo in (("origen", "documento de origen"), ("equivalentes", "con documentos equivalentes")):
            for nombre, valores in publicado["recuperacion"][tipo].items():
                tablas.append((f"Recuperación, {titulo}: {nombre}", compara(valores, medido[tipo][nombre])))
        tablas.append(("Recuperación, diferencias entre métodos",
                       compara(publicado["recuperacion"]["diferencias"], medido["diferencias"])))
    medido = mide_generacion(config.rutas)
    for modelo, valores in publicado["generacion"].items():
        tablas.append((f"Generación: {modelo}", compara(valores, medido[modelo])))
    tablas.append(("Juez de las explicaciones de qwen3:8b", compara(publicado["juez"], mide_juez(config.rutas))))
    return tablas


def como_markdown(tablas):
    lineas = ["# Resultados publicados frente al sistema nuevo", "",
              "Tabla generada con `factcheck evalua reproduce --guarda`. «Publicado» son las cifras de `MILESTONE_2.md` "
              "y de los notebooks entregados; «Nuevo», las que calcula el paquete `factcheck`.", "",
              "- **Recuperación:** búsquedas ejecutadas de nuevo sobre el corpus indexado.",
              "- **Generación y juez:** recalculados con las respuestas guardadas en `data/resultados/`, sin llamar al LLM.",
              "- Entre corchetes, el intervalo bootstrap del 95 %.", ""]
    for titulo, filas in tablas:
        lineas += [f"## {titulo}", "", "| Métrica | Publicado | Nuevo | |", "|---|---|---|---|"]
        lineas += [f"| {m} | {p} | {n} | {'igual' if ok else '**distinto**'} |" for m, p, n, ok in filas]
        lineas.append("")
    return "\n".join(lineas)
