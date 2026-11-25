# ======================================================================
# INICIAR FÁBRICA DE PRODUCCIÓN CONTINUA · ALESSANDRO
# Arranque protegido: requiere confirmación manual de facturación Gemini.
# ======================================================================
param(
    [switch]$ConfirmarFacturacionGeminiDesactivada,
    [int]$ConfirmarPidObsoleto = 0
)

$ErrorActionPreference = "Stop"
$Directorio = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Directorio
$PidFile = Join-Path $Directorio "fabrica.pid"
$LogFile = Join-Path $Directorio "fabrica.log"

if (-not $ConfirmarFacturacionGeminiDesactivada) {
    Write-Output "Inicio bloqueado. Verifica primero que la facturación Gemini esté desactivada y confirma con -ConfirmarFacturacionGeminiDesactivada."
    exit 2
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
        Write-Output "La fábrica ya está en ejecución con PID $OldPid. No se crea otra instancia."
        exit 0
    }
    if ($ConfirmarPidObsoleto -ne $OldPidNumber) {
        throw "fabrica.pid apunta al PID $OldPid, que no está activo. Confirma ese valor con -ConfirmarPidObsoleto $OldPid solo tras revisarlo."
    }
    Remove-Item -LiteralPath $PidFile
}

Write-Output "Iniciando Fábrica Autónoma de Alessandro en segundo plano..."
$Proceso = Start-Process -FilePath $Python `
    -ArgumentList @("fabrica.py", "--daemon", "--intervalo", "1800") `
    -WorkingDirectory $Directorio `
    -RedirectStandardOutput $LogFile `
    -RedirectStandardError (Join-Path $Directorio "fabrica_error.log") `
    -WindowStyle Hidden `
    -PassThru
$Proceso.Id | Out-File -FilePath $PidFile -Encoding ascii

Write-Output "Fábrica preparada en segundo plano (PID: $($Proceso.Id))."
Write-Output "Registro: $LogFile | Intervalo: 30 minutos | Estado: .\estado_fabrica.ps1 | Detener: .\detener_fabrica.ps1"
