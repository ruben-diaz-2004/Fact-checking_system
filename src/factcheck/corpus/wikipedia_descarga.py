"""
Descarga de los artículos de Wikipedia (en inglés) con su API.

Por defecto se descargan los artículos del manifiesto (data/manifiesto_corpus.csv), los mismos que forman
el corpus entregado. La lista también se puede rehacer desde cero recorriendo el árbol de categorías, pero
Wikipedia cambia: saldrá otra distinta.

La API solo da el texto plano de la versión actual de un artículo. Se guarda su número de revisión, y
"factcheck corpus comprueba" dice qué artículos han cambiado respecto al corpus entregado.

La descarga se puede interrumpir y retomar: lo ya descargado no se repite.
"""

import json
import re
import time
from collections import deque

import pandas as pd
import requests
from tqdm import tqdm

from factcheck.archivos import lee_jsonl

API_URL = "https://en.wikipedia.org/w/api.php"

# Categoría raíz de cada mitología
RAICES = {
    "griega": "Category:Greek mythology",
    "romana": "Category:Roman mythology",
    "nordica": "Category:Norse mythology",
}

# Si el nombre de una subcategoría contiene alguna de estas palabras, no se entra en ella.
EXCLUIR_CATEGORIAS = [
    # cultura pop y obras modernas
    "popular culture", "in art", "arts in", "in fiction", "in literature", "works based",
    "adaptations", "films", "television", "video games", "novels", "comics",
    "operas", "ballets", "plays", "paintings", "sculptures", "music", "songs",
    "albums", "fictional", "modern", "neopagan", "heathenry",
    # geografía, arqueología y temas que se alejan del mito
    "by region", "lgbtq", "pompeii", "herculaneum", "archaeolog",
    # mantenimiento de Wikipedia y estudiosos modernos
    "wikipedia", "stubs", "images", "templates", "scholars", "translators",
]

# Si la aclaración entre paréntesis del título contiene alguna de estas palabras,
# el artículo es una obra moderna y se descarta. Ej.: "Selene (comics)".
EXCLUIR_TITULOS = [
    # tipos de obra moderna (no se incluye "play": las tragedias griegas sí nos interesan)
    "comics", "film", "painting", "sculpture", "statue", "opera", "ballet",
    "novel", "album", "song", "band", "musical", "video game", "tv series",
    "television", "character", "marvel", "dc ", "manga", "anime", "ship", "asteroid",
    "crater", "moon", "planet", "spacecraft", "software", "company", "magazine",
    # artistas cuyos cuadros y esculturas mitológicas tienen artículo propio
    "rodin", "titian", "rubens", "canova", "bernini", "botticelli", "waterhouse",
    "moreau", "poussin", "caravaggio", "rembrandt", "michelangelo", "velázquez",
    "goya", "böcklin", "dalí", "picasso", "klimt", "tintoretto", "veronese",
    "correggio", "ingres", "delacroix", "burne-jones", "leighton", "thorvaldsen",
]

PAUSA = 0.2          # segundos entre peticiones a la API
MAX_INTENTOS = 5     # reintentos si Wikipedia nos frena o falla la conexión


def peticion(sesion, params):
    """
    Hace una petición a la API con reintentos.
    Si Wikipedia responde 429 (demasiadas peticiones), espera lo que indica
    la cabecera Retry-After o, si no la hay, cada vez más (5, 10, 20... s).
    Devuelve el JSON, o None si fallan todos los intentos.
    """
    for intento in range(MAX_INTENTOS):
        try:
            resp = sesion.get(API_URL, params=params, timeout=30)
            if resp.status_code == 429:
                espera = int(resp.headers.get("Retry-After", 5 * 2 ** intento))
                print(f"  Wikipedia pide esperar: {espera} s (intento {intento + 1})")
                time.sleep(espera)
                continue
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            espera = 5 * 2 ** intento
            print(f"  Error de conexión: {e}. Reintento en {espera} s")
            time.sleep(espera)
    return None


def miembros_categoria(sesion, categoria, fallidas):
    """Devuelve todas las páginas y subcategorías de una categoría (sigue la paginación)."""
    params = {
        "action": "query",
        "list": "categorymembers",
        "cmtitle": categoria,
        "cmtype": "page|subcat",
        "cmlimit": "500",
        "format": "json",
        "maxlag": "5",  # si los servidores van cargados, la API nos pide esperar
    }
    miembros = []
    while True:
        datos = peticion(sesion, params)
        time.sleep(PAUSA)
        if datos is None or "query" not in datos:
            fallidas.append(categoria)  # la anotamos para avisar al final
            return miembros
        miembros += datos["query"]["categorymembers"]
        if "continue" not in datos:
            return miembros
        params.update(datos["continue"])  # siguiente página de resultados


def categoria_excluida(categoria):
    """True si la subcategoría es de cultura pop, arte, geografía, etc."""
    nombre = categoria.lower()
    return any(palabra in nombre for palabra in EXCLUIR_CATEGORIAS)


def titulo_excluido(titulo):
    """True si la aclaración entre paréntesis del título indica una obra moderna."""
    aclaracion = re.search(r"\(([^)]*)\)\s*$", titulo)
    if not aclaracion:
        return False
    texto = aclaracion.group(1).lower()
    return any(palabra in texto for palabra in EXCLUIR_TITULOS)


