"""
Hojas de revisión del conjunto de test y construcción del conjunto final.

    hojas       reparte las candidatas en un Excel por persona, que se abre también en Google Sheets
    lee_hojas   lee las hojas revisadas (.xlsx, o .csv descargado de la pestaña "Revisión")
    valida      busca errores: decisiones sin rellenar, etiquetas que no existen, duplicados, fuentes que faltan
    elige       se queda con las mismas de cada etiqueta e idioma

Las hojas llevan fragmentos de las fuentes, con derechos de autor: no se suben al repositorio.
"""

import csv
import random
import re
from collections import Counter, defaultdict

from factcheck.evaluacion.propuestas_test import ETIQUETAS_TEST, IDIOMAS

DECISIONES = ["aceptar", "corregir", "descartar"]
PESTANA = "Revisión"
FUENTES = {"clasicos": "texto clásico", "whe": "World History Encyclopedia", "wikipedia": "Wikipedia",
           "youtube": "YouTube"}
N_FRAGMENTOS = 3
REVISION = ["decision", "etiqueta_final", "afirmacion_corregida", "comentario"]
COLUMNAS = ["id", "afirmacion", "idioma", "etiqueta_propuesta", "pista", *REVISION,
            *(f"{c}_{n}" for n in range(1, N_FRAGMENTOS + 1) for c in ("fragmento", "fuente", "documento", "chunk"))]
ANCHOS = {"id": 7, "afirmacion": 42, "idioma": 8, "etiqueta_propuesta": 16, "pista": 48, "decision": 13,
          "etiqueta_final": 16, "afirmacion_corregida": 38, "comentario": 30, "fragmento": 75, "fuente": 18,
          "documento": 32, "chunk": 20}

INSTRUCCIONES = [
    ("Qué hay que hacer", None),
    (None, "Cada fila es una afirmación escrita por un LLM (gemma3:4b). Hay que decidir si vale para el test y si su "
           "etiqueta es correcta, leyendo los fragmentos de la derecha. Unas 40 filas por persona, a 2-3 minutos cada una."),
    (None, "1. Lee la afirmación y la etiqueta propuesta. La columna «pista» dice por qué se propuso: puede estar equivocada."),
    (None, "2. Comprueba el fragmento 1 (y los demás si los hay). Manda lo que dicen las fuentes, no lo que recuerdes del mito."),
    (None, "3. Elige en «decision»: aceptar, corregir o descartar."),
    (None, "4. Si eliges corregir, cambia «etiqueta_final» (si la etiqueta está mal) o escribe la frase entera en "
           "«afirmacion_corregida» (si la redacción está mal), o las dos cosas."),
    (None, "5. No cambies las columnas id, documento y chunk, ni borres filas. No pruebes las afirmaciones en el sistema: "
           "el test tiene que cerrarse antes."),
    ("Etiquetas", None),
    ("verdadero", "Una fuente dice lo mismo que la afirmación y ninguna de las que se muestran lo contradice."),
    ("falso", "Una fuente dice algo incompatible: otro padre, otro lugar, otro resultado. Que no lo mencione no basta."),
    ("depende", "Una fuente dice lo mismo que la afirmación y otra algo incompatible. Las dos versiones tienen que estar en "
                "los fragmentos. Ojo: dos personajes distintos con el mismo nombre no son dos versiones."),
    ("sin_informacion", "Ninguna fuente permite decidir. Los fragmentos son los más parecidos que se han encontrado: comprueba "
                        "que no la resuelven. Si dudas, búscala con: factcheck busca \"...\" (solo busca, no da veredicto)."),
    ("Cuándo descartar", None),
    (None, "Es trivial o la sabe todo el mundo; no se entiende sin leer el fragmento; mezcla varios hechos; copia el texto casi "
           "palabra por palabra; habla del libro o del vídeo y no del mito; es absurda; o no estás seguro de la etiqueta."),
    ("Cuándo corregir", None),
    (None, "La idea es buena, pero hay un nombre mal traducido, una frase poco natural o una etiqueta equivocada. "
           "En español, usa los nombres habituales (Odiseo, Heracles, Júpiter)."),
    ("Al terminar", None),
    (None, "Descarga la hoja como .xlsx (Archivo > Descargar) y déjala en la carpeta factcheck_revision con su mismo nombre."),
]


def pista(candidata):
    """Por qué se propuso y, si está traducida, el original en inglés, para comprobar nombres y sentido."""
    original = f"\nOriginal en inglés: {candidata['afirmacion_en']}" if candidata["idioma"] == "es" else ""
    return motivo(candidata) + original


