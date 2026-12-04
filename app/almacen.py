"""Almacén local con versionado: expedientes de artículos y políticas.

Principios:
  * Los archivos de cada versión son inmutables: nunca se sobrescriben.
  * Cada versión registra su huella SHA-256, fecha, usuario y de qué versión
    deriva, para poder reconstruir la historia y verificar la integridad.
  * Cada guardado de la política crea una versión nueva (p001, p002, ...).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil
import threading
import unicodedata
from pathlib import Path

_candado = threading.RLock()


def ahora() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def sha256_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def sha256_archivo(ruta: Path) -> str:
    return sha256_bytes(ruta.read_bytes())


def escribir_json(ruta: Path, datos) -> None:
    """Escritura atómica: primero a un temporal, luego se reemplaza."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf8")
    tmp.replace(ruta)


def leer_json(ruta: Path):
    return json.loads(ruta.read_text(encoding="utf8"))


def slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    t = re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-").lower()
    return t[:50] or "documento"


class ErrorAlmacen(Exception):
    """Error comprensible para mostrar al usuario."""


# ------------------------------------------------------------------ expedientes
class Expedientes:
    def __init__(self, raiz: Path):
        self.raiz = raiz / "expedientes"
        self.raiz.mkdir(parents=True, exist_ok=True)

    def _dir(self, exp_id: str) -> Path:
        if not re.fullmatch(r"[a-z0-9-]+", exp_id):
            raise ErrorAlmacen("Identificador de expediente no válido.")
        d = self.raiz / exp_id
        if not (d / "expediente.json").exists():
            raise ErrorAlmacen(f"No existe el expediente «{exp_id}».")
        return d

    def listar(self) -> list[dict]:
        salida = []
        for f in sorted(self.raiz.glob("*/expediente.json")):
            e = leer_json(f)
            salida.append({k: e[k] for k in ("id", "titulo", "creado", "fuente")} | {
                "versiones": len(e["versiones"]), "revisiones": len(e["revisiones"]),
                "actualizado": e["versiones"][-1]["fecha"]})
        return sorted(salida, key=lambda e: e["actualizado"], reverse=True)

    def obtener(self, exp_id: str) -> dict:
        return leer_json(self._dir(exp_id) / "expediente.json")

    def huellas(self) -> dict[str, str]:
        """Huella de cada versión → expediente al que pertenece."""
        salida = {}
        for f in self.raiz.glob("*/expediente.json"):
            e = leer_json(f)
            for v in e["versiones"]:
                salida[v["sha256"]] = e["id"]
        return salida

    def buscar_por_huella(self, huella: str) -> tuple[str, int] | None:
        for f in self.raiz.glob("*/expediente.json"):
            e = leer_json(f)
            for v in e["versiones"]:
                if v["sha256"] == huella:
                    return e["id"], v["n"]
        return None

    def crear(self, datos: bytes, nombre: str, fuente: dict, usuario: str) -> dict:
        """Crea un expediente con la versión original del documento."""
        validar_docx(datos, nombre)
        with _candado:
            huella = sha256_bytes(datos)
            if (ya := self.buscar_por_huella(huella)):
                raise ErrorAlmacen(f"Este archivo ya fue ingresado: expediente «{ya[0]}», "
                                   f"versión v{ya[1]:03d}.")
            base = slug(Path(nombre).stem)
            exp_id, n = base, 2
            while (self.raiz / exp_id).exists():
                exp_id, n = f"{base}-{n}", n + 1
            d = self.raiz / exp_id
            (d / "versiones").mkdir(parents=True)
            e = {"id": exp_id, "titulo": Path(nombre).stem, "creado": ahora(),
                 "usuario": usuario, "fuente": fuente, "versiones": [], "revisiones": []}
            self._agregar_version(d, e, datos, "original", nombre, None, usuario,
                                  "Documento ingresado")
            return e

    def agregar_version(self, exp_id: str, datos: bytes, nombre: str, tipo: str,
                        deriva_de: int | None, usuario: str, nota: str = "",
                        extra: dict | None = None) -> dict:
        validar_docx(datos, nombre)
        with _candado:
            d = self._dir(exp_id)
            e = leer_json(d / "expediente.json")
            huella = sha256_bytes(datos)
            for v in e["versiones"]:
                if v["sha256"] == huella and tipo != "revision-lt":
                    raise ErrorAlmacen(f"Ese archivo es idéntico a la versión v{v['n']:03d}.")
            if deriva_de is not None and not any(v["n"] == deriva_de for v in e["versiones"]):
                raise ErrorAlmacen(f"No existe la versión v{deriva_de:03d}.")
            v = self._agregar_version(d, e, datos, tipo, nombre, deriva_de, usuario, nota, extra)
            return v

    def _agregar_version(self, d: Path, e: dict, datos: bytes, tipo: str, nombre: str,
                         deriva_de, usuario: str, nota: str, extra: dict | None = None) -> dict:
        n = len(e["versiones"]) + 1
        archivo = f"v{n:03d}_{tipo}.docx"
        destino = d / "versiones" / archivo
        if destino.exists():  # nunca sobrescribir
            raise ErrorAlmacen(f"Ya existe {archivo}; no se sobrescribe.")
        destino.write_bytes(datos)
        destino.chmod(0o444)  # solo lectura
        v = {"n": n, "archivo": archivo, "tipo": tipo, "nombre_original": nombre,
             "sha256": sha256_bytes(datos), "bytes": len(datos), "fecha": ahora(),
             "usuario": usuario, "deriva_de": deriva_de, "nota": nota} | (extra or {})
        e["versiones"].append(v)
        escribir_json(d / "expediente.json", e)
        return v

    def ruta_version(self, exp_id: str, n: int) -> Path:
        e = self.obtener(exp_id)
        for v in e["versiones"]:
            if v["n"] == n:
                return self._dir(exp_id) / "versiones" / v["archivo"]
        raise ErrorAlmacen(f"No existe la versión v{n:03d}.")

    def dir_revision(self, exp_id: str, n: int) -> Path:
        return self._dir(exp_id) / "revisiones" / f"r{n:03d}"

    def registrar_revision(self, exp_id: str, rev: dict) -> dict:
        with _candado:
            d = self._dir(exp_id)
            e = leer_json(d / "expediente.json")
            e["revisiones"].append(rev)
            escribir_json(d / "expediente.json", e)
            return rev

    def verificar(self, exp_id: str) -> list[dict]:
        """Recalcula las huellas de todas las versiones."""
        d = self._dir(exp_id)
        e = leer_json(d / "expediente.json")
        salida = []
        for v in e["versiones"]:
            ruta = d / "versiones" / v["archivo"]
            ok = ruta.exists() and sha256_archivo(ruta) == v["sha256"]
            salida.append({"n": v["n"], "archivo": v["archivo"], "integro": ok})
        return salida


