"""Pruebas del núcleo editorial (etapas 1 a 9 del plan de la etapa 2).

Solo documentos y textos FICTICIOS. Las marcadas «con LT» usan LanguageTool
local si responde en LT_URL; si no, se omiten.
"""

import io
import json
import re
import sys
import zipfile
from pathlib import Path

import docx
import pytest
from docx.shared import Cm, Pt

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "prototipo"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import revisar_docx as rv  # noqa: E402
from app.editorial import comparar, evaluar, formato, funciones, modelo as md, motor, paquetes, reglas  # noqa: E402
from test_revisar import LT_URL, textos_word  # noqa: E402


def lt_activo() -> bool:
    import urllib.request
    try:
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"{LT_URL}/v2/languages", timeout=2)
        return True
    except OSError:
        return False


def documento(*parrafos, estilos=None) -> bytes:
    d = docx.Document()
    for i, p in enumerate(parrafos):
        d.add_paragraph(p, style=(estilos or {}).get(i))
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def config(politica_extra=None):
    cfg = evaluar.configuracion_por_defecto()
    if politica_extra:
        cfg.politica = dict(cfg.politica, **politica_extra)
    return cfg


def revisar(datos: bytes, tmp_path, cfg=None, consultar=None):
    entrada = tmp_path / "ficticio.docx"
    entrada.write_bytes(datos)
    cfg = cfg or config()
    pol = rv.Politica({k: v for k, v in cfg.politica.items() if not k.startswith("_")})
    return rv.revisar(entrada, tmp_path / "salida", "http://127.0.0.1:1", pol,
                      consultar=consultar or evaluar.sin_lt, motor=motor.Motor(cfg, rv))


# ------------------------------------------------------------- etapa 1: modelo
def test_modelo_clasifica_por_estilos_y_heuristicas():
    d = docx.Document()
    d.add_paragraph("Título ficticio", style="Title")
    d.add_paragraph("Resumen")
    d.add_paragraph("Este es un resumen ficticio " * 10)
    d.add_paragraph("Palabras clave: escuela, comunidad")
    p = d.add_paragraph("Marco teórico")
    p.runs[0].bold = True
    d.add_paragraph("Texto del cuerpo que se extiende lo suficiente como para no parecer un encabezado de sección.")
    cb = d.add_paragraph("Una cita en bloque ficticia con más de quince palabras para que el modelo la reconozca como tal sin dudar.")
    cb.paragraph_format.left_indent = Cm(1.27)
    d.add_paragraph("Referencias", style="Heading 1")
    r = d.add_paragraph("Pérez, J. (2019). Libro ficticio. Editorial.")
    r.paragraph_format.left_indent = Cm(1.27)
    r.paragraph_format.first_line_indent = Cm(-1.27)
    m = md.construir(d)
    tipos = [(e.tipo, e.certeza) for e in m.elementos]
    assert tipos[0] == ("titulo", "alta")
    assert tipos[1][0] == "etiqueta" and tipos[2][0] == "resumen" and tipos[3][0] == "palabras_clave"
    assert tipos[4] == ("encabezado1", "media")
    assert tipos[5][0] == "cuerpo" and tipos[6][0] == "cita_bloque"
    assert tipos[7][0] == "encabezado_referencias" and tipos[8] == ("referencia", "alta")
    assert m.elementos[8].formato["sangria_primera_cm"] == -1.27
    assert m.pagina and m.pagina["ancho_cm"] > 0


def test_formato_resuelto_hereda_del_estilo():
    d = docx.Document()
    d.styles["Normal"].font.name = "Arial"
    d.styles["Normal"].font.size = Pt(11)
    d.styles["Normal"].paragraph_format.line_spacing = 2.0
    p = d.add_paragraph("Texto con formato heredado del estilo Normal, sin formato directo en el párrafo.")
    p.paragraph_format.first_line_indent = Cm(1.27)
    f = md.construir(d).elementos[0].formato
    assert f["fuente"] == "Arial" and f["tamano"] == 11.0 and f["interlineado"] == 2.0
    assert f["sangria_primera_cm"] == 1.27


