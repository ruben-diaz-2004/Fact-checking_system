"""
Junta las cuatro fuentes en un corpus, lo trocea y comprueba que es el esperado.

Salida:
    data/processed/corpus.jsonl   un documento por línea, todos con los mismos campos
    data/processed/chunks.jsonl   un fragmento por línea: la unidad que se indexa y se cita
"""

import csv
import hashlib
from collections import Counter

from factcheck.archivos import FaltanDatos, escribe_jsonl, lee_jsonl
from factcheck.corpus.troceo import trocear_documento

FUENTES = ["clasicos", "whe", "wikipedia", "youtube"]
CAMPOS = ["doc_id", "fuente", "titulo", "obra", "autor", "tipo_fuente", "nivel",
          "mitologia", "url", "subtitulos", "revid", "texto"]
# Campos del documento que se copian a cada fragmento, para filtrar y citar sin volver al documento
CAMPOS_FRAGMENTO = ["fuente", "titulo", "autor", "tipo_fuente", "nivel", "mitologia", "url"]
CAMPOS_MANIFIESTO = ["doc_id", "fuente", "titulo", "mitologia", "url", "revid", "huella"]


def trocea(doc):
    """Fragmentos de un documento, con los datos necesarios para citarlo."""
    es_video = doc["fuente"] == "youtube"
    fragmentos = trocear_documento(doc["doc_id"], doc["texto"], marcas_de_tiempo=es_video)
    for frag in fragmentos:
        frag.update({campo: doc[campo] for campo in CAMPOS_FRAGMENTO})
        # En los vídeos la "sección" es la marca de tiempo del bloque en que empieza el fragmento
        if es_video and frag["seccion"].startswith("t="):
            frag["segundo"] = int(frag["seccion"][2:])
    return fragmentos


def construye(rutas):
    corpus = []
    for fuente in FUENTES:
        docs = lee_jsonl(rutas.processed / f"{fuente}.jsonl", f"factcheck corpus procesa {fuente}")
        corpus += [{campo: {**doc, "fuente": fuente}.get(campo) for campo in CAMPOS} for doc in docs]
    repetidos = [d for d, n in Counter(doc["doc_id"] for doc in corpus).items() if n > 1]
    if repetidos:
        raise ValueError(f"Hay doc_id repetidos: {repetidos[:10]}")
    fragmentos = [frag for doc in corpus for frag in trocea(doc)]
    escribe_jsonl(corpus, rutas.corpus)
    escribe_jsonl(fragmentos, rutas.fragmentos)
    print(f"Corpus: {len(corpus)} documentos y {len(fragmentos)} fragmentos")
    for fuente in FUENTES:
        print(f"  {fuente:10s} {sum(d['fuente'] == fuente for d in corpus):5d} documentos "
              f"{sum(f['fuente'] == fuente for f in fragmentos):6d} fragmentos")


def huella(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]


def crea_manifiesto(rutas):
    """Guarda la huella de cada documento, sin su texto: data/manifiesto_corpus.csv."""
    corpus = lee_jsonl(rutas.corpus, "factcheck corpus construye")
    with open(rutas.manifiesto, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, CAMPOS_MANIFIESTO, extrasaction="ignore", lineterminator="\n")
        escritor.writeheader()
        escritor.writerows({**doc, "huella": huella(doc["texto"])} for doc in corpus)
    print(f"Manifiesto de {len(corpus)} documentos en {rutas.manifiesto}")


def compara_manifiesto(rutas):
    """Diferencias entre el corpus local y el manifiesto: documentos que faltan, sobran o han cambiado."""
    if not rutas.manifiesto.exists():
        raise FaltanDatos(f"No existe {rutas.manifiesto}")
    with open(rutas.manifiesto, encoding="utf-8", newline="") as f:
        esperado = {fila["doc_id"]: fila["huella"] for fila in csv.DictReader(f)}
    actual = {doc["doc_id"]: huella(doc["texto"]) for doc in lee_jsonl(rutas.corpus, "factcheck corpus construye")}
    return {"faltan": sorted(set(esperado) - set(actual)),
            "sobran": sorted(set(actual) - set(esperado)),
            "cambiados": sorted(d for d in set(esperado) & set(actual) if esperado[d] != actual[d])}
