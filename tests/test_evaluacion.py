import pytest
from conftest import LLMFalso, fragmento

from factcheck.archivos import lee_jsonl
from factcheck.evaluacion import candidatas, comparacion, conjuntos, generacion, juez, reproduce
from factcheck.evaluacion.metricas import f1, intervalo, metricas_ranking


def test_metricas_de_un_ranking():
    m = metricas_ranking(["a", "b", "c", "d", "e", "f"], {"f", "z"})
    assert (m["Recall@5"], m["Recall@10"], m["MRR@10"]) == (0, 1, 1 / 6)
    lejos = metricas_ranking([str(i) for i in range(20)], {"15"})
    assert (lejos["Recall@50"], lejos["MRR@10"]) == (1, 0)
    assert metricas_ranking([], {"a"})["Recall@100"] == 0


def test_f1_a_mano():
    # 1 acierto, 2 predichas y 1 real: precisión 1/2, recall 1
    assert f1(["v", "v", "f"], ["v", "f", "f"], "v") == pytest.approx(2 / 3)
    assert f1(["v"], ["v"], "f") == 0


def test_intervalo():
    media, inf, sup = intervalo([0, 1] * 50)
    assert media == 0.5 and 0.38 < inf < 0.5 < sup < 0.62
    assert intervalo([1, 1, 1]) == (1, 1, 1)


def test_resumen_de_generacion():
    afirmaciones = [{"aid": "1", "etiqueta": "verdadero", "idioma": "en", "relevant_ids": ["d"]},
                    {"aid": "2", "etiqueta": "falso", "idioma": "en", "relevant_ids": ["d"]},
                    {"aid": "3", "etiqueta": "sin_informacion", "idioma": "es", "relevant_ids": []}]
    comun = {"docs_recuperados": ["d"], "docs_citados": ["d"], "citas": [1], "prueba_literal": True,
             "explicacion": "It is.", "prueba": "x", "t_busqueda": 0, "t_llm": 1}
    registros = [{"aid": aid, "veredicto": v, **comun}
                 for aid, v in (("1", "verdadero"), ("2", None), ("3", "sin_informacion"))]
    publicables = [generacion.sin_texto(r) for r in registros]
    assert all("prueba" not in r and "explicacion" not in r for r in publicables)
    r = generacion.resumen(publicables, afirmaciones)
    assert r["Acierto global"][0] == pytest.approx(2 / 3)       # una respuesta rota cuenta como fallo
    assert r["F1 falso"][0] == 0 and r["Rechazo correcto"][0] == 1
    with pytest.raises(ValueError, match="Faltan 1"):
        generacion.resumen(publicables[:2], afirmaciones)


def test_los_conjuntos_salen_de_las_revisiones(config):
    datos = config.rutas.datos
    assert conjuntos.queries(datos) == lee_jsonl(datos / "queries.jsonl")
    assert conjuntos.afirmaciones(datos) == lee_jsonl(datos / "afirmaciones.jsonl")


def test_no_se_aceptan_filas_sin_revisar():
    with pytest.raises(ValueError, match="q1"):
        conjuntos.aprobadas([{"qid": "q1", "decision": "", "query_final": "x"}], "query_final")


def test_generacion_y_juez_reproducen_lo_publicado(config):
    distintas = [(titulo, fila) for titulo, filas in reproduce.ejecuta(config, con_recuperacion=False)
                 for fila in filas if not fila[-1]]
    assert distintas == []


def test_compara_detecta_un_cambio():
    assert not reproduce.compara({"MRR@10": 0.729}, {"MRR@10": 0.7284})[0][-1]
    assert not reproduce.compara({"x": [0.5, 0.4, 0.6]}, {"x": (0.5, 0.4, 0.61)})[0][-1]


def test_juez(coleccion):
    registro = {"aid": "1", "veredicto": "falso", "explicacion": "e", "citas": [2],
                "chunks_recuperados": ["thor_c01", "zeus_c01"]}
    llm = LLMFalso({"faithful": "yes", "relevant": "quizá"})
    assert juez.juzga(registro, "Zeus", coleccion, llm) == {"aid": "1", "fiel": True, "relevante": None}
    assert "Cronus" in llm.prompts[0] and "Jord" not in llm.prompts[0]


