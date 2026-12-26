"""
Los fragmentos indexados, en memoria.

Dentro de este módulo cada fragmento se identifica por su fila (su posición en chunks.jsonl). Todos los
buscadores tienen el mismo método, busca(consulta, n), que devuelve las filas ordenadas de mejor a peor.
"""

from factcheck.archivos import FaltanDatos, lee_jsonl


class Coleccion:
    def __init__(self, fragmentos, tokens):
        if [f["chunk_id"] for f in fragmentos] != [t["chunk_id"] for t in tokens]:
            raise FaltanDatos("Los tokens no corresponden a los fragmentos. Ejecuta: factcheck corpus tokens")
        self.fragmentos = fragmentos
        self.tokens = [t["tokens"] for t in tokens]
        self.fila_de_chunk = {f["chunk_id"]: i for i, f in enumerate(fragmentos)}

    @classmethod
    def carga(cls, rutas):
        return cls(lee_jsonl(rutas.fragmentos, "factcheck corpus construye"),
                   lee_jsonl(rutas.tokens, "factcheck corpus tokens"))

    def __len__(self):
        return len(self.fragmentos)

    def documento(self, fila):
        return self.fragmentos[fila]["doc_id"]

    def a_documentos(self, filas, k):
        """Los k primeros documentos: cada uno puntúa con su mejor fragmento."""
        return list(dict.fromkeys(self.documento(f) for f in filas))[:k]

    def elige(self, filas, n, max_por_documento):
        """Los n primeros fragmentos, sin pasar de max_por_documento del mismo documento."""
        elegidas, por_documento = [], {}
        for fila in filas:
            doc = self.documento(fila)
            if por_documento.get(doc, 0) < max_por_documento:
                por_documento[doc] = por_documento.get(doc, 0) + 1
                elegidas.append(fila)
                if len(elegidas) == n:
                    break
        return [self.fragmentos[f] for f in elegidas]
