#requires -Version 5.1
# Offline check for a trusted 0.5.2+ build_dist.ps1 -OutputDirectory build.
# No installer entry points, game discovery, publishing or artifact writes.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Directory,
    [Parameter(Mandatory)][string]$PakPath,
    [Parameter(Mandatory)][string]$PracticeBundle,
    [Parameter(Mandatory)][string]$TransportPath
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath "$PSScriptRoot/../..").ProviderPath
. "$repo/tools/_lib.ps1"
. "$repo/tools/release/practice_payload.ps1"
$version = (Get-Content -LiteralPath "$repo/dist/version.json" -Raw | ConvertFrom-Json).version
if ([version]$version -lt [version]'0.5.2') { throw 'Expected a dual-download candidate (0.5.2 or newer).' }

# Apply the same reviewed manifest and transport pins as the builder.
$null = Get-ReleasePracticePlan -Root $repo -Bundle $PracticeBundle -Transport $TransportPath -Version $version
$candidate = (Resolve-Path -LiteralPath $Directory).ProviderPath
$zip = Join-Path $candidate 'OSPlus.zip'
$setup = Join-Path $candidate 'OSPlus-Setup.exe'
$native = Join-Path $candidate 'native'
Invoke-External 'Public ZIP audit' {
    & python -B "$PSScriptRoot/public_release_archive.py" $zip $PracticeBundle $PakPath $TransportPath "$native/OSPlusLaunch.dll" "$native/OSPlus Setup.exe"
}

$zipHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash
$setupHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $setup).Hash
if ($setupHash -cne (Get-FileHash -Algorithm SHA256 -LiteralPath "$native/OSPlus-Setup.exe").Hash) {
    throw 'Standalone Setup differs from the native build output.'
}
$assembly = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes($setup))
$stream = $assembly.GetManifestResourceStream('OSPlus.zip')
if (!$stream) { throw 'Standalone Setup lacks the embedded ZIP.' }
$sha = [Security.Cryptography.SHA256]::Create()
try {
    if ([BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') -cne $zipHash) {
        throw 'Standalone Setup contains a different ZIP.'
    }
} finally {
    $stream.Dispose()
    $sha.Dispose()
}
Write-Ok "Verified both OSPlus $version downloads"
Write-Output "$zipHash  OSPlus.zip"
Write-Output "$setupHash  OSPlus-Setup.exe"
