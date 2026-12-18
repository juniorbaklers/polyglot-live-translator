# GUIDE -- installe les voix Piper de l'AUTRE GENRE (Phase 1, 18/12/2026), pour pouvoir choisir
# « voix d'homme » ou « voix de femme » dans GUELAGLOU (voir voix_genre.py).
#  - VOIX : une ligne par voix ajoutee : langue, genre, voix Piper (catalogue rhasspy/piper-voices),
#    nom du locuteur a prendre dans une voix a plusieurs locuteurs, licence VERIFIEE avant ajout.
#  - Resultat : models/voices/<langue>-<genre>.onnx (+ .onnx.json + .voix.json qui garde le locuteur et la licence).
#  - Ajouter une langue = ajouter une ligne a VOIX apres avoir lu la carte du modele (MODEL_CARD) sur Hugging Face.
# Voix refusees le 18/12/2026 : fr_FR-tom (AGPL-3.0), fr_FR-gilles (affinee depuis « ryan », CC BY-NC-SA 4.0).
"""Installation des voix Piper d'homme / de femme manquantes."""
import json
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
VOICES = ENGINE / "models" / "voices"

# (langue, genre, voix Piper, locuteur, licence)
VOIX = [
    ("fr", "homme", "fr_FR-upmc-medium", "pierre", "CC BY-SA 4.0 (données UPMC Pierre, MaryTTS)"),
]


def install(language, genre, key, speaker, licence, catalog):
    from huggingface_hub import hf_hub_download
    target = VOICES / f"{language}-{genre}.onnx"
    if target.is_file() and target.with_suffix(".onnx.json").is_file():
        print(f"{language} ({genre}) : deja installee")
        return
    info = catalog.get(key)
    if not info:
        print(f"{language} ({genre}) : voix {key} absente du catalogue Piper")
        return
    for name in info["files"]:
        if name.endswith((".onnx", ".onnx.json")):
            local = Path(hf_hub_download("rhasspy/piper-voices", name))
            out = target.with_suffix(".onnx.json") if name.endswith(".json") else target
            part = out.with_name(out.name + ".part")
            part.write_bytes(local.read_bytes())
            part.replace(out)
    config = json.loads(target.with_suffix(".onnx.json").read_text(encoding="utf-8"))
    speakers = config.get("speaker_id_map") or {}
    speaker_id = speakers.get(speaker) if speaker else None
    if speaker and speaker_id is None:
        print(f"Attention : locuteur « {speaker} » introuvable dans {key} ({sorted(speakers)}) : locuteur 0 utilise.")
        speaker_id = 0
    target.with_suffix(".voix.json").write_text(json.dumps(
        {"voix": key, "locuteur": speaker, "locuteur_id": speaker_id, "genre": genre, "licence": licence},
        ensure_ascii=False, indent=1), encoding="utf-8")
    # Essai : la voix doit se charger et parler avant d'etre annoncee comme prete.
    import io
    import wave
    from piper import PiperVoice, SynthesisConfig
    voice = PiperVoice.load(str(target), use_cuda=False)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as output:
        voice.synthesize_wav("Bonjour." if language == "fr" else "Hello.", output,
                             syn_config=SynthesisConfig(speaker_id=speaker_id))
    print(f"{language} ({genre}) : {key} / {speaker or 'locuteur unique'} installee — licence {licence}")


def main():
    from huggingface_hub import hf_hub_download
    VOICES.mkdir(parents=True, exist_ok=True)
    catalog = json.loads(Path(hf_hub_download("rhasspy/piper-voices", "voices.json")).read_text(encoding="utf-8"))
    for row in VOIX:
        install(*row, catalog)
    print("Voix installees. Choisissez « Voix d'homme » ou « Voix de femme » dans GUELAGLOU Vidéo.")


if __name__ == "__main__":
    # Resultat garde dans installation-voix-homme-femme.log (dossier moteur-local) : lisible meme si la fenetre est fermee.
    import traceback
    LOG = Path(__file__).resolve().parent / "installation-voix-homme-femme.log"
    try:
        main()
        LOG.write_text("OK\n", encoding="utf-8")
    except BaseException:
        LOG.write_text("ERREUR\n" + traceback.format_exc(), encoding="utf-8")
        raise
