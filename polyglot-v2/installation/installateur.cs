// « Installer GUELAGLOU.exe » : installateur en un seul fichier pour les testeurs.
// Contient le logiciel (ressource guelaglou.zip). Etapes : decompresser dans le dossier choisi, installer Python 3.11
// pour l'utilisateur si absent (python.org, sans droits administrateur), puis lancer installation/installer_testeur.py.
// Compile par installation/construire_installateur.py avec le compilateur C# de Windows (.NET Framework 4).
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

class Installateur : Form
{
    const string PythonUrl = "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe";
    TextBox folder, log;
    CheckBox direct;
    Button install, browse, open;
    Label step;
    ProgressBar bar;
    string root;
    bool finished;

    [STAThread]
    static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Installateur());
    }

    Installateur()
    {
        Text = "Installer GUELAGLOU";
        try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
        Font = new Font("Segoe UI", 10f);
        ClientSize = new Size(720, 560);
        MinimumSize = new Size(640, 480);
        BackColor = Color.FromArgb(245, 247, 244);
        StartPosition = FormStartPosition.CenterScreen;

        var title = new Label { Text = "GUELAGLOU — Traduction · Sous-titres · Doublage", Font = new Font("Segoe UI", 15f, FontStyle.Bold),
                                AutoSize = true, Location = new Point(20, 16), ForeColor = Color.FromArgb(46, 78, 58) };
        var hint = new Label { Text = "Version de test. L'installation télécharge les bibliothèques et les modèles (Internet nécessaire,\n" +
                                      "environ 3 à 5 Go, 15 à 40 minutes). Aucun droit administrateur n'est demandé.",
                               AutoSize = true, Location = new Point(22, 54), ForeColor = Color.FromArgb(90, 98, 92) };
        var where = new Label { Text = "Dossier d'installation :", AutoSize = true, Location = new Point(22, 104) };
        folder = new TextBox { Location = new Point(22, 128), Width = 560, Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right,
                               Text = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "GUELAGLOU") };
        browse = new Button { Text = "Choisir…", Location = new Point(592, 126), Width = 106, Anchor = AnchorStyles.Top | AnchorStyles.Right };
        browse.Click += delegate {
            using (var dialog = new FolderBrowserDialog { Description = "Dossier où installer GUELAGLOU" })
                if (dialog.ShowDialog(this) == DialogResult.OK) folder.Text = Path.Combine(dialog.SelectedPath, "GUELAGLOU");
        };
        direct = new CheckBox { Text = "Installer aussi GUELAGLOU Direct (traduction en direct du son de l'ordinateur)", AutoSize = true,
                                Location = new Point(22, 162), Checked = true };
        step = new Label { Text = "Prêt.", AutoSize = true, Location = new Point(22, 196), Font = new Font("Segoe UI", 10f, FontStyle.Bold) };
        bar = new ProgressBar { Location = new Point(22, 222), Width = 676, Height = 14, Maximum = 6,
                                Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right };
        log = new TextBox { Location = new Point(22, 246), Size = new Size(676, 240), Multiline = true, ReadOnly = true,
                            ScrollBars = ScrollBars.Vertical, BackColor = Color.White, Font = new Font("Consolas", 9f),
                            Anchor = AnchorStyles.Top | AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right };
        install = new Button { Text = "Installer", Location = new Point(578, 502), Size = new Size(120, 38),
                               Anchor = AnchorStyles.Bottom | AnchorStyles.Right, BackColor = Color.FromArgb(78, 122, 92),
                               ForeColor = Color.White, FlatStyle = FlatStyle.Flat, Font = new Font("Segoe UI", 10.5f, FontStyle.Bold) };
        install.Click += delegate { Start(); };
        open = new Button { Text = "Ouvrir GUELAGLOU Vidéo", Location = new Point(352, 502), Size = new Size(216, 38), Visible = false,
                            Anchor = AnchorStyles.Bottom | AnchorStyles.Right };
        open.Click += delegate {
            string exe = Path.Combine(root, "video-locale", "GUELAGLOU Vidéo.exe");
            if (File.Exists(exe)) Process.Start(exe);
            Close();
        };
        Controls.AddRange(new Control[] { title, hint, where, folder, browse, direct, step, bar, log, install, open });
        FormClosing += (s, e) => {
            if (!install.Enabled && !open.Visible &&
                MessageBox.Show(this, "L'installation est en cours. Voulez-vous vraiment l'arrêter ?", "GUELAGLOU",
                                MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes)
                e.Cancel = true;
        };
    }

    void Say(string line)
    {
        if (InvokeRequired) { BeginInvoke(new Action<string>(Say), line); return; }
        if (line.StartsWith("ETAPE "))
        {
            int n;
            if (int.TryParse(line.Substring(6, 1), out n)) bar.Value = Math.Min(bar.Maximum, n);
            step.Text = line.Substring(10).Trim();
        }
        log.AppendText(line + Environment.NewLine);
    }

    void Start()
    {
        if (finished) { Close(); return; }
        root = Path.GetFullPath(folder.Text.Trim());
        install.Enabled = browse.Enabled = folder.Enabled = direct.Enabled = false;
        bool withDirect = direct.Checked;
        new Thread(() => {
            try { Work(withDirect); }
            catch (Exception error)
            {
                Say("ERREUR : " + error.Message);
                BeginInvoke(new Action(() => {
                    step.Text = "L'installation s'est arrêtée.";
                    install.Enabled = browse.Enabled = folder.Enabled = direct.Enabled = true;
                    install.Text = "Réessayer";
                    MessageBox.Show(this, error.Message + "\n\nLe détail est dans le fichier installation.log du dossier choisi. " +
                                    "Vous pouvez réessayer : ce qui est déjà installé est gardé.", "GUELAGLOU",
                                    MessageBoxButtons.OK, MessageBoxIcon.Error);
                }));
            }
        }) { IsBackground = true }.Start();
    }

    void Work(bool withDirect)
    {
        Say("ETAPE 0/6 Décompression du logiciel…");
        Directory.CreateDirectory(root);
        using (Stream stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("guelaglou.zip"))
        using (var zip = new ZipArchive(stream))
        {
            foreach (ZipArchiveEntry entry in zip.Entries)
            {
                string name = entry.FullName.Replace('/', '\\');
                int cut = name.IndexOf('\\');
                if (cut < 0 || string.IsNullOrEmpty(entry.Name)) continue;     // dossier racine « GUELAGLOU\ » retire
                string target = Path.GetFullPath(Path.Combine(root, name.Substring(cut + 1)));
                if (!target.StartsWith(root, StringComparison.OrdinalIgnoreCase)) continue;
                Directory.CreateDirectory(Path.GetDirectoryName(target));
                entry.ExtractToFile(target, true);
            }
        }
        Say("   Fichiers copiés dans " + root);

        string python = FindPython();
        if (python == null)
        {
            Say("Python 3.11 absent : téléchargement depuis python.org (environ 25 Mo)…");
            ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072;            // TLS 1.2
            string setup = Path.Combine(Path.GetTempPath(), "python-3.11.9-amd64.exe");
            using (var client = new WebClient()) client.DownloadFile(PythonUrl, setup);
            Say("Installation de Python 3.11 pour votre compte (sans droits administrateur)…");
            var p = Process.Start(new ProcessStartInfo(setup,
                "/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 InstallLauncherAllUsers=0 Include_test=0 Shortcuts=0")
                { UseShellExecute = false });
            p.WaitForExit();
            python = FindPython();
            if (python == null) throw new Exception("Python 3.11 n'a pas pu être installé. Installez-le depuis python.org, puis réessayez.");
        }
        Say("   Python : " + python);

        var info = new ProcessStartInfo(python, "-u \"" + Path.Combine(root, "installation", "installer_testeur.py") + "\" \"" + root + "\"" +
                                        (withDirect ? " --direct" : ""))
        { UseShellExecute = false, RedirectStandardOutput = true, RedirectStandardError = true, CreateNoWindow = true,
          WorkingDirectory = root };
        info.EnvironmentVariables["PYTHONUTF8"] = "1";
        info.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
        info.StandardOutputEncoding = System.Text.Encoding.UTF8;
        info.StandardErrorEncoding = System.Text.Encoding.UTF8;
        string last = "";
        using (var process = Process.Start(info))
        {
            process.ErrorDataReceived += (s, e) => { if (!string.IsNullOrEmpty(e.Data)) last = e.Data; };
            process.BeginErrorReadLine();
            string line;
            while ((line = process.StandardOutput.ReadLine()) != null)
            {
                Say(line);
                if (line.StartsWith("ERREUR")) last = line.Substring(6).Trim();
            }
            process.WaitForExit();
            if (process.ExitCode != 0) throw new Exception(string.IsNullOrEmpty(last) ? "L'installation a échoué." : last);
        }
        BeginInvoke(new Action(() => {
            bar.Value = bar.Maximum;
            step.Text = "GUELAGLOU est installé.";
            open.Visible = true;
            install.Text = "Fermer";
            install.Enabled = true;
            finished = true;
            MessageBox.Show(this, "GUELAGLOU est installé.\n\n« GUELAGLOU Vidéo » est sur le Bureau et dans le menu Démarrer." +
                            "\n\nLisez LISEZ-MOI_TESTEURS.txt dans le dossier d'installation (code d'accès, extension Chrome).",
                            "GUELAGLOU", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }));
    }

    static string FindPython()
    {
        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string[] places = {
            Path.Combine(local, @"Programs\Python\Python311\python.exe"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), @"Python311\python.exe"),
        };
        foreach (string place in places) if (File.Exists(place)) return place;
        try
        {
            var info = new ProcessStartInfo("py", "-3.11 -c \"import sys,struct;print(sys.executable if struct.calcsize('P')==8 else '')\"")
            { UseShellExecute = false, RedirectStandardOutput = true, CreateNoWindow = true };
            using (var p = Process.Start(info))
            {
                string output = p.StandardOutput.ReadToEnd().Trim();
                p.WaitForExit();
                if (p.ExitCode == 0 && File.Exists(output)) return output;
            }
        }
        catch { }
        return null;
    }
}
