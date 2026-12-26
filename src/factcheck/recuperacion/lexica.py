"""Buscadores léxicos del Hito 1: TF-IDF con similitud coseno y BM25, sobre los lemas de spaCy."""

import numpy as np

from factcheck.corpus.preprocesado import preparar


class BuscadorBM25:
    """BM25, variante de Lucene (la que usa bm25s por defecto)."""

    def __init__(self, coleccion, k1=1.5, b=0.75, preparar=preparar):
        import bm25s
        self.preparar = preparar
        self.vocabulario = {w for doc in coleccion.tokens for w in doc}
        self.total = len(coleccion)
        self.indice = bm25s.BM25(k1=k1, b=b)
        self.indice.index(coleccion.tokens, show_progress=False)

    def busca(self, consulta, n):
        tokens = [w for w in self.preparar([consulta])[0] if w in self.vocabulario]
        if not tokens:
            return []
        filas, _ = self.indice.retrieve([tokens], k=min(n, self.total), show_progress=False)
        return [int(f) for f in filas[0]]


class BuscadorTFIDF:
    """TF-IDF de Gensim, sin los términos que están en más de la mitad de los fragmentos."""

    def __init__(self, coleccion, preparar=preparar):
        from gensim.corpora import Dictionary
        from gensim.models import TfidfModel
        from gensim.similarities import SparseMatrixSimilarity
        self.preparar = preparar
        self.diccionario = Dictionary(coleccion.tokens)
        self.diccionario.filter_extremes(no_below=1, no_above=0.5, keep_n=None)
        bolsas = [self.diccionario.doc2bow(doc) for doc in coleccion.tokens]
        self.modelo = TfidfModel(bolsas)
        self.indice = SparseMatrixSimilarity(self.modelo[bolsas], num_features=len(self.diccionario))

    def busca(self, consulta, n):
        bolsa = self.diccionario.doc2bow(self.preparar([consulta])[0])
        if not bolsa:
            return []
        similitudes = self.indice[self.modelo[bolsa]]
        return [int(f) for f in np.argsort(-similitudes)[:n]]
