"""
La respuesta que ve el usuario, en su idioma. La usan igual la terminal y la API.

Si no hay información se muestra una frase fija, y no la explicación del LLM, que podría rellenar con lo que
sabe por su cuenta.
"""

import textwrap

from factcheck.verificacion.verificador import SIN_INFORMACION

TEXTOS = {
    "es": {"verdadero": "VERDADERO", "falso": "FALSO", "sin_informacion": "SIN INFORMACIÓN", None: "ERROR",
           "titulo_afirmacion": "Afirmación", "titulo_veredicto": "Veredicto", "titulo_prueba": "Prueba",
           "titulo_fuentes": "Fuentes", "sin_citas": "(El modelo no ha citado ningún fragmento.)",
           "sin_info": "No he encontrado información en las fuentes para confirmar o desmentir esta afirmación.",
           "error": "El modelo no ha dado una respuesta válida.",
           "clasicos": "texto clásico", "whe": "World History Encyclopedia", "wikipedia": "Wikipedia",
           "youtube": "YouTube"},
    "en": {"verdadero": "TRUE", "falso": "FALSE", "sin_informacion": "NOT ENOUGH INFORMATION", None: "ERROR",
           "titulo_afirmacion": "Claim", "titulo_veredicto": "Verdict", "titulo_prueba": "Evidence",
           "titulo_fuentes": "Sources", "sin_citas": "(The model did not cite any passage.)",
           "sin_info": "I have not found information in the sources to confirm or refute this claim.",
           "error": "The model did not give a valid answer.",
           "clasicos": "classical text", "whe": "World History Encyclopedia", "wikipedia": "Wikipedia",
           "youtube": "YouTube"},
}


def enlace(fragmento):
    """URL de la fuente; en los vídeos, en el segundo en que empieza el fragmento."""
    url = fragmento.get("url") or ""
    if fragmento["fuente"] == "youtube" and url and fragmento.get("segundo") is not None:
        url += ("&" if "?" in url else "?") + f"t={fragmento['segundo']}s"
    return url


def para_usuario(r):
    """Diccionario con lo que se enseña de una respuesta (listo para JSON)."""
    t = TEXTOS[r.idioma]
    salida = {"afirmacion": r.afirmacion, "idioma": r.idioma, "veredicto": r.veredicto,
              "veredicto_texto": t[r.veredicto], "explicacion": r.explicacion, "prueba": r.prueba, "fuentes": [],
              "modelo": r.modelo, "segundos": round(r.t_busqueda + r.t_llm, 2)}
    if r.veredicto is None or r.veredicto == SIN_INFORMACION:
        return {**salida, "explicacion": t["error"] if r.veredicto is None else t["sin_info"], "prueba": ""}
    for n in r.citas:
        f = r.fragmentos[n - 1]
        salida["fuentes"].append({
            "numero": n, "titulo": f["titulo"], "fuente": t[f["fuente"]], "tipo_fuente": f.get("tipo_fuente"),
            "seccion": f["seccion"] if f["fuente"] != "youtube" else "", "url": enlace(f),
            "chunk_id": f["chunk_id"], "fragmento": f["texto"]})
    return salida


def como_texto(datos, palabras=50):
    """La respuesta de para_usuario como texto para la terminal."""
    t = TEXTOS[datos["idioma"]]
    lineas = [f"{t['titulo_afirmacion']}: {datos['afirmacion']}",
              f"{t['titulo_veredicto']}: {datos['veredicto_texto']}", textwrap.fill(datos["explicacion"], 100)]
    if datos["prueba"]:
        lineas.append(textwrap.fill(f"{t['titulo_prueba']}: «{datos['prueba']}»", 100, subsequent_indent="    "))
    if datos["veredicto"] in ("verdadero", "falso"):
        lineas.append(f"\n{t['titulo_fuentes']}:")
        if not datos["fuentes"]:
            lineas.append("  " + t["sin_citas"])
    for f in datos["fuentes"]:
        seccion = f", {f['seccion']}" if f["seccion"] else ""
        lineas.append(f"  [{f['numero']}] {f['titulo']} ({f['fuente']}{seccion}) {f['url']}")
        trozo = " ".join(f["fragmento"].split()[:palabras])
        lineas.append(textwrap.fill(f"«{trozo}…»", 100, initial_indent=" " * 6, subsequent_indent=" " * 6))
    return "\n".join(lineas)
