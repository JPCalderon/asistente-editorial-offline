"""Motor de comprobaciones: combina LanguageTool con los paquetes de reglas.

Flujo (ver docs/etapa2/02_ARQUITECTURA_Y_MODELO_DE_DATOS.md §2.2):
  1. modelo documental (una sola lectura del documento);
  2. observaciones de LanguageTool (adaptador LT-ES) y de los paquetes activos;
  3. filtrado por zonas protegidas y por excepciones explícitas;
  4. duplicados y conflictos: el mismo fragmento con la misma sugerencia se
     muestra una vez (registrando las dos reglas); sugerencias distintas se
     marcan como conflicto y nunca se aplican como cambio;
  5. política: cambio · comentario · alerta (solo en el informe) · ignorar.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import formato, funciones, modelo as md, reglas as rg

ZONAS_ENLACE = {"url", "doi", "correo"}
NOMBRES_ZONA = {"cita_textual": "cita textual", "cita_bloque": "cita en bloque", "referencia": "lista de referencias",
                "url": "dirección web", "doi": "DOI", "correo": "correo electrónico"}


@dataclass
class Configuracion:
    paquetes: list[dict]                       # paquetes disponibles (incluidos + propio + RE-FORMATO)
    politica: dict                             # política vigente (reglas, paquetes, zonas…)
    perfil_formato: dict
    entradas: list[dict] = field(default_factory=list)   # diccionarios y excepciones aplicables


def paquetes_activos(cfg: Configuracion) -> list[dict]:
    estado = cfg.politica.get("paquetes", {})
    return [p for p in cfg.paquetes if estado.get(p["id"], {}).get("activo", p.get("activo_por_defecto", True))]


def accion_de(regla: dict, politica: dict) -> str | None:
    """Acción para una regla de paquete, o None si no se ejecuta."""
    if regla.get("estado_implementacion", "implementada") != "implementada":
        return None
    explicita = (politica.get("reglas", {}).get(regla["id"]) or {}).get("accion")
    if explicita:
        return None if explicita == "ignorar" else explicita
    return regla["accion_predeterminada"] if regla.get("activa_por_defecto", True) else None


class Motor:
    def __init__(self, cfg: Configuracion, rv):
        self.cfg, self.rv = cfg, rv
        self.ctx: dict = {"perfil_formato": cfg.perfil_formato}
        self.reglas: list[tuple[dict, str, dict, rg.Compilada | None]] = []
        for p in paquetes_activos(cfg):
            for r in p["reglas"]:
                a = accion_de(r, cfg.politica)
                if a:
                    c = rg.compilar(r) if r["deteccion"]["tipo"] in ("palabra", "regex") else None
                    self.reglas.append((p, a, r, c))
        self.zonas_lt = cfg.politica.get("zonas", {}).get("referencia_lt", "omitir")
        self.modelo: md.ModeloDocumental | None = None

    # -------------------------------------------------------- modelo y formato
    def preparar(self, doc) -> md.ModeloDocumental:
        self.modelo = md.construir(doc)
        self.ctx.pop("citas", None)
        return self.modelo

    def tabla_formato(self) -> list[dict]:
        return formato.tabla(self.modelo, self.cfg.perfil_formato)

    # -------------------------------------------------------- reglas propias
    def hallazgos(self, regla: dict, comp, modelo=None) -> list:
        modelo = modelo or self.modelo
        if comp is not None:
            salida = []
            for e in modelo.elementos:
                for h in rg.buscar(comp, e.texto):
                    if rg.aplica_en(regla, e, h.ini, h.fin):
                        salida.append((e, h))
            return salida
        nombre = regla["deteccion"].get("nombre")
        if nombre not in funciones.REGISTRO:
            return []
        hs = funciones.ejecutar(nombre, modelo, regla, self.ctx)
        if regla["deteccion"].get("filtrar_zonas"):
            hs = [(e, h) for e, h in hs if rg.aplica_en(regla, e, h.ini, h.fin)]
        return hs

    def propias(self) -> list:
        Obs = self.rv.Observacion
        salida = []
        for p, accion, r, comp in self.reglas:
            for e, h in self.hallazgos(r, comp):
                texto = e.texto
                zonas = e.zonas_en(h.ini, h.fin)
                mensaje = h.mensaje or r["descripcion"]
                if r.get("explicacion"):
                    mensaje += " " + r["explicacion"]
                fuente = r.get("fuente") or {}
                o = Obs(parrafo=e.n, inicio=h.ini, fin=h.fin, fragmento=texto[h.ini:h.fin], regla=r["id"],
                        categoria=f"{p['nombre']} · {r.get('categoria', '')}", categoria_id=f"{p['id']}:{r.get('categoria', '')}",
                        mensaje=mensaje, sugerencias=h.sugerencias, contexto=texto[max(0, h.ini - 40):h.fin + 40],
                        en_cita=bool(zonas & {"cita_textual", "cita_bloque"}))
                o.paquete, o.clase, o.riesgo = p["id"], r.get("clase", ""), r.get("riesgo", "")
                o.fuente = fuente.get("titulo", "") + (" (fuente pendiente de verificación)"
                                                       if fuente.get("verificada") is False else "")
                o.zona = ", ".join(sorted(zonas))
                o.tipo_elemento, o.certeza = e.tipo, e.certeza
                o.accion, o.motivo = self.decidir(o, accion, r, e)
                salida.append(o)
        return salida

    def decidir(self, o, accion: str, regla: dict, elemento) -> tuple[str, str]:
        motivo = f"política para {regla['id']}" if regla["id"] in self.cfg.politica.get("reglas", {}) \
            else f"acción predeterminada de la regla ({regla['accion_predeterminada']})"
        if accion == "cambio":
            if not o.sugerencias:
                return "comentario", "sin sugerencia concreta"
            if o.en_cita:
                return "comentario", "zona protegida (cita): no se modifica"
            if elemento.certeza == "baja":
                return "comentario", "clasificación incierta del párrafo"
        return accion, motivo

    # -------------------------------------------------------- LanguageTool
    def ajustar_lt(self, o) -> None:
        o.paquete = "LT-ES"
        e = self.modelo.por_n.get(o.parrafo) if self.modelo else None
        if e is None:
            return
        zonas = e.zonas_en(o.inicio, o.fin)
        o.zona = ", ".join(sorted(zonas))
        o.tipo_elemento, o.certeza = e.tipo, e.certeza
        if o.accion == "omitida":
            return
        if zonas & ZONAS_ENLACE:
            o.accion, o.motivo = "omitida", "zona protegida: " + NOMBRES_ZONA[sorted(zonas & ZONAS_ENLACE)[0]]
        elif "referencia" in zonas and self.zonas_lt == "omitir":
            o.accion, o.motivo = "omitida", "zona protegida: lista de referencias (configurable)"
        elif zonas & {"cita_textual", "cita_bloque"}:
            o.en_cita = True
            if o.accion == "cambio":
                o.accion, o.motivo = "comentario", "zona protegida (cita): no se modifica"

    # -------------------------------------------------------- excepciones
    def excepcion(self, o, texto: str) -> dict | None:
        for ent in self.cfg.entradas:
            if o.regla not in ent.get("reglas", []):
                continue
            forma = ent["forma"]
            for m in re.finditer(re.escape(forma), texto, re.I):
                if m.start() <= o.inicio and o.fin <= m.end() + (1 if forma.endswith(".") else 0):
                    return ent
            if o.fragmento.lower() == forma.lower():
                return ent
        return None

    def filtrar(self, obs: list, textos_por_n: dict) -> None:
        for o in obs:
            if o.accion == "omitida":
                continue
            ent = self.excepcion(o, textos_por_n.get(o.parrafo, ""))
            if ent:
                o.accion = "omitida"
                o.motivo = f"excepción «{ent['forma']}» ({'diccionario general' if ent.get('solo_lectura') else ent['alcance']})"

    # -------------------------------------------------------- duplicados
    @staticmethod
    def consolidar(obs: list) -> None:
        vivas = sorted((o for o in obs if o.accion != "omitida"), key=lambda o: (o.parrafo, o.inicio, o.fin))
        for i, a in enumerate(vivas):
            for b in vivas[i + 1:]:
                if b.parrafo != a.parrafo or b.inicio >= a.fin:
                    break
                if a.accion == "omitida" or b.accion == "omitida":
                    continue
                igual_tramo = (a.inicio, a.fin) == (b.inicio, b.fin)
                sa, sb = (a.sugerencias[:1] or [None])[0], (b.sugerencias[:1] or [None])[0]
                if igual_tramo and sa is not None and sa == sb:
                    a.tambien.append(b.regla)
                    b.accion, b.motivo = "omitida", f"duplicada: misma observación que {a.regla}"
                    continue
                if sa is not None and sb is not None and sa != sb:
                    a.conflictos.append(b.regla)
                    b.conflictos.append(a.regla)
                    motivo = "conflicto entre reglas con sugerencias distintas"
                else:
                    motivo = "se superpone con otra observación"
                for x in (a, b):
                    if x.accion == "cambio":
                        x.accion, x.motivo = "comentario", motivo


def probar_regla(regla: dict, rv, perfil_formato: dict | None = None) -> dict:
    """Ejecuta los ejemplos de una regla. Cada ejemplo es un texto; las líneas
    que empiezan con «REF: » se tratan como entradas de la lista de referencias."""
    cfg = Configuracion(paquetes=[], politica={}, perfil_formato=perfil_formato or {})
    m = Motor(cfg, rv)
    comp = rg.compilar(regla) if regla["deteccion"]["tipo"] in ("palabra", "regex") else None
    region = (regla.get("zonas") or rg.ZONAS_POR_DEFECTO)["aplica"]
    tipo_base = {"referencia": "referencia", "titulos": "encabezado1", "cita_bloque": "cita_bloque",
                 "resumen": "resumen"}.get(region[0] if region and "cuerpo" not in region else "cuerpo", "cuerpo")
    resultados = []
    for esperado, lista in (("si", regla["ejemplos"]["incorrectos"]), ("no", regla["ejemplos"]["correctos"])):
        for texto in lista:
            elementos = []
            hubo_refs = False
            for i, linea in enumerate(str(texto).split("\n"), start=1):
                es_ref = linea.startswith("REF: ")
                t = linea[5:] if es_ref else linea
                if es_ref and not hubo_refs:
                    elementos.append(md.Elemento(n=len(elementos) + 1, texto="Referencias",
                                                 tipo="encabezado_referencias", certeza="alta"))
                    hubo_refs = True
                elementos.append(md.Elemento(n=len(elementos) + 1, texto=t, tipo="referencia" if es_ref else tipo_base,
                                             certeza="alta", formato={"sangria_primera_cm": -1.27},
                                             zonas=md.zonas_texto(t)))
            modelo = md.ModeloDocumental(elementos)
            m.ctx.pop("citas", None)
            n = len(m.hallazgos(regla, comp, modelo))
            ok = (n > 0) == (esperado == "si")
            resultados.append({"texto": texto, "esperado": esperado, "detecciones": n, "ok": ok})
    return {"ok": all(r["ok"] for r in resultados), "resultados": resultados}
