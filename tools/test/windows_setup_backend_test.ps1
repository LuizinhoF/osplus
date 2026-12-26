#requires -Version 5.1
# Exercise the setup backend without opening a form, Steam, the game, or an elevation prompt.
# Use 64-bit Windows PowerShell and the OSPlus directory staged by build_dist.ps1.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Package)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3
if ($PSVersionTable.PSEdition -ne 'Desktop' -or ![Environment]::Is64BitProcess) {
    throw 'Use 64-bit Windows PowerShell 5.1 for the .NET Framework setup tests.'
}
. "$PSScriptRoot\..\_lib.ps1"
. "$PSScriptRoot\..\release\windows_components.ps1"

$source = (Resolve-Path -LiteralPath $Package).ProviderPath
$temp = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$fixture = Join-Path $temp ('OSPlusSetup-' + [guid]::NewGuid().ToString('N'))
$pkg = Join-Path $fixture 'OSPlus release'
$game = Join-Path $fixture ("Jo" + [char]0xE3 + "o's game & mods!")
$bin = Join-Path $game 'OmegaStrikers/Binaries/Win64'
$base = Join-Path $bin 'Mods/OSPlus'
$party = Join-Path $bin 'Mods/OSPlusPartyPractice'
$exe = Join-Path $bin 'OmegaStrikers-Win64-Shipping.exe'
$steam = Join-Path $game 'Engine/Binaries/ThirdParty/Steamworks/Steamv153/Win64/steam_api64.dll'
$installer = Join-Path $pkg 'practice.ps1'
$enc = [Text.UTF8Encoding]::new($false)
$results = [Collections.Generic.List[string]]::new()
$previousCulture = [Threading.Thread]::CurrentThread.CurrentUICulture
$flags = [Reflection.BindingFlags]'NonPublic,Static'

function Write-TestFile([string]$Path, [string]$Text) {
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path))
    [IO.File]::WriteAllText($Path, $Text, $enc)
}
function Assert-SetupCase([bool]$Passed, [string]$Description) {
    if (!$Passed) { throw "Setup check failed: $Description" }
    $results.Add($Description)
}
function Get-SetupProgram {
    # Load a byte copy so the test can restore/delete its files on Windows.
    $assembly = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes("$pkg/OSPlus Setup.exe"))
    $type = $assembly.GetType('OSPlus.Setup.Program', $true)
    $type.GetField('Root', $flags).SetValue($null, $pkg)
    [void]$type.GetMethod('CheckPackage', $flags).Invoke($null, $null)
    return $type
}
function Get-TestVersion {
    return $program.GetMethod('InstalledVersion', $flags).Invoke($null, [object[]]@($game.psobject.BaseObject))
}
function Get-TestImage {
    return ((Get-ChildItem -LiteralPath $game -Force -File -Recurse | Sort-Object FullName | ForEach-Object {
        $_.FullName + '=' + (Get-FileHash -LiteralPath $_.FullName).Hash
    }) -join ';')
}
function Invoke-SetupCase([string]$Locale, [switch]$Remove, [string]$ExpectError, [string]$ExpectWarning) {
    [Threading.Thread]::CurrentThread.CurrentUICulture = [Globalization.CultureInfo]::GetCultureInfo($Locale)
    $steps = [Collections.Generic.List[string]]::new()
    $progress = [Delegate]::CreateDelegate([Action[string]], $steps, 'Add')
    if ($ExpectError) { $before = Get-TestImage }
    $problem = $null
    try {
        # Exercise the wizard callback. Never opt into shared runtime or personal data removal.
        $message = $program.GetMethod('Run', $flags).Invoke($null, [object[]]@($game.psobject.BaseObject, [bool]$Remove, $false, $false, $progress,$null))
    } catch {
        $problem = $_.Exception.GetBaseException().Message
    }
    if ($ExpectError) {
        Assert-SetupCase ($problem -match $ExpectError -and !$steps.Count -and (Get-TestImage) -ceq $before) "Rejected before apply ($Locale, $ExpectError). Error received: $problem"
        return
    }
    if ($problem) { throw "Unexpected setup backend error: $problem" }
    $prefix = if ($Remove) { if ($Locale -eq 'pt-BR') { 'Removendo' } else { 'Removing' } }
              else { if ($Locale -eq 'pt-BR') { 'Instalando' } else { 'Installing' } }
    Assert-SetupCase ($steps.Count -eq 1 -and $steps[0].StartsWith($prefix)) "$Locale $prefix callback exactly once"
    if ($ExpectWarning) {
        Assert-SetupCase ($message -match $ExpectWarning) "Localized compatibility warning ($Locale): $message"
    } else {
        Assert-SetupCase (!$message) "No warnings for compatible files ($Locale)"
    }
}

