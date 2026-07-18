@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo El programa aun no esta instalado. Ejecutando instalador...
  call instalar.bat
  if errorlevel 1 exit /b 1
)

".venv\Scripts\python.exe" main.py run
set EXIT_CODE=%ERRORLEVEL%

echo.
if not "%EXIT_CODE%"=="0" echo El programa termino con codigo %EXIT_CODE%.
pause
exit /b %EXIT_CODE%
