# Arquitectura y plan de migración

## Qué hace el sistema

Recibe una afirmación sobre mitología griega, romana o nórdica y responde con un veredicto
(*verdadero*, *falso* o *sin información*), una explicación en el idioma de la afirmación, la frase
del corpus que lo prueba y las fuentes citadas. Al responder solo usa el corpus indexado y un LLM de
pesos abiertos: no consulta ninguna fuente externa.

```mermaid
flowchart LR
    A[Afirmación] --> V[verificacion]
    V --> R["recuperacion<br/>BM25 + e5 en Chroma, fusión RRF"]
    R --> F[5 fragmentos]
    F --> L["llm<br/>qwen3:8b, caché y reintentos"]
    L --> G["Regla: sin prueba<br/>no hay veredicto"]
    G --> S[Veredicto, prueba y fuentes]
    S --> T[Terminal]
    S --> W[API]
```

## Módulos

Todo el código está en `src/factcheck/`. Las dependencias van en un solo sentido:
`interfaz` → `evaluacion` → `verificacion` → `recuperacion` → `corpus`; `llm` y `config` no dependen
de ninguno de ellos.

| Módulo | Responsabilidad |
|---|---|
| `config` | Lee `configs/*.yaml` y calcula las rutas. Ninguna ruta está escrita en el código |
| `corpus` | Descargar, limpiar, trocear y preprocesar; manifiesto para comprobar que el corpus es el mismo |
| `recuperacion` | Buscadores con la misma interfaz: `busca(consulta, n)` devuelve los fragmentos ordenados |
| `llm` | Único cliente del LLM: caché en disco, reintentos y errores claros |
| `verificacion` | Prompt, idioma, lectura de la respuesta, regla de la prueba y texto para el usuario |
| `evaluacion` | Métricas, conjuntos de evaluación, juez y comparación con lo publicado |
| `interfaz` | Programa de terminal (`factcheck`), API HTTP y mapa de pruebas, que usa `postura` solo para colorear |

## Decisiones

- **Se conserva el comportamiento.** El troceo, el preprocesado, los prompts y la fusión son los de los
  Hitos 1 y 2, para que los resultados publicados sigan siendo válidos.
- **Identificadores estables.** Los de WHE dependían del orden del índice del sitio. Ahora están fijados
  en `data/whe_paginas.csv`; una página nueva recibe un identificador calculado a partir de su URL.
- **Manifiesto del corpus.** `data/manifiesto_corpus.csv` guarda la huella de cada documento, sin su
  texto. Wikipedia no deja descargar el texto plano de una revisión antigua, así que una descarga nueva
  puede variar: el manifiesto dice exactamente en qué documentos.
- **Resultados sin texto en el repositorio.** `data/resultados/` guarda las respuestas evaluadas sin
  fragmentos del corpus: las métricas de generación se pueden recalcular sin los datos privados.
- **La caché del LLM depende del contenido** (modelo, prompt y opciones). La anterior solo miraba el
  modelo y la afirmación, y había que borrarla a mano al cambiar el prompt.

- **Las variantes son archivos.** Cada YAML de `configs/` parte de `final.yaml` (`parte_de`) y solo dice
  qué cambia: `sin_rag`, `bm25`, `preguntas` y `preguntas_guia`. Así todas comparten el mismo código.
- **El test se cierra antes de evaluar.** `evaluacion/propuestas_test.py` propone, `revisores.py` prepara
  y junta los votos automáticos, `revision_test.py` crea y lee la hoja de la persona, y ninguno llama al verificador.

## Plan de migración

| Antes | Ahora |
|---|---|
| `lista_wikipedia.py`, `descarga_wikipedia.py` | `corpus/wikipedia_descarga.py` |
| `procesa_wikipedia.py` | `corpus/wikipedia_limpieza.py` |
| `clasifica_wikipedia.py`, `rescata_wikipedia.py` | `corpus/wikipedia_filtro.py` (sin el rescate con LLM, que se probó y se descartó) |
| `descarga_clasicos.py`, `procesa_clasicos.py` | `corpus/clasicos.py` |
| `descarga_whe.py` | `corpus/whe.py` |
| `lista_youtube.py`, `descarga_youtube.py` | `corpus/youtube_lista.py`, `corpus/youtube.py` |
| `troceo.py`, `construye_corpus.py`, `preprocesado.py` | `corpus/troceo.py`, `corpus/construir.py`, `corpus/preprocesado.py` |
| `indexa_vectores.py` | `recuperacion/densa.py` |
| BM25, TF-IDF y RRF (celdas de los notebooks) | `recuperacion/lexica.py`, `recuperacion/hibrida.py` |
| Verificador y prompts (celdas de `hito2.ipynb`) | `verificacion/verificador.py`, `prompts.py`, `idioma.py`, `presentacion.py` |
| Métricas y juez (celdas de los notebooks) | `evaluacion/metricas.py`, `recuperacion.py`, `generacion.py`, `juez.py` |
| `genera_queries.py`, `genera_afirmaciones.py` | `evaluacion/candidatas.py` |
| `crea_queries.py`, `crea_afirmaciones.py` | `evaluacion/conjuntos.py` |
| Cinco copias de la llamada al LLM | `llm/cliente.py` |
| `diagnostico.py`, `exporta_revision.py`, `exporta_validacion_wikipedia.py`, `revisa_clasificacion.py`, `actualiza_source_chunk.py` | No se migran: eran ayudas de un solo uso para revisiones ya hechas. Sus resultados están en `data/` y su código, en la rama `desarrollo` |

Los datos, las etiquetas manuales, `MILESTONE_1.md`, `MILESTONE_2.md` y los notebooks entregados se
conservan (en los MILESTONE solo se ha añadido una nota y, en el 2, corregido un ejemplo sobre Ra). `hito1.ipynb` y `hito2.ipynb` importan los scripts antiguos: son un registro ya ejecutado y,
para volver a lanzarlos, hay que usar la rama `desarrollo`.

## Dónde encajará lo siguiente

No está implementado; esta tabla solo indica el punto de entrada. Ya están hechos la comparación con el
LLM sin RAG y con BM25, las preguntas de búsqueda ([`comparacion.md`](comparacion.md)) el
conjunto de test ([`conjunto_test.md`](conjunto_test.md)) y su evaluación ([`resultado_final.md`](resultado_final.md)).

| Mejora | Dónde |
|---|---|
| Más fragmentos | Otro archivo en `configs/` (`fragmentos`) |
| Traducir la consulta, *reranker* | Un buscador que envuelve a otro, con el mismo `busca` |
| Comprobar las citas por código | Un paso en `verificacion`, después de leer la respuesta |
| Postura por fragmento y «depende de la fuente» | Un clasificador en `verificacion` que recibe afirmación y fragmento |
| Modelado de tópicos | `evaluacion`, a partir de los vectores guardados en Chroma |
