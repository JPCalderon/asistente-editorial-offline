"""Prototipo de revisión de un .docx con LanguageTool local.

Uso:
    python revisar_docx.py ENTRADA.docx CARPETA_SALIDA
        [--lt http://127.0.0.1:8081] [--politicas config/politicas.json]

Qué hace:
  * Lee los párrafos del cuerpo y de las tablas, en el orden del documento,
    sin modificar el original.
  * Envía el documento entero (párrafos separados por una línea en blanco)
    SOLO al servidor LanguageTool local (127.0.0.1), para que funcionen también
    las reglas que miran varios párrafos. Cada observación se ubica luego en su
    párrafo.
  * Decide qué hacer con cada observación según un archivo de políticas
    editable (cambio controlado, comentario o ignorar).
  * Genera una COPIA del documento con control de cambios y comentarios, un
    informe HTML y un resumen JSON solo con conteos (sin texto del documento).

Prototipo de prueba (Etapa 1): no cubre notas al pie, encabezados/pies de
página ni cuadros de texto; si el documento los tiene, lo informa.
"""

from __future__ import annotations

import argparse
import bisect
import copy
import datetime as dt
import hashlib
import html
import json
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

import docx
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.text.run import Run

AUTOR = "Asistente editorial (LanguageTool)"
INICIALES = "AE"

POLITICAS_POR_DEFECTO = Path(__file__).resolve().parent.parent / "config" / "politicas.json"
SEPARADOR = "\n\n"          # separa párrafos en el texto enviado a LanguageTool
MAX_CARACTERES_BLOQUE = 200_000  # documentos más largos se envían en varios bloques

COMILLAS = [("«", "»"), ("“", "”"), ('"', '"')]


# ---------------------------------------------------------------- utilidades
def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")


def salida_libre(path: Path) -> Path:
    """No sobrescribe: si existe, agrega sufijo _2, _3..."""
    if not path.exists():
        return path
    n = 2
    while True:
        cand = path.with_name(f"{path.stem}_{n}{path.suffix}")
        if not cand.exists():
            return cand
        n += 1


def consultar_lt(url: str, texto: str, reglas_off=(), categorias_off=(),
                 reglas_on=(), categorias_on=()) -> list[dict]:
    host = urllib.parse.urlparse(url).hostname
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit(f"Rechazado: LanguageTool debe ser local, no {host}")
    params = {"language": "es", "text": texto}
    if reglas_off:
        params["disabledRules"] = ",".join(sorted(reglas_off))
    if categorias_off:
        params["disabledCategories"] = ",".join(sorted(categorias_off))
    # Activa reglas/categorías apagadas por defecto que la política usa.
    if reglas_on:
        params["enabledRules"] = ",".join(sorted(reglas_on))
    if categorias_on:
        params["enabledCategories"] = ",".join(sorted(categorias_on))
    datos = urllib.parse.urlencode(params).encode()
    # Sin proxies: la conexión es solo al servidor local.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f"{url}/v2/check", data=datos, timeout=600) as r:
        return json.load(r)["matches"]


# ------------------------------------------------------------------ políticas
ACCIONES = ("cambio", "comentario", "alerta", "ignorar")
# «alerta»: la observación queda solo en el informe (no se escribe en la copia .docx).


