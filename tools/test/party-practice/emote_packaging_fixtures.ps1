# Loaded by test.ps1. All before-images here belong to the synthetic game.
function Test-PartyEmoteUpgrade {
    $fixture = New-PartySharedFixture 'emotes'
    $layout = Get-PartyLayout $fixture.Game
    $originalHash = $script:PartyAssetWarmupGameExeHash
    $reviewed = $script:PartySharedEmoteBaselines
    $old = @(Get-PartyPayloadSet 18)
    $order = @(Get-PartyPayloadSet 19)
    Assert-PartyTest ($order.Count -eq 62 -and ($order[0..58] -join '|') -ceq ($old -join '|')) 'schema 19 adds three overrides after the exact schema 18 inventory'
    Assert-PartyTest (($order[59..61] -join '|') -ceq 'shared/OSPlus/Scripts/emote_loadout.lua|shared/OSPlus/Scripts/emote_metadata.lua|shared/OSPlus/Scripts/catalog.lua') 'only the emote support scripts are added'
    Assert-PartyTest (@($script:PartySharedBackups.Values | Select-Object -Unique).Count -eq 6) 'six distinct shared-file backup targets'
    try {
        $script:PartyAssetWarmupGameExeHash = Get-PartyHash (Join-Path $fixture.Game 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe')
        foreach ($payload in $order | Where-Object { $_ -cnotin @(Get-PartyPayloadSet 11) }) {
            Write-PartyFixture (Join-Path $fixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes("synthetic $payload"))
        }
        $script:PartySharedEmoteBaselines = [ordered]@{}
        $original = @{}
        foreach ($key in $reviewed.Keys) {
            $original[$key] = [Text.Encoding]::UTF8.GetBytes("original $key")
            $script:PartySharedEmoteBaselines[$key] = Get-PartyBytesHash $original[$key]
            Write-PartyFixture (Get-PartyPayloadTarget $layout $key) $original[$key]
        }
        Set-PartySharedFixtureManifest $fixture 18
        Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
        $prior = Get-PartyHash $layout.Receipt
        $manifestPath = Join-Path $fixture.Bundle 'bundle-manifest.json'
        Set-PartySharedFixtureManifest $fixture 19
        $manifest = Read-PartyManifest $fixture.Bundle
        $manifest.files[59].baselineSha256 = $manifest.files[60].baselineSha256
        Write-PartyFixture $manifestPath ([Text.Encoding]::UTF8.GetBytes(($manifest | ConvertTo-Json -Depth 6)))
        Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'swapped baseline refused' 'exact reviewed original emote'
        Set-PartySharedFixtureManifest $fixture 19
        $manifest = Read-PartyManifest $fixture.Bundle
        $manifest.files[60] | Add-Member -NotePropertyName baselineVariants -NotePropertyValue @($manifest.files[60].baselineSha256,$manifest.files[59].baselineSha256)
        Write-PartyFixture $manifestPath ([Text.Encoding]::UTF8.GetBytes(($manifest | ConvertTo-Json -Depth 6)))
        Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'unreviewed extra baselines refused' 'exact reviewed original emote'
        Set-PartySharedFixtureManifest $fixture 19
        foreach ($key in $reviewed.Keys) {
            $target = Get-PartyPayloadTarget $layout $key
            $backup = Get-PartySharedBackup $layout $key
            [IO.File]::AppendAllText($target,' user edit')
            $userHash = Get-PartyHash $target
            Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } "unrecognized base refused for $key" 'unrecognized version'
            Assert-PartyTest ((Get-PartyHash $target) -ceq $userHash -and (Get-PartyHash $layout.Receipt) -ceq $prior -and -not (Test-Path -LiteralPath $backup)) 'unrecognized shared file and prior installation preserved'
            Remove-Item -LiteralPath $target
            Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } "missing file refused for $key" 'shared OSPlus file is missing'
            Write-PartyFixture $target $original[$key]
        }
        # Three new backups precede the full payload. Interrupt just after
        # writing the last override and before replacing the previous receipt.
        Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter 65 } 'emote upgrade can roll back all shared writes' 'Injected transaction failure'
        Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $prior -and (Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 18) 'verified previous installation after rollback'
        foreach ($key in $reviewed.Keys) {
            Assert-PartyTest ((Test-PartyImage (Get-PartyPayloadTarget $layout $key) $original[$key]) -and -not (Test-Path -LiteralPath (Get-PartySharedBackup $layout $key))) "rollback restores original and drops unowned backup for $key"
        }
        Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
        $receipt = Read-PartyReceipt $layout -RequirePayloadUnchanged
        Assert-PartyTest ($receipt.schema -eq 19 -and @($receipt.files).Count -eq 62) 'verified schema 19 upgrade'
        foreach ($key in $reviewed.Keys) {
            [IO.File]::AppendAllText((Join-Path $fixture.Bundle $key),' next revision')
        }
        Set-PartySharedFixtureManifest $fixture 19
        Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
        foreach ($key in $reviewed.Keys) {
            Assert-PartyTest (Test-PartyImage (Get-PartySharedBackup $layout $key) $original[$key]) "repeat upgrade preserves first backup of $key"
        }
        Set-PartySharedFixtureManifest $fixture 18
        Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'downgrade cannot abandon new shared overrides' 'Restore the current test'
        Assert-PartyThrows { Invoke-PartyUninstall $fixture.Game -FailAfter 62 } 'failed uninstall rolls back all shared writes' 'Injected transaction failure'
        Assert-PartyTest ((Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 19) 'interrupted uninstall preserves working schema 19'
        Test-PartySharingUpgrade $fixture $layout
        Invoke-PartyUninstall $fixture.Game | Out-Null
        Assert-PartyTest ((Get-PartyHash (Get-PartyPayloadTarget $layout $script:PartySharedSidecar)) -ceq $script:PartySharedSidecarHash) 'sidecar restored byte for byte'
        foreach ($key in $reviewed.Keys) {
            Assert-PartyTest (Test-PartyImage (Get-PartyPayloadTarget $layout $key) $original[$key]) "uninstall restores exact original $key"
        }
        Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash -and (Get-PartyHash $fixture.Localization) -ceq $fixture.OriginalLocalizationHash) 'existing two shared baselines preserved'
        Set-PartySharedFixtureManifest $fixture 19
        Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
        $edited = Get-PartyPayloadTarget $layout $order[61]
        [IO.File]::AppendAllText($edited,' user edit')
        $userHash = Get-PartyHash $edited
        Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'post-install player edits block update' 'Owned file changed'
        $result = Invoke-PartyUninstall $fixture.Game
        Assert-PartyTest ($result.Preserved -ccontains $edited -and (Get-PartyHash $edited) -ceq $userHash) 'uninstall leaves user-edited catalog intact'
    } finally {
        $script:PartyAssetWarmupGameExeHash = $originalHash
        $script:PartySharedEmoteBaselines = $reviewed
        $script:PartySharedSidecarHash = $reviewedSidecar
    }
}
function Test-PartySharingUpgrade($Fixture, $Layout) {
    $order = @(Get-PartyPayloadSet 20)
    $name = $script:PartySharedSidecar
    Assert-PartyTest ($order.Count -eq 64 -and $order[-1] -ceq $name -and $order[-2] -ceq 'mod/Scripts/practice_setup_share.lua') 'sharing adds only the IPC module and sidecar'
    $target = Get-PartyPayloadTarget $Layout $name
    $backup = Get-PartySharedBackup $Layout $name
    $script:PartySharedSidecarHash = Get-PartyBytesHash ([byte[]]@(0,1,255))
    foreach ($key in $order[-2..-1]) { Write-PartyFixture (Join-Path $Fixture.Bundle $key) ([byte[]]@(9,2,1)) }
    Set-PartySharedFixtureManifest $Fixture 20
    $manifest = Read-PartyManifest $Fixture.Bundle
    $manifest.files[-1] | Add-Member -NotePropertyName baselineVariants -NotePropertyValue @($script:PartySharedSidecarHash)
    Write-PartyFixture (Join-Path $Fixture.Bundle 'bundle-manifest.json') ([Text.Encoding]::UTF8.GetBytes(($manifest | ConvertTo-Json -Depth 6)))
    Assert-PartyThrows { Invoke-PartyInstall $Fixture.Game $Fixture.Bundle } 'sidecar hash variants refused' 'exact reviewed original sidecar'
    Set-PartySharedFixtureManifest $Fixture 20
    Assert-PartyThrows { Invoke-PartyInstall $Fixture.Game $Fixture.Bundle } 'missing sidecar refused' 'shared OSPlus file is missing'
    Write-PartyFixture $target ([byte[]]@(0,4,255))
    Assert-PartyThrows { Invoke-PartyInstall $Fixture.Game $Fixture.Bundle } 'unknown sidecar refused' 'unrecognized version'
    Write-PartyFixture $target ([byte[]]@(0,1,255))
    Assert-PartyThrows { Invoke-PartyInstall $Fixture.Game $Fixture.Bundle -FailAfter 65 } 'sidecar rollback after write' 'Injected transaction failure'
    Assert-PartyTest ((Read-PartyReceipt $Layout -RequirePayloadUnchanged).schema -eq 19 -and (Get-PartyHash $target) -ceq $script:PartySharedSidecarHash -and -not (Test-Path -LiteralPath $backup)) 'sidecar rollback retains schema 19'
    Invoke-PartyInstall $Fixture.Game $Fixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $Layout -RequirePayloadUnchanged).schema -eq 20 -and (Get-PartyHash $backup) -ceq $script:PartySharedSidecarHash) 'verified upgrade and original sidecar backup'
    Write-PartyFixture (Join-Path $Fixture.Bundle $name) ([byte[]]@(8,7,6))
    Set-PartySharedFixtureManifest $Fixture 20
    Invoke-PartyInstall $Fixture.Game $Fixture.Bundle | Out-Null
    Assert-PartyTest ((Get-PartyHash $backup) -ceq $script:PartySharedSidecarHash -and (Test-PartyImage $target ([byte[]]@(8,7,6)))) 'second update preserves original sidecar backup'
    Set-PartySharedFixtureManifest $Fixture 19
    Assert-PartyThrows { Invoke-PartyInstall $Fixture.Game $Fixture.Bundle } 'downgrade cannot abandon sidecar' 'Restore the current test'
}
$reviewedSidecar = $script:PartySharedSidecarHash
Test-PartyEmoteUpgrade

