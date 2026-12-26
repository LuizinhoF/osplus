using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Globalization;
using System.IO;
using System.Threading;
using System.Windows.Forms;

namespace OSPlus.Setup
{
    internal delegate string SetupAction(string game, bool uninstall, bool removeRuntime, bool removeData,
        Action<string> progress, string recoveryToken, string runtimeApproval);

    internal sealed class RuntimeChoiceRequiredException : Exception
    {
        public string Token { get; private set; }
        public string Kind { get; private set; }
        public string Installed { get; private set; }
        public string Bundled { get; private set; }

        public RuntimeChoiceRequiredException(string token, string kind, string installed, string bundled)
            : base("Choose how to handle the installed UE4SS version.")
        {
            Token = token;
            Kind = kind;
            Installed = installed;
            Bundled = bundled;
        }
    }

    internal sealed class RecoveryRequiredException : Exception
    {
        public string Token { get; private set; }
        public RecoveryRequiredException(string token, string files) : base(files)
        {
            if (String.IsNullOrWhiteSpace(token) || String.IsNullOrWhiteSpace(files))
                throw new ArgumentException("Missing OSPlus recovery details.");
            Token = token;
        }
    }

    internal sealed class SetupForm : Form
    {
        enum Page { Choose, Remove, Runtime, Recovery, Running, Finished, Failed }

        static readonly Color Navy = Color.FromArgb(17, 28, 48);
        static readonly Color Ink = Color.FromArgb(10, 19, 35);
        static readonly Color Aqua = Color.FromArgb(68, 239, 228);
        static readonly Color Pale = Color.FromArgb(186, 205, 227);
        static readonly Color Line = Color.FromArgb(57, 78, 102);
        static readonly Color Danger = Color.FromArgb(255, 149, 156);
        static readonly Color Yellow = Color.FromArgb(255, 216, 85);
        const int Width96 = 620, Height96 = 406;
        readonly float scale;
        readonly string version;
        readonly Func<string, string> installedVersion;
        readonly SetupAction run;

        readonly Label title, summary, folderLabel, status, tip;
        readonly Control folder;
        readonly TextBox details;
        readonly CheckBox runtime, data;
        readonly RadioButton replace, keep;
        readonly ProgressBar bar;
        readonly Button language, browse, remove, primary, secondary;
        Page page;
        bool pt, uninstall;
        string selectedFolder, currentVersion, recoveryToken, runtimeApproval;
        RuntimeChoiceRequiredException runtimeRequest;

        public SetupForm(string version, string[] gameFolders, Func<string, string> installedVersion,
            SetupAction run)
            : this(version, gameFolders, installedVersion, run, null) { }

