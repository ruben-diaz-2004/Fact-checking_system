"""
Programa de terminal.

    factcheck verifica "Thor is the son of Odin"
    factcheck busca "Who killed Baldr?"
    factcheck evalua reproduce
    factcheck --help

Los módulos se importan dentro de cada orden para que las que no usan modelos respondan al momento.
"""

import argparse
import json
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

from factcheck import __version__
from factcheck.archivos import FaltanDatos, escribe_jsonl, lee_jsonl
from factcheck.config import ErrorConfig, carga_config
from factcheck.llm import ClienteLLM, ErrorLLM

FUENTES = ["clasicos", "whe", "wikipedia", "youtube"]


# --- Usar el sistema ---------------------------------------------------------------

def verifica(config, args):
    from factcheck.verificacion import como_texto, crea_verificador, para_usuario
    datos = para_usuario(crea_verificador(config).verifica(args.afirmacion))
    print(json.dumps(datos, ensure_ascii=False, indent=2) if args.json else como_texto(datos))


def busca(config, args):
    from factcheck.recuperacion import Coleccion, crea_buscador
    coleccion = Coleccion.carga(config.rutas)
    filas = crea_buscador(config, coleccion).busca(args.consulta, config.verificacion.candidatos)
    for n, f in enumerate(coleccion.elige(filas, args.n, config.verificacion.max_por_documento), 1):
        print(f"[{n}] {f['titulo']} ({f['fuente']}) {f['chunk_id']}\n    {' '.join(f['texto'].split()[:40])}…")


def api(config, args):
    import uvicorn
    from factcheck.interfaz.api import crea_app
    from factcheck.verificacion import crea_verificador
    print("Cargando el corpus y los modelos...")
    uvicorn.run(crea_app(crea_verificador(config)), host=args.host, port=args.puerto)


def mapa(config, args):
    import os
    # Los modelos ya están en el disco: así no se consulta Hugging Face al cargarlos. Antes de importar nada suyo
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    if config.recuperacion.metodo != "hibrida" or config.verificacion.preguntas:
        raise ErrorConfig("El mapa enseña el sistema final: búsqueda híbrida y sin preguntas generadas.")
    import uvicorn
    from factcheck.interfaz.api import crea_app
    from factcheck.interfaz.mapa import crea_mapa
    from factcheck.verificacion import crea_verificador
    print("Cargando el corpus y los modelos...", flush=True)
    verificador = crea_verificador(config)
    app = crea_app(verificador, crea_mapa(config, verificador))
    print(f"\n  Mapa de pruebas listo: http://{args.host}:{args.puerto}\n  Para cerrarlo, Ctrl+C\n", flush=True)
    uvicorn.run(app, host=args.host, port=args.puerto, log_level="warning")


# --- Construir el corpus -----------------------------------------------------------

def corpus_descarga(config, args):
    if args.fuente == "wikipedia":
        from factcheck.corpus import wikipedia_descarga
        if not args.contacto:
            raise ErrorConfig("Wikipedia pide un contacto a los programas que la descargan: usa --contacto")
        wikipedia_descarga.descarga(config.rutas, args.contacto, args.rehacer_lista)
    elif args.fuente == "youtube":
        from factcheck.corpus import youtube
        if args.rehacer_lista:
            from factcheck.corpus import youtube_lista
            youtube_lista.lista(config.rutas)
        else:
            youtube.descarga(config.rutas)
    elif args.fuente == "whe":
        from factcheck.corpus import whe
        if args.rehacer_lista:
            whe.actualiza_lista(config.rutas)
        whe.descarga(config.rutas)
    else:
        from factcheck.corpus import clasicos
        clasicos.descarga(config.rutas)


def corpus_procesa(config, args):
    from factcheck.corpus import clasicos, whe, wikipedia_limpieza, youtube
    modulos = {"clasicos": clasicos, "whe": whe, "wikipedia": wikipedia_limpieza, "youtube": youtube}
    for fuente in args.fuente or FUENTES:
        modulos[fuente].procesa(config.rutas)


