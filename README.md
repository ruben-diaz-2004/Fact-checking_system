# Fact-checking de mitología griega, romana y nórdica

Proyecto final de **Procesamiento del Lenguaje Natural** (Máster en Inteligencia Artificial Aplicada, UC3M).

Dada una afirmación en español o en inglés, el sistema busca pruebas en un corpus de 5.035 textos sobre mitología y responde con un veredicto, una explicación en el idioma de la afirmación y las fuentes que lo justifican:

- **Verdadero** o **falso**: hay una frase en las fuentes que lo prueba, y se cita.
- **Sin información**: las fuentes no permiten decidir. El sistema lo dice, sin inventar.

Al responder solo usa el corpus indexado y un LLM de pesos abiertos (`qwen3:8b`). No consulta ninguna fuente externa.

```
$ factcheck verifica "Medusa fue decapitada por Perseo"
Afirmación: Medusa fue decapitada por Perseo
Veredicto: VERDADERO
La evidencia confirma que Perseo decapitó a Medusa con la ayuda de los dioses Hermes y Atenea, lo
que coincide con la afirmación del reclamo.
Prueba: «Medusa is best known from the story of her death, brought upon her by the hero Perseus who
    decapitated her with the help of the gods Hermes and Athena.»

Fuentes:
  [3] Medusa (World History Encyclopedia) https://www.worldhistory.org/Medusa/
      «Medusa is a figure from Greek mythology, the only mortal of the three Gorgons, along with her…»
```

## Cómo funciona

1. **Búsqueda híbrida.** BM25 y *embeddings* multilingües (`multilingual-e5-base`, en la base de datos vectorial Chroma) buscan cada uno por su lado, y sus listas se funden con *Reciprocal Rank Fusion*. Quedan 5 fragmentos, como mucho 2 por documento.
2. **LLM.** `qwen3:8b` recibe los fragmentos numerados y tiene que copiar primero la frase que prueba el dato; después da el veredicto, lo explica y cita los fragmentos.
3. **Comprobaciones.** Se descartan las citas a fragmentos que no existen. Sin frase de prueba no hay veredicto: la respuesta pasa a ser *sin información*, con una frase fija.

## Instalación

Hace falta **Python 3.10, 3.11 o 3.12** y unos 8 GB de disco. La GPU solo es necesaria para calcular los *embeddings* en un tiempo razonable.

```bash
git clone https://github.com/ruben-diaz-2004/Fact-checking_system.git
cd Fact-checking_system
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt     # incluye el modelo de spaCy y el propio paquete
```

Para usar el sistema faltan dos cosas que no están en el repositorio:

