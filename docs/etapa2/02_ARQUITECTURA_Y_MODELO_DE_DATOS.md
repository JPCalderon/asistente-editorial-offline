# 2. Arquitectura modular y modelo de datos

> Propuesta del agente, **pendiente de aprobación**. No se modificó código.

## 2.1. Evaluación de la arquitectura propuesta (Etapa2 §4)

Los siete módulos propuestos mezclan dos cosas distintas:
- **contenidos normativos**: APA, RAE y Fundéu, hoja de estilo, normas de formato;
- **capacidades del programa**: analizar el documento, aplicar reglas, comparar versiones, evaluar.

Si cada normativa fuera un módulo de código, incorporar Chicago o Vancouver obligaría a programar. Eso contradice el principio de §4: «no debería requerir modificar sustancialmente el núcleo».

**Ajuste propuesto:**
1. Un **núcleo común** con cinco piezas:
   - modelo documental;
   - motor de comprobaciones;
   - política;
   - salidas;
   - gestión documental, que ya existe.
2. Las normativas son **paquetes de reglas** (datos) que el motor ejecuta: LT-ES, APA7, RAE, FUNDEU, RE-ESTILO, RE-FORMATO.
3. Las comprobaciones que no se expresan con patrones son **funciones registradas en el núcleo**, por ejemplo la correspondencia entre citas y referencias o la verificación de formato. Un paquete puede *usarlas* por su identificador, pero nunca trae código propio.
4. La **comparación de versiones** y la **evaluación de calidad** son herramientas que usan el mismo modelo documental y el mismo formato de observaciones.

**Pieza nueva y central: el modelo documental.** Hoy cada función lee el `.docx` por su cuenta. APA (citas y referencias), formato (tipos de párrafo) y zonas protegidas necesitan la misma clasificación de elementos. Conviene construirla una sola vez, en la **etapa 1**.

```mermaid
flowchart TB
  subgraph NUCLEO["Núcleo común (código)"]
    DM["Modelo documental<br/>párrafos, runs, estilos resueltos,<br/>tipo de elemento, zonas protegidas"]
    ME["Motor de comprobaciones<br/>ejecuta reglas de cualquier paquete"]
    FN["Funciones registradas<br/>citas↔referencias, formato,<br/>estructura, LanguageTool"]
    CF["Conflictos y duplicados"]
    PO["Política de resolución<br/>cambio · comentario · alerta · ignorar"]
    SA["Salidas<br/>.docx con cambios y comentarios,<br/>informes detallados y agregados"]
    GD["Gestión documental<br/>expedientes, versiones, huellas"]
  end
  subgraph DATOS["Configuración (datos, sin código)"]
    PK["Paquetes: LT-ES, APA7, RAE,<br/>FUNDEU, RE-ESTILO, RE-FORMATO"]
    DI["Diccionarios y excepciones"]
    PF["Perfiles de formato"]
    PE["Perfil editorial<br/>(combina todo lo anterior)"]
  end
  subgraph HERR["Herramientas"]
    CV["Comparación de versiones<br/>→ reglas candidatas"]
    EV["Evaluación de calidad<br/>corpus, indicadores"]
  end
  LT["LanguageTool 6.6<br/>(proceso aislado, 127.0.0.1)"]
  GD --> DM --> ME
  PE --> ME
  PK --> ME
  DI --> ME
  PF --> FN
  ME --> FN
  FN <--> LT
  ME --> CF --> PO --> SA --> GD
  DM --> CV --> PK
  SA --> EV
```

Diagrama en SVG: [`diagramas/arquitectura_modular.svg`](diagramas/arquitectura_modular.svg).

**Se mantiene:**
- LanguageTool como **proceso aislado y sin modificar**. Su paquete «LT-ES» es solo un *adaptador*: traduce sus observaciones al formato común.
- El funcionamiento en `127.0.0.1` y sin red.

## 2.2. Flujo de una revisión con paquetes

