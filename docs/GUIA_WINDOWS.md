# Guía paso a paso: instalar y usar en Windows

No requiere instalar programas, permisos de administrador ni conexión a
internet para usarlo. El paquete trae su propio Java, Python y LanguageTool.

**Necesitás:** Windows 10 u 11 de 64 bits · ~1 GB libre en disco · un navegador
(Edge, Chrome o Firefox) · una cuenta de GitHub con acceso al repositorio (solo
para descargar).

---

## 1. Descargar el paquete

### Opción A — versión publicada (recomendada cuando exista)

1. Entrá al repositorio en GitHub → **Releases** (columna derecha).
2. En la versión más reciente, descargá **`asistente-editorial-windows-x64.zip`**.

### Opción B — versión en prueba (mientras no haya una publicada)

1. Entrá al repositorio en GitHub → pestaña **Actions**.
2. A la izquierda elegí **Paquetes** y abrí la ejecución más reciente de `main`
   que tenga el tilde verde ✔.
3. Bajá hasta **Artifacts** y hacé clic en **`asistente-editorial-windows-x64`**.
   Se descarga **un** `.zip` con la carpeta del programa ya lista.

> Los artifacts duran 30 días. Las versiones de Releases quedan siempre.

## 2. Desbloquear y descomprimir

> **Importante:** no ejecutes nada desde *dentro* del `.zip`. Windows deja
> abrirlo como si fuera una carpeta, pero así el programa no encuentra sus
> componentes («no se puede encontrar la ruta»). Hay que **extraerlo** primero.

1. Creá la carpeta **`C:\AsistenteEditorial`** (una ruta corta evita problemas
   de nombres de archivo demasiado largos en Windows).
2. Clic derecho sobre el `.zip` descargado → **Propiedades**. Si abajo aparece
   **Desbloquear**, marcalo y tocá **Aceptar** (así Windows no lo trata como
   un archivo sospechoso descargado de internet).
3. Clic derecho → **Extraer todo…** → elegí `C:\AsistenteEditorial` → **Extraer**.
   Tarda varios minutos: son unos 6000 archivos (Java, Python y LanguageTool).
4. Entrá a la carpeta extraída hasta ver **`iniciar.bat`** junto a las carpetas
   `componentes`, `app` y `nucleo`. Esa es la carpeta del programa.

> Si descargaste una versión anterior que traía **un `.zip` dentro de otro**,
> extraé el de afuera, después extraé el de adentro, y usá la carpeta final
> (la que tiene `iniciar.bat` y `componentes`). Ya está corregido.

## 3. Iniciar

1. Doble clic en **`iniciar.bat`**.
2. Si aparece «**Windows protegió su PC**»: **Más información** → **Ejecutar de
   todas formas**. (Pasa porque el paquete no está firmado digitalmente.)
3. Se abre una ventana negra con mensajes. **El primer inicio tarda 1 o 2
   minutos** (instala las librerías incluidas, sin internet). Después, unos 20
   segundos.
4. Se abre el navegador en **http://127.0.0.1:8765**. Si no se abre solo,
   escribí esa dirección en el navegador.

Si Windows pregunta por el **firewall**, podés tocar **Cancelar**: el
asistente no necesita la red, funciona solo dentro de la computadora.

## 4. Poner los artículos

La primera vez se crea la carpeta **`Documentos\Asistente editorial`**.

- Copiá ahí los `.docx` que quieras revisar.
- En la app: **Documentos** → pestaña **Mis artículos** → **Actualizar** →
  **Ingresar** en el artículo.

¿Tus artículos están en otra carpeta? **+ Agregar carpeta** → pegá la ruta
(en el Explorador de archivos, hacé clic en la barra de dirección de esa
carpeta y copiala, por ejemplo `C:\Users\nombre\Documents\Revista\Numero 3`) →
**Agregar carpeta**. Podés agregar varias.

También podés arrastrar archivos `.docx` en **Subir archivo**.

