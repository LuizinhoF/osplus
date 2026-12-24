# Dot-sourced only by test.ps1; every write stays in its fresh synthetic root.
$completionFixture = New-PartySharedFixture 'completion'
$completionLayout = Get-PartyLayout $completionFixture.Game
$completionReviewedExeHash = $script:PartyAssetWarmupGameExeHash
try {
    $script:PartyAssetWarmupGameExeHash = Get-PartyHash (Join-Path $completionFixture.Game 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe')
    Set-PartySharedFixtureManifest $completionFixture 11
    Invoke-PartyInstall $completionFixture.Game $completionFixture.Bundle | Out-Null
    $priorReceipt = Get-PartyHash $completionLayout.Receipt
    $priorFiles = @{}
    foreach ($payload in Get-PartyPayloadSet 11) { $priorFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $completionLayout $payload) }
    $backups = @{}
    foreach ($payload in @($script:PartySharedChat,$script:PartySharedLocalization)) { $backups[$payload] = Get-PartyHash (Get-PartySharedBackup $completionLayout $payload) }
    foreach ($payload in $script:PartyCompletionPayload) { Write-PartyFixture (Join-Path $completionFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('completion fixture ' + $payload)) }
    $catalog = Join-Path $completionFixture.Bundle 'mod/Scripts/practice_catalog.lua'
    Write-PartyFixture $catalog ([Text.Encoding]::UTF8.GetBytes('local content = require("game_content_catalog")'))
    Set-PartySharedFixtureManifest $completionFixture 11
    Assert-PartyThrows { Invoke-PartyInstall $completionFixture.Game $completionFixture.Bundle } 'old schema cannot install an expanded catalog missing its dependencies' 'requires schema twelve'
    Assert-PartyTest ((Get-PartyHash $completionLayout.Receipt) -ceq $priorReceipt) 'incomplete-catalog refusal preserves old ownership'
    Set-PartySharedFixtureManifest $completionFixture 12
    Assert-PartyTest (@((Read-PartyManifest $completionFixture.Bundle).files).Count -eq 40) 'schema twelve validates exactly forty payloads'

    $payloadOrder = @(Get-PartyPayloadSet 12)
    foreach ($payload in $script:PartyCompletionPayload) {
        $target = Get-PartyPayloadTarget $completionLayout $payload
        Write-PartyFixture $target ([Text.Encoding]::UTF8.GetBytes('unowned player file'))
        $foreignHash = Get-PartyHash $target
        Assert-PartyThrows { Invoke-PartyInstall $completionFixture.Game $completionFixture.Bundle } "completion upgrade refuses an unowned new target: $payload"
        Assert-PartyTest ((Get-PartyHash $target) -ceq $foreignHash -and (Get-PartyHash $completionLayout.Receipt) -ceq $priorReceipt) "collision preserves player file and prior ownership: $payload"
        Remove-Item -LiteralPath $target
        # Upgrade owns both shared backups already, so ordered payload writes
        # are the first operations. Inject immediately after this exact write.
        $ordinal = 1 + [Array]::IndexOf($payloadOrder, $payload)
        Assert-PartyThrows { Invoke-PartyInstall $completionFixture.Game $completionFixture.Bundle -FailAfter $ordinal } "completion upgrade rolls back after new module write: $payload" 'Injected transaction failure'
        $restored = (Get-PartyHash $completionLayout.Receipt) -ceq $priorReceipt
        foreach ($prior in $priorFiles.Keys) { $restored = $restored -and ((Get-PartyHash (Get-PartyPayloadTarget $completionLayout $prior)) -ceq $priorFiles[$prior]) }
        foreach ($new in $script:PartyCompletionPayload) { $restored = $restored -and (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $completionLayout $new))) }
        foreach ($shared in $backups.Keys) { $restored = $restored -and ((Get-PartyHash (Get-PartySharedBackup $completionLayout $shared)) -ceq $backups[$shared]) }
        Assert-PartyTest $restored "rollback restores all thirty-five old files, both backups and removes new modules: $payload"
    }
    Invoke-PartyInstall $completionFixture.Game $completionFixture.Bundle | Out-Null
    $receipt = Read-PartyReceipt $completionLayout -RequirePayloadUnchanged
    Assert-PartyTest ($receipt.schema -eq 12 -and @($receipt.files).Count -eq 40) 'completion upgrade records all forty owned payloads'
    Invoke-PartyInstall $completionFixture.Game $completionFixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $completionLayout -RequirePayloadUnchanged).schema -eq 12) 'completion repeat install remains verified'
    foreach ($payload in $script:PartyCompletionPayload) {
        $target = Get-PartyPayloadTarget $completionLayout $payload
        $bytes = [IO.File]::ReadAllBytes($target)
        [IO.File]::AppendAllText($target, ' independent player edit')
        $edited = Get-PartyHash $target
        $beforeReceipt = Get-PartyHash $completionLayout.Receipt
        Assert-PartyThrows { Invoke-PartyInstall $completionFixture.Game $completionFixture.Bundle } "completion update rejects edited new module: $payload" 'Owned file changed'
        Assert-PartyTest ((Get-PartyHash $target) -ceq $edited -and (Get-PartyHash $completionLayout.Receipt) -ceq $beforeReceipt) "edited module refusal preserves exact bytes: $payload"
        Write-PartyFixture $target $bytes
    }
    # An archived pre-completion catalog remains valid, but cannot abandon the
    # five already owned files through a downgrade.
    Write-PartyFixture $catalog ([Text.Encoding]::UTF8.GetBytes('historical catalog fixture'))
    Set-PartySharedFixtureManifest $completionFixture 11
    Assert-PartyThrows { Invoke-PartyInstall $completionFixture.Game $completionFixture.Bundle } 'completion cannot downgrade without restoring owned additions' 'Restore the current test'
    Set-PartySharedFixtureManifest $completionFixture 12
    $beforeRestore = Get-PartyHash $completionLayout.Receipt
    Assert-PartyThrows { Invoke-PartyUninstall $completionFixture.Game -FailAfter 40 } 'completion restore rolls back after removing all added modules' 'Injected transaction failure'
    Assert-PartyTest ((Get-PartyHash $completionLayout.Receipt) -ceq $beforeRestore -and (Read-PartyReceipt $completionLayout -RequirePayloadUnchanged).schema -eq 12) 'failed completion restore restores all owned bytes'
    Invoke-PartyUninstall $completionFixture.Game | Out-Null
    foreach ($payload in Get-PartyPayloadSet 12 | Where-Object { -not $script:PartySharedBackups.ContainsKey($_) }) {
        Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $completionLayout $payload))) "completion restore removes unchanged private payload: $payload"
    }
    Assert-PartyTest ((Get-PartyHash $completionFixture.Chat) -ceq $completionFixture.OriginalChatHash -and (Get-PartyHash $completionFixture.Localization) -ceq $completionFixture.OriginalLocalizationHash -and (Get-PartyHash $completionFixture.Mods) -ceq $completionFixture.OriginalModsHash) 'completion restore preserves both original shared files and original enable state'
    Invoke-PartyInstall $completionFixture.Game $completionFixture.Bundle | Out-Null
    $editedTarget = Get-PartyPayloadTarget $completionLayout $script:PartyCompletionPayload[0]
    [IO.File]::AppendAllText($editedTarget, ' player edit before restore')
    $editedHash = Get-PartyHash $editedTarget
    $result = Invoke-PartyUninstall $completionFixture.Game
    Assert-PartyTest ($result.Preserved.Count -eq 1 -and (Get-PartyHash $editedTarget) -ceq $editedHash) 'completion restore preserves an independently edited module'

    $fresh = New-PartySharedFixture 'completion-fresh'
    foreach ($payload in $script:PartyCompletionPayload) { Write-PartyFixture (Join-Path $fresh.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('fresh completion fixture ' + $payload)) }
    Set-PartySharedFixtureManifest $fresh 12
    # Two initial state backups plus two shared-file backups precede payloads.
    Assert-PartyThrows { Invoke-PartyInstall $fresh.Game $fresh.Bundle -FailAfter 44 } 'fresh completion install rolls back after all forty payload writes' 'Injected transaction failure'
    $freshLayout = Get-PartyLayout $fresh.Game
    Assert-PartyTest ((Read-PartyReceipt $freshLayout).state -ceq 'restored' -and (Get-PartyHash $fresh.Chat) -ceq $fresh.OriginalChatHash -and (Get-PartyHash $fresh.Localization) -ceq $fresh.OriginalLocalizationHash) 'fresh completion rollback preserves originals and retry ownership'
    Invoke-PartyInstall $fresh.Game $fresh.Bundle | Out-Null
    Invoke-PartyUninstall $fresh.Game | Out-Null
    Assert-PartyTest ((Get-PartyHash $fresh.Mods) -ceq $fresh.OriginalModsHash) 'fresh completion retry and restore are reversible'
} finally { $script:PartyAssetWarmupGameExeHash = $completionReviewedExeHash }

