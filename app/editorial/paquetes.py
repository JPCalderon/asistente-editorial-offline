"""Paquetes de reglas, diccionarios y excepciones.

  * Incluidos con el programa (solo lectura): config/paquetes/*.json (APA7, RAE,
    FUNDEU) y RE-FORMATO, que se deriva del perfil de formato vigente.
  * Propio de la revista: RE-ESTILO, editable desde la interfaz. Vive en la
    carpeta de datos, así una actualización del programa no lo pisa. Cada
    guardado crea una versión (v001, v002…) y cada regla guarda su historial.
  * Diccionarios y excepciones: cada entrada declara explícitamente a qué
    reglas afecta (no existe «todas»). Las de alcance «artículo» quedan ligadas
    a un expediente y no se exportan.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

from ..almacen import ErrorAlmacen, _candado, ahora, escribir_json, leer_json
from . import funciones, reglas as rg

RAIZ = Path(__file__).resolve().parent.parent.parent
DIR_INCLUIDOS = RAIZ / "config" / "paquetes"
DICCIONARIO_GENERAL = RAIZ / "config" / "diccionarios" / "general.json"
PAQUETE_PROPIO = "RE-ESTILO"
ALCANCES = ("general", "perfil", "articulo")
TIPOS_DICCIONARIO = ("nombres_propios", "apellidos", "toponimos", "siglas", "terminologia",
                     "extranjerismos_admitidos", "variantes_regionales", "no_alertar")


def huella(paquete: dict) -> str:
    datos = {k: v for k, v in paquete.items() if k not in ("huella", "_meta")}
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def validar_paquete(p: dict) -> dict:
    if not isinstance(p, dict) or not re.fullmatch(r"[A-Z][A-Z0-9-]{1,30}", str(p.get("id", ""))):
        raise rg.ErrorRegla("El paquete necesita un identificador en mayúsculas (p. ej., RE-ESTILO).")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(p.get("version", ""))):
        raise rg.ErrorRegla("La versión del paquete debe tener la forma 1.0.0.")
    if len(json.dumps(p)) > 2_000_000:
        raise rg.ErrorRegla("El paquete es demasiado grande (máximo 2 MB).")
    ids, salida = set(), []
    for r in p.get("reglas", []):
        r = rg.validar(r, funciones.nombres())
        if not r["id"].startswith(p["id"] + "."):
            raise rg.ErrorRegla(f"La regla {r['id']} no pertenece al paquete {p['id']}.")
        if r["id"] in ids:
            raise rg.ErrorRegla(f"Identificador repetido: {r['id']}.")
        ids.add(r["id"])
        salida.append(r)
    p = dict(p, reglas=salida)
    p["huella"] = huella(p)
    return p


def incluidos() -> list[dict]:
    salida = []
    for f in sorted(DIR_INCLUIDOS.glob("*.json")):
        p = validar_paquete(leer_json(f))
        p["solo_lectura"] = True
        salida.append(p)
    return salida


class Almacen:
    """RE-ESTILO, diccionarios y excepciones de la usuaria (carpeta de datos)."""

    def __init__(self, datos: Path):
        self.dir = datos / "paquetes" / PAQUETE_PROPIO
        self.historial = self.dir / "historial"
        self.historial.mkdir(parents=True, exist_ok=True)
        self.archivo_dic = datos / "diccionarios" / "entradas.json"
        if not (self.dir / "actual.json").exists():
            vacio = {"id": PAQUETE_PROPIO, "nombre": "Hoja de estilo de Revista de Ejemplo",
                     "version": "1.0.0", "descripcion": "Criterios propios de la revista, editables sin programar.",
                     "licencia": "Uso interno de la revista", "reglas": []}
            self._guardar_paquete(vacio, "sistema", "Paquete propio creado")
        if not self.archivo_dic.exists():
            escribir_json(self.archivo_dic, {"entradas": []})

    # -------------------------------------------------------- paquete propio
    def paquete(self) -> dict:
        return leer_json(self.dir / "actual.json")

    def _guardar_paquete(self, p: dict, usuario: str, nota: str) -> dict:
        with _candado:
            n = len(list(self.historial.glob("v*.json"))) + 1
            p = validar_paquete(p)
            mayor, menor, parche = (int(x) for x in p["version"].split("."))
            if n > 1:
                p["version"] = f"{mayor}.{menor}.{parche + 1}"
                p["huella"] = huella(p)
            p["_meta"] = {"version_guardada": f"v{n:03d}", "fecha": ahora(), "usuario": usuario, "nota": nota}
            escribir_json(self.historial / f"v{n:03d}.json", p)
            escribir_json(self.dir / "actual.json", p)
            return p["_meta"]

    def versiones(self) -> list[dict]:
        return [leer_json(f)["_meta"] | {"reglas": len(leer_json(f)["reglas"])}
                for f in sorted(self.historial.glob("v*.json"), reverse=True)]

    def guardar_regla(self, regla: dict, usuario: str, probar) -> dict:
        """Crea o modifica una regla de RE-ESTILO. `probar(regla)` ejecuta sus ejemplos."""
        regla = copy.deepcopy(regla)
        regla.pop("historial", None)
        if not str(regla.get("id", "")).startswith(PAQUETE_PROPIO + "."):
            raise ErrorAlmacen(f"Las reglas propias empiezan con «{PAQUETE_PROPIO}.».")
        try:
            regla = rg.validar(regla, funciones.nombres())
        except rg.ErrorRegla as e:
            raise ErrorAlmacen(str(e))
        prueba = probar(regla)
        if not prueba["ok"]:
            fallas = [x["texto"] for x in prueba["resultados"] if not x["ok"]]
            raise ErrorAlmacen("Los ejemplos de prueba no dan el resultado esperado: "
                               + " · ".join(f"«{t}»" for t in fallas[:5])
                               + ". Ajustá la regla o los ejemplos y volvé a probar.")
        regla["estado_validacion"] = regla.get("estado_validacion") if regla.get(
            "estado_validacion") == "validada_editorial" else "validada_pruebas"
        p = self.paquete()
        previa = next((r for r in p["reglas"] if r["id"] == regla["id"]), None)
        hist = (previa or {}).get("historial", [])
        regla["version"] = (previa or {}).get("version", 0) + 1
        regla["historial"] = hist + [{"version": regla["version"], "fecha": ahora(), "usuario": usuario,
                                      "nota": "creada" if not previa else "modificada"}]
        p["reglas"] = [r for r in p["reglas"] if r["id"] != regla["id"]] + [regla]
        p["reglas"].sort(key=lambda r: r["id"])
        self._guardar_paquete(p, usuario, f"{'Nueva' if not previa else 'Cambio en'} regla {regla['id']}")
        return regla

    def cambiar_estado(self, rid: str, estado: str, usuario: str) -> dict:
        if estado not in rg.ESTADOS_IMPL:
            raise ErrorAlmacen("Estado no válido.")
        p = self.paquete()
        r = next((r for r in p["reglas"] if r["id"] == rid), None)
        if not r:
            raise ErrorAlmacen(f"No existe la regla {rid}.")
        r["estado_implementacion"] = estado
        r["version"] = r.get("version", 1) + 1
        r.setdefault("historial", []).append({"version": r["version"], "fecha": ahora(), "usuario": usuario,
                                              "nota": {"archivada": "archivada", "implementada": "restaurada",
                                                       "borrador": "pasada a borrador"}[estado]})
        self._guardar_paquete(p, usuario, f"Regla {rid}: {estado}")
        return r

    def reemplazar(self, nuevo: dict, usuario: str, nota: str) -> dict:
        """Importación: reemplaza el paquete propio entero (ya validado y aprobado)."""
        nuevo = dict(nuevo, id=PAQUETE_PROPIO)
        return self._guardar_paquete(nuevo, usuario, nota)

    # ----------------------------------------------- diccionarios y excepciones
    def entradas(self, expediente: str | None = None, incluir_articulo: bool = True) -> list[dict]:
        propias = leer_json(self.archivo_dic)["entradas"]
        general = leer_json(DICCIONARIO_GENERAL)["entradas"] if DICCIONARIO_GENERAL.exists() else []
        salida = [dict(e, solo_lectura=True, alcance="general") for e in general]
        for e in propias:
            if e["alcance"] == "articulo" and (not incluir_articulo or (expediente and e.get("expediente") != expediente)):
                continue
            salida.append(e)
        return salida

    def agregar_entrada(self, e: dict, usuario: str) -> dict:
        forma = str(e.get("forma", "")).strip()
        reglas = [r for r in e.get("reglas", []) if str(r).strip()]
        if not forma:
            raise ErrorAlmacen("Escribí la forma que no debe alertar.")
        if not reglas:
            raise ErrorAlmacen("Elegí a qué reglas afecta: una excepción nunca desactiva todas las reglas.")
        alcance = e.get("alcance", "perfil")
        if alcance not in ("perfil", "articulo"):
            raise ErrorAlmacen("Alcance no válido (perfil o artículo).")
        if alcance == "articulo" and not e.get("expediente"):
            raise ErrorAlmacen("Una excepción por artículo necesita el expediente.")
        tipo = e.get("tipo", "no_alertar")
        if tipo not in TIPOS_DICCIONARIO:
            raise ErrorAlmacen("Tipo de diccionario no válido.")
        with _candado:
            datos = leer_json(self.archivo_dic)
            n = max([int(x["id"][1:]) for x in datos["entradas"]] + [0]) + 1
            nueva = {"id": f"e{n:04d}", "forma": forma, "tipo": tipo, "alcance": alcance,
                     "expediente": e.get("expediente") if alcance == "articulo" else None,
                     "reglas": sorted(set(reglas)), "nota": str(e.get("nota", ""))[:500],
                     "autor": usuario, "fecha": ahora()}
            datos["entradas"].append(nueva)
            escribir_json(self.archivo_dic, datos)
            return nueva

    def quitar_entrada(self, eid: str) -> None:
        with _candado:
            datos = leer_json(self.archivo_dic)
            if not any(x["id"] == eid for x in datos["entradas"]):
                raise ErrorAlmacen("Esa entrada no existe (las del diccionario general no se pueden quitar).")
            datos["entradas"] = [x for x in datos["entradas"] if x["id"] != eid]
            escribir_json(self.archivo_dic, datos)
