# Arquitectura y contrato entre ramas

El trabajo de la etapa 0 avanza en dos ramas que se integran a través de este
contrato. Si una rama necesita cambiarlo, se actualiza este documento.

| Rama | Contenido |
|------|-----------|
| `claude/etapa0-nucleo` | Infraestructura: componentes con versiones fijadas y verificadas, preparación, iniciar/detener/estado, aislamiento, contenedor, paquete portable (`nucleo/`) |
| `claude/etapa0-frontend` | Aplicación web local: API y la interfaz (`app/`) |

## Estructura del repositorio

```
app/                 aplicación web (backend Python + interfaz)  ← frontend
  __main__.py        `python -m app` inicia el servidor web
  web/               archivos estáticos (HTML, CSS, JS, fuentes; sin internet)
nucleo/              instalación, arranque y empaquetado       ← núcleo
prototipo/           motor de revisión (revisar_docx.py), usado por app/
config/              configuración por defecto (políticas, perfiles, catálogo LT)
docs/                documentación (diseño en docs/diseno/)
pruebas/             pruebas automáticas (solo documentos ficticios)
articulos/           carpeta de ingreso de artículos (fuente «repositorio»)
```

## Contrato de ejecución

`nucleo` inicia los componentes en este orden y con estas variables:

| Variable | Significado | Valor por defecto |
|----------|-------------|-------------------|
| `EA_LT_URL` | Dirección de LanguageTool | `http://127.0.0.1:8081` |
| `EA_PUERTO` | Puerto de la app web (siempre en 127.0.0.1) | `8765` |
| `EA_DATOS` | Carpeta de datos del usuario | `datos/` en desarrollo; carpeta de usuario en el paquete |
| `EA_ARTICULOS` | Carpeta de ingreso «repositorio» (vacía = desactivada) | `articulos/` en desarrollo; desactivada en el paquete |
| `EA_CARPETA_INICIAL` | Carpeta local que se crea y agrega la primera vez | en el paquete: `Documentos/Asistente editorial` |
| `EA_HOST` | Dirección donde escucha la app | `127.0.0.1` (otra solo dentro del contenedor, en su red interna sin salida) |

1. LanguageTool: `java -cp languagetool-server.jar org.languagetool.server.HTTPServer --port <p>` (escucha solo en 127.0.0.1).
2. App: `python -m app` (lee las variables anteriores; escucha solo en 127.0.0.1).
3. La app expone `GET /api/estado` para que `nucleo` verifique que arrancó.

## Datos del usuario (`EA_DATOS`)

Separados del código; nunca se versionan en git.

```
expedientes/<id>/expediente.json      metadatos e historial de versiones
expedientes/<id>/versiones/vNNN_*.docx archivos inmutables (no se sobrescriben)
expedientes/<id>/revisiones/vNNN/      informe, observaciones y resumen de cada revisión
politicas/activa.json                  política vigente
politicas/historial/pNNN.json          cada guardado crea una versión nueva
```

## Usuarios

Por ahora no hay inicio de sesión: todas las operaciones se registran con el
usuario `local`. La API obtiene el usuario desde un único punto
(`usuario_actual()`), que es donde se conectará el inicio de sesión más
adelante.

## Diseño visual

Referencia: [`plantilla/referencia_estetica_plantilla.svg`](plantilla/referencia_estetica_plantilla.svg) (maqueta neutra).

| Uso | Color |
|-----|-------|
| Azul petróleo (principal, botones, títulos) | `#113d57` |
| Ocre (acento) | `#d59740` |
| Celeste | `#69a8ba` |
| Crema | `#f2e9d8` |
| Fondo general | `#f2f4f3` |
| Paneles | `#e4e8e2` |
| Texto principal | `#1d3138` |
| Texto secundario | `#585e5d` |

Tipografía: títulos con una serif de transición y textos de interfaz con una
sans serif neutra. La tipografía exacta de la referencia no está identificada:
se usa una aproximación libre, incluida en la app (sin descargas al usarla), y
se cambia en un solo lugar del CSS.
