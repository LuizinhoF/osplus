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
function Invoke-SetupCase([string]$Locale, [switch]$Remove, [string]$ExpectError, [string]$ExpectWarning,
        $RuntimeApproval = $null, [switch]$RemoveRuntime) {
    [Threading.Thread]::CurrentThread.CurrentUICulture = [Globalization.CultureInfo]::GetCultureInfo($Locale)
    $steps = [Collections.Generic.List[string]]::new()
    $progress = [Delegate]::CreateDelegate([Action[string]], $steps, 'Add')
    if ($ExpectError) { $before = Get-TestImage }
    $problem = $null
    try {
        # Only simulated runtime files can be targeted. Never opt into personal data removal.
        $message = $program.GetMethod('Run', $flags).Invoke($null, [object[]]@($game.psobject.BaseObject, [bool]$Remove, [bool]$RemoveRuntime, $false, $progress,$null,$RuntimeApproval))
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
    if ($RuntimeApproval -like 'Replace-*') {
        Assert-SetupCase ($steps.Count -eq 2 -and $steps[0] -match 'Backing up|Salvando' -and $steps[1].StartsWith($prefix)) 'Backup before apply'
    } else {
        Assert-SetupCase ($steps.Count -eq 1 -and $steps[0].StartsWith($prefix)) "$Locale $prefix callback exactly once"
    }
    if ($ExpectWarning) {
        Assert-SetupCase ($message -match $ExpectWarning) "Localized compatibility warning ($Locale): $message"
    } else {
        Assert-SetupCase (!$message) "No warnings for compatible files ($Locale)"
    }
}

function Get-RuntimeReview([string]$ExpectedKind) {
    $before = Get-TestImage
    $events = [Collections.Generic.List[string]]::new()
    $progress = [Delegate]::CreateDelegate([Action[string]], $events, 'Add')
    $review = $null
    try {
        $null = $program.GetMethod('Run', $flags).Invoke($null, [object[]]@($game.psobject.BaseObject,$false,$false,$false,$progress,$null,$null))
    } catch { $review = $_.Exception.GetBaseException() }
    if (!$review -or $review.GetType().Name -ne 'RuntimeChoiceRequiredException') { throw "No runtime choice: $review" }
    Assert-SetupCase ($review.Token -cmatch '^[0-9a-f]{64}$' -and $review.Kind -ceq $ExpectedKind -and
        $review.Bundled -ceq '3.0.1-946-g265115c0' -and !$events.Count -and $before -ceq (Get-TestImage)) "Review $ExpectedKind UE4SS before changing files"
    return $review.Token
}

function Write-VersionedRuntime([string]$Path, [string]$Version) {
    $fixtureSource = Join-Path $fixture 'Runtime.cs'
    Write-TestFile $fixtureSource ('[assembly:System.Reflection.AssemblyFileVersion("' + $Version + '")] public class Stub {}')
    Invoke-External 'Build inert version resource fixture' {
        & "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:library "/out:$Path" $fixtureSource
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
    # Corrupt package bytes can never authorize replacing an installed runtime.
    $runtime = Join-Path $bin 'UE4SS.dll'
    $bundled = Join-Path $pkg 'ue4ss-files/UE4SS.dll'
    $backup = Join-Path $fixture 'UE4SS.dll'
    Write-TestFile "$bin/Mods/AnotherMod/Scripts/main.lua" 'another mod'
    Write-TestFile "$bin/UE4SS-settings.ini" '[General]'
    Write-TestFile $runtime 'different runtime'
    $unknown = Get-RuntimeReview Unknown
    Invoke-SetupCase en-US -RuntimeApproval "Keep-$unknown" -ExpectError '^Installing OSPlus alone requires'
    Write-TestFile $runtime 'changed runtime'
    Invoke-SetupCase pt-BR -RuntimeApproval "Replace-$unknown" -ExpectError '^Os arquivos mudaram'
    Write-TestFile $runtime 'different runtime'
    Write-TestFile $bundled 'damaged package'
    Invoke-SetupCase en-US -RuntimeApproval "Replace-$unknown" -ExpectError '^The UE4SS\.dll in Setup failed verification\. Download OSPlus-Setup\.exe .+\.$'
    [IO.File]::Move($runtime, $backup)
    Invoke-SetupCase pt-BR -ExpectError '^Falha ao verificar o UE4SS\.dll do instalador\. Baixe OSPlus-Setup\.exe .+\.$'
    Copy-Item -LiteralPath "$source/ue4ss-files/UE4SS.dll" -Destination $bundled -Force
    Invoke-SetupCase en-US -RuntimeApproval "Replace-$unknown" -ExpectError '^The files changed'
    Invoke-SetupCase pt-BR -ExpectWarning '^Esta vers.o .*n.o foi testada'
    Assert-SetupCase ((Get-FileHash -LiteralPath $runtime).Hash -ceq (Get-FileHash -LiteralPath $bundled).Hash -and
        [IO.File]::ReadAllText($backup) -ceq 'different runtime' -and
        [IO.File]::ReadAllText("$bin/UE4SS-settings.ini") -ceq '[General]' -and
        [IO.File]::ReadAllText("$bin/Mods/AnotherMod/Scripts/main.lua") -ceq 'another mod') 'Retry installs the bundled DLL and preserves the backup, settings and other mods'
    Assert-SetupCase ((Get-TestVersion) -ceq $version -and [IO.File]::Exists("$base/sidecar/OSPlusLaunch.dll") -and
        [IO.File]::Exists("$party/Scripts/main.lua")) 'Full install and installed version readback'
    Write-TestFile "$base/sidecar/config.json" 'custom settings'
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
    Write-VersionedRuntime $runtime '2.9.0.0'
    $older = Get-RuntimeReview Older
    $oldRuntimeHash = (Get-FileHash -LiteralPath $runtime).Hash
    Invoke-SetupCase pt-BR -RuntimeApproval "Keep-$older" -ExpectError '^Os arquivos mudaram'
    function Invoke-RecoveryCase($token) {
        $program.GetMethod('Run', $flags).Invoke($null, [object[]]@($game.psobject.BaseObject,$false,$false,$false,$callback,$token,"Replace-$older"))
    }
    function Get-RecoveryReview([string[]]$ExpectedPaks) {
        $before = Get-TestImage
        $review = $null
        try { $null = Invoke-RecoveryCase $null }
        catch { $review = $_.Exception.GetBaseException() }
        if (!$review -or $review.GetType().Name -ne 'RecoveryRequiredException') {throw "No review: $review"}
        Assert-SetupCase ($review.Token -cmatch '^[0-9a-f]{64}$' -and $review.Message -match 'Scripts/main.lua' -and
            $review.Message -match 'LogicMods/OSPlus.pak' -and $review.Message -match 'Mods/mods.txt' -and
            $review.Message -match 'Win64/UE4SS.dll' -and $review.Message -notmatch 'config.json|AnotherMod' -and
            $before -ceq (Get-TestImage)) 'Review includes the DLL and only existing targets and leaves all files unchanged'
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
    Assert-SetupCase ((Get-FileHash -LiteralPath "$oldBin/UE4SS.dll").Hash -ceq $oldRuntimeHash -and
        (Get-FileHash -LiteralPath $runtime).Hash -ceq (Get-FileHash -LiteralPath $bundled).Hash) 'Verified runtime backup and bundled replacement with legacy conflicts'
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
    # Exercise an installed UE4SS in the upstream subfolder. Mod-only may
    # register OSPlus in mods.txt, but must not repair or replace UE4SS files.
    [IO.File]::Delete($runtime)
    [IO.File]::Delete("$bin/dwmapi.dll")
    $nested = Join-Path $bin 'ue4ss'
    $runtime = Join-Path $nested 'UE4SS.dll'
    $modList = Join-Path $nested 'Mods/mods.txt'
    $customList = "BPModLoaderMod : 1" + [Environment]::NewLine + "ExistingMod : 1" + [Environment]::NewLine
    Write-TestFile $modList $customList
    Write-TestFile "$nested/$loader" 'existing loader'
    Write-TestFile "$nested/Mods/shared/UEHelpers/UEHelpers.lua" 'existing helpers'
    Write-TestFile "$nested/UE4SS-settings.ini" 'existing settings'
    Write-TestFile $exe 'synthetic shipping binary'
    Write-VersionedRuntime $runtime '3.0.1.0'
    $null = Get-RuntimeReview Unknown
    Write-VersionedRuntime $runtime '3.0.1.945'
    $null = Get-RuntimeReview Older
    Write-VersionedRuntime $runtime '3.0.1.947'
    $null = Get-RuntimeReview Newer
    Write-VersionedRuntime $runtime '4.0.0.0'
    $newerHash = (Get-FileHash -LiteralPath $runtime).Hash
    $newer = Get-RuntimeReview Newer
    Write-TestFile $modList ($customList + 'edit')
    Invoke-SetupCase en-US -RuntimeApproval "Keep-$newer" -ExpectError '^The files changed'
    Write-TestFile $modList $customList
    Invoke-SetupCase en-US -RuntimeApproval "Keep-$newer" -ExpectWarning '^Kept your UE4SS version.*unstable'
    Assert-SetupCase ((Get-TestVersion) -ceq $version -and [IO.File]::Exists("$nested/Mods/OSPlusPartyPractice/Scripts/main.lua") -and
        [IO.File]::ReadAllText($modList).Contains('ExistingMod : 1') -and [IO.File]::ReadAllText($modList).Contains('OSPlus : 1') -and
        (Get-FileHash -LiteralPath $runtime).Hash -ceq $newerHash -and ![IO.File]::Exists("$bin/UE4SS.dll") -and
        ![IO.File]::Exists("$bin/dwmapi.dll") -and ![IO.File]::Exists("$nested/dwmapi.dll") -and
        [IO.File]::ReadAllText("$nested/$loader") -ceq 'existing loader' -and
        [IO.File]::ReadAllText("$nested/Mods/shared/UEHelpers/UEHelpers.lua") -ceq 'existing helpers' -and
        [IO.File]::ReadAllText("$nested/UE4SS-settings.ini") -ceq 'existing settings') 'Kept newer runtime and registered OSPlus in its own layout'
    Write-TestFile $runtime 'unknown build'
    $unknown = Get-RuntimeReview Unknown
    $unchanged = Get-TestImage
    Invoke-SetupCase pt-BR -RuntimeApproval "Keep-$unknown" -ExpectWarning '^Sua vers.o do UE4SS.*inst.vel'
    Assert-SetupCase ((Get-TestImage) -ceq $unchanged) 'Mod-only reinstall preserves unknown build and all settings'
    Copy-Item -LiteralPath "$pkg/ue4ss-files/$loader" -Destination "$nested/$loader" -Force
    Invoke-SetupCase en-US -Remove -RemoveRuntime -ExpectWarning '^Kept the existing UE4SS installation'
    Assert-SetupCase ([IO.File]::ReadAllText($runtime) -ceq 'unknown build' -and
        [IO.File]::Exists("$nested/$loader") -and
        [IO.File]::ReadAllText($modList) -ceq $customList -and $null -eq (Get-TestVersion)) 'Nested uninstall preserves third-party UE4SS and mod registrations'
    $replace = Get-RuntimeReview Unknown
    # Allow reads during planning and backup, but fail File.Replace on the
    # list after the runtime and mod payload have already been installed.
    $steps.Clear()
    $failure = $null
    $lock = [IO.File]::Open($modList, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
    try {
        $null = $program.GetMethod('Execute', $flags).Invoke($null, [object[]]@('Install',$game.psobject.BaseObject,
            $false,$false,$callback,$null,"Replace-$replace"))
    } catch { $failure = $_.Exception.GetBaseException() }
    finally { $lock.Dispose() }
    $retained = @(Get-ChildItem -LiteralPath "$game/OSPlus-backups" -Directory | Where-Object FullName -ne $copy)
    Assert-SetupCase ($failure -and $steps.Count -eq 2 -and $retained.Count -eq 1 -and
        [IO.File]::ReadAllText("$($retained[0].FullName)/OmegaStrikers/Binaries/Win64/ue4ss/UE4SS.dll") -ceq 'unknown build' -and
        [IO.File]::ReadAllText($runtime) -ceq 'unknown build' -and [IO.File]::ReadAllText($modList) -ceq $customList -and
        ![IO.File]::Exists("$bin/dwmapi.dll") -and ![IO.File]::Exists("$nested/Mods/OSPlus/Scripts/main.lua") -and
        $null -eq (Get-TestVersion)) 'Failed apply rolls back the runtime and new files and retains a permanent backup'
    Invoke-SetupCase en-US -RuntimeApproval "Replace-$replace" -ExpectWarning '^Backup saved in '
    $copies = @(Get-ChildItem -LiteralPath "$game/OSPlus-backups" -Directory | Where-Object { $_.FullName -notin $copy,$retained[0].FullName })
    $saved = Join-Path $copies[0].FullName 'OmegaStrikers/Binaries/Win64/ue4ss'
    Assert-SetupCase ($copies.Count -eq 1 -and [IO.File]::ReadAllText("$saved/UE4SS.dll") -ceq 'unknown build' -and
        [IO.File]::ReadAllText("$saved/Mods/mods.txt") -ceq $customList -and
        (Get-FileHash -LiteralPath $runtime).Hash -ceq (Get-FileHash -LiteralPath $bundled).Hash -and
        [IO.File]::Exists("$bin/dwmapi.dll") -and ![IO.File]::Exists("$nested/dwmapi.dll")) 'Approved replacement backs up nested DLL and list and supplies missing proxy next to game'
    Invoke-SetupCase en-US
    [pscustomobject]@{ passed=$results.Count; cases=$results; version=$version; gameLaunched=$false } | ConvertTo-Json
} finally {
    [Threading.Thread]::CurrentThread.CurrentUICulture = $previousCulture
    if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($fixture)) -ieq $temp.TrimEnd('\') -and
        (Split-Path -Leaf $fixture) -match '^OSPlusSetup-[a-f0-9]{32}$') {
        Remove-Item -LiteralPath $fixture -Recurse -Force
    }
}
