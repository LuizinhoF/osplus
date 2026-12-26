[CmdletBinding()]
param(
    [string]$PakPath = "$PSScriptRoot/.codex-work/packaged/OSPlus.pak",
    [string]$PracticeBundle = "$PSScriptRoot/.codex-work/packaged/practice",
    [string]$TransportPath = "$PSScriptRoot/.codex-work/packaged/party_practice_transport.exe",
    [string]$OutputDirectory
)

$ErrorActionPreference = "Stop"

. "$PSScriptRoot\tools\_lib.ps1"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Building OSPlus Distribution Package  " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

$ROOT        = $PSScriptRoot
$DIST        = "$ROOT\dist\OSPlus"
$SIDECAR_SRC = "$ROOT\sidecar"
$SCRIPTS_SRC = "$ROOT\mod\OSPlus\scripts"
$DATA_SRC    = "$ROOT\data"
$UE4SS_SRC   = "$ROOT\ue4ss-bundle"
$ZIP_OUT     = "$ROOT\dist\OSPlus.zip"
$VERSION_SRC = "$ROOT\dist\version.json"

# Candidate builds never replace the last distribution or a previous candidate.
if ($OutputDirectory) {
    $out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
    if (Test-Path -LiteralPath $out) { throw "Use a new candidate directory: $out" }
    $DIST = Join-Path $out 'OSPlus'
    $ZIP_OUT = Join-Path $out 'OSPlus.zip'
}

if (-not (Test-Path -LiteralPath $VERSION_SRC -PathType Leaf)) {
    throw "Release manifest not found at $VERSION_SRC"
}

try {
    $releaseManifest = Get-Content -Raw -LiteralPath $VERSION_SRC | ConvertFrom-Json
} catch {
    throw "Release manifest is not valid JSON: $VERSION_SRC"
}

$releaseVersion = [string]$releaseManifest.version
if ($releaseVersion -notmatch '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$') {
    throw "Release manifest version must be a stable MAJOR.MINOR.PATCH value: '$releaseVersion'"
}

# Build from an explicit artifact, never from whichever mod is installed.
# Resolve this before cleaning dist or spending time rebuilding the sidecar.
$PAK_SRC = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($PakPath)
if (-not (Test-Path -LiteralPath $PAK_SRC -PathType Leaf) -or (Get-Item -LiteralPath $PAK_SRC).Length -eq 0) {
    throw "Packaged OSPlus.pak is missing or empty: $PAK_SRC. Cook and run ue-assets/package_logicmod.ps1 first, or supply -PakPath."
}
if ($PAK_SRC -match '(?i)[\\/]Content[\\/]Paks(?:[\\/]|$)') {
    throw 'PakPath must be a standalone build artifact, outside the game Content/Paks directory.'
}
if ($PAK_SRC.StartsWith(([IO.Path]::GetFullPath($DIST) + [IO.Path]::DirectorySeparatorChar), [StringComparison]::OrdinalIgnoreCase)) {
    throw 'PakPath must be outside dist/OSPlus, which this build replaces.'
}
Write-Ok "Pak input: $PAK_SRC"
$includePractice = [version]$releaseVersion -ge [version]'0.5.0'
$includeSetup = [version]$releaseVersion -ge [version]'0.5.2'
if ($includePractice) {
    if (-not (Test-Path -LiteralPath $PracticeBundle -PathType Container)) {
        throw 'Free Practice requires a reviewed schema 20 bundle. Supply -PracticeBundle and -TransportPath.'
    }
    . "$PSScriptRoot/tools/release/practice_payload.ps1"
    $practice = Get-ReleasePracticePlan -Root $ROOT -Bundle $PracticeBundle -Transport $TransportPath -Version $releaseVersion
    $distPrefix = [IO.Path]::GetFullPath($DIST) + [IO.Path]::DirectorySeparatorChar
    foreach ($file in $practice.Files) {
        if ($file.Source.StartsWith($distPrefix,[StringComparison]::OrdinalIgnoreCase)) {
            throw 'Practice input must be outside the distribution staging directory.'
        }
    }
}

