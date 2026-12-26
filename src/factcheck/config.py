"""
Configuración: lee un archivo YAML de configs/ y lo convierte en objetos sencillos.

El archivo se busca en este orden:
    1. el que se pasa a carga_config (opción --config del programa);
    2. la variable de entorno FACTCHECK_CONFIG;
    3. configs/final.yaml en la carpeta actual o en alguna de las que la contienen;
    4. configs/final.yaml del repositorio desde el que se instaló el paquete.
"""

import os
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path

import yaml

POR_DEFECTO = Path("configs") / "final.yaml"
METODOS = ("tfidf", "bm25", "densa", "hibrida", "ninguno")


class ErrorConfig(Exception):
    """El archivo de configuración no existe o tiene algo mal."""


@dataclass(frozen=True)
class ConfigRecuperacion:
    metodo: str = "hibrida"
    bm25_k1: float = 1.5
    bm25_b: float = 0.75
    modelo_denso: str = "e5"
    rrf_c: int = 60


@dataclass(frozen=True)
class ConfigEmbeddings:
    nombre: str
    prefijo_documento: str = ""
    prefijo_consulta: str = ""


@dataclass(frozen=True)
class ConfigVerificacion:
    modelo: str = "qwen3:8b"
    prompt: str = "con_prueba"
    fragmentos: int = 5
    max_por_documento: int = 2
    candidatos: int = 200
    preguntas: int = 0          # preguntas que se generan para buscar también con ellas (0: ninguna)


@dataclass(frozen=True)
class ConfigLLM:
    url: str = ""
    variable_clave: str = "UC3M_LLM_KEY"
    temperatura: float = 0
    num_ctx: int = 8192
    timeout: float = 180
    intentos: int = 3
    espera: float = 5
    verifica_certificado: bool = True
    cache: bool = True


@dataclass(frozen=True)
class Rutas:
    """Dónde está cada archivo de datos. Es el único sitio del código que lo sabe."""
    raiz: Path
    datos: Path

    @property
    def raw(self):
        return self.datos / "raw"

    @property
    def processed(self):
        return self.datos / "processed"

    @property
    def resultados(self):
        return self.datos / "resultados"

    @property
    def corpus(self):
        return self.processed / "corpus.jsonl"

    @property
    def fragmentos(self):
        return self.processed / "chunks.jsonl"

    @property
    def tokens(self):
        return self.processed / "chunks_tokens.jsonl"

    @property
    def chroma(self):
        return self.processed / "chroma"

    @property
    def cache_llm(self):
        return self.processed / "cache_llm"

    @property
    def manifiesto(self):
        return self.datos / "manifiesto_corpus.csv"


@dataclass(frozen=True)
class Config:
    rutas: Rutas
    recuperacion: ConfigRecuperacion = field(default_factory=ConfigRecuperacion)
    verificacion: ConfigVerificacion = field(default_factory=ConfigVerificacion)
    llm: ConfigLLM = field(default_factory=ConfigLLM)
    embeddings: dict = field(default_factory=dict)      # clave -> ConfigEmbeddings


def _construye(clase, valores, seccion):
    """Crea el objeto de una sección y avisa si hay una opción que no existe (una errata, p. ej.)."""
    valores = valores or {}
    validas = {f.name for f in fields(clase)}
    sobran = set(valores) - validas
    if sobran:
        raise ErrorConfig(f"Opciones desconocidas en '{seccion}': {sorted(sobran)}. Válidas: {sorted(validas)}")
    try:
        return clase(**valores)
    except TypeError as e:
        raise ErrorConfig(f"Falta alguna opción en '{seccion}': {e}") from e


def busca_config():
    """Devuelve la ruta del archivo de configuración por defecto."""
    if os.environ.get("FACTCHECK_CONFIG"):
        return Path(os.environ["FACTCHECK_CONFIG"])
    actual = Path.cwd()
    repositorio = Path(__file__).resolve().parents[2]
    for carpeta in [actual, *actual.parents, repositorio]:
        if (carpeta / POR_DEFECTO).exists():
            return carpeta / POR_DEFECTO
    raise ErrorConfig(f"No encuentro {POR_DEFECTO}. Ejecuta el programa dentro del repositorio o usa --config.")


def lee_yaml(ruta):
    """El contenido del archivo. Con "parte_de: otro.yaml" solo hay que escribir lo que cambia."""
    if not ruta.exists():
        raise ErrorConfig(f"No existe el archivo de configuración {ruta}")
    contenido = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    if "parte_de" not in contenido:
        return contenido
    base = lee_yaml(ruta.parent / contenido.pop("parte_de"))
    for clave, valor in contenido.items():
        base[clave] = {**base.get(clave, {}), **valor} if isinstance(valor, dict) else valor
    return base


def carga_config(ruta=None):
    ruta = Path(ruta) if ruta else busca_config()
    contenido = lee_yaml(ruta)

    raiz = (ruta.resolve().parent / contenido.pop("raiz", "..")).resolve()
    rutas = Rutas(raiz=raiz, datos=raiz / contenido.pop("datos", "data"))
    embeddings = {clave: _construye(ConfigEmbeddings, valores, f"embeddings.{clave}")
                  for clave, valores in (contenido.pop("embeddings", None) or {}).items()}
    secciones = {f.name: f.default_factory for f in fields(Config)
                 if f.name not in ("rutas", "embeddings") and is_dataclass(f.default_factory)}
    sobran = set(contenido) - set(secciones)
    if sobran:
        raise ErrorConfig(f"Secciones desconocidas en {ruta.name}: {sorted(sobran)}")
    config = Config(rutas=rutas, embeddings=embeddings,
                    **{s: _construye(clase, contenido.get(s), s) for s, clase in secciones.items()})

    if config.recuperacion.metodo not in METODOS:
        raise ErrorConfig(f"recuperacion.metodo debe ser uno de {METODOS}")
    if config.recuperacion.metodo in ("densa", "hibrida") and config.recuperacion.modelo_denso not in embeddings:
        raise ErrorConfig(f"El modelo '{config.recuperacion.modelo_denso}' no está en la sección 'embeddings'")
    return config