def motivo(candidata):
    c = candidata
    if c["etiqueta"] == "sin_informacion":
        return "No se ha encontrado en el corpus. Los fragmentos son lo más parecido."
    frase = " // ".join(f"[{n}] «{f}»" for n, f in enumerate(c["frases"], 1))
    if c["etiqueta"] == "falso":
        return f"Según la fuente: {c['dato']}\n{frase}"
    return (f"{c['dato']}\n" if c["dato"] else "") + frase


def fila(candidata, coleccion):
    valores = {"id": candidata["id"], "afirmacion": candidata["afirmacion"], "idioma": candidata["idioma"],
               "etiqueta_propuesta": candidata["etiqueta"], "pista": pista(candidata)}
    for n, chunk in enumerate(candidata["chunks"][:N_FRAGMENTOS], 1):
        f = coleccion.fragmentos[coleccion.fila_de_chunk[chunk]]
        valores.update({f"fragmento_{n}": f["texto"], f"fuente_{n}": FUENTES[f["fuente"]],
                        f"documento_{n}": f"{f['titulo']} ({f['doc_id']})\n{f['url']}", f"chunk_{n}": chunk})
    return [valores.get(c, "") for c in COLUMNAS]


def reparte(candidatas, personas, semilla=0):
    """Reparte por igual cada grupo de etiqueta e idioma, y baraja el orden de cada persona."""
    azar, grupos = random.Random(semilla), defaultdict(list)
    for c in candidatas:
        grupos[c["etiqueta"], c["idioma"]].append(c)
    partes, turno = {p: [] for p in personas}, 0
    for grupo in grupos.values():
        azar.shuffle(grupo)
        for c in grupo:
            partes[personas[turno % len(personas)]].append(c)
            turno += 1
    for parte in partes.values():
        azar.shuffle(parte)
    return partes


