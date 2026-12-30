# ¿En qué temas falla más el sistema?

30 de diciembre de 2026. Agrupa por tema las afirmaciones ya evaluadas, con los resultados guardados de la configuración `final`. No se ha
vuelto a ejecutar el sistema ni se ha cambiado nada en él.

**En corto:** los porcentajes de fallo más altos están en **muertes (37 %)**, **funciones y rasgos de los dioses (35 %)** y **lugares y viajes
(30 %)**, frente al 20 % del total. **Es solo orientativo:** hay pocas afirmaciones por tema y el intervalo de los tres incluye ese 20 %, así que no
está demostrado que un tema sea más difícil que el conjunto.

## Resultado

![Porcentaje de fallos por tema en las afirmaciones de ajuste, con su intervalo del 95 %](figuras/fallos_por_tema.svg)

| Tema | Ajuste: afirmaciones (independientes) | Fallos | % de fallos [IC 95 %] | Fallos en verdaderas / falsas / sin información | Test: fallos | Test: «depende», aparte |
|---|---|---|---|---|---|---|
| Muertes | 27 (10) | 10 | 37 % [16; 56] | 4 de 12 / 6 de 12 / 0 de 3 | 1 de 5 | 0 |
| Dioses: funciones y rasgos | 20 (12) | 7 | 35 % [14; 63] | 1 de 4 / 1 de 4 / 5 de 12 | 0 de 0 | 0 |
| Lugares y viajes | 27 (14) | 8 | 30 % [15; 44] | 2 de 11 / 5 de 11 / 1 de 5 | 1 de 1 | 0 |
| Textos, nombres y palabras | 24 (11) | 5 | 21 % [5; 35] | 2 de 12 / 3 de 12 / 0 de 0 | 0 de 0 | 0 |
| Parentescos y parejas | 33 (13) | 5 | 15 % [3; 26] | 0 de 16 / 5 de 16 / 0 de 1 | 1 de 6 | 12 |
| Culto, arte y arqueología | 31 (13) | 4 | 13 % [3; 23] | 1 de 15 / 3 de 15 / 0 de 1 | 0 de 1 | 0 |
| Objetos | 27 (17) | 3 | 11 % [0; 26] | 0 de 6 / 1 de 6 / 2 de 15 | 0 de 1 | 0 |
| Combates y pruebas * | 11 (4) | 0 | 0 % [0; 0] | 0 de 5 / 0 de 5 / 0 de 1 | 0 de 1 | 0 |
| Transformaciones * | 6 (3) | 0 | 0 % [0; 0] | 0 de 3 / 0 de 3 / 0 de 0 | 1 de 5 | 0 |
| Otros episodios | 44 (21) | 8 | 18 % [7; 31] | 0 de 18 / 6 de 18 / 2 de 8 | 3 de 16 | 0 |
| **Todas** | **250** | **50** | **20 %** | | **7 de 36** | **12** |

\* Menos de 10 afirmaciones independientes. El intervalo [0; 0] solo indica que no hubo ningún fallo entre tan pocas, no que el sistema no falle ahí.

- **Independientes:** la versión verdadera, la falsa y las traducciones de una misma afirmación cuentan como una. El intervalo se calcula
  remuestreando esos grupos.
- **Ajuste y test van separados.** Con las 250 de ajuste se eligieron el modelo y el prompt. El test tiene muy pocas por tema para sacar
  conclusiones, y no se ha usado para ajustar nada.
- **Las 12 «depende» del test van aparte** porque el sistema no puede dar esa respuesta: son fallos seguros. Las 12 son parentescos.

## Qué se puede decir

- En los **parentescos**, los 5 fallos son de afirmaciones falsas; las 16 verdaderas se aciertan todas.
- En **funciones y rasgos de los dioses**, 5 de los 7 fallos son de afirmaciones «sin información»: el sistema da un veredicto cuando no debía.
- En **lugares y viajes**, 5 de los 8 fallos son de afirmaciones falsas.

Son descripciones de estos fallos, no causas demostradas.

## Cómo se han asignado los temas

Con reglas automáticas de palabras, en inglés y en español, que están en `src/factcheck/evaluacion/temas.py`. **Nadie ha revisado a mano los temas.**

1. Cada afirmación recibe **un solo tema**: el de la primera regla que encaja, en este orden: muertes, parentescos, textos, transformaciones, objetos,
   dioses, culto y arte, combates, y lugares. Si no encaja ninguna, va a «Otros episodios».
2. Todas las versiones de una misma afirmación llevan el tema de la primera, que en el ajuste es la verdadera en inglés.
3. Las reglas las escribió Claude leyendo solo el texto de las afirmaciones de ajuste, antes de cruzarlas con los fallos y sin mirar las del test. Sí
   conocía los ejemplos de fallos de [`analisis_previo.md`](analisis_previo.md). No se han cambiado después de ver el resultado.

Aplicadas por separado a las 50 parejas de afirmación y traducción, las reglas dan el mismo tema en 48. Eso mide que son coherentes entre idiomas, no
que el tema sea el correcto.

## Limitaciones

- **Hay pocas afirmaciones por tema**, y se comparan varios a la vez: alguna diferencia puede ser casualidad.
- **El tema no es la causa del fallo.** Los temas no tienen la misma mezcla de etiquetas: en «Objetos», 15 de las 27 son «sin información», muchas con
  amuletos o regalos inventados. Tampoco se ha separado el efecto del idioma.
- **Las reglas se equivocan a veces.** Una afirmación con varios temas cae en el primero: «Turno mata a Palante, el hijo de Evandro» cuenta como
  muerte. En «Otros» quedan 44 de las 250.

## Repetirlo

```bash
.venv/bin/python -m factcheck.evaluacion.temas      # solo lee resultados guardados, sin corpus ni LLM
```

Escribe la tabla en pantalla, el tema de cada afirmación en `data/resultados/temas.csv` y el gráfico en `docs/figuras/fallos_por_tema.svg`.
