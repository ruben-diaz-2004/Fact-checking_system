# Guion de la demostración

Unos 4 minutos, en la diapositiva «Demostración: el mapa de pruebas». Todas las afirmaciones están en el banco.

> **Ensayado una vez**, con el servidor de la web y `qwen3:8b`, sin mirar la pantalla. La columna «Qué respondió» es lo que salió en ese ensayo.
> Las afirmaciones se han elegido para enseñar cada caso: no dicen cuánto acierta el sistema.

## Antes de empezar

1. Cerrar los programas que usen la gráfica y comprobar que hay internet: `qwen3:8b` está en el servidor de la universidad.
2. Arrancar con `.venv/bin/factcheck mapa`, esperar a «Mapa de pruebas listo» y abrir http://127.0.0.1:8000.
3. **Ensayar todas las afirmaciones en ese mismo ordenador.** Las respuestas quedan guardadas: si falla la red durante la presentación, las ya
   consultadas siguen teniendo veredicto.

## Recorrido

| Paso | Afirmación | Cómo encontrarla | Qué respondió | Qué contar |
|---|---|---|---|---|
| 1 | Balder murió por una rama de muérdago | Buscar «muérdago» | Verdadero. 1 fragmento a favor | Centro, cinco fragmentos, colores. Abrir el fragmento citado y enseñar la frase |
| 2 | Hades is the son of Zeus | Buscar «Hades» | Falso. 4 en contra | Cita que es hijo de Crono y Rea. Funciona también en inglés |
| 3 | Pegaso solo comía higos secos | Buscar «higos» | Sin información | El sistema puede decir que no lo sabe |
| 4 | Baldr was killed by Hod with a sword | Buscar «Hod» | Verdadero, con 1 a favor y 3 en contra | El aviso «Las fuentes no coinciden» y las dos columnas. La frase que copia no habla de una espada: elige una versión y no avisa |
| 5 | La que elija el público | Filtros, o «Una al azar» | No se sabe | Si falla, enseñar en qué fragmento se ha basado |

**De reserva**

- «Eneas mató a Turno»: verdadero, con 1 a favor.
- «Loki is the mother of Sleipnir»: **falso, y es un fallo útil para explicar.** Copia la frase que cuenta que Loki parió a Sleipnir y aun así
  dice «falso». Salieron 2 a favor y 2 en contra.
- «Aphrodite is the daughter of Zeus and Dione»: verdadero, con 5 a favor. No sirve para enseñar versiones distintas: no salió la de la espuma.

## Qué decir si algo sale mal

- **El veredicto es erróneo.** Es parte del resultado: en el test acierta 0,806, y las pruebas permiten ver por qué falla.
- **El color y el veredicto no coinciden.** Son dos modelos. El LoRA solo colorea y también se equivoca. La pantalla enseña los dos.
- **«Sin veredicto: qwen3:8b no responde».** No hay red o el servidor no contesta. Los fragmentos siguen saliendo; pasar a una ya ensayada.
- **Fragmentos sin color.** El LoRA no ha cargado. El veredicto no depende de él.

## Qué no hay que decir

- Que el banco mide el acierto: es de demostración, no un conjunto de evaluación.
- Que la búsqueda híbrida o las preguntas mejoran los veredictos: no está demostrado.
- Que las etiquetas del test están revisadas a fondo: la revisión fue rápida, y el acuerdo, bajo (11 de 20).
