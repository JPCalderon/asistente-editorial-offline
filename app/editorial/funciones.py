"""Comprobaciones registradas en el núcleo.

Son las que no se expresan con un patrón: relaciones entre elementos (citas ↔
referencias), estructura del documento, transformaciones con reglas (prefijos,
millares). Un paquete las usa por su nombre (`deteccion.tipo = "funcion"`,
`deteccion.nombre = "apa.citas_referencias"`), nunca trae código.

Cada función recibe el modelo documental, la regla y un contexto compartido, y
devuelve [(elemento, Hallazgo)].
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

from .reglas import Hallazgo

REGISTRO: dict[str, callable] = {}


def registrar(nombre: str):
    def deco(f):
        REGISTRO[nombre] = f
        return f
    return deco


def nombres() -> set[str]:
    return set(REGISTRO)


def ejecutar(nombre: str, modelo, regla: dict, ctx: dict) -> list:
    return REGISTRO[nombre](modelo, regla, ctx, **(regla["deteccion"].get("parametros") or {}))


# ============================================================ citas y referencias
MAY = "A-ZÁÉÍÓÚÜÑ"
MIN = "a-záéíóúüñ"
APELLIDO = rf"[{MAY}][{MIN}{MAY}'’-]+"
PARTICULAS = ("de la ", "de los ", "del ", "de ", "van der ", "van ", "von ", "da ", "dos ", "di ", "la ", "le ")
ANIO = r"(?:\d{4}[a-z]?|s\.\s?f\.(?:-[a-z])?|en prensa(?:-[a-z])?)"
RE_PAREN = re.compile(r"\(([^()]{3,400})\)")
RE_PARTE = re.compile(rf"^(?P<pre>(?:v[ée]anse?|cf\.|como se cit[óo] en|p\. ej\.,?)\s+)?(?P<autores>[^,;]*?[{MAY}][^;]*?),\s*"
                      rf"(?P<anios>{ANIO}(?:\s*,\s*{ANIO})*)(?:\s*,\s*(?P<loc>.+))?$")
RE_NARRATIVA = re.compile(
    rf"(?P<autores>(?:(?:de |del |de la |van |von )?{APELLIDO}(?:\s{APELLIDO})?)"
    rf"(?:(?:,\s|\sy\s|\s&\s)(?:(?:de |del |de la |van |von )?{APELLIDO}(?:\s{APELLIDO})?))*(?:\set\.?\s?al\.?)?)"
    rf"\s\((?P<anios>{ANIO}(?:,\s*{ANIO})*)(?:,\s*(?P<loc>[^)]*))?\)")
RE_PARTE_SIN_COMA = re.compile(rf"^(?P<pre>)?(?P<autores>{APELLIDO}(?:\s(?:y|&)\s{APELLIDO}|\set\.?\s?al\.?)?)\s"
                               rf"(?P<anios>{ANIO})(?P<loc>)$")
RE_ANIO_REF = re.compile(rf"\((?P<anio>{ANIO})(?:,\s[^)]*)?\)", re.I)
RE_SIGLA = re.compile(r"\[(?P<s>[A-ZÁÉÍÓÚÑ]{2,10})\]")
RE_LOCALIZADOR = re.compile(r"\b(pp?\.\s?\d|p[áa]rr\.|min\.|\d{1,2}:\d{2}|cap\.|sec\.|fol\.)", re.I)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower().strip())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]", "", s).strip()


def sin_particula(s: str) -> str:
    n = s.lower().strip()
    for p in PARTICULAS:
        if n.startswith(p):
            return s.strip()[len(p):]
    return s.strip()


def primer_apellido(autores: str) -> str:
    a = RE_SIGLA.sub("", autores).strip()
    a = re.split(r",|\sy\s|\s&\s|\set\.?\s?al\.?", a, maxsplit=1)[0]
    return norm(sin_particula(a))


def cantidad_autores(autores: str) -> int | None:
    if re.search(r"\bet\.?\s?al\.?", autores):
        return None  # 3 o más
    return 1 + len(re.findall(r",\s(?=[{0}])|\sy\s|\s&\s".format(MAY), autores))


def anio_clave(a: str) -> str:
    return re.sub(r"\s", "", a.lower())


class Cita:
    def __init__(self, elem, ini, fin, autores, anios, loc, tipo, personal=False, secundaria=False):
        self.elem, self.ini, self.fin = elem, ini, fin
        self.autores, self.anios, self.loc, self.tipo = autores, anios, loc, tipo
        self.personal, self.secundaria = personal, secundaria
        self.apellido = primer_apellido(autores)
        self.n_autores = cantidad_autores(autores)
        # «Según Pérez (2019)»: la captura puede incluir una palabra inicial con
        # mayúscula. Se prueban el apellido completo y su última palabra.
        partes = self.apellido.split()
        self.candidatos = [self.apellido] + ([partes[-1]] if len(partes) > 1 else [])


class Referencia:
    def __init__(self, elem):
        self.elem = elem
        t = elem.texto.strip()
        m = RE_ANIO_REF.search(t[:300])
        self.anio = anio_clave(m.group("anio")) if m else None
        autores = t[:m.start()] if m else t.split(".")[0]
        self.autores = autores.strip().rstrip(",. ")
        self.apellido = primer_apellido(self.autores) if "," in self.autores[:80] else norm(
            sin_particula(RE_SIGLA.sub("", self.autores)))
        sig = RE_SIGLA.search(self.autores)
        self.sigla = sig.group("s") if sig else None
        self.n_autores = max(1, len(re.findall(rf"{APELLIDO},\s(?:[{MAY}]\.\s?-?)+", autores))) if m else None
        self.texto_norm = norm(t)

    @property
    def clave_orden(self) -> tuple:
        orden_anio = {"s.f.": "0", "sf": "0"}.get((self.anio or "").replace(" ", ""), self.anio or "9")
        if self.anio and self.anio.startswith("en prensa"):
            orden_anio = "z"
        return (self.apellido, self.n_autores or 1, orden_anio)


def analizar_citas(modelo, ctx) -> dict:
    """Reconoce citas y referencias y las vincula (resultado compartido por varias reglas)."""
    if "citas" in ctx:
        return ctx["citas"]
    refs = [Referencia(e) for e in modelo.de_tipo("referencia")]
    citas: list[Cita] = []
    siglas: dict[str, str] = {}
    for e in modelo.elementos:
        if e.tipo in ("referencia", "encabezado_referencias", "titulo"):
            continue
        texto = e.texto
        dentro_cita = [(a, b) for a, b, t in e.zonas if t == "cita_textual"]

        def en_cita(i, j):
            return any(a < i and j <= b for a, b in dentro_cita)
        for m in RE_PAREN.finditer(texto):
            if en_cita(m.start(), m.end()):
                continue
            if e.tipo == "cita_bloque" and m.end() < len(texto.rstrip()) - 3:
                continue  # dentro de la cita en bloque: solo cuenta la cita final
            contenido = m.group(1)
            personal = "comunicación personal" in contenido.lower()
            pos = m.start(1)
            for parte in contenido.split(";"):
                p = parte.strip()
                desde = pos + (len(parte) - len(parte.lstrip()))
                pos += len(parte) + 1
                mp = RE_PARTE.match(p) or RE_PARTE_SIN_COMA.match(p)
                if not mp:
                    continue
                autores = mp.group("autores")
                if (s := RE_SIGLA.search(autores)):
                    siglas[s.group("s")] = primer_apellido(autores)
                secundaria = bool(mp.group("pre") and "cit" in mp.group("pre").lower())
                for a in re.split(r"\s*,\s*", mp.group("anios")):
                    citas.append(Cita(e, desde, desde + len(p), autores, anio_clave(a), mp.group("loc"),
                                      "parentetica", personal, secundaria))
        for m in RE_NARRATIVA.finditer(texto):
            if en_cita(m.start(), m.end()):
                continue
            for a in re.split(r"\s*,\s*", m.group("anios")):
                citas.append(Cita(e, m.start(), m.end(), m.group("autores"), anio_clave(a), m.group("loc"),
                                  "narrativa"))
    # Siglas: «(OMS, 2021)» → «Organización Mundial de la Salud».
    for r in refs:
        if r.sigla:
            siglas.setdefault(r.sigla, r.apellido)
    for c in citas:
        primero = RE_SIGLA.sub("", c.autores).strip()
        if primero in siglas and norm(primero) == c.apellido:
            c.apellido = siglas[primero]
            c.candidatos = [c.apellido]
    vinculos = []
    citadas: set[int] = set()
    for c in citas:
        if c.personal:
            vinculos.append((c, "personal", []))
            continue
        mismo = [r for r in refs if r.apellido in c.candidatos]
        exactas = [r for r in mismo if r.anio == c.anios]
        if c.n_autores is None:     # «et al.»: tres o más autores
            filtradas = [r for r in exactas if (r.n_autores or 3) >= 3]
            exactas = filtradas or exactas
        if len(exactas) == 1:
            vinculos.append((c, "encontrada", exactas))
            citadas.add(id(exactas[0]))
        elif len(exactas) > 1:
            vinculos.append((c, "ambigua", exactas))
            citadas.update(id(r) for r in exactas)
        else:
            parecidas = mismo or [r for r in refs if r.anio == c.anios and r.apellido and any(
                SequenceMatcher(None, r.apellido, x).ratio() >= 0.8 for x in c.candidatos)]
            vinculos.append((c, "inconsistencia" if parecidas else "sin_referencia", parecidas))
            if c.secundaria and not parecidas:
                vinculos[-1] = (c, "secundaria", [])
            citadas.update(id(r) for r in parecidas)
    no_citadas = [r for r in refs if id(r) not in citadas]
    ctx["citas"] = {"citas": citas, "refs": refs, "vinculos": vinculos, "no_citadas": no_citadas}
    return ctx["citas"]


@registrar("apa.citas_referencias")
def citas_referencias(modelo, regla, ctx, resultado="sin_referencia"):
    a = analizar_citas(modelo, ctx)
    salida = []
    if not a["refs"]:
        return []   # sin lista de referencias: lo informa APA7.REF.SECCION
    if resultado == "no_citada":
        if not a["citas"]:
            return []   # sin citas reconocidas no se puede afirmar nada
        for r in a["no_citadas"]:
            fin = len(r.autores) or min(len(r.elem.texto), 30)
            salida.append((r.elem, Hallazgo(0, fin, [], "Esta referencia no parece citada en el texto.")))
        return salida
    vistos = set()
    for c, estado, refs in a["vinculos"]:
        if estado != resultado or (c.elem.n, c.ini, c.fin) in vistos:
            continue
        vistos.add((c.elem.n, c.ini, c.fin))
        if estado == "sin_referencia":
            msj = "No se encontró en la lista de referencias una entrada con ese autor y año."
        elif estado == "inconsistencia":
            otros = ", ".join(sorted({r.anio or "s. a." for r in refs}))
            msj = f"Hay una referencia parecida pero con otro año o apellido (año en la lista: {otros})."
        elif estado == "ambigua":
            msj = (f"Hay {len(refs)} referencias posibles con ese autor y año: conviene distinguirlas "
                   "con sufijos (2019a, 2019b) en la cita y en la lista.")
        else:
            continue
        salida.append((c.elem, Hallazgo(c.ini, c.fin, [], msj)))
    return salida


@registrar("apa.localizador_textual")
def localizador_textual(modelo, regla, ctx, min_palabras=4):
    salida = []
    for e in modelo.elementos:
        t = e.texto
        if e.tipo == "cita_bloque":
            m = re.search(r"\(([^()]{3,200})\)\s*\.?\s*$", t)
            if m and re.search(r"\d{4}|s\.\s?f\.", m.group(1)) and not RE_LOCALIZADOR.search(m.group(1)):
                salida.append((e, Hallazgo(m.start(), m.end(), [],
                                           "Cita en bloque sin número de página, párrafo o marca de tiempo.")))
            continue
        if e.region not in ("cuerpo", "resumen", "tabla"):
            continue
        for a, b, tipo in e.zonas:
            if tipo != "cita_textual" or len(t[a + 1:b - 1].split()) < min_palabras:
                continue
            despues = re.match(r"\s*\(([^()]{1,200})\)", t[b:])
            if despues:
                cont = despues.group(1)
                if (re.search(r"\d{4}|s\.\s?f\.", cont) or not cont.strip()) and not RE_LOCALIZADOR.search(cont):
                    ini = b + despues.start(1) - 1
                    salida.append((e, Hallazgo(ini, b + despues.end(), [],
                                               "Cita textual sin número de página (p.), párrafo (párr.) o marca de tiempo.")))
                continue
            inicio_oracion = max(t.rfind(". ", 0, a), t.rfind(": ", 0, a - 1) if a > 1 else -1, -1) + 1
            antes = t[inicio_oracion:a]
            narr = list(RE_NARRATIVA.finditer(antes))
            if narr and not RE_LOCALIZADOR.search(narr[-1].group(0)):
                salida.append((e, Hallazgo(b - 1, b, [],
                                           "Cita textual sin número de página: agregá «(p. X)» después de las comillas.")))
    return salida


@registrar("apa.anios_mismo_autor")
def anios_mismo_autor(modelo, regla, ctx):
    salida = []

    def orden(a):
        a = anio_clave(a)
        return (0, a) if a.startswith("s.f") else (2, a) if a.startswith("enprensa") else (1, a)
    for e in modelo.elementos:
        for m in RE_PAREN.finditer(e.texto):
            for parte in m.group(1).split(";"):
                mp = RE_PARTE.match(parte.strip())
                if not mp:
                    continue
                anios = re.split(r"\s*,\s*", mp.group("anios"))
                if len(anios) > 1 and [orden(x) for x in anios] != sorted(orden(x) for x in anios):
                    ini = m.start(1) + m.group(1).find(parte.strip())
                    salida.append((e, Hallazgo(ini, ini + len(parte.strip()),
                                               [f"{mp.group('autores')}, {', '.join(sorted(anios, key=orden))}"],
                                               "Varias obras del mismo autor: los años van en orden cronológico.")))
    return salida


@registrar("apa.orden_referencias")
def orden_referencias(modelo, regla, ctx):
    refs = analizar_citas(modelo, ctx)["refs"]
    salida = []
    for prev, r in zip(refs, refs[1:]):
        if r.apellido and prev.apellido and r.clave_orden < prev.clave_orden:
            salida.append((r.elem, Hallazgo(0, max(1, len(r.autores)), [],
                                            "Fuera de orden alfabético: esta entrada debería ir antes de la anterior "
                                            "(orden letra por letra del primer apellido, sin partículas).")))
    return salida


@registrar("apa.referencias_duplicadas")
def referencias_duplicadas(modelo, regla, ctx):
    vistos, salida = {}, []
    for r in analizar_citas(modelo, ctx)["refs"]:
        if r.texto_norm in vistos:
            salida.append((r.elem, Hallazgo(0, max(1, len(r.autores)), [],
                                            f"Entrada repetida (igual a la del párrafo {vistos[r.texto_norm]}).")))
        else:
            vistos[r.texto_norm] = r.elem.n
    return salida


@registrar("apa.seccion_referencias")
def seccion_referencias(modelo, regla, ctx):
    a = analizar_citas(modelo, ctx)
    if modelo.de_tipo("encabezado_referencias") or not a["citas"] or not modelo.elementos:
        return []
    e = a["citas"][0].elem
    return [(e, Hallazgo(a["citas"][0].ini, a["citas"][0].fin, [],
                         "El texto tiene citas pero no se encontró la sección «Referencias».")) ]


@registrar("apa.sangria_francesa")
def sangria_francesa(modelo, regla, ctx, cm=1.27, tolerancia=0.1):
    malas = [e for e in modelo.de_tipo("referencia") if e.certeza != "baja"
             and abs(-e.formato["sangria_primera_cm"] - cm) > tolerancia]
    if not malas:
        return []
    e = malas[0]
    nums = ", ".join(str(x.n) for x in malas[:12]) + ("…" if len(malas) > 12 else "")
    return [(e, Hallazgo(0, min(len(e.texto), max(1, len(e.texto.split(",")[0]))), [],
                         f"{len(malas)} referencias sin sangría francesa de {cm:g} cm".replace(".", ",")
                         + f" (párrafos {nums}).".replace(".", ",", 0)))]


@registrar("apa.tablas_figuras")
def tablas_figuras(modelo, regla, ctx):
    salida = []
    epigrafes: dict[str, list] = {}
    for e in modelo.de_tipo("epigrafe"):
        m = re.match(r"(tabla|figura|cuadro|gr[aá]fico)\s+(\d+)", e.texto.strip(), re.I)
        if m:
            epigrafes.setdefault(norm(m.group(1)), []).append((int(m.group(2)), e, m))
    cuerpo = " ".join(norm(e.texto) for e in modelo.elementos if e.tipo != "epigrafe")
    for tipo, lista in epigrafes.items():
        for esperado, (n, e, m) in enumerate(lista, start=1):
            if n != esperado:
                salida.append((e, Hallazgo(m.start(), m.end(), [f"{m.group(1)} {esperado}"],
                                           f"Numeración no consecutiva: se esperaba {m.group(1).lower()} {esperado}.")))
            if f"{tipo} {n}" not in cuerpo:
                salida.append((e, Hallazgo(m.start(), m.end(), [],
                                           f"{m.group(1)} {n} no se menciona en el texto.")))
    return salida


@registrar("apa.notas_manuales")
def notas_manuales(modelo, regla, ctx):
    salida = []
    for e in modelo.elementos:
        if e.formato.get("superindice_manual"):
            m = re.match(r"\S+", e.texto.strip())
            salida.append((e, Hallazgo(0, m.end() if m else 1, [],
                                       "Hay números en superíndice escritos a mano: las notas deben usar la "
                                       "función automática de notas al pie de Word.")))
    return salida


# ============================================================ RAE
PREFIJOS = ("socio", "inter", "multi", "post", "pos", "neo", "macro", "micro", "anti", "pre", "sub", "super",
            "supra", "trans", "ultra", "pluri", "semi", "auto", "bio", "geo", "psico", "eco", "extra", "infra",
            "intra", "contra", "pro", "vice", "co", "re", "hiper", "hipo", "mono", "poli", "seudo", "pseudo")
RE_PREFIJO = re.compile(r"(?<![\w-])(?P<p>" + "|".join(sorted(PREFIJOS, key=len, reverse=True))
                        + r")-(?P<b>[a-záéíóúüñ]{3,})(?![\w-])", re.I)


def soldar(p: str, b: str) -> str:
    if p[-1].lower() in "aeiou" and b[0] == "r" and not b.startswith("rr"):
        b = "r" + b       # anti + racista → antirracista
    return p + b


@registrar("rae.prefijo_soldado")
def prefijo_soldado(modelo, regla, ctx):
    salida = []
    for e in modelo.elementos:
        for m in RE_PREFIJO.finditer(e.texto):
            if any(ch.isupper() for ch in m.group("b")):
                continue   # ante mayúscula va guion: «anti-OTAN»
            salida.append((e, Hallazgo(m.start(), m.end(), [soldar(m.group("p"), m.group("b"))])))
    return salida


RE_MILLARES = re.compile(r"(?<![\d.,])(?P<n>\d{1,3}(?:\.\d{3})+)(?![\d]|\.\d)")
RE_NO_MILLARES = re.compile(r"(ley|decreto|resoluci[oó]n|disposici[oó]n|expediente|exp\.|n\.?\s?[º°o]\.?|"
                            r"nro\.?|n[úu]m\.?|art\.?|isbn|issn|c[óo]digo|tel\.?)\W{0,3}$", re.I)


@registrar("rae.millares")
def millares(modelo, regla, ctx):
    salida = []
    for e in modelo.elementos:
        for m in RE_MILLARES.finditer(e.texto):
            if RE_NO_MILLARES.search(e.texto[max(0, m.start() - 20):m.start()]):
                continue
            cifras = m.group("n").replace(".", "")
            if len(cifras) <= 4:
                sug = cifras
            else:
                grupos = []
                while cifras:
                    grupos.insert(0, cifras[-3:])
                    cifras = cifras[:-3]
                sug = " ".join(grupos)
            salida.append((e, Hallazgo(m.start(), m.end(), [sug])))
    return salida


# ============================================================ estilo
@registrar("estilo.comillas_primer_nivel")
def comillas_primer_nivel(modelo, regla, ctx):
    """Comillas inglesas o rectas que no están dentro de unas latinas (primer nivel)."""
    salida = []
    for e in modelo.elementos:
        latinas = [(a, b) for a, b, ti in e.zonas if ti == "cita_textual" and e.texto[a] == "«"]
        for a, b, ti in e.zonas:
            if ti != "cita_textual" or e.texto[a] == "«":
                continue
            if any(x < a and b <= y for x, y in latinas):
                continue   # segundo nivel: correcto
            salida.append((e, Hallazgo(a, a + 1, ["«"])))
    return salida
