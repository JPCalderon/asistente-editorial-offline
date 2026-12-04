"""Prueba de aislamiento: el núcleo revisa SIN internet y no abre conexiones externas.

Uso:  python nucleo/prueba_aislamiento.py

En Linux se ejecuta dentro de un espacio de red aislado (`unshare -rn`), donde
solo existe 127.0.0.1: si algo necesitara internet, fallaría. En Windows y
macOS se ejecuta sin ese aislamiento y verifica que ningún componente quede
accesible desde la red ni tenga conexiones hacia afuera.
Usa solo textos y documentos ficticios.
"""

from __future__ import annotations

import io
import json
import os
import platform
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ea  # noqa: E402

# Consolas con otra codificación (p. ej., Windows con salida redirigida): no fallar por ✔/✘.
for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(errors="replace")

TEXTO_FICTICIO = "En la decada de los 90's , el estudio  fue relevante. Ellos tenia razon."


def activar_loopback() -> None:
    import fcntl
    s = socket.socket()
    fl = struct.unpack("16sh", fcntl.ioctl(s, 0x8913, struct.pack("16sh", b"lo", 0)))[1]
    fcntl.ioctl(s, 0x8914, struct.pack("16sh", b"lo", fl | 1))


def hay_internet() -> bool:
    for destino in [("1.1.1.1", 443), ("8.8.8.8", 53)]:
        with socket.socket() as s:
            s.settimeout(3)
            if s.connect_ex(destino) == 0:
                return True
    return False


def verificar(cond: bool, msg: str) -> None:
    print(("✔ " if cond else "✘ ") + msg)
    if not cond:
        raise SystemExit(1)


def pedido(url: str, datos: bytes | None = None, tipo: str | None = None) -> dict:
    import urllib.request
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    r = urllib.request.Request(url, data=datos, headers={"Content-Type": tipo} if tipo else {})
    with op.open(r, timeout=300) as resp:
        return json.load(resp)


def docx_ficticio() -> bytes | None:
    try:
        import docx
    except ImportError:
        return None
    d = docx.Document()
    d.add_paragraph(TEXTO_FICTICIO)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def prueba(aislado: bool) -> None:
    if aislado:
        verificar(not hay_internet(), "no hay salida a internet en el espacio aislado")
    os.environ["EA_DATOS"] = tempfile.mkdtemp(prefix="ea-prueba-")
    try:
        info = ea.iniciar(abrir=False, registros=False, puerto_lt=8081, puerto_app=8765)
        comps = info["componentes"]
        lt = comps["languagetool"]["direccion"]
        datos = urllib.parse.urlencode({"language": "es", "text": TEXTO_FICTICIO}).encode()
        r = pedido(f"{lt}/v2/check", datos, "application/x-www-form-urlencoded")
        reglas = {m["rule"]["id"] for m in r["matches"]}
        verificar("MORFOLOGIK_RULE_ES" in reglas and "WHITESPACE_RULE" in reglas,
                  f"LanguageTool revisa el texto ficticio ({len(r['matches'])} observaciones)")
        if "app" in comps:
            app = comps["app"]["direccion"]
            contenido = docx_ficticio()
            if contenido:
                limite = "----limite-prueba"
                cuerpo = (f"--{limite}\r\nContent-Disposition: form-data; name=\"archivo\"; "
                          f"filename=\"PRUEBA_FICTICIA.docx\"\r\nContent-Type: application/octet-stream\r\n\r\n"
                          ).encode() + contenido + f"\r\n--{limite}--\r\n".encode()
                e = pedido(f"{app}/api/expedientes", cuerpo, f"multipart/form-data; boundary={limite}")
                rev = pedido(f"{app}/api/expedientes/{e['id']}/revisar", json.dumps({"version": 1}).encode(),
                             "application/json")
                verificar(rev["observaciones"] > 0,
                          f"la app revisó un .docx ficticio ({rev['observaciones']} observaciones)")
        info = ea.estado(mostrar=False)
        for nombre, c in info["componentes"].items():
            verificar(c["activo"] and c["responde"], f"{nombre} en marcha")
            verificar(not c["expuesto_en_red"], f"{nombre} no es accesible desde la red")
            ext = c["conexiones_externas"]
            verificar(ext is not None and not ext, f"{nombre} no tiene conexiones hacia afuera"
                      + ("" if ext is not None else " (no se pudo consultar)"))
    finally:
        ea.detener()
        shutil.rmtree(os.environ["EA_DATOS"], ignore_errors=True)
    print("\nPRUEBA DE AISLAMIENTO SUPERADA" + (" (sin red)" if aislado else ""))


def main() -> None:
    if os.environ.get("EA_EN_AISLAMIENTO") == "1":
        activar_loopback()
        prueba(aislado=True)
    elif platform.system() == "Linux" and shutil.which("unshare") and \
            subprocess.run(["unshare", "-rn", "true"], capture_output=True).returncode == 0:
        env = ea.entorno_limpio() | {"EA_EN_AISLAMIENTO": "1"}
        sys.exit(subprocess.run(["unshare", "-rn", sys.executable, __file__], env=env).returncode)
    else:
        print("Aviso: en este sistema no se puede crear un espacio sin red; se verifican "
              "exposición y conexiones de los componentes.")
        prueba(aislado=False)


if __name__ == "__main__":
    main()