class Politica:
    """Política editable que decide qué hacer con cada observación."""

    def __init__(self, datos: dict, origen: str = "(en memoria)"):
        self.origen = origen
        self.por_defecto = datos.get("por_defecto", "comentario")
        self.reglas = {k: v["accion"] for k, v in datos.get("reglas", {}).items()}
        self.criterios = {k: v["accion"] for k, v in datos.get("criterios", {}).items()}
        self.categorias = {k: (v["accion"] if isinstance(v, dict) else v)
                           for k, v in datos.get("categorias", {}).items()}
        errores = [f"{donde} «{k}»: acción «{a}» no válida"
                   for donde, d in (("regla", self.reglas), ("criterio", self.criterios),
                                    ("categoría", self.categorias))
                   for k, a in d.items() if a not in ACCIONES]
        if self.por_defecto not in ("cambio", "comentario"):
            errores.append(f"por_defecto «{self.por_defecto}» no válido (cambio o comentario)")
        if errores:
            raise SystemExit("Archivo de políticas con errores:\n  " + "\n  ".join(errores)
                             + f"\nAcciones válidas: {', '.join(ACCIONES)}")

    @classmethod
    def cargar(cls, ruta: Path) -> "Politica":
        try:
            return cls(json.loads(ruta.read_text(encoding="utf8")), str(ruta))
        except FileNotFoundError:
            raise SystemExit(f"No se encontró el archivo de políticas: {ruta}")
        except json.JSONDecodeError as e:
            raise SystemExit(f"El archivo de políticas no es JSON válido ({ruta}): {e}")

    # Las reglas de LanguageTool no tienen punto en el identificador; las de los
    # paquetes propios sí (APA7.CITAS.…): esas no se envían a LanguageTool.
    @property
    def reglas_ignoradas(self) -> set[str]:
        return {k for k, a in self.reglas.items() if a == "ignorar" and "." not in k}

    @property
    def categorias_ignoradas(self) -> set[str]:
        return {k for k, a in self.categorias.items() if a == "ignorar"}

    @property
    def reglas_activadas(self) -> set[str]:
        """Reglas con acción explícita: se activan aunque vengan apagadas."""
        return {k for k, a in self.reglas.items() if a != "ignorar" and "." not in k}

    @property
    def categorias_activadas(self) -> set[str]:
        return {k for k, a in self.categorias.items() if a != "ignorar"}

    def decidir(self, o: "Observacion") -> tuple[str, str]:
        if o.en_cita:
            return "comentario", "posible cita textual: no se modifica"
        if o.cruza_parrafos:
            return "comentario", "la observación abarca más de un párrafo"
        # Los criterios especiales son más específicos que la política de la regla
        # (p. ej., «solo falta una tilde» dentro de la regla de ortografía).
        if self._solo_tilde(o) and "ortografia_solo_tilde" in self.criterios:
            accion, motivo = self.criterios["ortografia_solo_tilde"], "criterio: solo falta una tilde"
        elif o.regla in self.reglas:
            accion, motivo = self.reglas[o.regla], f"política para la regla {o.regla}"
        elif o.categoria_id in self.categorias:
            accion, motivo = self.categorias[o.categoria_id], f"política para la categoría {o.categoria_id}"
        else:
            accion, motivo = self.por_defecto, "política por defecto"
        if accion == "ignorar":
            return "omitida", motivo + " (ignorar)"
        if accion == "cambio" and not o.sugerencias:
            return "comentario", "sin sugerencia concreta"
        return accion, motivo

    @staticmethod
    def _solo_tilde(o: "Observacion") -> bool:
        if not (o.regla.startswith("MORFOLOGIK") and o.sugerencias and o.fragmento.islower()):
            return False
        sug = o.sugerencias[0]
        return sin_tildes(sug) == o.fragmento and sug != o.fragmento


# ------------------------------------------------- documento entero → párrafos
def armar_bloques(textos: list[str], maximo: int = MAX_CARACTERES_BLOQUE):
    """Agrupa párrafos en bloques de texto. Devuelve [(texto, [(idx, inicio)])]."""
    bloques, actual, inicios, largo = [], [], [], 0
    for i, t in enumerate(textos):
        extra = len(t) + (len(SEPARADOR) if actual else 0)
        if actual and largo + extra > maximo:
            bloques.append((SEPARADOR.join(actual), inicios))
            actual, inicios, largo = [], [], 0
            extra = len(t)
        inicios.append((i, largo + (len(SEPARADOR) if actual else 0)))
        actual.append(t)
        largo += extra
    if actual:
        bloques.append((SEPARADOR.join(actual), inicios))
    return bloques


def repartir(matches: list[dict], inicios: list[tuple[int, int]], textos: list[str]):
    """Traduce posiciones del bloque a (idx_párrafo, inicio, fin, cruza, match)."""
    comienzos = [ini for _, ini in inicios]
    salida = []
    for m in matches:
        off, largo = m["offset"], m["length"]
        k = bisect.bisect_right(comienzos, off) - 1
        if k < 0:
            continue
        idx, base = inicios[k]
        ini = off - base
        n = len(textos[idx])
        if ini >= n:
            continue  # cae en el separador entre párrafos (que agregamos nosotros)
        fin = ini + largo
        cruza = fin > n
        salida.append((idx, ini, min(fin, n), cruza, m))
    return salida


