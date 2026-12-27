"""
Propone las afirmaciones candidatas del conjunto de test, que después pasan por revisores.py y revision_test.py.

Las escribe gemma3:4b, que no es ninguno de los modelos evaluados. Pedirle de una vez una afirmación falsa daba
muchas que eran ciertas o absurdas, así que la tarea va por pasos y lo que se puede se hace por código:

    verdadero        el LLM elige una frase del fragmento y la cuenta con sus palabras
    falso            lo mismo, y el código cambia un personaje por otro del mismo género: el que propone el LLM o, si
                     no vale, otro del mismo fragmento. Sin esa regla salían cosas como "su hija Jasón"
    depende          dos documentos dan valores distintos (ver wikidata.py); se afirma una de las versiones con una
                     plantilla, porque el LLM añadía adornos que no están en las fuentes
    sin_informacion  el LLM propone un detalle de un personaje que el fragmento no cuenta y se busca en todo el
                     corpus: solo se queda si ninguno de los fragmentos más parecidos lo resuelve

Todo se escribe primero en inglés, el idioma del corpus, y el LLM traduce la mitad con los nombres españoles de
Wikidata, porque los suyos no eran de fiar. Ninguna candidata se pasa por el
verificador ni se descarta por lo que este respondería: solo por las reglas de este archivo.
"""

import random
import re
from collections import Counter

from factcheck.evaluacion.candidatas import solape
from factcheck.verificacion.verificador import es_literal

MODELO = "gemma3:4b"
ETIQUETAS_TEST = ["verdadero", "falso", "depende", "sin_informacion"]
IDIOMAS = ["en", "es"]
FUENTES = ["clasicos", "wikipedia", "whe", "youtube"]
MIN_PALABRAS = 120
MAX_SOLAPE = 0.65       # proporción de palabras (sin contar nombres propios) copiadas de la frase de apoyo
MAX_PARECIDO = 0.90     # similitud e5 con las afirmaciones de ajuste y con las candidatas ya elegidas
N_BUSQUEDA = 8          # fragmentos de cada buscador que se miran para "sin información"

REGLAS = """- It is about what happens in the myths (who, whose, where, how, why), not about the text, its author, scholars, words, artworks or videos.
- One single fact, in one plain sentence of 6 to 18 words, without decorative adjectives. Always say the names: never "he", "a king" or "the hero".
- It is not something everybody knows (not "Zeus is a god")."""

PROMPT_HECHO = """You write test items for a fact-checking system about Greek, Roman and Norse mythology.

Passage from "{titulo}":
{texto}

Choose the most interesting fact of a myth told in the passage and write it as a statement in English.
""" + REGLAS + """
- Use your own words. Do not copy expressions of the sentence, except names.

Then choose the key detail of your statement (a name, a place, a relationship, an object or a number) and a wrong value that somebody could confuse with it: the same kind of thing, taken from the same story, but clearly not true according to the passage.

If the passage does not tell facts of a myth, answer {{"usable": false}}. Otherwise answer only with JSON:
{{"usable": true, "statement": "...", "detail": "the exact words of your statement", "wrong_detail": "..."}}

Example: {{"usable": true, "statement": "Daedalus built the labyrinth where the Minotaur was kept", "detail": "Daedalus", "wrong_detail": "Hephaestus"}}"""

PROMPT_NO_CUBIERTO = """You write test items for a fact-checking system about Greek, Roman and Norse mythology.

Passage from "{titulo}":
{texto}

Write a statement in English about {personaje} that sounds believable but that the passage does NOT tell, neither to confirm it nor to deny it. It must be about this kind of detail: {detalle}.
""" + REGLAS + """
- Name {personaje} in the statement and be concrete: a name, a number, a place or an object that could be checked.
- Do not contradict the passage.

Answer only with JSON: {{"statement": "..."}}"""

PROMPT_CUBIERTO = """Passages:

{pasajes}

Statement: {afirmacion}

Does any passage say, or let us deduce, whether the statement is true or false? A passage that only mentions the same characters is not enough.
Answer only with JSON: {{"settled": true or false, "passage": number or null}}"""

DETALLES = [
    "a gift that this character received from another one", "who taught this character a skill",
    "how many years something lasted", "the animal that accompanied this character",
    "the place where this character spent the childhood", "what this character asked an oracle",
    "a promise that this character made to another one", "the name of the horse, ship or weapon of this character",
    "a contest that this character won or lost", "who was the nurse or servant of this character",
]

