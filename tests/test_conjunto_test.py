"""El conjunto de test: contradicciones, reglas de las candidatas, revisores a ciegas, hoja y construcción."""

import json

import pytest
from conftest import BuscadorFalso, LLMFalso, fragmento
from openpyxl import load_workbook

from factcheck.evaluacion import propuestas_test, revision_test, revisores, wikidata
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


# --- Revisores, hoja y construcción

@pytest.fixture
def candidatas():
    salida = []
    for etiqueta in propuestas_test.ETIQUETAS_TEST:
        for i in range(6):
            n = len(salida) + 1
            salida.append({"id": f"t{n:03d}", "etiqueta": etiqueta, "idioma": "es" if i % 2 else "en",
                           "afirmacion": f"Afirmación número {n}.", "afirmacion_en": "", "dato": "PISTA", "frases": ["f"],
                           "chunks": ["thor_c01", "zeus_c01"] if etiqueta == "depende" else ["thor_c01"]})
    return salida


CONTROL = {"id": "a001", "etiqueta": "falso", "control": True, "afirmacion": "Un control.", "afirmacion_en": "", "chunks": []}


@pytest.fixture
def revision(tmp_path, candidatas, coleccion):
    """Lotes creados y votados: todo unánime e igual a lo propuesto, salvo t001 (dividida) y t002 (en contra)."""
    todas = list(range(len(coleccion.fragmentos)))
    clave = revisores.crea_lotes(candidatas, [CONTROL], coleccion, [BuscadorFalso(todas)], tmp_path)
    for revisor in revisores.REVISORES:
        for lote in range(1, revisores.N_LOTES + 1):
            texto = (tmp_path / f"lote_{revisor}_{lote}.txt").read_text(encoding="utf-8")
            codigos = [x[6:] for x in texto.splitlines() if x.startswith("##### ")]
            votos = []
            for codigo in codigos:
                d = clave[codigo]
                veredicto = "falso" if d["id"] == "t002" or (d["id"], revisor) == ("t001", "literal") else d["etiqueta"]
                votos.append(json.dumps({"id": codigo, "veredicto": veredicto, "pasajes": [1], "motivo": "m"}))
            (tmp_path / f"votos_{revisor}_{lote}.jsonl").write_text("\n".join(votos), encoding="utf-8")
    return tmp_path


def test_los_lotes_no_delatan_el_veredicto(revision, candidatas, coleccion):
    clave = json.loads((revision / "clave.json").read_text(encoding="utf-8"))
    assert len(clave) == 25 and all(len(d["chunks"]) == 3 for d in clave.values())      # las mismas pruebas en todas
    assert [d["id"] for d in clave.values()] != sorted(d["id"] for d in clave.values())
    texto = "".join(p.read_text(encoding="utf-8") for p in revision.glob("lote_literal_*.txt"))
    assert not any(c["id"] in texto for c in candidatas) and "PISTA" not in texto and "a001" not in texto
    with pytest.raises(ValueError, match="Ya existe"):      # rehacer la clave dejaría sin sentido los votos
        revisores.crea_lotes(candidatas, [], coleccion, [], revision)


def test_votos_mayoria_y_reparto(revision, candidatas):
    _, votos, acierto = revisores.lee_votos(revision)
    assert set(acierto.values()) == {(1, 1)} and "a001" not in votos and all(len(v) == 3 for v in votos.values())
    assert revisores.mayoria(votos["t001"]) == ("verdadero", 2) and revisores.mayoria(votos["t002"]) == ("falso", 3)
    assert revisores.mayoria([{"veredicto": v} for v in ("falso", "depende", "verdadero")])[0] is None
    motivos = revisores.reparte(candidatas, votos, 5)
    assert motivos["t001"] == "sin_unanimidad" and motivos["t002"] == "contra_la_propuesta"
    assert list(motivos.values()).count("muestra") == 5 and motivos == revisores.reparte(candidatas[::-1], votos, 5)


def test_avisa_si_falta_un_voto(revision):
    ruta = revision / "votos_literal_1.jsonl"
    ruta.write_text("\n".join(ruta.read_text(encoding="utf-8").splitlines()[1:]), encoding="utf-8")
    with pytest.raises(ValueError, match="literal: votos que faltan"):
        revisores.lee_votos(revision)


def rellena(ruta, clave, cambios):
    """Escribe en cada fila el veredicto propuesto, salvo lo que diga cambios: id -> {columna: valor}."""
    libro = load_workbook(ruta)
    hoja = libro[revision_test.PESTANA]
    columnas = {c.value: c.column for c in hoja[revision_test.CABECERA]}
    for fila in range(revision_test.CABECERA + 1, hoja.max_row + 1):
        d = clave[hoja.cell(fila, 1).value]
        for columna, valor in {"veredicto": d["etiqueta"], **cambios.get(d["id"], {})}.items():
            hoja.cell(fila, columnas[columna], valor)
    libro.save(ruta)


