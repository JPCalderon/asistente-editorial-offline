# 3. Inventario inicial de comprobaciones APA 7 (verificadas)

## 3.1. Fuente y criterios

- **Fuente de referencia adoptada por la revista (D-037):** **normas-apa.org**, citado en las *Normas y lineamientos para autores*. Se consultaron 41 páginas el 27/11/2026. El sitio **no pertenece a la American Psychological Association**: es un sitio en español de autoría individual, según su propia presentación.
- **Manual de APA:** no se consultó el *Publication Manual*.
- **Tipos de norma** (§6.1):
  - **APA (s/f):** lo que el sitio presenta como norma de APA 7;
  - **ADAP:** adaptación de APA al español, que el sitio atribuye al manual en español;
  - **ESP:** convención del español (RAE);
  - **REV:** norma de *Revista de Ejemplo* (PDF);
  - **REC:** recomendación opcional;
  - **DEC:** requiere una decisión editorial.
- **Inconsistencias de la fuente:** algunos ejemplos del sitio tienen puntuación inconsistente o contradicciones entre páginas (ver §3.5). **Ninguna regla se deriva de un ejemplo aislado**: solo de instrucciones explícitas.
- **Explicaciones:** con palabras propias, sin reproducir el contenido.
- **Niveles** (§6.3): **A** patrón textual · **B** formato o estructura · **C** relación entre elementos · **D** no automatizable con fiabilidad (va a la lista de control).
- **Acción por defecto:** todas las reglas nuevas, **comentario** o **alerta** (§13).

Las URL completas están en `12_FUENTES.md`. Abreviatura usada: `citas/…` = `https://normas-apa.org/citas/…`.

## 3.2. Citas en el texto

| ID propuesto | Comprobación | Tipo | Fuente | Nivel | Riesgo de falso positivo | Método | Prioridad |
|--------------|--------------|------|--------|:-----:|:-----:|--------|:---------:|
| `APA7.CITAS.ET_AL_FORMA` | «et al.» se escribe así: sin punto tras «et» y con punto tras «al». Detecta «et. al.», «et al» y «et.al.» | APA (s/f) | `citas/cuando-incluir-et-al-en-una-cita/` | A | Bajo | Regex en el cuerpo y las notas | **1** |
| `APA7.CITAS.ET_AL_TRES` | Con 3 o más autores, la cita usa «Primer autor et al.» desde la **primera** cita (cambio de la 7.ª edición), salvo ambigüedad | APA (s/f) | `citas/citas-con-mas-de-un-autor/` | A/C | Medio (excepción por ambigüedad) | Detectar «A, B y C (año)» o «(A, B y C, año)». Comentario que menciona la excepción | 2 |
| `APA7.CITAS.Y_NO_AMPERSAND` | En español se usa «y» entre autores, no «&» | ADAP | `citas/como-citar-un-trabajo-de-dos-autores/` | A | Bajo | «&» dentro de una cita parentética o narrativa | **1** |
| `APA7.CITAS.SIN_COMA_ANTES_DE_Y` | Sin coma antes de «y» entre autores | ADAP | ídem | A | Medio | «Apellido, y Apellido» en una cita | 1 |
| `APA7.CITAS.COMA_AUTOR_ANIO` | Coma entre autor y año en la cita parentética: «(Pérez, 2019)» | APA (s/f) | `citas/citas-con-mas-de-un-autor/` y ejemplos | A | Bajo | «(Apellido 2019)» | **1** |
| `APA7.CITAS.PUNTO_Y_COMA_OBRAS` | Varias obras en un paréntesis se separan con punto y coma | APA (s/f) | `citas/dos-trabajos-diferentes-en-la-misma-cita/` | A | Bajo | Dos pares autor-año separados por coma | 1 |
| `APA7.CITAS.ORDEN_OBRAS` | Obras de distintos autores en el mismo paréntesis, en orden alfabético del primer autor | APA (s/f) | ídem | B | Medio | Analizar el paréntesis y comparar el orden | 2 |
| `APA7.CITAS.MISMO_AUTOR_ANIOS` | Mismo autor con varias obras: apellido una vez y años en orden; «en prensa» al final | APA (s/f) | `citas/citas-con-mas-de-un-autor/` | A | Bajo | «(Holguín, 2003, 2001)» | 2 |
| `APA7.CITAS.LOCALIZADOR_TEXTUAL` | Una cita textual debe indicar la página (o el párrafo, o la marca de tiempo) | APA (s/f) + **REV** | `citas/cuando-incluir-numeros-de-pagina-en-citas/`, `citas/citas-textuales-de-materiales-sin-paginacion/`; PDF de la revista | A/B | **Medio**: hay comillas que no son citas | Zona `cita_textual` seguida de (autor, año) sin `p.`, `pp.` ni `párr.` | **1** |
| `APA7.CITAS.FORMA_LOCALIZADOR` | Forma de los localizadores: «p.», «pp.», «párr.». Detecta «pág.», «pag.», «pp» sin punto, «p. 4-5» | APA (s/f) y ejemplos | ídem | A | Bajo | Regex dentro de citas | 1 |
| `APA7.CITAS.LONGITUD_TEXTUAL` | Menos de 40 palabras: entre comillas e integrada. 40 o más: en bloque, sin comillas | APA (s/f) | `citas/citas-con-menos-de-40-palabras/`, `citas/citas-con-mas-de-40-palabras/` | B | Medio | Contar palabras de la zona `cita_textual`; un bloque con comillas | 2 |
| `APA7.CITAS.FORMATO_BLOQUE` | Cita en bloque: sangría izquierda de 1,27 cm, sin comillas, interlineado igual al texto; la referencia va **después** del punto final | APA (s/f) | `citas/citas-con-mas-de-40-palabras/` | B | Medio (depende de la clasificación) | Modelo documental: párrafo clasificado como `cita_bloque` | 3 |
| `APA7.CITAS.SIGLA_GRUPO` | Autor institucional con sigla: nombre completo y sigla la primera vez; después, solo la sigla | APA (s/f) + **REV** (siglas desarrolladas la primera vez) | `citas/como-citar-un-trabajo-de-un-grupo-…/` | C | Medio | Seguir la primera aparición | 3 |
| `APA7.CITAS.SIN_FECHA` | Sin fecha se escribe «s.f.»; detecta «s/f», «S.F.», «n.d.» | ADAP | `referencias/componentes/fecha-de-publicacion/`, `redaccion/abreviaturas-…` | A | Bajo | Regex | 1 |
| `APA7.CITAS.COMUNICACION_PERSONAL` | La comunicación personal se cita solo en el texto y no va en la lista de referencias | APA (s/f) | `referencias/citar-comunicacion-personal/` | C | Bajo | Una cita «comunicación personal» que además figura en la lista | 3 |
| `APA7.CITAS.SUFIJOS_ANIO` | Mismo autor y año: sufijos «a», «b», coherentes con la lista de referencias | APA (s/f) | `citas/citar-obras-de-un-mismo-autor-…/` | C | Bajo | Analizador de citas y referencias | 3 |
| `APA7.CITAS.MISMO_APELLIDO` | Autores principales distintos con el mismo apellido: iniciales en todas las citas | APA (s/f) | `citas/como-citar-autores-con-el-mismo-apellido/` | C | Medio | Analizador | 4 |
| `APA7.CITAS.SECUNDARIA` | Cita secundaria con «como se citó en»; solo la fuente consultada va en la lista | ADAP / APA (s/f) | `redaccion/abreviaturas-…`, `citas/citas-adentro-de-citas/` | C/D | Medio | Que el analizador no exija referencia para la fuente original | 3 |

