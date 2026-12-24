# Shared implementation for the private Windows test bundle. No action on import.
Set-StrictMode -Version Latest
$script:PartyUE4SSHash = 'DF9E6E9A2280972B1C28CE590700FEACC752B447204F8BAADEB95F5776957055'
$script:PartyPayload = @(
    'mod/Scripts/main.lua', 'mod/Scripts/party_practice.lua',
    'mod/launch_hidden.vbs', 'mod/native/party_practice_transport.exe',
    'mod/native/steam_appid.txt', 'pak/OSPlusDebugPartyPracticeBridge.pak'
)
$script:PartyUIPayload = @(
    'mod/Scripts/practice_ui.lua', 'mod/Scripts/practice_catalog.lua',
    'pak/OSPlusPracticeUI.pak', 'shared/OSPlus/Scripts/chat.lua'
)
$script:PartyPresentationPayload = @(
    'mod/Scripts/practice_adapter_context.lua', 'mod/Scripts/party_practice_presentation.lua',
    'mod/Scripts/local_practice_effects.lua', 'mod/Scripts/local_practice_presentation.lua',
    'mod/Scripts/local_practice_reactions.lua', 'mod/Scripts/local_practice_core_bridge.lua',
    'mod/Scripts/local_practice_core_presentation.lua', 'mod/Scripts/local_practice_energy.lua',
    'mod/Scripts/local_practice_orbs.lua',
    'pak/OSPlusPartyPracticeEffects.pak', 'pak/OSPlusPartyPracticePresentation.pak',
    'pak/OSPlusPartyPracticeEnergy.pak'
)
$script:PartyNetworkPayload = @('mod/Scripts/party_practice_network.lua')
$script:PartyHostPresentationPayload = @('mod/Scripts/party_practice_host_effects.lua')
$script:PartyPresentationEventPayload = @('mod/Scripts/local_practice_actor_audio.lua', 'mod/Scripts/local_practice_actor_audio_recipes.lua', 'mod/Scripts/party_practice_terrain_presentation.lua')
$script:PartyAbilitySlotPayload = @('mod/Scripts/local_practice_ability_slots.lua')
$script:PartyCreationPayload = @('mod/Scripts/local_practice_creation_effects.lua')
$script:PartyAssetWarmupPayload = @(
    'mod/Scripts/local_practice_asset_warmup.lua', 'mod/Scripts/local_practice_asset_catalog.lua',
    'pak/OSPlusDebugPracticeAssets.pak'
)
$script:PartyCompletionPayload = @(
    'mod/Scripts/local_practice_controls.lua', 'mod/Scripts/game_content_catalog.lua',
    'mod/Scripts/game_content_catalog_data.lua', 'mod/Scripts/practice_setup_ui.lua',
    'mod/Scripts/practice_hotkeys.lua'
)
$script:PartyArenaPayload = @(
    'mod/Scripts/party_practice_core_spawn.lua', 'mod/Scripts/party_practice_splash_presentation.lua',
    'mod/Scripts/party_practice_drum_presentation.lua', 'mod/Scripts/party_practice_maelstrom_presentation.lua'
)
$script:PartyArenaPresentationPayload = @(
    'mod/Scripts/party_practice_class_lifetime.lua', 'mod/Scripts/party_practice_floor_presentation.lua',
    'mod/Scripts/party_practice_obscura.lua', 'mod/Scripts/party_practice_clarion_presentation.lua'
)
$script:PartyBotRulesPayload = @(
    'mod/Scripts/party_practice_bot_rules.lua', 'mod/Scripts/party_practice_bot_runtime.lua',
    'mod/Scripts/practice_bot_ui.lua', 'pak/OSPlusDebugPracticeBotRules.pak'
)
$script:PartyScenarioPayload = @('mod/Scripts/party_practice_scenario.lua', 'mod/Scripts/party_practice_scenario_runtime.lua')
$script:PartySavedArenaPayload = @(
    'mod/Scripts/party_practice_scenario_goals.lua', 'mod/Scripts/party_practice_scenario_hazards.lua',
    'mod/Scripts/party_practice_scenario_pause.lua'
)
$script:PartyPresetPayload = @('mod/Scripts/practice_presets.lua', 'mod/Scripts/practice_preset_ui.lua')
# The generated soft-asset catalog describes this reviewed shipping build only.
$script:PartyAssetWarmupGameExeHash = '2100F77FD72283B4AE436E7824998DF334D571E895314C24A0E0CCB8661B3E1C'
$script:PartySharedChat = 'shared/OSPlus/Scripts/chat.lua'
$script:PartySharedLocalization = 'shared/OSPlus/Scripts/localization.lua'
$script:PartySharedSidecar = 'shared/OSPlus/sidecar/OSPlus.exe'
$script:PartySharedSidecarHash = '3C2E76736296C04088133E79796380C30AA97FA4241B85851E736664FF722AE6'
# These base scripts are outside the isolated Practice mod. Never learn an
# allowed baseline from the current installation or from the candidate bytes.
$script:PartySharedEmoteBaselines = [ordered]@{
    'shared/OSPlus/Scripts/emote_loadout.lua'='52F90FA3B2D1A447EE5A969CEF80343E4474A8224407510617C1F5EF0B4C709F'
    'shared/OSPlus/Scripts/emote_metadata.lua'='CAB4E56C80858660B339708065A46F64DDA09A25C68BB9380257ABA03F36DCA7'
    'shared/OSPlus/Scripts/catalog.lua'='C2E1FB3ED6AD128BA4D46CE01F97569332EF8F9507768EEB11D88D5EFC76906F'
}
$script:PartySharedBackups = @{
    'shared/OSPlus/Scripts/chat.lua'='baseline-chat.bin'
    'shared/OSPlus/Scripts/localization.lua'='baseline-localization.bin'
    'shared/OSPlus/Scripts/emote_loadout.lua'='baseline-emote-loadout.bin'
    'shared/OSPlus/Scripts/emote_metadata.lua'='baseline-emote-metadata.bin'
    'shared/OSPlus/Scripts/catalog.lua'='baseline-catalog.bin'
    'shared/OSPlus/sidecar/OSPlus.exe'='baseline-sidecar.bin'
}