def corpus_filtra_wikipedia(config, args):
    from factcheck.corpus import wikipedia_filtro
    if args.clasifica:
        wikipedia_filtro.clasifica(config.rutas, _cliente(config), args.hilos)
    wikipedia_filtro.decide(config.rutas)


def corpus_construye(config, args):
    from factcheck.corpus import construir
    construir.construye(config.rutas)


def corpus_tokens(config, args):
    from factcheck.corpus import preprocesado
    preprocesado.crea_tokens(config.rutas, args.procesos)


def corpus_manifiesto(config, args):
    from factcheck.corpus import construir
    construir.crea_manifiesto(config.rutas)


def corpus_comprueba(config, args):
    from factcheck.corpus import construir
    diferencias = construir.compara_manifiesto(config.rutas)
    if not any(diferencias.values()):
        print("El corpus es el mismo con el que se midieron los resultados.")
        return 0
    for tipo, ids in diferencias.items():
        print(f"{tipo}: {len(ids)} {ids[:5]}")
    return 1


def indexa(config, args):
    from factcheck.recuperacion import densa
    if args.modelo not in config.embeddings:
        raise ErrorConfig(f"'{args.modelo}' no está en la sección 'embeddings': {sorted(config.embeddings)}")
    densa.indexa(config, args.modelo, args.lote)


# --- Evaluar -----------------------------------------------------------------------

def evalua_reproduce(config, args):
    from factcheck.evaluacion import reproduce
    tablas = reproduce.ejecuta(config, con_recuperacion=not args.sin_corpus)
    distintos = 0
    for titulo, filas in tablas:
        print(f"\n{titulo}")
        for metrica, publicado, nuevo, iguales in filas:
            distintos += not iguales
            print(f"  {metrica:32s} {publicado:>22s} {nuevo:>22s}  {'igual' if iguales else 'DISTINTO'}")
    print(f"\n{sum(len(f) for _, f in tablas)} métricas, {distintos} distintas de lo publicado")
    if args.guarda:
        if args.sin_corpus:
            raise ErrorConfig("--guarda necesita también la recuperación: quita --sin-corpus")
        salida = config.rutas.raiz / "docs" / "resultados.md"
        salida.write_text(reproduce.como_markdown(tablas), encoding="utf-8")
        print(f"Tabla guardada en {salida}")
    return 1 if distintos else 0


def evalua_recuperacion(config, args):
    from factcheck.evaluacion import recuperacion as ev
    from factcheck.recuperacion import Coleccion, crea_buscador
    coleccion = Coleccion.carga(config.rutas)
    queries = ev.carga_queries(config.rutas, args.equivalentes)
    medias = ev.medias(ev.por_query(ev.rankings(crea_buscador(config, coleccion), coleccion, queries), queries))
    print(f"{config.recuperacion.metodo}, {len(queries)} queries")
    for metrica, valor in medias.items():
        print(f"  {metrica:12s} {valor:.3f}")


def evalua_generacion(config, args):
    from factcheck.evaluacion import generacion
    from factcheck.verificacion import crea_verificador
    afirmaciones = generacion.carga_afirmaciones(config.rutas, args.afirmaciones)
    registros, fallidas = generacion.ejecuta(crea_verificador(config), afirmaciones)
    if fallidas:
        print(f"El servidor no ha contestado a {len(fallidas)} afirmaciones: repite la orden para completarlas.")
        return 1
    escribe_jsonl(registros, config.rutas.processed / "respuestas" / f"{args.nombre}.jsonl")
    publicables = [generacion.sin_texto(r) for r in registros]
    escribe_jsonl(publicables, config.rutas.resultados / f"{args.nombre}.jsonl")
    for metrica, (media, inf, sup) in generacion.resumen(publicables, afirmaciones).items():
        print(f"  {metrica:30s} {media:.3f}" + (f" [{inf:.3f}; {sup:.3f}]" if inf is not None else ""))
    return 0


