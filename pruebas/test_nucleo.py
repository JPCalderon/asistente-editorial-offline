"""Pruebas del núcleo (instalación y arranque). No usan internet."""

import hashlib
import http.server
import io
import json
import socket
import sys
import tarfile
import threading
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "nucleo"))
import ea  # noqa: E402
import preparar  # noqa: E402


@pytest.fixture
def servidor_local(tmp_path):
    """Servidor HTTP en 127.0.0.1 que sirve archivos de tmp_path."""
    manejador = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(tmp_path), **k)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), manejador)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_componentes_json_completo():
    lock = json.loads((RAIZ / "nucleo" / "componentes.json").read_text(encoding="utf8"))
    for comp in ("java", "python"):
        for plat, d in lock[comp]["plataformas"].items():
            assert len(d["sha256"]) == 64, f"{comp} {plat} sin huella"
            assert d["url"].startswith("https://")
    assert len(lock["languagetool"]["sha256"]) == 64


def test_descarga_verificada(tmp_path, servidor_local, monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    datos = b"contenido ficticio"
    (tmp_path / "a.bin").write_bytes(datos)
    destino = tmp_path / "descargas" / "a.bin"
    preparar.descargar(f"{servidor_local}/a.bin", destino, hashlib.sha256(datos).hexdigest())
    assert destino.read_bytes() == datos


def test_descarga_alterada_se_rechaza_y_borra(tmp_path, servidor_local, monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    (tmp_path / "a.bin").write_bytes(b"alterado")
    destino = tmp_path / "descargas" / "a.bin"
    with pytest.raises(SystemExit, match="no coincide"):
        preparar.descargar(f"{servidor_local}/a.bin", destino, "0" * 64)
    assert not destino.exists() and not list((tmp_path / "descargas").glob("*.parcial"))


def test_extraer_zip_rechaza_rutas_que_escapan(tmp_path):
    malo = tmp_path / "malo.zip"
    with zipfile.ZipFile(malo, "w") as z:
        z.writestr("../fuera.txt", "x")
    with pytest.raises(SystemExit, match="sospechoso"):
        preparar.extraer(malo, tmp_path / "destino")
    assert not (tmp_path / "fuera.txt").exists()


def test_extraer_tar_rechaza_rutas_que_escapan(tmp_path):
    malo = tmp_path / "malo.tar.gz"
    with tarfile.open(malo, "w:gz") as t:
        info = tarfile.TarInfo("../fuera.txt")
        info.size = 1
        t.addfile(info, io.BytesIO(b"x"))
    with pytest.raises(Exception):
        preparar.extraer(malo, tmp_path / "destino")
    assert not (tmp_path / "fuera.txt").exists()


def test_plataforma_actual_reconocida():
    assert preparar.plataforma_actual() in {"linux-x64", "linux-arm64", "mac-x64", "mac-arm64",
                                            "windows-x64", "windows-arm64"}


def test_entorno_limpio_sin_proxies_ni_telemetria(monkeypatch):
    for k in ("HTTPS_PROXY", "http_proxy", "OTEL_EXPORTER_OTLP_ENDPOINT", "FASTAPI_OTEL_AUTO_CONFIGURE",
              "JAVA_TOOL_OPTIONS"):
        monkeypatch.setenv(k, "x")
    env = ea.entorno_limpio()
    assert not any(k.upper().endswith("_PROXY") or k.startswith(("OTEL_EXPORTER", "FASTAPI_OTEL"))
                   for k in env)
    assert "JAVA_TOOL_OPTIONS" not in env and env["OTEL_SDK_DISABLED"] == "true"


def test_exposicion_en_red_detectada():
    ips = ea.ips_locales_no_loopback()
    if not ips:
        pytest.skip("sin interfaz de red en este entorno")
    abierto = socket.socket()
    abierto.bind(("0.0.0.0", 0))
    abierto.listen()
    local = socket.socket()
    local.bind(("127.0.0.1", 0))
    local.listen()
    assert ea.expuesto_en_red(abierto.getsockname()[1])
    assert ea.expuesto_en_red(local.getsockname()[1]) == []


def test_puerto_libre_evita_ocupados():
    ocupado = socket.socket()
    ocupado.bind(("127.0.0.1", 0))
    ocupado.listen()
    p = ocupado.getsockname()[1]
    assert ea.puerto_libre(p) != p


def test_lanzadores_presentes():
    for f in ("iniciar.bat", "detener.bat", "iniciar.command", "detener.command", "iniciar.sh", "detener.sh"):
        assert (RAIZ / "nucleo" / "lanzadores" / f).exists()
    assert b"\r\n" in (RAIZ / "nucleo" / "lanzadores" / "iniciar.bat").read_bytes()


def test_languagetool_sin_cache_y_con_config():
    """P6: caché de oraciones desactivada explícitamente y pasada al servidor."""
    props = (RAIZ / "nucleo" / "languagetool.properties").read_text(encoding="utf8")
    assert "cacheSize=0" in props
    src = (RAIZ / "nucleo" / "ea.py").read_text(encoding="utf8")
    assert '"--config"' in src and "languagetool.properties" in src
    assert "--verbose" not in src.replace('"--verbose" not', "")


def test_carpeta_temporal_del_lanzador(tmp_path):
    resto = tmp_path / "tmp" / "viejo.txt"
    resto.parent.mkdir(parents=True)
    resto.write_text("x")
    tmp = ea.carpeta_temporal(tmp_path)
    assert not resto.exists() and (tmp / "languagetool").is_dir()
    v = ea.variables_temporales(tmp)
    assert v["TMP"] == v["TEMP"] == v["TMPDIR"] == str(tmp)


def test_librerias_se_reinstalan_si_cambia_requirements():
    """Camino de desarrollo (D-041): una copia del repositorio actualizada que pide
    otras librerías las reinstala sin conexión desde las ruedas del paquete."""
    h = ea.huella_requisitos()
    assert ea.librerias_pendientes({"librerias": "pendientes: ...", "ruedas": "x"})
    assert ea.librerias_pendientes({"librerias": "instaladas", "ruedas": "x"})          # sin huella
    assert ea.librerias_pendientes({"librerias": "instaladas", "ruedas": "x", "librerias_huella": "otra"})
    assert not ea.librerias_pendientes({"librerias": "instaladas", "ruedas": "x", "librerias_huella": h})
    assert not ea.librerias_pendientes({"librerias": "instaladas"})                     # sin ruedas: no se toca


def test_componentes_de_otra_version():
    lock = json.loads((RAIZ / "nucleo" / "componentes.json").read_text(encoding="utf8"))
    bien = {n: {"version": lock[n]["version"]} for n in ("languagetool", "java", "python")}
    assert ea.componentes_desactualizados(bien) == []
    viejo = bien | {"languagetool": {"version": "6.5"}}
    assert ea.componentes_desactualizados(viejo) == [f"languagetool: hay 6.5, se necesita {lock['languagetool']['version']}"]
    assert ea.componentes_desactualizados(bien | {"java": {"version": "del sistema"}}) == []


def test_lanzadores_de_desarrollo():
    bat = (RAIZ / "nucleo" / "desarrollo.bat").read_bytes()
    assert b"\r\n" in bat and "componentes.local" in bat.decode("ascii")
    assert "AsistenteEditorial-desarrollo" in bat.decode("ascii")
    for nombre in ("iniciar-desarrollo.bat", "detener-desarrollo.bat"):
        assert b"nucleo\\desarrollo.bat" in (RAIZ / nombre).read_bytes()
    assert "componentes.local" in (RAIZ / ".gitignore").read_text(encoding="utf8")
