"""
World History Encyclopedia (WHE), con licencia CC BY-NC-SA 4.0.

El sitio ofrece cada página en Markdown añadiendo ".md" a su URL y pide como mucho una petición por segundo.

data/whe_paginas.csv fija qué páginas forman el corpus y el identificador de cada una. Antes el identificador
era la posición en el índice del sitio, y si WHE añadía una página cambiaban todos los siguientes.
"actualiza_lista" busca páginas nuevas sin tocar los identificadores que ya existen.

Cómo se eligieron las páginas:
  - Definiciones (/Zeus/): si su nombre coincide con el título de un artículo de nuestra lista de Wikipedia.
  - Artículos (/article/123/titulo/): si su título contiene palabras de nuestras mitologías y ninguna de la
    lista de descarte. Las listas se ajustaron revisando a mano todos los candidatos.
"""

import hashlib
import re
import time

import pandas as pd
import requests
from tqdm import tqdm

from factcheck.archivos import escribe_jsonl

BASE = "https://www.worldhistory.org"
PAUSA = 1.1   # WHE pide como máximo una petición por segundo

# Páginas generales que entran siempre
SEMILLAS = ["Greek_Mythology", "Norse_Mythology", "Roman_Mythology", "Greek_Religion",
            "Roman_Religion", "Norse_Religion", "Mythology"]

# Palabras (enteras) que delatan un artículo de nuestras mitologías, en la URL del artículo.
# Se comparan palabras completas, no trozos: así "authority" no cuenta como "thor".
PALABRAS_SI = {
    "myth", "myths", "mythology", "mythological", "god", "gods", "goddess", "goddesses",
    "titan", "titans", "hero", "heroes", "olympian", "trojan", "troy", "iliad", "odyssey",
    "aeneid", "hercules", "heracles", "zeus", "hera", "athena", "athenas", "apollo", "artemis",
    "aphrodite", "dionysus", "hades", "persephone", "demeter", "poseidon", "hermes", "medusa",
    "perseus", "theseus", "minotaur", "jason", "argonauts", "odin", "thor", "loki", "freyja",
    "frigg", "baldr", "ragnarok", "valhalla", "valkyrie", "yggdrasil", "edda", "jupiter", "juno",
    "venus", "mars", "minerva", "ovid", "hesiod", "homer", "prometheus", "pandora", "eleusinian",
    "laocoon", "norse",
}
# ... y palabras que lo descartan: otras mitologías, historia, arqueología, arte, reseñas...
# (lista ajustada tras revisar a mano los candidatos el 12-nov-2026)
PALABRAS_NO = {
    "egypt", "egyptian", "mesopotamia", "sumer", "babylon", "gilgamesh", "etana", "adapa",
    "cherokee", "kiowa", "aztec", "maya", "hindu", "chinese", "japan", "celtic",
    "temple", "statues", "phidias", "milo", "review", "interview", "diet", "pets", "america",
    "greenland", "juneteenth", "alamo", "scotland", "glastonbury", "unicorn", "discovery",
    "caesar", "desecration", "menacing", "rediscovering",
    "china", "persian", "ninkasi", "alexander", "aegina",
}

# Definiciones que coinciden con algún título de Wikipedia pero no son mitología
# (personajes y lugares históricos, otras religiones, comedias...). Revisión manual del 12-nov-2026.
EXCLUIR_DEFINICIONES = {
    "mycenae", "aegina", "julius_caesar", "mark_antony", "tiryns", "epidaurus", "thera", "nemea",
    "parthenon", "erechtheion", "sounion", "delos", "naxos", "plataea", "marathon", "sparta",
    "piraeus", "corcyra", "elagabalus", "alexander_the_great", "gortyn", "isis", "osiris",
    "peloponnesian_league", "pyrrhus", "horus", "lysander", "kos", "melqart", "tegea",
    "memphis_(ancient_egypt)", "etruscan_religion", "crete", "lucius_tarquinius_superbus", "apis",
    "beowulf", "marcus_claudius_marcellus", "the_frogs", "mount_athos", "augustus",
    "colossus_of_rhodes", "yahweh", "thesmophoriazusae", "plutus_(play)", "side", "phrygia",
    "herculaneum", "argos", "persepolis", "melusine", "serapis", "empedocles",
    "archelaus_(philosopher)", "argead_dynasty", "brunhilda_of_austrasia", "croesus", "lycurgus",
    "orichalcum", "plato", "antinous", "cyrene", "cato_the_elder", "arsinoe_iv", "the_tempest",
}


