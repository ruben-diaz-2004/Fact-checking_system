"""
Compara los clasificadores de postura: F1 macro con intervalo bootstrap, diferencias emparejadas y tiempos.

El prompt de qwen3:8b y la versión del LoRA se eligen con los conjuntos de desarrollo. Cada sistema pasa una sola vez por
los de test: si ya hay resultados, no se repite.
"""

import json
import statistics
import time
from dataclasses import replace

import numpy as np

from factcheck.archivos import escribe_jsonl, lee_jsonl
from factcheck.postura import POSTURAS, prepara

DESARROLLO = ("desarrollo", "vitaminc_desarrollo")
TEST = {"test": "150 personajes apartados (solo parentescos y muertes)",
        "reales": "Pares reales (etiquetas de tres revisores automáticos)",
        "vitaminc_test": "VitaminC (público, inglés, no es de mitología)"}
SISTEMAS = {
    "prompt_directo": "qwen3:8b, prompt directo", "prompt_detalle": "qwen3:8b, prompt que compara el detalle",
    "mdeberta": "mDeBERTa sin ajustar", "base": "Qwen3-1.7B sin LoRA", "lora": "Qwen3-1.7B + LoRA",
    "lora_solo_afirmacion": "Control: LoRA sin ver el fragmento",
}
N_TIEMPOS = 40


def crea(sistema, config, llm=None):
    from factcheck.postura import clasifica
    if sistema not in SISTEMAS:
        raise ValueError(f"El sistema '{sistema}' no existe. Opciones: {sorted(SISTEMAS)}")
    if sistema.startswith("prompt_"):
        return clasifica.PorPrompt(llm, sistema.removeprefix("prompt_"))
    if sistema == "mdeberta":
        return clasifica.Inferencia()
    if sistema == "base":
        return clasifica.Local("Qwen/Qwen3-1.7B")
    adaptador = prepara.trabajo(config.rutas) / sistema
    base = json.loads((prepara.carpeta(config.rutas) / f"entrenamiento_{sistema}.json").read_text(encoding="utf-8"))["base"]
    return clasifica.Local(base, str(adaptador), solo_afirmacion=sistema == "lora_solo_afirmacion")


def ruta(rutas, sistema, conjunto):
    return rutas.resultados / "postura" / f"{sistema}__{conjunto}.jsonl"


def ejecuta(config, llm, sistema, conjuntos):
    hechos = [c for c in conjuntos if c in TEST and ruta(config.rutas, sistema, c).exists()]
    if hechos:
        raise ValueError(f"{sistema} ya se evaluó en {', '.join(hechos)}, y el test se usa una sola vez.")
    clasificador = crea(sistema, config, llm)
    for conjunto in conjuntos:
        pares = prepara.completa(config.rutas, conjunto)
        if sistema == "mdeberta":
            print(f"{conjunto}: {clasificador.cortados(pares)} fragmentos cortados a 512 tokens")
        salida = clasificador.clasifica(pares)
        escribe_jsonl([{"id": p["id"], "postura": postura} for p, (postura, _) in zip(pares, salida)],
                      ruta(config.rutas, sistema, conjunto))
        print(f"{conjunto}: F1 macro {f1_macro([p['postura'] for p in pares], [r for r, _ in salida]):.3f}")


def tiempos(config, sistema):
    """
    Segundos de un par suelto y de los cinco fragmentos de una afirmación, uno a uno y sin caché. qwen3:8b se mide en el
    servidor de la universidad, con la red incluida: no es el mismo equipo que la GPU local.
    """
    from factcheck.llm import ClienteLLM
    pares = prepara.completa(config.rutas, "desarrollo")[:N_TIEMPOS]
    cliente = ClienteLLM(replace(config.llm, cache=False), config.rutas.raiz)
    clasificador = crea(sistema, config, cliente)
    if sistema.startswith("prompt_"):
        clasificador.hilos = 1
    clasificador.clasifica(pares[:2])       # la primera vez carga cosas

    def mide(grupos):
        medidas = []
        for g in grupos:
            inicio = time.perf_counter()
            clasificador.clasifica(g)
            medidas.append(time.perf_counter() - inicio)
        return medidas
    uno, cinco = mide([[p] for p in pares]), mide([pares[i:i + 5] for i in range(0, len(pares), 5)])
    datos = {"sistema": sistema, "pares": len(pares), "un_par_mediana": round(statistics.median(uno), 3),
             "un_par_p95": round(float(np.percentile(uno, 95)), 3), "cinco_mediana": round(statistics.median(cinco), 3)}
    salida = ruta(config.rutas, sistema, "tiempos").with_suffix(".json")
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(datos, indent=2) + "\n", encoding="utf-8")
    print(datos)


# --- Métricas ------------------------------------------------------------------------

def _f1(matriz):
    """F1 macro de matrices [..., real, predicha]; la última columna son las respuestas no válidas."""
    aciertos = np.stack([matriz[..., i, i] for i in range(len(POSTURAS))], -1)
    suma = matriz.sum(-1) + matriz.sum(-2)[..., :len(POSTURAS)]
    return np.where(suma > 0, 2 * aciertos / np.maximum(suma, 1), 0.0).mean(-1)