def test_zonas_protegidas_en_el_texto():
    z = md.zonas_texto("Ver «una cita» en https://ejemplo.org/x. y 10.1234/abc o a@b.org.")
    tipos = {t for *_, t in z}
    assert tipos == {"cita_textual", "url", "doi", "correo"}
    url = next((a, b) for a, b, t in z if t == "url")
    assert "https://ejemplo.org/x" == "Ver «una cita» en https://ejemplo.org/x. y 10.1234/abc o a@b.org."[url[0]:url[1]]


# ------------------------------------------------------------- etapa 1: reglas
def test_todas_las_reglas_incluidas_pasan_sus_ejemplos():
    perfil = formato.cargar_perfil()
    pkgs = paquetes.incluidos() + [paquetes.validar_paquete(formato.paquete_desde_perfil(perfil))]
    assert {p["id"] for p in pkgs} >= {"APA7", "RAE", "FUNDEU", "RE-FORMATO"}
    for p in pkgs:
        for r in p["reglas"]:
            res = motor.probar_regla(r, rv, perfil)
            assert res["ok"], (r["id"], [x for x in res["resultados"] if not x["ok"]])


def test_paquete_con_codigo_o_funcion_desconocida_es_rechazado():
    base = {"id": "RE-ESTILO.X.Y", "nombre": "x", "descripcion": "x",
            "deteccion": {"tipo": "palabra", "formas": ["x"]}, "ejemplos": {"incorrectos": ["x"]}}
    with pytest.raises(reglas.ErrorRegla, match="código"):
        reglas.validar(dict(base, codigo="import os"))
    with pytest.raises(reglas.ErrorRegla, match="no está registrada"):
        reglas.validar(dict(base, deteccion={"tipo": "funcion", "nombre": "os.system"}), funciones.nombres())
    with pytest.raises(reglas.ErrorRegla, match="nunca «cambio»"):
        reglas.validar(dict(base, accion_predeterminada="cambio"))


def test_regex_costosa_es_rechazada():
    with pytest.raises(reglas.ErrorRegla, match="anidados"):
        reglas.validar_regex(r"(a+)+$")
    with pytest.raises(reglas.ErrorRegla):
        reglas.validar_regex("(")
    assert reglas.validar_regex(r"\bet\.\s?al\.?")


def test_regla_de_palabra_respeta_palabra_completa_y_mayusculas():
    r = reglas.validar({"id": "RE-ESTILO.LEXICO.SOCIO", "nombre": "x", "descripcion": "x", "sugerencia": "socioecológico",
                        "deteccion": {"tipo": "palabra", "formas": ["socio-ecológico", "socio ecológico"]},
                        "ejemplos": {"incorrectos": ["Un enfoque Socio-ecológico."], "correctos": ["Un enfoque socioecológico."]}})
    assert motor.probar_regla(r, rv)["ok"]
    hs = reglas.buscar(reglas.compilar(r), "el socio ecológico y el socio-ecológicos")
    assert len(hs) == 1 and hs[0].sugerencias == ["socioecológico"]


