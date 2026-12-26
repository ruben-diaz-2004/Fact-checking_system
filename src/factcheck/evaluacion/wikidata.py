"""
Contradicciones entre fuentes, para escribir afirmaciones "depende de la fuente".

Wikidata recoge a menudo varios padres, madres o asesinos para un mismo personaje. Aquí se buscan los casos en
que nuestro corpus apoya dos valores distintos en dos documentos distintos. Wikidata (CC0) solo sirve para
encontrar los candidatos del conjunto de test: el sistema no la consulta nunca al responder.
"""

import json
import re
import time
from collections import defaultdict

import requests

from factcheck.archivos import FaltanDatos, lee_jsonl

API = "https://www.wikidata.org/w/api.php"
PAUSA = 1.5         # segundos entre peticiones
# Cómo se dice en inglés que V es padre, madre... de S. Entre medias no puede haber otra relación de parentesco,
# para no confundir "S, hija de X, hijo de V" con "S, hija de V"
HUECO = r"(?:(?!\b(?:sons?|daughters?|child|children|father|mother|wife|husband|brother|sister)\b)[^.;:()]){0,35}?"
HIJO = r"\b{S}\b" + HUECO + r"\b(?:son|daughter|child|offspring)s?\b of " + HUECO + r"\b{V}\b"
RELACIONES = {      # propiedad -> (nombre, patrones)
    "P22": ("padre", [HIJO, r"\b{V}\b" + HUECO + r"\b(?:father of|fathered|begat|begot|sired)\b" + HUECO + r"\b{S}\b",
                      r"\b{S}(?:'s|’s|') father\b,? (?:was |is )?\b{V}\b"]),
    "P25": ("madre", [HIJO, r"\b{V}\b" + HUECO + r"\b(?:mother of|bore|gave birth to|bare)\b(?! to)" + HUECO + r"\b{S}\b",
                      r"\b{S}(?:'s|’s|') mother\b,? (?:was |is )?\b{V}\b"]),
    "P157": ("muerto por", [r"\b{V}\b" + HUECO + r"\b(?:kills?|killed|slew|slays?|murdered|shot)\b" + HUECO + r"\b{S}\b",
                            r"\b{S}\b" + HUECO + r"\b(?:killed|slain|murdered|shot)\b by " + HUECO + r"\b{V}\b"]),
    "P26": ("cónyuge", [r"\b{V}\b" + HUECO + r"\b(?:married|consort of)\b" + HUECO + r"\b{S}\b",
                        r"\b{S}\b" + HUECO + r"\b(?:married|consort of)\b" + HUECO + r"\b{V}\b",
                        r"\b{S}(?:'s|’s|') (?:wife|husband|consort)\b,? (?:was |is )?\b{V}\b",
                        r"\b{S}\b[^.;:()]{0,20}\b(?:wife|husband) of " + r"(?:the )?(?:\w+ )?\b{V}\b"]),
}


def descarga(rutas):
    """Entidades de Wikidata de los artículos del corpus: data/processed/wikidata.json."""
    titulos = [d["titulo"] for d in lee_jsonl(rutas.corpus) if d["fuente"] == "wikipedia"]
    sesion = requests.Session()
    sesion.headers["User-Agent"] = "FactCheckingMitologia/1.0 (academic use)"
    entidades = {}
    for i in range(0, len(titulos), 50):
        for intento in range(8):
            time.sleep(PAUSA)
            r = sesion.get(API, timeout=60, params={
                "action": "wbgetentities", "sites": "enwiki", "titles": "|".join(titulos[i:i + 50]), "format": "json",
                "props": "claims|labels|sitelinks", "languages": "en|es", "sitefilter": "enwiki", "maxlag": 5})
            if r.status_code != 429 and "error" not in r.json():
                break
            time.sleep(int(r.headers.get("Retry-After", 20 * (intento + 1))))
        else:
            raise FaltanDatos("Wikidata no responde: repite la orden más tarde.")
        for q, e in r.json()["entities"].items():
            if "claims" in e:
                e["claims"] = {p: e["claims"][p] for p in RELACIONES if p in e["claims"]}
                entidades[q] = e
    (rutas.processed / "wikidata.json").write_text(json.dumps(entidades), encoding="utf-8")
    print(f"{len(entidades)} entidades")


