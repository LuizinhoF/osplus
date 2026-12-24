# Loaded by test.ps1. All mutations stay inside its newly created fixture root.
$scenarioStart = $script:PartyTestCount
$scenarioFixture = New-PartySharedFixture 'saved-setups'
$scenarioLayout = Get-PartyLayout $scenarioFixture.Game
$scenarioReviewedExeHash = $script:PartyAssetWarmupGameExeHash
$scenarioLocalAppData = $env:LOCALAPPDATA
try {
    $script:PartyAssetWarmupGameExeHash = Get-PartyHash (Join-Path $scenarioFixture.Game 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe')
    $env:LOCALAPPDATA = Join-Path $FixtureRoot 'scenario-profile'
    $profile = Join-Path $env:LOCALAPPDATA 'OSPlus/practice-hotkeys.ini'
    Write-PartyFixture $profile ([Text.Encoding]::UTF8.GetBytes("OSPlusPracticeHotkeys=2`nreset_cooldowns=3:K`nfill_energy=0:`nrespawn_core=0:`nswitch_team=2:F10`nrun_bot_rule=1:F11`nstop_bot_rules=1:F12`n"))
    $profileHash = Get-PartyHash $profile
    foreach ($payload in @(Get-PartyPayloadSet 15 | Where-Object { $_ -cnotin @(Get-PartyPayloadSet 11) })) {
        Write-PartyFixture (Join-Path $scenarioFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('schema fifteen scenario baseline ' + $payload))
    }
    Set-PartySharedFixtureManifest $scenarioFixture 15
    Invoke-PartyInstall $scenarioFixture.Game $scenarioFixture.Bundle | Out-Null
    $priorReceipt = Get-PartyHash $scenarioLayout.Receipt
    $priorFiles = @{}
    foreach ($payload in Get-PartyPayloadSet 15) { $priorFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $scenarioLayout $payload) }
    foreach ($payload in $script:PartyScenarioPayload) {
        Write-PartyFixture (Join-Path $scenarioFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('saved setup fixture ' + $payload))
    }
    Set-PartySharedFixtureManifest $scenarioFixture 16
    $order = @(Get-PartyPayloadSet 16)
    Assert-PartyTest ($order.Count -eq 54 -and @(Get-PartyPayloadSet 15).Count -eq 52) 'saved setups add exactly two scripts to schema fifteen'
    Assert-PartyTest (@(Compare-Object @(Get-PartyPayloadSet 15) @($order | Select-Object -First 52)).Count -eq 0) 'scenario schema preserves every existing path and order'
    Assert-PartyTest (@($order | Where-Object { $_.StartsWith('pak/') }).Count -eq 7) 'scenario payload adds no native runtime library or extra pak'
    $manifestPath = Join-Path $scenarioFixture.Bundle 'bundle-manifest.json'
    foreach ($payload in $script:PartyScenarioPayload) {
        $manifest = [IO.File]::ReadAllText($manifestPath) | ConvertFrom-Json
        $manifest.files = @($manifest.files | Where-Object { $_.path -cne $payload })
        Write-PartyFixture $manifestPath ([Text.Encoding]::UTF8.GetBytes(($manifest | ConvertTo-Json -Depth 6)))
        Assert-PartyThrows { Read-PartyManifest $scenarioFixture.Bundle } "schema sixteen rejects a missing module record: $payload" 'payload count'
        Set-PartySharedFixtureManifest $scenarioFixture 16
        $source = Join-Path $scenarioFixture.Bundle $payload
        $bytes = [IO.File]::ReadAllBytes($source)
        Remove-Item -LiteralPath $source
        Assert-PartyThrows { Invoke-PartyInstall $scenarioFixture.Game $scenarioFixture.Bundle } "schema sixteen rejects absent module bytes: $payload" 'checksum'
        Write-PartyFixture $source $bytes
        Assert-PartyTest ((Get-PartyHash $scenarioLayout.Receipt) -ceq $priorReceipt) 'incomplete scenario input preserves the installed receipt'
        $target = Get-PartyPayloadTarget $scenarioLayout $payload
        Write-PartyFixture $target ([Text.Encoding]::UTF8.GetBytes('unowned scenario module'))
        $foreignHash = Get-PartyHash $target
        Assert-PartyThrows { Invoke-PartyInstall $scenarioFixture.Game $scenarioFixture.Bundle } "scenario module collision is preserved: $payload" 'unowned Party Practice payload'
        Assert-PartyTest ((Get-PartyHash $target) -ceq $foreignHash -and (Get-PartyHash $scenarioLayout.Receipt) -ceq $priorReceipt) 'scenario collision changes no prior ownership'
        Remove-Item -LiteralPath $target
        Assert-PartyThrows { Invoke-PartyInstall $scenarioFixture.Game $scenarioFixture.Bundle -FailAfter (1 + [Array]::IndexOf($order,$payload)) } "scenario upgrade rolls back after new module write: $payload" 'Injected transaction failure'
        $exact = (Get-PartyHash $scenarioLayout.Receipt) -ceq $priorReceipt
        foreach ($old in $priorFiles.Keys) { $exact = $exact -and ((Get-PartyHash (Get-PartyPayloadTarget $scenarioLayout $old)) -ceq $priorFiles[$old]) }
        foreach ($new in $script:PartyScenarioPayload) { $exact = $exact -and (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $scenarioLayout $new))) }
        Assert-PartyTest ($exact -and (Get-PartyHash $profile) -ceq $profileHash) 'failed scenario upgrade restores all fifty-two payloads and keeps the shortcut profile'
    }
    Invoke-PartyInstall $scenarioFixture.Game $scenarioFixture.Bundle | Out-Null
    $receipt = Read-PartyReceipt $scenarioLayout -RequirePayloadUnchanged
    Assert-PartyTest ($receipt.schema -eq 16 -and @($receipt.files).Count -eq 54) 'scenario installation records all fifty-four verified payloads'
    foreach ($old in $priorFiles.Keys) { Assert-PartyTest ((Get-PartyHash (Get-PartyPayloadTarget $scenarioLayout $old)) -ceq $priorFiles[$old]) "schema extension preserves prior payload: $old" }
    Invoke-PartyInstall $scenarioFixture.Game $scenarioFixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $scenarioLayout -RequirePayloadUnchanged).schema -eq 16 -and (Get-PartyHash $profile) -ceq $profileHash) 'repeated scenario installation keeps the original six-action profile byte for byte'
    Set-PartySharedFixtureManifest $scenarioFixture 15
    Assert-PartyThrows { Invoke-PartyInstall $scenarioFixture.Game $scenarioFixture.Bundle } 'scenario downgrade cannot orphan saved-setup modules' 'Restore the current test'
    Set-PartySharedFixtureManifest $scenarioFixture 16
    $beforeRestore = Get-PartyHash $scenarioLayout.Receipt
    Assert-PartyThrows { Invoke-PartyUninstall $scenarioFixture.Game -FailAfter $order.Count } 'scenario uninstall rollback restores removed modules' 'Injected transaction failure'
    Assert-PartyTest ((Get-PartyHash $scenarioLayout.Receipt) -ceq $beforeRestore -and (Read-PartyReceipt $scenarioLayout -RequirePayloadUnchanged).schema -eq 16) 'failed scenario uninstall leaves a complete verified installation'
    Invoke-PartyUninstall $scenarioFixture.Game | Out-Null
    Assert-PartyTest ((Get-PartyHash $scenarioFixture.Chat) -ceq $scenarioFixture.OriginalChatHash -and (Get-PartyHash $scenarioFixture.Localization) -ceq $scenarioFixture.OriginalLocalizationHash -and (Get-PartyHash $scenarioFixture.Mods) -ceq $scenarioFixture.OriginalModsHash -and (Get-PartyHash $profile) -ceq $profileHash) 'scenario uninstall restores originals and never rewrites player shortcuts'
    foreach ($payload in $script:PartyScenarioPayload) { Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $scenarioLayout $payload))) "scenario uninstall removes its unchanged module: $payload" }
} finally {
    $script:PartyAssetWarmupGameExeHash = $scenarioReviewedExeHash
    $env:LOCALAPPDATA = $scenarioLocalAppData
}
$script:PartyScenarioInstallAssertions = $script:PartyTestCount - $scenarioStart