1. **Selección.** Se elige un expediente y versión, y un **perfil editorial**. El perfil fija paquetes con sus versiones, la política, los diccionarios, las excepciones y el perfil de formato.
2. **Modelo documental.** Se clasifican los párrafos (título, encabezados, cuerpo, cita en bloque, referencia, nota, tabla, epígrafe), cada uno con su grado de certeza. Se detectan las **zonas protegidas**.
3. **Comprobaciones.** El motor ejecuta las reglas activas de cada paquete en las zonas donde aplican. LanguageTool recibe el texto como hasta ahora.
4. **Filtrado.** Se aplican las excepciones, siempre explícitas por regla o grupo de reglas.
5. **Duplicados y conflictos.** Se agrupan las observaciones sobre el mismo fragmento y se marcan los conflictos (sugerencias incompatibles, normas en desacuerdo). **No se resuelven en silencio.**
6. **Política.** Decide la acción de cada observación (cambio, comentario, alerta o ignorar). Una observación en conflicto o con clasificación incierta **nunca** es «cambio».
7. **Salidas.** Se generan la copia `.docx`, el informe detallado (con fragmentos) y el informe agregado (sin texto). Se registran el perfil y las versiones usadas.

## 2.3. Modelo de datos

Todo en **JSON validado con JSON Schema** (formato interoperable). Los paquetes incluidos con el programa son de solo lectura. Las copias y modificaciones de la usuaria viven en la carpeta de datos, así que una actualización del programa no las pisa.

```mermaid
erDiagram
  PERFIL_EDITORIAL ||--o{ PAQUETE_ACTIVO : incluye
  PERFIL_EDITORIAL ||--|| POLITICA : usa
  PERFIL_EDITORIAL ||--o| PERFIL_FORMATO : usa
  PERFIL_EDITORIAL ||--o{ DICCIONARIO : usa
  PERFIL_EDITORIAL ||--o{ RESOLUCION_CONFLICTO : define
  PAQUETE ||--o{ REGLA : contiene
  PAQUETE ||--o{ DICCIONARIO : puede_traer
  REGLA ||--o{ EJEMPLO : prueba
  REGLA ||--o{ EXCEPCION : admite
  REGLA ||--o{ VERSION_REGLA : historial
  REVISION ||--|| PERFIL_EDITORIAL : registra_version
  REVISION ||--o{ OBSERVACION : produce
  OBSERVACION }o--|| REGLA : generada_por
  OBSERVACION ||--o| RETROALIMENTACION : recibe
```

### Regla

| Campo | Ejemplo / valores | Obligatorio |
|-------|-------------------|:-:|
| `id` | `APA7.CITAS.ET_AL_PUNTO` (estable: paquete.grupo.nombre) | Sí |
| `nombre`, `descripcion`, `explicacion` | texto propio | Sí / Sí / No |
| `clase` | `error_normativo` · `sugerencia_estilo` · `preferencia_editorial` · `alerta_interpretacion` (§3.3) | Sí |
| `fuente` | `{titulo, url, edicion, seccion, fecha_verificacion, tipo: APA·RAE·FUNDEU·REVISTA·ADAPTACION}` | Sí para las normativas |
| `categoria`, `subcategoria` | `citas` / `et_al` | Sí / No |
| `deteccion` | Ver tipos abajo | Sí |
| `sugerencia` | literal o plantilla (`$1`) | No |
| `excepciones` | Referencias a diccionarios o listas propias | No |
| `zonas` | `{aplica: [cuerpo, notas], excluye: [cita_textual, referencia]}` | Sí (con valores por defecto) |
| `riesgo` | `bajo` · `medio` · `alto` (riesgo de falso positivo o de cambiar el sentido) | Sí |
| `accion_predeterminada` | `comentario` · `alerta` (las reglas nuevas nunca empiezan como `cambio`, §13) | Sí |
| `ejemplos` | `{incorrectos: [...], correctos: [...]}`: se ejecutan como pruebas | Sí para las reglas de patrones |
| `estado_implementacion` | `borrador` · `implementada` · `archivada` | Sí |
| `estado_validacion` | `sin_validar` · `validada_pruebas` · `validada_editorial` | Sí |
| `version` y `historial` | Cada guardado crea una versión, como las políticas | Automático |

