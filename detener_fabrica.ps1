# ==============================================================================
# DETENER FÁBRICA DE PRODUCCIÓN CONTINUA · ALESSANDRO
# ==============================================================================

$Directorio = "C:\Users\Alejandro\Desktop\vector-cero"
Set-Location $Directorio

$PidFile = Join-Path $Directorio "fabrica.pid"
$Detenido = $false

if (Test-Path $PidFile) {
    $TargetPid = Get-Content $PidFile -ErrorAction SilentlyContinue
    if ($TargetPid) {
        $Proc = Get-Process -Id $TargetPid -ErrorAction SilentlyContinue
        if ($Proc) {
            Write-Host "Deteniendo proceso de fábrica (PID: $TargetPid)..." -ForegroundColor Yellow
            Stop-Process -Id $TargetPid -Force
            $Detenido = $true
        }
    }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}

# Limpiar posibles procesos huérfanos de fabrica.py
$ProcesosHuerfanos = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*fabrica.py*" }
foreach ($p in $ProcesosHuerfanos) {
    Write-Host "Cerrando instancia adicional (PID: $($p.ProcessId))..." -ForegroundColor Yellow
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    $Detenido = $true
}

if ($Detenido) {
    Write-Host "==================================================================" -ForegroundColor Green
    Write-Host "🛑 FÁBRICA DE ALESSANDRO DETENIDA CORRECTAMENTE" -ForegroundColor Green
    Write-Host "==================================================================" -ForegroundColor Green
} else {
    Write-Host "No había ningún proceso de la fábrica en ejecución." -ForegroundColor Gray
}
