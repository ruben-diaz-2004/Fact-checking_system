"""
El banco de afirmaciones del mapa: ejemplos de demostración, para elegirlos desde la pantalla.

No es un conjunto de evaluación: nadie ha revisado las respuestas y no se calcula ninguna métrica con él. La columna
«pensada_como» solo sirve para que haya de todo al escribirlo. Nunca llega a la pantalla: los veredictos los da el sistema.
"""

import csv
from pathlib import Path

ARCHIVO = Path(__file__).parent / "banco.csv"
VISIBLES = ("mitologia", "tema", "idioma", "dificultad", "afirmacion")


def lee():
    with open(ARCHIVO, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def para_pantalla():
    return [{campo: fila[campo] for campo in VISIBLES} for fila in lee()]