def normalizar(texto):
    """'Mars_(mythology)' / 'Mars (mythology)' / 'mars' -> 'mars'."""
    texto = re.sub(r"\(.*?\)", "", texto.lower())
    texto = re.sub(r"[_\-]", " ", texto)
    return " ".join(re.sub(r"[^\w\s]", "", texto).split())


NORDICAS = {"norse", "viking", "vikings", "odin", "thor", "loki", "freyja", "frigg", "baldr", "ragnarok", "valhalla",
            "valkyrie", "valkyries", "yggdrasil", "edda"}
ROMANAS = {"roman", "romans", "jupiter", "juno", "venus", "mars", "minerva", "aeneid", "ovid"}


def mitologia_por_palabras(nombre):
    """Asigna mitología a una página por las palabras enteras de su URL ("authority" no es "thor")."""
    palabras = set(re.split(r"[-_]+", nombre.lower()))
    if palabras & NORDICAS:
        return "nordica"
    return "griega;romana" if palabras & ROMANAS else "griega"


def elige_paginas(sesion, lista_wikipedia):
    """Descarga el índice del sitio y elige las páginas de mitología."""
    resp = sesion.get(f"{BASE}/sitemap.txt", timeout=60)
    resp.raise_for_status()
    urls = [u.strip() for u in resp.text.split("\n") if u.strip().startswith(BASE)]

    # Títulos de Wikipedia normalizados -> mitologías
    wiki = pd.read_csv(lista_wikipedia)
    titulos_wiki = dict(zip(wiki["titulo"].map(normalizar), wiki["mitologias"]))

    candidatos = []
    for url in urls:
        ruta = url[len(BASE):].strip("/")
        partes = ruta.split("/")
        if len(partes) == 1 and partes[0]:                      # definición: /Zeus/
            if partes[0].lower() in EXCLUIR_DEFINICIONES:
                continue
            clave = normalizar(partes[0])
            if partes[0] in SEMILLAS:
                mito = mitologia_por_palabras(partes[0])
            elif clave in titulos_wiki:
                mito = titulos_wiki[clave]
            else:
                continue
            candidatos.append({"url": url, "tipo": "definicion", "nombre": partes[0], "mitologia": mito})
        elif len(partes) == 3 and partes[0] == "article":       # artículo: /article/123/titulo/
            slug = partes[2].lower()
            palabras = set(slug.split("-"))
            if palabras & PALABRAS_SI and not palabras & PALABRAS_NO:
                candidatos.append({"url": url, "tipo": "articulo", "nombre": partes[2],
                                   "mitologia": mitologia_por_palabras(slug)})

    return pd.DataFrame(candidatos).drop_duplicates("url")