# ------------------------------------------------------------- etapa 1-2: motor
def test_revision_completa_con_paquetes_sin_lt(tmp_path):
    datos = documento("Un artículo ficticio", "Pérez et. al. (2019) muestran que el 25% de la gente cambia (Gómez 2018).",
                      "Referencias", "Gómez, A. (2018). Título ficticio. Editorial.",
                      "Pérez, J., Ruiz, A., y Sosa, B. (2019). Libro ficticio. Editorial.",
                      estilos={0: "Title", 2: "Heading 1"})
    out_docx, out_html, res = revisar(datos, tmp_path)
    reglas_vistas = {o.regla for o in res.observaciones}
    assert {"APA7.CITAS.ET_AL_FORMA", "RAE.PORCENTAJE.ESPACIO", "APA7.CITAS.COMA_AUTOR_ANIO"} <= reglas_vistas
    assert not reglas_vistas & {"APA7.CITAS.SIN_REFERENCIA", "APA7.REF.NO_CITADA"}
    # Ninguna regla de paquete empieza como cambio; las alertas no van a la copia.
    assert all(o.accion in ("comentario", "alerta", "omitida") for o in res.observaciones if o.paquete != "LT-ES")
    comentarios = zipfile.ZipFile(out_docx).read("word/comments.xml").decode("utf8")
    assert "APA7.CITAS.ET_AL_FORMA" in comentarios
    assert "RE-FORMATO" not in comentarios      # formato = alerta: solo en el informe
    assert textos_word(out_docx, "rechazar") == [p.text for p in docx.Document(io.BytesIO(datos)).paragraphs]
    resumen = json.loads(next((tmp_path / "salida").glob("*_resumen.json")).read_text(encoding="utf8"))
    assert resumen["por_paquete"]["APA7"] and resumen["elementos"]["titulo"]
    for palabra in ("Pérez", "Gómez", "ficticio", "Editorial"):
        assert palabra not in json.dumps(resumen, ensure_ascii=False)


def test_politica_puede_llevar_una_regla_de_paquete_a_cambio(tmp_path):
    cfg = config()
    cfg.politica = dict(cfg.politica, reglas=dict(cfg.politica["reglas"], **{"RAE.PORCENTAJE.ESPACIO": {"accion": "cambio"}}))
    out, _, res = revisar(documento("El 25% de los encuestados respondió en la jornada ficticia de prueba."), tmp_path, cfg)
    o = next(o for o in res.observaciones if o.regla == "RAE.PORCENTAJE.ESPACIO")
    assert o.accion == "cambio"
    assert textos_word(out, "aceptar") == ["El 25 % de los encuestados respondió en la jornada ficticia de prueba."]


def test_paquete_desactivado_no_se_ejecuta(tmp_path):
    cfg = config({"paquetes": {"APA7": {"activo": False}, "RAE": {"activo": False}, "RE-FORMATO": {"activo": False}}})
    _, _, res = revisar(documento("Pérez et. al. (2019) y el 25% de la muestra ficticia."), tmp_path, cfg)
    assert not [o for o in res.observaciones if o.paquete != "LT-ES"]


def lt_falso(url, texto, *a, **k):
    """Imita los falsos positivos de LanguageTool con «et al.» y una observación en una URL."""
    salida = []
    for m in re.finditer(r"\bet\b", texto):
        salida.append({"offset": m.start(), "length": 2, "message": "Posible error ortográfico",
                       "replacements": [{"value": "te"}],
                       "rule": {"id": "MORFOLOGIK_RULE_ES", "category": {"id": "TYPOS", "name": "Ortografía"}}})
    for m in re.finditer(r"ejemplo\.org", texto):
        salida.append({"offset": m.start(), "length": 7, "message": "x", "replacements": [{"value": "Ejemplo"}],
                       "rule": {"id": "UPPERCASE_SENTENCE_START", "category": {"id": "CASING", "name": "Mayúsculas"}}})
    for m in re.finditer(r"25%", texto):    # misma observación que RAE.PORCENTAJE.ESPACIO, otra sugerencia
        salida.append({"offset": m.start() + 2, "length": 1, "message": "Espacio", "replacements": [{"value": " %"}],
                       "rule": {"id": "SPACE_PERCENT", "category": {"id": "TYPOGRAPHY", "name": "Tipografía"}}})
    return salida


