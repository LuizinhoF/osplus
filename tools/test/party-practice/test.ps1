[CmdletBinding()]
param([string]$FixtureRoot)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
# A short fixture root also exercises Windows PowerShell 5.1/.NET Framework,
# whose directory APIs retain the legacy path-length limit.
if (-not $FixtureRoot) { $FixtureRoot = Join-Path $repo ('.codex-work/pi' + [guid]::NewGuid().ToString('N').Substring(0,8)) }
$FixtureRoot = [IO.Path]::GetFullPath($FixtureRoot)
if (Test-Path -LiteralPath $FixtureRoot) { throw 'Fixture output must not exist. Tests never clean or reuse a preexisting directory.' }
[IO.Directory]::CreateDirectory($FixtureRoot) | Out-Null
$script:PartyTestCount = 0
# This process exercises only synthetic Game directories created below. Mock
# the process-only preflight so an unrelated live game cannot block file tests;
# production common.ps1 and the player CLI keep the real refusal unchanged.
function Assert-PartyGameClosed { }

function Assert-PartyTest([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw "FAIL: $Message" }
    $script:PartyTestCount++
}
function Assert-PartyThrows([scriptblock]$Block, [string]$Message, [string]$ExpectedFragment) {
    $threw = $false
    try { & $Block | Out-Null } catch {
        if ($ExpectedFragment -and -not $_.Exception.Message.Contains($ExpectedFragment)) {
            throw "FAIL: $Message failed before the expected boundary: $_"
        }
        $threw = $true
    }
    Assert-PartyTest $threw $Message
}
function Write-PartyFixture([string]$Path, [byte[]]$Bytes) {
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path)) | Out-Null
    [IO.File]::WriteAllBytes($Path, $Bytes)
}
function Set-PartyFixtureManifest([string]$Bundle, [int]$Schema=1, [string]$ChatBaselineSha256, [string[]]$ChatBaselineVariants, [string]$LocalizationBaselineSha256) {
    $includeVariants = $PSBoundParameters.ContainsKey('ChatBaselineVariants')
    $records = @(Get-PartyPayloadSet $Schema | ForEach-Object {
        $record = [ordered]@{path=$_;sha256=(Get-PartyHash (Join-Path $Bundle $_))}
        if ($_ -ceq $script:PartySharedChat) {
            $record['baselineSha256']=$ChatBaselineSha256
            if ($includeVariants) { $record['baselineVariants']=@($ChatBaselineVariants) }
        }
        if ($_ -ceq $script:PartySharedLocalization) { $record['baselineSha256']=$LocalizationBaselineSha256 }
        if ($script:PartySharedEmoteBaselines.Contains($_)) { $record['baselineSha256']=$script:PartySharedEmoteBaselines[$_] }
        if ($_ -ceq $script:PartySharedSidecar) { $record['baselineSha256']=$script:PartySharedSidecarHash }
        $record
    })
    $manifest = [ordered]@{schema=$Schema;bundle='OSPlusPartyPractice';buildId='fixture';ue4ssSha256=$script:PartyUE4SSHash;files=$records}
    if ($Schema -ge 10) { $manifest['gameExeSha256'] = $script:PartyAssetWarmupGameExeHash }
    [IO.File]::WriteAllText((Join-Path $Bundle 'bundle-manifest.json'), ($manifest | ConvertTo-Json -Depth 6))
}
function New-PartyFixture([string]$Name, [bool]$Marker=$true) {
    $base = Resolve-PartyChild $FixtureRoot $Name
    $game = Resolve-PartyChild $base 'Game'
    $bundle = Resolve-PartyChild $base 'Bundle'
    foreach ($path in @('OmegaStrikers.exe','OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe',
        'OmegaStrikers/Binaries/Win64/Mods/OSPlus/Scripts/main.lua',
        'OmegaStrikers/Binaries/Win64/Mods/OSPlus/Scripts/chat.lua',
        'OmegaStrikers/Binaries/Win64/Mods/BPModLoaderMod/Scripts/main.lua',
        'OmegaStrikers/Content/Paks/LogicMods/OSPlus.pak')) {
        Write-PartyFixture (Resolve-PartyChild $game $path) ([Text.Encoding]::UTF8.GetBytes('fixture only: ' + $path))
    }
    # Read-only source copy, solely to exercise the real pinned-DLL hash guard.
    $runtimeSource = Join-Path $repo 'ue4ss-bundle/UE4SS.dll'
    [IO.File]::Copy($runtimeSource, (Resolve-PartyChild $game 'OmegaStrikers/Binaries/Win64/UE4SS.dll'))
    $mods = Resolve-PartyChild $game 'OmegaStrikers/Binaries/Win64/Mods/mods.txt'
    $bytes = ConvertTo-PartyTextBytes "; fixture café`r`nOSPlus : 1`r`nBPModLoaderMod : 1`r`n  OmegaStrikersExplorer : 1`r`nOtherMod : 0`r`n" $true
    Write-PartyFixture $mods $bytes
    $markerPath = Resolve-PartyChild $game 'OmegaStrikers/Binaries/Win64/Mods/OmegaStrikersExplorer/enabled.txt'
    if ($Marker) { Write-PartyFixture $markerPath ([byte[]]@(0,255,37,10)) }
    foreach ($payload in $script:PartyPayload) { Write-PartyFixture (Resolve-PartyChild $bundle $payload) ([Text.Encoding]::UTF8.GetBytes('unexecuted fixture payload ' + $payload)) }
    Set-PartyFixtureManifest $bundle
    $chatPath = Resolve-PartyChild $game 'OmegaStrikers/Binaries/Win64/Mods/OSPlus/Scripts/chat.lua'
    return [pscustomobject]@{Game=$game;Bundle=$bundle;Mods=$mods;Marker=$markerPath;Chat=$chatPath;OriginalChatHash=(Get-PartyHash $chatPath);OriginalModsHash=(Get-PartyHash $mods);OriginalMarkerHash=(Get-PartyHash $markerPath);ProductionHash=(Get-PartyHash (Join-Path $game 'OmegaStrikers/Binaries/Win64/Mods/OSPlus/Scripts/main.lua'))}
}
function Add-PartyFixtureUI($Fixture) {
    foreach ($payload in $script:PartyUIPayload) { Write-PartyFixture (Resolve-PartyChild $Fixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('unexecuted UI fixture payload ' + $payload)) }
    [IO.File]::AppendAllText((Join-Path $Fixture.Bundle 'mod/Scripts/main.lua'), ' UI entrypoint fixture')
    Set-PartyFixtureManifest $Fixture.Bundle 2 $Fixture.OriginalChatHash
}
function Add-PartyFixturePresentation($Fixture) {
    foreach ($payload in $script:PartyPresentationPayload) {
        Write-PartyFixture (Resolve-PartyChild $Fixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('unexecuted presentation fixture payload ' + $payload))
    }
    Set-PartyFixtureManifest $Fixture.Bundle 3 $Fixture.OriginalChatHash
}
function Add-PartyFixtureNetwork($Fixture) {
    foreach ($payload in $script:PartyNetworkPayload) {
        Write-PartyFixture (Resolve-PartyChild $Fixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('unexecuted network controls fixture ' + $payload))
    }
    Set-PartyFixtureManifest $Fixture.Bundle 4 $Fixture.OriginalChatHash
}
function Add-PartyFixtureHostPresentation($Fixture) {
    foreach ($payload in $script:PartyHostPresentationPayload) {
        Write-PartyFixture (Resolve-PartyChild $Fixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('unexecuted host presentation fixture ' + $payload))
    }
    Set-PartyFixtureManifest $Fixture.Bundle 5 $Fixture.OriginalChatHash
}
function Add-PartyFixtureQueue($Fixture) {
    foreach ($payload in @(Get-PartyPayloadSet 6 | Where-Object { $_ -cnotin @(Get-PartyPayloadSet 5) })) {
        Write-PartyFixture (Resolve-PartyChild $Fixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('unexecuted queue iteration fixture ' + $payload))
    }
    Set-PartyFixtureManifest $Fixture.Bundle 6 $Fixture.OriginalChatHash
}
function Invoke-PartyFixturePlanningEdit([string]$Target, [scriptblock]$Action) {
    # Simulate a player edit after preflight but before the transaction takes
    # its before-image. This override exists only in this fixture call scope.
    $script:PartyOriginalOperation = (Get-Item Function:\New-PartyOperation).ScriptBlock
    $script:PartyPlanningEditTarget = $Target
    $script:PartyPlanningEditArmed = $true
    function New-PartyOperation([string]$Path, [AllowNull()][byte[]]$Bytes) {
        if ($script:PartyPlanningEditArmed -and $Path -ceq $script:PartyPlanningEditTarget) {
            $script:PartyPlanningEditArmed = $false
            [IO.File]::AppendAllText($Path, ' concurrent player edit')
        }
        & $script:PartyOriginalOperation $Path $Bytes
    }
    & $Action
}

$fixture = New-PartyFixture 'normal'
$installed = Invoke-PartyInstall $fixture.Game $fixture.Bundle
$layout = Get-PartyLayout $fixture.Game
Assert-PartyTest ($installed.Result -eq 'Installed') 'install completes in isolated fixture'
Assert-PartyTest (-not (Test-Path -LiteralPath $fixture.Marker)) 'enabled.txt is removed while test is installed'
$text = (Read-PartyText ([IO.File]::ReadAllBytes($fixture.Mods))).Text
Assert-PartyTest ($text.Contains('  OmegaStrikersExplorer : 0')) 'exact Explorer prefix is preserved while disabled'
Assert-PartyTest (@(Get-PartyModEntries $text 'OSPlusPartyPractice').Count -eq 1) 'exactly one new mod entry'
Assert-PartyTest ((Get-PartyHash (Join-Path $fixture.Game 'OmegaStrikers/Binaries/Win64/Mods/OSPlus/Scripts/main.lua')) -ceq $fixture.ProductionHash) 'production main.lua unchanged'
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
Assert-PartyTest (@(Get-PartyModEntries ((Read-PartyText ([IO.File]::ReadAllBytes($fixture.Mods))).Text) 'OSPlusPartyPractice').Count -eq 1) 'verified repeat install does not duplicate entry'
[IO.File]::AppendAllText((Join-Path $fixture.Bundle 'mod/Scripts/party_practice.lua'), ' new fixture revision')
Set-PartyFixtureManifest $fixture.Bundle
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
Assert-PartyTest ((Get-PartyHash (Join-Path $layout.ModRoot 'Scripts/party_practice.lua')) -ceq (Get-PartyHash (Join-Path $fixture.Bundle 'mod/Scripts/party_practice.lua'))) 'verified own update copies latest input'
Invoke-PartyUninstall $fixture.Game | Out-Null
Assert-PartyTest ((Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash) 'uninstall restores exact original BOM and bytes'
Assert-PartyTest ((Get-PartyHash $fixture.Marker) -ceq $fixture.OriginalMarkerHash) 'uninstall restores binary enable marker bytes'
Assert-PartyTest (-not (Test-Path -LiteralPath $layout.Pak)) 'owned unchanged pak removed'
Assert-PartyTest ((Invoke-PartyUninstall $fixture.Game).Result -eq 'Already restored') 'repeat uninstall is inert'
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
Invoke-PartyUninstall $fixture.Game | Out-Null
Assert-PartyTest ((Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash) 'reinstall and restore remain exact'

$fixture = New-PartyFixture 'update-with-unrelated-edits'
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
[IO.File]::AppendAllText($fixture.Mods, "UnrelatedBeforeUpdate : 1`r`n")
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
Invoke-PartyUninstall $fixture.Game | Out-Null
$text = (Read-PartyText ([IO.File]::ReadAllBytes($fixture.Mods))).Text
Assert-PartyTest ($text.Contains("UnrelatedBeforeUpdate : 1`r`n")) 'verified update does not adopt unrelated edits into whole-file rollback image'
Assert-PartyTest ($text.Contains("  OmegaStrikersExplorer : 1`r`n")) 'updated install still restores exact prior Explorer entry'
Assert-PartyTest (@(Get-PartyModEntries $text 'OSPlusPartyPractice').Count -eq 0) 'updated install removes only its own unchanged entry'

$fixture = New-PartyFixture 'edited'
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$layout = Get-PartyLayout $fixture.Game
$edited = Join-Path $layout.ModRoot 'Scripts/main.lua'
[IO.File]::AppendAllText($edited, ' player edit')
$editedHash = Get-PartyHash $edited
[IO.File]::AppendAllText($fixture.Mods, "UnrelatedNewMod : 1`r`n")
Write-PartyFixture $fixture.Marker ([byte[]]@(5,6,7))
$newMarkerHash = Get-PartyHash $fixture.Marker
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'update rejects changed own payload'
$restored = Invoke-PartyUninstall $fixture.Game
Assert-PartyTest ((Get-PartyHash $edited) -ceq $editedHash) 'uninstall preserves edited owned file'
Assert-PartyTest ((Get-PartyHash $fixture.Marker) -ceq $newMarkerHash) 'uninstall preserves a newly supplied Explorer marker'
$text = (Read-PartyText ([IO.File]::ReadAllBytes($fixture.Mods))).Text
Assert-PartyTest ($text.Contains("UnrelatedNewMod : 1`r`n")) 'uninstall preserves unrelated mods.txt addition'
Assert-PartyTest ($text.Contains("  OmegaStrikersExplorer : 1`r`n")) 'uninstall restores exact managed line around unrelated edits'
Assert-PartyTest (@(Get-PartyModEntries $text 'OSPlusPartyPractice').Count -eq 0) 'uninstall removes unchanged own line around unrelated edits'
Assert-PartyTest ($restored.Preserved.Count -eq 2) 'edited payload and marker are reported'
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'reinstall will not overwrite preserved file'

$fixture = New-PartyFixture 'rollback'
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter 10 } 'injected failure after mods/marker mutation triggers rollback'
$layout = Get-PartyLayout $fixture.Game
Assert-PartyTest ((Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash) 'rollback restores original mod list'
Assert-PartyTest ((Get-PartyHash $fixture.Marker) -ceq $fixture.OriginalMarkerHash) 'rollback restores original marker'
foreach ($payload in $script:PartyPayload) { Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $payload))) "rollback removes only newly installed payload: $payload" }
Assert-PartyTest ((Read-PartyReceipt $layout).state -ceq 'restored') 'fully rolled-back first attempt has verified retry metadata'
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
Invoke-PartyUninstall $fixture.Game | Out-Null
Assert-PartyTest ((Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash) 'retry after rollback still restores original mod-list bytes'

$fixture = New-PartyFixture 'collision' $false
$layout = Get-PartyLayout $fixture.Game
Write-PartyFixture $layout.Pak ([byte[]]@(1,2,3))
$collisionHash = Get-PartyHash $layout.Pak
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'unowned pak collision rejected'
Assert-PartyTest ((Get-PartyHash $layout.Pak) -ceq $collisionHash) 'unowned pak preserved'
Assert-PartyTest ((Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash) 'collision causes no mod-list mutation'
Assert-PartyThrows { Resolve-PartyChild $FixtureRoot '../outside' } 'traversal is rejected'

$fixture = New-PartyFixture 'entry-edits' $false
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$decoded = Read-PartyText ([IO.File]::ReadAllBytes($fixture.Mods))
$decoded.Text = $decoded.Text.Replace('OSPlusPartyPractice : 1','OSPlusPartyPractice : 0').Replace('  OmegaStrikersExplorer : 0','OmegaStrikersExplorer : 0')
[IO.File]::WriteAllBytes($fixture.Mods, (ConvertTo-PartyTextBytes $decoded.Text $decoded.BOM))
$changedListHash = Get-PartyHash $fixture.Mods
$restored = Invoke-PartyUninstall $fixture.Game
Assert-PartyTest ((Get-PartyHash $fixture.Mods) -ceq $changedListHash) 'both player-edited managed entries remain untouched'
Assert-PartyTest ($restored.Preserved.Count -eq 2) 'both edited entries are reported'
Assert-PartyTest (-not (Test-Path -LiteralPath $fixture.Marker)) 'originally absent marker stays absent'

$fixture = New-PartyFixture 'ui-new'
Add-PartyFixtureUI $fixture
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$layout = Get-PartyLayout $fixture.Game
$receipt = Read-PartyReceipt $layout -RequirePayloadUnchanged
Assert-PartyTest ($receipt.schema -eq 2 -and @($receipt.files).Count -eq 10) 'UI install owns exactly ten approved payloads'
Assert-PartyTest ((Get-PartyHash (Join-Path $layout.Restore 'baseline-chat.bin')) -ceq $fixture.OriginalChatHash) 'UI install captures exact original production chat bytes'
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq (Get-PartyHash (Join-Path $fixture.Bundle $script:PartySharedChat))) 'UI install writes the recorded shared chat candidate'
Assert-PartyTest ((Get-PartyHash (Join-Path $layout.ModRoot 'Scripts/main.lua')) -ceq (Get-PartyHash (Join-Path $fixture.Bundle 'mod/Scripts/main.lua'))) 'UI entrypoint is tracked at the existing main.lua destination'
Invoke-PartyUninstall $fixture.Game | Out-Null
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash) 'UI uninstall restores exact original shared chat bytes'
Assert-PartyTest ((Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash) 'UI uninstall restores original mod-list bytes'
Assert-PartyTest ((Get-PartyHash $fixture.Marker) -ceq $fixture.OriginalMarkerHash) 'UI uninstall restores original Explorer marker'
foreach ($payload in @(Get-PartyPayloadSet 2 | Where-Object { $_ -cne $script:PartySharedChat })) {
    Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $payload))) "UI uninstall removes unchanged owned target: $payload"
}
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
Invoke-PartyUninstall $fixture.Game | Out-Null
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash) 'UI reinstall keeps the original shared-file baseline'

