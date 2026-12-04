# 6. Verificación y normalización de formato (paquete RE-FORMATO)

> Propuesta, pendiente de aprobación.

## 6.1. Perfil de formato editable

Hoy los valores de formato están **fijos en el código** (`verificar_formato`). Pasan a un **perfil de formato** (JSON), editable desde la interfaz, con historial y la posibilidad de duplicarlo, exportarlo e importarlo.

**Valores iniciales:** solo los que fijan las normas para autores de la revista; en este repositorio, las **normas ficticias** de [`../plantilla/NORMAS_FICTICIAS_PLANTILLA.md`](../plantilla/NORMAS_FICTICIAS_PLANTILLA.md). **Lo que las normas no definen queda «sin definir»**, y lo que está sin definir no genera observaciones (§9).

| Elemento | Definido por la revista | Sin definir (no se verifica hasta que se complete) |
|----------|-------------------------|---------------------------------------------------|
| Página | A4; márgenes de 2,5 cm | Orientación (se asume vertical solo para informar) |
| Texto normal | Arial 11, alineado a la izquierda sin justificar, interlineado 1,5, sangría de primera línea de 1,25 cm, sin espaciado antes ni después | — |
| Título del artículo | Centrado, negrita, Arial 14 | Espaciado |
| Encabezado de nivel 1 | Izquierda, negrita, Arial 11 | Espaciado |
| Encabezado de nivel 2 | Izquierda, cursiva, Arial 11 | Espaciado |
| Niveles 3 a 5 | — | Todo |
| Citas en bloque | (APA: sangría izquierda de 1,27 cm) | Tipografía, tamaño, interlineado, espaciado. Hace falta una **decisión** si se toman los de APA |
| Notas al pie | Numeración automática | Tipografía, tamaño, interlineado |
| Referencias | Arial 11, sangría francesa de 1,25 cm | Formato del encabezado «Referencias», espaciado |
| Resumen | 100 a 250 palabras | Formato |
| Palabras clave | 3 a 6 | Formato |
| Extensión | 4000 a 7000 palabras, con notas y referencias | — |
| Otros | Evitar subrayados, mayúsculas sostenidas, numeración manual de encabezados, columnas y cuadros de texto | — |

## 6.2. Clasificación de elementos (§9.2)

Forma parte del **modelo documental** (etapa 1). Para cada párrafo:
1. **Estilo de Word** (Título, Título 1, Cita, Bibliografía…), cuando está presente.
2. **Formato resuelto:** formato directo → estilo → estilo base → valores por defecto del documento. El prototipo actual solo lo hace en parte.
3. **Heurísticas cuando no hay estilos.** Es el caso del artículo de la prueba 01, que usa solo formato directo. Ejemplos:
   - el **título** es el primer párrafo con texto, centrado o de tamaño mayor;
   - un **encabezado** es un párrafo corto, sin punto final, en negrita o cursiva y seguido de texto;
   - una **cita en bloque** tiene una sangría izquierda mayor que el cuerpo;
   - una **referencia** está después de un encabezado «Referencias» y tiene la forma de autor y año;
   - el **resumen** y las **palabras clave** se reconocen por sus etiquetas («Resumen», «Palabras clave»).
4. **Certeza** (alta, media o baja). Lo incierto se muestra para que lo confirmes o corrijas, y **no se aplican correcciones sobre una clasificación dudosa**.

## 6.3. Modalidades (§9.3)

1. **Verificar:** observaciones de formato, con el valor encontrado y el esperado, por elemento.
2. **Aplicar** las correcciones que selecciones, en una **copia nueva** (versión nueva del expediente):
   - **se modifican solo propiedades de párrafo y de tipografía base**: fuente, tamaño, interlineado, sangrías, alineación, espaciado;
   - **se preservan** cursivas, negritas, superíndices, subíndices, versalitas, enlaces y campos de los *runs*. Al cambiar la fuente base solo se cambia `rFonts`, sin quitar `i`, `b` ni `vertAlign`;
   - siempre que sea posible, se aplica **por estilo** (definiendo los estilos de Word) en lugar de formato directo párrafo por párrafo.

   **Criterio de aceptación:** tras aplicar, el texto es idéntico al de la versión anterior, y la cantidad de *runs* con cursiva, negrita y superíndice se conserva.

## 6.4. Conflictos entre APA y la revista

El perfil editorial registra explícitamente las resoluciones. Por defecto, **las normas de la revista prevalecen sobre APA en el formato** (K1 en el inventario APA), porque el PDF dice que APA se aplica «para las citas y referencias». **Esta resolución requiere tu confirmación.**