Ingresar **copia** el artículo: el archivo de tu carpeta nunca se modifica.

## 5. Revisar

1. En el expediente del artículo: **Revisar con LanguageTool**.
2. Se abre el **informe**: cifras, filtros y formato frente a las normas.
3. **Descargar copia revisada (.docx)** y abrila en Word:
   - **Revisar → Control de cambios**: aceptá o rechazá cada corrección.
   - Los **comentarios** señalan lo que requiere tu criterio.
4. Si corregís en Word, podés subir esa versión al expediente con
   **Subir nueva versión** (queda como versión nueva; nada se reemplaza).

## 6. Ajustar las reglas

**Reglas editoriales**: arrastrá reglas a «Aplicar como cambio», «Dejar como
comentario» o «Ignorar», y tocá **Guardar como versión nueva**. Desde un
informe, el enlace **ajustar** lleva directo a esa regla.

Si actualizaste desde una versión anterior, tus reglas se conservan. Para usar
la política por defecto de la versión nueva: **Reglas editoriales** →
**Historial de versiones** → **Restablecer la política por defecto** (se guarda
como versión nueva; las anteriores siguen en el historial).

## 7. Detener

Doble clic en **`detener.bat`**. Cerrar el navegador **no** detiene el
asistente.

---

## Tus datos

Expedientes, versiones, informes y reglas quedan en
**`%APPDATA%\AsistenteEditorial`** (pegá eso en la barra del Explorador).

- **Copia de seguridad:** con el asistente detenido, copiá esa carpeta a otro
  lugar.
- **Actualizar:** detené, descomprimí el paquete nuevo en
  `C:\AsistenteEditorial`, borrá la carpeta del paquete anterior e iniciá. Los
  datos se conservan.
- **Desinstalar:** borrá `C:\AsistenteEditorial`. Si también querés borrar tus
  datos, borrá `%APPDATA%\AsistenteEditorial` (hacé antes una copia si la
  necesitás).

## Comprobar que no sale a internet

En la app: **Estado**. O en una ventana de comandos dentro de la carpeta del
paquete:

```bat
componentes\python\python\python.exe nucleo\ea.py estado
```

Para cada componente debe decir «accesible desde la red: no» y «conexiones
hacia afuera: ninguna». Para una prueba completa con textos ficticios:

```bat
componentes\python\python\python.exe nucleo\prueba_aislamiento.py
```

## Problemas frecuentes

| Problema | Qué hacer |
|----------|-----------|
| «No se puede encontrar la ruta» o «No se encuentran los componentes» | Se está ejecutando desde **dentro del `.zip`**. Extraelo (paso 2) y ejecutá `iniciar.bat` desde la carpeta extraída. |
| La ventana negra se cierra enseguida y no abre nada | Ejecutá `iniciar.bat` desde una ventana de comandos para ver el mensaje. |
| «No se encontró python» o «Faltan los componentes» | El paquete se descomprimió incompleto o dentro de otra carpeta: repetí el paso 2. |
| El antivirus bloquea `java.exe` | Es el Java de Eclipse Temurin incluido en el paquete; permitilo para esa carpeta. |
| No aparece «Mis artículos» en Documentos | Si tus Documentos están en OneDrive, la carpeta puede crearse en `C:\Users\nombre\Asistente editorial`. La ruta exacta aparece en la pestaña. También podés usar **+ Agregar carpeta**. |
| «LanguageTool no disponible» | Esperá un minuto tras iniciar; si sigue, ejecutá `detener.bat` y luego `iniciar.bat`. |
| El puerto 8765 está ocupado | El asistente usa el siguiente libre y lo muestra en la ventana negra. |

## Para probar cambios sin volver a bajar el paquete

Ver [GUIA_DESARROLLO_WINDOWS.md](GUIA_DESARROLLO_WINDOWS.md): se trabaja con una
copia del repositorio y se reutilizan los componentes de este paquete.
