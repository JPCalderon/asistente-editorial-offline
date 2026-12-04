"""Configuración de la app: se lee de variables de entorno (ver docs/ARQUITECTURA.md)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    lt_url: str
    puerto: int
    datos: Path
    articulos: Path | None
    politica_inicial: Path
    carpeta_inicial: Path | None = None

    @classmethod
    def desde_entorno(cls) -> "Config":
        return cls(
            lt_url=os.environ.get("EA_LT_URL", "http://127.0.0.1:8081"),
            puerto=int(os.environ.get("EA_PUERTO", "8765")),
            datos=Path(os.environ.get("EA_DATOS", RAIZ / "datos")).resolve(),
            # EA_ARTICULOS vacío desactiva la fuente «repositorio» (paquete portable).
            articulos=(Path(os.environ.get("EA_ARTICULOS", RAIZ / "articulos")).resolve()
                       if os.environ.get("EA_ARTICULOS", "x") else None),
            politica_inicial=RAIZ / "config" / "politicas.json",
            # Carpeta local creada y agregada automáticamente la primera vez.
            carpeta_inicial=(Path(os.environ["EA_CARPETA_INICIAL"])
                             if os.environ.get("EA_CARPETA_INICIAL") else None),
        )


def usuario_actual() -> str:
    """Único punto donde se identifica al usuario.

    Hoy no hay inicio de sesión: todo se registra como «local». Cuando se
    agregue el inicio de sesión, este es el lugar donde conectarlo.
    """
    return "local"
