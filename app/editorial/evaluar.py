"""Evaluación de calidad (sin red, sin IA).

Dos modos:

  python -m app.editorial.evaluar corpus [--lt URL]
      Corpus sintético etiquetado (config/corpus/casos.json): documentos
      ficticios con el resultado esperado de cada regla. Informa verdaderos y
      falsos positivos, falsos negativos, precisión y cobertura POR REGLA, solo
      para las reglas que el corpus etiqueta.

  python -m app.editorial.evaluar pares CARPETA --salida informe.json [--lt URL]
      Para artículos reales, en tu computadora. La carpeta tiene pares
      «NOMBRE_original.docx» y «NOMBRE_corregido.docx». Para cada par: revisa
      el original, lo compara con la versión corregida a mano y cruza las
      observaciones con las correcciones. El informe SOLO tiene conteos (ningún
      fragmento del texto): se puede compartir para evaluar la herramienta.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

import docx

RAIZ = Path(__file__).resolve().parent.parent.parent
CORPUS = RAIZ / "config" / "corpus" / "casos.json"


def _rv():
    sys.path.insert(0, str(RAIZ / "prototipo"))
    import revisar_docx as rv
    return rv


def configuracion_por_defecto(politica: dict | None = None):
    from . import formato, motor, paquetes
    perfil = formato.cargar_perfil()
    pkgs = paquetes.incluidos() + [paquetes.validar_paquete(formato.paquete_desde_perfil(perfil))]
    pol = politica or json.loads((RAIZ / "config" / "politicas.json").read_text(encoding="utf8"))
    gen = json.loads(paquetes.DICCIONARIO_GENERAL.read_text(encoding="utf8"))["entradas"]
    return motor.Configuracion(paquetes=pkgs, politica=pol, perfil_formato=perfil,
                               entradas=[dict(e, solo_lectura=True) for e in gen])


def sin_lt(*_a, **_k):
    return []


def revisar_bytes(datos: bytes, cfg, lt_url: str | None):
    """Revisa en una carpeta temporal (no queda nada guardado)."""
    from .motor import Motor
    rv = _rv()
    pol = rv.Politica({k: v for k, v in cfg.politica.items() if not k.startswith("_")})
    with tempfile.TemporaryDirectory() as d:
        entrada = Path(d) / "doc.docx"
        entrada.write_bytes(datos)
        t0 = time.perf_counter()
        _, _, res = rv.revisar(entrada, Path(d) / "salida", lt_url or "http://127.0.0.1:1", pol,
                               consultar=rv.consultar_lt if lt_url else sin_lt, motor=Motor(cfg, rv))
        return res, time.perf_counter() - t0


def docx_de_caso(caso: dict) -> bytes:
    d = docx.Document()
    for p in caso["parrafos"]:
        if isinstance(p, dict):
            par = d.add_paragraph(p["texto"], style=p.get("estilo"))
            if p.get("negrita"):
                for r in par.runs:
                    r.bold = True
        else:
            d.add_paragraph(p)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def evaluar_corpus(lt_url: str | None = None, ruta: Path = CORPUS) -> dict:
    casos = json.loads(ruta.read_text(encoding="utf8"))["casos"]
    cfg = configuracion_por_defecto()
    # En el corpus se evalúan todas las reglas que etiqueta, aunque estén apagadas por defecto.
    etiquetadas = {e["regla"] for c in casos for e in c.get("esperado", []) + c.get("no_esperado", [])}
    cfg.politica = dict(cfg.politica, reglas=dict(cfg.politica.get("reglas", {})),
                        paquetes={p["id"]: {"activo": True} for p in cfg.paquetes})
    for rid in etiquetadas:
        if "." in rid and rid not in cfg.politica["reglas"]:
            cfg.politica["reglas"][rid] = {"accion": "comentario"}
    m = defaultdict(lambda: Counter())
    tiempo = 0.0
    for caso in casos:
        res, t = revisar_bytes(docx_de_caso(caso), cfg, lt_url)
        tiempo += t
        n_par = {i + 1: i + 1 for i in range(len(caso["parrafos"]))}
        obs = [o for o in res.observaciones if o.accion != "omitida" or o.motivo.startswith("duplicada")]

        def coincide(o, e):
            reglas = {o.regla, *o.tambien}
            f = e.get("fragmento")
            return e["regla"] in reglas and o.parrafo == n_par.get(e["parrafo"], e["parrafo"]) and \
                (not f or f in o.fragmento or (o.fragmento and o.fragmento in f))
        usadas = set()
        for e in caso.get("esperado", []):
            hit = next((k for k, o in enumerate(obs) if k not in usadas and coincide(o, e)), None)
            if hit is None:
                m[e["regla"]]["fn"] += 1
            else:
                usadas.add(hit)
                m[e["regla"]]["vp"] += 1
        for k, o in enumerate(obs):
            if k in usadas:
                continue
            for r in {o.regla, *o.tambien} & etiquetadas:
                m[r]["fp"] += 1
    por_regla = {}
    for r in sorted(etiquetadas):
        c = m[r]
        vp, fp, fn = c["vp"], c["fp"], c["fn"]
        por_regla[r] = {"vp": vp, "fp": fp, "fn": fn,
                        "precision": round(vp / (vp + fp), 3) if vp + fp else None,
                        "cobertura": round(vp / (vp + fn), 3) if vp + fn else None}
    tot = Counter()
    for c in por_regla.values():
        tot.update({k: c[k] for k in ("vp", "fp", "fn")})
    return {"casos": len(casos), "reglas_etiquetadas": len(etiquetadas), "por_regla": por_regla,
            "total": dict(tot, precision=round(tot["vp"] / (tot["vp"] + tot["fp"]), 3) if tot["vp"] + tot["fp"] else None,
                          cobertura=round(tot["vp"] / (tot["vp"] + tot["fn"]), 3) if tot["vp"] + tot["fn"] else None),
            "segundos": round(tiempo, 2), "con_languagetool": bool(lt_url)}


def evaluar_par(original: bytes, corregido: bytes, cfg, lt_url: str | None) -> dict:
    from . import comparar
    res, t = revisar_bytes(original, cfg, lt_url)
    comp = comparar.comparar(original, corregido)
    # Número de párrafo del informe (cuenta vacíos) ↔ índice entre párrafos con texto.
    d = docx.Document(io.BytesIO(original))
    numeros = [n for n, (p, _) in enumerate(_parrafos(d), start=1) if p.text.strip()]
    pos = {n: i + 1 for i, n in enumerate(numeros)}
    obs = [o for o in res.observaciones if o.accion != "omitida"]
    detectadas, no_detectadas = Counter(), Counter()
    usadas = set()
    for c in comp["cambios"]:
        if c.get("parrafo_a") is None or c.get("parrafo_entero"):
            continue
        hit = [k for k, o in enumerate(obs) if pos.get(o.parrafo) == c["parrafo_a"]
               and o.inicio < max(c["fin"], c["inicio"] + 1) and c["inicio"] < o.fin]
        if hit:
            usadas.update(hit)
            detectadas[c["tipo"]] += 1
        else:
            no_detectadas[c["tipo"]] += 1
    adicionales = Counter(o.regla for k, o in enumerate(obs) if k not in usadas)
    acertadas = Counter(o.regla for k, o in enumerate(obs) if k in usadas)
    palabras = sum(len(p.text.split()) for p, _ in _parrafos(d))
    return {"palabras": palabras, "segundos": round(t, 2), "observaciones": len(obs),
            "correcciones_manuales": comp["resumen"]["por_tipo"],
            "manuales_detectadas": dict(detectadas), "manuales_no_detectadas": dict(no_detectadas),
            "observaciones_en_lugar_corregido_por_regla": dict(acertadas),
            "observaciones_adicionales_por_regla": dict(adicionales)}


def _parrafos(d):
    from .modelo import parrafos_con_tabla
    return parrafos_con_tabla(d)


def evaluar_pares(carpeta: Path, lt_url: str | None) -> dict:
    cfg = configuracion_por_defecto()
    pares = []
    for orig in sorted(carpeta.glob("*_original.docx")):
        corr = orig.with_name(orig.name.replace("_original.docx", "_corregido.docx"))
        if corr.exists():
            pares.append((orig, corr))
    resultados = [evaluar_par(o.read_bytes(), c.read_bytes(), cfg, lt_url) for o, c in pares]
    total: dict = {"pares": len(resultados)}
    for clave in ("correcciones_manuales", "manuales_detectadas", "manuales_no_detectadas",
                  "observaciones_en_lugar_corregido_por_regla", "observaciones_adicionales_por_regla"):
        acum = Counter()
        for r in resultados:
            acum.update(r[clave])
        total[clave] = dict(acum.most_common())
    total["palabras"] = sum(r["palabras"] for r in resultados)
    total["observaciones"] = sum(r["observaciones"] for r in resultados)
    total["segundos"] = round(sum(r["segundos"] for r in resultados), 2)
    # Los pares se identifican por número, nunca por nombre de archivo (puede revelar autores).
    return {"aviso": "Informe agregado: solo conteos, sin texto ni nombres de archivo.",
            "con_languagetool": bool(lt_url), "total": total,
            "por_par": {f"par_{k:02d}": r for k, r in enumerate(resultados, start=1)}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="modo", required=True)
    c = sub.add_parser("corpus")
    c.add_argument("--lt", default=None)
    p = sub.add_parser("pares")
    p.add_argument("carpeta", type=Path)
    p.add_argument("--salida", type=Path, required=True)
    p.add_argument("--lt", default=None)
    a = ap.parse_args()
    if a.modo == "corpus":
        print(json.dumps(evaluar_corpus(a.lt), ensure_ascii=False, indent=1))
    else:
        r = evaluar_pares(a.carpeta, a.lt)
        a.salida.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf8")
        print(f"{r['total']['pares']} pares evaluados → {a.salida} (solo conteos)")


if __name__ == "__main__":
    main()
