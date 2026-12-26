"""
Descarga los subtítulos en inglés de los vídeos de data/youtube_seleccion.csv y los
convierte en documentos del corpus. No descarga ningún vídeo, solo los subtítulos.

- Si el vídeo tiene subtítulos hechos por personas, se usan esos; si no, los
  automáticos de YouTube (peor calidad: sin puntuación y con algún error).
- Cada documento es un vídeo. El texto se divide en bloques de unos 30 segundos
  marcados como secciones "== t=125 ==" (segundo 125). Así troceo.py sabe en qué
  segundo empieza cada fragmento y el sistema podrá citar "minuto 2:05".
- Se puede interrumpir con Ctrl+C y retomar: los subtítulos ya descargados se saltan.

IMPORTANTE: ejecutar en un ordenador personal (YouTube bloquea las IP de la nube).
"""

import json
import re
import time

import pandas as pd
from tqdm import tqdm

from factcheck.archivos import escribe_jsonl

SEGUNDOS_POR_BLOQUE = 30
PAUSA = 2   # segundos entre vídeos, para no saturar a YouTube


def descargar_subtitulos(carpeta, video_id):
    """
    Descarga los subtítulos en inglés de un vídeo (formato json3, con marcas de tiempo).
    Devuelve "manuales", "automaticos" o None si el vídeo no tiene subtítulos en inglés.
    """
    from yt_dlp import YoutubeDL
    opciones = {
        "skip_download": True,               # nada de vídeo
        "writesubtitles": True,              # subtítulos hechos por personas...
        "writeautomaticsub": True,           # ...y, si no los hay, los automáticos
        "subtitleslangs": ["en", "en-US", "en-GB"],
        "subtitlesformat": "json3",
        "outtmpl": str(carpeta / "%(id)s.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "sleep_interval_subtitles": 1,
    }
    with YoutubeDL(opciones) as ydl:
        info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=True)
    manuales = set((info or {}).get("subtitles") or {})
    pedidos = set((info or {}).get("requested_subtitles") or {})
    if not pedidos:
        return None
    return "manuales" if pedidos & manuales else "automaticos"


def fichero_subs(carpeta, video_id):
    """Ruta del fichero de subtítulos descargado (el idioma puede ser en, en-US o en-GB)."""
    encontrados = sorted(carpeta.glob(f"{video_id}.en*.json3"))
    return encontrados[0] if encontrados else None


def leer_json3(ruta):
    """Lee un json3 de YouTube y devuelve una lista de (segundo, texto)."""
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    frases = []
    for evento in datos.get("events", []):
        texto = "".join(seg.get("utf8", "") for seg in evento.get("segs", []) or [])
        texto = re.sub(r"\[[^\]]*\]", " ", texto)          # [Music], [Applause]...
        texto = " ".join(texto.replace("\n", " ").split())
        if texto:
            frases.append((evento.get("tStartMs", 0) / 1000, texto))
    return frases


def a_texto_con_bloques(frases):
    """
    Junta los subtítulos en bloques de unos SEGUNDOS_POR_BLOQUE segundos, cada uno con
    una cabecera "== t=SEGUNDO ==" para que el troceo sepa dónde empieza cada fragmento.
    """
    bloques, actual, inicio = [], [], None
    for segundo, texto in frases:
        if inicio is None:
            inicio = segundo
        if segundo - inicio >= SEGUNDOS_POR_BLOQUE and actual:
            bloques.append(f"== t={int(inicio)} ==\n{' '.join(actual)}")
            actual, inicio = [], segundo
        actual.append(texto)
    if actual:
        bloques.append(f"== t={int(inicio)} ==\n{' '.join(actual)}")
    return "\n\n".join(bloques)


def descarga(rutas):
    """Descarga los subtítulos que falten de los vídeos seleccionados."""
    carpeta = rutas.raw / "youtube" / "subs"
    carpeta.mkdir(parents=True, exist_ok=True)
    seleccion, errores = pd.read_csv(rutas.datos / "youtube_seleccion.csv"), []
    for v in tqdm(seleccion.itertuples(), total=len(seleccion), desc="YouTube"):
        meta = carpeta / f"{v.video_id}.meta.json"
        if meta.exists():
            continue
        try:
            tipo = descargar_subtitulos(carpeta, v.video_id)
            meta.write_text(json.dumps({"subtitulos": tipo}), encoding="utf-8")
        except Exception as e:      # vídeo privado, borrado, bloqueo...: se sigue con los demás
            errores.append(f"{v.video_id} {v.titulo[:50]}: {str(e)[:100]}")
        time.sleep(PAUSA)
    print(f"YouTube: {len(errores)} errores (repite el comando para reintentarlos)" if errores else "YouTube: sin errores")
    for e in errores[:10]:
        print(f"  {e}")


def procesa(rutas):
    """Subtítulos -> data/processed/youtube.jsonl (un documento por vídeo)."""
    carpeta, docs = rutas.raw / "youtube" / "subs", []
    for v in pd.read_csv(rutas.datos / "youtube_seleccion.csv").itertuples():
        ruta, meta = fichero_subs(carpeta, v.video_id), carpeta / f"{v.video_id}.meta.json"
        if ruta is None or not meta.exists():
            continue
        texto = a_texto_con_bloques(leer_json3(ruta))
        if len(texto.split()) < 50:
            continue
        docs.append({"doc_id": f"yt_{v.video_id}", "titulo": v.titulo, "obra": v.canal, "autor": v.canal,
                     "tipo_fuente": "divulgativa", "nivel": v.nivel, "mitologia": v.mitologia, "url": v.url,
                     "subtitulos": json.loads(meta.read_text(encoding="utf-8"))["subtitulos"], "texto": texto})
    escribe_jsonl(docs, rutas.processed / "youtube.jsonl")
    print(f"YouTube: {len(docs)} documentos")
