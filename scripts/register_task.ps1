# Pianifica il run settimanale nell'Utilita' di pianificazione di Windows (lunedi alle 09:30).
# Non servono permessi di amministratore.
#   Registrare: powershell -ExecutionPolicy Bypass -File scripts\register_task.ps1
#   Rimuovere:  powershell -ExecutionPolicy Bypass -File scripts\register_task.ps1 -Remove
# Solo caratteri ASCII: Windows PowerShell 5.1 legge male gli altri nei file senza BOM.
param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$taskName = 'Saved-Radar'

if ($Remove) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    Write-Host "Attivita' '$taskName' rimossa."
    return
}

$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw "Ambiente Python mancante: $python. Segui prima l'installazione nel README." }

$action = New-ScheduledTaskAction -Execute $python -Argument "`"$(Join-Path $root 'run.py')`"" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 9:30am
# Ora locale senza fuso: altrimenti con il cambio dell'ora legale il run si sposta di un'ora.
$trigger.StartBoundary = (Get-Date -Hour 9 -Minute 30 -Second 0).ToString("yyyy-MM-dd'T'HH:mm:ss")
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -RunOnlyIfNetworkAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 3)
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive

Register-ScheduledTask -TaskName $taskName -Description 'Saved Radar: report settimanale dei post salvati' `
    -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Out-Null
Write-Host "Attivita' '$taskName' registrata: ogni lunedi alle 09:30."
Write-Host "Per eseguirla subito: Start-ScheduledTask -TaskName '$taskName'"