def _matrices(reales, predichas, grupos):
    """Una matriz de confusión por grupo."""
    orden = {g: i for i, g in enumerate(dict.fromkeys(grupos))}
    m = np.zeros((len(orden), len(POSTURAS), len(POSTURAS) + 1))
    for r, p, g in zip(reales, predichas, grupos):
        m[orden[g], POSTURAS.index(r), POSTURAS.index(p) if p in POSTURAS else len(POSTURAS)] += 1
    return m


def f1_macro(reales, predichas):
    return float(_f1(_matrices(reales, predichas, [0] * len(reales)).sum(0)))


def con_intervalo(reales, predichas, grupos, referencia=None, remuestreos=2000, semilla=0):
    """
    (F1 macro, inferior, superior) al 95 %, o la diferencia con la referencia. Se remuestrean grupos enteros (personaje o
    afirmación), porque los pares de un mismo grupo no son independientes.
    """
    m = _matrices(reales, predichas, grupos)
    otras = _matrices(reales, referencia, grupos) if referencia is not None else None
    filas = np.random.default_rng(semilla).integers(0, len(m), size=(remuestreos, len(m)))
    valor, muestras = _f1(m.sum(0)), _f1(m[filas].sum(1))
    if otras is not None:
        valor, muestras = valor - _f1(otras.sum(0)), muestras - _f1(otras[filas].sum(1))
    inf, sup = np.percentile(muestras, [2.5, 97.5])
    return float(valor), float(inf), float(sup)


def _filas(rutas, conjunto):
    return lee_jsonl(prepara.carpeta(rutas) / f"{conjunto}.jsonl")


def _predichas(rutas, sistema, conjunto, pares):
    r = ruta(rutas, sistema, conjunto)
    if not r.exists():
        return None
    por_id = {x["id"]: x["postura"] for x in lee_jsonl(r)}
    return [por_id[p["id"]] for p in pares]


def grupo(par):
    return par.get("grupo") or par.get("personaje") or par["id"]


def prompt_elegido(rutas):
    """El prompt de qwen3:8b con mejor F1 medio en desarrollo."""
    medias = {}
    for s in ("prompt_directo", "prompt_detalle"):
        valores = []
        for c in DESARROLLO:
            pares = _filas(rutas, c)
            predichas = _predichas(rutas, s, c, pares)
            if predichas is None:
                raise ValueError(f"Falta evaluar {s} en {c}")
            valores.append(f1_macro([p["postura"] for p in pares], predichas))
        medias[s] = sum(valores) / len(valores)
    return max(medias, key=medias.get)


def informe(rutas):
    """Las tablas en Markdown."""
    lineas, rival = [], prompt_elegido(rutas)
    for conjunto, titulo in TEST.items():
        pares = _filas(rutas, conjunto)
        reales, grupos = [p["postura"] for p in pares], [grupo(p) for p in pares]
        lineas += ["", f"### {titulo}: {len(pares)} pares", "",
                   "| Sistema | F1 macro | IC 95 % | Acierto | F1 apoya | F1 contradice | F1 no dice nada |", "|---|---|---|---|---|---|---|"]
        for s, nombre in SISTEMAS.items():
            predichas = _predichas(rutas, s, conjunto, pares)
            if predichas is None:
                continue
            valor, inf, sup = con_intervalo(reales, predichas, grupos)
            clases = []
            for c in POSTURAS:
                a = sum(p == r == c for p, r in zip(predichas, reales))
                clases.append(2 * a / max(1, predichas.count(c) + reales.count(c)))
            acierto = sum(p == r for p, r in zip(predichas, reales)) / len(pares)
            lineas.append(f"| {nombre} | {valor:.3f} | [{inf:.3f}; {sup:.3f}] | {acierto:.3f} | " + " | ".join(f"{c:.3f}" for c in clases) + " |")
        lora, prompt = (_predichas(rutas, s, conjunto, pares) for s in ("lora", rival))
        if lora and prompt:
            d, inf, sup = con_intervalo(reales, lora, grupos, prompt)
            lineas += ["", f"LoRA menos {SISTEMAS[rival]}: {d:+.3f} [{inf:+.3f}; {sup:+.3f}]."]
    medidas = [json.loads(ruta(rutas, s, "tiempos").with_suffix(".json").read_text(encoding="utf-8")) for s in SISTEMAS
               if ruta(rutas, s, "tiempos").with_suffix(".json").exists()]
    if medidas:
        lineas += ["", "### Tiempo de respuesta (segundos)", "", "| Sistema | Un par (mediana) | Un par (p95) | Cinco fragmentos |", "|---|---|---|---|"]
        lineas += [f"| {SISTEMAS[m['sistema']]} | {m['un_par_mediana']} | {m['un_par_p95']} | {m['cinco_mediana']} |" for m in medidas]
    return "\n".join(lineas)
