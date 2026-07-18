@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  call instalar.bat
  if errorlevel 1 exit /b 1
)

set /p COURSE=Escribe parte del nombre del curso (por ejemplo CALCULO o BASES DE DATOS): 
if "%COURSE%"=="" (
  echo [ERROR] Debes escribir un nombre.
  pause
  exit /b 1
)

".venv\Scripts\python.exe" main.py run --course "%COURSE%"
set EXIT_CODE=%ERRORLEVEL%
pause
exit /b %EXIT_CODE%
