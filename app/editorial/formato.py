"""Perfiles de formato (paquete RE-FORMATO): verificar y aplicar sobre una copia.

El perfil es un JSON editable. Lo que el perfil deja en `null` está «sin
definir» y no genera observaciones (D-011: solo se verifica lo que fijan las
normas de la revista).

Aplicar:
  * se modifican solo propiedades de párrafo y la tipografía base (fuente y
    tamaño); nunca cursivas, negritas, superíndices ni enlaces;
  * solo en párrafos cuya clasificación no es incierta;
  * siempre en una copia nueva; al terminar se comprueba que el texto sea
    idéntico y que se conserven las marcas de cursiva, negrita y superíndice.
"""

from __future__ import annotations

import copy
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.run import Run

from . import modelo as md
from .funciones import registrar
from .reglas import Hallazgo

RAIZ = Path(__file__).resolve().parent.parent.parent
PERFIL_INICIAL = RAIZ / "config" / "perfiles_formato" / "re.json"

PROPIEDADES = {
    # propiedad: (nombre legible, tolerancia, se puede aplicar)
    "fuente": ("fuente", None, True),
    "tamano": ("tamaño (pt)", 0.5, True),
    "alineacion": ("alineación", None, True),
    "interlineado": ("interlineado (múltiplo)", 0.05, True),
    "sangria_primera_cm": ("sangría de primera línea (cm; negativa = francesa)", 0.06, True),
    "sangria_izquierda_cm": ("sangría izquierda (cm)", 0.06, True),
    "espacio_antes_pt": ("espaciado anterior (pt)", 0.5, True),
    "espacio_despues_pt": ("espaciado posterior (pt)", 0.5, True),
    "negrita": ("negrita", None, False),
    "cursiva": ("cursiva", None, False),
}
NOMBRES_ELEMENTO = {"cuerpo": "texto normal", "titulo": "título del artículo", "encabezado1": "encabezado de nivel 1",
                    "encabezado2": "encabezado de nivel 2", "encabezado3": "encabezados de nivel 3 a 5",
                    "referencia": "referencias", "cita_bloque": "citas en bloque", "resumen": "resumen",
                    "palabras_clave": "palabras clave", "epigrafe": "epígrafes de tablas y figuras"}


def cargar_perfil(ruta: Path = PERFIL_INICIAL) -> dict:
    return json.loads(ruta.read_text(encoding="utf8"))


def validar_perfil(p: dict) -> dict:
    errores = []
    if not isinstance(p.get("elementos"), dict):
        errores.append("El perfil necesita «elementos».")
    for el, props in (p.get("elementos") or {}).items():
        if el not in NOMBRES_ELEMENTO:
            errores.append(f"Elemento desconocido: {el}.")
            continue
        for k, v in props.items():
            if k not in PROPIEDADES:
                errores.append(f"Propiedad desconocida en {el}: {k}.")
            elif v is not None and k in ("negrita", "cursiva") and not isinstance(v, bool):
                errores.append(f"{el}.{k} debe ser verdadero o falso.")
            elif v is not None and k not in ("fuente", "alineacion", "negrita", "cursiva") \
                    and not isinstance(v, (int, float)):
                errores.append(f"{el}.{k} debe ser un número.")
            elif k == "alineacion" and v not in (None, "izquierda", "centro", "derecha", "justificado"):
                errores.append(f"{el}.alineacion no válida: {v}.")
    if errores:
        raise ValueError(" ".join(errores))
    return p


def valor_encontrado(e, prop):
    f = e.formato
    if prop == "negrita":
        return f["negrita_total"]
    if prop == "cursiva":
        return f["cursiva_total"]
    return f.get(prop)


def coincide(prop, encontrado, esperado) -> bool:
    if esperado is None:
        return True
    if encontrado is None:
        return False
    tol = PROPIEDADES[prop][1]
    if prop == "fuente":
        return str(encontrado).lower() == str(esperado).lower()
    if tol is not None:
        try:
            return abs(float(encontrado) - float(esperado)) <= tol
        except (TypeError, ValueError):
            return False
    return encontrado == esperado


def fmt(v) -> str:
    if isinstance(v, bool):
        return "sí" if v else "no"
    if isinstance(v, float):
        return f"{v:g}".replace(".", ",")
    return str(v)


