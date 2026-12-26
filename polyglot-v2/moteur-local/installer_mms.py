"""Installe la reconnaissance de la parole Meta MMS (facebook/mms-1b-all) pour les langues de reconnaissance_mms.CODES
(11 langues africaines au depart, 68 depuis le 26/12/2026). Relancer ce programme ajoute seulement les modules qui
manquent : rien n'est supprime.

Telecharge le modele de base (environ 3,9 Go) et seulement les « adaptateurs » des langues utiles
(dioula, baoule, wolof, igbo, bambara, akan, ewe, moore, peul, zoulou, kinyarwanda ; 2 Mo chacun).
Destination : moteur-local/models/mms-1b-all (voir reconnaissance_mms.py).

Usage : double-cliquer INSTALLER_MMS.cmd (Internet necessaire une seule fois).
Licence du modele : CC-BY-NC 4.0 (usage non commercial uniquement).
"""
import json
import shutil
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
import reconnaissance_mms as mms  # noqa: E402

BASE_FILES = ["config.json", "preprocessor_config.json", "tokenizer_config.json", "special_tokens_map.json",
              "vocab.json", "added_tokens.json", "model.safetensors"]


def main(report=print):
    from huggingface_hub import HfApi, hf_hub_download
    files = set(HfApi().list_repo_files(mms.REPO))
    mms.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for name in BASE_FILES:
        if name in files and not (mms.MODEL_DIR / name).is_file():
            report(f"Téléchargement : {name}")
            hf_hub_download(mms.REPO, name, local_dir=str(mms.MODEL_DIR))
    vocab = json.loads((mms.MODEL_DIR / "vocab.json").read_text(encoding="utf-8"))
    adapters, missing = {}, []
    for language, candidates in mms.CODES.items():
        for code in candidates:
            name = f"adapter.{code}.safetensors"
            if name in files and code in vocab:
                if not (mms.MODEL_DIR / name).is_file():
                    report(f"Téléchargement : {name}")
                    hf_hub_download(mms.REPO, name, local_dir=str(mms.MODEL_DIR))
                adapters[language] = code
                break
        else:
            missing.append(language)
    shutil.rmtree(mms.MODEL_DIR / ".cache", ignore_errors=True)
    (mms.MODEL_DIR / "polyglot-model.json").write_text(json.dumps({
        "format": 1, "model": mms.REPO, "license": "CC-BY-NC-4.0", "adapters": adapters, "absentes": missing},
        indent=2), encoding="utf-8")
    report(f"Langues installées : {adapters}")
    if missing:
        report(f"Langues absentes de MMS : {missing}")
    return adapters, missing


if __name__ == "__main__":
    main()
    print("Meta MMS installé. Redémarrez GUELAGLOU Vidéo.")
