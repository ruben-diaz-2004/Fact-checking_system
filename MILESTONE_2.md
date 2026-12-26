# Hito 2: sistema RAG con búsqueda híbrida y LLM de pesos abiertos

> **Notas posteriores a la entrega.** El código enlazado aquí (`src/*.py`) está en la rama `desarrollo`; ahora forma parte del paquete `factcheck` (ver [`docs/arquitectura.md`](docs/arquitectura.md)). Corrección en la tabla de ejemplos: decía que Ra no aparece en el corpus, y sí aparece, aunque sin nada sobre la creación del mundo.

Fact-checking de mitología griega, romana y nórdica. Detalle en el [README](README.md) (secciones 2 y 11 a 13) y en [`notebooks/hito2.ipynb`](notebooks/hito2.ipynb) (ejecutado entero).

**1. Recuperación densa.** Usamos los mismos 19.792 fragmentos del Hito 1, con el título delante. Cada fragmento se representa con `intfloat/multilingual-e5-base`, de 768 dimensiones. Es multilingüe porque las afirmaciones pueden llegar en español. Lo comparamos con `BAAI/bge-small-en-v1.5`, que solo trabaja en inglés.

- **Longitud máxima de entrada.** Los dos modelos leen como máximo 512 *tokens* (`max_seq_length`). Con e5 la mediana es de 396 *tokens* por fragmento y se truncan 1.134 fragmentos (5,7 %). Con bge se truncan 566 (2,9 %). El 95 % de los fragmentos cabe entero, así que solo se pierde el final de los más largos.
- **Base de datos vectorial.** Los vectores se guardan en **Chroma**, con índice HNSW y distancia coseno ([`src/indexa_vectores.py`](src/indexa_vectores.py)). Junto a cada vector van los datos para citar: documento, título, fuente, URL y segundo del vídeo. Elegimos Chroma porque funciona en local sin servidor, guarda el índice en disco y basta para unos 20.000 vectores.
- **Evaluación.** Es la misma que en el Hito 1: las 84 queries, puntuación de fragmentos a documentos e intervalos de confianza del 95 % por *bootstrap*. La búsqueda aproximada da prácticamente las mismas métricas que la exacta.

**2. Búsqueda híbrida.** e5 y BM25 fallan en queries distintas:

- 9 queries solo las acierta e5 en el top 10, sobre todo paráfrasis de los textos clásicos.
- 3 queries solo las acierta BM25, las tres de los textos clásicos.

Por eso fusionamos los fragmentos de los dos métodos con *Reciprocal Rank Fusion* (c = 60, sin ajustar).

Tabla única: mismas 84 queries y misma evaluación por documento que en el Hito 1, con los `relevant_ids` originales.

| Variante | Recall@5 | Recall@10 | Recall@50 | Recall@100 | MRR@10 |
|---|---|---|---|---|---|
| TF-IDF (baseline Hito 1) | 0,774 | 0,821 | 0,917 | 0,952 | 0,558 |
| BM25 (baseline Hito 1) | 0,810 | 0,845 | 0,952 | 0,976 | 0,645 |
| Densa: e5 + Chroma (coseno) | 0,810 | 0,917 | 0,964 | 0,964 | 0,651 |
| Densa: bge + Chroma (coseno) | 0,821 | 0,869 | 0,940 | 0,952 | 0,624 |
| **Híbrida: BM25 + e5 (RRF, c = 60)** | **0,845** | **0,917** | **0,976** | **0,976** | **0,729** |

La híbrida mejora a BM25 en Recall@10 (+0,071 [0,012; 0,131]) y en MRR (+0,085 [0,041; 0,132]). Hay dos comprobaciones más, pedidas en la corrección del Hito 1:

- **Documentos equivalentes.** Revisamos los documentos recuperados en las 16 queries que fallaban y anotamos 37 equivalentes en 12 de ellas ([`data/queries_equivalentes.jsonl`](data/queries_equivalentes.jsonl)). Con ellos, la ventaja de e5 sobre BM25 desaparece: los dos llegan a 0,964 de Recall@10. La híbrida queda en 0,952 de Recall@10 y es la mejor en MRR (0,799). Los intervalos de las tres se solapan.
- **Nivel de solape entre la query y su fragmento.** Separamos las queries en tres niveles de solape:
  - Con solape bajo, BM25 baja a 0,763 de Recall@10 y e5 llega a 0,868.
  - La ventaja de e5 se reduce a medida que el solape sube (+0,105, +0,053 y +0,037), aunque ninguna diferencia es clara con 19 a 38 queries por grupo.
  - La híbrida es la mejor en MRR en los tres niveles.

