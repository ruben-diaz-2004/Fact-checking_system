"""
Los clasificadores que se comparan. Todos tienen clasifica(pares) -> [(postura o None, segundos)], con el texto del
fragmento en par["texto"].

    PorPrompt   qwen3:8b en el servidor, con un prompt
    Inferencia  mDeBERTa ya entrenado para inferencia textual, sin ajustar
    Local       un Qwen3 pequeño en la GPU, con o sin el adaptador LoRA
"""

import time
from concurrent.futures import ThreadPoolExecutor

from factcheck.postura import APOYA, CONTRADICE, NADA

EN_INGLES = {"supports": APOYA, "contradicts": CONTRADICE, "neutral": NADA}
PALABRA = {postura: palabra for palabra, postura in EN_INGLES.items()}
MDEBERTA = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"
REVISIONES = {MDEBERTA: "b5113eb38ab63efdd7f280f8c144ea8b13f978ce",
              "Qwen/Qwen3-0.6B": "c1899de289a04d12100db370d81485cdf75e47ca",
              "Qwen/Qwen3-1.7B": "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"}

DEFINICIONES = """- "supports": the passage says, or clearly implies, everything the claim says.
- "contradicts": the passage says something incompatible with the claim. One different detail is enough (another father, place, number...).
- "neutral": the passage does not let us know whether the claim is true or false, even if it mentions the same characters."""

DIRECTO = """Decide what the passage says about the claim, using ONLY the passage and not your own knowledge.

""" + DEFINICIONES + """

Passage:
{fragmento}

Claim: {afirmacion}

Answer only with JSON: {{"stance": "supports" or "contradicts" or "neutral"}}"""

DETALLE = """Decide what the passage says about the claim, using ONLY the passage and not your own knowledge.

""" + DEFINICIONES + """

Passage:
{fragmento}

Claim: {afirmacion}

Follow these steps:
1. In "evidence", copy exactly the sentence of the passage about the same fact as the claim, or leave it empty ("") if there is none.
2. In "comparison", compare every detail of the claim (names, relationships, places, numbers, actions) with that sentence, in a few words. The claim may be almost identical and have one detail changed.
3. Decide the stance.

Answer only with JSON: {{"evidence": "...", "comparison": "...", "stance": "supports" or "contradicts" or "neutral"}}"""

PROMPTS = {"directo": DIRECTO, "detalle": DETALLE}

# El que ven los modelos locales: contestan con una sola palabra
CORTO = """Does the passage support the claim, contradict it, or say nothing about it? Use only the passage.

Passage:
{fragmento}

Claim: {afirmacion}

Answer with one word: supports, contradicts or neutral."""


def lee_postura(datos):
    return EN_INGLES.get(str(datos.get("stance", "")).strip().lower())


class PorPrompt:
    def __init__(self, llm, prompt, modelo="qwen3:8b", hilos=4):
        self.llm, self.prompt, self.modelo, self.hilos = llm, PROMPTS[prompt], modelo, hilos

    def clasifica(self, pares):
        def uno(par):
            r = self.llm.pregunta(self.prompt.format(fragmento=par["texto"], afirmacion=par["afirmacion"]), self.modelo, 0)
            return lee_postura(r.json()), r.segundos
        with ThreadPoolExecutor(self.hilos) as grupo:
            return list(grupo.map(uno, pares))


def _por_lotes(pares, lote, funcion):
    """Aplica funcion a cada lote y reparte su tiempo entre los pares."""
    import torch
    salida = []
    for i in range(0, len(pares), lote):
        grupo = pares[i:i + lote]
        inicio = time.perf_counter()
        with torch.inference_mode():
            posturas = funcion(grupo)
        segundos = (time.perf_counter() - inicio) / len(grupo)
        salida += [(p, segundos) for p in posturas]
    return salida


