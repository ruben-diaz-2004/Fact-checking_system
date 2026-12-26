"""Idioma de la afirmación: el sistema contesta en español o en inglés."""

from langdetect import DetectorFactory, LangDetectException, detect_langs

DetectorFactory.seed = 0        # sin semilla, langdetect puede dar resultados distintos cada vez


def detecta_idioma(texto):
    """'es' o 'en', el más probable de los dos."""
    try:
        prob = {i.lang: i.prob for i in detect_langs(texto)}
    except LangDetectException:
        return "en"
    return "es" if prob.get("es", 0) > prob.get("en", 0) else "en"
