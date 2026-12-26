# Conjunto de test: cómo se ha hecho

**Estado (26 de diciembre de 2026):** 120 candidatas generadas y repartidas en tres hojas. Falta la
revisión a mano. El test final (`data/afirmaciones_test.jsonl`) todavía no existe.

Las 250 afirmaciones de `data/afirmaciones.jsonl` son de **ajuste**: con ellas se han elegido el modelo,
el prompt y las variantes. Sus cifras son optimistas y no sirven como resultado final. El test es
aparte: se cierra primero y se evalúa después, una sola vez.

## Resumen para el informe

> Las candidatas las generó `gemma3:4b`, que no es ninguno de los modelos evaluados, a partir de fragmentos
> del corpus: 120, repartidas por igual entre cuatro etiquetas (verdadero, falso, depende de la fuente y
> sin información) y dos idiomas. Los tres miembros del grupo las revisan una a una con el fragmento
> delante, y de las aprobadas se eligen 72 al azar, 9 por etiqueta e idioma. Ninguna candidata se pasó por
> el sistema antes de cerrar el test ni se descartó por lo que este respondería.

## Generación

Todo se escribe primero en inglés, el idioma del corpus. Los fragmentos se eligen al azar, alternando las
cuatro fuentes, sin repetir documento.

| Etiqueta | Cómo se obtiene |
|---|---|
| Verdadero | El LLM elige un hecho del fragmento y lo cuenta con sus palabras |
| Falso | Igual, y el código cambia un personaje por otro del mismo género: el que propone el LLM o, si no vale, otro del mismo fragmento |
| Depende | Wikidata señala personajes con varios padres, madres o asesinos. Se buscan los que tienen dos versiones en dos documentos del corpus (75) y se afirma una con una plantilla |
| Sin información | El LLM inventa un detalle creíble de un personaje. Se busca con BM25 y con e5 (8 fragmentos cada uno) y solo se queda si el LLM responde que ninguno lo resuelve |

La mitad se traduce al español, y el código comprueba que aparecen los nombres españoles de Wikidata.

**Reglas de descarte**, todas de forma: entre 4 y 22 palabras; decir de quién habla; tratar del mito y no
del texto; no copiar más del 65 % de las palabras de la frase de apoyo (sin contar nombres), y no
parecerse a una de ajuste ni a otra candidata (similitud e5 de 0,90 como máximo). Los fragmentos de
partida no son de documentos usados en el ajuste, y en «depende» el personaje tampoco sale en él.

Comprobado después: la afirmación de ajuste más parecida a una candidata tiene similitud 0,888, y
ninguna de las 22 parejas más parecidas cuenta el mismo hecho. Una candidata (t090) se apoya en un
documento que también se usó en el ajuste, con otro dato.

| Motivo de descarte | Veces |
|---|---|
| Falsas: no hay un personaje que cambiar por otro | 69 |
| Sin información: el corpus parece resolverla | 28 |
| Depende: el LLM no encuentra la relación en una de las frases | 17 |
| Sin información: no nombra al personaje pedido | 16 |

## Calidad de gemma3:4b

Es floja, y por eso la tarea va por pasos y el código hace lo que puede. No se ha cambiado de modelo.

- **La primera tanda de falsas era claramente mala.** Más o menos la mitad no servían: «Thoas survived
  the Lemnian women's massacre thanks to his daughter Jason», «La hija de Deméter, Hades», «Afrodita
  […] estableció su hogar en Nuestro». Se rehicieron **solo las 30 falsas** con la regla del mismo género.
  Ahora son errores creíbles: «Theseus constructed wings to help him and his son escape King Minos».
- **Quedan fallos que tiene que cazar la revisión:**
  - Verdaderas que no lo son: «Atenea mató a Medusa mientras dormía en su templo».
  - Traducciones malas: «Fuego Dorado» por Vellocino de Oro, «la yema de Filéctes» por el arco de Filoctetes.
  - Sin información poco naturales: «Skagarr, un sanador experto de Uppsala, enseñó a Frey el arte de la
    medicina aviaria».

## Revisión

Cada persona tiene una hoja con 40 afirmaciones, 5 de cada etiqueta e idioma, que se abre en Google Sheets.
La primera pestaña explica los criterios. En la segunda se acepta, corrige o descarta cada una.

```bash
factcheck conjuntos test-candidatas                                   # ya hecho
factcheck conjuntos test-hojas CARPETA --personas santi javier ruben  # ya hecho
factcheck conjuntos test-construye CARPETA                            # con las tres hojas revisadas
```

`test-construye` avisa de decisiones sin rellenar, etiquetas que no existen, afirmaciones repetidas (también
con las de ajuste), fragmentos que no están en el corpus y «depende» con un solo documento. Si hay errores
o faltan afirmaciones para el reparto, no crea nada. Una vez creado, se niega a sustituir el test.

- Hace falta `data/processed/test_candidatas.jsonl`, del mismo ordenador donde se generaron: **no hay que
  volver a generarlas** después de repartir las hojas.
- Las hojas y las candidatas llevan texto de las fuentes, con derechos: no se suben al repositorio. El test
  final solo lleva las afirmaciones, las etiquetas y los identificadores.

## Limitaciones

- **72 afirmaciones son pocas:** con 9 por etiqueta e idioma, un fallo mueve ese grupo 11 puntos. Solo se
  podrán defender diferencias grandes.
- **Una sola persona revisa cada afirmación.** Para medir el acuerdo haría falta que dos revisaran las mismas.
- **Quien revisa ve la etiqueta propuesta**, y eso puede influir.
- **«Sin información» se comprueba con los mismos buscadores** que usa el sistema: si los dos pasan por alto
  un fragmento, la etiqueta estará mal. Por eso hay que buscarlo también a mano.
- **Falsas y «depende» son poco variadas:** las primeras cambian siempre un personaje, y las segundas tratan
  solo de parentesco y muertes.
- **El sistema aún no puede responder «depende».** Antes de evaluar hay que decidir cómo se cuentan esas 18.
- **No se puede regenerar igual:** el servidor del LLM no siempre da la misma respuesta.
