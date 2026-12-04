# 5. Hoja de estilo digital, diccionarios, excepciones y zonas protegidas

> Propuesta, pendiente de aprobación.

## 5.1. Hoja de estilo digital (paquete RE-ESTILO)

Es un paquete propio de la revista, editable desde la interfaz sin programar. Responde a la necesidad central del §8: incorporar criterios a medida que aparecen, sin volver a recurrir a un agente.

### Formulario de regla simple

**Pantalla «Nueva regla»:**
1. **Qué detectar:** palabra o expresión (por ejemplo «socio-ecológico») y variantes admitidas («socio ecológico»).
2. **Qué sugerir** (opcional): «socioecológico».
3. **Opciones:** «palabra completa» (activada por defecto) e «ignorar mayúsculas y minúsculas» (activada por defecto).
4. **Clasificación:**
   - clase (error normativo, sugerencia de estilo, preferencia editorial, alerta);
   - categoría;
   - **acción**: comentario o alerta. «Cambio» queda deshabilitado hasta pasar las pruebas y tu aprobación.
5. **Explicación**, la que verá quien corrige, y **fuente** (opcional: norma, enlace, «criterio de la revista»).
6. **Dónde aplica:** cuerpo, notas, títulos. **Dónde no:** citas textuales (marcado por defecto), referencias.
7. **Excepciones:** formas que no deben alertar.
8. **Ejemplos de prueba:**
   - frases que **deben** generar alerta;
   - frases que **no** deben generarla.

   El botón **«Probar»** las ejecuta y muestra el resultado. No se puede guardar si fallan.
9. **«Opción avanzada: expresión regular».** Se puede, pero no hace falta.

### Funciones de administración

- Crear, editar, duplicar, activar y desactivar reglas.
- **Archivar**: no se borra; se puede recuperar.
- Buscar.
- **Detectar duplicados:** al escribir la forma, se avisa si otra regla (propia o de LanguageTool) ya cubre esa forma o una muy parecida.
- Historial de versiones de cada regla.

### Pruebas automáticas de cada regla

Los ejemplos de la regla se ejecutan:
- al guardarla;
- al importar un paquete;
- en la batería general.

Una regla con ejemplos fallidos queda como «borrador» y no se aplica.

## 5.2. Diccionarios y excepciones (§8.2)

- **Tipos:** nombres propios, apellidos, topónimos, siglas (con su desarrollo), terminología disciplinar, extranjerismos admitidos (con o sin cursiva), variantes regionales, «no alertar».
- **Alcances:**

  | Alcance | Ejemplo | Dónde vive |
  |---------|---------|------------|
  | General | «et al.» | Paquete del programa |
  | Por perfil o revista | Términos propios de *Revista de Ejemplo* | Datos de la usuaria |
  | Por disciplina | Terminología de sociología | Diccionario de disciplina, elegible por artículo |
  | Por artículo | Apellidos de un artículo concreto | Expediente (no se comparte) |
  | Por regla | «No aplicar `RAE.PREFIJO_SOLDADO` a "co-" en "co-autoría" del glosario X» | Excepción con lista explícita de reglas |

- **Regla de seguridad (§8.2):** una entrada de diccionario **solo afecta a las reglas que la declaran**. Por ejemplo, el diccionario de apellidos afecta a la ortografía (`MORFOLOGIK_RULE_ES`) y no a las reglas de puntuación. Una excepción nunca desactiva «todo».
- **Desde el informe:** cada observación tiene el botón **«Agregar a diccionario o excepción»**, con el alcance a elegir. Es la vía principal para reducir los falsos positivos de la prueba 01.
- **Privacidad:** los diccionarios por artículo pueden contener nombres de personas. Se guardan con el expediente y **no** se exportan con el paquete, salvo que se pida explícitamente.

## 5.3. Zonas protegidas (§8.3)

**Detección automática:**
- citas entre comillas (latinas, inglesas, simples);
- citas en bloque, por formato (sangría izquierda mayor que el cuerpo y sin sangría de primera línea, o un estilo «Cita» o «Quote»);
- lista de referencias, desde el encabezado «Referencias» hasta el final;
- URL, correos, DOI;
- campos de Word (`w:fldSimple`, `w:instrText`);
- fórmulas (OMML);
- código (estilos monoespaciados).

**Protección según el tipo de comprobación:**

| Zona | Cambios de contenido | Comentarios lingüísticos | Comprobaciones de formato | Comprobaciones APA |
|------|:-:|:-:|:-:|:-:|
| Cita textual o en bloque | Bloqueado | Solo alerta | Permitido | Permitido (localizador, longitud) |
| Referencia | Bloqueado | Bloqueado (configurable) | Permitido (sangría) | Permitido |
| URL, correo, DOI | Bloqueado | Bloqueado | Permitido | Permitido (formato DOI) |
| Campo, fórmula, código | Bloqueado | Bloqueado | Bloqueado | Bloqueado |

**Marcado manual:** en la vista del informe se pueden seleccionar párrafos o fragmentos y marcarlos o desmarcarlos como zona. El marcado se guarda con la versión del documento y queda en el registro de la revisión.

**Certeza:** cada zona automática lleva su certeza. Una zona dudosa se informa como tal y **no se usa para aplicar cambios**.
