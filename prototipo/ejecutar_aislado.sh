#!/bin/bash
# Ejecuta la revisión SIN RED (Linux): LanguageTool y el script corren dentro
# de un espacio de red aislado donde solo existe 127.0.0.1.
#
# Uso:
#   LT_HOME=/ruta/LanguageTool-6.6 ./ejecutar_aislado.sh ENTRADA.docx CARPETA_SALIDA [opciones]
#   LT_HOME=/ruta/LanguageTool-6.6 ./ejecutar_aislado.sh --pruebas
#   LT_HOME=/ruta/LanguageTool-6.6 ./ejecutar_aislado.sh -- COMANDO [args]   (diagnóstico)
# Las opciones se pasan a revisar_docx.py (p. ej., --politicas archivo.json).
# Requiere: unshare (util-linux), Java 17+, Python 3 con python-docx (y pytest
# para --pruebas).
set -euo pipefail
: "${LT_HOME:?Definí LT_HOME con la carpeta de LanguageTool}"
AQUI="$(cd "$(dirname "$0")" && pwd)"
if [ "${1:-}" = "--pruebas" ]; then
  shift
  COMANDO=(python3 -m pytest "$AQUI/../pruebas" -q -rs "$@")
elif [ "${1:-}" = "--" ]; then
  shift
  COMANDO=("$@")
else
  ENTRADA="$(realpath "$1")"; SALIDA="$(realpath -m "$2")"; shift 2
  COMANDO=(python3 "$AQUI/revisar_docx.py" "$ENTRADA" "$SALIDA" --lt http://127.0.0.1:8081 "$@")
fi

export EA_LT_CONFIG="$AQUI/../nucleo/languagetool.properties"
exec unshare -rn bash -s "$LT_HOME" "${COMANDO[@]}" <<'INTERNO'
set -euo pipefail
LT_HOME="$1"; shift
# Activar la interfaz interna (loopback) del espacio aislado.
python3 - <<'P'
import fcntl, socket, struct
s = socket.socket()
fl = struct.unpack('16sh', fcntl.ioctl(s, 0x8913, struct.pack('16sh', b'lo', 0)))[1]
fcntl.ioctl(s, 0x8914, struct.pack('16sh', b'lo', fl | 1))
P
unset HTTPS_PROXY HTTP_PROXY https_proxy http_proxy JAVA_TOOL_OPTIONS _JAVA_OPTIONS
python3 -c "
import socket; s=socket.socket(); s.settimeout(3)
try:
    s.connect(('1.1.1.1', 443)); raise SystemExit('ERROR: hay salida a internet')
except OSError as e: print('Aislamiento verificado: sin salida a internet (', e, ')')"
java -cp "$LT_HOME/languagetool-server.jar" org.languagetool.server.HTTPServer --port 8081 \
  --config "$EA_LT_CONFIG" >/dev/null 2>&1 &
LT_PID=$!
trap 'kill $LT_PID 2>/dev/null' EXIT
for i in $(seq 1 90); do
  python3 -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8081/v2/languages', timeout=1)" 2>/dev/null && break
  sleep 1
done
echo "LanguageTool listo en 127.0.0.1:8081"
export LT_URL=http://127.0.0.1:8081
"$@"
INTERNO
