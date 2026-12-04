# asistente-editorial-offline

Asistente editorial **local y sin conexión** para revisar artículos académicos
en `.docx`. Devuelve una **copia** del artículo con control de cambios y
comentarios de Word, y un informe en el navegador. El original nunca se
modifica.

Está configurado para una revista ficticia, *Revista de Ejemplo*, y se adapta a
cualquier revista editando datos, sin programar.

## Qué problema resuelve

La corrección de estilo de una revista académica repite las mismas
comprobaciones en cada artículo: ortografía y gramática, citas y referencias
en APA 7, normas de la RAE, la hoja de estilo propia y el formato pedido a los
autores. Esta herramienta hace esa primera pasada de forma automática y deja
las decisiones en manos de quien edita:

- **LanguageTool** (software libre, LGPL): ortografía, gramática y tipografía
  del español. Corre sin modificar, como proceso local.
- **APA 7** (adaptación al español): forma de las citas, «et al.»,
  localizadores, citas sin referencia y referencias no citadas, orden de la
  lista, DOI.
- **RAE:** espacio antes de %, prefijos unidos, separador de millares.
- **Formato:** fuente, tamaño, interlineado, sangrías, márgenes, extensión y
  resumen, según el perfil de la revista. Se puede aplicar en una versión nueva.
- **Hoja de estilo de la revista:** reglas propias que se crean desde la
  interfaz, con ejemplos que se prueban antes de guardar.

## Capturas

Todas con documentos **ficticios** generados por código.

| | |
|---|---|
| ![Artículos en revisión](docs/capturas/01_documentos.png) | ![Expediente con versiones](docs/capturas/02_expediente.png) |
| **Documentos:** ingreso desde carpetas locales | **Expediente:** versiones inmutables y revisiones |
| ![Informe de revisión](docs/capturas/03_informe.png) | ![Tablero de reglas](docs/capturas/04_reglas_tablero.png) |
| **Informe:** observaciones por paquete y acción | **Reglas:** se arrastran a «cambio», «comentario», «alerta» o «ignorar» |

Más: [elementos y formato](docs/capturas/05_elementos_y_formato.png) ·
[comparación de versiones](docs/capturas/06_comparacion_de_versiones.png) ·
[nueva regla de la hoja de estilo](docs/capturas/07_nueva_regla.png) ·
[perfil de formato](docs/capturas/08_perfil_de_formato.png).

## Principios

- **Sin conexión:** todo funciona en `127.0.0.1`. Los textos no salen de la
  computadora.
- **Sin inteligencia artificial:** comprobaciones deterministas (LanguageTool,
  reglas y algoritmos convencionales). Sin telemetría.
- **Nada se aplica en silencio:** las reglas nuevas dejan comentarios o
  alertas; solo se aplican como cambio las que la revista decide.
- **Reglas como datos:** los paquetes de reglas y el perfil de formato son
  JSON versionados, no código.

## Instalar y usar

Paquete portable para Windows 10/11 de 64 bits (incluye Python, Java y
LanguageTool; no hace falta instalar nada): ver
[`LEEME.md`](LEEME.md) y [`docs/GUIA_WINDOWS.md`](docs/GUIA_WINDOWS.md).

> El paquete de Windows **no está firmado**: la primera vez, SmartScreen puede
> mostrar un aviso («Más información → Ejecutar de todas formas»).

Desde el código:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest pruebas/ -q
python nucleo/preparar.py              # descarga y verifica los componentes (única vez que usa internet)
python nucleo/ea.py iniciar --abrir    # abre la interfaz en 127.0.0.1
```

## Contribuir reglas

Las reglas viven en `config/paquetes/` (APA7, RAE, FUNDEU) y en la hoja de
estilo editable desde la interfaz. Cada regla lleva su fuente y ejemplos
correctos e incorrectos, que se ejecutan como pruebas. Ver
[`docs/MANTENIMIENTO_REGLAS.md`](docs/MANTENIMIENTO_REGLAS.md).

Para desarrollar: [`CLAUDE.md`](CLAUDE.md) (reglas del proyecto) y
[`docs/TRASPASO.md`](docs/TRASPASO.md) (mapa del código y cómo probar). Solo se
usan documentos **ficticios**, generados por código.

## Licencia

- Código: [MIT](LICENSE).
- Paquetes de reglas, perfiles y demás datos editoriales:
  [CC BY 4.0](LICENSE-DATOS.md).
- Componentes de terceros con sus propias licencias: LanguageTool (LGPL),
  Vue (MIT), fuentes Source Sans 3 y Source Serif 4 (OFL).

## Límites

Es una ayuda: no reemplaza la revisión profesional ni certifica el
cumplimiento de APA 7.

---

## Summary (English)

**asistente-editorial-offline (offline editorial assistant):** an **offline, local** tool that reviews
Spanish-language academic articles in `.docx`. It returns a **copy** with Word
tracked changes and comments, plus a browser report; the original is never
modified. It combines **LanguageTool** (run unmodified as a local process) with
data-driven rule packages for **APA 7**, **RAE** norms, the journal's house
style and its formatting profile. No AI, no network access during review, no
telemetry. Configured for a fictitious journal and adaptable by editing JSON
data. Portable Windows package; Python/FastAPI backend with a bundled Vue UI.
Code under MIT; rule packages and profiles under CC BY 4.0.
