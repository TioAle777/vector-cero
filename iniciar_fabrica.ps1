# ======================================================================
# INICIAR FÁBRICA DE PRODUCCIÓN CONTINUA · ALESSANDRO
# El arranque completo requiere confirmar facturación; el modo solo-publicaciones no llama a Gemini.
# ======================================================================
param(
    [switch]$SoloPublicaciones,
    [switch]$ConfirmarFacturacionGeminiDesactivada,
    [int]$ConfirmarPidObsoleto = 0
)

$ErrorActionPreference = "Stop"
$Directorio = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Directorio
$PidFile = Join-Path $Directorio "fabrica.pid"
$LogFile = Join-Path $Directorio "fabrica.log"
$ErrorLogFile = Join-Path $Directorio "fabrica_error.log"

if (-not $SoloPublicaciones -and -not $ConfirmarFacturacionGeminiDesactivada) {
    Write-Output "Inicio bloqueado. Verifica primero que la facturación Gemini esté desactivada y confirma con -ConfirmarFacturacionGeminiDesactivada."
    exit 2
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
if ($SoloPublicaciones) {
    $LogFile = Join-Path $Directorio "fabrica_publicaciones_solo_$stamp.log"
    $ErrorLogFile = Join-Path $Directorio "fabrica_publicaciones_solo_$stamp.stderr.log"
    $DaemonArgs = @("publicador_solo.py", "--daemon", "--intervalo", "1800")
} else {
    $LogFile = Join-Path $Directorio "fabrica_completa_$stamp.log"
    $ErrorLogFile = Join-Path $Directorio "fabrica_completa_$stamp.stderr.log"
    $DaemonArgs = @("fabrica.py", "--daemon", "--intervalo", "1800")
}
if ((Test-Path -LiteralPath $LogFile) -or (Test-Path -LiteralPath $ErrorLogFile)) {
    throw "Los logs de esta ejecucion ya existen; se cancela para no sobrescribirlos."
}

$Python = (Get-Command python.exe -ErrorAction Stop).Source
& $Python -m unittest discover -s tests -q
if ($LASTEXITCODE -ne 0) { throw "Las pruebas offline fallaron; fábrica detenida." }
& $Python preflight_fabrica.py
if ($LASTEXITCODE -ne 0) { throw "El preflight local falló; fábrica detenida." }

if (Test-Path -LiteralPath $PidFile) {
    $OldPid = (Get-Content -LiteralPath $PidFile -Raw).Trim()
    $OldPidNumber = [int]$OldPid
    if (Get-Process -Id $OldPidNumber -ErrorAction SilentlyContinue) {
        Write-Output "Inicio cancelado: el PID $OldPid sigue activo y conserva el bloqueo unico. No se inicio otra instancia; si es el publicador seguro, detenlo antes de activar la fabrica completa."
        exit 3
    }
    if ($ConfirmarPidObsoleto -ne $OldPidNumber) {
        throw "fabrica.pid apunta al PID $OldPid, que no está activo. Confirma ese valor con -ConfirmarPidObsoleto $OldPid solo tras revisarlo."
    }
    Remove-Item -LiteralPath $PidFile
}

Write-Output "Iniciando Fábrica Autónoma de Alessandro en segundo plano..."
$Proceso = Start-Process -FilePath $Python `
    -ArgumentList $DaemonArgs `
    -WorkingDirectory $Directorio `
    -RedirectStandardOutput $LogFile `
    -RedirectStandardError $ErrorLogFile `
    -WindowStyle Hidden `
    -PassThru
$Proceso.Id | Out-File -FilePath $PidFile -Encoding ascii

Start-Sleep -Seconds 2
$ProcesoActual = Get-Process -Id $Proceso.Id -ErrorAction SilentlyContinue
if (-not $ProcesoActual) {
    if ((Test-Path -LiteralPath $PidFile) -and ((Get-Content -LiteralPath $PidFile -Raw).Trim() -eq [string]$Proceso.Id)) {
        Remove-Item -LiteralPath $PidFile
    }
    throw "El daemon terminó durante el arranque. Revisa $LogFile y $ErrorLogFile; no se afirma que esté activo."
}

if ($SoloPublicaciones) {
    $safeLog = Select-String -LiteralPath $LogFile -Pattern '\[SOLO PUBLICACIONES\] Activo' -Quiet
    if (-not $safeLog) {
        throw "El proceso no confirmó en su registro el modo solo-publicaciones; revisa el PID antes de continuar."
    }
}

if ($SoloPublicaciones) {
    Write-Output "Daemon de solo publicaciones activo (PID: $($Proceso.Id)); la producción Gemini no se ejecuta."
} else {
    Write-Output "Fábrica preparada en segundo plano (PID: $($Proceso.Id))."
}
Write-Output "Registro: $LogFile | Intervalo: 30 minutos | Estado: .\estado_fabrica.ps1 | Detener: .\detener_fabrica.ps1"
