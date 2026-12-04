# Etapa 0 · Consolidación

Primera etapa del [plan](10_PLAN_ETAPAS.md), aprobado por la usuaria el
2026-11-27. Resuelve las medidas de privacidad P1 a P6 del
[diagnóstico](01_DIAGNOSTICO.md) (§ «Privacidad») y prepara las dos pruebas que
se hacen en la PC de la usuaria.

Decisión asociada: D-039 en [`../DECISIONES.md`](../DECISIONES.md).

## 1. Estado de las medidas

| # | Riesgo | Estado | Qué se hizo |
|---|--------|--------|-------------|
| P1 | Artículo real en `main` (`docs/`) | **Resuelta en `main`** (autorizada el 2026-11-27) | Se quitó el archivo con `git rm`, sin abrirlo, y `.gitignore` impide volver a agregar `.docx` en `docs/`. **Sigue en el historial** de commits: borrarlo de ahí exige reescribir el historial (operación destructiva), que no se hizo (D-040) |
| P2 | Salidas de la prueba 01 en las ramas `claude/etapa0-*` | **Pendiente (lo hacés vos)** | Las ramas `claude/etapa0-frontend` y `claude/etapa0-nucleo` siguen en GitHub (comprobado el 2026-11-27). Se borran desde la web: *Code → Branches → ícono de papelera* |
| P3 | Carpetas sincronizadas con la nube | **Implementada** | La app avisa si una carpeta de artículos o la carpeta de datos parece sincronizada con OneDrive, Dropbox, Google Drive, iCloud, MEGA o Box. Es una heurística por el nombre de la ruta |
| P4 | Informes con fragmentos del texto | **Implementada** | El informe avisa que el informe HTML y `observaciones.json` contienen fragmentos. Se agregó el botón **Resumen sin texto**, que abre `resumen.json` (solo conteos; ya tenía prueba automática) |
| P5 | Temporales de las subidas | **Implementada y verificada** | Comprobado en el código de Starlette: los archivos de más de 1 MB se guardan en disco mientras se procesa el pedido. Ahora van a `datos/tmp/app`, que se vacía al iniciar. Java y Python usan `datos/tmp` como carpeta temporal |
| P6 | Caché de LanguageTool | **Implementada** | La caché de oraciones ya venía desactivada (`cacheSize` vale 0 por defecto, según `--help` del servidor 6.6). Ahora se fija explícitamente en `nucleo/languagetool.properties`, que se pasa con `--config`. No se usa `--verbose`, que registraría el texto ante errores |

### Detalle técnico

- **P3.** `servicio_de_nube()` en `app/fuentes.py`. La pestaña de la carpeta y
  el formulario «Agregar carpeta» muestran el aviso; la pestaña Estado lista
  las carpetas en la nube y si la carpeta de datos lo está. No impide usar la
  carpeta: el aviso explica que los **originales** ya están en la nube, pero que
  las copias revisadas se guardan en la carpeta de datos.
- **P5.** `preparar_temporales()` en `app/servicio.py` (fija `tempfile.tempdir`);
  `carpeta_temporal()` y `variables_temporales()` en `nucleo/ea.py` (`TMP`,
  `TEMP`, `TMPDIR` y `-Djava.io.tmpdir`). Una prueba sube un `.docx` ficticio de
  1,5 MB y comprueba que el temporal se crea dentro de la carpeta de datos y se
  borra al terminar.
- **P6.** `nucleo/languagetool.properties` (`cacheSize=0`). Lo usan el lanzador
  y `prototipo/ejecutar_aislado.sh`.

### Pruebas (2026-11-27, en el contenedor de desarrollo)

- Suite completa con LanguageTool 6.6 real, **sin red**: 49 pasan, 1 omitida
  (prueba que necesita interfaz de red).
- Recorrido en el navegador, sin red: los 11 controles pasan; ninguna petición
  fuera de `127.0.0.1`.
- Solo se usaron documentos ficticios.

## 2. Pruebas en tu PC (las hacés vos)

Estas pruebas no se pueden hacer desde el entorno de desarrollo. Podés usar un
artículo real: queda en tu computadora. **En el registro anotá solo sí/no y
conteos**, nunca fragmentos del texto.

Antes de empezar, instalá la versión que incluya esta etapa (cuando se publique)
o usá la actual: las pruebas A y B valen para las dos.

### Prueba A · Apertura en Microsoft Word

1. Iniciá el asistente y revisá un documento.
2. En el expediente, descargá la versión **Revisión LanguageTool** (la `v002`).
3. Abrila en Word y comprobá:
   - **Revisar → Control de cambios**: se ven los cambios propuestos, con autor
     «Asistente editorial (LanguageTool)».
   - **Revisar → Mostrar comentarios**: se ven los comentarios en el margen.
   - **Aceptar → Aceptar todos los cambios** funciona sin errores.
   - Cerrá sin guardar, volvé a abrir y probá **Rechazar → Rechazar todos los
     cambios**: el texto debería quedar como el original.
   - El formato (fuente, tamaño, interlineado, sangrías, notas al pie,
     tablas) se mantiene igual que en el original.
4. Anotá si Word mostró algún mensaje de «contenido ilegible» o de reparación.

### Prueba B · Funcionamiento con la red desconectada

1. Desconectá la red: **activá el modo avión** o desconectá el wifi y el cable.
2. Iniciá el asistente con `iniciar.bat`.
3. Ingresá un documento, revisalo y descargá la versión revisada.
4. Comprobá que todo funciona igual que con red.
5. Con la revisión hecha, **antes de reconectar**, abrí PowerShell y ejecutá:

```powershell
Get-NetTCPConnection -State Established | Where-Object { $_.RemoteAddress -notin '127.0.0.1','::1' } | ForEach-Object { (Get-Process -Id $_.OwningProcess).ProcessName } | Sort-Object -Unique
```

   No deberían aparecer `java` ni `python`. (Con la red desconectada no suele
   aparecer nada; si aparece otro programa, no es del asistente.)

6. Reconectá la red.

### Prueba C · Temporales (opcional)

1. Con el asistente en marcha, abrí la pestaña **Estado**: la línea
   «Temporales (se vacían al iniciar)» indica la carpeta (dentro de `%APPDATA%\AsistenteEditorial`).
2. Subí un `.docx` grande (más de 1 MB, por ejemplo uno con imágenes).
3. Al terminar, esa carpeta debería estar vacía.

## 3. Registro de resultados

Completalo vos (o pasame los resultados y lo completo). Solo sí/no y conteos.

| Prueba | Fecha | Versión del asistente | Versión de Word / Windows | Resultado | Observaciones |
|--------|-------|-----------------------|---------------------------|-----------|---------------|
| A · Word | | | | | |
| B · Sin red | | | | | |
| C · Temporales | | | | | |

## 4. Criterio de cierre de la etapa

Según el plan: P1 a P6 resueltas o con decisión registrada, y el resultado de
la prueba en Word documentado. Faltan: el borrado de las ramas (P2) y el resultado de las pruebas A y B.
