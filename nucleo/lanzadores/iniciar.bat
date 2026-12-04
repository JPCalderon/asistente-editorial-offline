@echo off
rem Asistente editorial: iniciar (Windows). Doble clic para abrir.
cd /d "%~dp0"
if not exist "componentes\python\python\python.exe" (
  echo.
  echo No se encuentran los componentes del asistente.
  echo Probablemente se esta ejecutando desde DENTRO del archivo .zip.
  echo Clic derecho sobre el .zip, "Extraer todo...", y ejecuta iniciar.bat
  echo desde la carpeta extraida. Ver docs\GUIA_WINDOWS.md
  echo.
  pause
  exit /b 1
)
"componentes\python\python\python.exe" "nucleo\ea.py" iniciar --abrir
if errorlevel 1 pause
