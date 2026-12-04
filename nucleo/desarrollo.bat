@echo off
rem Asistente editorial desde una COPIA DEL REPOSITORIO (Windows).
rem Lo usan iniciar-desarrollo.bat y detener-desarrollo.bat (en la raiz).
rem Uso: nucleo\desarrollo.bat iniciar [--abrir]  |  nucleo\desarrollo.bat detener
rem
rem Los componentes (LanguageTool, Java, Python) NO estan en el repositorio:
rem se usan los de un paquete ya descomprimido. La ruta se pide una vez y se
rem guarda en "componentes.local" (no se sube al repositorio).
rem Los datos van a %APPDATA%\AsistenteEditorial-desarrollo, separados de los
rem del paquete. Ver docs\GUIA_DESARROLLO_WINDOWS.md
setlocal EnableExtensions
cd /d "%~dp0.."
set "ACCION=%~1"
set "EXTRA=%~2"
set "CONF=componentes.local"
set "COMP="
if defined EA_COMPONENTES set "COMP=%EA_COMPONENTES%"
if not defined COMP if exist "componentes\python\python\python.exe" set "COMP=%CD%\componentes"
if not defined COMP if exist "%CONF%" set /p COMP=<"%CONF%"

:probar
if not defined COMP goto preguntar
if exist "%COMP%\python\python\python.exe" goto listo
if exist "%COMP%\componentes\python\python\python.exe" (
  set "COMP=%COMP%\componentes"
  goto listo
)
echo.
echo No se encuentran los componentes en:
echo   %COMP%
set "COMP="

:preguntar
echo.
echo Para usar el asistente desde el repositorio hacen falta los componentes
echo de un paquete ya descomprimido (la carpeta asistente-editorial-windows-x64).
echo Pega su ruta y apreta Enter (por ejemplo C:\Users\nombre\Downloads\asistente-editorial-windows-x64).
echo Para salir, apreta Enter sin escribir nada.
set "COMP="
set /p "COMP=Ruta: "
if not defined COMP exit /b 1
set "COMP=%COMP:"=%"
goto probar

:listo
> "%CONF%" echo %COMP%
set "EA_COMPONENTES=%COMP%"
if not defined EA_DATOS set "EA_DATOS=%APPDATA%\AsistenteEditorial-desarrollo"
echo Componentes: %EA_COMPONENTES%
echo Datos:       %EA_DATOS%
"%COMP%\python\python\python.exe" nucleo\ea.py %ACCION% %EXTRA%
exit /b %errorlevel%
