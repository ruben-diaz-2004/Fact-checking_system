"""
Búsqueda densa: un embedding por fragmento, guardado en la base de datos vectorial Chroma.

Cada modelo tiene su colección (fragmentos_e5, fragmentos_bge), con índice HNSW y distancia coseno. Junto a cada
vector van el texto y los datos para citar. E5 y BGE esperan un prefijo distinto en documentos y consultas.
"""

import numpy as np

from factcheck.archivos import FaltanDatos, lee_jsonl
from factcheck.corpus.preprocesado import con_titulo

LOTE_CHROMA = 5000          # Chroma no admite añadir más de unos 5.400 vectores de una vez
MAX_TOKENS = 512
METADATOS = ["doc_id", "fuente", "titulo", "tipo_fuente", "nivel", "seccion", "url", "segundo"]


def nombre_coleccion(clave):
    return f"fragmentos_{clave}"


def carga_modelo(nombre):
    """Usa la copia local del modelo; solo lo descarga de Hugging Face la primera vez."""
    from sentence_transformers import SentenceTransformer
    from transformers.utils import logging
    logging.disable_progress_bar()
    try:
        modelo = SentenceTransformer(nombre, local_files_only=True)
    except (OSError, ValueError):
        print(f"Descargando el modelo {nombre} (solo la primera vez)...")
        modelo = SentenceTransformer(nombre)
    modelo.max_seq_length = MAX_TOKENS
    return modelo


def abre_chroma(ruta):
    import chromadb
    from chromadb.config import Settings
    return chromadb.PersistentClient(path=str(ruta), settings=Settings(anonymized_telemetry=False))


class BuscadorDenso:
    def __init__(self, coleccion, clave, embeddings, ruta_chroma):
        crear = f"factcheck indexa --modelo {clave}"
        if not ruta_chroma.exists():
            raise FaltanDatos(f"No existe la base vectorial {ruta_chroma}. Se crea con: {crear}")
        nombre = nombre_coleccion(clave)
        cliente = abre_chroma(ruta_chroma)
        if nombre not in [c.name for c in cliente.list_collections()]:
            raise FaltanDatos(f"La base vectorial no tiene la colección {nombre}. Se crea con: {crear}")
        self.vectores = cliente.get_collection(nombre)
        if self.vectores.count() != len(coleccion):
            raise FaltanDatos(f"{nombre} tiene {self.vectores.count()} vectores y el corpus {len(coleccion)} "
                              f"fragmentos. Hay que rehacerla con: {crear}")
        self.fila_de_chunk = coleccion.fila_de_chunk
        self.prefijo = embeddings.prefijo_consulta
        self.modelo = carga_modelo(embeddings.nombre)

    def busca(self, consulta, n):
        vector = self.modelo.encode([self.prefijo + consulta], normalize_embeddings=True, show_progress_bar=False)
        res = self.vectores.query(query_embeddings=vector.tolist(), n_results=min(n, len(self.fila_de_chunk)),
                                  include=["distances"])
        return [self.fila_de_chunk[chunk_id] for chunk_id in res["ids"][0]]


def indexa(config, clave, lote=64):
    """Calcula los embeddings de todos los fragmentos y rehace la colección de ese modelo."""
    embeddings = config.embeddings[clave]
    fragmentos = lee_jsonl(config.rutas.fragmentos, "factcheck corpus construye")
    modelo = carga_modelo(embeddings.nombre)
    print(f"{len(fragmentos)} fragmentos con {embeddings.nombre} en {modelo.device}")
    if modelo.device.type == "cuda":
        modelo.half()           # media precisión, para ir más rápido
    vectores = modelo.encode([embeddings.prefijo_documento + con_titulo(f) for f in fragmentos], batch_size=lote,
                             normalize_embeddings=True, show_progress_bar=True).astype(np.float32)

    # La colección antigua no se borra hasta tener los vectores nuevos
    cliente, nombre = abre_chroma(config.rutas.chroma), nombre_coleccion(clave)
    if nombre in [c.name for c in cliente.list_collections()]:
        cliente.delete_collection(nombre)
    coleccion = cliente.create_collection(nombre, metadata={"modelo": embeddings.nombre},
                                          configuration={"hnsw": {"space": "cosine"}})
    for i in range(0, len(fragmentos), LOTE_CHROMA):
        parte = fragmentos[i:i + LOTE_CHROMA]
        # Chroma no admite valores nulos en los metadatos
        coleccion.add(ids=[f["chunk_id"] for f in parte], embeddings=vectores[i:i + LOTE_CHROMA].tolist(),
                      documents=[f["texto"] for f in parte],
                      metadatas=[{c: "" if f.get(c) is None else f[c] for c in METADATOS} for f in parte])
    print(f"Colección {nombre}: {coleccion.count()} vectores")
