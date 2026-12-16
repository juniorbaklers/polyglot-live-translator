"""Accelere Meta MMS (reconnaissance des langues africaines) et les voix MMS avec une carte NVIDIA.

Remplace torch « processeur » par la meme version de torch pour CUDA (environ 2,5 Go, licence BSD-3).
Verifie ensuite un vrai calcul sur la carte ; en cas d'echec, remet automatiquement la version processeur.
Sans carte NVIDIA : ne fait rien (GUELAGLOU marche deja sur le processeur).

Usage : double-cliquer INSTALLER_CARTE_NVIDIA.cmd (Internet necessaire une fois).
"""
import subprocess
import sys

CHECK = "import torch; x = torch.ones(256, 256, device='cuda'); print(torch.__version__, float((x @ x).sum()))"


def pip(*args):
    return subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir", *args]).returncode


def main():
    import capacite
    if not capacite.cuda():
        print("Aucune carte NVIDIA utilisable : rien à faire, GUELAGLOU utilise le processeur.")
        return
    import torch
    if torch.cuda.is_available():
        print(f"torch {torch.__version__} utilise déjà la carte NVIDIA.")
        return
    version = torch.__version__.split("+")[0]
    for tag in ("cu130", "cu128", "cu126", "cu129"):
        print(f"Essai de torch {version} pour CUDA ({tag})…", flush=True)
        if pip("--no-deps", "--force-reinstall", f"torch=={version}", "--index-url", f"https://download.pytorch.org/whl/{tag}") == 0:
            if subprocess.run([sys.executable, "-c", CHECK]).returncode == 0:
                print("Carte NVIDIA activée pour Meta MMS. Redémarrez GUELAGLOU Vidéo.")
                return
    print("La carte n'a pas pu être utilisée : retour à la version processeur.")
    pip("--no-deps", "--force-reinstall", f"torch=={version}", "--index-url", "https://download.pytorch.org/whl/cpu")


if __name__ == "__main__":
    main()
