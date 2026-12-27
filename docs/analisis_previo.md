# Análisis previo: fallos, autoría, LoRA y claves

27 de diciembre de 2026. Es solo investigación: no se ha cambiado el sistema ni se ha entrenado nada.

**En corto**

- El sistema falla 50 de las 250 afirmaciones de ajuste. El fallo más común no es buscar mal, sino **encontrar la frase
  correcta y no ver que un detalle no coincide** (17). Después, no encontrar el documento (13, 9 de ellas en español).
- **«¿Según quién?» no se puede hacer hoy con los metadatos.** Solo el 17 % de los fragmentos (los textos clásicos) guarda el
  autor antiguo. En Wikipedia el autor guardado es «Wikipedia», aunque el texto a menudo lo nombra.
- **LoRA:** se puede entrenar con datos automáticos y evaluar con las 250 ya revisadas, **sin etiquetar nada nuevo**. Entre
  100 y 150 pares a mano lo harían bastante más creíble.
- **Claves:** no hay ningún archivo de claves por su nombre en el historial. **El contenido no se ha podido revisar.**

## 1. Fallos del sistema híbrido

Configuración `final`, con la pasada guardada en `data/resultados/final.jsonl`: 200 aciertos de 250. Las causas salen de leer
los 50 fallos uno a uno. Es **una sola lectura, hecha por el asistente**: son orientativas, y algún caso admite otra causa. Entre dos pasadas
del mismo sistema cambian de 7 a 13 veredictos, así que tampoco hay que leer las cifras al detalle.

| Causa principal | Fallos | De ellos, en español |
|---|---|---|
| **Lee la frase correcta y pasa por alto el detalle cambiado** | 17 | 5 |
| **La búsqueda no trae el documento necesario** | 13 | 9 |
| Da un veredicto sin prueba suficiente (la respuesta era «sin información») | 9 | 2 |
| Otras lecturas equivocadas | 4 | 1 |
| La regla de la prueba tapa un acierto | 3 | 1 |
| Versiones distintas del mito, o etiqueta discutible | 2 | 1 |
| Respuesta no válida del LLM | 2 | 0 |
| **Total** | **50** | **19** |

### Pasa por alto el detalle cambiado (17)

Casi siempre copia bien la frase que desmiente la afirmación y aun así responde «verdadero».

| Afirmación (falsa) | Lo que copió como prueba |
|---|---|
| a002: Opus era hijo de **Poseidón** | «Opus I, king of the Epeians and son of **Zeus**» |
| a084_es: Pirro, un mortal de **Arcadia** | «Pyrrhus was a mortal man from **Phrygia**» |
| a104: dedicar el caballo de madera a **Apolo** | «they ought to dedicate it to **Athena**» |
| a146: Hécate es *Propolos*, la que **trae la luz** | «the goddess who **guides** - Propolos» |

En a104 y en a046_es la propia explicación dice que el dato no coincide, y el veredicto es «verdadero». El modelo da por buena la
afirmación si la mayor parte encaja. **Es justo lo que mediría y podría corregir un clasificador de postura.**

### La búsqueda no lo encuentra (13)

| | Inglés | Español |
|---|---|---|
| Verdaderas y falsas en que llega el documento de origen | 142 de 164 | 26 de 40 |
| Acierto si llega | 128 de 142 | 21 de 26 |
| Acierto si no llega | 13 de 22 | 2 de 14 |

- **El español es el problema principal.** Con las mismas 40 afirmaciones en los dos idiomas, el documento llega en 34 en inglés y
  en 26 en español. De las 50 parejas, 13 se aciertan en inglés y no en español, y solo 1 al revés.
- En español aparecen páginas que no vienen al caso. En «La copa de Lyon está decorada con un águila…» (a079_es) sale *Dido* y no
  *Lyon cup*.
- **Homónimos:** en «The poet Lycophron was born in Euboea» (a011) encuentra a otro Licofrón, nacido en Citera.
- De esos 13 fallos, `preguntas_guia` acierta 11. Es una pista a favor de reformular o traducir la consulta, no una prueba:
  esa variante estropea otras.

### El resto

- **Veredicto sin prueba (9).** Usa una frase cercana como si bastara. a173, sobre Rávana, se da por verdadera con una frase que
  solo dice que Lanka es su capital. En a208 y a202 convierte «no se menciona» en «falso», justo lo que el prompt prohíbe.
