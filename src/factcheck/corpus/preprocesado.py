"""
Preprocesado con spaCy para los buscadores léxicos (BM25 y TF-IDF).

    1. Se quitan las URLs y se expanden las contracciones (I'll -> I will).
    2. spaCy (en_core_web_sm), sin parser ni NER.
    3. Quedan los lemas en minúsculas de nombres, verbos y adjetivos que no son stopwords.

Dos decisiones pensadas para los nombres propios: se quitan tildes y diéresis (Jörmungandr -> jormungandr),
porque cada fuente los escribe de una manera, y a cada fragmento se le pone delante el título de su
documento, porque muchos no repiten el nombre del personaje.

Los fragmentos y las consultas pasan por la misma función, preparar.
"""

import re
import unicodedata
from functools import lru_cache

from factcheck.archivos import FaltanDatos, escribe_jsonl, lee_jsonl

MODELO_SPACY = "en_core_web_sm"
CATEGORIAS = {"NOUN", "VERB", "ADJ", "PROPN"}

# Stopwords del dominio: ruido de los vídeos y de la estructura de los libros
STOPWORDS_DOMINIO = {
    "video", "channel", "subscribe", "patreon", "sponsor", "link", "description",
    "chapter", "book", "page", "footnote", "translator", "translation",
}


@lru_cache(maxsize=1)
def carga_spacy():
    """Carga el modelo la primera vez que hace falta."""
    import spacy
    try:
        return spacy.load(MODELO_SPACY, disable=["parser", "ner"])
    except OSError as e:
        raise FaltanDatos(f"Falta el modelo de spaCy. Instálalo con: python -m spacy download {MODELO_SPACY}") from e


def limpia_texto(texto):
    import contractions
    return contractions.fix(re.sub(r"https?://\S+|www\.\S+", "", texto))


def quitar_tildes(palabra):
    # ö -> o, á -> a... (letras como þ o ð no cambian)
    descompuesta = unicodedata.normalize("NFKD", palabra)
    return "".join(c for c in descompuesta if not unicodedata.combining(c))


def preparar(textos, procesos=1, progreso=False):
    """Recibe una lista de textos y devuelve la lista de tokens de cada uno."""
    docs = carga_spacy().pipe([limpia_texto(t) for t in textos], batch_size=256, n_process=procesos)
    if progreso:
        from tqdm import tqdm
        docs = tqdm(docs, total=len(textos), desc="spaCy")
    resultado = []
    for doc in docs:
        lemas = (quitar_tildes(tk.lemma_.lower()) for tk in doc
                 if tk.is_alpha and tk.pos_ in CATEGORIAS and not tk.is_stop)
        resultado.append([lema for lema in lemas if len(lema) >= 2 and lema not in STOPWORDS_DOMINIO])
    return resultado


def con_titulo(fragmento):
    """El texto que se indexa: el título del documento y el fragmento."""
    return f"{fragmento['titulo']}. {fragmento['texto']}"


def crea_tokens(rutas, procesos=2):
    """Preprocesa todos los fragmentos: data/processed/chunks_tokens.jsonl."""
    fragmentos = lee_jsonl(rutas.fragmentos, "factcheck corpus construye")
    tokens = preparar([con_titulo(f) for f in fragmentos], procesos=procesos, progreso=True)
    escribe_jsonl([{"chunk_id": f["chunk_id"], "doc_id": f["doc_id"], "tokens": t}
                   for f, t in zip(fragmentos, tokens)], rutas.tokens)
    print(f"Tokens de {len(fragmentos)} fragmentos en {rutas.tokens}")
