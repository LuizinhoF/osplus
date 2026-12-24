# Loaded by test.ps1 after its shared-fixture helpers. Synthetic files only.
$botRulesStart = $script:PartyTestCount
$botFixture = New-PartySharedFixture 'bot-rules'
$botLayout = Get-PartyLayout $botFixture.Game
$botReviewedExeHash = $script:PartyAssetWarmupGameExeHash
try {
    $script:PartyAssetWarmupGameExeHash = Get-PartyHash (Join-Path $botFixture.Game 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe')
    foreach ($payload in @($script:PartyCompletionPayload) + @($script:PartyArenaPayload) + @($script:PartyArenaPresentationPayload)) {
        Write-PartyFixture (Join-Path $botFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('schema fourteen fixture ' + $payload))
    }
    Set-PartySharedFixtureManifest $botFixture 14
    Invoke-PartyInstall $botFixture.Game $botFixture.Bundle | Out-Null
    $priorReceipt = Get-PartyHash $botLayout.Receipt
    $priorFiles = @{}
    foreach ($payload in Get-PartyPayloadSet 14) { $priorFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $botLayout $payload) }
    foreach ($payload in $script:PartyBotRulesPayload) {
        Write-PartyFixture (Join-Path $botFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('schema fifteen fixture ' + $payload))
    }
    Set-PartySharedFixtureManifest $botFixture 15
    $order = @(Get-PartyPayloadSet 15)
    Assert-PartyTest ($order.Count -eq 52 -and @(Get-PartyPayloadSet 14).Count -eq 48) 'bot rules add exactly four owned payloads to schema fourteen'
    Assert-PartyTest (@(Compare-Object @(Get-PartyPayloadSet 14) @($order | Select-Object -First 48)).Count -eq 0) 'bot rules preserve all historical paths and ordering'
    Assert-PartyTest (@($order | Where-Object { $_.StartsWith('pak/') }).Count -eq 7) 'bot rules own exactly one new helper pak'
    foreach ($payload in $script:PartyBotRulesPayload) {
        $target = Get-PartyPayloadTarget $botLayout $payload
        Write-PartyFixture $target ([Text.Encoding]::UTF8.GetBytes('unowned bot rule file'))
        $foreignHash = Get-PartyHash $target
        Assert-PartyThrows { Invoke-PartyInstall $botFixture.Game $botFixture.Bundle } "bot rules preserve an unowned collision: $payload" 'unowned Party Practice payload'
        Assert-PartyTest ((Get-PartyHash $target) -ceq $foreignHash -and (Get-PartyHash $botLayout.Receipt) -ceq $priorReceipt) 'bot collision preserves exact unrelated bytes and prior ownership'
        Remove-Item -LiteralPath $target
        Assert-PartyThrows { Invoke-PartyInstall $botFixture.Game $botFixture.Bundle -FailAfter (1 + [Array]::IndexOf($order,$payload)) } "bot upgrade rolls back after new payload write: $payload" 'Injected transaction failure'
        $restored = (Get-PartyHash $botLayout.Receipt) -ceq $priorReceipt
        foreach ($old in $priorFiles.Keys) { $restored = $restored -and ((Get-PartyHash (Get-PartyPayloadTarget $botLayout $old)) -ceq $priorFiles[$old]) }
        foreach ($new in $script:PartyBotRulesPayload) { $restored = $restored -and (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $botLayout $new))) }
        Assert-PartyTest $restored 'failed bot upgrade restores all forty-eight prior payloads and removes new additions'
    }
    Invoke-PartyInstall $botFixture.Game $botFixture.Bundle | Out-Null
    $receipt = Read-PartyReceipt $botLayout -RequirePayloadUnchanged
    Assert-PartyTest ($receipt.schema -eq 15 -and @($receipt.files).Count -eq 52) 'bot installation owns all fifty-two payloads'
    Invoke-PartyInstall $botFixture.Game $botFixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $botLayout -RequirePayloadUnchanged).schema -eq 15) 'bot repeat installation remains verified and idempotent'
    foreach ($payload in $script:PartyBotRulesPayload) {
        $target = Get-PartyPayloadTarget $botLayout $payload
        $bytes = [IO.File]::ReadAllBytes($target)
        [IO.File]::AppendAllText($target,' independent player edit')
        $edited = Get-PartyHash $target
        Assert-PartyThrows { Invoke-PartyInstall $botFixture.Game $botFixture.Bundle } "bot update refuses changed owned payload: $payload" 'Owned file changed'
        Assert-PartyTest ((Get-PartyHash $target) -ceq $edited) 'refused bot update preserves player edits'
        Write-PartyFixture $target $bytes
    }
    Set-PartySharedFixtureManifest $botFixture 14
    Assert-PartyThrows { Invoke-PartyInstall $botFixture.Game $botFixture.Bundle } 'bot downgrade cannot abandon four owned additions' 'Restore the current test'
    Set-PartySharedFixtureManifest $botFixture 15
    $beforeRestore = Get-PartyHash $botLayout.Receipt
    Assert-PartyThrows { Invoke-PartyUninstall $botFixture.Game -FailAfter $order.Count } 'failed bot restore rolls back all removed payloads' 'Injected transaction failure'
    Assert-PartyTest ((Get-PartyHash $botLayout.Receipt) -ceq $beforeRestore -and (Read-PartyReceipt $botLayout -RequirePayloadUnchanged).schema -eq 15) 'failed bot restore leaves the complete verified installation'
    Invoke-PartyUninstall $botFixture.Game | Out-Null
    Assert-PartyTest ((Get-PartyHash $botFixture.Chat) -ceq $botFixture.OriginalChatHash -and (Get-PartyHash $botFixture.Localization) -ceq $botFixture.OriginalLocalizationHash -and (Get-PartyHash $botFixture.Mods) -ceq $botFixture.OriginalModsHash) 'bot uninstall restores original shared scripts and mod enable state'
    foreach ($payload in $script:PartyBotRulesPayload) { Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $botLayout $payload))) "bot uninstall removes unchanged new payload: $payload" }
    $freshIndex = 0
    foreach ($payload in $script:PartyBotRulesPayload) {
        $freshIndex++
        $fresh = New-PartySharedFixture "br-fresh-$freshIndex"
        foreach ($added in @($script:PartyCompletionPayload) + @($script:PartyArenaPayload) + @($script:PartyArenaPresentationPayload) + @($script:PartyBotRulesPayload)) {
            Write-PartyFixture (Join-Path $fresh.Bundle $added) ([Text.Encoding]::UTF8.GetBytes('fresh bot fixture ' + $added))
        }
        Set-PartySharedFixtureManifest $fresh 15
        $freshLayout = Get-PartyLayout $fresh.Game
        Assert-PartyThrows { Invoke-PartyInstall $fresh.Game $fresh.Bundle -FailAfter (5 + [Array]::IndexOf($order,$payload)) } "fresh bot install rolls back after new payload: $payload" 'Injected transaction failure'
        Assert-PartyTest ((Read-PartyReceipt $freshLayout).state -ceq 'restored' -and (Get-PartyHash $fresh.Chat) -ceq $fresh.OriginalChatHash -and (Get-PartyHash $fresh.Localization) -ceq $fresh.OriginalLocalizationHash -and (Get-PartyHash $fresh.Mods) -ceq $fresh.OriginalModsHash) 'fresh bot failure retains originals and reversible retry ownership'
        Invoke-PartyInstall $fresh.Game $fresh.Bundle | Out-Null
        $editedTarget = Get-PartyPayloadTarget $freshLayout $payload
        [IO.File]::AppendAllText($editedTarget,' player edit before uninstall')
        $editedHash = Get-PartyHash $editedTarget
        $uninstalled = Invoke-PartyUninstall $fresh.Game
        Assert-PartyTest ($uninstalled.Preserved.Count -eq 1 -and $uninstalled.Preserved[0] -ceq $editedTarget -and (Get-PartyHash $editedTarget) -ceq $editedHash) "bot uninstall preserves and reports edited payload: $payload"
        Assert-PartyTest ((Get-PartyHash $fresh.Mods) -ceq $fresh.OriginalModsHash) 'bot install retry and uninstall preserve original enable state'
    }
} finally { $script:PartyAssetWarmupGameExeHash = $botReviewedExeHash }
$script:PartyBotRulesInstallAssertions = $script:PartyTestCount - $botRulesStart