def test_excepcion_et_al_zonas_y_conflictos(tmp_path):
    _, _, res = revisar(documento("Pérez et al. (2019) lo explican en https://ejemplo.org/a y con el 25% de la muestra."),
                        tmp_path, consultar=lt_falso)
    et = next(o for o in res.observaciones if o.regla == "MORFOLOGIK_RULE_ES")
    assert et.accion == "omitida" and "excepción" in et.motivo
    url = next(o for o in res.observaciones if o.regla == "UPPERCASE_SENTENCE_START")
    assert url.accion == "omitida" and "zona protegida" in url.motivo
    pct = [o for o in res.observaciones if o.fragmento == "%"]
    assert len(pct) == 2 and all(o.conflictos for o in pct) and all(o.accion != "cambio" for o in pct)


def test_duplicado_misma_sugerencia_se_muestra_una_vez(tmp_path):
    def lt_igual(url, texto, *a, **k):
        return [{"offset": m.start() + 2, "length": 1, "message": "Espacio", "replacements": [{"value": " %"}],
                 "rule": {"id": "SPACE_PERCENT", "category": {"id": "TYPOGRAPHY", "name": "Tipografía"}}}
                for m in re.finditer(r"25%", texto)]
    _, _, res = revisar(documento("Respondió el 25% de los participantes de la encuesta ficticia."), tmp_path, consultar=lt_igual)
    pct = [o for o in res.observaciones if o.fragmento == "%"]
    vivas = [o for o in pct if o.accion != "omitida"]
    assert len(vivas) == 1 and vivas[0].tambien
    assert any("duplicada" in o.motivo for o in pct)


def test_excepcion_por_articulo_solo_afecta_sus_reglas(tmp_path):
    cfg = config()
    cfg.entradas = cfg.entradas + [{"forma": "25%", "reglas": ["RAE.PORCENTAJE.ESPACIO"], "alcance": "articulo"}]
    _, _, res = revisar(documento("El 25% y Pérez et. al. (2019) en un texto ficticio de prueba."), tmp_path, cfg)
    assert next(o for o in res.observaciones if o.regla == "RAE.PORCENTAJE.ESPACIO").accion == "omitida"
    assert next(o for o in res.observaciones if o.regla == "APA7.CITAS.ET_AL_FORMA").accion == "comentario"


@pytest.mark.skipif(not lt_activo(), reason="LanguageTool no disponible")
def test_con_lt_et_al_sin_falsos_positivos(tmp_path):
    entrada = tmp_path / "lt.docx"
    entrada.write_bytes(documento("Según Pérez et al. (2019), la escuela cambia. También lo dicen Gómez et al. (2020)."))
    cfg = config()
    pol = rv.Politica({k: v for k, v in cfg.politica.items() if not k.startswith("_")})
    _, _, res = rv.revisar(entrada, tmp_path / "s2", LT_URL, pol, motor=motor.Motor(cfg, rv))
    vivas = [o for o in res.observaciones if o.accion != "omitida" and o.paquete == "LT-ES"
             and o.fragmento in ("et", "al", "al.")]
    assert not vivas, [(o.regla, o.fragmento) for o in vivas]


def test_reglas_con_sugerencia_la_ofrecen():
    for p in paquetes.incluidos():
        for r in p["reglas"]:
            d = r["deteccion"]
            tiene = r.get("sugerencia") is not None or d.get("sugerencia") is not None or any(
                isinstance(x, dict) and x.get("sugerencia") is not None for x in d.get("patrones", []))
            if not tiene or d["tipo"] == "funcion":
                continue
            c = reglas.compilar(r)
            ejemplo = r["ejemplos"]["incorrectos"][0].replace("REF: ", "")
            hs = reglas.buscar(c, ejemplo)
            assert hs and hs[0].sugerencias, r["id"]


