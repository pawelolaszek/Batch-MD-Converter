@echo off
setlocal enabledelayedexpansion

:: Ensure working directory is the script's folder
cd /d "%~dp0"

echo ========================================================
echo   Batch MD Converter - Windows Standalone EXE Builder
echo ========================================================
echo.

:: 1. Check / Create Windows venv
if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Preparing Windows virtual environment...
    if exist ".venv" (
        echo Cleaning existing incompatible virtual environment...
        rmdir /s /q ".venv"
    )

    python --version >nul 2>&1
    if !ERRORLEVEL! equ 0 (
        python -m venv .venv
    ) else (
        py -3 --version >nul 2>&1
        if !ERRORLEVEL! equ 0 (
            py -3 -m venv .venv
        ) else (
            echo [ERROR] Python is not found on your system!
            echo Please install Python 3.9+ from https://www.python.org/
            echo Be sure to check the box "Add Python to PATH" during installation.
            pause
            exit /b 1
        )
    )
) else (
    echo [1/4] Windows virtual environment ready.
)

:: 2. Install dependencies
echo [2/4] Installing dependencies & PyInstaller...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
".venv\Scripts\python.exe" -m pip install pyinstaller

if !ERRORLEVEL! neq 0 (
    echo [ERROR] Dependency installation failed.
    pause
    exit /b 1
)

:: 3. Clean previous build artifacts
echo [3/4] Cleaning previous build folders...
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"

:: 4. Build standalone Windows executable
echo [4/4] Building standalone BatchMDConverter.exe...
".venv\Scripts\pyinstaller.exe" --noconfirm --onedir --windowed ^
    --name "BatchMDConverter" ^
    --add-data "batch_converter;batch_converter" ^
    main.py

if !ERRORLEVEL! neq 0 (
    echo.
    echo [ERROR] PyInstaller compilation failed!
    pause
    exit /b 1
)

echo.
echo ========================================================
echo   BUILD SUCCESSFUL!
echo ========================================================
echo Standalone executable created at:
echo   dist\BatchMDConverter\BatchMDConverter.exe
echo.
pause
