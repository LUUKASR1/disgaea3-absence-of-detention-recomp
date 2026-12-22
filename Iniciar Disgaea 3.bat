@echo off
setlocal
set "PORT=%~dp0"
for %%D in ("%PORT%..\ProjectNativ*\ProjectNativ\python\pythonw.exe") do (
  if exist "%%~fD" (
    start "" "%%~fD" "%PORT%iniciar.py"
    exit /b 0
  )
)
where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw "%PORT%iniciar.py"
  exit /b 0
)
echo Python com Tkinter nao encontrado. Extraia o Project Nativ ao lado da pasta port.
pause
