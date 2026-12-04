# Traspaso: estado del proyecto y próximos pasos

Escrito el 2026-12-04, al preparar la primera versión pública. Sirve para que otra persona
u otro agente retome el trabajo. Las reglas que no se negocian están en
[`../CLAUDE.md`](../CLAUDE.md).

## 1. Qué es y en qué estado está

Asistente editorial **local y sin conexión** para revistas académicas,
configurado para una revista ficticia, *Revista de Ejemplo*. Revisa artículos
`.docx` y devuelve una **copia** con:

- control de cambios (solo para las reglas que la revista decide aplicar
  directamente);
- comentarios de Word;
- un informe en el navegador.

El original nunca se modifica, y cada artículo se guarda como expediente con
versiones inmutables (`v001`, `v002`…).

| Componente | Qué hace |
|------------|----------|
| **LanguageTool 6.6** | Ortografía y gramática. Proceso aparte, en `127.0.0.1`, sin modificar |
| **Paquetes de reglas propios** (`config/paquetes/`) | APA7 (28 reglas), RAE (3), FUNDEU (4, apagadas) |
| **RE-FORMATO** | Derivado del perfil de formato (normas ficticias de `docs/plantilla/`) |
| **RE-ESTILO** | Hoja de estilo editable desde la interfaz, sin programar |
| **App web local** | FastAPI con Vue 3 incluido; sin recursos de internet |
| **Paquete portable para Windows** | Python, Java y LanguageTool incluidos; se arma en GitHub Actions |

El código corresponde a la funcionalidad de una versión 0.3.0 de un proyecto
privado anterior, copiada **sin historial** (D-001). Lo hecho y lo pendiente,
etapa por etapa, está en [`etapa2/14_ETAPAS_1_A_9.md`](etapa2/14_ETAPAS_1_A_9.md).

## 2. Documentos para leer primero

1. [`PLAN.md`](PLAN.md) y [`DECISIONES.md`](DECISIONES.md).
2. [`etapa2/14_ETAPAS_1_A_9.md`](etapa2/14_ETAPAS_1_A_9.md): qué hay y qué falta.
3. [`etapa2/02_ARQUITECTURA_Y_MODELO_DE_DATOS.md`](etapa2/02_ARQUITECTURA_Y_MODELO_DE_DATOS.md): el diseño que guía el código.
4. [`etapa2/03_APA7_INVENTARIO.md`](etapa2/03_APA7_INVENTARIO.md): el inventario APA, con las reglas pendientes.
5. [`MANTENIMIENTO_REGLAS.md`](MANTENIMIENTO_REGLAS.md): cómo se agregan reglas.

> Los documentos de `etapa2/` y algunas guías citan decisiones de la forma
> D-0NN que pertenecen al registro del proyecto original, que no se publica.
> Se conservan como contexto histórico (D-001).

## 3. Mapa del código

```
app/
  api.py            rutas HTTP (orden importa: ver §6)
  servicio.py       operaciones: revisar, formato, comparar, retro, evaluación, importar
  almacen.py        expedientes, políticas (pNNN) y Versionado genérico (perfiles fNNN)
  fuentes.py        carpetas locales de ingreso; aviso de carpetas en la nube
  catalogo.py       catálogo de LanguageTool y política por defecto (python -m app.catalogo --politica)
  editorial/        NÚCLEO de la etapa 2
    modelo.py       modelo documental: clasificación, formato resuelto, zonas
    reglas.py       esquema y validación de reglas (palabra, regex, función)
    funciones.py    funciones registradas (citas↔referencias, prefijos, millares…)
    paquetes.py     paquetes incluidos, RE-ESTILO versionado, diccionario/excepciones
    motor.py        combina LT + paquetes: zonas, excepciones, duplicados, política
    formato.py      perfil de formato: verificar, aplicar en copia, paquete RE-FORMATO
    comparar.py     comparación de versiones y reglas candidatas
    evaluar.py      corpus etiquetado y pares reales (CLI; informes solo con conteos)
  web/              interfaz (app.js sin compilación; vendor/ con Vue y fuentes)
prototipo/revisar_docx.py   revisor: consulta a LT, escribe cambios/comentarios en la copia
                            (recibe el motor por parámetro; sin motor = modo anterior)
config/             politicas.json, catalogo_lt_es.json, paquetes/, diccionarios/,
                    perfiles_formato/re.json, corpus/casos.json
nucleo/             componentes.json (versiones y huellas), preparar.py, ea.py (lanzador),
                    empaquetar.py, prueba_aislamiento.py, desarrollo.bat, lanzadores/
pruebas/            test_revisar.py, test_app.py, test_nucleo.py, test_editorial.py, e2e/
.github/workflows/paquetes.yml   pruebas + paquete Windows; publica Releases a pedido
```

**Datos de la persona usuaria:** en `%APPDATA%\AsistenteEditorial`, o en
`%APPDATA%\AsistenteEditorial-desarrollo` si se usa la copia del repositorio.
Nunca van en el repositorio (`datos/` está en `.gitignore`).

## 4. Cómo probar

