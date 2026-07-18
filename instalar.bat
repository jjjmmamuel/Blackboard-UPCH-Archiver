@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ================================================
echo   Instalador - Blackboard UPCH Archiver
echo ================================================

where py >nul 2>nul
if errorlevel 1 (
  echo [ERROR] No se encontro Python.
  echo Instala Python 3.11 o superior desde python.org y marca "Add Python to PATH".
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/4] Creando entorno virtual...
  py -m venv .venv
  if errorlevel 1 goto :error
) else (
  echo [1/4] Entorno virtual ya existente.
)

echo [2/4] Actualizando pip...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error

echo [3/4] Instalando dependencias...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo [4/4] Instalando Chromium para Playwright...
".venv\Scripts\python.exe" -m playwright install chromium
if errorlevel 1 goto :error

echo.
echo Instalacion completada.
echo Ejecuta ahora: ejecutar.bat
pause
exit /b 0

:error
echo.
echo [ERROR] La instalacion no pudo completarse.
pause
exit /b 1
