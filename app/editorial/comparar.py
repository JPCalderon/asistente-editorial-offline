"""Comparación de versiones (original ↔ corregida) y reglas candidatas (D-009).

Algoritmos convencionales de diferencias (difflib, biblioteca estándar): sin IA
ni aprendizaje automático, sin red. El resultado detallado tiene fragmentos del
texto y queda en la computadora; el resumen solo tiene conteos.

Nada entra solo al repertorio activo: una candidata se convierte en regla de
RE-ESTILO únicamente si la usuaria la aprueba, siempre como «comentario», y la
regla resultante no lleva fragmentos del artículo (sus ejemplos son sintéticos).
"""

from __future__ import annotations

import io
import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher

import docx

from . import modelo as md

TOKEN = re.compile(r"\w+|[^\w\s]|\s+")
TIPOS = ("ortotipografica", "puntuacion", "mayusculas", "ortografica", "sustitucion_lexica",
         "insercion", "eliminacion", "reformulacion")
SISTEMATIZABLES = {"ortotipografica", "puntuacion", "mayusculas", "ortografica", "sustitucion_lexica"}


def sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def textos(datos: bytes) -> list[str]:
    d = docx.Document(io.BytesIO(datos))
    return [p.text for p, _ in md.parrafos_con_tabla(d) if p.text.strip()]


