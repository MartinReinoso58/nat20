@echo off
rem Abre Nat20: arranca el motor y la interfaz en el navegador.
rem Doble clic y listo. Mientras uses Nat20, deja esta ventana abierta
rem (puede estar minimizada). Para cerrar Nat20, cerra esta ventana.
chcp 65001 >nul
title Nat20
cd /d "%~dp0"

where uv >nul 2>nul
if not errorlevel 1 goto abrir
if exist "%USERPROFILE%\.local\bin\uv.exe" goto ruta
echo Preparando Nat20 por primera vez. Puede tardar unos minutos...
powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
:ruta
set "PATH=%USERPROFILE%\.local\bin;%PATH%"

:abrir
echo Abriendo Nat20 en el navegador...
echo No cierres esta ventana mientras uses Nat20.
uv run --package nat20-bridge nat20-bridge --edicion 2014 --abrir
if errorlevel 1 (
  echo.
  echo Algo salio mal al abrir Nat20. Saca una foto de esta ventana y mandasela a Claude.
  pause
)