# Keep schema sixteen installed as the baseline: old receipts must not acquire
# the new paths merely because the installer now understands schema seventeen.
$arenaStart = $script:PartyTestCount
$arenaFixture = New-PartySharedFixture 'saved-arena'
$arenaLayout = Get-PartyLayout $arenaFixture.Game
$arenaReviewedExeHash = $script:PartyAssetWarmupGameExeHash
$arenaLocalAppData = $env:LOCALAPPDATA
try {
    $script:PartyAssetWarmupGameExeHash = Get-PartyHash (Join-Path $arenaFixture.Game 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe')
    $env:LOCALAPPDATA = Join-Path $FixtureRoot 'arena-profile'
    $profile = Join-Path $env:LOCALAPPDATA 'OSPlus/practice-hotkeys.ini'
    Write-PartyFixture $profile ([Text.Encoding]::UTF8.GetBytes("OSPlusPracticeHotkeys=2`nreset_cooldowns=3:K`nfill_energy=0:`nrespawn_core=0:`nswitch_team=2:F10`nrun_bot_rule=1:F11`nstop_bot_rules=1:F12`nretry_setup=3:R`n"))
    $profileHash = Get-PartyHash $profile
    foreach ($payload in @(Get-PartyPayloadSet 16 | Where-Object { $_ -cnotin @(Get-PartyPayloadSet 11) })) {
        Write-PartyFixture (Join-Path $arenaFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('schema sixteen arena baseline ' + $payload))
    }
    Set-PartySharedFixtureManifest $arenaFixture 16
    Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle | Out-Null
    $priorReceipt = Get-PartyHash $arenaLayout.Receipt
    $priorFiles = @{}
    foreach ($payload in Get-PartyPayloadSet 16) { $priorFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $arenaLayout $payload) }
    $receipt = Read-PartyReceipt $arenaLayout -RequirePayloadUnchanged
    Assert-PartyTest ($receipt.schema -eq 16 -and @($receipt.files).Count -eq 54) 'schema seventeen installer reads historical fifty-four-file receipt unchanged'
    foreach ($payload in $script:PartySavedArenaPayload) {
        Write-PartyFixture (Join-Path $arenaFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('saved arena fixture ' + $payload))
    }
    Set-PartySharedFixtureManifest $arenaFixture 17
    $order = @(Get-PartyPayloadSet 17)
    Assert-PartyTest ($order.Count -eq 57 -and @(Get-PartyPayloadSet 16).Count -eq 54) 'saved arena state adds exactly three scripts while schema sixteen remains frozen'
    Assert-PartyTest ((@($order | Select-Object -First 54) -join '|') -ceq (@(Get-PartyPayloadSet 16) -join '|')) 'saved arena schema preserves exact prior payload order'
    Assert-PartyTest (@($order | Where-Object { $_.StartsWith('pak/') }).Count -eq 7) 'saved arena payload uses the existing seven paks'
    $manifestPath = Join-Path $arenaFixture.Bundle 'bundle-manifest.json'
    foreach ($payload in $script:PartySavedArenaPayload) {
        $manifest = [IO.File]::ReadAllText($manifestPath) | ConvertFrom-Json
        $manifest.files = @($manifest.files | Where-Object { $_.path -cne $payload })
        Write-PartyFixture $manifestPath ([Text.Encoding]::UTF8.GetBytes(($manifest | ConvertTo-Json -Depth 6)))
        Assert-PartyThrows { Read-PartyManifest $arenaFixture.Bundle } "schema seventeen rejects a missing module record: $payload" 'payload count'
        Set-PartySharedFixtureManifest $arenaFixture 17
        $source = Join-Path $arenaFixture.Bundle $payload
        $bytes = [IO.File]::ReadAllBytes($source)
        Remove-Item -LiteralPath $source
        Assert-PartyThrows { Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle } "schema seventeen rejects absent module bytes: $payload" 'checksum'
        Write-PartyFixture $source $bytes
        Assert-PartyTest ((Get-PartyHash $arenaLayout.Receipt) -ceq $priorReceipt) 'missing arena module leaves the schema sixteen receipt unchanged'
        $target = Get-PartyPayloadTarget $arenaLayout $payload
        Write-PartyFixture $target ([Text.Encoding]::UTF8.GetBytes('unowned arena module'))
        $foreignHash = Get-PartyHash $target
        Assert-PartyThrows { Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle } "arena module collision is preserved: $payload" 'unowned Party Practice payload'
        Assert-PartyTest ((Get-PartyHash $target) -ceq $foreignHash -and (Get-PartyHash $arenaLayout.Receipt) -ceq $priorReceipt) 'arena collision changes no prior ownership'
        Remove-Item -LiteralPath $target
        Assert-PartyThrows { Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle -FailAfter (1 + [Array]::IndexOf($order,$payload)) } "arena upgrade rolls back after new module write: $payload" 'Injected transaction failure'
        $exact = (Get-PartyHash $arenaLayout.Receipt) -ceq $priorReceipt
        foreach ($old in $priorFiles.Keys) { $exact = $exact -and ((Get-PartyHash (Get-PartyPayloadTarget $arenaLayout $old)) -ceq $priorFiles[$old]) }
        foreach ($new in $script:PartySavedArenaPayload) { $exact = $exact -and (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $arenaLayout $new))) }
        Assert-PartyTest ($exact -and (Get-PartyHash $profile) -ceq $profileHash) 'failed arena upgrade restores all fifty-four payloads and the seven-action shortcut profile'
    }
    Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle | Out-Null
    $receipt = Read-PartyReceipt $arenaLayout -RequirePayloadUnchanged
    Assert-PartyTest ($receipt.schema -eq 17 -and @($receipt.files).Count -eq 57) 'saved arena installation records exactly fifty-seven payloads'
    $unchanged = $true
    foreach ($old in $priorFiles.Keys) { $unchanged = $unchanged -and ((Get-PartyHash (Get-PartyPayloadTarget $arenaLayout $old)) -ceq $priorFiles[$old]) }
    Assert-PartyTest $unchanged 'saved arena extension preserves all original fifty-four payload hashes'
    Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $arenaLayout -RequirePayloadUnchanged).schema -eq 17 -and (Get-PartyHash $profile) -ceq $profileHash) 'repeated saved arena installation preserves the shortcut profile'
    Set-PartySharedFixtureManifest $arenaFixture 16
    Assert-PartyThrows { Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle } 'saved arena downgrade cannot orphan its three modules' 'Restore the current test'
    Set-PartySharedFixtureManifest $arenaFixture 17
    $beforeRestore = Get-PartyHash $arenaLayout.Receipt
    Assert-PartyThrows { Invoke-PartyUninstall $arenaFixture.Game -FailAfter $order.Count } 'saved arena uninstall rollback restores removed modules' 'Injected transaction failure'
    Assert-PartyTest ((Get-PartyHash $arenaLayout.Receipt) -ceq $beforeRestore -and (Read-PartyReceipt $arenaLayout -RequirePayloadUnchanged).schema -eq 17) 'failed saved arena uninstall leaves a complete verified installation'
    Invoke-PartyUninstall $arenaFixture.Game | Out-Null
    Assert-PartyTest ((Get-PartyHash $arenaFixture.Chat) -ceq $arenaFixture.OriginalChatHash -and (Get-PartyHash $arenaFixture.Localization) -ceq $arenaFixture.OriginalLocalizationHash -and (Get-PartyHash $arenaFixture.Mods) -ceq $arenaFixture.OriginalModsHash -and (Get-PartyHash $profile) -ceq $profileHash) 'saved arena uninstall restores originals and preserves player shortcuts'
    foreach ($payload in $script:PartySavedArenaPayload) { Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $arenaLayout $payload))) "saved arena uninstall removes its owned module: $payload" }
} finally {
    $script:PartyAssetWarmupGameExeHash = $arenaReviewedExeHash
    $env:LOCALAPPDATA = $arenaLocalAppData
}
$script:PartySavedArenaInstallAssertions = $script:PartyTestCount - $arenaStart

