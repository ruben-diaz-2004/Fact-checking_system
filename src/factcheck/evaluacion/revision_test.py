"""
Hoja de la revisión a mano del conjunto de test y construcción del conjunto final.

    crea_hoja   escribe un Excel con las candidatas que revisa una persona, que se abre también en Google Sheets
    lee_hoja    lee la hoja revisada (.xlsx, o .csv descargado de Google Sheets)
    valida      busca errores en la hoja y junta lo decidido a mano con el voto unánime de las demás
    acuerdo     compara lo que dice la persona con los tres revisores automáticos
    elige       se queda con las mismas de cada etiqueta e idioma

La hoja no lleva el veredicto propuesto, ni los votos, ni por qué está cada fila (ver revisores.py).
Lleva fragmentos de las fuentes, con derechos de autor: no se sube al repositorio.
"""

import csv
import math
import random
import re
from collections import Counter

from factcheck.evaluacion.propuestas_test import ETIQUETAS_TEST, IDIOMAS
from factcheck.evaluacion.revisores import DESCARTAR, N_FRAGMENTOS, VEREDICTOS, mayoria

PESTANA = "Revisión"
FUENTES = {"clasicos": "texto clásico", "whe": "World History Encyclopedia", "wikipedia": "Wikipedia",
           "youtube": "YouTube"}
REVISION = ["veredicto", "afirmacion_corregida"]        # lo único que se rellena
COLUMNAS = ["codigo", "afirmacion", *REVISION, "original_en_ingles",
            *(f"{c}_{n}" for n in range(1, N_FRAGMENTOS + 1) for c in ("fragmento", "documento"))]
ANCHOS = {"codigo": 8, "afirmacion": 36, "veredicto": 17, "afirmacion_corregida": 28, "original_en_ingles": 28,
          "fragmento": 75, "documento": 24}
CABECERA = 3            # fila de los títulos: encima van las instrucciones y la cuenta de revisadas

INSTRUCCIONES = """\
QUÉ HACER: lee la afirmación y los tres fragmentos, y elige un «veredicto» en la lista (columna amarilla). Manda lo que dicen los fragmentos, no lo que recuerdes del mito. Si uno se corta a medias, abre el documento con su enlace.
   • verdadero: un fragmento lo dice y ninguno lo contradice.   • falso: un fragmento dice algo incompatible y ninguno lo apoya; que no lo mencione no basta.
   • depende: un fragmento lo dice y otro lo contradice, y hablan del mismo personaje (no de dos con el mismo nombre).
   • sin_informacion: se entiende, pero los fragmentos no permiten decidir.
   • descartar: no se entiende sola, no tiene sentido, mezcla varios hechos, está tan mal escrita que no tiene arreglo, o ningún veredicto se puede defender.
SI ESTÁ MAL ESCRITA O MAL TRADUCIDA pero tiene arreglo: escribe la frase entera en «afirmacion_corregida», sin cambiar lo que afirma. El veredicto es el de la frase corregida. Si está bien, déjala vacía.
NO: no la pruebes con «factcheck verifica» (el test se cierra antes de evaluar), no mires data/processed/revisores, no cambies los códigos y no borres filas."""


