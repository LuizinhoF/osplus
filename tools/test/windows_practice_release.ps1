#requires -Version 5.1
# Isolated synthetic Steam install. No game, elevation, helpers or
# installer discovery. Supply the extracted release, optionally official 0.4.1.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Package,[string]$LegacyMod)
$ErrorActionPreference='Stop'
# Keep the synthetic Steam path within Windows PowerShell 5.1 file limits, even in a nested release checkout.
$root=[IO.Path]::GetFullPath((Join-Path ([IO.Path]::GetTempPath()) 'OSPlus-Installer-Tests'))
$test=Join-Path $root ('test-'+[guid]::NewGuid().ToString('N'))
$pkg=Join-Path $test 'OSPlus release'
$game=Join-Path $test "Synthetic player's Steam game!"
$bin=Join-Path $game 'OmegaStrikers/Binaries/Win64'
$steam=Join-Path $game 'Engine/Binaries/ThirdParty/Steamworks/Steamv153/Win64/steam_api64.dll'
$exe=Join-Path $bin 'OmegaStrikers-Win64-Shipping.exe'
$mods=Join-Path $bin 'Mods'
$base=Join-Path $mods 'OSPlus'
$party=Join-Path $mods 'OSPlusPartyPractice'
$txt=Join-Path $mods 'mods.txt'
$pak=Join-Path $game 'OmegaStrikers/Content/Paks/LogicMods'
$entry=Join-Path $pkg 'practice.ps1'
$enc=[Text.UTF8Encoding]::new($false)
$checks=[Collections.Generic.List[string]]::new()

function Write-FixtureFile($file,$text) {
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file))
    [IO.File]::WriteAllText($file,$text,$enc)
}
function Assert-Fixture([bool]$pass,$desc) {
    if(!$pass){throw "FAILED: $desc"}
    $checks.Add($desc)
}
function Get-FixtureImage {
    return ((Get-ChildItem -LiteralPath $game -Force -File -Recurse | Sort-Object FullName | ForEach-Object {
        $_.FullName + '=' + (Get-FileHash -LiteralPath $_.FullName).Hash
    }) -join ';')
}
function Invoke-Fixture($action, $fail='', $warning=$false) {
    if($fail -or $action -eq 'Preflight'){$before=Get-FixtureImage}
    $previous=$ErrorActionPreference
    $ErrorActionPreference='Continue'
    $out=& "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File $entry -Mode $action -GamePath $game 2>&1
    $code=$LASTEXITCODE
    $ErrorActionPreference=$previous
    if($fail) {
        if($code -eq 0 -or ($out -join ' ') -notmatch $fail) { throw "Expected '$fail' in $action (got $code): $out" }
    } elseif($code -ne 0){throw "Unexpected $action failure: $out"}
    elseif ((($out -join ' ') -match 'has not been tested') -ne $warning) {
        throw "Unexpected game compatibility warning state for $action : $out"
    }
    if($fail -or $action -eq 'Preflight'){ Assert-Fixture ((Get-FixtureImage) -ceq $before) ("$action $fail".Trim()+' leaves game files intact') }
}

