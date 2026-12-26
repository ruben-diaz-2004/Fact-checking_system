"""Verificación de afirmaciones: de la búsqueda de pruebas a la respuesta para el usuario."""

from factcheck.verificacion.presentacion import como_texto, para_usuario
from factcheck.verificacion.verificador import Respuesta, Verificador

__all__ = ["Verificador", "Respuesta", "para_usuario", "como_texto", "crea_verificador"]


def crea_verificador(config):
    """Monta el sistema completo a partir de la configuración."""
    from factcheck.llm import ClienteLLM
    from factcheck.recuperacion import Coleccion, crea_buscador
    coleccion = Coleccion.carga(config.rutas)
    llm = ClienteLLM(config.llm, config.rutas.raiz, config.rutas.cache_llm)
    return Verificador(coleccion, crea_buscador(config, coleccion), llm, config.verificacion)
