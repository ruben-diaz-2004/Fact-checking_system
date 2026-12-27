"""
Entrena un adaptador LoRA sobre un Qwen3 pequeño cargado en 4 bits (QLoRA).

El modelo contesta con una palabra (supports, contradicts o neutral) y la pérdida se calcula solo en ella. Se queda la
versión con mejor F1 en desarrollo; los conjuntos de test no se leen aquí. El adaptador va a data/processed/postura/,
que git ignora.
"""

import gc
import json
import math
import random
import time

from factcheck.postura import evalua, prepara
from factcheck.postura.clasifica import PALABRA, Local, mensaje

EPOCAS = 2
LOTE, ACUMULA = 4, 4            # 16 pares por paso
TASA = 2e-4
CALENTAMIENTO = 0.05
MEDIDAS_POR_EPOCA = 2
MINIMO_IGUALES = 0.98           # respuestas de desarrollo que no cambian al recargar el adaptador
LORA = {"r": 16, "lora_alpha": 32, "lora_dropout": 0.05, "bias": "none", "task_type": "CAUSAL_LM",
        "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj"]}


def tasa(paso, total):
    """Sube al principio y baja después en línea recta."""
    subida = max(1, round(CALENTAMIENTO * total))
    return TASA * (min(1.0, (paso + 1) / subida) if paso < subida else max(0.0, (total - paso) / max(1, total - subida)))


def bucle(base, pares, desarrollo, destino, solo_afirmacion=False, pasos=None, semilla=0):
    """Entrena con pares, guarda en destino la mejor versión según desarrollo y devuelve los datos del entrenamiento."""
    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

    torch.manual_seed(semilla)
    azar = random.Random(semilla)
    clasificador = Local(base, solo_afirmacion=solo_afirmacion)
    tokenizador = clasificador.tokenizador
    modelo = prepare_model_for_kbit_training(clasificador.modelo, gradient_checkpointing_kwargs={"use_reentrant": False})
    modelo = get_peft_model(modelo, LoraConfig(**LORA))
    modelo.config.use_cache = False
    clasificador.modelo = modelo
    entrenables = [p for p in modelo.parameters() if p.requires_grad]
    optimizador = torch.optim.AdamW(entrenables, lr=TASA)

    por_epoca = math.ceil(len(pares) / (LOTE * ACUMULA))
    total = pasos or por_epoca * EPOCAS
    cada = max(1, por_epoca // MEDIDAS_POR_EPOCA)
    objetivo = {postura: tokenizador.encode(palabra, add_special_tokens=False)[0] for postura, palabra in PALABRA.items()}
    print(f"{len(pares)} pares, {total} pasos, {sum(p.numel() for p in entrenables):,} pesos entrenables", flush=True)

    torch.cuda.reset_peak_memory_stats()
    inicio, cola, mejor, historia, en_pasos = time.perf_counter(), [], -1.0, [], 0.0
    for paso in range(total):
        modelo.train()
        antes = time.perf_counter()
        for g in optimizador.param_groups:
            g["lr"] = tasa(paso, total)
        suma = 0.0
        for _ in range(ACUMULA):
            if len(cola) < LOTE:
                cola = azar.sample(pares, len(pares))
            grupo, cola = cola[:LOTE], cola[LOTE:]
            textos = [mensaje(tokenizador, "(none)" if solo_afirmacion else p["texto"], p["afirmacion"]) for p in grupo]
            x = tokenizador(textos, padding=True, return_tensors="pt", add_special_tokens=False).to(0)
            y = torch.tensor([objetivo[p["postura"]] for p in grupo], device=0)
            logits = modelo(**x, logits_to_keep=1).logits[:, -1].float()
            perdida = torch.nn.functional.cross_entropy(logits, y) / ACUMULA
            perdida.backward()
            suma += perdida.item()
        if not math.isfinite(suma):
            raise ValueError(f"La pérdida deja de ser un número en el paso {paso + 1}")
        torch.nn.utils.clip_grad_norm_(entrenables, 1.0)
        optimizador.step()
        optimizador.zero_grad(set_to_none=True)
        torch.cuda.synchronize()
        en_pasos += time.perf_counter() - antes
        if (paso + 1) % cada == 0 or paso + 1 == total:
            modelo.eval()
            respuestas = {n: [r for r, _ in clasificador.clasifica(ps)] for n, ps in desarrollo.items()}
            f1 = {n: evalua.f1_macro([p["postura"] for p in ps], respuestas[n]) for n, ps in desarrollo.items()}
            historia.append({"paso": paso + 1, "perdida": round(suma, 4), **{n: round(v, 4) for n, v in f1.items()}})
            print(historia[-1], flush=True)
            if sum(f1.values()) / len(f1) > mejor:
                mejor = sum(f1.values()) / len(f1)
                guardadas = respuestas
                modelo.save_pretrained(destino)
    minutos, memoria = (time.perf_counter() - inicio) / 60, torch.cuda.max_memory_reserved()

    # Lo que se evalúa después es el adaptador guardado: tiene que contestar lo mismo que el que se eligió
    del modelo, optimizador, entrenables, logits, perdida, x, y
    clasificador.modelo = None
    gc.collect()
    torch.cuda.empty_cache()
    recargado = Local(base, str(destino), solo_afirmacion=solo_afirmacion)
    pares_de_respuestas = [(a, b) for n, ps in desarrollo.items()
                           for a, (b, _) in zip(guardadas[n], recargado.clasifica(ps))]
    iguales = sum(a == b for a, b in pares_de_respuestas) / len(pares_de_respuestas)
    print(f"Al recargar el adaptador contesta igual en el {iguales:.1%} de desarrollo", flush=True)
    if iguales < MINIMO_IGUALES:
        raise ValueError("El adaptador guardado no contesta como el entrenado: no se puede evaluar.")
    return {"base": base, "solo_afirmacion": solo_afirmacion, "pares": len(pares), "pasos": total, "epocas": EPOCAS,
            "lote": LOTE * ACUMULA, "tasa": TASA, "lora": LORA, "mejor_f1_desarrollo": round(mejor, 4), "historia": historia,
            "iguales_al_recargar": round(iguales, 4), "minutos": round(minutos, 1),
            "segundos_por_paso": round(en_pasos / total, 2), "memoria_maxima_mib": round(memoria / 2 ** 20)}


def ruta_datos(rutas, nombre):
    """Lo que se publica de un entrenamiento. Si existe, el entrenamiento terminó."""
    return prepara.carpeta(rutas) / f"entrenamiento_{nombre}.json"


def entrena(rutas, base, nombre, solo_afirmacion=False, pasos=None):
    if ruta_datos(rutas, nombre).exists():
        raise ValueError(f"{nombre} ya está entrenado: usa otro nombre.")
    pares = [p for n in ("entrena", "generados", "vitaminc_entrena") for p in prepara.completa(rutas, n)]
    desarrollo = {n: prepara.completa(rutas, n) for n in evalua.DESARROLLO}
    datos = bucle(base, pares, desarrollo, prepara.trabajo(rutas) / nombre, solo_afirmacion, pasos)
    ruta_datos(rutas, nombre).write_text(json.dumps(datos, indent=2) + "\n", encoding="utf-8")
    print(f"Mejor F1 en desarrollo: {datos['mejor_f1_desarrollo']}, {datos['minutos']} minutos, {datos['memoria_maxima_mib']} MiB")
