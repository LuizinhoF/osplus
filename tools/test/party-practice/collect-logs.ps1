[CmdletBinding()]
param(
    [string]$RuntimeDirectory = (Join-Path $env:LOCALAPPDATA 'OSPlus/PartyPractice'),
    [string]$BundleDirectory = $PSScriptRoot,
    [string]$OutputDirectory = $PSScriptRoot
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Local, optional collection only. Never discover the game, elevate, change an
# input file, stop a process, read chat/context data, or upload an archive.
$outputRoot = [IO.Path]::GetFullPath($OutputDirectory)
$name = 'Practice-diagnostics-' + [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,8)
$folder = Join-Path $outputRoot $name
$archive = $folder + '.zip'
if ((Test-Path -LiteralPath $folder) -or (Test-Path -LiteralPath $archive)) { throw 'Choose a fresh diagnostics output path.' }
[IO.Directory]::CreateDirectory($folder) | Out-Null
$encoding = [Text.UTF8Encoding]::new($false)
$notes = [Collections.Generic.List[string]]::new()
$included = [Collections.Generic.List[string]]::new()

$practicePath = Join-Path $RuntimeDirectory 'practice.log'
if (Test-Path -LiteralPath $practicePath -PathType Leaf) {
    $lines = @(Get-Content -LiteralPath $practicePath -Encoding UTF8 -Tail 1500 | ForEach-Object {
        if ($_.Length -gt 4000) { $_.Substring(0,4000) + ' [line truncated]' } else { $_ }
    })
    $content = $lines -join "`r`n"
    if ($content.Length -gt 400000) { $content = '[earlier tail truncated]' + "`r`n" + $content.Substring($content.Length - 400000) }
    [IO.File]::WriteAllText((Join-Path $folder 'practice.log'), $content, $encoding)
    $included.Add('practice.log')
} else { $notes.Add('practice.log is missing; the experimental mod may not have started.') }

$statusPath = Join-Path $RuntimeDirectory 'status.txt'
if (Test-Path -LiteralPath $statusPath -PathType Leaf) {
    $allowed = @('version','revision','heartbeat','state','local_port','peer_count','error',
        'packets_sent','packets_received','packets_dropped','connections_rejected','relay','auth',
        'relay_config','any_relay','last_steam_result','last_connection_end_reason','discovery_stage',
        'search_count','candidate_count','status_write_retries','status_last_write_error',
        'connection_attempt_count','incoming_connection_count','accept_count','connected_count',
        'callback_count','connection_end_count','last_callback_state','last_connection_state',
        'last_connection_info_valid','last_accept_result','last_connection_flags','end_debug_kind',
        'network_identity_available','network_identity_matches_user',
        'member_metadata_unavailable','member_metadata_oversized','member_metadata_timeouts',
        'member_metadata_recovered','last_member_metadata')
    $safe = @(Get-Content -LiteralPath $statusPath -Encoding UTF8 -TotalCount 100 | Where-Object {
        $_ -cmatch '^([a-z_0-9]+)=([A-Za-z0-9_-]{1,128})$' -and $allowed -ccontains $Matches[1]
    })
    [IO.File]::WriteAllText((Join-Path $folder 'status.txt'), ($safe -join "`r`n"), $encoding)
    $included.Add('status.txt')
} else { $notes.Add('status.txt is missing; the connection helper may not have started.') }

$installPath = Join-Path $BundleDirectory 'last-install-result.txt'
if (Test-Path -LiteralPath $installPath -PathType Leaf) {
    $content = @(Get-Content -LiteralPath $installPath -Encoding UTF8 -TotalCount 80) -join "`r`n"
    if ($content.Length -gt 16000) { $content = $content.Substring(0,16000) + ' [truncated]' }
    [IO.File]::WriteAllText((Join-Path $folder 'last-install-result.txt'), $content, $encoding)
    $included.Add('last-install-result.txt')
} else { $notes.Add('last-install-result.txt is missing from this extracted bundle.') }

$build = $null
$manifestPath = Join-Path $BundleDirectory 'bundle-manifest.json'
if (Test-Path -LiteralPath $manifestPath -PathType Leaf) {
    try {
        if ((Get-Item -LiteralPath $manifestPath).Length -gt 65536) { throw 'manifest too large' }
        $manifest = [IO.File]::ReadAllText($manifestPath) | ConvertFrom-Json
        if ($manifest.bundle -cne 'OSPlusPartyPractice' -or $manifest.buildId -cnotmatch '^[A-Za-z0-9_-]{1,80}$' -or
            @(1..20) -notcontains $manifest.schema) { throw 'unsupported build metadata' }
        $build = [ordered]@{source='extracted bundle';buildId=$manifest.buildId;schema=$manifest.schema}
    } catch { $notes.Add('Bundle build metadata could not be read; installation result is retained if present.') }
} else { $notes.Add('bundle-manifest.json is missing from this extracted bundle.') }

$summary = [ordered]@{collectedAtUtc=[DateTime]::UtcNow.ToString('o');build=$build;included=@($included.ToArray());
    practiceLog='Recent tail only: up to 1500 lines / 400000 characters';
    excluded=@('context.txt','session and player identity fields','chat data','UE4SS/game logs','full practice history');notes=@($notes.ToArray())}
[IO.File]::WriteAllText((Join-Path $folder 'collection-summary.json'), ($summary | ConvertTo-Json -Depth 5), $encoding)
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory($folder, $archive, [IO.Compression.CompressionLevel]::Optimal, $false)
Write-Host 'Diagnostics saved locally. Nothing was uploaded.'
Write-Host ('Archive: ' + $archive)
foreach ($note in $notes) { Write-Host $note }
[pscustomobject]@{Result='Collected';Archive=$archive;Folder=$folder;Included=@($included.ToArray());MissingOrSkipped=@($notes.ToArray())}