        internal SetupForm(string version, string[] gameFolders, Func<string, string> installedVersion,
            SetupAction run, Func<string, string> pickFolder)
        {
            this.version = version;
            this.installedVersion = installedVersion;
            this.run = run;
            pt = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "pt";
            StartPosition = FormStartPosition.CenterScreen;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            AutoScaleMode = AutoScaleMode.None;
            BackColor = Navy;
            ForeColor = Color.White;
            DoubleBuffered = true;
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            using (Graphics g = CreateGraphics()) scale = g.DpiX / 96f;
            Rectangle screen = Screen.FromPoint(Cursor.Position).WorkingArea;
            Size canvas = new Size(Px(Width96), Px(Height96));
            ClientSize = new Size(Math.Min(canvas.Width, screen.Width - Px(16)),
                                  Math.Min(canvas.Height, screen.Height - Px(52)));
            AutoScroll = true;
            AutoScrollMinSize = canvas;
            Font = new Font("Segoe UI", 10.5f);

            title = Caption(28, 99, 565, 40, Color.White, 19);
            summary = Caption(30, 143, 560, 46, Pale, 0);
            folderLabel = Caption(30, 201, 240, 23, Pale, 9.5f);
            status = Caption(264, 201, 326, 23, Aqua, 9.5f);
            status.TextAlign = ContentAlignment.TopRight;
            if (gameFolders.Length > 1)
            {
                ComboBox paths = new ComboBox { FlatStyle = FlatStyle.Flat };
                paths.Items.AddRange(gameFolders);
                folder = paths;
            }
            else folder = new TextBox { BorderStyle = BorderStyle.None };
            Place(folder, 42, 236, 421, 28);
            folder.BackColor = Ink;
            folder.ForeColor = Color.White;
            folder.TabIndex = 0;
            if (gameFolders.Length == 1) folder.Text = gameFolders[0];
            folder.TextChanged += delegate { InspectFolder(); };
            folder.Enter += delegate { Invalidate(); };
            folder.Leave += delegate { ShowFolderEnd(); Invalidate(); };
            Shown += delegate { ShowFolderEnd(); };
            browse = Command("Browse", 487, 226, 103, 40, 1, delegate {
                string selection = pickFolder == null ? BrowseFolder(selectedFolder) : pickFolder(selectedFolder);
                if (!String.IsNullOrEmpty(selection))
                {
                    folder.Text = selection;
                    ShowFolderEnd();
                }
            });
            runtime = Place(new CheckBox { TabIndex = 0 }, 32, 196, 550, 40);
            data = Place(new CheckBox { TabIndex = 1, ForeColor = Danger }, 32, 238, 550, 40);
            replace = Place(new RadioButton { Name = "Replace", TabIndex = 0, ForeColor = Yellow }, 32, 189, 556, 60);
            keep = Place(new RadioButton { Name = "Keep", TabIndex = 1 }, 32, 253, 556, 68);
            replace.CheckedChanged += delegate { UpdateRuntimeAction(); };
            keep.CheckedChanged += delegate { UpdateRuntimeAction(); };
            bar = Place(new ProgressBar { Style = ProgressBarStyle.Marquee }, 32, 227, 556, 10);
            details = Place(new TextBox { TabIndex = 0, Multiline = true, ReadOnly = true,
                ScrollBars = ScrollBars.Vertical, BorderStyle = BorderStyle.None, BackColor = Ink,
                ForeColor = Pale, Font = new Font("Segoe UI", 9.5f) }, 43, 202, 534, 103);
            tip = Caption(30, 280, 560, 44, Pale, 0);
            remove = Command("Uninstall", 30, 347, 132, 40, 2, delegate { ShowPage(Page.Remove); });
            remove.ForeColor = Danger;
            primary = Command("Continue", 430, 347, 160, 40, 3, delegate {
                if (page == Page.Finished) Close();
                else if (page == Page.Failed) ShowPage(Page.Choose);
                else BeginOperation();
            });
            secondary = Command("Cancel", 300, 347, 118, 40, 4, delegate {
                if (page == Page.Remove || page == Page.Recovery || page == Page.Runtime) ShowPage(Page.Choose);
                else Close();
            });
            language = Command("Language", 500, 23, 90, 34, 5, delegate {
                pt = !pt;
                ShowPage(page);
            });
            ShowPage(Page.Choose);
        }

        int Px(int logical) { return (int)Math.Round(logical * scale); }
        string T(string en, string br) { return pt ? br : en; }

        string BrowseFolder(string current)
        {
            using (var picker = new FolderBrowserDialog())
            {
                picker.Description = T("Select the folder containing OmegaStrikers.exe",
                    "Selecione a pasta que contém OmegaStrikers.exe");
                picker.ShowNewFolderButton = false;
                if (Directory.Exists(current)) picker.SelectedPath = current;
                return picker.ShowDialog(this) == DialogResult.OK ? picker.SelectedPath : null;
            }
        }

        void ShowFolderEnd()
        {
            TextBox text = folder as TextBox;
            if (text == null || !text.IsHandleCreated) return;
            text.Select(text.TextLength, 0);
            text.ScrollToCaret();
        }

        TControl Place<TControl>(TControl control, int x, int y, int w, int h) where TControl : Control
        {
            control.SetBounds(Px(x), Px(y), Px(w), Px(h));
            Controls.Add(control);
            return control;
        }

        Label Caption(int x, int y, int w, int h, Color color, float boldSize)
        {
            Label label = Place(new Label { UseMnemonic = false, ForeColor = color }, x, y, w, h);
            if (boldSize > 0) label.Font = new Font("Segoe UI", boldSize, FontStyle.Bold);
            return label;
        }

