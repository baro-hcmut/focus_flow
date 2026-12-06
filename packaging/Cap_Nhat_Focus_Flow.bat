@echo off
chcp 65001 >nul
setlocal EnableExtensions
title Focus Flow - Trình Cập Nhật Tự Động 1-Click
color 0b

echo ======================================================================
echo             FOCUS FLOW • TRÌNH CẬP NHẬT TỰ ĐỘNG (1-CLICK)
echo ======================================================================
echo.

set "REPO=baro-hcmut/focus_flow"
set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"
set "SELF_BAT=%~f0"

set "TEMP_DIR=%TEMP%\focus_flow_auto_update"
set "RELEASE_INFO=%TEMP%\focus_flow_release_info.txt"
set "ZIP_FILE=%TEMP_DIR%\update.zip"
set "EXTRACT_DIR=%TEMP_DIR%\extracted"
set "BACKUP_DIR=%TEMP%\focus_flow_backup"

set "FF_REPO=%REPO%"
set "FF_APP_DIR=%APP_DIR%"
set "FF_RELEASE_INFO=%RELEASE_INFO%"
set "FF_ZIP_FILE=%ZIP_FILE%"
set "FF_EXTRACT_DIR=%EXTRACT_DIR%"
set "FF_BACKUP_DIR=%BACKUP_DIR%"
set "FF_SELF_BAT=%SELF_BAT%"

echo [*] Đang kiểm tra phiên bản mới nhất từ GitHub...
del "%RELEASE_INFO%" 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12;" ^
    "try {" ^
    "    $uri = \"https://api.github.com/repos/$($env:FF_REPO)/releases/latest\";" ^
    "    $release = Invoke-RestMethod -Uri $uri -Headers @{'User-Agent'='FocusFlow-Updater'; 'Accept'='application/vnd.github+json'} -TimeoutSec 15;" ^
    "    $tag = [string]$release.tag_name;" ^
    "    $asset = $release.assets | Where-Object { $_.name -like '*.zip' } | Select-Object -First 1;" ^
    "    if (-not $asset -or [string]::IsNullOrWhiteSpace($asset.browser_download_url)) { throw 'Không tìm thấy file .zip phát hành trên GitHub.' };" ^
    "    $lines = @(\"TAG=$tag\", \"URL=$($asset.browser_download_url)\", \"NAME=$($asset.name)\");" ^
    "    [System.IO.File]::WriteAllLines($env:FF_RELEASE_INFO, $lines, (New-Object System.Text.UTF8Encoding($false)));" ^
    "} catch {" ^
    "    Write-Host \"[!] Lỗi GitHub API: $($_.Exception.Message)\";" ^
    "    exit 1;" ^
    "}"

if %ERRORLEVEL% NEQ 0 (
    echo [!] Không thể kiểm tra bản cập nhật từ GitHub. Vui lòng kiểm tra lại kết nối mạng.
    del "%RELEASE_INFO%" 2>nul
    echo.
    pause
    exit /b 1
)

if not exist "%RELEASE_INFO%" (
    echo [!] Không nhận được thông tin phiên bản từ GitHub.
    echo.
    pause
    exit /b 1
)

set "LATEST_TAG="
set "DOWNLOAD_URL="
set "ASSET_NAME="
for /f "usebackq tokens=1,* delims==" %%A in ("%RELEASE_INFO%") do (
    if "%%A"=="TAG" set "LATEST_TAG=%%B"
    if "%%A"=="URL" set "DOWNLOAD_URL=%%B"
    if "%%A"=="NAME" set "ASSET_NAME=%%B"
)
del "%RELEASE_INFO%" 2>nul

if not defined DOWNLOAD_URL (
    echo [!] Không tìm thấy đường dẫn tải gói .zip hợp lệ trên GitHub.
    echo.
    pause
    exit /b 1
)

set "FF_DOWNLOAD_URL=%DOWNLOAD_URL%"

echo [+] Phiên bản mới nhất trên GitHub: %LATEST_TAG% (%ASSET_NAME%)
echo [+] Đang chuẩn bị thư mục tạm...

if exist "%TEMP_DIR%" (
    rmdir /s /q "%TEMP_DIR%"
    if %ERRORLEVEL% NEQ 0 (
        echo [!] Không thể dọn thư mục tạm: "%TEMP_DIR%"
        pause
        exit /b 1
    )
)
mkdir "%TEMP_DIR%"
if %ERRORLEVEL% NEQ 0 (
    echo [!] Không thể tạo thư mục tạm: "%TEMP_DIR%"
    pause
    exit /b 1
)

