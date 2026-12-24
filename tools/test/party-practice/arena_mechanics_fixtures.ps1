# Loaded by test.ps1; synthetic installations only.
$arenaFixture = New-PartySharedFixture 'arena'
$arenaLayout = Get-PartyLayout $arenaFixture.Game
$arenaExeHash = $script:PartyAssetWarmupGameExeHash
try {
    $script:PartyAssetWarmupGameExeHash = Get-PartyHash (Join-Path $arenaFixture.Game 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe')
    foreach ($payload in $script:PartyCompletionPayload) { Write-PartyFixture (Join-Path $arenaFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('completion ' + $payload)) }
    Set-PartySharedFixtureManifest $arenaFixture 12
    Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle | Out-Null
    $priorReceipt = Get-PartyHash $arenaLayout.Receipt
    $priorFiles = @{}
    foreach ($payload in Get-PartyPayloadSet 12) { $priorFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $arenaLayout $payload) }
    foreach ($payload in $script:PartyArenaPayload) { Write-PartyFixture (Join-Path $arenaFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('arena ' + $payload)) }
    Set-PartySharedFixtureManifest $arenaFixture 13
    $order = @(Get-PartyPayloadSet 13)
    foreach ($payload in $script:PartyArenaPayload) {
        $target = Get-PartyPayloadTarget $arenaLayout $payload
        Write-PartyFixture $target ([Text.Encoding]::UTF8.GetBytes('unowned file'))
        $foreignHash = Get-PartyHash $target
        Assert-PartyThrows { Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle } "arena upgrade preserves unowned file: $payload"
        Assert-PartyTest ((Get-PartyHash $target) -ceq $foreignHash -and (Get-PartyHash $arenaLayout.Receipt) -ceq $priorReceipt) 'collision retains prior receipt and unowned bytes'
        Remove-Item -LiteralPath $target
        Assert-PartyThrows { Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle -FailAfter (1 + [Array]::IndexOf($order,$payload)) } "arena upgrade rolls back after new write: $payload" 'Injected transaction failure'
        $restored = (Get-PartyHash $arenaLayout.Receipt) -ceq $priorReceipt
        foreach ($old in $priorFiles.Keys) { $restored = $restored -and ((Get-PartyHash (Get-PartyPayloadTarget $arenaLayout $old)) -ceq $priorFiles[$old]) }
        foreach ($new in $script:PartyArenaPayload) { $restored = $restored -and (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $arenaLayout $new))) }
        Assert-PartyTest $restored 'failed arena upgrade restores every prior byte and removes new modules'
    }
    Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $arenaLayout -RequirePayloadUnchanged).schema -eq 13) 'arena installation owns complete new schema'
    Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $arenaLayout -RequirePayloadUnchanged).schema -eq 13) 'arena repeat installation remains verified'
    Set-PartySharedFixtureManifest $arenaFixture 12
    Assert-PartyThrows { Invoke-PartyInstall $arenaFixture.Game $arenaFixture.Bundle } 'arena downgrade cannot abandon owned modules' 'Restore the current test'
    Set-PartySharedFixtureManifest $arenaFixture 13
    $receipt = Get-PartyHash $arenaLayout.Receipt
    Assert-PartyThrows { Invoke-PartyUninstall $arenaFixture.Game -FailAfter $order.Count } 'arena restore failure rolls back all removals' 'Injected transaction failure'
    Assert-PartyTest ((Get-PartyHash $arenaLayout.Receipt) -ceq $receipt -and (Read-PartyReceipt $arenaLayout -RequirePayloadUnchanged).schema -eq 13) 'failed arena restore retains verified installation'
    Invoke-PartyUninstall $arenaFixture.Game | Out-Null
    Assert-PartyTest ((Get-PartyHash $arenaFixture.Chat) -ceq $arenaFixture.OriginalChatHash -and (Get-PartyHash $arenaFixture.Localization) -ceq $arenaFixture.OriginalLocalizationHash -and (Get-PartyHash $arenaFixture.Mods) -ceq $arenaFixture.OriginalModsHash) 'arena restore preserves original shared files and mod enable state'
    foreach ($payload in $script:PartyArenaPayload) { Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $arenaLayout $payload))) "arena restore removes owned module: $payload" }
} finally { $script:PartyAssetWarmupGameExeHash = $arenaExeHash }

function Test-PartyArenaBuild($CompletionArgs,$BuildScript) {
    $args13 = $CompletionArgs.Clone()
    $args13.Remove('Create'); $args13.OutputDirectory = Join-Path $FixtureRoot 'ArenaPreview'
    $args13.ArenaMechanics = $true
    $preview = & $BuildScript @args13 | ConvertFrom-Json
    Assert-PartyTest ($preview.Schema -eq 13 -and @($preview.Files).Count -eq @(Get-PartyPayloadSet 13).Count) 'arena builder validates exact new inventory'
    $args13.Create = $true; $args13.OutputDirectory = Join-Path $FixtureRoot 'CreatedArenaBundle'
    $built = & $BuildScript @args13 | ConvertFrom-Json
    $manifest = Read-PartyManifest $built.Directory
    Assert-PartyTest ($manifest.schema -eq 13) 'created arena bundle validates exact ownership'
    $zip = [IO.Compression.ZipFile]::OpenRead($built.Zip)
    try { Assert-PartyTest ($zip.Entries.Count -eq @($manifest.files).Count + 8) 'arena ZIP contains only owned payloads and eight support files' }
    finally { $zip.Dispose() }
    Test-PartyArenaPresentationBuild $args13 $BuildScript
    $args13.Remove('CompletionControls')
    Assert-PartyThrows { & $BuildScript @args13 } 'arena builder refuses missing content/control dependencies' 'requires the complete -CompletionControls'
}