        Button Command(string name, int x, int y, int w, int h, int index, EventHandler click)
        {
            Button button = Place(new Button { Name = name, TabIndex = index, Cursor = Cursors.Hand,
                FlatStyle = FlatStyle.Flat, Font = new Font("Segoe UI", 10, FontStyle.Bold),
                BackColor = Color.FromArgb(31, 47, 72) }, x, y, w, h);
            button.FlatAppearance.BorderColor = Line;
            button.TextChanged += delegate { button.AccessibleName = button.Text; };
            button.Click += click;
            return button;
        }

        void InspectFolder()
        {
            if (page != Page.Choose) return;
            selectedFolder = folder.Text.Trim().Trim('"').TrimEnd('\\', '/');
            currentVersion = null;
            bool found = false;
            try
            {
                if (selectedFolder.Length > 3 && selectedFolder[1] == ':' &&
                    (selectedFolder[2] == '\\' || selectedFolder[2] == '/') &&
                    File.Exists(Path.Combine(selectedFolder, "OmegaStrikers.exe")))
                {
                    selectedFolder = Path.GetFullPath(selectedFolder);
                    currentVersion = installedVersion(selectedFolder);
                    found = true;
                }
            }
            catch (Exception e)
            {
                status.Text = T("Can't read this folder", "Erro ao ler a pasta");
                status.ForeColor = Yellow;
                title.Text = T("Check the game folder", "Confira a pasta do jogo");
                summary.Text = e.Message;
                tip.Text = T("You can paste the full path or browse to another folder.",
                    "Cole o caminho completo ou procure outra pasta.");
                primary.Enabled = remove.Visible = false;
                primary.Text = T("Install", "Instalar");
                primary.BackColor = Pale;
                return;
            }
            status.Text = found ? T("Game found", "Jogo encontrado") :
                selectedFolder.Length == 0 ? T("Choose a folder", "Escolha a pasta") :
                T("OmegaStrikers.exe not found", "OmegaStrikers.exe não encontrado");
            status.ForeColor = found ? Aqua : Yellow;
            bool installed = !String.IsNullOrEmpty(currentVersion);
            Version oldVersion, newVersion;
            bool newer = installed && Version.TryParse(currentVersion, out oldVersion)
                && Version.TryParse(version, out newVersion) && oldVersion > newVersion;
            bool same = currentVersion == version;
            remove.Visible = !newer && Version.TryParse(currentVersion, out oldVersion)
                && oldVersion >= new Version(0, 5, 0);
            primary.Enabled = found && !newer;
            primary.BackColor = primary.Enabled ? Aqua : Pale;
            primary.Text = !installed ? T("Install", "Instalar") : same ?
                T("Reinstall", "Reinstalar") : T("Update", "Atualizar");
            title.Text = installed ? "OSPlus " + currentVersion +
                T(" installed", " instalado") : T("Set up OSPlus", "Instalar o OSPlus");
            summary.Text = newer ? T("Use the installer for your newer version of OSPlus.",
                "Use o instalador da sua versão mais recente do OSPlus.") : installed ?
                T("Your saved setups, settings and other mods will be kept.",
                  "Seus treinos salvos, configurações e outros mods serão mantidos.") :
                T("Add Free Practice, in-match chat and emote controls to Omega Strikers.",
                  "Adicione o Treino livre, o chat nas partidas e os controles de emotes ao Omega Strikers.");
            tip.Text = !found ? T("Choose the folder containing OmegaStrikers.exe or paste its full path.",
                "Escolha a pasta que contém OmegaStrikers.exe ou cole o caminho da pasta.") :
                newer ? "" : T("Close the game first. Windows may ask for permission to change files.",
                "Feche o jogo antes de continuar. O Windows pode pedir permissão para alterar arquivos.");
        }

        void UpdateRuntimeAction()
        {
            if (page != Page.Runtime) return;
            primary.Enabled = replace.Checked || keep.Checked;
            primary.BackColor = replace.Checked ? Danger : keep.Checked ? Aqua : Pale;
            primary.Text = replace.Checked ? T("Replace UE4SS", "Substituir UE4SS") :
                keep.Checked ? T("Install OSPlus only", "Instalar só o OSPlus") : T("Continue", "Continuar");
        }

