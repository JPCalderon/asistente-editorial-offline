# 8. Metodología de evaluación de calidad

## 8.1. Corpus sintético etiquetado (§11.1)

Documentos `.docx` **ficticios**, generados por código (`pruebas/corpus/`). Cada caso declara su resultado esperado en un archivo JSON con el formato `{regla_id, párrafo, fragmento, debe_detectarse: sí/no}`.

**Contenido mínimo:**
- errores deliberados por regla;
- ejemplos correctos;
- casos ambiguos y excepciones;
- citas y referencias, incluidos pares con y sin correspondencia;
- terminología, variantes regionales («ustedes», voseo rioplatense);
- estilos de Word y formato directo;
- comentarios y control de cambios previos;
- tablas, figuras y notas al pie;
- palabras partidas en varios *runs*.

## 8.2. Indicadores (§11.2)

| Indicador | Definición | Requisito para calcularlo |
|-----------|------------|---------------------------|
| Observaciones | Cantidad total, por regla, por categoría y por paquete | Ninguno |
| VP / FP / FN | Verdaderos positivos (detecciones esperadas), falsos positivos (detecciones no esperadas), falsos negativos (esperadas y no detectadas) | **Corpus etiquetado** |
| Precisión | VP / (VP + FP) | Corpus etiquetado |
| Cobertura | VP / (VP + FN) | Corpus etiquetado **con todos los errores marcados** |
| Tiempo | Segundos por documento y por cada 1000 palabras | Ninguno |
| Redundancia | Observaciones del mismo fragmento con la misma sugerencia de reglas distintas | Ninguno |
| No analizados | Partes omitidas (notas, cuadros de texto…) | Ninguno |
| Aceptación editorial | Proporción de observaciones aceptadas por la persona que corrige | Retroalimentación (§8.4) |

**No se informan precisión ni cobertura sin una referencia validada (§11.2).** Sobre artículos reales, la versión corregida a mano es una referencia **parcial**: quien corrigió pudo omitir errores o hacer cambios de estilo.

## 8.3. Evaluación local sobre artículos reales (§11.3)

Herramienta que vos ejecutás en tu computadora, sin red. Para cada par original–corregido:
1. revisa el original con el perfil elegido;
2. compara (`07_COMPARACION_VERSIONES.md`) el original con la versión corregida a mano;
3. **cruza** las observaciones de la herramienta con las correcciones manuales que caen en el mismo lugar.

**Clasificación del resultado:**
- correcciones manuales también detectadas;
- correcciones manuales no detectadas;
- observaciones adicionales, que pueden ser útiles o falsos positivos y vos decidís cuáles;
- diferencias de criterio.

**Lo que puede compartirse:** genera un **informe agregado** (conteos por regla y categoría) que podés compartir si querés. **El agente no accede a los textos.**

## 8.4. Retroalimentación editorial (§11.4)

En el informe, cada observación puede marcarse como:
- aceptada;
- rechazada;
- modificada;
- falso positivo;
- excepción, que la agrega al diccionario o a la lista de excepciones;
- alerta útil.

Se guarda localmente con la revisión. Sirve para ver qué reglas generan más falsos positivos y ajustar las políticas, **sin entrenar ningún modelo**.

**Una mejora técnica posible:** leer de la copia `.docx` qué cambios controlados aceptaste o rechazaste en Word, para registrar la retroalimentación sin carga extra. Su viabilidad está **a verificar**.

## 8.5. Pruebas de regresión

- Toda la batería, incluidos los ejemplos de cada regla y el corpus, se ejecuta en CI en cada PR, como hoy.
- Un cambio que hace bajar la precisión sobre el corpus **se marca** en el PR.