# ------------------------------------------------------------- etapa 5: formato
def documento_formato() -> bytes:
    d = docx.Document()
    t = d.add_paragraph("Título ficticio del artículo", style="Title")
    p = d.add_paragraph()
    r1 = p.add_run("Texto en Times con ")
    r2 = p.add_run("cursiva")
    r2.italic = True
    r3 = p.add_run(" y un superíndice")
    r4 = p.add_run("1")
    r4.font.superscript = True
    p.add_run(" para comprobar que se conservan las marcas al aplicar el formato de la revista ficticia.")
    for r in p.runs:
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)
    p.paragraph_format.line_spacing = 1.0
    _ = (t, r1, r3)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def test_formato_verifica_y_aplica_conservando_marcas():
    perfil = formato.cargar_perfil()
    datos = documento_formato()
    m = md.construir(docx.Document(io.BytesIO(datos)))
    filas = {f["aspecto"]: f for f in formato.tabla(m, perfil)}
    assert not filas["Texto normal: fuente"]["ok"] and not filas["Texto normal: interlineado (múltiplo)"]["ok"]
    nuevos, informe = formato.aplicar(datos, perfil, [("cuerpo", "fuente"), ("cuerpo", "tamano"), ("cuerpo", "interlineado"),
                                                     ("cuerpo", "sangria_primera_cm")])
    assert informe["texto_identico"] and informe["aplicados"]["cuerpo.fuente"] == 1
    m2 = md.construir(docx.Document(io.BytesIO(nuevos)))
    f = next(e for e in m2.elementos if e.tipo == "cuerpo").formato
    assert f["fuente"] == "Arial" and f["tamano"] == 11.0 and f["interlineado"] == 1.5 and f["sangria_primera_cm"] == 1.25
    p = docx.Document(io.BytesIO(nuevos)).paragraphs[1]
    assert p.runs[1].italic and p.runs[3].font.superscript


def test_formato_alerta_agregada_y_perfil_sin_definir():
    perfil = formato.cargar_perfil()
    perfil["elementos"]["cuerpo"]["fuente"] = None   # sin definir: no se verifica
    m = md.construir(docx.Document(io.BytesIO(documento_formato())))
    cfg = motor.Configuracion(paquetes=[paquetes.validar_paquete(formato.paquete_desde_perfil(perfil))],
                              politica={}, perfil_formato=perfil)
    mot = motor.Motor(cfg, rv)
    mot.modelo = m
    ids = {o.regla for o in mot.propias()}
    assert "RE-FORMATO.CUERPO.FUENTE" not in ids and "RE-FORMATO.CUERPO.INTERLINEADO" in ids


def test_perfil_invalido_rechazado():
    with pytest.raises(ValueError):
        formato.validar_perfil({"elementos": {"cuerpo": {"fuente": "Arial", "tamano": "once"}}})


# ------------------------------------------------------------- etapa 6: citas ↔ referencias
def test_analizador_citas_referencias():
    elementos = [md.Elemento(n=1, texto="Según Pérez (2019) y (Gómez et al., 2020; López, 2021) y «Ruiz (1999) dijo» algo "
                                        "(Organización Mundial de la Salud [OMS], 2020) y luego (OMS, 2020) y (Sosa, comunicación personal, 2021).",
                             tipo="cuerpo", zonas=md.zonas_texto("")),
                 md.Elemento(n=2, texto="Referencias", tipo="encabezado_referencias"),
                 md.Elemento(n=3, texto="Gómez, A., Paz, B., y Ruiz, C. (2020). Uno. Editorial.", tipo="referencia"),
                 md.Elemento(n=4, texto="López, M. (2021). Dos. Editorial.", tipo="referencia"),
                 md.Elemento(n=5, texto="Organización Mundial de la Salud. (2020). Informe ficticio.", tipo="referencia"),
                 md.Elemento(n=6, texto="Pérez, J. (2018). Tres. Editorial.", tipo="referencia")]
    elementos[0].zonas = md.zonas_texto(elementos[0].texto)
    a = funciones.analizar_citas(md.ModeloDocumental(elementos), {})
    estados = {(c.apellido.split()[-1], c.anios): e for c, e, _ in a["vinculos"]}
    assert estados[("perez", "2019")] == "inconsistencia"
    assert estados[("gomez", "2020")] == "encontrada" and estados[("lopez", "2021")] == "encontrada"
    assert ("ruiz", "1999") not in estados              # dentro de una cita textual
    assert estados[("salud", "2020")] == "encontrada"
    assert any(e == "personal" for _, e, _ in a["vinculos"])
    assert not a["no_citadas"] or all(r.apellido == "perez" for r in a["no_citadas"])