PROMPT_QUIEN = """Sentence: {frase}

According only to this sentence, {pregunta} If the sentence does not say it, answer null.
Answer only with JSON: {{"answer": "name" or null}}"""

PROMPT_TRADUCE = """Translate this statement about mythology into natural Spanish from Spain. Keep the meaning exactly, even if it is false: do not correct it and do not add anything.
Use these Spanish names: {nombres}.

Statement: {texto}

Answer only with JSON: {{"spanish": "..."}}"""

PREGUNTAS = {"padre": "who was the father of {S}?", "madre": "who was the mother of {S}?", "muerto por": "who killed {S}?"}
# relación -> idioma -> formas de decirla
PLANTILLAS = {
    "padre": {"en": ["The father of {S} was {V}.", "{V} was the father of {S}."],
              "es": ["El padre de {S} fue {V}.", "{V} fue el padre de {S}."]},
    "madre": {"en": ["The mother of {S} was {V}.", "{V} was the mother of {S}."],
              "es": ["La madre de {S} fue {V}.", "{V} fue la madre de {S}."]},
    "muerto por": {"en": ["{S} was killed by {V}.", "{V} killed {S}."],
                   "es": ["{S} murió a manos de {V}.", "{V} mató a {S}."]},
}
SOBRE_EL_TEXTO = re.compile(r"\b(passage|text|author|story says|according to|scholar|translat|video|chapter|poem|book|"
                            r"painting|statue|depict|represent|symboli|temple of|inscription|etymolog|word|name means)", re.I)


def frases(texto):
    return [f.strip() for f in re.split(r"(?<=[.!?])\s+", texto) if len(f.split()) >= 5]


def sin_nombres(texto):
    """Quita las palabras con mayúscula: los nombres propios hay que repetirlos."""
    return " ".join(p for p in texto.split() if not p[:1].isupper())


def raices(texto):
    return {p[:5].lower() for p in re.findall(r"\w{4,}", texto)}


def motivo_de_descarte(afirmacion, apoyo=""):
    """Por qué no vale una candidata, o None. Son reglas de forma, no de contenido."""
    palabras = afirmacion.split()
    if not 4 <= len(palabras) <= 22:
        return "longitud"
    if SOBRE_EL_TEXTO.search(afirmacion):
        return "habla del texto y no del mito"
    if re.match(r"(He|She|It|They|His|Her|Their|An?|Some)\b", afirmacion):
        return "no dice de quién habla"
    if apoyo and solape(sin_nombres(afirmacion), apoyo) > MAX_SOLAPE:
        return "copia las palabras del fragmento"
    return None


