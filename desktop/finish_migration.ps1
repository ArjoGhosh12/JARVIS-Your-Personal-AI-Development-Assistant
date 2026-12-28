# Run from a standalone PowerShell outside the project after closing VS Code.
$ErrorActionPreference = 'Stop'
$desktop = [Environment]::GetFolderPath('Desktop')
$source = Join-Path $desktop 'jarvis'
$dest = Join-Path $desktop 'orion'
if ((Split-Path $PSScriptRoot -Parent) -notin @($source,$dest)) { throw 'Unexpected project path' }
if ($env:CONDA_DEFAULT_ENV -in 'jarvis','orion') { throw 'Deactivate the project environment first' }
if ((Get-Location).Path.StartsWith($source,[StringComparison]::OrdinalIgnoreCase)) { throw 'Change to Desktop first' }
if (Get-Process Code -ErrorAction SilentlyContinue) { throw 'Close VS Code first' }
$active = Get-CimInstance Win32_Process | Where-Object {
    $_.ProcessId -ne $PID -and ($_.ExecutablePath -like "$source\*" -or
        ($_.Name -match 'python|wscript|cscript|cmd.exe' -and
        ($_.CommandLine -like "*$source\*" -or $_.ExecutablePath -match '\\envs\\(jarvis|orion)\\')))
}
if ($active) { throw 'Close project processes first' }
$python = Join-Path $env:USERPROFILE 'miniconda3\envs\orion\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'The orion environment is incomplete' }
if (Test-Path -LiteralPath $source) {
    if (Test-Path -LiteralPath $dest) { throw 'Destination already exists' }
    if (-not (Test-Path -LiteralPath "$source\orion.py")) { throw 'Unexpected source' }
    Rename-Item -LiteralPath $source -NewName 'orion'
}
& "$dest\desktop\migrate_orion_shortcuts.ps1" -Apply
Write-Output "Migration complete at $dest. No services started."
