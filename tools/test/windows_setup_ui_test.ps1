#requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$IconPath
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\..\_lib.ps1"

$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$source = Join-Path $repo 'tools/windows-setup'
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$version = ([IO.File]::ReadAllText((Join-Path $repo 'dist/version.json')) | ConvertFrom-Json).version
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
if (Test-Path -LiteralPath $output) { throw 'Use a new output folder. Previews and fixtures are kept for inspection.' }
[IO.Directory]::CreateDirectory($output) | Out-Null
$test = Join-Path $output 'WindowsSetupUiTest.exe'
$flags = @('/nologo','/codepage:65001','/target:exe',"/out:$test","/win32manifest:$source\setup.manifest")
if ($IconPath) { $flags += "/win32icon:$((Resolve-Path -LiteralPath $IconPath).Path)" }
Invoke-External 'Compiling isolated wizard tests' {
    & $compiler @flags "$source\SetupForm.cs" "$PSScriptRoot\WindowsSetupUiTest.cs"
}
Invoke-External 'Checking off-screen wizard states' { & $test $version }
Write-Ok "Setup wizard previews and fixtures saved to $output"
