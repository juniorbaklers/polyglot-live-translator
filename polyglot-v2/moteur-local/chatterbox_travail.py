# GUIDE -- programme separe de Chatterbox (Phase 4 bis, 26/12/2026). Il tourne avec l'environnement Python a part
#  moteur-local\.venv-chatterbox (torch 2.6, transformers 5.2...), jamais dans GUELAGLOU lui-meme.
#  Usage : <.venv-chatterbox>\Scripts\python.exe chatterbox_travail.py <travail.json>
#   travail.json = {"phrases": [{"texte", "langue", "reference" (WAV de la voix d'origine), "duree_max", "sortie"}]}
#  Pour chaque phrase : Chatterbox Multilingual la dit avec la voix de la reference, la ralentit ou l'accelere pour
#  tenir dans duree_max (jusqu'a 1,3 fois plus vite, sans changer la hauteur de la voix), puis l'ecrit en WAV 16 bits.
#  Avancement sur la sortie standard (« AVANCEMENT 0.42 ») ; journal dans polyglot-chatterbox.log (racine du dossier).
#  Modele : moteur-local\models\chatterbox (HF_HOME). Filigrane PerTh (MIT) ajoute par Chatterbox lui-meme.
"""Programme separe : fait dire une liste de phrases par Chatterbox Multilingual."""
import json
import os
import sys
import time
import traceback
import wave
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(ENGINE / "models" / "chatterbox"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
LOG = ENGINE.parent / "polyglot-chatterbox.log"


def log(message):
    try:
        with open(LOG, "a", encoding="utf-8") as handle:
            handle.write(time.strftime("%Y-%m-%d %H:%M:%S ") + message + "\n")
    except OSError:
        pass


def write_wav(path, audio, rate):
    import numpy as np
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(int(rate))
        handle.writeframes(pcm.tobytes())


def load_model():
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return ChatterboxMultilingualTTS.from_pretrained(device=device), device


def main(job_path):
    import numpy as np
    started = time.monotonic()
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    phrases = job["phrases"]
    model, device = load_model()
    log(f"Chatterbox chargé sur {device} ({time.monotonic() - started:.0f} s), {len(phrases)} phrase(s)")
    for index, phrase in enumerate(phrases):
        kwargs = {"language_id": phrase["langue"]}
        if phrase.get("reference"):
            kwargs["audio_prompt_path"] = phrase["reference"]
        wav = model.generate(phrase["texte"], **kwargs)
        audio = wav.squeeze().detach().cpu().numpy().astype(np.float32)
        rate = model.sr
        limit = phrase.get("duree_max")
        if limit and len(audio) / rate > limit:
            import librosa                                       # vitesse sans changer la hauteur de la voix
            factor = min(1.3, (len(audio) / rate) / limit * 1.02)
            audio = librosa.effects.time_stretch(audio, rate=factor).astype(np.float32)
        write_wav(phrase["sortie"], audio, rate)
        print(f"AVANCEMENT {(index + 1) / len(phrases):.3f}", flush=True)
    log(f"Chatterbox : {len(phrases)} phrase(s) en {time.monotonic() - started:.0f} s")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1]))
    except BaseException:
        log("ERREUR\n" + traceback.format_exc())
        traceback.print_exc()
        sys.exit(1)