function Get-PartyPayloadSet([int]$Schema) {
    if ($Schema -eq 1) { return $script:PartyPayload }
    if ($Schema -eq 2) { return @($script:PartyPayload) + @($script:PartyUIPayload) }
    if ($Schema -eq 3) { return @($script:PartyPayload) + @($script:PartyUIPayload) + @($script:PartyPresentationPayload) }
    if ($Schema -eq 4) { return @($script:PartyPayload) + @($script:PartyUIPayload) + @($script:PartyPresentationPayload) + @($script:PartyNetworkPayload) }
    if ($Schema -eq 5) { return @(Get-PartyPayloadSet 4) + @($script:PartyHostPresentationPayload) }
    if ($Schema -eq 6) { return @(Get-PartyPayloadSet 5) + @('mod/Scripts/party_practice_queue.lua', 'mod/Scripts/local_practice_ready_audio.lua') }
    if ($Schema -eq 7) { return @(Get-PartyPayloadSet 6) + @($script:PartyPresentationEventPayload) }
    if ($Schema -eq 8) { return @(Get-PartyPayloadSet 7) + @($script:PartyAbilitySlotPayload) }
    if ($Schema -eq 9) { return @(Get-PartyPayloadSet 8) + @($script:PartyCreationPayload) }
    if ($Schema -eq 10) { return @(Get-PartyPayloadSet 9) + @($script:PartyAssetWarmupPayload) }
    if ($Schema -eq 11) { return @(Get-PartyPayloadSet 10) + @($script:PartySharedLocalization) }
    if ($Schema -eq 12) { return @(Get-PartyPayloadSet 11) + @($script:PartyCompletionPayload) }
    if ($Schema -eq 13) { return @(Get-PartyPayloadSet 12) + @($script:PartyArenaPayload) }
    if ($Schema -eq 14) { return @(Get-PartyPayloadSet 13) + @($script:PartyArenaPresentationPayload) }
    if ($Schema -eq 15) { return @(Get-PartyPayloadSet 14) + @($script:PartyBotRulesPayload) }
    if ($Schema -eq 16) { return @(Get-PartyPayloadSet 15) + @($script:PartyScenarioPayload) }
    if ($Schema -eq 17) { return @(Get-PartyPayloadSet 16) + @($script:PartySavedArenaPayload) }
    if ($Schema -eq 18) { return @(Get-PartyPayloadSet 17) + @($script:PartyPresetPayload) }
    if ($Schema -eq 19) { return @(Get-PartyPayloadSet 18) + @($script:PartySharedEmoteBaselines.Keys) }
    if ($Schema -eq 20) { return @(Get-PartyPayloadSet 19) + @('mod/Scripts/practice_setup_share.lua', $script:PartySharedSidecar) }
    throw 'Unsupported experimental payload schema.'
}

function Get-PartyHash([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $null }
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash
}

function Get-PartyBytesHash([byte[]]$Bytes) {
    $digest = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($digest.ComputeHash($Bytes))).Replace('-', '') }
    finally { $digest.Dispose() }
}