try {
    [void][IO.Directory]::CreateDirectory($pkg)
    foreach($name in 'practice','ue4ss-files','mod','version.json','practice.ps1'){
        Copy-Item -LiteralPath (Join-Path $Package $name) -Destination $pkg -Recurse
    }
    Write-FixtureFile (Join-Path $game 'OmegaStrikers.exe') 'fixture'
    Write-FixtureFile $exe 'synthetic shipping binary'
    Write-FixtureFile $steam 'synthetic steam dll'
    # Stub process discovery in this temporary copy only. The fixture never
    # targets the live game, even if a real session happens to be running.
    $program=[IO.File]::ReadAllText($entry)
    $program=$program.Replace('Get-Process -Name', 'Get-FixtureProcess -Name')
    $program=$program.Replace('function Assert-GameClosed', 'function Get-FixtureProcess { return $false }
function Assert-GameClosed')
    # Keep package provenance and UE4SS checks intact.
    $program=$program.Replace('$installedGame -cne $gameHash',("`$installedGame -cne '"+(Get-FileHash $exe).Hash.ToLowerInvariant()+"'"))
    $program=$program.Replace('$installedSteam -cne $steamHash',("`$installedSteam -cne '"+(Get-FileHash $steam).Hash.ToLowerInvariant()+"'"))
    Write-FixtureFile $entry ($program.Replace('Get-FixtureProcess { return $false }','Get-FixtureProcess { return $true }'))
    Invoke-Fixture Install 'Close Omega Strikers'
    Write-FixtureFile $entry $program
    [IO.File]::Delete($exe)
    Invoke-Fixture Install 'Missing, empty or inaccessible game executable'
    Write-FixtureFile $exe ''
    Invoke-Fixture Install 'Missing, empty or inaccessible game executable'
    Write-FixtureFile $exe 'new game patch'
    Invoke-Fixture Preflight -warning $true
    Write-FixtureFile $exe 'synthetic shipping binary'
    Write-FixtureFile "$bin/UE4SS.dll" 'wrong'
    Invoke-Fixture Install 'Expected UE4SS'
    [IO.File]::Delete("$bin/UE4SS.dll")
    $sums="$pkg/practice/SHA256SUMS"
    $hashes=[IO.File]::ReadAllBytes($sums)
    Write-FixtureFile $sums ([IO.File]::ReadAllText($sums).Replace('mod/scripts/chat.lua','../../outside.txt'))
    Invoke-Fixture Install 'damaged'
    [IO.File]::WriteAllBytes($sums,$hashes)
    Invoke-Fixture Preflight
    Write-FixtureFile $exe 'new game patch'
    Invoke-Fixture Install -warning $true
    Assert-Fixture ([IO.File]::Exists("$base/version.json") -and [IO.File]::ReadAllText($exe) -ceq 'new game patch') 'Untested game patch warns and installs without modifying the executable'
    Write-FixtureFile $exe 'synthetic shipping binary'
    $baseRecord=Get-Content -Raw -LiteralPath "$base/.osplus-public.json"|ConvertFrom-Json
    $record=Get-Content -Raw -LiteralPath "$party/.osplus-public.json"|ConvertFrom-Json
    Assert-Fixture (@($record.files.PSObject.Properties).Count -eq 58 -and @($baseRecord.files.PSObject.Properties).Count -eq 24) '58 Practice and 24 base ownership records'
    Assert-Fixture ((Get-ChildItem -LiteralPath $pak -File).Count -eq 8) 'Seven Practice paks plus OSPlus'
    $image=Get-FixtureImage
    Invoke-Fixture Install
    Assert-Fixture ($image -ceq (Get-FixtureImage)) 'Repeated install is idempotent'
    Write-FixtureFile "$base/sidecar/config.json" 'player settings'
    $text=[IO.File]::ReadAllText($txt).Replace("`r`n","`n")
    [IO.File]::WriteAllText($txt,"AnotherOSPlus : 1`n"+$text,[Text.UTF8Encoding]::new($true))
    Invoke-Fixture Install
    $lines=[IO.File]::ReadAllText($txt)
    Assert-Fixture ($lines -cmatch '(?s)AnotherOSPlus : 1\n.*BPModLoaderMod : 1\n.*OSPlus : 1\nOSPlusPartyPractice : 1\n.*Keybinds : 1' -and [IO.File]::ReadAllBytes($txt)[0] -eq 239) 'Preserve unrelated lines, UTF-8 BOM, LF and dependency order'
    $orig=[IO.File]::ReadAllBytes($txt)
    Write-FixtureFile $txt ($lines+"OmegaStrikersExplorer : 1`n")
    Invoke-Fixture Install 'Disable OmegaStrikersExplorer'
    Write-FixtureFile $txt ($lines+"OSPlusPartyPractice : 1`n")
    Invoke-Fixture Install 'Ambiguous'
    Write-FixtureFile $txt ($lines.Replace('BPModLoaderMod : 1','BPModLoaderMod : 0'))
    Invoke-Fixture Install 'Enable BPModLoaderMod'
    [IO.File]::WriteAllBytes($txt,$orig)
    [IO.File]::Delete($steam)
    Invoke-Fixture Install 'Missing or inaccessible Steam library'
    Write-FixtureFile $steam 'wrong'
    Invoke-Fixture Install 'steam_api64\.dll'
    Write-FixtureFile $steam 'synthetic steam dll'
    $copy=[IO.File]::ReadAllBytes("$party/Scripts/main.lua")
    Write-FixtureFile "$party/Scripts/main.lua" 'modified'
    Invoke-Fixture Uninstall 'modified'
    [IO.File]::WriteAllBytes("$party/Scripts/main.lua",$copy)
    Write-FixtureFile "$pkg/practice/mod/Scripts/main.lua" 'damaged'
    Invoke-Fixture Install 'damaged'
    [IO.File]::WriteAllBytes("$pkg/practice/mod/Scripts/main.lua",$copy)
    Invoke-Fixture Uninstall
    Assert-Fixture (![IO.File]::Exists("$base/version.json") -and ![IO.File]::Exists("$party/Scripts/main.lua") -and [IO.File]::ReadAllText("$base/sidecar/config.json") -ceq 'player settings') 'Uninstall removes marker and code, preserves settings'
    Assert-Fixture ([IO.File]::ReadAllText($txt) -match 'AnotherOSPlus : 1' -and [IO.File]::ReadAllText($txt) -notmatch 'OSPlusPartyPractice') 'Uninstall preserves unrelated mods'
    Write-FixtureFile "$party/.restore/install-receipt.json" '{"state":"installed"}'
    Invoke-Fixture Install 'private'
    Write-FixtureFile "$party/.restore/install-receipt.json" '{"state":"restored"}'
    Write-FixtureFile "$party/.restore/baseline-mods.bin" 'unchanged'
    Write-FixtureFile "$pak/OSPlusPracticeUI.pak" 'other mod'
    Invoke-Fixture Install 'unmanaged'
    [IO.File]::Delete("$pak/OSPlusPracticeUI.pak")
    if($LegacyMod) {
        foreach($key in 'scripts','data','sidecar'){
            $out=Join-Path $base $key
            [void][IO.Directory]::CreateDirectory($out)
            foreach($item in Get-ChildItem -LiteralPath (Join-Path $LegacyMod $key)) {
                if($item.Name -ne 'config.json'){Copy-Item -LiteralPath $item.FullName -Destination $out -Recurse -Force}
            }
        }
        Copy-Item -LiteralPath "$LegacyMod/OSPlus.pak" -Destination $pak
        Write-FixtureFile "$base/version.json" '{"name":"OSPlus","version":"0.4.1"}'
    }
    $fault=$program.Replace('$changed.Add($step)','$changed.Add($step); if ($path -eq $marker) { throw "injected failure" }')
    Write-FixtureFile $entry $fault
    Invoke-Fixture Install 'injected failure'
    Write-FixtureFile $entry $program
    Invoke-Fixture Install
    Assert-Fixture ([IO.File]::ReadAllText("$party/.restore/baseline-mods.bin") -ceq 'unchanged' -and [IO.File]::ReadAllText("$base/sidecar/config.json") -ceq 'player settings') 'Reinstall after private restore preserves backups and config'
    if($LegacyMod) { Assert-Fixture (((Get-Content -Raw "$base/version.json"|ConvertFrom-Json).version) -ne '0.4.1') 'Upgrade from official 0.4.1' }
    Invoke-Fixture Uninstall
    Assert-Fixture ([IO.File]::ReadAllText("$party/.restore/baseline-mods.bin") -ceq 'unchanged') 'Preserve private recovery history after removal'
    # Simulate the optional UE4SS removal while retaining the custom mod list.
    foreach ($item in Get-ChildItem -File -Recurse -LiteralPath "$pkg/ue4ss-files") {
        $name=$item.FullName.Substring(("$pkg/ue4ss-files").Length+1)
        if($name -ne 'Mods\mods.txt') { [IO.File]::Delete((Join-Path $bin $name)) }
    }
    Write-FixtureFile "$bin/UE4SS-settings.ini" 'custom settings'
    Write-FixtureFile "$mods/BPModLoaderMod/load_order.txt" 'custom order'
    Write-FixtureFile "$bin/dwmapi.dll" 'unknown proxy'
    Invoke-Fixture Install 'Unrecognized runtime binary'
    [IO.File]::Delete("$bin/dwmapi.dll")
    Invoke-Fixture Install
    Assert-Fixture ([IO.File]::ReadAllText("$bin/UE4SS-settings.ini") -ceq 'custom settings' -and [IO.File]::ReadAllText("$mods/BPModLoaderMod/load_order.txt") -ceq 'custom order') 'Reinstall keeps modified settings and loader order'
    Assert-Fixture ([IO.File]::ReadAllText($txt) -match 'AnotherOSPlus : 1' -and [IO.File]::Exists("$bin/UE4SS.dll")) 'Reinstall after optional UE4SS removal preserves custom entries'
    [pscustomobject]@{passed=$checks.Count;cases=$checks;legacy=[bool]$LegacyMod;gameLaunched=$false}|ConvertTo-Json
} finally {
    if ([IO.Path]::GetFullPath($test).StartsWith($root+'\test-',[StringComparison]::OrdinalIgnoreCase) -and (Split-Path -Leaf $test) -match '^test-[0-9a-f]{32}$') {
        Remove-Item -LiteralPath $test -Recurse -Force -ErrorAction SilentlyContinue
    }
}
