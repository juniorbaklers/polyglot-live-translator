# GUIDE -- voix de l'extension. Cherche la voix Piper de la langue (models/voices/<langue>.onnx), sinon voix MMS
# (voix_mms.py), et renvoie le son en WAV base64. Ajouter une voix = installer_voix_toutes.py.
# Phase 1 (18/12/2026) : voix d'homme ou de femme selon le reglage commun glou_voix.json (voix_genre.py),
# choisi dans GUELAGLOU Video : l'extension n'a rien a changer, le moteur prend la bonne voix.
"""Voix Piper optionnelles déjà installées, sans téléchargement implicite."""
import base64
import io
import wave
from pathlib import Path
from terminology import LANGUAGE_CODE


class NeuralVoice:
    def __init__(self, root):
        self.root = Path(root)
        self.loaded = None
        self.language = None

    def synthesize(self, text, language):
        """Génère un WAV local avec Piper et la voix installée ; signale une voix absente au lieu de l’inventer."""
        if not isinstance(language, str) or not LANGUAGE_CODE.fullmatch(language):
            raise ValueError("Langue vocale invalide")
        if not isinstance(text, str) or not text.strip() or len(text) > 2000:
            raise ValueError("Texte vocal vide ou trop long (2000 caractères)")
        import voix_genre
        choice = voix_genre.piper_voice(language) if self.root == voix_genre.PIPER_DIR else None
        if choice is None and (self.root / f"{language}.onnx").is_file():
            choice = (self.root / f"{language}.onnx", None, None)
        model, speaker = (choice[0], choice[1]) if choice else (self.root / f"{language}.onnx", None)
        if not model.is_file() or not model.with_suffix(".onnx.json").is_file():
            # Langues africaines sans voix Piper : voix locale Meta MMS-TTS si elle est installee.
            import voix_mms
            if voix_mms.available(language):
                if getattr(self, "mms", None) is None:
                    self.mms = voix_mms.MmsVoice()
                data = self.mms.wav_bytes(text, language)
                if len(data) > 8_000_000:
                    raise ValueError("Extrait vocal trop long")
                return base64.b64encode(data).decode("ascii")
            raise ValueError(f"Voix Piper {language} non installée")
        wanted = (str(model), speaker)               # voix (et locuteur) voulue pour ce genre
        if self.language != wanted:
            try:
                from piper import PiperVoice
            except ImportError as error:
                raise ValueError("Piper non installé dans cet environnement Python") from error
            self.loaded = None  # une seule voix en mémoire sur les petits PC
            self.language = None
            self.loaded = PiperVoice.load(str(model), use_cuda=False)
            self.language = wanted
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as output:
            if speaker is None:
                self.loaded.synthesize_wav(text, output)
            else:
                from piper import SynthesisConfig
                self.loaded.synthesize_wav(text, output, syn_config=SynthesisConfig(speaker_id=speaker))
        if buffer.tell() > 8_000_000:
            raise ValueError("Extrait vocal trop long")
        return base64.b64encode(buffer.getvalue()).decode("ascii")