## 3.3. Lista de referencias

| ID propuesto | Comprobación | Tipo | Fuente | Nivel | Riesgo | Método | Prioridad |
|--------------|--------------|------|--------|:-----:|:-----:|--------|:---------:|
| `APA7.REF.SECCION` | Existe una sección «Referencias» y se reconocen sus entradas | REV | PDF de la revista | B | Bajo | Modelo documental | **1** |
| `APA7.REF.Y_NO_AMPERSAND` | «y» antes del último autor, no «&» | ADAP | `referencias/componentes/autor-editor/` | A | Bajo | Regex en la zona `referencia` | **1** |
| `APA7.REF.SIN_ET_AL` | Hasta 20 autores se listan todos; «et al.» es para las citas, no para la lista | APA (s/f) | `…/autor-editor/`, `citas/citas-con-mas-de-un-autor/` | A | Bajo | «et al.» dentro de una entrada | **1** |
| `APA7.REF.ANIO_ENTRE_PARENTESIS` | Tras los autores, el año (o «s.f.», o «en prensa») entre paréntesis | APA (s/f) | `…/fecha-de-publicacion/` | A/B | Medio (ejemplos inconsistentes en la fuente) | Primer segmento de la entrada | 2 |
| `APA7.REF.DOI_FORMATO` | DOI como `https://doi.org/…`. Detecta `doi:`, `DOI:` y `http://dx.doi.org/` | APA (s/f) | `referencias/dois-y-urls/` | A | Bajo | Regex | **1** |
| `APA7.REF.SIN_PUNTO_TRAS_ENLACE` | Sin punto final después de un DOI o URL | APA (s/f) | ídem | A | Bajo | Regex al final de la entrada | **1** |
| `APA7.REF.RECUPERADO_DE` | No hace falta «Recuperado de» antes de un DOI o URL. Solo «Recuperado el [fecha] de» para obras que cambian con el tiempo | APA (s/f) | `…/dois-y-urls/`, `…/fecha-de-publicacion/` | A + D | Medio | Comentario explicativo, no corrección | 2 |
| `APA7.REF.SIN_CIUDAD` | La 7.ª edición no requiere la ciudad de la editorial | APA (s/f) | `…/fuente-de-publicacion/` | A | **Medio** (títulos con dos puntos) | «Ciudad: Editorial» antes del final | 2 |
| `APA7.REF.ORDEN_ALFABETICO` | Orden alfabético, letra por letra («la ausencia precede a la presencia»); en español se omiten las preposiciones del apellido | APA (s/f) + ADAP | `referencias/orden-de-la-lista-de-referencias/` | C | Medio (partículas, instituciones) | Extraer la clave de orden de cada entrada | 2 |
| `APA7.REF.ORDEN_MISMO_AUTOR` | Mismo autor: por año; «s.f.» primero y «en prensa» al final; autor solo antes que con coautores | APA (s/f) | ídem | C | Bajo | ídem | 3 |
| `APA7.REF.SANGRIA_FRANCESA` | Sangría francesa de 1,27 cm | APA (s/f) + **REV** | `formato/alineacion-y-sangria/`; PDF | B | Bajo | Formato del párrafo `referencia` | **1** |
| `APA7.REF.ABREVIATURAS_ES` | Abreviaturas en español: «ed.», «Ed.», «Eds.», «s.f.», «núm.», «cap.» (no «n.d.», «No.», «chap.») | ADAP | `redaccion/abreviaturas-para-el-estilo-apa-en-espanol/` | A | Bajo | Lista de equivalencias | 1 |
| `APA7.REF.FECHA_ES` | Fechas completas en orden día-mes-año («15 de enero de 2018») | ADAP | `formato/formato-de-las-fechas-para-normas-apa-en-espanol/` | A | Bajo | «(2018, enero 15)» → comentario | 2 |
| `APA7.REF.ELEMENTOS_FALTANTES` | Posible falta de autor, fecha, título o fuente | APA (s/f) | `referencias/referencias-o-citas-sin-la-informacion-completa/` | B/D | **Alto** | Solo alerta, sin sugerencia | 4 |
| `APA7.REF.CURSIVAS_TIPO` | Cursiva en títulos de libros y en el nombre y volumen de revistas; no en títulos de artículos o capítulos | APA (s/f) | `estilo/cursiva/`, `…/titulo/` | B/D | **Alto** (depende del tipo de fuente) | Lista de control; alerta experimental más adelante | D |
| `APA7.REF.DUPLICADAS` | Entradas duplicadas | — (sentido común) | — | C | Bajo | Normalizar y comparar | 3 |

