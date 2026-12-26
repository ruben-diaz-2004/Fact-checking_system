"""Evaluación de la búsqueda a nivel de documento, con las 84 queries del Hito 1."""

from dataclasses import replace

import numpy as np

from factcheck.archivos import lee_jsonl
from factcheck.evaluacion.metricas import CORTES, metricas_ranking
from factcheck.recuperacion import BuscadorHibrido, crea_buscador

K_MAX = max(CORTES)
N_FRAGMENTOS = 20 * K_MAX       # un mismo documento puede ocupar varios puestos: se piden de más


def carga_queries(rutas, equivalentes=False):
    """Las queries, con su documento de origen o también con los equivalentes anotados a mano."""
    return lee_jsonl(rutas.datos / ("queries_equivalentes.jsonl" if equivalentes else "queries.jsonl"))


def crea_variantes(config, coleccion):
    """Los cinco buscadores de los Hitos 1 y 2. La híbrida reutiliza BM25 y e5."""
    def crea(metodo, modelo=None):
        r = replace(config.recuperacion, metodo=metodo, modelo_denso=modelo or config.recuperacion.modelo_denso)
        return crea_buscador(replace(config, recuperacion=r), coleccion)
    bm25, e5 = crea("bm25"), crea("densa", "e5")
    return {"TF-IDF": crea("tfidf"), "BM25": bm25, "e5": e5, "bge": crea("densa", "bge"),
            "Híbrida": BuscadorHibrido([bm25, e5], config.recuperacion.rrf_c)}


def rankings(buscador, coleccion, queries):
    return [coleccion.a_documentos(buscador.busca(q["query"], N_FRAGMENTOS), K_MAX) for q in queries]


def por_query(ranking_de_cada_una, queries):
    """Una fila de métricas por query."""
    return [metricas_ranking(r, set(q["relevant_ids"])) for r, q in zip(ranking_de_cada_una, queries)]


def medias(filas):
    return {m: float(np.mean([f[m] for f in filas])) for m in filas[0]}
