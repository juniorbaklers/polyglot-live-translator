# GUIDE -- installe GUELAGLOU Direct (anciennement Polyglot Direct) : paquets (soundcard, python-docx, bibliotheques NVIDIA),
# modeles Whisper small et large-v3-turbo, raccourcis Bureau + menu Demarrer.
# Lance par INSTALLER_POLYGLOT_DIRECT.vbs. Journal : direct-locale\installation-direct.log
"""Installation de GUELAGLOU Direct (Internet necessaire une fois)."""
import ctypes
import subprocess
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
ENGINE = ROOT / "moteur-local"
LOG = APP_DIR / "installation-direct.log"
PACKAGES = ["soundcard", "python-docx", "nvidia-cublas-cu12", "nvidia-cudnn-cu12>=9,<10"]


def write(message):
    with open(LOG, "a", encoding="utf-8") as handle:
        handle.write(message + "\n")


def run(command):
    result = subprocess.run(command, capture_output=True, text=True, creationflags=0x08000000)
    write(" ".join(map(str, command))[:200] + "\n" + (result.stdout + result.stderr)[-1500:])
    return result.returncode == 0


def shortcuts():
    pythonw = ENGINE / ".venv" / "Scripts" / "pythonw.exe"
    script = APP_DIR / "polyglot_direct.py"
    icon = ROOT / "video-locale" / ("glou.ico" if (ROOT / "video-locale" / "glou.ico").exists() else "polyglot.ico")
    command = (
        "$ws=New-Object -ComObject WScript.Shell;"
        "foreach($p in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))){"
        "Remove-Item -LiteralPath (Join-Path $p 'Polyglot Direct.lnk') -ErrorAction SilentlyContinue;"
        "Remove-Item -LiteralPath (Join-Path $p 'GLOU Direct.lnk') -ErrorAction SilentlyContinue;"
        "$s=$ws.CreateShortcut((Join-Path $p 'GUELAGLOU Direct.lnk'));"
        f"$s.TargetPath='{pythonw}';$s.Arguments='\"{script}\"';$s.WorkingDirectory='{ROOT}';"
        f"$s.IconLocation='{icon},0';$s.Description='Traduction en direct des reunions et des directs';$s.Save()}}"
    )
    return run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", command])


def main():
    LOG.write_text("", encoding="utf-8")
    run([sys.executable, "-m", "pip", "install", *PACKAGES])
    sys.path.insert(0, str(ENGINE))
    import gpu
    from huggingface_hub import snapshot_download
    names = ["small"] + (["large-v3-turbo"] if gpu.cuda_available() else [])
    for name in names:
        repo = {"large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo"}.get(name, f"Systran/faster-whisper-{name}")
        write(f"Modele {name} : " + snapshot_download(repo, cache_dir=str(ENGINE / "models")))
    ok = shortcuts()
    write("Carte NVIDIA : " + ("oui" if gpu.cuda_available() else "non (processeur)"))
    return ok


if __name__ == "__main__":
    try:
        main()
        write("OK")
        if "--silencieux" not in sys.argv:
            ctypes.windll.user32.MessageBoxW(0, "GUELAGLOU Direct est installé.\n\nIcône « GUELAGLOU Direct » sur le Bureau.",
                                             "GUELAGLOU Direct", 0x40)
    except Exception as error:
        write("ERREUR : " + str(error))
        ctypes.windll.user32.MessageBoxW(0, str(error), "GUELAGLOU Direct", 0x10)
