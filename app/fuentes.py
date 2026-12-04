"""Fuentes de ingreso de documentos.

Una fuente lista documentos y entrega sus bytes. Al ingresar un documento se
copia al almacén local (expediente) y desde allí se versiona: la fuente nunca
se modifica.

Disponibles:
  * Carpetas locales elegidas por el usuario (se guardan en la configuración).
  * «repositorio»: carpeta de artículos del repositorio (EA_ARTICULOS), si está
    definida (en el paquete portable no se usa).
Prevista:
  * «drive»: Google Drive. Requeriría red y autorización SOLO al importar; la
    revisión sigue sin conexión (pendiente de confirmación, D-021).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .almacen import ErrorAlmacen, escribir_json, sha256_bytes

MAX_DOCUMENTOS = 1000      # tope de archivos listados por carpeta
MAX_PROFUNDIDAD = 4        # subcarpetas recorridas
IGNORAR = {".git", "node_modules", "$recycle.bin", "appdata", "library", ".venv", "__pycache__"}


# Medida de privacidad P3: carpetas que suelen sincronizarse con la nube.
_NUBE = {"onedrive": "OneDrive", "dropbox": "Dropbox", "google drive": "Google Drive",
         "googledrive": "Google Drive", "icloud": "iCloud", "mega": "MEGA", "box sync": "Box"}


def servicio_de_nube(ruta: Path) -> str | None:
    """Nombre del servicio si la ruta parece sincronizada con la nube (heurística por nombre)."""
    partes = [p.lower() for p in Path(ruta).parts]
    for parte in partes:
        for clave, nombre in _NUBE.items():
            if parte == clave or parte.startswith(clave + " ") or parte.startswith(clave + "-") \
                    or (clave == "icloud" and "icloud" in parte):
                return nombre
        if parte in ("mobile documents", "com~apple~clouddocs"):
            return "iCloud"
    return None


class FuenteCarpeta:
    def __init__(self, fid: str, nombre: str, carpeta: Path, descripcion: str, tipo: str):
        self.id, self.nombre, self.carpeta, self.descripcion, self.tipo = fid, nombre, carpeta, descripcion, tipo
        self._huellas: dict[tuple, str] = {}

    def info(self) -> dict:
        return {"id": self.id, "nombre": self.nombre, "descripcion": self.descripcion, "tipo": self.tipo,
                "disponible": self.carpeta.is_dir(), "ubicacion": str(self.carpeta),
                "nube": servicio_de_nube(self.carpeta)}

    def listar(self) -> list[dict]:
        if not self.carpeta.is_dir():
            raise ErrorAlmacen(f"No se encuentra la carpeta {self.carpeta}. ¿Se movió o se desconectó el disco?")
        salida = []
        base = len(self.carpeta.parts)
        for raiz, dirs, archivos in os.walk(self.carpeta):
            r = Path(raiz)
            dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in IGNORAR
                       and len(r.parts) - base < MAX_PROFUNDIDAD]
            for nombre in sorted(archivos):
                if not nombre.lower().endswith(".docx") or nombre.startswith("~$"):
                    continue  # ~$: archivos temporales de Word
                f = r / nombre
                try:
                    st = f.stat()
                except OSError:
                    continue
                salida.append({"ruta": f.relative_to(self.carpeta).as_posix(), "nombre": nombre,
                               "bytes": st.st_size, "modificado": st.st_mtime})
                if len(salida) >= MAX_DOCUMENTOS:
                    return sorted(salida, key=lambda d: d["ruta"].lower())
        return sorted(salida, key=lambda d: d["ruta"].lower())

    def leer(self, ruta: str) -> tuple[bytes, str]:
        f = (self.carpeta / ruta).resolve()
        if not f.is_relative_to(self.carpeta.resolve()):
            raise ErrorAlmacen("Ruta fuera de la carpeta de la fuente.")
        if not f.is_file():
            raise ErrorAlmacen(f"No se encontró «{ruta}» en {self.nombre}.")
        return f.read_bytes(), f.name

    def huella(self, doc: dict) -> str:
        """Huella del archivo, recordada mientras no cambie (tamaño y fecha)."""
        clave = (doc["ruta"], doc["bytes"], doc["modificado"])
        if clave not in self._huellas:
            self._huellas[clave] = sha256_bytes(self.leer(doc["ruta"])[0])
        return self._huellas[clave]


DRIVE = {"id": "drive", "nombre": "Google Drive", "disponible": False, "tipo": "prevista",
         "descripcion": "Importar desde Drive (próximamente). Usaría internet solo al importar; "
                        "la revisión sigue sin conexión."}


class Fuentes:
    """Registro de fuentes: carpetas locales configurables + repositorio."""

    def __init__(self, datos: Path, articulos: Path | None, carpeta_inicial: Path | None):
        self.archivo = datos / "config" / "carpetas.json"
        self.articulos = articulos
        if not self.archivo.exists():
            carpetas = []
            if carpeta_inicial:
                carpeta_inicial.mkdir(parents=True, exist_ok=True)
                carpetas.append({"id": "carpeta-1", "nombre": "Mis artículos", "ruta": str(carpeta_inicial)})
            escribir_json(self.archivo, {"carpetas": carpetas})
        self._cache: dict[str, FuenteCarpeta] = {}

    def _carpetas(self) -> list[dict]:
        return json.loads(self.archivo.read_text(encoding="utf8"))["carpetas"]

    def todas(self) -> dict[str, FuenteCarpeta]:
        fuentes = {}
        for c in self._carpetas():
            f = self._cache.get(c["id"])
            if not f or str(f.carpeta) != c["ruta"]:
                f = FuenteCarpeta(c["id"], c["nombre"], Path(c["ruta"]), c["ruta"], "carpeta")
                self._cache[c["id"]] = f
            fuentes[c["id"]] = f
        if self.articulos:
            if "repositorio" not in self._cache:
                self._cache["repositorio"] = FuenteCarpeta(
                    "repositorio", "Repositorio", self.articulos,
                    "Carpeta «articulos/» del repositorio (solo documentos ficticios, D-015).", "repositorio")
            fuentes["repositorio"] = self._cache["repositorio"]
        return fuentes

    def info(self) -> list[dict]:
        return [f.info() for f in self.todas().values()] + [DRIVE]

    def obtener(self, fid: str) -> FuenteCarpeta:
        f = self.todas().get(fid)
        if not f:
            raise ErrorAlmacen(f"La fuente «{fid}» no existe o no está disponible.")
        return f

    def agregar_carpeta(self, ruta: str, nombre: str = "") -> dict:
        ruta = (ruta or "").strip().strip('"')
        if not ruta:
            raise ErrorAlmacen("Escribí la ruta de la carpeta.")
        p = Path(os.path.expandvars(os.path.expanduser(ruta)))
        if not p.is_absolute():
            raise ErrorAlmacen("La ruta debe ser completa, por ejemplo C:\\Users\\nombre\\Documents\\Articulos.")
        if not p.is_dir():
            raise ErrorAlmacen(f"No existe la carpeta {p}.")
        if not os.access(p, os.R_OK):
            raise ErrorAlmacen(f"No hay permiso para leer {p}.")
        carpetas = self._carpetas()
        if any(Path(c["ruta"]).resolve() == p.resolve() for c in carpetas):
            raise ErrorAlmacen("Esa carpeta ya está agregada.")
        n = max([int(re.sub(r"\D", "", c["id"]) or 0) for c in carpetas] + [0]) + 1
        nueva = {"id": f"carpeta-{n}", "nombre": (nombre or "").strip() or p.name or str(p), "ruta": str(p)}
        escribir_json(self.archivo, {"carpetas": carpetas + [nueva]})
        return self.obtener(nueva["id"]).info()

    def quitar_carpeta(self, fid: str) -> None:
        carpetas = self._carpetas()
        if not any(c["id"] == fid for c in carpetas):
            raise ErrorAlmacen("Esa carpeta no está en la lista.")
        escribir_json(self.archivo, {"carpetas": [c for c in carpetas if c["id"] != fid]})
        self._cache.pop(fid, None)