def nombre(entidad, idioma="en"):
    """El nombre, sin la aclaración entre paréntesis."""
    return re.sub(r"\s*\(.*\)", "", entidad.get("labels", {}).get(idioma, {}).get("value", ""))


def nombres_en_espanol(entidades):
    """Nombre inglés -> español de los personajes y lugares que tienen los dos."""
    pares = {nombre(e): nombre(e, "es") for e in entidades.values()}
    return {en: es for en, es in pares.items() if len(en) > 2 and en[0].isupper() and es and es[0].isupper()}


def valores(entidad, propiedad):
    """Los valores de una relación, sin repetir y sin los marcados como obsoletos."""
    datos = [c["mainsnak"]["datavalue"]["value"]["id"] for c in entidad["claims"].get(propiedad, [])
             if c["mainsnak"]["snaktype"] == "value" and c.get("rank") != "deprecated"]
    return list(dict.fromkeys(datos))


def generos(entidades):
    """
    Nombre -> "m" si figura como padre de alguien y "f" si figura como madre. Los lugares y las obras no salen, así que
    también dice qué nombres son de personajes. Los que salen en los dos sitios (homónimos) se quitan.
    """
    def quienes(propiedad):
        return {nombre(entidades[v]) for e in entidades.values() for v in valores(e, propiedad) if v in entidades}
    padres, madres = quienes("P22"), quienes("P25")
    return {**{n: "m" for n in padres - madres}, **{n: "f" for n in madres - padres}}


class Frases:
    """Frases de los fragmentos, con un índice por palabra para encontrar deprisa las que nombran a alguien."""

    def __init__(self, fragmentos):
        self.frases, self.indice = [], defaultdict(set)
        for f in fragmentos:
            for frase in re.split(r"(?<=[.!?;])\s+", f["texto"]):
                for palabra in set(re.findall(r"\w+", frase)):
                    self.indice[palabra].add(len(self.frases))
                self.frases.append((f, frase))

    def apoyan(self, sujeto, valor, patrones):
        """Las frases que dicen la relación con alguno de los patrones."""
        claves = re.findall(r"\w+", f"{sujeto} {valor}")
        if not claves:
            return []
        expresion = re.compile("|".join(p.replace("{S}", re.escape(sujeto)).replace("{V}", re.escape(valor))
                                        for p in patrones))
        candidatas = sorted(set.intersection(*(self.indice[c] for c in claves)))
        return [self.frases[i] for i in candidatas if expresion.search(self.frases[i][1])]


def contradicciones(entidades, frases, relaciones=("P22", "P25", "P157")):
    """
    Casos con dos valores apoyados en documentos distintos. El cónyuge no entra por defecto: tener varios no es
    contradictorio. Cada caso prefiere dos fuentes distintas (p. ej. un texto clásico y Wikipedia).
    """
    casos = []
    for q, e in entidades.items():
        for p in relaciones:
            tipo, patrones = RELACIONES[p]
            apoyos = {}
            for v in valores(e, p):
                if v in entidades and nombre(entidades[v]) not in ("", nombre(e)):
                    encontradas = frases.apoyan(nombre(e), nombre(entidades[v]), patrones)
                    if encontradas:
                        apoyos[nombre(entidades[v])] = encontradas
            parejas = [((x[0]["fuente"] != y[0]["fuente"]), a, x, b, y)
                       for a in apoyos for b in apoyos if a < b
                       for x in apoyos[a] for y in apoyos[b] if x[0]["doc_id"] != y[0]["doc_id"]]
            if parejas:
                distinta, a, x, b, y = max(parejas, key=lambda c: c[0])
                casos.append({"entidad": q, "sujeto": nombre(e), "relacion": tipo, "fuentes_distintas": distinta,
                              "valores": [a, b], "chunks": [x[0]["chunk_id"], y[0]["chunk_id"]],
                              "frases": [x[1], y[1]]})
    return casos
