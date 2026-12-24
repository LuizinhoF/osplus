# Loaded by test.ps1: all paths are its fresh isolated synthetic fixture root.
function New-PartySharedFixture([string]$Name) {
    $f = New-PartyFixture $Name
    $layout = Get-PartyLayout $f.Game
    $localization = Get-PartyPayloadTarget $layout $script:PartySharedLocalization
    Write-PartyFixture $localization ([Text.Encoding]::UTF8.GetBytes("-- original localization café`r`nreturn {}"))
    foreach ($payload in Get-PartyPayloadSet 11) {
        Write-PartyFixture (Resolve-PartyChild $f.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('shared-override fixture ' + $payload))
    }
    $f | Add-Member -NotePropertyName Localization -NotePropertyValue $localization
    $f | Add-Member -NotePropertyName OriginalLocalizationHash -NotePropertyValue (Get-PartyHash $localization)
    return $f
}

function Set-PartySharedFixtureManifest($Fixture, [int]$Schema=11) {
    Set-PartyFixtureManifest -Bundle $Fixture.Bundle -Schema $Schema -ChatBaselineSha256 $Fixture.OriginalChatHash -LocalizationBaselineSha256 $Fixture.OriginalLocalizationHash
}

function Test-PartySharedProcessGate($Fixture) {
    function Assert-PartyGameClosed { throw 'synthetic game remains open' }
    Assert-PartyThrows { Invoke-PartyInstall $Fixture.Game $Fixture.Bundle } 'shared override keeps the game-closed preflight' 'synthetic game remains open'
}

