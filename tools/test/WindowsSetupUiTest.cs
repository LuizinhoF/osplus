// Compile only the real form and this fixture. No installer backend or Steam discovery.
using System;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using OSPlus.Setup;

internal static class WindowsSetupUiTest
{
    static readonly string Output = AppDomain.CurrentDomain.BaseDirectory;
    static readonly string Game = Path.Combine(Output, @"Steam Library\steamapps\common\OmegaStrikers");
    static int checks;

    static void Check(bool condition, string message)
    {
        if (!condition) throw new Exception(message);
        checks++;
    }

    static void Capture(Form form, string name)
    {
        using (var bitmap = new Bitmap(form.Width, form.Height))
        {
            form.DrawToBitmap(bitmap, new Rectangle(Point.Empty, form.Size));
            bitmap.Save(Path.Combine(Output, name + ".png"));
        }
    }

    static void Escape(Form form)
    {
        // Route Esc through the modal dialog without sending keystrokes to the desktop.
        var processKey = typeof(Form).GetMethod("ProcessDialogKey", BindingFlags.Instance | BindingFlags.NonPublic);
        processKey.Invoke(form, new object[] { Keys.Escape });
        Application.DoEvents();
    }

    static void WaitForPage(Button primary)
    {
        var timer = Stopwatch.StartNew();
        while (!primary.Visible && timer.ElapsedMilliseconds < 5000)
        {
            Thread.Sleep(10);
            Application.DoEvents();
        }
        Check(primary.Visible, "Timed out waiting for wizard");
    }

