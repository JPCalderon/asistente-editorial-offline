# Análisis: versión de LanguageTool y revisión según APA 7

Fecha: 27/11/2026. Fuentes consultadas en esta fecha, enumeradas al final.

## 1. ¿Hay una versión más nueva de LanguageTool?

**Sí, pero no como paquete descargable.**

| Fuente | Última versión |
|--------|----------------|
| Sitio de descargas (`languagetool.org/download/`) | **6.6** (la que usamos) |
| Repositorio oficial (`languagetool-standalone/CHANGES.md`) | **6.8** (05/05/2026); 6.9 en desarrollo |
| Maven Central (`org.languagetool:languagetool-core`) | **6.8** (también 6.7, del 01/10/2025) |

- `LanguageTool-6.7.zip` y `LanguageTool-6.8.zip` no existen en el sitio de descargas (responden 404). Las versiones nuevas solo se publican como componentes Java en Maven Central.
- Según el registro de cambios, la 6.7 y la 6.8 traen novedades para **catalán y ucraniano**. El español no figura.
- Comparando directamente el módulo de español (`language-es` 6.6 frente a 6.8):
  - 1 regla nueva (`LAMINE_YAMAL`, un nombre propio);
  - unas 375 líneas modificadas en `grammar.xml`;
  - reglas de desambiguación ajustadas;
  - algunos cambios en listas de palabras y en tres clases Java, entre ellas la de signos sin cerrar.

  Son mejoras menores.
- La 6.9 (sin publicar) declara: «Requiere Java 17 hasta 21». Usamos Java 21, que es compatible.

**Recomendación (propuesta, D-035):** quedarse en 6.6 por ahora.
- Actualizar exigiría armar el servidor desde Maven Central en lugar del paquete oficial: más trabajo de mantenimiento y huellas que verificar archivo por archivo.
- Las mejoras para el español son marginales.
- Conviene revisarlo si aparece un paquete 6.8 o posterior, o si una corrección del español resulta necesaria.

## 2. ¿Puede revisarse APA 7?

### 2.1. En LanguageTool

**No hay reglas de APA.** En el catálogo de español solo hay reglas tipográficas que tocan aspectos vecinos:
- `ET_ALII`: «et ál.» → «et al.»;
- `PUNTO_EN_ABREVIATURAS` y `ABREVIATURA_PAGINA`: «pág.», «p.»;
- `ANOS_SIN_PUNTO`: «1.950» → «1950»;
- `ES_UNPAIRED_BRACKETS`: paréntesis y comillas sin cerrar;
- `COMILLAS_TIPOGRAFICAS`.

Ninguna verifica la correspondencia entre citas y referencias ni la forma de la lista de referencias.

LanguageTool permite escribir reglas propias en su formato XML. Eso implicaría modificar o extender los archivos del motor, algo que evitamos (D-008). Además, sus reglas analizan oraciones, no la relación entre el cuerpo y la lista de referencias.

### 2.2. Alternativas evaluadas

| Opción | Qué hace | Local y sin IA | Licencia | Valoración |
|--------|----------|----------------|----------|------------|
| **Comprobaciones propias en nuestro motor** (Python) | Correspondencia citas ↔ referencias, página en citas textuales, orden alfabético, «et al.», DOI, etc. | **Sí**: reglas deterministas | Propia | **Recomendada como primer paso** |
| **CSL `apa.csl` + citeproc-py** | La definición oficial de APA 7 en *Citation Style Language* y un procesador en Python para generar la referencia correcta **a partir de datos estructurados** | Sí | Estilos: CC BY-SA 3.0. citeproc-py 0.12.3: BSD-2-Clause-Views (PyPI) | Útil como segundo paso, para proponer cómo debería verse una referencia. Requiere tener los datos separados (autor, año, título…) |
| **AnyStyle** (Ruby) o **GROBID** (Java) | Separan una referencia escrita en sus campos | Locales, pero usan **aprendizaje automático** (modelos estadísticos, no generativos) | AnyStyle: BSD-2-Clause (RubyGems). GROBID: Apache 2.0 | Posible a futuro. Suman un entorno nuevo (Ruby o un servidor Java) y no son exactos. Hay que decidir si el aprendizaje automático es aceptable |
| **Zotero** | Gestor de referencias de código abierto | Sí (aplicación de escritorio) | Código abierto | Sirve a los autores al escribir, no para revisar un `.docx` ya recibido |
| **Verificar DOI en Crossref** | Comprueba que el DOI exista y coincida | **No**: requiere internet | — | Contradice el funcionamiento sin conexión (D-002). Solo como acción opcional separada |
| **Servicios en línea** (Scribbr, Recite Works, complementos con verificación en la nube) | Revisan citas y referencias | **No**: suben el manuscrito; algunos usan IA | Comerciales | **Descartados** por D-002 y D-015 |

Como advierten las guías universitarias consultadas, **ninguna herramienta aplica APA con exactitud perfecta**. Cualquier resultado es una primera pasada para quien corrige.

### 2.3. Propuesta (D-036, pendiente de aprobación)

Agregar al motor una familia de **comprobaciones APA propias**, deterministas y locales, que se presenten **siempre como comentarios** e integradas en el tablero de reglas:

1. **Citas sin referencia y referencias no citadas.** Detecta citas como «(Pérez, 2019)», «Pérez (2019)», «(Pérez y Gómez, 2020; López et al., 2018)», «(Pérez, 2019, p. 4)», y las compara por apellido y año con la lista de referencias. Es lo que piden expresamente las normas de la revista.
2. **Citas textuales sin número de página.** Un texto entre comillas seguido de «(Autor, año)» sin «p.» o «pp.».
3. **«et al.» desde la primera cita** cuando hay tres o más autores (criterio de APA 7).
4. **Lista de referencias:** orden alfabético; año entre paréntesis después de los autores; DOI con formato `https://doi.org/…`; mismo autor y año con letras «2020a» y «2020b».
5. **Formato de la lista:** sangría francesa de 1,27 cm. Completa la verificación de formato actual.

Fuera de este primer paso quedan:
- la validación completa de cada tipo de referencia (libro, capítulo, artículo, web…);
- las cursivas de los títulos;
- la comprobación con fuentes externas.

Esto podría abordarse después con CSL y citeproc-py.

**Variantes en español:** la revista remite a una adaptación al español (normas-apa.org). Hay diferencias de traducción frente al manual en inglés, por ejemplo «y» o «&» entre autores, o «Recuperado de». Antes de implementar, conviene **confirmar con la usuaria los criterios exactos**, para no atribuir a APA lo que no corresponde.

## Fuentes

- LanguageTool: descargas <https://languagetool.org/download/>; repositorio <https://github.com/languagetool-org/languagetool> (`languagetool-standalone/CHANGES.md`); Maven Central `org.languagetool` (<https://repo1.maven.org/maven2/org/languagetool/>).
- Citation Style Language: repositorio de estilos <https://github.com/citation-style-language/styles>; desarrolladores <https://citationstyles.org/developers/>; licencia de estilos según el paquete CTAN <https://ctan.org/tex-archive/biblio/citation-style-language>.
- citeproc-py: <https://pypi.org/project/citeproc-py/>.
- AnyStyle: <https://github.com/inukshuk/anystyle>, <https://rubygems.org/gems/anystyle>.
- GROBID: <https://github.com/kermitt2/grobid> (licencia Apache 2.0 según el proyecto).
- Guías de herramientas: Walden University <https://academicguides.waldenu.edu/writingcenter/apa/tools>; Scribbr <https://www.scribbr.com/citation-checker/>.
