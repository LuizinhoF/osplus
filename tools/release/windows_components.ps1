# Windows build tools only. Players need neither Visual Studio nor a separate SDK.
function New-SetupIcon([string]$Path) {
    # Draw the same Core mark as the setup header at each Windows icon size.
    Add-Type -AssemblyName System.Drawing
    $sizes = 16,24,32,48,64,128,256
    $file = [IO.BinaryWriter]::new([IO.File]::Create($Path))
    try {
        $file.Write([uint16]0); $file.Write([uint16]1); $file.Write([uint16]$sizes.Count)
        $offset = 6 + 16 * $sizes.Count
        $streams = foreach ($size in $sizes) {
            $image = [Drawing.Bitmap]::new($size,$size)
            $g = [Drawing.Graphics]::FromImage($image)
            $stream = [IO.MemoryStream]::new()
            $navy = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(17,28,48))
            $aqua = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(68,239,228))
            try {
                $g.SmoothingMode = 'AntiAlias'
                $g.ScaleTransform($size/64.0,$size/64.0)
                $g.FillEllipse($navy,1,1,62,62)
                $g.FillEllipse($aqua,5,5,54,54)
                $g.FillEllipse($navy,10,10,44,44)
                $g.FillEllipse($aqua,14,14,36,36)
                $g.FillEllipse([Drawing.Brushes]::White,17,16,25,25)
                $image.Save($stream,[Drawing.Imaging.ImageFormat]::Png)
                $file.Write([byte]($size%256)); $file.Write([byte]($size%256))
                $file.Write([uint16]0); $file.Write([uint16]1); $file.Write([uint16]32)
                $file.Write([uint32]$stream.Length); $file.Write([uint32]$offset)
                $offset += $stream.Length
                ,$stream.ToArray()
            } finally {
                $g.Dispose(); $navy.Dispose(); $aqua.Dispose(); $image.Dispose(); $stream.Dispose()
            }
        }
        foreach ($bytes in $streams) { $file.Write([byte[]]$bytes) }
    } finally { $file.Dispose() }
}

function Build-OSPlusLauncher([string]$Output) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    $vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (!$vs -or $LASTEXITCODE -ne 0) { throw 'MSVC x64 build tools required to compile OSPlusLaunch.dll.' }
    $vcvars = Join-Path $vs 'VC\Auxiliary\Build\vcvars64.bat'
    $source = (Resolve-Path -LiteralPath "$PSScriptRoot\..\windows-launch\OSPlusLaunch.cpp").Path
    # Import just the compiler paths into this process for the duration of cl.
    $vars = & $env:ComSpec /d /c "call ""$vcvars"" >nul && set"
    if ($LASTEXITCODE -ne 0) { throw 'Failed to initialize MSVC x64.' }
    $saved = @{}
    Push-Location -LiteralPath $Output
    try {
        foreach ($line in $vars) {
            if ($line -match '^(PATH|INCLUDE|LIB|LIBPATH)=(.+)$') {
                $saved[$Matches[1]] = [Environment]::GetEnvironmentVariable($Matches[1])
                [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2])
            }
        }
        Invoke-External 'Building the OSPlus launcher' {
            & cl.exe /nologo /std:c++17 /utf-8 /EHsc /MT /O2 /W4 /WX /LD $source /link /Brepro /OUT:OSPlusLaunch.dll
        }
    } finally {
        foreach ($name in $saved.Keys) { [Environment]::SetEnvironmentVariable($name, $saved[$name]) }
        Pop-Location
    }
}

function Build-OSPlusSetup([string]$Output,[string]$Installer,[string]$Version,[string]$Archive) {
    if ($Version -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid Setup version' }
    $source = (Resolve-Path -LiteralPath "$PSScriptRoot\..\windows-setup").Path
    $compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
    $hash = (Get-FileHash -LiteralPath $Installer -Algorithm SHA256).Hash.ToUpperInvariant()
    $metadata = Join-Path $Output 'Package.cs'
    [IO.File]::WriteAllText($metadata, @"
namespace OSPlus.Setup {
    internal static class Package {
        public const string Version = "$Version";
        public const string InstallerHash = "$hash";
    }
}
"@)
    $exe = Join-Path $Output 'OSPlus Setup.exe'
    $flags = @('/nologo','/target:winexe','/platform:x64','/optimize+','/warnaserror+','/codepage:65001',
        '/reference:System.Web.Extensions.dll','/reference:System.IO.Compression.dll','/reference:System.IO.Compression.FileSystem.dll',
        "/win32icon:$Output\OSPlus.ico","/win32manifest:$source\setup.manifest")
    if ($Archive) {
        $exe = Join-Path $Output 'OSPlus-Setup.exe'
        $flags += "/resource:$Archive,OSPlus.zip"
    }
    Invoke-External 'Building OSPlus Setup' {
        & $compiler @flags "/out:$exe" "$source\SetupForm.cs" "$source\Program.cs" $metadata
    }
}
