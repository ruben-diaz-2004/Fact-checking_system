"""
Fallos del sistema por tema de la afirmación: python -m factcheck.evaluacion.temas

Solo lee las afirmaciones y los resultados guardados: no llama a ningún modelo ni cambia el sistema. El tema lo ponen las
reglas de TEMAS, por palabras y sin revisión manual. Se escribieron leyendo solo el texto de las afirmaciones de ajuste,
antes de cruzarlas con los fallos y sin mirar las del test.
"""

import csv
import re
import unicodedata
from html import escape

from factcheck.archivos import lee_jsonl
from factcheck.evaluacion.comparacion import familia, intervalo_por_familias
from factcheck.evaluacion.generacion import ETIQUETAS, carga_afirmaciones

OTROS = "Otros episodios"
MIN_FAMILIAS = 10       # con menos afirmaciones independientes, el tema se marca como solo orientativo

# Se prueban en este orden y gana la primera que encaja. El texto llega en minúsculas y sin tildes, en inglés o en español.
TEMAS = {
    "Muertes": r"kill|\bslain\b|\bslew\b|\bdeath|\bdie[sd]?\b|\bdead\b|murder|dismember|"
               r"\bmat(o|a|aron|ado|ada|ar)\b|\bmuert[eoa]s?\b|\bmur(io|ieron)\b|\bmorir\b|asesin",
    "Parentescos y parejas": r"\b(son|sons|daughters?|father|mother|brothers?|sisters?|wife|husband|parents?|children) of\b(?! the gods)|"
                             r"'s? (son|daughter|father|mother|brother|sister|wife|husband)\b|\bby (her|his) (father|mother)\b|"
                             r"\bmarr(y|ied|ies)\b|gave birth|have a son|\bstepmother\b|\bunion\b|\bwas born\b(?! in\b)|"
                             r"\b(hij[oa]s?|padres?|madres?|herman[oa]s?|espos[oa]s?|marido|mujer) de\b(?! los dioses)|"
                             r"\bpor su (padre|madre)\b|\bcas(o|ada|ado|arse) con\b|dio a luz|madrastra",
    "Textos, nombres y palabras": r"\bwords?\b|\bmeaning\b|\bpoems?\b|\bmeter\b|\bvariant\b|\bis called\b|\bepithets?\b|dictionary|"
                                  r"\bedda\b|\bhavamal\b|compilation|\bmentioned\b|"
                                  r"\bpalabras?\b|\bsignifica|\bpoemas?\b|\bmetro\b|\bse llama\b|\bepitetos?\b|diccionario|recopilacion|\bmenciona",
    "Transformaciones": r"\btook the form\b|\bturned into\b|transform|\bguise\b|disguise|"
                        r"\btomo la forma\b|\btomado la forma\b|\bse convirtio en\b|convertid[oa]s? en|disfra[zc]",
    "Objetos": r"amulet|pendant|necklace|armlet|\blyre\b|\bhammer\b|\bcomb\b|\bgloves\b|\bbox\b|\bquoit\b|\bgolden\b|\bhorse\b|\bcoin\b|"
               r"\bsword\b|\bspear\b|\bring\b|sceptre|"
               r"amuleto|colgante|collar|brazalete|\blira\b|martillo|\bpeine\b|guantes|\bcaja\b|\bdisco\b|dorad[oa]|\bde oro\b|"
               r"\bcaballo\b|\bmoneda\b|\bespada\b|\blanza\b|\banillo\b|\bcetro\b",
    "Dioses: funciones y rasgos": r"\bgod of\b|\bgod in\b|\b(sun|moon|sky|storm|trickster|serpent) god|\bgoddess\b|\bdeity\b|associated with|spirits? in\b|"
                                  r"\bdios(a)? (de|del|solar|lunar|germanico)\b|\bdeidad\b|asociad[oa]|espiritus?\b",
    "Culto, arte y arqueología": r"temple|statue|\brites?\b|sacrific|\bgames\b|\bdepict|decorated|propitiated|\bprayed\b|\bimages\b|festival|synagogue|purify|"
                                 r"templo|estatua|\britos?\b|sacrifici|\bjuegos\b|represent|decorad|propici|\brezo\b|\bimagenes\b|sinagoga|purific",
    "Combates y pruebas": r"\bfought\b|\bfight|\bbattle\b|\bcombat\b|\bstruck\b|defeat|\bwar\b|"
                          r"\bluch(o|a|aron|ar)\b|\bcombat|\bbatalla\b|\bvencio\b|derrot|\bguerra\b",
    "Lugares y viajes": r"\btown\b|\bcity\b|\bisland|\brivers?\b|\bcoast\b|\bcave\b|\blocated\b|\bfounded\b|\bborn in\b|\bvisited\b|\bmountain\b|\bhills\b|"
                        r"\blake\b|\bshores?\b|\bsail(ed|ing)\b|\bjourney|"
                        r"\bciudad\b|\bpueblo\b|\bislas?\b|\brios?\b|\bcosta\b|\bcueva\b|\bsituad|\bfundo\b|\bnacio en\b|\bvisita|\bmontes?\b|\bcolinas\b|"
                        r"\blago\b|\borillas?\b|\bnaveg|\bviaj",
}


