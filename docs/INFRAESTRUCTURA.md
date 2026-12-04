# Infraestructura: núcleo cerrado y sin conexión

Responde a la decisión [D-002](DECISIONES.md): el núcleo debe revisar
documentos **dentro del sistema donde se ejecuta y sin internet**.

---

## 1. Qué significa «núcleo cerrado»

Se distinguen dos momentos:

| Momento | ¿Red? | Qué pasa |
|---------|-------|----------|
| **Instalación / actualización** | Sí, una vez | Se descargan componentes con versión fijada y se verifican |
| **Operación (revisión)** | **No** | Todo ocurre dentro del sistema; ningún componente abre conexiones hacia afuera |

Durante la operación, la única comunicación permitida es **interna al
sistema** (`127.0.0.1`): navegador ↔ aplicación ↔ LanguageTool.

En la nube hay un matiz: el usuario tiene que llegar desde su navegador al
servidor (conexión **entrante**). Lo que se prohíbe es la conexión **saliente**
del núcleo hacia internet. Además, en ese caso el documento sí viaja desde la
PC del usuario hasta ese servidor: es una decisión de dónde se aloja, no un
envío a terceros.

## 2. ¿Hay que descargar e instalar LanguageTool?

**Sí: hay que descargarlo una vez. No hay que «instalarlo» en el sentido
clásico.** LanguageTool no es un servicio que se consulta: es un programa Java
que se descomprime y se ejecuta.

| Dato | Valor (verificado el 2026-11-26) |
|------|----------------------------------|
| Paquete | `LanguageTool-6.6.zip` (versión estable, 2025-03-27) |
| Origen | `https://languagetool.org/download/` (oficial) |
| Tamaño | 252 MB comprimido · 392 MB descomprimido (incluye ~30 idiomas) |
| Licencia | LGPL 2.1 (se puede distribuir sin modificar, con sus licencias) |
| Requisito | **Java 17 o superior** |
| SHA-256 medido | `53600506b399bb5ffe1e4c8dec794fd378212f14aaf38ccef9b6f89314d11631` |
| Memoria en uso | ~620 MB de RAM con el servidor activo |

Observaciones:
- No encontré una suma de verificación oficial publicada junto al zip
  (`.sha256` da 404). Registramos el hash medido y fijamos esa versión.
  Alternativa con verificación formal: armar el motor desde **Maven Central**
  (`org.languagetool:language-es`), que publica sumas y firmas por archivo.
- Componentes **opcionales** que no hacen falta para empezar: n-gramas de
  español (varios GB, mejoran algunas detecciones) y fastText (detección de
  idioma; no lo necesitamos porque indicamos `language=es`).
- **No usar** la API pública, la app comercial de escritorio ni
  `language_tool_python` en modo automático (descarga por su cuenta).

## 3. Prueba realizada en este entorno

**Dónde:** contenedor Linux en la nube (Python 3.13, Java 21). No es la
computadora del usuario.

**Cómo:** se ejecutó el servidor de LanguageTool dentro de un espacio de red
aislado (`unshare -n`), donde solo existe la interfaz interna. Se comprobó
primero que no había salida a internet (`Network is unreachable`).

**Resultado:** el servidor arrancó y revisó un texto ficticio **sin red**.

Texto de prueba:
> En la decada de los 90's , el 45 % de los encuestados dijo que haber
> problemas. Ellos  tenia razon sobre el enfoque socio-ecológico.

| Detectado | Regla de LanguageTool | Sugerencia |
|-----------|----------------------|------------|
| «decada» | `MORFOLOGIK_RULE_ES` | década |
| «90's» | `DECADAS_1920` | 90 |
| « ,» | `COMMA_PARENTHESIS_WHITESPACE` | , |
| doble espacio | `WHITESPACE_RULE` | espacio simple |
| «tenia» | `TENIA` | tenía |
| «razon» | `MORFOLOGIK_RULE_ES` | razón |

**No detectado** (esperable y útil para planificar):
- «socio-ecológico» → necesita una **regla editorial propia**.
- «dijo que haber» → error gramatical que el núcleo no cubre.
- «45 %» no se marcó; es correcto: la *Ortografía* de la RAE (2010)
  recomienda separar el número del signo `%`. Lo verificaremos antes de
  convertirlo en regla.

