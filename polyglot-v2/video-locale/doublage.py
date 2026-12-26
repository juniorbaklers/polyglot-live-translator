# GUIDE -- doublage vocal de la video enregistree (Phase 5.10).
#  - VOIX : Kokoro-82M (en fr es it pt hi zh, la voix la plus naturelle), sinon Piper (models/voices), sinon Meta MMS
#    (langues africaines). Voix d'HOMME ou de FEMME : reglage commun de voix_genre.py (Phase 1, 18/12/2026) ;
#    les noms des voix Kokoro pour chaque genre sont dans voix_genre.KOKORO.
#  - build_track() : fabrique la piste de voix traduite, chaque phrase placee a son moment.
#    Une phrase trop longue pour sa place est dite plus vite (jusqu'a MAX_SPEED), sinon raccourcie en fondu.
#  - DubTrack.mix() : melange la voix traduite et le son d'origine (garde en fond, remplace, ensemble)
#    ou, mode « musique » (Phase 2), remplace seulement la VOIX d'origine : pendant chaque phrase doublee, le son
#    d'origine laisse la place a la musique et aux bruits seuls (separation Demucs, separation_voix.py).
# Licences : Kokoro-82M Apache-2.0, kokoro-onnx MIT, espeak-ng GPL-3.0 ; Piper GPL-3.0 ; MMS CC-BY-NC-4.0 ;
#            Demucs MIT.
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

import voix_genre                                     # voix d'homme / de femme (moteur-local/voix_genre.py)

# Langues lues par Kokoro (voix par genre : voix_genre.KOKORO).
KOKORO = voix_genre.KOKORO
# Japonais volontairement absent : espeak-ng le lit mal (8 s pour une phrase de 2 s, teste le 15/12/2026).
# Il utilise la voix Piper japonaise. Pour essayer Kokoro : ajouter "ja": ("ja", "jf_alpha").
MODES = {"fond": "Garder le son d'origine en fond", "remplacer": "Remplacer le son d'origine",
         "ensemble": "Son d'origine et doublage ensemble",
         "musique": "Remplacer la voix, garder la musique"}      # Phase 2 : separation Demucs (separation_voix.py)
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
    """Choisit et utilise la meilleure voix locale pour une langue, dans le genre choisi (homme / femme)."""

    def __init__(self, genre=None, variant=0):
        self.genre = genre or voix_genre.genre()      # lu une fois : une meme video garde la meme voix
        self.variant = variant                        # Phase 3 : autre voix du meme genre (voix_genre.KOKORO_AUTRES)
        self.kokoro = None
        self.piper = {}
        self.mms = None

    def engine(self, language):
        if language in KOKORO and kokoro_installed():
            # Kokoro n'a pas de voix du genre demande (francais, voix d'homme) : la voix Piper de ce genre passe avant.
            if voix_genre.kokoro_voice(language, self.genre)[2] != self.genre and \
                    voix_genre.has_piper_genre(language, self.genre):
                return "piper"
            return "kokoro"
        if voix_genre.piper_voice(language, self.genre):
            return "piper"
        try:
            import voix_mms
            if voix_mms.available(language):
                return "mms"
        except Exception:
            pass
        return None

    def obtained(self, language):
        """Genre de la voix qui sera vraiment utilisee (None si inconnu)."""
        engine = self.engine(language)
        if engine == "kokoro":
            return voix_genre.kokoro_voice(language, self.genre)[2]
        if engine == "piper":
            return voix_genre.piper_voice(language, self.genre)[2]
        return None

    def describe(self, language):
        text = {"kokoro": "Kokoro (voix très naturelle)", "piper": "Piper (voix naturelle)",
                "mms": "Meta MMS (voix africaine)", None: "aucune voix installée"}[self.engine(language)]
        if self.engine(language) is None:
            return text
        return text + ", " + voix_genre.GENRES[self.genre].lower() + voix_genre.note(self.obtained(language), self.genre)

    def synth(self, text, language, speed=1.0):
        """Voix de la phrase : (echantillons float32 mono, frequence)."""
        engine = self.engine(language)
        if engine == "kokoro":
            if self.kokoro is None:
                from kokoro_onnx import Kokoro
                self.kokoro = Kokoro(str(KOKORO_DIR / "kokoro-v1.0.onnx"), str(KOKORO_DIR / "voices-v1.0.bin"))
            lang, voice, _genre = voix_genre.kokoro_voice(language, self.genre, self.variant)
            samples, rate = self.kokoro.create(text, voice=voice, speed=float(speed), lang=lang)
            return np.asarray(samples, dtype=np.float32), rate
        if engine == "piper":
            from piper import PiperVoice, SynthesisConfig
            model, speaker, _genre = voix_genre.piper_voice(language, self.genre)
            voice = self.piper.get(str(model))
            if voice is None:
                voice = self.piper[str(model)] = PiperVoice.load(str(model), use_cuda=False)
            buffer = io.BytesIO()
            with wave.open(buffer, "wb") as output:
                voice.synthesize_wav(text, output, syn_config=SynthesisConfig(length_scale=1.0 / speed,
                                                                              speaker_id=speaker))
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