def tema_de(texto):
    limpio = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c)).replace("’", "'")
    return next((t for t, patron in TEMAS.items() if re.search(patron, limpio)), OTROS)


def asigna(afirmaciones):
    """
    aid -> tema. La verdadera, la falsa y las traducciones de una misma query son una familia y llevan todas el tema de la
    primera, que en el ajuste es la verdadera en inglés: si no, un cambio de palabra las separaría.
    """
    por_familia = {}
    for a in afirmaciones:
        por_familia.setdefault(familia(a), tema_de(a["afirmacion"]))
    return {a["aid"]: por_familia[familia(a)] for a in afirmaciones}


def acuerdo_entre_idiomas(afirmaciones):
    """(coinciden, total): si las reglas dan el mismo tema a una afirmación en inglés y a su traducción."""
    texto = {a["aid"]: a["afirmacion"] for a in afirmaciones}
    parejas = [(t, texto[aid + "_es"]) for aid, t in texto.items() if aid + "_es" in texto]
    return sum(tema_de(a) == tema_de(b) for a, b in parejas), len(parejas)


def cuenta(registros, afirmaciones):
    """
    tema -> afirmaciones, familias, etiquetas, fallos e intervalo del 95 % de la proporción de fallos. Solo cuentan las
    etiquetas que el sistema puede dar: las «depende» del test son fallos seguros y van aparte.
    """
    temas, veredicto = asigna(afirmaciones), {r["aid"]: r["veredicto"] for r in registros}
    salida = {}
    for t in [*TEMAS, OTROS]:
        todas = [a for a in afirmaciones if temas[a["aid"]] == t]
        suyas = [a for a in todas if a["etiqueta"] in ETIQUETAS]
        falla = [veredicto[a["aid"]] != a["etiqueta"] for a in suyas]
        salida[t] = {"n": len(suyas), "familias": len({familia(a) for a in suyas}), "fallos": sum(falla), "depende": len(todas) - len(suyas),
                     "etiquetas": [sum(a["etiqueta"] == e for a in suyas) for e in ETIQUETAS],
                     "fallos_por_etiqueta": [sum(f and a["etiqueta"] == e for a, f in zip(suyas, falla)) for e in ETIQUETAS],
                     "intervalo": intervalo_por_familias(falla, [familia(a) for a in suyas]) if suyas else None}
    return salida


def en_orden(ajuste):
    """De más a menos proporción de fallos en el ajuste, con «Otros» al final."""
    con_datos = [t for t in ajuste if ajuste[t]["n"]]
    return sorted(con_datos, key=lambda t: (t == OTROS, -ajuste[t]["intervalo"][0], t))


def porcentaje(v):
    return f"{100 * v:.0f} %"


def tabla(ajuste, test):
    def fila(nombre, a, t, marca=""):
        media, inf, sup = a["intervalo"]
        partes = " / ".join(f"{f} de {n}" for f, n in zip(a["fallos_por_etiqueta"], a["etiquetas"]))
        return (f"| {nombre}{marca} | {a['n']} ({a['familias']}) | {a['fallos']} | {porcentaje(media)} [{100 * inf:.0f}; {100 * sup:.0f}] | {partes} | "
                f"{t['fallos']} de {t['n']} | {t['depende']} |")
    lineas = ["| Tema | Ajuste: afirmaciones (independientes) | Fallos | % de fallos [IC 95 %] | Fallos en verdaderas / falsas / sin información "
              "| Test: fallos | Test: «depende», aparte |", "|---|---|---|---|---|---|---|"]
    lineas += [fila(t, ajuste[t], test[t], " *" if ajuste[t]["familias"] < MIN_FAMILIAS else "") for t in en_orden(ajuste)]
    return "\n".join(lineas)