def test_corpus_sintetico_precision_y_cobertura():
    r = evaluar.evaluar_corpus()
    assert r["casos"] >= 7 and r["reglas_etiquetadas"] >= 20
    assert r["total"]["fn"] == 0, {k: v for k, v in r["por_regla"].items() if v["fn"]}
    assert r["total"]["precision"] >= 0.95, {k: v for k, v in r["por_regla"].items() if v["fp"]}


# ------------------------------------------------------------- etapa 7: comparación
def test_comparacion_clasifica_y_propone_candidatas():
    a = documento("El 25% de los docentes y el 40% de los alumnos.", "La investigacion avanza en la region.",
                  "Este párrafo se reescribe por completo con otras palabras y otra estructura para la prueba.")
    b = documento("El 25 % de los docentes y el 40 % de los alumnos.", "La investigación avanza en la región.",
                  "Un texto diferente, reformulado de principio a fin, sin parecido alguno con el anterior original.")
    r = comparar.comparar(a, b)
    tipos = {c["tipo"] for c in r["cambios"]}
    assert {"ortotipografica", "ortografica"} <= tipos
    cand = [p for p in r["patrones"] if p["candidata"]]
    assert cand and cand[0]["antes"] == "<n>%" and cand[0]["despues"] == "<n> %"
    regla = reglas.validar(comparar.regla_desde_patron(cand[0], "RE-ESTILO.OBSERVADO.PORCENTAJE"))
    assert motor.probar_regla(regla, rv)["ok"]
    assert "docentes" not in json.dumps(regla, ensure_ascii=False)     # sin fragmentos del artículo
    assert "docentes" not in json.dumps(r["resumen"], ensure_ascii=False)


# ------------------------------------------------------------- etapa 8: evaluación de pares
def test_evaluacion_de_pares_solo_conteos(tmp_path):
    orig = documento("Pérez et. al. (2019) estudian la investigacion escolar con un 25% de ausencias en Quilmes.",
                     "Referencias", "Pérez, J., Ruiz, A., y Sosa, B. (2019). Libro ficticio sobre Quilmes. Editorial.",
                     estilos={1: "Heading 1"})
    corr = documento("Pérez et al. (2019) estudian la investigación escolar con un 25 % de ausencias en Quilmes.",
                     "Referencias", "Pérez, J., Ruiz, A., y Sosa, B. (2019). Libro ficticio sobre Quilmes. Editorial.",
                     estilos={1: "Heading 1"})
    (tmp_path / "caso_original.docx").write_bytes(orig)
    (tmp_path / "caso_corregido.docx").write_bytes(corr)
    r = evaluar.evaluar_pares(tmp_path, None)
    assert r["total"]["pares"] == 1 and sum(r["total"]["manuales_detectadas"].values()) >= 2
    texto = json.dumps(r, ensure_ascii=False)
    for palabra in ("Quilmes", "Pérez", "investigación", "escolar", "caso_original"):
        assert palabra not in texto


# ------------------------------------------------------------- etapa 9: transferencia (API)
@pytest.fixture
def cliente(tmp_path):
    from fastapi.testclient import TestClient
    from app.api import crear_app
    from app.config import Config
    from test_revisar import lt_simulado
    cfg = Config(lt_url="http://127.0.0.1:9", puerto=0, datos=tmp_path / "datos", articulos=None,
                 politica_inicial=RAIZ / "config" / "politicas.json")
    app = crear_app(cfg, hosts_extra=("testserver",))
    srv = app.state.servicio
    srv.consultar = lt_simulado
    srv.estado_lt = lambda: {"activo": True, "version": "simulado", "direccion": cfg.lt_url}
    return TestClient(app), srv