**También se comprobó:** sin opciones extra, el servidor escucha solo en
`127.0.0.1` (no es accesible desde otras máquinas).

Pendiente de verificar con más profundidad: que LanguageTool no intente
conexiones salientes en ningún escenario (p. ej., al iniciar o con ciertas
opciones). En la prueba no hacía falta red para funcionar; lo vamos a
convertir en una **prueba automática de aislamiento** que se repita en cada
cambio.

## 4. Componentes del núcleo cerrado

```
Sistema anfitrión (PC o servidor) ─ sin salida a internet durante la revisión
│
├── Entorno Java 17+ (portátil, incluido en el paquete)
│   └── LanguageTool 6.6 ── escucha en 127.0.0.1:<puerto>
├── Entorno Python (portátil, incluido en el paquete)
│   └── Aplicación: lector .docx, reglas propias, formato, informes, interfaz web
│       └── escucha en 127.0.0.1:<puerto> ← el navegador se conecta acá
└── Carpeta de datos del usuario (reglas, perfiles, configuraciones, resultados)
```

Nada de esto requiere instalar programas en el sistema operativo: todo vive en
una carpeta propia. Por eso es independiente de la versión de Windows y
funciona igual en macOS y Linux.

## 5. Opciones de distribución autoinstalable

| Opción | Cómo se usa | A favor | En contra |
|--------|-------------|---------|-----------|
| **A. Paquete portable** | Se descarga un zip por sistema operativo y se ejecuta `iniciar` | No requiere nada previo ni permisos de administrador; liviano de usar | Un paquete por SO (~350 MB); el aislamiento de red depende de la configuración de la app, no del SO |
| **B. Contenedor (Docker/Podman)** | `docker run` de una imagen | Idéntico en todos los SO y en la nube; el aislamiento de red **lo impone el sistema** (red interna sin salida) | Requiere tener Docker instalado; más pesado para un uso sencillo en PC |
| **C. Script instalador** | Un script descarga Java, Python y LanguageTool | Fácil de mantener al principio | Necesita internet al instalar; depende más del sistema |

**Recomendación:** un único núcleo con dos envoltorios:
- **A para computadoras** (uso cotidiano, doble clic). Los paquetes se generan
  automáticamente para Windows, macOS y Linux.
- **B para servidores o nube**, con red sin salida impuesta por el contenedor.
- **C solo como herramienta interna** para armar A y B y para desarrollar.

## 6. Cómo se garantiza y se verifica el aislamiento

1. **Por diseño:** LanguageTool y la app escuchan solo en `127.0.0.1`; el código
   de la app no contiene llamadas a internet; sin telemetría ni descargas
   durante la revisión.
2. **Por el sistema (cuando se puede):** contenedor con red interna sin salida;
   en PC, opcionalmente, una regla del firewall.
3. **Por prueba automática:** la suite de pruebas ejecuta una revisión completa
   dentro de un entorno sin red y falla si algo intenta salir.
4. **Visible para el usuario:** la pantalla «Estado» muestra qué componentes
   están activos, en qué dirección escuchan y si se detectó conectividad.

## 7. Etapa 0: estado (rama `claude/etapa0-nucleo`)

| # | Paso | Estado |
|---|------|--------|
| 0.1 | Estructura del repositorio | ✔ `docs/ARQUITECTURA.md` |
| 0.2 | Componentes fijados con huellas | ✔ `nucleo/componentes.json`, `nucleo/requirements.lock` |
| 0.3 | Preparación que descarga y verifica | ✔ `nucleo/preparar.py` (falla si una huella no coincide) |
| 0.4 | `iniciar` / `detener` / `estado` | ✔ `nucleo/ea.py` (multiplataforma) |
| 0.5 | Prueba automática de aislamiento | ✔ superada sin red (solo núcleo, núcleo + app, y desde el paquete) |
| 0.6 | Contenedor con red sin salida | ✔ probado: el núcleo no conecta a internet ni resuelve nombres externos; revisión completa por la «puerta» |
| 0.7 | Paquete portable | ✔ Linux x64 probado de punta a punta sin red; Windows x64 armado y verificado en su estructura |

**No probado todavía en equipos reales:** ejecución en Windows y macOS (el
entorno de desarrollo es Linux). Ver límites en `DECISIONES.md` (D-029).
Guías: [`nucleo/README.md`](../nucleo/README.md) y [`LEEME.md`](../LEEME.md).
