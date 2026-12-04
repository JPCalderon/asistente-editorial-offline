# 7. Análisis comparativo de versiones (propuesta)

Retoma D-009. Procesamiento local, sin IA ni aprendizaje automático, con algoritmos convencionales de diferencias.

## 7.1. Comparación de un par original–corregido

1. **Alineación de párrafos** entre las dos versiones, por similitud: algoritmo de diferencias sobre secuencias (`difflib`, biblioteca estándar de Python) con umbral de similitud.
2. **Diferencias dentro de cada par de párrafos:** a nivel de palabras y luego de caracteres.
3. **Clasificación de cada diferencia**, con reglas explícitas:
   - **ortotipográfica:** solo cambian espacios o signos;
   - **ortográfica:** tilde o letra, con distancia de edición pequeña y la misma palabra base;
   - **puntuación;**
   - **mayúsculas;**
   - **sustitución léxica:** palabra por palabra;
   - **inserción o eliminación;**
   - **formato:** comparando los *runs*;
   - **reformulación:** muchos cambios en un mismo segmento.

   Se separan las intervenciones **pequeñas y sistematizables** de las **reformulaciones**, que no se usan para proponer reglas.
4. **Resultado:** un informe local con contextos, que tiene fragmentos y por lo tanto queda solo en tu equipo, y un **resumen agregado** sin texto.

## 7.2. Patrones entre varios pares

- **Normalización:** cada diferencia pequeña se convierte en un **patrón** («X → Y»), por ejemplo «25%» → «25 %», «et. al.» → «et al.» o «años '90» → «años 90». Cuando es seguro, se generaliza con una expresión, como «cifra + % pegado».
- **Conteos:** frecuencia, cantidad de artículos en que aparece y proporción de aplicación. Esto último dice si siempre que aparecía «X» se corrigió.
- **Candidatas:** se proponen los patrones con frecuencia mínima y aplicación consistente.

## 7.3. Validación de candidatas (§10.3)

Desde la interfaz se puede:
1. ver el patrón, su frecuencia y sus ejemplos (locales);
2. **descartarlo**, **modificarlo** o **clasificarlo**: patrón observado, preferencia editorial o norma verificada (con fuente);
3. agregar excepciones;
4. **probarlo** contra los ejemplos;
5. **aprobarlo**: pasa a RE-ESTILO como regla nueva, con acción «comentario».

**Nada entra solo al repertorio activo.** No se entrena ningún modelo.

## 7.4. Privacidad

- La comparación se ejecuta en tu computadora.
- El agente de desarrollo solo recibe, si decidís compartirlo, el **resumen agregado**: tipos de cambio y frecuencias, sin texto.
- Los patrones aprobados como reglas no contienen fragmentos de los artículos: son formas generales.
