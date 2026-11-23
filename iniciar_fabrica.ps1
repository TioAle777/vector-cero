# ==============================================================================
# INICIAR FÁBRICA DE PRODUCCIÓN CONTINUA · ALESSANDRO
# ==============================================================================
# Arranca el motor de producción en segundo plano. Continúa funcionando aunque
# cierres la ventana o termines la sesión de Antigravity.
# ==============================================================================

$Directorio = "C:\Users\Alejandro\Desktop\vector-cero"
Set-Location $Directorio

$PidFile = Join-Path $Directorio "fabrica.pid"
$LogFile = Join-Path $Directorio "fabrica.log"

# Comprobar si ya está en ejecución
if (Test-Path $PidFile) {
    $OldPid = Get-Content $PidFile -ErrorAction SilentlyContinue
    if ($OldPid -and (Get-Process -Id $OldPid -ErrorAction SilentlyContinue)) {
        Write-Host "La fábrica ya está en ejecución con el PID $OldPid." -ForegroundColor Yellow
        Write-Host "Para ver el estado ejecuta: .\estado_fabrica.ps1"
        Write-Host "Para detenerla ejecuta:     .\detener_fabrica.ps1"
        exit 0
    } else {
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "Iniciando Fábrica Autónoma de Alessandro..." -ForegroundColor Cyan

# Iniciar proceso python desacoplado en segundo plano redirigiendo logs
$Proceso = Start-Process -FilePath "python" `
    -ArgumentList "fabrica.py --daemon --intervalo 1800" `
    -WorkingDirectory $Directorio `
    -RedirectStandardOutput $LogFile `
    -RedirectStandardError (Join-Path $Directorio "fabrica_error.log") `
    -WindowStyle Hidden `
    -PassThru

$Proceso.Id | Out-File -FilePath $PidFile -Encoding ascii

Write-Host "==================================================================" -ForegroundColor Green
Write-Host "✅ FÁBRICA INICIADA EN SEGUNDO PLANO (PID: $($Proceso.Id))" -ForegroundColor Green
Write-Host "==================================================================" -ForegroundColor Green
Write-Host "• Registro de actividad: $LogFile"
Write-Host "• Ciclo de revisión    : Cada 30 minutos"
Write-Host "• Objetivo de reserva  : 14 Shorts diarios + 2 Documentales largos"
Write-Host "• Para consultar estado: .\estado_fabrica.ps1"
Write-Host "• Para detenerla       : .\detener_fabrica.ps1"
Write-Host ""
