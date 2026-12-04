# Instrucciones para agentes de código

Asistente editorial local y sin conexión para revistas académicas, configurado
para una revista ficticia, *Revista de Ejemplo*. Antes de trabajar, leé
**[`docs/TRASPASO.md`](docs/TRASPASO.md)**: estado actual, mapa del código,
cómo probar, próximos pasos y trampas conocidas.

## Reglas que no se negocian

1. **Artículos reales: nunca.** Ni artículos reales ni fragmentos en el
   repositorio, las ramas, las pruebas, los registros, los paquetes o el
   historial. Desarrollá solo con documentos **ficticios generados por
   código** (`pruebas/sinteticos/generar_articulo.py`). Para evaluar con
   artículos reales se usan herramientas que la persona usuaria corre en su
   PC y que devuelven **solo conteos**.
2. **Sin IA en el producto.** Las comprobaciones son deterministas
   (LanguageTool y reglas propias). No agregues modelos, servicios de IA ni
   APIs externas, y nada que use la red durante una revisión. Todo funciona
   sin conexión, en `127.0.0.1`. Sin telemetría.
3. **Sin operaciones destructivas ni irreversibles sin autorización expresa**:
   reescribir historial, `push --force`, borrar ramas o etiquetas, publicar
   versiones (Releases), fusionar PR.
4. **Todo se documenta en `docs/`.** Cada decisión va como entrada nueva en
   `docs/DECISIONES.md` (D-007 en adelante), indicando quién decidió. Si
   cambia el estado, se agrega una entrada fechada en `docs/PLAN.md`. Los
   documentos históricos no se reescriben: se agregan entradas o erratas.
5. **Idioma:** español rioplatense, en la documentación, la interfaz y los
   mensajes de commit.
6. **Fuentes:** APA según normas-apa.org (pública; no es de la APA), derivando
   reglas solo de instrucciones explícitas; RAE desde rae.es. **FundéuRAE
   bloquea el acceso automatizado: no lo consultes.** Sus reglas quedan
   apagadas hasta que una persona las verifique.
7. **Dependencias con versión fijada y huella SHA-256**, descargadas solo de
   orígenes oficiales.
8. **Nada de identidad real:** ni nombres, logos o normas de revistas reales
   sin permiso, ni datos personales. Usá autores inventados
   (p. ej., «Ana Inventada», `ana@ejemplo.org`).

## Probar antes de proponer un cambio

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest pruebas/ -q          # sin LanguageTool: algunas se omiten
```

Con LanguageTool real y sin red, en Linux: ver `docs/TRASPASO.md` §4.