function Test-PartyScenarioBuild($WarmupArgs,$BuildScript) {
    $before = $script:PartyTestCount
    # test.ps1 has copied source into its fixture repository by this point.
    $args15=$WarmupArgs.Clone();$args15.Remove('Create')
    $args15.LocalizationOverride=$true
    $args15.LocalizationBaselinePath=Join-Path $FixtureRoot 'localization-original.lua'
    $args15.LocalizationBaselineSha256=Get-PartyHash $args15.LocalizationBaselinePath
    $args15.CompletionControls=$true;$args15.ArenaMechanics=$true;$args15.ArenaPresentation=$true;$args15.BotRules=$true
    $args15.BotRulesPakPath=Join-Path $FixtureRoot 'BotInputs/OSPlusDebugPracticeBotRules.pak'
    $args15.OutputDirectory=Join-Path $FixtureRoot 'ScenarioPriorPreview'
    $prior=& $BuildScript @args15 | ConvertFrom-Json
    $args16=$args15.Clone();$args16.SavedSetups=$true;$args16.OutputDirectory=Join-Path $FixtureRoot 'ScenarioPreview'
    $preview=& $BuildScript @args16 | ConvertFrom-Json
    Assert-PartyTest ($preview.Schema -eq 16 -and @($preview.Files).Count -eq 54 -and @(Compare-Object @(Get-PartyPayloadSet 16) @($preview.Files.path)).Count -eq 0) 'saved setup builder selects exact schema sixteen inventory'
    $mismatched=@($prior.Files | Where-Object { $old=$_; @($preview.Files | Where-Object { $_.path -ceq $old.path -and $_.sha256 -ceq $old.sha256 }).Count -ne 1 })
    Assert-PartyTest ($prior.Schema -eq 15 -and @($prior.Files).Count -eq 52 -and $mismatched.Count -eq 0) 'SavedSetups flag preserves prior builder payload hashes'
    foreach ($payload in $script:PartyScenarioPayload) {
        $source=Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
        $record=@($preview.Files | Where-Object { $_.path -ceq $payload })[0]
        Assert-PartyTest ($record.sha256 -ceq (Get-PartyHash $source)) "scenario builder hashes exact source: $payload"
        $bytes=[IO.File]::ReadAllBytes($source)
        try {
            Remove-Item -LiteralPath $source
            Assert-PartyThrows { & $BuildScript @args16 } "scenario builder rejects missing module: $payload" 'Required input does not exist'
            Write-PartyFixture $source ([byte[]]@())
            Assert-PartyThrows { & $BuildScript @args16 } "scenario builder rejects empty module: $payload" 'Required input is empty'
        } finally { Write-PartyFixture $source $bytes }
    }
    $bad=$args16.Clone();$bad.Remove('BotRules');$bad.Remove('BotRulesPakPath')
    Assert-PartyThrows { & $BuildScript @bad } 'SavedSetups requires the full BotRules payload' '-SavedSetups requires the complete -BotRules'
    Assert-PartyTest (-not (Test-Path -LiteralPath $args16.OutputDirectory)) 'scenario preview and rejected inputs create no artifact directory'
    Test-PartySavedArenaBuild $args16 $preview $BuildScript
    $args16.Create=$true;$args16.OutputDirectory=Join-Path $FixtureRoot 'CreatedScenarioBundle'
    $built=& $BuildScript @args16 | ConvertFrom-Json
    $manifest=Read-PartyManifest $built.Directory
    Assert-PartyTest ($manifest.schema -eq 16 -and @($manifest.files).Count -eq 54) 'created saved setup bundle passes strict manifest verification'
    $zip=[IO.Compression.ZipFile]::OpenRead($built.Zip)
    try {
        Assert-PartyTest ($zip.Entries.Count -eq 62) 'scenario ZIP contains fifty-four payloads and eight support files'
        foreach ($payload in $script:PartyScenarioPayload) { Assert-PartyTest ($null -ne $zip.GetEntry($payload)) "scenario ZIP contains exact module path: $payload" }
    } finally { $zip.Dispose() }
    $script:PartyScenarioBuildAssertions=$script:PartyTestCount-$before
}