class Inferencia:
    """El fragmento es la premisa y la afirmación, la hipótesis. Lo que pasa de 512 tokens del fragmento se corta."""
    MAXIMO = 512

    def __init__(self, modelo=MDEBERTA):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        self.dispositivo = "cuda" if torch.cuda.is_available() else "cpu"
        self.tokenizador = AutoTokenizer.from_pretrained(modelo, revision=REVISIONES.get(modelo))
        self.modelo = AutoModelForSequenceClassification.from_pretrained(modelo, revision=REVISIONES.get(modelo),
                                                                         dtype=torch.float32).to(self.dispositivo).eval()
        clases = {"entailment": APOYA, "contradiction": CONTRADICE, "neutral": NADA}
        self.clases = [clases[self.modelo.config.id2label[i].lower()] for i in range(3)]

    def cortados(self, pares):
        return sum(len(self.tokenizador(p["texto"], p["afirmacion"])["input_ids"]) > self.MAXIMO for p in pares)

    def clasifica(self, pares, lote=8):
        def funcion(grupo):
            x = self.tokenizador([p["texto"] for p in grupo], [p["afirmacion"] for p in grupo], truncation="only_first",
                                 max_length=self.MAXIMO, padding=True, return_tensors="pt").to(self.dispositivo)
            return [self.clases[i] for i in self.modelo(**x).logits.argmax(-1).tolist()]
        return _por_lotes(pares, lote, funcion)


def mensaje(tokenizador, fragmento, afirmacion):
    """El texto que lee un Qwen3 local, hasta justo antes de la respuesta y sin razonamiento."""
    return tokenizador.apply_chat_template([{"role": "user", "content": CORTO.format(fragmento=fragmento, afirmacion=afirmacion)}],
                                           tokenize=False, add_generation_prompt=True, enable_thinking=False)


def codigos(tokenizador):
    """Primer token de cada respuesta, en el orden de EN_INGLES. Tienen que ser distintos."""
    ids = [tokenizador.encode(p, add_special_tokens=False)[0] for p in EN_INGLES]
    if len(set(ids)) != len(ids):
        raise ValueError("Dos respuestas empiezan por el mismo token")
    return ids


class Local:
    """
    Compara solo la probabilidad de las tres respuestas, así que siempre da una válida. Con solo_afirmacion se quita el
    fragmento: es el control que dice si los datos se pueden acertar sin leerlo.
    """

    def __init__(self, base, adaptador=None, solo_afirmacion=False, en_4_bits=True):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
        self.solo_afirmacion = solo_afirmacion
        self.tokenizador = AutoTokenizer.from_pretrained(base, revision=REVISIONES.get(base), padding_side="left")
        opciones = {"revision": REVISIONES.get(base), "dtype": torch.bfloat16}
        if en_4_bits:
            opciones |= {"device_map": {"": 0}, "quantization_config": BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True)}
        self.modelo = AutoModelForCausalLM.from_pretrained(base, **opciones)
        if en_4_bits:       # la misma precisión que al entrenar: si no, el adaptador recargado no contesta igual
            from peft import prepare_model_for_kbit_training
            self.modelo = prepare_model_for_kbit_training(self.modelo, use_gradient_checkpointing=False)
        else:
            self.modelo.to(0)
        if adaptador:
            from peft import PeftModel
            self.modelo = PeftModel.from_pretrained(self.modelo, adaptador)
        self.modelo.eval()
        self.codigos = codigos(self.tokenizador)

    def clasifica(self, pares, lote=8):
        posturas = list(EN_INGLES.values())

        def funcion(grupo):
            textos = [mensaje(self.tokenizador, "(none)" if self.solo_afirmacion else p["texto"], p["afirmacion"]) for p in grupo]
            x = self.tokenizador(textos, padding=True, return_tensors="pt", add_special_tokens=False).to(0)
            logits = self.modelo(**x, logits_to_keep=1).logits[:, -1, self.codigos]
            return [posturas[i] for i in logits.argmax(-1).tolist()]
        return _por_lotes(pares, lote, funcion)