def alinear(a: list[str], b: list[str], umbral: float = 0.5) -> list[tuple]:
    """Pares (i, j, similitud) entre párrafos; None si el párrafo se agregó o quitó."""
    salida = []
    sm = SequenceMatcher(None, a, b, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            salida += [(i1 + k, j1 + k, 1.0) for k in range(i2 - i1)]
            continue
        j = j1
        for i in range(i1, i2):
            mejor, mejor_j = 0.0, None
            for jj in range(j, j2):
                r = SequenceMatcher(None, a[i], b[jj], autojunk=False).ratio()
                if r > mejor:
                    mejor, mejor_j = r, jj
            if mejor_j is not None and mejor >= umbral:
                salida += [(None, jj, 0.0) for jj in range(j, mejor_j)]
                salida.append((i, mejor_j, round(mejor, 3)))
                j = mejor_j + 1
            else:
                salida.append((i, None, 0.0))
        salida += [(None, jj, 0.0) for jj in range(j, j2)]
    return salida


def clasificar(antes: str, despues: str) -> str:
    if not antes.strip() and not despues.strip():
        return "ortotipografica"
    if re.sub(r"\s", "", antes) == re.sub(r"\s", "", despues):
        return "ortotipografica"
    if not re.search(r"\w", antes + despues):
        return "puntuacion"
    if not antes.strip():
        return "insercion"
    if not despues.strip():
        return "eliminacion"
    if antes.lower() == despues.lower():
        return "mayusculas"
    if sin_tildes(antes).lower() == sin_tildes(despues).lower():
        return "ortografica"
    if len(antes.split()) == 1 and len(despues.split()) == 1 and \
            SequenceMatcher(None, antes.lower(), despues.lower()).ratio() >= 0.75:
        return "ortografica"
    if len(antes.split()) <= 3 and len(despues.split()) <= 3:
        return "sustitucion_lexica"
    return "reformulacion"


def diferencias(pa: str, pb: str) -> list[dict]:
    ta, tb = TOKEN.findall(pa), TOKEN.findall(pb)
    sm = SequenceMatcher(None, ta, tb, autojunk=False)
    ops = [o for o in sm.get_opcodes() if o[0] != "equal"]
    reformulado = len(ops) > 8 and sm.ratio() < 0.6
    salida, pos = [], 0
    inicios = []
    for t in ta:
        inicios.append(pos)
        pos += len(t)
    inicios.append(pos)
    for op, i1, i2, j1, j2 in ops:
        # Se amplía a la «palabra» completa (hasta el espacio): «25%» → «25 %».
        while i1 > 0 and j1 > 0 and ta[i1 - 1] == tb[j1 - 1] and not ta[i1 - 1].isspace():
            i1, j1 = i1 - 1, j1 - 1
        while i2 < len(ta) and j2 < len(tb) and ta[i2] == tb[j2] and not ta[i2].isspace():
            i2, j2 = i2 + 1, j2 + 1
        antes, despues = "".join(ta[i1:i2]), "".join(tb[j1:j2])
        tipo = "reformulacion" if reformulado else clasificar(antes, despues)
        ini, fin = inicios[i1], inicios[i2]
        salida.append({"antes": antes, "despues": despues, "tipo": tipo, "inicio": ini, "fin": fin,
                       "contexto": pa[max(0, ini - 40):fin + 40]})
    return salida


def generalizar(s: str) -> str:
    return re.sub(r"\d+", "<n>", s)


def comparar(datos_a: bytes, datos_b: bytes) -> dict:
    a, b = textos(datos_a), textos(datos_b)
    pares = alinear(a, b)
    cambios = []
    for i, j, sim in pares:
        if i is not None and j is not None and sim < 1.0:
            for d in diferencias(a[i], b[j]):
                d["parrafo_a"], d["parrafo_b"] = i + 1, j + 1
                cambios.append(d)
        elif i is None:
            cambios.append({"antes": "", "despues": b[j], "tipo": "insercion", "parrafo_a": None, "parrafo_b": j + 1,
                            "inicio": 0, "fin": 0, "contexto": b[j][:80], "parrafo_entero": True})
        elif j is None:
            cambios.append({"antes": a[i], "despues": "", "tipo": "eliminacion", "parrafo_a": i + 1, "parrafo_b": None,
                            "inicio": 0, "fin": len(a[i]), "contexto": a[i][:80], "parrafo_entero": True})
    patrones = patrones_de([(cambios, "\n".join(a))])
    return {"parrafos_a": len(a), "parrafos_b": len(b), "cambios": cambios, "patrones": patrones,
            "resumen": resumen(cambios, len(a), len(b))}


def resumen(cambios: list[dict], na: int, nb: int) -> dict:
    """Conteos sin texto (apto para compartir)."""
    return {"parrafos_original": na, "parrafos_corregido": nb, "cambios": len(cambios),
            "por_tipo": dict(Counter(c["tipo"] for c in cambios)),
            "sistematizables": sum(c["tipo"] in SISTEMATIZABLES for c in cambios)}


def patrones_de(lotes: list[tuple[list[dict], str]], min_frecuencia: int = 1) -> list[dict]:
    """Patrones «X → Y» entre uno o varios pares. lotes = [(cambios, texto original)]."""
    agrupados: dict[tuple, dict] = defaultdict(lambda: {"frecuencia": 0, "documentos": set(), "ejemplos": []})
    textos_orig = []
    for k, (cambios, texto) in enumerate(lotes):
        textos_orig.append(texto)
        for c in cambios:
            if c["tipo"] not in SISTEMATIZABLES or c.get("parrafo_entero"):
                continue
            antes, despues = c["antes"].strip(" "), c["despues"].strip(" ")
            if not antes or len(antes) > 60 or len(despues) > 60:
                continue
            clave = (generalizar(antes), generalizar(despues), c["tipo"])
            g = agrupados[clave]
            g["frecuencia"] += 1
            g["documentos"].add(k)
            if len(g["ejemplos"]) < 3:
                g["ejemplos"].append(c["contexto"])
    salida = []
    for (antes, despues, tipo), g in agrupados.items():
        if g["frecuencia"] < min_frecuencia:
            continue
        rx = re.compile(r"(?<!\w)" + re.escape(antes).replace("<n>", r"\d+") + r"(?!\w)" if re.match(r"\w", antes)
                        else re.escape(antes).replace("<n>", r"\d+"))
        apariciones = sum(len(rx.findall(t)) for t in textos_orig)
        aplicacion = round(min(1.0, g["frecuencia"] / apariciones), 2) if apariciones else None
        salida.append({"antes": antes, "despues": despues, "tipo": tipo, "frecuencia": g["frecuencia"],
                       "documentos": len(g["documentos"]), "apariciones_en_originales": apariciones,
                       "aplicacion": aplicacion, "ejemplos": g["ejemplos"],
                       "candidata": g["frecuencia"] >= 2 and (aplicacion or 0) >= 0.8})
    return sorted(salida, key=lambda p: (-p["candidata"], -p["frecuencia"], p["antes"]))


def regla_desde_patron(p: dict, rid: str) -> dict:
    """Regla de RE-ESTILO a partir de una candidata aprobada (sin fragmentos del artículo)."""
    antes, despues = p["antes"], p["despues"]
    ejemplo_a, ejemplo_b = antes.replace("<n>", "25"), despues.replace("<n>", "25")
    if "<n>" in antes:
        partes = antes.split("<n>")
        grupos = antes.count("<n>")
        rx = ""
        for k, parte in enumerate(partes):
            rx += re.escape(parte)
            if k < grupos:
                rx += rf"(?P<n{k}>\d+)"
        sug = despues
        for k in range(grupos):
            sug = sug.replace("<n>", rf"\g<n{k}>", 1)
        deteccion = {"tipo": "regex", "patron": rx}
        sugerencia = sug
    else:
        deteccion = {"tipo": "palabra", "formas": [antes], "palabra_completa": bool(re.match(r"\w", antes)),
                     "ignorar_mayusculas": p["tipo"] != "mayusculas"}
        sugerencia = despues
    return {"id": rid, "nombre": f"«{antes}» → «{despues}»",
            "descripcion": f"Patrón observado en correcciones de la revista: «{antes}» se corrige como «{despues}».",
            "clase": "preferencia_editorial", "categoria": "observado", "riesgo": "medio",
            "accion_predeterminada": "comentario", "deteccion": deteccion, "sugerencia": sugerencia,
            "fuente": {"tipo": "OBSERVADO", "titulo": "Comparación de versiones (patrón aprobado por la usuaria)"},
            "ejemplos": {"incorrectos": [f"Ejemplo: {ejemplo_a} aquí."], "correctos": [f"Ejemplo: {ejemplo_b} aquí."]
                         if ejemplo_b.strip() and ejemplo_b != ejemplo_a else []},
            "estado_validacion": "sin_validar"}
