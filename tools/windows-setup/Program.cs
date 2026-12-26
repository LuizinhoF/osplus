using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("OSPlus Setup")]
[assembly: System.Reflection.AssemblyProduct("OSPlus")]
[assembly: System.Reflection.AssemblyVersion(OSPlus.Setup.Package.Version)]
namespace OSPlus.Setup
{
    // Keep discovery, file ownership, compatibility checks and rollback in
    // the same installer used by the CLI. No batch file or shell command.
    internal static class Program
    {
        static string Root = AppDomain.CurrentDomain.BaseDirectory;
        static string Script { get { return Path.Combine(Root, "practice.ps1"); } }
        static string T(string en, string pt) { return CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "pt" ? pt : en; }

        static string VersionAt(string folder)
        {
            string file = Path.Combine(folder, "version.json");
            if (!File.Exists(file)) return null;
            if (new FileInfo(file).Length > 65536) throw new InvalidDataException("Invalid version.json");
            var info = new JavaScriptSerializer().Deserialize<Dictionary<string,string>>(File.ReadAllText(file));
            string version;
            Version parsed;
            if (info == null || !info.TryGetValue("version",out version) || !Version.TryParse(version, out parsed))
                throw new InvalidDataException(T("Can't read OSPlus version.json.", "Não foi possível ler o version.json do OSPlus."));
            return parsed.ToString();
        }

        internal static string InstalledVersion(string game)
        {
            string bin = Path.Combine(game, @"OmegaStrikers\Binaries\Win64");
            return VersionAt(Path.Combine(bin, @"Mods\OSPlus")) ?? VersionAt(Path.Combine(bin, @"ue4ss\Mods\OSPlus"));
        }

        internal static void CheckPackage()
        {
            var problem = new InvalidDataException(T(
                "Extract all of OSPlus.zip into a new folder. Run OSPlus Setup.exe from that folder.",
                "Extraia todos os arquivos de OSPlus.zip para uma nova pasta. Abra OSPlus Setup.exe nessa pasta."));
            if (!File.Exists(Script) || !File.Exists(Path.Combine(Root, @"practice\bundle-manifest.json"))
                || !File.Exists(Path.Combine(Root, "launch.sha256")) || VersionAt(Root) != Package.Version)
                throw problem;
            using (var hash = SHA256.Create())
            using (var file = File.OpenRead(Script))
                if (BitConverter.ToString(hash.ComputeHash(file)).Replace("-","") != Package.InstallerHash)
                    throw problem;
        }

        static string Quote(string value)
        {
            if (String.IsNullOrEmpty(value) || value.IndexOfAny(new[]{'"','\r','\n','\0'}) >= 0 || value.EndsWith("\\"))
                throw new ArgumentException("Invalid file path.");
            return "\"" + value + "\"";
        }

        static string Friendly(string message)
        {
            if (message.StartsWith("Previous files changed during review"))
                return T("The files changed while you were reviewing them. Go back and try again.",
                    "Os arquivos mudaram durante a revisão. Volte e tente novamente.");
            if (message.StartsWith("OSPlus version record does not match"))
                return T("This installation is missing its records. Keep your files and contact OSPlus support with the installed version.",
                    "Faltam registros desta instalação. Mantenha seus arquivos e informe a versão instalada no Discord do OSPlus.");
            if (message.StartsWith("Close Omega Strikers"))
                return T("Close Omega Strikers and wait a few seconds for its helpers to exit. Then try again.",
                         "Feche o Omega Strikers e aguarde alguns segundos até os processos encerrarem. Tente de novo.");
            if (message.StartsWith("This Omega Strikers build has not been tested"))
                return T("This version of Omega Strikers hasn't been tested with OSPlus yet.",
                         "Esta versão do Omega Strikers ainda não foi testada com o OSPlus.");
            if (message.StartsWith("Free Practice requires a different steam_api64.dll"))
                return T("Check for an OSPlus update. The Steam library bundled with the game is incompatible.",
                         "Verifique se há uma atualização do OSPlus. A biblioteca Steam do jogo é incompatível.");
            if (message.StartsWith("Enable BPModLoaderMod before Keybinds"))
                return T("In Mods\\mods.txt, enable BPModLoaderMod and place it before Keybinds, then try again.",
                         "Em Mods\\mods.txt, ative o BPModLoaderMod e coloque-o antes de Keybinds. Depois, tente novamente.");
            if (message.StartsWith("Missing or unexpected UE4SS package files"))
                return T("Setup is missing files. Download OSPlus-Setup.exe again from the OSPlus release page.",
                         "Faltam arquivos no instalador. Baixe OSPlus-Setup.exe novamente na página de versões do OSPlus.");
            if (message.StartsWith("The UE4SS.dll in Setup failed verification"))
                return T(message, "Falha ao verificar o UE4SS.dll do instalador. Baixe OSPlus-Setup.exe novamente na página de versões do OSPlus.");
            if (message.StartsWith("Kept your UE4SS version"))
                return T(message, "Sua versão do UE4SS foi mantida. O OSPlus pode ficar instável ou causar o fechamento do jogo.");
            if (message.StartsWith("Kept the existing UE4SS installation"))
                return T(message, "O UE4SS foi mantido porque a DLL instalada é diferente da que acompanha o OSPlus.");
            if (message.StartsWith("Installing OSPlus alone requires"))
                return T(message, "Para instalar só o OSPlus, é preciso ter mods.txt, BPModLoaderMod e UEHelpers. Repare o UE4SS ou volte e escolha substituir o UE4SS.");
            if (message.StartsWith("Conflicting UE4SS"))
                return T(message, @"Há instalações do UE4SS ou do OSPlus em Win64 e em Win64\ue4ss. Nenhum arquivo foi alterado.");
            if (message.StartsWith("Missing, modified or unmanaged file"))
                return T("A file is missing or has changed. Keep a backup and restore the original before retrying.",
                         "Um arquivo foi alterado ou está faltando. Guarde uma cópia e restaure o original antes de tentar novamente.")
                    + "\r\n" + message.Substring(message.IndexOf(": ") + 2);
            return message;
        }

