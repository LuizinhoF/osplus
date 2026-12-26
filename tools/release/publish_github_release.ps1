[CmdletBinding()]
param(
    [string]$Repo = "LuizinhoF/osplus",
    [string]$ManifestPath = "$PSScriptRoot\..\..\dist\version.json",
    [switch]$SkipBuild,
    [string]$ArchivePath,
    [ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$ArchiveSha256,
    [ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$SetupSha256,
    [switch]$Draft,
    [switch]$Prerelease,
    [switch]$AllowNonMain,
    [string]$NotesPath
)

$ErrorActionPreference = "Stop"

. "$PSScriptRoot\..\_lib.ps1"

$ROOT = Resolve-Path "$PSScriptRoot\..\.."
$manifest = Get-Content -Raw $ManifestPath | ConvertFrom-Json
$version = [string]$manifest.version
$assetName = [string]$manifest.release_asset
$tagName = "v$version"
$zipPath = Join-Path $ROOT "dist\$assetName"

if (-not $version) {
    throw "dist/version.json is missing a version."
}

if (-not $assetName) {
    throw "dist/version.json is missing release_asset."
}

if ($PSBoundParameters.ContainsKey("ArchivePath") -or $PSBoundParameters.ContainsKey("ArchiveSha256")) {
    if (-not ($SkipBuild -and $ArchivePath -and $ArchiveSha256)) {
        throw "Use -SkipBuild, -ArchivePath and -ArchiveSha256 together for a verified candidate."
    }
    $file = Get-Item -LiteralPath $ArchivePath
    if ($file.PSProvider.Name -ne "FileSystem" -or $file.PSIsContainer -or $file.Name -cne $assetName) {
        throw "Expected a file named $assetName."
    }
    $zipPath = $file.FullName
    if ((Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash -ne $ArchiveSha256) {
        throw "Release archive differs from the reviewed candidate."
    }
}

$releaseBody = @"
OSPlus $version

Assets:
- $assetName

Install/update instructions are in README.md and docs/ops/github-release-distribution.md.
"@

if ($PSBoundParameters.ContainsKey("NotesPath")) {
    if ([string]::IsNullOrWhiteSpace($NotesPath)) {
        throw "NotesPath must point to a nonempty UTF-8 Markdown file."
    }
    $notesFile = Get-Item -LiteralPath $NotesPath
    if ($notesFile.PSProvider.Name -ne "FileSystem" -or $notesFile.PSIsContainer) {
        throw "Release notes must be a file: $NotesPath"
    }
    # Read bytes with strict UTF-8 decoding: Windows PowerShell's default text
    # encoding can corrupt Portuguese, and BOM auto-detection can accept UTF-16.
    $notesEncoding = [System.Text.UTF8Encoding]::new($false, $true)
    $releaseBody = $notesEncoding.GetString([System.IO.File]::ReadAllBytes($notesFile.FullName))
    if ($releaseBody.Length -gt 0 -and $releaseBody[0] -eq [char]0xFEFF) {
        $releaseBody = $releaseBody.Substring(1)
    }
    if ([string]::IsNullOrWhiteSpace($releaseBody)) {
        throw "Release notes must not be empty: $NotesPath"
    }
}

$token = $env:GH_TOKEN
if (-not $token) { $token = $env:GITHUB_TOKEN }
if (-not $token) {
    throw "Set GH_TOKEN or GITHUB_TOKEN to a GitHub token with repo release permissions."
}

$branch = (& git -C $ROOT branch --show-current).Trim()
if ($branch -ne "main" -and -not $AllowNonMain) {
    throw "Releases must be published from main. Current branch: $branch"
}

$status = (& git -C $ROOT status --porcelain)
if ($status) {
    throw "Working tree is dirty. Commit or stash changes before publishing a release."
}

$commit = (& git -C $ROOT rev-parse HEAD).Trim()

if (-not $SkipBuild) {
    Write-Step "Building distribution package"
    Invoke-External "build_dist.ps1" {
        & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $ROOT "build_dist.ps1")
    }
}

$setupName = 'OSPlus-Setup.exe'
$setupPath = Join-Path ([IO.Path]::GetDirectoryName($zipPath)) $setupName
$withSetup = [version]$version -ge [version]'0.5.2'
if ($withSetup) {
    if (!(Test-Path -LiteralPath $setupPath -PathType Leaf)) { throw "Missing $setupName" }
    if ($SkipBuild -and !$SetupSha256) { throw "Supply the reviewed -SetupSha256 for $setupName." }
    if ($SetupSha256 -and (Get-FileHash -LiteralPath $setupPath -Algorithm SHA256).Hash -ne $SetupSha256) {
        throw 'Windows Setup differs from the reviewed candidate.'
    }
    # Verify the embedded ZIP without starting the installer.
    $assembly = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes($setupPath))
    $stream = $assembly.GetManifestResourceStream('OSPlus.zip')
    if (!$stream) { throw "Missing embedded OSPlus.zip in $setupName" }
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $embedded = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') }
    finally { $sha.Dispose(); $stream.Dispose() }
    if ($embedded -cne (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash) {
        throw 'The standalone setup contains a different OSPlus.zip.'
    }
}

if (-not (Test-Path $zipPath)) {
    throw "Release zip not found: $zipPath"
}

Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
try {
    if ([version]$version -ge [version]'0.5.0') {
        $required = @('install.bat','install.sh','practice.ps1','practice.py','practice/SHA256SUMS',
                      'practice/bundle-manifest.json','practice/mod/Scripts/main.lua',
                      'practice/mod/native/party_practice_transport.exe','mod/sidecar/OSPlus.exe',
                      'mod/OSPlus.pak','practice/pak/OSPlusPracticeUI.pak')
        if ([version]$version -ge [version]'0.5.2') {
            $required += 'OSPlus Setup.exe','mod/sidecar/OSPlusLaunch.dll','launch.sha256'
        }
        foreach ($name in $required) {
            if (-not $archive.GetEntry($name) -or $archive.GetEntry($name).Length -eq 0) {
                throw "Incomplete release archive. Missing or empty $name."
            }
        }
        if ([version]$version -ge [version]'0.5.2') {
            if ($archive.GetEntry('launch.sha256').Length -notin 65,66) { throw 'Malformed release launcher checksum.' }
            $dll = $archive.GetEntry('mod/sidecar/OSPlusLaunch.dll').Open()
            $sha = [Security.Cryptography.SHA256]::Create()
            try { $digest = [BitConverter]::ToString($sha.ComputeHash($dll)).Replace('-','').ToLowerInvariant() }
            finally { $sha.Dispose(); $dll.Dispose() }
            $reader = [IO.StreamReader]::new($archive.GetEntry('launch.sha256').Open(),[Text.Encoding]::ASCII,$false)
            try {
                if ($reader.ReadToEnd() -cnotmatch ("\A" + $digest + "\r?\n\z")) {
                    throw 'Release launcher checksum mismatch.'
                }
            } finally { $reader.Dispose() }
        }
    }
    $versionEntry = $archive.GetEntry("version.json")
    if (-not $versionEntry) {
        throw "Release zip is missing version.json at its root."
    }

    $reader = [System.IO.StreamReader]::new($versionEntry.Open())
    try {
        $archivedManifest = $reader.ReadToEnd() | ConvertFrom-Json
    } finally {
        $reader.Dispose()
    }

    if ($archivedManifest.release_asset -cne $assetName -or $archivedManifest.channel -cne $manifest.channel) {
        throw "Release asset or channel does not match the manifest."
    }
    $archivedVersion = [string]$archivedManifest.version
    if ($archivedVersion -ne $version) {
        throw "Release zip version '$archivedVersion' does not match manifest/tag version '$version'."
    }
} finally {
    $archive.Dispose()
}

$headers = @{
    "Authorization" = "Bearer $token"
    "Accept" = "application/vnd.github+json"
    "X-GitHub-Api-Version" = "2022-11-28"
    "User-Agent" = "osplus-release-script"
}

$body = @{
    tag_name = $tagName
    target_commitish = $commit
    name = "OSPlus $version"
    body = $releaseBody
    draft = [bool]$Draft
    prerelease = [bool]$Prerelease
} | ConvertTo-Json
$bodyBytes = [System.Text.Encoding]::UTF8.GetBytes($body)

$releaseUrl = "https://api.github.com/repos/$Repo/releases"
Write-Step "Creating GitHub release $tagName"
try {
    $release = Invoke-RestMethod -Uri $releaseUrl -Method Post -Headers $headers -ContentType "application/json; charset=utf-8" -Body $bodyBytes
} catch {
    $message = $_.Exception.Message
    if ($_.Exception.Response -and $_.Exception.Response.StatusCode.value__ -eq 422) {
        Write-Warn2 "Release or tag $tagName already exists; using existing release."
        $release = Invoke-RestMethod -Uri "$releaseUrl/tags/$tagName" -Method Get -Headers $headers
    } else {
        throw $message
    }
}

$uploadBase = ($release.upload_url -replace "\{.*$", "")

function Remove-ExistingReleaseAsset {
    param([Parameter(Mandatory=$true)][string]$Name)

    $existing = @($release.assets | Where-Object { $_.name -eq $Name })
    foreach ($asset in $existing) {
        Write-Warn2 "Removing existing release asset $Name"
        Invoke-RestMethod -Uri "https://api.github.com/repos/$Repo/releases/assets/$($asset.id)" -Method Delete -Headers $headers | Out-Null
    }
}

function Upload-ReleaseAsset {
    param(
        [Parameter(Mandatory=$true)][string]$Path,
        [Parameter(Mandatory=$true)][string]$Name,
        [Parameter(Mandatory=$true)][string]$ContentType
    )

    Remove-ExistingReleaseAsset -Name $Name
    $escapedName = [uri]::EscapeDataString($Name)
    $url = "${uploadBase}?name=$escapedName"
    Write-Step "Uploading $Name"
    Invoke-RestMethod -Uri $url -Method Post -Headers $headers -ContentType $ContentType -InFile $Path | Out-Null
}

Upload-ReleaseAsset -Path $zipPath -Name $assetName -ContentType "application/zip"
if ($withSetup) {
    Upload-ReleaseAsset -Path $setupPath -Name $setupName -ContentType "application/octet-stream"
}
Remove-ExistingReleaseAsset -Name "version.json"

Write-Ok "Release published: $($release.html_url)"