    static void CheckScenario(string version, string culture, string scenario)
    {
        string id = culture + "-" + scenario;
        Thread.CurrentThread.CurrentUICulture = CultureInfo.GetCultureInfo(culture);
        bool recovery = scenario == "recovery" || scenario == "leftovers";
        bool runtimeChoice = scenario == "Newer" || scenario == "Older" || scenario == "Unknown";
        string installed = scenario == "install" || scenario == "leftovers" ? "" :
            scenario == "recovery" ? "0.3.0" : scenario == "downgrade" ? "999.0.0"
            : scenario == "reinstall" ? version : scenario == "legacy" ? "0.4.1" : "0.5.0";
        string invalid = Path.Combine(Output, "No such folder");
        string[] folders = scenario == "browse" ? new[] { invalid } :
            scenario == "multiple" ? new[] { Game, invalid } : new[] { Game };
        int runs = 0;
        Exception failure = null;
        using (var started = new ManualResetEvent(false))
        using (var release = new ManualResetEvent(false))
        using (var form = new SetupForm(version, folders, dir => installed, (dir, removing, runtime, data, progress, approval, runtimeApproval) => {
            int attempt = Interlocked.Increment(ref runs);
            started.Set();
            if (!release.WaitOne(5000)) throw new TimeoutException("Wizard did not finish the busy-state check");
            if (dir != Game || removing != (scenario == "remove") || runtime || data)
                throw new Exception("Unexpected setup request");
            string expected = scenario == "language" ? (culture == "pt-BR" ? "en-US" : "pt-BR") : culture;
            if (Thread.CurrentThread.CurrentUICulture.Name != expected) throw new Exception("Wrong worker culture");
            if (runtimeChoice)
            {
                if (attempt <= 2)
                {
                    Check(approval == null && runtimeApproval == null, "Reused runtime approval");
                    throw new RuntimeChoiceRequiredException("choice-" + attempt, scenario,
                        scenario == "Newer" ? "4.0.0" : "3.0.1", "3.0.1-946-g265115c0");
                }
                Check(runtimeApproval == (scenario == "Older" ? "Replace-choice-2" : "Keep-choice-2"), "Wrong runtime choice");
                if (scenario == "Unknown" && attempt == 3) throw new RecoveryRequiredException("files", "Mods/OSPlus/Scripts/main.lua");
                Check(approval == (scenario == "Unknown" ? "files" : null), "Missing file review");
                return "";
            }
            Check(runtimeApproval == null, "Unexpected runtime approval");
            if (approval != (recovery && attempt == 3 ? "plan-2" : null))
                throw new Exception("Missing or stale approval");
            if (recovery && attempt <= 2)
                throw new RecoveryRequiredException("plan-" + attempt, "Mods/OSPlus/Scripts/main.lua\nMods/OSPlus/version.json");
            if (recovery) return Path.Combine(Game, "OSPlus-backups", "test");
            progress("…");
            if (scenario == "error") throw new Exception(culture == "pt-BR" ?
                "Feche o Omega Strikers e aguarde o encerramento dos processos auxiliares." :
                "Close Omega Strikers and wait for its helpers to exit before continuing.");
            if (scenario == "warning") return culture == "pt-BR" ?
                "Esta versão do Omega Strikers ainda não foi testada com o OSPlus." :
                "This Omega Strikers build has not been tested with OSPlus.";
            return "";
        }, dir => dir == invalid ? Game : null))
        {
            form.StartPosition = FormStartPosition.Manual;
            form.Location = new Point(-16000, -16000);
            form.ShowInTaskbar = false;
            form.Opacity = 0;
            var primary = (Button)form.Controls["Continue"];
            var remove = (Button)form.Controls["Uninstall"];
            var cancel = (Button)form.Controls["Cancel"];
            form.Shown += delegate {
                form.BeginInvoke((Action)delegate {
                    try
                    {
                        Capture(form, id);
                        Check(primary.AccessibleName == primary.Text, "Missing accessible label");
                        if (scenario == "browse" || scenario == "multiple" || scenario == "downgrade")
                        {
                            Check(!primary.Enabled && !remove.Visible, "Invalid or ambiguous selection");
                            primary.PerformClick();
                            Check(runs == 0, "Unexpected action");
                            if (scenario == "downgrade") { Escape(form); return; }
                            if (scenario == "browse") ((Button)form.Controls["Browse"]).PerformClick();
                            else form.Controls.OfType<ComboBox>().Single().SelectedIndex = 0;
                        }
                        Check(primary.Enabled, "Continue unavailable");
                        bool canRemove = installed != "" && scenario != "legacy" && !recovery;
                        Check(remove.Visible == canRemove, "Incorrect removal availability");
                        if (scenario == "remove")
                        {
                            remove.PerformClick();
                            Capture(form, id + "-confirm");
                            Check(form.Controls.OfType<CheckBox>().All(c => c.Visible && !c.Checked), "Unsafe defaults");
                            Check(form.ActiveControl == cancel, "Unsafe initial focus");
                            form.Controls.OfType<CheckBox>().First().Checked = true;
                            Escape(form);
                            Check(form.Visible && remove.Visible && form.DialogResult == DialogResult.None, "Esc closed setup");
                            remove.PerformClick();
                            Check(form.Controls.OfType<CheckBox>().All(c => !c.Checked), "Stale cleanup choice");
                        }
                        if (scenario == "cancel") { cancel.PerformClick(); return; }
                        if (scenario == "language") ((Button)form.Controls["Language"]).PerformClick();
                        primary.PerformClick();
                        Check(started.WaitOne(3000), "Worker did not start");
                        Check(!primary.Visible && form.Controls.OfType<ProgressBar>().Single().Visible, "Missing busy state");
                        form.Close();
                        Check(form.Visible, "Close interrupted the operation");
                        release.Set();
                        WaitForPage(primary);
                        Check(runs == 1, "Unexpected operation count");
                        var details = form.Controls.OfType<TextBox>().Single(t => t.ReadOnly);
                        if (runtimeChoice)
                        {
                            var replace = (RadioButton)form.Controls["Replace"];
                            var keep = (RadioButton)form.Controls["Keep"];
                            Check(replace.Visible && keep.Visible == (scenario != "Older"), "Wrong UE4SS options");
                            Check(!primary.Enabled && !replace.Checked && !keep.Checked && form.AcceptButton == null &&
                                form.ActiveControl == cancel, "Unsafe default UE4SS choice");
                            Check(replace.Text.Contains(culture == "pt-BR" ? "travar" : "crash"), "Missing replacement warning");
                            if (keep.Visible) Check(keep.Text.Contains(culture == "pt-BR" ? "instável" : "unstable"), "Missing stability warning");
                            Capture(form, id + "-choice");
                            replace.Checked = true;
                            Check(primary.Enabled, "Replace unavailable");
                            Escape(form);
                            Check(form.Visible && runs == 1 && !replace.Visible, "Escape must decline replacement");
                            primary.PerformClick();
                            WaitForPage(primary);
                            Check(!primary.Enabled && !replace.Checked && !keep.Checked && runs == 2, "Stale runtime selection");
                            (scenario == "Older" ? replace : keep).Checked = true;
                            Capture(form, id + "-selected");
                            primary.PerformClick();
                            WaitForPage(primary);
                            if (scenario == "Unknown")
                            {
                                Check(details.Visible && form.ActiveControl == cancel, "Missing combined file recovery");
                                primary.PerformClick();
                                WaitForPage(primary);
                            }
                            Check(runs == (scenario == "Unknown" ? 4 : 3), "Unexpected runtime operation count");
                        }
                        if (recovery)
                        {
                            Capture(form, id + "-confirm");
                            Check(details.Visible && details.Lines.Length == 2 && details.Lines[1] == "Mods/OSPlus/version.json", "Missing file list");
                            Check(form.ActiveControl == cancel && form.AcceptButton == null, "Unsafe recovery focus");
                            Check(primary.Text == (culture == "pt-BR" ? "Salvar e instalar" : "Back up & install"), "Missing approval");
                            if (scenario == "recovery") Escape(form);
                            else cancel.PerformClick();
                            Check(form.Visible && !details.Visible && !remove.Visible && runs == 1, "Back after review");
                            primary.PerformClick();
                            WaitForPage(primary);
                            Check(runs == 2 && form.ActiveControl == cancel, "New review needed after Back");
                            primary.PerformClick();
                            WaitForPage(primary);
                            Check(runs == 3 && details.Text.Contains("OSPlus-backups"), "Backup path missing");
                        }
                        bool message = scenario == "error" || scenario == "warning" || recovery;
                        Check(details.Visible == message && (!message || details.Text.Length > 0), "Unexpected details");
                        if (message || scenario == "install") Capture(form, id + "-result");
                        primary.PerformClick();
                        if (scenario == "error")
                        {
                            Check(form.Visible && remove.Visible, "Cannot go back after failure");
                            cancel.PerformClick();
                        }
                    }
                    catch (Exception ex)
                    {
                        failure = ex;
                        release.Set();
                        form.DialogResult = DialogResult.Abort;
                    }
                });
            };
            DialogResult result = form.ShowDialog();
            if (failure != null) throw new Exception(id, failure);
            bool cancelled = scenario == "error" || scenario == "cancel" || scenario == "downgrade";
            Check(result == (cancelled ? DialogResult.Cancel : DialogResult.OK), id + " returned " + result);
            Console.WriteLine("Passed " + id);
        }
    }

    [STAThread]
    static int Main(string[] args)
    {
        try
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Directory.CreateDirectory(Game);
            using (File.Open(Path.Combine(Game, "OmegaStrikers.exe"), FileMode.CreateNew)) { }
            foreach (string language in new[] { "en-US", "pt-BR" })
                foreach (string scenario in new[] { "install", "remove", "warning", "error", "cancel", "browse",
                    "multiple", "downgrade", "legacy", "reinstall", "language", "recovery", "leftovers",
                    "Older", "Newer", "Unknown" })
                    CheckScenario(args[0], language, scenario);
            Console.WriteLine(checks + " isolated wizard assertions passed.");
            return 0;
        }
        catch (Exception ex) { Console.Error.WriteLine(ex); return 1; }
    }
}