$fixture = New-PartyFixture 'ui-upgrade'
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$layout = Get-PartyLayout $fixture.Game
$legacy = Read-PartyReceipt $layout
Add-PartyFixtureUI $fixture
[IO.File]::AppendAllText($fixture.Mods, "UnrelatedBeforeUI : 1`r`n")
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$receipt = Read-PartyReceipt $layout -RequirePayloadUnchanged
Assert-PartyTest ($receipt.schema -eq 2 -and @($receipt.files).Count -eq 10) 'six-file receipt upgrades to exact ten-file UI ownership'
Assert-PartyTest ($receipt.baselineModsHash -ceq $legacy.baselineModsHash -and $receipt.installedModsHash -ceq $legacy.installedModsHash) 'six-to-ten upgrade preserves original mod-list before and after hashes'
Assert-PartyTest ($receipt.baselineMarkerHash -ceq $legacy.baselineMarkerHash -and $receipt.explorerMarkerExisted) 'six-to-ten upgrade preserves original Explorer marker ownership'
Assert-PartyTest ((Get-PartyHash (Join-Path $layout.Restore 'baseline-mods.bin')) -ceq $fixture.OriginalModsHash) 'six-to-ten upgrade never snapshots the already modified mod list as original'
[IO.File]::AppendAllText((Join-Path $fixture.Bundle 'mod/Scripts/practice_ui.lua'), ' UI revision two')
[IO.File]::AppendAllText((Join-Path $fixture.Bundle $script:PartySharedChat), ' shared revision two')
Set-PartyFixtureManifest $fixture.Bundle 2 $fixture.OriginalChatHash
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq (Get-PartyHash (Join-Path $fixture.Bundle $script:PartySharedChat))) 'ten-to-ten update installs the new shared candidate'
Assert-PartyTest ((Get-PartyHash (Join-Path $layout.Restore 'baseline-chat.bin')) -ceq $fixture.OriginalChatHash) 'ten-to-ten update retains the true original chat baseline'
$beforeDowngrade = Get-PartyHash $layout.Receipt
Set-PartyFixtureManifest $fixture.Bundle
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'ten-to-six downgrade requires restore before replacing ownership receipt'
Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $beforeDowngrade) 'refused downgrade preserves the ten-file receipt'
Invoke-PartyUninstall $fixture.Game | Out-Null
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash) 'upgraded UI uninstall restores original production chat rather than an older guard'
Assert-PartyTest ((Get-PartyHash $fixture.Marker) -ceq $fixture.OriginalMarkerHash) 'upgraded UI uninstall restores pre-six-file marker'
$text = (Read-PartyText ([IO.File]::ReadAllBytes($fixture.Mods))).Text
Assert-PartyTest ($text.Contains("UnrelatedBeforeUI : 1`r`n") -and $text.Contains("  OmegaStrikersExplorer : 1`r`n")) 'upgraded UI uninstall preserves unrelated edits and restores the original Explorer line'
Assert-PartyTest (@(Get-PartyModEntries $text 'OSPlusPartyPractice').Count -eq 0) 'upgraded UI uninstall removes only its unchanged enable entry'
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
Assert-PartyTest ((Read-PartyReceipt $layout).schema -eq 1) 'legacy six-file bundle can install after a completed UI restore'
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash) 'legacy install after UI restore leaves production chat unchanged'

$fixture = New-PartyFixture 'ui-edited'
Add-PartyFixtureUI $fixture
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$layout = Get-PartyLayout $fixture.Game
$uiTarget = Get-PartyPayloadTarget $layout 'mod/Scripts/practice_ui.lua'
[IO.File]::AppendAllText($uiTarget, ' player UI edit')
$editedUIHash = Get-PartyHash $uiTarget
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'UI update refuses a changed owned adapter'
[IO.File]::AppendAllText($fixture.Chat, ' player production chat edit')
$editedChatHash = Get-PartyHash $fixture.Chat
$restore = Invoke-PartyUninstall $fixture.Game
Assert-PartyTest ((Get-PartyHash $uiTarget) -ceq $editedUIHash) 'UI uninstall preserves the changed adapter'
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $editedChatHash) 'UI uninstall preserves the changed production chat'
Assert-PartyTest ($restore.Preserved.Count -eq 2) 'UI uninstall reports both changed files'
Assert-PartyTest ((Get-PartyHash (Join-Path $layout.Restore 'baseline-chat.bin')) -ceq $fixture.OriginalChatHash) 'changed shared candidate does not alter the retained original backup'

$fixture = New-PartyFixture 'chat-edited'
Add-PartyFixtureUI $fixture
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$layout = Get-PartyLayout $fixture.Game
[IO.File]::AppendAllText($fixture.Chat, ' player edit')
$beforeRefusal = Get-PartyHash $layout.Receipt
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'shared chat edit alone refuses a UI update'
Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $beforeRefusal) 'shared-file refusal leaves the receipt unchanged'
Invoke-PartyUninstall $fixture.Game | Out-Null
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'UI reinstall refuses the preserved shared file when it differs from the reviewed baseline'

$fixture = New-PartyFixture 'ui-race'
Add-PartyFixtureUI $fixture
$originalChatBytes = [IO.File]::ReadAllBytes($fixture.Chat)
Assert-PartyThrows { Invoke-PartyFixturePlanningEdit $fixture.Chat { Invoke-PartyInstall $fixture.Game $fixture.Bundle } } 'shared chat edit after preflight refuses install before transaction writes'
$layout = Get-PartyLayout $fixture.Game
Assert-PartyTest ([IO.File]::ReadAllText($fixture.Chat).EndsWith(' concurrent player edit') -and -not (Test-Path -LiteralPath $layout.Receipt)) 'install planning preserves concurrent shared chat edit without claiming ownership'
Assert-PartyTest ((Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash) 'shared planning refusal leaves mods.txt untouched'
Write-PartyFixture $fixture.Chat $originalChatBytes
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$restored = Invoke-PartyFixturePlanningEdit $fixture.Chat { Invoke-PartyUninstall $fixture.Game }
Assert-PartyTest ($restored.Preserved.Count -eq 1 -and [IO.File]::ReadAllText($fixture.Chat).EndsWith(' concurrent player edit')) 'uninstall planning preserves and reports a concurrent shared chat edit'
Assert-PartyTest ((Get-PartyHash (Join-Path $layout.Restore 'baseline-chat.bin')) -ceq $fixture.OriginalChatHash) 'concurrent shared-file edits cannot replace original backup'

$fixture = New-PartyFixture 'ui-collision'
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$layout = Get-PartyLayout $fixture.Game
$oldReceiptHash = Get-PartyHash $layout.Receipt
Add-PartyFixtureUI $fixture
foreach ($payload in @('mod/Scripts/practice_ui.lua','mod/Scripts/practice_catalog.lua','pak/OSPlusPracticeUI.pak')) {
    $target = Get-PartyPayloadTarget $layout $payload
    Write-PartyFixture $target ([byte[]]@(19,23,27))
    $collisionHash = Get-PartyHash $target
    Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } "six-to-ten upgrade refuses unowned UI collision: $payload"
    Assert-PartyTest ((Get-PartyHash $target) -ceq $collisionHash -and (Get-PartyHash $layout.Receipt) -ceq $oldReceiptHash) 'collision preserves the existing file and six-file ownership'
    # Remove only the exact synthetic collision created in this iteration.
    Remove-Item -LiteralPath $target
}
[IO.File]::AppendAllText($fixture.Chat, ' different production version')
$differentChatHash = Get-PartyHash $fixture.Chat
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'six-to-ten upgrade refuses a different original production chat'
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $differentChatHash -and (Get-PartyHash $layout.Receipt) -ceq $oldReceiptHash) 'baseline refusal preserves production chat and legacy ownership'

$fixture = New-PartyFixture 'ui-rb-new'
Add-PartyFixtureUI $fixture
# Three backups + ten payloads + marker removal + mods write; fail before receipt.
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter 15 } 'new UI install failure after shared-file and mod-list mutation rolls back'
$layout = Get-PartyLayout $fixture.Game
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash) 'failed first UI install restores production chat'
Assert-PartyTest ((Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash -and (Get-PartyHash $fixture.Marker) -ceq $fixture.OriginalMarkerHash) 'failed first UI install restores original mods and marker'
foreach ($payload in @(Get-PartyPayloadSet 2 | Where-Object { $_ -cne $script:PartySharedChat })) {
    Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $payload))) "failed first UI install removes new payload: $payload"
}
Assert-PartyTest ((Read-PartyReceipt $layout).state -ceq 'restored') 'fully rolled-back first UI install records retryable restored metadata'
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
Invoke-PartyUninstall $fixture.Game | Out-Null
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash) 'UI retry after rollback restores the same original shared file'

$fixture = New-PartyFixture 'ui-rb-upgrade'
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$layout = Get-PartyLayout $fixture.Game
$oldReceiptHash = Get-PartyHash $layout.Receipt
$oldMainHash = Get-PartyHash (Join-Path $layout.ModRoot 'Scripts/main.lua')
Add-PartyFixtureUI $fixture
# One new backup + ten payloads; fail after shared chat before the mod-list write.
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter 11 } 'six-to-ten upgrade failure after shared chat mutation rolls back'
Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $oldReceiptHash -and (Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 1) 'failed UI upgrade retains the exact valid six-file receipt'
Assert-PartyTest ((Get-PartyHash (Join-Path $layout.ModRoot 'Scripts/main.lua')) -ceq $oldMainHash -and (Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash) 'failed UI upgrade restores legacy entrypoint and original production chat'
Assert-PartyTest (-not (Test-Path -LiteralPath $layout.UiPak) -and -not (Test-Path -LiteralPath (Join-Path $layout.Restore 'baseline-chat.bin'))) 'failed UI upgrade removes only its new UI payload and backup'
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$oldReceiptHash = Get-PartyHash $layout.Receipt
$oldChatHash = Get-PartyHash $fixture.Chat
[IO.File]::AppendAllText((Join-Path $fixture.Bundle $script:PartySharedChat), ' next shared revision')
[IO.File]::AppendAllText((Join-Path $fixture.Bundle 'mod/Scripts/practice_ui.lua'), ' next adapter revision')
Set-PartyFixtureManifest $fixture.Bundle 2 $fixture.OriginalChatHash
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter 10 } 'ten-to-ten update failure after shared chat mutation rolls back'
Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $oldReceiptHash -and (Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 2) 'failed UI update restores exact prior ten-file receipt and payloads'
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $oldChatHash -and (Get-PartyHash (Join-Path $layout.Restore 'baseline-chat.bin')) -ceq $fixture.OriginalChatHash) 'failed UI update preserves previous guard and true original backup'
Assert-PartyThrows { Invoke-PartyUninstall $fixture.Game -FailAfter 10 } 'UI uninstall failure after restoring chat rolls back to the installed candidate'
Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $oldReceiptHash -and (Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 2) 'failed UI uninstall restores the installed receipt and all payloads'
Invoke-PartyUninstall $fixture.Game | Out-Null
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash -and (Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash) 'successful restore after failed upgrades still restores original production files'