function Test-PartyCompletionBuild($WarmupArgs, [string]$BuildScript, [string]$CatalogPath) {
    $completionArgs = $WarmupArgs.Clone()
    $completionArgs.LocalizationOverride = $true
    $completionArgs.LocalizationBaselinePath = Join-Path $FixtureRoot 'localization-original.lua'
    $completionArgs.LocalizationBaselineSha256 = Get-PartyHash $completionArgs.LocalizationBaselinePath
    Assert-PartyThrows { & $BuildScript @completionArgs } 'new catalog cannot build an incomplete schema eleven archive' 'requires -CompletionControls'
    $completionArgs.CompletionControls = $true
    $incomplete = $WarmupArgs.Clone(); $incomplete.CompletionControls = $true
    Assert-PartyThrows { & $BuildScript @incomplete } 'completion requires the entire prior payload' '-CompletionControls requires'
    $preview = & $BuildScript @completionArgs | ConvertFrom-Json
    Assert-PartyTest ($preview.Schema -eq 12 -and @($preview.Files).Count -eq 40 -and @(Compare-Object @(Get-PartyPayloadSet 12) @($preview.Files.path)).Count -eq 0) 'completion builder selects exactly forty approved files'
    Assert-PartyTest (@($preview.Files | Where-Object { $_.path.StartsWith('pak/') }).Count -eq 6) 'completion reuses the six existing pak paths'
    foreach ($payload in $script:PartyCompletionPayload) {
        $folder = 'mod/OSPlus/scripts/'
        if ($payload -ceq 'mod/Scripts/local_practice_controls.lua') { $folder = 'mod/OmegaStrikersExplorer/scripts/' }
        $source = Join-Path $repo ($folder + $payload.Substring(12))
        $record = @($preview.Files | Where-Object { $_.path -ceq $payload })[0]
        Assert-PartyTest ($record.sha256 -ceq (Get-PartyHash $source)) "completion builder hashes exact module source: $payload"
        $original = [IO.File]::ReadAllBytes($source)
        try {
            Remove-Item -LiteralPath $source
            Assert-PartyThrows { & $BuildScript @completionArgs } "completion rejects missing module: $payload" 'Required input does not exist'
            Write-PartyFixture $source ([byte[]]@())
            Assert-PartyThrows { & $BuildScript @completionArgs } "completion rejects empty module: $payload" 'Required input is empty'
        } finally { Write-PartyFixture $source $original }
    }
    $dataPath = Join-Path $repo 'mod/OSPlus/scripts/game_content_catalog_data.lua'
    $dataBytes = [IO.File]::ReadAllBytes($dataPath)
    try {
        $data = [IO.File]::ReadAllText($dataPath).Replace($script:PartyAssetWarmupGameExeHash.ToLowerInvariant(), ('a' * 64))
        Write-PartyFixture $dataPath ([Text.Encoding]::UTF8.GetBytes($data))
        Assert-PartyThrows { & $BuildScript @completionArgs } 'completion refuses a catalog from a different game executable' 'Content catalog does not declare'
    } finally { Write-PartyFixture $dataPath $dataBytes }
    $completionArgs.Create = $true; $completionArgs.OutputDirectory = Join-Path $FixtureRoot 'CreatedCompletionBundle'
    $created = & $BuildScript @completionArgs | ConvertFrom-Json
    Assert-PartyTest ((Read-PartyManifest $created.Directory).schema -eq 12) 'created completion bundle passes strict manifest readback'
    $zip = [IO.Compression.ZipFile]::OpenRead($created.Zip)
    try {
        Assert-PartyTest ($zip.Entries.Count -eq 48) 'completion ZIP contains forty payloads and eight support files'
        foreach ($payload in $script:PartyCompletionPayload) { Assert-PartyTest ($null -ne $zip.GetEntry($payload)) "completion archive contains its exact path: $payload" }
    } finally { $zip.Dispose() }
    Test-PartyArenaBuild $completionArgs $BuildScript
}