try {
    [void][IO.Directory]::CreateDirectory($fixture)
    Copy-Item -LiteralPath $source -Destination $pkg -Recurse
    $version = ([IO.File]::ReadAllText("$pkg/version.json") | ConvertFrom-Json).version
    $program = Get-SetupProgram
    Assert-SetupCase ($null -eq (Get-TestVersion)) 'Packaged wizard accepts its original script and sees no installed version'
    Write-TestFile "$game/OmegaStrikers.exe" 'synthetic game'
    Write-TestFile $exe 'synthetic shipping binary'
    Write-TestFile $steam 'synthetic steam library'
    $original = [IO.File]::ReadAllText($installer)
    # Stub only process lookup and the two synthetic game hashes in the disposable copy.
    $stub = @'
function Get-SetupTestProcess {
    if ($GamePath -cne (Join-Path (Split-Path -Parent $PSScriptRoot) ("Jo" + [char]0xE3 + "o's game & mods!"))) { throw 'Expected synthetic path' }
    return [IO.File]::Exists((Join-Path $GamePath 'fixture.running'))
}
function Assert-GameClosed
'@
    $patched = $original.Replace('Get-Process -Name', 'Get-SetupTestProcess -Name').Replace('function Assert-GameClosed', $stub)
    $patched = $patched.Replace('$installedGame -cne $gameHash', ('$installedGame -cne ''' + (Get-FileHash -LiteralPath $exe).Hash.ToLowerInvariant() + ''''))
    $patched = $patched.Replace('$installedSteam -cne $steamHash', ('$installedSteam -cne ''' + (Get-FileHash -LiteralPath $steam).Hash.ToLowerInvariant() + ''''))
    Write-TestFile $installer $patched
    $rejected = $false
    try { $program.GetMethod('CheckPackage', $flags).Invoke($null, $null) }
    catch { $rejected = $_.Exception.GetBaseException() -is [IO.InvalidDataException] }
    Assert-SetupCase $rejected 'Original package rejects a modified installer'

    # Recompile the real wizard source with a pin for the test-only script.
    New-SetupIcon "$pkg/OSPlus.ico"
    Build-OSPlusSetup -Output $pkg -Installer $installer -Version $version | Out-Host
    $program = Get-SetupProgram
    Write-TestFile "$game/fixture.running" 'busy'
    Invoke-SetupCase en-US -ExpectError '^Close Omega Strikers'
    Invoke-SetupCase pt-BR -ExpectError '^Feche o Omega Strikers'
    [IO.File]::Delete("$game/fixture.running")
    Write-TestFile $steam 'wrong Steam library'
    Invoke-SetupCase pt-BR -ExpectError '^Verifique .*Steam'
    Write-TestFile $steam 'synthetic steam library'
    Write-TestFile $exe 'different shipping build'
    Invoke-SetupCase pt-BR -ExpectWarning '^Esta vers.o .*n.o foi testada'
    Assert-SetupCase ((Get-TestVersion) -ceq $version -and [IO.File]::Exists("$base/sidecar/OSPlusLaunch.dll") -and
        [IO.File]::Exists("$party/Scripts/main.lua")) 'Full install and installed version readback'
    Write-TestFile "$base/sidecar/config.json" 'custom settings'
    Write-TestFile "$bin/Mods/AnotherMod/Scripts/main.lua" 'another mod'
    Write-TestFile "$bin/UE4SS-settings.ini" '[General]'
    $installed = Get-TestImage
    Invoke-SetupCase en-US -ExpectWarning "^This version of Omega Strikers hasn't been tested"
    Assert-SetupCase ((Get-TestImage) -ceq $installed) 'Reinstall preserves custom settings and other mods'
    # An interrupted UE4SS installation can leave its matching DLL without the
    # Blueprint loader. The unknown shipping build still warrants only a warning.
    $loader = 'Mods/BPModLoaderMod/Scripts/main.lua'
    [IO.File]::Delete((Join-Path $bin $loader))
    $list = "$bin/Mods/mods.txt"
    $originalList = [IO.File]::ReadAllBytes($list)
    Write-TestFile $list ([IO.File]::ReadAllText($list).Replace('BPModLoaderMod : 1','BPModLoaderMod : 0'))
    Invoke-SetupCase pt-BR -ExpectError '^Em Mods.+ative o BPModLoaderMod.+novamente\.$'
    [IO.File]::WriteAllBytes($list,$originalList)
    Invoke-SetupCase pt-BR -ExpectWarning '^Esta vers.o .*n.o foi testada'
    Assert-SetupCase ((Get-TestImage) -ceq $installed) 'Repaired only the missing Blueprint loader, preserving UE4SS settings, OSPlus config and unrelated mods'
    Write-TestFile $exe 'synthetic shipping binary'
    Invoke-SetupCase en-US
    Invoke-SetupCase pt-BR -Remove
    Assert-SetupCase ($null -eq (Get-TestVersion) -and ![IO.File]::Exists("$base/sidecar/OSPlusLaunch.dll") -and
        ![IO.File]::Exists("$party/Scripts/main.lua") -and [IO.File]::Exists("$bin/UE4SS.dll") -and
        [IO.File]::ReadAllText("$base/sidecar/config.json") -ceq 'custom settings' -and
        [IO.File]::ReadAllText("$bin/Mods/AnotherMod/Scripts/main.lua") -ceq 'another mod') 'Uninstall removes managed code and preserves settings, shared runtime and unrelated mods'
    # Reproduce the two consecutive upgrade failures in the same game:
    # missing BP loader and unversioned OSPlus leftovers. Never approve
    # any file set other than the exact one reviewed.
    $oldScript = "$base/Scripts/main.lua"
    $pakDir = 'OmegaStrikers/Content/Paks/LogicMods'
    $oldPak = "$game/$pakDir/OSPlus.pak"
    $manifest = [IO.File]::ReadAllText("$pkg/practice/bundle-manifest.json") | ConvertFrom-Json
    $practicePaks = @($manifest.files | Where-Object { $_.path -cmatch '^pak/[^/]+\.pak$' })
    $ui = 'OSPlusPracticeUI.pak'
    $sources = @{'OSPlus.pak' = "$pkg/mod/OSPlus.pak"}
    foreach ($item in $practicePaks) {
        $sources.Add($item.path.Substring(4), "$pkg/practice/$($item.path)")
    }
    Assert-SetupCase ($practicePaks.Count -eq 7 -and $sources.ContainsKey($ui) -and
        ![IO.File]::Exists("$base/version.json") -and ![IO.File]::Exists("$base/.osplus-public.json") -and
        ![IO.File]::Exists("$party/.osplus-public.json")) 'Seven Practice PAKs in package, no marker or receipts in fixture'
    [IO.File]::Delete((Join-Path $bin $loader))
    Write-TestFile $oldScript 'older script'
    Write-TestFile $oldPak 'older pak'
    Write-TestFile "$game/$pakDir/Unrelated.pak" 'other mod content'
    Write-TestFile $exe 'different shipping build'
    $oldList = (Get-FileHash -LiteralPath $list).Hash
    $steps = [Collections.Generic.List[string]]::new()
    $callback = [Delegate]::CreateDelegate([Action[string]], $steps, 'Add')
    function Invoke-RecoveryCase($token) {
        $program.GetMethod('Run', $flags).Invoke($null, [object[]]@($game.psobject.BaseObject,$false,$false,$false,$callback,$token))
    }
    function Get-RecoveryReview([string[]]$ExpectedPaks) {
        $before = Get-TestImage
        $review = $null
        try { $null = Invoke-RecoveryCase $null }
        catch { $review = $_.Exception.GetBaseException() }
        if (!$review -or $review.GetType().Name -ne 'RecoveryRequiredException') {throw "No review: $review"}
        Assert-SetupCase ($review.Token -cmatch '^[0-9a-f]{64}$' -and $review.Message -match 'Scripts/main.lua' -and
            $review.Message -match 'LogicMods/OSPlus.pak' -and $review.Message -match 'Mods/mods.txt' -and
            $review.Message -notmatch 'config.json|AnotherMod' -and $before -ceq (Get-TestImage)) 'Review lists only existing targets and leaves all files unchanged'
        $listed = @($review.Message -split '\r?\n' | Where-Object { $_ -match '\.pak$' })
        $expected = @($ExpectedPaks | ForEach-Object { "$pakDir/$_" })
        Assert-SetupCase ($listed.Count -eq $expected.Count -and
            !(Compare-Object $expected $listed -CaseSensitive)) "Review contains exactly $($expected.Count) known PAKs"
        return $review.Token
    }
    function Assert-StaleApproval($approval) {
        $before = Get-TestImage
        $rejected = $false
        try { $null = Invoke-RecoveryCase $approval }
        catch { $rejected = $_.Exception.GetBaseException().Message -match 'arquivos mudaram' }
        Assert-SetupCase ($rejected -and $before -ceq (Get-TestImage) -and !(Test-Path "$game/OSPlus-backups")) 'Stale approval cannot overwrite new changes'
    }
    $approval = Get-RecoveryReview @('OSPlus.pak')
    Write-TestFile $oldScript 'recent edit'
    Assert-StaleApproval $approval
    # First isolate the reported UI failure, then exercise a whole prior lineup,
    # including a file identical to the one about to be installed.
    Write-TestFile "$game/$pakDir/$ui" 'older Practice UI'
    $null = Get-RecoveryReview @('OSPlus.pak', $ui)
    $copied = $false
    foreach ($name in $sources.Keys) {
        if ($name -in 'OSPlus.pak',$ui) { continue }
        if (!$copied) {
            Copy-Item -LiteralPath $sources[$name] -Destination "$game/$pakDir/$name"
            $copied = $true
        } else { Write-TestFile "$game/$pakDir/$name" "older $name" }
    }
    $approval = Get-RecoveryReview @($sources.Keys)
    Write-TestFile "$game/$pakDir/$ui" 'changed Practice UI'
    Assert-StaleApproval $approval
    $approval = Get-RecoveryReview @($sources.Keys)
    $hashes = @{}
    foreach ($name in $sources.Keys) { $hashes[$name] = (Get-FileHash -LiteralPath "$game/$pakDir/$name").Hash }
    $result = Invoke-RecoveryCase $approval
    $copies = @(Get-ChildItem -LiteralPath "$game/OSPlus-backups" -Directory)
    $copy = $copies[0].FullName
    $oldBin = Join-Path $copy 'OmegaStrikers/Binaries/Win64'
    foreach ($name in $sources.Keys) {
        Assert-SetupCase ((Get-FileHash -LiteralPath "$copy/$pakDir/$name").Hash -ceq $hashes[$name] -and
            (Get-FileHash -LiteralPath "$game/$pakDir/$name").Hash -ceq (Get-FileHash -LiteralPath $sources[$name]).Hash) "Verified original backup and installed bytes for $name"
    }
    Assert-SetupCase (![IO.File]::Exists("$copy/$pakDir/Unrelated.pak") -and
        [IO.File]::ReadAllText("$game/$pakDir/Unrelated.pak") -ceq 'other mod content') 'Unrelated PAK untouched and not copied'
    Assert-SetupCase ($copies.Count -eq 1 -and $result.Contains($copy) -and $result -match 'Esta vers.o .*n.o foi testada' -and
        [IO.File]::ReadAllText("$oldBin/Mods/OSPlus/Scripts/main.lua") -ceq 'recent edit' -and
        [IO.File]::ReadAllText("$copy/OmegaStrikers/Content/Paks/LogicMods/OSPlus.pak") -ceq 'older pak' -and
        (Get-FileHash -LiteralPath "$oldBin/Mods/mods.txt").Hash -ceq $oldList) 'Verified permanent backup and localized path'
    Assert-SetupCase ((Get-TestVersion) -ceq $version -and [IO.File]::Exists((Join-Path $bin $loader)) -and
        [IO.File]::ReadAllText("$base/sidecar/config.json") -ceq 'custom settings' -and
        [IO.File]::ReadAllText("$bin/Mods/AnotherMod/Scripts/main.lua") -ceq 'another mod') 'Recovery restores runtime and preserves settings and other mods'
    Invoke-SetupCase pt-BR -Remove
    Assert-SetupCase ([IO.File]::Exists("$oldBin/Mods/OSPlus/Scripts/main.lua")) 'Uninstall leaves verified backup intact'
    [pscustomobject]@{ passed=$results.Count; cases=$results; version=$version; gameLaunched=$false } | ConvertTo-Json
} finally {
    [Threading.Thread]::CurrentThread.CurrentUICulture = $previousCulture
    if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($fixture)) -ieq $temp.TrimEnd('\') -and
        (Split-Path -Leaf $fixture) -match '^OSPlusSetup-[a-f0-9]{32}$') {
        Remove-Item -LiteralPath $fixture -Recurse -Force
    }
}
