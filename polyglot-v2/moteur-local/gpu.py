# GUIDE -- acceleration NVIDIA de Whisper (carte graphique, CUDA 12 + cuDNN 9).
#  - enable_cuda() : rend visibles les bibliotheques NVIDIA installees par pip (paquets nvidia-cublas-cu12,
#    nvidia-cudnn-cu12) avant de charger Whisper. Sans elles, tout continue sur le processeur.
#  - load_whisper(nom) : charge Whisper sur la carte NVIDIA (float16) si possible, sinon processeur (int8).
#    Renvoie (modele, "carte NVIDIA" ou "processeur").
# Licence des bibliotheques NVIDIA : licence NVIDIA (gratuite, redistribution autorisee).
"""Chargement de Whisper sur la carte graphique NVIDIA, avec retour automatique au processeur."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"
_done = False


def enable_cuda():
    """Ajoute les dossiers bin des paquets NVIDIA au chemin de recherche des DLL (Windows)."""
    global _done
    if _done:
        return
    _done = True
    for base in map(Path, sys.path):
        nvidia = base / "nvidia"
        if not nvidia.is_dir():
            continue
        for folder in nvidia.glob("*/bin"):
            try:
                os.add_dll_directory(str(folder))
            except (OSError, AttributeError):
                pass
            os.environ["PATH"] = str(folder) + os.pathsep + os.environ.get("PATH", "")


def cuda_available():
    enable_cuda()
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False


def load_whisper(name, threads=4):
    """Whisper sur la carte NVIDIA si possible (essai reel), sinon sur le processeur."""
    from faster_whisper import WhisperModel
    import numpy as np
    if cuda_available():
        try:
            model = WhisperModel(name, device="cuda", compute_type="float16", download_root=str(MODELS),
                                 local_files_only=True)
            # Essai sur 1 s de silence : verifie que cuBLAS/cuDNN se chargent vraiment.
            list(model.transcribe(np.zeros(16000, np.float32), language="en", beam_size=1)[0])
            return model, "carte NVIDIA"
        except Exception as error:
            print(f"Carte NVIDIA indisponible pour Whisper ({error}) : processeur utilise.", flush=True)
    model = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=threads, download_root=str(MODELS),
                         local_files_only=True)
    return model, "processeur"


def installed(name):
    """Le modele Whisper est-il deja telecharge (cache Hugging Face dans models/) ?"""
    repo = {"large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo"}.get(name, f"Systran/faster-whisper-{name}")
    return (MODELS / ("models--" + repo.replace("/", "--"))).is_dir()
