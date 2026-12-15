# GUIDE -- doublage vocal de la video enregistree (Phase 5.10).
#  - KOKORO : langues lues par Kokoro-82M (en fr es it pt hi zh) (la voix la plus naturelle) et la voix choisie pour chacune.
#    Changer une voix = changer son nom ici (liste des voix : voices-v1.0.bin, ex. af_heart, ff_siwis).
#  - Autres langues : voix Piper (models/voices/<code>.onnx) ou Meta MMS (langues africaines).
#  - build_track() : fabrique la piste de voix traduite, chaque phrase placee a son moment.
#    Une phrase trop longue pour sa place est dite plus vite (jusqu'a MAX_SPEED), sinon raccourcie en fondu.
#  - DubTrack.mix() : melange la voix traduite et le son d'origine (garde en fond ou remplace).
# Licences : Kokoro-82M Apache-2.0, kokoro-onnx MIT, espeak-ng GPL-3.0 ; Piper GPL-3.0 ; MMS CC-BY-NC-4.0.
"""Doublage : synthese des phrases traduites et piste audio calee sur la video."""
import io
import sys
import wave
from pathlib import Path

import numpy as np

APP_DIR = Path(__file__).resolve().parent
ENGINE = APP_DIR.parent / "moteur-local"
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))
KOKORO_DIR = ENGINE / "models" / "kokoro"
PIPER_DIR = ENGINE / "models" / "voices"
RATE = 48000              # frequence de la piste finale (celle du son AAC exporte)
MAX_SPEED = 1.3           # acceleration maximale d'une phrase trop longue
DUCK = 0.18               # volume du son d'origine pendant la voix (mode « garder en fond »)
FADE = 0.12               # secondes de transition du volume

# Langue Polyglot -> (langue espeak pour Kokoro, voix Kokoro)
KOKORO = {"en": ("en-us", "af_heart"), "fr": ("fr-fr", "ff_siwis"), "es": ("es", "ef_dora"),
          "it": ("it", "if_sara"), "pt": ("pt-br", "pf_dora"), "hi": ("hi", "hf_alpha"),
          "zh": ("cmn", "zf_xiaobei")}
# Japonais volontairement absent : espeak-ng le lit mal (8 s pour une phrase de 2 s, teste le 15/12/2026).
# Il utilise la voix Piper japonaise. Pour essayer Kokoro : ajouter "ja": ("ja", "jf_alpha").
MODES = {"fond": "Garder le son d'origine en fond", "remplacer": "Remplacer le son d'origine",
         "ensemble": "Son d'origine et doublage ensemble"}
ENSEMBLE = 0.65           # volume du son d'origine pendant la voix (mode « ensemble » : a peine baisse)


def kokoro_installed():
    return (KOKORO_DIR / "kokoro-v1.0.onnx").is_file() and (KOKORO_DIR / "voices-v1.0.bin").is_file()


def resample(samples, rate, target=RATE):
    """Change la frequence d'echantillonnage (interpolation lineaire, suffisante pour la voix)."""
    if rate == target or len(samples) == 0:
        return samples.astype(np.float32)
    count = int(round(len(samples) * target / rate))
    positions = np.linspace(0, len(samples) - 1, count)
    return np.interp(positions, np.arange(len(samples)), samples).astype(np.float32)


def wav_to_array(data):
    with wave.open(io.BytesIO(data)) as handle:
        rate = handle.getframerate()
        pcm = np.frombuffer(handle.readframes(handle.getnframes()), dtype="<i2").astype(np.float32) / 32768
        if handle.getnchannels() == 2:
            pcm = pcm.reshape(-1, 2).mean(axis=1)
    return pcm, rate


