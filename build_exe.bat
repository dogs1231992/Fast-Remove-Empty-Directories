@echo off
setlocal
cd /d "%~dp0"

set "APP_NAME=FRED"
set "RELEASE_DIR=release"
set "DIST_DIR=dist"
set "BUILD_DIR=build"
set "EXE_SOURCE=%DIST_DIR%\%APP_NAME%.exe"
set "EXE_TARGET=%RELEASE_DIR%\%APP_NAME%.exe"

echo [FRED] Installing build dependencies...
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt

if errorlevel 1 (
    echo [FRED] Dependency installation failed.
    exit /b 1
)

echo [FRED] Cleaning previous build outputs...
if exist "%BUILD_DIR%" rmdir /s /q "%BUILD_DIR%"
if exist "%DIST_DIR%" rmdir /s /q "%DIST_DIR%"
if not exist "%RELEASE_DIR%" mkdir "%RELEASE_DIR%"
if exist "%EXE_TARGET%" del /q "%EXE_TARGET%"

echo [FRED] Building %APP_NAME%.exe...
python -m PyInstaller FRED.spec --clean --noconfirm

if errorlevel 1 (
    echo [FRED] Build failed.
    exit /b 1
)

if not exist "%EXE_SOURCE%" (
    echo [FRED] Build finished, but %EXE_SOURCE% was not found.
    exit /b 1
)

echo [FRED] Moving EXE to %RELEASE_DIR%...
move /y "%EXE_SOURCE%" "%EXE_TARGET%" >nul

if errorlevel 1 (
    echo [FRED] Failed to move EXE to %EXE_TARGET%.
    exit /b 1
)

echo [FRED] Writing release checksums...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p='%EXE_TARGET%'; $sha256=(Get-FileHash $p -Algorithm SHA256).Hash.ToLower(); $sha512=(Get-FileHash $p -Algorithm SHA512).Hash.ToLower(); Set-Content -Encoding ASCII -Path '%RELEASE_DIR%\FRED.exe.sha256' -Value ($sha256 + '  FRED.exe'); Set-Content -Encoding ASCII -Path '%RELEASE_DIR%\FRED.exe.sha512' -Value ($sha512 + '  FRED.exe'); Set-Content -Encoding ASCII -Path '%RELEASE_DIR%\CHECKSUMS.txt' -Value @('SHA256  ' + $sha256 + '  FRED.exe', 'SHA512  ' + $sha512 + '  FRED.exe')"

if errorlevel 1 (
    echo [FRED] Failed to write release checksums.
    exit /b 1
)

echo [FRED] Removing intermediate build files...
if exist "%BUILD_DIR%" rmdir /s /q "%BUILD_DIR%"
if exist "%DIST_DIR%" rmdir /s /q "%DIST_DIR%"
if exist "*.manifest" del /q "*.manifest"
if exist ".pytest_cache" rmdir /s /q ".pytest_cache"
for /d /r %%D in (__pycache__) do if exist "%%D" rmdir /s /q "%%D"

echo [FRED] Done. Output: %EXE_TARGET%
echo [FRED] Checksums: %RELEASE_DIR%\CHECKSUMS.txt
endlocal
