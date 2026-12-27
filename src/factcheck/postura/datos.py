"""
Pares (fragmento, afirmación, postura) hechos sin etiquetar nada a mano, a partir de las relaciones de Wikidata.

    apoya         un fragmento del corpus dice que V es padre, madre o asesino de S, y la afirmación también
    contradice    el mismo fragmento, con V cambiado por otro personaje del mismo género; mejor si sale en el fragmento,
                  porque así no basta con mirar si el nombre está
    no_dice_nada  otro fragmento que nombra a S y no habla de esa relación, o el mismo fragmento con una afirmación
                  sobre otra relación de S

Los personajes se reparten ANTES de crear los pares de entrenamiento: 150 para el test, 60 para desarrollo y el resto
para entrenar. Tampoco se comparte ningún documento entre las tres partes. Quedan fuera del todo los personajes y los
documentos de las afirmaciones de ajuste y de las candidatas del test.
"""

import random
import re
from collections import Counter, defaultdict

from factcheck.archivos import lee_jsonl
from factcheck.evaluacion.propuestas_test import PLANTILLAS
from factcheck.evaluacion.wikidata import RELACIONES, nombre, valores
from factcheck.postura import APOYA, CONTRADICE, NADA

N_TEST, N_DESARROLLO = 150, 60
MAX_POR_PERSONAJE = 4       # frases por personaje en entrenamiento, para que no manden los más famosos
PROPIEDADES = ("P22", "P25", "P157")
GENERO = {"P22": "m", "P25": "f"}       # el del valor; quien mata puede ser cualquiera

# El test usa las plantillas de propuestas_test.py y el entrenamiento estas otras, para no premiar que se las aprenda
PLANTILLAS_ENTRENA = {
    "padre": {"en": ["{S}'s father was {V}.", "{V} fathered {S}.", "{S} had {V} as a father."],
              "es": ["{S} tenía por padre a {V}.", "{V} engendró a {S}.", "{S} era de padre {V}."]},
    "madre": {"en": ["{S}'s mother was {V}.", "{V} gave birth to {S}.", "{S} had {V} as a mother."],
              "es": ["{S} tenía por madre a {V}.", "{V} dio a luz a {S}.", "{S} nació de {V}."]},
    "muerto por": {"en": ["{V} was the killer of {S}.", "{S} died at the hands of {V}.", "It was {V} who slew {S}."],
                   "es": ["{V} dio muerte a {S}.", "{V} fue quien mató a {S}.", "A {S} lo mató {V}."]},
}
# El mismo dios con dos nombres: cambiar uno por otro no crea una contradicción
EQUIVALENTES = [{"Zeus", "Jupiter", "Jove"}, {"Hera", "Juno"}, {"Poseidon", "Neptune"}, {"Hades", "Pluto", "Dis"},
                {"Ares", "Mars"}, {"Aphrodite", "Venus"}, {"Athena", "Minerva"}, {"Artemis", "Diana"},
                {"Hermes", "Mercury"}, {"Hephaestus", "Vulcan"}, {"Dionysus", "Bacchus", "Liber"}, {"Demeter", "Ceres"},
                {"Persephone", "Proserpina"}, {"Cronus", "Saturn"}, {"Heracles", "Hercules"}, {"Odysseus", "Ulysses"},
                {"Eros", "Cupid"}, {"Leto", "Latona"}, {"Gaia", "Tellus", "Terra"}, {"Uranus", "Caelus"},
                {"Helios", "Sol"}, {"Eos", "Aurora"}, {"Asclepius", "Aesculapius"}, {"Odin", "Woden", "Wotan"}]
PARENTESCO = re.compile(r"\b(sons?|daughters?|child|children|father\w*|mother\w*|parent\w*|born|birth|bore|begat|begot\w*|sired|"
                        r"offspring|siblings?|brothers?|sisters?|descend\w+)\b", re.I)
MUERTE = re.compile(r"\b(kill\w*|sl[ae]y\w*|slew|slain|murder\w*|shot|die[ds]?|dead|death\w*|destroy\w*|defeat\w*|struck|stab\w*|"
                    r"behead\w*|sacrific\w*|execut\w*|perish\w*)\b", re.I)


def es_nombre(n):
    """Un nombre propio de un solo personaje: ni "naiad" ni "Romulus and Remus"."""
    return len(n) > 2 and n[0].isupper() and " and " not in n


def equivalentes(a):
    return next((grupo for grupo in EQUIVALENTES if a in grupo), {a})


def nombra(texto, quien):
    return re.search(rf"\b{re.escape(quien)}\b", texto) is not None


