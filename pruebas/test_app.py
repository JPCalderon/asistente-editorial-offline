"""Pruebas de la API de la app (documentos ficticios, LanguageTool simulado)."""

import io
import os
import json
import sys
from pathlib import Path

import docx
import pytest
from fastapi.testclient import TestClient

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from app.api import crear_app  # noqa: E402
from app.config import Config  # noqa: E402

sys.path.insert(0, str(RAIZ / "pruebas"))
from test_revisar import lt_simulado, textos_word  # noqa: E402


def docx_bytes(*parrafos: str) -> bytes:
    d = docx.Document()
    for p in parrafos:
        d.add_paragraph(p)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


@pytest.fixture
def entorno(tmp_path):
    articulos = tmp_path / "articulos"
    articulos.mkdir()
    (articulos / "PEREZ_ARTICULOS_LIBRES.docx").write_bytes(
        docx_bytes("Un artículo  ficticio con doble espacio.", "Segundo  párrafo."))
    cfg = Config(lt_url="http://127.0.0.1:9", puerto=8765, datos=tmp_path / "datos",
                 articulos=articulos, politica_inicial=RAIZ / "config" / "politicas.json")
    app = crear_app(cfg, hosts_extra=("testserver",))
    srv = app.state.servicio
    srv.consultar = lt_simulado
    srv.estado_lt = lambda: {"activo": True, "version": "simulado", "direccion": cfg.lt_url}
    return TestClient(app), srv, cfg


def test_estado_sin_inicio_de_sesion(entorno):
    c, _, _ = entorno
    e = c.get("/api/estado").json()
    assert e["usuario"] == "local" and e["inicio_de_sesion"] is False


def test_rechaza_host_externo(tmp_path):
    cfg = Config("http://127.0.0.1:9", 8765, tmp_path / "d", tmp_path, RAIZ / "config" / "politicas.json")
    c = TestClient(crear_app(cfg), base_url="http://atacante.example")
    assert c.get("/api/estado").status_code == 400


def test_ingreso_desde_repositorio_y_duplicado(entorno):
    c, _, cfg = entorno
    docs = c.get("/api/fuentes/repositorio/documentos").json()
    assert docs[0]["nombre"] == "PEREZ_ARTICULOS_LIBRES.docx" and docs[0]["ingresado_en"] is None
    e = c.post("/api/fuentes/repositorio/ingresar", json={"ruta": docs[0]["ruta"]}).json()
    assert e["versiones"][0]["tipo"] == "original"
    assert c.get("/api/fuentes/repositorio/documentos").json()[0]["ingresado_en"] == e["id"]
    r = c.post("/api/fuentes/repositorio/ingresar", json={"ruta": docs[0]["ruta"]})
    assert r.status_code == 400 and "ya fue ingresado" in r.json()["detalle"]
    # la fuente no se modifica
    assert (cfg.articulos / "PEREZ_ARTICULOS_LIBRES.docx").exists()


def test_fuente_no_permite_salir_de_su_carpeta(entorno):
    c, _, _ = entorno
    r = c.post("/api/fuentes/repositorio/ingresar", json={"ruta": "../../etc/passwd"})
    assert r.status_code == 400


def test_subida_valida_formato(entorno):
    c, _, _ = entorno
    r = c.post("/api/expedientes", files={"archivo": ("x.txt", b"hola", "text/plain")})
    assert r.status_code == 400 and ".docx" in r.json()["detalle"]
    r = c.post("/api/expedientes", files={"archivo": ("x.docx", b"no es zip", "application/octet-stream")})
    assert r.status_code == 400