@pytest.fixture
def revisa(revision, candidatas, coleccion):
    clave, votos, _ = revisores.lee_votos(revision)
    motivos = revisores.reparte(candidatas, votos, 5)
    ruta = revision / "revision.xlsx"
    revision_test.crea_hoja(candidatas, motivos, clave, coleccion, ruta)

    def _revisa(cambios=None, ajuste=()):
        rellena(ruta, clave, cambios or {})
        filas = revision_test.lee_hoja(ruta)
        aprobadas, errores = revision_test.valida(filas, candidatas, motivos, votos, clave, coleccion, list(ajuste))
        return aprobadas, errores, None if errores else revision_test.acuerdo(filas, motivos, votos, clave)
    _revisa.motivos, _revisa.clave, _revisa.ruta = motivos, clave, ruta
    return _revisa


def test_la_hoja_es_ciega_y_no_se_pisa(revisa, candidatas, coleccion):
    hoja = load_workbook(revisa.ruta)[revision_test.PESTANA]
    celdas = [str(c.value) for fila in hoja.iter_rows(min_row=revision_test.CABECERA) for c in fila if c.value is not None]
    prohibido = [*revisores.VEREDICTOS, "muestra", "unanim", "PISTA", *(c["id"] for c in candidatas)]
    assert not [c for c in celdas if any(p == c or (len(p) > 6 and p in c) for p in prohibido)]
    filas = revision_test.lee_hoja(revisa.ruta)
    assert len(filas) == 7 and [f["codigo"] for f in filas] == sorted(f["codigo"] for f in filas)
    assert not any(f[c] for f in filas for c in revision_test.REVISION) and all(f["fragmento_3"] for f in filas)
    with pytest.raises(ValueError, match="Ya existe"):
        revision_test.crea_hoja(candidatas, revisa.motivos, revisa.clave, coleccion, revisa.ruta)


def test_construye_y_mide_el_acuerdo_solo_en_la_muestra(revisa):
    aprobadas, errores, acuerdo = revisa()
    assert errores == [] and len(aprobadas) == 23 and acuerdo["revisadas_a_mano"] == 7 and acuerdo["solo_revisores"] == 17
    assert (acuerdo["muestra"]["iguales"], acuerdo["muestra"]["total"]) == (5, 5)
    assert acuerdo["contra_la_propuesta"] == {"iguales": 0, "total": 1}
    por_id = {a["aid"]: a for a in aprobadas}
    assert "t002" not in por_id and acuerdo["excluidas_por_desacuerdo"] == 1        # la persona y la mayoría no coinciden
    assert {i for i, a in por_id.items() if a["revisada_por"] == "persona_y_revisores"} == set(revisa.motivos) - {"t002"}
    assert all(a["relevant_ids"] == [] for a in aprobadas if a["etiqueta"] == "sin_informacion")
    elegidas, faltan = revision_test.elige(aprobadas, 2)
    assert len(elegidas) == 16 and set(revision_test.recuento(elegidas).values()) == {2} and not faltan
    assert elegidas == revision_test.elige(aprobadas[::-1], 2)[0]


def test_desacuerdo_correccion_y_descarte(revisa):
    muestra = next(i for i, m in revisa.motivos.items() if m == "muestra")
    aprobadas, errores, acuerdo = revisa({
        "t001": {"veredicto": "Verdadero", "afirmacion_corregida": "Otra frase."}, "t002": {"veredicto": "falso"},
        muestra: {"veredicto": "descartar"}})
    por_id = {a["aid"]: a for a in aprobadas}
    assert errores == [] and muestra not in por_id and acuerdo["muestra"]["iguales"] == 4
    assert por_id["t001"]["etiqueta"] == "verdadero" and por_id["t001"]["afirmacion"] == "Otra frase."
    # Los revisores que votaron "falso" citaron el primer pasaje
    chunks = next(d["chunks"] for d in revisa.clave.values() if d["id"] == "t002")
    assert por_id["t002"]["source_chunks"] == chunks[:1]


@pytest.mark.parametrize("cambio, error", [
    ({"veredicto": "quizá"}, "veredicto 'quizá'"), ({"veredicto": None}, "Faltan 1 por revisar"),
    ({"codigo": "r999"}, "no es de esta hoja"), ({"afirmacion_corregida": "afirmación NÚMERO 3"}, "repite")])
def test_errores_de_revision(revisa, cambio, error):
    assert any(error in e for e in revisa({"t001": cambio})[1])


def test_no_puede_repetir_una_de_ajuste(revisa):
    _, errores, _ = revisa(ajuste=[{"aid": "a007", "afirmacion": "Afirmación número 5"}])
    assert len(errores) == 1 and "a007" in errores[0]


def test_intervalo_de_wilson():
    assert [round(x, 3) for x in revision_test.wilson(18, 20)] == [0.699, 0.972]
    assert revision_test.wilson(20, 20) == pytest.approx((0.839, 1), abs=0.001)


def test_lee_tambien_csv_con_instrucciones_encima(tmp_path):
    ruta = tmp_path / "x.csv"
    ruta.write_text("Instrucciones,,\ncodigo,veredicto,afirmacion_corregida\nr001,Falso,\n", encoding="utf-8")
    assert [(f["codigo"], f["veredicto"], f["fila"]) for f in revision_test.lee_hoja(ruta)] == [("r001", "falso", 3)]
    with pytest.raises(ValueError, match="no es un archivo"):
        revision_test.lee_hoja(tmp_path)
