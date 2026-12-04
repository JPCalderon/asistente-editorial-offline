# Imagen del núcleo para servidores o nube.
# Construir (desde la raíz del repositorio):
#   docker compose -f nucleo/docker/compose.yaml build
# La CONSTRUCCIÓN usa internet (descarga y verifica componentes).
# La EJECUCIÓN no: el contenedor queda en una red interna sin salida (ver compose.yaml).
FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3

ENV PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    EA_DATOS=/datos EA_ARTICULOS=/articulos OTEL_SDK_DISABLED=true
WORKDIR /opt/asistente
COPY nucleo/ nucleo/
# Si la red de construcción usa un proxy con certificado propio (redes institucionales):
#   docker build --secret id=ca_corporativa,src=/ruta/certificado.pem ...
RUN --mount=type=secret,id=ca_corporativa,required=false \
    if [ -f /run/secrets/ca_corporativa ]; then \
      export SSL_CERT_FILE=/run/secrets/ca_corporativa PIP_CERT=/run/secrets/ca_corporativa; fi; \
    python nucleo/preparar.py --destino /opt/asistente/componentes \
 && rm -rf /opt/asistente/componentes/descargas/*.zip /opt/asistente/componentes/descargas/*.tar.gz
COPY . /opt/asistente/
RUN useradd --create-home --uid 10001 editor && mkdir -p /datos /articulos && chown editor /datos
USER editor
EXPOSE 8765
CMD ["componentes/python/python/bin/python3", "nucleo/ea.py", "servir"]
