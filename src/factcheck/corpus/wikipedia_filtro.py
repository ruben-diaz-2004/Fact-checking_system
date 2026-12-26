"""
Decide qué artículos de Wikipedia quedan fuera de tema: data/wikipedia_excluidos.csv.

Dentro quedan los mitos (personajes, relatos, lugares, culto) y los textos antiguos. Fuera, las obras modernas,
lo que solo lleva un nombre mitológico, las personas históricas, el folklore posterior y otras mitologías.

    1. Un LLM clasifica cada artículo por su título y su introducción.
    2. Una regla rescata los que quitó si su primera frase dice "Greek / Roman / Norse... mythology".
    3. Las 255 etiquetas hechas a mano (data/etiquetas_wikipedia.csv) mandan sobre lo anterior.

En los 100 artículos de validación la decisión acierta el 96 %. Se probó también un rescate con una segunda
pregunta al LLM, pero devolvía más de la mitad del ruido y se descartó.
"""

import csv
import re
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
from tqdm import tqdm

from factcheck.archivos import FaltanDatos, lee_jsonl
from factcheck.corpus.wikipedia_limpieza import limpia_articulos

PALABRAS_INTRO = 250
MODELO = "llama3.1:8b"

# "Greek mythology", "ancient Roman religion", "Norse myth", "Germanic heroic legend"...
REGLA = re.compile(r"\b(greek|roman|norse|nordic|germanic|greco-roman)\s+(heroic\s+)?"
                   r"(mythology|religion|legend|legends|myth|myths)\b", re.I)

PROMPT = """You are filtering a document collection for a fact-checking system about Greek, Roman and Norse mythology.
Decide whether this Wikipedia article is IN or OUT of scope.

IN: the article is about the myths themselves or their ancient context:
- gods, heroes, mythical characters and creatures, myths and legends
- mythical or ancient places, cults, rituals, sanctuaries, oracles, ancient religious objects
- ancient texts and authors that tell the myths (Homer, Hesiod, Ovid, Virgil, Catullus, the Eddas, the sagas...), their characters and episodes, and scholarship about them
- Germanic heroic legend closely tied to Norse myth (Völsung cycle, Beowulf)

OUT:
- modern works inspired by myths: paintings, sculptures, fountains, operas, plays, novels, films, comics, games (even if the article retells the myth)
- things that only carry a mythological name: asteroids, buildings, scientific theories, given names, animal breeds, companies
- real historical people (emperors, saints, kings) and historical events
- later folklore and fairy tales (Grimm tales, ghosts, household spirits, medieval ballads)
- other mythologies and religions (Arabian, Celtic, Egyptian, Christian...) and general concepts shared by many religions

Answer only with JSON: {{"label": "IN" or "OUT", "reason": "a few words"}}

Title: {titulo}
Article (beginning): {texto}"""


def principio(texto, n=PALABRAS_INTRO):
    """La introducción del artículo; si es muy corta, también lo que sigue."""
    intro = texto.split("\n== ")[0]
    if len(intro.split()) < 60:
        intro = texto
    palabras = intro.split()
    return " ".join(palabras[:n]) + (" [...]" if len(palabras) > n else "")


def primera_frase(texto):
    return re.split(r"(?<=[.!?])\s", principio(texto, 60), maxsplit=1)[0]


def clasifica(rutas, llm, hilos=1, modelo=MODELO):
    """Paso 1: pregunta al LLM por cada artículo que aún no está clasificado (unas 4.900 llamadas)."""
    articulos = lee_jsonl(rutas.raw / "wikipedia" / "articulos.jsonl", "factcheck corpus descarga wikipedia --rehacer-lista")
    docs, _ = limpia_articulos(articulos)
    salida = rutas.processed / "clasificacion_wikipedia.csv"
    hechos = set(pd.read_csv(salida)["doc_id"]) if salida.exists() else set()
    pendientes = [d for d in docs if d["doc_id"] not in hechos]

    def pregunta(doc):
        datos = llm.pregunta(PROMPT.format(titulo=doc["titulo"], texto=principio(doc["texto"])), modelo, 0).json()
        etiqueta = "fuera" if str(datos.get("label", "")).upper() == "OUT" else "dentro"
        return [doc["doc_id"], doc["titulo"], etiqueta, str(datos.get("reason", ""))]

    nuevo = not salida.exists()
    with open(salida, "a", newline="", encoding="utf-8") as f, ThreadPoolExecutor(hilos) as ejecutor:
        escritor = csv.writer(f)
        if nuevo:
            escritor.writerow(["doc_id", "titulo", "etiqueta", "motivo"])
        for fila in tqdm(ejecutor.map(pregunta, pendientes), total=len(pendientes), desc="Clasificando"):
            escritor.writerow(fila)
            f.flush()


def decide(rutas):
    """Pasos 2 y 3: regla y etiquetas manuales. Escribe data/wikipedia_excluidos.csv."""
    clasificacion = rutas.processed / "clasificacion_wikipedia.csv"
    if not clasificacion.exists():
        raise FaltanDatos(f"No existe {clasificacion}. Se crea con: factcheck corpus filtra-wikipedia --clasifica")
    textos = {f"wiki_{a['pageid']}": a.get("texto") or ""
              for a in lee_jsonl(rutas.raw / "wikipedia" / "articulos.jsonl", "factcheck corpus descarga wikipedia")}
    df = pd.read_csv(clasificacion)[["doc_id", "titulo", "etiqueta", "motivo"]]
    df = df.rename(columns={"etiqueta": "llm", "motivo": "motivo_llm"})
    rescatado = df["doc_id"].map(lambda d: bool(REGLA.search(primera_frase(textos.get(d, "")))))
    df["automatica"] = df["llm"].where(~rescatado, "dentro")

    manual = pd.read_csv(rutas.datos / "etiquetas_wikipedia.csv")[["doc_id", "etiqueta", "conjunto", "motivo"]]
    df = df.merge(manual, on="doc_id", how="left")
    validacion = df[df["conjunto"] == "validacion"]
    if len(validacion):
        acierto = (validacion["automatica"] == validacion["etiqueta"]).mean()
        print(f"Acierto en los {len(validacion)} artículos de validación: {100 * acierto:.0f} %")

    fuera = df[df["etiqueta"].fillna(df["automatica"]) == "fuera"].copy()
    fuera["decidido_por"] = fuera["etiqueta"].notna().map({True: "revisión manual", False: "clasificador (LLM)"})
    con_motivo = fuera["motivo"].fillna("").str.strip() != ""
    fuera["motivo"] = fuera["motivo"].where(con_motivo, fuera["motivo_llm"]).fillna("")
    fuera["palabras"] = fuera["doc_id"].map(lambda d: len(textos.get(d, "").split()))
    fuera[["doc_id", "titulo", "decidido_por", "motivo", "palabras"]].sort_values("titulo").to_csv(
        rutas.datos / "wikipedia_excluidos.csv", index=False)
    print(f"Excluidos: {len(fuera)} de {len(df)} artículos")