def evalua_compara(config, args):
    from factcheck.evaluacion import comparacion, generacion
    afirmaciones = generacion.carga_afirmaciones(config.rutas, args.afirmaciones)
    sistemas = {n: lee_jsonl(config.rutas.resultados / f"{n}.jsonl", f"factcheck evalua generacion --nombre {n}")
                for n in args.nombres}
    print(comparacion.tabla(sistemas, afirmaciones))


def evalua_test(config, args):
    from factcheck.evaluacion import generacion, informe_test
    def resultados(prefijo):
        return {n: lee_jsonl(config.rutas.resultados / f"{prefijo}{n}.jsonl") for n in informe_test.SISTEMAS}
    print(informe_test.informe(resultados("test_"), resultados(""), generacion.carga_afirmaciones(config.rutas, "afirmaciones_test.jsonl"),
                               generacion.carga_afirmaciones(config.rutas)))


def evalua_juez(config, args):
    from tqdm import tqdm
    from factcheck.evaluacion import conjuntos, generacion, juez
    from factcheck.recuperacion import Coleccion
    coleccion, llm = Coleccion.carga(config.rutas), _cliente(config)
    textos = {a["aid"]: a["afirmacion"] for a in generacion.carga_afirmaciones(config.rutas, args.afirmaciones)}
    registros = lee_jsonl(config.rutas.processed / "respuestas" / f"{args.nombre}.jsonl", "factcheck evalua generacion")
    juicios = [juez.juzga(r, textos[r["aid"]], coleccion, llm) for r in tqdm(registros, desc="juez")
               if r["veredicto"] in juez.VEREDICTO_EN]
    escribe_jsonl(juicios, config.rutas.resultados / f"{args.nombre}_juez.jsonl")
    for medida in ("fiel", "relevante"):
        print(f"  {medida:10s} {juez.resumen(juicios, [])[medida][0]:.3f}")


def conjuntos_crea(config, args):
    from factcheck.evaluacion import conjuntos
    conjuntos.crea(config.rutas)


def conjuntos_propone(config, args):
    from factcheck.evaluacion import candidatas
    fragmentos = lee_jsonl(config.rutas.fragmentos, "factcheck corpus construye")
    queries = lee_jsonl(config.rutas.datos / "queries.jsonl")
    if args.tipo == "queries":
        usados = {d for q in queries for d in q["relevant_ids"]}
        propuestas = candidatas.propone_queries(fragmentos, _cliente(config), usados, args.semilla)
    else:
        propuestas = candidatas.propone_afirmaciones(queries, fragmentos, _cliente(config))
    salida = config.rutas.processed / f"propuestas_{args.tipo}.jsonl"
    escribe_jsonl(propuestas, salida)
    print(f"{len(propuestas)} {args.tipo} en {salida}: hay que revisarlas a mano")


def conjuntos_test_candidatas(config, args):
    from factcheck.evaluacion import generacion, propuestas_test, wikidata
    from factcheck.recuperacion import Coleccion, crea_buscador
    salida, relaciones = config.rutas.processed / "test_candidatas.jsonl", config.rutas.processed / "wikidata.json"
    previas = []
    if salida.exists():
        if not args.solo:
            raise ValueError(f"Ya existe {salida}. Si la revisión ha empezado, no hay que volver a generarlas.")
        previas = [c for c in lee_jsonl(salida) if c["etiqueta"] != args.solo]
    if not relaciones.exists():
        wikidata.descarga(config.rutas)
    entidades = json.loads(relaciones.read_text(encoding="utf-8"))
    coleccion = Coleccion.carga(config.rutas)
    buscadores = crea_buscador(config, coleccion).buscadores        # BM25 y e5 por separado
    generador = propuestas_test.Generador(
        coleccion, buscadores, _cliente(config), propuestas_test.parecido_e5(buscadores[1].modelo),
        generacion.carga_afirmaciones(config.rutas), lee_jsonl(config.rutas.datos / "queries.jsonl"),
        wikidata.nombres_en_espanol(entidades), wikidata.generos(entidades), args.semilla)
    casos = wikidata.contradicciones(entidades, wikidata.Frases(coleccion.fragmentos))
    print(f"{len(casos)} contradicciones entre documentos")
    escribe_jsonl(generador.genera(casos, args.por_grupo, previas), salida)
    print(f"Candidatas en {salida}. Descartadas por las reglas:")
    for motivo, n in generador.descartes.most_common():
        print(f"  {motivo}: {n}")