echo [*] Đang tải bản cập nhật %LATEST_TAG% (Vui lòng chờ trong giây lát)...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12;" ^
    "$ProgressPreference = 'Continue';" ^
    "try {" ^
    "    Invoke-WebRequest -Uri $env:FF_DOWNLOAD_URL -OutFile $env:FF_ZIP_FILE -UserAgent 'FocusFlow-Updater' -UseBasicParsing -TimeoutSec 120;" ^
    "} catch {" ^
    "    Write-Host \"[!] Lỗi khi tải file: $($_.Exception.Message)\";" ^
    "    exit 1;" ^
    "}"

if %ERRORLEVEL% NEQ 0 (
    echo [!] Tải gói cập nhật thất bại. Ứng dụng hiện tại vẫn được giữ nguyên.
    rmdir /s /q "%TEMP_DIR%" 2>nul
    echo.
    pause
    exit /b 1
)

if not exist "%ZIP_FILE%" (
    echo [!] Lỗi: Không tìm thấy file zip sau khi tải ("%ZIP_FILE%").
    rmdir /s /q "%TEMP_DIR%" 2>nul
    echo.
    pause
    exit /b 1
)

echo [*] Đang giải nén tập tin...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "try {" ^
    "    Expand-Archive -LiteralPath $env:FF_ZIP_FILE -DestinationPath $env:FF_EXTRACT_DIR -Force;" ^
    "} catch {" ^
    "    Write-Host \"[!] Lỗi giải nén ZIP: $($_.Exception.Message)\";" ^
    "    exit 1;" ^
    "}"

if %ERRORLEVEL% NEQ 0 (
    echo [!] Giải nén gói cập nhật thất bại (file tải về có thể bị hỏng).
    rmdir /s /q "%TEMP_DIR%" 2>nul
    echo.
    pause
    exit /b 1
)

echo [*] Đang xác minh gói cập nhật...
set "PAYLOAD_FILE=%TEMP_DIR%\payload_dir.txt"
set "FF_PAYLOAD_FILE=%PAYLOAD_FILE%"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "try {" ^
    "    $exe = Get-ChildItem -LiteralPath $env:FF_EXTRACT_DIR -Filter 'Focus Flow.exe' -File -Recurse | Select-Object -First 1;" ^
    "    if (-not $exe) { throw 'Không tìm thấy \"Focus Flow.exe\" trong gói giải nén.' };" ^
    "    [System.IO.File]::WriteAllText($env:FF_PAYLOAD_FILE, $exe.Directory.FullName, (New-Object System.Text.UTF8Encoding($false)));" ^
    "} catch {" ^
    "    Write-Host \"[!] Lỗi xác minh gói cập nhật: $($_.Exception.Message)\";" ^
    "    exit 1;" ^
    "}"

if %ERRORLEVEL% NEQ 0 (
    echo [!] Gói cập nhật không hợp lệ (thiếu "Focus Flow.exe"). Đã hủy cập nhật để bảo vệ ứng dụng hiện tại.
    rmdir /s /q "%TEMP_DIR%" 2>nul
    echo.
    pause
    exit /b 1
)

set "PAYLOAD_DIR="
for /f "usebackq delims=" %%P in ("%PAYLOAD_FILE%") do set "PAYLOAD_DIR=%%P"
if not defined PAYLOAD_DIR (
    echo [!] Không xác định được thư mục chứa "Focus Flow.exe" sau khi giải nén.
    rmdir /s /q "%TEMP_DIR%" 2>nul
    echo.
    pause
    exit /b 1
)
if not exist "%PAYLOAD_DIR%\Focus Flow.exe" (
    echo [!] Không tìm thấy "%PAYLOAD_DIR%\Focus Flow.exe".
    rmdir /s /q "%TEMP_DIR%" 2>nul
    echo.
    pause
    exit /b 1
)
set "FF_PAYLOAD_DIR=%PAYLOAD_DIR%"

echo [+] Đã xác minh gói cài đặt hợp lệ.
echo [*] Đang đóng Focus Flow (nếu đang chạy)...
taskkill /f /im "Focus Flow.exe" >nul 2>&1
timeout /t 2 /nobreak >nul

