' Private experimental transport launcher. Never launches or closes the game.
' prepare creates only the owned IPC directory; run accepts a numeric revision.
Option Explicit
Dim sh, fs, modDir, dataDir, binDir, gameDir, nativeDir, dllPath, gameExe, revision, command
Set sh = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
modDir = fs.GetParentFolderName(WScript.ScriptFullName)
dataDir = fs.BuildPath(sh.ExpandEnvironmentStrings("%LOCALAPPDATA%"), "OSPlus")
If Not fs.FolderExists(dataDir) Then fs.CreateFolder dataDir
dataDir = fs.BuildPath(dataDir, "PartyPractice")
If Not fs.FolderExists(dataDir) Then fs.CreateFolder dataDir
If WScript.Arguments.Count < 1 Then WScript.Quit 2
If WScript.Arguments(0) = "prepare" Then WScript.Quit 0
If WScript.Arguments.Count <> 2 Then WScript.Quit 2
If WScript.Arguments(0) <> "run" Then WScript.Quit 2
revision = WScript.Arguments(1)
Dim pattern
Set pattern = New RegExp
pattern.Pattern = "^[1-9][0-9]{0,14}$"
If Not pattern.Test(revision) Then WScript.Quit 2
binDir = fs.GetParentFolderName(fs.GetParentFolderName(modDir))
If LCase(fs.GetFileName(binDir)) = "ue4ss" Then binDir = fs.GetParentFolderName(binDir)
gameExe = fs.BuildPath(binDir, "OmegaStrikers-Win64-Shipping.exe")
If Not fs.FileExists(gameExe) Then WScript.Quit 3
gameDir = fs.GetParentFolderName(fs.GetParentFolderName(fs.GetParentFolderName(binDir)))
dllPath = fs.BuildPath(gameDir, "Engine\Binaries\ThirdParty\Steamworks\Steamv153\Win64\steam_api64.dll")
nativeDir = fs.BuildPath(modDir, "native")
If Not fs.FileExists(dllPath) Then WScript.Quit 3
If Not fs.FileExists(fs.BuildPath(nativeDir, "party_practice_transport.exe")) Then WScript.Quit 3
If Not fs.FileExists(fs.BuildPath(nativeDir, "steam_appid.txt")) Then WScript.Quit 3
sh.CurrentDirectory = nativeDir
command = Quote(fs.BuildPath(nativeDir, "party_practice_transport.exe")) & " --run" _
    & " --dll " & Quote(dllPath) & " --game-exe " & Quote(gameExe) _
    & " --context " & Quote(fs.BuildPath(dataDir, "context.txt")) _
    & " --status " & Quote(fs.BuildPath(dataDir, "status.txt")) & " --revision " & revision
sh.Run command, 0, False
WScript.Quit 0

Function Quote(value)
    If InStr(value, Chr(34)) <> 0 Then WScript.Quit 2
    Quote = Chr(34) & value & Chr(34)
End Function
