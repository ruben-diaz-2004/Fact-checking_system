"""El conjunto de test: contradicciones, reglas de las candidatas, hojas de revisión y construcción."""

import pytest
from conftest import BuscadorFalso, LLMFalso, fragmento
from openpyxl import load_workbook

from factcheck.evaluacion import propuestas_test, revision_test, wikidata
from factcheck.evaluacion.propuestas_test import Generador, motivo_de_descarte

NOMBRES = {"Thor": "Thor", "Zeus": "Zeus", "Loki": "Loki", "Odin": "Odín"}
GENEROS = {"Thor": "m", "Zeus": "m", "Loki": "m", "Odin": "m", "Frigg": "f"}


def generador(coleccion, *respuestas, filas=(0,)):
    return Generador(coleccion, [BuscadorFalso(list(filas))], LLMFalso(*respuestas), lambda t, ts: 0.0, [], [], NOMBRES, GENEROS)


def entidad(nombre, **relaciones):
    return {"labels": {"en": {"value": nombre}}, "claims": {
        p: [{"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": {"id": v}}}} for v in vs]
        for p, vs in relaciones.items()}}


def test_contradicciones_entre_documentos():
    entidades = {"Q1": entidad("Pan (god)", P22=["Q2", "Q3"]), "Q2": entidad("Hermes"), "Q3": entidad("Zeus")}
    a = fragmento("a_c01", "They say. Pan was the son of Hermes.", "clasicos")
    b = fragmento("b_c01", "Some call Zeus the father of Pan.")
    casos = wikidata.contradicciones(entidades, wikidata.Frases([a, b]))
    assert len(casos) == 1 and casos[0]["fuentes_distintas"]
    assert dict(zip(casos[0]["valores"], casos[0]["chunks"])) == {"Hermes": "a_c01", "Zeus": "b_c01"}
    assert wikidata.contradicciones(entidades, wikidata.Frases([a])) == []


def test_no_confunde_el_parentesco_de_otro():
    frases = wikidata.Frases([fragmento("a_c01", "Daedalus was the son of Eupalamus, son of Metion.")])
    padre = wikidata.RELACIONES["P22"][1]
    assert frases.apoyan("Daedalus", "Eupalamus", padre)
    assert not frases.apoyan("Daedalus", "Metion", padre)


@pytest.mark.parametrize("texto, vale", [
    ("Hermes stole the cattle of his brother Apollo", True), ("He stole the cattle of his brother Apollo", False),
    ("The passage says that Hermes stole the cattle", False), ("Hermes stole", False)])
def test_reglas_de_forma(texto, vale):
    assert (motivo_de_descarte(texto) is None) == vale


def test_regla_de_copia():
    assert motivo_de_descarte("Thor fights the giants with his hammer", "Thor fights the giants with his hammer.")


def test_falsa_cambia_el_dato_por_codigo(coleccion):
    d = {"usable": True, "statement": "Thor has Odin as his father", "detail": "Odin", "wrong_detail": "Loki"}
    f = fragmento("z_c01", "The giants fear the hammer of the thunder god. Thor is the son of Odin and Jord.")
    c = generador(coleccion, d).hecho(f, "falso")
    assert c["afirmacion_en"] == "Thor has Loki as his father" and c["dato"] == "Thor has Odin as his father"
    for malo in ("the sea", "Frigg"):       # ni es un personaje ni es del mismo género, y el fragmento no da otro
        assert generador(coleccion, {**d, "wrong_detail": malo}).hecho(f, "falso") is None
    f["texto"] += " Zeus is another god."
    assert generador(coleccion, {**d, "wrong_detail": "Frigg"}).hecho(f, "falso")["afirmacion_en"] == "Thor has Zeus as his father"


def test_genero_de_los_personajes():
    entidades = {"Q1": entidad("Balder", P22=["Q2"], P25=["Q3"]), "Q2": entidad("Odin (god)"), "Q3": entidad("Frigg"),
                 "Q4": entidad("Troy")}
    assert wikidata.generos(entidades) == {"Odin": "m", "Frigg": "f"}


def test_rehacer_solo_una_etiqueta(coleccion):
    otras = [e for e in propuestas_test.ETIQUETAS_TEST if e != "falso"]
    previas = [{"id": "x", "etiqueta": e, "idioma": "en", "afirmacion": "a", "afirmacion_en": "a", "frases": [],
                "chunks": ["thor_c01"]} for e in otras]
    for f in coleccion.fragmentos:
        f["n_palabras"] = 5         # demasiado cortos: no sale ninguna falsa nueva
    todas = generador(coleccion).genera([], 1, previas)
    assert [c["etiqueta"] for c in todas] == otras and [c["id"] for c in todas] == ["t001", "t002", "t003"]


def test_sin_informacion_solo_si_el_corpus_no_la_resuelve(coleccion):
    propuesta = {"statement": "Thor learned to swim from a seal"}
    f = fragmento("z_c01", "Thor fights the giants.")
    assert generador(coleccion, propuesta, {"settled": False}).no_cubierto(f)["chunks"] == ["thor_c01"]
    for respuesta in ({"settled": True}, "rota"):       # ante la duda, no se usa
        assert generador(coleccion, propuesta, respuesta).no_cubierto(f) is None


