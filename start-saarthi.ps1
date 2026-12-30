# SAARTHI AI — One-Command Local Startup Script (Windows PowerShell)
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$phpExe = "C:\xampp\php\php.exe"
$mysqldExe = "C:\xampp\mysql\bin\mysqld.exe"
$pythonExe = (Get-Command python -ErrorAction SilentlyContinue).Source

Write-Host "=== SAARTHI AI Startup ===" -ForegroundColor Cyan

# 1. Start MariaDB/MySQL if not running
if (-not (Get-Process mysqld -ErrorAction SilentlyContinue)) {
    if (Test-Path $mysqldExe) {
        Write-Host "Starting XAMPP MariaDB..." -ForegroundColor Yellow
        Start-Process -FilePath $mysqldExe -ArgumentList "--defaults-file=C:\xampp\mysql\bin\my.ini","--standalone" -WindowStyle Hidden
        Start-Sleep -Seconds 3
    } else {
        Write-Warning "mysqld not found at $mysqldExe. Start MySQL manually."
    }
} else {
    Write-Host "MariaDB already running." -ForegroundColor Green
}

# 2. Ensure DB schema + seed + bcrypt hashes exist
if (Test-Path $phpExe) {
    Write-Host "Bootstrapping MySQL database (idempotent)..." -ForegroundColor Yellow
    & $phpExe "$root\backend-php\bootstrap_db.php"
} else {
    Write-Error "PHP 8.2 not found at $phpExe"
    exit 1
}

# 3. Start Python FastAPI AI Intelligence Service on :8001
Write-Host "Starting Python FastAPI AI Service on http://127.0.0.1:8001 ..." -ForegroundColor Yellow
Start-Process -FilePath $pythonExe -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8001" -WorkingDirectory "$root\python-ai" -WindowStyle Minimized

# 4. Start PHP Built-in Server (serves Frontend + /api/*) on :8080
Write-Host "Starting PHP Backend + Frontend on http://127.0.0.1:8080 ..." -ForegroundColor Yellow
Start-Process -FilePath $phpExe -ArgumentList "-S","127.0.0.1:8080","$root\backend-php\router.php" -WorkingDirectory $root -WindowStyle Minimized

Start-Sleep -Seconds 2
Write-Host ""
Write-Host "SAARTHI AI is live!" -ForegroundColor Green
Write-Host "  App URL : http://127.0.0.1:8080"
Write-Host "  AI API  : http://127.0.0.1:8001/health"
Write-Host "  Demo login password (all roles): Saarthi@2026"
Write-Host "    - nurse@saarthi.demo"
Write-Host "    - doctor@saarthi.demo"
Write-Host "    - admin@saarthi.demo"
Write-Host "    - agri@saarthi.demo"
Write-Host "    - vet@saarthi.demo"