- **La regla de la prueba (3).** Si el LLM no copia una frase, el veredicto pasa a «sin información». Aquí actuó 3 veces (a026, a038
  y a130_es) y **las 3 taparon un «falso» correcto**. En a026 la explicación contaba que Ulises escapó bajo las ovejas. Son muy
  pocos casos para quitarla: también puede proteger en otros.
- **Otras lecturas (4).** Una es de traducción: «Palante» no se reconoce como «Pallas» (a139_es). Otra viene de los subtítulos automáticos de
  YouTube, que escriben mal *ljóðaháttr* (a149).
- **Versiones distintas (2).** Las fuentes cuentan de varias formas la muerte de Androgeo (a129_es y a130). La etiqueta única no lo
  recoge.
- **Respuesta no válida (2).** a067 y a174. No se reintenta.

### «Depende» y el test: solo descripción

Nada de este apartado se ha usado para proponer mejoras. En las 250 de ajuste no hay ninguna «depende», así que **ahí no se puede medir**.
En el test (36 con las otras tres etiquetas) hay 7 fallos: 2 verdaderas y 2 falsas acaban en «sin información», 1 falsa en «verdadero» y 2
«sin información» en «falso». El documento de origen llega en 19 de las 24 verdaderas y falsas. En las 12 de «depende» elige una versión en 9, sin avisar de la otra: no tiene esa
respuesta entre sus opciones.

### Qué convendría probar, por este orden

Se decide solo con las 250 de ajuste, y habría que medir cada cambio por separado:

1. **Comparar el detalle:** clasificar cada fragmento (apoya, contradice, no dice nada) antes de dar el veredicto. Ataca los 17 y
   parte de los 9, y permite responder «depende».
2. **Traducir la afirmación al inglés para buscar.** Ataca 9 de los 13.
3. **Arreglos pequeños:** reintentar si la respuesta no es válida, o si dice «falso» sin copiar la prueba. Hasta 5 casos.

## 2. ¿Guarda cada fragmento el autor y la obra?

**No como hace falta.** Los 19.792 fragmentos tienen `autor`, pero solo es el autor antiguo en los textos clásicos. La `obra` está en
el documento (`corpus.jsonl`) y no se copia al fragmento; se puede unir por `doc_id`.

| Fuente | Fragmentos | Qué hay en `autor` | ¿Sirve para «¿Según quién?»? |
|---|---|---|---|
| Clásicos | 3.383 (17 %) | Homero, Ovidio, Apolodoro, Hesíodo… | **Sí**, salvo Bulfinch (29 de 365 documentos), que es del siglo XIX |
| Wikipedia | 12.723 (64 %) | «Wikipedia» | No |
| YouTube | 2.258 (11 %) | El canal | No |
| World History Encyclopedia | 1.428 (7 %) | Quien escribe el artículo | No |

Dos matices en los clásicos: en Hesíodo, los himnos y el Ciclo épico, `obra` es el tomo entero y la obra concreta está en el título. Y en
las Eddas el autor es el nombre de la colección.

**El texto suele decirlo.** Buscando unos 55 autores y 25 obras antiguas por su nombre:

| | Fragmentos que nombran alguno | Frases de parentesco o muerte con el autor en la misma frase |
|---|---|---|
| Wikipedia | 58 % | 14 % |
| World History Encyclopedia | 52 % | 7 % |
| YouTube | 22 % | 8 % |

En las 250 de ajuste, 678 de los 1.250 fragmentos recuperados (54 %) son de un texto antiguo o nombran a un autor. Que lo nombren **no
significa que ese autor diga el dato**. En una muestra de 30 frases con autor, la mayoría sí lo atribuyen («According to Hesiod, Horkos was
the son of Eris»), pero otras solo lo mencionan de paso.

**Lo que de verdad importa son los choques.** En las 75 contradicciones que conocemos:

| Autor antiguo conocido en… | Casos |
|---|---|
| Las dos versiones, en la propia frase o por ser un texto clásico | **16 (21 %)** |
| Las dos, contando que lo nombre otra frase del fragmento (menos fiable) | 43 (57 %) |

### Cómo conseguirlo

| Opción | Qué da | Coste | Riesgo |
|---|---|---|---|
| **A. Copiar `obra` y `titulo` y marcar los clásicos** | Autor seguro en el 17 % | Muy bajo | Ninguno; no cambia textos ni índices |
| **B. Detectar el autor en la frase citada**, con una lista de nombres | Los casos claros de Wikipedia | Bajo | Mención de paso tomada por atribución |
| **C. Recuperar las citas de Wikipedia** | Referencias como «Hesiod, *Theogony* 453», junto a cada dato | Medio | Se perdieron al descargar en texto plano. Guardamos la revisión exacta, así que se pueden pedir las mismas páginas, pero hay que casar cada cita con su frase |
| **D. Pedir al LLM «¿quién lo cuenta?»** y comprobar que el nombre está en el texto | Más cobertura que B | Medio | El LLM puede atribuir mal |