def test_la_traduccion_no_puede_cambiar_los_nombres(coleccion):
    assert generador(coleccion, {"spanish": "Odín es sabio"}).traduce("Odin is wise") == "Odín es sabio"
    assert generador(coleccion, {"spanish": "Oden es sabio"}).traduce("Odin is wise") is None


# --- Hojas y construcción

@pytest.fixture
def candidatas():
    salida = []
    for etiqueta in propuestas_test.ETIQUETAS_TEST:
        for i in range(6):
            n = len(salida) + 1
            salida.append({"id": f"t{n:03d}", "etiqueta": etiqueta, "idioma": "es" if i % 2 else "en",
                           "afirmacion": f"Afirmación número {n}.", "afirmacion_en": "", "dato": "d", "frases": ["f"],
                           "chunks": ["thor_c01", "zeus_c01"] if etiqueta == "depende" else ["thor_c01"]})
    return salida


def rellena(carpeta, cambios=None):
    """Acepta todo, salvo lo que diga cambios: id -> {columna: valor}."""
    for ruta in carpeta.glob("*.xlsx"):
        libro = load_workbook(ruta)
        hoja = libro[revision_test.PESTANA]
        columnas = {c.value: c.column for c in hoja[1]}
        for fila in range(2, hoja.max_row + 1):
            valores = {"decision": "aceptar", **(cambios or {}).get(hoja.cell(fila, 1).value, {})}
            for columna, valor in valores.items():
                hoja.cell(fila, columnas[columna], valor)
        libro.save(ruta)


@pytest.fixture
def revisa(tmp_path, candidatas, coleccion, capsys):
    revision_test.hojas(candidatas, coleccion, ["ana", "luis", "eva"], tmp_path)

    def _revisa(cambios=None, ajuste=()):
        rellena(tmp_path, cambios)
        return revision_test.valida(revision_test.lee_hojas(tmp_path), candidatas, coleccion, list(ajuste))
    return _revisa


def test_reparto_igual_y_hojas_que_no_se_pisan(tmp_path, candidatas, coleccion):
    partes = revision_test.reparte(candidatas, ["ana", "luis", "eva"])
    assert [len(p) for p in partes.values()] == [8, 8, 8]
    assert all(len({c["etiqueta"] for c in p}) == 4 for p in partes.values())
    revision_test.hojas(candidatas, coleccion, ["ana"], tmp_path)
    with pytest.raises(ValueError, match="Ya existen"):
        revision_test.hojas(candidatas, coleccion, ["ana"], tmp_path)


def test_todo_aceptado(revisa):
    aprobadas, errores = revisa()
    assert errores == [] and len(aprobadas) == 24
    elegidas, faltan = revision_test.elige(aprobadas, 2)
    assert len(elegidas) == 16 and set(revision_test.recuento(elegidas).values()) == {2} and not faltan
    assert elegidas == revision_test.elige(aprobadas[::-1], 2)[0]       # no depende del orden de las hojas
    assert all(a["relevant_ids"] == [] for a in aprobadas if a["etiqueta"] == "sin_informacion")


def test_corregir_y_descartar(revisa):
    aprobadas, errores = revisa({"t001": {"decision": "corregir", "etiqueta_final": "falso"}, "t002": {"decision": "descartar"},
                                 "t003": {"decision": "Corregir", "afirmacion_corregida": "Otra frase."}})
    por_id = {a["aid"]: a for a in aprobadas}
    assert errores == [] and "t002" not in por_id
    assert por_id["t001"]["etiqueta"] == "falso" and por_id["t003"]["afirmacion"] == "Otra frase."
    assert revision_test.elige(aprobadas, 3)[1] == {("verdadero", "en"): 1, ("verdadero", "es"): 1}


@pytest.mark.parametrize("cambio, error", [
    ({"decision": ""}, "decisión"), ({"decision": "corregir", "etiqueta_final": "quizá"}, "etiqueta"),
    ({"etiqueta_final": "falso"}, "pon corregir"), ({"decision": "corregir"}, "no cambia nada"),
    ({"decision": "corregir", "etiqueta_final": "depende"}, "dos documentos"),
    ({"decision": "corregir", "afirmacion_corregida": "afirmación NÚMERO 2"}, "repite")])
def test_errores_de_revision(revisa, cambio, error):
    _, errores = revisa({"t001": cambio})
    assert len(errores) == 1 and error in errores[0]


def test_no_puede_repetir_una_de_ajuste(revisa):
    _, errores = revisa(ajuste=[{"aid": "a007", "afirmacion": "Afirmación número 5"}])
    assert len(errores) == 1 and "a007" in errores[0]


def test_hojas_incompletas_o_fragmentos_perdidos(tmp_path, candidatas, coleccion, revisa):
    (tmp_path / "revision_eva.xlsx").unlink()
    candidatas[0]["chunks"] = ["no_existe_c01"]
    _, errores = revisa()
    assert any("No están en ninguna hoja" in e for e in errores)


def test_lee_tambien_csv(tmp_path):
    (tmp_path / "x.csv").write_text("id,decision,etiqueta_final,afirmacion_corregida,comentario\nt001,aceptar,,,\n", encoding="utf-8")
    assert revision_test.lee_hojas(tmp_path)[0]["decision"] == "aceptar"
