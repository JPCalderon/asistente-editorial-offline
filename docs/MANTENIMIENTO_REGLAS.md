# Mantenimiento de reglas y paquetes (sin programar)

Guía para quien mantenga los criterios de la revista. Lo que sigue se hace
desde la interfaz; no hace falta tocar código.

## Dónde vive cada cosa

| Qué | Dónde | Quién lo edita |
|-----|-------|----------------|
| Reglas de LanguageTool | Dentro de LanguageTool (no se modifican) | Solo se decide qué hacer con ellas en el tablero |
| Paquetes APA7, RAE, FUNDEU | `config/paquetes/*.json` (vienen con el programa) | Se actualizan con versiones nuevas del programa |
| Hoja de estilo RE-ESTILO | Carpeta de datos, `paquetes/RE-ESTILO/` | La revista, desde «Reglas → Nueva regla» |
| Perfil de formato | Carpeta de datos, `perfiles_formato/` (inicial: `config/perfiles_formato/re.json`) | La revista, desde «Perfiles» |
| Diccionario y excepciones | Carpeta de datos, `diccionarios/` (general: `config/diccionarios/general.json`) | La revista, desde «Perfiles» o desde el informe |
| Política (qué hacer con cada regla) | Carpeta de datos, `politicas/` | La revista, desde el tablero de «Reglas» |

Todo lo editable se guarda **con versiones**: nada se pisa, y lo anterior se
puede restaurar.

## Agregar un criterio nuevo

1. **Reglas → Nueva regla.**
2. Escribí la forma que hay que detectar (una por línea) y, si corresponde, qué sugerir.
3. Agregá ejemplos inventados: frases que deben marcarse y frases que no.
4. **Probar.** Si algún ejemplo falla, ajustá la regla o el ejemplo.
5. **Guardar regla.** Empieza como comentario o alerta.
6. Después de usarla un tiempo, si no da falsos positivos, podés moverla a
   «Aplicar como cambio» en el tablero. Una regla «sin validar» o de riesgo
   alto no se puede aplicar como cambio.

## Reducir falsos positivos

- **Desde el informe:** «Agregar excepción» sobre la observación. Elegís si vale
  solo para ese artículo o para todos. La excepción afecta solo a las reglas
  que indiques.
- **En el tablero:** llevar la regla a «Solo alertar en el informe» o a «Ignorar».
- **En «Evaluación»:** las reglas con más falsos positivos marcados aparecen
  primero, con un enlace para ajustarlas.

## Compartir con otra instalación

**Perfiles → Exportar e importar.** Antes de importar se valida el archivo, se
ejecutan los ejemplos de cada regla y se muestran las diferencias (qué agrega,
qué cambia y qué quita). Lo importado queda como versión nueva.

Las excepciones de un solo artículo **no** se exportan: pueden contener
nombres de personas.

## Lo que sí requiere programar

- Una comprobación nueva que no se pueda expresar con palabras o con una
  expresión regular, por ejemplo una relación entre elementos del documento.
  Se agrega como función registrada en `app/editorial/funciones.py`.
- Un paquete nuevo incluido con el programa (por ejemplo, otra norma de citas).
  Es un JSON en `config/paquetes/` con el mismo formato que `APA7.json`.
- Cambios en la clasificación de los elementos del documento (`app/editorial/modelo.py`).

En todos los casos hay que correr las pruebas
(`python -m pytest pruebas/`), que incluyen los ejemplos de cada regla y el
corpus sintético.
