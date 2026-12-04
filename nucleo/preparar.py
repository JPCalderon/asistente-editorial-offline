"""Prepara los componentes del núcleo: descarga, verifica e instala.

Uso:
    python nucleo/preparar.py                 # para esta computadora
    python nucleo/preparar.py --usar-sistema  # aprovecha Java 17+ ya instalado
    python nucleo/preparar.py --plataforma windows-x64 --destino CARPETA  # para empaquetar

Es el ÚNICO paso que usa internet. Descarga solo desde los orígenes oficiales
listados en nucleo/componentes.json y verifica la huella SHA-256 de cada
archivo: si no coincide, borra la descarga y se detiene. Lo instalado queda en
la carpeta `componentes/` (no modifica el sistema operativo).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

# Consolas con otra codificación (p. ej., Windows con salida redirigida): no fallar por ✔/✘.
for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(errors="replace")

RAIZ = Path(__file__).resolve().parent.parent
LOCK = Path(__file__).resolve().parent / "componentes.json"


def plataforma_actual() -> str:
    so = {"Linux": "linux", "Darwin": "mac", "Windows": "windows"}.get(platform.system())
    maq = platform.machine().lower()
    arq = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(maq)
    if not so or not arq:
        raise SystemExit(f"Plataforma no soportada: {platform.system()} {platform.machine()}")
    return f"{so}-{arq}"


def descargar(url: str, destino: Path, sha256: str, bytes_esperados: int | None = None) -> Path:
    """Descarga con verificación de huella. Reutiliza descargas previas válidas."""
    if destino.exists() and _huella(destino) == sha256:
        print(f"  ya descargado y verificado: {destino.name}")
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(destino.suffix + ".parcial")
    print(f"  descargando {destino.name} …")
    h = hashlib.sha256()
    total = 0
    # Identificador genérico del programa (algunos servidores rechazan el de Python).
    pedido = urllib.request.Request(url, headers={"User-Agent": "asistente-editorial-preparar/0.1"})
    with urllib.request.urlopen(pedido, timeout=120) as r, tmp.open("wb") as f:
        while bloque := r.read(1 << 20):
            f.write(bloque)
            h.update(bloque)
            total += len(bloque)
            if bytes_esperados:
                print(f"\r    {total * 100 // bytes_esperados:3d} %", end="", flush=True)
    print()
    if h.hexdigest() != sha256:
        tmp.unlink()
        raise SystemExit(f"ERROR: la huella de {destino.name} no coincide.\n"
                         f"  esperada: {sha256}\n  obtenida: {h.hexdigest()}\n"
                         "Se borró la descarga. No se instaló nada.")
    tmp.replace(destino)
    print(f"  huella SHA-256 verificada ✔")
    return destino


def _huella(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def extraer(archivo: Path, destino: Path) -> Path:
    """Extrae en una carpeta nueva; evita rutas que escapen del destino."""
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    if archivo.name.endswith(".zip"):
        with zipfile.ZipFile(archivo) as z:
            for n in z.namelist():
                if not (destino / n).resolve().is_relative_to(destino.resolve()):
                    raise SystemExit(f"Archivo sospechoso en {archivo.name}: {n}")
            z.extractall(destino)
    else:
        with tarfile.open(archivo) as t:
            t.extractall(destino, filter="data")
    hijos = list(destino.iterdir())
    return hijos[0] if len(hijos) == 1 and hijos[0].is_dir() else destino


def java_del_sistema() -> str | None:
    java = shutil.which("java")
    if not java:
        return None
    try:
        salida = subprocess.run([java, "-version"], capture_output=True, text=True, timeout=30).stderr
    except OSError:
        return None
    import re
    m = re.search(r'version "(\d+)', salida)
    return java if m and int(m.group(1)) >= 17 else None


def ejecutable_java(carpeta: Path) -> Path:
    for cand in ["bin/java", "bin/java.exe", "Contents/Home/bin/java"]:
        if (carpeta / cand).exists():
            return carpeta / cand
    raise SystemExit(f"No se encontró java dentro de {carpeta}")


def ejecutable_python(carpeta: Path) -> Path:
    for cand in ["bin/python3", "python.exe"]:
        if (carpeta / cand).exists():
            return carpeta / cand
    raise SystemExit(f"No se encontró python dentro de {carpeta}")


def preparar(plataforma: str, destino: Path, usar_sistema: bool, solo_descargar: bool) -> dict:
    lock = json.loads(LOCK.read_text(encoding="utf8"))
    descargas = destino / "descargas"
    instalado: dict = {"plataforma": plataforma}
    nativa = plataforma == plataforma_actual()

    print("1/4 LanguageTool")
    lt = lock["languagetool"]
    z = descargar(lt["url"], descargas / Path(lt["url"]).name, lt["sha256"], lt["bytes"])
    if not solo_descargar:
        carpeta = extraer(z, destino / "languagetool")
        instalado["languagetool"] = {"version": lt["version"], "carpeta": str(carpeta.relative_to(destino))}

    print("2/4 Java")
    java_sis = java_del_sistema() if (usar_sistema and nativa) else None
    if java_sis:
        print(f"  se usa el Java ya instalado: {java_sis}")
        instalado["java"] = {"version": "del sistema", "ejecutable": java_sis}
    else:
        if plataforma not in lock["java"]["plataformas"]:
            raise SystemExit(f"No hay Java portable para {plataforma}: "
                             f"{lock['no_soportadas'].get(plataforma, '')}")
        j = lock["java"]["plataformas"][plataforma]
        a = descargar(j["url"], descargas / j["archivo"], j["sha256"], j["bytes"])
        if not solo_descargar:
            carpeta = extraer(a, destino / "java")
            instalado["java"] = {"version": lock["java"]["version"],
                                 "ejecutable": str(ejecutable_java(carpeta).relative_to(destino))}

    print("3/4 Python")
    p = lock["python"]["plataformas"][plataforma]
    a = descargar(p["url"], descargas / p["archivo"], p["sha256"])
    if not solo_descargar:
        carpeta = extraer(a, destino / "python")
        py = ejecutable_python(carpeta)
        instalado["python"] = {"version": lock["python"]["version"],
                               "ejecutable": str(py.relative_to(destino))}

    print("4/4 Librerías de Python (con huellas verificadas por pip)")
    ruedas = descargas / f"ruedas-{plataforma}"
    req = Path(__file__).resolve().parent / "requirements.lock"
    py_desc = sys.executable
    so, arq = plataforma.split("-")
    etiquetas = {"linux-x64": ["manylinux_2_28_x86_64", "manylinux2014_x86_64", "manylinux_2_17_x86_64"],
                 "linux-arm64": ["manylinux_2_28_aarch64", "manylinux2014_aarch64", "manylinux_2_17_aarch64"],
                 "mac-x64": ["macosx_11_0_x86_64", "macosx_10_13_x86_64", "macosx_10_9_x86_64"],
                 "mac-arm64": ["macosx_11_0_arm64"],
                 "windows-x64": ["win_amd64"]}[plataforma]
    cmd = [py_desc, "-m", "pip", "download", "--quiet", "--require-hashes", "--only-binary=:all:",
           "--python-version", "3.13", "--implementation", "cp", "-d", str(ruedas), "-r", str(req)]
    for e in etiquetas + ["any"]:
        cmd += ["--platform", e]
    subprocess.run(cmd, check=True)
    print(f"  {len(list(ruedas.glob('*.whl')))} paquetes descargados y verificados")
    if not solo_descargar and nativa:
        instalar_ruedas(destino / instalado["python"]["ejecutable"], ruedas, req)
        instalado["librerias"] = "instaladas"
        instalado["librerias_huella"] = hashlib.sha256(req.read_bytes()).hexdigest()
    elif not solo_descargar:
        instalado["librerias"] = f"pendientes: se instalan sin internet al primer inicio desde {ruedas.name}"
    instalado["ruedas"] = str(ruedas.relative_to(destino))

    (destino / "instalado.json").write_text(json.dumps(instalado, ensure_ascii=False, indent=1),
                                            encoding="utf8")
    return instalado


def instalar_ruedas(python: Path, ruedas: Path, req: Path) -> None:
    """Instala desde los archivos ya descargados, SIN usar internet."""
    subprocess.run([str(python), "-m", "pip", "install", "--quiet", "--no-index",
                    "--find-links", str(ruedas), "--require-hashes", "-r", str(req)], check=True)
    print("  librerías instaladas (sin conexión) ✔")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plataforma", default=None, help="p. ej. windows-x64 (por defecto, esta computadora)")
    ap.add_argument("--destino", type=Path, default=RAIZ / "componentes")
    ap.add_argument("--usar-sistema", action="store_true", help="usar Java 17+ ya instalado si existe")
    ap.add_argument("--solo-descargar", action="store_true")
    a = ap.parse_args()
    plat = a.plataforma or plataforma_actual()
    print(f"Preparando componentes para {plat} en {a.destino}\n")
    inst = preparar(plat, a.destino.resolve(), a.usar_sistema, a.solo_descargar)
    print("\nListo. Componentes:", json.dumps(inst, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    os.environ.pop("PIP_REQUIRE_VIRTUALENV", None)
    main()
