# Prototipo de revisión (línea de comandos)

Revisa un `.docx` con LanguageTool local y genera, sin tocar el original:

- `<nombre>_revisado_LT.docx`: copia con control de cambios y comentarios.
- `<nombre>_informe.html`: todas las observaciones y la verificación de formato.
- `<nombre>_resumen.json`: **solo conteos**, sin texto del documento. Es lo que
  se puede compartir para evaluar resultados de artículos reales (D-015).

## Ejecutar

```bash
LT_HOME=/ruta/LanguageTool-6.6 prototipo/ejecutar_aislado.sh ARTICULO.docx carpeta_salida
```

`ejecutar_aislado.sh` (Linux) arranca LanguageTool y la revisión en un espacio
sin red. Opciones extra para `revisar_docx.py`:

- `--politicas archivo.json`: usa otra política (por defecto, `config/politicas.json`).
- `--por-parrafo`: envía cada párrafo por separado (modo anterior, para comparar).

Pruebas automáticas (con documentos ficticios):

```bash
python3 -m pytest pruebas/ -q
LT_HOME=/ruta/LanguageTool-6.6 prototipo/ejecutar_aislado.sh --pruebas
```

La primera omite las pruebas que necesitan LanguageTool; la segunda las ejecuta todas sin red.

## Política de resolución (`config/politicas.json`)

Decide qué se hace con cada observación de LanguageTool:

| Acción | Efecto |
|--------|--------|
| `cambio` | Se aplica como **control de cambios** en la copia (se acepta o rechaza en Word) |
| `comentario` | Se deja como comentario de Word |
| `ignorar` | La regla o categoría se desactiva en LanguageTool |

Orden de prioridad:

1. Posible cita textual (entre comillas), o una observación que abarca más de un párrafo: siempre **comentario**.
2. **Criterios especiales** (`criterios`): por ahora `ortografia_solo_tilde`. Van antes que la regla porque son más específicos.
3. Política para la **regla** (`reglas`, por su identificador, p. ej. `WHITESPACE_RULE`).
4. Política para la **categoría** (`categorias`, p. ej. `TYPOGRAPHY`, `STYLE`, `GRAMMAR`, `TYPOS`).
5. `por_defecto` (`comentario` o `cambio`).

Política incluida (D-034): las 4 reglas tipográficas como `cambio` y las otras
543 reglas activas del catálogo como `comentario`. Las 32 que LanguageTool trae
apagadas no figuran (siguen apagadas). Se regenera con
`python -m app.catalogo --politica`.

Una regla con `cambio` pero sin sugerencia de LanguageTool queda como comentario.

Ejemplo: comentar todo lo de estilo salvo una regla que se aplica, e ignorar una regla ruidosa:

```json
"reglas": {
  "WHITESPACE_RULE": {"accion": "cambio"},
  "UPPERCASE_SENTENCE_START": {"accion": "ignorar", "nota": "falsos positivos en listas"}
},
"categorias": {"STYLE": {"accion": "comentario"}}
```

El identificador de regla y de categoría de cada observación figura en el
informe HTML y en el resumen JSON. Si el archivo tiene un error (p. ej., una
acción inexistente), el programa se detiene con un mensaje claro y no revisa
nada.

Más adelante esta política se editará desde la interfaz web (Etapa 2).