def test_revision_crea_version_derivada_e_inmutable(entorno):
    c, srv, _ = entorno
    e = c.post("/api/expedientes", files={"archivo": ("Prueba.docx", docx_bytes("Hola  mundo."))}).json()
    rev = c.post(f"/api/expedientes/{e['id']}/revisar", json={"version": 1}).json()
    assert rev["version_generada"] == 2 and rev["por_accion"]["cambio"] == 1
    assert rev["politica"] == "p001"
    exp = c.get(f"/api/expedientes/{e['id']}").json()
    v2 = exp["versiones"][1]
    assert v2["tipo"] == "revision-lt" and v2["deriva_de"] == 1 and v2["revision"] == 1
    # descarga de la copia revisada: rechazar todo == original
    datos = c.get(f"/api/expedientes/{e['id']}/versiones/2/archivo").content
    p = srv.cfg.datos / "tmp.docx"
    p.write_bytes(datos)
    assert textos_word(p, "aceptar") == ["Hola mundo."]
    assert textos_word(p, "rechazar") == ["Hola  mundo."]
    # observaciones completas disponibles localmente para la interfaz
    obs = c.get(f"/api/expedientes/{e['id']}/revisiones/1/observaciones").json()
    lt = [o for o in obs["observaciones"] if o["paquete"] == "LT-ES"]
    assert lt[0]["regla"] == "WHITESPACE_RULE" and lt[0]["accion"] == "cambio"
    assert c.get(f"/api/expedientes/{e['id']}/revisiones/1/informe").status_code == 200
    # integridad e inmutabilidad
    assert all(v["integro"] for v in c.get(f"/api/expedientes/{e['id']}/verificar").json())
    ruta_v1 = srv.expedientes.ruta_version(e["id"], 1)
    assert ruta_v1.stat().st_mode & 0o222 == 0, "las versiones quedan de solo lectura"
    # si alguien altera un archivo, la verificación lo detecta
    ruta_v1.chmod(0o644)
    ruta_v1.write_bytes(b"alterado")
    estado_v = c.get(f"/api/expedientes/{e['id']}/verificar").json()
    assert estado_v[0]["integro"] is False and estado_v[1]["integro"] is True


def test_nueva_version_manual_y_rechazo_de_identica(entorno):
    c, _, _ = entorno
    original = docx_bytes("Texto  original.")
    e = c.post("/api/expedientes", files={"archivo": ("A.docx", original)}).json()
    r = c.post(f"/api/expedientes/{e['id']}/versiones",
               files={"archivo": ("A.docx", original)}, data={"deriva_de": "1"})
    assert r.status_code == 400 and "idéntico" in r.json()["detalle"]
    r = c.post(f"/api/expedientes/{e['id']}/versiones",
               files={"archivo": ("A_corregido.docx", docx_bytes("Texto original."))},
               data={"deriva_de": "1", "nota": "Corrección manual"})
    v = r.json()
    assert v["n"] == 2 and v["tipo"] == "manual" and v["nota"] == "Corrección manual"


def test_politica_versionada_y_restaurable(entorno):
    c, _, _ = entorno
    p = c.get("/api/politica").json()
    assert p["_meta"]["version"] == "p001"
    p["reglas"]["UPPERCASE_SENTENCE_START"] = {"accion": "ignorar"}
    p["_nota"] = "Ignorar mayúscula inicial"
    meta = c.put("/api/politica", json=p).json()
    assert meta["version"] == "p002" and meta["basada_en"] == "p001"
    hist = c.get("/api/politica/historial").json()
    assert [h["version"] for h in hist] == ["p002", "p001"]
    meta = c.post("/api/politica/historial/p001/restaurar").json()
    assert meta["version"] == "p003"
    assert c.get("/api/politica").json()["reglas"]["UPPERCASE_SENTENCE_START"]["accion"] == "comentario"


def test_politica_invalida_no_se_guarda(entorno):
    c, _, _ = entorno
    p = c.get("/api/politica").json()
    p["reglas"]["X"] = {"accion": "borrar"}
    r = c.put("/api/politica", json=p)
    assert r.status_code == 400 and "no válida" in r.json()["detalle"]
    assert len(c.get("/api/politica/historial").json()) == 1


def test_catalogo_disponible_sin_lt(entorno):
    c, srv, _ = entorno
    srv.estado_lt = lambda: {"activo": False, "version": None, "direccion": ""}
    cat = c.get("/api/catalogo").json()
    assert len(cat["reglas"]) > 500 and "archivo guardado" in cat["origen"]