| Qué | Cómo |
|-----|------|
| Pruebas rápidas | `.venv/bin/python -m pytest pruebas/ -q` |
| Con LanguageTool real y **sin red** (Linux) | Descargar componentes con `python nucleo/preparar.py`, y luego `LT_HOME=…/LanguageTool-6.6 prototipo/ejecutar_aislado.sh --pruebas` |
| Recorrido en el navegador (Playwright, sin red) | `LT_HOME=… pruebas/e2e/ejecutar.sh CARPETA_CAPTURAS`: debe cumplir 15 de 15 controles y no hacer peticiones fuera de `127.0.0.1` |
| Ejemplos de cada regla | Corren dentro de `test_editorial.py` (`test_todas_las_reglas_incluidas_pasan_sus_ejemplos`) |
| Corpus etiquetado | `python -m app.editorial.evaluar corpus`. Hoy: 7 casos, precisión y cobertura de 1,0 (optimista: se armó junto con las reglas) |
| Windows | GitHub Actions arma el paquete solo al publicar o con ejecución manual; en cada PR corren las pruebas en Linux |

Al preparar la primera versión pública (2026-12-04): sin LanguageTool, 75 pasan y 5 se omiten; con LanguageTool real (`python nucleo/ea.py iniciar`), 80 de 80. En macOS el recorrido e2e se corre sin `ejecutar_aislado.sh` (que usa `unshare`, solo Linux): iniciar con `EA_DATOS` y `EA_ARTICULOS` apuntando a carpetas temporales y ejecutar `recorrido.js` directamente.

## 5. Flujo de trabajo con git y GitHub

- Se trabaja en una rama, se abre un PR hacia `main` y se fusiona con
  **squash** cuando las pruebas están en verde, **solo con autorización**.
- En cada PR corren solo las pruebas en Linux; los cambios que solo tocan
  documentación no ejecutan nada.
- **Publicar una versión:** ejecutar el flujo «Paquetes» a mano
  (`workflow_dispatch`) con `version=vX.Y.Z`. GitHub crea la etiqueta y la
  Release. Requiere autorización. Los artifacts se guardan 1 día.
- Commits y PR en español. El PR debe explicar qué se probó.

## 6. Trampas conocidas

- **Orden de rutas en `api.py`:** `GET /api/expedientes/{id}/revisiones/{n}/{tipo}` captura cualquier sufijo. Por eso la retroalimentación vive en `/api/expedientes/{id}/retro/{n}`.
- **Sugerencias de reglas regex:** pueden estar en `deteccion.sugerencia`, en cada patrón de `deteccion.patrones[]` o en `regla.sugerencia`. `reglas.compilar` contempla los tres; hay una prueba que lo controla.
- **Protección de regex** (`reglas.validar_regex`): rechaza cuantificadores anidados, incluido `(…{3})+`. Para casos así se usa una función registrada, como `rae.millares`.
- **IDs:** las reglas de LanguageTool no tienen punto; las de los paquetes sí (`APA7.CITAS.X`). `Politica.reglas_activadas` filtra por el punto para no mandarle a LanguageTool las reglas propias.
- **Acciones:** `cambio`, `comentario`, `alerta` (solo en el informe, no en Word), `ignorar` y `omitida` (resultado). Una regla nueva nunca empieza como «cambio».
- **«et al.»:** los falsos positivos de LanguageTool se evitan con el diccionario general (`config/diccionarios/general.json`), que solo afecta a `MORFOLOGIK_RULE_ES` y `UPPERCASE_SENTENCE_START`.
- **Citas narrativas:** «Según Pérez (2019)» puede capturarse como apellido compuesto. Se prueban candidatos (`Cita.candidatos`).
- **Numeración de párrafos:** `parrafos_con_tabla` y `revisar_docx.parrafos_en_orden` deben recorrer igual (cuerpo y tablas, contando los vacíos). El modelo y el informe usan el mismo número `n`.
- **Formato:** se aplica como formato directo, con `python-docx` de alto nivel para respetar el orden del XML. Se quitan `asciiTheme` y `hAnsiTheme` porque si no Word ignora la fuente. Después se verifica que el texto y las marcas no hayan cambiado.
- **`.bat`:** deben tener finales de línea CRLF y texto ASCII, sin tildes.
- **Interfaz:** `app.js` es un archivo grande sin compilación. Verificar la sintaxis con `node -e "new Function(require('fs').readFileSync('app/web/app.js','utf8'))"` y correr el recorrido e2e. Cuidado con los espacios en las plantillas: el e2e compara textos exactos.
- **El paquete** incluye `app/`, `prototipo/`, `config/`, `nucleo/` y algunos documentos (`INCLUIR` en `nucleo/empaquetar.py`). Si se agrega un archivo de datos fuera de esas carpetas, no viaja en el paquete.
- **Componentes** (Python, Java y LanguageTool): no están en el repositorio. Se fijan en `nucleo/componentes.json` con su huella SHA-256. Si cambian, hay que bajar el paquete completo.


## 7. Próximos pasos sugeridos

1. Mantener actualizadas las capturas de `capturas/` cuando cambie la interfaz
   (`recorrido.js` y `capturas_readme.js`, siempre con documentos ficticios).
2. **Evaluación con pares reales:** quien use la herramienta puede correr
   `python -m app.editorial.evaluar pares` en su PC con pares
   original/corregido; el JSON resultante tiene solo conteos.
3. **Fundéu:** que una persona verifique las 4 reglas y otras que quiera
   sumar; después, activarlas o corregirlas.
4. **Lo que falta del plan**, según `etapa2/14_ETAPAS_1_A_9.md`:
   - notas al pie (no se leen todavía);
   - aplicar formato por estilos de Word;
   - reglas APA restantes: longitud de citas, formato de la cita en bloque, siglas, mismo apellido;
   - marcado manual de zonas;
   - preferencias configurables (décadas, comillas);
   - leer de la copia de Word qué cambios se aceptaron;
   - exportar e importar el perfil de formato.