class SpeakerVoices:
    """Phase 3 (24/12/2026) : une voix par personne qui parle.
    Chaque phrase porte « locuteur » (numero) et « locuteur_genre » (homme / femme, devine ou corrige) ;
    la 1re personne d'un genre prend la voix habituelle de ce genre, la 2e une autre voix du meme genre si
    Kokoro en a une (voix_genre.KOKORO_AUTRES), etc. Phrase sans personne : voix du reglage commun.
    Les modeles (Kokoro, Piper, MMS) sont charges une seule fois et partages entre les personnes."""

    def __init__(self, items):
        self.default = Voices()
        self.by_person = {}
        counts = {}
        for item in sorted(items, key=lambda i: float(i["start"])):
            person = item.get("locuteur")
            if person is None or person in self.by_person:
                continue
            genre = item.get("locuteur_genre") if item.get("locuteur_genre") in voix_genre.GENRES else None
            genre = genre or self.default.genre
            voices = Voices(genre, counts.get(genre, 0))
            counts[genre] = counts.get(genre, 0) + 1
            self.by_person[person] = voices
        for voices in self.by_person.values():         # memes modeles charges pour tout le monde
            voices.piper = self.default.piper

    def for_item(self, item):
        voices = self.by_person.get(item.get("locuteur"), self.default)
        voices.kokoro = voices.kokoro or self.default.kokoro
        voices.mms = voices.mms or self.default.mms
        return voices

    def remember(self, voices):
        """Garde les modeles charges par une voix pour les autres personnes."""
        self.default.kokoro = self.default.kokoro or voices.kokoro
        self.default.mms = self.default.mms or voices.mms

    def engine(self, language):
        return self.default.engine(language)

    def synth(self, text, language, speed=1.0):
        return self.default.synth(text, language, speed)