        static string[] Execute(string mode, string game, bool runtime, bool data, Action<string> progress,
            string approvalToken, string runtimeApproval)
        {
            CheckPackage();
            if ((approvalToken != null && (mode != "Install" || !Regex.IsMatch(approvalToken, @"\A[a-f0-9]{64}\z"))) ||
                (runtimeApproval != null && (mode != "Install" || !Regex.IsMatch(runtimeApproval, @"\A(?:Keep|Replace)-[a-f0-9]{64}\z"))))
                throw new InvalidOperationException("Invalid setup approval.");
            var command = new ProcessStartInfo {
                FileName = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe"),
                WorkingDirectory = Root,
                UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true,
                RedirectStandardError = true, StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8,
                Arguments = "-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File " + Quote(Script) +
                    " -Wizard -Mode " + mode + (game == null ? "" : " -GamePath " + Quote(game)) +
                    (runtime ? " -RemoveRuntime" : "") + (data ? " -RemovePlayerData" : "") +
                    (approvalToken == null ? "" : " -RecoveryToken " + approvalToken) +
                    (runtimeApproval == null ? "" : " -RuntimeApproval " + runtimeApproval)
            };
            var lines = new List<string>();
            var previous = new List<string>();
            string review = null;
            Match runtimeRequest = null;
            using (var process = Process.Start(command))
            {
                var errors = process.StandardError.ReadToEndAsync();
                string line;
                while ((line = process.StandardOutput.ReadLine()) != null)
                {
                    if (line == "OSPLUS:APPLY")
                        progress(mode == "Uninstall" ? T("Removing OSPlus…","Removendo o OSPlus…") :
                            T("Installing and verifying files…","Instalando e verificando os arquivos…"));
                    else if (line.StartsWith("OSPLUS:WARN ")) lines.Add(line.Substring(12));
                    else if (line.StartsWith("OSPLUS:REVIEW ")) review = line.Substring("OSPLUS:REVIEW ".Length);
                    else if (line.StartsWith("OSPLUS:RUNTIME "))
                        runtimeRequest = Regex.Match(line, @"\AOSPLUS:RUNTIME ([a-f0-9]{64}) (Newer|Older|Unknown) ([0-9a-fg.-]+) ([0-9a-fg.-]+)\z");
                    else if (line.StartsWith("OSPLUS:FILE ")) previous.Add(line.Substring("OSPLUS:FILE ".Length));
                    else if (line == "OSPLUS:BACKINGUP")
                        progress(T("Backing up previous files…", "Salvando uma cópia dos arquivos anteriores…"));
                    else if (line.StartsWith("OSPLUS:BACKUP "))
                        lines.Insert(0, T("Backup saved in ", "Cópia salva em ") + line.Substring("OSPLUS:BACKUP ".Length));
                    else if (mode == "Discover" && Path.IsPathRooted(line)) lines.Add(line);
                }
                process.WaitForExit();
                string problem = errors.Result.Trim();
                if (process.ExitCode != 0)
                {
                    if (process.ExitCode == 13 && mode == "Install" && runtimeApproval == null && approvalToken == null &&
                        runtimeRequest != null && runtimeRequest.Success)
                    {
                        var fields = runtimeRequest.Groups;
                        throw new RuntimeChoiceRequiredException(fields[1].Value, fields[2].Value, fields[3].Value, fields[4].Value);
                    }
                    if (process.ExitCode == 12 && mode == "Install" && approvalToken == null &&
                        !String.IsNullOrEmpty(review) && previous.Count > 0)
                        throw new RecoveryRequiredException(review, String.Join("\r\n", previous));
                    if (process.ExitCode == 5 && !lines.Exists(x => x.StartsWith("Could not roll back")))
                        throw new UnauthorizedAccessException(problem);
                    if (problem.Length == 0) problem = T("Setup failed. Extract OSPlus.zip again.", "Falha na instalação. Extraia OSPlus.zip novamente.");
                    // Keep rollback diagnostics. The build advisory is unrelated
                    // to a failed install and still appears on success.
                    lines.RemoveAll(x => x.StartsWith("This Omega Strikers build has not been tested"));
                    lines.Insert(0, problem);
                    throw new InvalidOperationException(String.Join("\r\n", lines.ConvertAll(Friendly)));
                }
            }
            return mode == "Discover" ? lines.ToArray() : lines.ConvertAll(Friendly).ToArray();
        }

