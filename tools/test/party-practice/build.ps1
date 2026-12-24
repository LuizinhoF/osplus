[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$TransportExe,
    [Parameter(Mandatory=$true)][string]$PakPath,
    [string]$UiPakPath,
    [string]$PresentationPakDirectory,
    [switch]$NetworkControls,
    [switch]$HostPresentation,
    [switch]$QueueControls,
    [switch]$PresentationEvents,
    [switch]$AbilitySlots,
    [switch]$CreationEffects,
    [switch]$AssetWarmup,
    [string]$AssetWarmupPakPath,
    [switch]$LocalizationOverride,
    [switch]$CompletionControls,
    [switch]$ArenaMechanics,
    [switch]$ArenaPresentation,
    [switch]$BotRules,
    [switch]$SavedSetups,
    [switch]$SavedArenaState,
    [switch]$PracticePresets,
    [switch]$EmoteOverrides,
    [string]$SidecarPath,
    [string]$BotRulesPakPath,
    [string]$LocalizationBaselineSha256,
    [string]$LocalizationBaselinePath,
    [string]$ChatBaselineSha256,
    [string]$ChatBaselinePath,
    [string]$TransportSha256,
    [string]$OutputDirectory,
    [switch]$Create
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$sourceRoot = Join-Path $repo 'mod/OmegaStrikersExplorer/party-practice-bundle'
$sources = [ordered]@{
    'mod/Scripts/main.lua'=(Join-Path $sourceRoot 'main.lua')
    'mod/Scripts/party_practice.lua'=(Join-Path $repo 'mod/OmegaStrikersExplorer/scripts/party_practice.lua')
    'mod/launch_hidden.vbs'=(Join-Path $sourceRoot 'launch_hidden.vbs')
    'mod/native/party_practice_transport.exe'=[IO.Path]::GetFullPath($TransportExe)
    'mod/native/steam_appid.txt'=(Join-Path $sourceRoot 'steam_appid.txt')
    'pak/OSPlusDebugPartyPracticeBridge.pak'=[IO.Path]::GetFullPath($PakPath)
}
$schema = 1
if ($UiPakPath) {
    if ([IO.Path]::GetFileName($UiPakPath) -cne 'OSPlusPracticeUI.pak') { throw 'Expected the separate OSPlusPracticeUI.pak for the UI payload.' }
    if ($ChatBaselineSha256 -cnotmatch '^[A-F0-9]{64}$') { throw 'UI packaging requires -ChatBaselineSha256 for the reviewed original shared chat file.' }
    if (-not $ChatBaselinePath -or (Get-PartyHash $ChatBaselinePath) -cne $ChatBaselineSha256) { throw 'UI packaging requires -ChatBaselinePath containing the reviewed original chat bytes matching -ChatBaselineSha256.' }
    $schema = 2
    $sources['mod/Scripts/main.lua'] = Join-Path $sourceRoot 'ui_main.lua'
    $sources['mod/Scripts/practice_ui.lua'] = Join-Path $repo 'mod/OSPlus/scripts/practice_ui.lua'
    $sources['mod/Scripts/practice_catalog.lua'] = Join-Path $repo 'mod/OSPlus/scripts/practice_catalog.lua'
    $sources['pak/OSPlusPracticeUI.pak'] = [IO.Path]::GetFullPath($UiPakPath)
    $sources['shared/OSPlus/Scripts/chat.lua'] = Join-Path $repo 'mod/OSPlus/scripts/chat.lua'
} elseif ($ChatBaselineSha256 -or $ChatBaselinePath) {
    throw '-ChatBaselineSha256 and -ChatBaselinePath require the UI payload selected by -UiPakPath.'
}
if ($PresentationPakDirectory) {
    if (-not $UiPakPath) { throw '-PresentationPakDirectory requires the UI payload selected by -UiPakPath.' }
    if (-not (Test-Path -LiteralPath $PresentationPakDirectory -PathType Container)) { throw 'The explicit presentation pak directory does not exist.' }
    $schema = 3
    foreach ($payload in $script:PartyPresentationPayload) {
        if ($payload.StartsWith('mod/Scripts/')) {
            $sources[$payload] = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
        } else {
            $sources[$payload] = Join-Path $PresentationPakDirectory $payload.Substring(4)
        }
    }
}
if ($NetworkControls) {
    if (-not $PresentationPakDirectory) { throw '-NetworkControls requires the complete presentation payload selected by -PresentationPakDirectory.' }
    $schema = 4
    $sources['mod/Scripts/party_practice_network.lua'] = Join-Path $repo 'mod/OmegaStrikersExplorer/scripts/party_practice_network.lua'
}
if ($HostPresentation) {
    if (-not $NetworkControls -or -not $PresentationPakDirectory) { throw '-HostPresentation requires -NetworkControls and the complete presentation payload.' }
    $schema = 5
    $sources['mod/Scripts/party_practice_host_effects.lua'] = Join-Path $repo 'mod/OmegaStrikersExplorer/scripts/party_practice_host_effects.lua'
}
$readme = Join-Path $sourceRoot 'README.md'
if ($QueueControls) {
    if (-not $HostPresentation) { throw '-QueueControls requires -HostPresentation.' }
    $schema = 6
    $sources['mod/Scripts/party_practice_queue.lua'] = Join-Path $repo 'mod/OmegaStrikersExplorer/scripts/party_practice_queue.lua'
    $sources['mod/Scripts/local_practice_ready_audio.lua'] = Join-Path $repo 'mod/OmegaStrikersExplorer/scripts/local_practice_ready_audio.lua'
}
if ($PresentationEvents) {
    if (-not $QueueControls) { throw '-PresentationEvents requires the complete -QueueControls payload.' }
    $schema = 7
    foreach ($payload in $script:PartyPresentationEventPayload) {
        $sources[$payload] = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
    }
}
if ($AbilitySlots) {
    if (-not $PresentationEvents) { throw '-AbilitySlots requires the complete -PresentationEvents payload.' }
    $schema = 8
    foreach ($payload in $script:PartyAbilitySlotPayload) {
        $sources[$payload] = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
    }
}
if ($CreationEffects) {
    if (-not $AbilitySlots) { throw '-CreationEffects requires the complete -AbilitySlots payload.' }
    $schema = 9
    foreach ($payload in $script:PartyCreationPayload) {
        $sources[$payload] = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
    }
}
if ($AssetWarmup) {
    if (-not $CreationEffects) { throw '-AssetWarmup requires the complete -CreationEffects payload.' }
    if (-not $AssetWarmupPakPath -or [IO.Path]::GetFileName($AssetWarmupPakPath) -cne 'OSPlusDebugPracticeAssets.pak') { throw '-AssetWarmup requires explicit -AssetWarmupPakPath pointing to OSPlusDebugPracticeAssets.pak.' }
    $schema = 10
    foreach ($payload in $script:PartyAssetWarmupPayload) {
        if ($payload.StartsWith('mod/Scripts/')) {
            $sources[$payload] = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
        } else { $sources[$payload] = [IO.Path]::GetFullPath($AssetWarmupPakPath) }
    }
} elseif ($AssetWarmupPakPath) { throw '-AssetWarmupPakPath requires -AssetWarmup.' }
if ($LocalizationOverride) {
    if (-not $AssetWarmup) { throw '-LocalizationOverride requires the complete -AssetWarmup payload.' }
    if ($LocalizationBaselineSha256 -cnotmatch '^[A-F0-9]{64}$' -or -not $LocalizationBaselinePath -or
        (Get-PartyHash $LocalizationBaselinePath) -cne $LocalizationBaselineSha256) { throw 'Localization packaging requires exact preserved -LocalizationBaselinePath bytes matching -LocalizationBaselineSha256.' }
    $schema = 11
    $sources[$script:PartySharedLocalization] = Join-Path $repo 'mod/OSPlus/scripts/localization.lua'
} elseif ($LocalizationBaselineSha256 -or $LocalizationBaselinePath) { throw 'Localization baseline arguments require -LocalizationOverride.' }
if ($CompletionControls) {
    if (-not $LocalizationOverride) { throw '-CompletionControls requires the complete -LocalizationOverride payload.' }
    $schema = 12
    foreach ($payload in $script:PartyCompletionPayload) {
        $folder = 'mod/OSPlus/scripts/'
        if ($payload -ceq 'mod/Scripts/local_practice_controls.lua') { $folder = 'mod/OmegaStrikersExplorer/scripts/' }
        $sources[$payload] = Join-Path $repo ($folder + $payload.Substring(12))
    }
}
if ($ArenaMechanics) {
    if (-not $CompletionControls) { throw '-ArenaMechanics requires the complete -CompletionControls payload.' }
    $schema = 13
    foreach ($payload in $script:PartyArenaPayload) {
        $sources[$payload] = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
    }
}
if ($ArenaPresentation) {
    if (-not $ArenaMechanics) { throw '-ArenaPresentation requires the complete -ArenaMechanics payload.' }
    $schema = 14
    foreach ($payload in $script:PartyArenaPresentationPayload) {
        $sources[$payload] = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
    }
}
if ($BotRules) {
    if (-not $ArenaPresentation) { throw '-BotRules requires the complete -ArenaPresentation payload.' }
    if (-not $BotRulesPakPath -or [IO.Path]::GetFileName($BotRulesPakPath) -cne 'OSPlusDebugPracticeBotRules.pak') { throw '-BotRules requires explicit -BotRulesPakPath pointing to OSPlusDebugPracticeBotRules.pak.' }
    $schema = 15
    foreach ($payload in $script:PartyBotRulesPayload) {
        if ($payload -ceq 'mod/Scripts/practice_bot_ui.lua') { $sources[$payload] = Join-Path $repo 'mod/OSPlus/scripts/practice_bot_ui.lua' }
        elseif ($payload.StartsWith('mod/Scripts/')) { $sources[$payload] = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12)) }
        else { $sources[$payload] = [IO.Path]::GetFullPath($BotRulesPakPath) }
    }
} elseif ($BotRulesPakPath) { throw '-BotRulesPakPath requires -BotRules.' }
if ($SavedSetups) {
    if (-not $BotRules) { throw '-SavedSetups requires the complete -BotRules payload.' }
    $schema = 16
    foreach ($payload in $script:PartyScenarioPayload) {
        $sources[$payload] = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
    }
}
if ($SavedArenaState) {
    if (-not $SavedSetups) { throw '-SavedArenaState requires the complete -SavedSetups payload.' }
    $schema = 17
    foreach ($payload in $script:PartySavedArenaPayload) {
        $sources[$payload] = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
    }
}
if ($PracticePresets) {
    if (-not $SavedArenaState) { throw '-PracticePresets requires the complete -SavedArenaState payload.' }
    $schema = 18
    foreach ($payload in $script:PartyPresetPayload) {
        $sources[$payload] = Join-Path $repo ('mod/OSPlus/scripts/' + $payload.Substring(12))
    }
}
if ($EmoteOverrides) {
    if (-not $PracticePresets) { throw '-EmoteOverrides requires the complete -PracticePresets payload.' }
    $schema = 19
    foreach ($payload in $script:PartySharedEmoteBaselines.Keys) {
        $sources[$payload] = Join-Path $repo ('mod/OSPlus/scripts/' + [IO.Path]::GetFileName($payload))
    }
}
if ($SidecarPath) {
    if (-not $EmoteOverrides) { throw '-SidecarPath requires the complete -EmoteOverrides payload.' }
    if ([IO.Path]::GetFileName($SidecarPath) -cne 'OSPlus.exe') { throw 'Expected the private OSPlus.exe sidecar build.' }
    $schema = 20
    $sources['mod/Scripts/practice_setup_share.lua'] = Join-Path $repo 'mod/OSPlus/scripts/practice_setup_share.lua'
    $sources[$script:PartySharedSidecar] = [IO.Path]::GetFullPath($SidecarPath)
}
if ($schema -ge 2) { $readme = Join-Path $sourceRoot 'UI_README.md' }
if (-not (Test-Path -LiteralPath $readme -PathType Leaf) -or (Get-Item -LiteralPath $readme).Length -eq 0) { throw 'The root-authored player test protocol README.md is required before packaging.' }
foreach ($entry in $sources.GetEnumerator()) {
    if (-not (Test-Path -LiteralPath $entry.Value -PathType Leaf)) { throw "Required input does not exist: $($entry.Value)" }
    if ((Get-Item -LiteralPath $entry.Value).Length -eq 0) { throw "Required input is empty: $($entry.Value)" }
}
if ($UiPakPath -and -not $CompletionControls -and (Test-PartyCompletionCatalog ([IO.File]::ReadAllText($sources['mod/Scripts/practice_catalog.lua'])))) {
    throw 'Expanded Practice catalog requires -CompletionControls; no incomplete bundle was created.'
}
if ($schema -in @(18,19)) { Assert-PartyLegacyPresets $sources['mod/Scripts/practice_preset_ui.lua'] }
if ($CompletionControls) {
    $contentData = [IO.File]::ReadAllText($sources['mod/Scripts/game_content_catalog_data.lua'])
    $contentHash = [regex]::Matches($contentData, '(?m)^\s*gameExeSha256\s*=\s*"([A-Fa-f0-9]{64})"\s*,?\s*$')
    if ($contentHash.Count -ne 1 -or $contentHash[0].Groups[1].Value -ine $script:PartyAssetWarmupGameExeHash) { throw 'Content catalog does not declare the reviewed shipping executable hash.' }
}
if ($AssetWarmup) {
    $catalog = [IO.File]::ReadAllText($sources['mod/Scripts/local_practice_asset_catalog.lua'])
    $catalogHash = [regex]::Matches($catalog, '(?m)^M\.gameExeSha256\s*=\s*"([A-Fa-f0-9]{64})"\s*$')
    if ($catalogHash.Count -ne 1 -or $catalogHash[0].Groups[1].Value -ine $script:PartyAssetWarmupGameExeHash) { throw 'Asset catalog does not declare the reviewed shipping executable hash.' }
}
if ([IO.Path]::GetExtension($TransportExe) -ine '.exe' -or [IO.Path]::GetFileName($PakPath) -cne 'OSPlusDebugPartyPracticeBridge.pak') { throw 'Expected the transport executable and the separate Party Practice bridge pak.' }
function Assert-PartyExecutable([string]$Path) {
    $exeStream = [IO.File]::OpenRead($Path)
    $exeReader = [IO.BinaryReader]::new($exeStream)
    try {
        if ($exeReader.ReadUInt16() -ne 0x5A4D -or $exeStream.Length -lt 64) { throw "Expected a Windows executable: $Path" }
        $exeStream.Position=0x3C; $peOffset=$exeReader.ReadUInt32()
        if ($peOffset -gt $exeStream.Length-26) { throw 'Invalid executable header offset.' }
        $exeStream.Position=$peOffset
        if ($exeReader.ReadUInt32() -ne 0x4550 -or $exeReader.ReadUInt16() -ne 0x8664) { throw 'Expected a native Windows x64 executable.' }
        $exeStream.Position=$peOffset+22; $characteristics=$exeReader.ReadUInt16()
        if (($characteristics -band 0x2000) -ne 0) { throw 'DLL inputs cannot be distributed as executables.' }
        if ($exeReader.ReadUInt16() -ne 0x20B) { throw 'Expected a PE32+ executable.' }
    } finally { $exeReader.Dispose(); $exeStream.Dispose() }
}
Assert-PartyExecutable $sources['mod/native/party_practice_transport.exe']
if ($SidecarPath) {
    Assert-PartyExecutable $sources[$script:PartySharedSidecar]
    if ((Get-PartyHash $sources[$script:PartySharedSidecar]) -ceq $script:PartySharedSidecarHash) { throw 'The production sidecar lacks setup sharing.' }
}
if ([IO.File]::ReadAllText($sources['mod/native/steam_appid.txt']).Trim() -cne '1869590') { throw 'Unexpected Steam application ID.' }
$actualTransportHash = Get-PartyHash $sources['mod/native/party_practice_transport.exe']
if ($TransportSha256 -and $actualTransportHash -ine $TransportSha256) { throw 'Transport input does not match its independently reviewed hash.' }
$buildId = [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss') + '-' + ([guid]::NewGuid().ToString('N').Substring(0,8))
$records = @($sources.GetEnumerator() | ForEach-Object {
    $record = [ordered]@{path=$_.Key; sha256=(Get-PartyHash $_.Value)}
    if ($_.Key -ceq $script:PartySharedChat) {
        $record['baselineSha256'] = $ChatBaselineSha256
        $baselineBytes = [IO.File]::ReadAllBytes($ChatBaselinePath)
        if ((Get-PartyBytesHash $baselineBytes) -cne $ChatBaselineSha256) { throw 'Reviewed shared chat changed during packaging.' }
        $record['baselineVariants'] = @(Get-PartyChatEncodingVariants $baselineBytes)
    }
    if ($_.Key -ceq $script:PartySharedLocalization) {
        $record['baselineSha256'] = $LocalizationBaselineSha256
        $baselineBytes = [IO.File]::ReadAllBytes($LocalizationBaselinePath)
        if ((Get-PartyBytesHash $baselineBytes) -cne $LocalizationBaselineSha256) { throw 'Reviewed shared localization changed during packaging.' }
        $record['baselineVariants'] = @(Get-PartyChatEncodingVariants $baselineBytes)
    }
    if ($script:PartySharedEmoteBaselines.Contains($_.Key)) {
        $record['baselineSha256'] = $script:PartySharedEmoteBaselines[$_.Key]
    }
    if ($_.Key -ceq $script:PartySharedSidecar) { $record['baselineSha256'] = $script:PartySharedSidecarHash }
    $record
})
$manifest = [ordered]@{schema=$schema; bundle='OSPlusPartyPractice'; buildId=$buildId; ue4ssSha256=$script:PartyUE4SSHash; files=$records}
if ($AssetWarmup) { $manifest['gameExeSha256'] = $script:PartyAssetWarmupGameExeHash }
if (-not $Create) {
    $preview = [ordered]@{Result='Inputs validated only; no archive created'; Schema=$schema; BuildId=$buildId; Protocol=$readme; TransportSha256=$actualTransportHash; Files=$records}
    if ($AssetWarmup) { $preview['gameExeSha256'] = $manifest.gameExeSha256 }
    [pscustomobject]$preview | ConvertTo-Json -Depth 6
    return
}
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $repo ('.codex-work/party-practice-' + $buildId) }
$output = [IO.Path]::GetFullPath($OutputDirectory).TrimEnd('\','/')
$zipPath = $output + '.zip'
if ((Test-Path -LiteralPath $output) -or (Test-Path -LiteralPath $zipPath)) { throw 'The output directory or zip already exists. Choose a fresh path; nothing will be deleted.' }
foreach ($entry in $sources.GetEnumerator()) {
    $target = Resolve-PartyChild $output $entry.Key
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
    [IO.File]::Copy($entry.Value, $target, $false)
}
$support = @('common.ps1','install.ps1','install.bat','uninstall.bat','collect-logs.ps1','collect-logs.bat')
if ($schema -ge 19) { $support += 'install-linux.py' }
foreach ($name in $support) {
    [IO.File]::Copy((Join-Path $PSScriptRoot $name), (Resolve-PartyChild $output $name), $false)
}
[IO.File]::Copy($readme, (Resolve-PartyChild $output 'README.md'), $false)
[IO.File]::WriteAllText((Resolve-PartyChild $output 'bundle-manifest.json'), ($manifest | ConvertTo-Json -Depth 6), [Text.UTF8Encoding]::new($false))
Read-PartyManifest $output | Out-Null
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$expected = @(Get-PartyPayloadSet $schema) + $support + @('README.md','bundle-manifest.json')
# .NET Framework's directory helper can write backslashes into ZIP names.
# Use the manifest paths explicitly so verification and extraction agree.
$archiveStream = [IO.File]::Open($zipPath, [IO.FileMode]::CreateNew, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
try {
    $archive = [IO.Compression.ZipArchive]::new($archiveStream, [IO.Compression.ZipArchiveMode]::Create, $true)
    try {
        foreach ($relative in $expected) {
            [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, (Resolve-PartyChild $output $relative), $relative, [IO.Compression.CompressionLevel]::Optimal) | Out-Null
        }
    } finally { $archive.Dispose() }
} finally { $archiveStream.Dispose() }
$zip = [IO.Compression.ZipFile]::OpenRead($zipPath)
try {
    $actual = @($zip.Entries | Where-Object { $_.Name } | ForEach-Object { $_.FullName })
    if ($actual.Count -ne $expected.Count -or @(Compare-Object $expected $actual).Count -ne 0) { throw 'Archive contains unexpected or missing files.' }
    foreach ($record in $records) {
        $entry=$zip.GetEntry($record.path)
        if ($null -eq $entry) { throw "Archived payload is missing: $($record.path)" }
        $stream=$entry.Open(); $sha=[Security.Cryptography.SHA256]::Create()
        try {
            $hash=([BitConverter]::ToString($sha.ComputeHash($stream))).Replace('-','')
            if ($hash -cne $record.sha256) { throw "Archived payload failed its checksum: $($record.path)" }
        } finally { $stream.Dispose(); $sha.Dispose() }
    }
} finally { $zip.Dispose() }
[pscustomobject]@{Result='Created private test bundle'; BuildId=$buildId; Directory=$output; Zip=$zipPath; ZipSha256=(Get-PartyHash $zipPath)} | ConvertTo-Json