def paquete_desde_perfil(perfil: dict) -> dict:
    """Las reglas del paquete RE-FORMATO se derivan del perfil vigente."""
    reglas = []
    fuente = {"tipo": "REVISTA", "titulo": "Normas para autores de Revista de Ejemplo (ficticias)",
              "verificada": True}
    for el, props in perfil.get("elementos", {}).items():
        for prop, valor in props.items():
            if valor is None:
                continue
            reglas.append({
                "id": f"RE-FORMATO.{el.upper()}.{prop.upper()}",
                "nombre": f"{NOMBRES_ELEMENTO[el].capitalize()}: {PROPIEDADES[prop][0]}",
                "descripcion": f"{NOMBRES_ELEMENTO[el].capitalize()}: {PROPIEDADES[prop][0]} = {fmt(valor)}.",
                "clase": "preferencia_editorial", "categoria": "formato", "riesgo": "medio",
                "accion_predeterminada": "alerta", "fuente": fuente,
                "deteccion": {"tipo": "funcion", "nombre": "formato.elemento",
                              "parametros": {"elemento": el, "propiedad": prop}},
                "estado_validacion": "validada_pruebas"})
    extras = [
        ("PAGINA.TAMANO", "Tamaño de página", "formato.pagina", {"aspecto": "tamano"}, "pagina"),
        ("PAGINA.MARGENES", "Márgenes", "formato.pagina", {"aspecto": "margenes"}, "pagina"),
        ("TEXTO.EXTENSION", "Extensión del artículo", "formato.texto", {"aspecto": "extension"}, "texto"),
        ("TEXTO.RESUMEN", "Extensión del resumen", "formato.texto", {"aspecto": "resumen"}, "texto"),
        ("TEXTO.PALABRAS_CLAVE", "Cantidad de palabras clave", "formato.texto", {"aspecto": "palabras_clave"}, "texto"),
        ("EVITAR.SUBRAYADO", "Evitar subrayados", "formato.evitar", {"aspecto": "subrayado"}, "evitar"),
        ("EVITAR.MAYUSCULAS", "Evitar mayúsculas sostenidas", "formato.evitar", {"aspecto": "mayusculas"}, "evitar"),
    ]
    for rid, nombre, func, params, seccion in extras:
        if seccion in perfil:
            reglas.append({"id": f"RE-FORMATO.{rid}", "nombre": nombre, "descripcion": nombre + " según el perfil.",
                           "clase": "preferencia_editorial", "categoria": "formato", "riesgo": "bajo",
                           "accion_predeterminada": "alerta", "fuente": fuente,
                           "deteccion": {"tipo": "funcion", "nombre": func, "parametros": params},
                           "estado_validacion": "validada_pruebas"})
    return {"id": "RE-FORMATO", "nombre": perfil.get("nombre", "Formato de la revista"),
            "version": perfil.get("version", "1.0.0"), "descripcion": "Derivado del perfil de formato vigente.",
            "solo_lectura": True, "reglas": reglas}


def _primer_tramo(e) -> Hallazgo:
    t = e.texto
    fin = len(t) - len(t.lstrip()) + len((t.split() or [" "])[0])
    return Hallazgo(len(t) - len(t.lstrip()), max(fin, 1))


@registrar("formato.elemento")
def verificar_elemento(modelo, regla, ctx, elemento, propiedad):
    perfil = ctx.get("perfil_formato") or {}
    esperado = (perfil.get("elementos", {}).get(elemento) or {}).get(propiedad)
    if esperado is None:
        return []
    malos = [e for e in modelo.de_tipo(elemento) if e.certeza != "baja" and not e.en_tabla
             and not coincide(propiedad, valor_encontrado(e, propiedad), esperado)]
    if not malos:
        return []
    vistos = Counter(fmt(valor_encontrado(e, propiedad)) for e in malos)
    nums = ", ".join(str(e.n) for e in malos[:15]) + ("…" if len(malos) > 15 else "")
    h = _primer_tramo(malos[0])
    h.mensaje = (f"{len(malos)} párrafo(s) de {NOMBRES_ELEMENTO[elemento]} con {PROPIEDADES[propiedad][0]} "
                 f"distinto de {fmt(esperado)} (encontrado: {', '.join(f'{k} ×{v}' for k, v in vistos.most_common(3))}). "
                 f"Párrafos: {nums}.")
    h.sugerencias = []
    return [(malos[0], h)]


@registrar("formato.pagina")
def verificar_pagina(modelo, regla, ctx, aspecto):
    perfil = (ctx.get("perfil_formato") or {}).get("pagina") or {}
    pag = getattr(modelo, "pagina", None)
    if not pag or not modelo.elementos:
        return []
    e = modelo.elementos[0]
    if aspecto == "tamano" and perfil.get("tamano") == "A4":
        if abs(pag["ancho_cm"] - 21) > 0.1 or abs(pag["alto_cm"] - 29.7) > 0.1:
            h = _primer_tramo(e)
            h.mensaje = f"Página de {fmt(pag['ancho_cm'])} × {fmt(pag['alto_cm'])} cm; se espera A4 (21 × 29,7 cm)."
            return [(e, h)]
    if aspecto == "margenes" and perfil.get("margenes_cm") is not None:
        esp = perfil["margenes_cm"]
        if any(abs(m - esp) > 0.05 for m in pag["margenes_cm"]):
            h = _primer_tramo(e)
            h.mensaje = (f"Márgenes {', '.join(fmt(m) for m in pag['margenes_cm'])} cm (sup., inf., izq., der.); "
                         f"se espera {fmt(esp)} cm en los cuatro lados.")
            return [(e, h)]
    return []


