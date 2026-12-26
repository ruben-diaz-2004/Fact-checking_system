# ¿Se puede sacar un test de FEVER o de Wikidata?

Estudio de viabilidad del 26 de diciembre de 2026. FEVER y Wikidata solo se miran para construir el
test: el sistema no los consulta al responder.

**Conclusión.** FEVER da pocas afirmaciones útiles y ninguna de tipo «depende de la fuente».
Wikidata da muchas, fáciles de comprobar y con contradicciones reales, pero monótonas. Por eso el
[conjunto de test](conjunto_test.md) sale de fragmentos del corpus y usa Wikidata solo para encontrar
versiones que se contradicen.

## FEVER

Se han cruzado las 165.447 afirmaciones de *train* y *dev* (86.701 SUPPORTS, 36.441 REFUTES, 42.305
NOT ENOUGH INFO) con los títulos de nuestras páginas de Wikipedia. Una afirmación cuenta si al menos
un conjunto completo de su evidencia está en páginas que tenemos.

| | SUPPORTS | REFUTES | Total |
|---|---|---|---|
| Afirmaciones distintas | 253 | 106 | **359** |
| Grupos, juntando las casi iguales | 108 | 72 | 180 |
| Grupos con alguna que no sea muy corta (6 palabras) ni una negación | 65 | 25 | **90** |

- **Muy concentradas:** salen de 49 páginas, y Artemis, Odin y Zeus suman casi la mitad (165 de 359).
- **Wikipedia ha cambiado:** FEVER usa la de junio de 2017. De las 359, la frase de evidencia sigue
  casi igual en nuestro texto en 81, está cambiada en 93 y no aparece en 185. Se mide por palabras
  comunes: es una aproximación, y el dato puede estar dicho de otra forma.
- **NOT ENOUGH INFO no indica página.** 218 empiezan por el nombre de una de esas páginas; quitando a
  mano temas ajenos (Troy Baker, Diana Ross, París ciudad) quedan unas 127, muchas absurdas. Además,
  «no hay información» se decidió para Wikipedia, no para nuestro corpus: habría que revisarlas.

| Tipo | Ejemplos |
|---|---|
| Útiles | «Loki is the son of Farbauti and Laufey» (S), «Zeus is the brother of Cronus» (R), «Hebe wrestled Heracles» (NEI) |
| Triviales | «Zeus had parents», «Paris was a son» |
| Absurdas | «Zeus was the king of pants» (R), «Mars is the site of the Super Bowl» (NEI) |

**Otras limitaciones:** solo inglés; es un conjunto público muy usado, que los LLM pueden haber visto al
entrenarse. **Licencia:** la de Wikipedia (CC BY-SA 3.0), con atribución y compartiendo igual.

## Wikidata

Los 4.231 artículos de Wikipedia del corpus tienen entidad en Wikidata. «Con frase en el corpus»
significa que una frase nombra a los dos personajes y la relación con un patrón estricto («X, son of Y»).

| Relación | En Wikidata | Los dos en el corpus | Con frase en el corpus | Personajes con 2+ valores | …y con frase para 2+ |
|---|---|---|---|---|---|
| Padre | 1.862 | 1.468 | **869** | 211 | 58 |
| Madre | 1.284 | 894 | **432** | 177 | 21 |
| Cónyuge | 969 | 608 | **291** | 154 | 18 |
| Quién lo mató | 158 | 131 | **73** | 16 | 5 |

- **Afirmaciones posibles:** 1.665 relaciones con frase de apoyo, de las que 1.226 tienen los dos nombres
  también en español. Cada una da una verdadera y, cambiando el nombre, una falsa.
- **Precisión:** en una muestra de 30, la frase apoyaba la relación en 29. El fallo: «Hephaestus – a son
  of Hera, now Zeus's queen» no dice que el padre sea Zeus.
- **Fuentes en Wikidata:** pocas relaciones con varios valores dicen de qué obra sale cada uno (24 de
  padre, 18 de madre, 8 de cónyuge, ninguna de muertes). Por eso las contradicciones se han buscado en
  los textos del corpus.

**Útiles para «depende de la fuente»: 75 contradicciones** entre dos documentos del corpus (53 de padre,
18 de madre, 4 de muertes). En 45, los documentos son además de fuentes distintas (un texto clásico y
Wikipedia, por ejemplo); en 66, el personaje no sale en las 250 afirmaciones de ajuste. Cónyuge no
cuenta: tener dos no es una contradicción.

| Personaje | Una versión | Otra |
|---|---|---|
| Echidna (madre) | Gaia | Styx |
| Latinus (padre) | Faunus | Odysseus |
| Lamia (padre) | Belus | Poseidon |
| Deiphobus (muerto por) | Menelaus | Odysseus |

**Limitaciones:** hay homónimos (dos personajes con el mismo nombre no son dos versiones), así que cada
caso necesita revisión humana; en una muestra de 24 contradicciones, unas 21 eran correctas. Todas las
frases se parecen y solo tratan de parentesco y muertes. No da casos «sin información»: que Wikidata no
tenga un dato no significa que falte en el corpus. **Licencia:** CC0, sin restricciones.
