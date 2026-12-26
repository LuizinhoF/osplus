[CmdletBinding()]
param([string]$FixtureRoot)
$ErrorActionPreference = 'Stop'
$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
if (-not $FixtureRoot) { $FixtureRoot = Join-Path $repo ('.codex-work/pkg-' + [guid]::NewGuid().ToString('N').Substring(0,8)) }
$FixtureRoot = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($FixtureRoot)
if (Test-Path -LiteralPath $FixtureRoot) { throw 'FixtureRoot must not already exist. Tests retain their isolated output for inspection.' }
[IO.Directory]::CreateDirectory($FixtureRoot) | Out-Null
$script:checks = 0
function Assert-Test([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw "FAIL: $Message" }
    $script:checks++
}
function Assert-Throws([scriptblock]$Action, [string]$Message) {
    $threw = $false
    try { & $Action | Out-Null } catch { $threw = $true }
    Assert-Test $threw $Message
}
function Write-Fixture([string]$Path, [string]$Text) {
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path)) | Out-Null
    [IO.File]::WriteAllText($Path, $Text, [Text.UTF8Encoding]::new($false))
}
function Hash([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash }

# Copy unmodified scripts to an isolated repository, so their real default
# paths can be exercised without writing into this repo's artifacts or game.
$fixtureRepo = Join-Path $FixtureRoot 'repo'
foreach ($relative in @('ue-assets/package_logicmod.ps1','build_dist.ps1','deploy.ps1','tools/_lib.ps1')) {
    $copy = Join-Path $fixtureRepo $relative
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($copy)) | Out-Null
    Copy-Item -LiteralPath (Join-Path $repo $relative) -Destination $copy
}
$packer = Join-Path $fixtureRepo 'ue-assets/package_logicmod.ps1'
$cooked = Join-Path $FixtureRoot 'cooked'
Write-Fixture (Join-Path $cooked 'ModActor.uasset') 'synthetic actor'
Write-Fixture (Join-Path $cooked 'Chat/WBP_ModChat.uexp') 'synthetic widget'
Write-Fixture (Join-Path $cooked '_Scratch/Discard.uasset') 'excluded scratch'
Write-Fixture (Join-Path $cooked 'CustomPings/UI/Test.uasset') 'excluded prototype'
$fakePak = Join-Path $FixtureRoot 'fake-unrealpak.ps1'
Write-Fixture $fakePak @'
param([string]$Output, [string]$Create)
$response = $Create.Substring('-Create='.Length)
[IO.File]::WriteAllText($Output, [IO.File]::ReadAllText($response))
$global:LASTEXITCODE = 0
'@
$game = Join-Path $FixtureRoot 'Game'
$installed = Join-Path $game 'OmegaStrikers/Content/Paks/LogicMods/OSPlus.pak'
Write-Fixture $installed 'installed before'
Write-Fixture (Join-Path $game 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe') 'fixture, never executed'
$chat = Join-Path $game 'OmegaStrikers/Binaries/Win64/Mods/OSPlus/Scripts/chat.lua'
Write-Fixture $chat 'private test chat modification'
$originalGameHash = Hash $installed
$originalChatHash = Hash $chat
$defaultPak = Join-Path $fixtureRepo '.codex-work/packaged/OSPlus.pak'
$packageArgs = @{ CookedDirectory=$cooked; UnrealPakPath=$fakePak }
& $packer @packageArgs -WhatIf
Assert-Test (-not (Test-Path (Join-Path $fixtureRepo '.codex-work'))) 'WhatIf creates no output, response or directories'
& $packer @packageArgs
Assert-Test (Test-Path -LiteralPath $defaultPak) 'default packaging produces standalone artifact'
$responseText = [IO.File]::ReadAllText($defaultPak)
Assert-Test ($responseText.Contains('../../../OmegaStrikers/Content/Mods/OSPlus/ModActor.uasset')) 'native ModActor mount is preserved'
Assert-Test (-not $responseText.Contains('_Scratch') -and -not $responseText.Contains('CustomPings/UI/Test')) 'scratch and prototype exclusions remain'
Assert-Test ((Hash $installed) -eq $originalGameHash) 'packaging leaves installed pak unchanged'
$explicitPak = Join-Path $FixtureRoot 'explicit/OSPlus.pak'
& $packer @packageArgs -OutputPath $explicitPak
Assert-Test ((Hash $explicitPak) -eq (Hash $defaultPak)) 'explicit output consumes the same cooked inputs'
& $packer @packageArgs -OutputPath $explicitPak
Assert-Test ((Hash $explicitPak) -eq (Hash $defaultPak)) 'successful replacement of existing output works'
$processDirectory = Join-Path $FixtureRoot 'process-directory'
Write-Fixture (Join-Path $processDirectory 'cooked/ModActor.uasset') 'wrong location input'
$previousProcessDirectory = [Environment]::CurrentDirectory
Push-Location $FixtureRoot
try {
    [Environment]::CurrentDirectory = $processDirectory
    & $packer -CookedDirectory './cooked' -OutputPath './relative/OSPlus.pak' -UnrealPakPath './fake-unrealpak.ps1'
    $relativePak = Join-Path $FixtureRoot 'relative/OSPlus.pak'
    Assert-Test (Test-Path -LiteralPath $relativePak) 'relative output follows PowerShell location despite different process cwd'
    Assert-Test ((Hash $relativePak) -eq (Hash $defaultPak)) 'relative cooked directory follows PowerShell location'
    Assert-Test (-not (Test-Path -LiteralPath (Join-Path $processDirectory 'relative'))) 'relative packaging does not write under process cwd'
} finally {
    [Environment]::CurrentDirectory = $previousProcessDirectory
    Pop-Location
}
Assert-Throws { & $packer @packageArgs -OutputPath $installed } 'packaging refuses Content/Paks output'
Assert-Throws { & $packer @packageArgs -OutputPath (Join-Path $cooked 'output.pak') } 'packaging refuses output within cooked inputs'
$beforeFailure = Hash $explicitPak
Write-Fixture $fakePak @'
param([string]$Output, [string]$Create)
[IO.File]::WriteAllText($Output, 'partial failed pak')
$global:LASTEXITCODE = 17
'@
Assert-Throws { & $packer @packageArgs -OutputPath $explicitPak } 'native command failure fails packaging'
Assert-Test ((Hash $explicitPak) -eq $beforeFailure) 'failed packaging preserves previous output'
Assert-Test (@(Get-ChildItem -LiteralPath ([IO.Path]::GetDirectoryName($explicitPak)) -Force -File).Count -eq 1) 'failed packaging cleans its temporary files'
Write-Fixture $fakePak @'
param([string]$Output, [string]$Create)
$global:LASTEXITCODE = 0
'@
Assert-Throws { & $packer @packageArgs -OutputPath $explicitPak } 'zero exit without output fails packaging'
Assert-Test ((Hash $explicitPak) -eq $beforeFailure) 'missing output preserves previous artifact'
Write-Fixture $fakePak @'
param([string]$Output, [string]$Create)
[IO.File]::WriteAllText($Output, 'new output')
$global:LASTEXITCODE = 0
'@
$lockedOutput = [IO.File]::Open($explicitPak, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::None)
try {
    Assert-Throws { & $packer @packageArgs -OutputPath $explicitPak } 'locked destination fails promotion'
} finally { $lockedOutput.Dispose() }
Assert-Test ((Hash $explicitPak) -eq $beforeFailure) 'promotion failure preserves previous artifact'
Assert-Test (@(Get-ChildItem -LiteralPath ([IO.Path]::GetDirectoryName($explicitPak)) -Force -File).Count -eq 1) 'promotion failure cleans temporary files'

# Exercise the distribution script end-to-end with tiny fake sidecar tools.
# Its own copying and ZIP code run unchanged; no network or real build occurs.
foreach ($relative in @('mod/OSPlus/scripts/main.lua','data/emotes/catalog.json','data/localization/screens/chat.json',
    'sidecar/launch_hidden.vbs','ue4ss-bundle/UE4SS.dll','dist/install.bat','dist/install.sh','dist/uninstall.bat',
    'dist/uninstall.sh','dist/update.bat','dist/update.ps1','dist/update.sh','dist/README.txt')) {
    Write-Fixture (Join-Path $fixtureRepo $relative) 'synthetic build input'
}
Write-Fixture (Join-Path $fixtureRepo 'dist/version.json') '{"version":"0.4.1"}'
$fakeNode = Join-Path $FixtureRoot 'node.exe'
Write-Fixture $fakeNode 'synthetic node, never executed'
function Invoke-FixtureBuild([string]$Pak) {
    function npm { $global:LASTEXITCODE = 0 }
    function npx {
        if ($args[0] -eq 'esbuild') { Write-Fixture (Join-Path $PWD 'bundle.js') 'synthetic bundle' }
        $global:LASTEXITCODE = 0
    }
    function node { Write-Fixture (Join-Path $PWD 'sea-prep.blob') 'synthetic blob'; $global:LASTEXITCODE = 0 }
    function Get-Command { [pscustomobject]@{Source=$fakeNode} }
    $arguments = @{}
    if ($Pak) { $arguments.PakPath = $Pak }
    & (Join-Path $fixtureRepo 'build_dist.ps1') @arguments
}
function Read-ZipPak {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [IO.Compression.ZipFile]::OpenRead((Join-Path $fixtureRepo 'dist/OSPlus.zip'))
    try {
        $reader = [IO.StreamReader]::new($zip.GetEntry('mod/OSPlus.pak').Open())
        try { return $reader.ReadToEnd() } finally { $reader.Dispose() }
    } finally { $zip.Dispose() }
}
Invoke-FixtureBuild
Assert-Test ((Read-ZipPak) -ceq [IO.File]::ReadAllText($defaultPak)) 'distribution archive consumes default packaged artifact'
$releaseMarker = Join-Path $fixtureRepo 'dist/version.json'
$legacyZip = Hash (Join-Path $fixtureRepo 'dist/OSPlus.zip')
Write-Fixture $releaseMarker '{"version":"0.5.0"}'
Assert-Throws { Invoke-FixtureBuild $defaultPak } '0.5.0 refuses to package base OSPlus without Practice'
Assert-Test ((Hash (Join-Path $fixtureRepo 'dist/OSPlus.zip')) -eq $legacyZip) 'missing Practice payload preserves previous ZIP'
Write-Fixture $releaseMarker '{"version":"0.4.1"}'
Write-Fixture $explicitPak 'explicit selected pak'
Invoke-FixtureBuild $explicitPak
Assert-Test ((Read-ZipPak) -ceq 'explicit selected pak') 'distribution archive consumes explicit PakPath'
Write-Fixture (Join-Path $processDirectory 'explicit/OSPlus.pak') 'wrong process cwd pak'
Write-Fixture (Join-Path $processDirectory 'only-in-process-cwd.pak') 'must not be silently consumed'
Push-Location $FixtureRoot
try {
    [Environment]::CurrentDirectory = $processDirectory
    Invoke-FixtureBuild './explicit/OSPlus.pak'
    Assert-Test ((Read-ZipPak) -ceq 'explicit selected pak') 'relative distribution PakPath uses PowerShell location'
    Assert-Throws { Invoke-FixtureBuild './only-in-process-cwd.pak' } 'missing relative pak cannot fall back to process cwd file'
} finally {
    [Environment]::CurrentDirectory = $previousProcessDirectory
    Pop-Location
}
$zipBefore = Hash (Join-Path $fixtureRepo 'dist/OSPlus.zip')
$distPakBefore = Hash (Join-Path $fixtureRepo 'dist/OSPlus/mod/OSPlus.pak')
Assert-Throws { Invoke-FixtureBuild (Join-Path $FixtureRoot 'missing.pak') } 'missing pak fails distribution preflight'
Assert-Test ((Hash (Join-Path $fixtureRepo 'dist/OSPlus.zip')) -eq $zipBefore) 'missing pak preserves previous archive'
Assert-Test ((Hash (Join-Path $fixtureRepo 'dist/OSPlus/mod/OSPlus.pak')) -eq $distPakBefore) 'missing pak preserves previous staging tree'
Assert-Throws { Invoke-FixtureBuild $installed } 'distribution refuses installed game pak'

# Mock only the process query, within the synthetic deployment call scope.
# Production deploy still checks real processes before any replacement.
function Invoke-FixtureDeploy([switch]$Running, [switch]$Preview, [string]$GameDirectory=$game, [string]$Pak=$explicitPak) {
    function Get-Process { if ($Running) { [pscustomobject]@{Name='OmegaStrikers-Win64-Shipping'} } }
    & (Join-Path $fixtureRepo 'deploy.ps1') -GamePath $GameDirectory -PakPath $Pak -WhatIf:$Preview
}
Invoke-FixtureDeploy -Preview
Assert-Test ((Hash $installed) -eq $originalGameHash) 'deploy WhatIf preserves installed pak'
Assert-Throws { Invoke-FixtureDeploy -Running } 'pak deployment refuses running game'
Assert-Test ((Hash $installed) -eq $originalGameHash) 'running-game refusal preserves installed pak'
Invoke-FixtureDeploy
Assert-Test ((Hash $installed) -eq (Hash $explicitPak)) 'explicit pak deployment installs selected artifact'
Assert-Test ((Hash $chat) -eq $originalChatHash) 'pak-only deployment preserves modified Lua'
$backups = @(Get-ChildItem (Join-Path $fixtureRepo '.codex-work/deploy-backups') -File)
Assert-Test ($backups.Count -eq 1 -and (Hash $backups[0].FullName) -eq $originalGameHash) 'pak replacement preserves prior bytes in one backup'
Invoke-FixtureDeploy
Assert-Test (@(Get-ChildItem (Join-Path $fixtureRepo '.codex-work/deploy-backups') -File).Count -eq 1) 'matching pak causes no replacement or duplicate backup'
Write-Fixture $explicitPak 'relative deployment selected pak'
Push-Location $FixtureRoot
try {
    [Environment]::CurrentDirectory = $processDirectory
    Invoke-FixtureDeploy -GameDirectory './Game' -Pak './explicit/OSPlus.pak'
    Assert-Test ((Hash $installed) -eq (Hash $explicitPak)) 'relative deploy input and game root use PowerShell location'
    Assert-Test (-not (Test-Path -LiteralPath (Join-Path $processDirectory 'Game'))) 'relative deployment never creates a game under process cwd'
} finally {
    [Environment]::CurrentDirectory = $previousProcessDirectory
    Pop-Location
}
$oldSidecar = Join-Path $game 'OmegaStrikers/Binaries/Win64/Mods/OSPlus/sidecar/OSPlus.exe'
Write-Fixture $oldSidecar 'legacy sidecar without its launcher'
Assert-Throws { & (Join-Path $fixtureRepo 'deploy.ps1') -GamePath $game } 'Lua sync protects an older install missing OSPlusLaunch.dll'
Assert-Test ((Hash $chat) -eq $originalChatHash) 'blocked sync preserves old scripts'
Write-Output "PASS $script:checks packaging pipeline checks. Fixtures: $FixtureRoot"
