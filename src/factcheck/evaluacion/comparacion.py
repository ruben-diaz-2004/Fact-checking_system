"""
Compara varios sistemas con las mismas afirmaciones, a partir de los resultados guardados en data/resultados/.

Un LLM sin corpus no puede citar, así que las medidas de citas solo se dan para los que buscan. Para los demás
la comparación justa es la del veredicto, y sobre todo en las afirmaciones verdaderas o falsas: las "sin
información" lo son respecto a nuestro corpus, y ahí el LLM puede acertar con lo que sabe y contar como fallo.
"""

import numpy as np

from factcheck.evaluacion.generacion import ETIQUETAS, resumen
from factcheck.verificacion.verificador import SIN_INFORMACION

CITAS = {"Acierta y cita el documento de origen", "Encuentra el documento de origen"}


def familia(afirmacion):
    """Las afirmaciones de una misma query (verdadera, falsa y traducciones) no son independientes."""
    return afirmacion["qid"] or afirmacion["aid"].removesuffix("_es")


def intervalo_por_familias(valores, familias, remuestreos=2000, semilla=0):
    """Media e intervalo bootstrap del 95 % remuestreando familias enteras."""
    grupos = {}
    for valor, f in zip(valores, familias):
        suma, n = grupos.get(f, (0, 0))
        grupos[f] = (suma + valor, n + 1)
    sumas, tamanos = np.array(list(grupos.values()), dtype=float).T
    indices = np.random.default_rng(semilla).integers(0, len(sumas), size=(remuestreos, len(sumas)))
    inf, sup = np.percentile(sumas[indices].sum(axis=1) / tamanos[indices].sum(axis=1), [2.5, 97.5])
    return float(sumas.sum() / tamanos.sum()), float(inf), float(sup)


def medidas(registros, afirmaciones):
    por_aid = {r["aid"]: r for r in registros}
    pares = [(a, por_aid[a["aid"]]) for a in afirmaciones]
    decidibles = [(a, r) for a, r in pares if a["etiqueta"] != SIN_INFORMACION]
    general = resumen(registros, afirmaciones)

    def media(condicion, donde=pares):
        return float(np.mean([condicion(a, r) for a, r in donde]))

    def acierta(a, r):
        return r["veredicto"] == a["etiqueta"]

    def origen(campo):
        return lambda a, r: bool(set(r[campo]) & set(a["relevant_ids"]))

    tiempos = [r["t_busqueda"] + r["t_llm"] for _, r in pares]
    return {
        "Acierto": general["Acierto global"][0],
        "F1 macro": general["F1 macro"][0],
        "Acierto en inglés": general["Acierto en inglés"][0],
        "Acierto en español": general["Acierto en español"][0],
        "Acierto en verdaderas y falsas": media(acierta, decidibles),
        "Acierto en sin información": general["Rechazo correcto"][0],
        "Responde sin información": media(lambda a, r: r["veredicto"] == SIN_INFORMACION),
        "Da un veredicto equivocado": media(lambda a, r: not acierta(a, r) and r["veredicto"] not in (None, SIN_INFORMACION)),
        "Encuentra el documento de origen": media(origen("docs_recuperados"), decidibles),
        "Acierta y cita el documento de origen": media(lambda a, r: acierta(a, r) and origen("docs_citados")(a, r), decidibles),
        "Segundos (media)": float(np.mean(tiempos)),
        "Segundos (mediana)": float(np.median(tiempos)),
    }


def matriz(registros, afirmaciones):
    """Cuántas de cada etiqueta (filas) reciben cada veredicto (columnas; la última, respuesta no válida)."""
    por_aid = {r["aid"]: r["veredicto"] for r in registros}
    columnas = [*ETIQUETAS, None]
    return [[sum(a["etiqueta"] == e and por_aid[a["aid"]] == c for a in afirmaciones) for c in columnas]
            for e in ETIQUETAS]


def diferencia(registros, referencia, afirmaciones):
    """Diferencia de acierto con la referencia, y cuántas afirmaciones ganan y pierden."""
    def aciertos(rs):
        por_aid = {r["aid"]: r["veredicto"] for r in rs}
        return [int(por_aid[a["aid"]] == a["etiqueta"]) for a in afirmaciones]
    cambios = [x - y for x, y in zip(aciertos(registros), aciertos(referencia))]
    return intervalo_por_familias(cambios, [familia(a) for a in afirmaciones]), cambios.count(1), cambios.count(-1)


def tabla(sistemas, afirmaciones):
    """sistemas: nombre -> registros; el primero es la referencia. Devuelve la comparación en Markdown."""
    def numero(v, decimales=3):
        return f"{v:.{decimales}f}".replace(".", ",")

    medido = {n: medidas(r, afirmaciones) for n, r in sistemas.items()}
    sin_corpus = {n for n, r in sistemas.items() if not any(x["docs_recuperados"] for x in r)}
    lineas = ["| Medida | " + " | ".join(sistemas) + " |", "|---" * (len(sistemas) + 1) + "|"]
    for m in next(iter(medido.values())):
        celdas = ["no puede" if m in CITAS and n in sin_corpus else numero(medido[n][m], 1 if "Segundos" in m else 3)
                  for n in sistemas]
        lineas.append(f"| {m} | " + " | ".join(celdas) + " |")

    nombres = list(sistemas)
    lineas += ["", f"Diferencia de acierto con `{nombres[0]}` (intervalo del 95 % remuestreando familias):", ""]
    for n in nombres[1:]:
        (media, inf, sup), gana, pierde = diferencia(sistemas[n], sistemas[nombres[0]], afirmaciones)
        lineas.append(f"- `{n}`: {numero(media)} [{numero(inf)}; {numero(sup)}]; corrige {gana} y estropea {pierde}")
    lineas += ["", "Veredictos (filas: etiqueta; columnas: respuesta):", ""]
    lineas += ["| Sistema | Etiqueta | verdadero | falso | sin información | no válida |", "|---|---|---|---|---|---|"]
    for n in nombres:
        lineas += [f"| {n} | {e.replace('_', ' ')} | " + " | ".join(map(str, fila)) + " |"
                   for e, fila in zip(ETIQUETAS, matriz(sistemas[n], afirmaciones))]
    return "\n".join(lineas)
