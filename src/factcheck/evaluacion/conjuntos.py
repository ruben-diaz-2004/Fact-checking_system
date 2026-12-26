"""
Conjuntos de evaluación finales, a partir de las tablas revisadas a mano.

    data/revision_queries_t*.csv                                    -> data/queries.jsonl
    data/revision_afirmaciones.csv, traducciones_afirmaciones.csv   -> data/afirmaciones.jsonl
"""

import csv

from factcheck.archivos import escribe_jsonl

DECISIONES = {"mantener", "editar", "descartar"}


def lee_csv(ruta):
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def aprobadas(filas, campo_final):
    """Las filas no descartadas. Avisa si queda alguna sin decidir o sin texto final."""
    clave = "qid" if campo_final == "query_final" else "aid"
    for f in filas:
        if f["decision"] not in DECISIONES:
            raise ValueError(f"{f[clave]}: falta la decisión de la revisión")
        if f["decision"] != "descartar" and not f[campo_final].strip():
            raise ValueError(f"{f[clave]}: aprobada, pero sin {campo_final}")
    return [f for f in filas if f["decision"] != "descartar"]


def queries(datos):
    filas = [f for ruta in sorted(datos.glob("revision_queries_t*.csv")) for f in lee_csv(ruta)]
    return [{"qid": f["qid"], "query": f["query_final"], "relevant_ids": [f["relevant_id"]],
             "source_chunk": f["source_chunk"], "fuente": f["fuente"]} for f in aprobadas(filas, "query_final")]


def afirmaciones(datos):
    """Las aprobadas en inglés y, detrás de cada una, su traducción si la tiene (con "_es" en el id)."""
    traducciones = {f["aid"]: f["afirmacion_es"] for f in lee_csv(datos / "traducciones_afirmaciones.csv")}
    salida = []
    for f in aprobadas(lee_csv(datos / "revision_afirmaciones.csv"), "afirmacion_final"):
        comunes = {"etiqueta": f["etiqueta"], "origen": f["origen"], "qid": f["qid"],
                   "relevant_ids": [f["relevant_id"]] if f["relevant_id"] else [],
                   "source_chunk": f["source_chunk"], "fuente": f["fuente"]}
        salida.append({"aid": f["aid"], "afirmacion": f["afirmacion_final"], "idioma": "en", **comunes})
        if traducciones.get(f["aid"]):
            salida.append({"aid": f"{f['aid']}_es", "afirmacion": traducciones[f["aid"]], "idioma": "es", **comunes})
    return salida


def crea(rutas):
    for nombre, registros in (("queries", queries(rutas.datos)), ("afirmaciones", afirmaciones(rutas.datos))):
        escribe_jsonl(registros, rutas.datos / f"{nombre}.jsonl")
        print(f"{len(registros)} {nombre} en {rutas.datos / f'{nombre}.jsonl'}")
