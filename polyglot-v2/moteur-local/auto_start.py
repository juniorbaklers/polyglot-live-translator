"""Installation facultative d'un raccourci dans le Démarrage de l'utilisateur."""
import argparse
import os
import subprocess
import sys
from pathlib import Path
from startup import ROOT


def ps_quote(value):
    """Protège une valeur littérale dans une commande PowerShell, y compris les apostrophes du chemin."""
    return "'" + str(value).replace("'", "''") + "'"


def create_shortcut(link, pythonw, root, precision=False, light=False):
    """Crée un raccourci Windows vers le lanceur local, avec chemins correctement protégés et options de profil."""
    root = Path(root)
    launcher = root / 'launcher.py'
    arguments = '"' + str(launcher) + '"' + (' --precision' if precision else '')
    if light:
        arguments += ' --light'
    script = ("$ws=New-Object -ComObject WScript.Shell; "
              f"$s=$ws.CreateShortcut({ps_quote(link)}); "
              f"$s.TargetPath={ps_quote(pythonw)}; $s.Arguments={ps_quote(arguments)}; "
              f"$s.WorkingDirectory={ps_quote(root)}; $s.Description='Polyglot moteur local gratuit'; $s.Save()")
    subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script], check=True)


def shortcut_path():
    """Retourne l’emplacement du raccourci Polyglot dans le démarrage du compte Windows courant."""
    return Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs/Startup/Polyglot Local.lnk'


def install(precision=False):
    """Active le démarrage du moteur pour le compte Windows en utilisant l’environnement réellement installé."""
    if sys.platform != 'win32':
        raise RuntimeError('Cette installation automatique concerne Windows uniquement.')
    from runtime_tools import select_runtime
    python, light = select_runtime(ROOT)
    pythonw = python.with_name('pythonw.exe')
    if not pythonw.is_file():
        raise RuntimeError('Lancez INSTALLER.cmd dans ce dossier avant d’activer le démarrage automatique.')
    link = shortcut_path(); link.parent.mkdir(parents=True, exist_ok=True)
    create_shortcut(link, pythonw, ROOT, precision, light=light)
    subprocess.Popen([str(pythonw), str(ROOT / 'launcher.py')] + (['--precision'] if precision else []) + (['--light'] if light else []), cwd=ROOT)
    print('Démarrage automatique activé pour votre compte Windows, sans fenêtre CMD.')
    if precision: print('Mode précision : le modèle small doit avoir été installé avec INSTALLER_PRECISION.cmd.')
    print('Démarrage du moteur demandé. Le chargement des modèles peut prendre un moment.')
    print('Connexion automatique : cliquez sur Démarrer dans l’extension, sans code.')
    print('Gardez ce dossier à cet emplacement. Consultez moteur-auto.log si le moteur ne répond pas.')


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['install','remove','code']); parser.add_argument('--precision', action='store_true')
    args = parser.parse_args()
    if args.action == 'code':
        print('Aucun code requis. Cliquez sur Démarrer la traduction dans l’extension actuelle.'); return
    if sys.platform != 'win32': raise RuntimeError('Cette commande concerne Windows uniquement.')
    if args.action == 'install': install(args.precision)
    else:
        shortcut_path().unlink(missing_ok=True)
        print('Démarrage automatique désactivé. Le moteur déjà ouvert reste actif jusqu’à la fermeture de votre session Windows.')


if __name__ == '__main__':
    try: main()
    except Exception as error:
        print(f'Opération impossible : {error}'); raise SystemExit(1)