$sharedFixture = New-PartySharedFixture 'shared-upgrade'
$sharedLayout = Get-PartyLayout $sharedFixture.Game
$sharedReviewedExeHash = $script:PartyAssetWarmupGameExeHash
try {
    $script:PartyAssetWarmupGameExeHash = Get-PartyHash (Join-Path $sharedFixture.Game 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe')
    Set-PartySharedFixtureManifest $sharedFixture 10
    Invoke-PartyInstall $sharedFixture.Game $sharedFixture.Bundle | Out-Null
    $sharedPriorReceipt = Get-PartyHash $sharedLayout.Receipt
    $sharedPriorFiles = @{}
    foreach ($payload in Get-PartyPayloadSet 10) { $sharedPriorFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $sharedLayout $payload) }
    $sharedOriginalLocalization = [IO.File]::ReadAllBytes($sharedFixture.Localization)
    [IO.File]::AppendAllText((Join-Path $sharedFixture.Bundle $script:PartySharedChat), ' next chat')
    Set-PartySharedFixtureManifest $sharedFixture
    Test-PartySharedProcessGate $sharedFixture
    Assert-PartyTest ((Get-PartyHash $sharedLayout.Receipt) -ceq $sharedPriorReceipt) 'process refusal preserves prior ownership'
    $sharedManifestPath = Join-Path $sharedFixture.Bundle 'bundle-manifest.json'
    $sharedManifest = [IO.File]::ReadAllText($sharedManifestPath) | ConvertFrom-Json
    ($sharedManifest.files | Where-Object { $_.path -ceq $script:PartySharedLocalization }).PSObject.Properties.Remove('baselineSha256')
    Write-PartyFixture $sharedManifestPath ([Text.Encoding]::UTF8.GetBytes(($sharedManifest | ConvertTo-Json -Depth 6)))
    Assert-PartyThrows { Read-PartyManifest $sharedFixture.Bundle } 'localization requires an explicit original-file hash' 'exact original-file hash'
    Set-PartySharedFixtureManifest $sharedFixture
    [IO.File]::AppendAllText($sharedFixture.Localization, ' unreviewed production edit')
    $sharedUnreviewedHash = Get-PartyHash $sharedFixture.Localization
    Assert-PartyThrows { Invoke-PartyInstall $sharedFixture.Game $sharedFixture.Bundle } 'new localization override refuses unreviewed installed bytes' 'unrecognized version'
    Assert-PartyTest ((Get-PartyHash $sharedLayout.Receipt) -ceq $sharedPriorReceipt -and (Get-PartyHash $sharedFixture.Localization) -ceq $sharedUnreviewedHash) 'baseline refusal preserves the prior receipt and production edit'
    Write-PartyFixture $sharedFixture.Localization $sharedOriginalLocalization
    Assert-PartyThrows { Invoke-PartyFixturePlanningEdit $sharedFixture.Localization { Invoke-PartyInstall $sharedFixture.Game $sharedFixture.Bundle } } 'localization planning race refuses both shared writes' 'Shared file changed before transaction planning'
    Assert-PartyTest ((Get-PartyHash $sharedFixture.Chat) -ceq $sharedPriorFiles[$script:PartySharedChat] -and (Get-PartyHash $sharedLayout.Receipt) -ceq $sharedPriorReceipt) 'planning race keeps chat and existing receipt intact'
    Write-PartyFixture $sharedFixture.Localization $sharedOriginalLocalization
    Assert-PartyThrows { Invoke-PartyInstall $sharedFixture.Game $sharedFixture.Bundle -FailAfter 36 } 'shared upgrade rolls back after both overrides were written' 'Injected transaction failure'
    Assert-PartyTest ((Get-PartyHash $sharedLayout.Receipt) -ceq $sharedPriorReceipt -and (Get-PartyHash $sharedFixture.Localization) -ceq $sharedFixture.OriginalLocalizationHash -and @($sharedPriorFiles.Keys | Where-Object { (Get-PartyHash (Get-PartyPayloadTarget $sharedLayout $_)) -cne $sharedPriorFiles[$_] }).Count -eq 0) 'shared rollback restores exact schema-ten payloads plus original localization'
    Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartySharedBackup $sharedLayout $script:PartySharedLocalization))) 'failed shared upgrade does not leave new backup ownership'
    Invoke-PartyInstall $sharedFixture.Game $sharedFixture.Bundle | Out-Null
    $sharedReceipt = Read-PartyReceipt $sharedLayout -RequirePayloadUnchanged
    Assert-PartyTest ($sharedReceipt.schema -eq 11 -and @($sharedReceipt.files).Count -eq 35) 'shared upgrade owns exactly thirty-five payloads'
    Assert-PartyTest ((Get-PartyHash (Get-PartySharedBackup $sharedLayout $script:PartySharedChat)) -ceq $sharedFixture.OriginalChatHash -and (Get-PartyHash (Get-PartySharedBackup $sharedLayout $script:PartySharedLocalization)) -ceq $sharedFixture.OriginalLocalizationHash) 'each shared path retains its own original production backup'
    foreach ($payload in @($script:PartySharedChat, $script:PartySharedLocalization)) {
        [IO.File]::AppendAllText((Join-Path $sharedFixture.Bundle $payload), ' second reviewed revision')
    }
    Set-PartySharedFixtureManifest $sharedFixture
    Invoke-PartyInstall $sharedFixture.Game $sharedFixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $sharedLayout -RequirePayloadUnchanged).schema -eq 11 -and (Get-PartyHash (Get-PartySharedBackup $sharedLayout $script:PartySharedLocalization)) -ceq $sharedFixture.OriginalLocalizationHash) 'repeated shared update keeps the original localization baseline'
    foreach ($payload in @($script:PartySharedChat, $script:PartySharedLocalization)) {
        $editedTarget = Get-PartyPayloadTarget $sharedLayout $payload
        $unchangedBytes = [IO.File]::ReadAllBytes($editedTarget)
        $unchangedReceipt = Get-PartyHash $sharedLayout.Receipt
        [IO.File]::AppendAllText($editedTarget, ' independent player edit')
        $editedHash = Get-PartyHash $editedTarget
        Assert-PartyThrows { Invoke-PartyInstall $sharedFixture.Game $sharedFixture.Bundle } "independently edited shared file refuses update: $payload" 'Owned file changed'
        Assert-PartyTest ((Get-PartyHash $sharedLayout.Receipt) -ceq $unchangedReceipt -and (Get-PartyHash $editedTarget) -ceq $editedHash) "shared edit refusal preserves exact bytes and receipt: $payload"
        Write-PartyFixture $editedTarget $unchangedBytes
    }
    Set-PartySharedFixtureManifest $sharedFixture 10
    Assert-PartyThrows { Invoke-PartyInstall $sharedFixture.Game $sharedFixture.Bundle } 'schema eleven cannot abandon localization ownership by downgrading' 'Restore the current test'
    Set-PartySharedFixtureManifest $sharedFixture
    $sharedInstalledReceipt = Get-PartyHash $sharedLayout.Receipt
    Assert-PartyThrows { Invoke-PartyUninstall $sharedFixture.Game -FailAfter 35 } 'shared restore rolls back after restoring both production files' 'Injected transaction failure'
    Assert-PartyTest ((Get-PartyHash $sharedLayout.Receipt) -ceq $sharedInstalledReceipt -and (Read-PartyReceipt $sharedLayout -RequirePayloadUnchanged).state -ceq 'installed') 'failed shared restore returns all candidate bytes and ownership'
    $sharedBackup = Get-PartySharedBackup $sharedLayout $script:PartySharedLocalization
    Write-PartyFixture $sharedBackup ([byte[]]@(77,88))
    Assert-PartyThrows { Invoke-PartyUninstall $sharedFixture.Game } 'corrupt localization backup prevents all restore writes' 'backup failed verification'
    Write-PartyFixture $sharedBackup $sharedOriginalLocalization
    Invoke-PartyUninstall $sharedFixture.Game | Out-Null
    Assert-PartyTest ((Get-PartyHash $sharedFixture.Chat) -ceq $sharedFixture.OriginalChatHash -and (Get-PartyHash $sharedFixture.Localization) -ceq $sharedFixture.OriginalLocalizationHash) 'shared uninstall restores both original production files'
    foreach ($payload in Get-PartyPayloadSet 11 | Where-Object { -not $script:PartySharedBackups.ContainsKey($_) }) {
        Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $sharedLayout $payload))) "shared uninstall removes only unchanged private payload: $payload"
    }

    # Four first-install backup operations precede the ordered payload writes.
    # Fail immediately after each shared write, not only at the transaction end.
    $sharedPayloadOrder = @(Get-PartyPayloadSet 11)
    foreach ($payload in @($script:PartySharedChat, $script:PartySharedLocalization)) {
        $writeOrdinal = 5 + [Array]::IndexOf($sharedPayloadOrder, $payload)
        $firstWrite = New-PartySharedFixture ('shared-write-' + $writeOrdinal)
        Set-PartySharedFixtureManifest $firstWrite
        Assert-PartyThrows { Invoke-PartyInstall $firstWrite.Game $firstWrite.Bundle -FailAfter $writeOrdinal } "fresh installation rolls back immediately after shared write: $payload" 'Injected transaction failure'
        Assert-PartyTest ((Get-PartyHash $firstWrite.Chat) -ceq $firstWrite.OriginalChatHash -and (Get-PartyHash $firstWrite.Localization) -ceq $firstWrite.OriginalLocalizationHash -and (Read-PartyReceipt (Get-PartyLayout $firstWrite.Game)).state -ceq 'restored') "first shared write rollback preserves both originals and retry ownership: $payload"
    }

    $sharedFresh = New-PartySharedFixture 'shared-fresh'
    $sharedFreshLayout = Get-PartyLayout $sharedFresh.Game
    Set-PartySharedFixtureManifest $sharedFresh
    Assert-PartyThrows { Invoke-PartyInstall $sharedFresh.Game $sharedFresh.Bundle -FailAfter 41 } 'fresh shared install can roll back after all payload and enable-state writes' 'Injected transaction failure'
    Assert-PartyTest ((Read-PartyReceipt $sharedFreshLayout).state -ceq 'restored' -and (Get-PartyHash $sharedFresh.Chat) -ceq $sharedFresh.OriginalChatHash -and (Get-PartyHash $sharedFresh.Localization) -ceq $sharedFresh.OriginalLocalizationHash) 'fresh rollback records retryable metadata for both original shared files'
    Invoke-PartyInstall $sharedFresh.Game $sharedFresh.Bundle | Out-Null
    [IO.File]::AppendAllText($sharedFresh.Localization, ' player edit')
    $sharedEditedReceipt = Get-PartyHash $sharedFreshLayout.Receipt
    Assert-PartyThrows { Invoke-PartyInstall $sharedFresh.Game $sharedFresh.Bundle } 'edited owned localization refuses updates' 'Owned file changed'
    Assert-PartyTest ((Get-PartyHash $sharedFreshLayout.Receipt) -ceq $sharedEditedReceipt) 'edited shared file leaves receipt unchanged'
    Write-PartyFixture $sharedFresh.Localization ([IO.File]::ReadAllBytes((Join-Path $sharedFresh.Bundle $script:PartySharedLocalization)))
    $sharedRestored = Invoke-PartyFixturePlanningEdit $sharedFresh.Localization { Invoke-PartyUninstall $sharedFresh.Game }
    Assert-PartyTest ($sharedRestored.Preserved.Count -eq 1 -and [IO.File]::ReadAllText($sharedFresh.Localization).EndsWith(' concurrent player edit') -and (Get-PartyHash $sharedFresh.Chat) -ceq $sharedFresh.OriginalChatHash) 'restore planning preserves concurrent localization edit while restoring unchanged chat'
    Assert-PartyThrows { Invoke-PartyInstall $sharedFresh.Game $sharedFresh.Bundle } 'reinstall refuses preserved localization edits' 'unrecognized version'
} finally { $script:PartyAssetWarmupGameExeHash = $sharedReviewedExeHash }