class TimbreKeeper:
    """Phase 4 (26/12/2026) : garder la voix d'origine. Pour chaque personne (« locuteur » des phrases, Phase 3),
    empreinte du timbre calculee sur sa voix dans la video (moteur-local/timbre_voix.py, OpenVoice V2) ;
    chaque phrase doublee est ensuite redite avec ce timbre. Sans personnes trouvees, toute la video compte pour
    une seule voix (bien pour une video a une personne). Une personne sans assez de voix garde la voix de synthese."""

    def __init__(self, video, items, progress=None, cancel=None):
        import timbre_voix
        import polyglot_video as pv
        self.tv = timbre_voix
        spans = {}
        for item in items:
            person = item.get("locuteur", 0)
            spans.setdefault(person, []).append((float(item["start"]), float(item.get("end", item["start"]))))
        self.targets = {}
        self.voices = {}                  # personne -> 15 s de sa voix d'origine (22 050 Hz), pour Chatterbox
        container = pv.open_media(video, "audio")
        try:
            stream = container.streams.audio[0]
            for number, (person, person_spans) in enumerate(spans.items(), 1):
                if cancel is not None and cancel.is_set():
                    raise InterruptedError("Export annule")
                if progress:
                    progress(0.0, f"Voix d'origine : écoute de la personne {number}/{len(spans)}")
                pieces, total = [], 0.0
                for start, end in sorted(person_spans, key=lambda s: s[1] - s[0], reverse=True):
                    if total >= timbre_voix.REFERENCE_SECONDS:
                        break
                    end = min(end, start + timbre_voix.REFERENCE_SECONDS - total)
                    if end - start < 0.8:
                        continue
                    audio = pv.read_audio(container, stream, start, end, timbre_voix.RATE, "mono", "flt")
                    if len(audio):
                        pieces.append(np.asarray(audio, dtype=np.float32).reshape(-1))
                        total += len(pieces[-1]) / timbre_voix.RATE
                if total >= 3.0:
                    voice = np.concatenate(pieces)
                    self.targets[person] = timbre_voix.embed(voice, timbre_voix.RATE)
                    self.voices[person] = voice[:int(15 * timbre_voix.RATE)]   # echantillon pour Chatterbox
        finally:
            container.close()

    def chatterbox_all(self, ordered, language, duration, progress=None, cancel=None):
        """Phase 4 bis : toutes les phrases dites d'un coup par Chatterbox avec la voix de leur personne.
        Renvoie {index de la phrase: (echantillons, frequence)} (phrases sans voix de reference : absentes)."""
        import tempfile
        import wave as wave_module
        import chatterbox_voix
        folder = Path(tempfile.mkdtemp(prefix="guelaglou-chatterbox-"))
        refs = {}
        for person, voice in self.voices.items():
            path = folder / f"voix_{person}.wav"
            pcm = (np.clip(voice, -1, 1) * 32767).astype(np.int16)
            with wave_module.open(str(path), "wb") as handle:
                handle.setnchannels(1)
                handle.setsampwidth(2)
                handle.setframerate(self.tv.RATE)
                handle.writeframes(pcm.tobytes())
            refs[person] = str(path)
        phrases, indexes = [], []
        for index, item in enumerate(ordered):
            text = (item.get("translation") or "").strip()
            ref = refs.get(item.get("locuteur", 0))
            if not text or ref is None:
                continue
            following = float(ordered[index + 1]["start"]) if index + 1 < len(ordered) else (duration or float(item["start"]) + 30)
            phrases.append({"texte": text, "langue": language, "reference": ref,
                            "duree_max": max(0.6, following - float(item["start"]) - 0.05)})
            indexes.append(index)
        if not phrases:
            return {}
        results = chatterbox_voix.synthesize(
            phrases, folder, cancel=cancel,
            progress=(lambda f: progress(f, f"Voix d'origine (Chatterbox) : {int(f * len(phrases))}/{len(phrases)} phrases"))
            if progress else None)
        return {index: result for index, result in zip(indexes, results) if len(result[0])}

    def apply(self, item, samples, rate):
        """Phrase redite avec le timbre de sa personne ; inchangee si la personne n'a pas d'empreinte."""
        target = self.targets.get(item.get("locuteur", 0))
        if target is None or not len(samples):
            return samples, rate
        return self.tv.convert(samples, rate, None, target)


class DubTrack:
    """Piste de voix traduite : liste de (debut en echantillons, echantillons) a RATE Hz."""

    def __init__(self, segments, mode, background=None):
        self.segments = sorted(segments, key=lambda s: s[0])
        self.mode = mode
        # mode « musique » : piste « musique et bruits sans la voix » (separation_voix.Background), sinon None
        self.background = background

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
        """Volume du son d'origine : 1 hors des phrases, DUCK (ou 0) pendant, avec des fondus.
        Mode « musique » : 0 pendant les phrases (la musique seule prend le relais, voir mix())."""
        if self.mode == "remplacer":
            return np.zeros(count, np.float32)
        gain = np.ones(count, np.float32)
        floor = {"ensemble": ENSEMBLE, "musique": 0.0}.get(self.mode, DUCK)
        ramp = int(FADE * RATE)
        for begin, samples in self.segments:
            a, b = begin - ramp, begin + len(samples) + ramp
            if b <= start or a >= start + count:
                continue
            index = np.arange(start, start + count)
            inside = np.clip(np.minimum(index - a, b - index) / max(1, ramp), 0, 1)   # 0 dehors -> 1 dedans
            gain = np.minimum(gain, 1 - inside * (1 - floor))
        return gain

    def mix(self, original, start):
        """original : tableau (canaux, n) float32 au temps start (echantillons). Renvoie le melange."""
        count = original.shape[1]
        gain = self.original_gain(start, count)
        mixed = original * gain + self.voice(start, count)
        if self.mode == "musique" and self.background is not None:
            # la ou le son d'origine baisse (phrases doublees), la musique sans voix monte d'autant :
            # musique et bruits restent au meme volume, seule la voix d'origine disparait.
            music = self.background.read(start, count, original.shape[0], fallback=original)
            mixed = mixed + music * (1 - gain)
        return np.clip(mixed, -1.0, 1.0).astype(np.float32)