**Decisión: búsqueda híbrida BM25 + e5.** Tarda unos 35 ms por consulta.

**3. Generación.** Para cada afirmación seguimos estos pasos:

1. Tomamos 5 fragmentos de la búsqueda híbrida (k = 5, máximo 2 por documento) y los numeramos de [1] a [5].
2. Los enviamos al LLM del servidor de la UC3M, con temperatura 0 y salida JSON.
3. El prompt pide **copiar primero la frase de las pruebas** que trata el dato de la afirmación. Después pide:
   - el veredicto: *verdadero*, *falso* o *sin información*;
   - una explicación en el idioma de la afirmación, detectado con `langdetect`;
   - los números de los fragmentos citados.
4. Una regla del código convierte en *sin información* todo veredicto que llegue sin frase de prueba. En ese caso el usuario recibe una frase fija, no lo que "sabe" el LLM.

La respuesta muestra el veredicto, la explicación, la prueba y las fuentes: título, URL, segundo del vídeo y fragmento.

**4. Evaluación.** Usamos **250 afirmaciones** con veredicto conocido ([`data/afirmaciones.jsonl`](data/afirmaciones.jsonl)):

- 102 verdaderas, sacadas del fragmento de origen de cada query;
- 102 falsas, iguales que las verdaderas pero con un dato cambiado;
- 46 sin información: otras mitologías y detalles inventados;
- 50 de ellas están traducidas al español.

Las generó `llama3.1:8b` y las revisamos todas a mano: de 208 candidatas, mantuvimos 126, corregimos 74 y descartamos 8. Medimos tres cosas:

- **Calidad:** acierto, F1 por clase, rechazo correcto, cita correcta, prueba literal e idioma.
- **Cobertura:** Recall@5 del documento de origen.
- **Tiempo** por afirmación.

**5. Resultados** (IC 95 %):

| Métrica | `llama3.1:8b` | `qwen3:8b` |
|---|---|---|
| Acierto global | 0,672 | **0,824** (+0,152 [0,096; 0,208]) |
| F1 macro | 0,664 | **0,812** |
| Rechazo correcto (sin información) | **0,891** | 0,783 |
| Cita el documento correcto | 0,564 | **0,711** |
| Idioma de la explicación | 1,000 | 1,000 |
| Recall@5 (cobertura) | 0,824 | 0,824 |
| Tiempo por afirmación (media) | **2,7 s** | 11,4 s |

**Decisión: `qwen3:8b`.** llama tiene más rechazo correcto, pero no porque decida mejor:

- dice *falso* sin prueba en el 28 % de las respuestas;
- su rechazo alto se debe a la regla del código, que corrige esas respuestas;
- con qwen, la regla solo actúa 2 veces.

En español, el Recall@5 baja de 0,85 a 0,65 y el acierto de 0,86 a 0,70.

**Requisitos funcionales del sistema final.** Medidos con `qwen3:8b`, con IC 95 % (sección 4 del notebook):

| Requisito | Medida | Valor |
|---|---|---|
| Veredicto | Acierto global / F1 macro | 0,824 [0,776; 0,868] / 0,812 |
| Citas | Respuestas verdadero/falso con al menos una cita | 1,000 |
| Citas | Cita el documento de origen | 0,711 [0,647; 0,775] |
| Citas | Prueba literal (la frase está en los fragmentos) | 0,714 [0,653; 0,774] |
| Citas | Citas a fragmentos realmente recuperados (ninguna cita inventada) | 1,000 en las 180 respuestas con el dato. En una segunda ejecución completa, 198 de 198 ([`data/citas_validas_ejecucion2.csv`](data/citas_validas_ejecucion2.csv)) |
| Abstención | *Sin información* cuando no la hay (46 afirmaciones) | 0,783 [0,652; 0,891] |
| Fidelidad | Juez `llama3.1:8b` (pesimista, ver abajo) | 0,732 [0,665; 0,794] |
| Relevancia | Juez `llama3.1:8b` (pesimista, ver abajo) | 0,593 [0,521; 0,660] |
| Juez frente a revisión manual | Coincidencia en 30 respuestas | Fidelidad 17/30 (57 %), relevancia 15/30 (50 %). A mano: 22 fieles y 28 relevantes de 30 |

El juez es más estricto que nosotros, así que sus cifras de fidelidad y relevancia son pesimistas y no son una medida fiable. La mejor estimación es la revisión a mano, aunque solo cubre 30 respuestas: 73 % fieles y 93 % relevantes ([`data/revision_juez.csv`](data/revision_juez.csv)).

