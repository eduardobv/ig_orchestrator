@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Preparando el entorno del prototipo, solo la primera vez...
    python -m venv .venv
    ".venv\Scripts\python.exe" -m pip install -q PySide6 pillow
)
start "" ".venv\Scripts\pythonw.exe" app.py