def crea_hoja(candidatas, motivos, clave, coleccion, ruta):
    """Escribe la hoja con las candidatas de 'motivos', en el orden de sus códigos (al azar). No pisa una que ya exista."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    if ruta.exists():
        raise ValueError(f"Ya existe {ruta}: muévela antes, para no perder lo revisado.")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    por_id = {c["id"]: c for c in candidatas}
    filas = [(codigo, por_id[d["id"]], d["chunks"]) for codigo, d in sorted(clave.items()) if d["id"] in motivos]
    arriba = Alignment(wrap_text=True, vertical="top")
    amarillo, titulo = PatternFill("solid", fgColor="FFF9E5"), {True: "FFE599", False: "D9E2F3"}
    letras = {c: get_column_letter(i) for i, c in enumerate(COLUMNAS, 1)}
    ultima = CABECERA + len(filas)

    libro = Workbook()
    hoja = libro.active
    hoja.title = PESTANA
    hoja["A1"] = INSTRUCCIONES
    hoja["A1"].alignment, hoja["A1"].font = arriba, Font(size=9)
    hoja.merge_cells(f"A1:{letras['fragmento_1']}1")
    hoja.row_dimensions[1].height = 125
    rango = f"{letras['veredicto']}{CABECERA + 1}:{letras['veredicto']}{ultima}"
    hoja["A2"] = f'="Revisadas: "&COUNTIF({rango},"?*")&" de {len(filas)}"'
    hoja["A2"].font = Font(bold=True)
    hoja.merge_cells(f"A2:{letras['afirmacion']}2")
    for columna, letra in letras.items():
        hoja.column_dimensions[letra].width = ANCHOS[re.sub(r"_\d$", "", columna)]
        celda = hoja[f"{letra}{CABECERA}"]
        celda.value, celda.font = columna, Font(bold=True)
        celda.fill = PatternFill("solid", fgColor=titulo[columna in REVISION])

    for n, (codigo, c, chunks) in enumerate(filas, CABECERA + 1):
        valores = {"codigo": codigo, "afirmacion": c["afirmacion"],
                   "original_en_ingles": c["afirmacion_en"] if c["idioma"] == "es" else ""}
        lineas = 4
        for k, chunk in enumerate(chunks, 1):
            f = coleccion.fragmentos[coleccion.fila_de_chunk[chunk]]
            valores[f"fragmento_{k}"] = f["texto"]
            valores[f"documento_{k}"] = f"{f['titulo']} ({FUENTES[f['fuente']]})"
            hoja[f"{letras[f'documento_{k}']}{n}"].hyperlink = f["url"]
            # Unos 88 caracteres por línea con este ancho y letra de 9
            lineas = max(lineas, sum(math.ceil(max(len(p), 1) / 88) for p in f["texto"].split("\n")))
        lineas = max(lineas, *(math.ceil(len(valores[x]) / (ANCHOS[x] * 0.9)) + 2 for x in ("afirmacion", "original_en_ingles")))
        for columna, letra in letras.items():
            celda = hoja[f"{letra}{n}"]
            celda.alignment = arriba
            celda.font = Font(size=9 if columna[:3] in ("fra", "ori", "doc") else 11,
                              color="0563C1" if celda.hyperlink else None, underline="single" if celda.hyperlink else None)
            if columna in REVISION:
                celda.fill = amarillo
            if valores.get(columna):
                celda.value = valores[columna]
                celda.data_type = "s"       # texto siempre: que un "=" del principio no se lea como fórmula
        hoja.row_dimensions[n].height = min(409, 12.5 * lineas + 6)      # 409 es el máximo de Excel

    lista = DataValidation(type="list", formula1=f'"{",".join(VEREDICTOS)}"', allow_blank=True, showErrorMessage=True)
    lista.add(rango)
    hoja.add_data_validation(lista)
    hoja.freeze_panes = f"C{CABECERA + 1}"
    libro.save(ruta)


def lee_hoja(ruta):
    """Las filas de la hoja revisada, con su número de fila en 'fila'."""
    if not ruta.is_file():
        raise ValueError(f"{ruta} no es un archivo: indica la hoja revisada (.xlsx o .csv).")
    if ruta.suffix.lower() == ".csv":
        with open(ruta, encoding="utf-8-sig", newline="") as f:
            tabla = list(csv.reader(f))
    else:
        from openpyxl import load_workbook
        libro = load_workbook(ruta, read_only=True, data_only=True)
        if PESTANA not in libro.sheetnames:
            raise ValueError(f"{ruta.name} no tiene la pestaña '{PESTANA}'")
        tabla = [list(f) for f in libro[PESTANA].iter_rows(values_only=True)]
        libro.close()
    # Los títulos no están en la primera fila: encima van las instrucciones
    cabecera = next((n for n, celdas in enumerate(tabla) if {"codigo", *REVISION} <= set(celdas)), None)
    if cabecera is None:
        raise ValueError(f"{ruta.name}: no encuentro la fila de títulos con las columnas {['codigo', *REVISION]}")
    filas = []
    for n, celdas in enumerate(tabla[cabecera + 1:], cabecera + 2):
        f = {c: str(v).strip() if v is not None else "" for c, v in zip(tabla[cabecera], celdas) if c}
        if f["codigo"]:
            f["veredicto"] = f["veredicto"].lower().replace(" ", "_").replace("ó", "o")
            filas.append({**f, "fila": n})
        elif any(f[c] for c in REVISION):
            raise ValueError(f"{ruta.name}: la fila {n} está rellena, pero le falta el código")
    return filas


def normaliza(texto):
    return " ".join(re.findall(r"\w+", texto.lower()))


def fragmentos_de_apoyo(candidata, etiqueta, votos, chunks, coleccion):
    """
    Los fragmentos que sostienen la etiqueta final: los de la candidata si la etiqueta es la propuesta; si no, los que
    citaron los revisores que votaron esa etiqueta, y si no hay, los tres que se leyeron.
    """
    if etiqueta == "sin_informacion":
        return []           # no hay documento que la resuelva
    citados = Counter(k for v in votos if v["veredicto"] == etiqueta for k in v["chunks"])
    opciones = [candidata["chunks"] if etiqueta == candidata["etiqueta"] else [], [k for k, _ in citados.most_common()], chunks]
    documentos = 2 if etiqueta == "depende" else 1
    for apoyo in opciones:
        if len({coleccion.documento(coleccion.fila_de_chunk[k]) for k in apoyo}) >= documentos:
            return list(apoyo)
    return None


def valida(filas, candidatas, motivos, votos, clave, coleccion, ajuste):
    """
    Devuelve (aprobadas, errores). De las que revisa una persona solo se aprueban aquellas en que coincide con la mayoría
    de los revisores: las discutidas quedan fuera. Las demás llevan el voto unánime. Los textos salen de las candidatas originales, así que un cambio por error en la hoja no afecta.
    """
    por_id, errores, aprobadas = {c["id"]: c for c in candidatas}, [], []
    codigos = {d["id"]: codigo for codigo, d in clave.items()}
    esperados = {codigos[i] for i in motivos}
    veces = Counter(f["codigo"] for f in filas)
    errores += [f"{i}: aparece {n} veces en la hoja" for i, n in veces.items() if n > 1]
    errores += [f"{i}: ese código no es de esta hoja" for i in veces if i not in esperados]
    if esperados - set(veces):
        errores.append(f"No están en la hoja: {', '.join(sorted(esperados - set(veces)))}")
    vacias = [str(f["fila"]) for f in filas if not f["veredicto"]]
    if vacias:
        errores.append(f"Faltan {len(vacias)} por revisar, en las filas {', '.join(vacias)}")
    decidido = {}
    for f in filas:
        if f["codigo"] not in esperados or not f["veredicto"]:
            continue
        if f["veredicto"] not in VEREDICTOS:
            errores.append(f"Fila {f['fila']}, {f['codigo']}: veredicto '{f['veredicto']}'; tiene que ser uno de {VEREDICTOS}")
            continue
        decidido[clave[f["codigo"]]["id"]] = (f["veredicto"], f["afirmacion_corregida"], f"Fila {f['fila']}, {f['codigo']}")

    vistos = {normaliza(a["afirmacion"]): a["aid"] for a in ajuste}
    for i, c in por_id.items():
        if i in motivos and i not in decidido:
            continue        # ya está en los errores
        etiqueta, corregida, donde = decidido.get(i) or (mayoria(votos[i])[0], "", f"Sin revisar a mano, {codigos[i]}")
        if etiqueta == DESCARTAR or etiqueta != mayoria(votos[i])[0]:
            continue
        chunks = clave[codigos[i]]["chunks"]
        perdidos = [k for k in [*c["chunks"], *chunks] if k not in coleccion.fila_de_chunk]
        if perdidos:
            errores.append(f"{donde}: estos fragmentos no están en el corpus: {perdidos}")
            continue
        apoyo = fragmentos_de_apoyo(c, etiqueta, votos[i], chunks, coleccion)
        if apoyo is None:
            errores.append(f"{donde}: 'depende' necesita dos documentos, y solo hay uno")
            continue
        texto = corregida or c["afirmacion"]
        otra = vistos.setdefault(normaliza(texto), codigos[i])
        if otra != codigos[i]:
            errores.append(f"{donde}: repite la afirmación {otra}")
        docs = list(dict.fromkeys(coleccion.documento(coleccion.fila_de_chunk[k]) for k in apoyo))
        aprobadas.append({"aid": i, "afirmacion": texto, "idioma": c["idioma"], "etiqueta": etiqueta, "origen": "test",
                          "qid": i, "relevant_ids": docs, "source_chunk": apoyo[0] if apoyo else "", "source_chunks": apoyo,
                          "fuente": coleccion.fragmentos[coleccion.fila_de_chunk[apoyo[0]]]["fuente"] if apoyo else "",
                          "corregida": texto != c["afirmacion"] or etiqueta != c["etiqueta"],
                          "revisada_por": "persona_y_revisores" if i in motivos else "tres_revisores"})
    return aprobadas, errores


def wilson(aciertos, total, z=1.96):
    """Intervalo de confianza del 95 % de una proporción, válido también con pocos casos."""
    if not total:
        return (0.0, 1.0)
    p, d = aciertos / total, 1 + z * z / total
    centro, ancho = p + z * z / (2 * total), z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return (max(0.0, (centro - ancho) / d), min(1.0, (centro + ancho) / d))


def acuerdo(filas, motivos, votos, clave):
    """
    motivo -> cuántas veces la persona dice lo mismo que la mayoría de los revisores. El que vale como medida es el de
    "muestra", elegida al azar entre las unánimes: estima cuánto fiarse de las que no revisa nadie a mano.
    """
    salida = {m: {"iguales": 0, "total": 0} for m in ("muestra", "sin_unanimidad", "contra_la_propuesta")}
    for f in filas:
        i = clave[f["codigo"]]["id"]
        salida[motivos[i]]["total"] += 1
        salida[motivos[i]]["iguales"] += f["veredicto"] == mayoria(votos[i])[0]
    discutidas = sum(d["total"] - d["iguales"] for d in salida.values())
    m = salida["muestra"]
    m["acuerdo"] = m["iguales"] / m["total"] if m["total"] else 0.0
    m["ic95"] = wilson(m["iguales"], m["total"])
    return {**salida, "candidatas": len(votos), "revisadas_a_mano": len(motivos), "solo_revisores": len(votos) - len(motivos),
            "excluidas_por_desacuerdo": discutidas}


def recuento(afirmaciones):
    return Counter((a["etiqueta"], a["idioma"]) for a in afirmaciones)


def elige(aprobadas, por_grupo=9, semilla=0):
    """por_grupo afirmaciones de cada etiqueta e idioma, al azar entre las aprobadas. Devuelve (elegidas, faltan)."""
    azar, elegidas, faltan = random.Random(semilla), [], {}
    for etiqueta in ETIQUETAS_TEST:
        for idioma in IDIOMAS:
            grupo = sorted((a for a in aprobadas if (a["etiqueta"], a["idioma"]) == (etiqueta, idioma)), key=lambda a: a["aid"])
            if len(grupo) < por_grupo:
                faltan[etiqueta, idioma] = por_grupo - len(grupo)
            elegidas += azar.sample(grupo, min(por_grupo, len(grupo)))
    return sorted(elegidas, key=lambda a: a["aid"]), faltan
