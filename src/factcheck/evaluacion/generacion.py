"""Evaluación de los veredictos con afirmaciones de respuesta conocida."""

import numpy as np

from factcheck.archivos import lee_jsonl
from factcheck.evaluacion.metricas import f1, intervalo
from factcheck.llm import ErrorLLM
from factcheck.verificacion.idioma import detecta_idioma
from factcheck.verificacion.verificador import FALSO, SIN_INFORMACION, VERDADERO

ETIQUETAS = [VERDADERO, FALSO, SIN_INFORMACION]
CON_TEXTO = ("explicacion", "prueba")       # campos con texto del LLM o del corpus: no se suben al repositorio


def carga_afirmaciones(rutas, archivo="afirmaciones.jsonl"):
    return lee_jsonl(rutas.datos / archivo)


def ejecuta(verificador, afirmaciones):
    """
    Pasa todas las afirmaciones por el verificador. Si se corta, al repetirlo las respuestas ya obtenidas
    salen de la caché del LLM. Devuelve los registros y las afirmaciones que el servidor no contestó.
    """
    from tqdm import tqdm
    registros, fallidas = [], []
    for a in tqdm(afirmaciones, desc=verificador.config.modelo):
        try:
            registros.append(verificador.verifica(a["afirmacion"]).registro(a["aid"]))
        except ErrorLLM as e:
            fallidas.append(a["aid"])
            if len(fallidas) == 3 and not registros:
                raise ErrorLLM(f"Las tres primeras llamadas han fallado: {e}") from e
    return registros, fallidas


def sin_texto(registro):
    """Versión de un registro que se puede publicar: con el idioma de la explicación, pero sin textos."""
    r = {k: v for k, v in registro.items() if k not in CON_TEXTO and k != "error_llm"}
    if registro["veredicto"] in (VERDADERO, FALSO) and registro["explicacion"]:
        r["idioma_explicacion"] = detecta_idioma(registro["explicacion"])
    return r


def valores(registros, afirmaciones):
    """Cada métrica afirmación por afirmación (0 o 1), sobre el subconjunto en el que tiene sentido."""
    por_aid = {r["aid"]: r for r in registros}
    faltan = [a["aid"] for a in afirmaciones if a["aid"] not in por_aid]
    if faltan:
        raise ValueError(f"Faltan {len(faltan)} respuestas: {faltan[:5]}")
    pares = [(a, por_aid[a["aid"]]) for a in afirmaciones]
    con_doc = [(a, r) for a, r in pares if a["etiqueta"] != SIN_INFORMACION]
    responde = [(a, r) for a, r in pares if r["veredicto"] in (VERDADERO, FALSO)]

    def encuentra(campo):
        return [bool(set(r[campo]) & set(a["relevant_ids"])) for a, r in con_doc]

    def acierta(subconjunto):
        return [r["veredicto"] == a["etiqueta"] for a, r in subconjunto]

    return {
        "Acierto global": acierta(pares),
        "Acierto en inglés": acierta([(a, r) for a, r in pares if a["idioma"] == "en"]),
        "Acierto en español": acierta([(a, r) for a, r in pares if a["idioma"] == "es"]),
        "Rechazo correcto": acierta([(a, r) for a, r in pares if a["etiqueta"] == SIN_INFORMACION]),
        "Cita el documento de origen": encuentra("docs_citados"),
        "Prueba literal": [r["prueba_literal"] for _, r in responde],
        "Con al menos una cita": [bool(r["citas"]) for _, r in responde],
        "Idioma de la explicación": [r.get("idioma_explicacion") == a["idioma"] for a, r in responde],
        "Recall@5 (cobertura)": encuentra("docs_recuperados"),
    }


def resumen(registros, afirmaciones):
    """Métrica -> (media, límite inferior, límite superior). El F1 y el tiempo van sin intervalo."""
    salida = {m: intervalo(v) for m, v in valores(registros, afirmaciones).items()}
    por_aid = {r["aid"]: r for r in registros}
    predichas = [por_aid[a["aid"]]["veredicto"] for a in afirmaciones]
    reales = [a["etiqueta"] for a in afirmaciones]
    for clase in ETIQUETAS:
        salida[f"F1 {clase}"] = (f1(predichas, reales, clase), None, None)
    salida["F1 macro"] = (float(np.mean([salida[f"F1 {c}"][0] for c in ETIQUETAS])), None, None)
    salida["Segundos por afirmación"] = (float(np.mean([r["t_busqueda"] + r["t_llm"] for r in registros])), None, None)
    return salida
