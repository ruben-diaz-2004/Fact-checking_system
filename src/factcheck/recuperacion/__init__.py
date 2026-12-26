"""Búsqueda de fragmentos del corpus. Todos los buscadores tienen el método busca(consulta, n)."""

from factcheck.recuperacion.coleccion import Coleccion
from factcheck.recuperacion.densa import BuscadorDenso
from factcheck.recuperacion.hibrida import BuscadorHibrido, fusion_rrf
from factcheck.recuperacion.lexica import BuscadorBM25, BuscadorTFIDF

__all__ = ["Coleccion", "BuscadorBM25", "BuscadorTFIDF", "BuscadorDenso", "BuscadorHibrido",
           "fusion_rrf", "crea_buscador"]


def crea_buscador(config, coleccion):
    """El buscador que pide la sección 'recuperacion' de la configuración (None si el método es "ninguno")."""
    r = config.recuperacion
    if r.metodo == "ninguno":
        return None

    def bm25():
        return BuscadorBM25(coleccion, r.bm25_k1, r.bm25_b)

    def densa():
        return BuscadorDenso(coleccion, r.modelo_denso, config.embeddings[r.modelo_denso], config.rutas.chroma)

    if r.metodo == "tfidf":
        return BuscadorTFIDF(coleccion)
    if r.metodo == "bm25":
        return bm25()
    if r.metodo == "densa":
        return densa()
    return BuscadorHibrido([bm25(), densa()], r.rrf_c)
