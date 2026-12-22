@echo off
setlocal
set PYTHONUTF8=1
set "NATIV="
echo Disgaea 3 - preparar para o Project Nativ
echo.
if not "%~1"=="" call :testar "%~1"
if not defined NATIV call :testar "%~dp0.."
if not defined NATIV for /d %%A in ("%~dp0..\ProjectNativ*") do call :testar "%%~A"
if defined NATIV goto achou
echo Nao achei o Project Nativ ao lado da pasta port.
set "PASTA="
set /p "PASTA=Arraste a pasta ProjectNativ para esta janela e tecle Enter: "
if not defined PASTA goto falta
set "PASTA=%PASTA:"=%"
call :testar "%PASTA%"
if not defined NATIV goto falta

:achou
echo Project Nativ: "%NATIV%"
"%NATIV%\python\python.exe" "%~dp0preparar.py" --nativ "%NATIV%"
if errorlevel 1 echo Deu erro. O registro completo esta em port\preparar.log
echo.
pause
exit /b

:falta
echo ERRO: nao achei python\python.exe do Project Nativ nessa pasta.
echo Extraia o ProjectNativ-v0.1.6-windows.zip ao lado da pasta port e tente de novo.
pause
exit /b 1

:testar
if defined NATIV exit /b
if exist "%~1\python\python.exe" set "NATIV=%~1"
if defined NATIV exit /b
if exist "%~1\ProjectNativ\python\python.exe" set "NATIV=%~1\ProjectNativ"
exit /b
