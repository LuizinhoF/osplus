# Loaded by test.ps1. Both the "game" and the profile are synthetic.
function Test-PartyPresetUpgrade {
    $fixture = New-PartySharedFixture 'presets'
    $layout = Get-PartyLayout $fixture.Game
    $originalHash = $script:PartyAssetWarmupGameExeHash
    $originalData = $env:LOCALAPPDATA
    try {
        $script:PartyAssetWarmupGameExeHash = Get-PartyHash (Join-Path $fixture.Game 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe')
        $env:LOCALAPPDATA = Join-Path $FixtureRoot 'preset-profile'
        $private = @{}
        foreach ($name in @('practice-hotkeys.ini','PartyPractice/Practice1.ospractice','PartyPractice/Practice1.ospractice.bak','PartyPractice/Import.ospractice','PartyPractice/Export.ospractice')) {
            $path = Join-Path $env:LOCALAPPDATA "OSPlus/$name"
            Write-PartyFixture $path ([Text.Encoding]::UTF8.GetBytes("player-owned $name"))
            $private[$path] = Get-PartyHash $path
        }
        $old = @(Get-PartyPayloadSet 17)
        $order = @(Get-PartyPayloadSet 18)
        Assert-PartyTest ($order.Count -eq 59 -and $old.Count -eq 57 -and ($order[0..56] -join '|') -ceq ($old -join '|')) 'presets add two scripts without changing the existing inventory'
        Assert-PartyTest (($order[57..58] -join '|') -ceq 'mod/Scripts/practice_presets.lua|mod/Scripts/practice_preset_ui.lua') 'only the storage and menu scripts enter the bundle'
        Assert-PartyThrows { Get-PartyPayloadTarget $layout 'mod/Scripts/Import.ospractice' } 'player layouts cannot be installer targets' 'Unexpected payload'
        foreach ($payload in $order | Where-Object { $_ -cnotin @(Get-PartyPayloadSet 11) }) {
            Write-PartyFixture (Join-Path $fixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes("synthetic $payload"))
        }
        Set-PartySharedFixtureManifest $fixture 17
        Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
        $prior = Get-PartyHash $layout.Receipt
        Set-PartySharedFixtureManifest $fixture 18
        foreach ($payload in $script:PartyPresetPayload) {
            $source = Join-Path $fixture.Bundle $payload
            $bytes = [IO.File]::ReadAllBytes($source)
            Write-PartyFixture $source ([Text.Encoding]::UTF8.GetBytes('corrupt'))
            Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } "tampered script refused $payload" 'checksum'
            Write-PartyFixture $source $bytes
            $target = Get-PartyPayloadTarget $layout $payload
            Write-PartyFixture $target ([Text.Encoding]::UTF8.GetBytes('user-edited script'))
            $untouched = Get-PartyHash $target
            Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } "collision refused $payload" 'unowned Party Practice payload'
            Assert-PartyTest ((Get-PartyHash $target) -ceq $untouched -and (Get-PartyHash $layout.Receipt) -ceq $prior) 'collision preserves existing script and receipt'
            Remove-Item -LiteralPath $target
            $index = [Array]::IndexOf($order,$payload)+1
            Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter $index } "rollback after writing $payload" 'Injected transaction failure'
            Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $prior -and (Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 17) 'rollback restores all previous files'
            foreach ($new in $script:PartyPresetPayload) {
                Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $new))) "rollback removes only newly owned $new"
            }
        }
        foreach ($pass in 1..2) {
            Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
            $receipt = Read-PartyReceipt $layout -RequirePayloadUnchanged
            Assert-PartyTest ($receipt.schema -eq 18 -and @($receipt.files).Count -eq 59) "schema eighteen install $pass readback"
        }
        Set-PartySharedFixtureManifest $fixture 17
        Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'downgrade cannot orphan preset scripts' 'Restore the current test'
        Assert-PartyThrows { Invoke-PartyUninstall $fixture.Game -FailAfter $order.Count } 'uninstall can roll back both preset scripts' 'Injected transaction failure'
        Assert-PartyTest ((Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 18) 'interrupted uninstall restores a verified installation'
        Invoke-PartyUninstall $fixture.Game | Out-Null
        foreach ($payload in $script:PartyPresetPayload) {
            Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $payload))) "uninstall removes owned $payload"
        }
        foreach ($path in $private.Keys) {
            Assert-PartyTest ((Get-PartyHash $path) -ceq $private[$path]) "profile preserved $path"
        }
    } finally {
        $script:PartyAssetWarmupGameExeHash = $originalHash
        $env:LOCALAPPDATA = $originalData
    }
}
Test-PartyPresetUpgrade

function Test-PartyPresetBuild($Args17,$Prior17,$BuildScript) {
    $args18 = $Args17.Clone()
    $args18.Remove('Create')
    $args18.PracticePresets = $true
    $args18.OutputDirectory = Join-Path $FixtureRoot 'PresetsPreview'
    $bad = $args18.Clone()
    $bad.Remove('SavedArenaState')
    Assert-PartyThrows { & $BuildScript @bad } 'presets require the full scenario inventory' '-PracticePresets requires the complete -SavedArenaState'
    # Use the isolated historical source tree, like the schema 2 catalog fixture.
    $presetUi = Join-Path $repo 'mod/OSPlus/scripts/practice_preset_ui.lua'
    $currentUi = [IO.File]::ReadAllBytes($presetUi)
    Assert-PartyThrows { & $BuildScript @args18 } 'current preset UI cannot omit the sharing bridge' 'requires schema 20'
    Write-PartyFixture $presetUi ([Text.Encoding]::UTF8.GetBytes('-- historical preset UI fixture'))
    $preview = & $BuildScript @args18 | ConvertFrom-Json
    Assert-PartyTest ($preview.Schema -eq 18 -and ($preview.Files.path -join '|') -ceq (@(Get-PartyPayloadSet 18) -join '|')) 'preview selects all schema eighteen files in order'
    Assert-PartyTest (($preview.Files[0..56].sha256 -join '|') -ceq ($Prior17.Files.sha256 -join '|')) 'preset preview preserves previous hashes'
    foreach ($payload in $script:PartyPresetPayload) {
        $source = Join-Path $repo ('mod/OSPlus/scripts/' + $payload.Substring(12))
        $record = @($preview.Files | Where-Object { $_.path -ceq $payload })[0]
        Assert-PartyTest ($record.sha256 -ceq (Get-PartyHash $source)) "preset hash matches $payload"
    }
    Assert-PartyTest (-not (Test-Path -LiteralPath $args18.OutputDirectory)) 'preview did not create a package'
    $args18.Create = $true
    $args18.OutputDirectory = Join-Path $FixtureRoot 'CreatedPresetsBundle'
    $built = & $BuildScript @args18 | ConvertFrom-Json
    $manifest = Read-PartyManifest $built.Directory
    Assert-PartyTest ($manifest.schema -eq 18 -and @($manifest.files).Count -eq 59) 'preset archive manifest verifies'
    $zip = [IO.Compression.ZipFile]::OpenRead($built.Zip)
    try {
        Assert-PartyTest ($zip.Entries.Count -eq 67 -and @($zip.Entries | Where-Object { $_.FullName -like '*.ospractice*' }).Count -eq 0) 'preset ZIP includes 59 files and eight support files without user layouts'
        foreach ($payload in $script:PartyPresetPayload) {
            Assert-PartyTest ($null -ne $zip.GetEntry($payload)) "preset ZIP contains $payload"
        }
    } finally { $zip.Dispose() }
    Test-PartyEmoteBuild $args18 $preview $BuildScript $currentUi
}
