"""Installe le modele de traduction NLLB-200 (Meta, 600M, 200 langues).

Telecharge une version deja convertie au format CTranslate2 int8 : pas de conversion
lourde, pas besoin de torch, environ 620 Mo. Le modele est place dans
models/african/nllb, la ou le moteur le cherche (voir african_translation.py).

Usage : double-cliquer INSTALLER_NLLB.cmd (Internet necessaire une seule fois),
puis redemarrer le moteur (REDEMARRER_POLYGLOT.vbs).

Licence du modele : CC-BY-NC-4.0 (usage non commercial uniquement).
"""
import json
import shutil
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
TARGET = ENGINE / "models" / "african" / "nllb"
# Depot contenant NLLB-200 600M converti en CTranslate2 int8 (fichiers model.bin, config.json, tokenizer.json...).
REPO = "JustFrederik/nllb-200-distilled-600M-ct2-int8"


def main():
    from huggingface_hub import HfApi, hf_hub_download
    staging = TARGET.with_name("nllb-telechargement")
    staging.mkdir(parents=True, exist_ok=True)
    for name in HfApi().list_repo_files(REPO):
        if name.endswith((".md", ".gitattributes")):
            continue
        print("Telechargement :", name, flush=True)
        hf_hub_download(REPO, name, local_dir=str(staging))
    if not (staging / "tokenizer.json").is_file():
        hf_hub_download("facebook/nllb-200-distilled-600M", "tokenizer.json", local_dir=str(staging))
    # Fiche lue par african_translation.require_pair() pour verifier le modele.
    (staging / "polyglot-model.json").write_text(json.dumps({
        "format": 1, "model": "facebook/nllb-200-distilled-600M", "source": REPO,
        "quantization": "int8", "license": "CC-BY-NC-4.0"}, indent=2), encoding="utf-8")
    shutil.rmtree(staging / ".cache", ignore_errors=True)
    if TARGET.exists():
        shutil.rmtree(TARGET)
    staging.rename(TARGET)

    # Verification : une vraie traduction avec le moteur.
    sys.path.insert(0, str(ENGINE))
    from african_translation import AfricanTranslator
    manager = AfricanTranslator(ENGINE / "models" / "african")
    print("Essai fr -> wolof :", manager.direct("Bonjour, comment allez-vous ?", "nllb", "fr", "wol"))
    print("NLLB-200 installe. Redemarrez le moteur Polyglot.")


if __name__ == "__main__":
    main()
