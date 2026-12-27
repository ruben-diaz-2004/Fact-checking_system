# Conjunto de test: cómo se ha hecho

**Estado (27 de diciembre de 2026):** cerrado, con 48 afirmaciones (`data/afirmaciones_test.jsonl`). Cómo se
evalúa y qué da está en [`resultado_final.md`](resultado_final.md).

Las 250 afirmaciones de `data/afirmaciones.jsonl` son de **ajuste**: con ellas se han elegido el modelo,
el prompt y las variantes. Sus cifras son optimistas y no sirven como resultado final. El test es
aparte: se cierra primero y se evalúa después, una sola vez.

## Resumen para el informe

> Las candidatas las generó `gemma3:4b`, que no es ninguno de los modelos evaluados, a partir de fragmentos
> del corpus: 120, repartidas por igual entre cuatro etiquetas (verdadero, falso, depende de la fuente y
> sin información) y dos idiomas. Tres revisores automáticos (tres modelos de Claude) votaron cada una a ciegas.
> Una sola persona del grupo revisó, también a ciegas, 62: las 29 en que no coincidían, las 13 en que coincidían
> contra el veredicto propuesto y 20 al azar entre las demás. En esas 20 la persona coincidió con los revisores en
> 11 (55 %, IC 95 % [34 %; 74 %]). Por ese acuerdo bajo se excluyeron las 34 en que la persona y la mayoría no
> coincidían. De las 84 restantes se eligieron 48 al azar, 6 por etiqueta e idioma: en 15 coinciden la persona y
> la mayoría, y las otras 33 solo las decidieron los revisores automáticos. Ninguna candidata se pasó por el
> sistema antes de cerrar el test ni se descartó por lo que este respondería.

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
- **Quedaban fallos para la revisión:**
  - Verdaderas que no lo son: «Atenea mató a Medusa mientras dormía en su templo».
  - Traducciones malas: «Fuego Dorado» por Vellocino de Oro, «la yema de Filéctes» por el arco de Filoctetes.
  - Sin información poco naturales: «Skagarr, un sanador experto de Uppsala, enseñó a Frey el arte de la
    medicina aviaria».

## Revisión

**No se revisan todas a mano.** Primero votan tres revisores automáticos y después una sola persona, Santi,
revisó 62 de las 120.

**1. Tres revisores automáticos a ciegas.** Cada uno vota las 120: verdadero, falso, depende, sin
información o descartar. Ve la afirmación y tres fragmentos, pero no el veredicto propuesto ni los votos de los
otros. Todas llevan tres fragmentos barajados y un código al azar: el número de fragmentos o el
identificador original delatarían el veredicto. Las instrucciones están en `evaluacion/revisores.py`.

| Revisor | Modelo | Qué se le pide | Controles acertados |
|---|---|---|---|
| Literal | Claude Haiku 5.5 | Aceptar solo lo que está escrito | 22 de 24 |
| Refutador | Claude Opus 5.6 | Intentar demostrar que está mal | 24 de 24 |
| Planteamiento | Claude Sonnet 5.6 | Mirar primero si está bien planteada | 21 de 24 |

Los controles son 24 afirmaciones de ajuste, con respuesta conocida, mezcladas con las candidatas sin decirlo (8
verdaderas, 8 falsas y 8 sin información; en el ajuste no hay «depende»). Antes se probaron `gemma2:9b`,
`falcon3:10b` y `mistral:7b`, del servidor de la UC3M, con 24 de ajuste: acertaron 13, 15 y 12, y se
descartaron.

**Independencia real: parcial.** Son tres modelos distintos, con instrucciones distintas y sin ver los votos de
los demás, y ninguno es de los evaluados (`qwen3:8b`, `llama3.1:8b`) ni el que escribió las afirmaciones
(`gemma3:4b`). Pero los tres son de la misma empresa (Anthropic) y leen los mismos fragmentos, así que
pueden equivocarse a la vez. Coinciden de dos en dos entre el 77 % y el 89 % de las veces (kappa de 0,70 a
0,86). En 2 de los 24 controles fallaron dos revisores a la vez; los tres, en ninguno. Se lanzaron desde Claude Code, el mismo asistente que ayudó
con el código.

**2. La etiqueta es la de la mayoría.** En las 120 hubo al menos dos votos iguales, y en 96 la mayoría coincide
con el veredicto propuesto.

**3. Una persona revisa solo una parte**, también a ciegas:

| Por qué | Filas |
|---|---|
| Los tres revisores no coinciden | 29 |
| Coinciden, pero en contra del veredicto propuesto | 13 |
| Muestra al azar entre las 78 en que coinciden entre sí y con lo propuesto | 20 |
| **Total** | **62** |

