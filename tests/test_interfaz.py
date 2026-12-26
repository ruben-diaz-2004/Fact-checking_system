import json

import pytest
from fastapi.testclient import TestClient

import factcheck.verificacion
from factcheck.interfaz.api import crea_app
from factcheck.interfaz.terminal import main
from factcheck.llm import ErrorLLM

BUENA = {"evidence": "Thor is the son of Odin", "verdict": "true", "explanation": "It says so.", "citations": [1]}


@pytest.fixture
def con_verificador(crea, monkeypatch):
    v = crea(BUENA)
    monkeypatch.setattr(factcheck.verificacion, "crea_verificador", lambda config: v)
    return v


def test_verifica(con_verificador, capsys):
    assert main(["verifica", "Thor is the son of Odin"]) == 0
    salida = capsys.readouterr().out
    assert "Verdict: TRUE" in salida and "[1] Título (Wikipedia)" in salida


def test_verifica_en_json(con_verificador, capsys):
    assert main(["verifica", "Thor is the son of Odin", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["fuentes"][0]["chunk_id"] == "thor_c01"


def test_los_errores_no_ensenan_la_traza(capsys, tmp_path):
    assert main(["--config", str(tmp_path / "nada.yaml"), "verifica", "x"]) == 2
    assert capsys.readouterr().err.startswith("Error: No existe")


def test_ayuda(capsys):
    with pytest.raises(SystemExit) as fin:
        main(["--help"])
    assert fin.value.code == 0 and "verifica" in capsys.readouterr().out


def test_api(crea):
    cliente = TestClient(crea_app(crea(BUENA)))
    assert cliente.get("/salud").json() == {"estado": "ok", "fragmentos": 5, "modelo": "qwen3:8b"}
    r = cliente.post("/verificar", json={"afirmacion": "Thor is the son of Odin"})
    assert r.status_code == 200 and r.json()["veredicto"] == "verdadero"
    assert cliente.post("/verificar", json={"afirmacion": "  "}).status_code == 422


def test_api_sin_servidor_llm(crea, monkeypatch):
    v = crea(BUENA)

    def falla(*args):
        raise ErrorLLM("no responde")
    monkeypatch.setattr(v.llm, "pregunta", falla)
    r = TestClient(crea_app(v)).post("/verificar", json={"afirmacion": "Thor is a god"})
    assert (r.status_code, r.json()["detail"]) == (503, "no responde")
