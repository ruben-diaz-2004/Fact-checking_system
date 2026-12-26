"""
El verificador: busca pruebas, pregunta al LLM y comprueba su respuesta.

    1. Busca los fragmentos y se queda con los mejores, sin pasar de un máximo por documento. Si la
       configuración lo pide, busca también con las preguntas que resuelven la afirmación.
    2. Pide al LLM que copie la frase que prueba el dato, dé un veredicto, lo explique y cite los fragmentos.
    3. Descarta las citas a fragmentos que no existen y, si no hay frase de prueba, cambia el veredicto a
       "sin información": el sistema solo afirma lo que puede apoyar en una fuente.
"""

import re
import time
from dataclasses import dataclass, field

from factcheck.recuperacion.hibrida import fusion_rrf
from factcheck.verificacion.idioma import detecta_idioma
from factcheck.verificacion.preguntas import genera_preguntas
from factcheck.verificacion.prompts import PROMPTS, pide_prueba

VERDADERO, FALSO, SIN_INFORMACION = "verdadero", "falso", "sin_informacion"
VEREDICTOS = {"true": VERDADERO, "false": FALSO, "not_enough_info": SIN_INFORMACION}
IDIOMAS = {"es": "Spanish", "en": "English"}
FUENTES = {"clasicos": "classical text", "whe": "World History Encyclopedia",
           "wikipedia": "Wikipedia", "youtube": "YouTube video transcript"}


@dataclass(frozen=True)
class Respuesta:
    afirmacion: str
    idioma: str
    modelo: str
    veredicto: str | None           # None si el LLM no ha dado un veredicto válido
    veredicto_llm: str | None       # el del LLM, antes de aplicar la regla de la prueba
    explicacion: str
    prueba: str
    prueba_literal: bool            # si la frase está tal cual en los fragmentos
    citas: list[int] = field(default_factory=list)      # números de fragmento, desde 1
    citas_invalidas: int = 0        # citas a fragmentos que no existen, descartadas
    fragmentos: list[dict] = field(default_factory=list)
    preguntas: list[str] = field(default_factory=list)  # las que se han usado para buscar, si las hay
    t_busqueda: float = 0.0         # segundos, con el tiempo de generar las preguntas
    t_llm: float = 0.0

    def registro(self, aid):
        """Lo que se guarda al evaluar, sin el texto de los fragmentos."""
        return {"aid": aid, "modelo": self.modelo, "veredicto": self.veredicto, "veredicto_llm": self.veredicto_llm,
                "idioma_detectado": self.idioma, "explicacion": self.explicacion, "prueba": self.prueba,
                "prueba_literal": self.prueba_literal, "citas": self.citas, "citas_invalidas": self.citas_invalidas,
                "chunks_recuperados": [f["chunk_id"] for f in self.fragmentos],
                "docs_recuperados": [f["doc_id"] for f in self.fragmentos],
                "docs_citados": [self.fragmentos[n - 1]["doc_id"] for n in self.citas], "preguntas": self.preguntas,
                "t_busqueda": self.t_busqueda, "t_llm": self.t_llm}


def lee_citas(citas, total):
    """Acepta 1, "1" o "[1]". Devuelve los números válidos y cuántos se han descartado."""
    lista = citas if isinstance(citas, list) else [citas]
    numeros = {int(n) for c in lista for n in re.findall(r"\d+", str(c))}
    validos = sorted(n for n in numeros if 1 <= n <= total)
    return validos, len(numeros) - len(validos)


def es_literal(prueba, texto):
    def normaliza(t):
        return " ".join(t.lower().split())
    return bool(prueba) and normaliza(prueba) in normaliza(texto)


def monta_pruebas(fragmentos):
    """Los fragmentos numerados, como los ve el LLM."""
    return "\n\n".join(f'[{n}] "{f["titulo"]}" ({FUENTES[f["fuente"]]})\n{f["texto"]}'
                       for n, f in enumerate(fragmentos, 1))


