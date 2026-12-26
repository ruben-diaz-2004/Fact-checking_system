"""Métricas de los Hitos 1 y 2 e intervalos de confianza por bootstrap."""

import numpy as np

CORTES = (5, 10, 50, 100)
K_MRR = 10


def posicion(ranking, relevantes):
    """Puesto (desde 1) del primer documento relevante, o None."""
    return next((i for i, d in enumerate(ranking, 1) if d in relevantes), None)


def metricas_ranking(ranking, relevantes):
    """
    Recall@K y recíproco del puesto (MRR@10) de una query. Es un acierto que haya al menos un documento
    válido entre los K primeros: en verificación basta con encontrar una fuente que contenga la prueba.
    """
    p = posicion(ranking, relevantes)
    fila = {f"Recall@{k}": float(p is not None and p <= k) for k in CORTES}
    fila["MRR@10"] = 1 / p if p is not None and p <= K_MRR else 0.0
    return fila


def intervalo(valores, remuestreos=2000, semilla=0):
    """
    Media e intervalo bootstrap del 95 %. Con la misma semilla se remuestrean las mismas filas: aplicado a la
    diferencia entre dos sistemas, caso a caso, es el bootstrap emparejado.
    """
    v = np.asarray(valores, dtype=float)
    if not len(v):
        return float("nan"), float("nan"), float("nan")
    indices = np.random.default_rng(semilla).integers(0, len(v), size=(remuestreos, len(v)))
    inf, sup = np.percentile(v[indices].mean(axis=1), [2.5, 97.5])
    return float(v.mean()), float(inf), float(sup)


def f1(predichas, reales, clase):
    aciertos = sum(p == r == clase for p, r in zip(predichas, reales))
    total = sum(p == clase for p in predichas) + sum(r == clase for r in reales)
    return 2 * aciertos / total if total else 0.0
