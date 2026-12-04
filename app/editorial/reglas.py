"""Reglas editoriales como datos (sin código): esquema, validación y búsqueda.

Una regla detecta con uno de estos métodos (`deteccion.tipo`):
  * palabra  — formas literales (el formulario de «Nueva regla»);
  * regex    — expresión regular (opción avanzada), con protección contra
               patrones de costo exponencial;
  * funcion  — una comprobación registrada en el núcleo (funciones.py), por su
               nombre. Un paquete nunca trae código propio.

Los ejemplos de cada regla (`ejemplos.incorrectos` / `ejemplos.correctos`) se
ejecutan como pruebas al guardarla, al importarla y en la batería general.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

CLASES = ("error_normativo", "sugerencia_estilo", "preferencia_editorial", "alerta_interpretacion")
ACCIONES_INICIALES = ("comentario", "alerta")      # una regla nueva nunca empieza como «cambio»
RIESGOS = ("bajo", "medio", "alto")
TIPOS_DETECCION = ("palabra", "regex", "funcion")
REGIONES = ("cuerpo", "titulos", "resumen", "tabla", "cita_bloque", "referencia")
ZONAS_TEXTO = ("cita_textual", "url", "doi", "correo")
ESTADOS_IMPL = ("borrador", "implementada", "archivada")
ESTADOS_VALID = ("sin_validar", "validada_pruebas", "validada_editorial")
TIPOS_FUENTE = ("APA", "ADAP", "RAE", "FUNDEU", "REVISTA", "OBSERVADO", "OTRA")
RE_ID = re.compile(r"^[A-Z][A-Z0-9-]*(\.[A-Z0-9_]+)+$")
ZONAS_POR_DEFECTO = {"aplica": ["cuerpo", "titulos", "resumen", "tabla"],
                     "excluye": ["cita_textual", "cita_bloque", "referencia", "url", "doi", "correo"]}
MAX_PATRON = 400
LETRA = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ"


class ErrorRegla(ValueError):
    pass


@dataclass
class Hallazgo:
    ini: int
    fin: int
    sugerencias: list[str] = field(default_factory=list)
    mensaje: str = ""


# --------------------------------------------------------------- validación
_ANIDADO = re.compile(r"\((?:[^()\\]|\\.)*[+*}](?:[^()\\]|\\.)*\)[+*{]")


def validar_regex(patron: str) -> re.Pattern:
    if not isinstance(patron, str) or not patron:
        raise ErrorRegla("La expresión regular está vacía.")
    if len(patron) > MAX_PATRON:
        raise ErrorRegla(f"La expresión regular es demasiado larga (máximo {MAX_PATRON} caracteres).")
    if _ANIDADO.search(patron):
        raise ErrorRegla("La expresión tiene cuantificadores anidados, p. ej. (a+)+: puede tardar "
                         "muchísimo en ciertos textos. Reescribila sin anidar repeticiones.")
    try:
        rx = re.compile(patron)
    except re.error as e:
        raise ErrorRegla(f"La expresión regular no es válida: {e}")
    for prueba in ("a" * 3000 + "!", "a " * 1500 + "!", "(" * 500 + "a" * 500):
        t0 = time.perf_counter()
        rx.search(prueba)
        if time.perf_counter() - t0 > 0.25:
            raise ErrorRegla("La expresión tarda demasiado en textos largos: simplificala.")
    return rx


def validar(regla: dict, funciones_registradas: set[str] | None = None) -> dict:
    """Valida y completa una regla. Devuelve la regla normalizada o lanza ErrorRegla."""
    if not isinstance(regla, dict):
        raise ErrorRegla("La regla debe ser un objeto.")
    r = dict(regla)
    errores = []
    if not RE_ID.match(str(r.get("id", ""))):
        errores.append("El identificador debe tener la forma PAQUETE.GRUPO.NOMBRE, en mayúsculas "
                       "(p. ej., RE-ESTILO.LEXICO.SOCIOECOLOGICO).")
    for campo in ("nombre", "descripcion"):
        if not str(r.get(campo, "")).strip():
            errores.append(f"Falta «{campo}».")
    r.setdefault("clase", "preferencia_editorial")
    if r["clase"] not in CLASES:
        errores.append(f"Clase no válida: {r['clase']}.")
    r.setdefault("categoria", "estilo")
    r.setdefault("riesgo", "medio")
    if r["riesgo"] not in RIESGOS:
        errores.append(f"Riesgo no válido: {r['riesgo']}.")
    r.setdefault("accion_predeterminada", "comentario")
    if r["accion_predeterminada"] not in ACCIONES_INICIALES:
        errores.append("La acción inicial de una regla es «comentario» o «alerta» (nunca «cambio»: "
                       "eso se decide en el tablero, después de probarla).")
    r.setdefault("activa_por_defecto", True)
    r.setdefault("estado_implementacion", "implementada")
    r.setdefault("estado_validacion", "sin_validar")
    if r["estado_implementacion"] not in ESTADOS_IMPL:
        errores.append("Estado de implementación no válido.")
    if r["estado_validacion"] not in ESTADOS_VALID:
        errores.append("Estado de validación no válido.")
    fuente = r.get("fuente") or {}
    if fuente and fuente.get("tipo") not in TIPOS_FUENTE:
        errores.append(f"Tipo de fuente no válido: {fuente.get('tipo')}.")
    zonas = r.get("zonas") or {}
    r["zonas"] = {"aplica": list(zonas.get("aplica", ZONAS_POR_DEFECTO["aplica"])),
                  "excluye": list(zonas.get("excluye", ZONAS_POR_DEFECTO["excluye"]))}
    for z in r["zonas"]["aplica"]:
        if z not in REGIONES:
            errores.append(f"Región desconocida en «aplica»: {z}.")
    for z in r["zonas"]["excluye"]:
        if z not in REGIONES + ZONAS_TEXTO:
            errores.append(f"Zona desconocida en «excluye»: {z}.")
    d = r.get("deteccion") or {}
    tipo = d.get("tipo")
    if tipo not in TIPOS_DETECCION:
        errores.append("La detección debe ser «palabra», «regex» o «funcion».")
    elif tipo == "palabra":
        formas = [f for f in d.get("formas", []) if str(f).strip()]
        if not formas:
            errores.append("Escribí al menos una palabra o expresión para detectar.")
    elif tipo == "regex":
        patrones = d.get("patrones") or ([{"patron": d.get("patron")}] if d.get("patron") else [])
        if not patrones:
            errores.append("Falta la expresión regular.")
        for p in patrones:
            try:
                validar_regex(p.get("patron") if isinstance(p, dict) else p)
            except ErrorRegla as e:
                errores.append(str(e))
    elif tipo == "funcion":
        nombre = d.get("nombre")
        if funciones_registradas is not None and nombre not in funciones_registradas:
            errores.append(f"La función «{nombre}» no está registrada en el núcleo.")
    for clave in ("codigo", "script", "python", "javascript"):
        if clave in r or clave in d:
            errores.append("Un paquete no puede contener código.")
    ej = r.get("ejemplos") or {}
    r["ejemplos"] = {"incorrectos": list(ej.get("incorrectos", [])), "correctos": list(ej.get("correctos", []))}
    if tipo in ("palabra", "regex") and not r["ejemplos"]["incorrectos"]:
        errores.append("Agregá al menos un ejemplo que deba generar la observación.")
    if errores:
        raise ErrorRegla(" ".join(errores))
    return r


# ----------------------------------------------------------------- búsqueda
@dataclass
class Compilada:
    regla: dict
    patrones: list[tuple[re.Pattern, str | None, str | None]]   # (rx, sugerencia, mensaje)


def compilar(regla: dict) -> Compilada:
    d = regla["deteccion"]
    sug = regla.get("sugerencia")
    if d["tipo"] == "palabra":
        banderas = re.I if d.get("ignorar_mayusculas", True) else 0
        completa = d.get("palabra_completa", True)
        formas = sorted({str(f) for f in d["formas"] if str(f).strip()}, key=len, reverse=True)
        cuerpo = "|".join(re.escape(f) for f in formas)
        patron = f"(?<![{LETRA}0-9])(?:{cuerpo})(?![{LETRA}0-9])" if completa else f"(?:{cuerpo})"
        return Compilada(regla, [(re.compile(patron, banderas), sug, None)])
    if d["tipo"] == "regex":
        banderas = re.I if d.get("ignorar_mayusculas") else 0
        patrones = d.get("patrones") or [{"patron": d["patron"], "sugerencia": d.get("sugerencia", sug)}]
        salida = []
        for p in patrones:
            p = p if isinstance(p, dict) else {"patron": p}
            salida.append((re.compile(p["patron"], banderas), p.get("sugerencia", sug), p.get("mensaje")))
        return Compilada(regla, salida)
    return Compilada(regla, [])


def buscar(c: Compilada, texto: str) -> list[Hallazgo]:
    salida = []
    for rx, sug, msj in c.patrones:
        for m in rx.finditer(texto):
            ini, fin = (m.start("m"), m.end("m")) if "m" in rx.groupindex else m.span()
            if fin <= ini:
                continue
            sugerencias = []
            if sug is not None:
                try:
                    sugerencias = [m.expand(sug)] if "\\" in sug else [sug]
                except (re.error, IndexError):
                    sugerencias = [sug]
            salida.append(Hallazgo(ini, fin, sugerencias, msj or ""))
    return salida


def aplica_en(regla: dict, elemento, ini: int, fin: int) -> bool:
    """¿La regla se aplica a ese tramo, según sus zonas?"""
    z = regla.get("zonas") or ZONAS_POR_DEFECTO
    if elemento.region not in z["aplica"]:
        return False
    return not (elemento.zonas_en(ini, fin) & set(z["excluye"]))