echo [*] Đang kiểm tra quyền ghi và cài đặt bản mới...
echo     (Dữ liệu người dùng tại %%LOCALAPPDATA%%\FocusFlow\ được bảo toàn an toàn)

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "$appDir = [System.IO.Path]::GetFullPath($env:FF_APP_DIR);" ^
    "$payloadDir = [System.IO.Path]::GetFullPath($env:FF_PAYLOAD_DIR);" ^
    "$backupDir = $env:FF_BACKUP_DIR;" ^
    "$selfBat = [System.IO.Path]::GetFullPath($env:FF_SELF_BAT);" ^
    "$inPlaceBat = [System.IO.Path]::GetFullPath((Join-Path $appDir 'Cap_Nhat_Focus_Flow.bat'));" ^
    "$isInPlaceUpdater = [string]::Equals($selfBat, $inPlaceBat, [System.StringComparison]::OrdinalIgnoreCase);" ^
    "try {" ^
    "    $probe = Join-Path $appDir '.ff_write_probe.tmp';" ^
    "    [System.IO.File]::WriteAllText($probe, 'ok');" ^
    "    Remove-Item -LiteralPath $probe -Force;" ^
    "} catch {" ^
    "    Write-Host \"[!] Không có quyền ghi vào thư mục cài đặt: $appDir\";" ^
    "    Write-Host '    Nếu bạn cài vào Program Files, hãy bấm chuột phải chọn Run as administrator.';" ^
    "    Write-Host \"    Chi tiết: $($_.Exception.Message)\";" ^
    "    exit 1;" ^
    "}" ^
    "try {" ^
    "    if (Test-Path -LiteralPath $backupDir) { Remove-Item -LiteralPath $backupDir -Recurse -Force };" ^
    "    $legacyCfg = Join-Path $appDir 'config.json';" ^
    "    $backupCfg = Join-Path $backupDir 'config.json';" ^
    "    if (Test-Path -LiteralPath $legacyCfg) {" ^
    "        New-Item -ItemType Directory -Path $backupDir -Force | Out-Null;" ^
    "        Copy-Item -LiteralPath $legacyCfg -Destination $backupCfg -Force;" ^
    "    }" ^
    "    $items = Get-ChildItem -LiteralPath $payloadDir -Force;" ^
    "    foreach ($item in $items) {" ^
    "        if ($isInPlaceUpdater -and [string]::Equals($item.Name, 'Cap_Nhat_Focus_Flow.bat', [System.StringComparison]::OrdinalIgnoreCase)) {" ^
    "            continue;" ^
    "        }" ^
    "        Copy-Item -LiteralPath $item.FullName -Destination $appDir -Recurse -Force;" ^
    "    }" ^
    "    if (Test-Path -LiteralPath $backupCfg) {" ^
    "        Copy-Item -LiteralPath $backupCfg -Destination $legacyCfg -Force;" ^
    "    }" ^
    "    Get-ChildItem -LiteralPath $appDir -Recurse -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue;" ^
    "} catch {" ^
    "    Write-Host '[!] Lỗi khi sao chép tệp cập nhật (có thể tệp đang bị khóa bởi ứng dụng khác hoặc thiếu quyền ghi).';" ^
    "    Write-Host \"    Chi tiết: $($_.Exception.Message)\";" ^
    "    exit 1;" ^
    "}"

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [!] CẬP NHẬT THẤT BẠI! Vui lòng đóng hoàn toàn Focus Flow (kể cả trong khay hệ thống) hoặc chạy bằng quyền Administrator.
    echo [*] Dữ liệu cấu hình của bạn tại %%LOCALAPPDATA%%\FocusFlow\config.json vẫn an toàn.
    rmdir /s /q "%BACKUP_DIR%" 2>nul
    rmdir /s /q "%TEMP_DIR%" 2>nul
    echo.
    pause
    exit /b 1
)

if not exist "%APP_DIR%\Focus Flow.exe" (
    echo [!] Lỗi nghiêm trọng: Không tìm thấy "%APP_DIR%\Focus Flow.exe" sau khi sao chép!
    rmdir /s /q "%BACKUP_DIR%" 2>nul
    rmdir /s /q "%TEMP_DIR%" 2>nul
    echo.
    pause
    exit /b 1
)

rmdir /s /q "%BACKUP_DIR%" 2>nul
rmdir /s /q "%TEMP_DIR%" 2>nul

echo.
echo ======================================================================
echo    🎉 CHÚC MỪNG! BẠN ĐÃ CẬP NHẬT LÊN %LATEST_TAG% THÀNH CÔNG!
echo ======================================================================
echo [*] Dữ liệu & lịch sử của bạn tại %%LOCALAPPDATA%%\FocusFlow\ được bảo toàn.
echo [*] Đang tự động mở Focus Flow...
start "" "%APP_DIR%\Focus Flow.exe"

timeout /t 3 /nobreak >nul
exit /b 0
