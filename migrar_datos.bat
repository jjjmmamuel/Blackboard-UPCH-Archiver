@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ================================================
echo  Migrar sesion/configuracion desde una version anterior
 echo ================================================
set /p OLD=Arrastra aqui la carpeta de cualquier version anterior hasta la v0.5 y pulsa ENTER: 
set OLD=%OLD:"=%

if not exist "%OLD%" (
  echo [ERROR] La carpeta indicada no existe.
  pause
  exit /b 1
)

if exist "%OLD%\config.json" copy /Y "%OLD%\config.json" "%~dp0config.json" >nul
if exist "%OLD%\data" xcopy "%OLD%\data" "%~dp0data\" /E /I /H /Y >nul

echo Migracion terminada. No se copio ningun archivo de diagnostico.
pause