**Recomendación:** A y B, y D solo para lo que falte. Cuando no se sepa, la vista debe decir **«Wikipedia, sin fuente antigua
identificada»**, nunca inventar un autor. C solo si sobra tiempo. Con A y B, la vista funcionará bien en pocos casos: conviene elegir
los ejemplos de la presentación entre los 16.

## 3. LoRA: ¿el fragmento apoya, contradice o no dice nada?

Entrada: una afirmación y un fragmento. Salida: una de las tres posturas. Se compara con `qwen3:8b` por prompting, **con los mismos pares**.

### De dónde sacar los ejemplos

| Fuente | Cantidad | Uso | Problema |
|---|---|---|---|
| **Wikidata + frases del corpus** | 975 relaciones (707 personajes) sin tocar personajes ni documentos del test ni del ajuste | **Entrenar.** Apoya: la relación. Contradice: el nombre cambiado. No dice nada: otro fragmento del mismo personaje | Solo parentesco y muertes, y frases muy parecidas. Unas 29 de 30 son correctas |
| **Afirmaciones generadas con un LLM** desde otros fragmentos | Las que se quieran | **Entrenar.** Dan variedad: lugares, hechos, epítetos | Etiquetas con errores; hay que filtrarlas |
| **VitaminC**, pares de Wikipedia que se diferencian en un detalle | Más de 400.000 | **Preentrenar.** Es casi nuestro fallo principal | En inglés y de temas generales. No he podido confirmar su licencia ni sus etiquetas exactas |
| **Las 250 de ajuste** | 102 apoyan y 102 contradicen, con su fragmento, más 46 «sin información» | **Evaluar**, sin entrenar con ellas | Ver abajo |

- **Al cambiar nombres** hay que comprobar que el nuevo no sea otra versión válida: 211 personajes tienen dos o más padres en Wikidata.
- **Separar por personaje y documento**, no por pares. Si no, el modelo se evaluaría con lo que ya ha visto.
- **Control obligatorio:** un modelo que vea solo la afirmación, sin el fragmento. Si acierta mucho, es que los datos tienen trampa.
- Las 120 candidatas del test, sus personajes y sus documentos quedan **fuera del entrenamiento**.

### Qué modelo cabe

La GPU es una RTX 4050 de portátil con **6 GB**, y ahora mismo Windows ocupa 1,8. Los fragmentos tienen como mucho 392 palabras, así que
bastan unos 700 *tokens*. Las cifras de memoria son estimaciones de guías de terceros, **no las hemos medido**.

| Modelo | ¿Cabe? | A favor | En contra |
|---|---|---|---|
| **Qwen3-1.7B, QLoRA de 4 bits** | Sí, según las guías: 4-6 GB | LoRA «de verdad», misma familia que qwen3:8b, multilingüe | Hay que cerrar programas y usar lotes pequeños |
| Qwen3-0.6B | De sobra | Rápido, para probar el proceso | Seguramente flojo |
| Qwen3-4B, QLoRA | Muy justo: piden 8-10 GB | Mejor lectura | Riesgo alto de quedarse sin memoria |
| **mDeBERTa-v3-base ya entrenado en inferencia** | De sobra | Ya sabe distinguir las tres posturas, ajustado con unos 27 idiomas, licencia MIT | No es un LLM; el LoRA aporta menos |

**Recomendación:** Qwen3-1.7B con QLoRA como modelo principal y mDeBERTa **sin ajustar** como segunda referencia. Así se responde a la
pregunta interesante: si un modelo pequeño y ajustado gana a uno grande con prompt y a uno ya entrenado. Primero, una prueba corta de
memoria con 0.6B y 1.7B. Si no cabe, se puede entrenar en Colab. Habría que instalar `peft` y `bitsandbytes`, y descargar los modelos.

### Cuánto tendría que etiquetar Santi

Se supone un minuto por par; es una estimación, no una medida.

