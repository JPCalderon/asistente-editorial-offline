# Etapas 1 a 9 · Versión 0.3.0

La usuaria pidió, el 27/11/2026 por la noche, ejecutar todas las etapas del
[plan](10_PLAN_ETAPAS.md) y publicar la versión 0.3.0, funcional, para
probarla al día siguiente. También indicó que las decisiones necesarias se
tomaran y se documentaran sin detener el trabajo (D-042, D-043).

El plan estimaba de 15 a 22 sesiones. En una noche se hizo una **versión
funcional de cada etapa**, probada con documentos ficticios. Este documento
dice, etapa por etapa, qué quedó hecho, qué quedó parcial y qué falta.

## 1. Resumen por etapa

| Etapa | Estado | Qué hay | Qué falta respecto del plan |
|-------|--------|---------|------------------------------|
| **1. Infraestructura de reglas y modelo documental** | Hecha | Modelo documental (`app/editorial/modelo.py`): clasificación por estilos y heurísticas, con certeza; formato resuelto por herencia; zonas protegidas. Reglas como datos (`reglas.py`): palabra, regex con protección, función registrada. Paquetes con huella SHA-256. Adaptador LT-ES. Acción «alerta». Duplicados y conflictos. Migración de la política sin perder el historial. Corpus inicial | El esquema se valida con código propio, no con un archivo JSON Schema (D-043, punto 6) |
| **2. Hoja de estilo digital** | Hecha | Paquete RE-ESTILO editable desde la interfaz: formulario, «Probar» obligatorio, detección de duplicados (propios y de LanguageTool), versiones e historial por regla, archivar y restaurar, duplicar. Diccionario y excepciones por alcance (general, todos los artículos, un artículo), siempre ligadas a reglas explícitas. «Agregar excepción» desde el informe | Diccionarios por disciplina. Marcado manual de zonas desde el informe |
| **3. APA 7 (ola 1) y RAE prioritario** | Hecha | Paquete APA7 con 28 reglas: todas las de prioridad 1 del inventario y varias de prioridad 2 y 3. Paquete RAE: porcentaje, prefijos, millares. Excepción de «et al.» para los falsos positivos de LanguageTool (comprobada con LanguageTool real). Todas empiezan como comentario o alerta | `APA7.CITAS.LONGITUD_TEXTUAL`, `FORMATO_BLOQUE`, `SIGLA_GRUPO`, `MISMO_APELLIDO`; informe APA separado (hoy es una pestaña del informe) |
| **4. RAE y Fundéu (resto)** | Parcial | Paquete FUNDEU con 4 reglas **apagadas** y fuente «pendiente de verificación» | Necesita que verifiques las fuentes de Fundéu (el sitio bloquea el acceso automatizado). Inventario completo de superposiciones con LanguageTool. Preferencias configurables (décadas, tipo de espacio, comillas) |
| **5. Formato** | Hecha | Perfil de formato editable y versionado (`config/perfiles_formato/re.json`), con solo lo que fija el PDF de la revista. Verificación por elemento y propiedad. Aplicación en una **versión nueva**: solo propiedades de párrafo, fuente y tamaño; comprueba que el texto quede idéntico y que se conserven cursivas, negritas, superíndices y enlaces; nunca en párrafos de clasificación incierta | Aplicar definiendo estilos de Word (hoy es formato directo). Notas al pie (no se leen todavía). Confirmación manual de la clasificación |
| **6. APA 7 avanzado** | Hecha en lo central | Analizador de citas y referencias: parentéticas y narrativas, «et al.», siglas institucionales, comunicación personal, citas secundarias, citas dentro de citas textuales. Clasifica en encontrada, inconsistencia, ambigua, sin referencia y no citada. Orden alfabético, duplicadas, años del mismo autor, tablas y figuras, notas manuales | Lista de control como checklist marcable (hoy es informativa). Casos de autores con el mismo apellido (K5, pendiente de decisión) |
| **7. Comparación de versiones** | Hecha | Comparación entre dos versiones de un expediente: alineación de párrafos, diferencias por palabra, clasificación en 8 tipos, patrones con frecuencia y proporción de aplicación, candidatas entre todos los expedientes. «Crear regla» abre el formulario con ejemplos inventados: ninguna candidata se activa sola | Diferencias de formato entre runs |
| **8. Evaluación** | Hecha | Corpus sintético etiquetado (`config/corpus/casos.json`): precisión y cobertura por regla. Valoración de cada observación en el informe. Indicadores agregados sin texto. Herramienta local para pares reales (`python -m app.editorial.evaluar pares`), con informe solo de conteos (una prueba automática verifica que no se cuele texto) | Leer de la copia `.docx` qué cambios aceptaste o rechazaste en Word |
| **9. Transferencia** | Hecha | Exportar e importar la hoja de estilo y la política, con validación, ejecución de ejemplos y diferencias antes de importar. Guía de mantenimiento (`docs/MANTENIMIENTO_REGLAS.md`) | Exportar e importar el perfil de formato desde la interfaz (hoy se puede copiar el JSON) |

## 2. Cómo se probó

Todo con documentos **ficticios**:

- **Pruebas automáticas:** 79 pasan con LanguageTool 6.6 real y sin red. `pruebas/test_editorial.py` cubre las etapas 1 a 9.
- **Ejemplos de las reglas:** cada regla de los paquetes trae ejemplos correctos e incorrectos, y todos dan el resultado esperado.
- **Corpus sintético:** 7 casos y 23 detecciones esperadas; precisión 1,0 y cobertura 1,0. El corpus se armó junto con las reglas, así que el resultado es **optimista**: la medida real la va a dar la evaluación con artículos reales.
- **Recorrido en el navegador**, sin red: 15 controles, entre ellos crear una regla desde el formulario, aplicar formato y comparar versiones. Ningún error de JavaScript y ninguna petición fuera de `127.0.0.1`.

## 3. Lo que conviene probar primero en tu PC

1. Revisar un artículo y mirar el informe por pestañas (LanguageTool, APA 7, RAE, Formato).
2. Abrir la copia revisada en **Word**: hay más comentarios que antes (APA 7 y RAE). Las observaciones de formato son «alertas»: están en el informe, no en Word.
3. En el expediente, «Elementos y formato»: ver si la clasificación de los párrafos es correcta y aplicar el formato en una copia nueva.
4. Crear una regla propia desde «Reglas → Nueva regla» y volver a revisar.
5. Comparar el original de un artículo con su versión corregida («Comparar versiones») y mirar las candidatas.
6. Valorar observaciones en el informe (aceptada, falso positivo…) y ver «Evaluación».
