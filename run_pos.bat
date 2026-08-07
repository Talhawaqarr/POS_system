@echo off
REM ─────────────────────────────────────────────────────────────
REM  run_pos.bat  —  Launch J Corp POS without opening PyCharm
REM  Just double-click this file from Windows Explorer.
REM ─────────────────────────────────────────────────────────────

cd /d "%~dp0"

REM Clear stale compiled cache so new .py files are always used
IF EXIST "__pycache__" (
    rmdir /s /q "__pycache__"
)

REM Check if venv exists and use it, otherwise use system Python
IF EXIST ".venv\Scripts\pythonw.exe" (
    ".venv\Scripts\pythonw.exe" main.py
) ELSE IF EXIST "venv\Scripts\pythonw.exe" (
    "venv\Scripts\pythonw.exe" main.py
) ELSE (
    pythonw main.py
)
