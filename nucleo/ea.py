"""Inicia, detiene y muestra el estado del asistente editorial.

Uso:
    python nucleo/ea.py iniciar [--abrir]   # LanguageTool + app web, solo en 127.0.0.1
    python nucleo/ea.py estado               # qué está en marcha y si hay conexiones externas
    python nucleo/ea.py detener
    python nucleo/ea.py servir               # primer plano (contenedores): detiene todo al recibir una señal

No usa internet. Funciona igual en Windows, macOS y Linux. Usa los componentes
de `componentes/` (ver preparar.py). Los registros de LanguageTool y de la app
se descartan por defecto para no guardar contenido de los textos
(--registros los guarda en la carpeta de datos, solo para diagnóstico).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import signal
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

# Consolas con otra codificación (p. ej., Windows con salida redirigida): no fallar por ✔/✘.
for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(errors="replace")

RAIZ = Path(__file__).resolve().parent.parent
COMPONENTES = Path(os.environ.get("EA_COMPONENTES", RAIZ / "componentes"))
ES_WINDOWS = platform.system() == "Windows"


# ------------------------------------------------------------------ rutas
def carpeta_datos() -> Path:
    if "EA_DATOS" in os.environ:
        return Path(os.environ["EA_DATOS"])
    if not es_paquete():                          # desarrollo: carpeta del repositorio
        return RAIZ / "datos"
    if ES_WINDOWS:
        return Path(os.environ.get("APPDATA", Path.home())) / "AsistenteEditorial"
    if platform.system() == "Darwin":
        return Path.home() / "Library" / "Application Support" / "AsistenteEditorial"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "asistente-editorial"


def es_paquete() -> bool:
    return (RAIZ / "paquete.json").exists()


def fuentes_iniciales() -> dict:
    """Paquete portable: sin carpeta del repositorio; carpeta de artículos en Documentos.
    Desarrollo: carpeta «articulos/» del repositorio (solo documentos ficticios)."""
    if not es_paquete():
        return {"EA_ARTICULOS": os.environ.get("EA_ARTICULOS", str(RAIZ / "articulos"))}
    documentos = Path.home() / "Documents"
    base = documentos if documentos.is_dir() else Path.home()
    return {"EA_ARTICULOS": os.environ.get("EA_ARTICULOS", ""),
            "EA_CARPETA_INICIAL": os.environ.get("EA_CARPETA_INICIAL", str(base / "Asistente editorial"))}


def archivo_ejecucion() -> Path:
    return carpeta_datos() / "ejecucion" / "procesos.json"


def instalado() -> dict:
    f = COMPONENTES / "instalado.json"
    if not f.exists():
        raise SystemExit("Faltan los componentes. Ejecutá primero:  python nucleo/preparar.py")
    return json.loads(f.read_text(encoding="utf8"))


def ruta_componente(valor: str) -> Path:
    p = Path(valor)
    return p if p.is_absolute() else COMPONENTES / p


# ------------------------------------------------------------------ red local
def _abrir(url: str, timeout: float = 2):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return op.open(url, timeout=timeout)


def responde(url: str) -> bool:
    try:
        with _abrir(url):
            return True
    except OSError:
        return False


def puerto_libre(preferido: int) -> int:
    for p in [preferido] + list(range(preferido + 1, preferido + 50)):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    raise SystemExit("No se encontró un puerto libre en 127.0.0.1")


def ips_locales_no_loopback() -> list[str]:
    """Direcciones de esta computadora en la red (sin enviar nada)."""
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))   # UDP: no envía paquetes
            ips.add(s.getsockname()[0])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127."))


def expuesto_en_red(puerto: int) -> list[str]:
    """Devuelve las IP de la red en las que el puerto acepta conexiones (debería ser ninguna)."""
    expuesto = []
    for ip in ips_locales_no_loopback():
        with socket.socket() as s:
            s.settimeout(0.5)
            if s.connect_ex((ip, puerto)) == 0:
                expuesto.append(ip)
    return expuesto


def conexiones_externas(pid: int) -> list[str] | None:
    """Conexiones TCP establecidas del proceso hacia fuera de 127.0.0.1.

    Devuelve None si no se puede consultar en esta plataforma.
    """
    try:
        if platform.system() == "Linux":
            inodos = set()
            for fd in Path(f"/proc/{pid}/fd").iterdir():
                try:
                    destino = os.readlink(fd)
                except OSError:
                    continue
                if destino.startswith("socket:["):
                    inodos.add(destino[8:-1])
            externas = []
            for tabla in ("tcp", "tcp6"):
                f = Path(f"/proc/{pid}/net/{tabla}")
                if not f.exists():
                    continue
                for linea in f.read_text().splitlines()[1:]:
                    c = linea.split()
                    if c[9] in inodos and c[3] == "01":        # 01 = ESTABLISHED
                        remota = c[2].split(":")[0]
                        if remota not in ("0100007F", "00000000000000000000000001000000",
                                          "0000000000000000FFFF00000100007F"):
                            externas.append(c[2])
            return externas
        if ES_WINDOWS:
            salida = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True,
                                    text=True, timeout=20).stdout
            return [l.split()[2] for l in salida.splitlines()
                    if l.strip().endswith(f" {pid}") and "ESTABLISHED" in l
                    and not l.split()[2].startswith(("127.", "[::1]"))]
        salida = subprocess.run(["lsof", "-nP", "-a", "-p", str(pid), "-iTCP", "-sTCP:ESTABLISHED"],
                                capture_output=True, text=True, timeout=20).stdout
        return [l.split()[8] for l in salida.splitlines()[1:]
                if "->127.0.0.1" not in l and "->[::1]" not in l]
    except (OSError, subprocess.SubprocessError, IndexError):
        return None


# ------------------------------------------------------------------ procesos
def entorno_limpio() -> dict:
    """Entorno para los componentes: sin proxies ni telemetría."""
    env = {k: v for k, v in os.environ.items()
           if not k.upper().endswith("_PROXY") and not k.upper().startswith(("OTEL_", "FASTAPI_OTEL"))
           and k not in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS")}
    env["OTEL_SDK_DISABLED"] = "true"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def lanzar(cmd: list[str], env: dict, registro: Path | None) -> int:
    salida = open(registro, "ab") if registro else subprocess.DEVNULL
    opciones: dict = {"stdout": salida, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL,
                      "env": env, "cwd": str(RAIZ)}
    if ES_WINDOWS:
        opciones["creationflags"] = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
                                     | subprocess.CREATE_NO_WINDOW)
    else:
        opciones["start_new_session"] = True
    return subprocess.Popen(cmd, **opciones).pid


def vivo(pid: int) -> bool:
    if ES_WINDOWS:
        salida = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"],
                                capture_output=True, text=True).stdout
        return any(len(c := l.split('","')) > 1 and c[1].strip('"') == str(pid) for l in salida.splitlines())
    # Si el proceso es hijo de este programa y ya terminó, hay que «recogerlo»;
    # si no, sigue figurando (zombi) y en macOS no se puede volver a señalar.
    try:
        if os.waitpid(pid, os.WNOHANG)[0] == pid:
            return False
    except ChildProcessError:
        pass
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _senal(pid: int, senal: int) -> None:
    """Envía la señal al grupo del proceso y, si no se puede, al proceso."""
    try:
        os.killpg(pid, senal)
        return
    except ProcessLookupError:
        return
    except PermissionError:
        pass
    try:
        os.kill(pid, senal)
    except (ProcessLookupError, PermissionError):
        pass


def terminar(pid: int) -> None:
    if not vivo(pid):
        return
    if ES_WINDOWS:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        return
    _senal(pid, signal.SIGTERM)
    for _ in range(75):                 # hasta 15 s para cerrar ordenadamente
        if not vivo(pid):
            return
        time.sleep(0.2)
    _senal(pid, signal.SIGKILL)
    for _ in range(25):
        if not vivo(pid):
            return
        time.sleep(0.2)
    print(f"Aviso: el proceso {pid} no terminó; puede cerrarse desde el administrador de tareas.")


def leer_procesos() -> dict:
    f = archivo_ejecucion()
    return json.loads(f.read_text(encoding="utf8")) if f.exists() else {}


def esperar(url: str, segundos: int, nombre: str) -> None:
    for _ in range(segundos * 2):
        if responde(url):
            return
        time.sleep(0.5)
    raise SystemExit(f"{nombre} no respondió a tiempo. Probá con --registros para ver el detalle.")


def carpeta_temporal(datos: Path) -> Path:
    """Temporales SOLO dentro de la carpeta de datos (medida de privacidad P5).

    Se vacía en cada inicio: lo que quede de una ejecución anterior se borra.
    """
    import shutil
    tmp = datos / "tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    (tmp / "languagetool").mkdir(parents=True, exist_ok=True)
    return tmp


def variables_temporales(tmp: Path) -> dict:
    return {"TMPDIR": str(tmp), "TMP": str(tmp), "TEMP": str(tmp), "EA_TMP": str(tmp)}


def huella_requisitos() -> str:
    import hashlib
    return hashlib.sha256((RAIZ / "nucleo" / "requirements.lock").read_bytes()).hexdigest()


def librerias_pendientes(inst: dict) -> bool:
    """Hay que (re)instalar las librerías: primer inicio de un paquete, o el código
    (p. ej., una copia del repositorio actualizada) pide otras versiones."""
    estado_lib = str(inst.get("librerias", ""))
    if estado_lib.startswith("pendientes"):
        return True
    return estado_lib == "instaladas" and "ruedas" in inst \
        and inst.get("librerias_huella") != huella_requisitos()


def componentes_desactualizados(inst: dict) -> list[str]:
    """Componentes cuya versión no es la que fija nucleo/componentes.json."""
    lock = json.loads((RAIZ / "nucleo" / "componentes.json").read_text(encoding="utf8"))
    distintos = []
    for nombre in ("languagetool", "java", "python"):
        tiene = inst.get(nombre, {}).get("version")
        pide = lock.get(nombre, {}).get("version")
        if tiene and pide and tiene != "del sistema" and tiene != pide:
            distintos.append(f"{nombre}: hay {tiene}, se necesita {pide}")
    return distintos


def completar_instalacion(inst: dict) -> None:
    """Instala las librerías de Python desde los archivos incluidos, SIN usar
    internet: en el primer inicio de un paquete armado en otro sistema, o cuando
    cambió nucleo/requirements.lock."""
    print("Instalando las librerías incluidas (sin conexión) …")
    python = ruta_componente(inst["python"]["ejecutable"])
    r = subprocess.run([str(python), "-m", "pip", "install", "--quiet", "--no-index", "--disable-pip-version-check",
                        "--find-links", str(ruta_componente(inst["ruedas"])), "--require-hashes",
                        "-r", str(RAIZ / "nucleo" / "requirements.lock")], env=entorno_limpio())
    if r.returncode != 0:
        raise SystemExit("No se pudieron instalar las librerías sin conexión: esta versión del código "
                         "necesita librerías que no están en los componentes. Descargá el paquete "
                         "completo de la última versión (ver docs/GUIA_DESARROLLO_WINDOWS.md).")
    inst["librerias"] = "instaladas"
    inst["librerias_huella"] = huella_requisitos()
    (COMPONENTES / "instalado.json").write_text(json.dumps(inst, ensure_ascii=False, indent=1), encoding="utf8")


# ------------------------------------------------------------------ comandos
def iniciar(abrir: bool, registros: bool, puerto_lt: int, puerto_app: int) -> dict:
    actual = leer_procesos()
    if actual and any(vivo(p["pid"]) for p in actual.get("procesos", {}).values()):
        print("Ya está en marcha:")
        return estado()
    inst = instalado()
    distintos = componentes_desactualizados(inst)
    if distintos:
        raise SystemExit(f"Los componentes de {COMPONENTES} son de otra versión ("
                         + "; ".join(distintos) + "). Descargá el paquete completo de la última "
                         "versión y usá sus componentes (ver docs/GUIA_DESARROLLO_WINDOWS.md).")
    if librerias_pendientes(inst):
        completar_instalacion(inst)
    datos = carpeta_datos()
    (datos / "ejecucion").mkdir(parents=True, exist_ok=True)
    env = entorno_limpio()
    registro = (lambda n: datos / "ejecucion" / f"{n}.log") if registros else (lambda n: None)
    procesos = {}

    # 1. LanguageTool (escucha solo en 127.0.0.1: no se usa --public)
    java = str(ruta_componente(inst["java"]["ejecutable"]))
    lt_dir = ruta_componente(inst["languagetool"]["carpeta"])
    plt = puerto_libre(puerto_lt)
    tmp = carpeta_temporal(datos)
    pid = lanzar([java, "-Xmx1g", f"-Djava.io.tmpdir={tmp / 'languagetool'}",
                  "-cp", str(lt_dir / "languagetool-server.jar"),
                  "org.languagetool.server.HTTPServer", "--port", str(plt),
                  "--config", str(RAIZ / "nucleo" / "languagetool.properties")],
                 env | variables_temporales(tmp), registro("languagetool"))
    procesos["languagetool"] = {"pid": pid, "url": f"http://127.0.0.1:{plt}"}
    print(f"Iniciando LanguageTool en 127.0.0.1:{plt} …")
    try:
        esperar(f"http://127.0.0.1:{plt}/v2/languages", 120, "LanguageTool")
    except SystemExit:
        terminar(pid)
        raise

    # 2. App web (si está en este repositorio; ver docs/ARQUITECTURA.md)
    if (RAIZ / "app" / "__main__.py").exists():
        python = str(ruta_componente(inst["python"]["ejecutable"]))
        pap = puerto_libre(puerto_app)
        env_app = env | variables_temporales(tmp) | {"EA_LT_URL": f"http://127.0.0.1:{plt}", "EA_PUERTO": str(pap),
                         "EA_HOST": os.environ.get("EA_HOST", "127.0.0.1"),
                         "EA_DATOS": str(datos)} | fuentes_iniciales()
        pid = lanzar([python, "-m", "app"], env_app, registro("app"))
        procesos["app"] = {"pid": pid, "url": f"http://127.0.0.1:{pap}"}
        print(f"Iniciando la app en 127.0.0.1:{pap} …")
        try:
            esperar(f"http://127.0.0.1:{pap}/api/estado", 60, "La app")
        except SystemExit:
            for p in procesos.values():
                terminar(p["pid"])
            raise
    else:
        print("(Esta copia no incluye la app web: solo se inició LanguageTool.)")

    archivo_ejecucion().write_text(json.dumps({"procesos": procesos, "inicio": time.time()}, indent=1),
                                   encoding="utf8")
    e = estado()
    if abrir and "app" in procesos:
        webbrowser.open(procesos["app"]["url"])
    return e


def estado(mostrar: bool = True) -> dict:
    info = leer_procesos()
    salida = {"datos": str(carpeta_datos()), "componentes": {}}
    for nombre, p in info.get("procesos", {}).items():
        puerto = int(p["url"].rsplit(":", 1)[1])
        activo = vivo(p["pid"])
        salida["componentes"][nombre] = {
            "pid": p["pid"], "direccion": p["url"], "activo": activo,
            "responde": responde(p["url"] + ("/v2/languages" if nombre == "languagetool" else "/api/estado")),
            "expuesto_en_red": expuesto_en_red(puerto) if activo else [],
            "conexiones_externas": conexiones_externas(p["pid"]) if activo else [],
        }
    if mostrar:
        if not salida["componentes"]:
            print("No hay componentes en marcha.")
        for n, c in salida["componentes"].items():
            ext = c["conexiones_externas"]
            print(f"- {n}: {'en marcha' if c['activo'] else 'detenido'} · {c['direccion']} · "
                  f"{'responde' if c['responde'] else 'no responde'}")
            red = c["expuesto_en_red"]
            if not red:
                texto = "no (solo esta computadora)"
            elif n == "app" and os.environ.get("EA_HOST", "127.0.0.1") != "127.0.0.1":
                texto = f"solo en la red interna del contenedor ({', '.join(red)}), sin salida a internet"
            else:
                texto = "SÍ en " + ", ".join(red) + " (revisar)"
            print(f"    accesible desde la red: {texto}")
            print(f"    conexiones hacia afuera: "
                  f"{'no se pudo consultar' if ext is None else ('ninguna' if not ext else ', '.join(ext))}")
        print(f"Datos: {salida['datos']}")
    return salida


def detener() -> None:
    info = leer_procesos()
    if not info:
        print("No hay componentes en marcha.")
        return
    for nombre, p in reversed(list(info.get("procesos", {}).items())):
        terminar(p["pid"])
        print(f"- {nombre}: detenido")
    archivo_ejecucion().unlink(missing_ok=True)


def servir() -> None:
    """Primer plano: inicia, vigila y detiene todo al recibir SIGTERM/SIGINT."""
    iniciar(False, "--registros" in sys.argv, 8081, 8765)
    fin = {"pedido": False}
    signal.signal(signal.SIGTERM, lambda *_: fin.update(pedido=True))
    signal.signal(signal.SIGINT, lambda *_: fin.update(pedido=True))
    try:
        while not fin["pedido"]:
            if not all(vivo(p["pid"]) for p in leer_procesos().get("procesos", {}).values()):
                print("Un componente se detuvo inesperadamente.")
                break
            time.sleep(2)
    finally:
        detener()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="comando", required=True)
    i = sub.add_parser("iniciar")
    i.add_argument("--abrir", action="store_true", help="abrir el navegador al terminar")
    i.add_argument("--registros", action="store_true", help="guardar registros (solo diagnóstico)")
    i.add_argument("--puerto-lt", type=int, default=8081)
    i.add_argument("--puerto-app", type=int, default=8765)
    sub.add_parser("estado")
    sub.add_parser("detener")
    s = sub.add_parser("servir")
    s.add_argument("--registros", action="store_true")
    a = ap.parse_args()
    if a.comando == "iniciar":
        iniciar(a.abrir, a.registros, a.puerto_lt, a.puerto_app)
    elif a.comando == "servir":
        servir()
    elif a.comando == "estado":
        estado()
    else:
        detener()


if __name__ == "__main__":
    main()
