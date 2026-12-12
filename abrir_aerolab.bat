@echo off
setlocal
set "ROOT=%~dp0"
if not exist "%ROOT%backend\.venv\Scripts\pythonw.exe" (
    echo Sincronizando dependencias do AeroLAB...
    uv sync --project "%ROOT%backend"
    if errorlevel 1 exit /b 1
)
start "" "%ROOT%backend\.venv\Scripts\pythonw.exe" "%ROOT%launcher.py"
