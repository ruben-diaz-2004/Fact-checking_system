import pytest

from factcheck.verificacion import como_texto, para_usuario
from factcheck.verificacion.idioma import detecta_idioma
from factcheck.verificacion.verificador import es_literal, lee_citas

BUENA = {"evidence": "Thor is the son of Odin", "verdict": "true", "explanation": "Lo dice [1].", "citations": [1]}


def test_respuesta_con_prueba_y_cita(crea):
    v = crea(BUENA)
    r = v.verifica("Thor is the son of Odin")
    assert (r.veredicto, r.citas, r.prueba_literal, r.idioma) == ("verdadero", [1], True, "en")
    # Al LLM le llegan los fragmentos, con dos como mucho de cada documento
    assert "Thor is the son of Odin and Jord." in v.llm.prompts[0] and "fishes" not in v.llm.prompts[0]


@pytest.mark.parametrize("veredicto", ["true", "false"])
def test_sin_prueba_no_hay_veredicto(crea, veredicto):
    r = crea({**BUENA, "verdict": veredicto, "evidence": ""}).verifica("Thor is the son of Odin")
    assert r.veredicto == "sin_informacion" and r.veredicto_llm != "sin_informacion"
    assert r.citas == []


def test_el_prompt_directo_no_aplica_la_regla(crea):
    assert crea({**BUENA, "evidence": ""}, prompt="directo").verifica("Thor is a god").veredicto == "verdadero"


def test_descarta_las_citas_inventadas(crea):
    r = crea({**BUENA, "citations": [1, 9]}).verifica("Thor is the son of Odin")
    assert (r.citas, r.citas_invalidas) == ([1], 1)


@pytest.mark.parametrize("citas, esperado", [
    ([1, 2], ([1, 2], 0)), (["[2]", "1"], ([1, 2], 0)), (3, ([3], 0)), ("1, 7", ([1], 1)), (None, ([], 0)),
    ([0], ([], 1))])
def test_formatos_de_cita(citas, esperado):
    assert lee_citas(citas, 5) == esperado


@pytest.mark.parametrize("texto", ["esto no es JSON", "[1, 2]", "{}", '{"verdict": "quizá"}'])
def test_una_respuesta_rota_no_se_convierte_en_veredicto(crea, texto):
    r = crea(texto).verifica("Thor es hijo de Odín")
    assert r.veredicto is None
    assert para_usuario(r)["veredicto_texto"] == "ERROR"


def test_sin_fragmentos_no_se_llama_al_llm(crea):
    v = crea(BUENA, filas=())
    assert v.verifica("Thor is the son of Odin").veredicto == "sin_informacion"
    assert v.llm.prompts == []


def test_sin_informacion_no_muestra_lo_que_dice_el_llm(crea):
    respuesta = {"evidence": "", "verdict": "not_enough_info", "explanation": "Ra es un dios egipcio.", "citations": [1]}
    datos = para_usuario(crea(respuesta).verifica("El dios Ra creó el mundo con sus lágrimas"))
    assert datos["veredicto_texto"] == "SIN INFORMACIÓN" and datos["fuentes"] == []
    assert "egipcio" not in como_texto(datos) and "No he encontrado información" in como_texto(datos)


@pytest.mark.parametrize("afirmacion, idioma, veredicto, para_el_llm", [
    ("Thor es el hijo del dios Odín", "es", "VERDADERO", "Spanish"),
    ("Thor is the son of the god Odin", "en", "TRUE", "English")])
def test_responde_en_el_idioma_de_la_afirmacion(crea, afirmacion, idioma, veredicto, para_el_llm):
    v = crea(BUENA)
    datos = para_usuario(v.verifica(afirmacion))
    assert (datos["idioma"], datos["veredicto_texto"]) == (idioma, veredicto)
    assert para_el_llm in v.llm.prompts[0]


def test_las_fuentes_llevan_fragmento_y_enlace_al_segundo(crea):
    datos = para_usuario(crea({**BUENA, "citations": [4]}).verifica("Loki is the father of Fenrir"))
    assert datos["fuentes"][0]["url"] == "https://www.youtube.com/watch?v=abc&t=125s"
    assert datos["fuentes"][0]["fragmento"] == "Loki is the father of Fenrir."
    assert "t=125s" in como_texto(datos)


def test_afirmacion_vacia_y_prompt_desconocido(crea):
    with pytest.raises(ValueError):
        crea(BUENA).verifica("   ")
    with pytest.raises(ValueError):
        crea(BUENA, prompt="otro")


def test_prueba_literal_ignora_espacios_y_mayusculas():
    assert es_literal("thor  IS", "Thor is a god")
    assert not es_literal("", "Thor") and not es_literal("Loki", "Thor")


def test_idioma_sin_letras():
    assert detecta_idioma("1234") == "en"
