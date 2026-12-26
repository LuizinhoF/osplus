# Assemble reviewed runtime files only. Never copy the private installers,
# recovery tools or developer entrypoint into the public archive.
function Get-ReleasePracticePlan {
    param([string]$Root,[string]$Bundle,[string]$Transport,[string]$Version)
    . "$Root/tools/test/party-practice/common.ps1"
    $bundleRoot = (Resolve-Path -LiteralPath $Bundle).ProviderPath
    # A self-consistent private test bundle could contain a different helper
    # or cook. Pin the reviewed manifest before reading its payload checksums.
    $reviewed = @('5C8A4860102F0D8172747F6DDEE6C09A8C16C18A9EB199FDAD08CF71793F7A3E')
    if ($Version -eq '0.5.2') {
        # Same r56 runtime with the native UI feedback widget cook.
        $reviewed += '73270228ED62D26B4B1EB30F2904314E0A7CD8EB221411F530232A14825CBD95'
    }
    if ($Version -eq '0.5.3') {
        # The Save button and keyboard input changes require the updated Practice UI.
        $reviewed = @('CA9D7CB982C212C121209F0ED163289E667D313339909722A7B32B4144D02FF0')
    }
    if ($Version -in '0.5.0','0.5.1','0.5.2','0.5.3' -and (Get-PartyHash "$bundleRoot/bundle-manifest.json") -cnotin $reviewed) {
        throw "The $Version release requires reviewed Practice runtime inputs."
    }
    $manifest = Read-PartyManifest $bundleRoot
    if ($manifest.schema -ne 20) { throw 'The public setup library needs Practice schema 20.' }
    if ((Get-PartyHash "$Root/ue4ss-bundle/UE4SS.dll") -cne $manifest.ue4ssSha256) {
        throw 'Bundled UE4SS does not match the Practice runtime.'
    }
    foreach ($name in 'practice.ps1','practice.py') {
        if (-not (Test-Path -LiteralPath "$Root/dist/$name" -PathType Leaf)) { throw "Missing Practice installer: $name" }
    }
    # The old Steam helper creates public lobbies for solo sessions. A build
    # must explicitly provide the separately reviewed release transport.
    $transportExe = (Resolve-Path -LiteralPath $Transport).ProviderPath
    if ((Get-PartyHash $transportExe) -cne 'ACD8A255BD9E7E32F7B780D9A6C8EE460EE44C2F1DD71E801D5D4BF9D873203C') {
        throw 'Supply the reviewed solo-aware Practice transport, not a private test executable.'
    }
    $manifest.buildId = "OSPlus-$Version"
    $plan = foreach ($file in $manifest.files) {
        $key = $file.path
        $source = Join-Path $bundleRoot $key
        $relative = "practice/$key"
        if ($key.StartsWith('shared/OSPlus/')) {
            $relative = 'mod/' + $key.Substring('shared/OSPlus/'.Length).Replace('Scripts/','scripts/')
            if ($key.EndsWith('.lua')) { $source = Join-Path $Root "mod/OSPlus/scripts/$([IO.Path]::GetFileName($key))" }
        } elseif ($key -ceq 'mod/Scripts/main.lua') {
            $source = Join-Path $Root 'mod/OSPlus/practice_main.lua'
        } elseif ($key.EndsWith('.lua')) {
            $name = [IO.Path]::GetFileName($key)
            $owner = if ($name -ne 'practice_adapter_context.lua' -and $name -match '^(practice_|game_content_catalog)') { 'OSPlus' } else { 'OmegaStrikersExplorer' }
            $source = Join-Path $Root "mod/$owner/scripts/$name"
        } elseif ($key -ceq 'mod/native/party_practice_transport.exe') {
            $source = $transportExe
        }
        $hash = Get-PartyHash $source
        if (-not $hash) { throw "Missing Practice runtime input: $key" }
        $file.sha256 = $hash
        [pscustomobject]@{Source=$source; Path=$relative; Hash=$hash}
    }
    [pscustomobject]@{Manifest=$manifest; Files=@($plan)}
}

function Write-ReleasePracticePayload {
    param($Plan,[string]$Destination)
    $utf8 = [Text.UTF8Encoding]::new($false)
    $sums = foreach ($item in $Plan.Files) {
        $target = Join-Path $Destination $item.Path
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))
        Copy-Item -LiteralPath $item.Source -Destination $target -Force
        if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -cne $item.Hash) {
            throw "Practice file changed while staging: $($item.Path)"
        }
        $item.Hash.ToLowerInvariant() + '  ' + $item.Path
    }
    $json = $Plan.Manifest | ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText("$Destination/practice/bundle-manifest.json",$json,$utf8)
    [IO.File]::WriteAllLines("$Destination/practice/SHA256SUMS",[string[]]$sums,$utf8)
    Write-Host "Verified $($sums.Count) Practice runtime files, including shared scripts and helper."
}
