# Plan de trabajo — asistente-editorial-offline

Documento vivo, con entradas fechadas. Las decisiones están en
[DECISIONES.md](DECISIONES.md); el estado técnico, en [TRASPASO.md](TRASPASO.md).

## Objetivo

Una herramienta **local y sin conexión** que lee un `.docx`, lo revisa con
LanguageTool, paquetes de reglas propios (APA 7, RAE, hoja de estilo de la
revista) y un perfil de formato, y devuelve una **copia** con control de
cambios y comentarios de Word, más un informe en el navegador. El original
nunca se modifica.

## Principios

| # | Principio | Cómo se comprueba |
|---|-----------|-------------------|
| P1 | El texto nunca sale de la computadora: sin IA, sin servicios externos, sin telemetría, sin internet al revisar | Todo escucha en `127.0.0.1`; prueba automática de aislamiento |
| P2 | El original queda intacto | Huella SHA-256 antes y después |
| P3 | Nada se aplica en silencio | Las reglas nuevas son comentario o alerta; las citas son zonas protegidas |
| P4 | No se declara revisado lo que no se analizó | El informe lista lo que quedó fuera |
| P5 | No se inventa normativa | Cada regla lleva su fuente; las no verificadas quedan apagadas |
| P6 | Datos de la persona usuaria separados del código | Carpeta de datos propia; actualizar no la pisa |

## Entradas

### 2026-12-04 · Primera versión pública

- Se copió el código sin historial y se adaptó a una revista ficticia (D-001).
- Se fijó una dependencia que rompía las pruebas (D-002).
- Pruebas: 75 pasan y 5 se omiten sin LanguageTool.
- Licencias: MIT para el código y CC BY 4.0 para los datos (D-003).
- Se entrega como repositorio local con un solo commit, sin remoto (D-004).
- Pruebas con LanguageTool 6.6 real (componentes descargados y verificados
  con `nucleo/preparar.py`, macOS arm64): 80 de 80 pasan. Recorrido en el
  navegador: 17 de 17 controles, sin peticiones fuera de `127.0.0.1`.
- Capturas nuevas con documentos ficticios en `docs/capturas/` (D-005).
- Pendiente: crear el repositorio público en GitHub y subirlo.