def _candidatas_test(config):
    return lee_jsonl(config.rutas.processed / "test_candidatas.jsonl", "factcheck conjuntos test-candidatas")


def conjuntos_test_lotes(config, args):
    from factcheck.evaluacion import generacion, revisores
    from factcheck.recuperacion import Coleccion, crea_buscador
    coleccion, carpeta = Coleccion.carga(config.rutas), config.rutas.processed / "revisores"
    controles = revisores.elige_controles(generacion.carga_afirmaciones(config.rutas))
    clave = revisores.crea_lotes(_candidatas_test(config), controles, coleccion, crea_buscador(config, coleccion).buscadores,
                                 carpeta)
    print(f"{len(clave)} afirmaciones ({len(controles)} son controles) en {revisores.N_LOTES} lotes por revisor: {carpeta}")


def conjuntos_test_hoja(config, args):
    from factcheck.evaluacion import revision_test, revisores
    from factcheck.recuperacion import Coleccion
    candidatas = _candidatas_test(config)
    clave, votos, acierto = revisores.lee_votos(config.rutas.processed / "revisores")
    for revisor, (bien, total) in acierto.items():
        print(f"  {revisor}: acierta {bien} de {total} controles")
    motivos = revisores.reparte(candidatas, votos)
    print("  " + ", ".join(f"{n} {m}" for m, n in Counter(motivos.values()).items()))
    revision_test.crea_hoja(candidatas, motivos, clave, Coleccion.carga(config.rutas), Path(args.hoja))
    print(f"{args.hoja}: {len(motivos)} afirmaciones por revisar")


