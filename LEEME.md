# Asistente editorial — Revista de Ejemplo

Herramienta de asistencia editorial que funciona **dentro de tu computadora,
sin conexión a internet**. Revisa artículos `.docx` con LanguageTool (software
libre) y reglas editoriales propias. No usa inteligencia artificial ni envía
los textos a ningún servicio.

## Usar el paquete portable

1. Descomprimí el paquete de tu sistema en una carpeta (por ejemplo, Documentos):
   - Windows: `asistente-editorial-windows-x64.zip`
   - macOS: `asistente-editorial-mac-arm64.tar.gz` (Apple Silicon) o `mac-x64` (Intel)
   - Linux: `asistente-editorial-linux-x64.tar.gz`
2. Doble clic en **iniciar** (`iniciar.bat`, `iniciar.command` o `iniciar.sh`).
   Se abre el navegador en `http://127.0.0.1:8765`. El primer inicio tarda
   alrededor de un minuto.
3. Copiá tus artículos `.docx` en **`Documentos/Asistente editorial`** (se crea
   la primera vez) o agregá otra carpeta desde la app (**+ Agregar carpeta**).
4. Para cerrar: doble clic en **detener**.

Guía detallada para Windows: [`docs/GUIA_WINDOWS.md`](docs/GUIA_WINDOWS.md).

No requiere instalar nada ni permisos de administrador. Incluye su propio Java
y Python: no modifica los que tengas instalados.

> **macOS:** como el paquete no está firmado por Apple, la primera vez puede
> aparecer un aviso de seguridad. Abrí *Terminal* en la carpeta del paquete y
> ejecutá `xattr -dr com.apple.quarantine .` una sola vez.

## Dónde quedan tus datos

Expedientes, versiones de los artículos, informes y políticas de reglas:

| Sistema | Carpeta |
|---------|---------|
| Windows | `%APPDATA%\AsistenteEditorial` |
| macOS | `~/Library/Application Support/AsistenteEditorial` |
| Linux | `~/.local/share/asistente-editorial` |

La carpeta del programa no guarda datos tuyos: se puede reemplazar sin perder nada.

## Copia de seguridad

Con el asistente **detenido**, copiá la carpeta de datos completa a otro lugar
(disco externo, carpeta institucional). Para restaurarla, volvé a ponerla en
su lugar.

## Actualizar

1. Detené el asistente.
2. Descomprimí el paquete nuevo en otra carpeta y borrá la anterior.
3. Iniciá. Tus datos se conservan (están en la carpeta de datos).

## Desinstalar

Borrá la carpeta del programa. Si además querés borrar tus datos, borrá la
carpeta de datos (hacé antes una copia de seguridad si la necesitás).

## Comprobaciones

- `estado` (desde una terminal: `python nucleo/ea.py estado` con el Python
  del paquete) muestra si cada componente está en marcha, si es accesible
  desde la red (debe decir «no») y si tiene conexiones hacia afuera (debe
  decir «ninguna»).
- `nucleo/prueba_aislamiento.py` ejecuta una revisión de prueba con textos
  ficticios y verifica todo lo anterior.

## Qué revisa (versión 0.3.0)

- **LanguageTool:** ortografía, gramática y tipografía del español.
- **APA 7** (adaptación al español, según normas-apa.org): forma de las citas,
  «et al.», localizadores, citas sin referencia y referencias no citadas,
  orden de la lista, DOI y abreviaturas.
- **RAE:** espacio antes de %, prefijos unidos y separador de millares.
- **Formato** según las normas de la revista: fuente, tamaño, interlineado,
  sangrías, página, extensión y resumen. Se puede aplicar en una copia nueva.
- **Hoja de estilo de la revista:** reglas propias que se crean desde la
  interfaz, sin programar.
- **Fundéu:** incluido pero apagado hasta verificar sus fuentes.

Todo funciona sin internet y sin inteligencia artificial. Las reglas nuevas
dejan comentarios o alertas; solo se aplican como cambio las que decidas en
«Reglas».

## Límites

Es una ayuda: no reemplaza la revisión profesional ni certifica el
cumplimiento de APA 7. Ver `docs/` para el detalle técnico y las decisiones
del proyecto.
