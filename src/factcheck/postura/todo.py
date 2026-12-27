"""
Todos los pasos de la extensión, desde los votos hasta el informe, con una sola orden: factcheck postura todo

Cada paso va en su propio proceso, para que la GPU quede libre entre uno y otro. Los que ya tienen su resultado se
saltan: si se corta, se repite la orden y sigue donde estaba. No publica nada ni toca git.
"""

import subprocess
import sys

from factcheck.postura import entrena, evalua, prepara

CONTROL = "lora_solo_afirmacion"
LOCALES = ("mdeberta", "base", "lora", CONTROL)


def pasos(rutas):
    """(orden, archivo que deja) de cada paso. Es un generador: el prompt rival se decide cuando ya hay datos de desarrollo."""
    def evaluacion(sistema, conjuntos):
        for c in conjuntos:
            yield ["evalua", sistema, c], evalua.ruta(rutas, sistema, c)

    yield ["datos", "--generados"], prepara.carpeta(rutas) / "generados.jsonl"
    yield ["votos"], prepara.carpeta(rutas) / "reales.jsonl"
    yield ["entrena", "lora"], entrena.ruta_datos(rutas, "lora")
    yield ["entrena", CONTROL, "--solo-afirmacion"], entrena.ruta_datos(rutas, CONTROL)
    for prompt in ("prompt_directo", "prompt_detalle"):
        yield from evaluacion(prompt, evalua.DESARROLLO)
    rival = evalua.prompt_elegido(rutas)
    for sistema in (rival, *LOCALES):
        yield from evaluacion(sistema, evalua.TEST)
    for sistema in (rival, "mdeberta", "lora"):
        yield ["tiempos", sistema], evalua.ruta(rutas, sistema, "tiempos").with_suffix(".json")


def ejecuta(rutas, lanza=subprocess.run):
    for orden, resultado in pasos(rutas):
        texto = " ".join(orden)
        if resultado.exists():
            print(f"== {texto}: ya estaba", flush=True)
            continue
        print(f"== {texto}", flush=True)
        if lanza([sys.executable, "-m", "factcheck", "postura", *orden], cwd=rutas.raiz).returncode or not resultado.exists():
            print(f"Se ha parado en: {texto}. Al repetir la orden sigue desde aquí.")
            return 1
    informe = evalua.informe(rutas)
    (rutas.resultados / "postura" / "informe.md").write_text(informe + "\n", encoding="utf-8")
    print(informe)
    return 0
