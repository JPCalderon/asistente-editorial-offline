# Probar desde una copia del repositorio (Windows)

Para probar cada cambio **sin volver a descargar el paquete completo**
(D-041). El paquete ocupa unos 615 MB, pero el código del asistente pesa
menos de 1 MB: el resto son LanguageTool, Java y Python, que casi nunca
cambian. Con este camino:

- se descargan solo los archivos del código que cambiaron;
- LanguageTool, Java y Python se toman del paquete que ya tenés descomprimido;
- podés probar la rama de un PR **antes** de fusionarlo, sin publicar una versión.

El paquete de Releases ([GUIA_WINDOWS.md](GUIA_WINDOWS.md)) sigue siendo el
camino para instalar el asistente por primera vez y para quien no lo
desarrolla.

## Preparación (una sola vez)

1. **Tené un paquete descomprimido** (por ejemplo, la v0.2.0) y no borres su
   carpeta: de ahí se toman los componentes.
2. **Instalá GitHub Desktop** desde <https://desktop.github.com> e iniciá
   sesión con tu cuenta de GitHub.
3. **Cloná el repositorio:** *File → Clone repository →*
   `<usuario>/asistente-editorial-offline`.
   - En **Local path** elegí una carpeta que **no** esté sincronizada con la
     nube, por ejemplo `C:\Users\nombre\repos`. Evitá `Documentos` si está en
     OneDrive.
4. **Iniciá:** en la carpeta clonada, doble clic en
   **`iniciar-desarrollo.bat`**.
5. La primera vez te pide **la ruta del paquete descomprimido**. Para copiarla:
   en el Explorador, clic derecho sobre la carpeta
   `asistente-editorial-windows-x64` (en Windows 10, Mayús + clic derecho) →
   **Copiar como ruta de acceso**. Pegala y apretá
   Enter (las comillas no molestan). Queda guardada en `componentes.local` y no
   se vuelve a pedir.

Se abre el navegador con el asistente, igual que con el paquete.

## Cada vez que hay cambios

1. Doble clic en **`detener-desarrollo.bat`** si el asistente está en marcha.
2. En GitHub Desktop: **Fetch origin** y después **Pull origin**.
3. Doble clic en **`iniciar-desarrollo.bat`**.

## Probar un PR antes de fusionarlo

1. Detené el asistente.
2. En GitHub Desktop: **Current branch** → elegí la rama del PR (por ejemplo,
   `claude/...`). Si no aparece, hacé antes **Fetch origin**.
3. Iniciá con `iniciar-desarrollo.bat` y probá.
4. Al terminar, detené y volvé a la rama **main**.

## Dónde quedan los datos

En **`%APPDATA%\AsistenteEditorial-desarrollo`**: expedientes, versiones,
políticas y carpetas agregadas. Están **separados** de los del paquete
(`%APPDATA%\AsistenteEditorial`), así que las pruebas no tocan tus datos de
trabajo. La carpeta de la copia del repositorio no guarda datos.

La fuente «Repositorio» de la pestaña de ingreso muestra la carpeta
`articulos/` del repositorio, que tiene solo documentos ficticios.

## Cuándo hace falta el paquete completo

El asistente lo detecta y avisa al iniciar:

| Mensaje | Qué pasó | Qué hacer |
|---------|----------|-----------|
| «Los componentes … son de otra versión» | El código pide otra versión de LanguageTool, Java o Python | Descargá el paquete de la última versión, descomprimilo, borrá `componentes.local` de la copia del repositorio e iniciá: te va a pedir la ruta nueva |
| «No se pudieron instalar las librerías sin conexión» | El código pide una librería de Python que no está en el paquete | Lo mismo |

Si solo cambiaron las **versiones** de las librerías y el paquete las trae,
se reinstalan solas, sin conexión, al iniciar.

## Qué no hacer

- **No hagas commit desde GitHub Desktop** si aparecen cambios: este camino es
  para probar. `componentes.local` está excluido del repositorio y no aparece.
- No copies artículos reales dentro de la carpeta del repositorio (D-015).
  Agregá tus carpetas de artículos desde la interfaz, como con el paquete.

## Uso de internet

GitHub Desktop usa internet solo para descargar el código (Fetch y Pull). El
asistente funciona igual que el paquete: la revisión es local y sin conexión.
