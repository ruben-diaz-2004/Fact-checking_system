"""Lectura y escritura de archivos .jsonl (un objeto JSON por línea)."""

import json


class FaltanDatos(Exception):
    """Falta un archivo que se genera con otro comando."""


def lee_jsonl(ruta, como_crearlo=None):
    if not ruta.exists():
        ayuda = f" Se crea con: {como_crearlo}" if como_crearlo else ""
        raise FaltanDatos(f"No existe {ruta}.{ayuda}")
    with open(ruta, encoding="utf-8") as f:
        return [json.loads(linea) for linea in f if linea.strip()]


def escribe_jsonl(registros, ruta):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        for r in registros:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
