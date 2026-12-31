@echo off
setlocal
set PYTHONUTF8=1
set "NATIV="
set "FONTE="
echo Disgaea 3 - preparar para o Project Nativ
echo.
echo Dica: arraste o dump (europeu PCSB00098 ou americano PCSE00022), ISO/ZIP/VPK ou a atualizacao .pkg sobre este .bat.
echo.
if not "%~1"=="" call :testar "%~1"
if not "%~1"=="" if not defined NATIV set "FONTE=%~1"
if not "%~2"=="" call :testar "%~2"
if not "%~2"=="" if defined NATIV if not defined FONTE set "FONTE=%~2"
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
if defined FONTE goto com_fonte
if exist "%~dp0..\PCSB00098\Data\START.dat" goto preparar
if exist "%~dp0PCSB00098\Data\START.dat" goto preparar
if exist "%~dp0..\PCSE00022\Data\START.dat" goto preparar
if exist "%~dp0PCSE00022\Data\START.dat" goto preparar
if exist "%~dp0..\PCSB00098.iso" goto preparar
if exist "%~dp0..\PCSB00098.zip" goto preparar
if exist "%~dp0..\PCSB00098.vpk" goto preparar
call :tem_arquivo "%~dp0..\*.iso"
if not errorlevel 1 goto preparar
call :tem_arquivo "%~dp0..\*.zip"
if not errorlevel 1 goto preparar
call :tem_arquivo "%~dp0..\*.vpk"
if not errorlevel 1 goto preparar
call :tem_arquivo "%~dp0*.iso"
if not errorlevel 1 goto preparar
call :tem_arquivo "%~dp0*.zip"
if not errorlevel 1 goto preparar
call :tem_arquivo "%~dp0*.vpk"
if not errorlevel 1 goto preparar
echo.
echo Nao achei o dump (PCSB00098 ou PCSE00022) nem ISO/ZIP/VPK ao lado (ou dentro) do port.
set "PASTA="
set /p "PASTA=Arraste a pasta do dump ou o arquivo ISO/ZIP/VPK/PKG para esta janela (ou tecle Enter para cancelar): "
if not defined PASTA goto preparar
set "PASTA=%PASTA:"=%"
set "FONTE=%PASTA%"

:preparar
if defined FONTE goto com_fonte
"%NATIV%\python\python.exe" "%~dp0preparar.py" --nativ "%NATIV%"
goto feito

:com_fonte
"%NATIV%\python\python.exe" "%~dp0preparar.py" --nativ "%NATIV%" --dump "%FONTE%"

:feito
if errorlevel 1 echo Deu erro. O registro completo esta em port\preparar.log
echo.
pause
exit /b

:falta
echo ERRO: nao achei python\python.exe do Project Nativ nessa pasta.
echo Extraia o ProjectNativ-v0.1.6-windows.zip ao lado da pasta port e tente de novo.
pause
exit /b 1

:tem_arquivo
dir /b "%~1" >nul 2>nul
exit /b %errorlevel%

:testar
if defined NATIV exit /b
if exist "%~1\python\python.exe" set "NATIV=%~1"
if defined NATIV exit /b
if exist "%~1\ProjectNativ\python\python.exe" set "NATIV=%~1\ProjectNativ"
exit /b