        void ShowPage(Page next, string message = "", string token = null, RuntimeChoiceRequiredException request = null)
        {
            SuspendLayout();
            page = next;
            bool recovery = page == Page.Recovery;
            recoveryToken = recovery ? token : null;
            bool choosingRuntime = page == Page.Runtime;
            runtimeRequest = request;
            if (page != Page.Running && !recovery) runtimeApproval = null;
            bool choose = page == Page.Choose, removing = page == Page.Remove;
            bool running = page == Page.Running, done = page == Page.Finished;
            Text = T("OSPlus Setup", "Instalador do OSPlus");
            language.Text = T("PT-BR", "English");
            language.AccessibleName = T("Português (Brasil)", "English");
            language.Visible = choose || removing;
            folderLabel.Text = folder.AccessibleName = T("OMEGA STRIKERS FOLDER", "PASTA DO OMEGA STRIKERS");
            folderLabel.Visible = status.Visible = folder.Visible = browse.Visible = choose;
            browse.Text = T("Browse…", "Procurar…");
            runtime.Visible = data.Visible = removing;
            replace.Visible = choosingRuntime;
            keep.Visible = choosingRuntime && request.Kind != "Older";
            bar.Visible = running;
            details.Visible = (done || page == Page.Failed || recovery) && message.Length != 0;
            details.AccessibleName = recovery ? T("Files to back up", "Arquivos para backup") : T("Details", "Detalhes");
            details.Text = message.Replace("\r\n", "\n").Replace("\n", "\r\n");
            details.ForeColor = done ? Yellow : Pale;
            bool success = done && message.Length == 0;
            title.Top = Px(success ? 185 : running ? 124 : 99);
            summary.Top = Px(success ? 233 : running ? 173 : 143);
            title.TextAlign = summary.TextAlign = success || running ?
                ContentAlignment.TopCenter : ContentAlignment.TopLeft;
            tip.TextAlign = running ? ContentAlignment.TopCenter : ContentAlignment.TopLeft;
            remove.Visible = false;
            remove.Text = T("Uninstall…", "Desinstalar…");
            tip.Visible = choose || removing || running;
            secondary.Visible = !running && !done;
            bool reviewing = removing || recovery || choosingRuntime;
            secondary.Text = reviewing ? T("Back", "Voltar") : T("Cancel", "Cancelar");
            primary.Visible = !running;
            primary.UseMnemonic = !recovery;
            primary.Enabled = true;
            primary.BackColor = removing ? Danger : Aqua;
            primary.ForeColor = Ink;
            primary.FlatAppearance.BorderSize = 0;
            AcceptButton = running || reviewing ? null : primary;
            CancelButton = running ? null : done ? primary : secondary;
            // WinForms assigns DialogResult.Cancel to a CancelButton. Back and
            // Esc on the removal page must return to setup even in ShowDialog.
            secondary.DialogResult = primary.DialogResult = DialogResult.None;
            if (choose)
            {
                runtime.Checked = data.Checked = false;
                InspectFolder();
            }
            else if (choosingRuntime)
            {
                bool newer = request.Kind == "Newer";
                title.Text = newer ? T("Newer UE4SS found", "Versão mais recente do UE4SS") :
                    request.Kind == "Older" ? T("Older UE4SS found", "Versão antiga do UE4SS") :
                    T("Unknown UE4SS build", "Versão desconhecida do UE4SS");
                summary.Text = (request.Kind == "Unknown" ?
                    T("Setup couldn't identify the installed build. ", "Não foi possível identificar a versão instalada. ") :
                    T("Installed version ", "Versão instalada ") + request.Installed + ". ") +
                    T("OSPlus includes ", "O OSPlus inclui ") + request.Bundled + ".";
                replace.Text = T("Back up and replace UE4SS.dll\r\nOther mods may crash or stop working.",
                    "Fazer backup e substituir o UE4SS.dll\r\nOutros mods podem travar ou parar de funcionar.");
                keep.Text = T("Install OSPlus only and keep UE4SS\r\n", "Instalar só o OSPlus e manter o UE4SS\r\n") +
                    (newer ? T("This newer version may make OSPlus unstable or crash the game.",
                        "A versão mais recente pode deixar o OSPlus instável ou travar o jogo.") :
                        T("This unknown build may make OSPlus unstable or crash the game.",
                        "A versão desconhecida pode deixar o OSPlus instável ou travar o jogo."));
                replace.Checked = keep.Checked = false;
                UpdateRuntimeAction();
            }
            else if (recovery)
            {
                title.Text = T("Existing OSPlus files found", "Arquivos do OSPlus encontrados");
                summary.Text = T("Setup will copy these files to OSPlus-backups in the game folder before installing. Settings and other mods will be kept.",
                    "Antes de instalar, vamos copiar estes arquivos para OSPlus-backups na pasta do jogo. Suas configurações e outros mods serão mantidos.");
                primary.Text = T("Back up & install", "Salvar e instalar");
            }
            else if (removing)
            {
                title.Text = T("Uninstall OSPlus?", "Desinstalar o OSPlus?");
                summary.Text = selectedFolder;
                runtime.Text = T("Also remove UE4SS, which other mods may need",
                    "Remover também o UE4SS, que pode ser necessário para outros mods");
                data.Text = T("Permanently delete my setups, settings, logs and sign-in data",
                    "Apagar de vez meus treinos, configurações, registros e dados de acesso");
                tip.Text = T("Leave both unchecked to keep your data and the shared mod loader.",
                    "Deixe as duas opções desmarcadas para manter seus dados e o carregador de mods.");
                primary.Text = T("Uninstall", "Desinstalar");
            }
            else if (running)
            {
                title.Text = uninstall ? T("Uninstalling OSPlus", "Desinstalando o OSPlus")
                    : T("Setting up OSPlus", "Instalando o OSPlus");
                summary.Text = T("Checking the game files…", "Verificando os arquivos do jogo…");
                tip.Text = T("Keep Omega Strikers closed until setup finishes.",
                    "Mantenha o Omega Strikers fechado até a instalação terminar.");
            }
            else if (done)
            {
                title.Text = uninstall ? T("OSPlus removed", "OSPlus removido") : T("Ready to play", "Tudo pronto");
                summary.Text = uninstall ? T("You can now open Omega Strikers from Steam.",
                    "Você já pode abrir o Omega Strikers pela Steam.") :
                    T("Launch Omega Strikers from Steam. You'll find Free Practice on the home screen.",
                      "Abra o Omega Strikers pela Steam. O Treino livre fica na tela inicial.");
                primary.Text = T("Finish", "Concluir");
            }
            else
            {
                title.Text = T("Setup couldn't finish", "Não foi possível concluir");
                summary.Text = T("Check the details below. Go back to retry or choose another folder.",
                    "Confira os detalhes abaixo. Volte para tentar de novo ou escolher outra pasta.");
                primary.Text = T("Back", "Voltar");
            }
            ResumeLayout();
            ActiveControl = reviewing ? secondary : choose && !primary.Enabled ? folder : running ? null : primary;
            Invalidate();
        }

