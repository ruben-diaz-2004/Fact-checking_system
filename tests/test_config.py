import pytest

from factcheck.config import ErrorConfig, carga_config


def escribe(tmp_path, texto):
    ruta = tmp_path / "configs" / "prueba.yaml"
    ruta.parent.mkdir()
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def test_configuracion_final_es_la_ganadora(config):
    assert config.recuperacion.metodo == "hibrida"
    assert (config.verificacion.modelo, config.verificacion.prompt) == ("qwen3:8b", "con_prueba")
    assert (config.verificacion.fragmentos, config.verificacion.max_por_documento) == (5, 2)


def test_las_rutas_salen_del_archivo_y_no_de_la_carpeta_actual(tmp_path, monkeypatch):
    ruta = escribe(tmp_path, "datos: datos\nrecuperacion: {metodo: bm25}\n")
    monkeypatch.chdir("/")
    assert carga_config(ruta).rutas.corpus == tmp_path.resolve() / "datos" / "processed" / "corpus.jsonl"


@pytest.mark.parametrize("texto", [
    "recuperacion: {metodo: bm25, metdo: x}",       # opción mal escrita
    "recuperasion: {metodo: bm25}",                 # sección mal escrita
    "recuperacion: {metodo: google}",               # método que no existe
    "recuperacion: {metodo: densa}",                # modelo de embeddings sin definir
])
def test_avisa_de_las_erratas(tmp_path, texto):
    with pytest.raises(ErrorConfig):
        carga_config(escribe(tmp_path, texto))


def test_archivo_que_no_existe(tmp_path):
    with pytest.raises(ErrorConfig):
        carga_config(tmp_path / "nada.yaml")


def test_una_configuracion_puede_partir_de_otra(tmp_path):
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs" / "base.yaml").write_text("recuperacion: {metodo: bm25, rrf_c: 7}\n", encoding="utf-8")
    ruta = tmp_path / "configs" / "otra.yaml"
    ruta.write_text("parte_de: base.yaml\nrecuperacion: {metodo: tfidf}\n", encoding="utf-8")
    config = carga_config(ruta)
    assert (config.recuperacion.metodo, config.recuperacion.rrf_c) == ("tfidf", 7)


@pytest.mark.parametrize("nombre", ["sin_rag", "bm25", "preguntas", "preguntas_guia"])
def test_las_variantes_solo_cambian_lo_que_dicen(config, nombre):
    variante = carga_config(config.rutas.raiz / "configs" / f"{nombre}.yaml")
    assert variante.rutas == config.rutas and variante.llm == config.llm
    assert variante.verificacion.modelo == config.verificacion.modelo
    assert (variante.recuperacion, variante.verificacion) != (config.recuperacion, config.verificacion)
