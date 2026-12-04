"""Modelo documental: una sola lectura del .docx que comparten todas las
comprobaciones (lingüísticas, APA, formato, zonas protegidas).

Para cada párrafo con texto se guarda:
  * el número de párrafo (el mismo que usa el informe de LanguageTool);
  * el tipo de elemento (título, encabezado, cuerpo, cita en bloque, referencia,
    resumen, palabras clave, epígrafe, tabla) y la certeza de esa clasificación;
  * el formato resuelto: formato directo → estilo → estilos base → estilo
    Normal → valores por defecto del documento;
  * las zonas protegidas dentro del texto (citas entre comillas, URL, DOI,
    correos) y si el párrafo entero es una zona (cita en bloque, referencia).

La clasificación usa primero los estilos de Word y, si no hay, heurísticas.
Lo incierto queda con certeza «baja» y no se usa para aplicar cambios.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass, field

from docx.oxml.ns import qn
from docx.table import Table

COMILLAS = [("«", "»"), ("“", "”"), ('"', '"')]
RE_URL = re.compile(r"\bhttps?://[^\s<>«»\"]+|\bwww\.[^\s<>«»\"]+", re.I)
RE_DOI = re.compile(r"\b10\.\d{4,9}/[^\s<>«»\"]+")
RE_CORREO = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
TWIP_CM = 2.54 / 1440

TITULOS_REFERENCIAS = {"referencias", "referencias bibliograficas", "bibliografia",
                       "bibliografia citada", "obras citadas", "fuentes"}
ETIQUETAS = {"resumen": "resumen", "abstract": "resumen", "resumo": "resumen",
             "palabras clave": "palabras_clave", "palabras-clave": "palabras_clave",
             "keywords": "palabras_clave", "key words": "palabras_clave", "palavras-chave": "palabras_clave"}

# Tipo de elemento → región que usan las reglas para decidir dónde aplican.
REGIONES = {"titulo": "titulos", "encabezado1": "titulos", "encabezado2": "titulos",
            "encabezado3": "titulos", "encabezado_referencias": "titulos",
            "referencia": "referencia", "cita_bloque": "cita_bloque",
            "resumen": "resumen", "palabras_clave": "resumen", "etiqueta": "titulos",
            "epigrafe": "cuerpo", "cuerpo": "cuerpo"}


def normalizar(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s-]", " ", s)).strip()


# --------------------------------------------------------- formato resuelto
class Estilos:
    """Resuelve propiedades de párrafo y de run siguiendo la herencia de Word."""

    def __init__(self, doc):
        raiz = doc.styles.element
        self.por_id = {st.get(qn("w:styleId")): st for st in raiz.findall(qn("w:style"))}
        self.normal = next((st for st in raiz.findall(qn("w:style"))
                            if st.get(qn("w:default")) == "1" and st.get(qn("w:type")) == "paragraph"), None)
        dd = raiz.find(qn("w:docDefaults"))
        self.def_ppr = dd.find(qn("w:pPrDefault") + "/" + qn("w:pPr")) if dd is not None else None
        self.def_rpr = dd.find(qn("w:rPrDefault") + "/" + qn("w:rPr")) if dd is not None else None

    def cadena(self, style_id: str | None) -> list:
        salida, vistos = [], set()
        st = self.por_id.get(style_id) if style_id else None
        while st is not None and id(st) not in vistos:
            vistos.add(id(st))
            salida.append(st)
            base = st.find(qn("w:basedOn"))
            st = self.por_id.get(base.get(qn("w:val"))) if base is not None else None
        return salida

    def nombre(self, style_id: str | None) -> str:
        st = self.por_id.get(style_id) if style_id else self.normal
        if st is None:
            return ""
        n = st.find(qn("w:name"))
        return (n.get(qn("w:val")) if n is not None else style_id or "").lower()

    def _estilo_p(self, p) -> str | None:
        ppr = p.find(qn("w:pPr"))
        ps = ppr.find(qn("w:pStyle")) if ppr is not None else None
        return ps.get(qn("w:val")) if ps is not None else None

    def ppr(self, p, tag: str):
        """Primer elemento `tag` en la herencia del párrafo (o None)."""
        nodos = [p.find(qn("w:pPr"))]
        sid = self._estilo_p(p)
        nodos += [st.find(qn("w:pPr")) for st in self.cadena(sid)]
        if sid is None and self.normal is not None:
            nodos += [st.find(qn("w:pPr")) for st in self.cadena(self.normal.get(qn("w:styleId")))]
        nodos.append(self.def_ppr)
        for n in nodos:
            if n is not None and (el := n.find(qn(tag))) is not None:
                return el
        return None

    def attr_ppr(self, p, tag: str, attr: str):
        """Atributo resuelto por separado: p. ej., w:ind/@left puede venir del
        estilo y w:ind/@firstLine del formato directo."""
        nodos = [p.find(qn("w:pPr"))]
        sid = self._estilo_p(p)
        nodos += [st.find(qn("w:pPr")) for st in self.cadena(sid)]
        if sid is None and self.normal is not None:
            nodos += [st.find(qn("w:pPr")) for st in self.cadena(self.normal.get(qn("w:styleId")))]
        nodos.append(self.def_ppr)
        for n in nodos:
            el = n.find(qn(tag)) if n is not None else None
            if el is not None and el.get(qn(attr)) is not None:
                return el.get(qn(attr))
        return None

    def rpr(self, r, p, tag: str):
        nodos = [r.find(qn("w:rPr"))]
        rpr = nodos[0]
        rs = rpr.find(qn("w:rStyle")) if rpr is not None else None
        if rs is not None:
            nodos += [st.find(qn("w:rPr")) for st in self.cadena(rs.get(qn("w:val")))]
        sid = self._estilo_p(p)
        nodos += [st.find(qn("w:rPr")) for st in self.cadena(sid)]
        if sid is None and self.normal is not None:
            nodos += [st.find(qn("w:rPr")) for st in self.cadena(self.normal.get(qn("w:styleId")))]
        nodos.append(self.def_rpr)
        for n in nodos:
            if n is not None and (el := n.find(qn(tag))) is not None:
                return el
        return None


def _num(v):
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


def _activo(el) -> bool:
    return el is not None and el.get(qn("w:val"), "true") not in ("0", "false", "none")


def formato_parrafo(p, est: Estilos) -> dict:
    jc = est.ppr(p, "w:jc")
    alin = {"left": "izquierda", "start": "izquierda", "center": "centro", "right": "derecha",
            "end": "derecha", "both": "justificado", "distribute": "justificado"}.get(
        jc.get(qn("w:val")) if jc is not None else "left", "izquierda")
    izq = _num(est.attr_ppr(p, "w:ind", "w:left") or est.attr_ppr(p, "w:ind", "w:start")) or 0
    primera = _num(est.attr_ppr(p, "w:ind", "w:firstLine")) or 0
    colgante = _num(est.attr_ppr(p, "w:ind", "w:hanging")) or 0
    linea = _num(est.attr_ppr(p, "w:spacing", "w:line"))
    regla = est.attr_ppr(p, "w:spacing", "w:lineRule") or "auto"
    antes = _num(est.attr_ppr(p, "w:spacing", "w:before")) or 0
    despues = _num(est.attr_ppr(p, "w:spacing", "w:after")) or 0
    fuentes, tamanos = Counter(), Counter()
    letras = negr = curs = subr = 0
    sup_manual = False
    for r in p.iter(qn("w:r")):
        t = "".join(x.text or "" for x in r.findall(qn("w:t")))
        if not t:
            continue
        n = len(t.strip()) or 0
        rf = est.rpr(r, p, "w:rFonts")
        fuente = (rf.get(qn("w:ascii")) or (rf.get(qn("w:asciiTheme")) and "(tema)")) if rf is not None else None
        fuentes[fuente or "(sin definir)"] += len(t)
        sz = _num(est.rpr(r, p, "w:sz").get(qn("w:val"))) if est.rpr(r, p, "w:sz") is not None else None
        tamanos[sz / 2 if sz else "(sin definir)"] += len(t)
        letras += n
        if _activo(est.rpr(r, p, "w:b")):
            negr += n
        if _activo(est.rpr(r, p, "w:i")):
            curs += n
        if _activo(est.rpr(r, p, "w:u")):
            subr += n
        va = est.rpr(r, p, "w:vertAlign")
        if va is not None and va.get(qn("w:val")) == "superscript" and t.strip().isdigit():
            sup_manual = True
    return {
        "alineacion": alin,
        "sangria_izquierda_cm": round(izq * TWIP_CM, 2),
        "sangria_primera_cm": round((primera - colgante) * TWIP_CM, 2),
        "interlineado": round(linea / 240, 2) if linea and regla == "auto" else (1.0 if not linea else None),
        "interlineado_regla": regla,
        "espacio_antes_pt": round(antes / 20, 1), "espacio_despues_pt": round(despues / 20, 1),
        "fuente": fuentes.most_common(1)[0][0] if fuentes else None,
        "fuentes": dict(fuentes), "tamano": tamanos.most_common(1)[0][0] if tamanos else None,
        "tamanos": {str(k): v for k, v in tamanos.items()},
        "negrita_total": letras > 0 and negr >= letras, "cursiva_total": letras > 0 and curs >= letras,
        "subrayado": subr > 0, "superindice_manual": sup_manual,
    }


# ---------------------------------------------------------------- elementos
@dataclass
class Elemento:
    n: int                      # número de párrafo (como en el informe)
    texto: str
    tipo: str = "cuerpo"
    certeza: str = "media"      # alta | media | baja
    motivo: str = ""
    en_tabla: bool = False
    estilo: str = ""
    formato: dict = field(default_factory=dict)
    zonas: list = field(default_factory=list)   # [(inicio, fin, tipo)]
    tiene_campo: bool = False
    tiene_formula: bool = False

    @property
    def region(self) -> str:
        return "tabla" if self.en_tabla else REGIONES.get(self.tipo, "cuerpo")

    def zonas_en(self, ini: int, fin: int) -> set[str]:
        """Zonas que tocan el tramo [ini, fin) (incluida la del párrafo entero)."""
        tipos = {t for a, b, t in self.zonas if a < max(fin, ini + 1) and ini < b}
        if self.tipo in ("cita_bloque", "referencia"):
            tipos.add(self.tipo)
        return tipos

    def a_dict(self) -> dict:
        d = asdict(self)
        d["region"] = self.region
        return d


@dataclass
class ModeloDocumental:
    elementos: list[Elemento]
    avisos: list[str] = field(default_factory=list)
    pagina: dict | None = None

    def __post_init__(self):
        self.por_n = {e.n: e for e in self.elementos}

    def de_tipo(self, *tipos) -> list[Elemento]:
        return [e for e in self.elementos if e.tipo in tipos]

    def resumen(self) -> dict:
        """Conteos por tipo y certeza (sin texto)."""
        c = Counter((e.tipo, e.certeza) for e in self.elementos)
        salida: dict[str, dict] = {}
        for (t, ce), k in c.items():
            salida.setdefault(t, {})[ce] = k
        return salida


def parrafos_con_tabla(doc) -> list[tuple]:
    """(Paragraph, en_tabla) en el orden del documento (igual que el motor LT)."""
    salida = []

    def de_tabla(t: Table):
        for fila in t.rows:
            vistas = set()
            for celda in fila.cells:
                if id(celda._tc) in vistas:
                    continue
                vistas.add(id(celda._tc))
                for bloque in celda.iter_inner_content():
                    if isinstance(bloque, Table):
                        de_tabla(bloque)
                    else:
                        salida.append((bloque, True))
    for bloque in doc.iter_inner_content():
        if isinstance(bloque, Table):
            de_tabla(bloque)
        else:
            salida.append((bloque, False))
    return salida


def zonas_texto(texto: str) -> list[tuple[int, int, str]]:
    zonas = []
    for a, c in COMILLAS:
        i = 0
        while (s := texto.find(a, i)) != -1:
            e = texto.find(c, s + 1)
            if e == -1:
                break
            zonas.append((s, e + 1, "cita_textual"))
            i = e + 1
    for rx, tipo in ((RE_URL, "url"), (RE_DOI, "doi"), (RE_CORREO, "correo")):
        for m in rx.finditer(texto):
            fin = m.end()
            while fin > m.start() and texto[fin - 1] in ".,;:)":
                fin -= 1  # la puntuación final no es parte del enlace
            zonas.append((m.start(), fin, tipo))
    return sorted(zonas)


ESTILOS_TIPO = [
    (re.compile(r"^(title|t[ií]tulo)$"), "titulo"),
    (re.compile(r"^(heading|t[ií]tulo)\s*1$"), "encabezado1"),
    (re.compile(r"^(heading|t[ií]tulo)\s*2$"), "encabezado2"),
    (re.compile(r"^(heading|t[ií]tulo)\s*[3-9]$"), "encabezado3"),
    (re.compile(r"^(quote|intense quote|cita|cita destacada|block text|texto de bloque)$"), "cita_bloque"),
    (re.compile(r"^(bibliography|bibliograf[ií]a)$"), "referencia"),
    (re.compile(r"^(caption|descripci[oó]n|ep[ií]grafe)$"), "epigrafe"),
]
RE_AUTOR_ANIO = re.compile(r"^[^()]{2,200}\((\d{4}[a-z]?|s\.\s?f\.|en prensa)[^)]*\)", re.I)
RE_EPIGRAFE = re.compile(r"^(tabla|figura|cuadro|gr[aá]fico)\s+\d+", re.I)


def construir(doc) -> ModeloDocumental:
    est = Estilos(doc)
    elementos: list[Elemento] = []
    for n, (par, en_tabla) in enumerate(parrafos_con_tabla(doc), start=1):
        texto = par.text
        if not texto.strip():
            continue
        p = par._p
        sid = est._estilo_p(p)
        e = Elemento(n=n, texto=texto, en_tabla=en_tabla, estilo=est.nombre(sid),
                     formato=formato_parrafo(p, est), zonas=zonas_texto(texto),
                     tiene_campo=p.find(".//" + qn("w:fldSimple")) is not None
                     or p.find(".//" + qn("w:instrText")) is not None,
                     tiene_formula=p.find(".//{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath") is not None)
        elementos.append(e)
    clasificar(elementos)
    m = ModeloDocumental(elementos)
    m.pagina = pagina(doc)
    bajas = sum(e.certeza == "baja" for e in elementos)
    if bajas:
        m.avisos.append(f"{bajas} párrafos con clasificación incierta: no se les aplican cambios de formato.")
    return m


def clasificar(elementos: list[Elemento]) -> None:
    """Asigna tipo y certeza: estilos de Word primero; heurísticas después."""
    cuerpo_izq = Counter(e.formato["sangria_izquierda_cm"] for e in elementos if not e.en_tabla)
    izq_tipica = cuerpo_izq.most_common(1)[0][0] if cuerpo_izq else 0
    en_refs = False
    siguiente = None            # tipo que toma el párrafo después de una etiqueta
    primero = True
    for e in elementos:
        f, t, norm = e.formato, e.texto.strip(), normalizar(e.texto)
        palabras = len(t.split())
        if e.en_tabla:
            e.tipo, e.certeza, e.motivo = "cuerpo", "alta", "celda de tabla"
            continue
        for rx, tipo in ESTILOS_TIPO:            # 1) estilos de Word
            if rx.match(e.estilo):
                e.tipo, e.certeza, e.motivo = tipo, "alta", f"estilo «{e.estilo}»"
                break
        else:
            e.tipo = ""
        if norm in TITULOS_REFERENCIAS:          # encabezado de la lista de referencias
            e.tipo, e.certeza, e.motivo = "encabezado_referencias", "alta", "título «Referencias»"
            en_refs, siguiente, primero = True, None, False
            continue
        etiqueta = next((v for k, v in ETIQUETAS.items()
                         if norm == k or norm.startswith(k + " ") and len(t) > len(k) + 3 and ":" in t[:len(k) + 2]), None)
        if etiqueta and not e.tipo:
            if norm in ETIQUETAS:                # «Resumen» solo: el párrafo siguiente es el resumen
                e.tipo, e.certeza, e.motivo = "etiqueta", "alta", "etiqueta"
                siguiente = ETIQUETAS[norm]
            else:                                # «Resumen: texto…»
                e.tipo, e.certeza, e.motivo = etiqueta, "alta", "etiqueta en el mismo párrafo"
            primero = False
            continue
        if siguiente and not e.tipo:
            e.tipo, e.certeza, e.motivo, siguiente = siguiente, "alta", "después de su etiqueta", None
            primero = False
            continue
        siguiente = None
        if en_refs and e.tipo in ("", "referencia", "cuerpo"):
            colgante = f["sangria_primera_cm"] < -0.3
            if e.tipo == "referencia" or colgante or RE_AUTOR_ANIO.match(t):
                e.tipo, e.certeza = "referencia", "alta" if (colgante or e.tipo == "referencia") else "media"
                e.motivo = e.motivo or "en la lista de referencias"
                primero = False
                continue
            if palabras <= 6 and not t.endswith("."):
                en_refs = False                  # p. ej., «Anexo»: termina la lista
            else:
                e.tipo, e.certeza, e.motivo = "referencia", "baja", "en la sección de referencias, sin forma de referencia"
                continue
        if e.tipo:
            primero = False
            continue
        corto = palabras <= 15 and not re.search(r"[.;:,]$", t)
        if primero and (f["alineacion"] == "centro" or (isinstance(f["tamano"], float) and f["tamano"] >= 13)
                        or f["negrita_total"]) and palabras <= 30:
            e.tipo, e.certeza, e.motivo = "titulo", "media", "primer párrafo, destacado"
        elif RE_EPIGRAFE.match(t) and palabras <= 40:
            e.tipo, e.certeza, e.motivo = "epigrafe", "media", "empieza con «Tabla/Figura N»"
        elif corto and f["negrita_total"]:
            e.tipo, e.certeza, e.motivo = "encabezado1", "media", "párrafo corto en negrita"
        elif corto and f["cursiva_total"] and palabras <= 10:
            e.tipo, e.certeza, e.motivo = "encabezado2", "baja", "párrafo corto en cursiva"
        elif (f["sangria_izquierda_cm"] >= izq_tipica + 0.9 and f["sangria_primera_cm"] <= 0.1
              and palabras >= 15):
            e.tipo, e.certeza, e.motivo = "cita_bloque", "media", "sangría izquierda mayor que el cuerpo"
        else:
            e.tipo, e.certeza, e.motivo = "cuerpo", "alta" if palabras > 15 else "media", "texto"
        primero = False


def pagina(doc) -> dict | None:
    """Tamaño y márgenes de la primera sección (en cm)."""
    try:
        sec = doc.sections[0]._sectPr
        pg, mar = sec.find(qn("w:pgSz")), sec.find(qn("w:pgMar"))

        def conv(v):
            return round(float(v) * TWIP_CM, 2)
        return {"ancho_cm": conv(pg.get(qn("w:w"))), "alto_cm": conv(pg.get(qn("w:h"))),
                "margenes_cm": [conv(mar.get(qn(f"w:{k}"), 0)) for k in ("top", "bottom", "left", "right")]}
    except (AttributeError, TypeError, ValueError, IndexError):
        return None