class Voices:
    """Choisit et utilise la meilleure voix locale pour une langue."""

    def __init__(self):
        self.kokoro = None
        self.piper = {}
        self.mms = None

    def engine(self, language):
        if language in KOKORO and kokoro_installed():
            return "kokoro"
        if (PIPER_DIR / f"{language}.onnx").is_file() and (PIPER_DIR / f"{language}.onnx.json").is_file():
            return "piper"
        try:
            import voix_mms
            if voix_mms.available(language):
                return "mms"
        except Exception:
            pass
        return None

    def describe(self, language):
        return {"kokoro": "Kokoro (voix très naturelle)", "piper": "Piper (voix naturelle)",
                "mms": "Meta MMS (voix africaine)", None: "aucune voix installée"}[self.engine(language)]

    def synth(self, text, language, speed=1.0):
        """Voix de la phrase : (echantillons float32 mono, frequence)."""
        engine = self.engine(language)
        if engine == "kokoro":
            if self.kokoro is None:
                from kokoro_onnx import Kokoro
                self.kokoro = Kokoro(str(KOKORO_DIR / "kokoro-v1.0.onnx"), str(KOKORO_DIR / "voices-v1.0.bin"))
            lang, voice = KOKORO[language]
            samples, rate = self.kokoro.create(text, voice=voice, speed=float(speed), lang=lang)
            return np.asarray(samples, dtype=np.float32), rate
        if engine == "piper":
            from piper import PiperVoice, SynthesisConfig
            voice = self.piper.get(language)
            if voice is None:
                voice = self.piper[language] = PiperVoice.load(str(PIPER_DIR / f"{language}.onnx"), use_cuda=False)
            buffer = io.BytesIO()
            with wave.open(buffer, "wb") as output:
                voice.synthesize_wav(text, output, syn_config=SynthesisConfig(length_scale=1.0 / speed))
            return wav_to_array(buffer.getvalue())
        if engine == "mms":
            import voix_mms
            if self.mms is None:
                self.mms = voix_mms.MmsVoice()
            data = self.mms.wav_bytes(text, language)          # charge le modele si besoin
            if speed != 1.0 and hasattr(self.mms.model, "speaking_rate"):
                self.mms.model.speaking_rate = speed
                try:
                    data = self.mms.wav_bytes(text, language)
                finally:
                    self.mms.model.speaking_rate = 1.0
            return wav_to_array(data)
        raise ValueError(f"Aucune voix installée pour la langue « {language} ». "
                         "Lancez moteur-local\\INSTALLER_TOUTES_LES_VOIX.cmd ou INSTALLER_KOKORO.cmd.")


class DubTrack:
    """Piste de voix traduite : liste de (debut en echantillons, echantillons) a RATE Hz."""

    def __init__(self, segments, mode):
        self.segments = sorted(segments, key=lambda s: s[0])
        self.mode = mode

    def voice(self, start, count):
        """Voix traduite entre start et start+count (echantillons)."""
        out = np.zeros(count, np.float32)
        for begin, samples in self.segments:
            end = begin + len(samples)
            if end <= start or begin >= start + count:
                continue
            a, b = max(begin, start), min(end, start + count)
            out[a - start:b - start] += samples[a - begin:b - begin]
        return out

    def original_gain(self, start, count):
        """Volume du son d'origine : 1 hors des phrases, DUCK (ou 0) pendant, avec des fondus."""
        if self.mode == "remplacer":
            return np.zeros(count, np.float32)
        gain = np.ones(count, np.float32)
        ramp = int(FADE * RATE)
        for begin, samples in self.segments:
            a, b = begin - ramp, begin + len(samples) + ramp
            if b <= start or a >= start + count:
                continue
            index = np.arange(start, start + count)
            inside = np.clip(np.minimum(index - a, b - index) / max(1, ramp), 0, 1)   # 0 dehors -> 1 dedans
            gain = np.minimum(gain, 1 - inside * (1 - (ENSEMBLE if self.mode == "ensemble" else DUCK)))
        return gain

    def mix(self, original, start):
        """original : tableau (canaux, n) float32 au temps start (echantillons). Renvoie le melange."""
        count = original.shape[1]
        mixed = original * self.original_gain(start, count) + self.voice(start, count)
        return np.clip(mixed, -1.0, 1.0).astype(np.float32)


def build_track(items, language, mode="fond", duration=None, progress=None, cancel=None, voices=None):
    """Synthese de toutes les phrases traduites et placement dans le temps."""
    voices = voices or Voices()
    if voices.engine(language) is None:
        voices.synth("x", language)          # leve le message « aucune voix installee »
    segments = []
    ordered = sorted(items, key=lambda i: float(i["start"]))
    for index, item in enumerate(ordered):
        if cancel is not None and cancel.is_set():
            raise InterruptedError("Export annule")
        text = (item.get("translation") or "").strip()
        if not text:
            continue
        start = float(item["start"])
        following = float(ordered[index + 1]["start"]) if index + 1 < len(ordered) else (duration or start + 30)
        room = max(0.6, following - start - 0.05)
        samples, rate = voices.synth(text, language)
        length = len(samples) / rate
        if length > room:
            speed = min(MAX_SPEED, length / room * 1.02)
            samples, rate = voices.synth(text, language, speed)
        samples = resample(samples, rate)
        limit = int(room * RATE)
        if len(samples) > limit:                                 # toujours trop long : fondu de fin
            fade = min(len(samples[:limit]), int(0.25 * RATE))
            samples = samples[:limit].copy()
            samples[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
        peak = float(np.max(np.abs(samples))) if len(samples) else 0
        if peak > 0:
            samples = samples * (0.89 / peak)                     # voix au meme volume partout
        segments.append((int(start * RATE), samples.astype(np.float32)))
        if progress:
            progress((index + 1) / len(ordered), f"Doublage : phrase {index + 1}/{len(ordered)}")
    return DubTrack(segments, mode)