def validar_docx(datos: bytes, nombre: str) -> None:
    import io
    import zipfile
    if not nombre.lower().endswith(".docx"):
        raise ErrorAlmacen("Solo se admiten archivos .docx.")
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            if "word/document.xml" not in z.namelist():
                raise ErrorAlmacen("El archivo no parece un documento de Word válido.")
    except zipfile.BadZipFile:
        raise ErrorAlmacen("El archivo no es un .docx válido (¿está dañado?).")


# -------------------------------------------------------------------- políticas
class Politicas:
    def __init__(self, raiz: Path, inicial: Path):
        self.dir = raiz / "politicas"
        self.historial = self.dir / "historial"
        self.historial.mkdir(parents=True, exist_ok=True)
        if not (self.dir / "activa.json").exists():
            datos = leer_json(inicial)
            self.guardar(datos, "sistema", "Política inicial (config/politicas.json)")

    def activa(self) -> dict:
        return leer_json(self.dir / "activa.json")

    def listar(self) -> list[dict]:
        salida = []
        for f in sorted(self.historial.glob("p*.json"), reverse=True):
            m = leer_json(f).get("_meta", {})
            salida.append(m)
        return salida

    def obtener(self, vid: str) -> dict:
        if not re.fullmatch(r"p\d{3,}", vid):
            raise ErrorAlmacen("Versión de política no válida.")
        f = self.historial / f"{vid}.json"
        if not f.exists():
            raise ErrorAlmacen(f"No existe la versión de política {vid}.")
        return leer_json(f)

    def guardar(self, datos: dict, usuario: str, nota: str = "") -> dict:
        from .motor import rv  # valida con las mismas reglas del motor
        limpio = {k: v for k, v in datos.items() if k != "_meta"}
        try:
            rv.Politica(limpio)
        except SystemExit as e:
            raise ErrorAlmacen(str(e))
        with _candado:
            n = len(list(self.historial.glob("p*.json"))) + 1
            vid = f"p{n:03d}"
            anterior = None
            if (self.dir / "activa.json").exists():
                anterior = self.activa().get("_meta", {}).get("version")
            limpio["_meta"] = {"version": vid, "fecha": ahora(), "usuario": usuario,
                               "nota": nota, "basada_en": anterior}
            escribir_json(self.historial / f"{vid}.json", limpio)
            escribir_json(self.dir / "activa.json", limpio)
            return limpio["_meta"]

    def restablecer(self, inicial: Path, usuario: str) -> dict:
        """Guarda la política por defecto del programa como versión nueva."""
        return self.guardar(leer_json(inicial), usuario, "Política por defecto restablecida")

    def restaurar(self, vid: str, usuario: str) -> dict:
        datos = self.obtener(vid)
        return self.guardar(datos, usuario, f"Restaurada desde {vid}")