En la hoja no aparecen ni los votos, ni el veredicto propuesto, ni por qué está cada fila, y el orden es al azar.
Las otras 58 se quedan con el voto unánime y **no las ha revisado nadie a mano**.

**4. Un script lo cierra.** `test-construye` calcula en cuántas de las 20 de la muestra coincide la persona
con los tres revisores, con su intervalo del 95 % (Wilson), lo guarda en `data/resultados/acuerdo_test.json` y
genera el test. En cada afirmación, `revisada_por` dice quién decidió la etiqueta: `persona_y_revisores` (coinciden)
o `tres_revisores` (no la revisó nadie a mano).

### Resultado de la revisión

| Grupo | La persona coincide con la mayoría |
|---|---|
| **Muestra al azar** | **11 de 20 (55 %, IC 95 % [34 %; 74 %])** |
| Sin unanimidad | 13 de 29 |
| Contra el veredicto propuesto | 4 de 13 |

**Es un acuerdo bajo.** En la muestra se concentra en «depende»: coinciden en 3 de 9, y en 8 de 11 de las
demás. No se sabe a qué se debe: no hubo una segunda revisión ni otra persona que desempatara.

**Qué se hizo.** Lo previsto era que en las 62 mandara la persona. Al ver el acuerdo, y antes de evaluar ningún
sistema, se cambió la regla: **si la persona y la mayoría no coinciden, la afirmación no entra en el test**.
Salieron 34; otras 2 las descartaron ambos, y quedaron 84. Como el grupo más pequeño (verdaderas en
español) tiene 6, el test lleva 6 por etiqueta e idioma en vez de los 9 previstos.

| Etiqueta | Coinciden persona y mayoría | Solo revisores | Total |
|---|---|---|---|
| Verdadero | 5 | 7 | 12 |
| Falso | 4 | 8 | 12 |
| Depende | 3 | 9 | 12 |
| Sin información | 3 | 9 | 12 |
| **Total** | **15** | **33** | **48** |

```bash
factcheck conjuntos test-candidatas           # ya hecho
factcheck conjuntos test-lotes                # ya hecho: lo que leen los revisores automáticos
factcheck conjuntos test-hoja HOJA.xlsx       # ya hecho, con los votos emitidos
factcheck conjuntos test-construye HOJA.csv --por-grupo 6    # ya hecho, con la hoja revisada (.xlsx o .csv)
```

`test-construye` avisa de filas sin revisar o perdidas, veredictos que no existen, afirmaciones repetidas
(también con las de ajuste), fragmentos que no están en el corpus y «depende» con un solo documento. Si hay
errores o faltan afirmaciones para el reparto, no crea el test. Una vez creado, se niega a sustituirlo.

- Hacen falta `data/processed/test_candidatas.jsonl` y `data/processed/revisores/`, del mismo ordenador donde
  se generaron: **no hay que volver a generarlos** una vez empezada la revisión.
- La hoja, los lotes y las candidatas llevan texto de las fuentes, con derechos: no se suben al repositorio. El
  test final solo lleva las afirmaciones, las etiquetas y los identificadores.

## Limitaciones

- **Las etiquetas son aproximadas.** Una persona hizo una revisión rápida de 62 de las 120, y en las 20 de muestra
  coincidió con los revisores automáticos en solo 11. No se sabe si fallaron los revisores automáticos o la revisión
  rápida. Los revisores acertaron 22, 21 y 24 de 24 afirmaciones con respuesta conocida, pero eso son casos
  conocidos: no prueba que las etiquetas del test estén bien.
- **33 de las 48 etiquetas las deciden solo modelos**, los tres de la misma empresa.
- **48 afirmaciones son pocas:** con 6 por etiqueta e idioma, un fallo mueve ese grupo 17 puntos. Solo se
  podrán defender diferencias grandes.
- **Quitar las discutidas hace el test más fácil:** suelen ser las ambiguas, así que las cifras pueden ser
  optimistas. En las que nadie revisó a mano no se ha podido aplicar ese filtro.
- **Revisó una sola persona.** No hay acuerdo entre personas.
- **«Sin información» se comprueba con los mismos buscadores** que usa el sistema: si los dos pasan por alto
  un fragmento, la etiqueta estará mal, y ni los revisores ni la persona lo notarían, porque solo leen tres.
- **Falsas y «depende» son poco variadas:** las primeras cambian siempre un personaje, y las segundas tratan
  solo de parentesco y muertes.
- **El sistema aún no puede responder «depende».** Por eso el resultado principal
  usa las otras tres etiquetas (36 afirmaciones); se decidió antes de evaluar.
- **No se puede regenerar igual:** el servidor del LLM no siempre da la misma respuesta.
