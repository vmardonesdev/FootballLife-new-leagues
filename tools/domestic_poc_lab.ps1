param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('Prepare','Verify','SeedProfile','VerifyRouting','Launch','ArchiveProfile','SelectIdentity','SelectClassic')]
    [string]$Mode,
    [switch]$Identity,
    [string]$Lab = (Join-Path $PSScriptRoot '../out/domestic-poc-lab'),
    [string]$GameSource,
    [string]$Tables,
    [string]$Seed,
    [string]$Python = 'python'
)

$ErrorActionPreference = 'Stop'
$profile = if ($Identity) {'20279902'} else {'20279901'}
$exeHash = 'EF263E8533D7BF1470C7E67B33A3CCDB5B31114BDF57EA47C3CB75B6A09642D1'
$scratch = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../out')).TrimEnd('\')
$root = [IO.Path]::GetFullPath($Lab).TrimEnd('\')
if ((Split-Path $root -Parent) -ne $scratch) { throw 'Use a new direct child of the worktree out directory.' }
$game = Join-Path $root 'FL27'
$sider = Join-Path $game 'SiderAddons'
$worldName = if ($Identity) {'DomesticPoCAdvancedIdentity'} else {'DomesticPoC'}
$world = Join-Path $sider "livecpk\$worldName"
$proof = Join-Path $root $(if ($Identity) {'identity-lab.json'} else {'classic-lab.json'})
$gameFiles = 'FL_2027.exe','version.ini','amd_ags_x64.dll','AnselSDK64.dll',
             'sdkencryptedappticket64.dll','steamclient64.dll','steam_api64.dll','xinput1_3.dll'
$archives = 'Data','download'

function Assert-Plain($Path) {
    $item = Get-Item -LiteralPath $Path -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected linked path: $Path" }
}

function Assert-Closed {
    if (Get-Process FL_2027,FL_2026,sider -ErrorAction SilentlyContinue) {
        throw 'Close Football Life and Sider before continuing.'
    }
}

function Get-LabProfile {
    $docs = [Environment]::GetFolderPath('MyDocuments')
    if (!$docs) { throw 'The Windows Documents path is unavailable in this session. Run from the interactive Windows account.' }
    Assert-Plain $docs
    $base = Join-Path $docs 'SPGAME\Football Life'
    foreach ($parent in (Split-Path $base -Parent),$base) {
        if (Test-Path -LiteralPath $parent) {
            Assert-Plain $parent
        } elseif ($Mode -ne 'SeedProfile') {
            throw "Missing profile parent: $parent"
        }
    }
    Join-Path $base $profile
}

function Read-LabMarker($Path) {
    Assert-Plain $Path
    (Get-Content -LiteralPath $Path -Raw).Trim()
}

function Get-ProfileInventory($Path, $Base) {
    foreach ($item in Get-ChildItem -LiteralPath $Path -Force | Sort-Object Name) {
        Assert-Plain $item.FullName
        $relative = $item.FullName.Substring($Base.Length + 1)
        if ($item.PSIsContainer) {
            "directory $relative"
            Get-ProfileInventory $item.FullName $Base
        } else {
            "$((Get-FileHash -LiteralPath $item.FullName).Hash) $relative"
        }
    }
}

Assert-Plain $scratch
if ($Mode -in 'SelectIdentity','SelectClassic') {
    Assert-Closed
    if ($Identity) { throw 'SelectIdentity and SelectClassic choose the mode themselves.' }
    $toIdentity = $Mode -eq 'SelectIdentity'
    & $PSCommandPath -Lab $root -Mode Verify -Identity:(!$toIdentity)
    $classic = Join-Path $root 'classic-config'
    $identityConfig = Join-Path $root 'identity-config'
    $activeFiles = @((Join-Path $game 'sys.ini'),(Join-Path $sider 'sider.ini'),(Join-Path $sider 'modules\fl26world.txt'))
    if ($toIdentity -and !(Test-Path -LiteralPath $identityConfig)) {
        $candidate = Join-Path $scratch 'native-poc01-advanced-identity/candidate-source/SiderAddons/livecpk/DomesticPoC'
        Assert-Plain $candidate
        Get-ChildItem -LiteralPath $candidate -Recurse -Force | ForEach-Object { Assert-Plain $_.FullName }
        $advanced = Join-Path $sider 'livecpk\DomesticPoCAdvancedIdentity'
        if (Test-Path -LiteralPath $advanced) { throw 'The identity overlay destination already exists.' }
        Copy-Item -LiteralPath $candidate -Destination $advanced -Recurse
        New-Item -ItemType Directory -Path $identityConfig | Out-Null
        $sys = [IO.File]::ReadAllText($activeFiles[0]) -replace '(?m)^SteamID=20279901(?=\r?$)','SteamID=20279902'
        $ini = [IO.File]::ReadAllText($activeFiles[1]).Replace('\livecpk\DomesticPoC"', '\livecpk\DomesticPoCAdvancedIdentity"')
        $ini = $ini -replace '(?m)^lua\.module = "ML_FastForward\.lua"\r?\n',''
        [IO.File]::WriteAllText((Join-Path $identityConfig 'sys.ini'),$sys,[Text.Encoding]::ASCII)
        [IO.File]::WriteAllText((Join-Path $identityConfig 'sider.ini'),$ini,[Text.Encoding]::ASCII)
        Copy-Item -LiteralPath (Join-Path $advanced 'fl26world.txt') -Destination $identityConfig
        $base = Get-Content -LiteralPath $proof -Raw | ConvertFrom-Json
        $files = [ordered]@{}
        foreach ($entry in $base.Files.PSObject.Properties) {
            if ($entry.Name -notlike 'FL27\SiderAddons\livecpk\*') { $files[$entry.Name] = $entry.Value }
        }
        foreach ($file in Get-ChildItem -LiteralPath $advanced -File -Recurse) {
            $files[$file.FullName.Substring($root.Length+1)] = (Get-FileHash -LiteralPath $file.FullName).Hash
        }
        foreach ($file in $activeFiles) {
            $files[$file.Substring($root.Length+1)] = (Get-FileHash -LiteralPath (Join-Path $identityConfig (Split-Path $file -Leaf))).Hash
        }
        @{Source=$base.Source; Profile='20279902'; Token=[guid]::NewGuid().ToString(); Files=$files} |
            ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $root 'identity-lab.json') -Encoding UTF8
        New-Item -ItemType Directory -Path $classic | Out-Null
        Copy-Item -LiteralPath $activeFiles -Destination $classic
    }
    $from,$to = if ($toIdentity) { $classic,$identityConfig } else { $identityConfig,$classic }
    Assert-Plain $from
    Assert-Plain $to
    try {
        foreach ($file in $activeFiles) { Copy-Item -LiteralPath (Join-Path $to (Split-Path $file -Leaf)) -Destination $file }
        & $PSCommandPath -Lab $root -Mode Verify -Identity:$toIdentity
    } catch {
        foreach ($file in $activeFiles) { Copy-Item -LiteralPath (Join-Path $from (Split-Path $file -Leaf)) -Destination $file }
        throw
    }
    return
}
if ($Mode -eq 'Prepare') {
    if ($Identity) { throw 'Prepare the Classic lab first, then use SelectIdentity.' }
    if (!$GameSource -or !$Tables) { throw 'Prepare requires -GameSource and -Tables.' }
    Assert-Closed
    $source = (Resolve-Path -LiteralPath $GameSource).Path
    if ((Get-FileHash -LiteralPath (Join-Path $source 'FL_2027.exe')).Hash -ne $exeHash) {
        throw 'The source executable does not match the verified FL27 27.1.2 image.'
    }
    $sourceSider = Join-Path $source 'SiderAddons'
    $moduleLines = @(Get-Content -LiteralPath (Join-Path $sourceSider 'sider.ini') |
        Where-Object { $_ -match '^\s*lua\.module\s*=\s*"fl26[a-z0-9]+\.lua"\s*$' })
    if (!($moduleLines -match 'fl26caps\.lua') -or !($moduleLines -match 'fl26swiss\.lua')) {
        throw 'The source does not provide the expected Classic FL27 module setup.'
    }
    if (Test-Path -LiteralPath $root) { throw 'The lab directory already exists.' }
    $modules = Join-Path $sider 'modules'
    New-Item -ItemType Directory -Path $modules | Out-Null
    foreach ($name in $gameFiles) { Copy-Item -LiteralPath (Join-Path $source $name) -Destination $game }
    foreach ($name in $archives) {
        $target = Join-Path $source $name
        Assert-Plain $target
        New-Item -ItemType Junction -Path (Join-Path $game $name) -Target $target | Out-Null
    }
    foreach ($name in 'sider.exe','sider.dll') {
        Copy-Item -LiteralPath (Join-Path $sourceSider $name) -Destination $sider
    }
    $oldModules = Join-Path $sourceSider 'modules'
    Get-ChildItem -LiteralPath $oldModules -File |
        Where-Object { $_.Name -match '^fl26[a-z0-9._-]+\.(lua|dll|bin)$' -and
                       $_.Name -notin 'fl26regions.lua','fl26regnames.lua','fl26world.txt' } |
        ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $modules }
    $moduleLines = @($moduleLines | Where-Object { $_ -notmatch 'fl26regions\.lua|fl26regnames\.lua' })
    foreach ($line in $moduleLines) {
        $name = [regex]::Match($line, '"([^"]+)"').Groups[1].Value
        Assert-Plain (Join-Path $modules $name)
    }
    $ini = Get-Content -LiteralPath (Join-Path $source 'sys.ini') -Raw
    if ([regex]::Matches($ini, '(?mi)^SteamID[ \t]*=[ \t]*\d+[ \t]*\r?$').Count -ne 1) {
        throw 'Unexpected SteamID declaration in source sys.ini.'
    }
    $ini -replace '(?mi)^SteamID\s*=\s*\d+', "SteamID=$profile" |
        Set-Content -LiteralPath (Join-Path $game 'sys.ini') -Encoding Ascii
    @('[sider]','debug = 0','close.on.exit = 1','start.minimized = 1','lua.enabled = 1',
      'livecpk.enabled = 1','luajit.ext.enabled = 1','exe.name = "\FL_2027.exe"') + $moduleLines |
        Set-Content -LiteralPath (Join-Path $sider 'sider.ini') -Encoding Ascii
    $builder = @'
