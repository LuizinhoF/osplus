# Loaded by test.ps1. All installations and build-source edits are isolated fixtures.
$arenaPresentationStart = $script:PartyTestCount
$presentationFixture = New-PartySharedFixture 'arena-presentation'
$presentationLayout = Get-PartyLayout $presentationFixture.Game
$presentationExeHash = $script:PartyAssetWarmupGameExeHash
try {
    $script:PartyAssetWarmupGameExeHash = Get-PartyHash (Join-Path $presentationFixture.Game 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe')
    foreach ($payload in @($script:PartyCompletionPayload) + @($script:PartyArenaPayload)) {
        Write-PartyFixture (Join-Path $presentationFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('prior arena ' + $payload))
    }
    Set-PartySharedFixtureManifest $presentationFixture 13
    Invoke-PartyInstall $presentationFixture.Game $presentationFixture.Bundle | Out-Null
    $priorReceipt = Get-PartyHash $presentationLayout.Receipt
    $priorFiles = @{}
    foreach ($payload in Get-PartyPayloadSet 13) { $priorFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $presentationLayout $payload) }
    foreach ($payload in $script:PartyArenaPresentationPayload) {
        Write-PartyFixture (Join-Path $presentationFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('arena presentation ' + $payload))
    }
    Set-PartySharedFixtureManifest $presentationFixture 14
    $order = @(Get-PartyPayloadSet 14)
    Assert-PartyTest ($order.Count -eq 48 -and @(Get-PartyPayloadSet 13).Count -eq 44) 'schema fourteen adds exactly four files without changing schema thirteen'
    Assert-PartyTest (@(Compare-Object @(Get-PartyPayloadSet 13) @($order | Select-Object -First 44)).Count -eq 0) 'schema fourteen preserves every historical path and ordering'
    Assert-PartyTest (@($order | Where-Object { $_.StartsWith('pak/') }).Count -eq 6) 'arena presentation introduces no additional pak or native binary'
    foreach ($payload in $script:PartyArenaPresentationPayload) {
        $target = Get-PartyPayloadTarget $presentationLayout $payload
        Write-PartyFixture $target ([Text.Encoding]::UTF8.GetBytes('unowned module'))
        $foreignHash = Get-PartyHash $target
        Assert-PartyThrows { Invoke-PartyInstall $presentationFixture.Game $presentationFixture.Bundle } "presentation collision is refused: $payload" 'unowned Party Practice payload'
        Assert-PartyTest ((Get-PartyHash $target) -ceq $foreignHash -and (Get-PartyHash $presentationLayout.Receipt) -ceq $priorReceipt) 'collision leaves unrelated bytes and prior ownership unchanged'
        Remove-Item -LiteralPath $target
        Assert-PartyThrows { Invoke-PartyInstall $presentationFixture.Game $presentationFixture.Bundle -FailAfter (1 + [Array]::IndexOf($order,$payload)) } "presentation upgrade rollback after new write: $payload" 'Injected transaction failure'
        $restored = (Get-PartyHash $presentationLayout.Receipt) -ceq $priorReceipt
        foreach ($old in $priorFiles.Keys) { $restored = $restored -and ((Get-PartyHash (Get-PartyPayloadTarget $presentationLayout $old)) -ceq $priorFiles[$old]) }
        foreach ($new in $script:PartyArenaPresentationPayload) { $restored = $restored -and (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $presentationLayout $new))) }
        Assert-PartyTest $restored 'failed presentation upgrade restores all forty-four old payloads and removes all new ones'
    }
    Invoke-PartyInstall $presentationFixture.Game $presentationFixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $presentationLayout -RequirePayloadUnchanged).schema -eq 14) 'schema fourteen upgrade records exact ownership'
    Invoke-PartyInstall $presentationFixture.Game $presentationFixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $presentationLayout -RequirePayloadUnchanged).schema -eq 14) 'schema fourteen repeat install is idempotent'
    foreach ($payload in $script:PartyArenaPresentationPayload) {
        $target = Get-PartyPayloadTarget $presentationLayout $payload
        $bytes = [IO.File]::ReadAllBytes($target)
        [IO.File]::AppendAllText($target,' user edit')
        $editedHash = Get-PartyHash $target
        Assert-PartyThrows { Invoke-PartyInstall $presentationFixture.Game $presentationFixture.Bundle } "edited owned module blocks update: $payload"
        Assert-PartyTest ((Get-PartyHash $target) -ceq $editedHash) 'refused update preserves user edits'
        Write-PartyFixture $target $bytes
    }
    Set-PartySharedFixtureManifest $presentationFixture 13
    Assert-PartyThrows { Invoke-PartyInstall $presentationFixture.Game $presentationFixture.Bundle } 'schema fourteen cannot silently downgrade and abandon modules' 'Restore the current test'
    Set-PartySharedFixtureManifest $presentationFixture 14
    $installedReceipt = Get-PartyHash $presentationLayout.Receipt
    Assert-PartyThrows { Invoke-PartyUninstall $presentationFixture.Game -FailAfter $order.Count } 'failed presentation restore rolls back all payload removals' 'Injected transaction failure'
    Assert-PartyTest ((Get-PartyHash $presentationLayout.Receipt) -ceq $installedReceipt -and (Read-PartyReceipt $presentationLayout -RequirePayloadUnchanged).schema -eq 14) 'failed restore retains the complete verified schema fourteen installation'
    Invoke-PartyUninstall $presentationFixture.Game | Out-Null
    Assert-PartyTest ((Get-PartyHash $presentationFixture.Chat) -ceq $presentationFixture.OriginalChatHash -and (Get-PartyHash $presentationFixture.Localization) -ceq $presentationFixture.OriginalLocalizationHash -and (Get-PartyHash $presentationFixture.Mods) -ceq $presentationFixture.OriginalModsHash) 'presentation restore retains true original shared files and mod state'
    foreach ($payload in $script:PartyArenaPresentationPayload) {
        Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $presentationLayout $payload))) "restore removes exact newly-owned module: $payload"
    }
    $freshIndex = 0
    foreach ($payload in $script:PartyArenaPresentationPayload) {
        $freshIndex++
        $fresh = New-PartySharedFixture "ap-fresh-$freshIndex"
        foreach ($added in @($script:PartyCompletionPayload) + @($script:PartyArenaPayload) + @($script:PartyArenaPresentationPayload)) {
            Write-PartyFixture (Join-Path $fresh.Bundle $added) ([Text.Encoding]::UTF8.GetBytes('fresh presentation ' + $added))
        }
        Set-PartySharedFixtureManifest $fresh 14
        $freshLayout = Get-PartyLayout $fresh.Game
        # Four initial backups precede payloads: mods, Explorer marker, chat, localization.
        Assert-PartyThrows { Invoke-PartyInstall $fresh.Game $fresh.Bundle -FailAfter (5 + [Array]::IndexOf($order,$payload)) } "fresh install rolls back after new write: $payload" 'Injected transaction failure'
        Assert-PartyTest ((Read-PartyReceipt $freshLayout).state -ceq 'restored' -and (Get-PartyHash $fresh.Chat) -ceq $fresh.OriginalChatHash -and (Get-PartyHash $fresh.Localization) -ceq $fresh.OriginalLocalizationHash -and (Get-PartyHash $fresh.Mods) -ceq $fresh.OriginalModsHash) 'fresh presentation failure retains originals and retry ownership'
        foreach ($added in $script:PartyArenaPresentationPayload) { Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $freshLayout $added))) 'fresh rollback removes every new module' }
        Invoke-PartyInstall $fresh.Game $fresh.Bundle | Out-Null
        $editedTarget=Get-PartyPayloadTarget $freshLayout $payload
        [IO.File]::AppendAllText($editedTarget,' player edit')
        $editedHash=Get-PartyHash $editedTarget
        $restored=Invoke-PartyUninstall $fresh.Game
        Assert-PartyTest ($restored.Preserved.Count -eq 1 -and $restored.Preserved[0] -ceq $editedTarget -and (Get-PartyHash $editedTarget) -ceq $editedHash) "uninstall preserves and reports independently edited new module: $payload"
        Assert-PartyTest ((Get-PartyHash $fresh.Mods) -ceq $fresh.OriginalModsHash) 'fresh presentation retry and restore remain reversible'
    }
} finally { $script:PartyAssetWarmupGameExeHash = $presentationExeHash }
$script:PartyArenaPresentationInstallAssertions = $script:PartyTestCount - $arenaPresentationStart

