"""Installe GUELAGLOU Video (anciennement Polyglot Video) : compile le .exe avec son icone et cree les raccourcis
Bureau et menu Demarrer, installe Pillow si besoin (Internet une fois). Aucun droit administrateur."""
import ctypes
import os
import subprocess
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
EXE = ROOT / "GUELAGLOU Vidéo.exe"
ICON_FILE = APP_DIR / ("glou.ico" if (APP_DIR / "glou.ico").exists() else "polyglot.ico")
LOG = APP_DIR / "installation-video.log"


def write(message):
    with open(LOG, "a", encoding="utf-8") as handle:
        handle.write(message + "\n")


def find_csc():
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    for folder in ("Framework64", "Framework"):
        for version in sorted((windir / "Microsoft.NET" / folder).glob("v4*"), reverse=True):
            if (version / "csc.exe").is_file():
                return version / "csc.exe"
    return None


def ps_quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def ensure_pillow():
    """Phase 5 : Pillow (licence MIT-CMU) dessine les sous-titres incrustes. Installe s'il manque."""
    try:
        import PIL  # noqa: F401
        return
    except ImportError:
        pass
    result = subprocess.run([sys.executable, "-m", "pip", "install", "pillow"], capture_output=True, text=True,
                            creationflags=0x08000000)
    write("Pillow : " + (result.stdout + result.stderr).strip()[-500:])


def main():
    LOG.write_text("", encoding="utf-8")
    ensure_pillow()
    csc = find_csc()
    if csc is None:
        raise RuntimeError("Compilateur C# de Windows introuvable (.NET Framework 4).")
    result = subprocess.run([str(csc), "/nologo", "/target:winexe", "/optimize+", "/codepage:65001",
                             f"/win32icon:{ICON_FILE}", f"/out:{EXE}",
                             "/reference:System.Windows.Forms.dll", str(APP_DIR / "launcher.cs")],
                            capture_output=True, text=True, creationflags=0x08000000)
    write("csc : " + (result.stdout + result.stderr).strip())
    if result.returncode or not EXE.is_file():
        raise RuntimeError("Compilation du programme impossible. Voir installation-video.log.")
    write(f"Programme cree : {EXE}")
    script = (
        "$ws=New-Object -ComObject WScript.Shell;"
        "$places=@([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'));"
        "foreach($p in $places){"
        # Ancien nom : le raccourci « Polyglot Vidéo » est remplace par « GUELAGLOU Vidéo ».
        "Remove-Item -LiteralPath (Join-Path $p 'Polyglot Vidéo.lnk') -ErrorAction SilentlyContinue;"
        "Remove-Item -LiteralPath (Join-Path $p 'GLOU Vidéo.lnk') -ErrorAction SilentlyContinue;"
        f"$s=$ws.CreateShortcut((Join-Path $p 'GUELAGLOU Vidéo.lnk'));"
        f"$s.TargetPath={ps_quote(EXE)};$s.WorkingDirectory={ps_quote(ROOT)};"
        f"$s.IconLocation={ps_quote(str(EXE) + ',0')};"
        "$s.Description='Lecteur vidéo local avec traduction et sous-titres';$s.Save();"
        "Write-Output (Join-Path $p 'GUELAGLOU Vidéo.lnk')}"
    )
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
                            capture_output=True, text=True, creationflags=0x08000000)
    write("Raccourcis : " + (result.stdout + result.stderr).strip())
    if result.returncode:
        raise RuntimeError("Le programme est créé, mais les raccourcis n'ont pas pu être ajoutés.")


if __name__ == "__main__":
    try:
        main()
        write("OK")
        if "--silencieux" not in sys.argv:
            ctypes.windll.user32.MessageBoxW(0, "GUELAGLOU Vidéo est installé.\n\nVous le trouverez sur le Bureau et dans le menu Démarrer.",
                                             "GUELAGLOU Vidéo", 0x40)
    except Exception as error:
        write("ERREUR : " + str(error))
        ctypes.windll.user32.MessageBoxW(0, str(error), "GUELAGLOU Vidéo", 0x10)