function Resolve-PartyChild([string]$Root, [string]$Relative) {
    if ([IO.Path]::IsPathRooted($Relative) -or $Relative -match '(^|[\\/])\.\.([\\/]|$)' -or $Relative.Contains(':')) {
        throw "Unsafe relative path: $Relative"
    }
    $base = [IO.Path]::GetFullPath($Root).TrimEnd('\', '/')
    $path = [IO.Path]::GetFullPath((Join-Path $base $Relative))
    if (-not $path.StartsWith($base + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Path escapes its owned directory: $Relative"
    }
    $check = $path
    while ($check -and $check.Length -ge $base.Length) {
        if (Test-Path -LiteralPath $check) {
            if ((Get-Item -Force -LiteralPath $check).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw "Reparse-point destination is not supported: $check"
            }
        }
        $check = [IO.Path]::GetDirectoryName($check)
    }
    return $path
}

function Get-PartyUniquePaths([string[]]$Paths) {
    # Evidence: docs/learnings/party-practice-shipping-code-boundaries.md.
    # Steam commonly writes lowercase forward-slash HKCU paths and differently
    # cased HKLM/VDF paths. Select-Object -Unique treats those as distinct in
    # Windows PowerShell 5.1, despite both referring to one Windows directory.
    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($path in $Paths) {
        $normalized = [IO.Path]::GetFullPath($path)
        if ($normalized.Length -gt [IO.Path]::GetPathRoot($normalized).Length) { $normalized = $normalized.TrimEnd('\','/') }
        if ($seen.Add($normalized)) { $normalized }
    }
}

function Find-PartyGame([string]$GamePath) {
    if ($GamePath) { $candidates = @([IO.Path]::GetFullPath($GamePath)) }
    else {
        $roots = [Collections.Generic.List[string]]::new()
        foreach ($reg in @('HKCU:\Software\Valve\Steam', 'HKLM:\SOFTWARE\WOW6432Node\Valve\Steam', 'HKLM:\SOFTWARE\Valve\Steam')) {
            $entry = Get-ItemProperty -LiteralPath $reg -ErrorAction SilentlyContinue
            if ($entry) {
                foreach ($name in @('SteamPath', 'InstallPath')) {
                    if ($entry.PSObject.Properties[$name] -and $entry.$name) { $roots.Add([string]$entry.$name) }
                }
            }
        }
        if (${env:ProgramFiles(x86)}) { $roots.Add((Join-Path ${env:ProgramFiles(x86)} 'Steam')) }
        $libraries = [Collections.Generic.List[string]]::new()
        foreach ($root in @(Get-PartyUniquePaths $roots.ToArray())) {
            $libraries.Add($root)
            $vdf = Join-Path $root 'steamapps/libraryfolders.vdf'
            if (Test-Path -LiteralPath $vdf -PathType Leaf) {
                $text = [IO.File]::ReadAllText($vdf)
                foreach ($match in [regex]::Matches($text, '"path"\s+"([^"]+)"')) {
                    $libraries.Add($match.Groups[1].Value.Replace('\\', '\'))
                }
                foreach ($match in [regex]::Matches($text, '(?m)^\s*"\d+"\s+"([A-Za-z]:[^"]+)"')) {
                    $libraries.Add($match.Groups[1].Value.Replace('\\', '\'))
                }
            }
        }
        $candidates = @(Get-PartyUniquePaths $libraries.ToArray() | ForEach-Object { Join-Path $_ 'steamapps/common/OmegaStrikers' })
    }
    $found = @(Get-PartyUniquePaths $candidates | Where-Object {
        (Test-Path -LiteralPath (Join-Path $_ 'OmegaStrikers.exe') -PathType Leaf) -and
        (Test-Path -LiteralPath (Join-Path $_ 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe') -PathType Leaf)
    })
    if ($found.Count -eq 0) { throw "Could not find Omega Strikers in Steam's registered locations. No installation was selected." }
    if ($found.Count -gt 1) { throw ('Found multiple distinct Omega Strikers installations: ' + ($found -join '; ') + '. No installation was selected.') }
    return $found[0]
}

function Assert-PartyGameClosed([switch]$IncludeSidecar) {
    if (Get-Process -Name 'OmegaStrikers', 'OmegaStrikers-Win64-Shipping', 'party_practice_transport' -ErrorAction SilentlyContinue) {
        throw 'Close Omega Strikers and its experimental Practice transport before installing or restoring this test.'
    }
    if ($IncludeSidecar -and (Get-Process -Name 'OSPlus' -ErrorAction SilentlyContinue)) {
        throw 'Wait for the OSPlus sidecar to exit before installing or restoring this test.'
    }
}

function Get-PartyLayout([string]$GamePath) {
    $game = [IO.Path]::GetFullPath($GamePath).TrimEnd('\', '/')
    $bin = Resolve-PartyChild $game 'OmegaStrikers/Binaries/Win64'
    $runtimes = @($bin, (Join-Path $bin 'ue4ss')) | Where-Object { Test-Path -LiteralPath (Join-Path $_ 'UE4SS.dll') -PathType Leaf }
    if (@($runtimes).Count -ne 1) { throw 'Expected exactly one existing UE4SS installation; this test does not install or replace UE4SS.' }
    $runtime = @($runtimes)[0]
    if ((Get-PartyHash (Join-Path $runtime 'UE4SS.dll')) -ne $script:PartyUE4SSHash) { throw 'UE4SS does not match the reviewed 3.0.1-946-g265115c0 build. No files were installed.' }
    $mods = Resolve-PartyChild $game ($runtime.Substring($game.Length + 1) + '/Mods')
    if (-not (Test-Path -LiteralPath (Join-Path $mods 'OSPlus/Scripts/main.lua') -PathType Leaf)) { throw 'Install the existing OSPlus release before this additive test.' }
    if (-not (Test-Path -LiteralPath (Join-Path $game 'OmegaStrikers/Content/Paks/LogicMods/OSPlus.pak') -PathType Leaf)) { throw 'The existing OSPlus content package is missing.' }
    $modRoot = Resolve-PartyChild $mods 'OSPlusPartyPractice'
    $modsFile = Resolve-PartyChild $mods 'mods.txt'
    if (-not (Test-Path -LiteralPath $modsFile -PathType Leaf)) { throw 'The existing UE4SS mods.txt is required.' }
    return [pscustomobject]@{
        Game=$game; Mods=$mods; ModRoot=$modRoot; ModsFile=$modsFile
        ExplorerMarker=(Resolve-PartyChild $mods 'OmegaStrikersExplorer/enabled.txt')
        Pak=(Resolve-PartyChild $game 'OmegaStrikers/Content/Paks/LogicMods/OSPlusDebugPartyPracticeBridge.pak')
        UiPak=(Resolve-PartyChild $game 'OmegaStrikers/Content/Paks/LogicMods/OSPlusPracticeUI.pak')
        Restore=(Resolve-PartyChild $modRoot '.restore')
        Receipt=(Resolve-PartyChild $modRoot '.restore/install-receipt.json')
    }
}

function Get-PartyPayloadTarget($Layout, [string]$PayloadPath) {
    if (@(Get-PartyPayloadSet 20) -cnotcontains $PayloadPath) { throw "Unexpected payload: $PayloadPath" }
    if ($PayloadPath.StartsWith('mod/')) { return Resolve-PartyChild $Layout.ModRoot $PayloadPath.Substring(4) }
    if ($script:PartySharedBackups.ContainsKey($PayloadPath)) { return Resolve-PartyChild $Layout.Mods $PayloadPath.Substring(7) }
    if ($PayloadPath -ceq 'pak/OSPlusPracticeUI.pak') { return $Layout.UiPak }
    if ($PayloadPath -ceq 'pak/OSPlusDebugPartyPracticeBridge.pak') { return $Layout.Pak }
    if ((@($script:PartyPresentationPayload) + @($script:PartyAssetWarmupPayload) + @($script:PartyBotRulesPayload)) -ccontains $PayloadPath -and $PayloadPath.StartsWith('pak/')) {
        return Resolve-PartyChild $Layout.Game ('OmegaStrikers/Content/Paks/LogicMods/' + $PayloadPath.Substring(4))
    }
    throw "No destination for approved payload: $PayloadPath"
}

function Get-PartySharedBackup($Layout, [string]$PayloadPath) {
    if (-not $script:PartySharedBackups.ContainsKey($PayloadPath)) { throw "Unapproved shared-file backup: $PayloadPath" }
    return Resolve-PartyChild $Layout.Restore $script:PartySharedBackups[$PayloadPath]
}

function Get-PartySharedBaselines($File) {
    if (-not $File.PSObject.Properties['baselineSha256'] -or $File.baselineSha256 -cnotmatch '^[A-F0-9]{64}$') {
        throw 'The shared-file input guard requires an exact original-file hash.'
    }
    if ($script:PartySharedEmoteBaselines.Contains($File.path) -and
        ($File.baselineSha256 -cne $script:PartySharedEmoteBaselines[$File.path] -or $File.PSObject.Properties['baselineVariants'])) {
        throw "Expected the exact reviewed original emote script hash for $($File.path)."
    }
    if ($File.path -ceq $script:PartySharedSidecar -and
        ($File.baselineSha256 -cne $script:PartySharedSidecarHash -or $File.PSObject.Properties['baselineVariants'])) {
        throw "Expected the exact reviewed original sidecar hash for $($File.path)."
    }
    if (-not $File.PSObject.Properties['baselineVariants']) { return $File.baselineSha256 }
    $variants = @($File.baselineVariants)
    if ($File.baselineVariants -is [string] -or $variants.Count -lt 1 -or $variants.Count -gt 8 -or
        @($variants | Where-Object { $_ -isnot [string] -or $_ -cnotmatch '^[A-F0-9]{64}$' }).Count -or
        @($variants | Select-Object -Unique).Count -ne $variants.Count -or $variants -cnotcontains $File.baselineSha256) {
        throw 'Invalid reviewed shared-file baseline variants.'
    }
    return $variants
}

function Get-PartyChatEncodingVariants([byte[]]$Bytes) {
    # Accept transport/checkout encoding differences, never a different Lua body.
    # Runtime preflight still compares exact byte hashes and backs up exact bytes.
    $utf8 = [Text.UTF8Encoding]::new($false, $true)
    $text = $utf8.GetString($Bytes)
    if ($text.Length -gt 0 -and $text[0] -eq [char]0xFEFF) { $text = $text.Substring(1) }
    $lf = $text.Replace("`r`n", "`n")
    $hashes = @((Get-PartyBytesHash $Bytes))
    foreach ($body in @($lf, $lf.Replace("`n", "`r`n"))) {
        $encoded = $utf8.GetBytes($body)
        $hashes += Get-PartyBytesHash $encoded
        $hashes += Get-PartyBytesHash ([byte[]](@(239,187,191) + $encoded))
    }
    return @($hashes | Select-Object -Unique)
}

function Read-PartyManifest([string]$BundleRoot) {
    $path = Resolve-PartyChild $BundleRoot 'bundle-manifest.json'
    $manifest = [IO.File]::ReadAllText($path) | ConvertFrom-Json
    if (@(1..20) -notcontains $manifest.schema -or $manifest.bundle -cne 'OSPlusPartyPractice' -or $manifest.ue4ssSha256 -cne $script:PartyUE4SSHash) { throw 'Unsupported experimental bundle manifest.' }
    if ($manifest.schema -ge 10 -and (-not $manifest.PSObject.Properties['gameExeSha256'] -or $manifest.gameExeSha256 -cne $script:PartyAssetWarmupGameExeHash)) { throw 'Asset warmup requires its reviewed game executable compatibility hash.' }
    $payload = @(Get-PartyPayloadSet $manifest.schema)
    if (@($manifest.files).Count -ne $payload.Count) { throw 'Bundle payload count does not match its approved schema.' }
    $seen = @{}
    foreach ($file in $manifest.files) {
        if ($payload -cnotcontains $file.path -or $seen.ContainsKey($file.path) -or $file.sha256 -notmatch '^[A-F0-9]{64}$') { throw 'Unexpected or duplicated bundle payload record.' }
        if ($script:PartySharedBackups.ContainsKey($file.path)) { Get-PartySharedBaselines $file | Out-Null }
        $seen[$file.path] = $true
        if ((Get-PartyHash (Resolve-PartyChild $BundleRoot $file.path)) -cne $file.sha256) { throw "Bundle file failed its checksum: $($file.path)" }
    }
    if ($manifest.schema -ge 2 -and $manifest.schema -lt 12) {
        $catalog = [IO.File]::ReadAllText((Resolve-PartyChild $BundleRoot 'mod/Scripts/practice_catalog.lua'))
        if (Test-PartyCompletionCatalog $catalog) { throw 'Expanded Practice catalog requires schema twelve and its complete content/control modules.' }
    }
    if ($manifest.schema -in @(18,19)) {
        Assert-PartyLegacyPresets (Resolve-PartyChild $BundleRoot 'mod/Scripts/practice_preset_ui.lua')
    }
    return $manifest
}

function Assert-PartyLegacyPresets([string]$Path) {
    if ([IO.File]::ReadAllText($Path) -match '\brequire\s*\(?\s*["'']practice_setup_share["'']') {
        throw 'This saved setup UI requires schema 20. Supply -EmoteOverrides and -SidecarPath for setup sharing.'
    }
}

function Test-PartyCompletionCatalog([string]$Source) {
    return $Source -match '\brequire\s*\(?\s*["'']game_content_catalog["'']'
}

function Read-PartyText([byte[]]$Bytes) {
    $bom = $Bytes.Length -ge 3 -and $Bytes[0] -eq 239 -and $Bytes[1] -eq 187 -and $Bytes[2] -eq 191
    $offset = 0; if ($bom) { $offset = 3 }
    $text = [Text.UTF8Encoding]::new($false, $true).GetString($Bytes, $offset, $Bytes.Length - $offset)
    if ($text.Contains([char]0) -or $text -match '\r(?!\n)') { throw 'Unsupported mods.txt encoding or line endings; preserve and inspect it manually.' }
    return [pscustomobject]@{Text=$text; BOM=$bom}
}

function ConvertTo-PartyTextBytes([string]$Text, [bool]$BOM) {
    $encoding = [Text.UTF8Encoding]::new($BOM)
    return ,([byte[]]($encoding.GetPreamble() + $encoding.GetBytes($Text)))
}

function Get-PartyModEntries([string]$Text, [string]$Name) {
    $entries = @()
    foreach ($match in [regex]::Matches($Text, '[^\r\n]*(?:\r\n|\n|$)')) {
        $line = $match.Value.TrimEnd([char[]]"`r`n")
        if ($line.Contains(';')) { continue }
        $clean = $line.Replace(' ', '')
        $colon = $clean.IndexOf(':')
        if ($colon -ge 0 -and $clean.Substring(0, $colon).Equals($Name, [StringComparison]::OrdinalIgnoreCase)) {
            $entries += [pscustomobject]@{Line=$line; Full=$match.Value; Offset=$match.Index; Value=$clean.Substring($clean.LastIndexOf(':')+1)}
        }
    }
    return $entries
}

function Get-PartyInstallMods([byte[]]$Bytes, $Previous) {
    $decoded = Read-PartyText $Bytes
    $text = $decoded.Text
    $own = @(Get-PartyModEntries $text 'OSPlusPartyPractice')
    $explorer = @(Get-PartyModEntries $text 'OmegaStrikersExplorer')
    if ($own.Count -gt 1 -or $explorer.Count -gt 1) { throw 'Duplicate managed mod entries require inspection before this test.' }
    if ($Previous) {
        if ($own.Count -ne 1 -or $own[0].Line -cne $Previous.partyLine) { throw 'The experimental mod entry changed; refusing to overwrite it.' }
        if ($Previous.explorerBeforeLine -ne $null) {
            if ($explorer.Count -ne 1 -or $explorer[0].Line -cne $Previous.explorerAfterLine) { throw 'The Explorer mod entry changed; refusing to overwrite it.' }
        } elseif ($explorer.Count) { throw 'An Explorer entry was added after this test was installed; inspect it before updating.' }
        return [pscustomobject]@{Bytes=$Bytes; ExplorerBefore=$Previous.explorerBeforeLine; ExplorerAfter=$Previous.explorerAfterLine; PartyLine=$Previous.partyLine}
    }
    if ($own.Count) { throw 'An unowned OSPlusPartyPractice mod entry already exists.' }
    $before = $null; $after = $null
    if ($explorer.Count) {
        $before = $explorer[0].Line
        # UE4SS uses the name before the first colon and enable value after the
        # last. Only the exact one-colon canonical entry is safe to rewrite.
        if ($before -cnotmatch '^([ ]*OmegaStrikersExplorer[ ]*:[ ]*)[01][ ]*$') { throw 'Unrecognized Explorer mod entry; no mutation performed.' }
        $after = [regex]::Replace($before, '^([ ]*OmegaStrikersExplorer[ ]*:[ ]*)[01]', '${1}0')
        $text = $text.Remove($explorer[0].Offset, $before.Length).Insert($explorer[0].Offset, $after)
        $disabled = @(Get-PartyModEntries $text 'OmegaStrikersExplorer')
        if ($disabled.Count -ne 1 -or $disabled[0].Value.StartsWith('1')) { throw 'Explorer disable readback failed before writing any file.' }
    }
    $eol = "`r`n"; if ($text.Contains("`n") -and -not $text.Contains("`r`n")) { $eol = "`n" }
    if ($text.Length -gt 0 -and -not $text.EndsWith("`n")) { $text += $eol }
    $partyLine = 'OSPlusPartyPractice : 1'
    $text += $partyLine + $eol
    return [pscustomobject]@{Bytes=(ConvertTo-PartyTextBytes $text $decoded.BOM); ExplorerBefore=$before; ExplorerAfter=$after; PartyLine=$partyLine}
}

function New-PartyOperation([string]$Path, [AllowNull()][byte[]]$Bytes) {
    $before = $null
    if (Test-Path -LiteralPath $Path -PathType Leaf) { $before = [IO.File]::ReadAllBytes($Path) }
    elseif (Test-Path -LiteralPath $Path) { throw "Expected a file: $Path" }
    return [pscustomobject]@{Path=$Path; Before=$before; After=$Bytes}
}

function Test-PartyImage([string]$Path, [AllowNull()][byte[]]$Bytes) {
    if ($null -eq $Bytes) { return -not (Test-Path -LiteralPath $Path) }
    return (Get-PartyHash $Path) -ceq (Get-PartyBytesHash $Bytes)
}

function Set-PartyImage([string]$Path, [AllowNull()][byte[]]$Bytes) {
    if ($null -eq $Bytes) {
        if (Test-Path -LiteralPath $Path -PathType Leaf) { Remove-Item -LiteralPath $Path -Force }
    } else {
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path)) | Out-Null
        [IO.File]::WriteAllBytes($Path, $Bytes)
    }
}

function Invoke-PartyTransaction($Layout, [array]$Operations, [int]$FailAfter = 0) {
    # Every before-image is persisted before the first target mutation. Tests
    # inject failure through this internal parameter; the player CLI has none.
    $transaction = Resolve-PartyChild $Layout.Restore ('transactions/' + [guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($transaction) | Out-Null
    $records = @()
    for ($i=0; $i -lt $Operations.Count; $i++) {
        $operation = $Operations[$i]
        $relative = $operation.Path.Substring($Layout.Game.Length + 1)
        if ((Resolve-PartyChild $Layout.Game $relative) -cne $operation.Path) { throw 'Transaction target mismatch.' }
        if ($null -ne $operation.Before) { [IO.File]::WriteAllBytes((Join-Path $transaction "$i.before.bin"), $operation.Before) }
        $records += [pscustomobject]@{Target=$relative; BeforeHash=$(if ($null -ne $operation.Before) {Get-PartyBytesHash $operation.Before}); AfterHash=$(if ($null -ne $operation.After) {Get-PartyBytesHash $operation.After})}
    }
    [IO.File]::WriteAllText((Join-Path $transaction 'plan.json'), ($records | ConvertTo-Json -Depth 5))
    $completed = [Collections.Generic.List[object]]::new()
    try {
        foreach ($operation in $Operations) {
            if (-not (Test-PartyImage $operation.Path $operation.Before)) { throw "File changed before mutation: $($operation.Path)" }
            $completed.Add($operation)
            Set-PartyImage $operation.Path $operation.After
            if (-not (Test-PartyImage $operation.Path $operation.After)) { throw "Write verification failed: $($operation.Path)" }
            if ($FailAfter -gt 0 -and $completed.Count -eq $FailAfter) { throw 'Injected transaction failure for fixture test.' }
        }
        [IO.File]::WriteAllText((Join-Path $transaction 'result.txt'), 'complete')
    } catch {
        $cause = $_
        $preserved = @()
        for ($i=$completed.Count-1; $i -ge 0; $i--) {
            $operation = $completed[$i]
            if (Test-PartyImage $operation.Path $operation.After) { Set-PartyImage $operation.Path $operation.Before }
            else { $preserved += $operation.Path }
        }
        [IO.File]::WriteAllText((Join-Path $transaction 'result.txt'), ('rolled back; preserved concurrent/partial changes: ' + ($preserved -join ', ')))
        throw "Operation failed: $cause. Restore evidence: $transaction. Preserved changed files: $($preserved -join ', ')"
    }
}

function Read-PartyReceipt($Layout, [switch]$RequirePayloadUnchanged) {
    if (-not (Test-Path -LiteralPath $Layout.Receipt -PathType Leaf)) { throw 'No verified installation receipt exists for this test.' }
    $receipt = [IO.File]::ReadAllText($Layout.Receipt) | ConvertFrom-Json
    if (@(1..20) -notcontains $receipt.schema -or $receipt.bundle -cne 'OSPlusPartyPractice' -or $receipt.gamePath -cne $Layout.Game -or @('installed','restored') -cnotcontains $receipt.state) { throw 'Installation receipt does not match this game/test.' }
    if ($receipt.schema -ge 10 -and (-not $receipt.PSObject.Properties['gameExeSha256'] -or $receipt.gameExeSha256 -cne $script:PartyAssetWarmupGameExeHash)) { throw 'Asset warmup receipt has no reviewed game compatibility record.' }
    $payload = @(Get-PartyPayloadSet $receipt.schema)
    if (@($receipt.files).Count -ne $payload.Count) { throw 'Installation receipt has an unexpected payload count.' }
    $seen = @{}
    foreach ($file in $receipt.files) {
        if ($payload -cnotcontains $file.path -or $seen.ContainsKey($file.path) -or $file.sha256 -notmatch '^[A-F0-9]{64}$') { throw 'Invalid owned-file record.' }
        if ($script:PartySharedBackups.ContainsKey($file.path)) {
            if ($script:PartySharedEmoteBaselines.Contains($file.path) -or $file.path -ceq $script:PartySharedSidecar) { Get-PartySharedBaselines $file | Out-Null }
            if (-not $file.PSObject.Properties['baselineSha256'] -or $file.baselineSha256 -cnotmatch '^[A-F0-9]{64}$' -or
                (Get-PartyHash (Get-PartySharedBackup $Layout $file.path)) -cne $file.baselineSha256) { throw 'Original shared-file byte backup failed verification.' }
        }
        $seen[$file.path] = $true
        if ($RequirePayloadUnchanged -and (Get-PartyHash (Get-PartyPayloadTarget $Layout $file.path)) -cne $file.sha256) { throw "Owned file changed or disappeared; update refused: $($file.path)" }
    }
    if ((Get-PartyHash (Resolve-PartyChild $Layout.Restore 'baseline-mods.bin')) -cne $receipt.baselineModsHash) { throw 'Original mods.txt byte backup failed verification.' }
    if ($receipt.explorerMarkerExisted -and (Get-PartyHash (Resolve-PartyChild $Layout.Restore 'baseline-explorer-enabled.bin')) -cne $receipt.baselineMarkerHash) { throw 'Original Explorer enable marker backup failed verification.' }
    return $receipt
}

function Assert-PartyBaseMods($Layout, [byte[]]$ModsBytes) {
    $text = (Read-PartyText $ModsBytes).Text
    foreach ($name in @('OSPlus', 'BPModLoaderMod')) {
        if (-not (Test-Path -LiteralPath (Resolve-PartyChild $Layout.Mods ($name + '/Scripts/main.lua')) -PathType Leaf)) { throw "The existing $name entrypoint is missing." }
        $lines = @(Get-PartyModEntries $text $name)
        $active = @($lines | Where-Object { $_.Value.StartsWith('1') }).Count -gt 0
        $marker = Resolve-PartyChild $Layout.Mods ($name + '/enabled.txt')
        if (-not $active -and -not (Test-Path -LiteralPath $marker -PathType Leaf)) { throw "The existing $name mod must already be enabled." }
    }
}

function Invoke-PartyInstall([string]$GamePath, [string]$BundleRoot, [int]$FailAfter = 0) {
    Assert-PartyGameClosed
    $layout = Get-PartyLayout (Find-PartyGame $GamePath)
    $manifest = Read-PartyManifest $BundleRoot
    if ($manifest.schema -ge 20) { Assert-PartyGameClosed -IncludeSidecar }
    if ($manifest.schema -ge 10) {
        $gameExe = Resolve-PartyChild $layout.Game 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe'
        if ((Get-PartyHash $gameExe) -cne $manifest.gameExeSha256) {
            throw 'This asset warmup bundle requires a different reviewed Omega Strikers build. No files were installed; keep the current game and request a matching bundle.'
        }
    }
    $modsBytes = [IO.File]::ReadAllBytes($layout.ModsFile)
    Assert-PartyBaseMods $layout $modsBytes
    $previous = $null
    if (Test-Path -LiteralPath $layout.ModRoot) {
        $previous = Read-PartyReceipt $layout
        if ($previous.state -ceq 'restored') {
            foreach ($file in $previous.files) {
                # The shared file is expected to exist after restoration. A UI
                # reinstall separately checks its exact original baseline.
                if ($script:PartySharedBackups.ContainsKey($file.path)) { continue }
                if (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $file.path)) { throw 'A preserved file remains from the prior test. Refusing to overwrite it on reinstall.' }
            }
            $previous = $null
        } else {
            $previous = Read-PartyReceipt $layout -RequirePayloadUnchanged
            if (Test-Path -LiteralPath $layout.ExplorerMarker) { throw 'Explorer was enabled again after installation. Preserve and inspect that change before updating.' }
        }
    }
    $ownedPaths = @()
    if ($previous) {
        $ownedPaths = @($previous.files | ForEach-Object { $_.path })
        # Never abandon owned UI/presentation files by shrinking the receipt.
        # The approved schemas are cumulative; restore first to downgrade.
        if (@($manifest.files).Count -lt $ownedPaths.Count) { throw 'Restore the current test before installing a bundle with fewer owned files.' }
    }
    $sharedBaselineBytes = @{}
    $sharedExpectedHashes = @{}
    $sharedFiles = @($manifest.files | Where-Object { $script:PartySharedBackups.ContainsKey($_.path) })
    foreach ($sharedFile in $sharedFiles) {
        $baselines = @(Get-PartySharedBaselines $sharedFile)
        if ($ownedPaths -ccontains $sharedFile.path) {
            $priorShared = @($previous.files | Where-Object { $_.path -ceq $sharedFile.path })[0]
            if ($baselines -cnotcontains $priorShared.baselineSha256) { throw 'Shared-file baseline changed between test versions; restore before updating.' }
            $sharedFile.baselineSha256 = $priorShared.baselineSha256
            $sharedExpectedHashes[$sharedFile.path] = $priorShared.sha256
        } else {
            $target = Get-PartyPayloadTarget $layout $sharedFile.path
            if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
                throw "Required shared OSPlus file is missing; no files were installed. File: $($sharedFile.path)"
            }
            $baselineBytes = [IO.File]::ReadAllBytes($target)
            $actualBaselineHash = Get-PartyBytesHash $baselineBytes
            if ($baselines -cnotcontains $actualBaselineHash) {
                if ($sharedFile.path -ceq $script:PartySharedChat -and @('C38475C55C803F3B83610C0D0C989936D594F16721E5BA28D5312D7E4C400126',
                    '97357679EC56D59BED94DFEC3F59388A15E95390336851BE44FD2FFAC6C58A56',
                    '7013B00858CCD46DA8A8A3CE1CF50FA8255038E5444D1D7A2ED0755A6DF85CE0') -ccontains $actualBaselineHash) {
                    throw 'This PC has an older OSPlus base version. Install the complete OSPlus 0.4.1 release from https://github.com/LuizinhoF/osplus/releases/tag/v0.4.1, then rerun this Practice installer. No files were installed; do not replace chat.lua alone.'
                }
                throw "Existing shared OSPlus file is an unrecognized version; no files were installed. File: $($sharedFile.path); SHA256: $actualBaselineHash. Send last-install-result.txt to the maintainer; keep the existing file."
            }
            # The manifest describes compatible inputs; the receipt records the
            # actual player file so upgrade/uninstall preserve its byte identity.
            $sharedFile.baselineSha256 = $actualBaselineHash
            $sharedBaselineBytes[$sharedFile.path] = $baselineBytes
            $sharedExpectedHashes[$sharedFile.path] = $actualBaselineHash
            $backup = Get-PartySharedBackup $layout $sharedFile.path
            if ((Test-Path -LiteralPath $backup) -and (Get-PartyHash $backup) -cne $sharedFile.baselineSha256) { throw 'A different shared-file backup already exists; preserve it for inspection.' }
        }
    }
    foreach ($file in $manifest.files) {
        if ($script:PartySharedBackups.ContainsKey($file.path)) { continue }
        if ($ownedPaths -cnotcontains $file.path -and (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $file.path))) {
            throw "An unowned Party Practice payload target already exists: $($file.path)"
        }
    }
    $modsPlan = Get-PartyInstallMods $modsBytes $previous
    $operations = [Collections.Generic.List[object]]::new()
    $markerBytes = $null
    if (Test-Path -LiteralPath $layout.ExplorerMarker -PathType Leaf) { $markerBytes = [IO.File]::ReadAllBytes($layout.ExplorerMarker) }
    if ($null -eq $previous) {
        $operations.Add((New-PartyOperation (Resolve-PartyChild $layout.Restore 'baseline-mods.bin') $modsBytes))
        if ($null -ne $markerBytes) { $operations.Add((New-PartyOperation (Resolve-PartyChild $layout.Restore 'baseline-explorer-enabled.bin') $markerBytes)) }
    }
    foreach ($sharedFile in $sharedFiles) {
        if (-not $sharedBaselineBytes.ContainsKey($sharedFile.path)) { continue }
        $backupOperation = New-PartyOperation (Get-PartySharedBackup $layout $sharedFile.path) $sharedBaselineBytes[$sharedFile.path]
        if ($null -ne $backupOperation.Before -and (Get-PartyBytesHash $backupOperation.Before) -cne $sharedFile.baselineSha256) { throw 'Original shared-file backup changed before transaction planning.' }
        $operations.Add($backupOperation)
    }
    foreach ($file in $manifest.files) {
        $source = Resolve-PartyChild $BundleRoot $file.path
        $bytes = [IO.File]::ReadAllBytes($source)
        if ((Get-PartyBytesHash $bytes) -cne $file.sha256) { throw "Bundle changed during installation: $($file.path)" }
        $operation = New-PartyOperation (Get-PartyPayloadTarget $layout $file.path) $bytes
        # The shared-file snapshot must still match the approved before-image;
        # an edit between preflight and transaction planning is not ours to undo.
        if ($script:PartySharedBackups.ContainsKey($file.path)) {
            $expectedHash = $sharedExpectedHashes[$file.path]
            if ($null -eq $operation.Before -or (Get-PartyBytesHash $operation.Before) -cne $expectedHash) { throw 'Shared file changed before transaction planning; no files were installed.' }
        }
        $operations.Add($operation)
    }
    if ($null -ne $markerBytes) { $operations.Add((New-PartyOperation $layout.ExplorerMarker $null)) }
    $operations.Add((New-PartyOperation $layout.ModsFile $modsPlan.Bytes))
    $receipt = [ordered]@{
        schema=$manifest.schema; bundle='OSPlusPartyPractice'; state='installed'; gamePath=$layout.Game
        installedUtc=[DateTime]::UtcNow.ToString('o'); buildId=$manifest.buildId
        files=@($manifest.files); partyLine=$modsPlan.PartyLine
        explorerBeforeLine=$modsPlan.ExplorerBefore; explorerAfterLine=$modsPlan.ExplorerAfter
        # Keep the original post-image across updates. Refreshing this hash
        # after unrelated edits would make uninstall restore an older whole
        # baseline and discard those edits instead of using surgical restore.
        installedModsHash=$(if ($previous) {$previous.installedModsHash} else {Get-PartyBytesHash $modsPlan.Bytes})
        baselineModsHash=$(if ($previous) {$previous.baselineModsHash} else {Get-PartyBytesHash $modsBytes})
        explorerMarkerExisted=$(if ($previous) {[bool]$previous.explorerMarkerExisted} else {$null -ne $markerBytes})
        baselineMarkerHash=$(if ($previous) {$previous.baselineMarkerHash} elseif ($null -ne $markerBytes) {Get-PartyBytesHash $markerBytes} else {$null})
    }
    if ($manifest.schema -ge 10) { $receipt['gameExeSha256'] = $manifest.gameExeSha256 }
    $receiptBytes = [Text.UTF8Encoding]::new($false).GetBytes(($receipt | ConvertTo-Json -Depth 6))
    $operations.Add((New-PartyOperation $layout.Receipt $receiptBytes))
    try { Invoke-PartyTransaction $layout $operations.ToArray() $FailAfter }
    catch {
        $cause = $_
        # A fully rolled-back first attempt may leave only its audit folder.
        # Record that verified restored state so a later user retry does not
        # mistake our own audit folder for an unrelated mod collision.
        $pristine = $null -eq $previous -and -not (Test-Path -LiteralPath $layout.Receipt)
        $pristine = $pristine -and (Test-PartyImage $layout.ModsFile $modsBytes) -and (Test-PartyImage $layout.ExplorerMarker $markerBytes)
        foreach ($file in $manifest.files) {
            $target = Get-PartyPayloadTarget $layout $file.path
            if ($script:PartySharedBackups.ContainsKey($file.path)) {
                if (-not (Test-PartyImage $target $sharedBaselineBytes[$file.path])) { $pristine = $false }
            } elseif (Test-Path -LiteralPath $target) { $pristine = $false }
        }
        if ($pristine) {
            try {
                $recovery = [Collections.Generic.List[object]]::new()
                $baselinePath=Resolve-PartyChild $layout.Restore 'baseline-mods.bin'
                if ((Test-Path -LiteralPath $baselinePath) -and -not (Test-PartyImage $baselinePath $modsBytes)) { throw 'Baseline changed after rollback.' }
                $recovery.Add((New-PartyOperation $baselinePath $modsBytes))
                if ($null -ne $markerBytes) {
                    $baselinePath=Resolve-PartyChild $layout.Restore 'baseline-explorer-enabled.bin'
                    if ((Test-Path -LiteralPath $baselinePath) -and -not (Test-PartyImage $baselinePath $markerBytes)) { throw 'Marker baseline changed after rollback.' }
                    $recovery.Add((New-PartyOperation $baselinePath $markerBytes))
                }
                foreach ($sharedFile in $sharedFiles) {
                    if (-not $sharedBaselineBytes.ContainsKey($sharedFile.path)) { continue }
                    $baselinePath=Get-PartySharedBackup $layout $sharedFile.path
                    $baselineBytes=$sharedBaselineBytes[$sharedFile.path]
                    if ((Test-Path -LiteralPath $baselinePath) -and -not (Test-PartyImage $baselinePath $baselineBytes)) { throw 'Shared-file baseline changed after rollback.' }
                    $recovery.Add((New-PartyOperation $baselinePath $baselineBytes))
                }
                $receipt.state='restored'
                $recovery.Add((New-PartyOperation $layout.Receipt ([Text.UTF8Encoding]::new($false).GetBytes(($receipt | ConvertTo-Json -Depth 6)))))
                Invoke-PartyTransaction $layout $recovery.ToArray()
            } catch { Write-Warning ('Restore metadata could not be finalized; retained audit: ' + $layout.Restore) }
        }
        throw $cause
    }
    return [pscustomobject]@{Result='Installed'; GamePath=$layout.Game; ModPath=$layout.ModRoot; BuildId=$manifest.buildId; Receipt=$layout.Receipt}
}

function Get-PartyRestoredMods($Layout, $Receipt, [byte[]]$CurrentBytes) {
    $baseline = [IO.File]::ReadAllBytes((Resolve-PartyChild $Layout.Restore 'baseline-mods.bin'))
    if ((Get-PartyBytesHash $CurrentBytes) -ceq $Receipt.installedModsHash) {
        return [pscustomobject]@{Bytes=$baseline; Preserved=@()}
    }
    $decoded = Read-PartyText $CurrentBytes
    $text = $decoded.Text
    $preserved = @()
    $own = @(Get-PartyModEntries $text 'OSPlusPartyPractice')
    if ($own.Count -eq 1 -and $own[0].Line -ceq $Receipt.partyLine) {
        $text = $text.Remove($own[0].Offset, $own[0].Full.Length)
    } elseif ($own.Count) { $preserved += 'Changed OSPlusPartyPractice entry in mods.txt' }
    if ($null -ne $Receipt.explorerBeforeLine) {
        $explorer = @(Get-PartyModEntries $text 'OmegaStrikersExplorer')
        if ($explorer.Count -eq 1 -and $explorer[0].Line -ceq $Receipt.explorerAfterLine) {
            $text = $text.Remove($explorer[0].Offset, $explorer[0].Line.Length).Insert($explorer[0].Offset, $Receipt.explorerBeforeLine)
        } else { $preserved += 'Changed or removed Explorer entry in mods.txt' }
    }
    return [pscustomobject]@{Bytes=(ConvertTo-PartyTextBytes $text $decoded.BOM); Preserved=$preserved}
}

function Invoke-PartyUninstall([string]$GamePath, [int]$FailAfter = 0) {
    Assert-PartyGameClosed
    $layout = Get-PartyLayout (Find-PartyGame $GamePath)
    $receipt = Read-PartyReceipt $layout
    if ($receipt.state -ceq 'restored') { return [pscustomobject]@{Result='Already restored'; GamePath=$layout.Game; Preserved=@(); RestoreEvidence=$layout.Restore} }
    if ($receipt.schema -ge 20) { Assert-PartyGameClosed -IncludeSidecar }
    $operations = [Collections.Generic.List[object]]::new()
    $preserved = [Collections.Generic.List[string]]::new()
    foreach ($file in $receipt.files) {
        $target = Get-PartyPayloadTarget $layout $file.path
        if (-not (Test-Path -LiteralPath $target)) { continue }
        if ((Get-PartyHash $target) -ceq $file.sha256) {
            $restoreBytes = $null
            if ($script:PartySharedBackups.ContainsKey($file.path)) {
                $restoreBytes = [IO.File]::ReadAllBytes((Get-PartySharedBackup $layout $file.path))
                if ((Get-PartyBytesHash $restoreBytes) -cne $file.baselineSha256) { throw 'Original shared-file backup changed during restore planning.' }
            }
            $operation = New-PartyOperation $target $restoreBytes
            if ($script:PartySharedBackups.ContainsKey($file.path) -and ($null -eq $operation.Before -or (Get-PartyBytesHash $operation.Before) -cne $file.sha256)) {
                $preserved.Add($target)
                continue
            }
            $operations.Add($operation)
        }
        else { $preserved.Add($target) }
    }
    $modsBytes = [IO.File]::ReadAllBytes($layout.ModsFile)
    $modsPlan = Get-PartyRestoredMods $layout $receipt $modsBytes
    foreach ($item in $modsPlan.Preserved) { $preserved.Add($item) }
    $operations.Add((New-PartyOperation $layout.ModsFile $modsPlan.Bytes))
    if ($receipt.explorerMarkerExisted) {
        if (-not (Test-Path -LiteralPath $layout.ExplorerMarker)) {
            $operations.Add((New-PartyOperation $layout.ExplorerMarker ([IO.File]::ReadAllBytes((Resolve-PartyChild $layout.Restore 'baseline-explorer-enabled.bin')))))
        } else { $preserved.Add($layout.ExplorerMarker) }
    }
    $receipt.state = 'restored'
    $operations.Add((New-PartyOperation $layout.Receipt ([Text.UTF8Encoding]::new($false).GetBytes(($receipt | ConvertTo-Json -Depth 6)))))
    Invoke-PartyTransaction $layout $operations.ToArray() $FailAfter
    # Keep byte backups, receipt and transaction evidence. Runtime files are
    # removed individually only when unchanged; no recursive directory removal.
    return [pscustomobject]@{Result='Restored'; GamePath=$layout.Game; Preserved=@($preserved.ToArray()); RestoreEvidence=$layout.Restore}
}
