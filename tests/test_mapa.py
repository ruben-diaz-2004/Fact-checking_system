"""El mapa de pruebas, con un clasificador y un parecido de juguete. Sin modelos ni GPU."""

import re

import pytest
from conftest import fragmento
from fastapi.testclient import TestClient

from factcheck.interfaz.api import WEB, crea_app
from factcheck.interfaz.mapa import Mapa, frase_cercana, frases,fuente_antigua, nombre_fuente
from factcheck.postura import APOYA, CONTRADICE, NADA

BUENA = {"evidence": "Thor is the son of Odin", "verdict": "true", "explanation": "It says so.", "citations": [1]}


def palabras_comunes(afirmacion, frases):
    suyas = set(re.findall(r"\w+", afirmacion.lower()))
    return [len(suyas & set(re.findall(r"\w+", f.lower()))) for f in frases]


class ClasificadorFalso:
    def __init__(self, *posturas):
        self.posturas, self.pares = posturas, []

    def clasifica(self, pares):
        self.pares = pares
        return list(zip(self.posturas, [0.1] * len(pares)))


def cliente(verificador, clasificador):
    return TestClient(crea_app(verificador, Mapa(verificador, clasificador, palabras_comunes)))


def test_los_fragmentos_son_los_del_verificador_y_en_su_orden(crea):
    v = crea(BUENA)
    clasificador = ClasificadorFalso(APOYA, CONTRADICE, NADA, NADA)
    datos = cliente(v, clasificador).post("/fragmentos", json={"afirmacion": " Thor is the son of Odin "}).json()
    esperados = [f["chunk_id"] for f in v.verifica("Thor is the son of Odin").fragmentos]
    assert [f["chunk_id"] for f in datos["fragmentos"]] == esperados
    assert [f["puesto"] for f in datos["fragmentos"]] == [1, 2, 3, 4]
    assert [f["postura"] for f in datos["fragmentos"]] == [APOYA, CONTRADICE, NADA, NADA]
    assert clasificador.pares[0] == {"texto": "Thor is the son of Odin and Jord.", "afirmacion": "Thor is the son of Odin"}
    assert datos["enfrentadas"] and datos["con_postura"]


def test_la_postura_no_cambia_el_veredicto(crea):
    c = cliente(crea(BUENA), ClasificadorFalso(*[CONTRADICE] * 4))
    assert not c.post("/fragmentos", json={"afirmacion": "Thor is the son of Odin"}).json()["enfrentadas"]
    assert c.post("/verificar", json={"afirmacion": "Thor is the son of Odin"}).json()["veredicto"] == "verdadero"


class SinMemoria:
    def clasifica(self, pares):
        raise RuntimeError("CUDA out of memory")


@pytest.mark.parametrize("clasificador", [None, SinMemoria()])
def test_sin_lora_hay_mapa_pero_sin_color(crea, clasificador):
    datos = cliente(crea(BUENA), clasificador).post("/fragmentos", json={"afirmacion": "Thor is a god"}).json()
    assert {f["postura"] for f in datos["fragmentos"]} == {None}
    assert not datos["con_postura"] and not datos["enfrentadas"]


def test_sin_fragmentos(crea):
    datos = cliente(crea(BUENA, filas=()), ClasificadorFalso()).post("/fragmentos", json={"afirmacion": "x"}).json()
    assert datos["fragmentos"] == [] and not datos["enfrentadas"]


def test_frase_cercana_es_copia_literal():
    texto = "Yes. Thor fights giants.\n\nThor is the son of Odin. He has a hammer."
    assert frase_cercana("Thor is the son of Odin", texto, palabras_comunes) == "Thor is the son of Odin."
    assert frase_cercana("Thor", "Thor.", palabras_comunes) == "Thor."


def test_los_subtitulos_sin_puntos_se_parten_sin_cambiar_el_texto():
    texto = " ".join(f"palabra{i}" for i in range(100))
    trozos = frases(texto)
    assert [len(t.split()) for t in trozos] == [30, 30, 30, 10] and " ".join(trozos) == texto
    assert frases("Una frase. Otra más.") == ["Una frase.", "Otra más."] and frases("") == []


@pytest.mark.parametrize("frase, nombres", [
    ("Hesiod interpreted her name as risen from the foam.", ["Hesíodo"]),
    ("According to Hesiod, Horkos was the son of Eris.", ["Hesíodo"]),
    ("Pausanias says that he was born in Thebes.", ["Pausanias"]),
    ("In Homer's Iliad she is the daughter of Dione.", ["Homero", "Ilíada"]),
    ("He was, according to the Roman poet Ovid, a hunter.", ["Ovidio"]),
    ("In the Prose Edda, Loki is the father of Hel.", ["Edda en prosa"]),
])
def test_autor_nombrado_en_la_frase(frase, nombres):
    assert fuente_antigua(fragmento("a_c01", frase), frase) == {"tipo": "cita", "nombres": nombres}


@pytest.mark.parametrize("frase", ["Aphrodite was the daughter of Zeus and Dione.", "Some say that he died in Athens.",
                                   "Plato, Sparta and Corinth are on the map."])
def test_si_no_consta_el_autor_no_se_inventa(frase):
    # Aunque lo nombre otra parte del fragmento: solo vale la frase que se enseña
    assert fuente_antigua(fragmento("a_c01", frase + " Homer says otherwise."), frase) is None


def test_los_textos_antiguos_y_bulfinch():
    iliada = fragmento("iliada_01_c01", "Sing.", "clasicos", autor="Homero", tipo_fuente="primaria")
    bulfinch = fragmento("bulfinch_01_c01", "Sing.", "clasicos", autor="Bulfinch", tipo_fuente="divulgativa")
    assert fuente_antigua(iliada, "Sing.") == {"tipo": "texto", "nombres": ["Homero"]}
    assert fuente_antigua(bulfinch, "Sing.") is None and nombre_fuente(bulfinch) == "Bulfinch (divulgación moderna)"


def test_la_pantalla_no_pide_nada_a_internet(crea):
    c = cliente(crea(BUENA), None)
    assert "Mapa de pruebas" in c.get("/").text
    assert c.get("/salud").status_code == 200       # la pantalla no tapa la API
    for archivo in WEB.iterdir():
        texto = archivo.read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")
        assert not re.search(r"https?://|@import", texto), archivo.name
        assert c.get(f"/{archivo.name}").status_code == 200


def test_la_api_de_siempre_no_tiene_pantalla(crea):
    c = TestClient(crea_app(crea(BUENA)))
    assert c.get("/").status_code == 404 and c.post("/fragmentos", json={"afirmacion": "x"}).status_code == 404
