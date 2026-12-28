param([switch]$Apply, [string]$Root = (Split-Path $PSScriptRoot -Parent))
$ErrorActionPreference = 'Stop'
$current = Split-Path $PSScriptRoot -Parent
$desktop = [Environment]::GetFolderPath('Desktop')
$old = Join-Path $desktop 'jarvis'
$allowed = @($old, $current, (Join-Path $desktop 'orion'))
if ($Root -notin $allowed) { throw 'Unexpected project directory' }
$shell = New-Object -ComObject WScript.Shell
foreach ($area in 'Desktop','Programs','Startup') {
    $folder = [Environment]::GetFolderPath($area)
    $startup = $area -eq 'Startup'
    $suffix = if ($startup) { ' Dynamic Island.lnk' } else { '.lnk' }
    $script = if ($startup) { 'launch_island.vbs' } else { 'launch_orion.vbs' }
    $path = Join-Path $folder ('ORION' + $suffix)
    if (-not (Test-Path -LiteralPath $path)) { continue }
    $link = $shell.CreateShortcut($path)
    $arg = $link.Arguments.Trim().Trim('"')
    if ((Split-Path $link.TargetPath -Leaf) -ne 'wscript.exe' -or
        (Split-Path $arg -Parent) -notin $allowed -or
        (Split-Path $arg -Leaf) -notin @($script, $script.Replace('orion','jarvis'))) {
        throw "Unrelated shortcut in $area"
    }
    $target = Join-Path $Root $script
    Write-Output "$area -> $target"
    if (-not $Apply) { continue }
    $link.Arguments = '"' + $target + '"'
    $link.WorkingDirectory = $Root
    $link.IconLocation = "$(Join-Path $Root 'assets\orion.ico'),0"
    $link.Save()
    $saved = $shell.CreateShortcut($path)
    if ($saved.Arguments.Trim('"') -ne $target -or $saved.WorkingDirectory -ne $Root -or
        $saved.IconLocation.Split(',')[0] -ne (Join-Path $Root 'assets\orion.ico')) {
        throw "Shortcut verification failed in $area"
    }
}
