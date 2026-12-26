#requires -Version 5.1
# Run with Windows PowerShell (.NET Framework), the runtime Setup uses.
# The only mode executed in the embedded installer is read-only discovery.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Directory)
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSEdition -ne 'Desktop') { throw 'Use powershell.exe for the .NET Framework wizard.' }
$root = (Resolve-Path -LiteralPath $Directory).ProviderPath
$exe = Join-Path $root 'OSPlus-Setup.exe'
$zip = Join-Path $root 'OSPlus.zip'
$embedded = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes($exe))
$type = $embedded.GetType('OSPlus.Setup.Program', $true)
$flags = [Reflection.BindingFlags]'Static,NonPublic'
$stream = $embedded.GetManifestResourceStream('OSPlus.zip')
$sha = [Security.Cryptography.SHA256]::Create()
$temp = $null
try {
    $digest = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','')
    if ($digest -cne (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash) { throw 'Embedded package mismatch' }
    $stream.Position = 0
    $temp = $type.GetMethod('Unpack',$flags).Invoke($null,@($stream))
    if ([IO.Path]::GetDirectoryName($temp) -ine [IO.Path]::GetTempPath().TrimEnd('\') -or
        [IO.Path]::GetFileName($temp) -cnotmatch '^osp-[a-f0-9]{32}$') { throw 'Unexpected setup folder' }
    $type.GetField('Root',$flags).SetValue($null,$temp)
    $type.GetMethod('CheckPackage',$flags).Invoke($null,@())
    $discover = $type.GetMethod('Execute',$flags)
    $argsForDiscovery = [object[]]::new($discover.GetParameters().Length)
    $argsForDiscovery[0] = 'Discover'
    $found = $discover.Invoke($null,$argsForDiscovery)
    foreach ($item in $found) {
        if (![IO.File]::Exists((Join-Path $item 'OmegaStrikers.exe'))) { throw 'Invalid game detection' }
        $null = $type.GetMethod('InstalledVersion',$flags).Invoke($null,@($item))
    }
    [IO.File]::AppendAllText((Join-Path $temp 'practice.ps1'),"#changed")
    $rejected = $false
    try { $type.GetMethod('CheckPackage',$flags).Invoke($null,@()) }
    catch { $rejected = $_.Exception.GetBaseException() -is [IO.InvalidDataException] }
    if (!$rejected) { throw 'Changed installer accepted' }
    Write-Output "PASS: ZIP match, extraction, installer integrity and discovery ($($found.Length) game folders)"
} finally {
    $stream.Dispose()
    $sha.Dispose()
    if ($temp -and [IO.Path]::GetDirectoryName($temp) -ieq [IO.Path]::GetTempPath().TrimEnd('\') -and
        [IO.Path]::GetFileName($temp) -cmatch '^osp-[a-f0-9]{32}$') {
        $type.GetMethod('CleanTemp',$flags).Invoke($null,@($temp))
        if (Test-Path -LiteralPath $temp) { throw 'Temporary setup folder remains' }
        Write-Output 'PASS: Setup removed its temporary folder'
    }
}
