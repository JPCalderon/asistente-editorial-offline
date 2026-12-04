@echo off
rem Iniciar el asistente DESDE ESTA COPIA DEL REPOSITORIO (Windows).
rem Para el paquete descargado de Releases se usa iniciar.bat.
rem Ver docs\GUIA_DESARROLLO_WINDOWS.md
call "%~dp0nucleo\desarrollo.bat" iniciar --abrir
if errorlevel 1 pause