def grafico(ajuste, total):
    """SVG: un punto por tema con su intervalo, y la media del sistema como referencia. Hueco si hay pocas afirmaciones."""
    azul, tinta, suave, rejilla, fondo = "#2a78d6", "#1f1f1e", "#5f5e5a", "#e4e3de", "#ffffff"
    temas, izquierda, ancho, alto_fila, arriba = en_orden(ajuste), 330, 450, 36, 96
    abajo = arriba + alto_fila * len(temas)

    def x(v):
        return izquierda + ancho * v

    def texto(px, py, contenido, tamano=14, color=tinta, ancla="start", peso="normal"):
        return (f'<text x="{px:.1f}" y="{py:.1f}" font-size="{tamano}" fill="{color}" text-anchor="{ancla}" '
                f'font-weight="{peso}">{escape(contenido)}</text>')

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="860" height="{abajo + 84}" viewBox="0 0 860 {abajo + 84}" '
         'font-family="Segoe UI, Helvetica, Arial, sans-serif" role="img" aria-label="Porcentaje de fallos del sistema por tema">',
         f'<rect width="100%" height="100%" fill="{fondo}"/>',
         texto(20, 32, "Fallos del sistema por tema de la afirmación", 18, peso="600"),
         texto(20, 54, "Afirmaciones de ajuste. Punto: % de fallos; línea: intervalo del 95 %; n: afirmaciones", 13, suave)]
    for v in (0, 0.25, 0.5, 0.75, 1):
        s += [f'<line x1="{x(v):.1f}" y1="{arriba}" x2="{x(v):.1f}" y2="{abajo}" stroke="{rejilla}"/>',
              texto(x(v), abajo + 20, porcentaje(v), 12, suave, "middle")]
    s += [f'<line x1="{x(total):.1f}" y1="{arriba - 4}" x2="{x(total):.1f}" y2="{abajo}" stroke="{suave}" stroke-dasharray="4 4"/>',
          texto(x(total), arriba - 11, f"Todas: {porcentaje(total)}", 12, suave, "middle")]
    for i, t in enumerate(temas):
        y, d = arriba + alto_fila * (i + 0.5), ajuste[t]
        media, inf, sup = d["intervalo"]
        pocas = d["familias"] < MIN_FAMILIAS
        s += [texto(izquierda - 74, y + 5, t + (" *" if pocas else ""), ancla="end"),
              texto(izquierda - 16, y + 5, f"n = {d['n']}", 12, suave, "end"),
              f'<line x1="{x(inf):.1f}" y1="{y}" x2="{x(sup):.1f}" y2="{y}" stroke="{azul}" stroke-width="2" stroke-linecap="round"/>',
              f'<circle cx="{x(media):.1f}" cy="{y}" r="5" fill="{fondo if pocas else azul}" stroke="{azul}" stroke-width="2"/>',
              texto(x(max(sup, media)) + 12, y + 5, porcentaje(media), 13)]
    s += [texto(20, abajo + 48, f"* Punto hueco: menos de {MIN_FAMILIAS} afirmaciones independientes. Con tan pocas, el dato es solo orientativo.", 12, suave),
          texto(20, abajo + 66, "Temas asignados por reglas de palabras, sin revisión manual.", 12, suave), "</svg>"]
    return "\n".join(s) + "\n"


def main():
    from factcheck.config import carga_config
    rutas = carga_config().rutas
    ajuste, test = carga_afirmaciones(rutas), carga_afirmaciones(rutas, "afirmaciones_test.jsonl")
    en_ajuste = cuenta(lee_jsonl(rutas.resultados / "final.jsonl"), ajuste)
    en_test = cuenta(lee_jsonl(rutas.resultados / "test_final.jsonl"), test)
    total = sum(d["fallos"] for d in en_ajuste.values()) / len(ajuste)

    with open(rutas.resultados / "temas.csv", "w", encoding="utf-8", newline="") as f:
        salida = csv.writer(f, lineterminator="\n")
        salida.writerow(["conjunto", "aid", "tema"])
        for nombre, afirmaciones in (("ajuste", ajuste), ("test", test)):
            salida.writerows([nombre, aid, t] for aid, t in asigna(afirmaciones).items())
    figura = rutas.raiz / "docs" / "figuras" / "fallos_por_tema.svg"
    figura.parent.mkdir(parents=True, exist_ok=True)
    figura.write_text(grafico(en_ajuste, total), encoding="utf-8")

    print(tabla(en_ajuste, en_test))
    for nombre, d in (("Ajuste", en_ajuste), ("Test", en_test)):
        print(f"\n{nombre}: {sum(x['fallos'] for x in d.values())} fallos de {sum(x['n'] for x in d.values())}")
    coinciden, parejas = acuerdo_entre_idiomas(ajuste)
    print(f"Mismo tema en inglés y en español: {coinciden} de {parejas}")


if __name__ == "__main__":
    main()