@registrar("formato.texto")
def verificar_texto(modelo, regla, ctx, aspecto):
    perfil = (ctx.get("perfil_formato") or {}).get("texto") or {}
    if not modelo.elementos:
        return []
    if aspecto == "extension" and perfil.get("extension_palabras"):
        mn, mx = perfil["extension_palabras"]
        n = sum(len(e.texto.split()) for e in modelo.elementos)
        if not mn <= n <= mx:
            e = modelo.elementos[0]
            h = _primer_tramo(e)
            h.mensaje = (f"El documento tiene {n} palabras (cuerpo, tablas y referencias; las notas al pie no se "
                         f"cuentan todavía). La revista pide entre {mn} y {mx}.")
            return [(e, h)]
    if aspecto == "resumen" and perfil.get("resumen_palabras"):
        mn, mx = perfil["resumen_palabras"]
        for e in modelo.de_tipo("resumen"):
            t = e.texto.split(":", 1)[1] if ":" in e.texto[:15] else e.texto
            n = len(t.split())
            if not mn <= n <= mx:
                h = _primer_tramo(e)
                h.mensaje = f"El resumen tiene {n} palabras; la revista pide entre {mn} y {mx}."
                return [(e, h)]
    if aspecto == "palabras_clave" and perfil.get("palabras_clave_max"):
        for e in modelo.de_tipo("palabras_clave"):
            t = e.texto.split(":", 1)[1] if ":" in e.texto[:20] else e.texto
            n = len([x for x in t.replace(";", ",").split(",") if x.strip()])
            if n > perfil["palabras_clave_max"]:
                h = _primer_tramo(e)
                h.mensaje = f"Hay {n} palabras clave; la revista admite hasta {perfil['palabras_clave_max']}."
                return [(e, h)]
    return []


@registrar("formato.evitar")
def verificar_evitar(modelo, regla, ctx, aspecto):
    perfil = (ctx.get("perfil_formato") or {}).get("evitar") or {}
    if not perfil.get(aspecto):
        return []
    salida = []
    import re
    for e in modelo.elementos:
        if aspecto == "subrayado" and e.formato.get("subrayado") and not any(t == "url" for *_, t in e.zonas):
            h = _primer_tramo(e)
            h.mensaje = "El párrafo tiene texto subrayado (la revista pide evitarlo)."
            salida.append((e, h))
        if aspecto == "mayusculas":
            for m in re.finditer(r"\b[A-ZÁÉÍÓÚÑ]{4,}(?:\s+[A-ZÁÉÍÓÚÑ]{2,}){2,}\b", e.texto):
                salida.append((e, Hallazgo(m.start(), m.end(), [], "Mayúsculas sostenidas (la revista pide evitarlas).")))
    return salida


def tabla(modelo, perfil: dict) -> list[dict]:
    """Resumen por elemento y propiedad para el informe (encontrado / esperado)."""
    filas = []
    pag = getattr(modelo, "pagina", None)
    pp = perfil.get("pagina") or {}
    if pag and pp.get("tamano") == "A4":
        filas.append({"aspecto": "Tamaño de página", "encontrado": f"{fmt(pag['ancho_cm'])} × {fmt(pag['alto_cm'])} cm",
                      "esperado": "A4 (21 × 29,7 cm)",
                      "ok": abs(pag["ancho_cm"] - 21) < 0.1 and abs(pag["alto_cm"] - 29.7) < 0.1})
    if pag and pp.get("margenes_cm") is not None:
        filas.append({"aspecto": "Márgenes (sup., inf., izq., der.)",
                      "encontrado": ", ".join(fmt(m) + " cm" for m in pag["margenes_cm"]),
                      "esperado": f"{fmt(pp['margenes_cm'])} cm en los cuatro lados",
                      "ok": all(abs(m - pp["margenes_cm"]) <= 0.05 for m in pag["margenes_cm"])})
    for el, props in perfil.get("elementos", {}).items():
        elems = [e for e in modelo.de_tipo(el) if e.certeza != "baja" and not e.en_tabla]
        if not elems:
            continue
        for prop, esp in props.items():
            if esp is None:
                continue
            c = Counter(fmt(valor_encontrado(e, prop)) for e in elems)
            ok = all(coincide(prop, valor_encontrado(e, prop), esp) for e in elems)
            filas.append({"aspecto": f"{NOMBRES_ELEMENTO[el].capitalize()}: {PROPIEDADES[prop][0]}",
                          "encontrado": "; ".join(f"{k}: {v}" for k, v in c.most_common(4)),
                          "esperado": fmt(esp), "ok": ok, "elemento": el, "propiedad": prop,
                          "aplicable": PROPIEDADES[prop][2], "parrafos": len(elems)})
    return filas


