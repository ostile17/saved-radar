# Registra (o rimuove, con -Remove) i link saved-radar:// per l'utente corrente.
# Li usa il pulsante "Apri in Claude Code" della mail. Non servono permessi di amministratore.
# Va eseguito da un terminale normale: dentro un'app MSIX il registro scritto resta privato dell'app.
param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$key = 'HKCU:\Software\Classes\saved-radar'

if ($Remove) {
    if (Test-Path $key) { Remove-Item $key -Recurse -Force }
    Write-Host 'Link saved-radar:// rimossi.'
    return
}

$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\pythonw.exe'
$script = Join-Path $PSScriptRoot 'open_card.py'
foreach ($f in $python, $script) { if (-not (Test-Path $f)) { throw "File mancante: $f" } }

New-Item "$key\shell\open\command" -Force | Out-Null
Set-ItemProperty $key -Name '(default)' -Value 'URL:Saved Radar'
Set-ItemProperty $key -Name 'URL Protocol' -Value ''
Set-ItemProperty "$key\shell\open\command" -Name '(default)' -Value "`"$python`" `"$script`" `"%1`""
Write-Host "Link saved-radar:// registrati: $((Get-ItemProperty "$key\shell\open\command").'(default)')"
