#requires -Version 5.1
# Public Windows installer. Build one verified plan for the base mod, Practice,
# and any new runtime. Only the two exact, owned mod names change in mods.txt.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Preflight','Install','Uninstall','Discover')][string]$Mode,
    [string]$GamePath,
    [switch]$Interactive,
    [switch]$Elevated,
    [switch]$Wizard,
    [switch]$RemoveRuntime,
    [switch]$RemovePlayerData,
    [ValidatePattern('^[a-f0-9]{64}$')][string]$RecoveryToken,
    [ValidatePattern('^(Replace|Keep)-[a-f0-9]{64}$')][string]$RuntimeApproval
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3
if ($Wizard) {
    [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
    if ($Interactive -or $Elevated -or (!$GamePath -and $Mode -ne 'Discover')) { throw 'Setup requires a selected game folder.' }
}
if (($RemoveRuntime -or $RemovePlayerData) -and (!$Wizard -or $Mode -ne 'Uninstall')) {
    throw 'Optional cleanup requires the removal page in Setup.'
}
if (($RecoveryToken -or $RuntimeApproval) -and (!$Wizard -or $Mode -ne 'Install')) { throw 'Unexpected OSPlus approval.' }
$utf8 = [Text.UTF8Encoding]::new($false, $true)
$party = 'OSPlusPartyPractice'
$gameHash = '2100f77fd72283b4ae436e7824998df334d571e895314c24a0e0ccb8661b3e1c'
$steamHash = '4df999c0c8cb12589f0864d52be5d4c775577aeb27fee28b49b188f9ba083eea'
$runtimeHash = 'df9e6e9a2280972b1c28ce590700feacc752b447204f8baadeb95f5776957055'
$runtimeVersion = '3.0.1-946-g265115c0'
# Same canonical, ordinal-sorted inventories as the Proton installer.
$practiceInventory = '99508ac9a14abf6858ef546ef28b070034f21a0474e211a05efd4fcb316bb4cd'
$baseInventory = '2afe3df6a34472c724c187f3784c1b49c91f4509d87e79d039c678af94cfebf1'
$runtimeInventory = '24ff8226c1cf8664e3c4b9771e052990538a296ee7bce5ada3ecb1cd077457b3'
$legacyInventory = '87c63431d0d57463f4414f620041c5f2b2baff3bbef61b7b2a71e0205a1368f4'

function Write-SetupWarning([string]$Message) {
    if ($Wizard) { [Console]::WriteLine('OSPLUS:WARN ' + $Message) }
    else { Write-Warning $Message }
}

function Assert-GameClosed {
    if (Get-Process -Name 'OmegaStrikers','OmegaStrikers-Win64-Shipping','party_practice_transport','OSPlus','OmegaStrikersChat' -ErrorAction SilentlyContinue) {
        throw 'Close Omega Strikers and wait for its helpers to exit before continuing.'
    }
}

function Find-GameFolder {
    $roots = @("${env:ProgramFiles(x86)}\Steam")
    foreach ($reg in 'HKCU:\Software\Valve\Steam','HKLM:\SOFTWARE\WOW6432Node\Valve\Steam','HKLM:\SOFTWARE\Valve\Steam') {
        $entry = Get-ItemProperty -LiteralPath $reg -ErrorAction SilentlyContinue
        if ($entry) {
            foreach ($key in 'SteamPath','InstallPath') {
                if ($entry.PSObject.Properties[$key] -and $entry.$key) { $roots += $entry.$key }
            }
        }
    }
    $libraries = @($roots)
    foreach ($root in $roots) {
        $vdf = Join-Path $root 'steamapps/libraryfolders.vdf'
        if ([IO.File]::Exists($vdf)) {
            foreach ($m in [regex]::Matches([IO.File]::ReadAllText($vdf), '"(?:path|\d+)"\s+"([A-Za-z]:[^"]+)"')) {
                $libraries += $m.Groups[1].Value.Replace('\\','\')
            }
        }
    }
    $found = @{}
    foreach ($library in $libraries) {
        $path = [IO.Path]::GetFullPath((Join-Path $library 'steamapps/common/OmegaStrikers'))
        if ([IO.File]::Exists((Join-Path $path 'OmegaStrikers.exe'))) { $found[$path] = $true }
    }
    if ($Mode -eq 'Discover') { return $found.Keys | Sort-Object }
    if ($found.Count -eq 1) { return @($found.Keys)[0] }
    if (!$Interactive) { throw 'Specify one Omega Strikers installation with -GamePath.' }
    foreach ($item in $found.Keys) { Write-Host $item }
    return (Read-Host 'Enter the full path to your OmegaStrikers folder').Trim().Trim('"')
}

function Resolve-SafeChild([string]$Root, [string]$Relative) {
    $path = $Root
    foreach ($part in ($Relative -split '/')) {
        if ($part -cnotmatch '^[A-Za-z0-9_.-]+$' -or $part.EndsWith('.')) { throw "Invalid package path: $Relative" }
        $path = [IO.Path]::Combine($path,$part)
        if (([IO.File]::Exists($path) -or [IO.Directory]::Exists($path)) -and
            ([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint)) { throw "Refusing link: $path" }
    }
    return $path
}

function Get-Digest($Source) {
    if ($null -eq $Source) { return $null }
    if ($Source -is [byte[]]) {
        $sha = [Security.Cryptography.SHA256]::Create()
        try { return [BitConverter]::ToString($sha.ComputeHash($Source)).Replace('-','').ToLowerInvariant() }
        finally { $sha.Dispose() }
    }
    if ([IO.Directory]::Exists($Source)) { throw "Expected a file: $Source" }
    if (![IO.File]::Exists($Source)) { return $null }
    if ([IO.File]::GetAttributes($Source) -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing link: $Source" }
    return (Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Get-Inventory([string[]]$Names, [hashtable]$Hashes) {
    [array]::Sort($Names,[StringComparer]::Ordinal)
    # Inputs are portable ASCII paths, never serialized user input.
    $parts = foreach ($name in $Names) {
        if ($name -cnotmatch '^[A-Za-z0-9_./-]+$') { throw "Invalid file name: $name" }
        if ($Hashes) { '"' + $name + '":"' + $Hashes[$name] + '"' } else { '"' + $name + '"' }
    }
    $text = if ($Hashes) { '{' + ($parts -join ',') + '}' } else { '[' + ($parts -join ',') + ']' }
    return Get-Digest $utf8.GetBytes($text)
}

function Get-RelativeFiles([string]$Root, [string]$Prefix='') {
    foreach ($item in Get-ChildItem -LiteralPath $Root -Force) {
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing link: $($item.FullName)" }
        if ($item.PSIsContainer) { Get-RelativeFiles $item.FullName ($Prefix + $item.Name + '/') }
        else { $Prefix + $item.Name }
    }
}

function Read-Package {
    $info = [IO.File]::ReadAllText((Resolve-SafeChild $PSScriptRoot 'version.json')) | ConvertFrom-Json
    if ($info.name -cne 'OSPlus' -or $info.version -cnotmatch '^[0-9]+\.[0-9]+\.[0-9]+$' -or [version]$info.version -lt [version]'0.5.2') {
        throw 'Invalid OSPlus release version.'
    }
    $manifest = [IO.File]::ReadAllText((Resolve-SafeChild $PSScriptRoot 'practice/bundle-manifest.json')) | ConvertFrom-Json
    if ($manifest.schema -ne 20 -or $manifest.bundle -cne $party -or $manifest.ue4ssSha256 -ne $runtimeHash -or
        $manifest.gameExeSha256 -ne $gameHash -or (Get-Inventory $manifest.files.path) -cne $practiceInventory) {
        throw 'Unsupported Free Practice package. Extract the complete OSPlus.zip again.'
    }
    $sums = @{}
    foreach ($line in [IO.File]::ReadAllLines((Resolve-SafeChild $PSScriptRoot 'practice/SHA256SUMS'),$utf8)) {
        if ($line -cnotmatch '^([a-f0-9]{64})  ([A-Za-z0-9_./-]+)$') { throw 'Malformed SHA256SUMS.' }
        $sums.Add($Matches[2],$Matches[1])
    }
    if ($sums.Count -ne $manifest.files.Count) { throw 'Incorrect number of Free Practice checksums.' }
    $practice = @{}
    foreach ($item in $manifest.files) {
        $name = if ($item.path.StartsWith('shared/')) { 'mod/' + $item.path.Substring('shared/OSPlus/'.Length).Replace('Scripts/','scripts/') }
            else { 'practice/' + $item.path }
        if ($sums.Keys -cnotcontains $name -or $item.sha256 -ne $sums[$name] -or
            (Get-Digest (Resolve-SafeChild $PSScriptRoot $name)) -cne $sums[$name]) {
            throw "Missing or damaged package file: $name"
        }
        if ($name.StartsWith('practice/')) { $practice[$name] = $sums[$name] }
    }
    $base = Resolve-SafeChild $PSScriptRoot 'mod'
    $names = @(Get-RelativeFiles $base | Where-Object { $_ -cne 'sidecar/config.json' })
    # Preserve the exact v0.5.0/1 inventory and verify the one new binary separately.
    $launcher = 'sidecar/OSPlusLaunch.dll'
    $previousNames = @($names | Where-Object { $_ -cne $launcher })
    if ($names -cnotcontains $launcher -or (Get-Inventory $previousNames) -cne $baseInventory -or
        !(Get-Digest (Resolve-SafeChild $base 'sidecar/config.json'))) {
        throw 'Incomplete OSPlus base package. Extract the full archive again.'
    }
    $pin = Resolve-SafeChild $PSScriptRoot 'launch.sha256'
    $dll = Resolve-SafeChild $base $launcher
    $digest = Get-Digest $dll
    if (!$digest -or [IO.FileInfo]::new($dll).Length -eq 0 -or ![IO.File]::Exists($pin) -or
        [IO.FileInfo]::new($pin).Length -notin 65,66 -or
        [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($pin)) -cnotmatch ("\A" + $digest + "\r?\n\z")) {
        throw 'Missing or damaged OSPlus launcher. Extract the full archive again.'
    }
    $sums["mod/$launcher"] = $digest
    return @{Version=$info.version; Practice=$practice; Names=$names; Sums=$sums; Launcher=$launcher}
}

function Get-ModList([string]$Path, [bool]$Managed, [bool]$Removing, [bool]$AddingLoader=$false) {
    $bytes = [IO.File]::ReadAllBytes($Path)
    $bom = $bytes.Length -ge 3 -and $bytes[0] -eq 239 -and $bytes[1] -eq 187 -and $bytes[2] -eq 191
    $text = $utf8.GetString($bytes)
    if ($bom) { $text = $text.Substring(1) }
    if ($text.Contains([char]0) -or $text -match '\r(?!\n)') { throw 'Unsupported mods.txt encoding.' }
    $eol = if ($text.Contains("`r`n")) { "`r`n" } else { "`n" }
    $lines = [Collections.Generic.List[string]]::new()
    $seen = @{}
    foreach ($match in [regex]::Matches($text,'[^\r\n]*(?:\r\n|\n|$)')) {
        $line = $match.Value
        if (!$line.Length) { continue }
        $split = $line.Trim().Replace(' ','').Split(':',2)
        $name = $split[0]
        if ($name -in @('OSPlus',$party,'Keybinds','BPModLoaderMod','OmegaStrikersExplorer','OmegaStrikersTest')) {
            if ($split.Count -ne 2 -or $seen.ContainsKey($name) -or $split[1] -notin @('0','1') -or
                $name -cnotin @('OSPlus',$party,'Keybinds','BPModLoaderMod','OmegaStrikersExplorer','OmegaStrikersTest')) {
                throw "Ambiguous mods.txt entry: $line"
            }
            $seen[$name] = @{At=$lines.Count; Enabled=$split[1] -eq '1'}
            if ($name -eq 'OSPlus' -or $name -eq $party) { continue }
        }
        $lines.Add($line)
    }
    if (!$Managed -and $seen[$party]) { throw 'An unmanaged Free Practice entry exists in mods.txt.' }
    if (!$Removing) {
        foreach ($name in 'OmegaStrikersExplorer','OmegaStrikersTest') {
            if ($seen[$name] -and $seen[$name].Enabled) { throw "Disable $name before installing." }
        }
        $index = if ($seen['Keybinds']) { $seen.Keybinds.At } else { $lines.Count }
        # A partial runtime can lack both the script and its registration.
        # Only register a newly supplied loader. Respect existing choices.
        $insertLoader = $AddingLoader -and !$seen['BPModLoaderMod']
        if (!$insertLoader -and (!$seen['BPModLoaderMod'] -or !$seen.BPModLoaderMod.Enabled -or $seen.BPModLoaderMod.At -ge $index)) {
            throw 'Enable BPModLoaderMod before Keybinds in mods.txt.'
        }
        $first = if ($insertLoader) { 0 } else { $seen.BPModLoaderMod.At+1 }
        while ($index -gt $first -and $lines[$index-1].Trim() -match '^(;|$)') { $index-- }
        if ($index -and !$lines[$index-1].EndsWith("`n")) { $lines[$index-1] += $eol }
        $lines.Insert($index, "OSPlus : 1$eol$party : 1$eol")
        if ($insertLoader) { $lines.Insert($index, "BPModLoaderMod : 1$eol") }
    }
    $encoding = [Text.UTF8Encoding]::new($bom)
    return ,([byte[]]($encoding.GetPreamble() + $encoding.GetBytes(($lines -join ''))))
}

function Read-Receipt([string]$Path,[string[]]$Expected) {
    $record = [IO.File]::ReadAllText($Path) | ConvertFrom-Json
    $prior = @{}
    foreach ($prop in $record.files.PSObject.Properties) {
        if ($prop.Name -cnotin $Expected -or $prop.Value -cnotmatch '^[a-f0-9]{64}$') { throw "Invalid ownership record: $Path" }
        $prior.Add($prop.Name,$prop.Value)
    }
    if ($record.schema -ne 1 -or $prior.Count -ne $Expected.Count) { throw "Incomplete ownership record: $Path" }
    return $prior
}

function Get-ReceiptBytes([hashtable]$Files) {
    $json = @{schema=1;files=$Files} | ConvertTo-Json -Compress
    return ,$utf8.GetBytes($json)
}

function Add-Change([string]$Target,$Source,[string]$Expected,[string]$Before,[switch]$PracticePak) {
    $old = Get-Digest $Target
    if ($PSBoundParameters.ContainsKey('Before') -and [string]$old -cne $Before) {
        if (!$PracticePak -or $removing) {
            throw "Missing, modified or unmanaged file. Preserve your edits and restore the original first: $Target"
        }
        # No bytes to preserve for an absent package. Existing files without
        # a matching receipt need consent even when identical to our payload.
        if ($old) { $reviewFiles.Add($Target,$old) }
    }
    $after = Get-Digest $Source
    if ($null -ne $Source -and (!$after -or ($Expected -and $after -cne $Expected))) { throw "Invalid source for $Target" }
    $plan.Add([pscustomobject]@{Target=$Target; Source=$Source; Old=$old; New=$after; Backup=$null})
}

function Get-UE4SSBuild([string]$Path, [string]$Hash) {
    # Official 3.0.1 archives can have no version resource or the same
    # 3.0.1.0 for different builds. Never order Git hashes or load the DLL.
    switch ($Hash) {
        '8ac18fbffc1ef96b0662d4a2d537b3f224c26d65caaba7989a9404c566102b26' { return 'Older 3.0.1' }
        'd946975cc6d2d9a1bd07d801c5e2b77350d4dbc6431c08a1f302bb175bd1d860' { return 'Newer 3.0.1-1212-gd4aebbf0' }
    }
    $info = [Diagnostics.FileVersionInfo]::GetVersionInfo($Path)
    $version = [version]::new($info.FileMajorPart,$info.FileMinorPart,$info.FileBuildPart)
    $base,$build = $runtimeVersion.Split('-')[0,1]
    if (!$version.Major) { return 'Unknown -' }
    if ($version -eq [version]$base) {
        # A missing fourth component or a different DLL reporting the same
        # build does not establish which revision came first.
        if (!$info.FilePrivatePart -or $info.FilePrivatePart -eq [int]$build) { return 'Unknown -' }
        if ($info.FilePrivatePart -gt [int]$build) { return "Newer $version.$($info.FilePrivatePart)" }
        return "Older $version.$($info.FilePrivatePart)"
    }
    if ($version -gt [version]$base) { return "Newer $version" }
    return "Older $version"
}

function Request-UE4SSChoice {
    $build = Get-UE4SSBuild $runtime $installedRuntime
    $canKeep = !$build.StartsWith('Older ')
    # Bind both follow-up requests (including a separate OSPlus recovery)
    # to this path, DLL, mod list and proposed replacement.
    $token = Get-Digest $utf8.GetBytes("$runtime`n$installedRuntime`n$($previous[$txt])`n$runtimeHash")
    if ($RuntimeApproval) {
        if ($RuntimeApproval -ceq "Replace-$token") { return 'Replace' }
        if ($canKeep -and $RuntimeApproval -ceq "Keep-$token") { return 'Keep' }
        throw 'Previous files changed during review. Go back and try again.'
    }
    if ($RecoveryToken) { throw 'Previous files changed during review. Go back and try again.' }
    if ($Wizard -and $Mode -eq 'Install') {
        [Console]::WriteLine("OSPLUS:RUNTIME $token $build $runtimeVersion")
        exit 13
    }
    if (!$Interactive -or $Mode -ne 'Install') {
        throw "The game has a different UE4SS.dll. Open OSPlus Setup to choose how to proceed. No files changed. File: $runtime"
    }
    Write-Host "Installed UE4SS ($build) at $runtime"
    Write-Host "[R] Back up and replace UE4SS.dll with $runtimeVersion. Other mods could crash or stop working."
    if ($canKeep) {
        Write-Host '[K] Install OSPlus only. Keeping a newer or unidentified UE4SS build could make OSPlus unstable or crash the game.'
    }
    $answer = Read-Host 'Choose an option or press Enter to cancel'
    if ($answer -eq 'R') { return 'Replace' }
    if ($canKeep -and $answer -eq 'K') { return 'Keep' }
    throw 'Cancelled. No files changed.'
}

function Resolve-RuntimeTarget([string]$Name) {
    # The proxy goes next to the game EXE in both layouts.
    if ($Name -ceq 'dwmapi.dll') { return Resolve-SafeChild $bin $Name }
    return Resolve-SafeChild $runtimeRoot $Name
}

function Confirm-OSPlusRecovery([bool]$RuntimeOnly) {
    # A DLL replacement already has explicit consent. Any OSPlus conflicts
    # still require review before writing a single verified backup set.
    $originals = @{}
    foreach ($path in $reviewFiles.Keys) {
        $rel = $path.Substring($game.Length + 1).Replace('\','/')
        $originals.Add($rel,$reviewFiles[$path])
    }
    $names = [string[]]@($originals.Keys)
    [array]::Sort($names,[StringComparer]::Ordinal)
    $inventory = Get-Inventory $names $originals
    $token = Get-Digest $utf8.GetBytes("$game`n$inventory`n$RuntimeApproval")
    $root = Resolve-SafeChild $game 'OSPlus-backups'
    if ($RuntimeOnly) {
        if ($RecoveryToken) { throw 'Previous files changed during review. Go back and try again.' }
    } elseif (!$RecoveryToken) {
        if ($Wizard -and $Mode -eq 'Install') {
            [Console]::WriteLine("OSPLUS:REVIEW $token")
            foreach ($rel in $names) { [Console]::WriteLine("OSPLUS:FILE $rel") }
            exit 12
        }
        if (!$Interactive -or $Mode -ne 'Install') {
            throw 'Previous OSPlus files found. Open OSPlus Setup to review them and install with a backup. No files changed.'
        }
        Write-Host "Previous OSPlus files will be backed up in $root before installation."
        foreach ($rel in $names) { Write-Host "  $rel" }
        if ((Read-Host 'Back up these files and install OSPlus? [y/N]') -ne 'y') { throw 'Cancelled. No files changed.' }
    } elseif ($RecoveryToken -cne $token) {
        throw 'Previous files changed during review. Go back and try again.'
    }

    Assert-GameClosed
    $suffix = (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,10)
    $folder = Resolve-SafeChild $root $suffix
    if (Test-Path -LiteralPath $folder) { throw "Backup already exists: $folder" }
    if ($Wizard) { [Console]::WriteLine('OSPLUS:BACKINGUP') }
    foreach ($rel in $names) {
        $original = Resolve-SafeChild $game $rel
        $copy = Resolve-SafeChild $folder $rel
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($copy))
        [IO.File]::Copy($original,$copy,$false)
        if ((Get-Digest $copy) -cne $originals[$rel]) { throw "Could not verify backup: $copy" }
    }
    if ($Wizard) { [Console]::WriteLine("OSPLUS:BACKUP $folder") }
    else { Write-Host "[OK] Previous OSPlus files saved in $folder" }
}

function Invoke-Changes {
    $changed = [Collections.Generic.List[object]]::new()
    $created = [Collections.Generic.List[string]]::new()
    $staged = $null
    $success = $false
    try {
        Assert-GameClosed
        foreach ($step in $plan) {
            $path = $step.Target
            if ((Get-Digest $path) -cne $step.Old) { throw "Changed during installation: $path" }
            if ($step.Old -ceq $step.New) { continue }
            $dir = [IO.Path]::GetDirectoryName($path)
            if ($step.New) {
                if (![IO.Directory]::Exists($dir)) {
                    $created.Add($dir)
                    [IO.Directory]::CreateDirectory($dir) | Out-Null
                }
                $staged = Join-Path $dir ([IO.Path]::GetRandomFileName())
                if ($step.Source -is [byte[]]) { [IO.File]::WriteAllBytes($staged,$step.Source) }
                else { [IO.File]::Copy($step.Source,$staged) }
                Unblock-File -LiteralPath $staged
                if ((Get-Digest $staged) -cne $step.New) { throw "Failed staging $path" }
            }
            if ($step.Old) {
                $step.Backup = Join-Path $dir ([IO.Path]::GetRandomFileName())
                if ($step.New) { [IO.File]::Replace($staged,$path,$step.Backup) }
                else { [IO.File]::Move($path,$step.Backup) }
            } else { [IO.File]::Move($staged,$path) }
            $staged = $null
            $changed.Add($step)
            if ((Get-Digest $path) -cne $step.New) { throw "Verification failed: $path" }
        }
        $success = $true
    } catch {
        $failure = $_
        for ($i=$changed.Count-1; $i -ge 0; $i--) {
            $step = $changed[$i]
            try {
                if ((Get-Digest $step.Target) -cne $step.New) { throw 'Concurrent edit' }
                if ($step.New) { [IO.File]::Delete($step.Target) }
                if ($step.Backup) { [IO.File]::Move($step.Backup,$step.Target) }
            } catch { Write-SetupWarning "Could not roll back $($step.Target). Backup: $($step.Backup)" }
        }
        throw $failure
    } finally {
        if ($staged -and [IO.File]::Exists($staged)) { [IO.File]::Delete($staged) }
        if ($success) {
            foreach ($step in $changed) {
                if ($step.Backup) {
                    try { [IO.File]::Delete($step.Backup) } catch { Write-SetupWarning "Retained backup: $($step.Backup)" }
                }
            }
        } else {
            foreach ($dir in $created) { try { [IO.Directory]::Delete($dir) } catch {} }
        }
    }
}

function Invoke-OSPlusRelease {
    $removing = $Mode -eq 'Uninstall'
    Assert-GameClosed
    $release = Read-Package
    $game = if ($GamePath) { $GamePath } else { Find-GameFolder }
    if (!$game -or ![IO.Path]::IsPathRooted($game)) { throw 'Expected an absolute game path.' }
    $game = [IO.Path]::GetFullPath($game).TrimEnd('\','/')
    if (![IO.File]::Exists((Resolve-SafeChild $game 'OmegaStrikers.exe')) -or
        ([IO.File]::GetAttributes($game) -band [IO.FileAttributes]::ReparsePoint)) { throw "Invalid game folder: $game" }
    Write-Host "Omega Strikers: $game"
    $bin = Resolve-SafeChild $game 'OmegaStrikers/Binaries/Win64'
    # Official UE4SS archives also put UE4SS.dll and Mods under Win64/ue4ss.
    # Follow an existing installation, even after a partial removal. Never
    # create a second copy alongside an existing runtime or OSPlus payload.
    $nested = Resolve-SafeChild $bin 'ue4ss'
    $roots = @($bin,$nested | Where-Object {
        [IO.File]::Exists((Resolve-SafeChild $_ 'UE4SS.dll')) -or
        [IO.File]::Exists((Resolve-SafeChild $_ 'Mods/OSPlus/.osplus-public.json')) -or
        [IO.File]::Exists((Resolve-SafeChild $_ "Mods/$party/.osplus-public.json")) -or
        [IO.File]::Exists((Resolve-SafeChild $_ 'Mods/OSPlus/version.json')) -or
        [IO.File]::Exists((Resolve-SafeChild $_ 'Mods/OSPlus/Scripts/main.lua')) -or
        [IO.File]::Exists((Resolve-SafeChild $_ "Mods/$party/Scripts/main.lua"))
    })
    if ($roots.Count -gt 1) { throw 'Conflicting UE4SS or OSPlus installations in Win64 and Win64\ue4ss. No files changed.' }
    $runtimeRoot = if ($roots.Count) { $roots[0] } else { $bin }
    $mods = Resolve-SafeChild $runtimeRoot 'Mods'
    $paks = Resolve-SafeChild $game 'OmegaStrikers/Content/Paks/LogicMods'
    $base = Resolve-SafeChild $mods 'OSPlus'
    $mod = Resolve-SafeChild $mods $party
    $txt = Resolve-SafeChild $mods 'mods.txt'
    $marker = Resolve-SafeChild $base 'version.json'
    $baseReceipt = Resolve-SafeChild $base '.osplus-public.json'
    $receipt = Resolve-SafeChild $mod '.osplus-public.json'
    $previous = @{}
    foreach ($path in $receipt,$baseReceipt,$marker,$txt) { $previous[$path] = Get-Digest $path }
    $managed = [bool]$previous[$receipt]
    if ($managed -ne [bool]$previous[$baseReceipt]) { throw 'Incomplete OSPlus installation receipts.' }
    $restore = Resolve-SafeChild $mod '.restore'
    $privateReceipt = Resolve-SafeChild $mod '.restore/install-receipt.json'
    if ((Test-Path -LiteralPath (Resolve-SafeChild $mod '.restore-linux.json')) -or
        ((Test-Path -LiteralPath $restore) -and (![IO.File]::Exists($privateReceipt) -or
            ([IO.File]::ReadAllText($privateReceipt) | ConvertFrom-Json).state -cne 'restored'))) {
        throw 'Use your private Free Practice uninstaller first. This preserves the backups needed for restoration.'
    }
    if (Test-Path -LiteralPath (Resolve-SafeChild $mod 'enabled.txt')) { throw 'Remove the manual Practice enable marker first.' }
    $prior = @{}
    $basePrior = @{}
    $baseNames = @($release.Names | ForEach-Object { "mod/$_" }) + 'version.json'
    if ($managed) {
        $prior = Read-Receipt $receipt $release.Practice.Keys
        # Only these two public versions have a base receipt without the launcher.
        # Add-Change checks the marker against that receipt and requires an empty DLL target.
        if ($previous[$marker] -and ([IO.File]::ReadAllText($marker) | ConvertFrom-Json).version -cin '0.5.0','0.5.1') {
            $baseNames = @($baseNames | Where-Object { $_ -cne "mod/$($release.Launcher)" })
        }
        $basePrior = Read-Receipt $baseReceipt $baseNames
    } elseif ($removing) { throw 'Missing public installation receipt. Use the matching original uninstaller.' }
    elseif (Test-Path -LiteralPath $mod) {
        if ((Get-RelativeFiles $mod | Where-Object { !$_.StartsWith('.restore/') })) {
            throw 'Unmanaged Practice files found. Restore the previous installation first.'
        }
    }

    $plan = [Collections.Generic.List[object]]::new()
    $runtime = Resolve-SafeChild $runtimeRoot 'UE4SS.dll'
    $runtimeChoice = $null
    $listing = $txt
    $addingLoader = $false
    if (!$removing) {
        $exe = Resolve-SafeChild $bin 'OmegaStrikers-Win64-Shipping.exe'
        $steam = Resolve-SafeChild $game 'Engine/Binaries/ThirdParty/Steamworks/Steamv153/Win64/steam_api64.dll'
        # The game hash identifies the build used for the asset catalog. Only
        # the Steam library is also pinned by the native Practice helper.
        $installedGame = Get-Digest $exe
        if (!$installedGame -or ([IO.FileInfo]::new($exe)).Length -eq 0) {
            throw "Missing, empty or inaccessible game executable: $exe"
        }
        $installedSteam = Get-Digest $steam
        if (!$installedSteam) { throw "Missing or inaccessible Steam library: $steam" }
        if ($installedSteam -cne $steamHash) {
            throw "Free Practice requires a different steam_api64.dll. Check for an OSPlus update. File: $steam"
        }
        if ($installedGame -cne $gameHash) {
            Write-SetupWarning 'This Omega Strikers build has not been tested with OSPlus. Continuing.'
        }
        foreach ($name in 'OmegaStrikersExplorer','OmegaStrikersTest') {
            if (Test-Path -LiteralPath (Resolve-SafeChild $mods "$name/enabled.txt")) { throw "Disable $name before installing." }
        }
        $runtimeDir = Resolve-SafeChild $PSScriptRoot 'ue4ss-files'
        $files = @(Get-RelativeFiles $runtimeDir)
        if ((Get-Inventory $files) -cne $runtimeInventory) { throw 'Missing or unexpected UE4SS package files.' }
        # Verify the installer first, before suggesting a change to a shared DLL.
        $bundledRuntime = Resolve-SafeChild $runtimeDir 'UE4SS.dll'
        if ((Get-Digest $bundledRuntime) -cne $runtimeHash) {
            throw 'The UE4SS.dll in Setup failed verification. Download OSPlus-Setup.exe again from the OSPlus release page.'
        }
        $installedRuntime = Get-Digest $runtime
        if ($installedRuntime -and $installedRuntime -cne $runtimeHash) {
            $runtimeChoice = Request-UE4SSChoice
        } elseif ($RuntimeApproval) {
            throw 'Previous files changed during review. Go back and try again.'
        }
        # With a custom mod list, fill only OSPlus dependencies. A fresh
        # runtime or a missing list needs the files for the bundled defaults.
        $loader = 'Mods/BPModLoaderMod/Scripts/main.lua'
        $helpers = 'Mods/shared/UEHelpers/UEHelpers.lua'
        $support = @('dwmapi.dll', $loader, $helpers)
        if ($runtimeChoice -eq 'Keep') {
            if (!$previous[$txt] -or !(Get-Digest (Resolve-RuntimeTarget $loader)) -or !(Get-Digest (Resolve-RuntimeTarget $helpers))) {
                throw 'Installing OSPlus alone requires mods.txt, BPModLoaderMod and UEHelpers. Repair UE4SS or go back and choose replacement.'
            }
            # A no-op step rechecks the reviewed DLL at apply time.
            Add-Change $runtime $runtime -Expected $installedRuntime -Before $installedRuntime
            $files = @()
        } else {
            Add-Change $runtime $bundledRuntime -Expected $runtimeHash -Before $installedRuntime
            if (!$previous[$txt]) { $listing = Resolve-SafeChild $runtimeDir 'Mods/mods.txt' }
            elseif ($installedRuntime) { $files = $support }
        }
        foreach ($name in $files) {
            if ($name -cin 'Mods/mods.txt','UE4SS.dll') { continue }
            $target = Resolve-RuntimeTarget $name
            $source = Resolve-SafeChild $runtimeDir $name
            $retained = Get-Digest $target
            if (!$retained) {
                if ($name -in $support -and !([IO.FileInfo]::new($source).Length)) { throw 'Missing or unexpected UE4SS package files.' }
                Add-Change $target $source -Before ''
                if ($name -ceq $loader) { $addingLoader = $true }
            } elseif (!$installedRuntime -and $name.EndsWith('.dll') -and $retained -cne (Get-Digest $source)) {
                throw "Unrecognized runtime binary: $target"
            }
        }
    }
    $nextList = Get-ModList $listing $managed $removing $addingLoader
    $existing = @{}
    $baseFiles = @{}
    $reviewFiles = @{}
    foreach ($name in $release.Names) {
        $key = "mod/$name"
        $dest = if ($name -ceq 'OSPlus.pak') { Resolve-SafeChild $paks $name }
                else { Resolve-SafeChild $base $name.Replace('scripts/','Scripts/') }
        $existing[$name] = Get-Digest $dest
        $before = if ($managed -or $name -ceq $release.Launcher) { $basePrior[$key] } else { $existing[$name] }
        $src = if (!$removing) { Resolve-SafeChild $PSScriptRoot $key }
        Add-Change $dest $src $release.Sums[$key] $before
        $baseFiles[$key] = $plan[$plan.Count-1].New
    }
    if (!$managed -and ($previous[$marker] -or ($existing.Values | Where-Object { $_ }))) {
        $legacyNames = @($release.Names | Where-Object { $_ -cne $release.Launcher })
        $legacyVersion = $null
        if ($previous[$marker]) {
            $oldInfo = [IO.File]::ReadAllText($marker) | ConvertFrom-Json
            if ($oldInfo.name -cne 'OSPlus' -or $oldInfo.version -cnotmatch '^0\.[0-9]+\.[0-9]+$' -or
                [version]$oldInfo.version -gt [version]'0.4.1') {
                throw 'OSPlus version record does not match a legacy installation. Missing public installation receipts.'
            }
            $legacyVersion = $oldInfo.version
        }
        if ($legacyVersion -cne '0.4.1' -or (Get-Inventory $legacyNames $existing) -cne $legacyInventory) {
            foreach ($step in $plan) {
                if ($step.Old -and $step.Target -ne $runtime) { $reviewFiles.Add($step.Target,$step.Old) }
            }
            if ($previous[$marker]) { $reviewFiles.Add($marker,$previous[$marker]) }
        }
    }
    $cfg = Resolve-SafeChild $base 'sidecar/config.json'
    if (!$removing -and !(Get-Digest $cfg)) {
        Add-Change $cfg (Resolve-SafeChild $PSScriptRoot 'mod/sidecar/config.json') -Before ''
    }
    foreach ($key in $release.Practice.Keys) {
        $parts = $key.Split('/',3)
        $dest = if ($parts[1] -ceq 'pak') { Resolve-SafeChild $paks $parts[2] } else { Resolve-SafeChild $mod $parts[2] }
        $src = if (!$removing) { Resolve-SafeChild $PSScriptRoot $key }
        # Read-Package already verified the exact manifest names and digests.
        $practicePak = $parts[1] -ceq 'pak' -and $parts[2].EndsWith('.pak')
        Add-Change $dest $src $release.Practice[$key] $prior[$key] -PracticePak:$practicePak
    }
    $baseFiles['version.json'] = Get-Digest (Resolve-SafeChild $PSScriptRoot 'version.json')
    if ($removing) {
        Add-Change $receipt $null -Before $previous[$receipt]
        Add-Change $baseReceipt $null -Before $previous[$baseReceipt]
    } else {
        Add-Change $receipt (Get-ReceiptBytes $release.Practice) -Before $previous[$receipt]
        Add-Change $baseReceipt (Get-ReceiptBytes $baseFiles) -Before $previous[$baseReceipt]
    }
    Add-Change $txt $nextList -Before $previous[$txt]
    $source = if (!$removing) { Resolve-SafeChild $PSScriptRoot 'version.json' }
    $oldMarker = if ($managed) { $basePrior['version.json'] } else { $previous[$marker] }
    Add-Change $marker $source $baseFiles['version.json'] $oldMarker
    $runtimeOnly = $runtimeChoice -eq 'Replace' -and !$reviewFiles.Count
    if ($runtimeChoice -eq 'Replace') { $reviewFiles.Add($runtime,$installedRuntime) }
    if ($reviewFiles.Count) {
        if ($previous[$txt] -and $previous[$txt] -cne (Get-Digest $nextList)) {
            $reviewFiles.Add($txt,$previous[$txt])
        }
        Confirm-OSPlusRecovery $runtimeOnly
    }
    elseif ($RecoveryToken) { throw 'Previous files changed during review. Go back and try again.' }
    if ($Mode -eq 'Preflight') { Write-Host '[OK] Preflight complete. No files changed.'; return }
    if ($Wizard) { [Console]::WriteLine('OSPLUS:APPLY') }
    if ($removing) { $plan.Reverse() }
    Invoke-Changes
    if ($removing) {
        foreach ($dir in 'Scripts','native','') {
            $target = if ($dir) { Resolve-SafeChild $mod $dir } else { $mod }
            try { [IO.Directory]::Delete($target) } catch {} # Never remove unrelated files or .restore.
        }
        Write-Host '[OK] OSPlus and Free Practice removed.'
        if ($Interactive) { Remove-OptionalData }
        elseif ($Wizard -and ($RemoveRuntime -or $RemovePlayerData)) {
            # The main transaction has already committed. Optional cleanup
            # failures must not invite a second uninstall or an elevation retry.
            try { Remove-OptionalData }
            catch { Write-SetupWarning "OSPlus was removed. Optional cleanup incomplete: $($_.Exception.Message)" }
        }
    } else {
        if ($runtimeChoice -eq 'Keep') {
            Write-SetupWarning 'Kept your UE4SS version. OSPlus may be unstable or crash the game with this build.'
        }
        Write-Host "[OK] Installed OSPlus $($release.Version) with Free Practice."
        Write-Host 'Launch Omega Strikers normally. Choose Free Practice from the home screen.'
        Write-Host "Config: $cfg"
    }
}


function Remove-OptionalData {
    # Keep shared files unless the player explicitly opts in. Only remove
    # unchanged copies of this archive's UE4SS files, never other mods.
    $cleanupRuntime = $RemoveRuntime -or ($Interactive -and (Read-Host 'Remove UE4SS too? Keep it for other mods. [y/N]') -eq 'y')
    if ($cleanupRuntime -and (Get-Digest $runtime) -cne $runtimeHash) {
        # A different distribution may share individual support files with ours.
        Write-SetupWarning 'Kept the existing UE4SS installation because its DLL differs from the OSPlus package.'
    } elseif ($cleanupRuntime) {
        Assert-GameClosed
        $runtimeDir = Resolve-SafeChild $PSScriptRoot 'ue4ss-files'
        $files = @(Get-RelativeFiles $runtimeDir)
        if ((Get-Inventory $files) -cne $runtimeInventory) { throw 'Unexpected UE4SS package contents.' }
        $plan = [Collections.Generic.List[object]]::new()
        foreach ($name in $files) {
            if ($name -ceq 'Mods/mods.txt') { continue }
            $target = Resolve-RuntimeTarget $name
            $original = Get-Digest (Resolve-SafeChild $runtimeDir $name)
            if ((Get-Digest $target) -ceq $original) { Add-Change $target $null -Before $original }
        }
        Invoke-Changes
        Write-Host '[OK] Removed matching UE4SS files. Custom files and mods.txt were preserved.'
    }
    if ($RemovePlayerData -or ($Interactive -and (Read-Host 'Delete local OSPlus saves, settings, logs and account token? This cannot be undone. [y/N]') -eq 'y')) {
        Assert-GameClosed
        $local = Resolve-SafeChild ([Environment]::GetFolderPath('LocalApplicationData')) 'OSPlus'
        if ([IO.Directory]::Exists($local)) {
            # Validate the entire local tree before any deletion.
            $null = Get-RelativeFiles $local
            Remove-Item -LiteralPath $local -Recurse -Force
        }
        if ([IO.File]::Exists($cfg)) { Remove-Item -LiteralPath $cfg -Force }
    }
}

function Start-InteractiveRelease {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        if ($Elevated) { throw 'Administrator access was not granted.' }
        if ($GamePath) { throw 'Run explicit -GamePath installations from an elevated terminal.' }
        $arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -Mode ' + $Mode + ' -Interactive -Elevated'
        # Interactive Steam path fallback and uninstall prompts need a visible console.
        $child = Start-Process -FilePath "$PSHOME\powershell.exe" -ArgumentList $arguments -Verb RunAs -PassThru -Wait
        exit $child.ExitCode
    }
}

try {
    if ($Mode -eq 'Discover') {
        foreach ($folder in Find-GameFolder) { [Console]::WriteLine($folder) }
        exit 0
    }
    if ($Interactive) { Start-InteractiveRelease }
    Invoke-OSPlusRelease
    if ($Elevated) { $null = Read-Host 'Press Enter to close' }
} catch {
    if ($Wizard) {
        [Console]::Error.WriteLine($_.Exception.Message)
        if ($_.Exception.GetBaseException() -is [UnauthorizedAccessException]) { exit 5 }
        exit 1
    }
    Write-Error $_.Exception.Message -ErrorAction Continue
    if ($Elevated) { $null = Read-Host 'Press Enter to close' }
    exit 1
}
