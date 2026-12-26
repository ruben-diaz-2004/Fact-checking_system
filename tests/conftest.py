"""Piezas comunes de los tests: un corpus de juguete, un LLM falso y el corpus real si está disponible."""

import json

import pytest

from factcheck.config import ConfigVerificacion, carga_config
from factcheck.llm.cliente import RespuestaLLM
from factcheck.recuperacion import Coleccion
from factcheck.verificacion import Verificador


def fragmento(chunk_id, texto, fuente="wikipedia", **otros):
    return {"chunk_id": chunk_id, "doc_id": chunk_id.rsplit("_c", 1)[0], "fuente": fuente, "titulo": "Título",
            "texto": texto, "seccion": "", "url": "https://ejemplo.org/a", "tipo_fuente": "enciclopedica", **otros}


FRAGMENTOS = [
    fragmento("thor_c01", "Thor is the son of Odin and Jord."),
    fragmento("thor_c02", "Thor fights the giants with his hammer."),
    fragmento("thor_c03", "Thor fishes for the serpent."),
    fragmento("zeus_c01", "Zeus is the son of Cronus.", seccion="Birth"),
    fragmento("yt_abc_c01", "Loki is the father of Fenrir.", "youtube", segundo=125,
              url="https://www.youtube.com/watch?v=abc", seccion="t=125"),
]


class LLMFalso:
    """Devuelve las respuestas que se le dan, en orden (la última se repite), y guarda los prompts que recibe."""

    def __init__(self, *respuestas):
        self.textos = [r if isinstance(r, str) else json.dumps(r) for r in respuestas]
        self.prompts = []

    def pregunta(self, prompt, modelo, temperatura=None):
        self.prompts.append(prompt)
        return RespuestaLLM(self.textos.pop(0) if len(self.textos) > 1 else self.textos[0], 0.5)


class BuscadorFalso:
    def __init__(self, filas):
        self.filas = filas

    def busca(self, consulta, n):
        return self.filas[:n]


@pytest.fixture
def coleccion():
    return Coleccion(FRAGMENTOS, [{"chunk_id": f["chunk_id"], "tokens": f["texto"].lower().strip(".").split()}
                                  for f in FRAGMENTOS])


@pytest.fixture
def crea(coleccion):
    """crea(respuesta) monta un verificador con el corpus de juguete y un LLM que contesta eso."""
    def _crea(respuesta, filas=(0, 1, 2, 3, 4), **opciones):
        return Verificador(coleccion, BuscadorFalso(list(filas)), LLMFalso(respuesta), ConfigVerificacion(**opciones))
    return _crea


@pytest.fixture(scope="session")
def config():
    return carga_config()


@pytest.fixture(scope="session")
def coleccion_real(config):
    if not (config.rutas.fragmentos.exists() and config.rutas.tokens.exists() and config.rutas.chroma.exists()):
        pytest.skip("no está el corpus indexado (data/processed)")
    return Coleccion.carga(config.rutas)