import sys
from pathlib import Path
import leaguebuilder as B
root, base = sys.argv[1:3]
B.use_game(root)
recipe = {"world": "DomesticPoC", "leagues": [
    {"name": "PoC Eight", "country": "San Marino", "clubs": 8, "legs": 2, "cup": True}
]}
plan = B.plan(recipe, base)
world = Path(B.build(plan, base, root))
B.switch_on(world.name, root)
print("Matched Classic cup:", plan["leagues"][0]["own_cup"])
'@
    Push-Location $PSScriptRoot
    try {
        $builder | & $Python -B - $game (Resolve-Path -LiteralPath $Tables).Path
        if ($LASTEXITCODE) { throw 'Classic Build or isolated activation failed.' }
    } finally { Pop-Location }
    $env:ZIG_GLOBAL_CACHE_DIR = Join-Path $scratch 'native-poc01-tests/zig-global'
    $env:ZIG_LOCAL_CACHE_DIR = Join-Path $scratch 'native-poc01-tests/zig-local'
    $resolver = Join-Path $game 'save-resolver-native.exe'
    zig cc -O2 -DFL26_SAVEDIR_REAL_FL27 (Join-Path $PSScriptRoot 'native/test_savedir.c') -o $resolver
    if ($LASTEXITCODE) { throw 'Could not build the native FL27 save resolver.' }
    $verified = [ordered]@{}
    $files = @(Get-ChildItem -LiteralPath $modules,$world -File -Recurse) +
             @(Get-Item -LiteralPath (Join-Path $sider 'sider.ini'),(Join-Path $sider 'sider.exe'),
                 (Join-Path $sider 'sider.dll'),(Join-Path $game 'sys.ini'),$resolver) +
             @($gameFiles | ForEach-Object { Get-Item -LiteralPath (Join-Path $game $_) })
    foreach ($file in $files) {
        Assert-Plain $file.FullName
        $verified[$file.FullName.Substring($root.Length + 1)] = (Get-FileHash -LiteralPath $file.FullName).Hash
    }
    [ordered]@{Source=$source; Profile=$profile; Token=[guid]::NewGuid().ToString(); Files=$verified} |
        ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $proof -Encoding UTF8
}

