import pandas as pd

from factcheck.archivos import escribe_jsonl
from factcheck.config import Rutas
from factcheck.corpus import construir, whe
from factcheck.corpus.preprocesado import preparar
from factcheck.corpus.troceo import MAXIMO, OBJETIVO, trocear_documento
from factcheck.corpus.wikipedia_limpieza import motivo_descarte, quitar_secciones


def frases(n, palabras=20):
    return " ".join(f"Frase{i} " + "palabra " * (palabras - 2) + "fin." for i in range(n))


def test_troceo_tamano_solape_e_identificadores():
    trozos = trocear_documento("doc", frases(60))
    assert len(trozos) > 2
    assert [t["chunk_id"] for t in trozos] == [f"doc_c{i:02d}" for i in range(1, len(trozos) + 1)]
    assert all(t["n_palabras"] <= MAXIMO * OBJETIVO for t in trozos)
    for anterior, siguiente in zip(trozos, trozos[1:]):
        assert siguiente["texto"].split(".")[0] in anterior["texto"]      # empieza repitiendo el final del anterior


def test_troceo_no_pierde_texto():
    texto = frases(60)
    juntos = " ".join(t["texto"] for t in trocear_documento("doc", texto))
    assert set(texto.split()) == set(juntos.split())
    assert trocear_documento("vacio", "") == []


def test_troceo_empieza_fragmento_en_cada_seccion():
    trozos = trocear_documento("doc", f"{frases(10)}\n\n== Birth ==\n{frases(10)}")
    assert [t["seccion"] for t in trozos] == ["", "Birth"]


def test_troceo_de_videos_guarda_el_segundo():
    texto = "\n\n".join(f"== t={30 * i} ==\n" + "palabra " * 80 for i in range(12))
    doc = {**dict.fromkeys(construir.CAMPOS), "doc_id": "yt_x", "fuente": "youtube", "texto": texto}
    trozos = construir.trocea(doc)
    assert trozos[0]["segundo"] == 0 and trozos[1]["segundo"] > 0


def test_whe_los_identificadores_no_dependen_del_orden():
    columnas = ["url", "tipo", "nombre", "mitologia", "doc_id"]
    actuales = pd.DataFrame([["u/zeus", "definicion", "Zeus", "griega", "whe_001"]], columns=columnas)
    nuevas = pd.DataFrame([[u, "definicion", u, "griega"] for u in ("u/ares", "u/zeus", "u/hera")], columns=columnas[:4])
    a = whe.combina_lista(actuales, nuevas).set_index("url")["doc_id"].to_dict()
    b = whe.combina_lista(actuales, nuevas[::-1]).set_index("url")["doc_id"].to_dict()
    assert a == b and a["u/zeus"] == "whe_001" and len(set(a.values())) == 3


def test_whe_limpia_el_markdown():
    md = ("---\ntitle: Zeus\nauthor: Ana\n---\n# Zeus\n![foto](x)\nEs un [dios](u) **griego**.\n"
          "## Origen\nHijo de Crono.\n## Bibliography\nLibro")
    assert whe.limpiar_markdown(md) == ("Zeus", "Ana", "Es un dios griego.\n== Origen ==\nHijo de Crono.")


def test_wikipedia_quita_relleno_y_lo_que_no_es_del_tema():
    assert quitar_secciones("Texto.\n== References ==\nNota.\n== Myth ==\nMito.") == "Texto.\n== Myth ==\nMito."
    assert motivo_descarte("List of gods", "Greek mythology") == "desambiguación o lista"
    assert motivo_descarte("Zeus", "In Greek mythology, Zeus is a god. " + "palabra " * 200) is None


def test_preprocesado():
    # Sin tildes ni URLs, con lemas y sin stopwords
    tokens = preparar(["Jörmungandr is the serpent, see https://x.org", "The gods weren't there"])
    assert "jormungandr" in tokens[0] and "serpent" in tokens[0] and "org" not in tokens[0]
    assert tokens[1] == ["god"]


def test_manifiesto_dice_que_ha_cambiado(tmp_path):
    rutas = Rutas(tmp_path, tmp_path)

    def guarda(textos):
        escribe_jsonl([{**dict.fromkeys(construir.CAMPOS), "doc_id": d, "texto": t} for d, t in textos.items()],
                      rutas.corpus)
    guarda({"a": "uno", "b": "dos"})
    construir.crea_manifiesto(rutas)
    assert not any(construir.compara_manifiesto(rutas).values())
    guarda({"a": "UNO", "c": "tres"})
    assert construir.compara_manifiesto(rutas) == {"faltan": ["b"], "sobran": ["c"], "cambiados": ["a"]}
