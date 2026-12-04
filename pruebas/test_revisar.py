"""Pruebas automáticas del prototipo. Solo usan documentos ficticios.

Ejecutar:  python -m pytest pruebas/ -q
Las pruebas marcadas «con_lt» necesitan LanguageTool local en LT_URL
(por defecto http://127.0.0.1:8081); si no responde, se omiten.
"""

import json
import os
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

import docx
import pytest
from lxml import etree

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "prototipo"))
import revisar_docx as rv  # noqa: E402

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
LT_URL = os.environ.get("LT_URL", "http://127.0.0.1:8081")


# ------------------------------------------------------------------ auxiliares
def lt_simulado(url, texto, reglas_off=(), categorias_off=(), **kw):
    """Imita la respuesta de LanguageTool: marca espacios dobles."""
    return [{"offset": m.start(), "length": len(m.group()), "message": "Espacios múltiples",
             "replacements": [{"value": " "}],
             "rule": {"id": "WHITESPACE_RULE",
                      "category": {"id": "TYPOGRAPHY", "name": "Tipografía"}}}
            for m in re.finditer(r"(?<=\S) {2,}(?=\S)", texto)]


def textos_word(path, modo):
    """Texto de cada párrafo al aceptar o rechazar todos los cambios."""
    x = etree.fromstring(zipfile.ZipFile(path).read("word/document.xml"))
    salida = []
    for p in x.iter(W + "p"):
        t = ""
        for el in p.iter(W + "t", W + "delText"):
            en_ins = any(a.tag == W + "ins" for a in el.iterancestors())
            if el.tag == W + "delText":
                t += (el.text or "") if modo == "rechazar" else ""
            elif not (en_ins and modo == "rechazar"):
                t += el.text or ""
        salida.append(t)
    return salida


def politica(**cambios):
    datos = json.loads((RAIZ / "config" / "politicas.json").read_text(encoding="utf8"))
    datos.update(cambios)
    return rv.Politica(datos)


def obs(**kw):
    base = dict(parrafo=1, inicio=0, fin=1, fragmento="x", regla="R", categoria="C",
                categoria_id="CAT", mensaje="m", sugerencias=["y"], contexto="x")
    base.update(kw)
    return rv.Observacion(**base)


@pytest.fixture
def doc_ficticio(tmp_path):
    d = docx.Document()
    d.add_paragraph("Primer  párrafo con doble espacio.")
    p = d.add_paragraph("Segundo párrafo con ")
    p.add_run("negrita").bold = True
    p.add_run("  y otro doble espacio.")
    d.add_paragraph("")
    d.add_paragraph("Según la autora, «la cita  no se toca» (2020, p. 4).")
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).text = "Celda  uno"
    t.cell(0, 1).text = "Celda dos"
    d.add_paragraph("Último  párrafo.")
    ruta = tmp_path / "ficticio.docx"
    d.save(ruta)
    return ruta


# -------------------------------------------------- reparto de posiciones
def test_bloques_y_reparto_ubican_cada_observacion_en_su_parrafo():
    textos = ["abc", "de  f", "gh"]
    [(bloque, inicios)] = rv.armar_bloques(textos)
    assert bloque == "abc\n\nde  f\n\ngh"
    ms = [{"offset": bloque.index("  "), "length": 2},       # párrafo 2
          {"offset": bloque.index("gh"), "length": 2},        # párrafo 3
          {"offset": 3, "length": 2},                         # separador: se descarta
          {"offset": 1, "length": 4}]                         # cruza a otro párrafo
    r = rv.repartir(ms, inicios, textos)
    assert (r[0][0], r[0][1], r[0][2], r[0][3]) == (1, 2, 4, False)
    assert (r[1][0], r[1][1], r[1][2]) == (2, 0, 2)
    assert len(r) == 3 and r[2][3] is True  # el que cruza queda marcado


def test_bloques_respetan_el_maximo():
    bloques = rv.armar_bloques(["a" * 10, "b" * 10, "c" * 10], maximo=15)
    assert len(bloques) == 3
    assert [t for t, _ in bloques] == ["a" * 10, "b" * 10, "c" * 10]


# ------------------------------------------------------------------ políticas
def test_politica_regla_categoria_y_defecto():
    pol = politica(categorias={"STYLE": "ignorar", "GRAMMAR": {"accion": "cambio"}})
    assert pol.decidir(obs(regla="WHITESPACE_RULE"))[0] == "cambio"
    assert pol.decidir(obs(categoria_id="STYLE"))[0] == "omitida"
    assert pol.decidir(obs(categoria_id="GRAMMAR"))[0] == "cambio"
    assert pol.decidir(obs())[0] == "comentario"
    assert pol.categorias_ignoradas == {"STYLE"}