def build_track(items, language, mode="fond", duration=None, progress=None, cancel=None, voices=None,
                background=None, video=None):
    """Synthese de toutes les phrases traduites et placement dans le temps.
    background : piste musique sans voix (mode « musique », voir prepare_background()).
    video : video d'origine ; avec le reglage « Doublage avec la voix d'origine » (Phase 4), chaque phrase prend
    le timbre de la personne qui la dit (TimbreKeeper). La piste rendue a alors track.timbre = True."""
    if voices is None:
        # Phase 3 : phrases marquees par personne -> une voix par personne ; sinon une seule voix.
        voices = SpeakerVoices(items) if any(i.get("locuteur") is not None for i in items) else Voices()
    keeper = None
    if video:
        try:
            import timbre_voix
            if timbre_voix.reglage():
                keeper = TimbreKeeper(video, items, progress, cancel)
        except InterruptedError:
            raise
        except Exception:
            import traceback
            print("Voix d'origine impossible, voix de synthese gardee :\n" + traceback.format_exc(), flush=True)
    segments = []
    ordered = sorted(items, key=lambda i: float(i["start"]))
    ready, engine_name = {}, "OpenVoice V2"
    if keeper is not None and keeper.voices:
        # Phase 4 bis : Chatterbox (plus naturel) quand il est installe, avec une carte NVIDIA et pour cette langue ;
        # en cas d'echec, OpenVoice prend le relais phrase par phrase dans la boucle ci-dessous.
        try:
            import chatterbox_voix
            import timbre_voix
            if timbre_voix.moteur() == "auto" and chatterbox_voix.usable(language):
                ready = keeper.chatterbox_all(ordered, language, duration, progress, cancel)
                engine_name = "Chatterbox" if ready else engine_name
        except InterruptedError:
            raise
        except Exception:
            import traceback
            print("Chatterbox impossible, OpenVoice utilise :\n" + traceback.format_exc(), flush=True)
            ready = {}
    texts = sum(1 for i in ordered if (i.get("translation") or "").strip())
    if voices.engine(language) is None and len(ready) < texts:
        voices.synth("x", language)          # leve le message « aucune voix installee » (sauf si Chatterbox a tout dit)
    for index, item in enumerate(ordered):
        if cancel is not None and cancel.is_set():
            raise InterruptedError("Export annule")
        text = (item.get("translation") or "").strip()
        if not text:
            continue
        start = float(item["start"])
        following = float(ordered[index + 1]["start"]) if index + 1 < len(ordered) else (duration or start + 30)
        room = max(0.6, following - start - 0.05)
        if index in ready:                                       # deja dite par Chatterbox (voix d'origine)
            samples, rate = ready[index]
            samples = resample(samples, rate)
            limit = int(room * RATE)
            if len(samples) > limit:
                fade = min(len(samples[:limit]), int(0.25 * RATE))
                samples = samples[:limit].copy()
                samples[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
            peak = float(np.max(np.abs(samples))) if len(samples) else 0
            if peak > 0:
                samples = samples * (0.89 / peak)
            segments.append((int(start * RATE), samples.astype(np.float32)))
            if progress:
                progress((index + 1) / len(ordered), f"Doublage : phrase {index + 1}/{len(ordered)}")
            continue
        voice = voices.for_item(item) if hasattr(voices, "for_item") else voices    # voix de la personne
        samples, rate = voice.synth(text, language)
        length = len(samples) / rate
        if length > room:
            speed = min(MAX_SPEED, length / room * 1.02)
            samples, rate = voice.synth(text, language, speed)
        if hasattr(voices, "remember"):
            voices.remember(voice)
        if keeper is not None:
            samples, rate = keeper.apply(item, samples, rate)        # Phase 4 : timbre de la personne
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
    track = DubTrack(segments, mode, background)
    track.timbre = keeper is not None and bool(keeper.targets)       # mention dans le fichier exporte
    track.timbre_mention = f"Voix reproduite par GUELAGLOU ({engine_name})"
    return track


def prepare_background(video, track=0, start=None, end=None, progress=None, cancel=None):
    """Mode « musique » : separe la voix de la musique (Demucs) pour le passage a doubler. Renvoie un objet
    separation_voix.Background (lu par DubTrack.mix). Leve une erreur claire si Demucs n'est pas installe."""
    import separation_voix
    if not separation_voix.installed():
        raise RuntimeError("« Remplacer la voix, garder la musique » demande la séparation des voix (Demucs). "
                           "Double-cliquez sur moteur-local\\INSTALLER_SEPARATION_VOIX.cmd (Internet une fois), "
                           "ou choisissez un autre mélange des voix.")
    return separation_voix.background(video, track, start, end, progress=progress, cancel=cancel)
