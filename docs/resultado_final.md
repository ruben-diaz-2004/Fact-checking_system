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
