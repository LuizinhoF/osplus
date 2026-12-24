[CmdletBinding()]
param(
    [ValidateSet('Install','Uninstall')][string]$Mode = 'Install',
    [string]$GamePath,
    [switch]$Elevated
)
$ErrorActionPreference = 'Stop'
try {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        if ($Elevated) { throw 'Windows did not grant installation access.' }
        $arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -Mode ' + $Mode + ' -Elevated'
        if ($GamePath) {
            if ($GamePath.Contains('"')) { throw 'Invalid game path.' }
            $arguments += ' -GamePath "' + $GamePath + '"'
        }
        $child = Start-Process -FilePath 'powershell.exe' -ArgumentList $arguments -Verb RunAs -WindowStyle Hidden -PassThru -Wait
        exit $child.ExitCode
    }
    . (Join-Path $PSScriptRoot 'common.ps1')
    if ($Mode -eq 'Install') { $result = Invoke-PartyInstall -GamePath $GamePath -BundleRoot $PSScriptRoot }
    else { $result = Invoke-PartyUninstall -GamePath $GamePath }
    $text = $result | Format-List | Out-String
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot 'last-install-result.txt'), $text)
    Write-Host $text
    exit 0
} catch {
    $text = 'No automatic retry was made. ' + $_.Exception.Message
    try { [IO.File]::WriteAllText((Join-Path $PSScriptRoot 'last-install-result.txt'), $text) } catch { }
    Write-Error $text -ErrorAction Continue
    exit 1
}
