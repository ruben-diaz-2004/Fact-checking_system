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