        void BeginOperation()
        {
            if (page == Page.Runtime)
            {
                if (!replace.Checked && !(keep.Visible && keep.Checked)) return;
                runtimeApproval = (replace.Checked ? "Replace-" : "Keep-") + runtimeRequest.Token;
            }
            string approvalToken = recoveryToken;
            string approvedRuntime = runtimeApproval;
            uninstall = page == Page.Remove;
            bool removeRuntime = uninstall && runtime.Checked, removeData = uninstall && data.Checked;
            if (removeRuntime || removeData)
            {
                string prompt = T("Uninstall OSPlus and remove these items?", "Desinstalar o OSPlus e remover estes itens?") +
                    (removeRuntime ? "\r\n\r\n" + T("UE4SS. Other mods may stop working.",
                        "UE4SS. Outros mods podem parar de funcionar.") : "") +
                    (removeData ? "\r\n\r\n" + T("Your setups, settings, logs and sign-in data. This cannot be undone.",
                        "Seus treinos, configurações, registros e dados de acesso. Não dá para desfazer essa ação.") : "");
                if (MessageBox.Show(this, prompt, Text, MessageBoxButtons.YesNo, MessageBoxIcon.Warning,
                    MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
            }
            ShowPage(Page.Running);
            ThreadPool.QueueUserWorkItem(delegate {
                Thread.CurrentThread.CurrentUICulture = CultureInfo.GetCultureInfo(pt ? "pt-BR" : "en-US");
                string result;
                string token = null;
                RuntimeChoiceRequiredException request = null;
                Page next;
                try
                {
                    result = run(selectedFolder, uninstall, removeRuntime, removeData, delegate(string step) {
                        BeginInvoke((Action)delegate { summary.Text = step; });
                    }, approvalToken, approvedRuntime);
                    next = Page.Finished;
                }
                catch (RuntimeChoiceRequiredException e)
                {
                    request = e;
                    result = e.Message;
                    next = uninstall ? Page.Failed : Page.Runtime;
                }
                catch (RecoveryRequiredException e)
                {
                    result = e.Message;
                    next = uninstall ? Page.Failed : Page.Recovery;
                    token = e.Token;
                }
                catch (OperationCanceledException)
                {
                    // An elevated copy has opened on the same destination.
                    BeginInvoke((Action)delegate { page = Page.Choose; Close(); });
                    return;
                }
                catch (Exception e) { result = e.Message; next = Page.Failed; }
                BeginInvoke((Action)delegate { ShowPage(next, result ?? "", token, request); });
            });
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (page == Page.Running && e.CloseReason == CloseReason.UserClosing) e.Cancel = true;
            else DialogResult = page == Page.Finished ? DialogResult.OK : DialogResult.Cancel;
            base.OnFormClosing(e);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            Graphics g = e.Graphics;
            g.TranslateTransform(AutoScrollPosition.X, AutoScrollPosition.Y);
            g.ScaleTransform(scale, scale);
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.SetClip(new Rectangle(0, 0, Width96, 81));
            using (var gradient = new LinearGradientBrush(new Rectangle(0, 0, Width96, 81),
                Color.FromArgb(25, 61, 98), Color.FromArgb(24, 39, 70), 0f))
                g.FillRectangle(gradient, 0, 0, Width96, 81);
            using (var accent = new SolidBrush(Aqua))
            using (var trail = new SolidBrush(Color.FromArgb(30, Aqua)))
            using (var rim = new Pen(Aqua, 3))
            using (var ring = new Pen(Color.FromArgb(70, Aqua), 2))
            using (var name = new Font("Segoe UI Black", 37, FontStyle.Italic, GraphicsUnit.Pixel))
            using (var sub = new Font("Segoe UI", 15, FontStyle.Bold, GraphicsUnit.Pixel))
            {
                g.FillPolygon(trail, new Point[] { new Point(155, 81), new Point(398, 16),
                    new Point(415, 62), new Point(348, 81) });
                for (int i = 0; i < 3; i++) g.DrawEllipse(ring, 364-i*18, -1-i*18, 80+i*36, 80+i*36);
                g.DrawEllipse(rim, 380, 15, 48, 48);
                g.FillEllipse(accent, 386, 21, 36, 36);
                g.FillEllipse(Brushes.White, 390, 24, 26, 26);
                g.DrawString("OS", name, Brushes.White, 22, 14);
                g.DrawString("Plus", name, accent, 71, 14);
                g.DrawString("v" + version, sub, Brushes.White, 165, 36);
            }
            g.ResetClip();
            if (page == Page.Finished && !details.Visible)
            {
                using (var accent = new SolidBrush(Aqua))
                using (var tick = new Pen(Ink, 5) { LineJoin = LineJoin.Round })
                {
                    g.FillEllipse(accent, 281, 109, 58, 58);
                    g.DrawLines(tick, new Point[] { new Point(296, 137), new Point(307, 148), new Point(325, 128) });
                }
            }
            using (var line = new Pen(Line))
            using (var focus = new Pen(Aqua))
            using (var input = new SolidBrush(Ink))
            {
                g.DrawLine(line, 0, 327, Width96, 327);
                if (folder.Visible)
                {
                    g.FillRectangle(input, 32, 226, 443, 40);
                    g.DrawRectangle(folder.Focused ? focus : line, 32, 226, 443, 40);
                }
                if (details.Visible) g.FillRectangle(input, 32, 192, 556, 124);
            }
        }
    }
}
