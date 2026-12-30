# Guion de la demostración

Unos 4 minutos, en la diapositiva «Demostración: el mapa de pruebas». Todas las afirmaciones están en el banco.

> **Sin ensayar.** Este guion se ha escrito sin pasar las afirmaciones por el sistema. La columna «Qué se busca» dice para qué se ha
> elegido cada una, no lo que responde. Hay que ensayarlo una vez y cambiar las que no sirvan.

## Antes de empezar

1. Cerrar los programas que usen la gráfica y comprobar que hay internet: `qwen3:8b` está en el servidor de la universidad.
2. Arrancar con `.venv/bin/factcheck mapa`, esperar a «Mapa de pruebas listo» y abrir http://127.0.0.1:8000.
3. **Ensayar todas las afirmaciones en ese mismo ordenador.** Las respuestas quedan guardadas: si falla la red durante la presentación, las ya
   consultadas siguen teniendo veredicto.

## Recorrido

| Paso | Afirmación | Cómo encontrarla | Qué se busca | Qué contar |
|---|---|---|---|---|
| 1 | Balder murió por una rama de muérdago | Buscar «muérdago» | Una verdadera sencilla | Centro, cinco fragmentos, colores. Abrir el fragmento citado y enseñar la frase |
| 2 | Hades is the son of Zeus | Buscar «Hades» | Una falsa | Las fuentes en contra, y que funciona en inglés |
| 3 | Pegaso solo comía higos secos | Buscar «higos» | Un dato que no está en las fuentes | El sistema puede decir que no lo sabe |
| 4 | Aphrodite is the daughter of Zeus and Dione | Buscar «Dione» | Fuentes que se contradicen | El aviso «Las fuentes no coinciden» y las dos columnas, si salen |
| 5 | La que elija el público | Filtros, o «Una al azar» | Que no está preparado | Si falla, enseñar en qué fragmento se ha basado |

**De reserva:** «Loki is the mother of Sleipnir», «Eneas mató a Turno», «Baldr was killed by Hod with a sword».

## Qué decir si algo sale mal

- **El veredicto es erróneo.** Es parte del resultado: en el test acierta 0,806, y las pruebas permiten ver por qué falla.
- **El color y el veredicto no coinciden.** Son dos modelos. El LoRA solo colorea y también se equivoca. La pantalla enseña los dos.
- **«Sin veredicto: qwen3:8b no responde».** No hay red o el servidor no contesta. Los fragmentos siguen saliendo; pasar a una ya ensayada.
- **Fragmentos sin color.** El LoRA no ha cargado. El veredicto no depende de él.

## Qué no hay que decir

- Que el banco mide el acierto: es de demostración, no un conjunto de evaluación.
- Que la búsqueda híbrida o las preguntas mejoran los veredictos: no está demostrado.
- Que las etiquetas del test están revisadas a fondo: la revisión fue rápida, y el acuerdo, bajo (11 de 20).
