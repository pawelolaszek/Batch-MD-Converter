@echo off
setlocal enabledelayedexpansion

:: Ensure working directory is the script's folder
cd /d "%~dp0"

echo ========================================================
echo   Starting Batch MD Converter (Windows Edition)
echo ========================================================
echo.

:: Check if Windows venv exists and has python.exe
if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Preparing Windows virtual environment...
    
    :: Remove incompatible venv (e.g. created on macOS or corrupted)
    if exist ".venv" (
        echo Cleaning existing incompatible virtual environment...
        rmdir /s /q ".venv"
    )

    :: Try standard python command
    python --version >nul 2>&1
    if !ERRORLEVEL! equ 0 (
        python -m venv .venv
    ) else (
        :: Try py launcher (standard on Windows)
        py -3 --version >nul 2>&1
        if !ERRORLEVEL! equ 0 (
            py -3 -m venv .venv
        ) else (
            echo [ERROR] Python is not found on your system!
            echo Please install Python 3.9+ from https://www.python.org/
            echo Be sure to check the box "Add Python to PATH" during installation.
            echo.
            pause
            exit /b 1
        )
    )

    if not exist ".venv\Scripts\python.exe" (
        echo [ERROR] Failed to create .venv\Scripts\python.exe!
        pause
        exit /b 1
    )

    echo [2/3] Installing required packages (PySide6, pypdf, python-docx, Pillow, striprtf)...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if !ERRORLEVEL! neq 0 (
        echo [ERROR] Failed to install dependencies.
        pause
        exit /b 1
    )
)

echo [3/3] Launching Batch MD Converter...
echo.
".venv\Scripts\python.exe" main.py %*

if !ERRORLEVEL! neq 0 (
    echo.
    echo Application exited with an error code: !ERRORLEVEL!
    pause
)