function Test-PartySavedArenaBuild($Args16,$Prior16,$BuildScript) {
    $before = $script:PartyTestCount
    $args17 = $Args16.Clone();$args17.SavedArenaState=$true;$args17.OutputDirectory=Join-Path $FixtureRoot 'SavedArenaPreview'
    $preview = & $BuildScript @args17 | ConvertFrom-Json
    Assert-PartyTest ($preview.Schema -eq 17 -and @($preview.Files).Count -eq 57 -and (@($preview.Files.path) -join '|') -ceq (@(Get-PartyPayloadSet 17) -join '|')) 'saved arena builder selects exact ordered schema seventeen inventory'
    $mismatched = @($Prior16.Files | Where-Object { $old=$_; @($preview.Files | Where-Object { $_.path -ceq $old.path -and $_.sha256 -ceq $old.sha256 }).Count -ne 1 })
    Assert-PartyTest ($Prior16.Schema -eq 16 -and @($Prior16.Files).Count -eq 54 -and $mismatched.Count -eq 0) 'SavedArenaState preserves every schema sixteen builder payload hash'
    foreach ($payload in $script:PartySavedArenaPayload) {
        $source = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
        $record = @($preview.Files | Where-Object { $_.path -ceq $payload })[0]
        Assert-PartyTest ($record.sha256 -ceq (Get-PartyHash $source)) "saved arena builder hashes exact source: $payload"
        $bytes = [IO.File]::ReadAllBytes($source)
        try {
            Remove-Item -LiteralPath $source
            Assert-PartyThrows { & $BuildScript @args17 } "saved arena builder rejects missing module: $payload" 'Required input does not exist'
            Write-PartyFixture $source ([byte[]]@())
            Assert-PartyThrows { & $BuildScript @args17 } "saved arena builder rejects empty module: $payload" 'Required input is empty'
        } finally { Write-PartyFixture $source $bytes }
    }
    $bad=$args17.Clone();$bad.Remove('SavedSetups')
    Assert-PartyThrows { & $BuildScript @bad } 'SavedArenaState requires the complete SavedSetups payload' '-SavedArenaState requires the complete -SavedSetups'
    Assert-PartyTest (-not (Test-Path -LiteralPath $args17.OutputDirectory)) 'saved arena previews and rejected inputs create no artifact directory'
    $args17.Create=$true;$args17.OutputDirectory=Join-Path $FixtureRoot 'CreatedSavedArenaBundle'
    $built = & $BuildScript @args17 | ConvertFrom-Json
    $manifest = Read-PartyManifest $built.Directory
    Assert-PartyTest ($manifest.schema -eq 17 -and @($manifest.files).Count -eq 57) 'created saved arena bundle passes strict manifest verification'
    $zip = [IO.Compression.ZipFile]::OpenRead($built.Zip)
    try {
        Assert-PartyTest ($zip.Entries.Count -eq 65) 'saved arena ZIP contains fifty-seven payloads and eight support files'
        foreach ($payload in $script:PartySavedArenaPayload) { Assert-PartyTest ($null -ne $zip.GetEntry($payload)) "saved arena ZIP contains exact module path: $payload" }
    } finally { $zip.Dispose() }
    $script:PartySavedArenaBuildAssertions = $script:PartyTestCount - $before
    Test-PartyPresetBuild $args17 $preview $BuildScript
}