def zonas_cita(texto: str) -> list[tuple[int, int]]:
    zonas = []
    for a, c in COMILLAS:
        i = 0
        while (s := texto.find(a, i)) != -1:
            e = texto.find(c, s + 1)
            if e == -1:
                break
            zonas.append((s, e + 1))
            i = e + 1
    return zonas


# ------------------------------------------------------------ modelo interno
@dataclass
class Observacion:
    parrafo: int
    inicio: int
    fin: int
    fragmento: str
    regla: str
    categoria: str
    categoria_id: str
    mensaje: str
    sugerencias: list[str]
    contexto: str
    en_cita: bool = False
    cruza_parrafos: bool = False
    accion: str = "comentario"        # cambio | comentario | alerta | omitida
    motivo: str = ""
    paquete: str = "LT-ES"
    clase: str = ""
    riesgo: str = ""
    fuente: str = ""
    zona: str = ""
    tipo_elemento: str = ""
    certeza: str = ""
    conflictos: list[str] = field(default_factory=list)
    tambien: list[str] = field(default_factory=list)


@dataclass
class Resultado:
    observaciones: list[Observacion] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    formato: list[dict] = field(default_factory=list)
    palabras: int = 0
    parrafos: int = 0
    modelo: dict = field(default_factory=dict)     # conteos por tipo de elemento (sin texto)


# ------------------------------------------------------- manipulación de XML
def runs_simples(p) -> bool:
    """True si el párrafo solo tiene runs directos con texto plano."""
    for hijo in p:
        if hijo.tag in (qn("w:pPr"), qn("w:bookmarkStart"), qn("w:bookmarkEnd"),
                        qn("w:proofErr")):
            continue
        if hijo.tag != qn("w:r"):
            return False
        for h in hijo:
            if h.tag not in (qn("w:rPr"), qn("w:t")):
                return False
    return True


def texto_run(r) -> str:
    return "".join(t.text or "" for t in r.findall(qn("w:t")))


def fijar_texto(r, texto: str, tag: str = "w:t") -> None:
    for t in r.findall(qn("w:t")) + r.findall(qn("w:delText")):
        r.remove(t)
    t = r.makeelement(qn(tag), {})
    t.text = texto
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    r.append(t)


def partir_runs(p, cortes: set[int]) -> list[tuple]:
    """Parte los runs en las posiciones indicadas; devuelve (run, ini, fin)."""
    pos = 0
    for r in list(p.findall(qn("w:r"))):
        txt = texto_run(r)
        ini, fin = pos, pos + len(txt)
        internos = sorted(c - ini for c in cortes if ini < c < fin)
        actual = r
        previo = 0
        for k in internos:
            nuevo = copy.deepcopy(actual)
            fijar_texto(actual, txt[previo:k])
            fijar_texto(nuevo, txt[k:])
            actual.addnext(nuevo)
            actual, previo = nuevo, k
        pos = fin
    salida, pos = [], 0
    for r in p.findall(qn("w:r")):
        n = len(texto_run(r))
        salida.append((r, pos, pos + n))
        pos += n
    return salida


class Marcador:
    def __init__(self):
        self.id = 9000
        self.fecha = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def attrs(self) -> dict:
        self.id += 1
        return {qn("w:id"): str(self.id), qn("w:author"): AUTOR,
                qn("w:date"): self.fecha}


def aplicar_cambio(runs: list, nuevo: str, marc: Marcador) -> None:
    primero = runs[0]
    d = primero.makeelement(qn("w:del"), marc.attrs())
    primero.addprevious(d)
    for r in runs:
        fijar_texto(r, texto_run(r), "w:delText")
        d.append(r)
    if nuevo:
        ins = d.makeelement(qn("w:ins"), marc.attrs())
        r_nuevo = copy.deepcopy(runs[0])
        fijar_texto(r_nuevo, nuevo)
        ins.append(r_nuevo)
        d.addnext(ins)