def hojas(candidatas, coleccion, personas, carpeta):
    """Escribe revision_<persona>.xlsx. No pisa una hoja que ya exista: puede tener trabajo hecho."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    rutas = {p: carpeta / f"revision_{p}.xlsx" for p in personas}
    existentes = [r.name for r in rutas.values() if r.exists()]
    if existentes:
        raise ValueError(f"Ya existen {existentes} en {carpeta}: muévelas antes, para no perder lo revisado.")
    carpeta.mkdir(parents=True, exist_ok=True)
    arriba = Alignment(wrap_text=True, vertical="top")
    for persona, parte in reparte(candidatas, personas).items():
        libro = Workbook()
        guia = libro.active
        guia.title = "Instrucciones"
        guia.column_dimensions["A"].width, guia.column_dimensions["B"].width = 20, 110
        for titulo, texto in INSTRUCCIONES:
            guia.append([titulo, texto])
            guia.cell(guia.max_row, 1).font = Font(bold=True, size=11 if texto else 13)
            guia.cell(guia.max_row, 2).alignment = arriba

        hoja = libro.create_sheet(PESTANA)
        hoja.append(COLUMNAS)
        for c in parte:
            hoja.append(fila(c, coleccion))
        for i, columna in enumerate(COLUMNAS, 1):
            hoja.column_dimensions[get_column_letter(i)].width = ANCHOS[re.sub(r"_\d$", "", columna)]
            hoja.cell(1, i).font = Font(bold=True)
            hoja.cell(1, i).fill = PatternFill("solid", fgColor="FFE599" if columna in REVISION else "D9E2F3")
        for celdas in hoja.iter_rows(min_row=2):
            hoja.row_dimensions[celdas[0].row].height = 210
            for celda in celdas:
                celda.alignment = arriba
                if COLUMNAS[celda.column - 1] in REVISION:
                    celda.fill = PatternFill("solid", fgColor="FFF9E5")
        for columna, opciones in (("decision", DECISIONES), ("etiqueta_final", ETIQUETAS_TEST)):
            lista = DataValidation(type="list", formula1=f'"{",".join(opciones)}"', allow_blank=True, showErrorMessage=True)
            letra = get_column_letter(COLUMNAS.index(columna) + 1)
            lista.add(f"{letra}2:{letra}{len(parte) + 1}")
            hoja.add_data_validation(lista)
        hoja.freeze_panes = "C2"
        libro.active = 0
        libro.save(rutas[persona])
        print(f"{rutas[persona]}: {len(parte)} afirmaciones")


def lee_hojas(carpeta):
    """Las filas de todas las hojas de la carpeta, con el nombre del archivo en 'hoja'."""
    filas = []
    for ruta in sorted([*carpeta.glob("*.xlsx"), *carpeta.glob("*.csv")]):
        if ruta.name.startswith("~$"):          # archivo temporal de Excel
            continue
        if ruta.suffix == ".csv":
            with open(ruta, encoding="utf-8-sig", newline="") as f:
                tabla = list(csv.reader(f))
        else:
            from openpyxl import load_workbook
            libro = load_workbook(ruta, read_only=True, data_only=True)
            if PESTANA not in libro.sheetnames:
                raise ValueError(f"{ruta.name} no tiene la pestaña '{PESTANA}'")
            tabla = [list(f) for f in libro[PESTANA].iter_rows(values_only=True)]
            libro.close()
        faltan = {"id", *REVISION} - set(tabla[0])
        if faltan:
            raise ValueError(f"{ruta.name}: faltan las columnas {sorted(faltan)}")
        for celdas in tabla[1:]:
            f = {c: str(v).strip() if v is not None else "" for c, v in zip(tabla[0], celdas) if c}
            if f["id"]:
                filas.append({**f, "hoja": ruta.name})
    return filas


def normaliza(texto):
    return " ".join(re.findall(r"\w+", texto.lower()))


def valida(filas, candidatas, coleccion, ajuste):
    """
    Devuelve (aprobadas, errores). Los textos y las fuentes salen de las candidatas originales, no de la hoja, así
    que un cambio por error en esas columnas no afecta.
    """
    por_id, errores, aprobadas = {c["id"]: c for c in candidatas}, [], []
    veces = Counter(f["id"] for f in filas)
    errores += [f"{i}: aparece {n} veces en las hojas" for i, n in veces.items() if n > 1]
    faltan = sorted(set(por_id) - set(veces))
    if faltan:
        errores.append(f"No están en ninguna hoja: {faltan}")
    vistos = {normaliza(a["afirmacion"]): a["aid"] for a in ajuste}
    for f in filas:
        donde = f"{f['hoja']}, {f['id']}"
        c, decision, final = por_id.get(f["id"]), f["decision"].lower(), f["etiqueta_final"].lower().replace(" ", "_")
        if c is None:
            errores.append(f"{donde}: ese id no es de ninguna candidata")
            continue
        if decision not in DECISIONES:
            errores.append(f"{donde}: decisión '{f['decision']}'; tiene que ser una de {DECISIONES}")
            continue
        if final and final not in ETIQUETAS_TEST:
            errores.append(f"{donde}: etiqueta '{f['etiqueta_final']}'; tiene que ser una de {ETIQUETAS_TEST}")
            continue
        if decision == "descartar":
            continue
        etiqueta, texto = final or c["etiqueta"], f["afirmacion_corregida"] or c["afirmacion"]
        cambia = etiqueta != c["etiqueta"] or texto != c["afirmacion"]
        if decision == "aceptar" and cambia:
            errores.append(f"{donde}: dice aceptar, pero cambia la etiqueta o el texto; pon corregir")
        if decision == "corregir" and not cambia:
            errores.append(f"{donde}: dice corregir, pero no cambia nada")
        perdidos = [k for k in c["chunks"] if k not in coleccion.fila_de_chunk]
        if perdidos:
            errores.append(f"{donde}: estos fragmentos no están en el corpus: {perdidos}")
            continue
        docs = list(dict.fromkeys(coleccion.documento(coleccion.fila_de_chunk[k]) for k in c["chunks"]))
        if etiqueta == "depende" and len(docs) < 2:
            errores.append(f"{donde}: 'depende' necesita dos documentos, y solo hay uno")
        otra = vistos.setdefault(normaliza(texto), f["id"])
        if otra != f["id"]:
            errores.append(f"{donde}: repite la afirmación {otra}")
        # "Sin información" no tiene documento que la resuelva
        apoyo = [] if etiqueta == "sin_informacion" else c["chunks"]
        aprobadas.append({"aid": f["id"], "afirmacion": texto, "idioma": c["idioma"], "etiqueta": etiqueta,
                          "origen": "test", "qid": f["id"], "relevant_ids": docs if apoyo else [],
                          "source_chunk": apoyo[0] if apoyo else "", "source_chunks": apoyo,
                          "fuente": coleccion.fragmentos[coleccion.fila_de_chunk[apoyo[0]]]["fuente"] if apoyo else "",
                          "corregida": decision == "corregir"})
    return aprobadas, errores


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
