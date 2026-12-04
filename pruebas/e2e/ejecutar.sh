#!/bin/bash
# Recorrido completo en el navegador, SIN RED (Linux), con un artículo ficticio.
# Uso: LT_HOME=/ruta/LanguageTool-6.6 pruebas/e2e/ejecutar.sh [CARPETA_CAPTURAS]
# Requiere: el entorno .venv del proyecto y Playwright para Node.js.
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
TMP="$(mktemp -d)"
CAPTURAS="$(realpath -m "${1:-$TMP/capturas}")"
mkdir -p "$TMP/articulos" "$TMP/carpeta local" "$CAPTURAS"
"$RAIZ/.venv/bin/python" "$RAIZ/pruebas/sinteticos/generar_articulo.py" "$TMP/articulos/INVENTADA_ARTICULOS_LIBRES.docx"
"$RAIZ/.venv/bin/python" "$RAIZ/pruebas/sinteticos/generar_articulo.py" "$TMP/carpeta local/LOCAL_DOSSIER.docx" "Otro artículo ficticio para el dossier"
cd "$RAIZ"
prototipo/ejecutar_aislado.sh -- bash -c "
EA_LT_URL=\$LT_URL EA_DATOS='$TMP/datos' EA_ARTICULOS='$TMP/articulos' .venv/bin/python -m app > '$TMP/app.log' 2>&1 &
for i in \$(seq 1 30); do python3 -c 'import urllib.request as u; u.urlopen(\"http://127.0.0.1:8765/api/estado\", timeout=1)' 2>/dev/null && break; sleep 1; done
NODE_PATH=\$(npm root -g) node pruebas/e2e/recorrido.js http://127.0.0.1:8765 '$CAPTURAS' '$TMP/carpeta local'"
echo "Capturas en: $CAPTURAS"
