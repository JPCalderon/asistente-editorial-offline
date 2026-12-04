"""Arma el paquete portable para una plataforma.

Uso:
    python nucleo/empaquetar.py                         # para esta computadora
    python nucleo/empaquetar.py --plataforma windows-x64

Resultado: dist/asistente-editorial-<plataforma>.zip (Windows) o .tar.gz.
El paquete incluye Java, Python, LanguageTool, las librerías y el código: se
descomprime y se usa con doble clic en «iniciar», sin instalar nada y sin
permisos de administrador. Armarlo usa internet; usarlo, no.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tarfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import preparar  # noqa: E402

# Consolas con otra codificación (p. ej., Windows con salida redirigida): no fallar por ✔/✘.
for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(errors="replace")

RAIZ = Path(__file__).resolve().parent.parent
INCLUIR = ["app", "prototipo", "config", "nucleo", "articulos/README.md", "docs/ARQUITECTURA.md", "docs/MANTENIMIENTO_REGLAS.md",
           "docs/DECISIONES.md", "docs/INFRAESTRUCTURA.md", "docs/GUIA_WINDOWS.md", "requirements.txt",
           "LEEME.md"]
LANZADORES = {"windows": ["iniciar.bat", "detener.bat"], "mac": ["iniciar.command", "detener.command"],
              "linux": ["iniciar.sh", "detener.sh"]}
EXCLUIR = {"__pycache__", ".pytest_cache", "lanzadores", "docker"}


def copiar(origen: Path, destino: Path) -> None:
    if not origen.exists():
        return
    if origen.is_file():
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origen, destino)
        return
    shutil.copytree(origen, destino, ignore=lambda d, n: [x for x in n if x in EXCLUIR or x.endswith(".pyc")])


def empaquetar(plataforma: str) -> Path:
    nombre = f"asistente-editorial-{plataforma}"
    trabajo = RAIZ / "dist" / nombre
    if trabajo.exists():
        shutil.rmtree(trabajo)
    trabajo.mkdir(parents=True)
    for rel in INCLUIR:
        copiar(RAIZ / rel, trabajo / rel)
    so = plataforma.split("-")[0]
    for lz in LANZADORES[so]:
        destino = trabajo / lz
        shutil.copy2(RAIZ / "nucleo" / "lanzadores" / lz, destino)
        destino.chmod(0o755)
    # Componentes: se reutilizan las descargas ya verificadas si existen.
    # Solo lo que corresponde a ESTA plataforma (no las descargas de otras).
    cache = RAIZ / "componentes" / "descargas"
    comp = trabajo / "componentes"
    (comp / "descargas").mkdir(parents=True)
    lock = json.loads((RAIZ / "nucleo" / "componentes.json").read_text(encoding="utf8"))
    propios = {Path(lock["languagetool"]["url"]).name}
    for c in ("java", "python"):
        if plataforma in lock[c]["plataformas"]:
            propios.add(lock[c]["plataformas"][plataforma]["archivo"])
    for archivo_propio in propios:
        if (cache / archivo_propio).exists():
            shutil.copy2(cache / archivo_propio, comp / "descargas" / archivo_propio)
    if (cache / f"ruedas-{plataforma}").exists():
        shutil.copytree(cache / f"ruedas-{plataforma}", comp / "descargas" / f"ruedas-{plataforma}")
    preparar.preparar(plataforma, comp, usar_sistema=False, solo_descargar=False)
    for f in (comp / "descargas").glob("*"):          # no hace falta llevar los comprimidos
        if f.is_file():
            f.unlink()
    (trabajo / "paquete.json").write_text(json.dumps({
        "nombre": "Asistente editorial", "plataforma": plataforma,
        "componentes": {k: lock[k]["version"] for k in ("languagetool", "java", "python")},
    }, ensure_ascii=False, indent=1), encoding="utf8")

    if so == "windows":
        archivo = RAIZ / "dist" / f"{nombre}.zip"
        with zipfile.ZipFile(archivo, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(trabajo.rglob("*")):
                z.write(f, Path(nombre) / f.relative_to(trabajo))
    else:
        archivo = RAIZ / "dist" / f"{nombre}.tar.gz"
        with tarfile.open(archivo, "w:gz") as t:
            t.add(trabajo, arcname=nombre)
    print(f"\nPaquete: {archivo} ({archivo.stat().st_size // (1 << 20)} MB)")
    return archivo


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plataforma", default=None)
    a = ap.parse_args()
    empaquetar(a.plataforma or preparar.plataforma_actual())


if __name__ == "__main__":
    main()