## 3.4. Estilo, números, formato y estructura

| ID propuesto | Comprobación | Tipo | Fuente | Nivel | Observación |
|--------------|--------------|------|--------|:-----:|-------------|
| `APA7.ESTILO.NUMEROS_PALABRAS` | Del cero al nueve en palabras; desde 10, en cifras | APA (s/f) | `estilo/numeros/` | A | **DEC:** choca con convenciones del español (ver K3). Desactivada por defecto |
| `APA7.ESTILO.ORACION_CON_CIFRA` | No empezar una oración con una cifra | APA (s/f) | `estilo/numeros/` | A | Alerta |
| `APA7.ESTILO.CURSIVA_EXTRANJERISMOS` | Cursiva para palabras extranjeras no registradas en el diccionario | APA (s/f) + **REV** | `estilo/cursiva/`; PDF | D (C con diccionario) | Necesita un diccionario de extranjerismos (etapa 2) |
| `APA7.FORMATO.ENCABEZADOS_SIN_NUMERO` | Los encabezados no se numeran ni se marcan con letras | APA (s/f) + **REV** | `formato/titulos-y-subtitulos/`; PDF | B | APA y la revista coinciden |
| `APA7.FORMATO.ENCABEZADOS_NIVELES` | Cinco niveles con formatos definidos | APA (s/f) | `formato/titulos-y-subtitulos/` | B | **Conflicto con la revista (K1)**: prevalece el perfil RE-FORMATO |
| `APA7.FORMATO.ALINEACION_SANGRIA_INTERLINEADO` | Alineación a la izquierda, sangría de 1,27 cm, interlineado doble | APA (s/f) + **REV** | `formato/alineacion-y-sangria/`; PDF | B | Coinciden. Ya existe una verificación (agregada) |
| `APA7.ESTRUCTURA.TABLAS_FIGURAS` | Numeración consecutiva, título y mención en el texto | APA (s/f) + **REV** | `estructura/tablas/`, `estructura/figuras/`; PDF | B/C | «Tabla N» mencionada en el texto y secuencia |
| `APA7.ESTRUCTURA.NOTAS_AUTOMATICAS` | Notas al pie con la función automática de Word | **REV** | PDF | B | Detectar superíndices manuales |
| `APA7.ESTRUCTURA.INTRODUCCION` | APA no titula «Introducción» | APA (s/f) | `formato/titulos-y-subtitulos/` | A | REC. La revista no lo exige: **DEC** |

