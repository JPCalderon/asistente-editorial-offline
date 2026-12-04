#!/bin/bash
# Asistente editorial: iniciar (macOS). Doble clic en el Finder.
cd "$(dirname "$0")"
./componentes/python/python/bin/python3 nucleo/ea.py iniciar --abrir || read -p "Presioná Enter para cerrar"
