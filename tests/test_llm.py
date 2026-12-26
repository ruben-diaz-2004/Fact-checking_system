import json

import pytest
import requests

from factcheck.config import ConfigLLM
from factcheck.llm import ClienteLLM, ErrorLLM


class Sesion:
    """Servidor falso: devuelve en orden los códigos (o lanza las excepciones) que se le dan."""

    def __init__(self, *respuestas):
        self.respuestas = list(respuestas)
        self.peticiones = []

    def post(self, url, json, headers, verify, timeout):
        self.peticiones.append(json)
        siguiente = self.respuestas.pop(0)
        if isinstance(siguiente, Exception):
            raise siguiente
        r = requests.Response()
        r.status_code = siguiente
        r._content = CUERPO
        return r


CUERPO = json.dumps({"response": json.dumps({"a": 1})}).encode()


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAVE_DE_PRUEBA", "secreta")

    def _cliente(*respuestas):
        config = ConfigLLM(url="http://falso", variable_clave="CLAVE_DE_PRUEBA", espera=0)
        return ClienteLLM(config, tmp_path, tmp_path / "cache", Sesion(*respuestas))
    return _cliente


def test_la_segunda_vez_sale_de_la_cache(cliente):
    llm = cliente(200)
    primera, segunda = llm.pregunta("hola", "m"), llm.pregunta("hola", "m")
    assert primera.json() == segunda.json() == {"a": 1}
    assert (primera.de_cache, segunda.de_cache) == (False, True)
    assert primera.segundos == segunda.segundos


def test_si_cambia_algo_se_vuelve_a_preguntar(cliente):
    llm = cliente(200, 200, 200, 200)
    for args in (("hola", "m"), ("adiós", "m"), ("hola", "otro"), ("hola", "m", 0.5)):
        assert not llm.pregunta(*args).de_cache


def test_reintenta_los_fallos_pasajeros(cliente):
    llm = cliente(requests.ConnectionError(), 503, 200)
    assert llm.pregunta("hola", "m").json() == {"a": 1}
    assert len(llm.sesion.peticiones) == 3


@pytest.mark.parametrize("codigo", [401, 404])
def test_no_reintenta_los_definitivos(cliente, codigo):
    llm = cliente(codigo, 200)
    with pytest.raises(ErrorLLM):
        llm.pregunta("hola", "m")
    assert len(llm.sesion.peticiones) == 1


def test_se_rinde_y_no_guarda_el_fallo(cliente, tmp_path):
    with pytest.raises(ErrorLLM):
        cliente(500, 500, 500).pregunta("hola", "m")
    assert not list(tmp_path.rglob("*.json"))


def test_sin_clave_lo_dice(tmp_path, monkeypatch):
    monkeypatch.delenv("CLAVE_DE_PRUEBA", raising=False)
    with pytest.raises(ErrorLLM, match="CLAVE_DE_PRUEBA"):
        ClienteLLM(ConfigLLM(variable_clave="CLAVE_DE_PRUEBA"), tmp_path, sesion=Sesion()).pregunta("hola", "m")


def test_la_clave_no_se_guarda(cliente, tmp_path):
    cliente(200).pregunta("hola", "m")
    guardados = [p.read_text(encoding="utf-8") for p in tmp_path.rglob("*.json")]
    assert len(guardados) == 1 and "secreta" not in guardados[0]


def test_qwen3_no_razona_en_voz_alta(cliente):
    llm = cliente(200, 200)
    llm.pregunta("hola", "qwen3:8b")
    llm.pregunta("hola", "llama3.1:8b")
    assert [p.get("think") for p in llm.sesion.peticiones] == [False, None]