$fixture = New-PartyFixture 'ui-manifest'
Add-PartyFixtureUI $fixture
$manifestPath = Join-Path $fixture.Bundle 'bundle-manifest.json'
$manifest = Read-PartyManifest $fixture.Bundle
$manifest.files[-1].baselineSha256 = $null
[IO.File]::WriteAllText($manifestPath, ($manifest | ConvertTo-Json -Depth 6))
Assert-PartyThrows { Read-PartyManifest $fixture.Bundle } 'UI manifest requires an exact original shared-file baseline hash'
Set-PartyFixtureManifest $fixture.Bundle 2 $fixture.OriginalChatHash
$manifest = Read-PartyManifest $fixture.Bundle
$manifest.files[-1].path = 'shared/OSPlus/Scripts/main.lua'
[IO.File]::WriteAllText($manifestPath, ($manifest | ConvertTo-Json -Depth 6))
Assert-PartyThrows { Read-PartyManifest $fixture.Bundle } 'UI schema cannot target a different production file'
Set-PartyFixtureManifest $fixture.Bundle 2 $fixture.OriginalChatHash
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$layout = Get-PartyLayout $fixture.Game
[IO.File]::AppendAllText((Join-Path $layout.Restore 'baseline-chat.bin'), ' changed backup')
Assert-PartyThrows { Invoke-PartyUninstall $fixture.Game } 'UI restore refuses a corrupted original shared-file backup'

# Review-equivalent source bytes remain an explicit manifest allowlist. These
# fixtures construct the four encodings independently of the production helper.
$reviewedChat = "-- reviewed caf" + [char]0xE9 + "`nlocal value = 1`nreturn value`n"
$chatVariants = @(
    foreach ($lineEnding in @('LF','CRLF')) {
        $sourceText = $reviewedChat
        if ($lineEnding -ceq 'CRLF') { $sourceText = $sourceText.Replace("`n", "`r`n") }
        foreach ($bom in @($false,$true)) {
            $variantBytes = [Text.UTF8Encoding]::new($false).GetBytes($sourceText)
            if ($bom) { $variantBytes = [byte[]](@(0xEF,0xBB,0xBF) + $variantBytes) }
            [pscustomobject]@{Name=($lineEnding + '-' + $bom);Bytes=$variantBytes;Hash=(Get-PartyBytesHash $variantBytes)}
        }
    }
)
$variantHashes = @($chatVariants | ForEach-Object { $_.Hash })
Assert-PartyTest (@($variantHashes | Select-Object -Unique).Count -eq 4) 'encoding fixtures represent four distinct UTF8 byte forms of the reviewed text'
for ($variantIndex=0; $variantIndex -lt $chatVariants.Count; $variantIndex++) {
    $variant = $chatVariants[$variantIndex]
    $fixture = New-PartyFixture ('chat-encoding-' + $variantIndex)
    Write-PartyFixture $fixture.Chat $variant.Bytes
    $fixture.OriginalChatHash = $variant.Hash
    Add-PartyFixtureUI $fixture
    Set-PartyFixtureManifest $fixture.Bundle 2 $variantHashes[0] -ChatBaselineVariants $variantHashes
    $layout = Get-PartyLayout $fixture.Game
    Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter 15 } "$($variant.Name) first install rolls back after shared-file mutation"
    Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $variant.Hash -and (Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash) "$($variant.Name) rollback preserves exact original chat and mods bytes"
    Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
    $receipt = Read-PartyReceipt $layout -RequirePayloadUnchanged
    $sharedReceipt = @($receipt.files | Where-Object { $_.path -ceq $script:PartySharedChat })[0]
    Assert-PartyTest ($sharedReceipt.baselineSha256 -ceq $variant.Hash -and (Get-PartyHash (Join-Path $layout.Restore 'baseline-chat.bin')) -ceq $variant.Hash) "$($variant.Name) receipt and backup retain the actual original bytes"
    $oldReceiptHash = Get-PartyHash $layout.Receipt
    $oldCandidateHash = Get-PartyHash $fixture.Chat
    [IO.File]::AppendAllText((Join-Path $fixture.Bundle $script:PartySharedChat), ' encoding fixture update')
    $otherPrimary = $variantHashes[($variantIndex+1)%$variantHashes.Count]
    Set-PartyFixtureManifest $fixture.Bundle 2 $otherPrimary -ChatBaselineVariants @($otherPrimary)
    Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } "$($variant.Name) update rejects a manifest that excludes the receipt's actual baseline"
    Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $oldReceiptHash -and (Get-PartyHash $fixture.Chat) -ceq $oldCandidateHash) "$($variant.Name) excluded-baseline refusal leaves installed ownership and bytes unchanged"
    Set-PartyFixtureManifest $fixture.Bundle 2 $otherPrimary -ChatBaselineVariants $variantHashes
    Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter 10 } "$($variant.Name) candidate update rolls back after shared-file write"
    Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $oldReceiptHash -and (Get-PartyHash $fixture.Chat) -ceq $oldCandidateHash -and (Get-PartyHash (Join-Path $layout.Restore 'baseline-chat.bin')) -ceq $variant.Hash) "$($variant.Name) update rollback preserves original backup and previous candidate"
    Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
    $receipt = Read-PartyReceipt $layout -RequirePayloadUnchanged
    $sharedReceipt = @($receipt.files | Where-Object { $_.path -ceq $script:PartySharedChat })[0]
    Assert-PartyTest ($sharedReceipt.baselineSha256 -ceq $variant.Hash -and (Get-PartyHash $fixture.Chat) -ceq (Get-PartyHash (Join-Path $fixture.Bundle $script:PartySharedChat))) "$($variant.Name) upgrade accepts a different primary hash but preserves its true baseline"
    if ($variantIndex -eq 1) {
        $candidateBytes = [IO.File]::ReadAllBytes($fixture.Chat)
        $receiptHash = Get-PartyHash $layout.Receipt
        [IO.File]::AppendAllText($fixture.Chat, ' player edit is not an encoding variant')
        $editedHash = Get-PartyHash $fixture.Chat
        Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'encoding allowlist does not permit changes to an owned installed candidate'
        Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $editedHash -and (Get-PartyHash $layout.Receipt) -ceq $receiptHash) 'owned-candidate edit refusal preserves player bytes and ownership receipt'
        # Restore only this fixture's exact previously installed bytes so its
        # ordinary uninstall can independently prove baseline restoration.
        Write-PartyFixture $fixture.Chat $candidateBytes
    }
    $receiptHash = Get-PartyHash $layout.Receipt
    $candidateHash = Get-PartyHash $fixture.Chat
    Assert-PartyThrows { Invoke-PartyUninstall $fixture.Game -FailAfter 10 } "$($variant.Name) uninstall failure restores the installed candidate"
    Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $receiptHash -and (Get-PartyHash $fixture.Chat) -ceq $candidateHash) "$($variant.Name) failed uninstall preserves prior installed state"
    Invoke-PartyUninstall $fixture.Game | Out-Null
    Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $variant.Hash -and (Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash -and (Get-PartyHash $fixture.Marker) -ceq $fixture.OriginalMarkerHash) "$($variant.Name) uninstall restores exact original chat and other managed files"
}

$fixture = New-PartyFixture 'chat-encoding-unknown'
Write-PartyFixture $fixture.Chat ([Text.UTF8Encoding]::new($false).GetBytes($reviewedChat + '-- unreviewed edit'))
Add-PartyFixtureUI $fixture
Set-PartyFixtureManifest $fixture.Bundle 2 $variantHashes[0] -ChatBaselineVariants $variantHashes
$unknownHash = Get-PartyHash $fixture.Chat
$layout = Get-PartyLayout $fixture.Game
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'reviewed encoding variants do not admit an unknown source edit'
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $unknownHash -and (Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash -and -not (Test-Path -LiteralPath $layout.Receipt)) 'unknown source refusal does not modify files or claim ownership'

$fixture = New-PartyFixture 'chat-encoding-legacy'
Write-PartyFixture $fixture.Chat $chatVariants[3].Bytes
$fixture.OriginalChatHash = $variantHashes[3]
Add-PartyFixtureUI $fixture
Set-PartyFixtureManifest $fixture.Bundle 2 $variantHashes[0]
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'legacy manifest without an allowlist remains exact-hash only'
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $variantHashes[3]) 'legacy manifest cannot silently normalize or adopt alternate source bytes'
Set-PartyFixtureManifest $fixture.Bundle 2 $variantHashes[3]
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
Set-PartyFixtureManifest $fixture.Bundle 2 $variantHashes[0] -ChatBaselineVariants $variantHashes
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
Invoke-PartyUninstall $fixture.Game | Out-Null
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $variantHashes[3]) 'legacy installed receipt upgrades to the explicit allowlist and restores its actual original encoding'

$fixture = New-PartyFixture 'chat-encoding-manifest'
Add-PartyFixtureUI $fixture
$manifestPath = Join-Path $fixture.Bundle 'bundle-manifest.json'
$primary = $fixture.OriginalChatHash
$badVariants = @(
    [pscustomobject]@{Name='null';Value=$null},
    [pscustomobject]@{Name='empty array';Value=@()},
    [pscustomobject]@{Name='scalar hash';Value=$primary},
    [pscustomobject]@{Name='duplicate';Value=@($primary,$primary)},
    [pscustomobject]@{Name='lowercase hash';Value=@($primary,$variantHashes[0].ToLowerInvariant())},
    [pscustomobject]@{Name='malformed hash';Value=@($primary,'not-a-sha256')},
    [pscustomobject]@{Name='missing primary';Value=@($variantHashes[0])},
    [pscustomobject]@{Name='numeric element';Value=@($primary,23)},
    [pscustomobject]@{Name='object element';Value=@($primary,@{sha256=$variantHashes[0]})},
    [pscustomobject]@{Name='nine elements';Value=@($primary,('A'*64),('B'*64),('C'*64),('D'*64),('E'*64),('F'*64),('1'*64),('2'*64))}
)
foreach ($bad in $badVariants) {
    Set-PartyFixtureManifest $fixture.Bundle 2 $primary -ChatBaselineVariants @($primary)
    $manifest = [IO.File]::ReadAllText($manifestPath) | ConvertFrom-Json
    $shared = @($manifest.files | Where-Object { $_.path -ceq $script:PartySharedChat })[0]
    $shared.baselineVariants = $bad.Value
    [IO.File]::WriteAllText($manifestPath, ($manifest | ConvertTo-Json -Depth 6))
    Assert-PartyThrows { Read-PartyManifest $fixture.Bundle } "baseline variant manifest rejects $($bad.Name)"
}
Set-PartyFixtureManifest $fixture.Bundle 2 $primary -ChatBaselineVariants @($primary)
Assert-PartyTest ((Read-PartyManifest $fixture.Bundle).schema -eq 2) 'one explicit original baseline is a valid allowlist'
Set-PartyFixtureManifest $fixture.Bundle 2 $primary -ChatBaselineVariants @($primary,('A'*64),('B'*64),('C'*64),('D'*64),('E'*64),('F'*64),('1'*64))
Assert-PartyTest ((Read-PartyManifest $fixture.Bundle).schema -eq 2) 'eight distinct uppercase hashes including the primary reach the permitted bound'

$fixture = New-PartyFixture 'pres-new'
Add-PartyFixtureUI $fixture
Add-PartyFixturePresentation $fixture
$layout = Get-PartyLayout $fixture.Game
$soloPak = Resolve-PartyChild $fixture.Game 'OmegaStrikers/Content/Paks/LogicMods/OSPlusDebugPracticeEffects.pak'
Write-PartyFixture $soloPak ([Text.Encoding]::UTF8.GetBytes('existing standalone effects fixture'))
$soloPakHash = Get-PartyHash $soloPak
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$receipt = Read-PartyReceipt $layout -RequirePayloadUnchanged
Assert-PartyTest ($receipt.schema -eq 3 -and @($receipt.files).Count -eq 22) 'presentation install owns exactly twenty-two approved payloads'
foreach ($payload in $script:PartyPresentationPayload) {
    Assert-PartyTest ((Get-PartyHash (Get-PartyPayloadTarget $layout $payload)) -ceq (Get-PartyHash (Join-Path $fixture.Bundle $payload))) "presentation payload installs at its exact target: $payload"
}
Invoke-PartyUninstall $fixture.Game | Out-Null
Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash -and (Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash -and (Get-PartyHash $fixture.Marker) -ceq $fixture.OriginalMarkerHash) 'presentation restore preserves the exact original shared chat mods and Explorer marker'
foreach ($payload in $script:PartyPresentationPayload) {
    Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $payload))) "presentation restore removes only the unchanged owned addition: $payload"
}
Assert-PartyTest ((Get-PartyHash $soloPak) -ceq $soloPakHash) 'presentation install and restore preserve the original standalone helper pak'