**Ejemplos y análisis de errores** (sección 4 del notebook):

| Tipo | Afirmación | Qué pasa |
|---|---|---|
| Acierto | "Opus I fue hijo de Zeus y Protogenia" (verdadera) | Responde *verdadero* con la frase del fragmento [1]. |
| Abstención correcta | "Ra creó el mundo" (sin información) | Responde *sin información*: el corpus nombra a Ra de pasada en 4 fragmentos, pero ninguno habla de la creación. |
| Fallo de búsqueda | "Licofrón nació en Eubea" (verdadera) | El documento no está entre las 5 pruebas y el LLM responde *falso* con otro texto que dice Citera. |
| Fallo de generación | "Opus I fue hijo de Poseidón" (falsa) | El documento sí está, pero el LLM lee mal la prueba: la da por verdadera aunque el fragmento dice "Zeus". |
| Respuesta sin pruebas | Isis, madre y maga (sin información) | Responde *verdadero* con fragmentos que no la describen. |

Si la búsqueda trae el documento correcto, qwen acierta el 91 %; si no, el 47 %. De los 44 errores:

- 19 son de búsqueda: el documento no estaba entre las pruebas.
- 25 son de generación: 15 con el documento delante y 10 en afirmaciones sin información.

**6. Problemas y decisiones.**

- **El primer prompt** hacía que el LLM respondiera *falso* a afirmaciones sin información, aunque su propia explicación dijera que no aparecían en las fuentes. Por eso ahora pedimos la prueba antes del veredicto y añadimos la regla del código.
- **El JSON de la respuesta se rompió** en una afirmación con cada modelo. Esos casos cuentan como fallo.
- **Los errores de qwen** son sobre todo de dos tipos:
  - da por verdaderas afirmaciones falsas cuyo dato cambiado es secundario (14);
  - responde *sin información* cuando la búsqueda no trae el documento (14, la mayoría en español).
- **Errores del propio conjunto:** en algunos casos el corpus tiene versiones contradictorias (la muerte de Androgeo), y otras afirmaciones "sin información" el corpus las menciona de pasada.
- **Limitaciones:**
  - las afirmaciones parafrasean un solo fragmento, así que son más fáciles que las reales;
  - las generó uno de los modelos evaluados;
  - el prompt se ajustó con 5 de ellas;
  - los intervalos son anchos.

**7. Siguientes pasos.**

- Mejorar la búsqueda en español: traducir la afirmación al inglés antes de buscar, o buscar con las dos versiones.
- Hacer que el LLM compruebe cada dato de la afirmación.
- Añadir el veredicto *depende de la fuente*.
- Lematizar bien los nombres propios.
- Probar un *reranker*.
- Pasar el verificador a un módulo de `src/`.
- Para el Hito 3: modelado de tópicos o un ajuste con LoRA/QLoRA.

**8. Uso de IA generativa.**

(a) **En el sistema:**
- `qwen3:8b` es el LLM del verificador, y `llama3.1:8b` se evaluó como alternativa.
- `llama3.1:8b` generó las afirmaciones candidatas y sus traducciones, todas revisadas a mano.

(b) **Como asistente:** usamos Claude (Anthropic) para:
- diseñar el verificador y la evaluación;
- escribir y depurar el código y el notebook;
- proponer decisiones en la revisión de las afirmaciones, de las traducciones y de los documentos equivalentes, que el equipo comprobó y confirmó;
- analizar los resultados y redactar la documentación.

Todo lo revisó y ejecutó el equipo, que asume su autoría.

**9. Cómo reproducirlo.** Hace falta tener `data/processed/` (`chunks.jsonl` y `chunks_tokens.jsonl`) y las dependencias de `requirements.txt` instaladas:

```
python src/indexa_vectores.py --modelo e5     # índice denso -> data/processed/chroma (colección fragmentos_e5)
python src/indexa_vectores.py --modelo bge    # solo para la comparación
export UC3M_LLM_KEY=...                       # o en .env; nunca en el repositorio
# abrir notebooks/hito2.ipynb y ejecutarlo entero (Restart + Run All)
```

El notebook hace todo lo demás:

- calcula la tabla de recuperación (sección 1);
- lanza las 250 afirmaciones por los dos LLM: unos 10 minutos con llama y entre 15 y 48 con qwen, según la carga del servidor. Las respuestas quedan guardadas en `data/processed/` y no se repiten;
- evalúa los requisitos y compara el juez con la revisión manual (sección 4).

Los datos de `data/processed/` no se suben, por derechos de autor.
