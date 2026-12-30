"""
El «mapa de pruebas»: los fragmentos que lee el verificador, con la postura que les da el LoRA.

Solo añade datos para la pantalla. Los fragmentos son los mismos que recibe qwen3:8b y el veredicto sale aparte, de
/verificar: la postura no lo cambia, y si no coinciden se enseñan los dos.
"""

import re
import time

from factcheck.postura import APOYA, CONTRADICE
from factcheck.verificacion.idioma import detecta_idioma
from factcheck.verificacion.presentacion import TEXTOS, enlace

MIN_PALABRAS = 4        # las frases más cortas no se eligen como la más cercana, salvo que no haya otra
MAX_PALABRAS, TROZO = 70, 30

# Nombre en el corpus (inglés) -> en español. Si una fuente moderna no nombra a ninguno, se dice que no consta.
AUTORES = {
    "Homer": "Homero", "Hesiod": "Hesíodo", "Pseudo-Apollodorus": "Pseudo-Apolodoro", "Apollodorus": "Apolodoro",
    "Pausanias": "Pausanias", "Hyginus": "Higino", "Ovid": "Ovidio", "Virgil": "Virgilio", "Vergil": "Virgilio",
    "Pindar": "Píndaro", "Aeschylus": "Esquilo", "Sophocles": "Sófocles", "Euripides": "Eurípides",
    "Herodotus": "Heródoto", "Diodorus Siculus": "Diodoro Sículo", "Diodorus": "Diodoro", "Plutarch": "Plutarco",
    "Strabo": "Estrabón", "Apollonius of Rhodes": "Apolonio de Rodas", "Apollonius Rhodius": "Apolonio de Rodas",
    "Callimachus": "Calímaco", "Nonnus": "Nono", "Statius": "Estacio", "Livy": "Tito Livio", "Servius": "Servio",
    "Tzetzes": "Tzetzes", "Snorri Sturluson": "Snorri Sturluson", "Snorri": "Snorri Sturluson",
    "Saxo Grammaticus": "Saxo Gramático", "Saxo": "Saxo Gramático", "Stesichorus": "Estesícoro", "Sappho": "Safo",
    "Bacchylides": "Baquílides", "Pherecydes": "Ferécides", "Hellanicus": "Helánico", "Acusilaus": "Acusilao",
    "Antoninus Liberalis": "Antonino Liberal", "Parthenius": "Partenio", "Lucian": "Luciano", "Plato": "Platón",
    "Aristotle": "Aristóteles", "Cicero": "Cicerón", "Seneca": "Séneca", "Propertius": "Propercio", "Varro": "Varrón",
    "Dionysius of Halicarnassus": "Dionisio de Halicarnaso", "Quintus Smyrnaeus": "Quinto de Esmirna",
    "Lycophron": "Licofrón", "Pliny": "Plinio", "Eustathius": "Eustacio", "Tacitus": "Tácito",
    "Adam of Bremen": "Adán de Bremen",
}
OBRAS = {
    "Iliad": "Ilíada", "Odyssey": "Odisea", "Theogony": "Teogonía", "Bibliotheca": "Biblioteca", "Fabulae": "Fábulas",
    "Metamorphoses": "Metamorfosis", "Aeneid": "Eneida", "Argonautica": "Argonáuticas", "Dionysiaca": "Dionisíacas",
    "Homeric Hymn": "Himnos homéricos", "Homeric Hymns": "Himnos homéricos", "Works and Days": "Trabajos y días",
    "Catalogue of Women": "Catálogo de las mujeres", "Poetic Edda": "Edda poética", "Prose Edda": "Edda en prosa",
    "Gylfaginning": "Gylfaginning", "Skáldskaparmál": "Skáldskaparmál", "Völuspá": "Völuspá", "Hávamál": "Hávamál",
    "Gesta Danorum": "Gesta Danorum", "Ynglinga saga": "Saga de los Ynglingos", "Völsunga saga": "Saga de los Volsungos",
}


def _alternativas(nombres):
    return "|".join(re.escape(n) for n in sorted(nombres, key=len, reverse=True))     # primero los nombres largos


_AUTOR = rf"(?P<autor>{_alternativas(AUTORES)})"
_VERBO = (r"(?:says?|said|states?|stated|writes?|wrote|tells?|told|relates?|related|reports?|reported|calls?|called|makes?|made|"
          r"mentions?|mentioned|describes?|described|names?|named|gives?|gave|claims?|claimed|records?|recorded|adds?|has|"
          r"derives?|derived|interprets?|interpreted|explains?|explained)")
# No basta con que salga el nombre: tiene que presentarse como quien lo cuenta
CITAS = [re.compile(p) for p in (
    rf"\b(?i:according to|as told by|told by|attributed to|works? of|by|in) (?:the \w+ (?:poet |author |writer |historian )?)?{_AUTOR}\b",
    rf"\b{_AUTOR}(?:,[^,.;]{{1,40}},)? (?:also |only |even )?{_VERBO}\b",
    rf"\b{_AUTOR}(?:'s|’s|'|’)(?!\w)",
    rf"\({_AUTOR}\b")]
OBRA = re.compile(rf"\b(?P<obra>{_alternativas(OBRAS)})\b")


def frases(texto):
    """
    Las frases del fragmento, copiadas tal cual. Los subtítulos de YouTube no suelen llevar puntos: lo que pasa de
    MAX_PALABRAS se parte en trozos de TROZO palabras.
    """
    salida = []
    for frase in re.split(r"(?<=[.!?;])\s+", texto):
        palabras = list(re.finditer(r"\S+", frase))
        paso = TROZO if len(palabras) > MAX_PALABRAS else max(1, len(palabras))
        for i in range(0, len(palabras), paso):
            ultima = palabras[min(i + paso, len(palabras)) - 1]
            salida.append(frase[palabras[i].start():ultima.end()])
    return salida


