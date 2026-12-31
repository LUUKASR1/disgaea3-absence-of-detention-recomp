@echo off
setlocal
set PYTHONUTF8=1
set "NATIV="
echo Disgaea 3 - ampliar as texturas salvas
echo.
if not "%~1"=="" call :testar "%~1"
if not defined NATIV call :testar "%~dp0.."
if not defined NATIV for /d %%A in ("%~dp0..\ProjectNativ*") do call :testar "%%~A"
if not defined NATIV call :testar "%~dp0ProjectNativ"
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
set "PYTHONPATH=%~dp0ferramentas\python"
"%NATIV%\python\python.exe" -c "import PIL" 2>nul
if not errorlevel 1 goto ampliar
echo Falta o Pillow, a biblioteca de imagens do Python. Ele sera baixado do pypi.org para port\ferramentas.
"%NATIV%\python\python.exe" -m pip install --only-binary :all: --target "%~dp0ferramentas\python" pillow==12.0.0
if errorlevel 1 echo Nao consegui instalar o Pillow.
:ampliar
"%NATIV%\python\python.exe" "%~dp0ampliar_texturas.py" --nativ "%NATIV%"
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
