[CmdletBinding(SupportsShouldProcess)]
param(
    # Supplying a pak performs only pak installation, preserving Lua/data.
    # Invoking without PakPath retains the existing Lua/data sync behavior.
    [string]$PakPath,
    [string]$GamePath = 'F:\SteamLibrary\steamapps\common\OmegaStrikers'
)

$ErrorActionPreference = "Stop"

. "$PSScriptRoot\tools\_lib.ps1"

$SRC  = "$PSScriptRoot\mod\OSPlus\scripts"
$DATA_SRC = "$PSScriptRoot\data"
$gameRoot = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($GamePath).TrimEnd('\', '/')
# UE4SS in this install is rooted directly at Binaries\Win64\Mods (not the older
# Binaries\Win64\ue4ss\Mods layout). If you migrate to a different UE4SS build
# that uses the nested layout again, update this path. The cooked .pak target
# is unrelated and lives under Content\Paks\LogicMods\OSPlus.pak.
$DEST = Join-Path $gameRoot 'OmegaStrikers/Binaries/Win64/Mods/OSPlus/Scripts'
$DATA_DEST = [IO.Path]::GetFullPath((Join-Path $gameRoot 'OmegaStrikers/Binaries/Win64/Mods/OSPlus/data'))

if ($PSBoundParameters.ContainsKey('PakPath')) {
    $PakPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($PakPath)
    if (-not (Test-Path -LiteralPath $PakPath -PathType Leaf) -or (Get-Item -LiteralPath $PakPath).Length -eq 0) {
        throw 'PakPath must point to a nonempty packaged OSPlus.pak.'
    }
    $sourcePak = (Get-Item -LiteralPath $PakPath).FullName
    if ([IO.Path]::GetFileName($sourcePak) -ine 'OSPlus.pak') {
        throw 'This command installs production OSPlus.pak only. Private test bundles use their own installer.'
    }
    $gameExecutable = Join-Path $gameRoot 'OmegaStrikers/Binaries/Win64/OmegaStrikers-Win64-Shipping.exe'
    $pakDirectory = [IO.Path]::GetFullPath((Join-Path $gameRoot 'OmegaStrikers/Content/Paks/LogicMods'))
    if (-not (Test-Path -LiteralPath $gameExecutable -PathType Leaf) -or -not (Test-Path -LiteralPath $pakDirectory -PathType Container)) {
        throw 'GamePath must be an existing Omega Strikers installation with LogicMods enabled.'
    }
    $targetPak = Join-Path $pakDirectory 'OSPlus.pak'
    if ($sourcePak -match '(?i)[\\/]Content[\\/]Paks(?:[\\/]|$)') { throw 'PakPath must be a standalone artifact, not an installed pak.' }
    if (-not $PSCmdlet.ShouldProcess($targetPak, "Install pak only from $sourcePak (preserve previous pak)")) { return }
    $running = @(Get-Process -Name 'OmegaStrikers*', 'party_practice_transport' -ErrorAction SilentlyContinue)
    if ($running.Count -gt 0) {
        throw 'Close Omega Strikers and its party Practice connection helper before replacing a pak.'
    }
    $sourceHash = (Get-FileHash -LiteralPath $sourcePak -Algorithm SHA256).Hash
    if ((Test-Path -LiteralPath $targetPak) -and (Get-FileHash -LiteralPath $targetPak -Algorithm SHA256).Hash -eq $sourceHash) {
        Write-Ok 'Installed OSPlus.pak already matches the artifact; no files changed.'
        return
    }
    $temporaryPak = Join-Path $pakDirectory ('.OSPlus-' + [guid]::NewGuid().ToString('N') + '.tmp')
    try {
        Copy-Item -LiteralPath $sourcePak -Destination $temporaryPak
        if ((Get-FileHash -LiteralPath $temporaryPak -Algorithm SHA256).Hash -ne $sourceHash) { throw 'Pak copy verification failed.' }
        if (Test-Path -LiteralPath $targetPak) {
            $backupDirectory = Join-Path $PSScriptRoot '.codex-work/deploy-backups'
            [IO.Directory]::CreateDirectory($backupDirectory) | Out-Null
            $backupPak = Join-Path $backupDirectory ('OSPlus-' + [guid]::NewGuid().ToString('N') + '.pak')
            Copy-Item -LiteralPath $targetPak -Destination $backupPak
            if ((Get-FileHash -LiteralPath $backupPak).Hash -ne (Get-FileHash -LiteralPath $targetPak).Hash) { throw 'Previous pak backup verification failed.' }
            [IO.File]::Replace($temporaryPak, $targetPak, [NullString]::Value)
            Write-Ok "Previous pak preserved at $backupPak"
        } else {
            [IO.File]::Move($temporaryPak, $targetPak)
        }
        Write-Ok "Installed $targetPak; Lua/data files unchanged."
    } finally {
        if (Test-Path -LiteralPath $temporaryPak) { Remove-Item -LiteralPath $temporaryPak -Force }
    }
    return
}

if (-not (Test-Path $DEST)) {
    Write-Fail "Game-side mod folder does not exist:"
    Write-Host "  $DEST" -ForegroundColor Red
    Write-Host ""
    Write-Warn2 "Did you rename the folder in your game install? See docs/UE_PROJECT_MIGRATION.md"
    exit 1
}

$sidecarDirectory = Join-Path (Split-Path -Parent $DEST) 'sidecar'
if ((Test-Path -LiteralPath (Join-Path $sidecarDirectory 'OSPlus.exe') -PathType Leaf) -and
    !(Test-Path -LiteralPath (Join-Path $sidecarDirectory 'OSPlusLaunch.dll') -PathType Leaf)) {
    throw 'Missing OSPlusLaunch.dll. Install the complete OSPlus 0.5.2 or newer package before syncing Lua. No scripts were changed.'
}

$SCRIPT_EXCLUDE_PATTERNS = @(
    "swap_test_*.lua",
    "probe_*.lua"
)
$files = Get-ChildItem "$SRC\*.lua" | Where-Object {
    $name = $_.Name
    -not ($SCRIPT_EXCLUDE_PATTERNS | Where-Object { $name -like $_ })
}
if (-not $PSCmdlet.ShouldProcess($gameRoot, 'Sync OSPlus Lua scripts and data only')) { return }
Get-ChildItem "$DEST\*.lua" -File -ErrorAction SilentlyContinue | Remove-Item -Force
foreach ($f in $files) {
    Copy-Item $f.FullName "$DEST\$($f.Name)" -Force
}
$dataCopies = @(
    @{ Source = "$DATA_SRC\emotes\*.json"; Dest = "$DATA_DEST\emotes"; Label = "data\emotes" },
    @{ Source = "$DATA_SRC\localization\screens\*.json"; Dest = "$DATA_DEST\localization\screens"; Label = "data\localization\screens" }
)
foreach ($copy in $dataCopies) {
    $dataTarget = [IO.Path]::GetFullPath($copy.Dest)
    if (-not $dataTarget.StartsWith($DATA_DEST + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Refusing to replace a data directory outside the installed OSPlus data directory.'
    }
    if (Test-Path $copy.Dest) {
        Remove-Item -LiteralPath $dataTarget -Recurse -Force
    }
    New-Item -Path $copy.Dest -ItemType Directory -Force | Out-Null
    Copy-Item $copy.Source "$($copy.Dest)\" -Force
}
Write-Ok "Deployed $($files.Count) files to game directory."
foreach ($f in $files) { Write-Host "  $($f.Name)" }
Write-Ok "Deployed data files to game directory."
foreach ($copy in $dataCopies) {
    Get-ChildItem $copy.Source | ForEach-Object { Write-Host "  $($copy.Label)\$($_.Name)" }
}
