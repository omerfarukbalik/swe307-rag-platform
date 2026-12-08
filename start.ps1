# Starts the whole RAG platform (no Docker):
#   1. Python RAG engine   -> http://127.0.0.1:8001   (new window)
#   2. Spring Boot backend -> http://localhost:8080    (new window, serves the React UI)
#   3. Opens the UI in your browser
#
# Usage (from the project folder):   .\start.ps1
# Requirements: Ollama running, .venv created, JDK 17+ installed.

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
$jar = Join-Path $root "backend\target\rag-backend-0.0.1-SNAPSHOT.jar"

function Test-Port($port) {
    try { (New-Object Net.Sockets.TcpClient("127.0.0.1", $port)).Close(); return $true } catch { return $false }
}

# ── Java 17+ (Spring Boot 4 needs it; an older Java 8 may be first on PATH) ──
$jdk = Get-ChildItem "C:\Program Files\Eclipse Adoptium", "C:\Program Files\Java", "C:\Program Files\Microsoft" -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match "jdk-?(1[7-9]|2\d)" } | Sort-Object Name -Descending | Select-Object -First 1
if (-not $jdk) { throw "JDK 17+ not found. Install it with: winget install EclipseAdoptium.Temurin.21.JDK" }
$env:JAVA_HOME = $jdk.FullName
$java = Join-Path $jdk.FullName "bin\java.exe"
Write-Host "Java:   $($jdk.Name)"

# ── Checks ──────────────────────────────────────────────────────────────────
if (-not (Test-Path $python)) { throw "Python venv missing. See README: py -3.11 -m venv .venv; pip install -r requirements.txt" }
if (-not (Test-Port 11434)) { Write-Warning "Ollama does not seem to be running. Start the Ollama app from the Start menu." }

if (-not (Test-Path (Join-Path $root "chroma_db"))) {
    Write-Host "Vector DB not found: running ingestion first..." -ForegroundColor Yellow
    & $python (Join-Path $root "ingest.py")
}

if (-not (Test-Path $jar)) {
    $static = Join-Path $root "backend\src\main\resources\static\index.html"
    if (-not (Test-Path $static)) {
        Write-Host "Building the React UI..." -ForegroundColor Yellow
        Push-Location (Join-Path $root "frontend"); npm install; npm run build; Pop-Location
    }
    Write-Host "Building the Spring Boot backend..." -ForegroundColor Yellow
    Push-Location (Join-Path $root "backend"); .\mvnw.cmd -q -B -DskipTests package; Pop-Location
}

# ── Start services in their own windows ───────────────────────────────────────
if (Test-Port 8001) { Write-Host "RAG engine already running on 8001" }
else {
    Start-Process powershell -WorkingDirectory $root -ArgumentList "-NoExit", "-Command",
        "`$Host.UI.RawUI.WindowTitle='RAG engine (Python :8001)'; & '$python' rag_api.py"
}

if (Test-Port 8080) { Write-Host "Spring Boot already running on 8080" }
else {
    Start-Process powershell -WorkingDirectory (Join-Path $root "backend") -ArgumentList "-NoExit", "-Command",
        "`$Host.UI.RawUI.WindowTitle='Spring Boot backend (:8080)'; & '$java' -jar '$jar'"
}

Write-Host "Waiting for the services..." -NoNewline
for ($i = 0; $i -lt 120 -and -not ((Test-Port 8001) -and (Test-Port 8080)); $i++) { Start-Sleep -Seconds 1; Write-Host "." -NoNewline }
Write-Host ""
if ((Test-Port 8001) -and (Test-Port 8080)) {
    Write-Host "Ready: http://localhost:8080" -ForegroundColor Green
    Start-Process "http://localhost:8080"
} else {
    Write-Warning "A service did not start in time. Check the two new windows for errors."
}
