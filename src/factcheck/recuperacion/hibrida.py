"""
Búsqueda híbrida: fusión por rangos recíprocos (RRF, Cormack et al., 2009).

Cada fragmento suma 1 / (c + puesto) por cada buscador que lo encuentra. Solo cuentan los puestos, así que
no hace falta comparar las puntuaciones de BM25 con las similitudes de los embeddings.
"""


def fusion_rrf(listas, c=60):
    puntos = {}
    for lista in listas:
        for puesto, fila in enumerate(lista, 1):
            puntos[fila] = puntos.get(fila, 0) + 1 / (c + puesto)
    return sorted(puntos, key=puntos.get, reverse=True)


class BuscadorHibrido:
    def __init__(self, buscadores, c=60):
        self.buscadores = buscadores
        self.c = c

    def busca(self, consulta, n):
        return fusion_rrf([b.busca(consulta, n) for b in self.buscadores], self.c)[:n]
