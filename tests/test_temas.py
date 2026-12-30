import csv
import xml.etree.ElementTree as ET

import pytest

from factcheck.archivos import lee_jsonl
from factcheck.evaluacion import temas as T
from factcheck.evaluacion.generacion import carga_afirmaciones


@pytest.mark.parametrize("texto, tema", [
    ("Turnus kills Pallas, the son of Evander.", "Muertes"),                # gana la primera regla que encaja
    ("Baldr is the son of Odin and Frigg.", "Parentescos y parejas"),
    ("Opus fue hijo de Zeus y de Protogenia.", "Parentescos y parejas"),
    ("Pyrrhus attempted to assault Rhea, the mother of the gods.", T.OTROS),
    ("The poet Lycophron was born in Euboea.", "Lugares y viajes"),
    ("Thor llevaba un martillo.", "Objetos"),
    ("Famine executes the orders of Ceres.", T.OTROS),
])
def test_tema_de(texto, tema):
    assert T.tema_de(texto) == tema


def afirmacion(aid, qid, texto, etiqueta):
    return {"aid": aid, "qid": qid, "afirmacion": texto, "etiqueta": etiqueta}


AFIRMACIONES = [afirmacion("a1", "q1", "Baldr is the son of Odin.", "verdadero"),
                afirmacion("a1_es", "q1", "Baldr desciende de Odín.", "verdadero"),
                afirmacion("a2", "q1", "Baldr comes from Thor.", "falso"),
                afirmacion("a3", "", "Thor killed a giant.", "sin_informacion"),
                afirmacion("a4", "q4", "Orion was killed by Artemis.", "depende")]
REGISTROS = [{"aid": a, "veredicto": v} for a, v in
             (("a1", "verdadero"), ("a1_es", None), ("a2", "verdadero"), ("a3", "sin_informacion"), ("a4", "falso"))]


def test_la_familia_comparte_tema_y_las_depende_van_aparte():
    d = T.cuenta(REGISTROS, AFIRMACIONES)
    parentescos, muertes = d["Parentescos y parejas"], d["Muertes"]
    assert (parentescos["n"], parentescos["familias"], parentescos["fallos"]) == (3, 1, 2)      # la no válida es un fallo
    assert parentescos["fallos_por_etiqueta"] == [1, 1, 0]
    assert (muertes["n"], muertes["fallos"], muertes["depende"]) == (1, 0, 1)
    assert T.acuerdo_entre_idiomas(AFIRMACIONES) == (0, 1)


def test_tabla_y_grafico():
    d = T.cuenta(REGISTROS, AFIRMACIONES)
    assert T.en_orden(d) == ["Parentescos y parejas", "Muertes"]
    assert "| Parentescos y parejas * | 3 (1) | 2 | 67 %" in T.tabla(d, d)
    assert ET.fromstring(T.grafico(d, 0.5)).tag.endswith("svg")


def test_lo_publicado_sale_de_los_resultados(config):
    rutas = config.rutas
    with open(rutas.resultados / "temas.csv", encoding="utf-8", newline="") as f:
        publicado = {(x["conjunto"], x["aid"]): x["tema"] for x in csv.DictReader(f)}
    ajuste, test = carga_afirmaciones(rutas), carga_afirmaciones(rutas, "afirmaciones_test.jsonl")
    assert publicado == {**{("ajuste", a): t for a, t in T.asigna(ajuste).items()}, **{("test", a): t for a, t in T.asigna(test).items()}}
    d = T.cuenta(lee_jsonl(rutas.resultados / "final.jsonl"), ajuste)
    assert sum(x["n"] for x in d.values()) == 250 and sum(x["fallos"] for x in d.values()) == 50
    figura = (rutas.raiz / "docs" / "figuras" / "fallos_por_tema.svg").read_text(encoding="utf-8")
    assert figura == T.grafico(d, 50 / 250)
