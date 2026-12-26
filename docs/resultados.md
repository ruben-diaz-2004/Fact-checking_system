# Resultados publicados frente al sistema nuevo

Tabla generada con `factcheck evalua reproduce --guarda`. «Publicado» son las cifras de `MILESTONE_2.md` y de los notebooks entregados; «Nuevo», las que calcula el paquete `factcheck`.

- **Recuperación:** búsquedas ejecutadas de nuevo sobre el corpus indexado.
- **Generación y juez:** recalculados con las respuestas guardadas en `data/resultados/`, sin llamar al LLM.
- Entre corchetes, el intervalo bootstrap del 95 %.

## Recuperación, documento de origen: TF-IDF

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Recall@5 | 0,774 | 0,774 | igual |
| Recall@10 | 0,821 | 0,821 | igual |
| Recall@50 | 0,917 | 0,917 | igual |
| Recall@100 | 0,952 | 0,952 | igual |
| MRR@10 | 0,558 | 0,558 | igual |

## Recuperación, documento de origen: BM25

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Recall@5 | 0,810 | 0,810 | igual |
| Recall@10 | 0,845 | 0,845 | igual |
| Recall@50 | 0,952 | 0,952 | igual |
| Recall@100 | 0,976 | 0,976 | igual |
| MRR@10 | 0,645 | 0,645 | igual |

## Recuperación, documento de origen: e5

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Recall@5 | 0,810 | 0,810 | igual |
| Recall@10 | 0,917 | 0,917 | igual |
| Recall@50 | 0,964 | 0,964 | igual |
| Recall@100 | 0,964 | 0,964 | igual |
| MRR@10 | 0,651 | 0,651 | igual |

## Recuperación, documento de origen: bge

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Recall@5 | 0,821 | 0,821 | igual |
| Recall@10 | 0,869 | 0,869 | igual |
| Recall@50 | 0,940 | 0,940 | igual |
| Recall@100 | 0,952 | 0,952 | igual |
| MRR@10 | 0,624 | 0,624 | igual |

## Recuperación, documento de origen: Híbrida

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Recall@5 | 0,845 | 0,845 | igual |
| Recall@10 | 0,917 | 0,917 | igual |
| Recall@50 | 0,976 | 0,976 | igual |
| Recall@100 | 0,976 | 0,976 | igual |
| MRR@10 | 0,729 | 0,729 | igual |

## Recuperación, con documentos equivalentes: TF-IDF

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Recall@5 | 0,857 | 0,857 | igual |
| Recall@10 | 0,905 | 0,905 | igual |
| Recall@50 | 0,964 | 0,964 | igual |
| Recall@100 | 0,976 | 0,976 | igual |
| MRR@10 | 0,611 | 0,611 | igual |

## Recuperación, con documentos equivalentes: BM25

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Recall@5 | 0,929 | 0,929 | igual |
| Recall@10 | 0,964 | 0,964 | igual |
| Recall@50 | 0,976 | 0,976 | igual |
| Recall@100 | 0,988 | 0,988 | igual |
| MRR@10 | 0,746 | 0,746 | igual |

## Recuperación, con documentos equivalentes: e5

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Recall@5 | 0,869 | 0,869 | igual |
| Recall@10 | 0,964 | 0,964 | igual |
| Recall@50 | 0,988 | 0,988 | igual |
| Recall@100 | 1,000 | 1,000 | igual |
| MRR@10 | 0,697 | 0,697 | igual |

## Recuperación, con documentos equivalentes: bge

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Recall@5 | 0,857 | 0,857 | igual |
| Recall@10 | 0,917 | 0,917 | igual |
| Recall@50 | 0,964 | 0,964 | igual |
| Recall@100 | 0,976 | 0,976 | igual |
| MRR@10 | 0,680 | 0,680 | igual |

## Recuperación, con documentos equivalentes: Híbrida

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Recall@5 | 0,940 | 0,940 | igual |
| Recall@10 | 0,952 | 0,952 | igual |
| Recall@50 | 1,000 | 1,000 | igual |
| Recall@100 | 1,000 | 1,000 | igual |
| MRR@10 | 0,799 | 0,799 | igual |

## Recuperación, diferencias entre métodos

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| BM25 - TF-IDF, Recall@10 | 0,024 [-0,024; 0,071] | 0,024 [-0,024; 0,071] | igual |
| BM25 - TF-IDF, MRR@10 | 0,087 [0,027; 0,152] | 0,087 [0,027; 0,152] | igual |
| Híbrida - BM25, Recall@10 | 0,071 [0,012; 0,131] | 0,071 [0,012; 0,131] | igual |
| Híbrida - BM25, MRR@10 | 0,085 [0,041; 0,132] | 0,085 [0,041; 0,132] | igual |

## Generación: llama3.1:8b

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Acierto global | 0,672 [0,616; 0,728] | 0,672 [0,616; 0,728] | igual |
| F1 verdadero | 0,788 | 0,788 | igual |
| F1 falso | 0,573 | 0,573 | igual |
| F1 sin_informacion | 0,631 | 0,631 | igual |
| F1 macro | 0,664 | 0,664 | igual |
| Rechazo correcto | 0,891 | 0,891 | igual |
| Cita el documento de origen | 0,564 | 0,564 | igual |
| Prueba literal | 0,758 | 0,758 | igual |
| Acierto en inglés | 0,680 | 0,680 | igual |
| Acierto en español | 0,640 | 0,640 | igual |
| Idioma de la explicación | 1,000 | 1,000 | igual |
| Recall@5 (cobertura) | 0,824 | 0,824 | igual |
| Segundos por afirmación | 2,7 | 2,7 | igual |

## Generación: qwen3:8b

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Acierto global | 0,824 [0,776; 0,868] | 0,824 [0,776; 0,868] | igual |
| F1 verdadero | 0,860 | 0,860 | igual |
| F1 falso | 0,825 | 0,825 | igual |
| F1 sin_informacion | 0,750 | 0,750 | igual |
| F1 macro | 0,812 | 0,812 | igual |
| Rechazo correcto | 0,783 [0,652; 0,891] | 0,783 [0,652; 0,891] | igual |
| Cita el documento de origen | 0,711 [0,647; 0,775] | 0,711 [0,647; 0,775] | igual |
| Prueba literal | 0,714 [0,653; 0,774] | 0,714 [0,653; 0,774] | igual |
| Con al menos una cita | 1,000 | 1,000 | igual |
| Acierto en inglés | 0,855 | 0,855 | igual |
| Acierto en español | 0,700 | 0,700 | igual |
| Idioma de la explicación | 1,000 | 1,000 | igual |
| Recall@5 (cobertura) | 0,824 | 0,824 | igual |
| Segundos por afirmación | 11,4 | 11,4 | igual |

## Generación: qwen3:8b - llama3.1:8b

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| Acierto global | 0,152 [0,096; 0,208] | 0,152 [0,096; 0,208] | igual |

## Juez de las explicaciones de qwen3:8b

| Métrica | Publicado | Nuevo | |
|---|---|---|---|
| fiel | 0,732 [0,665; 0,794] | 0,732 [0,665; 0,794] | igual |
| relevante | 0,593 [0,521; 0,660] | 0,593 [0,521; 0,660] | igual |
| fiel_coincide | 17 | 17 | igual |
| fiel_revisadas | 30 | 30 | igual |
| relevante_coincide | 15 | 15 | igual |
| relevante_revisadas | 30 | 30 | igual |
