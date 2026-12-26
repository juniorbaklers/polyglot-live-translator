# GUIDE -- installe la reproduction du timbre de la voix (Phase 4, 26/12/2026) : OpenVoice V2 (licence MIT).
#  - Fichiers : version ONNX int8 de moonbox-dev/OpenVoiceV2-ONNX sur Hugging Face (copie MIT du modele
#    myshell-ai/OpenVoiceV2) : int8/ref_encoder.onnx (0,8 Mo) et int8/converter.onnx (33 Mo), + la licence.
#    Ils vont dans moteur-local\models\timbre. Aucun paquet Python nouveau : onnxruntime et PyAV sont deja la.
#  - Empreinte sha256 de chaque fichier notee dans models\timbre\polyglot-model.json (pour reperer un fichier abime).
#  - Essai a la fin : une voix synthetique est convertie vers une autre (verifie les deux modeles).
# Usage : INSTALLER_TIMBRE_VOIX.cmd (Internet une seule fois). Relancer ne retelecharge rien.
"""Installation d'OpenVoice V2 (ONNX) pour garder la voix d'origine au doublage."""
import hashlib
import json
import shutil
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
REPO = "moonbox-dev/OpenVoiceV2-ONNX"
FILES = {"int8/ref_encoder.onnx": "ref_encoder.onnx", "int8/converter.onnx": "converter.onnx"}
LICENSES = ["LICENSE", "LICENSE.md", "LICENSE.txt"]


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    import timbre_voix
    from huggingface_hub import hf_hub_download
    timbre_voix.MODELS.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for remote, local in FILES.items():
        target = timbre_voix.MODELS / local
        if not target.is_file():
            print(f"Téléchargement de {local}…", flush=True)
            cached = hf_hub_download(REPO, remote)
            shutil.copyfile(cached, target)
        hashes[local] = sha256(target)
    for name in LICENSES:                        # licence du modele (MIT), gardee a cote des fichiers
        try:
            shutil.copyfile(hf_hub_download(REPO, name), timbre_voix.MODELS / "LICENSE")
            break
        except Exception:
            continue
    (timbre_voix.MODELS / "polyglot-model.json").write_text(json.dumps(
        {"format": 1, "model": "myshell-ai/OpenVoiceV2 (convertisseur de timbre)", "source": REPO,
         "quantization": "int8", "license": "MIT", "sha256": hashes}, indent=2), encoding="utf-8")
    # Essai : deux « voix » synthetiques (grave et aigue) ; la conversion doit produire un son de meme duree.
    import numpy as np
    t = np.arange(3 * timbre_voix.RATE) / timbre_voix.RATE
    grave = (0.3 * np.sin(2 * np.pi * 120 * t) * (1 + 0.5 * np.sin(2 * np.pi * 3 * t))).astype(np.float32)
    aigue = (0.3 * np.sin(2 * np.pi * 230 * t) * (1 + 0.5 * np.sin(2 * np.pi * 4 * t))).astype(np.float32)
    target = timbre_voix.embed(aigue, timbre_voix.RATE)
    wav, rate = timbre_voix.convert(grave, timbre_voix.RATE, None, target)
    if rate != timbre_voix.RATE or abs(len(wav) - len(grave)) > timbre_voix.HOP or not np.isfinite(wav).all():
        raise SystemExit("Essai de conversion raté.")
    print("Reproduction du timbre prête (OpenVoice V2, processeur).")
    print("Dans GUELAGLOU Video : menu « ⋯ » -> « Doublage avec la voix d'origine ».")
    return "OpenVoice V2 int8"


if __name__ == "__main__":
    # Resultat garde dans installation-timbre.log (dossier moteur-local) : lisible meme si la fenetre est fermee.
    import traceback
    LOG = Path(__file__).resolve().parent / "installation-timbre.log"
    try:
        LOG.write_text(f"OK ({main()})\n", encoding="utf-8")
    except BaseException:
        LOG.write_text("ERREUR\n" + traceback.format_exc(), encoding="utf-8")
        raise