def recorrer(sesion, mitologia, raiz, profundidad_max, articulos, descartados, fallidas):
    """
    Recorre el árbol de categorías desde 'raiz' (búsqueda en anchura) y añade
    los artículos encontrados a 'articulos' (o a 'descartados' si el título no pasa el filtro).
    Devuelve cuántas categorías se visitaron y cuántas se saltaron.
    """
    cola = deque([(raiz, 0, "(raíz)")])  # (categoría, profundidad, rama de primer nivel)
    visitadas, saltadas = {raiz}, 0

    while cola:
        categoria, prof, rama = cola.popleft()
        for m in miembros_categoria(sesion, categoria, fallidas):
            titulo = m["title"]

            if m["ns"] == 0:  # es un artículo
                if titulo_excluido(titulo):
                    descartados[titulo] = {"titulo": titulo, "categoria": categoria}
                    continue
                if titulo not in articulos:
                    articulos[titulo] = {
                        "titulo": titulo,
                        "pageid": m["pageid"],
                        "mitologias": set(),
                        "profundidad": prof,
                        "rama": rama,
                        "categoria": categoria,
                    }
                articulos[titulo]["mitologias"].add(mitologia)

            elif m["ns"] == 14 and titulo not in visitadas:  # es una subcategoría
                visitadas.add(titulo)
                if categoria_excluida(titulo):
                    saltadas += 1
                elif prof + 1 <= profundidad_max:
                    # La "rama" es la subcategoría de primer nivel por la que se llegó
                    nueva_rama = titulo if prof == 0 else rama
                    cola.append((titulo, prof + 1, nueva_rama))

    return len(visitadas), saltadas


def descargar_articulo(sesion, pageid):
    """
    Pide a la API el texto plano completo de un artículo, su URL y su revisión.
    Devuelve un diccionario, o None si no se pudo descargar.
    """
    params = {
        "action": "query",
        "prop": "extracts|info|revisions",
        "pageids": pageid,
        "explaintext": 1,            # texto plano, sin HTML
        "exsectionformat": "wiki",   # secciones marcadas como == Sección ==
        "inprop": "url",
        "rvprop": "ids",
        "format": "json",
        "maxlag": "5",
    }
    for _ in range(3):
        datos = peticion(sesion, params)
        time.sleep(PAUSA)
        if datos is None:
            return None
        if "error" in datos:  # p. ej. "maxlag": los servidores van cargados
            time.sleep(5)
            continue
        pagina = datos["query"]["pages"][str(pageid)]
        if "missing" in pagina:  # el artículo ya no existe
            return None
        return {
            "pageid": pageid,
            "titulo": pagina["title"],
            "url": pagina.get("fullurl", ""),
            "revid": pagina.get("revisions", [{}])[0].get("revid"),
            "texto": pagina.get("extract", ""),
        }
    return None


def crea_sesion(contacto):
    sesion = requests.Session()
    sesion.headers["User-Agent"] = f"FactCheckingMitologia/1.0 (proyecto UC3M; {contacto})"
    return sesion


def lista(rutas, contacto, profundidad=3):
    """Rehace la lista de artículos desde las categorías: data/raw/wikipedia/lista_articulos.csv."""
    sesion = crea_sesion(contacto)
    articulos, descartados, fallidas = {}, {}, []
    for mitologia, raiz in RAICES.items():
        print(f"Recorriendo {raiz}...")
        recorrer(sesion, mitologia, raiz, profundidad, articulos, descartados, fallidas)
    df = pd.DataFrame(articulos.values())
    df["mitologias"] = df["mitologias"].apply(lambda s: ";".join(sorted(s)))
    df = df.sort_values(["mitologias", "titulo"])

    carpeta = rutas.raw / "wikipedia"
    carpeta.mkdir(parents=True, exist_ok=True)
    df.to_csv(carpeta / "lista_articulos.csv", index=False)
    pd.DataFrame(descartados.values(), columns=["titulo", "categoria"]).to_csv(carpeta / "descartados.csv", index=False)
    print(f"{len(df)} artículos, {len(descartados)} descartados por el título")
    if fallidas:
        print(f"ATENCIÓN: no se pudieron leer {len(fallidas)} categorías: {fallidas}")
    return df


def lista_del_manifiesto(rutas):
    manifiesto = pd.read_csv(rutas.manifiesto, dtype=str)
    wiki = manifiesto[manifiesto["fuente"] == "wikipedia"]
    return pd.DataFrame({"pageid": wiki["doc_id"].str.removeprefix("wiki_").astype(int), "titulo": wiki["titulo"],
                         "mitologias": wiki["mitologia"], "categoria": ""})


def descarga(rutas, contacto, rehacer_lista=False):
    """Descarga los artículos que falten: data/raw/wikipedia/articulos.jsonl."""
    articulos = lista(rutas, contacto) if rehacer_lista else lista_del_manifiesto(rutas)
    salida = rutas.raw / "wikipedia" / "articulos.jsonl"
    salida.parent.mkdir(parents=True, exist_ok=True)
    hechos = {a["pageid"] for a in lee_jsonl(salida)} if salida.exists() else set()
    pendientes = articulos[~articulos["pageid"].isin(hechos)]
    sesion, fallidos = crea_sesion(contacto), []
    with open(salida, "a", encoding="utf-8") as f:
        for fila in tqdm(pendientes.itertuples(), total=len(pendientes), desc="Wikipedia"):
            articulo = descargar_articulo(sesion, int(fila.pageid))
            if articulo is None:
                fallidos.append(fila.titulo)
                continue
            articulo["mitologias"], articulo["categoria"] = fila.mitologias, fila.categoria
            f.write(json.dumps(articulo, ensure_ascii=False) + "\n")
            f.flush()
    print(f"Wikipedia: {len(hechos) + len(pendientes) - len(fallidos)} artículos en {salida}")
    if fallidos:
        print(f"{len(fallidos)} no se han podido descargar (repite el comando para reintentarlo): {fallidos[:10]}")