def test_interfaz_se_sirve(entorno):
    c, _, _ = entorno
    r = c.get("/")
    assert r.status_code == 200 and "Asistente editorial" in r.text


# ------------------------------------------------------------ carpetas locales
@pytest.fixture
def entorno_paquete(tmp_path):
    """Como en el paquete portable: sin repositorio y con carpeta inicial."""
    inicial = tmp_path / "Documentos" / "Asistente editorial"
    cfg = Config(lt_url="http://127.0.0.1:9", puerto=8765, datos=tmp_path / "datos", articulos=None,
                 politica_inicial=RAIZ / "config" / "politicas.json", carpeta_inicial=inicial)
    app = crear_app(cfg, hosts_extra=("testserver",))
    return TestClient(app), inicial, tmp_path


def test_carpeta_inicial_creada_y_sin_repositorio(entorno_paquete):
    c, inicial, _ = entorno_paquete
    assert inicial.is_dir()
    fuentes = c.get("/api/fuentes").json()
    assert [f["id"] for f in fuentes if f["disponible"]] == ["carpeta-1"]
    assert fuentes[0]["nombre"] == "Mis artículos" and "repositorio" not in [f["id"] for f in fuentes]


def test_carpeta_local_listar_ingresar_y_quitar(entorno_paquete):
    c, inicial, tmp = entorno_paquete
    (inicial / "sub").mkdir()
    (inicial / "sub" / "GOMEZ_DOSSIER.docx").write_bytes(docx_bytes("Texto  ficticio."))
    (inicial / "~$GOMEZ_DOSSIER.docx").write_bytes(b"temporal de Word")
    (inicial / "notas.txt").write_text("no es docx")
    docs = c.get("/api/fuentes/carpeta-1/documentos").json()
    assert [d["ruta"] for d in docs] == ["sub/GOMEZ_DOSSIER.docx"]
    e = c.post("/api/fuentes/carpeta-1/ingresar", json={"ruta": "sub/GOMEZ_DOSSIER.docx"}).json()
    assert e["fuente"]["tipo"] == "carpeta" and e["fuente"]["fuente"] == "Mis artículos"
    assert c.get("/api/fuentes/carpeta-1/documentos").json()[0]["ingresado_en"] == e["id"]
    # una segunda carpeta
    otra = tmp / "Otra carpeta"
    otra.mkdir()
    f = c.post("/api/fuentes/carpetas", json={"ruta": str(otra), "nombre": "Número 3"}).json()
    assert f["id"] == "carpeta-2" and f["nombre"] == "Número 3"
    assert c.post("/api/fuentes/carpetas", json={"ruta": str(otra)}).status_code == 400  # repetida
    assert c.delete("/api/fuentes/carpetas/carpeta-2").json()["ok"]
    assert otra.is_dir(), "quitar de la lista no borra la carpeta"
    assert "carpeta-2" not in [x["id"] for x in c.get("/api/fuentes").json()]


def test_carpeta_rutas_invalidas(entorno_paquete):
    c, _, tmp = entorno_paquete
    for ruta, texto in [("", "Escribí"), ("relativa/carpeta", "completa"), (str(tmp / "no-existe"), "No existe")]:
        r = c.post("/api/fuentes/carpetas", json={"ruta": ruta})
        assert r.status_code == 400 and texto in r.json()["detalle"], ruta


def test_carpeta_desaparecida_da_mensaje_claro(entorno_paquete):
    c, _, tmp = entorno_paquete
    temporal = tmp / "usb"
    temporal.mkdir()
    fid = c.post("/api/fuentes/carpetas", json={"ruta": str(temporal)}).json()["id"]
    temporal.rmdir()
    r = c.get(f"/api/fuentes/{fid}/documentos")
    assert r.status_code == 400 and "No se encuentra la carpeta" in r.json()["detalle"]


