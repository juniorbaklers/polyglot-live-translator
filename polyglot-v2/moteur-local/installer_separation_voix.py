# GUIDE -- installe la separation voix / musique (Phase 2, 18/12/2026) : Demucs de Meta (licence MIT).
#  - torch : garde tel quel s'il est la (version carte NVIDIA comprise) ; absent (ordinateur de test) : version
#    processeur installee.
#  - Paquets : demucs 4.0.1 et ses dependances pures Python (dora-search, einops, julius, openunmix, pyyaml, tqdm,
#    toutes MIT ou BSD), installes SANS toucher a torch : torch (deja la, version carte NVIDIA si elle a ete
#    activee) n'est jamais remplace.
#  - torchaudio (BSD-2) : seulement s'il existe une version assortie a torch ; sinon separation_voix.py s'en passe.
#  - Modele htdemucs (MIT, environ 80 Mo) telecharge dans models/demucs, puis essai sur 3 s de son.
# Usage : INSTALLER_SEPARATION_VOIX.cmd (Internet une seule fois). Relancer ne retelecharge rien.
"""Installation de Demucs (separation voix / musique) pour GUELAGLOU."""
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
PACKAGES = ["dora-search", "einops", "julius>=0.2.3", "pyyaml", "tqdm"]


def pip(*args):
    return subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *args]).returncode


def main():
    try:
        import torch
        print(f"torch {torch.__version__} garde tel quel.", flush=True)
    except ImportError:
        # Ordinateur de test sans torch : version « processeur » (BSD-3, environ 200 Mo). Une carte NVIDIA
        # pourra ensuite etre activee par INSTALLER_CARTE_NVIDIA.cmd.
        print("torch absent : installation de la version processeur (environ 200 Mo)…", flush=True)
        if pip("torch", "--index-url", "https://download.pytorch.org/whl/cpu") != 0:
            raise SystemExit("Installation de torch impossible (Internet ?).")
        import torch
    # 1) demucs et openunmix sans leurs dependances (elles reinstalleraient torch / torchaudio)
    if pip("--no-deps", "demucs==4.0.1", "openunmix") != 0:
        raise SystemExit("Installation de demucs impossible (Internet ?).")
    if pip(*PACKAGES) != 0:
        raise SystemExit("Installation des dependances de demucs impossible.")
    # 2) torchaudio assorti a torch, si la version existe (facultatif)
    try:
        import torchaudio  # noqa: F401
        print("torchaudio deja present.")
    except Exception:
        version = torch.__version__.split("+")[0]
        cuda = getattr(torch.version, "cuda", None)
        tag = "cu" + cuda.replace(".", "") if cuda else "cpu"
        if pip("--no-deps", f"torchaudio=={version}", "--index-url", f"https://download.pytorch.org/whl/{tag}") != 0:
            print("torchaudio assorti introuvable : ce n'est pas grave, GUELAGLOU s'en passe.")
    # 3) modele htdemucs dans models/demucs (torch.hub), puis essai
    import separation_voix
    separation_voix.MODELS.mkdir(parents=True, exist_ok=True)
    torch.hub.set_dir(str(separation_voix.MODELS))
    separation_voix._torchaudio_or_stub()
    from demucs.pretrained import get_model
    print("Telechargement du modele htdemucs (environ 80 Mo)…", flush=True)
    get_model(separation_voix.MODEL_NAME)
    import numpy as np
    t = np.arange(3 * separation_voix.SR) / separation_voix.SR
    test = np.stack([0.2 * np.sin(2 * np.pi * 220 * t)] * 2).astype(np.float32)
    voice, music = separation_voix.separate(test)
    assert voice.shape == test.shape and music.shape == test.shape
    label = separation_voix.device_label()
    print(f"Separation voix / musique prete ({label}).")
    print("Dans GUELAGLOU Video : exportez avec « Remplacer la voix, garder la musique ».")
    return label


if __name__ == "__main__":
    # Resultat garde dans installation-separation.log (dossier moteur-local) : lisible meme si la fenetre est fermee.
    import traceback
    LOG = Path(__file__).resolve().parent / "installation-separation.log"
    try:
        LOG.write_text(f"OK ({main()})\n", encoding="utf-8")
    except BaseException:
        LOG.write_text("ERREUR\n" + traceback.format_exc(), encoding="utf-8")
        raise