foreach ($folder in $root,$game,$sider,(Join-Path $sider 'modules'),(Join-Path $sider 'livecpk'),$world) {
    Assert-Plain $folder
}
Assert-Plain $proof
$manifest = Get-Content -LiteralPath $proof -Raw | ConvertFrom-Json
if ($manifest.Profile -ne $profile -or $manifest.Files.'FL27\FL_2027.exe' -ne $exeHash) {
    throw 'This is not the selected isolated lab configuration.'
}
foreach ($name in $archives) {
    $link = Get-Item -LiteralPath (Join-Path $game $name) -Force
    if ($link.LinkType -ne 'Junction' -or $link.Target[0] -ne (Join-Path $manifest.Source $name)) {
        throw "Unexpected shared input route: $name"
    }
    Assert-Plain $link.Target[0]
}
foreach ($entry in $manifest.Files.PSObject.Properties) {
    $path = Join-Path $root $entry.Name
    Assert-Plain $path
    if ((Get-FileHash -LiteralPath $path).Hash -ne $entry.Value) { throw "Lab input changed: $($entry.Name)" }
}
$worldText = Get-Content -LiteralPath (Join-Path $sider 'modules\fl26world.txt') -Raw
if ($worldText -match '(?m)^\s*domestic_owner\b' -or
    ($Identity -and $worldText -match '(?m)^\s*(dates|ccup)\s+255\b') -or
    (!$Identity -and $worldText -notmatch '(?m)^dates 255 like=23\s*$')) {
    throw 'Unexpected registration directives for this isolated world.'
}
$selectedIni = [IO.File]::ReadAllText((Join-Path $sider 'sider.ini'))
$roots = [regex]::Matches($selectedIni,'(?m)^\s*cpk\.root\s*=\s*"([^"]+)"')
if ($roots.Count -ne 1 -or $roots[0].Groups[1].Value -ne ".\livecpk\$worldName") { throw 'Unexpected CPK roots.' }
if ([IO.File]::ReadAllText((Join-Path $game 'sys.ini')) -notmatch ('(?m)^SteamID=' + $profile + '\r?$')) {
    throw 'The lab sys.ini SteamID does not match the selected profile.'
}
"Verified lab world ${worldName}: $game"
if ($Mode -in 'Prepare','Verify') { return }