REGLA = {"id": "RE-ESTILO.LEXICO.SOCIOECOLOGICO", "nombre": "socioecológico", "descripcion": "Se escribe junto.",
         "sugerencia": "socioecológico", "deteccion": {"tipo": "palabra", "formas": ["socio-ecológico"]},
         "ejemplos": {"incorrectos": ["Un enfoque socio-ecológico."], "correctos": ["Un enfoque socioecológico."]}}


def test_hoja_de_estilo_crear_probar_versionar_y_revisar(cliente):
    c, srv = cliente
    mala = dict(REGLA, ejemplos={"incorrectos": ["nada que ver"], "correctos": []})
    assert not c.post("/api/reglas-propias/probar", json=mala).json()["ok"]
    assert c.post("/api/reglas-propias", json=mala).status_code == 400   # no se guarda si fallan los ejemplos
    r = c.post("/api/reglas-propias", json=REGLA).json()
    assert r["version"] == 1 and r["estado_validacion"] == "validada_pruebas"
    r2 = c.post("/api/reglas-propias", json=dict(REGLA, descripcion="Junto, sin guion.")).json()
    assert r2["version"] == 2 and len(r2["historial"]) == 2
    assert len(c.get("/api/paquetes/RE-ESTILO/versiones").json()) == 3
    dup = c.post("/api/reglas-propias/duplicados", json={"formas": ["socio-ecológicos"]}).json()
    assert dup["propias"][0]["id"] == REGLA["id"]
    # la regla se aplica en una revisión real, sin programar
    from test_app import docx_bytes
    e = c.post("/api/expedientes", files={"archivo": ("FICT.docx", docx_bytes("Un enfoque socio-ecológico  nuevo."))}).json()
    rev = c.post(f"/api/expedientes/{e['id']}/revisar", json={"version": 1}).json()
    assert REGLA["id"] in rev["paquetes"] or "RE-ESTILO" in rev["paquetes"]
    obs = c.get(f"/api/expedientes/{e['id']}/revisiones/1/observaciones").json()["observaciones"]
    assert any(o["regla"] == REGLA["id"] for o in obs)
    # archivar: deja de aplicarse
    assert c.post(f"/api/reglas-propias/{REGLA['id']}/estado", json={"estado": "archivada"}).json()["estado_implementacion"] == "archivada"
    assert next(x for x in c.get("/api/reglas-propias").json() if x["id"] == REGLA["id"])["accion_efectiva"] is None


def test_exportar_importar_con_diferencias(cliente):
    c, _ = cliente
    c.post("/api/reglas-propias", json=REGLA)
    exp = c.get("/api/paquetes/RE-ESTILO/exportar")
    assert "attachment" in exp.headers["content-disposition"]
    paquete = exp.json()
    nueva = dict(REGLA, id="RE-ESTILO.LEXICO.EN_BASE_A", nombre="en base a", formas=None,
                 deteccion={"tipo": "palabra", "formas": ["en base a"]}, sugerencia="con base en",
                 ejemplos={"incorrectos": ["Se decidió en base a datos."], "correctos": []})
    paquete["reglas"].append(nueva)
    previa = c.post("/api/paquetes/importar/previa", json=paquete).json()
    assert previa["valido"] and previa["agrega"] == ["RE-ESTILO.LEXICO.EN_BASE_A"] and previa["sin_cambios"] == [REGLA["id"]]
    malo = dict(paquete, reglas=paquete["reglas"] + [dict(nueva, id="RE-ESTILO.X.Y", codigo="rm -rf")])
    assert not c.post("/api/paquetes/importar/previa", json=malo).json()["valido"]
    assert c.post("/api/paquetes/importar", json=malo).status_code == 400
    assert c.post("/api/paquetes/importar", json=paquete).status_code == 200
    assert len([r for r in c.get("/api/reglas-propias").json() if r["paquete"] == "RE-ESTILO"]) == 2


