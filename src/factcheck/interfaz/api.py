"""
API HTTP mínima, pensada para que la use una web.

    GET  /salud        {"estado": "ok", "fragmentos": 19792, "modelo": "qwen3:8b"}
    POST /verificar    {"afirmacion": "..."}  ->  lo mismo que factcheck verifica --json

Documentación interactiva en /docs. Se arranca con: factcheck api
"""

from threading import Lock

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from factcheck import __version__
from factcheck.llm import ErrorLLM
from factcheck.verificacion import para_usuario


class Peticion(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    afirmacion: str = Field(min_length=1, max_length=1000)


def crea_app(verificador):
    app = FastAPI(title="Fact-checking de mitología", version=__version__)
    turno = Lock()      # las peticiones se atienden de una en una: los modelos no están pensados para varios hilos

    @app.get("/salud")
    def salud():
        return {"estado": "ok", "fragmentos": len(verificador.coleccion), "modelo": verificador.config.modelo}

    @app.post("/verificar")
    def verificar(peticion: Peticion):
        try:
            with turno:
                return para_usuario(verificador.verifica(peticion.afirmacion))
        except ErrorLLM as e:
            raise HTTPException(status_code=503, detail=str(e)) from e

    return app
