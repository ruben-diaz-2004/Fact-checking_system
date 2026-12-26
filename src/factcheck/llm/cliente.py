"""
Único cliente del LLM de todo el proyecto (API de Ollama, como la del servidor de la UC3M).

- Reintenta los fallos pasajeros (red, servidor saturado), pero no los definitivos (clave mal, modelo
  que no existe).
- Guarda cada respuesta en disco. La clave de la caché sale del modelo, el prompt y las opciones: si
  cambia cualquiera de ellos se vuelve a preguntar, y si no, se reutiliza la respuesta.
- La clave de la API se lee del entorno o del archivo .env de la raíz, y nunca se guarda ni se muestra.
"""

import hashlib
import json
import os
import time
from dataclasses import dataclass

import requests
import urllib3


class ErrorLLM(Exception):
    """El servidor del LLM no ha dado una respuesta."""


@dataclass(frozen=True)
class RespuestaLLM:
    texto: str
    segundos: float         # lo que tardó el servidor (también si ahora sale de la caché)
    de_cache: bool = False

    def json(self):
        """El objeto JSON de la respuesta, o {} si el modelo no ha escrito un JSON válido."""
        try:
            datos = json.loads(self.texto)
        except json.JSONDecodeError:
            return {}
        return datos if isinstance(datos, dict) else {}


def lee_clave(variable, raiz):
    """Busca la clave en la variable de entorno y, si no está, en el archivo .env."""
    if os.environ.get(variable, "").strip():
        return os.environ[variable].strip()
    ruta = raiz / ".env"
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            nombre, _, valor = linea.partition("=")
            if nombre.strip() == variable and valor.strip():
                return valor.strip().strip("\"'")
    raise ErrorLLM(f"Falta la clave del LLM: define la variable de entorno {variable} "
                   f"o ponla en el archivo .env de la carpeta del proyecto.")


class ClienteLLM:
    def __init__(self, config, raiz, carpeta_cache=None, sesion=None):
        self.config = config
        self.raiz = raiz
        self.carpeta_cache = carpeta_cache if config.cache else None
        self.sesion = sesion or requests.Session()
        if not config.verifica_certificado:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    def pregunta(self, prompt, modelo, temperatura=None):
        """Manda un prompt y devuelve la respuesta, que se pide siempre en formato JSON."""
        opciones = {"temperature": self.config.temperatura if temperatura is None else temperatura,
                    "num_ctx": self.config.num_ctx}
        datos = {"model": modelo, "prompt": prompt, "stream": False, "format": "json", "options": opciones}
        if modelo.startswith("qwen3"):
            datos["think"] = False      # si no, qwen3 razona en voz alta antes de responder

        ruta = self._ruta_cache(datos)
        if ruta and ruta.exists():
            guardado = json.loads(ruta.read_text(encoding="utf-8"))
            return RespuestaLLM(guardado["respuesta"], guardado["segundos"], de_cache=True)

        inicio = time.perf_counter()
        texto = self._llama(datos)
        respuesta = RespuestaLLM(texto, time.perf_counter() - inicio)
        if ruta:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            # Se escribe aparte y se renombra: si se corta a medias, no queda una respuesta rota
            provisional = ruta.with_suffix(f".{os.getpid()}.tmp")
            provisional.write_text(json.dumps({"modelo": modelo, "respuesta": texto,
                                               "segundos": respuesta.segundos}, ensure_ascii=False), encoding="utf-8")
            provisional.replace(ruta)
        return respuesta

    def _ruta_cache(self, datos):
        if self.carpeta_cache is None:
            return None
        huella = hashlib.sha256(json.dumps(datos, sort_keys=True).encode("utf-8")).hexdigest()
        return self.carpeta_cache / huella[:2] / f"{huella}.json"

    def _llama(self, datos):
        clave = lee_clave(self.config.variable_clave, self.raiz)
        for intento in range(1, self.config.intentos + 1):
            try:
                r = self.sesion.post(self.config.url, json=datos, headers={"X-API-KEY": clave},
                                     verify=self.config.verifica_certificado, timeout=self.config.timeout)
                if r.status_code in (401, 403):
                    raise ErrorLLM("El servidor del LLM ha rechazado la clave.")
                if 400 <= r.status_code < 500 and r.status_code not in (408, 429):
                    raise ErrorLLM(f"El servidor del LLM no acepta la petición (código {r.status_code}): "
                                   f"¿existe el modelo '{datos['model']}'?")
                r.raise_for_status()
                return r.json()["response"]
            except (requests.RequestException, ValueError, KeyError) as e:
                if intento == self.config.intentos:
                    raise ErrorLLM(f"El servidor del LLM no responde tras {intento} intentos "
                                   f"({type(e).__name__}).") from e
                time.sleep(self.config.espera)
        raise ErrorLLM("La configuración del LLM necesita al menos un intento.")
