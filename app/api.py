"""API web local. Escucha solo en 127.0.0.1 (ver __main__.py)."""

from __future__ import annotations

from pathlib import Path

from fastapi import Body, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .almacen import ErrorAlmacen
from .config import Config, usuario_actual
from .servicio import Servicio

WEB = Path(__file__).resolve().parent / "web"
MAX_BYTES = 50 * 1024 * 1024


def crear_app(cfg: Config | None = None, hosts_extra: tuple[str, ...] = ()) -> FastAPI:
    cfg = cfg or Config.desde_entorno()
    srv = Servicio(cfg)
    # Telemetría de FastAPI apagada explícitamente (además, no hay exportadores instalados).
    app = FastAPI(title="Asistente editorial", docs_url=None, redoc_url=None, openapi_url=None,
                  telemetry={"auto_configure": False})
    # Solo se aceptan pedidos dirigidos a esta computadora (evita DNS rebinding).
    app.add_middleware(TrustedHostMiddleware,
                       allowed_hosts=["127.0.0.1", "localhost", *hosts_extra])
    app.state.servicio = srv

    @app.exception_handler(ErrorAlmacen)
    async def _error(_: Request, exc: ErrorAlmacen):
        return JSONResponse({"detalle": str(exc)}, status_code=400)

    # ------------------------------------------------------------- estado
    @app.get("/api/estado")
    def estado(usuario: str = Depends(usuario_actual)):
        return srv.estado(usuario)

    @app.get("/api/catalogo")
    def catalogo():
        return srv.catalogo()

    # ------------------------------------------------------------- políticas
    @app.get("/api/politica")
    def politica_activa():
        return srv.politicas.activa()

    @app.put("/api/politica")
    def guardar_politica(datos: dict = Body(...), usuario: str = Depends(usuario_actual)):
        nota = datos.pop("_nota", "")
        return srv.politicas.guardar(datos, usuario, nota)

    @app.get("/api/politica/historial")
    def historial():
        return srv.politicas.listar()

    @app.get("/api/politica/historial/{vid}")
    def version_politica(vid: str):
        return srv.politicas.obtener(vid)

    @app.post("/api/politica/restablecer")
    def restablecer(usuario: str = Depends(usuario_actual)):
        return srv.politicas.restablecer(cfg.politica_inicial, usuario)

    @app.post("/api/politica/historial/{vid}/restaurar")
    def restaurar(vid: str, usuario: str = Depends(usuario_actual)):
        return srv.politicas.restaurar(vid, usuario)

    # ------------------------------------------------------------- fuentes
    @app.get("/api/fuentes")
    def fuentes():
        return srv.listar_fuentes()

    @app.post("/api/fuentes/carpetas")
    def agregar_carpeta(datos: dict = Body(...)):
        return srv.fuentes.agregar_carpeta(datos.get("ruta", ""), datos.get("nombre", ""))

    @app.delete("/api/fuentes/carpetas/{fid}")
    def quitar_carpeta(fid: str):
        srv.fuentes.quitar_carpeta(fid)
        return {"ok": True}

    @app.get("/api/fuentes/{fid}/documentos")
    def documentos(fid: str):
        return srv.documentos_de_fuente(fid)

    @app.post("/api/fuentes/{fid}/ingresar")
    def ingresar(fid: str, datos: dict = Body(...), usuario: str = Depends(usuario_actual)):
        return srv.ingresar_de_fuente(fid, datos.get("ruta", ""), usuario)

    # ------------------------------------------------------------- expedientes
    async def _leer(archivo: UploadFile) -> bytes:
        datos = await archivo.read()
        if len(datos) > MAX_BYTES:
            raise ErrorAlmacen("El archivo supera los 50 MB.")
        return datos

    @app.post("/api/expedientes")
    async def subir(archivo: UploadFile = File(...), usuario: str = Depends(usuario_actual)):
        return srv.ingresar_subido(await _leer(archivo), archivo.filename or "", usuario)

    @app.get("/api/expedientes")
    def listar():
        return srv.expedientes.listar()

    @app.get("/api/expedientes/{exp_id}")
    def obtener(exp_id: str):
        return srv.expedientes.obtener(exp_id)

    @app.get("/api/expedientes/{exp_id}/verificar")
    def verificar(exp_id: str):
        return srv.expedientes.verificar(exp_id)

    @app.post("/api/expedientes/{exp_id}/versiones")
    async def nueva_version(exp_id: str, archivo: UploadFile = File(...),
                            deriva_de: int = Form(...), nota: str = Form(""),
                            usuario: str = Depends(usuario_actual)):
        return srv.expedientes.agregar_version(
            exp_id, await _leer(archivo), archivo.filename or "", "manual",
            deriva_de, usuario, nota)

    @app.get("/api/expedientes/{exp_id}/versiones/{n}/archivo")
    def descargar(exp_id: str, n: int):
        e = srv.expedientes.obtener(exp_id)
        v = next((v for v in e["versiones"] if v["n"] == n), None)
        if not v:
            raise HTTPException(404, "No existe esa versión.")
        return FileResponse(srv.expedientes.ruta_version(exp_id, n),
                            filename=f"{e['titulo']}_v{n:03d}_{v['tipo']}.docx")

    @app.post("/api/expedientes/{exp_id}/revisar")
    def revisar(exp_id: str, datos: dict = Body(...), usuario: str = Depends(usuario_actual)):
        return srv.revisar(exp_id, int(datos["version"]), usuario)

    @app.get("/api/expedientes/{exp_id}/revisiones/{n}/{tipo}")
    def archivo_revision(exp_id: str, n: int, tipo: str):
        ruta = srv.archivo_revision(exp_id, n, tipo)
        media = "text/html" if ruta.suffix == ".html" else "application/json"
        return FileResponse(ruta, media_type=media)

    @app.get("/api/expedientes/{exp_id}/retro/{n}")
    def retro(exp_id: str, n: int):
        return srv.retro(exp_id, n)

    @app.post("/api/expedientes/{exp_id}/retro/{n}")
    def guardar_retro(exp_id: str, n: int, datos: dict = Body(...), usuario: str = Depends(usuario_actual)):
        return srv.guardar_retro(exp_id, n, int(datos.get("indice", -1)), str(datos.get("valor", "")), usuario)

    # ------------------------------------------------------------- modelo y formato
    @app.get("/api/expedientes/{exp_id}/versiones/{n}/modelo")
    def modelo(exp_id: str, n: int):
        return srv.modelo_version(exp_id, n)

    @app.post("/api/expedientes/{exp_id}/formato")
    def aplicar_formato(exp_id: str, datos: dict = Body(...), usuario: str = Depends(usuario_actual)):
        return srv.aplicar_formato(exp_id, int(datos["version"]), datos.get("seleccion", []), usuario)

    @app.get("/api/perfil-formato")
    def perfil_formato():
        return srv.perfiles.activo()

    @app.put("/api/perfil-formato")
    def guardar_perfil(datos: dict = Body(...), usuario: str = Depends(usuario_actual)):
        nota = datos.pop("_nota", "")
        return srv.perfiles.guardar(datos, usuario, nota)

    @app.get("/api/perfil-formato/historial")
    def historial_perfil():
        return srv.perfiles.listar()

    @app.post("/api/perfil-formato/historial/{vid}/restaurar")
    def restaurar_perfil(vid: str, usuario: str = Depends(usuario_actual)):
        return srv.perfiles.restaurar(vid, usuario)

    # ------------------------------------------------------------- comparación
    @app.post("/api/expedientes/{exp_id}/comparar")
    def comparar(exp_id: str, datos: dict = Body(...), usuario: str = Depends(usuario_actual)):
        return srv.comparar(exp_id, int(datos["a"]), int(datos["b"]), usuario)

    @app.get("/api/expedientes/{exp_id}/comparaciones")
    def comparaciones(exp_id: str):
        return srv.comparaciones(exp_id)

    @app.get("/api/expedientes/{exp_id}/comparaciones/{n}")
    def comparacion(exp_id: str, n: int):
        return srv.comparacion(exp_id, n)

    @app.get("/api/candidatas")
    def candidatas():
        return srv.candidatas()

    @app.post("/api/candidatas/regla")
    def regla_de_candidata(datos: dict = Body(...)):
        return srv.regla_de_candidata(datos)

    # ------------------------------------------------------------- paquetes y reglas propias
    @app.get("/api/paquetes")
    def paquetes():
        return srv.resumen_paquetes()

    @app.get("/api/reglas-propias")
    def reglas_propias():
        return srv.catalogo_propio()

    @app.post("/api/reglas-propias/probar")
    def probar_regla(datos: dict = Body(...)):
        return srv.probar(datos)

    @app.post("/api/reglas-propias")
    def guardar_regla(datos: dict = Body(...), usuario: str = Depends(usuario_actual)):
        return srv.guardar_regla(datos, usuario)

    @app.post("/api/reglas-propias/{rid}/estado")
    def estado_regla(rid: str, datos: dict = Body(...), usuario: str = Depends(usuario_actual)):
        return srv.propio.cambiar_estado(rid, str(datos.get("estado", "")), usuario)

    @app.post("/api/reglas-propias/duplicados")
    def duplicados(datos: dict = Body(...)):
        return srv.duplicados([str(f) for f in datos.get("formas", [])][:20])

    @app.get("/api/paquetes/RE-ESTILO/versiones")
    def versiones_propio():
        return srv.propio.versiones()

    @app.get("/api/paquetes/RE-ESTILO/exportar")
    def exportar_propio():
        p = srv.propio.paquete()
        return JSONResponse({k: v for k, v in p.items() if k != "_meta"},
                            headers={"Content-Disposition": f'attachment; filename="RE-ESTILO_{p["version"]}.json"'})

    @app.post("/api/paquetes/importar/previa")
    def previa_importar(datos: dict = Body(...)):
        return srv.previa_importacion(datos)

    @app.post("/api/paquetes/importar")
    def importar(datos: dict = Body(...), usuario: str = Depends(usuario_actual)):
        return srv.importar(datos, usuario)

    @app.get("/api/politica/exportar")
    def exportar_politica():
        p = srv.politicas.activa()
        return JSONResponse(p, headers={"Content-Disposition":
                                        f'attachment; filename="politica_{p.get("_meta", {}).get("version", "")}.json"'})

    @app.post("/api/politica/importar/previa")
    def previa_politica(datos: dict = Body(...)):
        return srv.previa_politica(datos)

    @app.get("/api/diccionario")
    def diccionario(expediente: str | None = None):
        return srv.propio.entradas(expediente, incluir_articulo=True)

    @app.post("/api/diccionario")
    def agregar_diccionario(datos: dict = Body(...), usuario: str = Depends(usuario_actual)):
        return srv.propio.agregar_entrada(datos, usuario)

    @app.delete("/api/diccionario/{eid}")
    def quitar_diccionario(eid: str):
        srv.propio.quitar_entrada(eid)
        return {"ok": True}

    # ------------------------------------------------------------- evaluación
    @app.get("/api/evaluacion")
    def evaluacion():
        return srv.evaluacion()

    @app.get("/api/evaluacion/corpus")
    def evaluacion_corpus():
        from .editorial import evaluar
        return evaluar.evaluar_corpus(srv.cfg.lt_url if srv.estado_lt()["activo"] else None)

    @app.get("/api/evaluacion/exportar")
    def exportar_evaluacion():
        return JSONResponse(srv.evaluacion(), headers={"Content-Disposition":
                                                       'attachment; filename="evaluacion_agregada.json"'})

    # ------------------------------------------------------------- interfaz
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    return app
