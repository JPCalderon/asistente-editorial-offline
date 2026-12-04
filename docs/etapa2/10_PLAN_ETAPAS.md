# 10. Plan de implementación por etapas

> Propuesta, pendiente de aprobación. **Nada se implementa antes de tu visto bueno.**
>
> Transversales a todas las etapas: pruebas, documentación (incluidas entradas en `DECISIONES.md`), privacidad y evaluación.

## 10.1. Cambios propuestos al orden del documento Etapa2

1. **El modelo documental pasa a la etapa 1.** La clasificación de elementos y las zonas que lo necesitan son condición previa para las zonas protegidas (etapa 2), APA (etapas 3 y 6) y formato (etapa 5).
2. **Los huecos RAE prioritarios se adelantan a la etapa 3**, junto con APA: porcentaje, prefijos, millares y el falso positivo de «et al.». Usan el mismo mecanismo de reglas de patrones y son de alto valor. El resto de RAE y Fundéu queda en la etapa 4, después de que verifiques las fuentes de Fundéu.
3. **El corpus sintético etiquetado empieza en la etapa 1**, no en la 8. Cada etapa le agrega sus casos.

## 10.2. Etapas, dependencias y criterios de aceptación

| Etapa | Contenido | Depende de | Criterios de aceptación (resumen) |
|-------|-----------|-----------|----------------------------------|
| **0. Consolidación** | Medidas de privacidad P1 a P6 (las que autorices); prueba de apertura en Word y prueba sin red en tu PC (las hacés vos); actualizar la línea de estado de `PLAN.md` con una entrada nueva | Tu autorización | P1 a P6 resueltos o con decisión registrada; resultado de la prueba en Word documentado |
| **1. Infraestructura de reglas y modelo documental** | Modelo documental (clasificación con certeza, zonas automáticas básicas, formato resuelto); esquema de reglas, paquetes, perfiles y diccionarios (JSON Schema); motor de comprobaciones; adaptador LT-ES; migración de la política conservando el historial; acción «alerta»; duplicados y conflictos; registro de versiones en cada revisión; corpus inicial | 0 | Las 579 reglas de LanguageTool funcionan igual que en v0.1.1 (resultados idénticos en el corpus); las políticas p001… siguen disponibles; un paquete de prueba con una regla de palabra funciona sin tocar código; un paquete con código es rechazado; ninguna observación duplicada sobre el mismo fragmento |
| **2. Hoja de estilo digital** | Formulario de reglas simples con prueba; búsqueda y duplicados; diccionarios y excepciones por alcance; «agregar a diccionario» desde el informe; zonas protegidas con protección por tipo y marcado manual | 1 | Crear «socio-ecológico» → «socioecológico» desde la interfaz, probarla y verla en una revisión **sin programar**; una excepción por artículo afecta solo a ese artículo y a las reglas declaradas; una cita textual bloquea cambios de contenido y admite la comprobación de formato |
| **3. APA 7 (ola 1) y RAE prioritario** | Reglas de prioridad 1 del inventario APA; `RAE.PORCENTAJE_ESPACIO`, `RAE.PREFIJO_SOLDADO`, `RAE.MILLARES`; excepción «et al.»; integración con el tablero; informe APA | 1, 2 | Cada regla con ejemplos correctos e incorrectos que pasan; cero falsos positivos de LanguageTool sobre «et al.» en el corpus; todas las reglas nuevas en «comentario» o «alerta» |
| **4. RAE y Fundéu (resto)** | Inventario completo de superposiciones con LanguageTool; reglas con fuentes verificadas (Fundéu verificada por vos); preferencias configurables | 3, tu verificación de Fundéu | Ninguna recomendación de Fundéu presentada como `error_normativo`; las alternativas configurables funcionan |
| **5. Formato** | Perfil editable; clasificación con confirmación; verificación por elemento; aplicación controlada sobre una copia; notas al pie | 1 | Mismo texto antes y después de aplicar; cursivas, negritas y superíndices conservados; nada aplicado sobre una clasificación «baja» |
| **6. APA 7 avanzado** | Analizador de citas y referencias; orden de la lista; sufijos; instituciones; lista de control | 3, 5 (zona de referencias) | Los resultados esperados del corpus de citas y referencias se cumplen; los casos ambiguos se informan como ambiguos |
| **7. Comparación de versiones** | Diferencias, clasificación, patrones, reglas candidatas con validación | 1, 2 | Con un par ficticio de cambios conocidos, todos se detectan y clasifican; ninguna candidata se activa sola |
| **8. Evaluación** | Indicadores, retroalimentación, herramienta de evaluación local sobre artículos reales, informe agregado | 1 en adelante | Indicadores calculados sobre el corpus; el informe agregado no contiene texto (prueba automática que lo verifica) |
| **9. Transferencia** | Importar y exportar paquetes y perfiles con validación y diff; documentación de mantenimiento; reactivar paquetes de otras plataformas si se necesitan | 1, 2 | Exportar un perfil e importarlo en una instalación limpia da los mismos resultados |

Cada etapa termina con un **PR**, pruebas que pasan en CI (Windows) y **documentación**. Publicar una versión requiere tu autorización.

## 10.3. Estimación orientativa de esfuerzo

**Unidad:** «sesión de trabajo» como la del 26/11 (una jornada de trabajo con el agente, con tus pruebas y respuestas en el medio).

**Supuestos:**
- el alcance de cada etapa no cambia de manera sustancial;
- las pruebas se hacen con documentos ficticios;
- vos validás entre etapas;
- no aparecen incompatibilidades graves de Word.

| Etapa | Complejidad | Sesiones estimadas |
|-------|-------------|:------------------:|
| 0 | Baja | 0,5 |
| 1 | **Alta** (base de todo) | 2 a 3 |
| 2 | Media-alta | 2 a 3 |
| 3 | Media | 1 a 2 |
| 4 | Media (depende de las fuentes) | 1 |
| 5 | **Alta** (Word, estilos heredados, aplicar sin dañar) | 2 a 3 |
| 6 | Alta | 2 a 3 |
| 7 | Media | 2 |
| 8 | Media | 1 a 2 |
| 9 | Baja-media | 1 |
| **Total** | | **15 a 22** |

Es una estimación, no un compromiso. Las etapas con Word (5) y con citas (6) son las más inciertas.

## 10.4. Riesgos y limitaciones

| Riesgo | Mitigación |
|--------|-----------|
| La clasificación heurística falla en documentos sin estilos | Certeza explícita, confirmación manual, nunca aplicar sobre una clasificación baja |
| Falsos positivos de las reglas APA y RAE (comillas que no son citas, números que son años) | Riesgo declarado por regla, «alerta» por defecto, excepciones, corpus |
| La fuente APA adoptada es secundaria y tiene inconsistencias | Reglas solo desde instrucciones explícitas; conflictos documentados; decisiones tuyas |
| Fundéu no accesible para el agente | Verificación tuya; reglas en estado `fuente_pendiente` |
| Complejidad creciente de la interfaz | 6 secciones, accesos directos desde el informe |
| Expresiones regulares costosas en reglas de usuarios | Límites, pruebas al guardar, evaluar RE2 |
| Compatibilidad con Word al aplicar formato | Pruebas en tu PC antes de cada versión; aplicar por estilos |
| Mantenimiento por personas sin programación | Las reglas simples se mantienen sin código; las funciones complejas siguen requiriendo desarrollo |
| Privacidad: nuevos informes con fragmentos | Separación entre informes detallados y agregados, con prueba automática de ausencia de texto |