def test_diccionario_retro_evaluacion_y_perfil(cliente):
    c, srv = cliente
    assert c.post("/api/diccionario", json={"forma": "Quilmes", "reglas": []}).status_code == 400   # nunca «todas»
    e = c.post("/api/diccionario", json={"forma": "Quilmes", "reglas": ["MORFOLOGIK_RULE_ES"], "tipo": "toponimos"}).json()
    assert e["alcance"] == "perfil" and any(x["id"] == e["id"] for x in c.get("/api/diccionario").json())
    assert any(x.get("solo_lectura") and x["forma"] == "et al." for x in c.get("/api/diccionario").json())
    from test_app import docx_bytes
    exp = c.post("/api/expedientes", files={"archivo": ("F.docx", docx_bytes("Hola  mundo ficticio."))}).json()
    c.post(f"/api/expedientes/{exp['id']}/revisar", json={"version": 1})
    assert c.post(f"/api/expedientes/{exp['id']}/retro/1", json={"indice": 0, "valor": "falso_positivo"}).status_code == 200
    ev = c.get("/api/evaluacion").json()
    assert ev["revisiones"] == 1 and any(f["falso_positivo"] == 1 for f in ev["por_regla"])
    assert "Hola" not in json.dumps(ev) and "mundo" not in json.dumps(ev)
    # perfil de formato versionado
    p = c.get("/api/perfil-formato").json()
    assert p["_meta"]["version"] == "f001"
    p["elementos"]["cuerpo"]["fuente"] = "Calibri"
    assert c.put("/api/perfil-formato", json=p).json()["version"] == "f002"
    assert c.put("/api/perfil-formato", json={"elementos": {"cuerpo": {"tamano": "x"}}}).status_code == 400
    assert c.post("/api/perfil-formato/historial/f001/restaurar").json()["version"] == "f003"


def test_aplicar_formato_crea_version_y_comparar(cliente):
    c, srv = cliente
    e = c.post("/api/expedientes", files={"archivo": ("F.docx", documento_formato())}).json()
    v = c.post(f"/api/expedientes/{e['id']}/formato", json={"version": 1, "seleccion": [["cuerpo", "fuente"]]}).json()
    assert v["tipo"] == "formato" and v["deriva_de"] == 1 and v["formato"]["texto_identico"]
    m = c.get(f"/api/expedientes/{e['id']}/versiones/2/modelo").json()
    assert any(x["tipo"] == "cuerpo" for x in m["elementos"])
    comp = c.post(f"/api/expedientes/{e['id']}/comparar", json={"a": 1, "b": 2}).json()
    assert comp["n"] == 1 and comp["resumen"]["cambios"] == 0     # solo formato: el texto no cambió
    assert c.get(f"/api/expedientes/{e['id']}/comparaciones").json()[0]["n"] == 1


def test_migracion_de_politica_anterior_conserva_historial(tmp_path):
    from app.api import crear_app
    from app.config import Config
    vieja = json.loads((RAIZ / "config" / "politicas.json").read_text(encoding="utf8"))
    vieja.pop("paquetes")
    vieja.pop("zonas")
    ini = tmp_path / "vieja.json"
    ini.write_text(json.dumps(vieja), encoding="utf8")
    cfg = Config(lt_url="http://127.0.0.1:9", puerto=0, datos=tmp_path / "d", articulos=None, politica_inicial=ini)
    srv = crear_app(cfg, hosts_extra=("testserver",)).state.servicio
    hist = srv.politicas.listar()
    assert [h["version"] for h in hist] == ["p002", "p001"] and "Migración" in hist[0]["nota"]
    act = srv.politicas.activa()
    assert act["paquetes"]["FUNDEU"]["activo"] is False and act["reglas"] == vieja["reglas"]
