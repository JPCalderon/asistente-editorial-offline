# 4. Reglas complementarias de RAE y FundéuRAE (propuesta)

## 4.1. Método

1. **Identificar el tema y su norma** en fuentes de la RAE (rae.es: DPD, *Ortografía*, consultas). Consultadas el 27/11/2026.
2. **Probar qué detecta LanguageTool 6.6** con textos ficticios, en un entorno sin red.
3. **Agregar una regla propia solo donde haya un hueco**, para no duplicar observaciones (§7).

**Sobre FundéuRAE:** el sitio **bloquea el acceso de agentes automatizados**. Se respetó ese bloqueo y no se consultó. Las recomendaciones de Fundéu quedan **a verificar por la usuaria**: cada regla propuesta con esa fuente lleva el estado `fuente_pendiente`.

## 4.2. Prueba de cobertura de LanguageTool (textos ficticios)

| Texto de prueba | ¿Lo detecta? | Regla de LanguageTool |
|-----------------|:------------------:|-----------------|
| «El 25% de los encuestados» | **No** | — |
| «en los años '90» | Sí | `APOSTROFO_ANO` → «90» |
| «en los 90's» | Sí | `DECADAS_1920` → «90» |
| «enfoque socio-ecológico» | **No** | — |
| «anti-mafia» | Sí | `PREFIJOS_JUNTOS_EN_DICCIONARIO` → «antimafia» |
| «el ex ministro», «el ex-ministro» | Sí | `NO_SEPARADO` → «exministro» |
| «1.000 personas y 12.500 hogares» | **No** (tampoco con `THOUSANDS_SEPARATOR` activada) | — |
| «Pérez et. al. (2019)» | **Mal**: «et» como error ortográfico; «al» como mayúscula inicial | `MORFOLOGIK_RULE_ES`, `UPPERCASE_SENTENCE_START` (**falsos positivos**) |
| «Pérez et al (2019)» | **Mal**: «et» como error ortográfico | Falso positivo |
| «Fin de oración.  Otra.» (doble espacio) | Sí | `WHITESPACE_RULE` |
| «25km» | Sí | `SPACE_UNITIES` → «25 km» (con espacio fino) |

## 4.3. Reglas propuestas (paquete RAE)

| ID propuesto | Norma (con palabras propias) | Fuente verificada | ¿Cubierta por LanguageTool? | Clase y acción propuesta |
|--------------|-------------------------|-------------------|------------------|--------------------------|
| `RAE.PORCENTAJE_ESPACIO` | El signo % se separa de la cifra con un espacio («25 %») | [DPD «símbolo»](https://www.rae.es/dpd/s%C3%ADmbolo); [RAE: ¿se escribe «10 %» o «10%»?](https://www.rae.es/duda-linguistica/se-escribe-10-o-10) | **No** | `error_normativo`; comentario. Candidata a «cambio» **si la usuaria lo aprueba** tras las pruebas. Sugerir espacio de no separación (U+00A0) |
| `RAE.PREFIJO_SOLDADO` | El prefijo se une a una base de una sola palabra («socioecológico»); guion solo ante mayúscula o cifra («anti-OTAN», «sub-21»); separado ante bases de varias palabras | [DPD «prefijos»](https://www.rae.es/dpd/prefijos); [*Ortografía*: palabras con prefijos](https://www.rae.es/ortograf%C3%ADa/la-escritura-de-palabras-con-prefijos) | **Parcial**: lista de palabras de LanguageTool | `error_normativo`; comentario. Lista de prefijos frecuentes en ciencias sociales (socio-, inter-, multi-, pos(t)-, neo-, macro-, micro-…) con excepciones en diccionario |
| `RAE.MILLARES` | Los números de cuatro cifras sin separador («1000»). Desde cinco cifras, espacio («10 000»). Nunca punto ni coma. No se aplica a años, páginas ni números de ley | [*Ortografía*: separador de millares](https://www.rae.es/ortograf%C3%ADa/los-n%C3%BAmeros-enteros-y-el-separador-de-millares); [RAE: el punto para separar bloques](https://www.rae.es/duda-linguistica/es-correcto-el-uso-del-punto-para-separar-los-bloques-de-tres-cifras-de-un-numero) | **No** | `error_normativo`; **alerta** (riesgo de confundir con decimales en citas de fuentes extranjeras) |
| `RAE.DECADAS` | Décadas: «los años noventa» o «los 90»; sin apóstrofo ni «s» | [*Ortografía*: décadas](https://www.rae.es/ortograf%C3%ADa/la-expresi%C3%B3n-de-las-d%C3%A9cadas) | **Sí** (`DECADAS_1920`, `APOSTROFO_ANO`) | Sin regla nueva: se documenta la cobertura |
| `RAE.ET_AL` | Abreviatura «et al.» | (APA, ver `APA7.CITAS.ET_AL_FORMA`) | No; **genera falsos positivos** | Excepción en el diccionario para «et al.» y desactivación de `MORFOLOGIK` y `UPPERCASE` **solo** sobre esa forma |
| `RAE.SIGLAS_PLURAL` | Las siglas no llevan «s» de plural («las ONG», no «las ONGs») | *Ortografía* (tema de siglas). **Página exacta no consultada en esta sesión** | A comprobar (`SIGLAS` de LanguageTool) | Pendiente de verificar fuente y cobertura |
| `RAE.MAYUSCULAS_CARGOS` | Cargos y títulos en minúscula («el presidente») | *Ortografía* (mayúsculas). **Página exacta no consultada** | A comprobar | Pendiente |

## 4.4. Temas de FundéuRAE (a verificar por la usuaria)

Recomendaciones frecuentes en escritura académica que conviene evaluar. **No se consultaron** porque el sitio bloquea el acceso automatizado:
- comillas latinas «» como primera opción;
- cursiva de extranjerismos crudos;
- «a nivel de»;
- «en base a»;
- «de cara a»;
- verbos comodín.

**Presentación:** todas deben ser `sugerencia_estilo` o `preferencia_editorial`, nunca `error_normativo` (§7). Por defecto, **alerta**.

## 4.5. Alternativas y preferencia configurable

Cuando las fuentes admiten soluciones alternativas, la regla lleva un **parámetro de preferencia** en el perfil editorial. Ejemplos:
- **Décadas:** «los años noventa» (preferida por la RAE) o «los años 90» (admitida).
- **Espacio del porcentaje:** espacio común o espacio de no separación.
- **Comillas:** latinas o inglesas en primer nivel.

El valor por defecto queda en «solo informar» hasta que la revista lo defina.

## 4.6. Evitar duplicados

Si una regla RAE y una de LanguageTool marcan el **mismo fragmento con la misma sugerencia**, el motor muestra **una** observación y registra las dos reglas. Si las sugerencias difieren, se marca **conflicto** (ver `02_ARQUITECTURA…`).
