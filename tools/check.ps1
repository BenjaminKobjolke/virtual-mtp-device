# Asserts the virtual phone and every file of the storage folder are visible through the
# Windows Shell namespace (what Explorer and Shell-based apps see). Exits 1 on the first miss.
param(
    [string]$Folder = (Join-Path $PSScriptRoot "..\storage"),
    [string]$Device = "Virtual Phone"
)

$shell = New-Object -ComObject Shell.Application
$phone = $shell.NameSpace(17).Items() | Where-Object { $_.Name -eq $Device }
if (-not $phone) { Write-Host "MISSING device '$Device' under This PC"; exit 1 }

# The device holds one storage; its name is the storage description.
$storage = $phone.GetFolder.Items() | Select-Object -First 1
if (-not $storage) { Write-Host "MISSING storage on '$Device'"; exit 1 }

# Shell names may hide the extension, so accept either form.
function Find-Child($shellFolder, $fsItem) {
    $bare = [IO.Path]::GetFileNameWithoutExtension($fsItem.Name)
    $shellFolder.Items() | Where-Object { $_.Name -eq $fsItem.Name -or ($_.Name -eq $bare -and -not $fsItem.PSIsContainer) } | Select-Object -First 1
}

function Test-Tree($shellFolder, $dir, $label) {
    foreach ($fsItem in Get-ChildItem -LiteralPath $dir -Force) {
        $item = Find-Child $shellFolder $fsItem
        if (-not $item) { Write-Host "MISSING $label\$($fsItem.Name)"; exit 1 }
        if ($fsItem.PSIsContainer) { Test-Tree $item.GetFolder $fsItem.FullName "$label\$($fsItem.Name)" }
    }
}

Test-Tree $storage.GetFolder (Resolve-Path $Folder) "$Device\$($storage.Name)"
Write-Host "OK: '$Device' and all files of $Folder are visible."
exit 0