# ------------------------------------------------------- verificación formato


def verificar_formato(doc, res: Resultado) -> None:
    """Comparación básica con las normas de la revista (solo informa)."""
    sec = doc.sections[0]
    # Se lee el XML directamente: algunos .docx (p. ej., exportados desde
    # otros editores) traen medidas con decimales que python-docx rechaza.
    pgsz = sec._sectPr.find(qn("w:pgSz"))
    ancho = round(float(pgsz.get(qn("w:w"))) / 1440 * 2.54, 2)
    alto = round(float(pgsz.get(qn("w:h"))) / 1440 * 2.54, 2)
    filas = [
        ("Tamaño de página", f"{ancho} × {alto} cm".replace(".", ","),
         "A4 (21 × 29,7 cm)", abs(ancho - 21) < 0.1 and abs(alto - 29.7) < 0.1),
    ]
    pg = sec._sectPr.find(qn("w:pgMar"))
    margenes = [round(float(pg.get(qn(f"w:{k}"), 0)) / 1440 * 2.54, 2)
                for k in ("top", "bottom", "left", "right")]
    filas.append(("Márgenes (sup., inf., izq., der.)",
                  ", ".join(f"{m} cm".replace(".", ",") for m in margenes), "2,54 cm en los cuatro lados",
                  all(abs(m - 2.54) < 0.05 for m in margenes)))

    raiz_estilos = doc.styles.element
    def num(el, attr):
        v = el.get(qn(attr)) if el is not None else None
        return float(v) if v not in (None, "") else None

    # Valores por defecto del documento (docDefaults + estilo Normal).
    def_ppr = raiz_estilos.find(qn("w:docDefaults") + "/" + qn("w:pPrDefault") + "/" + qn("w:pPr"))
    def_rpr = raiz_estilos.find(qn("w:docDefaults") + "/" + qn("w:rPrDefault") + "/" + qn("w:rPr"))
    normal = next((st for st in raiz_estilos.findall(qn("w:style"))
                   if st.get(qn("w:default")) == "1" and st.get(qn("w:type")) == "paragraph"), None)

    def buscar(tag, *nodos):
        for n in nodos:
            if n is not None and (el := n.find(qn(tag))) is not None:
                return el
        return None

    n_ppr = normal.find(qn("w:pPr")) if normal is not None else None
    n_rpr = normal.find(qn("w:rPr")) if normal is not None else None

    fuentes, tamanos, interl, alin, sangria, espacio = {}, {}, {}, {}, {}, {}
    def sumar(d, k):
        d[k] = d.get(k, 0) + 1
    for p in doc.paragraphs:
        if not p.text.strip():
            continue
        ppr = p._p.pPr
        for r in p._p.findall(qn("w:r")):
            rpr = r.find(qn("w:rPr"))
            rf = buscar("w:rFonts", rpr, n_rpr, def_rpr)
            if rf is not None and rf.get(qn("w:ascii")):
                sumar(fuentes, rf.get(qn("w:ascii")))
            elif rf is not None and rf.get(qn("w:asciiTheme")):
                sumar(fuentes, "(fuente del tema de Word)")
            else:
                sumar(fuentes, "(sin definir)")
            sz = num(buscar("w:sz", rpr, n_rpr, def_rpr), "w:val")
            sumar(tamanos, sz / 2 if sz else "(sin definir)")
        sp = buscar("w:spacing", ppr, n_ppr, def_ppr)
        linea = num(sp, "w:line")
        sumar(interl, f"{linea / 240:.2f}".replace(".", ",") if linea else "1,00 (sin definir)")
        jc = buscar("w:jc", ppr, n_ppr, def_ppr)
        sumar(alin, (jc.get(qn("w:val")) if jc is not None else "left (por defecto)"))
        ind = buscar("w:ind", ppr, n_ppr, def_ppr)
        fl = num(ind, "w:firstLine") or 0
        sumar(sangria, f"{fl / 1440 * 2.54:.2f} cm".replace(".", ","))
        antes = (num(sp, "w:before") or 0) / 20
        despues = (num(sp, "w:after") or 0) / 20
        sumar(espacio, f"{antes:.0f} / {despues:.0f} pt")

    def resumen(d):
        return "; ".join(f"{k}: {v}" for k, v in sorted(d.items(), key=lambda x: -x[1]))
    filas += [
        ("Tipografía (runs)", resumen(fuentes), "Arial", set(fuentes) == {"Arial"}),
        ("Tamaño (pt, runs)", resumen(tamanos), "11 pt (título 14 pt)",
         set(tamanos) <= {11.0, 14.0}),
        ("Interlineado (múltiplo, párrafos)", resumen(interl), "doble (2,00)",
         set(interl) == {"2,00"}),
        ("Alineación (párrafos)", resumen(alin), "izquierda, sin justificar",
         not ({"both", "distribute"} & set(alin))),
        ("Sangría primera línea (párrafos)", resumen(sangria), "1,27 cm (salvo excepciones APA)",
         set(sangria) <= {"1,27 cm"}),
        ("Espaciado antes / después", resumen(espacio), "0 / 0 pt", set(espacio) == {"0 / 0 pt"}),
    ]
    for nombre, encontrado, esperado, ok in filas:
        res.formato.append({"aspecto": nombre, "encontrado": encontrado,
                            "esperado": esperado, "ok": ok})


