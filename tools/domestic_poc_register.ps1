param([Parameter(Mandatory=$true)][ValidateSet('Enable','Disable')][string]$Mode)

$ErrorActionPreference = 'Stop'
if (Get-Process FL_2027,FL_2026,sider -ErrorAction SilentlyContinue) {
    throw 'Close the game and Sider before selecting the registration probe.'
}
$launcher = Join-Path $PSScriptRoot 'domestic_poc_lab.ps1'
& $launcher -Mode Verify -Identity
$repo = Split-Path $PSScriptRoot -Parent
$lab = Join-Path $repo 'out/domestic-poc-lab'
$artifacts = Join-Path $repo 'out/native-poc01-tests'
$sider = Join-Path $lab 'FL27/SiderAddons'
$ini = Join-Path $sider 'sider.ini'
$configCopy = Join-Path $lab 'identity-config/sider.ini'
$proof = Join-Path $lab 'identity-lab.json'
$backup = Join-Path $lab 'identity-before-registration'

if ($Mode -eq 'Disable') {
    if (!(Test-Path -LiteralPath (Join-Path $backup 'identity-lab.json'))) { throw 'No probe restore point.' }
    Copy-Item -LiteralPath (Join-Path $backup 'sider.ini') -Destination $ini
    Copy-Item -LiteralPath $ini -Destination $configCopy
    Copy-Item -LiteralPath (Join-Path $backup 'identity-lab.json') -Destination $proof
} else {
    if (Test-Path -LiteralPath $backup) { throw 'The one-shot registration probe is already staged or was previously used.' }
    $binary = Join-Path $artifacts 'fl26swiss-poc-register.dll'
    if (!(Test-Path -LiteralPath $binary -PathType Leaf)) { throw 'Build the PoC DLL as documented first.' }
    $modules = Join-Path $sider 'modules'
    $dll = Join-Path $modules 'fl26swiss-poc-register.dll'
    $lua = Join-Path $modules 'fl26swiss-poc-register.lua'
    $loader = [IO.File]::ReadAllText((Join-Path $repo 'sider/experimental/fl26swiss.lua'))
    $config = [IO.File]::ReadAllText($ini)
    if ([regex]::Matches($config,'(?m)^lua\.module = "fl26swiss\.lua"\r?$').Count -ne 1) {
        throw 'Expected exactly one Classic Swiss loader line to replace in the identity lab only.'
    }
    New-Item -ItemType Directory -Path $backup | Out-Null
    Copy-Item -LiteralPath $ini,$proof -Destination $backup
    Copy-Item -LiteralPath $binary -Destination $dll
    [IO.File]::WriteAllText($lua,$loader.Replace('.. "fl26swiss.dll"','.. "fl26swiss-poc-register.dll"'))
    [IO.File]::WriteAllText($ini,$config.Replace('lua.module = "fl26swiss.lua"','lua.module = "fl26swiss-poc-register.lua"'),[Text.Encoding]::ASCII)
    Copy-Item -LiteralPath $ini -Destination $configCopy
    $manifest = Get-Content -LiteralPath $proof -Raw | ConvertFrom-Json
    $manifest.Files.'FL27\SiderAddons\sider.ini' = (Get-FileHash -LiteralPath $ini).Hash
    foreach ($file in $dll,$lua) {
        $relative = $file.Substring($lab.Length+1)
        $manifest.Files | Add-Member -NotePropertyName $relative -NotePropertyValue (Get-FileHash -LiteralPath $file).Hash
    }
    $manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $proof -Encoding UTF8
}
& $launcher -Mode Verify -Identity