def frase_cercana(afirmacion, texto, parecido):
    """La frase más parecida a la afirmación. parecido(afirmacion, frases) da una puntuación por frase."""
    todas = frases(texto)
    posibles = [f for f in todas if len(f.split()) >= MIN_PALABRAS] or todas
    if len(posibles) < 2:
        return posibles[0] if posibles else ""
    puntos = list(parecido(afirmacion, posibles))
    return posibles[puntos.index(max(puntos))]


def fuente_antigua(fragmento, frase):
    """
    De qué fuente antigua se sabe que sale. "texto": el fragmento es de la obra antigua. "cita": la frase nombra a un autor
    o una obra (no garantiza que cuente ese dato: por eso se enseña la frase). None: no consta, y así se dice.
    """
    if fragmento["fuente"] == "clasicos" and fragmento.get("tipo_fuente") == "primaria" and fragmento.get("autor"):
        return {"tipo": "texto", "nombres": [fragmento["autor"]]}
    nombres = [(m.start("autor"), AUTORES[m["autor"]]) for p in CITAS for m in p.finditer(frase)]
    nombres += [(m.start(), OBRAS[m["obra"]]) for m in OBRA.finditer(frase)]
    if not nombres:
        return None
    return {"tipo": "cita", "nombres": list(dict.fromkeys(n for _, n in sorted(nombres)))}


def nombre_fuente(fragmento):
    """Los clásicos divulgativos (Bulfinch) no son una fuente antigua, y se avisa."""
    if fragmento["fuente"] == "clasicos" and fragmento.get("tipo_fuente") != "primaria":
        return f"{fragmento.get('autor') or 'Obra'} (divulgación moderna)"
    return TEXTOS["es"][fragmento["fuente"]].capitalize() if fragmento["fuente"] == "clasicos" else TEXTOS["es"][fragmento["fuente"]]


def parecido_e5(modelo):
    """Similitud con el mismo e5 del buscador: compara una afirmación en español con frases en inglés."""
    def parecido(afirmacion, lista):
        v = modelo.encode(["query: " + afirmacion, *("passage: " + f for f in lista)], normalize_embeddings=True,
                          show_progress_bar=False)
        return (v[1:] @ v[0]).tolist()
    return parecido


class Mapa:
    """clasificador es el LoRA, o None si no se ha podido cargar: entonces los fragmentos salen sin color."""

    def __init__(self, verificador, clasificador, parecido):
        self.verificador, self.clasificador, self.parecido = verificador, clasificador, parecido

    def _posturas(self, afirmacion, fragmentos):
        if self.clasificador is None or not fragmentos:
            return [None] * len(fragmentos)
        try:
            pares = [{"texto": f["texto"], "afirmacion": afirmacion} for f in fragmentos]
            return [postura for postura, _ in self.clasificador.clasifica(pares)]
        except RuntimeError as e:       # sin memoria en la gráfica, por ejemplo: mejor sin color que sin mapa
            print(f"El LoRA ha fallado: {e}")
            return [None] * len(fragmentos)

    def fragmentos(self, afirmacion):
        """Los fragmentos en el orden del buscador, de más a menos relevante."""
        inicio = time.perf_counter()
        encontrados = self.verificador.busca_pruebas(afirmacion)
        buscado = time.perf_counter()
        posturas = self._posturas(afirmacion, encontrados)
        clasificado = time.perf_counter()
        salida = []
        for puesto, (f, postura) in enumerate(zip(encontrados, posturas), 1):
            frase = frase_cercana(afirmacion, f["texto"], self.parecido)
            salida.append({"puesto": puesto, "chunk_id": f["chunk_id"], "titulo": f["titulo"], "fuente": nombre_fuente(f),
                           "seccion": f["seccion"] if f["fuente"] != "youtube" else "", "url": enlace(f),
                           "texto": f["texto"], "frase": frase, "postura": postura,
                           "fuente_antigua": fuente_antigua(f, frase)})
        return {"afirmacion": afirmacion, "idioma": detecta_idioma(afirmacion), "fragmentos": salida,
                "enfrentadas": {APOYA, CONTRADICE} <= set(posturas), "con_postura": None not in posturas,
                "segundos": {"busqueda": round(buscado - inicio, 2), "postura": round(clasificado - buscado, 2)}}


def crea_mapa(config, verificador):
    """Carga el LoRA junto al e5 del buscador y hace una consulta de calentamiento, sin llamar al LLM."""
    import torch

    from factcheck.postura import evalua
    try:
        clasificador = evalua.crea("lora", config)
    except (ImportError, OSError, RuntimeError, ValueError) as e:
        print(f"AVISO: no se ha podido cargar el LoRA y los fragmentos saldrán sin color. {type(e).__name__}: {e}")
        clasificador = None
    mapa = Mapa(verificador, clasificador, parecido_e5(verificador.buscador.buscadores[1].modelo))
    mapa.fragmentos("Zeus is the king of the gods")
    if torch.cuda.is_available():
        total = torch.cuda.get_device_properties(0).total_memory
        print(f"Memoria de la gráfica: {torch.cuda.max_memory_reserved() / 2 ** 20:.0f} MiB de {total / 2 ** 20:.0f} "
              "(e5 y LoRA a la vez)")
    return mapa