function Test-PartyBotRulesBuild($WarmupArgs,$BuildScript) {
    $before = $script:PartyTestCount
    $args14 = $WarmupArgs.Clone()
    $args14.Remove('Create')
    $args14.LocalizationOverride=$true
    $args14.LocalizationBaselinePath=Join-Path $FixtureRoot 'localization-original.lua'
    $args14.LocalizationBaselineSha256=Get-PartyHash $args14.LocalizationBaselinePath
    $args14.CompletionControls=$true;$args14.ArenaMechanics=$true;$args14.ArenaPresentation=$true
    $args14.OutputDirectory=Join-Path $FixtureRoot 'BotPriorPreview'
    $prior=& $BuildScript @args14 | ConvertFrom-Json
    $args15=$args14.Clone();$args15.BotRules=$true
    $args15.BotRulesPakPath=Join-Path $FixtureRoot 'BotInputs/OSPlusDebugPracticeBotRules.pak'
    Write-PartyFixture $args15.BotRulesPakPath ([Text.Encoding]::UTF8.GetBytes('synthetic bot helper pak; never mounted'))
    $args15.OutputDirectory=Join-Path $FixtureRoot 'BotRulesPreview'
    $preview=& $BuildScript @args15 | ConvertFrom-Json
    Assert-PartyTest ($preview.Schema -eq 15 -and @($preview.Files).Count -eq 52 -and @(Compare-Object @(Get-PartyPayloadSet 15) @($preview.Files.path)).Count -eq 0) 'bot builder selects exact fifty-two-file schema'
    $mismatched=@($prior.Files | Where-Object { $old=$_; @($preview.Files | Where-Object { $_.path -ceq $old.path -and $_.sha256 -ceq $old.sha256 }).Count -ne 1 })
    Assert-PartyTest ($prior.Schema -eq 14 -and @($prior.Files).Count -eq 48 -and $mismatched.Count -eq 0) 'optional bot flag preserves all prior builder paths and hashes'
    foreach ($payload in $script:PartyBotRulesPayload) {
        if ($payload.StartsWith('pak/')) { $source=$args15.BotRulesPakPath }
        elseif ($payload -ceq 'mod/Scripts/practice_bot_ui.lua') { $source=Join-Path $repo 'mod/OSPlus/scripts/practice_bot_ui.lua' }
        else { $source=Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12)) }
        $record=@($preview.Files | Where-Object { $_.path -ceq $payload })[0]
        Assert-PartyTest ($record.sha256 -ceq (Get-PartyHash $source)) "bot builder hashes exact input: $payload"
        $bytes=[IO.File]::ReadAllBytes($source)
        try {
            Remove-Item -LiteralPath $source
            Assert-PartyThrows { & $BuildScript @args15 } "bot builder rejects missing input: $payload" 'Required input does not exist'
            Write-PartyFixture $source ([byte[]]@())
            Assert-PartyThrows { & $BuildScript @args15 } "bot builder rejects empty input: $payload" 'Required input is empty'
        } finally { Write-PartyFixture $source $bytes }
    }
    $bad=$args15.Clone();$bad.Remove('ArenaPresentation')
    Assert-PartyThrows { & $BuildScript @bad } 'bot builder requires the complete arena presentation payload' 'requires the complete -ArenaPresentation'
    $bad=$args15.Clone();$bad.Remove('BotRules')
    Assert-PartyThrows { & $BuildScript @bad } 'bot pak cannot silently select a schema without its flag' '-BotRulesPakPath requires -BotRules'
    $bad=$args15.Clone();$bad.Remove('BotRulesPakPath')
    Assert-PartyThrows { & $BuildScript @bad } 'bot builder requires an explicit named pak input' 'explicit -BotRulesPakPath'
    Assert-PartyTest (-not (Test-Path -LiteralPath $args15.OutputDirectory)) 'bot previews and refused inputs create no output directory'
    $args15.Create=$true;$args15.OutputDirectory=Join-Path $FixtureRoot 'CreatedBotRulesBundle'
    $built=& $BuildScript @args15 | ConvertFrom-Json
    $manifest=Read-PartyManifest $built.Directory
    Assert-PartyTest ($manifest.schema -eq 15 -and @($manifest.files).Count -eq 52) 'created bot bundle passes strict manifest verification'
    $zip=[IO.Compression.ZipFile]::OpenRead($built.Zip)
    try {
        Assert-PartyTest ($zip.Entries.Count -eq 60) 'bot ZIP contains fifty-two payloads and eight support files'
        foreach ($payload in $script:PartyBotRulesPayload) { Assert-PartyTest ($null -ne $zip.GetEntry($payload)) "bot ZIP contains exact owned path: $payload" }
    } finally { $zip.Dispose() }
    $script:PartyBotRulesBuildAssertions=$script:PartyTestCount-$before
}
