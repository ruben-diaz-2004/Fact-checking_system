# Comparación de sistemas

Mismo LLM (`qwen3:8b`), mismas 250 afirmaciones, 26 de diciembre de 2026.

> **Estas 250 afirmaciones son de ajuste, no de test final.** Con ellas se han elegido el modelo, el prompt
> y las variantes, así que las cifras son optimistas. El resultado con el test está en
> [`resultado_final.md`](resultado_final.md).

| Configuración | Qué hace |
|---|---|
| `sin_rag` | El LLM decide con lo que sabe, sin corpus |
| `bm25` | Busca solo con BM25 |
| `final` | El sistema actual: BM25 + e5 |
| `preguntas` | Además busca con las preguntas que resuelven la afirmación («¿quién es el padre de Zeus?») |
| `preguntas_guia` | Lo mismo, y el LLM recibe también las preguntas y tiene que responderlas antes de decidir |

## Resultados

| Medida | sin_rag | bm25 | final | preguntas | preguntas_guia |
|---|---|---|---|---|---|
| Acierto | 0,412 | 0,744 | 0,800 | 0,788 | **0,832** |
| F1 macro | 0,348 | 0,730 | 0,790 | 0,778 | **0,811** |
| Acierto en inglés (200) | 0,440 | **0,850** | 0,845 | 0,795 | 0,840 |
| Acierto en español (50) | 0,300 | 0,320 | 0,620 | 0,760 | **0,800** |
| Acierto en verdaderas y falsas (204) | 0,475 | 0,725 | 0,804 | 0,789 | **0,868** |
| Acierto en sin información (46) | 0,130 | **0,826** | 0,783 | 0,783 | 0,674 |
| Responde «sin información» | 0,176 | 0,296 | 0,208 | 0,208 | 0,156 |
| Da un veredicto equivocado | 0,436 | **0,108** | 0,128 | 0,144 | 0,136 |
| Acierta y cita el documento de origen | no puede | 0,564 | **0,647** | 0,564 | 0,583 |
| Segundos por afirmación: media (mediana) | 2,4 (2,7) | 3,4 (2,1) | 3,2 (1,6) | 5,4 (5,6) | 5,3 (5,5) |

Diferencia de acierto con `final`, con intervalo del 95 % que remuestrea familias (una afirmación, su
versión falsa y sus traducciones no son independientes):

| Sistema | Diferencia | Corrige | Estropea |
|---|---|---|---|
| `sin_rag` | -0,388 [-0,473; -0,297] | 25 | 122 |
| `bm25` | -0,056 [-0,113; 0,004] | 15 | 29 |
| `preguntas` | -0,012 [-0,064; 0,042] | 21 | 24 |
| `preguntas_guia` | 0,032 [-0,031; 0,097] | 32 | 24 |

**Tiempos:** medidos aparte con 40 afirmaciones, en orden alterno, sin caché y sin otra carga. Dependen
mucho del servidor. El sistema ya estaba cargado (la carga tarda alrededor de medio minuto).

## Qué se aprende

**1. El corpus es lo que hace funcionar al sistema.** Sin él, el acierto cae a la mitad. La comparación es
justa: el prompt sin RAG pide lo mismo y deja decir «no lo sé», y no se le cuentan las citas. Las «sin
información» lo son respecto a nuestro corpus, así que lo más limpio es mirar las verdaderas y falsas:
0,475 frente a 0,804. El LLM llama falsas a 53 de las 102 verdaderas e inventa la corrección: «Cassandra is
not part of the events in Aeschylus' Agamemnon».

**2. La búsqueda por significado hace falta para el español.** En inglés, BM25 iguala a la híbrida (0,850 y
0,845). En español baja a 0,320 frente a 0,620, porque el corpus está en inglés.

**3. Las preguntas ayudan solo si también guían al LLM.** Buscar con ellas no basta: en «Aquiles fue el padre
de Zeus», el sistema actual ya encuentra que Zeus es hijo de Crono, y es el LLM quien no lo usa.

## Mejora con preguntas: ¿merece la pena?

El servidor no siempre responde igual, ni a temperatura 0. Se repitieron las 250 sin caché:

| | Acierto | En español | Falsas acertadas | Falsas → sin información | Sin información → veredicto |
|---|---|---|---|---|---|
| `final`, publicado en el Hito 2 | 0,824 | 0,700 | 78 de 102 | 10 | 10 de 46 |
| `final`, hoy | 0,800 | 0,620 | 72 | 12 | 9 |
| `final`, repetido | 0,804 | 0,620 | 72 | 12 | 8 |
| `preguntas_guia`, hoy | 0,832 | 0,800 | 82 | 6 | 15 |
| `preguntas_guia`, repetido | 0,828 | 0,760 | 82 | 8 | 13 |

Entre dos pasadas del mismo sistema cambian de 7 a 13 veredictos. Los fragmentos recuperados son siempre los
mismos: solo varía la respuesta del LLM. Juntando las pasadas, la mejora es de **0,021 [-0,038; 0,080]**: en
español 0,133 [-0,043; 0,297] y en inglés -0,007 [-0,059; 0,048].

- **A favor:** 11 falsas pasan de «sin información» a «falso», y sube el acierto en español, seguramente
  porque el LLM traduce la afirmación al escribir las preguntas.
- **En contra:** 9 «sin información» correctas pasan a tener un veredicto inventado y solo 4 se arreglan.
  Por ejemplo, «Zeus solía visitar en el oráculo de Delfos a […] Teodoro de Arcadia» sale falsa con una
  prueba sobre Juto.
- **Aciertos dudosos:** de las 11 corregidas, solo 6 citan el documento de origen. Alguna acierta con una
  prueba que no viene al caso (a024_es cita a Dionisio Areopagita).
- **A veces explica en inglés lo que se pregunta en español:** en 14 de 46 explicaciones; con `final`, en
  ninguna. Hay que corregir el prompt y volver a medir antes de activarla.
- **Tarda más:** unos 2 segundos por afirmación.

**Decisión:** `final.yaml` sigue por defecto. La mejora no supera el ruido e incumple en parte el objetivo de no
inventar veredictos. Se deja activable con `--config configs/preguntas_guia.yaml` y en el test
empató con `final` ([`resultado_final.md`](resultado_final.md)): sigue sin activarse.

**Exigir que la prueba sea copia literal no lo arregla:** calculado con las respuestas guardadas, el acierto
bajaría de 0,832 a 0,696 en `preguntas_guia` y de 0,800 a 0,616 en `final`. Lo que falta es comprobar si la
prueba trata de verdad de la afirmación: es el trabajo del clasificador de postura previsto.

## Repetirlo

```bash
factcheck --config configs/bm25.yaml evalua generacion --nombre bm25    # igual con cada configuración
factcheck evalua compara final bm25 sin_rag preguntas preguntas_guia
```

La segunda orden solo lee `data/resultados/`, sin corpus ni LLM. Su fila de segundos sale de la pasada
principal, con otros procesos en marcha; los de la tabla de arriba son los buenos. Los veredictos y tiempos
de la repetición están en `data/resultados/repeticion.jsonl` (`reloj`: segundos; `i` menor que 40: las usadas
para los tiempos).