# ------------------------------------------------------------------ principal
def parrafos_en_orden(doc) -> list[Paragraph]:
    """Párrafos del cuerpo y de las tablas, en el orden en que aparecen."""
    salida = []
    def de_tabla(t: Table):
        for fila in t.rows:
            vistas = set()
            for celda in fila.cells:
                if id(celda._tc) in vistas:   # celdas combinadas se repiten
                    continue
                vistas.add(id(celda._tc))
                for bloque in celda.iter_inner_content():
                    if isinstance(bloque, Table):
                        de_tabla(bloque)
                    else:
                        salida.append(bloque)
    for bloque in doc.iter_inner_content():
        if isinstance(bloque, Table):
            de_tabla(bloque)
        else:
            salida.append(bloque)
    return salida


def revisar(entrada: Path, salida_dir: Path, lt_url: str, politica: Politica,
            consultar=consultar_lt, max_bloque: int = MAX_CARACTERES_BLOQUE, motor=None,
            ) -> tuple[Path, Path, Resultado]:
    """`motor` (opcional, app/editorial/motor.py) agrega el modelo documental,
    los paquetes de reglas, las zonas protegidas, las excepciones y la
    consolidación de duplicados. Sin motor, solo LanguageTool (modo anterior)."""
    hash_antes = sha256(entrada)
    res = Resultado()

    with zipfile.ZipFile(entrada) as z:
        partes = set(z.namelist())
        doc_xml = z.read("word/document.xml").decode("utf8")
    for parte, aviso in [("word/footnotes.xml", "notas al pie"),
                         ("word/endnotes.xml", "notas finales"),
                         ("word/comments.xml", "comentarios existentes")]:
        if parte in partes:
            res.avisos.append(f"El documento tiene {aviso}: este prototipo no las revisa.")
    if any(p.startswith("word/header") or p.startswith("word/footer") for p in partes):
        res.avisos.append("Encabezados/pies de página: no revisados en este prototipo.")
    if "<w:ins " in doc_xml or "<w:del " in doc_xml:
        res.avisos.append("El documento ya tiene control de cambios: esos párrafos solo reciben comentarios.")
    if "<w:txbxContent" in doc_xml:
        res.avisos.append("Hay cuadros de texto: no revisados en este prototipo.")

    doc = docx.Document(str(entrada))
    if motor is not None:
        modelo = motor.preparar(doc)          # antes de modificar la copia
        res.formato = motor.tabla_formato()
        res.avisos.extend(modelo.avisos)
        res.modelo = modelo.resumen()
    else:
        verificar_formato(doc, res)  # antes de modificar la copia
    todos = parrafos_en_orden(doc)
    con_texto = [(n, par) for n, par in enumerate(todos, start=1) if par.text.strip()]
    textos = [par.text for _, par in con_texto]
    res.parrafos = len(textos)
    res.palabras = sum(len(t.split()) for t in textos)

    # 1) Análisis: el documento entero (en bloques) va a LanguageTool.
    por_parrafo: dict[int, list[Observacion]] = {i: [] for i in range(len(textos))}
    for bloque, inicios in armar_bloques(textos, max_bloque):
        matches = consultar(lt_url, bloque, politica.reglas_ignoradas,
                            politica.categorias_ignoradas,
                            reglas_on=politica.reglas_activadas,
                            categorias_on=politica.categorias_activadas)
        for idx, ini, fin, cruza, m in repartir(matches, inicios, textos):
            texto = textos[idx]
            o = Observacion(
                parrafo=con_texto[idx][0], inicio=ini, fin=fin, fragmento=texto[ini:fin],
                regla=m["rule"]["id"], categoria=m["rule"]["category"]["name"],
                categoria_id=m["rule"]["category"].get("id", ""),
                mensaje=m["message"],
                sugerencias=[r["value"] for r in m["replacements"][:5]],
                contexto=texto[max(0, ini - 40):fin + 40], cruza_parrafos=cruza,
                en_cita=any(a <= ini and fin <= c for a, c in zonas_cita(texto)))
            o.accion, o.motivo = politica.decidir(o)
            if motor is not None:
                motor.ajustar_lt(o)
            por_parrafo[idx].append(o)

    if motor is not None:
        indice = {n: i for i, (n, _) in enumerate(con_texto)}
        for o in motor.propias():
            if o.parrafo in indice:
                por_parrafo[indice[o.parrafo]].append(o)
        todas = [o for lista in por_parrafo.values() for o in lista]
        motor.filtrar(todas, {n: par.text for n, par in con_texto})
        motor.consolidar(todas)

    # 2) Aplicación en la copia, párrafo por párrafo.
    marc = Marcador()
    for idx, (n, par) in enumerate(con_texto):
        obs_par, ocupado = [], -1
        for o in sorted(por_parrafo[idx], key=lambda x: (x.inicio, x.fin)):
            if o.accion in ("omitida", "alerta"):
                res.observaciones.append(o)   # «alerta»: solo en el informe
                continue
            if o.inicio < ocupado:
                if motor is None or o.accion == "cambio" or any(
                        x.accion == "cambio" and x.inicio < o.fin and o.inicio < x.fin for x in obs_par):
                    o.accion, o.motivo = "omitida", "se superpone con otra observación"
                    res.observaciones.append(o)
                    continue
            ocupado = max(ocupado, o.fin)
            obs_par.append(o)

        simple = runs_simples(par._p)
        if not simple:
            for o in obs_par:
                if o.accion == "cambio":
                    o.accion, o.motivo = "comentario", "estructura compleja: no se aplica cambio"
        cortes = {c for o in obs_par for c in (o.inicio, o.fin)}
        if simple and obs_par:
            tramos = partir_runs(par._p, cortes)
        else:
            tramos = [(r, 0, 0) for r in par._p.findall(qn("w:r"))]
        for o in obs_par:
            runs = [r for r, a, b in tramos if a >= o.inicio and b <= o.fin and b > a] if simple else []
            if not runs:
                runs = [tramos[0][0]] if tramos else []
                if o.accion == "cambio":
                    o.accion, o.motivo = "comentario", "no se pudo ubicar con precisión"
            if not runs:
                o.accion, o.motivo = "omitida", "sin texto donde anclar"
                continue
            if o.accion == "cambio":
                aplicar_cambio(runs, o.sugerencias[0], marc)
            else:
                texto_c = f"[{o.regla}] {o.mensaje}"
                if o.fuente:
                    texto_c += f" Fuente: {o.fuente}."
                if o.conflictos:
                    texto_c += f" (En conflicto con {', '.join(o.conflictos)}: revisar.)"
                if o.sugerencias:
                    texto_c += " Sugerencia: " + " / ".join(f"«{s}»" for s in o.sugerencias[:3]) + "."
                if o.en_cita:
                    texto_c += " (Posible cita textual: no se modificó.)"
                doc.add_comment([Run(runs[0], par), Run(runs[-1], par)] if len(runs) > 1
                                else Run(runs[0], par), text=texto_c, author=AUTOR,
                                initials=INICIALES)
        res.observaciones.extend(obs_par)
    res.observaciones.sort(key=lambda o: (o.parrafo, o.inicio))

    salida_dir.mkdir(parents=True, exist_ok=True)
    out_docx = salida_libre(salida_dir / f"{entrada.stem}_revisado_LT.docx")
    doc.save(str(out_docx))
    out_html = salida_libre(salida_dir / f"{entrada.stem}_informe.html")
    out_html.write_text(informe_html(entrada, out_docx, res, hash_antes, politica),
                        encoding="utf8")
    # Detalle completo (incluye fragmentos del texto): solo uso local, no compartir.
    out_obs = salida_libre(salida_dir / f"{entrada.stem}_observaciones.json")
    out_obs.write_text(json.dumps({"observaciones": [asdict(o) for o in res.observaciones],
                                   "formato": res.formato, "avisos": res.avisos},
                                  ensure_ascii=False, indent=1), encoding="utf8")
    out_json = salida_libre(salida_dir / f"{entrada.stem}_resumen.json")
    out_json.write_text(json.dumps(resumen(res, politica), ensure_ascii=False, indent=2),
                        encoding="utf8")

    if sha256(entrada) != hash_antes:
        raise SystemExit("ERROR: el original cambió durante la revisión.")
    return out_docx, out_html, res