function Convert-ToSignedZipAttributes {
    param([Parameter(Mandatory=$true)][int]$UnixMode)

    $shifted = ([uint32]$UnixMode) -shl 16
    return [BitConverter]::ToInt32([BitConverter]::GetBytes($shifted), 0)
}

function Convert-FileToLf {
    param([Parameter(Mandatory=$true)][string]$Path)

    $text = [System.IO.File]::ReadAllText($Path)
    $text = $text -replace "`r`n", "`n" -replace "`r", "`n"
    [System.IO.File]::WriteAllText($Path, $text, [System.Text.UTF8Encoding]::new($false))
}

function Get-RelativeZipPath {
    param(
        [Parameter(Mandatory=$true)][string]$Root,
        [Parameter(Mandatory=$true)][string]$Path
    )

    $rootPath = (Resolve-Path $Root).Path.TrimEnd("\", "/")
    $fullPath = (Resolve-Path $Path).Path
    return $fullPath.Substring($rootPath.Length).TrimStart("\", "/").Replace("\", "/")
}

function Set-ZipCentralDirectoryUnixHost {
    param([Parameter(Mandatory=$true)][string]$Path)

    $bytes = [System.IO.File]::ReadAllBytes($Path)
    $minEocdLength = 22
    $maxCommentLength = 65535
    $searchStart = [Math]::Max(0, $bytes.Length - $minEocdLength - $maxCommentLength)
    $eocdOffset = -1

    for ($i = $bytes.Length - $minEocdLength; $i -ge $searchStart; $i--) {
        if ($bytes[$i] -eq 0x50 -and $bytes[$i + 1] -eq 0x4b -and $bytes[$i + 2] -eq 0x05 -and $bytes[$i + 3] -eq 0x06) {
            $eocdOffset = $i
            break
        }
    }

    if ($eocdOffset -lt 0) {
        throw "Could not find ZIP end-of-central-directory record in $Path"
    }

    $entryCount = [BitConverter]::ToUInt16($bytes, $eocdOffset + 10)
    $centralDirectoryOffset = [BitConverter]::ToUInt32($bytes, $eocdOffset + 16)
    if ($centralDirectoryOffset -eq [uint32]::MaxValue -or $entryCount -eq [uint16]::MaxValue) {
        throw "ZIP64 central-directory metadata is not supported by this packaging helper"
    }

    $offset = [int64]$centralDirectoryOffset
    for ($entryIndex = 0; $entryIndex -lt $entryCount; $entryIndex++) {
        if ($bytes[$offset] -ne 0x50 -or $bytes[$offset + 1] -ne 0x4b -or $bytes[$offset + 2] -ne 0x01 -or $bytes[$offset + 3] -ne 0x02) {
            throw "Invalid ZIP central-directory entry at offset $offset"
        }

        # PowerShell/.NET creates Windows-hosted zip entries. Mark central
        # directory entries as Unix-hosted so unzip honors the mode bits.
        # See docs/learnings/linux-zip-executable-metadata.md.
        $bytes[$offset + 5] = 3

        $nameLength = [BitConverter]::ToUInt16($bytes, $offset + 28)
        $extraLength = [BitConverter]::ToUInt16($bytes, $offset + 30)
        $commentLength = [BitConverter]::ToUInt16($bytes, $offset + 32)
        $offset += 46 + $nameLength + $extraLength + $commentLength
    }

    [System.IO.File]::WriteAllBytes($Path, $bytes)
}

function New-DistributionZip {
    param(
        [Parameter(Mandatory=$true)][string]$SourceDir,
        [Parameter(Mandatory=$true)][string]$OutputZip
    )

    Add-Type -AssemblyName System.IO.Compression

    if (Test-Path $OutputZip) { Remove-Item $OutputZip -Force }

    $fileMode0644 = 33188
    $fileMode0755 = 33261
    $dirMode0755 = 16877

    $zipFile = [System.IO.File]::Open($OutputZip, [System.IO.FileMode]::CreateNew)
    $zip = [System.IO.Compression.ZipArchive]::new($zipFile, [System.IO.Compression.ZipArchiveMode]::Create)

    try {
        Get-ChildItem -Path $SourceDir -Recurse -Directory -Force | Sort-Object FullName | ForEach-Object {
            $entryName = (Get-RelativeZipPath -Root $SourceDir -Path $_.FullName).TrimEnd("/") + "/"
            $entry = $zip.CreateEntry($entryName, [System.IO.Compression.CompressionLevel]::NoCompression)
            $entry.LastWriteTime = $_.LastWriteTime
            $entry.ExternalAttributes = Convert-ToSignedZipAttributes -UnixMode $dirMode0755
        }

        Get-ChildItem -Path $SourceDir -Recurse -File -Force | Sort-Object FullName | ForEach-Object {
            $entryName = Get-RelativeZipPath -Root $SourceDir -Path $_.FullName
            $entry = $zip.CreateEntry($entryName, [System.IO.Compression.CompressionLevel]::Optimal)
            $entry.LastWriteTime = $_.LastWriteTime

            $unixMode = $fileMode0644
            if ($_.Extension -ieq ".sh" -or $_.Extension -ieq ".exe") {
                $unixMode = $fileMode0755
            }
            $entry.ExternalAttributes = Convert-ToSignedZipAttributes -UnixMode $unixMode

            $input = [System.IO.File]::OpenRead($_.FullName)
            $output = $entry.Open()
            try {
                $input.CopyTo($output)
            } finally {
                $output.Dispose()
                $input.Dispose()
            }
        }
    } finally {
        $zip.Dispose()
        $zipFile.Dispose()
    }

    Set-ZipCentralDirectoryUnixHost -Path $OutputZip
}

# ---------------------------------------------------------------------------
# 1. Clean dist folder
# ---------------------------------------------------------------------------

Write-Step "[1/7] Cleaning dist folder"
try {
    $resolvedDist = [IO.Path]::GetFullPath($DIST)
    if (-not $OutputDirectory -and $resolvedDist -ne [IO.Path]::GetFullPath((Join-Path $ROOT 'dist/OSPlus'))) {
        throw 'Refusing to clean a directory outside the expected dist/OSPlus output.'
    }
    if (-not $OutputDirectory -and (Test-Path -LiteralPath $resolvedDist)) { Remove-Item -LiteralPath $resolvedDist -Recurse -Force -ErrorAction Stop }
    Write-Ok "Dist folder cleaned"
} catch {
    throw "Could not prepare a clean distribution directory: $_"
}
New-Item -Path "$DIST\mod\scripts"  -ItemType Directory -Force | Out-Null
New-Item -Path "$DIST\mod\sidecar"  -ItemType Directory -Force | Out-Null
New-Item -Path "$DIST\mod\data\emotes" -ItemType Directory -Force | Out-Null
New-Item -Path "$DIST\mod\data\localization\screens" -ItemType Directory -Force | Out-Null

# ---------------------------------------------------------------------------
# 2. Copy Lua scripts
# ---------------------------------------------------------------------------

Write-Step "[2/7] Copying Lua scripts"
$SCRIPT_EXCLUDE_PATTERNS = @(
    "swap_test_*.lua",
    "probe_*.lua",
    "practice_*.lua",
    "game_content_catalog*.lua"
)
Get-ChildItem "$SCRIPTS_SRC\*.lua" -File |
    Where-Object {
        $name = $_.Name
        -not ($SCRIPT_EXCLUDE_PATTERNS | Where-Object { $name -like $_ })
    } |
    Copy-Item -Destination "$DIST\mod\scripts\" -Force
$luaCount = (Get-ChildItem "$DIST\mod\scripts\*.lua").Count
Write-Ok "Copied $luaCount Lua scripts"

Copy-Item "$DATA_SRC\emotes\*.json" "$DIST\mod\data\emotes\" -Force
Copy-Item "$DATA_SRC\localization\screens\*.json" "$DIST\mod\data\localization\screens\" -Force
$dataCount = (Get-ChildItem "$DIST\mod\data\*.json" -Recurse).Count
Write-Ok "Copied $dataCount data file(s)"

# ---------------------------------------------------------------------------
# 3. Build sidecar exe
# ---------------------------------------------------------------------------

Write-Step "[3/7] Building sidecar exe"

if ($includePractice) {
    # The reviewed setup-sharing sidecar is part of the 64 verified files.
    # It is copied once, with the rest of the Practice plan, below.
    Write-Ok "Using prebuilt OSPlus.exe from the verified Practice bundle"
} else {
Push-Location $SIDECAR_SRC
# npm/esbuild/postject emit informational lines on stderr that PS treats as
# errors when $ErrorActionPreference = Stop. Switch to Continue around the
# tool calls; restore on the way out via finally.
$prevPref = $ErrorActionPreference
$ErrorActionPreference = "Continue"
try {
    & npm install --silent 2>&1 | Where-Object { $_ -notmatch "^npm warn" }

    & npx esbuild index.js --bundle --platform=node --outfile=bundle.js 2>&1 | Where-Object { $_ -notmatch "^$" }
    if (-not (Test-Path "bundle.js")) { throw "esbuild failed" }

    & node --experimental-sea-config sea-config.json 2>&1 | Write-Host
    if (-not (Test-Path "sea-prep.blob")) { throw "SEA config failed" }

    $nodeExe = (Get-Command node).Source
    Copy-Item $nodeExe "OSPlus.exe" -Force

    & npx postject OSPlus.exe NODE_SEA_BLOB sea-prep.blob --sentinel-fuse NODE_SEA_FUSE_fce680ab2cc467b6e072b8b5df1996b2 --overwrite 2>&1 | Write-Host
    if (-not (Test-Path "OSPlus.exe")) { throw "postject failed" }

    Write-Ok "Sidecar exe built"
} finally {
    $ErrorActionPreference = $prevPref
    Pop-Location
}

Copy-Item "$SIDECAR_SRC\OSPlus.exe"          "$DIST\mod\sidecar\" -Force
}
Copy-Item "$SIDECAR_SRC\launch_hidden.vbs"   "$DIST\mod\sidecar\" -Force

# Default config — points at the production OSPlus relay. Users who want
# to run their own relay can edit this post-install (or before, by editing
# this script and rebuilding).
$configJson = @{ relay_url = "wss://play-osplus.duckdns.org" } | ConvertTo-Json
[System.IO.File]::WriteAllText("$DIST\mod\sidecar\config.json", $configJson)

Write-Ok "Copied exe + launcher + config.json"

# ---------------------------------------------------------------------------
# 4. Copy pak file (rename to OSPlus.pak in dist regardless of source name)
# ---------------------------------------------------------------------------

Write-Step "[4/7] Copying pak"
Copy-Item -LiteralPath $PAK_SRC -Destination "$DIST\mod\OSPlus.pak" -Force
Write-Ok "Copied packaged OSPlus.pak"

# ---------------------------------------------------------------------------
# 5. Copy bundled UE4SS (flat layout — DLLs + Mods folder)
# ---------------------------------------------------------------------------

Write-Step "[5/7] Copying UE4SS bundle"
if (Test-Path $UE4SS_SRC) {
    Copy-Item "$UE4SS_SRC" "$DIST\ue4ss-files" -Recurse -Force
    $ue4ssSize = [math]::Round((Get-ChildItem "$DIST\ue4ss-files" -Recurse -File | Measure-Object Length -Sum).Sum / 1MB, 2)
    Write-Ok "Copied UE4SS bundle ($ue4ssSize MB)"
} else {
    Write-Fail "UE4SS bundle not found at $UE4SS_SRC"
    throw "Missing ue4ss-bundle/ — run setup first"
}

# ---------------------------------------------------------------------------
# 6. Copy installers, updater, README.txt, and release manifest
# ---------------------------------------------------------------------------

Write-Step "[6/7] Copying installers + updater + README + version manifest"
Copy-Item "$ROOT\dist\install.bat" "$DIST\" -Force
Copy-Item "$ROOT\dist\install.sh"  "$DIST\" -Force
Copy-Item "$ROOT\dist\uninstall.bat" "$DIST\" -Force
Copy-Item "$ROOT\dist\uninstall.sh"  "$DIST\" -Force
Copy-Item "$ROOT\dist\update.bat" "$DIST\" -Force
Copy-Item "$ROOT\dist\update.ps1" "$DIST\" -Force
Copy-Item "$ROOT\dist\update.sh"  "$DIST\" -Force
Copy-Item "$ROOT\dist\README.txt"  "$DIST\" -Force
Copy-Item $VERSION_SRC "$DIST\version.json" -Force
if ($includePractice) {
    Copy-Item -LiteralPath "$ROOT/dist/practice.ps1","$ROOT/dist/practice.py" -Destination $DIST
    Write-ReleasePracticePayload -Plan $practice -Destination $DIST
}
if ($includeSetup) {
    . "$PSScriptRoot/tools/release/windows_components.ps1"
    $outputRoot = [IO.Path]::GetDirectoryName($ZIP_OUT)
    $components = if ($OutputDirectory) { Join-Path $outputRoot 'native' }
        else { Join-Path $ROOT '.codex-work/packaged/windows' }
    [void][IO.Directory]::CreateDirectory($components)
    New-SetupIcon "$components/OSPlus.ico"
    Build-OSPlusLauncher $components
    Build-OSPlusSetup $components "$DIST/practice.ps1" $releaseVersion
    Copy-Item -LiteralPath "$components/OSPlus Setup.exe" -Destination $DIST
    Copy-Item -LiteralPath "$components/OSPlusLaunch.dll" -Destination "$DIST/mod/sidecar"
    $digest = (Get-FileHash -LiteralPath "$components/OSPlusLaunch.dll" -Algorithm SHA256).Hash.ToLowerInvariant()
    [IO.File]::WriteAllText("$DIST/launch.sha256",$digest + "`n",[Text.Encoding]::ASCII)
}
Convert-FileToLf "$DIST\install.sh"
Convert-FileToLf "$DIST\uninstall.sh"
Convert-FileToLf "$DIST\update.sh"
Write-Ok "Copied installers + updater + README.txt + version.json"

# ---------------------------------------------------------------------------
# 7. Zip everything
# ---------------------------------------------------------------------------

Write-Step "[7/7] Zipping dist"
if ($OutputDirectory -and (Test-Path -LiteralPath $ZIP_OUT)) { throw 'Unexpected candidate archive already present.' }
New-DistributionZip -SourceDir $DIST -OutputZip $ZIP_OUT
if ($includeSetup) {
    Build-OSPlusSetup $components "$DIST/practice.ps1" $releaseVersion $ZIP_OUT
    Copy-Item -LiteralPath "$components/OSPlus-Setup.exe" -Destination $outputRoot -Force
    Write-Ok "Windows standalone installer: $outputRoot\OSPlus-Setup.exe"
}
$zipSize = [math]::Round((Get-Item $ZIP_OUT).Length / 1MB, 2)
Write-Ok "Created $ZIP_OUT ($zipSize MB)"

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host " Build complete!" -ForegroundColor Green
Write-Host " Version: $releaseVersion" -ForegroundColor Cyan
Write-Host " Zip: $ZIP_OUT" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

Write-Host ""
Write-Host "Contents:" -ForegroundColor White
Get-ChildItem $DIST -Recurse -File | ForEach-Object {
    $rel = $_.FullName.Substring($DIST.Length + 1)
    $size = [math]::Round($_.Length / 1KB, 1)
    Write-Host "  $rel ($size KB)"
}
