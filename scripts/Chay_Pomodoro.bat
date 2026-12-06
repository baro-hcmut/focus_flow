@echo off
chcp 65001 >nul
setlocal
set "SCRIPT_DIR=%~dp0"
if "%SCRIPT_DIR:~-1%"=="\" set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"
for %%I in ("%SCRIPT_DIR%\..") do set "ROOT_DIR=%%~fI"
set "MAIN_PY=%ROOT_DIR%\main.py"

if not exist "%MAIN_PY%" (
    echo [LOI] Khong tim thay "%MAIN_PY%".
    pause
    exit /b 1
)

cd /d "%ROOT_DIR%"

if exist "%ROOT_DIR%\.venv\Scripts\pythonw.exe" (
    start "" "%ROOT_DIR%\.venv\Scripts\pythonw.exe" "%MAIN_PY%"
    exit /b 0
)
if exist "%ROOT_DIR%\venv\Scripts\pythonw.exe" (
    start "" "%ROOT_DIR%\venv\Scripts\pythonw.exe" "%MAIN_PY%"
    exit /b 0
)

where pythonw >nul 2>&1
if %ERRORLEVEL% equ 0 (
    start "" pythonw "%MAIN_PY%"
    exit /b 0
)

where pyw >nul 2>&1
if %ERRORLEVEL% equ 0 (
    start "" pyw "%MAIN_PY%"
    exit /b 0
)

where python >nul 2>&1
if %ERRORLEVEL% equ 0 (
    start "" python "%MAIN_PY%"
    exit /b 0
)

where py >nul 2>&1
if %ERRORLEVEL% equ 0 (
    start "" py "%MAIN_PY%"
    exit /b 0
)

echo [LOI] Khong tim thay Python (pythonw/pyw/python/py) trong PATH.
pause
exit /b 1
