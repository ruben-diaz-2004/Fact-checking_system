"""
Entrena un adaptador LoRA sobre un Qwen3 pequeño cargado en 4 bits (QLoRA).

El modelo contesta con una palabra (supports, contradicts o neutral) y la pérdida se calcula solo en ella. Se queda la
versión con mejor F1 en desarrollo; los conjuntos de test no se leen aquí. El adaptador va a data/processed/postura/,
que git ignora.
"""

import json
import math
import random
import time

from factcheck.postura import evalua, prepara
from factcheck.postura.clasifica import PALABRA, Local, mensaje

EPOCAS = 3
LOTE, ACUMULA = 4, 4            # 16 pares por paso
TASA = 2e-4
CALENTAMIENTO = 0.05
MEDIDAS_POR_EPOCA = 2
LORA = {"r": 16, "lora_alpha": 32, "lora_dropout": 0.05, "bias": "none", "task_type": "CAUSAL_LM",
        "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj"]}


def tasa(paso, total):
    """Sube al principio y baja después en línea recta."""
    subida = max(1, round(CALENTAMIENTO * total))
    return TASA * (min(1.0, (paso + 1) / subida) if paso < subida else max(0.0, (total - paso) / max(1, total - subida)))


def datos_de_entrenamiento(rutas):
    return [p for nombre in ("entrena", "generados", "vitaminc_entrena") for p in prepara.completa(rutas, nombre)]


def entrena(rutas, base, nombre, solo_afirmacion=False, pasos=None, semilla=0):
    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

    torch.manual_seed(semilla)
    azar = random.Random(semilla)
    destino = prepara.trabajo(rutas) / nombre
    if destino.exists():
        raise ValueError(f"Ya existe {destino}: usa otro nombre.")
    pares = datos_de_entrenamiento(rutas)
    desarrollo = {n: prepara.completa(rutas, n) for n in evalua.DESARROLLO}

    clasificador = Local(base, solo_afirmacion=solo_afirmacion)
    tokenizador = clasificador.tokenizador
    modelo = prepare_model_for_kbit_training(clasificador.modelo, activation_checkpointing_kwargs={"use_reentrant": False})
    modelo = get_peft_model(modelo, LoraConfig(**LORA))
    modelo.config.use_cache = False
    clasificador.modelo = modelo
    entrenables = [p for p in modelo.parameters() if p.requires_grad]
    optimizador = torch.optim.AdamW(entrenables, lr=TASA)

    por_epoca = math.ceil(len(pares) / (LOTE * ACUMULA))
    total = pasos or por_epoca * EPOCAS
    cada = max(1, por_epoca // MEDIDAS_POR_EPOCA)
    objetivo = {postura: tokenizador.encode(palabra, add_special_tokens=False)[0] for postura, palabra in PALABRA.items()}
    print(f"{len(pares)} pares, {total} pasos, {sum(p.numel() for p in entrenables):,} pesos entrenables")

    torch.cuda.reset_peak_memory_stats()
    inicio, cola, mejor, historia = time.perf_counter(), [], -1.0, []
    for paso in range(total):
        modelo.train()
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
        torch.nn.utils.clip_grad_norm_(entrenables, 1.0)
        optimizador.step()
        optimizador.zero_grad(set_to_none=True)
        if not math.isfinite(suma):
            raise ValueError(f"La pérdida deja de ser un número en el paso {paso + 1}")
        if (paso + 1) % cada == 0 or paso + 1 == total:
            modelo.eval()
            f1 = {n: evalua.f1_macro([p["postura"] for p in ps], [r for r, _ in clasificador.clasifica(ps)])
                  for n, ps in desarrollo.items()}
            media = sum(f1.values()) / len(f1)
            historia.append({"paso": paso + 1, "perdida": round(suma, 4), **{n: round(v, 4) for n, v in f1.items()}})
            print(historia[-1], flush=True)
            if media > mejor:
                mejor = media
                modelo.save_pretrained(destino)
    datos = {"base": base, "solo_afirmacion": solo_afirmacion, "pares": len(pares), "pasos": total, "epocas": EPOCAS,
             "lote": LOTE * ACUMULA, "tasa": TASA, "lora": LORA, "mejor_f1_desarrollo": round(mejor, 4), "historia": historia,
             "minutos": round((time.perf_counter() - inicio) / 60, 1),
             "memoria_maxima_mib": round(torch.cuda.max_memory_allocated() / 2 ** 20)}
    (prepara.carpeta(rutas) / f"entrenamiento_{nombre}.json").write_text(json.dumps(datos, indent=2) + "\n", encoding="utf-8")
    print(f"Mejor F1 en desarrollo: {mejor:.3f}. Adaptador en {destino}")
