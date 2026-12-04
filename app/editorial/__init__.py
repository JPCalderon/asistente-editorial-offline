"""Núcleo editorial (etapa 2 del proyecto, D-042).

Piezas:
  * modelo.py     modelo documental: párrafos clasificados, formato resuelto y
                  zonas protegidas.
  * reglas.py     esquema y ejecución de reglas en datos (palabra, regex, función).
  * paquetes.py   paquetes incluidos (APA7, RAE, FUNDEU) y propios (RE-ESTILO),
                  diccionarios y excepciones.
  * funciones.py  comprobaciones registradas que no se expresan con patrones
                  (citas ↔ referencias, estructura, prefijos, millares…).
  * formato.py    perfiles de formato: verificar y aplicar sobre una copia.
  * motor.py      orquesta todo lo anterior junto con LanguageTool.
  * comparar.py   comparación de versiones y reglas candidatas.
  * evaluar.py    evaluación con corpus etiquetado y con pares reales (local).

Nada de esto usa red ni modelos de aprendizaje automático: son reglas
deterministas y algoritmos convencionales.
"""
