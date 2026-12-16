"""Installation complete de GUELAGLOU (moteur + Video + Direct) sans fenetre, pour l'installateur .exe.

Lance par « Installer GUELAGLOU.exe » avec le Python 3.11 de l'ordinateur :
    python installer_testeur.py <dossier> [--direct]
Chaque etape ecrit une ligne « ETAPE n/6 ... » que l'installateur affiche ; le detail va dans installation.log.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
ENGINE = ROOT / "moteur-local"
LOG = ROOT / "installation.log"
NO_WINDOW = 0x08000000


def say(text):
    print(text, flush=True)
    with open(LOG, "a", encoding="utf-8") as handle:
        handle.write(text + "\n")


def run(args, cwd, env=None):
    with subprocess.Popen(args, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                          encoding="utf-8", errors="replace", creationflags=NO_WINDOW) as process:
        for line in process.stdout:
            line = line.rstrip()
            if line:
                with open(LOG, "a", encoding="utf-8") as handle:
                    handle.write(line + "\n")
                if line.startswith(("Téléchargement", "Installation", "Successfully installed", "Collecting")):
                    print("   " + line[:150], flush=True)
        if process.wait() != 0:
            raise RuntimeError(f"Échec de : {' '.join(str(a) for a in args[:4])}… (détails dans installation.log)")


def main():
    if sys.version_info[:2] != (3, 11) or sys.maxsize <= 2 ** 32:
        raise RuntimeError("Python 3.11 64 bits est nécessaire.")
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env.pop("POLYGLOT_TRANSLATION_BACKEND", None)
    python = ENGINE / ".venv" / "Scripts" / "python.exe"
    say("ETAPE 1/6 Préparation de l'environnement Python…")
    if not python.is_file():
        run([sys.executable, "-m", "venv", str(ENGINE / ".venv")], ENGINE, env)
    run([str(python), "-m", "pip", "install", "--upgrade", "--no-cache-dir", "pip"], ENGINE, env)
    say("ETAPE 2/6 Installation du moteur de traduction…")
    run([str(python), "-m", "pip", "install", "--no-cache-dir", "-r", "requirements.txt"], ENGINE, env)
    say("ETAPE 3/6 Installation de la partie vidéo (lecture, sous-titres, export, voix, liens)…")
    run([str(python), "-m", "pip", "install", "--no-cache-dir", "-r", "requirements-video.txt"], ENGINE, env)
    say("ETAPE 4/6 Téléchargement des modèles de traduction et de reconnaissance (le plus long)…")
    run([str(python), "install_models.py"], ENGINE, env)
    (ROOT / "installation.json").write_text(json.dumps(
        {"version": 1, "root": str(ROOT), "python": str(python), "light": False}, indent=2), encoding="utf-8")
    say("ETAPE 5/6 Création de « GUELAGLOU Vidéo » (Bureau et menu Démarrer)…")
    pythonw = python.with_name("pythonw.exe")
    run([str(python), str(ROOT / "video-locale" / "installer_video.py"), "--silencieux"], ROOT / "video-locale", env)
    if "--direct" in sys.argv:
        run([str(python), str(ROOT / "direct-locale" / "installer_direct.py"), "--silencieux"], ROOT / "direct-locale", env)
    say("ETAPE 6/6 Raccourci du moteur pour l'extension Chrome…")
    sys.path.insert(0, str(ENGINE))
    try:
        from auto_start import create_shortcut
        create_shortcut(ROOT / "DEMARRER_POLYGLOT.lnk", pythonw, ENGINE, light=False)
    except Exception as error:                      # sans gravite : DEMARRER_POLYGLOT.vbs reste disponible
        say(f"   (raccourci du moteur non créé : {error})")
    say("TERMINE")


if __name__ == "__main__":
    try:
        LOG.write_text("", encoding="utf-8")
        main()
    except Exception as error:
        say("ERREUR " + str(error))
        sys.exit(1)
