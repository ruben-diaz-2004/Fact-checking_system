# Extensión LoRA: ¿el fragmento apoya, contradice o no dice nada?

**Estado (30 de diciembre de 2026): entrenado y evaluado.** Este plan se escribió antes de crear los conjuntos y de evaluar
nada. Los [resultados](#resultados) y las [conclusiones](#conclusiones) se han añadido al final sin cambiarlo.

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
   pares de VitaminC. Los demás ajustes están fijos: 2 épocas, r = 16, tasa 2e-4 y lotes de 16. *(El primer plan decía 3 épocas. Se
   bajó a 2 por tiempo, tras medir unos 13 segundos por paso con frases inventadas y antes de tener ningún resultado.)*
4. **Cada sistema pasa una sola vez por el test.** El programa se niega a repetirlo.
5. **Tiempo:** segundos de un par y de los cinco fragmentos de una afirmación. `qwen3:8b` corre en el servidor de la universidad y
   su tiempo incluye la red, así que no es una comparación con el mismo equipo.
6. **Si el LoRA no gana, se cuenta igual.**

## Cómo ejecutarlo

```bash
.venv/bin/pip install -r requirements-lora.txt
.venv/bin/factcheck postura datos                 # aparta el test y crea los pares y los lotes de los revisores
# aquí votan los tres revisores
.venv/bin/factcheck postura todo                  # lo demás: pares del LLM, entrenar, evaluar, tiempos e informe
```

Si `todo` se corta, se repite y sigue por el paso que faltaba. Cada paso se puede lanzar también suelto (`factcheck postura --help`).

VitaminC se descarga aparte de [Hugging Face](https://huggingface.co/datasets/tals/vitaminc) en `data/raw/vitaminc/`. Ni sus datos ni los
pesos se suben al repositorio.

## Uso de IA generativa

- **Claude (Claude Code)** ha escrito el código, las pruebas y este documento.
- **Claude Haiku, Sonnet y Opus** han sido los tres revisores de los pares reales.
- **`llama3.1:8b` y `gemma3:4b`** escriben y filtran parte del entrenamiento.

## Limitaciones

- **Ninguna persona ha comprobado las etiquetas de mitología de esta extensión**, ni las del test automático ni las de los pares reales. En una
  muestra pequeña de relaciones, unas 29 de 30 eran correctas, según una lectura hecha también por el asistente.
- El clasificador no está integrado en el veredicto. Un buen resultado aquí no demuestra que el sistema completo mejore.

## Resultados

Ejecución terminada el 30 de diciembre de 2026. Las tablas son las de `data/resultados/postura/informe.md`, que escribió
`factcheck postura todo` a partir de las predicciones guardadas en esa carpeta. El prompt de `qwen3:8b` elegido con desarrollo es el que compara el detalle (`prompt_detalle`).

**Entrenamiento.** 3.314 pares: 860 de Wikidata, 954 escritos por el LLM que pasaron el filtro y 1.500 de VitaminC. Fueron 416 pasos y 84
minutos. El adaptador elegido con desarrollo es el del paso 312 (F1 macro medio de 0,777).

**Votos de los pares reales.** 192 pares: 173 con los tres revisores de acuerdo, 19 con dos de tres y ninguno sin mayoría. Quedan 107 «no
dice nada», 44 «contradice» y 41 «apoya». En los 30 controles acertaron 30, 30 y 29.

### 150 personajes apartados (solo parentescos y muertes): 450 pares

| Sistema | F1 macro | IC 95 % | Acierto | F1 apoya | F1 contradice | F1 no dice nada |
|---|---|---|---|---|---|---|
| qwen3:8b, prompt que compara el detalle | 0,815 | [0,780; 0,852] | 0,811 | 0,863 | 0,770 | 0,813 |
| mDeBERTa sin ajustar | 0,561 | [0,518; 0,606] | 0,562 | 0,661 | 0,479 | 0,543 |
| Qwen3-1.7B sin LoRA | 0,176 | [0,167; 0,190] | 0,338 | 0,026 | 0,000 | 0,502 |
| Qwen3-1.7B + LoRA | 0,846 | [0,809; 0,880] | 0,851 | 0,881 | 0,760 | 0,896 |
| Control: LoRA sin ver el fragmento | 0,426 | [0,390; 0,461] | 0,427 | 0,457 | 0,374 | 0,448 |

### Pares reales (etiquetas de tres revisores automáticos): 192 pares

| Sistema | F1 macro | IC 95 % | Acierto | F1 apoya | F1 contradice | F1 no dice nada |
|---|---|---|---|---|---|---|
| qwen3:8b, prompt que compara el detalle | 0,868 | [0,818; 0,911] | 0,875 | 0,886 | 0,819 | 0,900 |
| mDeBERTa sin ajustar | 0,602 | [0,534; 0,665] | 0,599 | 0,688 | 0,484 | 0,635 |
| Qwen3-1.7B sin LoRA | 0,255 | [0,221; 0,302] | 0,562 | 0,048 | 0,000 | 0,718 |
| Qwen3-1.7B + LoRA | 0,800 | [0,734; 0,859] | 0,844 | 0,800 | 0,684 | 0,915 |
| Control: LoRA sin ver el fragmento | 0,173 | [0,134; 0,214] | 0,245 | 0,338 | 0,000 | 0,182 |

### VitaminC (público, inglés, no es de mitología): 600 pares

| Sistema | F1 macro | IC 95 % | Acierto | F1 apoya | F1 contradice | F1 no dice nada |
|---|---|---|---|---|---|---|
| qwen3:8b, prompt que compara el detalle | 0,716 | [0,682; 0,751] | 0,717 | 0,746 | 0,735 | 0,668 |
| mDeBERTa sin ajustar | 0,693 | [0,655; 0,730] | 0,697 | 0,753 | 0,691 | 0,634 |
| Qwen3-1.7B sin LoRA | 0,295 | [0,258; 0,332] | 0,397 | 0,243 | 0,121 | 0,522 |
| Qwen3-1.7B + LoRA | 0,731 | [0,697; 0,765] | 0,733 | 0,790 | 0,676 | 0,728 |
| Control: LoRA sin ver el fragmento | 0,452 | [0,410; 0,490] | 0,477 | 0,299 | 0,498 | 0,561 |

### Comparación principal: LoRA menos qwen3:8b

| Conjunto | Diferencia de F1 macro | IC 95 % | Según la regla 2 |
|---|---|---|---|
| Personajes apartados | +0,030 | [-0,017; +0,076] | Sin diferencia demostrada |
| Pares reales | -0,069 | [-0,134; -0,006] | Gana `qwen3:8b` |
| VitaminC | +0,015 | [-0,026; +0,057] | Sin diferencia demostrada |

### Tiempo de respuesta (segundos)

| Sistema | Un par (mediana) | Un par (p95) | Cinco fragmentos (mediana) |
|---|---|---|---|
| qwen3:8b, prompt que compara el detalle | 1,494 | 3,963 | 10,261 |
| mDeBERTa sin ajustar | 0,058 | 0,214 | 0,225 |
| Qwen3-1.7B + LoRA | 0,197 | 0,289 | 0,776 |

Medido con 40 pares de desarrollo. `qwen3:8b` corre en el servidor de la universidad, con la red incluida, y los otros dos en la GPU local.

## Conclusiones

- **El ajuste mejora mucho al modelo pequeño.** Qwen3-1.7B pasa de 0,176 a 0,846 en los personajes apartados, de 0,255 a 0,800 en los pares
  reales y de 0,295 a 0,731 en VitaminC.
- **No supera a `qwen3:8b`.** En los personajes apartados y en VitaminC no hay diferencia demostrada, lo que tampoco prueba que sean
  iguales. En los pares reales, los más parecidos al uso del sistema, el LoRA es peor.
- **Su ventaja clara es la velocidad:** 0,776 segundos por cinco fragmentos frente a 10,261, con la salvedad de que no es el mismo equipo.
  mDeBERTa es aún más rápido, pero su F1 macro queda por debajo del de los dos en los tres conjuntos.
- **Su punto más flojo en los pares reales es «contradice»** (F1 0,684, frente a 0,819 de `qwen3:8b`), justo el fallo que se quería atacar.

### Limitaciones de estos resultados

- **Las etiquetas de los pares reales son de tres revisores automáticos**, los tres modelos de Claude. Su acuerdo no equivale a una revisión humana.
- **El control saca 0,426 en los personajes apartados**, así que la afirmación sola puede dar alguna pista. Queda lejos del 0,846 que se
  alcanza con el fragmento.
- **mDeBERTa tuvo fragmentos cortados a 512 tokens** (66 y 17, según la salida del programa, que no se guarda en los archivos de
  resultados). Eso ha podido perjudicarle.
