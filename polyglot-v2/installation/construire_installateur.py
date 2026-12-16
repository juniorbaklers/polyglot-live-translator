"""Fabrique « Installer GUELAGLOU.exe » (pour les testeurs) sur le PC de l'administrateur.

    python installation/construire_installateur.py
Le logiciel est pris dans ce dossier SANS les fichiers personnels (cles, reglages, memoire, journaux, environnements,
modeles, dossier de tests), mis dans un zip, puis integre au programme compile par le compilateur C# de Windows.
Resultat : distribution/Installer GUELAGLOU.exe
"""
import fnmatch
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "distribution"
FOLDERS = ("moteur-local", "video-locale", "direct-locale", "extension", "documentation", "installation")
# fichiers et dossiers jamais livres (personnels, generes sur chaque PC, ou trop gros)
NEVER = ("*.log", "*.json.bak", "*.sqlite3*", "*.pyc", "*.wav", "*.lien", "*.lnk", "*.exe", "*.tgz",
         "ia_en_ligne.json", "glou_*.json", "styles_perso.json", "installation.json", "installation-ok.txt",
         "fichiers_ecrits_par_glou.json", "RAPPORT_ESPACE.txt", "*.polyglot.json", "*.polyglot-new", ".moteur-lock")
NEVER_DIRS = {".venv", ".venv-leger", ".venv-afrique", "models", "__pycache__", "_tests", "distribution", ".git",
              "voix", "voices", "Polyglot_Complet_1_25", "outputs_tmp"}
TOP_FILES = ("CREDITS_LICENCES.txt", "LICENSE", "LISEZ-MOI_TESTEURS.txt", "README.md", "INSTALLATION.txt",
             "DEMARRER_POLYGLOT.vbs", "REDEMARRER_POLYGLOT.vbs", "DIAGNOSTIC_POLYGLOT.vbs", "CONFIGURER_IA_EN_LIGNE.vbs",
             "INSTALLER_POLYGLOT.vbs", "INSTALLER_POLYGLOT_VIDEO.vbs", "INSTALLER_POLYGLOT_DIRECT.vbs")


def wanted(path):
    relative = path.relative_to(ROOT)
    if any(part in NEVER_DIRS or part.startswith((".venv", "_sauvegarde")) for part in relative.parts[:-1]):
        return False
    return not any(fnmatch.fnmatch(path.name, pattern) for pattern in NEVER)


def build_zip(target):
    files = [ROOT / name for name in TOP_FILES if (ROOT / name).is_file()]
    for folder in FOLDERS:
        files += [p for p in (ROOT / folder).rglob("*") if p.is_file() and wanted(p)]
    # l'extension a besoin de son manifest.json (le filtre glou_*.json ne le touche pas)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            archive.write(path, "GUELAGLOU/" + path.relative_to(ROOT).as_posix())
    return files


def find_csc():
    windows = Path(r"C:\Windows\Microsoft.NET")
    for folder in ("Framework64", "Framework"):
        for version in sorted((windows / folder).glob("v4*"), reverse=True):
            if (version / "csc.exe").is_file():
                return version / "csc.exe"
    return None


def main():
    OUT.mkdir(exist_ok=True)
    package = OUT / "guelaglou.zip"
    files = build_zip(package)
    print(f"{len(files)} fichiers, {package.stat().st_size / 1e6:.2f} Mo")
    for path in files:
        name = path.name.lower()
        if name in ("ia_en_ligne.json", "styles_perso.json") or "sqlite" in name or "_tests" in path.parts:
            raise SystemExit(f"Fichier personnel trouvé dans le paquet : {path}")
    csc = find_csc()
    if csc is None:
        raise SystemExit("Compilateur C# de Windows introuvable (.NET Framework 4).")
    exe = OUT / "Installer GUELAGLOU.exe"
    icon = ROOT / "video-locale" / "glou.ico"
    result = subprocess.run([str(csc), "/nologo", "/target:winexe", "/optimize+", "/codepage:65001",
                             f"/win32icon:{icon}", f"/out:{exe}", f"/resource:{package},guelaglou.zip",
                             "/reference:System.Windows.Forms.dll", "/reference:System.Drawing.dll",
                             "/reference:System.IO.Compression.dll", "/reference:System.IO.Compression.FileSystem.dll",
                             str(ROOT / "installation" / "installateur.cs")],
                            capture_output=True, text=True)
    print((result.stdout + result.stderr).strip())
    if result.returncode or not exe.is_file():
        raise SystemExit("Compilation impossible.")
    package.unlink()
    print(f"Créé : {exe} ({exe.stat().st_size / 1e6:.2f} Mo)")


if __name__ == "__main__":
    main()
