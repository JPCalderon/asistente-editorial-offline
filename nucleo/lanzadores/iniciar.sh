#!/bin/bash
# Asistente editorial: iniciar (Linux).
cd "$(dirname "$0")"
exec ./componentes/python/python/bin/python3 nucleo/ea.py iniciar --abrir