### Tipos de detección (`deteccion.tipo`)

| Tipo | Para quién | Parámetros | Código |
|------|------------|------------|--------|
| `palabra` | Formulario simple | forma, variantes, palabra completa, mayúsculas | No: lo interpreta el motor |
| `regex` | Opción avanzada | patrón, banderas, grupos | No (con protección contra patrones costosos) |
| `lt` | Reglas de LanguageTool | `rule_id` | No: adaptador |
| `formato` | Perfiles de formato | elemento, propiedad, valor esperado, tolerancia | Función registrada `formato.*` |
| `estructura` | Documento | p. ej. «existe sección Referencias» | Función registrada `estructura.*` |
| `relacion` | Elementos vinculados | p. ej. citas ↔ referencias | Función registrada `relacion.*` |
| `funcion` | Comprobaciones complejas | identificador de función y parámetros | Función registrada en el núcleo; **nunca código del paquete** |

### Paquete, perfil, diccionario, excepción y zona

- **Paquete:**
  - `id`, `nombre`, `version` (semver), `descripcion`, `fuentes`, `licencia`, `reglas[]`, `diccionarios[]`;
  - `compatible_con` (versión de la app), `depende_de`;
  - `huella` (SHA-256 del contenido, para detectar modificaciones).
- **Perfil editorial:** `id`, `nombre`, `paquetes[{id, version, activo}]`, `politica`, `perfil_formato`, `diccionarios[]`, `excepciones[]`, `resoluciones_conflicto[]`. Por ejemplo: «para porcentajes, RE-ESTILO prevalece sobre APA7: 25 %».
- **Diccionario:**
  - `id`, `tipo`: `nombres_propios` · `apellidos` · `toponimos` · `siglas` · `terminologia` · `extranjerismos_admitidos` · `variantes_regionales` · `no_alertar`;
  - `entradas[{forma, variantes, nota}]`;
  - `alcance`: `general` · `perfil` · `disciplina` · `articulo`.
- **Excepción:** `id`, `alcance`, `reglas[]` (**lista explícita**; no existe «todas»), `forma` o `patron`, `motivo`, `autor`, `fecha`.
- **Zona protegida:**
  - `tipo`: `cita_textual` · `cita_bloque` · `referencia` · `url` · `correo` · `campo` · `codigo` · `formula`;
  - `origen`: `automatico` · `manual`;
  - `certeza`;
  - `protecciones`, por tipo de comprobación. Por ejemplo, `{contenido: "bloqueado", formato: "permitido"}` (§8.3).
- **Observación:** `regla_id`, `paquete@version`, `ubicacion{seccion, parrafo, desplazamiento}`, `fragmento`, `mensaje`, `sugerencia`, `clase`, `accion`, `motivo`, `zona`, `conflictos[]`, `certeza_clasificacion`.
- **Revisión:** versión del documento, perfil y versiones de los paquetes, política (`pNNN`), versión de LanguageTool, fecha, usuario y elementos no analizados (§3.4).

## 2.4. Seguridad de los paquetes (§12.1)

- Un paquete es **solo datos**. El esquema no admite código; `funcion` solo referencia identificadores registrados en el núcleo.
- **Validación al importar:**
  - esquema;
  - tamaño máximo;
  - identificadores únicos;
  - ejemplos ejecutados como pruebas;
  - expresiones regulares probadas con límite de tiempo y longitud. Es una defensa contra patrones de costo exponencial. La alternativa es la librería **RE2**, que garantiza tiempo lineal: es una dependencia con ruedas precompiladas, a evaluar.
- **Antes de incorporar:** se muestra un resumen (qué reglas agrega, cambia o reemplaza) y un **diff** contra la versión anterior.

## 2.5. Compatibilidad con lo existente

- La política actual (`config/politicas.json`) se migra al formato nuevo **sin perder el historial**: `p001…pNNN` se conservan y la migración se registra como versión nueva.
- Las 579 reglas de LanguageTool pasan a ser el paquete **LT-ES** con sus acciones actuales.
- Los expedientes y versiones no cambian.
