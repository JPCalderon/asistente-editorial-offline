"""Inicia la app web local:  python -m app

Escucha SOLO en 127.0.0.1: no es accesible desde otras computadoras.
"""

import os

import uvicorn

from .api import crear_app
from .config import Config


def main() -> None:
    cfg = Config.desde_entorno()
    # Por defecto, solo esta computadora. EA_HOST distinto solo se usa dentro del
    # contenedor (red interna sin salida; ver nucleo/docker/compose.yaml).
    host = os.environ.get("EA_HOST", "127.0.0.1")
    if host != "127.0.0.1":
        print(f"Aviso: la app escucha en {host} (modo contenedor).")
    print(f"Asistente editorial en http://127.0.0.1:{cfg.puerto}  (datos: {cfg.datos})")
    uvicorn.run(crear_app(cfg), host=host, port=cfg.puerto,
                log_level="warning", server_header=False)


if __name__ == "__main__":
    main()
