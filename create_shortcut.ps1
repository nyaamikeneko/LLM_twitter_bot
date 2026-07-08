param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectDir
)

$desktop = [Environment]::GetFolderPath("Desktop")
$linkPath = Join-Path $desktop "Tweet Poster.lnk"
$target = Join-Path $ProjectDir "start.bat"

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($linkPath)
$shortcut.TargetPath = $target
$shortcut.WorkingDirectory = $ProjectDir
$shortcut.WindowStyle = 1
$shortcut.Description = "Tweet Poster"
$shortcut.Save()

Write-Host "Created: $linkPath"