$fixture = New-PartyFixture 'pres-upgrade'
Add-PartyFixtureUI $fixture
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$layout = Get-PartyLayout $fixture.Game
$uiReceipt = Read-PartyReceipt $layout -RequirePayloadUnchanged
$oldReceiptHash = Get-PartyHash $layout.Receipt
$oldChatHash = Get-PartyHash $fixture.Chat
$baselineHash = Get-PartyHash (Join-Path $layout.Restore 'baseline-chat.bin')
Add-PartyFixturePresentation $fixture
[IO.File]::AppendAllText((Join-Path $fixture.Bundle $script:PartySharedChat), ' presentation candidate revision')
Set-PartyFixtureManifest $fixture.Bundle 3 $fixture.OriginalChatHash
# Fail after every payload, before replacing the ten-file receipt.
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter 22 } 'UI-to-presentation failure after all payload writes rolls back'
Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $oldReceiptHash -and (Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 2 -and (Get-PartyHash $fixture.Chat) -ceq $oldChatHash) 'failed presentation upgrade restores the exact UI receipt and all its payloads'
Assert-PartyTest (@($script:PartyPresentationPayload | Where-Object { Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $_) }).Count -eq 0) 'failed presentation upgrade removes all newly introduced helpers and modules'
[IO.File]::AppendAllText($fixture.Mods, "UnrelatedBeforePresentation : 1`r`n")
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$receipt = Read-PartyReceipt $layout -RequirePayloadUnchanged
Assert-PartyTest ($receipt.schema -eq 3 -and $receipt.baselineModsHash -ceq $uiReceipt.baselineModsHash -and $receipt.installedModsHash -ceq $uiReceipt.installedModsHash -and (Get-PartyHash (Join-Path $layout.Restore 'baseline-chat.bin')) -ceq $baselineHash) 'UI-to-presentation upgrade retains the true original backups and original mod-list post-image'
$installedReceiptHash = Get-PartyHash $layout.Receipt
Set-PartyFixtureManifest $fixture.Bundle 2 $fixture.OriginalChatHash
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'presentation-to-UI downgrade is refused until the larger payload is restored'
Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $installedReceiptHash) 'refused downgrade leaves all presentation ownership recorded'
Assert-PartyThrows { Invoke-PartyUninstall $fixture.Game -FailAfter 22 } 'presentation uninstall failure after payload removal rolls back'
Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $installedReceiptHash -and (Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 3) 'failed presentation restore retains exact installed receipt and all twenty-two payloads'
Invoke-PartyUninstall $fixture.Game | Out-Null
$text = (Read-PartyText ([IO.File]::ReadAllBytes($fixture.Mods))).Text
Assert-PartyTest ($text.Contains("UnrelatedBeforePresentation : 1`r`n") -and $text.Contains("  OmegaStrikersExplorer : 1`r`n") -and (Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash) 'presentation restore preserves unrelated mod-list edits and restores original chat and Explorer state'
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
Assert-PartyTest ((Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 2) 'schema-two UI can install again after presentation restore'
Invoke-PartyUninstall $fixture.Game | Out-Null

$fixture = New-PartyFixture 'pres-collision'
Add-PartyFixtureUI $fixture
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$layout = Get-PartyLayout $fixture.Game
$oldReceiptHash = Get-PartyHash $layout.Receipt
Add-PartyFixturePresentation $fixture
foreach ($payload in @('mod/Scripts/practice_adapter_context.lua','pak/OSPlusPartyPracticeEffects.pak','pak/OSPlusPartyPracticePresentation.pak','pak/OSPlusPartyPracticeEnergy.pak')) {
    $target = Get-PartyPayloadTarget $layout $payload
    Write-PartyFixture $target ([byte[]]@(91,73,62))
    $collisionHash = Get-PartyHash $target
    Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } "presentation upgrade refuses an unowned target: $payload"
    Assert-PartyTest ((Get-PartyHash $target) -ceq $collisionHash -and (Get-PartyHash $layout.Receipt) -ceq $oldReceiptHash) 'presentation collision preserves unowned bytes and original UI ownership'
    Remove-Item -LiteralPath $target
}
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$editedPresentation = Get-PartyPayloadTarget $layout 'pak/OSPlusPartyPracticeEffects.pak'
[IO.File]::AppendAllText($editedPresentation, ' independent player edit')
$editedPresentationHash = Get-PartyHash $editedPresentation
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'presentation update refuses an independently modified helper pak'
$restored = Invoke-PartyUninstall $fixture.Game
Assert-PartyTest ((Get-PartyHash $editedPresentation) -ceq $editedPresentationHash -and $restored.Preserved.Count -eq 1) 'presentation uninstall preserves and reports an independently modified helper pak'

$fixture = New-PartyFixture 'pres-manifest'
Add-PartyFixtureUI $fixture
Add-PartyFixturePresentation $fixture
$manifestPath = Join-Path $fixture.Bundle 'bundle-manifest.json'
$manifest = Read-PartyManifest $fixture.Bundle
$manifest.files[-1].path = 'pak/OSPlusDebugPracticeEnergy.pak'
[IO.File]::WriteAllText($manifestPath, ($manifest | ConvertTo-Json -Depth 6))
Assert-PartyThrows { Read-PartyManifest $fixture.Bundle } 'presentation schema rejects a substituted standalone pak destination'
Assert-PartyThrows { Get-PartyPayloadTarget (Get-PartyLayout $fixture.Game) 'pak/arbitrary.pak' } 'payload target mapping rejects an arbitrary pak'
Set-PartyFixtureManifest $fixture.Bundle 3 $fixture.OriginalChatHash
$manifest = Read-PartyManifest $fixture.Bundle
$manifest.files = @($manifest.files | Select-Object -SkipLast 1)
[IO.File]::WriteAllText($manifestPath, ($manifest | ConvertTo-Json -Depth 6))
Assert-PartyThrows { Read-PartyManifest $fixture.Bundle } 'presentation schema rejects a missing required helper record'

foreach ($priorSchema in @(1,2,3)) {
    $fixture = New-PartyFixture ('net-from-' + $priorSchema)
    if ($priorSchema -ge 2) { Add-PartyFixtureUI $fixture }
    if ($priorSchema -ge 3) { Add-PartyFixturePresentation $fixture }
    Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
    $layout = Get-PartyLayout $fixture.Game
    $priorReceipt = Read-PartyReceipt $layout
    $priorReceiptHash = Get-PartyHash $layout.Receipt
    if ($priorSchema -lt 2) { Add-PartyFixtureUI $fixture }
    if ($priorSchema -lt 3) { Add-PartyFixturePresentation $fixture }
    Add-PartyFixtureNetwork $fixture
    if ($priorSchema -eq 3) {
        Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter 23 } 'schema-four upgrade rolls back after its new network module is copied'
        Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $priorReceiptHash -and (Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 3 -and -not (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $script:PartyNetworkPayload[0]))) 'failed network upgrade preserves schema-three ownership and removes its newly introduced module'
    }
    Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
    $receipt = Read-PartyReceipt $layout -RequirePayloadUnchanged
    Assert-PartyTest ($receipt.schema -eq 4 -and @($receipt.files).Count -eq 23) "schema $priorSchema upgrades to exact twenty-three-file network ownership"
    Assert-PartyTest ($receipt.baselineModsHash -ceq $priorReceipt.baselineModsHash -and (Get-PartyHash (Join-Path $layout.Restore 'baseline-chat.bin')) -ceq $fixture.OriginalChatHash) 'network upgrade retains true original mods and chat bytes'
    Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 4) 'verified network repeat install preserves ownership'
    Set-PartyFixtureManifest $fixture.Bundle 3 $fixture.OriginalChatHash
    Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'network-to-presentation downgrade requires restore'
    Invoke-PartyUninstall $fixture.Game | Out-Null
    Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash -and (Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash -and (Get-PartyHash $fixture.Marker) -ceq $fixture.OriginalMarkerHash) 'network restore retains original chat/mods/Explorer state across all earlier schemas'
    Assert-PartyTest (@(Get-PartyPayloadSet 4 | Where-Object { $_ -cne $script:PartySharedChat -and (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $_)) }).Count -eq 0) 'network restore removes all unchanged isolated payloads'
}
$fixture = New-PartyFixture 'net-new'
Add-PartyFixtureUI $fixture
Add-PartyFixturePresentation $fixture
Add-PartyFixtureNetwork $fixture
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
$layout = Get-PartyLayout $fixture.Game
$networkTarget = Get-PartyPayloadTarget $layout $script:PartyNetworkPayload[0]
[IO.File]::AppendAllText($networkTarget, ' player edit')
$networkEditedHash = Get-PartyHash $networkTarget
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'network update refuses an edited owned module'
$restored = Invoke-PartyUninstall $fixture.Game
Assert-PartyTest ((Get-PartyHash $networkTarget) -ceq $networkEditedHash -and $restored.Preserved.Count -eq 1) 'network uninstall preserves and reports the edited module'
$manifestPath = Join-Path $fixture.Bundle 'bundle-manifest.json'
$manifest = Read-PartyManifest $fixture.Bundle
$manifest.files[-1].path = 'mod/Scripts/unapproved_network.lua'
[IO.File]::WriteAllText($manifestPath, ($manifest | ConvertTo-Json -Depth 6))
Assert-PartyThrows { Read-PartyManifest $fixture.Bundle } 'schema four rejects substituted network module paths'
Set-PartyFixtureManifest $fixture.Bundle 4 $fixture.OriginalChatHash
Remove-Item -LiteralPath (Join-Path $fixture.Bundle $script:PartyNetworkPayload[0])
Assert-PartyThrows { Read-PartyManifest $fixture.Bundle } 'schema four refuses a missing required network module'

foreach ($upgrade in @($false, $true)) {
    $fixture = New-PartyFixture $(if ($upgrade) { 'host-upgrade' } else { 'host-new' })
    Add-PartyFixtureUI $fixture
    Add-PartyFixturePresentation $fixture
    Add-PartyFixtureNetwork $fixture
    $layout = Get-PartyLayout $fixture.Game
    if ($upgrade) {
        Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
        $priorReceipt = Read-PartyReceipt $layout
        $priorReceiptHash = Get-PartyHash $layout.Receipt
    }
    Add-PartyFixtureHostPresentation $fixture
    $hostTarget = Get-PartyPayloadTarget $layout $script:PartyHostPresentationPayload[0]
    if ($upgrade) {
        Write-PartyFixture $hostTarget ([byte[]]@(41,42,43))
        $unownedHash = Get-PartyHash $hostTarget
        Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'host presentation upgrade refuses an existing unowned destination'
        Assert-PartyTest ((Get-PartyHash $hostTarget) -ceq $unownedHash -and (Get-PartyHash $layout.Receipt) -ceq $priorReceiptHash) 'host presentation collision leaves bytes and schema-four receipt intact'
        Remove-Item -LiteralPath $hostTarget
        Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter 24 } 'schema-five rollback is exercised after copying the newly introduced host module'
        Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $priorReceiptHash -and (Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 4 -and -not (Test-Path -LiteralPath $hostTarget)) 'failed host presentation upgrade restores all prior payloads and removes only the new module'
    }
    Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
    $receipt = Read-PartyReceipt $layout -RequirePayloadUnchanged
    Assert-PartyTest ($receipt.schema -eq 5 -and @($receipt.files).Count -eq 24 -and @($receipt.files | Where-Object { $_.path.StartsWith('pak/') }).Count -eq 5) 'host presentation installs exactly twenty-four payloads using the same five paks'
    Assert-PartyTest ((Get-PartyHash $hostTarget) -ceq (Get-PartyHash (Join-Path $fixture.Bundle $script:PartyHostPresentationPayload[0])) -and (Get-PartyHash (Join-Path $layout.Restore 'baseline-chat.bin')) -ceq $fixture.OriginalChatHash) 'host module is owned without replacing the original shared-chat backup'
    if ($upgrade) { Assert-PartyTest ($receipt.baselineModsHash -ceq $priorReceipt.baselineModsHash) 'schema-five upgrade preserves the original pre-test mods baseline' }
    Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 5) 'verified schema-five repeat install retains exact ownership'
    Set-PartyFixtureManifest $fixture.Bundle 4 $fixture.OriginalChatHash
    Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'schema-five downgrade requires restoration first'
    Invoke-PartyUninstall $fixture.Game | Out-Null
    Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash -and (Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash -and (Get-PartyHash $fixture.Marker) -ceq $fixture.OriginalMarkerHash) 'schema-five restoration preserves original chat/mods/Explorer bytes'
    Assert-PartyTest (@(Get-PartyPayloadSet 5 | Where-Object { $_ -cne $script:PartySharedChat -and (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $_)) }).Count -eq 0) 'schema-five restoration removes every unchanged owned payload'
    Assert-PartyTest ((Invoke-PartyUninstall $fixture.Game).Result -ceq 'Already restored') 'repeated schema-five restoration is inert'
}
Set-PartyFixtureManifest $fixture.Bundle 5 $fixture.OriginalChatHash
Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
[IO.File]::AppendAllText($hostTarget, ' independent edit')
$hostEditedHash = Get-PartyHash $hostTarget
Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'host presentation update refuses an edited owned module'
$restored = Invoke-PartyUninstall $fixture.Game
Assert-PartyTest ((Get-PartyHash $hostTarget) -ceq $hostEditedHash -and $restored.Preserved.Count -eq 1) 'host presentation uninstall preserves and reports the edited module'
$manifestPath = Join-Path $fixture.Bundle 'bundle-manifest.json'
$manifest = Read-PartyManifest $fixture.Bundle
$manifest.files[-1].path = 'mod/Scripts/unapproved_host_effects.lua'
[IO.File]::WriteAllText($manifestPath, ($manifest | ConvertTo-Json -Depth 6))
Assert-PartyThrows { Read-PartyManifest $fixture.Bundle } 'schema five refuses a substituted host presentation path'
Set-PartyFixtureManifest $fixture.Bundle 5 $fixture.OriginalChatHash
Remove-Item -LiteralPath (Join-Path $fixture.Bundle $script:PartyHostPresentationPayload[0])
Assert-PartyThrows { Read-PartyManifest $fixture.Bundle } 'schema five refuses a missing host presentation module'