function Test-PartyEmoteBuild($Args18,$Prior18,$BuildScript,$CurrentUi) {
    $args19 = $Args18.Clone()
    $args19.Remove('Create')
    $args19.EmoteOverrides = $true
    $args19.OutputDirectory = Join-Path $FixtureRoot 'EmotePreview'
    $bad = $args19.Clone()
    $bad.Remove('PracticePresets')
    Assert-PartyThrows { & $BuildScript @bad } 'emotes require full practice presets' '-EmoteOverrides requires the complete -PracticePresets'
    $preview = & $BuildScript @args19 | ConvertFrom-Json
    Assert-PartyTest ($preview.Schema -eq 19 -and ($preview.Files.path -join '|') -ceq (@(Get-PartyPayloadSet 19) -join '|')) 'preview matches schema 19 in order'
    Assert-PartyTest (($preview.Files[0..58].sha256 -join '|') -ceq ($Prior18.Files.sha256 -join '|')) 'emote payload keeps all schema 18 hashes'
    Assert-PartyTest (-not (Test-Path -LiteralPath $args19.OutputDirectory)) 'emote preview writes no bundle'
    $args19.Create = $true
    $args19.OutputDirectory = Join-Path $FixtureRoot 'CreatedEmoteBundle'
    $built = & $BuildScript @args19 | ConvertFrom-Json
    $manifest = Read-PartyManifest $built.Directory
    $zip = [IO.Compression.ZipFile]::OpenRead($built.Zip)
    try {
        Assert-PartyTest ($manifest.schema -eq 19 -and $zip.Entries.Count -eq 71 -and $null -ne $zip.GetEntry('install-linux.py')) 'schema 19 archive includes 62 payloads and nine support files including the Linux installer'
        foreach ($key in $script:PartySharedEmoteBaselines.Keys) {
            $record = @($manifest.files | Where-Object { $_.path -ceq $key })[0]
            $source = Join-Path $repo ('mod/OSPlus/scripts/' + [IO.Path]::GetFileName($key))
            Assert-PartyTest ($record.baselineSha256 -ceq $script:PartySharedEmoteBaselines[$key] -and $record.sha256 -ceq (Get-PartyHash $source) -and $null -ne $zip.GetEntry($key)) "archive verifies source and reviewed original for $key"
        }
    } finally { $zip.Dispose() }
    Write-PartyFixture (Join-Path $repo 'mod/OSPlus/scripts/practice_preset_ui.lua') $CurrentUi
    Assert-PartyThrows { & $BuildScript @args19 } 'schema 19 requires pre-sharing preset source' 'requires schema 20'
    $args20 = $args19.Clone()
    $args20.SidecarPath = Join-Path $FixtureRoot 'OSPlus.exe'
    $args20.OutputDirectory = Join-Path $FixtureRoot 'CreatedSharingBundle'
    Copy-Item -LiteralPath $args19.TransportExe -Destination $args20.SidecarPath
    $bad = $args20.Clone()
    $bad.Remove('EmoteOverrides')
    Assert-PartyThrows { & $BuildScript @bad } 'sharing requires emotes' '-SidecarPath requires the complete -EmoteOverrides'
    $built = & $BuildScript @args20 | ConvertFrom-Json
    $manifest = Read-PartyManifest $built.Directory
    $zip = [IO.Compression.ZipFile]::OpenRead($built.Zip)
    try {
        Assert-PartyTest ($manifest.schema -eq 20 -and $zip.Entries.Count -eq 73 -and $null -ne $zip.GetEntry('install-linux.py')) 'schema 20 archive has 64 payloads and nine support files'
        Assert-PartyTest ($manifest.files[-1].baselineSha256 -ceq $script:PartySharedSidecarHash -and $null -ne $zip.GetEntry($script:PartySharedSidecar)) 'sidecar original digest and payload bundled'
        Assert-PartyTest ($manifest.files[-2].sha256 -ceq (Get-PartyHash (Join-Path $repo 'mod/OSPlus/scripts/practice_setup_share.lua'))) 'latest setup sharing script bundled'
    } finally { $zip.Dispose() }
}
