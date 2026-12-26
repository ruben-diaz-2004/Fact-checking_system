"""Con el corpus real, sin llamar al LLM. Se saltan si no está data/processed."""

import pytest

from factcheck.archivos import lee_jsonl
from factcheck.corpus import construir
from factcheck.corpus.preprocesado import con_titulo, preparar
from factcheck.evaluacion import generacion, recuperacion, reproduce
from factcheck.recuperacion import crea_buscador

pytestmark = pytest.mark.datos


@pytest.fixture(scope="module")
def buscador(config, coleccion_real):
    return crea_buscador(config, coleccion_real)


def test_es_el_corpus_de_los_resultados(config, coleccion_real):
    assert not any(construir.compara_manifiesto(config.rutas).values())
    assert len(coleccion_real) == 19792


def test_el_preprocesado_no_ha_cambiado(coleccion_real):
    filas = range(0, len(coleccion_real), 200)
    tokens = preparar([con_titulo(coleccion_real.fragmentos[f]) for f in filas])
    assert tokens == [coleccion_real.tokens[f] for f in filas]


def test_la_hibrida_reproduce_lo_publicado(config, coleccion_real, buscador):
    queries = recuperacion.carga_queries(config.rutas)
    rankings = recuperacion.rankings(buscador, coleccion_real, queries)
    medido = recuperacion.medias(recuperacion.por_query(rankings, queries))
    publicado = reproduce.carga_publicado(config.rutas)["recuperacion"]["origen"]["Híbrida"]
    assert all(iguales for *_, iguales in reproduce.compara(publicado, medido))


def test_el_llm_recibe_los_mismos_fragmentos_que_en_el_hito_2(config, coleccion_real, buscador):
    guardadas = {r["aid"]: r["chunks_recuperados"]
                 for r in lee_jsonl(config.rutas.resultados / "respuestas_qwen3_8b.jsonl")}
    v = config.verificacion
    for a in generacion.carga_afirmaciones(config.rutas):
        elegidos = coleccion_real.elige(buscador.busca(a["afirmacion"], v.candidatos), v.fragmentos, v.max_por_documento)
        assert [f["chunk_id"] for f in elegidos] == guardadas[a["aid"]], a["aid"]