def palabras(texto):
    return set(re.findall(r"\b[^\W\d_]\w+", texto))


def calla(texto, quien, propiedad):
    """Ninguna frase del fragmento que nombra al personaje habla de su familia (o de su muerte)."""
    expresion = MUERTE if propiedad == "P157" else PARENTESCO
    return not any(expresion.search(f) for f in re.split(r"(?<=[.!?;])\s+", texto) if nombra(f, quien))


class Pares:
    """
    entidades y frases, de wikidata.py. docs_fuera: documentos que no se pueden usar. texto_fuera: las afirmaciones de
    los conjuntos de evaluación; ningún personaje nombrado en ellas es el sujeto de un par.
    """

    def __init__(self, entidades, frases, fragmentos, nombres_es, generos, docs_fuera, texto_fuera, semilla=0):
        self.entidades, self.frases, self.nombres_es = entidades, frases, nombres_es
        self.generos = {n: g for n, g in generos.items() if es_nombre(n)}
        self.personajes = sorted(self.generos)
        self.docs_fuera, self.texto_fuera = set(docs_fuera), texto_fuera
        self.azar = random.Random(semilla)
        self.por_nombre = defaultdict(list)         # nombre -> fragmentos que lo nombran
        conocidos = {nombre(e) for e in entidades.values()} - {""}
        for f in fragmentos:
            for palabra in sorted(palabras(f["texto"]) & conocidos):
                self.por_nombre[palabra].append(f)
        self.validos = {(nombre(e), p): {nombre(entidades[v]) for v in valores(e, p) if v in entidades}
                        for e in entidades.values() for p in PROPIEDADES}
        self.relaciones = self._relaciones()

    def _relaciones(self):
        """Personaje -> [(propiedad, valor, fragmento, frase)], solo de personajes sin homónimos en Wikidata."""
        veces = Counter(nombre(e) for e in self.entidades.values())
        encontradas = defaultdict(list)
        for e in self.entidades.values():
            s = nombre(e)
            if not es_nombre(s) or veces[s] > 1 or nombra(self.texto_fuera, s):
                continue
            for p in PROPIEDADES:
                posibles = self.validos[(s, p)] - {"", s}
                for v in filter(es_nombre, sorted(posibles)):
                    otros = [o for o in posibles if o not in equivalentes(v)]
                    vistos = set()
                    for f, frase in self.frases.apoyan(s, v, RELACIONES[p][1]):
                        # Si el fragmento cuenta también otra versión, no apoya sin más
                        if (f["doc_id"] in self.docs_fuera or f["doc_id"] in vistos
                                or any(nombra(f["texto"], o) for o in otros)):
                            continue
                        vistos.add(f["doc_id"])
                        encontradas[s].append((p, v, f, frase))
        return dict(encontradas)

    def otro_valor(self, s, p, v, fragmento):
        """(otro personaje, si sale en el fragmento). None si no hay ninguno que contradiga con seguridad."""
        prohibidos = set().union(*(equivalentes(x) for x in self.validos[(s, p)] | {v, s}))
        genero = GENERO.get(p) or self.generos.get(v)

        def sirve(n):
            return (n not in prohibidos and (genero is None or self.generos[n] == genero)
                    and not self.frases.apoyan(s, n, RELACIONES[p][1]))
        dentro = sorted(palabras(fragmento["texto"]) & set(self.generos))
        self.azar.shuffle(dentro)
        for n in dentro:
            if sirve(n):
                return n, True
        for _ in range(50):
            n = self.azar.choice(self.personajes)
            if sirve(n):
                return n, False
        return None

    def callado(self, s, p, v, docs_prohibidos):
        """Un fragmento de otro documento que nombra al personaje y no habla de la relación ni nombra al valor."""
        posibles = [f for f in self.por_nombre.get(s, []) if f["doc_id"] not in docs_prohibidos
                    and f["doc_id"] not in self.docs_fuera and calla(f["texto"], s, p)
                    and not any(nombra(f["texto"], x) for x in equivalentes(v))]
        return self.azar.choice(posibles) if posibles else None

    def afirma(self, s, p, v, plantillas, idioma):
        """La afirmación, o None si falta el nombre en español."""
        if idioma == "es":
            if s not in self.nombres_es or v not in self.nombres_es:
                return None
            s, v = self.nombres_es[s], self.nombres_es[v]
        return self.azar.choice(plantillas[RELACIONES[p][0]][idioma]).format(S=s, V=v)

    def trio(self, s, relacion, plantillas, idioma, docs_prohibidos=frozenset()):
        """
        Un par de cada postura para una relación. El fragmento que calla lleva la afirmación verdadera o la cambiada, a
        partes iguales: si no, la afirmación sola delataría la respuesta.
        """
        p, v, f, frase = relacion
        otro = self.otro_valor(s, p, v, f)
        if otro is None:
            return []
        falso, dentro = otro
        w, q, nada = self.azar.choice([v, falso]), "P22" if p == "P157" else "P157", None
        # La mitad de las veces, el mismo fragmento con una afirmación sobre otra cosa
        if self.azar.random() < 0.5 and calla(f["texto"], s, q) and (q == "P157" or self.generos.get(w) == "m"):
            nada = (q, w, f, "misma_fuente")
        if nada is None:
            callado = self.callado(s, p, w, set(docs_prohibidos) | {f["doc_id"]})
            if callado is None:
                return []
            nada = (p, w, callado, "otra_fuente")
        trio = []
        for postura, (r, valor, fragmento, detalle) in ((APOYA, (p, v, f, "")), (NADA, nada),
                                                        (CONTRADICE, (p, falso, f, "nombre_dentro" if dentro else "nombre_fuera"))):
            afirmacion = self.afirma(s, r, valor, plantillas, idioma)
            if afirmacion is None:
                return self.trio(s, relacion, plantillas, "en", docs_prohibidos) if idioma == "es" else []
            trio.append({"postura": postura, "afirmacion": afirmacion, "idioma": idioma, "chunk_id": fragmento["chunk_id"],
                         "doc_id": fragmento["doc_id"], "personaje": s, "relacion": RELACIONES[r][0], "detalle": detalle,
                         "frase": frase if postura != NADA else ""})
        return trio

    def crea(self, n_test=N_TEST, n_desarrollo=N_DESARROLLO):
        """{"test": pares, "desarrollo": pares, "entrena": pares}, sin personajes ni documentos en común."""
        cola = sorted(self.relaciones)
        self.azar.shuffle(cola)
        partes, usados, reservados = {}, set(), set()
        for parte, cuantos in (("test", n_test), ("desarrollo", n_desarrollo)):
            pares, elegidos = [], []
            for s in cola:
                if len(elegidos) == cuantos:
                    break
                opciones = [r for r in self.relaciones[s] if r[2]["doc_id"] not in usados]
                self.azar.shuffle(opciones)
                for r in opciones:      # el primero que dé un par de cada postura
                    trio = self.trio(s, r, PLANTILLAS, ["en", "es"][len(elegidos) % 2], usados)
                    if trio:
                        pares += trio
                        elegidos.append(s)
                        break
            cola = [s for s in cola if s not in elegidos]
            reservados |= set(elegidos)
            usados |= {x["doc_id"] for x in pares}
            partes[parte] = pares
        pares = []
        for i, s in enumerate(cola):
            opciones = [r for r in self.relaciones[s] if r[2]["doc_id"] not in usados and r[1] not in reservados]
            self.azar.shuffle(opciones)
            for j, r in enumerate(opciones[:MAX_POR_PERSONAJE]):
                pares += self.trio(s, r, PLANTILLAS_ENTRENA, ["en", "es"][(i + j) % 2], usados)
        # Los reservados tampoco salen como el otro nombre de una afirmación, en ningún idioma
        vetados = reservados | {self.nombres_es[r] for r in reservados if r in self.nombres_es}
        partes["entrena"] = [x for x in pares if not any(nombra(x["afirmacion"], r) for r in vetados)]
        for parte, lista in partes.items():
            for n, x in enumerate(lista):
                x["id"] = f"{parte}_{n:04d}"
        return partes


def vitaminc(ruta, por_postura, semilla=0):
    """
    Pares de VitaminC, un conjunto público de Wikipedia, en inglés, donde muchos fragmentos se diferencian en un solo
    dato. por_postura de cada postura y uno por página, para que no pesen más unas que otras.
    """
    posturas = {"SUPPORTS": APOYA, "REFUTES": CONTRADICE, "NOT ENOUGH INFO": NADA}
    filas = lee_jsonl(ruta)
    random.Random(semilla).shuffle(filas)
    elegidos, faltan, vistas = [], {p: por_postura for p in posturas.values()}, set()
    for f in filas:
        postura = posturas[f["label"]]
        if faltan[postura] and f["page"] not in vistas:
            vistas.add(f["page"])
            faltan[postura] -= 1
            elegidos.append({"id": f"vitaminc_{f['unique_id']}", "postura": postura, "afirmacion": f["claim"], "idioma": "en",
                             "texto": f["evidence"], "doc_id": f["page"], "personaje": f["page"], "detalle": "vitaminc"})
    return elegidos