$queuePayloads = @('mod/Scripts/party_practice_queue.lua', 'mod/Scripts/local_practice_ready_audio.lua')
Assert-PartyTest (@(Compare-Object $queuePayloads @(Get-PartyPayloadSet 6 | Where-Object { $_ -cnotin @(Get-PartyPayloadSet 5) })).Count -eq 0) 'schema six introduces exactly the queue and ready-audio Lua modules'
foreach ($upgrade in @($false, $true)) {
    $fixture = New-PartyFixture $(if ($upgrade) { 'queue-upgrade' } else { 'queue-new' })
    Add-PartyFixtureUI $fixture
    Add-PartyFixturePresentation $fixture
    Add-PartyFixtureNetwork $fixture
    Add-PartyFixtureHostPresentation $fixture
    $layout = Get-PartyLayout $fixture.Game
    $productionPak = Join-Path $fixture.Game 'OmegaStrikers/Content/Paks/LogicMods/OSPlus.pak'
    $productionPakHash = Get-PartyHash $productionPak
    if ($upgrade) {
        Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
        $priorReceiptHash = Get-PartyHash $layout.Receipt
        $priorModsHash = Get-PartyHash $fixture.Mods
        $priorFiles = @{}
        foreach ($payload in Get-PartyPayloadSet 5) { $priorFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $layout $payload) }
    }
    Add-PartyFixtureQueue $fixture
    if ($upgrade) {
        foreach ($payload in $queuePayloads) {
            $target = Get-PartyPayloadTarget $layout $payload
            Write-PartyFixture $target ([byte[]]@(61,62,63))
            $collisionHash = Get-PartyHash $target
            Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } "queue upgrade refuses an unowned new module: $payload"
            Assert-PartyTest ((Get-PartyHash $target) -ceq $collisionHash -and (Get-PartyHash $layout.Receipt) -ceq $priorReceiptHash -and (Get-PartyHash $fixture.Chat) -ceq $priorFiles[$script:PartySharedChat]) 'queue collision preserves player bytes, shared chat and schema-five ownership'
            Remove-Item -LiteralPath $target
        }
        # Upgrades already own the backup files. Operations 25 and 26 copy the
        # new modules; fail after both have actually been written.
        Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter 26 } 'schema-six upgrade failure after the new event modules triggers rollback' 'Injected transaction failure for fixture test.'
        Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $priorReceiptHash -and (Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 5 -and (Get-PartyHash $fixture.Mods) -ceq $priorModsHash) 'failed queue upgrade restores exact schema-five receipt and mod list'
        Assert-PartyTest (@($priorFiles.Keys | Where-Object { (Get-PartyHash (Get-PartyPayloadTarget $layout $_)) -cne $priorFiles[$_] }).Count -eq 0) 'failed queue upgrade preserves every prior script, pak and shared-chat payload'
        foreach ($payload in $queuePayloads) { Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $payload))) "failed queue upgrade removes its new module: $payload" }
    }
    Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
    $receipt = Read-PartyReceipt $layout -RequirePayloadUnchanged
    Assert-PartyTest ($receipt.schema -eq 6 -and @($receipt.files).Count -eq 26 -and @($receipt.files | Where-Object { $_.path.StartsWith('pak/') }).Count -eq 5) 'queue iteration installs exactly twenty-six owned payloads using five paks'
    foreach ($payload in $queuePayloads) { Assert-PartyTest ((Get-PartyHash (Get-PartyPayloadTarget $layout $payload)) -ceq (Get-PartyHash (Join-Path $fixture.Bundle $payload))) "queue installation writes the expected module: $payload" }
    if ($upgrade) { Assert-PartyTest (@($priorFiles.Keys | Where-Object { (Get-PartyHash (Get-PartyPayloadTarget $layout $_)) -cne $priorFiles[$_] }).Count -eq 0) 'successful schema-five-to-six upgrade leaves every unchanged old payload intact' }
    Assert-PartyTest ((Get-PartyHash $productionPak) -ceq $productionPakHash -and (Get-PartyHash (Join-Path $layout.Restore 'baseline-chat.bin')) -ceq $fixture.OriginalChatHash) 'queue install preserves production pak and the true original shared-chat backup'
    Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 6) 'schema-six repeat installation preserves verified ownership'

    $installedReceiptHash = Get-PartyHash $layout.Receipt
    $installedFiles = @{}
    foreach ($payload in Get-PartyPayloadSet 6) { $installedFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $layout $payload) }
    foreach ($payload in $queuePayloads) { [IO.File]::AppendAllText((Join-Path $fixture.Bundle $payload), ' updated fixture') }
    Set-PartyFixtureManifest $fixture.Bundle 6 $fixture.OriginalChatHash
    Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle -FailAfter 26 } 'schema-six update failure after both changed modules triggers rollback' 'Injected transaction failure for fixture test.'
    Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $installedReceiptHash -and (Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 6 -and @($installedFiles.Keys | Where-Object { (Get-PartyHash (Get-PartyPayloadTarget $layout $_)) -cne $installedFiles[$_] }).Count -eq 0) 'failed queue update restores all twenty-six prior payloads and their exact receipt'
    Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
    foreach ($payload in $queuePayloads) { Assert-PartyTest ((Get-PartyHash (Get-PartyPayloadTarget $layout $payload)) -ceq (Get-PartyHash (Join-Path $fixture.Bundle $payload))) "verified queue update installs the changed module: $payload" }
    Assert-PartyTest (@(Get-PartyPayloadSet 5 | Where-Object { (Get-PartyHash (Get-PartyPayloadTarget $layout $_)) -cne $installedFiles[$_] }).Count -eq 0) 'queue-only update preserves all previous scripts, unchanged paks and shared chat'
    $installedReceiptHash = Get-PartyHash $layout.Receipt
    Assert-PartyThrows { Invoke-PartyUninstall $fixture.Game -FailAfter 26 } 'schema-six uninstall failure after removing the new event modules triggers rollback' 'Injected transaction failure for fixture test.'
    Assert-PartyTest ((Get-PartyHash $layout.Receipt) -ceq $installedReceiptHash -and (Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 6) 'failed queue uninstall restores the exact installed receipt and every payload including the new event modules'
    Set-PartyFixtureManifest $fixture.Bundle 5 $fixture.OriginalChatHash
    Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } 'schema-six downgrade requires restoration first'
    Invoke-PartyUninstall $fixture.Game | Out-Null
    Assert-PartyTest (@(Get-PartyPayloadSet 6 | Where-Object { $_ -cne $script:PartySharedChat -and (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $_)) }).Count -eq 0) 'queue uninstall removes all unchanged owned payloads including both new Lua modules'
    Assert-PartyTest ((Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash -and (Get-PartyHash $fixture.Mods) -ceq $fixture.OriginalModsHash -and (Get-PartyHash $fixture.Marker) -ceq $fixture.OriginalMarkerHash -and (Get-PartyHash $productionPak) -ceq $productionPakHash) 'queue uninstall restores original chat, mod-list and Explorer marker while preserving production pak'
    Assert-PartyTest ((Invoke-PartyUninstall $fixture.Game).Result -ceq 'Already restored') 'repeated schema-six uninstall is inert'
    Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $layout -RequirePayloadUnchanged).schema -eq 5) 'schema-five installation works again after queue restoration'
    Invoke-PartyUninstall $fixture.Game | Out-Null
}
foreach ($payload in $queuePayloads) {
    $fixture = New-PartyFixture ('queue-edit-' + [IO.Path]::GetFileNameWithoutExtension($payload).Replace('party_practice_', '').Replace('local_practice_', ''))
    Add-PartyFixtureUI $fixture
    Add-PartyFixturePresentation $fixture
    Add-PartyFixtureNetwork $fixture
    Add-PartyFixtureHostPresentation $fixture
    Add-PartyFixtureQueue $fixture
    Invoke-PartyInstall $fixture.Game $fixture.Bundle | Out-Null
    $layout = Get-PartyLayout $fixture.Game
    $target = Get-PartyPayloadTarget $layout $payload
    [IO.File]::AppendAllText($target, ' independent player edit')
    $editedHash = Get-PartyHash $target
    $receiptHash = Get-PartyHash $layout.Receipt
    $chatHash = Get-PartyHash $fixture.Chat
    Assert-PartyThrows { Invoke-PartyInstall $fixture.Game $fixture.Bundle } "queue update rejects a player-edited new module: $payload"
    Assert-PartyTest ((Get-PartyHash $target) -ceq $editedHash -and (Get-PartyHash $layout.Receipt) -ceq $receiptHash -and (Get-PartyHash $fixture.Chat) -ceq $chatHash) 'edited queue module refusal changes neither player bytes, ownership receipt nor shared chat'
    $restored = Invoke-PartyUninstall $fixture.Game
    Assert-PartyTest ((Get-PartyHash $target) -ceq $editedHash -and $restored.Preserved.Count -eq 1) 'queue uninstall preserves and reports the player-edited module'
    Assert-PartyTest (@($queuePayloads | Where-Object { $_ -cne $payload -and (Test-Path -LiteralPath (Get-PartyPayloadTarget $layout $_)) }).Count -eq 0 -and (Get-PartyHash $fixture.Chat) -ceq $fixture.OriginalChatHash) 'queue uninstall still removes the other unchanged new module and restores original chat'
}

$fixture = New-PartyFixture 'builder-inputs'
Write-PartyFixture $fixture.Chat $chatVariants[0].Bytes
$fixture.OriginalChatHash = $variantHashes[0]
# A minimal PE header exercises the builder's input validation only. It is not
# a runnable transport and is never executed or included in an archive.
$header = New-Object byte[] 128
$header[0]=0x4D; $header[1]=0x5A; $header[0x3C]=0x40
$header[0x40]=0x50; $header[0x41]=0x45; $header[0x44]=0x64; $header[0x45]=0x86
$header[0x56]=0x02; $header[0x58]=0x0B; $header[0x59]=0x02
$audioFixture = New-PartyFixture 'actor-audio-upgrade'
Add-PartyFixtureUI $audioFixture
Add-PartyFixturePresentation $audioFixture
Add-PartyFixtureNetwork $audioFixture
Add-PartyFixtureHostPresentation $audioFixture
Add-PartyFixtureQueue $audioFixture
$audioLayout = Get-PartyLayout $audioFixture.Game
Invoke-PartyInstall $audioFixture.Game $audioFixture.Bundle | Out-Null
$audioPriorReceipt = Get-PartyHash $audioLayout.Receipt
$audioPriorFiles = @{}
foreach ($payload in Get-PartyPayloadSet 6) { $audioPriorFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $audioLayout $payload) }
foreach ($payload in $script:PartyPresentationEventPayload) {
    Write-PartyFixture (Join-Path $audioFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('unexecuted actor audio fixture ' + $payload))
}
Set-PartyFixtureManifest $audioFixture.Bundle 7 $audioFixture.OriginalChatHash
$audioCollision = Get-PartyPayloadTarget $audioLayout $script:PartyPresentationEventPayload[0]
Write-PartyFixture $audioCollision ([byte[]]@(37,38,39))
Assert-PartyThrows { Invoke-PartyInstall $audioFixture.Game $audioFixture.Bundle } 'schema seven preserves an unowned actor audio file'
Assert-PartyTest ((Get-PartyHash $audioLayout.Receipt) -ceq $audioPriorReceipt) 'audio collision preserves the earlier receipt'
Remove-Item -LiteralPath $audioCollision
Assert-PartyThrows { Invoke-PartyInstall $audioFixture.Game $audioFixture.Bundle -FailAfter 29 } 'audio upgrade rolls back the new event modules on a transaction failure' 'Injected transaction failure for fixture test.'
Assert-PartyTest ((Get-PartyHash $audioLayout.Receipt) -ceq $audioPriorReceipt -and @($audioPriorFiles.Keys | Where-Object { (Get-PartyHash (Get-PartyPayloadTarget $audioLayout $_)) -cne $audioPriorFiles[$_] }).Count -eq 0) 'failed audio upgrade restores all schema-six bytes and receipt'
foreach ($payload in $script:PartyPresentationEventPayload) {
    Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $audioLayout $payload))) "rollback removes newly introduced audio payload: $payload"
}
Invoke-PartyInstall $audioFixture.Game $audioFixture.Bundle | Out-Null
Assert-PartyTest ((Read-PartyReceipt $audioLayout -RequirePayloadUnchanged).schema -eq 7) 'audio upgrade records all 29 owned payloads'
foreach ($payload in $script:PartyPresentationEventPayload) {
    Assert-PartyTest ((Get-PartyHash (Get-PartyPayloadTarget $audioLayout $payload)) -ceq (Get-PartyHash (Join-Path $audioFixture.Bundle $payload))) "audio upgrade installs exact bytes: $payload"
}
$slotPriorReceipt = Get-PartyHash $audioLayout.Receipt
$slotPriorFiles = @{}
foreach ($payload in Get-PartyPayloadSet 7) { $slotPriorFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $audioLayout $payload) }
$slotPayload = $script:PartyAbilitySlotPayload[0]
Write-PartyFixture (Join-Path $audioFixture.Bundle $slotPayload) ([Text.Encoding]::UTF8.GetBytes('unexecuted ability slot fixture'))
Set-PartyFixtureManifest $audioFixture.Bundle 8 $audioFixture.OriginalChatHash
$slotTarget = Get-PartyPayloadTarget $audioLayout $slotPayload
Write-PartyFixture $slotTarget ([byte[]]@(40,41,42))
$slotCollisionHash = Get-PartyHash $slotTarget
Assert-PartyThrows { Invoke-PartyInstall $audioFixture.Game $audioFixture.Bundle } 'ability slot upgrade preserves an unowned module'
Assert-PartyTest ((Get-PartyHash $slotTarget) -ceq $slotCollisionHash -and (Get-PartyHash $audioLayout.Receipt) -ceq $slotPriorReceipt) 'ability slot collision preserves the player file and prior receipt'
Remove-Item -LiteralPath $slotTarget
Assert-PartyThrows { Invoke-PartyInstall $audioFixture.Game $audioFixture.Bundle -FailAfter 30 } 'ability slot upgrade rolls back after copying its new module' 'Injected transaction failure for fixture test.'
Assert-PartyTest ((Get-PartyHash $audioLayout.Receipt) -ceq $slotPriorReceipt -and -not (Test-Path -LiteralPath $slotTarget) -and @($slotPriorFiles.Keys | Where-Object { (Get-PartyHash (Get-PartyPayloadTarget $audioLayout $_)) -cne $slotPriorFiles[$_] }).Count -eq 0) 'failed slot upgrade restores all 29 prior files and removes only the new module'
Invoke-PartyInstall $audioFixture.Game $audioFixture.Bundle | Out-Null
Assert-PartyTest ((Read-PartyReceipt $audioLayout -RequirePayloadUnchanged).schema -eq 8 -and (Get-PartyHash $slotTarget) -ceq (Get-PartyHash (Join-Path $audioFixture.Bundle $slotPayload))) 'ability slot upgrade owns the exact thirtieth payload'
Invoke-PartyInstall $audioFixture.Game $audioFixture.Bundle | Out-Null
Assert-PartyTest ((Read-PartyReceipt $audioLayout -RequirePayloadUnchanged).schema -eq 8) 'ability slot repeat install preserves verified ownership'
$creationPriorReceipt = Get-PartyHash $audioLayout.Receipt
$creationPriorFiles = @{}
foreach ($payload in Get-PartyPayloadSet 8) { $creationPriorFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $audioLayout $payload) }
$creationPayload = $script:PartyCreationPayload[0]
Write-PartyFixture (Join-Path $audioFixture.Bundle $creationPayload) ([Text.Encoding]::UTF8.GetBytes('unexecuted creation fixture'))
Set-PartyFixtureManifest $audioFixture.Bundle 9 $audioFixture.OriginalChatHash
$creationTarget = Get-PartyPayloadTarget $audioLayout $creationPayload
Write-PartyFixture $creationTarget ([byte[]]@(51,52,53))
$creationCollisionHash = Get-PartyHash $creationTarget
Assert-PartyThrows { Invoke-PartyInstall $audioFixture.Game $audioFixture.Bundle } 'creation upgrade preserves an unowned module'
Assert-PartyTest ((Get-PartyHash $creationTarget) -ceq $creationCollisionHash -and (Get-PartyHash $audioLayout.Receipt) -ceq $creationPriorReceipt) 'creation collision preserves player bytes and prior receipt'
Remove-Item -LiteralPath $creationTarget
Assert-PartyThrows { Invoke-PartyInstall $audioFixture.Game $audioFixture.Bundle -FailAfter 31 } 'creation upgrade rolls back after copying its new module' 'Injected transaction failure for fixture test.'
Assert-PartyTest ((Get-PartyHash $audioLayout.Receipt) -ceq $creationPriorReceipt -and -not (Test-Path -LiteralPath $creationTarget) -and @($creationPriorFiles.Keys | Where-Object { (Get-PartyHash (Get-PartyPayloadTarget $audioLayout $_)) -cne $creationPriorFiles[$_] }).Count -eq 0) 'failed creation upgrade restores all thirty prior payloads'
Invoke-PartyInstall $audioFixture.Game $audioFixture.Bundle | Out-Null
Assert-PartyTest ((Read-PartyReceipt $audioLayout -RequirePayloadUnchanged).schema -eq 9 -and (Get-PartyHash $creationTarget) -ceq (Get-PartyHash (Join-Path $audioFixture.Bundle $creationPayload))) 'creation upgrade owns the exact thirty-first payload'
Invoke-PartyInstall $audioFixture.Game $audioFixture.Bundle | Out-Null
Assert-PartyTest ((Read-PartyReceipt $audioLayout -RequirePayloadUnchanged).schema -eq 9) 'creation repeat installation preserves verified ownership'
Invoke-PartyUninstall $audioFixture.Game | Out-Null
Assert-PartyTest (-not (Test-Path -LiteralPath $creationTarget)) 'creation restore removes its unchanged owned module'
Assert-PartyTest (-not (Test-Path -LiteralPath $slotTarget)) 'ability slot restore removes its unchanged owned module'
Assert-PartyTest ((Get-PartyHash $audioFixture.Chat) -ceq $audioFixture.OriginalChatHash -and (Get-PartyHash $audioFixture.Mods) -ceq $audioFixture.OriginalModsHash) 'audio restoration preserves original shared chat and mod list'
foreach ($payload in $script:PartyPresentationEventPayload) {
    Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $audioLayout $payload))) "audio uninstall removes its exact owned file: $payload"
}