# ------------------------------------------------------------------ aplicar
ALINEACION = {"izquierda": WD_ALIGN_PARAGRAPH.LEFT, "centro": WD_ALIGN_PARAGRAPH.CENTER,
              "derecha": WD_ALIGN_PARAGRAPH.RIGHT, "justificado": WD_ALIGN_PARAGRAPH.JUSTIFY}
MARCAS = ("w:b", "w:i", "w:vertAlign", "w:smallCaps", "w:hyperlink", "w:fldSimple", "w:instrText")


def _conteo_marcas(datos: bytes) -> dict:
    import re
    xml = zipfile.ZipFile(io.BytesIO(datos)).read("word/document.xml").decode("utf8")
    return {m: len(re.findall(rf"<{m}[\s/>]", xml)) for m in MARCAS}


def _textos(datos: bytes) -> list[str]:
    d = docx.Document(io.BytesIO(datos))
    return [p.text for p, _ in md.parrafos_con_tabla(d)]


def aplicar(datos: bytes, perfil: dict, seleccion: list[tuple[str, str]]) -> tuple[bytes, dict]:
    """Aplica las propiedades seleccionadas [(elemento, propiedad)] y devuelve
    (bytes de la copia, informe con conteos)."""
    doc = docx.Document(io.BytesIO(datos))
    m = md.construir(doc)
    pares = list(md.parrafos_con_tabla(doc))
    aplicados = Counter()
    omitidos = Counter()
    for el, prop in seleccion:
        esp = (perfil.get("elementos", {}).get(el) or {}).get(prop)
        if esp is None or prop not in PROPIEDADES or not PROPIEDADES[prop][2]:
            continue
        for e in m.de_tipo(el):
            if e.en_tabla:
                continue
            if e.certeza == "baja":
                omitidos[f"{el}.{prop}"] += 1
                continue
            par = pares[e.n - 1][0]
            if coincide(prop, valor_encontrado(e, prop), esp):
                continue
            pf = par.paragraph_format
            if prop == "alineacion":
                pf.alignment = ALINEACION[esp]
            elif prop == "interlineado":
                pf.line_spacing = float(esp)
            elif prop == "sangria_primera_cm":
                pf.first_line_indent = Cm(float(esp))
            elif prop == "sangria_izquierda_cm":
                pf.left_indent = Cm(float(esp))
            elif prop == "espacio_antes_pt":
                pf.space_before = Pt(float(esp))
            elif prop == "espacio_despues_pt":
                pf.space_after = Pt(float(esp))
            elif prop in ("fuente", "tamano"):
                for r in par._p.iter(qn("w:r")):
                    if not r.findall(qn("w:t")):
                        continue
                    run = Run(r, par)
                    if prop == "fuente":
                        run.font.name = esp
                        rf = r.find(qn("w:rPr") + "/" + qn("w:rFonts"))
                        if rf is not None:
                            for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme"):
                                rf.attrib.pop(qn(a), None)   # el tema tendría prioridad sobre la fuente
                            rf.set(qn("w:cs"), esp)
                    else:
                        run.font.size = Pt(float(esp))
            aplicados[f"{el}.{prop}"] += 1
    salida = io.BytesIO()
    doc.save(salida)
    nuevos = salida.getvalue()
    if _textos(nuevos) != _textos(datos):
        raise RuntimeError("El texto cambió al aplicar el formato: no se guardó la copia.")
    antes, despues = _conteo_marcas(datos), _conteo_marcas(nuevos)
    if antes != despues:
        raise RuntimeError("Cambiaron marcas de cursiva, negrita, superíndice o enlaces: no se guardó la copia.")
    return nuevos, {"aplicados": dict(aplicados), "omitidos_por_certeza_baja": dict(omitidos),
                    "texto_identico": True, "marcas_conservadas": antes}


pagina = md.pagina


__all__ = ["cargar_perfil", "validar_perfil", "paquete_desde_perfil", "tabla", "aplicar", "pagina", "copy"]
