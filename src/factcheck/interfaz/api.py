"""
API HTTP mínima, pensada para que la use una web.

    GET  /salud        {"estado": "ok", "fragmentos": 19792, "modelo": "qwen3:8b"}
    POST /verificar    {"afirmacion": "..."}  ->  lo mismo que factcheck verifica --json

Documentación interactiva en /docs. Se arranca con: factcheck api

Con el mapa de pruebas (factcheck mapa) hay además:

    GET  /             la pantalla
    POST /fragmentos   {"afirmacion": "..."}  ->  los fragmentos, con la postura que les da el LoRA
    GET  /banco        las afirmaciones de ejemplo, sin ninguna respuesta
"""

from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from factcheck import __version__
from factcheck.interfaz import banco
from factcheck.llm import ErrorLLM
from factcheck.verificacion import para_usuario

WEB = Path(__file__).parent / "web"


class Peticion(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    afirmacion: str = Field(min_length=1, max_length=1000)


def crea_app(verificador, mapa=None):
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

    if mapa is not None:
        @app.post("/fragmentos")
        def fragmentos(peticion: Peticion):
            with turno:
                return mapa.fragmentos(peticion.afirmacion)

        @app.get("/banco")
        def ejemplos():
            return banco.para_pantalla()

        app.mount("/", StaticFiles(directory=WEB, html=True))       # al final: recoge todo lo que no es una ruta

    return app
