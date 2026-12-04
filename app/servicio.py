"""Operaciones de la app: ingreso, revisión con LanguageTool y estado."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

from . import catalogo
from .almacen import ErrorAlmacen, Expedientes, Politicas, Versionado, ahora, escribir_json, leer_json, sha256_bytes
from .config import Config
from .editorial import comparar as cmp
from .editorial import formato as fmt
from .editorial import funciones, paquetes as pq, reglas as rg
from .editorial.motor import Configuracion, Motor, accion_de, probar_regla
from .fuentes import Fuentes, servicio_de_nube
from .motor import rv

RETRO_VALORES = ("aceptada", "rechazada", "modificada", "falso_positivo", "excepcion", "alerta_util")


def _abrir(url: str, timeout: float = 3):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return op.open(url, timeout=timeout)


def preparar_temporales(datos: Path) -> Path:
    """Medida de privacidad P5: los temporales (p. ej., archivos subidos de más
    de 1 MB, que Starlette guarda en disco mientras procesa el pedido) se crean
    dentro de la carpeta de datos y no en el temporal del sistema. La carpeta
    se vacía al iniciar."""
    import shutil
    import tempfile
    tmp = datos / "tmp" / "app"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    tempfile.tempdir = str(tmp)
    return tmp


class Servicio:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        cfg.datos.mkdir(parents=True, exist_ok=True)
        self.tmp = preparar_temporales(cfg.datos)
        self.expedientes = Expedientes(cfg.datos)
        self.politicas = Politicas(cfg.datos, cfg.politica_inicial)
        self.fuentes = Fuentes(cfg.datos, cfg.articulos, cfg.carpeta_inicial)
        self.consultar = rv.consultar_lt  # reemplazable en pruebas
        self.propio = pq.Almacen(cfg.datos)
        self.perfiles = Versionado(cfg.datos / "perfiles_formato", "f", fmt.PERFIL_INICIAL, fmt.validar_perfil,
                                   "Perfil inicial: normas de la revista (config/perfiles_formato/re.json)")
        self._migrar_politica()

    def _migrar_politica(self) -> None:
        """Etapa 1: las políticas anteriores (p001…) se conservan; se agrega una
        versión nueva con la sección de paquetes, sin cambiar ninguna acción."""
        act = self.politicas.activa()
        if "paquetes" not in act:
            nueva = dict(act, paquetes=dict(catalogo.PAQUETES_POR_DEFECTO),
                         zonas=act.get("zonas", {"referencia_lt": "omitir"}), version=2)
            self.politicas.guardar(nueva, "sistema", "Migración: se agregan los paquetes de reglas (etapa 1). "
                                   "Las acciones de LanguageTool no cambian.")

    # ---------------------------------------------------------------- paquetes
    def todos_los_paquetes(self) -> list[dict]:
        perfil = self.perfiles.activo()
        return pq.incluidos() + [self.propio.paquete(), pq.validar_paquete(fmt.paquete_desde_perfil(perfil))]

    def configuracion(self, exp_id: str | None = None) -> Configuracion:
        return Configuracion(paquetes=self.todos_los_paquetes(), politica=self.politicas.activa(),
                             perfil_formato=self.perfiles.activo(), entradas=self.propio.entradas(exp_id))

    def resumen_paquetes(self) -> list[dict]:
        estado = self.politicas.activa().get("paquetes", {})
        salida = []
        for p in self.todos_los_paquetes():
            salida.append({"id": p["id"], "nombre": p["nombre"], "version": p["version"],
                           "descripcion": p.get("descripcion", ""), "solo_lectura": p.get("solo_lectura", False),
                           "activo": estado.get(p["id"], {}).get("activo", p.get("activo_por_defecto", True)),
                           "reglas": len(p["reglas"]), "huella": p.get("huella", "")[:12]})
        return salida

    def catalogo_propio(self) -> list[dict]:
        """Reglas de todos los paquetes, para el tablero (sin los ejemplos largos)."""
        pol = self.politicas.activa()
        salida = []
        for p in self.todos_los_paquetes():
            for r in p["reglas"]:
                salida.append({k: r.get(k) for k in ("id", "nombre", "descripcion", "explicacion", "clase", "categoria",
                                                     "riesgo", "accion_predeterminada", "activa_por_defecto",
                                                     "estado_implementacion", "estado_validacion", "fuente", "zonas",
                                                     "deteccion", "sugerencia", "ejemplos", "version", "historial")}
                              | {"paquete": p["id"], "paquete_nombre": p["nombre"],
                                 "editable": p["id"] == pq.PAQUETE_PROPIO,
                                 "accion_efectiva": accion_de(r, pol)})
        return salida

    def probar(self, regla: dict) -> dict:
        try:
            r = rg.validar(regla, funciones.nombres())
        except rg.ErrorRegla as e:
            raise ErrorAlmacen(str(e))
        return probar_regla(r, rv, self.perfiles.activo())

    def guardar_regla(self, regla: dict, usuario: str) -> dict:
        return self.propio.guardar_regla(regla, usuario, lambda r: probar_regla(r, rv, self.perfiles.activo()))

    def duplicados(self, formas: list[str]) -> dict:
        """Reglas que ya cubren esas formas (propias o de LanguageTool)."""
        from difflib import SequenceMatcher
        normal = [f.strip().lower() for f in formas if f.strip()]
        propias = []
        for r in self.catalogo_propio():
            d = r.get("deteccion") or {}
            if d.get("tipo") != "palabra":
                continue
            for f in d.get("formas", []):
                for x in normal:
                    sim = SequenceMatcher(None, f.lower(), x).ratio()
                    if sim >= 0.85:
                        propias.append({"id": r["id"], "forma": f, "similitud": round(sim, 2)})
        lt = []
        if self.estado_lt()["activo"] and normal:
            try:
                for m in self.consultar(self.cfg.lt_url, " ".join(f"Ejemplo {x}." for x in formas)):
                    lt.append({"id": m["rule"]["id"], "mensaje": m["message"]})
            except OSError:
                pass
        return {"propias": propias, "languagetool": lt}

    # ---------------------------------------------------------------- importar
    def previa_importacion(self, datos: dict) -> dict:
        try:
            nuevo = pq.validar_paquete(dict(datos, id=pq.PAQUETE_PROPIO) if datos.get("id") in (None, pq.PAQUETE_PROPIO)
                                       else datos)
        except rg.ErrorRegla as e:
            return {"valido": False, "errores": [str(e)]}
        if nuevo["id"] != pq.PAQUETE_PROPIO:
            return {"valido": False, "errores": [f"Solo se puede importar el paquete propio ({pq.PAQUETE_PROPIO}); "
                                                 f"este es {nuevo['id']}."]}
        fallas = []
        for r in nuevo["reglas"]:
            res = probar_regla(r, rv, self.perfiles.activo())
            if not res["ok"]:
                fallas.append(r["id"])
        actual = {r["id"]: r for r in self.propio.paquete()["reglas"]}
        entrantes = {r["id"]: r for r in nuevo["reglas"]}
        limpio = lambda r: {k: v for k, v in r.items() if k not in ("historial", "version")}  # noqa: E731
        return {"valido": not fallas, "errores": [f"Ejemplos que fallan en: {', '.join(fallas)}"] if fallas else [],
                "agrega": sorted(set(entrantes) - set(actual)), "quita": sorted(set(actual) - set(entrantes)),
                "cambia": sorted(k for k in set(actual) & set(entrantes) if limpio(actual[k]) != limpio(entrantes[k])),
                "sin_cambios": sorted(k for k in set(actual) & set(entrantes) if limpio(actual[k]) == limpio(entrantes[k])),
                "version": nuevo["version"], "reglas": len(nuevo["reglas"])}

    def importar(self, datos: dict, usuario: str) -> dict:
        previa = self.previa_importacion(datos)
        if not previa["valido"]:
            raise ErrorAlmacen(" ".join(previa["errores"]))
        return self.propio.reemplazar(datos, usuario, f"Importado (versión {previa['version']}): "
                                      f"+{len(previa['agrega'])} −{len(previa['quita'])} ~{len(previa['cambia'])}")

    def previa_politica(self, datos: dict) -> dict:
        limpio = {k: v for k, v in datos.items() if k != "_meta"}
        try:
            rv.Politica(limpio)
        except SystemExit as e:
            return {"valido": False, "errores": [str(e)]}
        act = self.politicas.activa()
        a, b = act.get("reglas", {}), limpio.get("reglas", {})
        cambia = sorted(k for k in set(a) & set(b) if a[k].get("accion") != b[k].get("accion"))
        return {"valido": True, "errores": [], "agrega": sorted(set(b) - set(a)), "quita": sorted(set(a) - set(b)),
                "cambia": cambia, "paquetes": limpio.get("paquetes", {})}

    # ---------------------------------------------------------------- estado
    def estado_lt(self) -> dict:
        try:
            with _abrir(f"{self.cfg.lt_url}/v2/info") as r:
                sw = json.load(r)["software"]
            return {"activo": True, "version": sw.get("version"), "direccion": self.cfg.lt_url}
        except (OSError, ValueError, KeyError):
            return {"activo": False, "version": None, "direccion": self.cfg.lt_url}

    def estado(self, usuario: str) -> dict:
        return {
            "app": {"activo": True, "direccion": f"http://127.0.0.1:{self.cfg.puerto}"},
            "languagetool": self.estado_lt(),
            "datos": str(self.cfg.datos),
            "carpetas": [f["ubicacion"] for f in self.fuentes.info() if f.get("tipo") == "carpeta"],
            "carpetas_en_nube": [f["ubicacion"] for f in self.fuentes.info()
                                 if f.get("tipo") == "carpeta" and f.get("nube")],
            "datos_en_nube": servicio_de_nube(self.cfg.datos),
            "temporales": str(self.tmp),
            "paquetes": [{"id": p["id"], "version": p["version"], "activo": p["activo"]} for p in self.resumen_paquetes()],
            "perfil_formato": self.perfiles.activo().get("_meta", {}).get("version"),
            "usuario": usuario,
            "inicio_de_sesion": False,
        }

    # ---------------------------------------------------------------- fuentes
    def listar_fuentes(self) -> list[dict]:
        return self.fuentes.info()

    def documentos_de_fuente(self, fid: str) -> list[dict]:
        fuente = self.fuentes.obtener(fid)
        docs = fuente.listar()
        huellas = self.expedientes.huellas()
        for d in docs:  # marca los ya ingresados, por huella
            d["ingresado_en"] = huellas.get(fuente.huella(d))
        return docs

    def ingresar_de_fuente(self, fid: str, ruta: str, usuario: str) -> dict:
        fuente = self.fuentes.obtener(fid)
        datos, nombre = fuente.leer(ruta)
        origen = {"tipo": fuente.tipo, "fuente": fuente.nombre, "ruta": str(fuente.carpeta / ruta)}
        return self.expedientes.crear(datos, nombre, origen, usuario)

    def ingresar_subido(self, datos: bytes, nombre: str, usuario: str) -> dict:
        return self.expedientes.crear(datos, nombre, {"tipo": "subida", "ruta": nombre}, usuario)

    # ---------------------------------------------------------------- revisión
    def revisar(self, exp_id: str, version: int, usuario: str) -> dict:
        lt = self.estado_lt()
        if not lt["activo"]:
            raise ErrorAlmacen("LanguageTool no está en marcha. Inicialo y volvé a intentar.")
        ruta = self.expedientes.ruta_version(exp_id, version)
        pol_datos = self.politicas.activa()
        vid = pol_datos.get("_meta", {}).get("version", "?")
        politica = rv.Politica({k: v for k, v in pol_datos.items() if k != "_meta"},
                               f"política {vid}")
        e = self.expedientes.obtener(exp_id)
        n_rev = len(e["revisiones"]) + 1
        d = self.expedientes.dir_revision(exp_id, n_rev)
        if d.exists():
            raise ErrorAlmacen(f"Ya existe la revisión r{n_rev:03d}; no se sobrescribe.")
        d.mkdir(parents=True)
        conf = self.configuracion(exp_id)
        try:
            out_docx, out_html, res = rv.revisar(ruta, d, self.cfg.lt_url, politica,
                                                 consultar=self.consultar, motor=Motor(conf, rv))
        except urllib.error.URLError as err:
            raise ErrorAlmacen(f"No se pudo consultar LanguageTool: {err.reason}")
        nueva = self.expedientes.agregar_version(
            exp_id, out_docx.read_bytes(), out_docx.name, "revision-lt", version, usuario,
            f"Generada por la revisión r{n_rev:03d} (LanguageTool, política {vid})",
            {"revision": n_rev})
        out_docx.unlink()  # el archivo queda guardado como versión inmutable
        resumen = json.loads(next(d.glob("*_resumen.json")).read_text(encoding="utf8"))
        rev = {
            "n": n_rev, "fecha": ahora(), "usuario": usuario,
            "version_revisada": version, "version_generada": nueva["n"],
            "politica": vid, "motor": f"LanguageTool {lt['version']}",
            "paquetes": {p["id"]: p["version"] for p in conf.paquetes
                         if conf.politica.get("paquetes", {}).get(p["id"], {}).get("activo", p.get("activo_por_defecto", True))},
            "perfil_formato": conf.perfil_formato.get("_meta", {}).get("version"),
            "elementos": res.modelo,
            "observaciones": resumen["observaciones"], "por_accion": resumen["por_accion"],
            "archivos": {"informe": next(d.glob("*_informe.html")).name,
                         "observaciones": next(d.glob("*_observaciones.json")).name,
                         "resumen": next(d.glob("*_resumen.json")).name},
        }
        return self.expedientes.registrar_revision(exp_id, rev)

    # ---------------------------------------------------------------- formato
    def modelo_version(self, exp_id: str, version: int) -> dict:
        import docx
        from .editorial import modelo as md
        doc = docx.Document(str(self.expedientes.ruta_version(exp_id, version)))
        m = md.construir(doc)
        perfil = self.perfiles.activo()
        return {"elementos": [{k: e.a_dict()[k] for k in ("n", "tipo", "certeza", "motivo", "region", "en_tabla")}
                              | {"inicio": e.texto[:90]} for e in m.elementos],
                "resumen": m.resumen(), "avisos": m.avisos, "formato": fmt.tabla(m, perfil), "pagina": m.pagina}

    def aplicar_formato(self, exp_id: str, version: int, seleccion: list, usuario: str) -> dict:
        ruta = self.expedientes.ruta_version(exp_id, version)
        perfil = self.perfiles.activo()
        pares = [(str(s[0]), str(s[1])) for s in seleccion if isinstance(s, (list, tuple)) and len(s) == 2]
        if not pares:
            raise ErrorAlmacen("Elegí al menos una propiedad de formato para aplicar.")
        try:
            nuevos, informe = fmt.aplicar(ruta.read_bytes(), perfil, pares)
        except RuntimeError as e:
            raise ErrorAlmacen(str(e))
        if not informe["aplicados"]:
            raise ErrorAlmacen("No había nada que cambiar con esas propiedades (o los párrafos tienen clasificación incierta).")
        e = self.expedientes.obtener(exp_id)
        nombre = next(v for v in e["versiones"] if v["n"] == version)["nombre_original"]
        resumen = ", ".join(f"{k} ({v})" for k, v in informe["aplicados"].items())
        v = self.expedientes.agregar_version(exp_id, nuevos, nombre, "formato", version, usuario,
                                             f"Formato aplicado según el perfil {perfil.get('_meta', {}).get('version')}: {resumen}",
                                             {"formato": informe})
        return v

    # ---------------------------------------------------------------- comparación
    def comparar(self, exp_id: str, a: int, b: int, usuario: str) -> dict:
        if a == b:
            raise ErrorAlmacen("Elegí dos versiones distintas.")
        datos_a = self.expedientes.ruta_version(exp_id, a).read_bytes()
        datos_b = self.expedientes.ruta_version(exp_id, b).read_bytes()
        r = cmp.comparar(datos_a, datos_b)
        d = self.expedientes._dir(exp_id) / "comparaciones"
        d.mkdir(exist_ok=True)
        n = len(list(d.glob("c*.json"))) + 1
        r |= {"n": n, "version_a": a, "version_b": b, "fecha": ahora(), "usuario": usuario}
        escribir_json(d / f"c{n:03d}.json", r)
        return r

    def comparaciones(self, exp_id: str) -> list[dict]:
        d = self.expedientes._dir(exp_id) / "comparaciones"
        return [{k: x[k] for k in ("n", "version_a", "version_b", "fecha", "resumen")}
                for x in (leer_json(f) for f in sorted(d.glob("c*.json")))] if d.exists() else []

    def comparacion(self, exp_id: str, n: int) -> dict:
        f = self.expedientes._dir(exp_id) / "comparaciones" / f"c{int(n):03d}.json"
        if not f.exists():
            raise ErrorAlmacen("No existe esa comparación.")
        return leer_json(f)

    def candidatas(self) -> list[dict]:
        """Patrones entre TODAS las comparaciones guardadas (la última de cada expediente)."""
        lotes = []
        for e in self.expedientes.listar():
            comps = self.comparaciones(e["id"])
            if comps:
                c = self.comparacion(e["id"], comps[-1]["n"])
                texto = "\n".join(cmp.textos(self.expedientes.ruta_version(e["id"], c["version_a"]).read_bytes()))
                lotes.append((c["cambios"], texto))
        return cmp.patrones_de(lotes) if lotes else []

    def regla_de_candidata(self, patron: dict) -> dict:
        import re as _re
        base = _re.sub(r"[^A-Z0-9]+", "_", patron.get("antes", "").upper()).strip("_")[:30] or "PATRON"
        ids = {r["id"] for r in self.propio.paquete()["reglas"]}
        rid, k = f"RE-ESTILO.OBSERVADO.{base}", 2
        while rid in ids:
            rid, k = f"RE-ESTILO.OBSERVADO.{base}_{k}", k + 1
        return cmp.regla_desde_patron(patron, rid)

    # ---------------------------------------------------------------- retroalimentación
    def retro(self, exp_id: str, n: int) -> dict:
        f = self.expedientes.dir_revision(exp_id, n) / "retroalimentacion.json"
        return leer_json(f) if f.exists() else {}

    def guardar_retro(self, exp_id: str, n: int, indice: int, valor: str, usuario: str) -> dict:
        if valor not in RETRO_VALORES + ("",):
            raise ErrorAlmacen("Valor de retroalimentación no válido.")
        obs = leer_json(self.archivo_revision(exp_id, n, "observaciones"))["observaciones"]
        if not 0 <= indice < len(obs):
            raise ErrorAlmacen("Observación inexistente.")
        f = self.expedientes.dir_revision(exp_id, n) / "retroalimentacion.json"
        datos = leer_json(f) if f.exists() else {}
        if valor:
            datos[str(indice)] = {"valor": valor, "regla": obs[indice]["regla"],
                                  "paquete": obs[indice].get("paquete", "LT-ES"), "fecha": ahora(), "usuario": usuario}
        else:
            datos.pop(str(indice), None)
        escribir_json(f, datos)
        return datos

    def evaluacion(self) -> dict:
        """Indicadores agregados de todas las revisiones: solo conteos, sin texto."""
        from collections import Counter
        por_regla: dict[str, Counter] = {}
        revisiones = palabras = 0
        acciones = Counter()
        for e in self.expedientes.listar():
            exp = self.expedientes.obtener(e["id"])
            for r in exp["revisiones"]:
                revisiones += 1
                d = self.expedientes.dir_revision(e["id"], r["n"])
                try:
                    res = leer_json(next(d.glob("*_resumen.json")))
                except StopIteration:
                    continue
                palabras += res.get("palabras", 0)
                acciones.update(res.get("por_accion", {}))
                for regla, cuenta in res.get("por_regla", {}).items():
                    por_regla.setdefault(regla, Counter()).update({"observaciones": sum(cuenta.values())})
                for v in self.retro(e["id"], r["n"]).values():
                    por_regla.setdefault(v["regla"], Counter()).update({v["valor"]: 1})
        filas = []
        for regla, c in por_regla.items():
            marcadas = sum(c[v] for v in RETRO_VALORES)
            fila = {"regla": regla, "observaciones": c["observaciones"], **{v: c[v] for v in RETRO_VALORES},
                    "marcadas": marcadas}
            fila["proporcion_aceptadas"] = round((c["aceptada"] + c["alerta_util"]) / marcadas, 2) if marcadas else None
            fila["proporcion_falsos_positivos"] = round(c["falso_positivo"] / marcadas, 2) if marcadas else None
            filas.append(fila)
        filas.sort(key=lambda f: (-(f["falso_positivo"] or 0), -f["observaciones"]))
        return {"aviso": "Solo conteos: no contiene texto de los artículos.", "revisiones": revisiones,
                "palabras_revisadas": palabras, "por_accion": dict(acciones), "por_regla": filas}

    def archivo_revision(self, exp_id: str, n: int, tipo: str) -> Path:
        e = self.expedientes.obtener(exp_id)
        rev = next((r for r in e["revisiones"] if r["n"] == n), None)
        if not rev or tipo not in rev["archivos"]:
            raise ErrorAlmacen("No existe esa revisión o ese archivo.")
        return self.expedientes.dir_revision(exp_id, n) / rev["archivos"][tipo]

    # ---------------------------------------------------------------- catálogo
    def catalogo(self) -> dict:
        lt = self.estado_lt()
        return catalogo.cargar(self.cfg.lt_url if lt["activo"] else None)