def copiar_seguro(origen: Path, destino: Path) -> None:
    if destino.exists():
        raise ErrorAlmacen(f"{destino.name} ya existe; no se sobrescribe.")
    shutil.copy2(origen, destino)


# ------------------------------------------------------------ JSON versionado
class Versionado:
    """Documento JSON con historial (prefijo + número): perfiles de formato, etc."""

    def __init__(self, raiz: Path, prefijo: str, inicial: Path, validar=None, nota_inicial: str = ""):
        self.dir, self.prefijo, self.validar = raiz, prefijo, validar
        self.historial = raiz / "historial"
        self.historial.mkdir(parents=True, exist_ok=True)
        self.inicial = inicial
        if not (raiz / "activo.json").exists():
            self.guardar(leer_json(inicial), "sistema", nota_inicial or f"Inicial ({inicial.name})")

    def activo(self) -> dict:
        return leer_json(self.dir / "activo.json")

    def listar(self) -> list[dict]:
        return [leer_json(f).get("_meta", {}) for f in sorted(self.historial.glob(f"{self.prefijo}*.json"), reverse=True)]

    def obtener(self, vid: str) -> dict:
        if not re.fullmatch(rf"{self.prefijo}\d{{3,}}", vid):
            raise ErrorAlmacen("Versión no válida.")
        f = self.historial / f"{vid}.json"
        if not f.exists():
            raise ErrorAlmacen(f"No existe la versión {vid}.")
        return leer_json(f)

    def guardar(self, datos: dict, usuario: str, nota: str = "") -> dict:
        limpio = {k: v for k, v in datos.items() if k != "_meta"}
        if self.validar:
            try:
                self.validar(limpio)
            except ValueError as e:
                raise ErrorAlmacen(str(e))
        with _candado:
            n = len(list(self.historial.glob(f"{self.prefijo}*.json"))) + 1
            vid = f"{self.prefijo}{n:03d}"
            anterior = self.activo().get("_meta", {}).get("version") if (self.dir / "activo.json").exists() else None
            limpio["_meta"] = {"version": vid, "fecha": ahora(), "usuario": usuario, "nota": nota, "basada_en": anterior}
            escribir_json(self.historial / f"{vid}.json", limpio)
            escribir_json(self.dir / "activo.json", limpio)
            return limpio["_meta"]

    def restaurar(self, vid: str, usuario: str) -> dict:
        return self.guardar(self.obtener(vid), usuario, f"Restaurada desde {vid}")
