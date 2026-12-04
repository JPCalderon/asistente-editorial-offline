#!/bin/bash
# Asistente editorial: detener (Linux).
cd "$(dirname "$0")"
exec ./componentes/python/python/bin/python3 nucleo/ea.py detener
