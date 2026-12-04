# Registro de decisiones

Cada entrada dice qué se decidió, por qué y quién lo decidió (persona usuaria,
agente o propuesta pendiente). Las entradas no se reescriben: se agregan
nuevas o erratas.

## D-001 · Proyecto derivado; se publica sin historial (2026-12-04)

- **Qué:** este repositorio parte del estado actual de un proyecto privado
  anterior, copiado con `git archive` **sin historial, ramas ni datos**. Se
  quitó todo lo que identificaba el caso real (normas, imagen y nombre de la
  revista, informes, pedidos originales, resultados de pruebas con artículos
  reales, registro de decisiones) y se reemplazó por material ficticio:
  - nombre del proyecto: *Revista de Ejemplo*;
  - prefijo de los paquetes propios: `RE-` (`RE-ESTILO`, `RE-FORMATO`);
  - perfil de formato `config/perfiles_formato/re.json`, derivado de las
    normas inventadas de [`plantilla/NORMAS_FICTICIAS_PLANTILLA.md`](plantilla/NORMAS_FICTICIAS_PLANTILLA.md).
- **Por qué:** el historial del proyecto original contiene material
  confidencial; la funcionalidad, no.
- **Referencias históricas:** algunos documentos (`etapa2/`, guías) citan
  decisiones D-0NN del registro original, que no se publica. Se dejan como
  contexto; las decisiones nuevas de este repositorio empiezan en D-002.
- **Quién:** persona usuaria (pidió seguir la guía de réplica, opción rápida);
  ejecutado por el agente.

## D-002 · Fijar `opentelemetry-api` en `requirements.txt` (2026-12-04)

- **Qué:** se fija `opentelemetry-api==1.45.2`, la misma versión de
  `nucleo/requirements.lock`.
- **Por qué:** sin fijarla, pip instala 1.46.0, que rompe `fastapi==0.165.0`
  (`get_logger()` recibe argumentos que ya no acepta) y hace fallar 23 pruebas.
- **Quién:** agente.

## D-003 · Licencias (2026-12-04)

- **Qué:** el código se publica bajo **MIT** ([`../LICENSE`](../LICENSE)); los
  paquetes de reglas, perfiles, diccionarios, corpus, política por defecto y
  materiales de `plantilla/`, bajo **CC BY 4.0**
  ([`../LICENSE-DATOS.md`](../LICENSE-DATOS.md)). Los componentes de terceros
  conservan sus licencias (LanguageTool LGPL, Vue MIT, fuentes OFL).
- **Titular en `LICENSE`:** «Autores de asistente-editorial-offline», para
  no publicar datos personales; se puede cambiar por un nombre antes de subir.
- **Quién:** persona usuaria.

## D-004 · Entrega como repositorio local (2026-12-04)

- **Qué:** el resultado es un repositorio git local con **un solo commit**
  («Primera versión pública»), sin remoto configurado. La creación del
  repositorio en GitHub y el `push` los hace la persona usuaria después.
- **Quién:** persona usuaria.

## D-005 · Capturas con documentos ficticios (2026-12-04)

- **Qué:** las capturas de `capturas/` se generaron con el recorrido
  `pruebas/e2e/recorrido.js` y con `pruebas/e2e/capturas_readme.js`, sobre
  artículos generados por `pruebas/sinteticos/generar_articulo.py` y una
  carpeta de datos temporal. Se dejaron afuera las vistas que solo muestran
  rutas del sistema («Estado», «Agregar carpeta»). Las rutas visibles son de
  una carpeta temporal, sin nombre de usuario.
- **Quién:** persona usuaria (pidió las capturas); selección del agente.

## D-006 · Nombre del repositorio: `asistente-editorial-offline` (2026-12-04)

- **Qué:** el repositorio y la carpeta local se llaman `asistente-editorial-offline`
  (antes, provisoriamente, `asistente-editorial-plantilla`). La carpeta
  `docs/plantilla/` conserva su nombre: contiene los materiales ficticios.
- **Por qué:** destaca lo que distingue a la herramienta (funciona sin conexión)
  y evita el nombre genérico `editorial-assistant`, que ya existe en GitHub.
- **Descartado por ahora:** revisar en otros idiomas además del español. Es
  factible (LanguageTool 6.6 incluye unos 30 idiomas), pero exige separar
  catálogos y políticas por idioma y escribir paquetes propios para cada uno.
- **Quién:** persona usuaria.

## D-007 · Titular de la licencia y primera versión (2026-12-04)

- **Qué:** el titular de `LICENSE` pasa a ser Juan Pablo Calderon <juan.pablo.calderon0@gmail.com>, en lugar de
  «Autores de asistente-editorial-offline» (D-003). Se publica la versión
  **v0.1.0** en Releases con el flujo «Paquetes».
- **Quién:** persona usuaria.
