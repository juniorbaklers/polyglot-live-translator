// Lanceur de Polyglot Video : ouvre le logiciel avec le Python du moteur Polyglot.
// Compile sur le PC avec le compilateur C# fourni par Windows (csc.exe).
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("Polyglot Vidéo")]
[assembly: System.Reflection.AssemblyProduct("Polyglot Vidéo")]
[assembly: System.Reflection.AssemblyDescription("Lecteur vidéo local avec traduction et sous-titres")]
[assembly: System.Reflection.AssemblyVersion("2.0.0.0")]

static class PolyglotVideo
{
    [STAThread]
    static void Main(string[] args)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, @"moteur-local\.venv\Scripts\pythonw.exe");
        string script = Path.Combine(root, @"video-locale\polyglot_video.py");
        if (!File.Exists(python) || !File.Exists(script))
        {
            MessageBox.Show("Le moteur Polyglot est introuvable à côté de ce programme.\n\n" +
                            "Gardez « Polyglot Vidéo.exe » dans le dossier Polyglot_Sans_Code_V14, " +
                            "ou relancez INSTALLER_POLYGLOT.vbs.", "Polyglot Vidéo",
                            MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }
        string arguments = "\"" + script + "\"";
        if (args.Length > 0) arguments += " \"" + args[0] + "\"";
        ProcessStartInfo start = new ProcessStartInfo(python, arguments);
        start.WorkingDirectory = Path.Combine(root, "moteur-local");
        start.UseShellExecute = false;
        try { Process.Start(start); }
        catch (Exception error)
        {
            MessageBox.Show("Démarrage impossible : " + error.Message, "Polyglot Vidéo",
                            MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
