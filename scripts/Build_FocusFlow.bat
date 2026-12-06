@echo off
chcp 65001 >nul
setlocal EnableExtensions
title Focus Flow - Release Build System
color 0b
cd /d "%~dp0\.."

echo.
echo  =============================================================
echo     ⚡ FOCUS FLOW - BUILD ^& EXPORT STANDALONE RELEASE
echo  =============================================================
echo.
echo  [1/4] Kiem tra moi truong dong goi (PyInstaller)...
python -m PyInstaller --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo  [*] Chua co PyInstaller, dang cai dat...
    pip install pyinstaller
    if %ERRORLEVEL% NEQ 0 (
        echo  [LOI] Khong the cai dat PyInstaller!
        pause
        exit /b 1
    )
)

echo.
echo  [2/4] Dang bien dich Focus Flow tu "packaging\Focus Flow.spec"...
python -m PyInstaller -y --clean --distpath "dist" --workpath "build" "packaging\Focus Flow.spec"
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo  [LOI] Bien dich PyInstaller that bai! Ma loi: %ERRORLEVEL%
    pause
    exit /b 1
)

if not exist "dist\Focus Flow\Focus Flow.exe" (
    echo.
    echo  [LOI] Khong tim thay "dist\Focus Flow\Focus Flow.exe" sau khi bien dich!
    pause
    exit /b 1
)

echo.
echo  [3/4] Dang sao chep tep cau hinh, trinh cap nhat va launcher doc lap...
copy /y "packaging\Focus Flow.exe.config" "dist\Focus Flow\Focus Flow.exe.config" >nul
if %ERRORLEVEL% NEQ 0 (
    echo  [LOI] Khong the sao chep Focus Flow.exe.config!
    pause
    exit /b 1
)

copy /y "packaging\Cap_Nhat_Focus_Flow.bat" "dist\Focus Flow\Cap_Nhat_Focus_Flow.bat" >nul
if %ERRORLEVEL% NEQ 0 (
    echo  [LOI] Khong the sao chep Cap_Nhat_Focus_Flow.bat!
    pause
    exit /b 1
)

if exist "assets\app_icon.ico" (
    copy /y "assets\app_icon.ico" "dist\Focus Flow\app_icon.ico" >nul
) else if exist "assets\focus_flow_v2.ico" (
    copy /y "assets\focus_flow_v2.ico" "dist\Focus Flow\app_icon.ico" >nul
)
if %ERRORLEVEL% NEQ 0 (
    echo  [LOI] Khong the sao chep app_icon.ico!
    pause
    exit /b 1
)

echo  [*] Dang tao launcher doc lap Chay_Focus_Flow.bat ^& Tao_Shortcut_Desktop.bat...
> "dist\Focus Flow\Chay_Focus_Flow.bat" echo @echo off
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo chcp 65001 ^>nul
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo setlocal
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo set "APP_DIR=%%~dp0"
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo if "%%APP_DIR:~-1%%"=="\" set "APP_DIR=%%APP_DIR:~0,-1%%"
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo set "EXE_PATH=%%APP_DIR%%\Focus Flow.exe"
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo.
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo if not exist "%%EXE_PATH%%" (
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo     echo [LOI] Khong tim thay "%%EXE_PATH%%".
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo     echo Vui long kiem tra lai thu muc giai nen hoac tai lai ban phat hanh.
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo     pause
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo     exit /b 1
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo )
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo.
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo if exist "%%EXE_PATH%%:Zone.Identifier" (
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo     set "FF_APP_DIR=%%APP_DIR%%"
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo     powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-ChildItem -LiteralPath $env:FF_APP_DIR -Recurse -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue" ^>nul 2^>^&1
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo )
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo.
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo cd /d "%%APP_DIR%%"
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo start "" "%%EXE_PATH%%"
>> "dist\Focus Flow\Chay_Focus_Flow.bat" echo exit /b 0
if %ERRORLEVEL% NEQ 0 (
    echo  [LOI] Khong the tao Chay_Focus_Flow.bat!
    pause
    exit /b 1
)

> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo @echo off
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo chcp 65001 ^>nul
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo setlocal
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo set "APP_DIR=%%~dp0"
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo if "%%APP_DIR:~-1%%"=="\" set "APP_DIR=%%APP_DIR:~0,-1%%"
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo.
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo set "FF_TARGET=%%APP_DIR%%\Focus Flow.exe"
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo set "FF_WORKDIR=%%APP_DIR%%"
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo set "FF_ICON=%%APP_DIR%%\app_icon.ico"
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo.
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo if not exist "%%FF_TARGET%%" (
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     echo [LOI] Khong tim thay "%%FF_TARGET%%".
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     pause
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     exit /b 1
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo )
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo.
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo if not exist "%%FF_ICON%%" (
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     if exist "%%APP_DIR%%\_internal\assets\app_icon.ico" (
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo         set "FF_ICON=%%APP_DIR%%\_internal\assets\app_icon.ico"
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     ) else (
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo         set "FF_ICON=%%FF_TARGET%%"
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     )
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo )
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo.
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo powershell -NoProfile -ExecutionPolicy Bypass -Command ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "$ErrorActionPreference = 'Stop';" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "$ws = New-Object -ComObject WScript.Shell;" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "$targets = @([Environment]::GetFolderPath('Desktop'), [System.IO.Path]::Combine($env:USERPROFILE, 'OneDrive', 'Desktop'), [System.IO.Path]::Combine($env:USERPROFILE, 'Desktop')) | Select-Object -Unique;" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "foreach ($d in $targets) {" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "    if ($d -and (Test-Path -LiteralPath $d)) {" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "        $old = Join-Path $d 'Focus Flow - Pomodoro 50-10.lnk';" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "        if (Test-Path -LiteralPath $old) { Remove-Item -LiteralPath $old -Force -ErrorAction SilentlyContinue };" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "        $s = $ws.CreateShortcut((Join-Path $d 'Focus Flow.lnk'));" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "        $s.TargetPath = $env:FF_TARGET;" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "        $s.WorkingDirectory = $env:FF_WORKDIR;" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "        $s.IconLocation = \"$($env:FF_ICON),0\";" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "        $s.Save();" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "    }" ^^
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     "}"
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo.
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo if %%ERRORLEVEL%% NEQ 0 (
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     echo [LOI] Khong the tao Shortcut Desktop!
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     pause
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo     exit /b 1
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo )
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo.
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo ie4uinit.exe -show ^>nul 2^>^&1
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo echo [OK] Da tao Shortcut Focus Flow ngoai Desktop!
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo pause
>> "dist\Focus Flow\Tao_Shortcut_Desktop.bat" echo exit /b 0
if %ERRORLEVEL% NEQ 0 (
    echo  [LOI] Khong the tao Tao_Shortcut_Desktop.bat!
    pause
    exit /b 1
)

if exist "build" rmdir /s /q "build" 2>nul

echo.
echo  [4/4] Xuat ban thanh cong!
echo.
echo  San pham doc lap nam tai: dist\Focus Flow\Focus Flow.exe
echo  =============================================================
echo.
pause
exit /b 0