## 3.5. Conflictos y decisiones editoriales detectados

| # | Tema | Posiciones | Propuesta |
|---|------|-----------|-----------|
| K1 | Formato de encabezados | APA (s/f): 5 niveles, todos en negrita, nivel 1 centrado. **Revista:** título centrado en negrita a 14 pt; nivel 1 a la izquierda en negrita; nivel 2 a la izquierda en cursiva | **Prevalecen las normas de la revista** (perfil RE-FORMATO). Hay que registrarlo como resolución del perfil |
| K2 | Porcentaje | Los ejemplos del sitio escriben «50%». **RAE:** «50 %» con espacio ([DPD](https://www.rae.es/dpd/s%C3%ADmbolo)) | El sitio no da una regla, solo ejemplos. Propuesta: regla RAE en el paquete de la revista |
| K3 | Números en palabras o cifras | APA (s/f): del cero al nueve en palabras. Las convenciones del español difieren y la RAE no fija ese umbral | **DEC.** Desactivada por defecto hasta que la revista defina un criterio |
| K4 | Separador de millares | Los ejemplos del sitio usan «1.000». **RAE:** sin punto; espacio solo desde 5 cifras («10 000») ([RAE](https://www.rae.es/ortograf%C3%ADa/los-n%C3%BAmeros-enteros-y-el-separador-de-millares)) | Regla RAE, con excepción para años y páginas |
| K5 | Autores con el mismo apellido e iniciales | Dos páginas del sitio se contradicen (corchetes con el nombre completo o no) | **DEC.** Sin regla automática |
| K6 | Cursiva de «et al.» | No verificado en la fuente | Sin regla |
| K7 | Ejemplos con puntuación inconsistente en el sitio | — | Las reglas se basan solo en las instrucciones explícitas |

## 3.6. Analizador de citas y referencias (§6.4), diseño

**Entrada:** el modelo documental. Toma las zonas `cuerpo` y `notas` (citas) y la zona `referencia`, con entradas segmentadas por párrafo.

**1. Reconocimiento de citas**, con una gramática de expresiones regulares:
- **Parentéticas:** `(Autor[, Autor] [y Autor] | Autor et al. | Institución [SIGLA], año[letra] | s.f. | en prensa [, localizador])`, separadas por `;`.
- **Narrativas:** `Autor (año[, localizador])`.
- **Variantes:** «como se citó en» y «comunicación personal».
- Los apellidos se normalizan: tildes, mayúsculas, partículas «de», «del», «de la», «van», «von».

**2. Reconocimiento de entradas:** autor o autores (o institución, o título si no hay autor) → año → resto. **No se completa ni se infiere ningún dato faltante.**

**3. Vinculación:** por primer apellido, año y sufijo. Con «et al.», por primer apellido, año y cantidad de autores ≥ 3. Para instituciones se usa un mapa sigla ↔ nombre construido con la primera aparición.

**4. Clasificación del resultado** (pedida en §6.4):
- **Correspondencias encontradas.**
- **Posibles inconsistencias:** año distinto o apellido parecido (distancia de edición ≤ 2).
- **Casos ambiguos:** varias entradas posibles.
- **No identificados:** cita sin referencia o referencia no citada.

**5. Límites declarados:**
- Comprueba la **estructura**, no la **existencia** de la fuente.
- No consulta Crossref, DOI.org ni ninguna base externa.
- Las citas dentro de citas textuales no exigen referencia.
- Las comunicaciones personales no exigen referencia.

**Criterios de aceptación** (corpus sintético):
- en el corpus de prueba, el 100 % de los pares cita ↔ referencia esperados se clasifica como esperado;
- ninguna cita dentro de una zona `cita_textual` genera «sin referencia»;
- los casos ambiguos nunca se reportan como inconsistencia segura.

## 3.7. Lista de control editorial (nivel D)

Va al informe como lista de verificación humana, sin detecciones automáticas:
- exactitud de las citas textuales;
- pertinencia de las fuentes;
- tipo de fuente y su formato completo;
- cursivas según el tipo de referencia;
- fechas de recuperación;
- permisos de reproducción (tablas y figuras de terceros);
- traducciones de citas;
- coherencia entre lo citado y lo afirmado.