# Exercise the executable check with real hashing of synthetic bytes. Only the
# expected compatibility constant is scoped to the fixture; no game executable
# is copied or launched, and production has no caller-supplied bypass.
$warmupFixture = New-PartyFixture 'asset-warmup'
$warmupLayout = Get-PartyLayout $warmupFixture.Game
foreach ($payload in Get-PartyPayloadSet 10) {
    Write-PartyFixture (Resolve-PartyChild $warmupFixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('unexecuted asset warmup fixture ' + $payload))
}
$reviewedGameHash = $script:PartyAssetWarmupGameExeHash
Assert-PartyTest ($reviewedGameHash -ceq '2100F77FD72283B4AE436E7824998DF334D571E895314C24A0E0CCB8661B3E1C') 'warmup pins the independently reviewed shipping executable'
Set-PartyFixtureManifest $warmupFixture.Bundle 10 $warmupFixture.OriginalChatHash
$warmupManifestPath = Join-Path $warmupFixture.Bundle 'bundle-manifest.json'
$warmupManifestBytes = [IO.File]::ReadAllBytes($warmupManifestPath)
$invalidWarmupManifest = [IO.File]::ReadAllText($warmupManifestPath) | ConvertFrom-Json
$invalidWarmupManifest.PSObject.Properties.Remove('gameExeSha256')
Write-PartyFixture $warmupManifestPath ([Text.Encoding]::UTF8.GetBytes(($invalidWarmupManifest | ConvertTo-Json -Depth 6)))
Assert-PartyThrows { Read-PartyManifest $warmupFixture.Bundle } 'schema ten rejects missing executable compatibility' 'reviewed game executable compatibility hash'
$invalidWarmupManifest | Add-Member -NotePropertyName gameExeSha256 -NotePropertyValue ('A' * 64)
Write-PartyFixture $warmupManifestPath ([Text.Encoding]::UTF8.GetBytes(($invalidWarmupManifest | ConvertTo-Json -Depth 6)))
Assert-PartyThrows { Read-PartyManifest $warmupFixture.Bundle } 'schema ten rejects an arbitrary executable compatibility pin' 'reviewed game executable compatibility hash'
Write-PartyFixture $warmupManifestPath $warmupManifestBytes
Assert-PartyThrows { Invoke-PartyInstall $warmupFixture.Game $warmupFixture.Bundle } 'different executable refuses a fresh warmup install before writes' 'No files were installed'
Assert-PartyTest (-not (Test-Path -LiteralPath $warmupLayout.ModRoot) -and (Get-PartyHash $warmupFixture.Mods) -ceq $warmupFixture.OriginalModsHash -and (Get-PartyHash $warmupFixture.Marker) -ceq $warmupFixture.OriginalMarkerHash) 'executable refusal creates no mod, receipt or backup and preserves enable state'
Set-PartyFixtureManifest $warmupFixture.Bundle 9 $warmupFixture.OriginalChatHash
Invoke-PartyInstall $warmupFixture.Game $warmupFixture.Bundle | Out-Null
Assert-PartyTest ((Read-PartyReceipt $warmupLayout -RequirePayloadUnchanged).schema -eq 9) 'schema nine retains installation compatibility without the warmup executable guard'
$warmupPriorReceipt = Get-PartyHash $warmupLayout.Receipt
$warmupPriorFiles = @{}
foreach ($payload in Get-PartyPayloadSet 9) { $warmupPriorFiles[$payload] = Get-PartyHash (Get-PartyPayloadTarget $warmupLayout $payload) }
Set-PartyFixtureManifest $warmupFixture.Bundle 10 $warmupFixture.OriginalChatHash
$warmupFileCount = @(Get-ChildItem -LiteralPath $warmupFixture.Game -File -Recurse).Count
Assert-PartyThrows { Invoke-PartyInstall $warmupFixture.Game $warmupFixture.Bundle } 'different executable refuses warmup upgrade before writes' 'No files were installed'
Assert-PartyTest ((Get-PartyHash $warmupLayout.Receipt) -ceq $warmupPriorReceipt -and @(Get-ChildItem -LiteralPath $warmupFixture.Game -File -Recurse).Count -eq $warmupFileCount -and @($warmupPriorFiles.Keys | Where-Object { (Get-PartyHash (Get-PartyPayloadTarget $warmupLayout $_)) -cne $warmupPriorFiles[$_] }).Count -eq 0) 'refused warmup upgrade preserves the earlier receipt, all owned files and audit inventory'
$warmupGameExe = Resolve-PartyChild $warmupFixture.Game 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe'
try {
    $script:PartyAssetWarmupGameExeHash = Get-PartyHash $warmupGameExe
    Set-PartyFixtureManifest $warmupFixture.Bundle 10 $warmupFixture.OriginalChatHash
    foreach ($payload in $script:PartyAssetWarmupPayload) {
        $target = Get-PartyPayloadTarget $warmupLayout $payload
        Write-PartyFixture $target ([byte[]]@(61,62,63))
        $collisionHash = Get-PartyHash $target
        Assert-PartyThrows { Invoke-PartyInstall $warmupFixture.Game $warmupFixture.Bundle } "warmup upgrade refuses an unowned target: $payload" 'An unowned Party Practice payload target already exists'
        Assert-PartyTest ((Get-PartyHash $target) -ceq $collisionHash -and (Get-PartyHash $warmupLayout.Receipt) -ceq $warmupPriorReceipt) "warmup collision preserves player bytes and receipt: $payload"
        Remove-Item -LiteralPath $target
    }
    Assert-PartyThrows { Invoke-PartyInstall $warmupFixture.Game $warmupFixture.Bundle -FailAfter 34 } 'warmup upgrade rolls back after all three new payloads are copied' 'Injected transaction failure for fixture test.'
    Assert-PartyTest ((Get-PartyHash $warmupLayout.Receipt) -ceq $warmupPriorReceipt -and @($warmupPriorFiles.Keys | Where-Object { (Get-PartyHash (Get-PartyPayloadTarget $warmupLayout $_)) -cne $warmupPriorFiles[$_] }).Count -eq 0) 'warmup rollback preserves all thirty-one prior payloads and receipt'
    foreach ($payload in $script:PartyAssetWarmupPayload) { Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $warmupLayout $payload))) "warmup rollback removes its new target: $payload" }
    Invoke-PartyInstall $warmupFixture.Game $warmupFixture.Bundle | Out-Null
    $warmupReceipt = Read-PartyReceipt $warmupLayout -RequirePayloadUnchanged
    Assert-PartyTest ($warmupReceipt.schema -eq 10 -and @($warmupReceipt.files).Count -eq 34 -and $warmupReceipt.gameExeSha256 -ceq $script:PartyAssetWarmupGameExeHash) 'warmup upgrade records exact schema-ten ownership and executable provenance'
    foreach ($payload in $script:PartyAssetWarmupPayload) { Assert-PartyTest ((Get-PartyHash (Get-PartyPayloadTarget $warmupLayout $payload)) -ceq (Get-PartyHash (Join-Path $warmupFixture.Bundle $payload))) "warmup installs exact input bytes: $payload" }
    Invoke-PartyInstall $warmupFixture.Game $warmupFixture.Bundle | Out-Null
    Assert-PartyTest ((Read-PartyReceipt $warmupLayout -RequirePayloadUnchanged).schema -eq 10) 'warmup repeat install preserves verified ownership'
    Set-PartyFixtureManifest $warmupFixture.Bundle 9 $warmupFixture.OriginalChatHash
    Assert-PartyThrows { Invoke-PartyInstall $warmupFixture.Game $warmupFixture.Bundle } 'warmup cannot downgrade by abandoning three owned payloads' 'Restore the current test'
    Set-PartyFixtureManifest $warmupFixture.Bundle 10 $warmupFixture.OriginalChatHash
    Write-PartyFixture $warmupGameExe ([Text.Encoding]::UTF8.GetBytes('simulated later game update; never executed'))
    Assert-PartyThrows { Invoke-PartyInstall $warmupFixture.Game $warmupFixture.Bundle } 'warmup update refuses a changed game executable' 'No files were installed'
    Invoke-PartyUninstall $warmupFixture.Game | Out-Null
    foreach ($payload in Get-PartyPayloadSet 10 | Where-Object { $_ -cne $script:PartySharedChat }) { Assert-PartyTest (-not (Test-Path -LiteralPath (Get-PartyPayloadTarget $warmupLayout $payload))) "warmup can remove unchanged owned payload after a game update: $payload" }
    Assert-PartyTest ((Get-PartyHash $warmupFixture.Chat) -ceq $warmupFixture.OriginalChatHash -and (Get-PartyHash $warmupFixture.Mods) -ceq $warmupFixture.OriginalModsHash) 'warmup restore after a game update preserves original shared files'
} finally { $script:PartyAssetWarmupGameExeHash = $reviewedGameHash }

. (Join-Path $PSScriptRoot 'shared_overrides_fixtures.ps1')
. (Join-Path $PSScriptRoot 'completion_controls_fixtures.ps1')
. (Join-Path $PSScriptRoot 'arena_mechanics_fixtures.ps1')
. (Join-Path $PSScriptRoot 'arena_presentation_fixtures.ps1')
. (Join-Path $PSScriptRoot 'bot_rules_packaging_fixtures.ps1')
. (Join-Path $PSScriptRoot 'scenario_packaging_fixtures.ps1')
. (Join-Path $PSScriptRoot 'preset_packaging_fixtures.ps1')
. (Join-Path $PSScriptRoot 'emote_packaging_fixtures.ps1')

# Build old schemas from an isolated historical source shape. The live catalog
# now requires schema twelve; never weaken that guard or alter repository files
# just to exercise archived builders. Runtime code in this snapshot is not run.
$sourceRepo = $repo
$repo = Join-Path $FixtureRoot 'sr'
foreach ($directory in @('mod/OSPlus/scripts','mod/OmegaStrikersExplorer/scripts','mod/OmegaStrikersExplorer/party-practice-bundle','tools/test/party-practice')) {
    foreach ($source in Get-ChildItem -LiteralPath (Join-Path $sourceRepo $directory) -File) {
        $destination = Join-Path $repo ($directory + '/' + $source.Name)
        Write-PartyFixture $destination ([IO.File]::ReadAllBytes($source.FullName))
    }
}
$snapshotCatalog = Join-Path $repo 'mod/OSPlus/scripts/practice_catalog.lua'
$completionCatalogBytes = [IO.File]::ReadAllBytes($snapshotCatalog)
Write-PartyFixture $snapshotCatalog ([Text.Encoding]::UTF8.GetBytes('-- isolated historical catalog fixture; never executed'))

