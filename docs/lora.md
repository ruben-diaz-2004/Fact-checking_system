# Extensión LoRA: ¿el fragmento apoya, contradice o no dice nada?

**Estado (27 de diciembre de 2026): código y plan listos, sin entrenar y sin resultados.** Este plan se escribe antes de
crear los conjuntos y de evaluar nada. Los resultados se añadirán al final sin cambiarlo.

## Qué se compara

La entrada es un fragmento y una afirmación, y la salida, una de las tres posturas. Se ataca el fallo más común del
[análisis previo](analisis_previo.md): encontrar la frase correcta y no ver que un dato no coincide.

| Sistema | Qué es |
|---|---|
| **Qwen3-1.7B + LoRA** | Adaptador entrenado en 4 bits (QLoRA) en una RTX 4050 de 6 GB. Si no cabe, Qwen3-0.6B |
| **qwen3:8b con prompt** | El modelo del sistema. Dos prompts, uno directo y otro que copia la frase y compara el detalle |
| mDeBERTa sin ajustar | Ya entrenado para inferencia textual en muchos idiomas |
| Qwen3-1.7B sin LoRA | Para saber cuánto aporta el entrenamiento |
| Control: LoRA sin ver el fragmento | Si acierta mucho, los datos se pueden adivinar por la afirmación |

## Datos de entrenamiento, todos automáticos

| Origen | Pares | Qué son |
|---|---|---|
| Wikidata + corpus | Unos 860, de unos 160 personajes | El fragmento dice quién es el padre, la madre o el asesino. Para contradecir se cambia el nombre, casi siempre por otro que sale en el mismo fragmento |
| Escritos por un LLM | Hasta 1.500, antes del filtro | `llama3.1:8b` escribe un hecho y el mismo con un dato cambiado; se quedan los que `gemma3:4b` etiqueta igual sin saber cuál es cuál |
| VitaminC | 1.500 | Pares públicos de Wikipedia que a menudo se diferencian en un solo dato (CC BY-SA 3.0) |

Son cifras aproximadas: las dos primeras cambian al crear los conjuntos. Un tercio de los pares de Wikidata, más o menos, está en español.

## Evaluación

| Conjunto | Pares | Quién pone la etiqueta | Límite |
|---|---|---|---|
| **Test automático** | 450, de 150 personajes apartados antes de entrenar | Las relaciones de Wikidata y reglas | **Solo mide parentescos y muertes**, con frases de plantilla |
| **Pares reales** | Unos 200 | La mayoría de tres revisores automáticos a ciegas | Independencia parcial: los tres son modelos de Claude |
| **VitaminC (test)** | 600, 200 de cada postura | La que trae el conjunto público | En inglés y no es de mitología |

- **Pares reales.** Son afirmaciones de ajuste con un fragmento de los que recuperó de verdad el sistema. Con esas afirmaciones
  se eligió el prompt del verificador, lo que en todo caso favorece a `qwen3:8b`. Los pares sin mayoría se quitan y se cuentan.
  Los revisores ven también 30 controles con respuesta conocida.
- **Separación.** Entrenamiento, desarrollo y test automático no comparten personajes principales ni documentos. Del entrenamiento
  salen además los documentos y personajes de las afirmaciones de ajuste y de las candidatas del test.
- **Una coincidencia que hay que tener en cuenta:** las afirmaciones de ajuste también las escribió `llama3.1:8b`, con el
  mismo prompt que una parte del entrenamiento. Puede favorecer al LoRA en los pares reales.
- **`afirmaciones_test.jsonl` no se usa** ni para elegir ni para ajustar.

### Reglas fijadas

1. **Medida principal:** F1 macro en cada conjunto, con intervalo bootstrap del 95 % por personaje o afirmación. Una respuesta no
   válida cuenta como fallo. También acierto y F1 de cada postura.
2. **Comparación principal:** LoRA menos `qwen3:8b`. Solo se dirá que uno gana si el intervalo de la diferencia no incluye el cero.
3. **Lo que se elige** (el prompt de `qwen3:8b` y el momento de parar el LoRA) se elige con desarrollo: 60 personajes y 120
   pares de VitaminC. Los demás ajustes están fijos: 3 épocas, r = 16, tasa 2e-4 y lotes de 16.
4. **Cada sistema pasa una sola vez por el test.** El programa se niega a repetirlo.
5. **Tiempo:** segundos de un par y de los cinco fragmentos de una afirmación. `qwen3:8b` corre en el servidor de la universidad y
   su tiempo incluye la red, así que no es una comparación con el mismo equipo.
6. **Si el LoRA no gana, se cuenta igual.**

## Cómo ejecutarlo

```bash
.venv/bin/pip install -r requirements-lora.txt
.venv/bin/factcheck postura datos                 # aparta el test y crea los pares y los lotes de los revisores
.venv/bin/factcheck postura datos --generados     # pares escritos por un LLM
.venv/bin/factcheck postura votos                 # cuando hayan votado los tres revisores
.venv/bin/factcheck postura entrena prueba --pasos 10         # ¿cabe en memoria?
.venv/bin/factcheck postura entrena lora
.venv/bin/factcheck postura entrena lora_solo_afirmacion --solo-afirmacion
.venv/bin/factcheck postura evalua lora desarrollo vitaminc_desarrollo test reales vitaminc_test
.venv/bin/factcheck postura tiempos lora
.venv/bin/factcheck postura informe
```

VitaminC se descarga aparte de [Hugging Face](https://huggingface.co/datasets/tals/vitaminc) en `data/raw/vitaminc/`. Ni sus datos ni los
pesos se suben al repositorio.

## Uso de IA generativa

- **Claude (Claude Code)** ha escrito el código, las pruebas y este documento.
- **Claude Haiku, Sonnet y Opus** serán los tres revisores de los pares reales.
- **`llama3.1:8b` y `gemma3:4b`** escriben y filtran parte del entrenamiento.

## Limitaciones

- **Ninguna persona ha comprobado las etiquetas de mitología de esta extensión**, ni las del test automático ni las de los pares reales. En una
  muestra pequeña de relaciones, unas 29 de 30 eran correctas, según una lectura hecha también por el asistente.
- El clasificador no está integrado en el veredicto. Un buen resultado aquí no demuestra que el sistema completo mejore.