| Opción | Pares a mano | Tiempo | Qué se pierde |
|---|---|---|---|
| **0. Nada** | 0 | 0 | Se evalúa con las 250 de ajuste. Son pares fáciles: la afirmación sale de ese mismo fragmento. No dice qué pasa con los fragmentos que trae de verdad el buscador |
| **1. Muestra pequeña (recomendada)** | 100-150 | 2-2,5 h en total, o **unos 45 min cada uno entre los tres** | Solo se ven diferencias de 10 puntos o más |
| 2. Muestra media | 250 | Unas 4 h | Detecta unos 8 puntos |
| 3. Etiquetan modelos y una persona mira solo los desacuerdos | 40-60 | 1 h | Errores compartidos sin detectar. Ya nos pasó: 11 de 20 de acuerdo en el test |

Con la opción 1, los pares serían fragmentos **recuperados de verdad**, a ciegas. Si se reparten entre los tres, 30 pares comunes darían además
el acuerdo entre personas, que ahora no tenemos. Las diferencias detectables suponen que los modelos discrepan en 1 de cada 5 pares.

**Aviso para la opción 0:** el prompt y el modelo del sistema se eligieron con esas 250. Eso favorece a `qwen3:8b`, no al LoRA, así que si el LoRA gana, el
resultado es creíble. En «no dice nada» se usarían fragmentos recuperados para las 46 «sin información»; al menos una (a169) es
dudosa.

### Cómo medir honestamente una mejora posterior

El test ya se ha visto: sabemos en qué falla. Volver a usarlo como si fuera nuevo **no sería limpio**. Propuesta:

1. **Medir el componente aparte.** El resultado principal del LoRA es su acierto (F1 macro) clasificando pares que no se han usado para nada,
   frente a `qwen3:8b` y mDeBERTa.
2. **Apartar un test nuevo antes de entrenar.** Dos opciones:
   - **Automático, sin trabajo a mano:** 150 personajes de los 707, reservados antes de generar los datos. Solo mide parentesco y muertes, y
     tendrá en torno a un 3 % de etiquetas mal.
   - **Más completo:** unas 60 afirmaciones nuevas revisadas por el grupo.
3. **Las 36 candidatas aprobadas que no entraron en el test** no las ha visto ningún sistema. Sirven de apoyo, no como test: 17 falsas, 13 «sin
   información», 4 «depende» y solo 2 verdaderas, y sus etiquetas son igual de aproximadas.
4. **El test de 48, si se repite, se presenta como «segundo uso»**, al lado del original y nunca como resultado principal. El 0,806 publicado no se sustituye.
5. **Escribir el plan antes**, en un commit, y evaluar una sola vez, como se hizo con el test.
6. **Si el LoRA no gana, se cuenta igual.** Es un resultado válido, y el sistema se queda como está.

## 4. Claves en el historial de Git

**Revisión incompleta.** Se intentó leer el contenido de todo el historial con un script que solo informa del lugar, nunca del valor. La
protección del entorno del asistente lo bloqueó por tratarse de claves, y no se ha buscado otra forma de hacerlo.

| Comprobación | Resultado |
|---|---|
| Nombres de archivo en los 66 commits de todas las ramas, locales y remotas | 141 archivos distintos. **Ningún `.env`, certificado ni archivo de credenciales** |
| `.gitignore` | Excluye `.env` |
| Contenido de los archivos y de los mensajes de commit | **Sin revisar** |
| Salidas guardadas de los *notebooks* | **Sin revisar.** Es donde más fácil sería que se colara una clave |

**Para completarlo**, desde la carpeta del proyecto (no lo he probado; descarga la imagen de `gitleaks`):

```bash
docker run --rm -v "$PWD:/repo" zricethezav/gitleaks:latest git --redact --log-opts="--all" /repo
```

`--redact` oculta los valores. Si aparece algo, lo primero es **cambiar esa clave**, porque borrar el historial no la hace segura otra vez.

**Aparte:** `configs/final.yaml` tiene `verifica_certificado: false`, así que la clave de la UC3M se envía sin comprobar a qué servidor. Está
documentado y se debe al certificado del servidor, pero conviene usar el programa en redes de confianza.

## Fuentes consultadas

- VitaminC: [artículo](https://arxiv.org/abs/2103.08541v1) y [ficha](https://huggingface.co/datasets/tals/vitaminc/blob/main/README.md?code=true).
- Memoria para QLoRA con Qwen3: [guía de aithinkerlab](https://aithinkerlab.com/qwen3-qlora-local-fine-tuning-guide/).
- mDeBERTa: [ficha del modelo](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7).
- QLoRA: [documentación de PEFT](https://huggingface.co/docs/peft/en/developer_guides/quantization.md).