Assert-Closed
$route = Get-LabProfile
$save = Join-Path $route 'save'
$marker = Join-Path $route 'domestic-poc-owner.txt'
if ($Mode -eq 'SeedProfile') {
    if (!$Seed -or (Test-Path -LiteralPath $route)) { throw 'SeedProfile requires an unused route and a retained experimental settings seed.' }
    $known = @("$env:USERPROFILE\Documents","$env:USERPROFILE\OneDrive\Documents","$env:USERPROFILE\OneDrive\Documentos")
    foreach ($docs in $known) {
        if (Test-Path -LiteralPath (Join-Path $docs "SPGAME\Football Life\$profile")) {
            throw 'The requested SteamID already exists on another known Documents route.'
        }
    }
    foreach ($name in 'SYSTEM00000000','GRAPHICS000000') { Assert-Plain (Join-Path $Seed $name) }
    New-Item -ItemType Directory -Path $save | Out-Null
    $manifest.Token | Set-Content -LiteralPath $marker -Encoding Ascii
    foreach ($name in 'SYSTEM00000000','GRAPHICS000000') { Copy-Item -LiteralPath (Join-Path $Seed $name) -Destination $save }
}
Assert-Plain $route
Assert-Plain $save
Assert-Plain (Join-Path $save 'SYSTEM00000000')
if ((Read-LabMarker $marker) -cne $manifest.Token) { throw 'The save folder is not owned by this lab.' }
$selected = & (Join-Path $game 'save-resolver-native.exe') dir
if ($LASTEXITCODE -or $selected -ne $save) { throw "Native save resolver selected '$selected'; expected '$save'." }
"Verified independent native save and journal route: $save"
if ($Mode -eq 'Launch') {
    $siderRun = Start-Process -FilePath (Join-Path $sider 'sider.exe') -WorkingDirectory $sider -WindowStyle Hidden -PassThru
    $gameRun = Start-Process -FilePath (Join-Path $game 'FL_2027.exe') -WorkingDirectory $game -PassThru
    "Launched lab FL27 PID $($gameRun.Id), Sider PID $($siderRun.Id)."
}
if ($Mode -eq 'ArchiveProfile') {
    $archive = Join-Path $root ('profile-' + $manifest.Token)
    if (Test-Path -LiteralPath $archive) { throw 'The profile archive already exists.' }
    $before = @(Get-ProfileInventory $route $route)
    [IO.Directory]::Move($route, $archive)
    if (($before -join "`n") -cne (@(Get-ProfileInventory $archive $archive) -join "`n") -or
        (Test-Path -LiteralPath $route)) { throw 'Profile archive did not verify. Keep the archive for inspection.' }
    "Archived only the lab profile and verified its hashes: $archive"
}
