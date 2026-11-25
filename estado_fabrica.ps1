# ==============================================================================
# ESTADO DE LA FÁBRICA Y CALENDARIO · ALESSANDRO
# ==============================================================================

$Directorio = "C:\Users\Alejandro\Desktop\vector-cero"
Set-Location $Directorio

$PidFile = Join-Path $Directorio "fabrica.pid"
$EnEjecucion = $false
$PidVal = $null

if (Test-Path $PidFile) {
    $PidVal = Get-Content $PidFile -ErrorAction SilentlyContinue
    if ($PidVal -and (Get-Process -Id $PidVal -ErrorAction SilentlyContinue)) {
        $EnEjecucion = $true
    }
}

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "ESTADO DEL SERVICIO DE PRODUCCIÓN PERMANENTE" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan

if ($EnEjecucion) {
    Write-Host "• Servicio en segundo plano : ACTIVO (PID: $PidVal)" -ForegroundColor Green
} else {
    Write-Host "• Servicio en segundo plano : DETENIDO" -ForegroundColor Yellow
    Write-Host "  (Inícialo cuando desees con: .\iniciar_fabrica.ps1)" -ForegroundColor Gray
}

# Comprobar estado de credenciales de YouTube
$TieneToken = Test-Path "token_alessandro.json"
$TieneSecret = Test-Path "client_secret.json"

if ($TieneToken) {
    Write-Host "• Conexión con YouTube      : TOKEN ALESSANDRO DETECTADO" -ForegroundColor Green
} elseif ($TieneSecret) {
    Write-Host "• Conexión con YouTube      : PENDIENTE AUTORIZACIÓN (ejecuta: python subir_youtube.py --autorizar)" -ForegroundColor Yellow
} else {
    Write-Host "• Conexión con YouTube      : MODO PREPARACIÓN LOCAL (añade client_secret.json para publicar)" -ForegroundColor Yellow
}

Write-Host ""
python calendario.py --resumen