class Generador:
    """
    Reúne lo que necesita la generación. `parecido(texto, textos)` devuelve la similitud máxima con una lista, y
    `buscadores` son los que se usan para comprobar que algo no está en el corpus.
    """

    def __init__(self, coleccion, buscadores, llm, parecido, ajuste, queries, nombres, generos, semilla=0):
        self.coleccion = coleccion
        self.buscadores = buscadores
        self.llm = llm
        self.parecido = parecido
        self.nombres = nombres          # nombre inglés -> español
        self.generos = generos          # personaje -> "m" o "f"
        self.azar = random.Random(semilla)
        self.textos = [a["afirmacion"] for a in ajuste] + [q["query"] for q in queries]
        self.textos.append("Daedalus built the labyrinth where the Minotaur was kept")      # el ejemplo del prompt
        # Ni los documentos ni los personajes principales del conjunto de ajuste
        self.docs = {d for x in [*ajuste, *queries] for d in x["relevant_ids"]}
        self.texto_ajuste = " ".join(a["afirmacion"] for a in ajuste)
        self.descartes = Counter()

    def json(self, prompt, temperatura=0.4, **valores):
        return self.llm.pregunta(prompt.format(**valores), MODELO, temperatura).json()

    def acepta(self, afirmacion, apoyo=""):
        motivo = motivo_de_descarte(afirmacion, apoyo)
        if motivo is None and self.parecido(afirmacion, self.textos) > MAX_PARECIDO:
            motivo = "se parece a otra o a las de ajuste"
        if motivo:
            self.descartes[motivo] += 1
        return motivo is None

    def fragmentos(self):
        """Fragmentos al azar, alternando las fuentes y sin repetir documento."""
        montones = {}
        for fuente in FUENTES:
            posibles = [f for f in self.coleccion.fragmentos if f["fuente"] == fuente and f["n_palabras"] >= MIN_PALABRAS]
            self.azar.shuffle(posibles)
            montones[fuente] = posibles
        while any(montones.values()):
            for monton in montones.values():
                while monton:
                    f = monton.pop()
                    if f["doc_id"] not in self.docs:
                        self.docs.add(f["doc_id"])
                        yield f
                        break

    def hecho(self, fragmento, etiqueta):
        """Una afirmación verdadera o falsa a partir de un fragmento, o None."""
        d = self.json(PROMPT_HECHO, titulo=fragmento["titulo"], texto=fragmento["texto"])
        dicho, detalle, otro = (str(d.get(c) or "").strip() for c in ("statement", "detail", "wrong_detail"))
        lista = frases(fragmento["texto"])
        if not d.get("usable") or not dicho or not lista:
            self.descartes["el LLM no da un hecho utilizable"] += 1
            return None
        apoyo = max(lista, key=lambda f: self.parecido(dicho, [f]))     # la frase más parecida del fragmento
        afirmacion = dicho
        if etiqueta == "falso":
            cambio = self.otro_personaje(dicho, detalle, otro, fragmento["texto"])
            if cambio is None:
                self.descartes["no hay un personaje que cambiar por otro"] += 1
                return None
            afirmacion = re.sub(rf"\b{re.escape(cambio[0])}\b", cambio[1], dicho)
        if not self.acepta(afirmacion, apoyo):
            return None
        return {"afirmacion_en": afirmacion, "dato": dicho if etiqueta == "falso" else "",
                "frases": [apoyo], "chunks": [fragmento["chunk_id"]]}

    def otro_personaje(self, dicho, detalle, otro, texto):
        """(personaje de la afirmación, otro del mismo género que no salga en ella), o None."""
        def en_orden(primero, donde):
            """Los personajes nombrados, del más al menos repetido, empezando por el que propone el LLM."""
            nombrados = Counter(n for n in re.findall(r"\b[A-Z]\w+", donde) if n in self.generos)
            return [n for n in dict.fromkeys([primero, *(n for n, _ in nombrados.most_common())]) if n in self.generos]
        for viejo in en_orden(detalle, dicho):
            for nuevo in en_orden(otro, texto):
                if (self.generos[viejo] == self.generos[nuevo] and not raices(nuevo) & raices(dicho)
                        and len(re.findall(rf"\b{re.escape(viejo)}\b", dicho)) == 1):
                    return viejo, nuevo
        return None

    def no_cubierto(self, fragmento):
        """Un detalle que no está en el corpus, después de buscarlo con todos los buscadores."""
        presentes = Counter(n for n in re.findall(r"\b[A-Z]\w{2,}", fragmento["texto"]) if n in self.nombres)
        if not presentes:
            self.descartes["el fragmento no nombra a ningún personaje"] += 1
            return None
        personaje = self.azar.choice([n for n, _ in presentes.most_common(3)])
        d = self.json(PROMPT_NO_CUBIERTO, 0.7, titulo=fragmento["titulo"], texto=fragmento["texto"],
                      personaje=personaje, detalle=self.azar.choice(DETALLES))
        afirmacion = str(d.get("statement") or "").strip()
        if personaje not in afirmacion:
            self.descartes["no nombra al personaje"] += 1
            return None
        if not self.acepta(afirmacion):
            return None
        filas = list(dict.fromkeys(f for b in self.buscadores for f in b.busca(afirmacion, N_BUSQUEDA)))
        encontrados = [self.coleccion.fragmentos[f] for f in filas]
        for i in range(0, len(encontrados), 4):
            pasajes = "\n\n".join(f"[{n}] {f['titulo']}: {f['texto']}" for n, f in enumerate(encontrados[i:i + 4], 1))
            if self.json(PROMPT_CUBIERTO, 0, pasajes=pasajes, afirmacion=afirmacion).get("settled") is not False:
                self.descartes["el corpus parece resolverla"] += 1
                return None
        cercanos = self.coleccion.elige(filas, 3, 1)
        return {"afirmacion_en": afirmacion, "dato": "", "frases": [], "chunks": [f["chunk_id"] for f in cercanos]}

    def depende(self, caso):
        """Una de las dos versiones de una contradicción entre documentos."""
        if re.search(rf"\b{re.escape(caso['sujeto'])}\b", self.texto_ajuste):
            self.descartes["el personaje está en las de ajuste"] += 1
            return None
        for valor, frase in zip(caso["valores"], caso["frases"]):
            pregunta = PREGUNTAS[caso["relacion"]].format(S=caso["sujeto"])
            if valor not in str(self.json(PROMPT_QUIEN, 0, frase=frase, pregunta=pregunta).get("answer")):
                self.descartes["una de las frases no dice la relación"] += 1
                return None
        elegido, forma = self.azar.randrange(2), self.azar.randrange(2)
        s, v = caso["sujeto"], caso["valores"][elegido]
        if s not in self.nombres or v not in self.nombres:
            self.descartes["sin nombre en español"] += 1
            return None
        plantillas = PLANTILLAS[caso["relacion"]]
        afirmacion = plantillas["en"][forma].format(S=s, V=v)
        if not self.acepta(afirmacion):
            return None
        orden = [elegido, 1 - elegido]          # primero el fragmento que dice lo mismo que la afirmación
        return {"afirmacion_en": afirmacion, "afirmacion_es": plantillas["es"][forma].format(S=self.nombres[s], V=self.nombres[v]),
                "dato": f"{caso['relacion']} de {caso['sujeto']}: " +
                " / ".join(caso["valores"][i] for i in orden),
                "frases": [caso["frases"][i] for i in orden], "chunks": [caso["chunks"][i] for i in orden]}

    def traduce(self, afirmacion):
        """La afirmación en español, o None si la traducción pierde o cambia algún nombre."""
        nombres = {n: self.nombres[n] for n in re.findall(r"\b[A-Z]\w+", afirmacion) if n in self.nombres}
        for temperatura in (0, 0.4, 0.8):
            texto = str(self.json(PROMPT_TRADUCE, temperatura, texto=afirmacion, nombres="; ".join(
                f"{en} = {es}" for en, es in nombres.items()) or "(none)").get("spanish") or "").strip()
            if texto and all(es in texto for es in nombres.values()):
                return texto
        self.descartes["la traducción cambia los nombres"] += 1
        return None

    def genera(self, casos, por_grupo=15, previas=()):
        """
        por_grupo candidatas de cada etiqueta e idioma. casos: las contradicciones de wikidata.py. Las etiquetas que
        ya están en previas no se vuelven a generar, y lo nuevo no repite sus documentos ni sus afirmaciones.
        """
        for c in previas:
            self.textos.append(c["afirmacion_en"])
            self.docs |= {self.coleccion.documento(self.coleccion.fila_de_chunk[k]) for k in c["chunks"]}
        casos = list(casos)
        self.azar.shuffle(casos)
        casos.sort(key=lambda c: (c["relacion"] != "muerto por", not c["fuentes_distintas"]))
        intentos = {"verdadero": self.fragmentos(), "sin_informacion": None, "falso": None, "depende": iter(casos)}
        intentos["falso"] = intentos["sin_informacion"] = intentos["verdadero"]     # un documento, un solo uso
        crea = {"verdadero": lambda f: self.hecho(f, "verdadero"), "falso": lambda f: self.hecho(f, "falso"),
                "depende": self.depende, "sin_informacion": self.no_cubierto}
        candidatas = []
        for etiqueta in ETIQUETAS_TEST:
            elegidas = [c for c in previas if c["etiqueta"] == etiqueta]
            if elegidas:
                candidatas += elegidas
                continue
            for origen in intentos[etiqueta]:
                candidata = crea[etiqueta](origen)
                idioma = IDIOMAS[len(elegidas) % 2]
                if candidata:
                    en = candidata["afirmacion_en"].rstrip(".") + "."
                    es = candidata.pop("afirmacion_es", None) or (self.traduce(en) if idioma == "es" else None)
                    if idioma == "es" and not es:
                        continue
                    self.textos.append(en)
                    elegidas.append({"etiqueta": etiqueta, "idioma": idioma, "afirmacion": es if idioma == "es" else en,
                                     **candidata, "afirmacion_en": en})
                    if len(elegidas) == por_grupo * len(IDIOMAS):
                        break
            candidatas += elegidas
            print(f"{etiqueta}: {len(elegidas)} candidatas")
        for i, c in enumerate(candidatas, 1):
            c["id"] = f"t{i:03d}"
            fragmentos = [self.coleccion.fragmentos[self.coleccion.fila_de_chunk[k]] for k in c["chunks"]]
            c["frases_literales"] = all(es_literal(a, f["texto"]) for a, f in zip(c["frases"], fragmentos))
        return candidatas


def parecido_e5(modelo):
    """Similitud máxima entre una afirmación y una lista, con el modelo de embeddings ya cargado."""
    guardados = {}

    def vector(texto):
        if texto not in guardados:
            guardados[texto] = modelo.encode("query: " + texto, normalize_embeddings=True, show_progress_bar=False)
        return guardados[texto]
    return lambda texto, textos: max((float(vector(texto) @ vector(t)) for t in textos), default=0.0)
