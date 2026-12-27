"""El clasificador de postura: pares automáticos, pares reales, votos y métricas. Sin modelos ni GPU."""

import json
from collections import Counter

import pytest
from conftest import LLMFalso, fragmento
from test_conjunto_test import entidad

from factcheck.archivos import escribe_jsonl
from factcheck.evaluacion import wikidata
from factcheck.postura import APOYA, CONTRADICE, NADA, evalua, reales
from factcheck.postura.clasifica import PorPrompt
from factcheck.postura.datos import Pares, calla, nombra, vitaminc
from factcheck.postura.entrena import TASA, tasa

HEROES = ["Abas", "Bias", "Cadmus", "Dorus", "Evander", "Glaucus"]
PADRES = ["Zeus", "Ares", "Apollo", "Hermes", "Minos", "Atlas"]


def pares_de_prueba(**opciones):
    entidades, fragmentos = {}, []
    for i, (h, p) in enumerate(zip(HEROES, PADRES)):
        entidades[f"H{i}"], entidades[f"P{i}"] = entidad(h, P22=[f"P{i}"]), entidad(p)
        fragmentos.append(fragmento(f"d{i}_c01", f"{h} was the son of {p}. Nestor saw it."))
        fragmentos.append(fragmento(f"e{i}_c01", f"{h} sailed to Crete with a golden shield."))
    generos = {**dict.fromkeys(PADRES, "m"), "Nestor": "m"}
    return Pares(entidades, wikidata.Frases(fragmentos), fragmentos, {}, generos, opciones.get("fuera", ()), opciones.get("dicho", "")), fragmentos


