[CmdletBinding(SupportsShouldProcess)]
param(
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_]*$')]
    [string]$ModName = 'OSPlus',
    [string]$OutputPath,
    [string]$CookedDirectory,
    # Override only with another source-built UE 5.1.0 UnrealPak.
    [string]$UnrealPakPath = 'F:\UE510\UnrealEngine-5.1.0-release\Engine\Binaries\Win64\UnrealPak.exe'
)

$ErrorActionPreference = "Stop"

. "$PSScriptRoot\..\tools\_lib.ps1"

if (-not $CookedDirectory) {
    $CookedDirectory = "F:\Omegamod\OmegaStonkers 5.1\Saved\Cooked\Windows\OmegaStonkers\Content\Mods\$ModName"
}
if (-not $OutputPath) {
    $OutputPath = Join-Path $PSScriptRoot "../.codex-work/packaged/$ModName.pak"
}
$UNREALPAK      = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($UnrealPakPath)
$COOKED_DIR     = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($CookedDirectory).TrimEnd('\', '/')
$COOKED_LEGACY  = "F:\Omegamod\OmegaStonkers 5.1\Saved\Cooked\Windows\OmegaStonkers\Content\Mods\OmegaStrikersMod"
$OUTPUT_PAK     = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPath)
if ($OUTPUT_PAK -match '(?i)[\\/]Content[\\/]Paks(?:[\\/]|$)') {
    throw 'Packaging produces a standalone artifact. Use an output outside Content/Paks, then install it separately.'
}
if ([IO.Path]::GetExtension($OUTPUT_PAK) -ine '.pak') {
    throw 'OutputPath must name a .pak file.'
}
if ($OUTPUT_PAK.StartsWith($COOKED_DIR + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'OutputPath must be outside the cooked input directory.'
}

if (-not (Test-Path $UNREALPAK)) {
    Write-Fail "UnrealPak not found: $UNREALPAK"
    exit 1
}
if (-not (Test-Path $COOKED_DIR)) {
    if ($ModName -eq 'OSPlus' -and (Test-Path $COOKED_LEGACY)) {
        Write-Fail "Cooked content not found at the new path"
        Write-Host @"
    Expected: $COOKED_DIR
    Found legacy:    $COOKED_LEGACY

    You probably need to do the UE Editor migration (rename
    Content/Mods/OmegaStrikersMod -> OSPlus, then re-cook).
    See: docs/UE_PROJECT_MIGRATION.md
"@                  -ForegroundColor Yellow
        exit 1
    }
    Write-Fail "Cooked content not found: $COOKED_DIR (cook the project first)"
    exit 1
}

Write-Step "Packaging LogicMod ($ModName cooked assets)"
Write-Host "    Cooked dir : $COOKED_DIR"
Write-Host "    Output pak : $OUTPUT_PAK"

$EXCLUDED_RELATIVE_PATTERNS = @(
    "_Scratch/*",
    "*/_Scratch/*",
    "CustomPings/UI/Test.*",
    "CustomPings/UI/WBP_Chat.*",
    "CustomPings/UI/WBP_Chat2.*",
    "CustomPings/UI/WBP_Chat_Nofunc.*",
    "CustomPings/Textures/PingTest.*",
    "CustomPings/Textures/PingTest_HLOD0_Instancing.*"
)

function Test-ExcludedCookedAsset {
    param([string]$RelativePath)

    if ($ModName -ne 'OSPlus') { return $false }
    foreach ($pattern in $EXCLUDED_RELATIVE_PATTERNS) {
        if ($RelativePath -like $pattern) {
            return $true
        }
    }
    return $false
}

$lines = @()
$excluded = @()
$files = Get-ChildItem -LiteralPath $COOKED_DIR -Recurse -File | Sort-Object FullName
foreach ($f in $files) {
    $relativePath = $f.FullName.Substring($COOKED_DIR.Length).TrimStart("\")
    $relativePakPath = $relativePath -replace "\\", "/"
    if (Test-ExcludedCookedAsset $relativePakPath) {
        $excluded += $relativePakPath
        continue
    }
    $mountPath = "../../../OmegaStrikers/Content/Mods/$ModName/$relativePath"
    $mountPath = $mountPath -replace "\\", "/"
    $lines += "`"$($f.FullName)`" `"$mountPath`""
}

if ($lines.Count -eq 0) {
    Write-Fail "No files to package"
    exit 1
}

Write-Ok "Found $($lines.Count) files"
if ($excluded.Count -gt 0) {
    Write-Host "    Excluded $($excluded.Count) scratch/prototype cooked files" -ForegroundColor DarkGray
    foreach ($e in $excluded) { Write-Host "      - $e" -ForegroundColor DarkGray }
}
foreach ($l in $lines) { Write-Host "    $l" -ForegroundColor DarkGray }

if (-not $PSCmdlet.ShouldProcess($OUTPUT_PAK, "Package $($lines.Count) cooked $ModName assets")) {
    return
}

$outputDirectory = [IO.Path]::GetDirectoryName($OUTPUT_PAK)
[IO.Directory]::CreateDirectory($outputDirectory) | Out-Null
$temporaryStem = Join-Path $outputDirectory ('.' + $ModName + '-' + [guid]::NewGuid().ToString('N'))
$temporaryPak = $temporaryStem + '.pak'
$responseFile = $temporaryStem + '.txt'
try {
    # BOM-free UTF-8 preserves non-ASCII contributor paths and avoids a BOM
    # being interpreted as part of the first quoted filename.
    [IO.File]::WriteAllLines($responseFile, [string[]]$lines, [Text.UTF8Encoding]::new($false))
    Write-Step "Running UnrealPak"
    & $UNREALPAK $temporaryPak "-Create=$responseFile"
    if ($LASTEXITCODE -ne 0) { throw "UnrealPak failed (exit code: $LASTEXITCODE)" }
    if (-not (Test-Path -LiteralPath $temporaryPak -PathType Leaf) -or (Get-Item -LiteralPath $temporaryPak).Length -eq 0) {
        throw 'UnrealPak did not produce a nonempty pak.'
    }
    # Same-directory promotion keeps the previous artifact intact on failure.
    if (Test-Path -LiteralPath $OUTPUT_PAK) {
        [IO.File]::Replace($temporaryPak, $OUTPUT_PAK, [NullString]::Value)
    } else {
        [IO.File]::Move($temporaryPak, $OUTPUT_PAK)
    }
    Write-Ok "Pak: $OUTPUT_PAK ($((Get-Item -LiteralPath $OUTPUT_PAK).Length) bytes)"
    Write-Host "    Assets mount at /Game/Mods/$ModName/" -ForegroundColor Cyan
} finally {
    foreach ($temporaryFile in @($temporaryPak, $responseFile)) {
        if (Test-Path -LiteralPath $temporaryFile) { Remove-Item -LiteralPath $temporaryFile -Force }
    }
}