def test_cita_y_cruce_prevalecen_sobre_la_politica():
    pol = politica()
    assert pol.decidir(obs(regla="WHITESPACE_RULE", en_cita=True))[0] == "comentario"
    assert pol.decidir(obs(regla="WHITESPACE_RULE", cruza_parrafos=True))[0] == "comentario"


def test_cambio_sin_sugerencia_queda_como_comentario():
    assert politica().decidir(obs(regla="WHITESPACE_RULE", sugerencias=[]))[0] == "comentario"


def test_criterio_solo_tilde():
    pol = politica()
    o = obs(regla="MORFOLOGIK_RULE_ES", fragmento="investigacion", sugerencias=["investigación"])
    assert pol.decidir(o)[0] == "cambio"
    nombre = obs(regla="MORFOLOGIK_RULE_ES", fragmento="Gallopin", sugerencias=["Galopín"])
    assert pol.decidir(nombre)[0] == "comentario"
    sin = politica(criterios={})
    assert sin.decidir(o)[0] == "comentario"


def test_politica_invalida_da_error_claro():
    with pytest.raises(SystemExit, match="no válida"):
        politica(reglas={"X": {"accion": "corregir"}})


# ------------------------------------------- de punta a punta (LT simulado)
def test_revision_completa_con_lt_simulado(doc_ficticio, tmp_path):
    hash_antes = rv.sha256(doc_ficticio)
    out, informe, res = rv.revisar(doc_ficticio, tmp_path / "salida", "http://127.0.0.1:1",
                                   politica(), consultar=lt_simulado)
    assert rv.sha256(doc_ficticio) == hash_antes, "el original no debe cambiar"
    original = textos_word(doc_ficticio, "rechazar")
    assert textos_word(out, "rechazar") == original
    aceptado = textos_word(out, "aceptar")
    assert aceptado[0] == "Primer párrafo con doble espacio."
    assert aceptado[1] == "Segundo párrafo con negrita y otro doble espacio."
    assert "la cita  no se toca" in aceptado[3]          # cita protegida
    assert "Celda uno" in aceptado                       # tabla, en su lugar
    assert aceptado[-1] == "Último párrafo."
    acciones = {(o.parrafo, o.accion) for o in res.observaciones}
    assert ("comentario" in {a for _, a in acciones})    # la de la cita
    # la negrita se conserva
    d = docx.Document(out)
    assert any(r.bold and r.text == "negrita" for r in d.paragraphs[1].runs)
    # el resumen no contiene texto del documento
    resumen = (tmp_path / "salida" / "ficticio_resumen.json").read_text(encoding="utf8")
    for palabra in ("negrita", "Celda", "autora", "Último"):
        assert palabra not in resumen


def test_no_sobrescribe_salidas(doc_ficticio, tmp_path):
    a, _, _ = rv.revisar(doc_ficticio, tmp_path / "s", "x", politica(), consultar=lt_simulado)
    b, _, _ = rv.revisar(doc_ficticio, tmp_path / "s", "x", politica(), consultar=lt_simulado)
    assert a != b and a.exists() and b.exists()


def test_rechaza_lt_no_local():
    with pytest.raises(SystemExit, match="debe ser local"):
        rv.consultar_lt("http://example.com:8081", "texto")


# ------------------------------------------------ con LanguageTool real
def lt_disponible():
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        op.open(f"{LT_URL}/v2/languages", timeout=2)
        return True
    except OSError:
        return False


con_lt = pytest.mark.skipif(not lt_disponible(), reason="LanguageTool local no disponible")


@con_lt
def test_lt_real_documento_entero_y_ubicacion(doc_ficticio, tmp_path):
    out, _, res = rv.revisar(doc_ficticio, tmp_path / "s", LT_URL, politica())
    assert textos_word(out, "rechazar") == textos_word(doc_ficticio, "rechazar")
    assert textos_word(out, "aceptar")[0] == "Primer párrafo con doble espacio."
    for o in res.observaciones:   # cada fragmento coincide con el texto de su párrafo
        assert o.fragmento in o.contexto