# -------------------------------------------------------------------- informe
def resumen(res: Resultado, politica: Politica) -> dict:
    """Solo conteos: no incluye texto del documento (apto para compartir, D-015)."""
    por_regla: dict[str, dict[str, int]] = {}
    por_paquete: dict[str, dict[str, int]] = {}
    for o in res.observaciones:
        d = por_regla.setdefault(o.regla, {})
        d[o.accion] = d.get(o.accion, 0) + 1
        d = por_paquete.setdefault(o.paquete, {})
        d[o.accion] = d.get(o.accion, 0) + 1
    return {
        "parrafos": res.parrafos, "palabras": res.palabras,
        "observaciones": len(res.observaciones),
        "por_accion": {a: sum(o.accion == a for o in res.observaciones)
                       for a in ("cambio", "comentario", "alerta", "omitida")},
        "por_regla": dict(sorted(por_regla.items())),
        "por_paquete": dict(sorted(por_paquete.items())),
        "duplicadas_consolidadas": sum(len(o.tambien) for o in res.observaciones),
        "conflictos": sum(bool(o.conflictos) for o in res.observaciones),
        "elementos": res.modelo,
        "politica": politica.origen,
        "formato_ok": {f["aspecto"]: f["ok"] for f in res.formato},
        "avisos": res.avisos,
    }