def conjuntos_test_construye(config, args):
    from factcheck.evaluacion import generacion, revision_test, revisores
    from factcheck.recuperacion import Coleccion
    salida = config.rutas.datos / "afirmaciones_test.jsonl"
    if salida.exists() and not args.rehacer:
        raise ValueError(f"{salida} ya está cerrado. Para cambiarlo a propósito, usa --rehacer.")
    candidatas = _candidatas_test(config)
    clave, votos, acierto = revisores.lee_votos(config.rutas.processed / "revisores")
    motivos = revisores.reparte(candidatas, votos)
    filas = revision_test.lee_hoja(Path(args.hoja))
    aprobadas, errores = revision_test.valida(filas, candidatas, motivos, votos, clave, Coleccion.carga(config.rutas),
                                              generacion.carga_afirmaciones(config.rutas))
    if errores:
        print(f"{len(errores)} errores que hay que arreglar en la hoja:")
        for e in errores:
            print(f"  {e}")
        return 1
    resumen = revision_test.acuerdo(filas, motivos, votos, clave)
    resumen["controles"] = {r: {"aciertos": bien, "total": total} for r, (bien, total) in acierto.items()}
    ruta = config.rutas.resultados / "acuerdo_test.json"
    ruta.write_text(json.dumps(resumen, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    m = resumen["muestra"]
    print(f"Acuerdo entre la persona y los tres revisores en la muestra: {m['iguales']} de {m['total']} "
          f"({m['acuerdo']:.0%}, IC 95 % [{m['ic95'][0]:.0%}; {m['ic95'][1]:.0%}]). Guardado en {ruta}")
    print(f"Fuera por desacuerdo entre la persona y la mayoría: {resumen['excluidas_por_desacuerdo']}")
    print(f"{len(aprobadas)} aprobadas de {len(candidatas)}:")
    for (etiqueta, idioma), n in sorted(revision_test.recuento(aprobadas).items()):
        print(f"  {etiqueta:16s} {idioma}: {n}")
    elegidas, faltan = revision_test.elige(aprobadas, args.por_grupo)
    if faltan:
        print("\nFaltan afirmaciones para el reparto pedido:")
        for (etiqueta, idioma), n in faltan.items():
            print(f"  {etiqueta} en {idioma}: {n}")
        print("Usa un --por-grupo menor.")
        return 1
    escribe_jsonl(elegidas, salida)
    print(f"\nTest final: {len(elegidas)} afirmaciones en {salida}")
    return 0


# --- Clasificador de postura (LoRA) --------------------------------------------------

def postura_datos(config, args):
    from factcheck.postura import prepara
    if args.generados:
        prepara.generados(config, _cliente(config), args.hilos)
    else:
        prepara.conjuntos(config.rutas)


def postura_votos(config, args):
    from factcheck.postura import prepara, reales
    pares, resumen = reales.junta_votos(prepara.trabajo(config.rutas) / "revisores")
    reales.guarda(pares, prepara.carpeta(config.rutas) / "reales.jsonl")
    texto = json.dumps(resumen, ensure_ascii=False, indent=2)
    (prepara.carpeta(config.rutas) / "acuerdo_revisores.json").write_text(texto + "\n", encoding="utf-8")
    print(texto)


def postura_entrena(config, args):
    from factcheck.postura import entrena
    entrena.entrena(config.rutas, args.base, args.nombre, args.solo_afirmacion, args.pasos)


def postura_evalua(config, args):
    from factcheck.postura import evalua
    evalua.ejecuta(config, _cliente(config), args.sistema, args.conjuntos)


def postura_tiempos(config, args):
    from factcheck.postura import evalua
    evalua.tiempos(config, args.sistema)


def postura_todo(config, args):
    from factcheck.postura import todo
    return todo.ejecuta(config.rutas)


def postura_informe(config, args):
    from factcheck.postura import evalua
    print(evalua.informe(config.rutas))


# --- Órdenes -----------------------------------------------------------------------

def _cliente(config):
    return ClienteLLM(config.llm, config.rutas.raiz, config.rutas.cache_llm)


def crea_parser():
    parser = argparse.ArgumentParser(prog="factcheck", description="Fact-checking de mitología griega, romana y nórdica.")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--config", help="archivo de configuración (por defecto, configs/final.yaml)")
    ordenes = parser.add_subparsers(title="órdenes", required=True, metavar="ORDEN")

    def orden(grupo, nombre, funcion, ayuda):
        p = grupo.add_parser(nombre, help=ayuda, description=ayuda)
        p.set_defaults(funcion=funcion)
        return p

    def grupo(nombre, ayuda):
        return ordenes.add_parser(nombre, help=ayuda, description=ayuda).add_subparsers(required=True, metavar="ORDEN")

    p = orden(ordenes, "verifica", verifica, "comprueba una afirmación")
    p.add_argument("afirmacion")
    p.add_argument("--modelo", dest="modelo_llm", help="otro modelo del servidor (por defecto, el de la configuración)")
    p.add_argument("--json", action="store_true", help="respuesta en JSON, con los fragmentos enteros")

    p = orden(ordenes, "busca", busca, "muestra los fragmentos que encuentra una consulta, sin usar el LLM")
    p.add_argument("consulta")
    p.add_argument("-n", type=int, default=5, help="cuántos fragmentos (por defecto, 5)")

    for nombre, funcion, ayuda in (("api", api, "arranca la API HTTP"),
                                   ("mapa", mapa, "arranca el mapa de pruebas, la pantalla de demostración (necesita GPU)")):
        p = orden(ordenes, nombre, funcion, ayuda)
        p.add_argument("--host", default="127.0.0.1")
        p.add_argument("--puerto", type=int, default=8000)

    p = orden(ordenes, "indexa", indexa, "calcula los embeddings y los guarda en Chroma")
    p.add_argument("--modelo", default="e5", help="modelo de la sección 'embeddings' (por defecto, e5)")
    p.add_argument("--lote", type=int, default=64)

    corpus = grupo("corpus", "descarga y construye el corpus")
    p = orden(corpus, "descarga", corpus_descarga, "descarga una fuente (se puede interrumpir y seguir)")
    p.add_argument("fuente", choices=FUENTES)
    p.add_argument("--contacto", help="correo o web de contacto que pide Wikipedia")
    p.add_argument("--rehacer-lista", action="store_true", help="vuelve a buscar qué páginas o vídeos hay")
    p = orden(corpus, "filtra-wikipedia", corpus_filtra_wikipedia, "decide qué artículos quedan fuera de tema")
    p.add_argument("--clasifica", action="store_true", help="pregunta antes al LLM por los artículos sin clasificar")
    p.add_argument("--hilos", type=int, default=4)
    p = orden(corpus, "procesa", corpus_procesa, "limpia lo descargado (todas las fuentes si no se indica ninguna)")
    p.add_argument("fuente", nargs="*", help=", ".join(FUENTES))
    orden(corpus, "construye", corpus_construye, "junta las fuentes y las trocea")
    p = orden(corpus, "tokens", corpus_tokens, "preprocesa los fragmentos con spaCy para BM25")
    p.add_argument("--procesos", type=int, default=2)
    orden(corpus, "comprueba", corpus_comprueba, "compara el corpus con el de los resultados publicados")
    orden(corpus, "manifiesto", corpus_manifiesto, "guarda las huellas del corpus actual (cambia la referencia)")

    evalua = grupo("evalua", "mide la recuperación y los veredictos")
    p = orden(evalua, "reproduce", evalua_reproduce, "compara con los resultados publicados, sin llamar al LLM")
    p.add_argument("--sin-corpus", action="store_true", help="solo generación y juez: no necesita el corpus")
    p.add_argument("--guarda", action="store_true", help="escribe la tabla en docs/resultados.md")
    p = orden(evalua, "recuperacion", evalua_recuperacion, "mide el buscador de la configuración")
    p.add_argument("--equivalentes", action="store_true", help="cuenta también los documentos equivalentes")
    for nombre, funcion, ayuda in (("generacion", evalua_generacion, "pasa las afirmaciones por el sistema (usa el LLM)"),
                                   ("juez", evalua_juez, "juzga las explicaciones con otro LLM")):
        p = orden(evalua, nombre, funcion, ayuda)
        p.add_argument("--nombre", default="final", help="nombre de los archivos de resultados")
        p.add_argument("--afirmaciones", default="afirmaciones.jsonl", help="archivo de data/ con las afirmaciones")
        if nombre == "generacion":
            p.add_argument("--modelo", dest="modelo_llm", help="otro modelo del servidor")

    p = orden(evalua, "compara", evalua_compara, "compara sistemas ya evaluados (el primero es la referencia)")
    p.add_argument("nombres", nargs="+", help="nombres de archivos de data/resultados/, sin .jsonl")
    p.add_argument("--afirmaciones", default="afirmaciones.jsonl", help="archivo de data/ con las afirmaciones")

    orden(evalua, "test", evalua_test, "tablas del resultado final con el test, sin llamar al LLM")

    conjuntos = grupo("conjuntos", "conjuntos de evaluación")
    orden(conjuntos, "crea", conjuntos_crea, "crea queries.jsonl y afirmaciones.jsonl desde las revisiones a mano")
    p = orden(conjuntos, "propone", conjuntos_propone, "propone candidatas con un LLM, para revisarlas a mano")
    p.add_argument("tipo", choices=["queries", "afirmaciones"])
    p.add_argument("--semilla", type=int, default=0)
    p = orden(conjuntos, "test-candidatas", conjuntos_test_candidatas, "genera las candidatas del test con gemma3:4b")
    p.add_argument("--por-grupo", type=int, default=15, help="de cada etiqueta e idioma (por defecto, 15: 120 en total)")
    p.add_argument("--semilla", type=int, default=0)
    p.add_argument("--solo", choices=["verdadero", "falso", "depende", "sin_informacion"],
                   help="rehace solo esta etiqueta; únicamente antes de empezar la revisión")
    orden(conjuntos, "test-lotes", conjuntos_test_lotes, "prepara lo que leen a ciegas los tres revisores automáticos")
    p = orden(conjuntos, "test-hoja", conjuntos_test_hoja, "crea la hoja con las candidatas que revisa una persona")
    p.add_argument("hoja", help="archivo .xlsx que se crea")
    p = orden(conjuntos, "test-construye", conjuntos_test_construye,
              "valida la hoja revisada, calcula el acuerdo en la muestra y crea el test final")
    p.add_argument("hoja", help="la hoja revisada, .xlsx o .csv")
    p.add_argument("--por-grupo", type=int, default=9, help="de cada etiqueta e idioma (por defecto, 9: 72 en total)")
    p.add_argument("--rehacer", action="store_true", help="sustituye un test ya cerrado")

    postura = grupo("postura", "clasificador de postura: ¿el fragmento apoya, contradice o no dice nada?")
    p = orden(postura, "datos", postura_datos, "aparta el test y crea los pares automáticos y los lotes de los revisores")
    p.add_argument("--generados", action="store_true", help="solo los pares de entrenamiento que escribe un LLM")
    p.add_argument("--hilos", type=int, default=4)
    orden(postura, "votos", postura_votos, "junta los votos de los tres revisores automáticos")
    p = orden(postura, "entrena", postura_entrena, "entrena el adaptador LoRA (necesita GPU y requirements-lora.txt)")
    p.add_argument("nombre", help="nombre del adaptador: data/processed/postura/<nombre>")
    p.add_argument("--base", default="Qwen/Qwen3-1.7B")
    p.add_argument("--solo-afirmacion", action="store_true", help="control: entrena sin ver el fragmento")
    p.add_argument("--pasos", type=int, help="para antes: sirve para probar si cabe en memoria")
    for nombre, funcion, ayuda in (("evalua", postura_evalua, "clasifica los conjuntos con un sistema"),
                                   ("tiempos", postura_tiempos, "mide los segundos por par y por cinco fragmentos")):
        p = orden(postura, nombre, funcion, ayuda)
        p.add_argument("sistema", help="uno de evalua.SISTEMAS")
        if nombre == "evalua":
            p.add_argument("conjuntos", nargs="+", help="desarrollo, test, reales, vitaminc_desarrollo, vitaminc_test")
    orden(postura, "todo", postura_todo, "todos los pasos que falten, desde los votos hasta el informe (se puede reanudar)")
    orden(postura, "informe", postura_informe, "tablas de resultados, sin llamar a ningún modelo")
    return parser


def main(argumentos=None):
    parser = crea_parser()
    args = parser.parse_args(argumentos)
    sobran = set(args.fuente or []) - set(FUENTES) if args.funcion is corpus_procesa else set()
    if sobran:
        parser.error(f"fuentes desconocidas: {sorted(sobran)}. Opciones: {FUENTES}")
    try:
        config = carga_config(args.config)
        if getattr(args, "modelo_llm", None):
            config = replace(config, verificacion=replace(config.verificacion, modelo=args.modelo_llm))
        return args.funcion(config, args) or 0
    except (ErrorConfig, ErrorLLM, FaltanDatos, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrumpido.", file=sys.stderr)
        return 130
