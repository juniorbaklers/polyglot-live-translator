"""Installe une voix locale pour chaque langue de Polyglot qui en a une.

1. Voix Piper (rhasspy/piper-voices) : francais, anglais, allemand, arabe, japonais...
   -> models/voices/<code>.onnx et <code>.onnx.json (lues par neural_voice.py et polyglot_video.py)
2. Voix Meta MMS-TTS pour les langues africaines sans voix Piper : dioula, haoussa, yoruba...
   -> models/voices_mms/<code>/ (lues par voix_mms.py)

Usage : double-cliquer INSTALLER_TOUTES_LES_VOIX.cmd (Internet necessaire une fois).
Une langue deja installee est ignoree. Relancer le script plus tard ajoute les nouvelles.

Licences : moteur Piper GPL-3.0 ; voix Piper : licence propre a chaque voix ;
voix MMS : CC-BY-NC-4.0 (usage non commercial).
"""
import json
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
VOICES = ENGINE / "models" / "voices"

# Langues de Polyglot pour lesquelles on cherche une voix Piper.
PIPER_LANGUAGES = ["fr", "en", "es", "zh", "de", "it", "pt", "ar", "ru", "nl", "tr", "ja", "ko", "hi", "fa", "pl",
                   "uk", "vi", "id", "sw"]
# Variante regionale preferee quand il en existe plusieurs.
PREFERRED_REGION = {"pt": "pt_BR", "ar": "ar_JO", "de": "de_DE", "nl": "nl_NL", "fa": "fa_IR", "fr": "fr_FR",
                    "en": "en_US", "es": "es_ES", "zh": "zh_CN"}
QUALITY = {"medium": 0, "high": 1, "low": 2, "x_low": 3}


def install_python_packages():
    # piper-tts[ja] ajoute la prononciation japonaise ; transformers + uroman servent aux voix MMS.
    subprocess.run([sys.executable, "-m", "pip", "install", "piper-tts[ja]==1.8.0", "transformers", "uroman"], check=True)


def install_piper():
    from huggingface_hub import hf_hub_download
    catalog = json.loads(Path(hf_hub_download("rhasspy/piper-voices", "voices.json")).read_text(encoding="utf-8"))
    VOICES.mkdir(parents=True, exist_ok=True)
    for language in PIPER_LANGUAGES:
        if (VOICES / f"{language}.onnx").is_file():
            print(f"{language} : deja installee")
            continue
        options = [(key, info) for key, info in catalog.items() if info["language"]["family"] == language]
        if not options:
            print(f"{language} : aucune voix Piper")
            continue
        region = PREFERRED_REGION.get(language)
        options.sort(key=lambda kv: (kv[1]["language"]["code"] != region if region else 0,
                                     QUALITY.get(kv[1]["quality"], 9), kv[0]))
        key, info = options[0]
        for name in info["files"]:
            if name.endswith((".onnx", ".onnx.json")):
                local = Path(hf_hub_download("rhasspy/piper-voices", name))
                # Nom fixe <code>.onnx : le moteur retrouve la voix par le code de langue.
                (VOICES / (f"{language}.onnx.json" if name.endswith(".json") else f"{language}.onnx")).write_bytes(local.read_bytes())
        print(f"{language} : {key} installee")


def install_mms():
    sys.path.insert(0, str(ENGINE))
    import voix_mms
    from huggingface_hub import snapshot_download
    for language, code in voix_mms.MMS_CODES.items():
        if voix_mms.available(language):
            print(f"{language} : voix MMS deja installee")
            continue
        snapshot_download(f"facebook/mms-tts-{code}", local_dir=str(voix_mms.ROOT / language),
                          allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model"])
        print(f"{language} : voix MMS facebook/mms-tts-{code} installee")


if __name__ == "__main__":
    install_python_packages()
    install_piper()
    install_mms()
    print("Voix installees. Redemarrez le moteur Polyglot et Polyglot Video.")