def informe_html(entrada: Path, salida: Path, res: Resultado, hash_orig: str,
                 politica: Politica) -> str:
    e = html.escape
    cambios = sum(o.accion == "cambio" for o in res.observaciones)
    coment = sum(o.accion == "comentario" for o in res.observaciones)
    por_regla: dict[str, int] = {}
    for o in res.observaciones:
        por_regla[o.regla] = por_regla.get(o.regla, 0) + 1
    filas = []
    for o in res.observaciones:
        ctx = e(o.contexto).replace(e(o.fragmento), f"<mark>{e(o.fragmento)}</mark>", 1)
        filas.append(
            f"<tr class='{o.accion}'><td>{o.parrafo}</td><td>{ctx}</td>"
            f"<td><code>{e(o.regla)}</code><br><small>{e(o.categoria)}</small></td>"
            f"<td>{e(o.mensaje)}</td><td>{e(' / '.join(o.sugerencias[:3]))}</td>"
            f"<td>{ {'cambio': 'Cambio controlado', 'comentario': 'Comentario', 'alerta': 'Alerta (solo informe)'}.get(o.accion, 'Omitida')}"
            f"<br><small>{e(o.motivo)}</small></td></tr>")
    formato = "".join(
        f"<tr><td>{e(f['aspecto'])}</td><td>{e(str(f['encontrado']))}</td>"
        f"<td>{e(f['esperado'])}</td><td>{'✔' if f['ok'] else '✘'}</td></tr>" for f in res.formato)
    avisos = "".join(f"<li>{e(a)}</li>" for a in res.avisos) or "<li>Ninguno.</li>"
    reglas = "".join(f"<li><code>{e(k)}</code>: {v}</li>"
                     for k, v in sorted(por_regla.items(), key=lambda x: -x[1]))
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<title>Informe de revisión</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:1200px;margin:2rem auto;padding:0 1rem;color:#222}}
table{{border-collapse:collapse;width:100%;font-size:.9rem}}td,th{{border:1px solid #ccc;padding:.4rem;vertical-align:top}}
th{{background:#f3f3f3}}mark{{background:#ffe08a}}tr.cambio td:last-child{{background:#e6f6e6}}
tr.comentario td:last-child{{background:#fff6e0}}.nota{{background:#f6f8fa;padding:.8rem;border-left:4px solid #888}}
</style></head><body>
<h1>Informe de revisión</h1>
<p class="nota">Prototipo. Revisión automática de apoyo: no reemplaza la corrección profesional
ni certifica el cumplimiento de APA 7. Ningún cambio se aplicó en silencio: los cambios figuran
como <b>control de cambios</b> y el resto como <b>comentarios</b> en la copia.</p>
<ul>
<li>Original: <code>{e(entrada.name)}</code> — SHA-256 <code>{hash_orig[:16]}…</code> (sin cambios tras la revisión)</li>
<li>Copia revisada: <code>{e(salida.name)}</code></li>
<li>Motor: LanguageTool local (127.0.0.1), español, sin conexión a internet, y paquetes de
 reglas deterministas (sin inteligencia artificial)</li>
<li>Política aplicada: <code>{e(politica.origen)}</code></li>
<li>Párrafos analizados: {res.parrafos} · Palabras: {res.palabras}
 (la norma pide 5000–8000 incluyendo notas y referencias)</li>
<li>Observaciones: {len(res.observaciones)} — {cambios} como cambio controlado, {coment} como comentario,
 {sum(o.accion == 'alerta' for o in res.observaciones)} como alerta (solo en este informe),
 {sum(o.accion == 'omitida' for o in res.observaciones)} omitidas (por política, zona, excepción o duplicado)</li>
</ul>
<h2>Partes no analizadas / avisos</h2><ul>{avisos}</ul>
<h2>Formato frente al perfil de la revista</h2>
<p>Solo informativo: el formato se aplica aparte, en una copia nueva, si se lo pide.</p>
<table><tr><th>Aspecto</th><th>Encontrado</th><th>Esperado</th><th></th></tr>{formato}</table>
<h2>Observaciones por regla</h2><ul>{reglas}</ul>
<h2>Detalle</h2>
<table><tr><th>Párr.</th><th>Contexto</th><th>Regla</th><th>Problema</th><th>Sugerencia</th><th>Acción</th></tr>
{''.join(filas)}</table>
</body></html>"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entrada", type=Path)
    ap.add_argument("salida", type=Path)
    ap.add_argument("--lt", default="http://127.0.0.1:8081")
    ap.add_argument("--politicas", type=Path, default=POLITICAS_POR_DEFECTO)
    ap.add_argument("--por-parrafo", action="store_true",
                    help="enviar cada párrafo por separado (modo anterior, para comparar)")
    a = ap.parse_args()
    politica = Politica.cargar(a.politicas)
    out_docx, out_html, res = revisar(a.entrada, a.salida, a.lt, politica,
                                      max_bloque=1 if a.por_parrafo else MAX_CARACTERES_BLOQUE)
    cambios = sum(o.accion == "cambio" for o in res.observaciones)
    coment = sum(o.accion == "comentario" for o in res.observaciones)
    print(f"Observaciones: {len(res.observaciones)} (cambios controlados: {cambios}, "
          f"comentarios: {coment}, omitidas: {len(res.observaciones) - cambios - coment})")
    print(f"Copia revisada: {out_docx}\nInforme: {out_html}")


if __name__ == "__main__":
    sys.exit(main())
