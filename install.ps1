# Antigravity Voice Dictation - Windows PowerShell Installer
$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " Antigravity Voice Dictation Engine - Windows Installer" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Verify Python
Write-Host "[1/4] Checking Python environment..." -ForegroundColor Yellow
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python 3 is not found in PATH. Please install Python from https://python.org and check 'Add to PATH'."
}

# 2. Install dependencies
Write-Host "[2/4] Installing Python dependencies (pynput, websockets, pyperclip)..." -ForegroundColor Yellow
python -m pip install --quiet --upgrade pip
python -m pip install --quiet pynput websockets pyperclip

# 3. Setup configuration
Write-Host "[3/4] Configuring settings..." -ForegroundColor Yellow
$ConfigPath = Join-Path $ProjectDir "config\config.json"
$ExamplePath = Join-Path $ProjectDir "config\config.example.json"

if (-not (Test-Path $ConfigPath)) {
    Copy-Item $ExamplePath $ConfigPath
    Write-Host "  [!] Created config\config.json from template. Please configure your Google Docs URL." -ForegroundColor Green
} else {
    Write-Host "  [PASS] config\config.json already exists." -ForegroundColor Green
}

# 4. Create Windows Startup Shortcut
Write-Host "[4/4] Registering Windows Startup task..." -ForegroundColor Yellow
$StartupFolder = [Environment]::GetFolderPath("Startup")
$ShortcutPath = Join-Path $StartupFolder "AntigravityVoice.lnk"

# Locate pythonw.exe for silent execution
$PythonExe = (Get-Command python).Source
$PythonwExe = Join-Path (Split-Path $PythonExe) "pythonw.exe"
if (-not (Test-Path $PythonwExe)) {
    $PythonwExe = $PythonExe
}

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $PythonwExe
$Shortcut.Arguments = "`"$ProjectDir\src\main.py`" --daemon"
$Shortcut.WorkingDirectory = $ProjectDir
$Shortcut.Description = "Antigravity Voice Dictation Background Daemon"
$Shortcut.Save()

Write-Host "  [PASS] Created Windows Startup shortcut: $ShortcutPath" -ForegroundColor Green

# 5. Launch Daemon
Write-Host "Starting daemon in background..." -ForegroundColor Yellow
Start-Process -FilePath $PythonwExe -ArgumentList "`"$ProjectDir\src\main.py`" --daemon" -WorkingDirectory $ProjectDir

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " Installation Complete on Windows!" -ForegroundColor Green
Write-Host " Daemon is running silently in the background." -ForegroundColor Green
Write-Host " Hotkeys:" -ForegroundColor White
Write-Host "   - Right Alt   : Native Dictation + Volume Ducking + Bullet Quote" -ForegroundColor White
Write-Host "   - Ctrl + Left : Google Docs STT Fallback + Cut + Transfer" -ForegroundColor White
Write-Host "==========================================================" -ForegroundColor Cyan