@con_lt
def test_lt_real_ignorar_desactiva_la_regla(doc_ficticio, tmp_path):
    pol = politica(reglas={"WHITESPACE_RULE": {"accion": "ignorar"}})
    _, _, res = rv.revisar(doc_ficticio, tmp_path / "s", LT_URL, pol)
    assert not [o for o in res.observaciones if o.regla == "WHITESPACE_RULE"]


@con_lt
def test_lt_real_documento_entero_ubica_igual_que_por_parrafo(tmp_path):
    """El envío del documento entero debe ubicar cada observación en el mismo
    párrafo y posición que el envío párrafo por párrafo."""
    d = docx.Document()
    d.add_paragraph("En la decada de los 90's , el estudio  fue relevante.")
    d.add_paragraph("La investigacion tenia  razon sobre el enfoque.")
    d.add_paragraph("")
    d.add_paragraph("Ellos  dijo que el resultado , era claro.")
    t = d.add_table(rows=1, cols=1)
    t.cell(0, 0).text = "Una celda con  error y tambien otro."
    d.add_paragraph("Final del documento con  espacio doble.")
    ruta = tmp_path / "paridad.docx"
    d.save(ruta)
    _, _, entero = rv.revisar(ruta, tmp_path / "a", LT_URL, politica())
    _, _, separado = rv.revisar(ruta, tmp_path / "b", LT_URL, politica(), max_bloque=1)
    clave = lambda r: sorted((o.parrafo, o.inicio, o.fin, o.regla) for o in r.observaciones)
    assert clave(entero) == clave(separado)
    assert len(entero.observaciones) >= 8


def test_reglas_con_accion_explicita_se_activan():
    pol = politica(reglas={"TOO_LONG_PARAGRAPH": {"accion": "comentario"},
                           "X": {"accion": "ignorar"}})
    assert "TOO_LONG_PARAGRAPH" in pol.reglas_activadas
    assert "X" not in pol.reglas_activadas and "X" in pol.reglas_ignoradas


@con_lt
def test_lt_real_regla_apagada_se_activa_desde_la_politica(tmp_path):
    """AGREEMENT_SUBJECT_VERB viene apagada; al darle una acción se activa."""
    d = docx.Document()
    d.add_paragraph("Los estudiantes presenta sus trabajos mañana.")
    ruta = tmp_path / "concordancia.docx"
    d.save(ruta)
    _, _, sin = rv.revisar(ruta, tmp_path / "a", LT_URL, politica())
    pol = politica(reglas={"AGREEMENT_SUBJECT_VERB": {"accion": "comentario"}})
    _, _, con = rv.revisar(ruta, tmp_path / "b", LT_URL, pol)
    assert "AGREEMENT_SUBJECT_VERB" not in {o.regla for o in sin.observaciones}
    assert "AGREEMENT_SUBJECT_VERB" in {o.regla for o in con.observaciones}


def test_politica_por_defecto_composicion():
    cat = json.loads((RAIZ / "config" / "catalogo_lt_es.json").read_text(encoding="utf8"))
    pol = json.loads((RAIZ / "config" / "politicas.json").read_text(encoding="utf8"))
    cambio = {k for k, v in pol["reglas"].items() if v["accion"] == "cambio"}
    assert cambio == {"WHITESPACE_RULE", "COMMA_PARENTHESIS_WHITESPACE", "DOUBLE_PUNCTUATION",
                      "ESPACIO_DESPUES_DE_PUNTO"}
    activas = {r["id"] for r in cat["reglas"] if not r["apagada_por_defecto"]}
    apagadas = {r["id"] for r in cat["reglas"] if r["apagada_por_defecto"]}
    comentario = {k for k, v in pol["reglas"].items() if v["accion"] == "comentario"}
    assert comentario == activas - cambio, "todas las demás reglas activas, como comentario"
    assert not (apagadas & set(pol["reglas"])), "las apagadas por defecto no se activan"


def test_criterio_tilde_prevalece_sobre_regla_en_comentario():
    pol = politica()   # MORFOLOGIK_RULE_ES figura como «comentario»
    assert pol.reglas["MORFOLOGIK_RULE_ES"] == "comentario"
    o = obs(regla="MORFOLOGIK_RULE_ES", fragmento="investigacion", sugerencias=["investigación"])
    assert pol.decidir(o) == ("cambio", "criterio: solo falta una tilde")
    nombre = obs(regla="MORFOLOGIK_RULE_ES", fragmento="Gallopin", sugerencias=["Galopín"])
    assert pol.decidir(nombre)[0] == "comentario"
