import pytest
from conftest import FRAGMENTOS, BuscadorFalso

from factcheck.archivos import FaltanDatos
from factcheck.recuperacion import BuscadorBM25, BuscadorHibrido, BuscadorTFIDF, Coleccion, fusion_rrf


def separa(textos):
    return [t.lower().split() for t in textos]


def test_rrf_a_mano():
    # b: 1/62 + 1/61; a: 1/61; c: 1/62
    assert fusion_rrf([["a", "b"], ["b", "c"]]) == ["b", "a", "c"]
    assert fusion_rrf([[], []]) == []


def test_hibrida_con_un_buscador_vacio():
    assert BuscadorHibrido([BuscadorFalso([]), BuscadorFalso([3, 1])]).busca("x", 1) == [3]


@pytest.mark.parametrize("clase", [BuscadorBM25, BuscadorTFIDF])
def test_lexicos(coleccion, clase):
    buscador = clase(coleccion, preparar=separa)
    assert buscador.busca("cronus zeus", 2)[0] == 3
    assert buscador.busca("palabras desconocidas", 2) == []


def test_elige_limita_los_fragmentos_por_documento(coleccion):
    assert [f["chunk_id"] for f in coleccion.elige([0, 1, 2, 3, 4], 3, 2)] == ["thor_c01", "thor_c02", "zeus_c01"]


def test_cada_documento_puntua_con_su_mejor_fragmento(coleccion):
    assert coleccion.a_documentos([1, 3, 0, 4], 2) == ["thor", "zeus"]


def test_avisa_si_los_tokens_son_de_otro_corpus():
    with pytest.raises(FaltanDatos, match="corpus tokens"):
        Coleccion(FRAGMENTOS, [{"chunk_id": "otro", "tokens": []}])
