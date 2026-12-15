# GUIDE -- voix Meta MMS-TTS pour les langues africaines sans voix Piper.
# MMS_CODES : code Polyglot -> code MMS (facebook/mms-tts-<code>). Licence CC-BY-NC-4.0.
"""Voix locales Meta MMS-TTS (langues africaines sans voix Piper : dioula, haoussa, yoruba, bambara...).

Modeles dans models/voices_mms/<code>/ ; charges a la demande, un seul a la fois en memoire.
"""
import io
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "models" / "voices_mms"
MMS_CODES = {"ha": "hau", "yo": "yor", "bm": "bam", "ak": "aka", "ee": "ewe", "mos": "mos", "ff": "ful",
             "am": "amh", "so": "som", "rw": "kin", "dyu": "dyu"}


def available(language):
    return (ROOT / language / "config.json").is_file()


class MmsVoice:
    def __init__(self):
        self.language = None
        self.model = None
        self.tokenizer = None

    def wav_bytes(self, text, language):
        if not available(language):
            raise ValueError(f"Voix MMS {language} non installée")
        import numpy as np
        import torch
        from transformers import AutoTokenizer, VitsModel
        if self.language != language:
            self.model = self.tokenizer = None
            self.tokenizer = AutoTokenizer.from_pretrained(str(ROOT / language), local_files_only=True)
            self.model = VitsModel.from_pretrained(str(ROOT / language), local_files_only=True)
            self.model.eval()
            self.language = language
        torch.set_num_threads(4)
        text = text.strip()
        if getattr(self.tokenizer, "is_uroman", False):
            try:
                import uroman
                text = uroman.Uroman().romanize_string(text)
            except Exception:
                pass
        inputs = self.tokenizer(text, return_tensors="pt")
        if inputs["input_ids"].shape[-1] == 0:
            raise ValueError("Texte sans caractères prononçables pour cette voix")
        with torch.no_grad():
            audio = self.model(**inputs).waveform[0].cpu().numpy()
        pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(self.model.config.sampling_rate)
            handle.writeframes(pcm)
        return buffer.getvalue()