        internal static string Run(string game, bool remove, bool runtime, bool data, Action<string> progress,
            string approvalToken, string runtimeApproval)
        {
            try
            {
                return String.Join("\r\n", Execute(remove ? "Uninstall" : "Install", game, runtime, data, progress, approvalToken, runtimeApproval));
            }
            catch (UnauthorizedAccessException)
            {
                using (var identity = WindowsIdentity.GetCurrent())
                {
                    if (new WindowsPrincipal(identity).IsInRole(WindowsBuiltInRole.Administrator)) throw;
                    string prompt = T("Windows denied access to this folder. Reopen Setup as administrator and confirm your choice again?",
                        "O Windows negou acesso a esta pasta. Reabrir o instalador como administrador e confirmar sua escolha novamente?");
                    if (MessageBox.Show(prompt + "\r\n\r\n" + game, "OSPlus", MessageBoxButtons.YesNo, MessageBoxIcon.Question)
                        != DialogResult.Yes) throw;
                    // No action or deletion flags cross the privilege boundary.
                    // Reconfirm against the visible path under the same account.
                    Process.Start(new ProcessStartInfo(Application.ExecutablePath) {
                        Verb = "runas", UseShellExecute = true, WorkingDirectory = AppDomain.CurrentDomain.BaseDirectory,
                        Arguments = "--folder " + Quote(game) + " " + identity.User.Value + " " + CultureInfo.CurrentUICulture.Name
                    });
                    throw new OperationCanceledException();
                }
            }
        }

        // The standalone wizard carries the same checked, cross-platform ZIP.
        // Setup inside that ZIP runs directly from its extracted directory.
        internal static string Unpack(Stream input)
        {
            string temp = Path.Combine(Path.GetTempPath(), "osp-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(temp);
            try
            {
                using (var zip = new ZipArchive(input, ZipArchiveMode.Read))
                    zip.ExtractToDirectory(temp);
                return temp;
            }
            catch { CleanTemp(temp); throw; }
        }

        internal static void CleanTemp(string temp)
        {
            try { Directory.Delete(temp, true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }

        [STAThread]
        static int Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            string temp = null;
            try
            {
                using (var payload = Assembly.GetExecutingAssembly().GetManifestResourceStream("OSPlus.zip"))
                    if (payload != null) Root = temp = Unpack(payload);
                CheckPackage();
                string[] paths;
                if (args.Length == 4 && args[0] == "--folder")
                {
                    using (var identity = WindowsIdentity.GetCurrent())
                        if (identity.User.Value != args[2]) throw new InvalidOperationException(
                            T("Use the same Windows account to manage OSPlus.", "Use a mesma conta do Windows para gerenciar o OSPlus."));
                    CultureInfo.CurrentUICulture = CultureInfo.GetCultureInfo(args[3]);
                    paths = new[] { args[1] };
                }
                else
                {
                    try { paths = Execute("Discover", null, false, false, null, null, null); }
                    catch (Exception) { paths = new string[0]; } // Manual folder selection remains available.
                }
                using (var wizard = new SetupForm(Package.Version, paths, InstalledVersion, Run))
                    return wizard.ShowDialog() == DialogResult.OK ? 0 : 2;
            }
            catch (Exception e)
            {
                MessageBox.Show(e.Message, "OSPlus Setup", MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
            finally { if (temp != null) CleanTemp(temp); }
        }
    }
}
