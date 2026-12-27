# Resultado final: evaluación con el test

## Plan, escrito antes de evaluar

Fijado el 27 de diciembre de 2026, con el [test](conjunto_test.md) ya cerrado (48 afirmaciones) y antes de pasarlo por
ningún sistema. El historial de Git lo muestra: este plan va en un commit anterior a los resultados.

**Qué se evalúa.** Los sistemas que ya se compararon con las 250 de ajuste, sin cambiarles nada y con el mismo
LLM (`qwen3:8b`):

| Configuración | Sistema |
|---|---|
| `final` | Híbrida (BM25 + e5) + LLM: el sistema, y la referencia |
| `bm25` | BM25 + LLM |
| `sin_rag` | LLM sin RAG |
| `preguntas_guia` | Híbrida + preguntas: **mejora no demostrada**. Se mide, pero no se activa |

**Cómo se presenta.**

1. **Resultado principal: tres etiquetas** (verdadero, falso y sin información), 36 afirmaciones. Acierto con su intervalo
   del 95 % y F1 macro.
2. **Al lado, las cuatro etiquetas**, 48 afirmaciones. El sistema no puede responder «depende», así que falla siempre
   esas 12 y su **tope es 0,750**.
3. **Aparte, qué responde en las 12 de «depende»**, sin contarlo como acierto.
4. **Junto a las 250 de ajuste**, que se usaron para elegir el modelo, el prompt y las variantes.

**Reglas.**

- Cada sistema se evalúa **una sola vez**. No se ajusta nada después de ver los resultados.
- Una respuesta no válida del LLM cuenta como fallo.
- Dos sistemas solo se consideran distintos si el intervalo del 95 % de su diferencia no incluye el 0. Con 36 afirmaciones,
  cada una vale 2,8 puntos: solo valen las diferencias grandes.
- Se dirá si el test y el ajuste ordenan igual los sistemas.

## Resultados

Una sola pasada por sistema, el 27 de diciembre de 2026, sin fallos del servidor ni respuestas no válidas. Entre
corchetes, intervalo del 95 %.

| Sistema | **Test, tres etiquetas (36): acierto** | F1 macro | Test, cuatro etiquetas (48): acierto | Ajuste (250): acierto | F1 macro |
|---|---|---|---|---|---|
| **Híbrida + LLM (el sistema)** | **0,806** [0,667; 0,917] | 0,807 | 0,604 | 0,800 [0,752; 0,848] | 0,790 |
| BM25 + LLM | 0,778 [0,639; 0,917] | 0,776 | 0,583 | 0,744 [0,688; 0,796] | 0,730 |
| LLM sin RAG | 0,528 [0,361; 0,694] | 0,501 | 0,396 | 0,412 [0,352; 0,472] | 0,348 |
| Híbrida + preguntas (mejora no demostrada) | 0,806 [0,667; 0,917] | 0,803 | 0,604 | 0,832 [0,784; 0,876] | 0,811 |

- **La columna de cuatro etiquetas tiene un tope de 0,750:** ningún sistema puede responder «depende», así que las 12
  de esa etiqueta son fallos seguros.
- **Las 250 de ajuste no son un resultado final:** con ellas se eligieron el modelo, el prompt y las variantes. Las dos
  columnas tampoco se pueden restar: son afirmaciones distintas, hechas y revisadas de otra manera.

Diferencia de acierto con el sistema:

| Sistema | Test, tres etiquetas | Corrige | Estropea | Ajuste |
|---|---|---|---|---|
| BM25 + LLM | -0,028 [-0,139; 0,056] | 1 | 2 | -0,056 [-0,113; 0,004] |
| **LLM sin RAG** | **-0,278 [-0,472; -0,056]** | 4 | 14 | -0,388 [-0,473; -0,297] |
| Híbrida + preguntas | 0,000 [-0,139; 0,139] | 3 | 3 | 0,032 [-0,031; 0,097] |

Aciertos por etiqueta, de 12 cada una:

| Sistema | Verdadero | Falso | Sin información |
|---|---|---|---|
| Híbrida + LLM | 10 | 9 | 10 |
| BM25 + LLM | 10 | 7 | 11 |
| LLM sin RAG | 4 | 11 | 4 |
| Híbrida + preguntas | 8 | 11 | 10 |

### Qué responde en las 12 de «depende»

| Sistema | Verdadero | Falso | Sin información |
|---|---|---|---|
| Híbrida + LLM | 4 | 5 | 3 |
| BM25 + LLM | 3 | 4 | 5 |
| LLM sin RAG | 1 | 10 | 1 |
| Híbrida + preguntas | 8 | 4 | 0 |

El sistema elige una de las dos versiones en 9 de 12 y no avisa de que hay otra. Es una limitación real, no solo del
test.

## Qué se puede decir

1. **El sistema supera al LLM sin RAG.** Es la única diferencia que supera el ruido, y pasa lo mismo en el ajuste. Parte
   viene de «sin información» (10 frente a 4), que se define respecto a nuestro corpus. En verdaderas y falsas la
   ventaja es menor: 19 de 24 frente a 15.
2. **No se ha demostrado que la híbrida supere a BM25.** Acierta una más de 36.
3. **La mejora con preguntas sigue sin demostrarse:** empata, corrige 3 y estropea 3. No se activa.
4. **¿Ordenan igual los dos conjuntos?** No del todo. Ajuste: preguntas > híbrida > BM25 > sin RAG. Test: preguntas =
   híbrida > BM25 > sin RAG. Ningún sistema adelanta a otro, solo hay un empate arriba. Con 36 afirmaciones, lo único
   firme es que el LLM sin RAG queda por debajo del sistema.

## Limitaciones

- **Las etiquetas del test son aproximadas:** una persona hizo una revisión rápida de 62 de las 120 candidatas, y
  coincidió con los revisores automáticos en 11 de las 20 de muestra. No se sabe quién falló. Los detalles están en
  [`conjunto_test.md`](conjunto_test.md). Los intervalos no recogen este error.
- **Puede ser un test algo fácil:** se quitaron las afirmaciones discutidas.
- **Favorece a los que buscan:** las «sin información» se eligieron comprobando que BM25 y e5 no las resolvían.

## Repetir las tablas

```bash
factcheck evalua test       # solo lee data/resultados/test_*.jsonl, sin corpus ni LLM
```