def test_un_par_de_cada_postura_y_el_dato_cambiado():
    generador, fragmentos = pares_de_prueba()
    partes = generador.crea(n_test=2, n_desarrollo=1)
    assert [len(partes[p]) for p in ("test", "desarrollo", "entrena")] == [6, 3, 9]
    textos = {f["chunk_id"]: f["texto"] for f in fragmentos}
    for x in (x for p in partes.values() for x in p):
        padre = dict(zip(HEROES, PADRES))[x["personaje"]]
        if x["postura"] == APOYA:
            assert nombra(x["afirmacion"], padre) and nombra(textos[x["chunk_id"]], padre)
        if x["postura"] == CONTRADICE:
            assert not nombra(x["afirmacion"], padre) and nombra(textos[x["chunk_id"]], padre)
    assert all(Counter(x["postura"] for x in p) == dict.fromkeys((APOYA, CONTRADICE, NADA), len(p) // 3) for p in partes.values())


def test_las_partes_no_comparten_personajes_ni_documentos():
    partes = pares_de_prueba()[0].crea(n_test=2, n_desarrollo=1)
    for campo in ("personaje", "doc_id"):
        grupos = [{x[campo] for x in p} for p in partes.values()]
        assert not (grupos[0] & grupos[1] or grupos[0] & grupos[2] or grupos[1] & grupos[2])


def test_quedan_fuera_los_de_los_conjuntos_de_evaluacion():
    generador, _ = pares_de_prueba(fuera=["d0"], dicho="Bias was a seer")
    assert set(generador.relaciones) == set(HEROES) - {"Abas", "Bias"}


def test_calla():
    assert calla("Abas sailed away. Bias was the son of Zeus.", "Abas", "P22")
    assert not calla("Abas, son of Zeus, sailed away.", "Abas", "P22")
    assert calla("Abas, son of Zeus, sailed away.", "Abas", "P157")


def test_vitaminc_equilibrado_y_sin_repetir_pagina(tmp_path):
    filas = [{"unique_id": f"{i}", "label": e, "claim": "c", "evidence": "e", "page": f"p{i // 2}"}
             for i, e in enumerate(["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"] * 20)]
    escribe_jsonl(filas, tmp_path / "v.jsonl")
    pares = vitaminc(tmp_path / "v.jsonl", 4)
    assert Counter(p["postura"] for p in pares) == {APOYA: 4, CONTRADICE: 4, NADA: 4}
    assert len({p["doc_id"] for p in pares}) == 12


def ajuste_de_prueba():
    ajuste, registros, documento = [], [], {}
    for i in range(45):
        etiqueta = ["verdadero", "falso", "sin_informacion"][i % 3]
        con_fuente = etiqueta != "sin_informacion"
        for idioma, sufijo in (("en", ""), ("es", "_es")):
            aid = f"a{i:03d}{sufijo}"
            ajuste.append({"aid": aid, "afirmacion": aid, "idioma": idioma, "etiqueta": etiqueta, "qid": f"q{i}" if con_fuente else "",
                           "relevant_ids": [f"d{i}"] if con_fuente else [], "source_chunk": f"d{i}_c1" if con_fuente else ""})
            registros.append({"aid": aid, "chunks_recuperados": [f"d{i}_c1", "x_c1", "y_c1"]})
        documento[f"d{i}_c1"] = f"d{i}"
    return ajuste, registros, {**documento, "x_c1": "x", "y_c1": "y"}


def test_los_pares_reales_salen_de_lo_recuperado_y_no_comparten_origen_con_los_controles():
    ajuste, registros, documento = ajuste_de_prueba()
    pares, controles = reales.elige_pares(ajuste, registros, documento)
    assert Counter(c["control"] for c in controles) == {APOYA: 10, CONTRADICE: 10, NADA: 10}
    assert len(pares) == len(ajuste) - 60       # fuera los 30 controles y sus parejas en español
    assert not {p["aid"][:4] for p in pares} & {c["aid"][:4] for c in controles}


def test_votos(tmp_path):
    ajuste, registros, documento = ajuste_de_prueba()
    pares, controles = reales.elige_pares(ajuste, registros, documento)
    fragmentos = {c: {"titulo": "T", "texto": "texto"} for c in documento}
    clave = reales.crea_lotes(pares, controles, fragmentos, tmp_path)
    lote = (tmp_path / "lote_literal_1.txt").read_text(encoding="utf-8")
    assert "control" not in lote and not any(a["aid"] + "_c" in lote for a in ajuste)
    with pytest.raises(ValueError):
        reales.crea_lotes(pares, controles, fragmentos, tmp_path)
    primero = next(c for c, x in clave.items() if "control" not in x)
    for i, revisor in enumerate(reales.REVISORES):
        votos = [{"id": c, "postura": x.get("control", APOYA), "motivo": ""} for c, x in clave.items()]
        for v in votos:
            if v["id"] == primero:
                v["postura"] = [APOYA, CONTRADICE, NADA][i]
        por_lote = -(-len(votos) // reales.N_LOTES)
        for n in range(reales.N_LOTES):
            escribe_jsonl(votos[n * por_lote:(n + 1) * por_lote], tmp_path / f"votos_{revisor}_{n + 1}.jsonl")
    con_mayoria, resumen = reales.junta_votos(tmp_path)
    assert resumen["sin_mayoria"] == 1 and len(con_mayoria) == len(pares) - 1
    assert all(c == {"aciertos": 30, "total": 30} for c in resumen["controles"].values())
    (tmp_path / "votos_literal_1.jsonl").write_text(json.dumps({"id": "p001", "postura": "x"}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        reales.junta_votos(tmp_path)


def test_por_prompt_lee_la_postura_y_cuenta_la_respuesta_no_valida():
    pares = [{"texto": "t", "afirmacion": "a"}] * 2
    salida = PorPrompt(LLMFalso({"stance": "Contradicts"}, {"stance": "maybe"}), "directo", hilos=1).clasifica(pares)
    assert [p for p, _ in salida] == [CONTRADICE, None]


def test_f1_macro():
    assert evalua.f1_macro([APOYA, CONTRADICE, NADA], [APOYA, CONTRADICE, NADA]) == 1
    # apoya: 2·1/(1+2); contradice: 0; no dice nada: una respuesta no válida cuenta como fallo
    assert evalua.f1_macro([APOYA, CONTRADICE, NADA], [APOYA, APOYA, None]) == pytest.approx((2 / 3) / 3)


def test_la_diferencia_consigo_mismo_es_cero():
    reales_, predichas = [APOYA, CONTRADICE, NADA] * 5, [APOYA, NADA, NADA] * 5
    grupos = [i // 3 for i in range(15)]
    assert evalua.con_intervalo(reales_, predichas, grupos, predichas) == (0, 0, 0)
    valor, inf, sup = evalua.con_intervalo(reales_, predichas, grupos)
    assert inf <= valor <= sup


def test_todo_se_reanuda_y_evalua_en_test_solo_el_prompt_elegido(tmp_path):
    from types import SimpleNamespace

    from factcheck.config import Rutas
    from factcheck.postura import prepara, todo
    rutas = Rutas(raiz=tmp_path, datos=tmp_path)
    pares = [{"id": f"x{i}", "postura": p, "personaje": f"s{i}"} for i, p in enumerate([APOYA, CONTRADICE, NADA])]
    for c in (*evalua.DESARROLLO, *evalua.TEST):
        escribe_jsonl(pares, prepara.carpeta(rutas) / f"{c}.jsonl")
    (prepara.carpeta(rutas) / "reales.jsonl").unlink()
    hechas, corta = [], ["entrena lora"]

    def lanza(orden, cwd):
        orden = orden[4:]
        if " ".join(orden) in corta:
            return SimpleNamespace(returncode=1)
        hechas.append(orden)
        destino = next(r for o, r in todo.pasos(rutas) if o == orden)
        destino.parent.mkdir(parents=True, exist_ok=True)
        if orden[0] == "evalua":        # el prompt directo falla una; todo lo demás acierta
            escribe_jsonl([{"id": p["id"], "postura": APOYA if orden[1] == "prompt_directo" else p["postura"]} for p in pares], destino)
        elif orden[0] == "tiempos":
            destino.write_text(json.dumps({"sistema": orden[1], "un_par_mediana": 1, "un_par_p95": 1, "cinco_mediana": 1}))
        else:
            escribe_jsonl(pares, destino)
        return SimpleNamespace(returncode=0)

    assert todo.ejecuta(rutas, lanza) == 1 and [o[0] for o in hechas] == ["datos", "votos"]
    corta.clear()
    assert todo.ejecuta(rutas, lanza) == 0
    assert len(hechas) == len({tuple(o) for o in hechas})       # nada se repite
    en_test = {o[1] for o in hechas if o[0] == "evalua" and o[2] in evalua.TEST}
    assert en_test == {"prompt_detalle", *todo.LOCALES}
    assert "LoRA menos qwen3:8b" in (rutas.resultados / "postura" / "informe.md").read_text(encoding="utf-8")


def test_tasa_sube_y_baja():
    valores = [tasa(p, 100) for p in range(100)]
    assert max(valores) == pytest.approx(TASA) and valores[0] < valores[4] and valores[-1] < valores[50] < TASA