- **El corpus indexado** (`data/processed/`). No se sube porque los textos tienen derechos de autor. Lo comparte el grupo en privado, y también se puede [reconstruir en gran parte](#reconstruir-el-corpus). `factcheck corpus comprueba` confirma que es el mismo con el que se midieron los resultados.
- **La clave del LLM** de la UC3M, en un archivo `.env` en la raíz (está en `.gitignore`: no se sube nunca) o en la variable de entorno del mismo nombre:

  ```
  UC3M_LLM_KEY=...
  ```

## Uso

```bash
factcheck verifica "Thor is the son of Odin"            # veredicto, explicación y fuentes
factcheck verifica "Thor is the son of Odin" --json     # lo mismo en JSON, con los fragmentos enteros
factcheck busca "Who killed Baldr?" -n 5                # solo la búsqueda, sin LLM
factcheck api                                           # API en http://127.0.0.1:8000
factcheck --help
```

El programa tarda alrededor de medio minuto en cargar el corpus y los modelos. Para varias consultas seguidas conviene la API, que los carga una vez:

```bash
curl -X POST http://127.0.0.1:8000/verificar -H "Content-Type: application/json" \
     -d '{"afirmacion": "Thor is the son of Odin"}'
```

La API no tiene usuarios ni contraseña y solo escucha en el propio ordenador. En `/docs` está su documentación interactiva.

### Mapa de pruebas (demostración)

```bash
source .venv/bin/activate
pip install -r requirements-lora.txt    # solo la primera vez
factcheck mapa                          # y abrir http://127.0.0.1:8000 (Ctrl+C para cerrarlo)
```

**De qué depende.** No está todo en el repositorio:

| Hace falta | Para qué | Si falta |
|---|---|---|
| El corpus indexado, en `data/processed/` | Buscar | No arranca |
| La clave `UC3M_LLM_KEY` e internet | El veredicto de `qwen3:8b` | Salen los fragmentos, y solo hay veredicto para lo ya consultado |
| GPU NVIDIA y el adaptador, en `data/processed/postura/lora/` | El color de los fragmentos | Salen sin color |
| El modelo e5 ya descargado (lo descarga `factcheck busca` la primera vez) | Buscar | No arranca: el mapa no se conecta a Hugging Face |
| Qwen3-1.7B ya descargado | El color de los fragmentos | Salen sin color |

**Banco de afirmaciones.** «Explorar el banco» abre 261 ejemplos con buscador y filtros por mitología, tema, idioma y dificultad; «Una al azar»
elige entre los que dejan los filtros. Están en `src/factcheck/interfaz/banco.csv`:

| | Afirmaciones |
|---|---|
| Mitología | 112 griega, 65 romana, 84 nórdica |
| Tema | 49 dioses, 41 héroes, 35 criaturas, 44 parentescos, 36 muertes, 33 lugares y viajes, 23 objetos |
| Idioma | 136 en español, 125 en inglés |
| Dificultad | 75 fáciles, 186 difíciles |
| Pensadas como | 110 verdaderas, 72 falsas, 37 sin pruebas, 42 con fuentes que se contradicen |

Es de demostración, no un conjunto de evaluación. La última fila es solo la intención al escribirlas: nadie la ha revisado y la pantalla no la recibe.
El veredicto que se ve es siempre el del sistema.

En el centro, la afirmación y el veredicto de `qwen3:8b`. Alrededor, los cinco fragmentos que ha leído: más cerca, mejor puesto en la búsqueda. Al pulsar uno salen su texto y su fuente.

- **El color lo pone el LoRA** (apoya, contradice o no dice nada) y no cambia el veredicto. Si no coinciden, se avisa y se enseñan los dos.
- **Si hay fragmentos a favor y en contra**, debajo sale la frase de cada versión. La frase es la más parecida a la afirmación según e5, copiada tal cual.
- **Autor antiguo:** solo se da si el fragmento es de un texto antiguo, o si esa frase nombra a un autor o una obra. Si no, pone «sin fuente antigua identificada».
- **Medido en una RTX 4050 de 6 GB** (30 de diciembre de 2026, diez afirmaciones): mediana de 2,5 segundos por consulta y máximo de 4,2, con tres veredictos que parecían venir de la caché. La gráfica quedó en 5,3 GB ocupados, contando lo que ya usaba Windows, así que conviene cerrar otros programas que la usen.
- **Internet:** la búsqueda y el LoRA son locales, pero `qwen3:8b` está en el servidor de la universidad. Sin conexión solo hay veredicto para las afirmaciones ya consultadas, que quedan en la caché.

**Configuración.** Todo lo ajustable está en [`configs/final.yaml`](configs/final.yaml): método de búsqueda, número de fragmentos, modelo, prompt y servidor. Para probar otra variante, se copia el archivo y se usa `factcheck --config configs/otra.yaml ...`.

## Resultados

Recuperación, con 84 queries revisadas a mano:

| Método | Recall@5 | Recall@10 | MRR@10 |
|---|---|---|---|
| TF-IDF | 0,774 | 0,821 | 0,558 |
| BM25 | 0,810 | 0,845 | 0,645 |
| e5 | 0,810 | 0,917 | 0,651 |
| bge | 0,821 | 0,869 | 0,624 |
| **Híbrida (BM25 + e5)** | **0,845** | **0,917** | **0,729** |

Veredictos, con 250 afirmaciones revisadas a mano (entre corchetes, intervalo del 95 %):

| Medida | `llama3.1:8b` | `qwen3:8b` |
|---|---|---|
| Acierto global | 0,672 [0,616; 0,728] | **0,824** [0,776; 0,868] |
| F1 macro | 0,664 | **0,812** |
| *Sin información* cuando no la hay | **0,891** | 0,783 |
| Cita el documento de origen | 0,564 | **0,711** |
| Acierto en inglés / en español | 0,680 / 0,640 | **0,855** / **0,700** |

`factcheck evalua reproduce` recalcula estas cifras y las compara con las publicadas en los Hitos 1 y 2: la tabla completa está en [`docs/resultados.md`](docs/resultados.md). Con `--sin-corpus` comprueba solo los veredictos, sin necesidad del corpus ni del LLM.

**Resultado final, con el test** (todos con `qwen3:8b`, una sola pasada, 27 de diciembre de 2026), junto a las 250
afirmaciones de ajuste:

| Sistema | **Test, tres etiquetas (36)** | Test, cuatro etiquetas (48) | Ajuste (250) |
|---|---|---|---|
| **Híbrida + LLM (el sistema)** | **0,806** [0,667; 0,917] | 0,604 | 0,800 |
| BM25 + LLM | 0,778 [0,639; 0,917] | 0,583 | 0,744 |
| LLM sin RAG | 0,528 [0,361; 0,694] | 0,396 | 0,412 |
| Híbrida + preguntas (mejora no demostrada, sin activar) | 0,806 [0,667; 0,917] | 0,604 | 0,832 |

- El resultado principal es el de **tres etiquetas**. Con las cuatro, el tope es 0,750, porque el sistema no puede responder *depende de la fuente*.
- Solo es clara la ventaja sobre el **LLM sin RAG**. Con 36 afirmaciones no se puede decir que la híbrida supere a BM25, ni que las preguntas ayuden.
- Las 250 se usaron para ajustar el sistema: no son un resultado final.
- Las etiquetas del test son **aproximadas**: se revisó a mano solo una parte, de forma rápida, y el acuerdo con los revisores automáticos en la muestra fue bajo (11 de 20).

Todo el detalle: [`docs/resultado_final.md`](docs/resultado_final.md) y [`docs/conjunto_test.md`](docs/conjunto_test.md).

Comparación completa con las 250 de ajuste, repetida el 26 de diciembre de 2026:

| Sistema | Acierto | F1 macro | Inglés | Español |
|---|---|---|---|---|
| LLM sin RAG | 0,412 | 0,348 | 0,440 | 0,300 |
| BM25 + LLM | 0,744 | 0,730 | 0,850 | 0,320 |
| **Híbrida + LLM (el sistema)** | 0,800 | 0,790 | 0,845 | 0,620 |
| Híbrida + LLM guiado con preguntas | 0,832 | 0,811 | 0,840 | 0,800 |

El sistema es el mismo que dio 0,824: el servidor del LLM no siempre responde igual, y entre dos pasadas cambian de 7 a 13 veredictos. Por eso la mejora con preguntas no es concluyente y se queda como opción. El análisis está en [`docs/comparacion.md`](docs/comparacion.md).

### Limitaciones

- **Español:** la búsqueda encuentra menos (el corpus está en inglés) y el acierto baja de 0,855 a 0,700.
- **Pruebas:** solo el 71 % de las frases de prueba son copia literal del fragmento. La regla exige que haya frase, no que sea literal.
- **Datos secundarios:** el sistema da por verdaderas algunas afirmaciones con un detalle cambiado.
- **Versiones distintas de un mito:** aún no hay un veredicto *depende de la fuente*.
- **Ajuste optimista:** las 250 afirmaciones parafrasean fragmentos del corpus, las propuso uno de los modelos evaluados y se han usado para ajustar el sistema.

## Evaluar

```bash
factcheck evalua reproduce                      # comparar con lo publicado (sin LLM)
factcheck evalua recuperacion --equivalentes    # el buscador de la configuración
factcheck evalua generacion --nombre prueba     # las 250 afirmaciones por el sistema (usa el LLM)
factcheck evalua juez --nombre prueba           # juez de las explicaciones (usa el LLM)
factcheck evalua compara final bm25 sin_rag     # sistemas ya evaluados, con el primero de referencia
factcheck evalua test                           # tablas del resultado final (sin LLM)
factcheck conjuntos test-construye HOJA         # valida la hoja revisada, mide el acuerdo y crea el test final
```

En `configs/` están las variantes comparadas: `sin_rag`, `bm25`, `preguntas` y `preguntas_guia`. Cada archivo solo dice en qué cambia respecto a `final.yaml`.

Las respuestas del LLM se guardan en una caché en disco, así que una evaluación interrumpida sigue donde se quedó.

## Tests

```bash
pytest                  # todos; los del corpus real se saltan si no está data/processed
pytest -m "not datos"   # solo los rápidos, sin red, corpus ni LLM
```

## Reconstruir el corpus

```bash
factcheck corpus descarga wikipedia --contacto correo@ejemplo.com   # Wikipedia pide un contacto
factcheck corpus descarga clasicos
factcheck corpus descarga whe
factcheck corpus descarga youtube       # en un ordenador personal: YouTube bloquea la nube
factcheck corpus procesa                # limpia las cuatro fuentes
factcheck corpus construye              # junta y trocea: 19.792 fragmentos
factcheck corpus tokens                 # spaCy, para BM25
factcheck indexa --modelo e5            # embeddings en Chroma (mejor con GPU)
factcheck indexa --modelo bge           # solo para la comparación
factcheck corpus comprueba              # diferencias con el corpus original
```

**World History Encyclopedia rechaza ahora las descargas automáticas** (error 403, comprobado el 26 de diciembre de 2026), así que sus 206 páginas ya no se pueden volver a bajar con el programa: hay que conservar la copia de `data/raw/` que tiene el grupo.

Una descarga nueva de Wikipedia o YouTube puede traer textos que hayan cambiado desde entonces. En ese caso las métricas variarán, y `corpus comprueba` dice en qué documentos.

## Estructura

```
configs/      configuración del sistema
src/factcheck/
  corpus/         descarga, limpieza, troceo y preprocesado
  recuperacion/   BM25, TF-IDF, densa (Chroma) e híbrida
  llm/            cliente del LLM, con caché y reintentos
  verificacion/   prompt, veredicto, comprobaciones y presentación
  evaluacion/     métricas, conjuntos, juez y comparación con lo publicado
  postura/        clasificador LoRA: datos, entrenamiento y evaluación (aparte del verificador)
  interfaz/       terminal, API y mapa de pruebas
tests/        pruebas automáticas
data/         etiquetas y conjuntos revisados a mano, y resultados (sin textos de las fuentes)
docs/         arquitectura, corpus y resultados
notebooks/    uso.ipynb (cómo usar el paquete) y los notebooks entregados en los hitos
referencia/   notebooks de clase
```

- [`docs/informe/informe.pdf`](docs/informe/informe.pdf): informe final, de 2 páginas. Se compila con `xelatex -output-directory=docs/informe docs/informe/informe.tex`.
- [`docs/presentacion/presentacion.pdf`](docs/presentacion/presentacion.pdf): borrador de la presentación, que se compila igual, y [guion de la demostración](docs/presentacion/guion_demo.md).
- [`docs/arquitectura.md`](docs/arquitectura.md): módulos, decisiones y de dónde viene cada pieza.
- [`docs/corpus.md`](docs/corpus.md): fuentes, limpieza, formato de los datos, queries y licencias.
- [`docs/comparacion.md`](docs/comparacion.md): LLM sin RAG, BM25, híbrida y preguntas.
- [`docs/resultado_final.md`](docs/resultado_final.md): resultado con el test y qué se puede concluir.
- [`docs/analisis_previo.md`](docs/analisis_previo.md): en qué falla el sistema, autoría de los fragmentos y propuesta de LoRA.
- [`docs/lora.md`](docs/lora.md): extensión LoRA (¿el fragmento apoya, contradice o no dice nada?). Entrenado y evaluado: mejora mucho a Qwen3-1.7B, pero no supera a `qwen3:8b` (F1 macro de 0,800 frente a 0,868 en los pares reales); su ventaja es la velocidad.
- [`docs/temas.md`](docs/temas.md): en qué temas falla más el sistema, con tabla y gráfico. Es orientativo: hay pocas afirmaciones por tema.
- [`docs/conjunto_test.md`](docs/conjunto_test.md) y [`docs/viabilidad_test.md`](docs/viabilidad_test.md): cómo se hace el test, y qué dan FEVER y Wikidata.
- [`MILESTONE_1.md`](MILESTONE_1.md), [`MILESTONE_2.md`](MILESTONE_2.md), `notebooks/hito1.ipynb` y `notebooks/hito2.ipynb`: lo entregado en los hitos. Se conservan como historial; los notebooks usan los scripts antiguos, que están en la rama `desarrollo`.

## Uso de IA generativa

- **En el sistema:** `qwen3:8b` es el LLM del verificador. `llama3.1:8b` se evaluó como alternativa, clasificó los artículos de Wikipedia, propuso las queries, las afirmaciones y sus traducciones, y hace de juez. `gemma3:4b` ha propuesto las 120 candidatas del test, y tres modelos de Claude (Haiku 5.5, Sonnet 5.6 y Opus 5.6) las han votado a ciegas; una persona revisó 62, no todas, y se excluyeron las discutidas. Las demás propuestas se revisaron todas a mano; la clasificación de Wikipedia se validó con 100 artículos y se corrigió con 255 etiquetas manuales.
- **Como asistente:** Claude (Anthropic) ayudó a diseñar el sistema, a escribir y reorganizar el código, los tests y la documentación, a proponer decisiones en las revisiones y a analizar los resultados.
