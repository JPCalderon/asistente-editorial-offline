"""Genera un artículo académico FICTICIO con errores deliberados para pruebas.

Uso: python pruebas/sinteticos/generar_articulo.py SALIDA.docx [TÍTULO]
Todo el contenido es inventado (autores, citas y referencias ficticias).
"""

import sys

import docx
from docx.shared import Pt

d = docx.Document()
t = d.add_paragraph()
titulo = sys.argv[2] if len(sys.argv) > 2 else "Territorios en disputa: un estudio ficticio sobre redes socio-ecológicas"
r = t.add_run(titulo)
r.bold = True
r.font.size = Pt(14)
d.add_paragraph("Ana Inventada (Universidad Imaginaria) · ana@ejemplo.org")
d.add_paragraph("Resumen. Este artículo  analiza, en la decada de los 90's , las redes "
                "inter-institucionales de una comunidad ficticia. La investigacion muestra que "
                "los actores tenia estrategias diversas.")
d.add_heading("Introducción", level=1)
p = d.add_paragraph("El concepto de ")
p.add_run("territorio").italic = True
p.add_run(" ha sido discutido ampliamente (Pérez, 2019). Los estudiantes presenta  resultados "
          "que solo pueden entenderse en relación con el contexto.")
d.add_paragraph("Como señala Gómez (2020), «la decada pasada fue un periodo de re-aprendizaje  "
                "institucional» (p. 45). Esta cita no debe modificarse.")
tabla = d.add_table(rows=2, cols=2)
tabla.cell(0, 0).text = "Año"
tabla.cell(0, 1).text = "Casos  registrados"
tabla.cell(1, 0).text = "2020"
tabla.cell(1, 1).text = "45 %"
d.add_heading("Referencias", level=1)
d.add_paragraph("Gómez, L. (2020). Instituciones imaginarias. Editorial Ficticia.")
d.add_paragraph("Pérez, M. (2019). Redes  y territorios. Revista Inventada, 3(2), 10-20.")
d.save(sys.argv[1])
print("Artículo ficticio generado:", sys.argv[1])
