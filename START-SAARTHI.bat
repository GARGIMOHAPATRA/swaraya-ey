@echo off
setlocal EnableDelayedExpansion
title SAARTHI AI Launcher
cd /d "%~dp0"

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "PHP_EXE=C:\xampp\php\php.exe"
set "MYSQLD_EXE=C:\xampp\mysql\bin\mysqld.exe"
set "MYSQL_INI=C:\xampp\mysql\bin\my.ini"

echo ========================================================
echo   SAARTHI AI - Unified Multimodal Intelligence Platform
echo   Healthcare (Nursing) ^| Veterinary ^| Plant/Agriculture
echo ========================================================
echo.

if not exist "%PHP_EXE%" (
    echo [ERROR] PHP 8.2 not found at %PHP_EXE%
    echo Install XAMPP or update PHP_EXE in START-SAARTHI.bat.
    pause
    exit /b 1
)

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not on PATH. Install Python 3.10+ and retry.
    pause
    exit /b 1
)

REM 1. MariaDB / MySQL (port 3306)
netstat -ano | findstr ":3306 " | findstr "LISTENING" >nul 2>nul
if errorlevel 1 (
    if exist "%MYSQLD_EXE%" (
        echo [1/4] Starting MariaDB on port 3306...
        start "SAARTHI - MariaDB (3306)" /MIN "%MYSQLD_EXE%" --defaults-file="%MYSQL_INI%" --standalone
        timeout /t 4 /nobreak >nul
    ) else (
        echo [WARN] mysqld.exe not found at %MYSQLD_EXE%. Ensure MySQL/MariaDB is running.
    )
) else (
    echo [1/4] MariaDB already listening on port 3306.
)

REM 2. Bootstrap database & migration (idempotent)
echo [2/4] Verifying database schema and 3-domain templates...
"%PHP_EXE%" "%ROOT%\backend-php\bootstrap_db.php"
if errorlevel 1 (
    echo [ERROR] Database bootstrap failed. Check MariaDB status.
    pause
    exit /b 1
)
if exist "%ROOT%\database\migrations\002_three_domains_full.sql" (
    "C:\xampp\mysql\bin\mysql.exe" -u root < "%ROOT%\database\migrations\002_three_domains_full.sql" >nul 2>nul
)

REM 3. Python FastAPI AI Intelligence Service (port 8001)
netstat -ano | findstr ":8001 " | findstr "LISTENING" >nul 2>nul
if errorlevel 1 (
    echo [3/4] Starting Python FastAPI AI Service on http://127.0.0.1:8001 ...
    start "SAARTHI - Python AI (8001)" /D "%ROOT%\python-ai" python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
    timeout /t 3 /nobreak >nul
) else (
    echo [3/4] Python AI Service already listening on port 8001.
)

REM 4. PHP Backend + Frontend Server (port 8080)
netstat -ano | findstr ":8080 " | findstr "LISTENING" >nul 2>nul
if errorlevel 1 (
    echo [4/4] Starting PHP Web/API Server on http://127.0.0.1:8080 ...
    start "SAARTHI - Web Server (8080)" /D "%ROOT%" "%PHP_EXE%" -S 127.0.0.1:8080 "%ROOT%\backend-php\router.php"
    timeout /t 2 /nobreak >nul
) else (
    echo [4/4] Web Server already listening on port 8080.
)

echo.
echo [READY] Opening SAARTHI AI in your default browser...
start "" "http://127.0.0.1:8080"

echo.
echo Demo login password (all roles): Saarthi@2026
echo   - nurse@saarthi.demo   (Healthcare / Nursing)
echo   - doctor@saarthi.demo  (Authorised Reviewer)
echo   - vet@saarthi.demo     (Veterinary)
echo   - agri@saarthi.demo    (Plant / Agriculture)
echo   - admin@saarthi.demo   (Administrator)
echo.
echo Keep the minimized server windows open while using SAARTHI AI.
pause