class Verificador:
    def __init__(self, coleccion, buscador, llm, config):
        if config.prompt not in PROMPTS:
            raise ValueError(f"El prompt '{config.prompt}' no existe. Opciones: {sorted(PROMPTS)}")
        if (buscador is None) != (config.prompt == "sin_rag"):
            raise ValueError("El prompt 'sin_rag' y el método de búsqueda 'ninguno' van siempre juntos.")
        if config.prompt == "con_preguntas" and not config.preguntas:
            raise ValueError("El prompt 'con_preguntas' necesita que 'preguntas' sea mayor que 0.")
        self.coleccion = coleccion
        self.buscador = buscador
        self.llm = llm
        self.config = config
        self.prompt = PROMPTS[config.prompt]

    def busca_pruebas(self, afirmacion, preguntas=()):
        """Los fragmentos de la afirmación, fundidos (RRF) con los de cada pregunta."""
        filas = self.buscador.busca(afirmacion, self.config.candidatos)
        if preguntas:
            filas = fusion_rrf([filas, *(self.buscador.busca(p, self.config.candidatos) for p in preguntas)])
        return self.coleccion.elige(filas, self.config.fragmentos, self.config.max_por_documento)

    def verifica(self, afirmacion):
        afirmacion = afirmacion.strip()
        if not afirmacion:
            raise ValueError("La afirmación está vacía.")
        idioma = detecta_idioma(afirmacion)
        if self.buscador is None:
            prompt = self.prompt.format(afirmacion=afirmacion, idioma=IDIOMAS[idioma])
            respuesta = self.llm.pregunta(prompt, self.config.modelo)
            return self.interpreta(respuesta.json(), afirmacion, idioma, [], t_llm=respuesta.segundos)

        preguntas, t_preguntas = [], 0.0
        if self.config.preguntas:
            preguntas, t_preguntas = genera_preguntas(afirmacion, self.llm, self.config.modelo, self.config.preguntas)
        inicio = time.perf_counter()
        fragmentos = self.busca_pruebas(afirmacion, preguntas)
        t_busqueda = time.perf_counter() - inicio + t_preguntas
        if not fragmentos:
            return Respuesta(afirmacion, idioma, self.config.modelo, SIN_INFORMACION, None, "", "", False,
                             preguntas=preguntas, t_busqueda=t_busqueda)

        # Los prompts sin hueco para las preguntas no las reciben; si no hay ninguna, va una general
        prompt = self.prompt.format(pruebas=monta_pruebas(fragmentos), afirmacion=afirmacion, idioma=IDIOMAS[idioma],
                                    preguntas="\n".join(f"- {p}" for p in preguntas or ["Is the claim true?"]))
        respuesta = self.llm.pregunta(prompt, self.config.modelo)
        return self.interpreta(respuesta.json(), afirmacion, idioma, fragmentos, preguntas, t_busqueda,
                               respuesta.segundos)

    def interpreta(self, datos, afirmacion, idioma, fragmentos, preguntas=(), t_busqueda=0.0, t_llm=0.0):
        """Convierte el JSON del LLM en una respuesta y aplica las comprobaciones."""
        veredicto_llm = VEREDICTOS.get(str(datos.get("verdict", "")).strip().lower())
        prueba = str(datos.get("evidence") or "").strip().strip('"«»')
        veredicto = veredicto_llm
        if pide_prueba(self.prompt) and not prueba and veredicto in (VERDADERO, FALSO):
            veredicto = SIN_INFORMACION
        citas, invalidas = [], 0
        if veredicto != SIN_INFORMACION:
            citas, invalidas = lee_citas(datos.get("citations", []), len(fragmentos))
        return Respuesta(afirmacion=afirmacion, idioma=idioma, modelo=self.config.modelo, veredicto=veredicto,
                         veredicto_llm=veredicto_llm, explicacion=str(datos.get("explanation", "")), prueba=prueba,
                         prueba_literal=es_literal(prueba, monta_pruebas(fragmentos)), citas=citas,
                         citas_invalidas=invalidas, fragmentos=fragmentos, preguntas=list(preguntas),
                         t_busqueda=t_busqueda, t_llm=t_llm)
