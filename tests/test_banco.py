"""El banco de afirmaciones de la pantalla: que haya de todo, sin respuestas a la vista y sin copiar los conjuntos de evaluación."""

import re
from collections import Counter

from fastapi.testclient import TestClient

from factcheck.evaluacion.generacion import carga_afirmaciones
from factcheck.interfaz import banco
from factcheck.interfaz.api import WEB, crea_app
from factcheck.interfaz.mapa import Mapa

VALORES = {"mitologia": {"griega", "romana", "nordica"}, "idioma": {"es", "en"}, "dificultad": {"facil", "dificil"},
           "tema": {"dioses", "heroes", "criaturas", "parentescos", "muertes", "lugares", "objetos"},
           "pensada_como": {"verdadera", "falsa", "sin_pruebas", "fuentes_distintas"}}


def palabras(texto):
    return set(re.findall(r"\w+", texto.lower()))


def test_hay_de_todo_y_no_se_repite():
    filas = banco.lee()
    assert len(filas) >= 200
    assert len({f["afirmacion"].lower() for f in filas}) == len(filas)
    for campo, valores in VALORES.items():
        assert set(Counter(f[campo] for f in filas)) == valores
    # Cada mitología tiene de los cuatro tipos y en los dos idiomas
    assert len({(f["mitologia"], f["pensada_como"], f["idioma"]) for f in filas}) == 3 * 4 * 2


def test_no_copia_las_de_ajuste_ni_las_del_test(config):
    usadas = [palabras(a["afirmacion"]) for n in ("afirmaciones.jsonl", "afirmaciones_test.jsonl") for a in carga_afirmaciones(config.rutas, n)]
    for f in banco.lee():
        p = palabras(f["afirmacion"])
        assert all(len(p & u) / len(p | u) < 0.8 for u in usadas), f["afirmacion"]


def test_la_pantalla_recibe_las_afirmaciones_sin_respuesta(crea):
    v = crea({})
    datos = TestClient(crea_app(v, Mapa(v, None, None))).get("/banco").json()
    assert len(datos) == len(banco.lee()) and set(datos[0]) == set(banco.VISIBLES)
    assert "pensada_como" not in "".join(a.read_text(encoding="utf-8") for a in WEB.iterdir())


def test_las_categorias_tienen_nombre_en_la_pantalla():
    js = (WEB / "mapa.js").read_text(encoding="utf-8")
    for campo in ("mitologia", "tema", "idioma", "dificultad"):
        assert all(f"{valor}: " in js for valor in VALORES[campo])