$transportInput = Join-Path $fixture.Bundle 'mod/native/party_practice_transport.exe'
Write-PartyFixture $transportInput $header
$bridgeInput = Join-Path $fixture.Bundle 'pak/OSPlusDebugPartyPracticeBridge.pak'
$uiInput = Join-Path $fixture.Bundle 'pak/OSPlusPracticeUI.pak'
Write-PartyFixture $uiInput ([Text.Encoding]::UTF8.GetBytes('synthetic pak input; never mounted'))
$buildScript = Join-Path $repo 'tools/test/party-practice/build.ps1'
$noArchive = Join-Path ([IO.Path]::GetDirectoryName($fixture.Game)) 'NoArchive'
$buildArgs = @{TransportExe=$transportInput;PakPath=$bridgeInput;OutputDirectory=$noArchive}
$legacyPreview = & $buildScript @buildArgs | ConvertFrom-Json
Assert-PartyTest ($legacyPreview.Schema -eq 1 -and @($legacyPreview.Files).Count -eq 6) 'builder validates the legacy six-file schema without writing an archive'
Assert-PartyTest ((@($legacyPreview.Files | Where-Object { $_.path -ceq 'mod/Scripts/main.lua' })[0].sha256) -ceq (Get-PartyHash (Join-Path $repo 'mod/OmegaStrikersExplorer/party-practice-bundle/main.lua'))) 'legacy builder resolves the unchanged legacy entrypoint'
Assert-PartyTest ([IO.Path]::GetFileName($legacyPreview.Protocol) -ceq 'README.md') 'legacy builder selects the legacy player protocol'
$buildArgs.UiPakPath = $uiInput
$buildArgs.ChatBaselineSha256 = $fixture.OriginalChatHash
$buildArgs.ChatBaselinePath = $fixture.Chat
$uiPreview = & $buildScript @buildArgs | ConvertFrom-Json
Assert-PartyTest ($uiPreview.Schema -eq 2 -and @($uiPreview.Files).Count -eq 10) 'builder validates the exact ten-file UI schema without writing an archive'
foreach ($name in @('practice_ui','practice_catalog')) {
    $record = @($uiPreview.Files | Where-Object { $_.path -ceq "mod/Scripts/$name.lua" })[0]
    Assert-PartyTest ($record.sha256 -ceq (Get-PartyHash (Join-Path $repo "mod/OSPlus/scripts/$name.lua"))) "UI builder resolves the intended production module: $name"
}
Assert-PartyTest ((@($uiPreview.Files | Where-Object { $_.path -ceq 'mod/Scripts/main.lua' })[0].sha256) -ceq (Get-PartyHash (Join-Path $repo 'mod/OmegaStrikersExplorer/party-practice-bundle/ui_main.lua'))) 'UI builder resolves the separate direct-require entrypoint'
Assert-PartyTest ([IO.Path]::GetFileName($uiPreview.Protocol) -ceq 'UI_README.md') 'UI builder selects the UI player protocol'
Assert-PartyTest ((@($uiPreview.Files | Where-Object { $_.path -ceq $script:PartySharedChat })[0].baselineSha256) -ceq $fixture.OriginalChatHash) 'UI builder records the hash verified against preserved original chat bytes'
Assert-PartyTest (@(Compare-Object $variantHashes @((@($uiPreview.Files | Where-Object { $_.path -ceq $script:PartySharedChat })[0]).baselineVariants)).Count -eq 0) 'builder derives only the four reviewed UTF8 BOM and line-ending variants'
Assert-PartyTest (-not (Test-Path -LiteralPath $noArchive) -and -not (Test-Path -LiteralPath ($noArchive + '.zip'))) 'both builder validations leave the requested directory and archive absent'
$presentationDirectory = Join-Path $fixture.Bundle 'pak'
foreach ($payload in @($script:PartyPresentationPayload | Where-Object { $_.StartsWith('pak/') })) {
    Write-PartyFixture (Resolve-PartyChild $fixture.Bundle $payload) ([Text.Encoding]::UTF8.GetBytes('synthetic presentation pak input; never mounted'))
}
Write-PartyFixture (Join-Path $presentationDirectory 'Unrelated.pak') ([byte[]]@(9,8,7))
$presentationOnlyArgs = @{TransportExe=$transportInput;PakPath=$bridgeInput;PresentationPakDirectory=$presentationDirectory}
Assert-PartyThrows { & $buildScript @presentationOnlyArgs } 'presentation builder requires the separate UI payload and its original-chat guard'
$buildArgs.PresentationPakDirectory = $presentationDirectory
$presentationPreview = & $buildScript @buildArgs | ConvertFrom-Json
Assert-PartyTest ($presentationPreview.Schema -eq 3 -and @($presentationPreview.Files).Count -eq 22) 'builder validates the exact twenty-two-file presentation schema'
Assert-PartyTest (@(Compare-Object @(Get-PartyPayloadSet 3) @($presentationPreview.Files | ForEach-Object { $_.path })).Count -eq 0) 'presentation builder includes only the approved inventory despite unrelated files in the source directory'
foreach ($payload in $script:PartyPresentationPayload) {
    $source = Join-Path $presentationDirectory $payload.Substring(4)
    if ($payload.StartsWith('mod/')) { $source = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12)) }
    $record = @($presentationPreview.Files | Where-Object { $_.path -ceq $payload })[0]
    Assert-PartyTest ($record.sha256 -ceq (Get-PartyHash $source)) "presentation builder resolves the intended source bytes: $payload"
}
Assert-PartyTest ([IO.Path]::GetFileName($presentationPreview.Protocol) -ceq 'UI_README.md' -and -not (Test-Path -LiteralPath $noArchive) -and -not (Test-Path -LiteralPath ($noArchive + '.zip'))) 'presentation input validation keeps the UI player protocol and creates no archive'
$networkOnlyArgs = @{TransportExe=$transportInput;PakPath=$bridgeInput;NetworkControls=$true}
Assert-PartyThrows { & $buildScript @networkOnlyArgs } 'network controls require the complete presentation/UI payload'
$buildArgs.NetworkControls = $true
$networkPreview = & $buildScript @buildArgs | ConvertFrom-Json
Assert-PartyTest ($networkPreview.Schema -eq 4 -and @($networkPreview.Files).Count -eq 23 -and @(Compare-Object @(Get-PartyPayloadSet 4) @($networkPreview.Files | ForEach-Object { $_.path })).Count -eq 0) 'explicit network controls select the strict schema-four inventory'
$networkRecord = @($networkPreview.Files | Where-Object { $_.path -ceq $script:PartyNetworkPayload[0] })[0]
Assert-PartyTest ($networkRecord.sha256 -ceq (Get-PartyHash (Join-Path $repo 'mod/OmegaStrikersExplorer/scripts/party_practice_network.lua'))) 'schema-four builder hashes the actual operational network module'
Assert-PartyTest (@($networkPreview.Files | Where-Object { $_.path.StartsWith('pak/') }).Count -eq 5 -and -not (Test-Path -LiteralPath $noArchive)) 'network controls reuse the same five separate paks without a validation-only archive'
$hostOnlyArgs = @{TransportExe=$transportInput;PakPath=$bridgeInput;HostPresentation=$true}
Assert-PartyThrows { & $buildScript @hostOnlyArgs } 'host presentation requires the existing network and presentation payloads'
$hostWithoutNetwork = $buildArgs.Clone()
$hostWithoutNetwork.Remove('NetworkControls')
$hostWithoutNetwork.HostPresentation = $true
Assert-PartyThrows { & $buildScript @hostWithoutNetwork } 'presentation paks alone cannot enable host presentation without network controls'
$buildArgs.HostPresentation = $true
$hostPreview = & $buildScript @buildArgs | ConvertFrom-Json
Assert-PartyTest ($hostPreview.Schema -eq 5 -and @($hostPreview.Files).Count -eq 24 -and @(Compare-Object @(Get-PartyPayloadSet 5) @($hostPreview.Files | ForEach-Object { $_.path })).Count -eq 0) 'explicit host presentation selects the exact schema-five inventory'
$hostRecord = @($hostPreview.Files | Where-Object { $_.path -ceq $script:PartyHostPresentationPayload[0] })[0]
Assert-PartyTest ($hostRecord.sha256 -ceq (Get-PartyHash (Join-Path $repo 'mod/OmegaStrikersExplorer/scripts/party_practice_host_effects.lua'))) 'schema-five builder hashes the actual host effects module'
Assert-PartyTest (@($hostPreview.Files | Where-Object { $_.path.StartsWith('pak/') }).Count -eq 5 -and -not (Test-Path -LiteralPath $noArchive) -and -not (Test-Path -LiteralPath ($noArchive + '.zip'))) 'host presentation reuses five paks and validation never writes a bundle'
$buildArgs.QueueControls = $true
$queuePreview = & $buildScript @buildArgs | ConvertFrom-Json
Assert-PartyTest ($queuePreview.Schema -eq 6 -and @($queuePreview.Files).Count -eq 26 -and @(Compare-Object @(Get-PartyPayloadSet 6) @($queuePreview.Files | ForEach-Object { $_.path })).Count -eq 0) 'queue iteration selects the exact schema-six inventory'
Assert-PartyTest (@($queuePreview.Files | Where-Object { $_.path.StartsWith('pak/') }).Count -eq 5 -and -not (Test-Path -LiteralPath $noArchive)) 'queue iteration retains standalone five-pak packaging without writes'
$audioWithoutQueue = $buildArgs.Clone()
$audioWithoutQueue.Remove('QueueControls')
$audioWithoutQueue.PresentationEvents = $true
Assert-PartyThrows { & $buildScript @audioWithoutQueue } 'actor audio requires the complete existing iteration payload'
$buildArgs.PresentationEvents = $true
$audioPreview = & $buildScript @buildArgs | ConvertFrom-Json
Assert-PartyTest ($audioPreview.Schema -eq 7 -and @($audioPreview.Files).Count -eq 29 -and @(Compare-Object @(Get-PartyPayloadSet 7) @($audioPreview.Files | ForEach-Object { $_.path })).Count -eq 0) 'actor audio selects exact schema seven without changing earlier inventories'
foreach ($payload in $script:PartyPresentationEventPayload) {
    $source = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12))
    $record = @($audioPreview.Files | Where-Object path -CEQ $payload)[0]
    Assert-PartyTest ($record.sha256 -ceq (Get-PartyHash $source)) "actor audio hashes its actual source: $payload"
}
$buildArgs.AbilitySlots = $true
$slotPreview = (& $buildScript @buildArgs | ConvertFrom-Json)
Assert-PartyTest ($slotPreview.Schema -eq 8 -and @($slotPreview.Files).Count -eq 30 -and @(Compare-Object @(Get-PartyPayloadSet 8) @($slotPreview.Files | ForEach-Object { $_.path })).Count -eq 0) 'ability slots select exact schema eight without changing earlier inventories'
$slotRecord = $slotPreview.Files | Where-Object { $_.path -ceq $script:PartyAbilitySlotPayload[0] }
Assert-PartyTest ($slotRecord.sha256 -ceq (Get-PartyHash (Join-Path $repo 'mod/OmegaStrikersExplorer/scripts/local_practice_ability_slots.lua'))) 'ability slot builder hashes the actual module'
$creationWithoutSlots = $buildArgs.Clone()
$creationWithoutSlots.Remove('AbilitySlots')
$creationWithoutSlots.CreationEffects = $true
Assert-PartyThrows { & $buildScript @creationWithoutSlots } 'creation effects require the complete existing payload'
$buildArgs.CreationEffects = $true
$creationPreview = & $buildScript @buildArgs | ConvertFrom-Json
Assert-PartyTest ($creationPreview.Schema -eq 9 -and @($creationPreview.Files).Count -eq 31 -and @(Compare-Object @(Get-PartyPayloadSet 9) @($creationPreview.Files | ForEach-Object { $_.path })).Count -eq 0) 'creation builder selects exact schema nine'
$creationRecord = $creationPreview.Files | Where-Object { $_.path -ceq $script:PartyCreationPayload[0] }
Assert-PartyTest ($creationRecord.sha256 -ceq (Get-PartyHash (Join-Path $repo 'mod/OmegaStrikersExplorer/scripts/local_practice_creation_effects.lua'))) 'creation builder hashes its actual source'
$archiveArgs = $buildArgs.Clone()
$archiveArgs.Create = $true
$archiveArgs.OutputDirectory = Join-Path $FixtureRoot 'CreatedBundle'
$created = & $buildScript @archiveArgs | ConvertFrom-Json
Assert-PartyTest ($created.Result -ceq 'Created private test bundle' -and (Get-PartyHash $created.Zip) -ceq $created.ZipSha256) 'explicit creation verifies the real archive and returns its hash'
$createdZip = [IO.Compression.ZipFile]::OpenRead($created.Zip)
try {
    Assert-PartyTest (@($createdZip.Entries | Where-Object { $_.FullName.Contains('\') }).Count -eq 0) 'nested ZIP entries use portable manifest separators on every PowerShell runtime'
    $nestedEntry = $createdZip.GetEntry('mod/Scripts/local_practice_ability_slots.lua')
    Assert-PartyTest ($null -ne $nestedEntry -and $nestedEntry.Length -gt 0) 'nested payloads resolve using their exact manifest path'
    Assert-PartyTest ($null -ne $createdZip.GetEntry('mod/Scripts/local_practice_creation_effects.lua')) 'new creation module is present at its manifest path'
} finally { $createdZip.Dispose() }
$createdHash = Get-PartyHash $created.Zip
Assert-PartyThrows { & $buildScript @archiveArgs } 'a repeated creation preserves the existing candidate'
Assert-PartyTest ((Get-PartyHash $created.Zip) -ceq $createdHash) 'refused repeat creation leaves the previous archive unchanged'
$warmupBuildArgs = $buildArgs.Clone()
$warmupBuildArgs.AssetWarmup = $true
$warmupWithoutCreation = $warmupBuildArgs.Clone()
$warmupWithoutCreation.Remove('CreationEffects')
Assert-PartyThrows { & $buildScript @warmupWithoutCreation } 'warmup builder requires the complete creation payload' '-AssetWarmup requires the complete -CreationEffects payload'
Assert-PartyThrows { & $buildScript @warmupBuildArgs } 'warmup builder requires an explicit helper pak' '-AssetWarmup requires explicit -AssetWarmupPakPath'
$warmupBuildArgs.AssetWarmupPakPath = $bridgeInput
Assert-PartyThrows { & $buildScript @warmupBuildArgs } 'warmup builder refuses a different helper pak name' 'OSPlusDebugPracticeAssets.pak'
$warmupPakInput = Join-Path $presentationDirectory 'OSPlusDebugPracticeAssets.pak'
$warmupBuildArgs.AssetWarmupPakPath = $warmupPakInput
Assert-PartyThrows { & $buildScript @warmupBuildArgs } 'warmup builder refuses its missing helper input' 'Required input does not exist'
Write-PartyFixture $warmupPakInput ([byte[]]@())
Assert-PartyThrows { & $buildScript @warmupBuildArgs } 'warmup builder refuses its empty helper input' 'Required input is empty'
Write-PartyFixture $warmupPakInput ([Text.Encoding]::UTF8.GetBytes('synthetic asset warmup pak; never mounted'))
$warmupWithoutFlag = $warmupBuildArgs.Clone()
$warmupWithoutFlag.Remove('AssetWarmup')
Assert-PartyThrows { & $buildScript @warmupWithoutFlag } 'warmup pak alone cannot silently change the selected schema' '-AssetWarmupPakPath requires -AssetWarmup'
$warmupPreview = & $buildScript @warmupBuildArgs | ConvertFrom-Json
Assert-PartyTest ($warmupPreview.Schema -eq 10 -and @($warmupPreview.Files).Count -eq 34 -and @(Compare-Object @(Get-PartyPayloadSet 10) @($warmupPreview.Files | ForEach-Object { $_.path })).Count -eq 0) 'warmup builder selects exactly thirty-four payloads'
Assert-PartyTest ($warmupPreview.gameExeSha256 -ceq $script:PartyAssetWarmupGameExeHash -and @($warmupPreview.Files | Where-Object { $_.path.StartsWith('pak/') }).Count -eq 6) 'warmup preview declares the reviewed executable and only one additional helper pak'
foreach ($payload in $script:PartyAssetWarmupPayload) {
    $source = $warmupPakInput
    if ($payload.StartsWith('mod/')) { $source = Join-Path $repo ('mod/OmegaStrikersExplorer/scripts/' + $payload.Substring(12)) }
    $record = @($warmupPreview.Files | Where-Object { $_.path -ceq $payload })[0]
    Assert-PartyTest ($record.sha256 -ceq (Get-PartyHash $source)) "warmup builder hashes its exact input: $payload"
}
Assert-PartyTest (-not (Test-Path -LiteralPath $noArchive) -and -not (Test-Path -LiteralPath ($noArchive + '.zip'))) 'warmup input validation writes no output directory or archive'
$warmupArchiveArgs = $warmupBuildArgs.Clone()
$warmupArchiveArgs.Create = $true
$warmupArchiveArgs.OutputDirectory = Join-Path $FixtureRoot 'CreatedWarmupBundle'
$warmupCreated = & $buildScript @warmupArchiveArgs | ConvertFrom-Json
$warmupCreatedManifest = Read-PartyManifest $warmupCreated.Directory
Assert-PartyTest ($warmupCreatedManifest.schema -eq 10 -and $warmupCreatedManifest.gameExeSha256 -ceq $script:PartyAssetWarmupGameExeHash) 'created warmup manifest retains strict executable compatibility'
$warmupZip = [IO.Compression.ZipFile]::OpenRead($warmupCreated.Zip)
try {
    Assert-PartyTest ($warmupZip.Entries.Count -eq 42) 'warmup archive contains only thirty-four payloads and eight support files'
    foreach ($payload in $script:PartyAssetWarmupPayload) { Assert-PartyTest ($null -ne $warmupZip.GetEntry($payload)) "warmup archive contains its exact manifest path: $payload" }
} finally { $warmupZip.Dispose() }
Assert-PartyTest ((Get-PartyHash $created.Zip) -ceq $createdHash -and (Read-PartyManifest $created.Directory).schema -eq 9) 'new warmup archive leaves the earlier schema-nine bundle unchanged'
Test-PartySharedOverrideBuild $warmupBuildArgs $buildScript
Write-PartyFixture $snapshotCatalog $completionCatalogBytes
Test-PartyCompletionBuild $warmupBuildArgs $buildScript $snapshotCatalog
Test-PartyBotRulesBuild $warmupBuildArgs $buildScript
Test-PartyScenarioBuild $warmupBuildArgs $buildScript
$buildArgs.Remove('PresentationEvents')
$buildArgs.Remove('CreationEffects')
Assert-PartyThrows { & $buildScript @buildArgs } 'ability slots require presentation events'
$buildArgs.Remove('AbilitySlots')
$buildArgs.Remove('QueueControls')
$buildArgs.Remove('HostPresentation')
$buildArgs.Remove('NetworkControls')
$missingPresentation = Join-Path $presentationDirectory 'OSPlusPartyPracticeEnergy.pak'
Remove-Item -LiteralPath $missingPresentation
Assert-PartyThrows { & $buildScript @buildArgs } 'presentation builder refuses a missing required helper pak'
Write-PartyFixture $missingPresentation ([byte[]]@())
Assert-PartyThrows { & $buildScript @buildArgs } 'presentation builder refuses an empty required helper pak'
$buildArgs.Remove('PresentationPakDirectory')
$buildArgs.ChatBaselinePath = $uiInput
Assert-PartyThrows { & $buildScript @buildArgs } 'UI builder rejects a preserved chat file that does not match its reviewed hash'

$diagnosticRoot = Join-Path $FixtureRoot 'logs'
$runtimeLogs = Join-Path $diagnosticRoot 'Runtime'
$collectorBundle = Join-Path $diagnosticRoot 'Bundle'
$logOutput = Join-Path $diagnosticRoot 'Output'
$utf8 = [Text.UTF8Encoding]::new($false)
$practiceLog = Join-Path $runtimeLogs 'practice.log'
Write-PartyFixture $practiceLog ($utf8.GetBytes(((1..1602 | ForEach-Object { 'practice-line-' + $_ }) -join "`n")))
Write-PartyFixture (Join-Path $runtimeLogs 'status.txt') ($utf8.GetBytes("version=1`nstate=waiting`npeer_count=0`nerror=none`nmember_metadata_unavailable=2`nmember_metadata_recovered=1`nlast_member_metadata=null`nsession=private-session`nlocal_steam_id=private-player`nunknown=private-extra`n"))
Write-PartyFixture (Join-Path $runtimeLogs 'context.txt') ($utf8.GetBytes('private context must never be collected'))
Write-PartyFixture (Join-Path $runtimeLogs 'chat.log') ($utf8.GetBytes('private chat must never be collected'))
Write-PartyFixture (Join-Path $runtimeLogs 'Practice1.ospractice') ($utf8.GetBytes('private scenario must not enter diagnostics'))
Write-PartyFixture (Join-Path $runtimeLogs 'Export.ospractice.bak') ($utf8.GetBytes('previous export must not enter diagnostics'))
Write-PartyFixture (Join-Path $collectorBundle 'last-install-result.txt') ($utf8.GetBytes('Result : Installed'))
Write-PartyFixture (Join-Path $collectorBundle 'bundle-manifest.json') ($utf8.GetBytes('{"schema":4,"bundle":"OSPlusPartyPractice","buildId":"fixture-4","secret":"private manifest data"}'))
$inputHashes = @{}
Get-ChildItem -LiteralPath $diagnosticRoot -File -Recurse | ForEach-Object { $inputHashes[$_.FullName] = Get-PartyHash $_.FullName }
$collectorArgs = @{RuntimeDirectory=$runtimeLogs;BundleDirectory=$collectorBundle;OutputDirectory=$logOutput}
$collected = & (Join-Path $PSScriptRoot 'collect-logs.ps1') @collectorArgs
Assert-PartyTest ($collected.Result -ceq 'Collected' -and [IO.Path]::IsPathRooted($collected.Archive) -and (Test-Path -LiteralPath $collected.Archive)) 'collector returns an existing absolute archive path without game discovery'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$diagnosticZip = [IO.Compression.ZipFile]::OpenRead($collected.Archive)
try {
    $names = @($diagnosticZip.Entries | ForEach-Object { $_.FullName })
    Assert-PartyTest (@(Compare-Object @('practice.log','status.txt','last-install-result.txt','collection-summary.json') $names).Count -eq 0) 'diagnostics ZIP contains only approved support files'
    $reader = [IO.StreamReader]::new($diagnosticZip.GetEntry('practice.log').Open())
    try { $tail = $reader.ReadToEnd() } finally { $reader.Dispose() }
    Assert-PartyTest ($tail.StartsWith('practice-line-103') -and $tail.EndsWith('practice-line-1602')) 'collector includes only the bounded recent practice tail'
    $reader = [IO.StreamReader]::new($diagnosticZip.GetEntry('status.txt').Open())
    try { $safeStatus = $reader.ReadToEnd() } finally { $reader.Dispose() }
    Assert-PartyTest ($safeStatus.Contains('state=waiting') -and -not $safeStatus.Contains('private') -and -not $safeStatus.Contains('session=')) 'status collection excludes session/identity/unknown fields'
    Assert-PartyTest ($safeStatus.Contains('member_metadata_unavailable=2') -and $safeStatus.Contains('member_metadata_recovered=1') -and $safeStatus.Contains('last_member_metadata=null')) 'collector retains bounded member-metadata recovery diagnostics'
    $reader = [IO.StreamReader]::new($diagnosticZip.GetEntry('collection-summary.json').Open())
    try { $summaryText = $reader.ReadToEnd(); $summary = $summaryText | ConvertFrom-Json } finally { $reader.Dispose() }
    Assert-PartyTest ($summary.build.buildId -ceq 'fixture-4' -and $summary.build.source -ceq 'extracted bundle' -and -not $summaryText.Contains('private manifest data')) 'collector selects sanitized build metadata without copying manifest contents'
} finally { $diagnosticZip.Dispose() }
foreach ($source in $inputHashes.Keys) { Assert-PartyTest ((Get-PartyHash $source) -ceq $inputHashes[$source]) 'collection preserves every source file byte-for-byte' }
$firstArchiveHash = Get-PartyHash $collected.Archive
$again = & (Join-Path $PSScriptRoot 'collect-logs.ps1') @collectorArgs
Assert-PartyTest ($again.Archive -cne $collected.Archive -and (Get-PartyHash $collected.Archive) -ceq $firstArchiveHash) 'repeat collection uses a fresh archive and preserves previous output'
Write-PartyFixture (Join-Path $collectorBundle 'bundle-manifest.json') ($utf8.GetBytes('{"schema":5,"bundle":"OSPlusPartyPractice","buildId":"fixture-5"}'))
$hostCollected = & (Join-Path $PSScriptRoot 'collect-logs.ps1') @collectorArgs
$hostSummary = [IO.File]::ReadAllText((Join-Path $hostCollected.Folder 'collection-summary.json')) | ConvertFrom-Json
Assert-PartyTest ($hostSummary.build.schema -eq 5 -and $hostSummary.build.buildId -ceq 'fixture-5' -and $hostSummary.build.source -ceq 'extracted bundle') 'collector recognizes schema-five build identity while retaining its source boundary'
Write-PartyFixture (Join-Path $collectorBundle 'bundle-manifest.json') ($utf8.GetBytes('{"schema":10,"bundle":"OSPlusPartyPractice","buildId":"fixture-10","secret":"private warmup metadata"}'))
$warmupCollected = & (Join-Path $PSScriptRoot 'collect-logs.ps1') @collectorArgs
$warmupSummaryText = [IO.File]::ReadAllText((Join-Path $warmupCollected.Folder 'collection-summary.json'))
$warmupSummary = $warmupSummaryText | ConvertFrom-Json
Assert-PartyTest ($warmupSummary.build.schema -eq 10 -and $warmupSummary.build.buildId -ceq 'fixture-10' -and -not $warmupSummaryText.Contains('private warmup metadata')) 'collector recognizes schema-ten build identity without copying arbitrary metadata'
Write-PartyFixture (Join-Path $collectorBundle 'bundle-manifest.json') ($utf8.GetBytes('{"schema":11,"bundle":"OSPlusPartyPractice","buildId":"fixture-11"}'))
$sharedCollected = & (Join-Path $PSScriptRoot 'collect-logs.ps1') @collectorArgs
$sharedSummary = [IO.File]::ReadAllText((Join-Path $sharedCollected.Folder 'collection-summary.json')) | ConvertFrom-Json
Assert-PartyTest ($sharedSummary.build.schema -eq 11 -and $sharedSummary.build.buildId -ceq 'fixture-11') 'collector recognizes schema-eleven build metadata'
Write-PartyFixture (Join-Path $collectorBundle 'bundle-manifest.json') ($utf8.GetBytes('{"schema":12,"bundle":"OSPlusPartyPractice","buildId":"fixture-12"}'))
$completionCollected = & (Join-Path $PSScriptRoot 'collect-logs.ps1') @collectorArgs
$completionSummary = [IO.File]::ReadAllText((Join-Path $completionCollected.Folder 'collection-summary.json')) | ConvertFrom-Json
Assert-PartyTest ($completionSummary.build.schema -eq 12 -and $completionSummary.build.buildId -ceq 'fixture-12') 'collector recognizes schema-twelve build metadata'
foreach ($collectorSchema in @(13..20)) {
    Write-PartyFixture (Join-Path $collectorBundle 'bundle-manifest.json') ($utf8.GetBytes(('{"schema":' + $collectorSchema + ',"bundle":"OSPlusPartyPractice","buildId":"fixture-' + $collectorSchema + '","secret":"private metadata"}')))
    $arenaCollected = & (Join-Path $PSScriptRoot 'collect-logs.ps1') @collectorArgs
    $arenaSummaryText = [IO.File]::ReadAllText((Join-Path $arenaCollected.Folder 'collection-summary.json'))
    $arenaSummary = $arenaSummaryText | ConvertFrom-Json
    Assert-PartyTest ($arenaSummary.build.schema -eq $collectorSchema -and $arenaSummary.build.buildId -ceq "fixture-$collectorSchema" -and -not $arenaSummaryText.Contains('private metadata')) "collector recognizes schema-$collectorSchema without copying unrelated metadata"
}
$missing = & (Join-Path $PSScriptRoot 'collect-logs.ps1') -RuntimeDirectory (Join-Path $diagnosticRoot 'MissingRuntime') -BundleDirectory (Join-Path $diagnosticRoot 'MissingBundle') -OutputDirectory $logOutput
Assert-PartyTest ($missing.Included.Count -eq 0 -and $missing.MissingOrSkipped.Count -eq 4 -and (Test-Path -LiteralPath $missing.Archive)) 'missing logs/install metadata still produce a useful local diagnostic report'

Assert-PartyThrows { Get-PartyInstallMods (ConvertTo-PartyTextBytes "OmegaStrikersExplorer : 1 : 1`n" $false) $null } 'multi-colon Explorer line rejected before rewrite'
Assert-PartyThrows { Get-PartyInstallMods (ConvertTo-PartyTextBytes "omegastrikersexplorer : 1`n" $false) $null } 'differently cased Explorer line rejected before rewrite'
$parserResult=Get-PartyInstallMods (ConvertTo-PartyTextBytes "OmegaStrikersExplorer : 1   `n" $false) $null
Assert-PartyTest (-not (@(Get-PartyModEntries ((Read-PartyText $parserResult.Bytes).Text) 'OmegaStrikersExplorer')[0].Value.StartsWith('1'))) 'native-equivalent parser confirms trailing-space canonical line disabled'

$result = [pscustomobject]@{Result='PASS'; Assertions=$script:PartyTestCount; FixtureRoot=$FixtureRoot; Note='Synthetic file operations only; no executable, game, editor, transport, network, or real installation was run.'}
$result | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $FixtureRoot 'test-result.json')
$result | Format-List
