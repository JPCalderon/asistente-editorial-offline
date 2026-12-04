"""Catálogo de reglas de LanguageTool (español).

Se obtiene del propio LanguageTool local (`/v2/configinfo`) y se guarda en
`config/catalogo_lt_es.json`, para poder mostrarlo aunque LanguageTool no esté
en marcha. Uso para regenerarlo:  python -m app.catalogo

`python -m app.catalogo --politica` regenera `config/politicas.json` a partir
del catálogo guardado (ver politica_por_defecto).
"""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARCHIVO = RAIZ / "config" / "catalogo_lt_es.json"
POLITICA = RAIZ / "config" / "politicas.json"

# Reglas tipográficas que por defecto se aplican como cambio controlado.
REGLAS_CAMBIO = {
    "WHITESPACE_RULE": "Espacios múltiples entre palabras.",
    "COMMA_PARENTHESIS_WHITESPACE": "Espacio indebido antes de coma, punto o paréntesis de cierre.",
    "DOUBLE_PUNCTUATION": "Signo de puntuación duplicado.",
    "ESPACIO_DESPUES_DE_PUNTO": "Falta el espacio después de un punto.",
}


PAQUETES_POR_DEFECTO = {"APA7": {"activo": True}, "RAE": {"activo": True}, "FUNDEU": {"activo": False},
                        "RE-ESTILO": {"activo": True}, "RE-FORMATO": {"activo": True}}


def politica_por_defecto(cat: dict) -> dict:
    """Política inicial (D-034): las 4 reglas tipográficas como cambio; todas las
    demás reglas ACTIVAS del catálogo como comentario. Las que LanguageTool trae
    apagadas no se incluyen (siguen apagadas hasta que se las arrastre a una caja)."""
    reglas = {rid: {"accion": "cambio", "nota": nota} for rid, nota in REGLAS_CAMBIO.items()}
    for r in cat["reglas"]:
        if r["id"] not in reglas and not r["apagada_por_defecto"]:
            reglas[r["id"]] = {"accion": "comentario"}
    return {
        "version": 2,
        "descripcion": "Política de resolución de las observaciones (LanguageTool y paquetes de reglas). Para cada regla o "
                       "categoría se elige qué hacer: 'cambio' (se aplica como control de cambios en la "
                       "copia), 'comentario' (se deja como comentario de Word), 'alerta' (solo en el informe) "
                       "o 'ignorar' (la regla no se ejecuta). Las posibles citas textuales nunca se modifican, aunque "
                       "la política diga 'cambio'. Generada con: python -m app.catalogo --politica",
        "orden_de_prioridad": "1) posible cita -> comentario; 2) criterios especiales; 3) regla; "
                              "4) categoría; 5) por_defecto",
        "por_defecto": "comentario",
        "reglas": reglas,
        "criterios": {
            "ortografia_solo_tilde": {
                "accion": "cambio",
                "nota": "Error ortográfico cuya primera sugerencia solo agrega una tilde a una palabra "
                        "en minúsculas (p. ej., investigacion -> investigación).",
            }
        },
        "categorias": {},
        # Etapa 2 (D-042): paquetes de reglas propios. FUNDEU queda apagado hasta
        # que la usuaria verifique sus fuentes.
        "paquetes": dict(PAQUETES_POR_DEFECTO),
        "zonas": {"referencia_lt": "omitir"},
        "_catalogo": f"{cat['motor']} {cat['version']} ({len(cat['reglas'])} reglas; "
                     f"{sum(r['apagada_por_defecto'] for r in cat['reglas'])} apagadas no incluidas)",
    }


def _abrir(url: str, timeout: float = 30):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return op.open(url, timeout=timeout)


def desde_lt(lt_url: str) -> dict:
    """Consulta LanguageTool local y agrupa las subreglas por identificador."""
    with _abrir(f"{lt_url}/v2/configinfo?language=es") as r:
        crudo = json.load(r)
    reglas: dict[str, dict] = {}
    for x in crudo["rules"]:
        r = reglas.setdefault(x["ruleId"], {
            "id": x["ruleId"], "descripcion": x["description"],
            "categoria": x["categoryId"], "categoria_nombre": x["categoryName"],
            "apagada_por_defecto": False, "texto_completo": False, "variantes": 0,
        })
        r["variantes"] += 1
        r["apagada_por_defecto"] |= x.get("isDefaultOff") == "yes"
        r["texto_completo"] |= x.get("isTextLevelRule") == "yes"
    categorias: dict[str, dict] = {}
    for r in reglas.values():
        c = categorias.setdefault(r["categoria"], {
            "id": r["categoria"], "nombre": r["categoria_nombre"], "reglas": 0})
        c["reglas"] += 1
    return {
        "motor": crudo["software"]["name"], "version": crudo["software"]["version"],
        "idioma": "es",
        "reglas": sorted(reglas.values(), key=lambda r: (r["categoria"], r["id"])),
        "categorias": sorted(categorias.values(), key=lambda c: c["nombre"].lower()),
    }


def cargar(lt_url: str | None = None) -> dict:
    """Catálogo en vivo si LanguageTool responde; si no, el guardado."""
    if lt_url:
        try:
            return {**desde_lt(lt_url), "origen": "LanguageTool en ejecución"}
        except OSError:
            pass
    datos = json.loads(ARCHIVO.read_text(encoding="utf8"))
    return {**datos, "origen": f"archivo guardado ({ARCHIVO.name})"}


if __name__ == "__main__":
    import sys
    if "--politica" in sys.argv:
        pol = politica_por_defecto(json.loads(ARCHIVO.read_text(encoding="utf8")))
        POLITICA.write_text(json.dumps(pol, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
        n = {a: sum(v["accion"] == a for v in pol["reglas"].values()) for a in ("cambio", "comentario")}
        print(f"Política por defecto: {n['cambio']} como cambio, {n['comentario']} como comentario -> {POLITICA}")
        raise SystemExit
    cat = desde_lt(os.environ.get("EA_LT_URL", "http://127.0.0.1:8081"))
    ARCHIVO.write_text(json.dumps(cat, ensure_ascii=False, indent=1), encoding="utf8")
    print(f"{len(cat['reglas'])} reglas, {len(cat['categorias'])} categorías -> {ARCHIVO}")