def limpiar_markdown(md):
    """
    Convierte el Markdown de WHE en texto limpio:
    quita la cabecera YAML, las imágenes, los enlaces (deja el texto), y todo lo
    que va desde "Editorial Review" o "Bibliography" (bibliografía, autor, citas, licencia).
    Los títulos de sección se pasan al formato == Sección == que entiende troceo.py.
    Devuelve (título, autor, texto).
    """
    titulo = autor = ""
    cabecera = re.match(r"^---\n(.*?)\n---\n", md, flags=re.S)
    if cabecera:
        for linea in cabecera.group(1).split("\n"):
            if linea.startswith("title:"):
                titulo = linea[6:].strip()
            elif linea.startswith("author:"):
                autor = linea[7:].strip()
        md = md[cabecera.end():]

    lineas, saltar = [], False
    for linea in md.split("\n"):
        if re.match(r"^#+\s*(Editorial Review|Bibliography|About the Author)", linea):
            break                                           # a partir de aquí ya no es el artículo
        if re.match(r"^#+\s*(Sponsorship Message|Book Promotion)", linea):
            saltar = True                                   # bloque publicitario (con su CSS): se salta...
            continue
        if saltar and not re.match(r"^#{2,6}\s", linea):
            continue                                        # ...hasta la siguiente sección
        saltar = False
        if "![" in linea or linea.startswith("_Authored by"):
            continue                                        # imágenes y firma
        m = re.match(r"^(#{2,6})\s*(.+)$", linea)
        if m:                                               # título de sección
            linea = f"== {m.group(2).strip('* ')} =="
        elif linea.startswith("# "):                        # título principal: ya lo tenemos
            continue
        linea = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", linea)   # [texto](url) -> texto
        linea = re.sub(r"[*_`>]", "", linea)                       # negritas, cursivas, citas
        lineas.append(linea.strip())
    texto = re.sub(r"\n{3,}", "\n\n", "\n".join(lineas)).strip()
    return titulo, autor, texto


def id_de_url(url):
    """Identificador de una página nueva: depende solo de su URL."""
    return "whe_" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:10]


def crea_sesion():
    sesion = requests.Session()
    sesion.headers["User-Agent"] = "FactCheckingMitologia/1.0 (proyecto UC3M)"
    return sesion


def combina_lista(actuales, elegidas):
    """Añade a la lista las páginas nuevas. Las que ya estaban conservan su identificador."""
    nuevas = elegidas[~elegidas["url"].isin(actuales["url"])].copy()
    nuevas["doc_id"] = nuevas["url"].map(id_de_url)
    return pd.concat([actuales, nuevas[actuales.columns]], ignore_index=True)


def actualiza_lista(rutas):
    """Busca páginas nuevas en el índice del sitio y las añade a data/whe_paginas.csv."""
    ruta = rutas.datos / "whe_paginas.csv"
    actuales = pd.read_csv(ruta)
    completa = combina_lista(actuales, elige_paginas(crea_sesion(), rutas.raw / "wikipedia" / "lista_articulos.csv"))
    completa.to_csv(ruta, index=False)
    print(f"WHE: {len(completa) - len(actuales)} páginas nuevas (revísalas en {ruta})")


def descarga(rutas):
    """Descarga las páginas que falten de data/whe_paginas.csv."""
    carpeta = rutas.raw / "whe" / "paginas"
    carpeta.mkdir(parents=True, exist_ok=True)
    sesion, fallidas, paginas = crea_sesion(), [], pd.read_csv(rutas.datos / "whe_paginas.csv")
    for fila in tqdm(paginas.itertuples(), total=len(paginas), desc="WHE"):
        ruta = carpeta / f"{fila.doc_id}.md"
        if ruta.exists():
            continue
        try:
            resp = sesion.get(fila.url + ".md", timeout=60)
            resp.raise_for_status()
            ruta.write_text(resp.text, encoding="utf-8")
        except requests.RequestException as e:
            fallidas.append(f"{fila.url}: {e}")
        time.sleep(PAUSA)
    print(f"WHE: {len(paginas) - len(fallidas)} de {len(paginas)} páginas descargadas")
    for f in fallidas[:10]:
        print(f"  {f}")


def procesa(rutas):
    """Páginas descargadas -> data/processed/whe.jsonl."""
    docs = []
    for fila in pd.read_csv(rutas.datos / "whe_paginas.csv").itertuples():
        ruta = rutas.raw / "whe" / "paginas" / f"{fila.doc_id}.md"
        if not ruta.exists():
            continue
        titulo, autor, texto = limpiar_markdown(ruta.read_text(encoding="utf-8"))
        if len(texto.split()) < 30:
            continue
        docs.append({"doc_id": fila.doc_id, "titulo": titulo or fila.nombre, "obra": "World History Encyclopedia",
                     "autor": autor, "tipo_fuente": "divulgativa", "mitologia": fila.mitologia, "url": fila.url,
                     "texto": texto})
    escribe_jsonl(docs, rutas.processed / "whe.jsonl")
    print(f"WHE: {len(docs)} documentos")
