# Aplicación web local

Interfaz en el navegador para ingresar artículos, revisarlos con LanguageTool,
leer el informe y administrar las reglas. Funciona **solo en esta
computadora** (`127.0.0.1`) y sin conexión a internet: Vue y las tipografías
están incluidos en `web/vendor/` (ver `web/vendor/VENDOR.md`).

## Iniciar (desarrollo)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app          # http://127.0.0.1:8765
```

LanguageTool debe estar en marcha en `EA_LT_URL` (por defecto
`http://127.0.0.1:8081`). Sin él se pueden ingresar documentos y editar reglas,
pero no revisar. El arranque conjunto lo resuelve la rama del núcleo.

Variables: ver [`docs/ARQUITECTURA.md`](../docs/ARQUITECTURA.md).

## Secciones

| Sección | Qué permite |
|---------|-------------|
| **Documentos** | Ingresar artículos desde carpetas locales, subiendo archivos o una carpeta completa, o desde `articulos/` del repositorio (solo en desarrollo). |
| **Expediente** | Versiones del artículo (descargar, revisar, subir una nueva, verificar integridad). «Elementos y formato»: clasificación de cada párrafo y formato frente al perfil; aplicar el formato en una versión nueva. «Comparar versiones»: cambios entre dos versiones y patrones candidatos. |
| **Informe** | Observaciones por paquete (LanguageTool, APA 7, RAE, hoja de estilo, formato), filtros, valoración de cada observación, «Agregar excepción», formato y lista de control editorial. |
| **Reglas** | Tablero de arrastrar y soltar con cuatro cajas (cambio, comentario, solo alerta, ignorar) para las reglas de LanguageTool y de los paquetes. Paquetes activos, hoja de estilo (crear, probar, versionar, archivar), candidatas, criterios generales e historial de la política. |
| **Perfiles** | Perfil de formato editable y versionado; diccionario y excepciones; exportar e importar la hoja de estilo y la política. |
| **Evaluación** | Valoraciones por regla (sin texto), evaluación con el corpus sintético e instrucciones para evaluar con artículos reales en la computadora. |
| **Estado** | Componentes, carpetas de datos, paquetes y perfil vigentes. |

El núcleo editorial está en `editorial/` (ver `docs/etapa2/14_ETAPAS_1_A_9.md`
y `docs/MANTENIMIENTO_REGLAS.md`).

## Versionado

- Cada artículo es un **expediente** con versiones `v001`, `v002`, … que nunca se
  sobrescriben (quedan de solo lectura) y registran huella SHA-256, fecha,
  usuario, de qué versión derivan y una nota.
- Cada revisión (`r001`, …) registra qué versión se revisó, con qué política y
  qué versión generó.
- La política de reglas también se versiona (`p001`, `p002`, …).
- «Verificar integridad» recalcula las huellas y detecta alteraciones.

## Pruebas

```bash
.venv/bin/python -m pytest pruebas/ -q                        # API y motor
LT_HOME=/ruta/LanguageTool-6.6 pruebas/e2e/ejecutar.sh       # navegador, sin red
```