def test_propone_queries_no_repite_documento():
    fragmentos = [fragmento(f"d{i}_c{j:02d}", "Thor hammer", n_palabras=200) for i in range(4) for j in (1, 2)]
    llm = LLMFalso({"query": "Who has a hammer?", "on_topic": True})
    q = candidatas.propone_queries(fragmentos, llm, usados={"d0"}, por_fuente={"wikipedia": 10})
    assert sorted(c["relevant_ids"][0] for c in q) == ["d1", "d2", "d3"] and q[0]["solape"] == 1.0


def test_propone_afirmaciones():
    query = {"qid": "q1", "relevant_ids": ["d1"], "source_chunk": "d1_c01", "fuente": "wikipedia"}
    llm = LLMFalso({"true_claim": "T", "false_claim": "F", "claims": ["a", "b", "c"], "claim": "X", "invented": "i"})
    etiquetas = [c["etiqueta"] for c in candidatas.propone_afirmaciones([query], [fragmento("d1_c01", "x")], llm)]
    assert etiquetas[:2] == ["verdadero", "falso"] and set(etiquetas[2:]) == {"sin_informacion"}


def test_comparacion():
    afirmaciones = [{"aid": f"a{i}", "etiqueta": e, "idioma": "en" if i else "es", "qid": q, "relevant_ids": ["d"] if q else []}
                    for i, (e, q) in enumerate([("verdadero", "q1"), ("falso", "q1"), ("sin_informacion", "")])]

    def sistema(*veredictos, docs=("d",)):
        return [{"aid": f"a{i}", "veredicto": v, "docs_recuperados": list(docs), "docs_citados": list(docs), "citas": [],
                 "prueba_literal": False, "t_busqueda": 0, "t_llm": 1} for i, v in enumerate(veredictos)]
    base, sin_corpus = sistema("verdadero", "verdadero", "sin_informacion"), sistema("falso", "falso", None, docs=())
    m = comparacion.medidas(base, afirmaciones)
    assert m["Acierto en verdaderas y falsas"] == 0.5 and m["Da un veredicto equivocado"] == pytest.approx(1 / 3)
    assert comparacion.matriz(sin_corpus, afirmaciones) == [[0, 1, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]]
    (media, _, _), gana, pierde = comparacion.diferencia(sin_corpus, base, afirmaciones)
    assert (media, gana, pierde) == (pytest.approx(-1 / 3), 1, 2)
    assert "no puede" in comparacion.tabla({"base": base, "sin corpus": sin_corpus}, afirmaciones)


def test_intervalo_por_familias_es_mas_ancho_si_se_repiten():
    valores = [0, 1] * 20
    _, a, b = comparacion.intervalo_por_familias(valores, range(40))
    _, c, d = comparacion.intervalo_por_familias([v for v in valores for _ in range(4)], [i for i in range(40) for _ in range(4)])
    assert (a, b) == (c, d)         # repetir cada caso cuatro veces no da más certeza


def test_informe_del_test_final():
    from factcheck.evaluacion import informe_test as T
    etiquetas = ["verdadero", "falso", "sin_informacion", "depende"]
    afirmaciones = [{"aid": f"t{i}", "qid": f"t{i}", "etiqueta": e, "idioma": "en"} for i, e in enumerate(etiquetas)]

    def responde(*veredictos):
        return [{"aid": f"t{i}", "veredicto": v} for i, v in enumerate(veredictos)]
    perfecto, malo = responde("verdadero", "falso", "sin_informacion", "falso"), responde("falso", "falso", None, "verdadero")
    assert len(T.con_las_tres(afirmaciones)) == 3
    assert T.acierto(perfecto, T.con_las_tres(afirmaciones))[0] == 1 and T.acierto(perfecto, afirmaciones)[0] == 0.75
    assert T.f1_macro(perfecto, T.con_las_tres(afirmaciones)) == 1
    assert T.orden({"a": malo, "b": perfecto, "c": malo}, T.con_las_tres(afirmaciones)) == [("b",), ("a", "c")]
    sistemas = {"final": perfecto, "bm25": malo}
    texto = T.informe(sistemas, sistemas, afirmaciones, T.con_las_tres(afirmaciones))
    assert "Tope posible con las cuatro etiquetas: 0,750" in texto and "Mismo orden: sí" in texto
    assert "| Híbrida + LLM (el sistema) | depende | 0 | 1 | 0 | 0 |" in texto
