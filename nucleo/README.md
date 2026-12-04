# Núcleo: instalación, arranque y empaquetado

Todo lo necesario para que el asistente funcione **cerrado dentro del sistema
donde se ejecuta, sin internet** (D-002): en una computadora o en un servidor.

| Archivo | Qué hace |
|---------|----------|
| `componentes.json` | Versiones fijadas, orígenes oficiales y huellas SHA-256 de LanguageTool, Java (Temurin) y Python (portable) por plataforma |
| `requirements.lock` | Librerías de Python con versión y huellas (generado con `uv pip compile --generate-hashes`) |
| `preparar.py` | Descarga, **verifica** e instala los componentes en `componentes/`. Único paso con internet |
| `ea.py` | `iniciar`, `detener`, `estado`, `servir`. Funciona igual en Windows, macOS y Linux |
| `prueba_aislamiento.py` | Revisión de prueba **sin red** (Linux: espacio de red aislado) y control de exposición y conexiones |
| `empaquetar.py` | Arma el paquete portable de cada plataforma en `dist/` |
| `lanzadores/` | `iniciar`/`detener` de doble clic para cada sistema |
| `docker/` | Imagen y `compose.yaml` para servidores, con red interna sin salida |

## Desarrollo (desde el repositorio)

```bash
python3 nucleo/preparar.py            # una vez (descarga ~350 MB y verifica)
python3 nucleo/ea.py iniciar --abrir  # LanguageTool + app en 127.0.0.1
python3 nucleo/ea.py estado
python3 nucleo/ea.py detener
python3 nucleo/prueba_aislamiento.py  # prueba sin red
```

`--usar-sistema` en `preparar.py` aprovecha un Java 17+ ya instalado.

## Paquete portable

```bash
python3 nucleo/empaquetar.py                          # esta plataforma
python3 nucleo/empaquetar.py --plataforma windows-x64 # otra plataforma
```

Plataformas: `windows-x64`, `mac-arm64`, `mac-x64`, `linux-x64`, `linux-arm64`.
Si el paquete se arma desde otro sistema, las librerías de Python se instalan
en el primer inicio **desde los archivos incluidos, sin internet**.
Guía para quien lo usa: [`../LEEME.md`](../LEEME.md).

## Servidor o nube (Docker)

```bash
docker compose -f nucleo/docker/compose.yaml build
docker compose -f nucleo/docker/compose.yaml up -d     # http://127.0.0.1:8765
```

- `nucleo` está solo en una red `internal`: **Docker le impide salir a internet**.
- `puerta` reenvía las conexiones entrantes y publica la app solo en
  `127.0.0.1` del servidor. Para acceder desde otra computadora hace falta un
  acceso propio (túnel SSH, proxy con autenticación), fuera de este alcance.
- Construir la imagen sí usa internet. Con un proxy institucional con
  certificado propio: `--secret id=ca_corporativa,src=certificado.pem`.

## Registros

Por defecto se descartan los registros de LanguageTool y de la app, para no
guardar contenido de los textos. `--registros` los guarda en la carpeta de
datos, solo para diagnóstico.
