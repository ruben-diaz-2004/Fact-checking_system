"""
Crea los conjuntos del clasificador de postura, en este orden: pares reales, test y desarrollo, y entrenamiento.

Lo que se publica (data/postura/) lleva identificadores de fragmento, no textos: los del corpus no son todos libres y los
de VitaminC tienen su propia licencia. completa() vuelve a poner los textos.
"""

import json
from collections import Counter

from factcheck.archivos import escribe_jsonl, lee_jsonl
from factcheck.evaluacion import wikidata
from factcheck.postura import datos, reales

VITAMINC = {"entrena": ("train.jsonl", 500), "desarrollo": ("dev.jsonl", 40), "test": ("test.jsonl", 200)}
N_GENERADOS = 500           # fragmentos que lee el LLM que escribe pares


def carpeta(rutas):
    return rutas.datos / "postura"


def trabajo(rutas):
    return rutas.processed / "postura"


def conjuntos(rutas):
    """Pares reales por votar, test, desarrollo y entrenamiento. No llama a ningún modelo."""
    if (carpeta(rutas) / "test.jsonl").exists():
        raise ValueError("Los conjuntos ya están hechos y el test está apartado: no se vuelven a crear.")
    fragmentos = lee_jsonl(rutas.fragmentos, "factcheck corpus construye")
    por_id = {f["chunk_id"]: f for f in fragmentos}
    documento = {c: f["doc_id"] for c, f in por_id.items()}
    ajuste = lee_jsonl(rutas.datos / "afirmaciones.jsonl")
    candidatas = lee_jsonl(rutas.processed / "test_candidatas.jsonl", "factcheck conjuntos test-candidatas")

    pares, controles = reales.elige_pares(ajuste, lee_jsonl(rutas.resultados / "final.jsonl"), documento)
    reales.crea_lotes(pares, controles, por_id, trabajo(rutas) / "revisores")

    fuera = ({d for a in ajuste for d in a["relevant_ids"]} | {documento[c] for x in candidatas for c in x["chunks"]}
             | {documento[x["chunk_id"]] for x in pares})
    dicho = " ".join([a["afirmacion"] for a in ajuste] + [c["afirmacion_en"] for c in candidatas])
    entidades = json.loads((rutas.processed / "wikidata.json").read_text(encoding="utf-8"))
    partes = datos.Pares(entidades, wikidata.Frases(fragmentos), fragmentos, wikidata.nombres_en_espanol(entidades),
                         wikidata.generos(entidades), fuera, dicho).crea()
    for parte, lista in partes.items():
        escribe_jsonl([{k: v for k, v in x.items() if k != "frase"} for x in lista], carpeta(rutas) / f"{parte}.jsonl")
    reservados = {x["doc_id"] for parte in ("test", "desarrollo") for x in partes[parte]}
    for parte, (archivo, n) in VITAMINC.items():
        elegidos = datos.vitaminc(rutas.raw / "vitaminc" / archivo, n)
        escribe_jsonl([{"id": x["id"], "postura": x["postura"]} for x in elegidos], carpeta(rutas) / f"vitaminc_{parte}.jsonl")
    (trabajo(rutas) / "docs_fuera.json").write_text(json.dumps(sorted(fuera | reservados)), encoding="utf-8")
    print(f"{len(pares)} pares reales y {len(controles)} controles por votar")
    for parte, lista in partes.items():
        print(f"{parte}: {len(lista)} pares de {len({x['personaje'] for x in lista})} personajes, "
              f"{dict(Counter(x['idioma'] for x in lista))}, {dict(Counter(x['relacion'] for x in lista))}")


def generados(config, llm, hilos=4):
    """Los pares de entrenamiento que escribe un LLM. Ni un documento de los conjuntos de evaluación."""
    import random

    from factcheck.postura import generados as gen
    from factcheck.recuperacion import Coleccion
    from factcheck.recuperacion.lexica import BuscadorBM25
    rutas = config.rutas
    fuera = set(json.loads((trabajo(rutas) / "docs_fuera.json").read_text(encoding="utf-8")))
    coleccion = Coleccion.carga(rutas)
    posibles, vistos = [], set()
    todos = [f for f in coleccion.fragmentos if f["doc_id"] not in fuera and f["n_palabras"] >= gen.MIN_PALABRAS]
    random.Random(0).shuffle(todos)
    for f in todos:
        if f["doc_id"] not in vistos:
            vistos.add(f["doc_id"])
            posibles.append(f)
    pares, probados = gen.genera(posibles[:N_GENERADOS], BuscadorBM25(coleccion),coleccion, llm, fuera, hilos)
    escribe_jsonl(pares, carpeta(rutas) / "generados.jsonl")
    pasan, hay = Counter(x["postura"] for x in pares), Counter(x["postura"] for x in probados)
    print("Pasan el filtro: " + ", ".join(f"{p} {pasan[p]} de {hay[p]}" for p in hay))


def completa(rutas, nombre):
    """Los pares de data/postura/<nombre>.jsonl con el texto del fragmento."""
    pares = lee_jsonl(carpeta(rutas) / f"{nombre}.jsonl", "factcheck postura datos")
    if nombre.startswith("vitaminc_"):
        archivo, n = VITAMINC[nombre.removeprefix("vitaminc_")]
        todos = {x["id"]: x for x in datos.vitaminc(rutas.raw / "vitaminc" / archivo, n)}
        return [{**todos[p["id"]], **p} for p in pares]
    textos = {f["chunk_id"]: f["texto"] for f in lee_jsonl(rutas.fragmentos, "factcheck corpus construye")}
    return [{**p, "texto": textos[p["chunk_id"]]} for p in pares]
