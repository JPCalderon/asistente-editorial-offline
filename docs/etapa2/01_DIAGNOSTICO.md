# 1. Diagnóstico del desarrollo existente

Estado al 27/11/2026: código en `main` = versión **v0.1.1** (Windows).

Fuentes de este diagnóstico:
- código en `app/`, `prototipo/`, `nucleo/`, `config/` y `pruebas/`;
- `docs/DECISIONES.md` (D-001 a D-036);
- `docs/informe-tif/`;
- pruebas ejecutadas en esta sesión.

No se abrió ningún artículo real.

## 1.1. Documentos históricos que ya no reflejan el estado actual

| Documento | Qué dice | Qué es vigente |
|-----------|----------|----------------|
| `docs/legacy/PROMPT_INICIAL.md` | Solo Windows; editor de reglas propias; perfil de formato editable | Multiplataforma con paquete solo para Windows (D-003, D-033). Reglas propias y perfil editable **no implementados** |
| `docs/PLAN.md` | Línea de estado: «rama `claude/etapa0-frontend`…»; etapas 1 a 6 del plan original | Las ramas ya se fusionaron (PR #1). La línea de estado quedó desactualizada |
| `docs/INFRAESTRUCTURA.md` §7 | Tabla de la etapa 0 con macOS y Linux armados | Vigente, pero el CI hoy arma solo Windows (D-033) |
| `docs/informe-tif/INFORME.md` | Dice que «no se detecta doble espacio después de punto» | La prueba de hoy muestra que `WHITESPACE_RULE` **sí** lo detecta. La observación de la prueba 01 probablemente tenía otro origen; queda **a revisar** |

Según el documento Etapa2 (§18), estos documentos no se reescriben. Las correcciones se registran como entradas nuevas.

## 1.2. Matriz de funcionalidades

**Estado:** V = implementada y verificada · I = implementada, verificación insuficiente · P = parcial · F = prevista, no desarrollada · N = nueva en la etapa 2.

**Dónde se verificó:** auto = pruebas automáticas · remoto = entorno de desarrollo en la nube · CI = GitHub Actions · PC = computadora de la usuaria.

| Área | Funcionalidad | Estado | Dónde se verificó | Observaciones |
|------|---------------|:------:|-------------------|---------------|
| Motor | Revisión con LanguageTool 6.6 local | V | auto, remoto, CI, PC | |
| Motor | Envío del documento completo y reubicación por párrafo | V | auto, remoto | D-017 |
| Motor | Control de cambios y comentarios de Word | V | auto, remoto | Apertura en **Microsoft Word no verificada por el agente** |
| Motor | Protección de citas entre comillas | V (heurística) | auto | No detecta citas en bloque |
| Motor | Análisis de notas al pie, encabezados y cuadros de texto | F | — | Hoy solo se **avisa** que no se analizan |
| Motor | Documentos con control de cambios previo | P | — | Avisa; solo comentarios |
| Motor | Evitar comentarios duplicados al re-revisar | F | — | |
| Política | Acciones cambio / comentario / ignorar por regla y categoría | V | auto, remoto | |
| Política | Acción «solo alerta en el informe» | N | — | Pedida en §13 |
| Política | Historial, restauración y restablecer por defecto | V | auto, remoto | |
| Política | Activar reglas apagadas de LanguageTool | V | auto | |
| Reglas | Catálogo de LanguageTool (579 reglas) en el tablero | V | auto, remoto | |
| Reglas | Reglas propias (formulario, regex, pruebas) | F, N | — | Pedidas desde el inicio |
| Reglas | Paquetes normativos y perfiles editoriales | N | — | |
| Diccionarios | Excepciones, nombres propios, siglas | F, N | — | Causa principal de falsos positivos |
| Formato | Verificación de formato (agregada, solo informa) | P | auto, remoto | Valores fijos en el código; sin distinguir tipos de párrafo |
| Formato | Perfiles editables y clasificación de elementos | F, N | — | |
| Formato | Aplicación de correcciones de formato | F, N | — | |
| APA 7 | Comprobaciones de citas y referencias | N | — | Ver `03_APA7_INVENTARIO.md` |
| RAE / Fundéu | Reglas complementarias | N | — | Ver `04_RAE_FUNDEU.md` |
| Versiones | Expedientes, versiones inmutables, integridad | V | auto, remoto, CI | |
| Versiones | Comparación de documentos y reglas candidatas | F (D-009), N | — | |
| Evaluación | Corpus sintético con resultados esperados | P | auto | Hay pruebas, no un corpus etiquetado |
| Evaluación | Indicadores y retroalimentación editorial | N | — | |
| Ingreso | Carpetas locales, subida de archivos | V | auto, remoto | Rutas reales de Windows no verificadas |
| Ingreso | Google Drive | F | — | Pendiente D-021 |
| Interfaz | Informe interactivo, tablero, estado | V | auto, remoto, PC | |
| Infraestructura | Funcionamiento sin red | V | remoto (sin red), CI (sin conexiones externas) | En la PC: **sin verificar con la red desconectada** |
| Infraestructura | Paquete Windows | V | CI, PC | Sin firma digital |
| Infraestructura | Paquetes macOS/Linux, Docker | I | CI (desactivado), remoto | |
| Usuarios | Inicio de sesión | F | — | D-019 |

## 1.3. Componentes reutilizables

Se amplían en lugar de rehacerse:
- **`almacen.py`**: expedientes, versiones inmutables y huellas. Base del sistema documental.
- **`revisar_docx.py`**:
  - lectura en orden (`parrafos_en_orden`);
  - partición de *runs* y escritura de control de cambios y comentarios (`partir_runs`, `aplicar_cambio`);
  - verificación de formato.

  Se separa en módulos, pero se conserva la lógica.
- **`Politica`**: la decisión por regla y categoría se generaliza a cualquier paquete. Se agrega la acción «alerta».
- **Tablero de reglas**: arrastrar y soltar, historial y filtros. Se le agregan filtros por paquete, fuente, estado y riesgo.
- **`nucleo/`**: lanzador, prueba de aislamiento, empaquetado y CI. Sin cambios de fondo.
- **Pruebas**: `pytest`, recorrido en el navegador y generador de documentos ficticios. Se amplían con el corpus etiquetado.

## 1.4. Problemas técnicos pendientes

| # | Problema | Impacto | Propuesta |
|---|----------|---------|-----------|
| T1 | «et al.» produce falsos positivos de LanguageTool: «et» se marca como error ortográfico | Ruido en **toda** cita con varios autores | Zona protegida o excepción para «et al.», más una regla APA propia (etapas 2 y 3) |
| T2 | Apellidos, siglas y terminología generan falsos positivos | Ruido alto (prueba 01) | Diccionarios y excepciones (etapa 2) |
| T3 | Perfil de formato fijo en el código | Requiere programar para adaptarlo | Perfiles editables (etapa 5) |
| T4 | Sin clasificación de elementos (título, encabezados, citas, referencias) | Bloquea APA, formato y zonas | Modelo documental común (etapa 1, ver arquitectura) |
| T5 | Re-revisar una versión ya revisada puede duplicar comentarios | Ruido | Marcar los comentarios propios y omitir duplicados |
| T6 | Notas al pie no analizadas | Cobertura incompleta | Lectura de `footnotes.xml` (etapa 5) |
| T7 | Apertura en Microsoft Word no verificada | Riesgo de compatibilidad | Prueba en la PC de la usuaria (ver criterios) |
| T8 | Código propio sin licencia | Bloquea la distribución pública | Decisión de la usuaria |

## 1.5. Problemas de privacidad pendientes (§3.1)

| # | Riesgo | Situación | Propuesta (sin ejecutar) |
|---|--------|-----------|--------------------------|
| P1 | Artículo real en `main` (`docs/`) | Lo subió la usuaria; sigue en el repositorio | Quitarlo de `main` con un PR. Sigue en el historial: borrarlo de ahí exige reescribirlo, una **operación destructiva que requiere autorización** |
| P2 | Salidas de la prueba 01 en el historial de las ramas `claude/etapa0-*` y del PR #1 | No se pudieron borrar desde el entorno (ver informe TIF) | Borrar las ramas desde la web de GitHub. Para los commits del PR #1, pedir ayuda al soporte de GitHub |
| P3 | La carpeta predeterminada en `Documentos` puede estar sincronizada con OneDrive | Sin verificar | Mostrar un aviso en la interfaz si la ruta contiene `OneDrive` y ofrecer otra ubicación (propuesta de código; **requiere aprobación**) |
| P4 | Informes y `observaciones.json` contienen fragmentos | Están en `%APPDATA%` | Etiquetar «contiene fragmentos» en la interfaz; separar los informes agregados (§15) |
| P5 | Temporales de subida (python-multipart) | Sin verificar en Windows | Verificar. Si escriben en disco, usar un directorio temporal dentro de la carpeta de datos y borrarlo al terminar |
| P6 | Caché interna de LanguageTool | Sin verificar | Revisar la configuración `cacheSize` del servidor y fijarla en 0 si corresponde |
| P7 | El agente vio fragmentos de un artículo real (prueba 01) | Hecho pasado, documentado | Mantener D-015: solo métricas agregadas |
| P8 | Mecanismos de actualización | No hay actualización automática | Mantenerlo así. Actualizar es descargar un paquete nuevo |

Ninguna de estas medidas se ejecutó.

## 1.6. LanguageTool: componentes con aprendizaje automático (§3.2)

Inspeccionado en el paquete 6.6:

| Componente | Técnica | ¿Se usa en nuestras revisiones? |
|-----------|---------|---------------------------------|
| Etiquetador y desambiguador del español (`SpanishTagger`, `SpanishHybridDisambiguator`) | Diccionario y reglas | Sí |
| Corrector ortográfico (`MORFOLOGIK_RULE_ES`) | Diccionario de autómatas finitos | Sí |
| Reglas XML y Java | Patrones y programación | Sí |
| Reglas de probabilidad con **n-gramas** | Modelo estadístico | **No**: requieren datos no instalados; no figuran en el catálogo cargado |
| `language-detector.jar` (y fastText, no configurado) | Detección estadística de idioma | **No necesario**: siempre se indica `language=es`. Ausencia de ejecución no verificada con traza |
| `opennlp-tools.jar` | Modelos estadísticos para otros idiomas | La clase del español no lo referencia |
| Reglas remotas (`remote-rule-filters.xml`) | Servicios remotos | **No**: sin configuración y sin red |

**Ningún componente usado es IA generativa.** Los componentes estadísticos presentes en el paquete no intervienen en la revisión en español tal como está configurada.