function Test-PartyArenaPresentationBuild($ArenaArgs,$BuildScript) {
    $assertionsBefore = $script:PartyTestCount
    $args14 = $ArenaArgs.Clone();$args14.Remove('Create');$args14.ArenaPresentation=$true
    $args14.OutputDirectory=Join-Path $FixtureRoot 'ArenaPresentationPreview'
    $preview = & $BuildScript @args14 | ConvertFrom-Json
    Assert-PartyTest ($preview.Schema -eq 14 -and @($preview.Files).Count -eq 48 -and @(Compare-Object @(Get-PartyPayloadSet 14) @($preview.Files.path)).Count -eq 0) 'presentation builder selects exact forty-eight-file schema'
    $oldPreviewArgs=$args14.Clone();$oldPreviewArgs.Remove('ArenaPresentation')
    $oldPreview = & $BuildScript @oldPreviewArgs | ConvertFrom-Json
    $mismatched=@($oldPreview.Files | Where-Object { $old=$_; @($preview.Files | Where-Object { $_.path -ceq $old.path -and $_.sha256 -ceq $old.sha256 }).Count -ne 1 })
    Assert-PartyTest ($oldPreview.Schema -eq 13 -and @($oldPreview.Files).Count -eq 44 -and $mismatched.Count -eq 0) 'old schema inventory and payload hashes are unchanged by the optional new flag'
    foreach ($payload in $script:PartyArenaPresentationPayload) {
        $source=Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
        $record=@($preview.Files | Where-Object { $_.path -ceq $payload })[0]
        Assert-PartyTest ($record.sha256 -ceq (Get-PartyHash $source)) "presentation builder hashes exact source: $payload"
        $bytes=[IO.File]::ReadAllBytes($source)
        try {
            Remove-Item -LiteralPath $source
            Assert-PartyThrows { & $BuildScript @args14 } "missing presentation source is rejected: $payload" 'Required input does not exist'
            Write-PartyFixture $source ([byte[]]@())
            Assert-PartyThrows { & $BuildScript @args14 } "empty presentation source is rejected: $payload" 'Required input is empty'
        } finally { Write-PartyFixture $source $bytes }
    }
    $badArgs=$args14.Clone();$badArgs.Remove('ArenaMechanics')
    Assert-PartyThrows { & $BuildScript @badArgs } 'presentation builder requires complete arena mechanics' 'requires the complete -ArenaMechanics'
    Assert-PartyTest (-not (Test-Path -LiteralPath $args14.OutputDirectory)) 'preview and dependency refusals create no output directory'
    $args14.Create=$true;$args14.OutputDirectory=Join-Path $FixtureRoot 'CreatedArenaPresentationBundle'
    $built=& $BuildScript @args14 | ConvertFrom-Json
    $manifest=Read-PartyManifest $built.Directory
    Assert-PartyTest ($manifest.schema -eq 14 -and @($manifest.files).Count -eq 48) 'created presentation bundle passes exact manifest verification'
    $zip=[IO.Compression.ZipFile]::OpenRead($built.Zip)
    try {
        Assert-PartyTest ($zip.Entries.Count -eq 56) 'presentation ZIP contains forty-eight payloads and eight support files'
        foreach ($payload in $script:PartyArenaPresentationPayload) { Assert-PartyTest ($null -ne $zip.GetEntry($payload)) "presentation ZIP contains exact new module: $payload" }
    } finally { $zip.Dispose() }
    $script:PartyArenaPresentationBuildAssertions=$script:PartyTestCount-$assertionsBefore
}