def test_carpeta_no_permite_salir(entorno_paquete):
    c, _, _ = entorno_paquete
    r = c.post("/api/fuentes/carpeta-1/ingresar", json={"ruta": "../../datos/x.docx"})
    assert r.status_code == 400


def test_restablecer_politica_por_defecto(entorno):
    c, _, _ = entorno
    p = c.get("/api/politica").json()
    p["reglas"] = {"WHITESPACE_RULE": {"accion": "ignorar"}}
    c.put("/api/politica", json=p)
    meta = c.post("/api/politica/restablecer").json()
    assert meta["version"] == "p003" and meta["nota"] == "Política por defecto restablecida"
    reglas = c.get("/api/politica").json()["reglas"]
    assert reglas["WHITESPACE_RULE"]["accion"] == "cambio" and len(reglas) == 547


# ------------------------------------------------- privacidad (etapa 2, etapa 0)
def _docx_grande(mb: float = 1.5) -> bytes:
    """Un .docx ficticio de más de 1 MB (relleno sin comprimir)."""
    import zipfile
    b = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(docx_bytes("Texto ficticio.")), "r") as origen, \
            zipfile.ZipFile(b, "w") as z:
        for item in origen.infolist():
            z.writestr(item, origen.read(item.filename))
        z.writestr(zipfile.ZipInfo("word/media/relleno.bin"), os.urandom(int(mb * 1024 * 1024)))
    return b.getvalue()


def test_subidas_grandes_usan_temporales_de_la_carpeta_de_datos(entorno, monkeypatch):
    """P5: lo que Starlette vuelca a disco queda dentro de datos/tmp/app."""
    import tempfile
    c, srv, cfg = entorno
    usados = []
    original = tempfile.TemporaryFile

    def espia(*a, **k):
        usados.append(k.get("dir") or tempfile.gettempdir())
        return original(*a, **k)

    monkeypatch.setattr(tempfile, "TemporaryFile", espia)
    r = c.post("/api/expedientes", files={"archivo": ("GRANDE.docx", _docx_grande())})
    assert r.status_code == 200, r.text
    assert usados, "se esperaba que el archivo se volcara a disco"
    assert all(Path(u).resolve().is_relative_to((cfg.datos / "tmp").resolve()) for u in usados)
    assert not any((cfg.datos / "tmp" / "app").iterdir()), "no quedan temporales"


def test_temporales_se_vacian_al_iniciar(tmp_path):
    from app.servicio import preparar_temporales
    viejo = tmp_path / "tmp" / "app" / "resto.bin"
    viejo.parent.mkdir(parents=True)
    viejo.write_bytes(b"x")
    preparar_temporales(tmp_path)
    assert not viejo.exists()


def test_deteccion_de_carpetas_en_la_nube():
    from pathlib import PureWindowsPath
    from app.fuentes import servicio_de_nube as nube
    assert nube(PureWindowsPath(r"C:\Users\x\OneDrive\Documentos\Asistente editorial")) == "OneDrive"
    assert nube(PureWindowsPath(r"C:\Users\x\OneDrive - Universidad\Docs")) == "OneDrive"
    assert nube("/home/x/Dropbox/articulos") == "Dropbox"
    assert nube("/Users/x/Library/Mobile Documents/com~apple~CloudDocs/a") == "iCloud"
    assert nube(PureWindowsPath(r"C:\Users\x\Documents\Asistente editorial")) is None
    assert nube("/home/x/megafono") is None


def test_estado_y_fuentes_informan_nube(entorno_paquete):
    c, _, tmp = entorno_paquete
    nube = tmp / "Dropbox" / "revista"
    nube.mkdir(parents=True)
    fid = c.post("/api/fuentes/carpetas", json={"ruta": str(nube)}).json()["id"]
    f = next(x for x in c.get("/api/fuentes").json() if x["id"] == fid)
    assert f["nube"] == "Dropbox"
    e = c.get("/api/estado").json()
    assert str(nube) in e["carpetas_en_nube"] and "temporales" in e
