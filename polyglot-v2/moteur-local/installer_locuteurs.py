# GUIDE -- installe la reconnaissance des personnes qui parlent (Phase 3, 24/12/2026).
#  - Paquet sherpa-onnx (Apache-2.0) : version Windows toute faite (pip), fonctionne sur le processeur.
#  - Modele pyannote segmentation-3.0 (MIT, (c) CNRS, environ 7 Mo) : archive officielle de sherpa-onnx,
#    decompressee dans models/locuteurs/sherpa-onnx-pyannote-segmentation-3-0 (avec son fichier LICENSE).
#  - Modele WeSpeaker CAM++ VoxCeleb (Apache-2.0, poids CC BY 4.0, environ 29 Mo) : models/locuteurs.
#    Adresses : publications GitHub de sherpa-onnx (le nom « speaker-recongition-models » contient une faute
#    de frappe d'origine : il ne faut pas la corriger). En secours : copie Hugging Face (csukuangfj).
#  - Essai a la fin : 4 s de son synthetique passent dans locuteurs.diarize().
# Usage : INSTALLER_LOCUTEURS.cmd (Internet une seule fois). Relancer ne retelecharge rien.
"""Installation de la reconnaissance des personnes (sherpa-onnx) pour GUELAGLOU."""
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
GITHUB = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
SEGMENTATION_URL = GITHUB + "speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2"
EMBEDDING_URL = GITHUB + "speaker-recongition-models/wespeaker_en_voxceleb_CAM++.onnx"


def pip(*args):
    return subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *args]).returncode


def download(url, path):
    """Telecharge url dans path (fichier .part puis renomme : un telechargement coupe ne laisse rien de faux)."""
    part = path.with_name(path.name + ".part")
    print(f"Téléchargement de {path.name}…", flush=True)
    with urllib.request.urlopen(url, timeout=60) as response, open(part, "wb") as handle:
        while True:
            block = response.read(1 << 20)
            if not block:
                break
            handle.write(block)
    part.replace(path)


def main():
    if pip("sherpa-onnx") != 0:
        raise SystemExit("Installation de sherpa-onnx impossible (Internet ?).")
    import locuteurs
    locuteurs.MODELS.mkdir(parents=True, exist_ok=True)
    # 1) segmentation pyannote 3.0
    if not locuteurs.SEGMENTATION.is_file():
        archive = locuteurs.MODELS / "segmentation.tar.bz2"
        try:
            download(SEGMENTATION_URL, archive)
            with tarfile.open(archive, "r:bz2") as tar:
                # Securite : aucun fichier de l'archive ne doit sortir du dossier models/locuteurs.
                base = locuteurs.MODELS.resolve()
                for member in tar.getmembers():
                    if not (base / member.name).resolve().is_relative_to(base) or member.issym() or member.islnk():
                        raise ValueError(f"Archive suspecte : {member.name}")
                tar.extractall(locuteurs.MODELS)
            archive.unlink()
        except Exception as error:
            print(f"GitHub indisponible ({error}) : copie Hugging Face…", flush=True)
            from huggingface_hub import hf_hub_download
            folder = locuteurs.SEGMENTATION.parent
            folder.mkdir(parents=True, exist_ok=True)
            for name in ("model.onnx", "LICENSE"):
                try:
                    hf_hub_download("csukuangfj/sherpa-onnx-pyannote-segmentation-3-0", name, local_dir=str(folder))
                except Exception:
                    if name == "model.onnx":
                        raise
    # 2) empreinte des voix WeSpeaker CAM++
    if not locuteurs.EMBEDDING.is_file():
        try:
            download(EMBEDDING_URL, locuteurs.EMBEDDING)
        except Exception as error:
            print(f"GitHub indisponible ({error}) : copie Hugging Face…", flush=True)
            from huggingface_hub import hf_hub_download
            hf_hub_download("csukuangfj/speaker-embedding-models", locuteurs.EMBEDDING.name,
                            local_dir=str(locuteurs.MODELS))
    # 3) essai : deux « voix » synthetiques de 2 s
    import numpy as np
    t = np.arange(2 * locuteurs.RATE) / locuteurs.RATE
    test = np.concatenate([0.3 * np.sin(2 * np.pi * 120 * t), 0.3 * np.sin(2 * np.pi * 230 * t)]).astype(np.float32)
    locuteurs.diarize(test)
    if not locuteurs.installed():
        raise SystemExit("Installation incomplète.")
    print("Reconnaissance des personnes prête.")
    print("Dans GUELAGLOU Video : menu « ⋯ » -> « Distinguer les personnes ».")
    return "sherpa-onnx"


if __name__ == "__main__":
    # Resultat garde dans installation-locuteurs.log (dossier moteur-local) : lisible meme si la fenetre est fermee.
    import traceback
    LOG = Path(__file__).resolve().parent / "installation-locuteurs.log"
    try:
        LOG.write_text(f"OK ({main()})\n", encoding="utf-8")
    except BaseException:
        LOG.write_text("ERREUR\n" + traceback.format_exc(), encoding="utf-8")
        raise