function Test-PartySharedOverrideBuild($WarmupArgs, [string]$BuildScript) {
    $sharedBuildArgs = $WarmupArgs.Clone()
    $sharedBuildArgs.LocalizationOverride = $true
    $withoutWarmup = $sharedBuildArgs.Clone(); $withoutWarmup.Remove('AssetWarmup'); $withoutWarmup.Remove('AssetWarmupPakPath')
    Assert-PartyThrows { & $BuildScript @withoutWarmup } 'localization requires the complete preceding payload' '-LocalizationOverride requires'
    Assert-PartyThrows { & $BuildScript @sharedBuildArgs } 'localization build requires preserved baseline bytes' 'Localization packaging requires'
    $baseline = Join-Path $FixtureRoot 'localization-original.lua'
    Write-PartyFixture $baseline ([Text.Encoding]::UTF8.GetBytes("-- localization original café`r`nreturn {}"))
    $sharedBuildArgs.LocalizationBaselinePath = $baseline
    $sharedBuildArgs.LocalizationBaselineSha256 = 'A' * 64
    Assert-PartyThrows { & $BuildScript @sharedBuildArgs } 'localization build rejects a mismatched baseline hash' 'Localization packaging requires'
    $sharedBuildArgs.LocalizationBaselineSha256 = Get-PartyHash $baseline
    $withoutFlag = $sharedBuildArgs.Clone(); $withoutFlag.Remove('LocalizationOverride')
    Assert-PartyThrows { & $BuildScript @withoutFlag } 'baseline arguments alone do not select schema eleven' 'require -LocalizationOverride'
    $preview = & $BuildScript @sharedBuildArgs | ConvertFrom-Json
    Assert-PartyTest ($preview.Schema -eq 11 -and @($preview.Files).Count -eq 35 -and @(Compare-Object @(Get-PartyPayloadSet 11) @($preview.Files.path)).Count -eq 0) 'localization build selects the exact schema-eleven inventory'
    $record = @($preview.Files | Where-Object { $_.path -ceq $script:PartySharedLocalization })[0]
    Assert-PartyTest ($record.baselineSha256 -ceq $sharedBuildArgs.LocalizationBaselineSha256 -and $record.sha256 -ceq (Get-PartyHash (Join-Path $repo 'mod/OSPlus/scripts/localization.lua')) -and @($record.baselineVariants).Count -eq 4) 'localization build records exact source, baseline and encoding-only variants'
    $sharedBuildArgs.Create=$true; $sharedBuildArgs.OutputDirectory=Join-Path $FixtureRoot 'CreatedSharedBundle'
    $created = & $BuildScript @sharedBuildArgs | ConvertFrom-Json
    Assert-PartyTest ((Read-PartyManifest $created.Directory).schema -eq 11) 'created shared bundle passes strict manifest readback'
    $zip=[IO.Compression.ZipFile]::OpenRead($created.Zip)
    try { Assert-PartyTest ($zip.Entries.Count -eq 43 -and $null -ne $zip.GetEntry($script:PartySharedLocalization)) 'shared ZIP has only thirty-five payloads and eight support files' }
    finally { $zip.Dispose() }
}
