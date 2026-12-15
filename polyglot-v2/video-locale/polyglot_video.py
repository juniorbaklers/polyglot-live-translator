"""GLOU Video (anciennement Polyglot Video) : lecteur video local avec traduction en direct et sous-titres.

Tout se fait sur ce PC avec les modeles deja installes du moteur Polyglot
(Whisper pour la reconnaissance, Argos pour la traduction). Aucun envoi sur Internet.

La traduction avance devant la lecture : le logiciel lit le son du fichier par
tranches de 30 secondes, a partir de l'endroit regarde, puis complete le reste
de la video en arriere-plan. Les sous-titres sont gardes a cote de la video.
"""
import bisect
import collections
import ctypes
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import wave
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent          # ...\Polyglot_Sans_Code_V14\video-locale
ROOT = APP_DIR.parent                              # ...\Polyglot_Sans_Code_V14
ENGINE = ROOT / "moteur-local"
ICON = APP_DIR / ("glou.ico" if (APP_DIR / "glou.ico").exists() else "polyglot.ico")
LOG = ROOT / "polyglot-video.log"
sys.path.insert(0, str(ENGINE))
os.chdir(ENGINE)
os.environ.setdefault("PYTHONUTF8", "1")
os.environ.setdefault("POLYGLOT_TRANSLATION_BACKEND", "light")

try:
    if LOG.exists() and LOG.stat().st_size > 2_000_000:
        LOG.unlink()
except OSError:
    pass
_log_file = open(LOG, "a", encoding="utf-8", buffering=1)
if sys.stdout is None or not sys.stdout.isatty():
    sys.stdout = _log_file
    sys.stderr = _log_file

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from anti_repetition import collapse_repetitions, loudness, noise_text, suspicious_segment

SOURCES = [("Automatique", "auto"), ("Anglais", "en"), ("Français", "fr"), ("Espagnol", "es"), ("Chinois (mandarin)", "zh"),
           ("Allemand", "de"), ("Italien", "it"), ("Portugais", "pt"), ("Arabe", "ar"), ("Russe", "ru"), ("Néerlandais", "nl"), ("Turc", "tr"), ("Japonais", "ja"), ("Coréen", "ko"), ("Hindi", "hi"), ("Persan", "fa"), ("Polonais", "pl"), ("Ukrainien", "uk"), ("Vietnamien", "vi"), ("Indonésien", "id"), ("Swahili", "sw"), ("Haoussa", "ha"), ("Yoruba", "yo"), ("Lingala", "ln"), ("Amharique", "am"), ("Somali", "so")]
TARGETS = [("Français", "fr"), ("Anglais", "en"), ("Espagnol", "es"), ("Chinois simplifié", "zh"),
           ("Dioula (expérimental)", "dyu"), ("Baoulé (expérimental)", "bci"), ("Wolof (expérimental)", "wol"),
           ("Allemand", "de"), ("Italien", "it"), ("Portugais", "pt"), ("Arabe", "ar"), ("Russe", "ru"), ("Néerlandais", "nl"), ("Turc", "tr"), ("Japonais", "ja"), ("Coréen", "ko"), ("Hindi", "hi"), ("Persan", "fa"), ("Polonais", "pl"), ("Ukrainien", "uk"), ("Vietnamien", "vi"), ("Indonésien", "id"), ("Swahili", "sw"), ("Haoussa", "ha"), ("Yoruba", "yo"), ("Igbo", "ig"), ("Bambara", "bm"), ("Akan / Twi", "ak"), ("Éwé", "ee"), ("Mooré", "mos"), ("Peul (Fulfulde)", "ff"), ("Lingala", "ln"), ("Amharique", "am"), ("Somali", "so"), ("Zoulou", "zu"), ("Kinyarwanda", "rw")]
AFRICAN = {"dyu", "bci", "wol"} | {'de', 'it', 'pt', 'ar', 'ru', 'nl', 'tr', 'ja', 'ko', 'hi', 'fa', 'pl', 'uk', 'vi', 'id', 'sw', 'ha', 'yo', 'ig', 'bm', 'ak', 'ee', 'mos', 'ff', 'ln', 'am', 'so', 'zu', 'rw'}  # langues traduites par NLLB-200
QUALITIES = [("Normale (recommandée)", "base", 1), ("Rapide, moins précise", "tiny", 1), ("Précise, plus lente", "base", 5)]
# Les modeles plus gros (small, large-v3-turbo) ont ete essayes le 15/12/2026 : moins bons dans ce lecteur
# (langue mal reconnue, ponctuation perdue). Ils restent reserves a Polyglot Direct.
DISPLAY = ["Traduction", "Traduction + original", "Original"]
AUDIO_CODES = {"en", "fr", "es", "zh"} | {'am', 'ar', 'de', 'fa', 'ha', 'hi', 'id', 'it', 'ja', 'ko', 'ln', 'nl', 'pl', 'pt', 'ru', 'so', 'sw', 'tr', 'uk', 'vi', 'yo'}
LANG_NAMES = {"en": "anglais", "fr": "français", "es": "espagnol", "zh": "chinois",
              "dyu": "dioula", "bci": "baoulé", "wol": "wolof",
              "de": "allemand", "it": "italien", "pt": "portugais", "ar": "arabe", "ru": "russe", "nl": "néerlandais", "tr": "turc", "ja": "japonais", "ko": "coréen", "hi": "hindi", "fa": "persan", "pl": "polonais", "uk": "ukrainien", "vi": "vietnamien", "id": "indonésien", "sw": "swahili", "ha": "haoussa", "yo": "yoruba", "ig": "igbo", "bm": "bambara", "ak": "akan", "ee": "éwé", "mos": "mooré", "ff": "peul", "ln": "lingala", "am": "amharique", "so": "somali", "zu": "zoulou", "rw": "kinyarwanda"}
MEDIA_TYPES = [("Vidéos et audios", "*.mp4 *.mkv *.avi *.mov *.webm *.m4v *.wmv *.flv *.mpg *.mpeg *.ts *.3gp *.mp3 *.wav *.m4a *.ogg *.aac *.flac *.wma"),
               ("Tous les fichiers", "*.*")]
import glou_theme as theme                         # palettes et mode sombre / clair (glou_theme.py)
APP_TITLE = f"{theme.APP_NAME} Vidéo"


# Ecrit une ligne horodatee dans polyglot-video.log (a lire en cas de probleme).
def log(message):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), message, flush=True)


# Formate des secondes en m:ss ou h:mm:ss pour l'affichage du temps.
def clock(seconds):
    s = int(max(0, seconds))
    return f"{s // 3600}:{s % 3600 // 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60:02}:{s % 60:02}"


# Formate des secondes au format SRT (00:01:02,345).
def srt_time(seconds):
    ms = int(round(max(0.0, seconds) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


# --------------------------------------------------------------------------- media

def probe(path):
    """Duree, taille de l'image (ou None) et presence du son."""
    import av
    with av.open(str(path)) as container:
        duration = container.duration / 1_000_000 if container.duration else 0.0
        video = container.streams.video[0] if container.streams.video else None
        audio = container.streams.audio[0] if container.streams.audio else None
        for stream in (video, audio):
            if stream is not None and stream.duration and stream.time_base:
                duration = max(duration, float(stream.duration * stream.time_base))
        size = None
        if video is not None:
            rate = video.average_rate
            # Une pochette d'album (mp3) apparait comme une "video" d'une seule image.
            if rate is not None and float(rate) >= 1 and video.codec_context.width:
                size = (video.codec_context.width, video.codec_context.height)
    return duration, size, audio is not None


def read_audio(container, stream, start, end, rate, layout, fmt):
    """Decode le son entre start et end (secondes), reechantillonne, renvoie un tableau numpy entrelace."""
    import av
    import numpy as np
    channels = 2 if layout == "stereo" else 1
    container.seek(int(max(0.0, start) * 1_000_000), backward=True)
    resampler = av.AudioResampler(format=fmt, layout=layout, rate=rate)
    parts, first = [], None
    for frame in container.decode(stream):
        if frame.time is None:
            continue
        if first is None:
            first = frame.time
        if frame.time >= end:
            break
        for out in resampler.resample(frame):
            parts.append(out.to_ndarray().reshape(-1))
    for out in resampler.resample(None):
        parts.append(out.to_ndarray().reshape(-1))
    dtype = np.float32 if fmt == "flt" else np.int16
    data = np.concatenate(parts) if parts else np.zeros(0, dtype=dtype)
    first = start if first is None else first
    if first > start:  # rien a cet endroit : silence en tete
        data = np.concatenate([np.zeros(int((first - start) * rate) * channels, dtype=data.dtype), data])
        first = start
    skip = int(round((start - first) * rate)) * channels
    count = int(round((end - start) * rate)) * channels
    return data[skip:skip + count]


PRONOUNS = {"I", "I'm", "I've", "I'll", "I'd", "OK", "Ok"}
# Une ligne ne se termine jamais sur un de ces mots : la phrase continue forcement apres.
DANGLING = {"of", "the", "a", "an", "in", "to", "and", "or", "but", "for", "with", "by", "on", "at", "from", "into", "my",
            "your", "his", "her", "our", "their", "its", "is", "are", "was", "were", "am", "be", "i", "i'm", "you", "we",
            "they", "he", "she", "that", "this", "so", "because", "if", "when", "as", "than", "de", "la", "le", "les",
            "des", "du", "et", "à", "au", "aux", "en", "dans", "par", "pour", "sur", "avec", "mon", "ma", "mes", "ton",
            "ta", "tes", "son", "sa", "ses", "notre", "votre", "leur", "un", "une", "que", "qui", "mais", "ou", "car",
            "el", "los", "las", "y", "del", "con", "por", "para", "su", "sus", "mi", "tu"}


# Vrai si la phrase se termine par un mot qui appelle une suite (de, the, and...) : on ne coupe pas la ligne la.
def dangling(text):
    words = text.strip().split()
    return bool(words) and words[-1].lower().strip("\"'«»“”") in DANGLING


def new_line_word(word):
    """Un mot avec majuscule (hors « I ») commence souvent une nouvelle ligne de chant sans ponctuation."""
    token = word.strip().strip('"«“')
    return token[:1].isupper() and token.rstrip(",.!?") not in PRONOUNS


def split_segment(segment, longest=7.0):
    """Decoupe un long passage (souvent du chant) en lignes courtes, grace au temps de chaque mot."""
    words = [w for w in (getattr(segment, "words", None) or []) if w.word.strip()]
    text = segment.text.strip()
    if segment.end - segment.start <= longest + 1 or len(words) < 4:
        return [(segment.start, segment.end, text)]
    pieces, current = [], []
    for word in words:
        if current:
            gap = word.start - current[-1].end
            span = word.end - current[0].start
            length = current[-1].end - current[0].start
            said = "".join(w.word for w in current).strip()
            boundary = (gap > 0.5 or said.endswith((".", "!", "?", ",", ";"))
                        or (new_line_word(word.word) and length >= 1.5)) and not dangling(said)
            if (boundary and length > 1.2) or span > longest * 1.6:
                pieces.append(current)
                current = []
        current.append(word)
    if current:
        pieces.append(current)
    return [(p[0].start, p[-1].end, "".join(w.word for w in p).strip()) for p in pieces]


def merge_lines(lines, longest=10.0, most_words=32):
    """Relie les morceaux d'une meme phrase (fin sans ponctuation, petite pause) en une seule ligne.
    Un tres court debut de phrase (« I see », « Et puis ») est relie a la suite meme apres une pause chantee."""
    merged = []
    for start, end, text in lines:
        text = text.strip()
        if merged and text:
            a, b, previous = merged[-1]
            unfinished = not previous.rstrip().endswith((".", "!", "?", "…", "。", "！", "？"))
            # Une majuscule (hors « I ») apres un texte sans ponctuation : nouvelle ligne de chant.
            unfinished = dangling(previous) or (unfinished and not (new_line_word(text.split()[0])
                                                                    and not previous.rstrip().endswith((",", ";", ":"))))
            short_start = len(previous.split()) <= 3
            close = start - b < 1.2 and end - a <= longest
            sung = short_start and start - b < 8.0 and end - a <= 16.0
            if unfinished and (close or sung) and len((previous + " " + text).split()) <= most_words:
                merged[-1] = (a, end, previous.rstrip() + " " + text)
                continue
        if text:
            merged.append((start, end, text))
    return merged


# Envoie une commande au lecteur audio Windows (winmm / MCI). Sert d'horloge a toute l'application.
def mci(command):
    buffer = ctypes.create_unicode_buffer(512)
    error = ctypes.windll.winmm.mciSendStringW(command, buffer, 511, 0)
    if error:
        text = ctypes.create_unicode_buffer(512)
        ctypes.windll.winmm.mciGetErrorStringW(error, text, 511)
        raise RuntimeError(text.value or f"Erreur audio {error}")
    return buffer.value


class AudioPlayer:
    """Joue le son par tranches WAV de 60 s avec le lecteur integre de Windows (MCI).

    Toutes les videos que PyAV sait lire ont donc du son, sans codec a installer.
    La position du son sert d'horloge a l'image et aux sous-titres.
    """
    CHUNK = 60.0

    def __init__(self, path, duration, has_audio, tmpdir):
        self.path, self.duration, self.tmp = path, duration, Path(tmpdir)
        self.has_audio = has_audio and sys.platform == "win32"
        self.ready, self.pending = {}, set()
        self.lock = threading.Lock()
        self.jobs = queue.LifoQueue()
        self.alias, self.index, self.waiting = None, 0, None
        self.playing, self.paused_pos, self.clock_start = False, 0.0, 0.0
        self.volume, self.counter, self.error = 800, 0, None
        if self.has_audio:
            threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        import av
        try:
            container = av.open(str(self.path))
            stream = container.streams.audio[0]
        except Exception as error:
            self.error = str(error)
            return
        while True:
            index = self.jobs.get()
            if index is None:
                break
            try:
                start = index * self.CHUNK
                data = read_audio(container, stream, start, min(self.duration, start + self.CHUNK), 44100, "stereo", "s16")
                out = self.tmp / f"son{index}.wav"
                with wave.open(str(out), "wb") as handle:
                    handle.setnchannels(2)
                    handle.setsampwidth(2)
                    handle.setframerate(44100)
                    handle.writeframes(data.astype("<i2").tobytes())
                with self.lock:
                    self.ready[index] = out
            except Exception:
                log("Son : " + traceback.format_exc())
            finally:
                with self.lock:
                    self.pending.discard(index)
        container.close()

    # Prepare a l'avance le fichier WAV du morceau 'index' (60 s).
    def prepare(self, index):
        if not self.has_audio or index < 0 or index * self.CHUNK >= self.duration:
            return
        with self.lock:
            if index in self.ready or index in self.pending:
                return
            self.pending.add(index)
        self.jobs.put(index)

    def _close(self):
        if self.alias:
            try:
                mci(f"close {self.alias}")
            except RuntimeError:
                pass
            self.alias = None

    def _start(self, index, offset):
        with self.lock:
            path = self.ready.get(index)
        if path is None:
            return False
        self.counter += 1
        alias = f"polyglot{self.counter}"
        try:
            mci(f'open "{path}" type mpegvideo alias {alias}')
            mci(f"set {alias} time format milliseconds")
            try:
                mci(f"setaudio {alias} volume to {self.volume}")
            except RuntimeError:
                pass
            mci(f"play {alias} from {int(offset * 1000)}")
        except RuntimeError as error:
            log(f"Son indisponible : {error}")
            self.error = str(error)
            self.has_audio = False
            self.clock_start = time.monotonic() - (index * self.CHUNK + offset)
            return True
        self.alias, self.index = alias, index
        # Liberer le disque : garder seulement les tranches proches.
        for old in [i for i in self.ready if i < index - 1 or i > index + 3]:
            try:
                self.ready.pop(old).unlink()
            except (OSError, KeyError):
                pass
        return True

    def play(self, at=None):
        at = self.paused_pos if at is None else at
        at = max(0.0, min(at, max(0.0, self.duration - 0.05)))
        self.paused_pos, self.playing = at, True
        if not self.has_audio:
            self.clock_start = time.monotonic() - at
            return
        self._close()
        index = int(at // self.CHUNK)
        self.waiting = (index, at - index * self.CHUNK)
        self.prepare(index)

    def pause(self):
        self.paused_pos = self.position()
        self.playing, self.waiting = False, None
        self._close()

    # Deplace la lecture du son a 'at' secondes.
    def seek(self, at):
        if self.playing:
            self.play(at)
        else:
            self.paused_pos = max(0.0, min(at, self.duration))
            self.prepare(int(self.paused_pos // self.CHUNK))

    def set_volume(self, value):
        self.volume = int(value)
        if self.alias:
            try:
                mci(f"setaudio {self.alias} volume to {self.volume}")
            except RuntimeError:
                pass

    def position(self):
        if not self.playing:
            return self.paused_pos
        if not self.has_audio:
            return min(self.duration, time.monotonic() - self.clock_start)
        if self.waiting:
            return self.waiting[0] * self.CHUNK + self.waiting[1]
        if self.alias:
            try:
                return self.index * self.CHUNK + int(mci(f"status {self.alias} position") or 0) / 1000
            except (RuntimeError, ValueError):
                pass
        return self.paused_pos

    def buffering(self):
        return self.playing and self.waiting is not None

    def tick(self):
        """A appeler souvent depuis l'interface. Renvoie 'ended' a la fin du fichier."""
        if not self.playing:
            return None
        if not self.has_audio:
            if self.position() >= self.duration - 0.05:
                self.playing, self.paused_pos = False, self.duration
                return "ended"
            return None
        if self.waiting:
            index, offset = self.waiting
            if self._start(index, offset):
                self.waiting = None
            return None
        try:
            mode = mci(f"status {self.alias} mode")
            inside = int(mci(f"status {self.alias} position") or 0) / 1000
        except (RuntimeError, ValueError):
            mode, inside = "stopped", self.CHUNK
        if inside > 3:
            self.prepare(self.index + 1)
        if mode == "stopped":
            following = self.index + 1
            self._close()
            if following * self.CHUNK >= self.duration - 0.05:
                self.playing, self.paused_pos = False, self.duration
                return "ended"
            self.waiting = (following, 0.0)
            self.prepare(following)
        return None

    # Arrete le son et libere les fichiers temporaires.
    def close(self):
        self._close()
        self.jobs.put(None)


class VideoDecoder(threading.Thread):
    """Decode les images en avance et les met a la taille de l'ecran."""

    def __init__(self, path):
        super().__init__(daemon=True)
        self.path = path
        self.size = (640, 360)
        self.frames = collections.deque()
        self.request, self.generation = 0.0, 0
        self.stopped = False
        self.wake = threading.Event()

    # Demande au decodeur de repartir de 'at' secondes.
    def seek(self, at):
        self.request = at
        self.generation += 1
        self.wake.set()

    # Boucle du decodeur : lit les images et les convertit au format affichable (PPM).
    def run(self):
        import av
        try:
            container = av.open(str(self.path))
            stream = container.streams.video[0]
            stream.thread_type = "AUTO"
        except Exception:
            log("Image : " + traceback.format_exc())
            return
        while not self.stopped:
            generation, target = self.generation, self.request
            self.wake.clear()
            try:
                container.seek(int(max(0.0, target) * 1_000_000), backward=True)
                for frame in container.decode(stream):
                    if self.stopped or generation != self.generation:
                        break
                    when = frame.time
                    if when is None or when < target - 0.04:
                        continue
                    width, height = self.size
                    image = frame.reformat(width=width, height=height, format="rgb24").to_ndarray()
                    ppm = b"P6 %d %d 255 " % (width, height) + image.tobytes()
                    while len(self.frames) >= 6 and not self.stopped and generation == self.generation:
                        time.sleep(0.004)
                    self.frames.append((generation, when, ppm))
                else:
                    while not self.stopped and generation == self.generation:
                        self.wake.wait(0.25)
            except Exception:
                log("Image : " + traceback.format_exc())
                while not self.stopped and generation == self.generation:
                    self.wake.wait(0.25)
        container.close()



VOICE_MODES = ["Voix : désactivée", "Voix + son original baissé", "Voix + son original normal", "Voix seule (son coupé)"]
VOICE_DUCK = {0: 1.0, 1: 0.25, 2: 1.0, 3: 0.0}
SAPI_SCRIPT = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SetOutputToDefaultAudioDevice()
while ($true) {
  $line = [Console]::In.ReadLine()
  if ($line -eq $null) { break }
  try { $m = $line | ConvertFrom-Json } catch { continue }
  if ($m.cmd -eq 'stop') { $s.SpeakAsyncCancelAll(); continue }
  if ($m.cmd -eq 'say') {
    if ($m.cancel) { $s.SpeakAsyncCancelAll() }
    try { $s.SelectVoice([string]$m.voice) } catch {}
    $s.Rate = [int]$m.rate
    $s.Volume = [int]$m.volume
    $null = $s.SpeakAsync([string]$m.text)
  }
}
"""


class VoicePlayer:
    """Lit les traductions a voix haute, sur ce PC : voix naturelle Piper si elle est installee,
    sinon voix de Windows. La vitesse s'adapte pour rester calee sur la video."""
    VOICES = ENGINE / "models" / "voices"

    def __init__(self, tmpdir):
        self.tmp = Path(tmpdir)
        self.windows_voices = {}
        self.sapi = None
        self.piper = {}
        self.piper_failed = set()
        self.files = {}
        self.pending = set()
        self.jobs = queue.Queue()
        self.lock = threading.Lock()
        self.alias = None
        self.counter = 0
        self.volume = 100
        self.wanted = None       # (cle, debut) a jouer des que le fichier est pret
        threading.Thread(target=self._list_windows_voices, daemon=True).start()
        threading.Thread(target=self._worker, daemon=True).start()

    def _list_windows_voices(self):
        try:
            result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                                     "Add-Type -AssemblyName System.Speech;(New-Object System.Speech.Synthesis.SpeechSynthesizer)"
                                     ".GetInstalledVoices()|%{$_.VoiceInfo.Culture.Name+'|'+$_.VoiceInfo.Name}"],
                                    capture_output=True, text=True, timeout=30, creationflags=0x08000000)
            for line in result.stdout.splitlines():
                culture, _, name = line.strip().partition("|")
                if name:
                    self.windows_voices.setdefault(culture.split("-")[0].lower(), name)
        except Exception:
            log("Voix Windows : " + traceback.format_exc())

    # Chemin du modele Piper attendu pour une langue (fichier <code>.onnx).
    def piper_file(self, language):
        return (self.VOICES / f"{language}.onnx").is_file() and (self.VOICES / f"{language}.onnx.json").is_file()

    def has_piper(self, language):
        """Voix naturelle locale disponible : Piper, ou Meta MMS pour les langues africaines."""
        if language in self.piper_failed:
            return False
        if self.piper_file(language):
            return True
        try:
            import voix_mms
            return voix_mms.available(language)
        except Exception:
            return False

    # Texte affiche a l'utilisateur pour dire quelle voix sera utilisee.
    def describe(self, language):
        if self.has_piper(language):
            return "voix naturelle (Piper)" if self.piper_file(language) else "voix naturelle africaine (Meta MMS)"
        name = self.windows_voices.get(language)
        return f"voix Windows « {name.replace('Microsoft ', '').replace(' Desktop', '')} »" if name else None

    # -- Piper : fichiers WAV prepares a l'avance dans un fil separe
    def _worker(self):
        while True:
            key, text, language, budget = self.jobs.get()
            if key in self.files or language in self.piper_failed:
                self.pending.discard(key)
                continue
            try:
                path = self.tmp / f"voix{abs(hash(key))}.wav"
                estimate = max(0.5, len(text) / 14.0)
                scale = max(0.72, min(1.0, budget / estimate)) if budget else 1.0
                if not self.piper_file(language):
                    # Voix africaine Meta MMS-TTS.
                    import voix_mms
                    if getattr(self, "mms", None) is None:
                        self.mms = voix_mms.MmsVoice()
                    if self.mms.model is not None and hasattr(self.mms.model, "speaking_rate"):
                        self.mms.model.speaking_rate = 1.0 / scale
                    path.write_bytes(self.mms.wav_bytes(text, language))
                    with self.lock:
                        self.files[key] = path
                    continue
                from piper import PiperVoice
                voice = self.piper.get(language)
                if voice is None:
                    voice = self.piper[language] = PiperVoice.load(str(self.VOICES / f"{language}.onnx"), use_cuda=False)
                with wave.open(str(path), "wb") as output:
                    try:
                        from piper import SynthesisConfig
                        voice.synthesize_wav(text, output, syn_config=SynthesisConfig(length_scale=scale))
                    except (ImportError, TypeError):
                        voice.synthesize_wav(text, output)
                with self.lock:
                    self.files[key] = path
            except Exception:
                log("Voix Piper : " + traceback.format_exc())
                self.piper_failed.add(language)
            finally:
                self.pending.discard(key)

    # Demande la synthese d'une phrase a l'avance (sans la jouer).
    def prepare(self, key, text, language, budget):
        if self.has_piper(language) and key not in self.files and key not in self.pending:
            self.pending.add(key)
            self.jobs.put((key, text, language, budget))

    def ready(self, key, language):
        """La phrase peut-elle etre dite tout de suite ?"""
        return not self.has_piper(language) or key in self.files

    # -- lecture
    def speak(self, key, text, language, budget):
        if self.has_piper(language):
            self.prepare(key, text, language, budget)
            self.wanted = key
            self.tick()
            return True
        voice = self.windows_voices.get(language)
        if not voice:
            return False
        if self.sapi is None or self.sapi.poll() is not None:
            self.sapi = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                          "-Command", SAPI_SCRIPT], stdin=subprocess.PIPE, text=True,
                                         encoding="ascii", creationflags=0x08000000)
        # Vitesse : la voix Windows lit environ 14 caracteres par seconde a la vitesse 0.
        needed = (len(text) / 14.0) / max(0.8, budget or 3.0)
        rate = 0 if needed <= 1 else min(6, round(10 * __import__("math").log(needed) / __import__("math").log(3)))
        self._send({"cmd": "say", "text": text, "voice": voice, "rate": rate, "volume": self.volume, "cancel": True})
        return True

    def _send(self, message):
        try:
            self.sapi.stdin.write(json.dumps(message, ensure_ascii=True) + "\n")
            self.sapi.stdin.flush()
        except (OSError, ValueError, AttributeError):
            self.sapi = None

    def tick(self):
        """A appeler depuis l'interface : lance le fichier Piper voulu des qu'il est pret."""
        if self.wanted is None:
            return
        with self.lock:
            path = self.files.get(self.wanted)
        if path is None:
            return
        self.wanted = None
        self._close()
        self.counter += 1
        alias = f"polyglotvoix{self.counter}"
        try:
            mci(f'open "{path}" type mpegvideo alias {alias}')
            mci(f"setaudio {alias} volume to {self.volume * 10}")
            mci(f"play {alias}")
            self.alias = alias
        except RuntimeError as error:
            log(f"Lecture de la voix impossible : {error}")

    def _close(self):
        if self.alias:
            try:
                mci(f"close {self.alias}")
            except RuntimeError:
                pass
            self.alias = None

    def stop(self):
        self.wanted = None
        self._close()
        if self.sapi is not None and self.sapi.poll() is None:
            self._send({"cmd": "stop"})

    # Arrete la voix et le processus PowerShell (voix Windows).
    def close(self):
        self.stop()
        if self.sapi is not None:
            try:
                self.sapi.stdin.close()
                self.sapi.terminate()
            except Exception:
                pass


# --------------------------------------------------------------------- translation

_MODELS = {}
_ENGINE = None
_GUARD = False
_LOAD_LOCK = threading.Lock()


# Charge (une seule fois) le moteur Polyglot et le modele Whisper choisi dans 'Qualite'.
def load_tools(model_name, beam, need_whisper=True):
    global _ENGINE, _GUARD
    with _LOAD_LOCK:
        if not _GUARD:
            try:
                from offline_guard import enable
                enable()
            except Exception:
                pass
            _GUARD = True
        if _ENGINE is None:
            from engine import LocalEngine
            _ENGINE = LocalEngine()
        if not need_whisper:
            return None, "en ligne", _ENGINE
        from faster_whisper import WhisperModel
        from resources import Profile, detect_resources, load_model
        resources = detect_resources()
        threads = max(1, min(6, resources.cpus - 1))
        if model_name not in _MODELS:
            # Carte NVIDIA (gpu.py) si elle est utilisable : 10 a 30 fois plus rapide ; sinon processeur.
            try:
                import gpu
                if gpu.cuda_available() and gpu.installed(model_name):
                    model, device = gpu.load_whisper(model_name, threads)
                    if device == "carte NVIDIA":
                        _MODELS[model_name] = (model, Profile(model_name, threads, beam, 160))
                        log(f"Whisper {model_name} sur la carte NVIDIA")
            except Exception:
                log("Carte NVIDIA : " + traceback.format_exc())
            if model_name not in _MODELS:
                fallback = model_name if model_name in ("tiny", "base", "small") else "base"
                _MODELS[model_name] = load_model(WhisperModel, ENGINE / "models", Profile(fallback, threads, beam, 160))
        model, actual = _MODELS[model_name]
        ram = "inconnue" if resources.available is None else f"{resources.available / 1024 ** 3:.1f} Go"
        log(f"Modele {actual.model}, {threads} threads, recherche {beam}, RAM libre {ram}")
        return model, actual.model, _ENGINE


def reset_tools():
    """Apres un changement de reglage de l'IA en ligne : relire la configuration."""
    global _ENGINE
    with _LOAD_LOCK:
        _ENGINE = None
        try:
            from offline_guard import refresh_allowed
            refresh_allowed()
        except Exception:
            pass


# Texte court decrivant l'IA en ligne active (ou 'hors ligne').
def cloud_status():
    try:
        import cloud_ai
        return cloud_ai.describe()
    except Exception:
        return ""


# Renvoie la reconnaissance vocale en ligne si elle est activee, sinon None.
def cloud_speech():
    try:
        import cloud_ai
        return cloud_ai.CloudSpeech() if cloud_ai.speech_enabled() else None
    except Exception:
        return None


class Transcriber(threading.Thread):
    """Reconnait et traduit par fenetres de 30 s, en commencant la ou l'on regarde."""
    WINDOW = 30.0

    def __init__(self, path, duration, source, target, quality, events, covered=None, language=None):
        super().__init__(daemon=True)
        self.path, self.duration = path, duration
        self.source, self.target = source, target
        self.model_name, self.beam = quality[1], quality[2]
        self.events = events
        self.covered = sorted(covered or [])
        self.language = language
        self.playhead = 0.0
        self.stopped = False
        self.model_used = None
        self.recent = []

    def check_pair(self, engine, language):
        """Verifie que la traduction est possible. Dioula, baoule, wolof : modele local, sinon IA en ligne."""
        self.cloud_only = False
        try:
            engine.require_languages(language, self.target)
            return
        except ValueError:
            if self.target not in AFRICAN:
                raise
        try:
            import cloud_ai
            online = cloud_ai.translation_enabled()
        except Exception:
            online = False
        if online:
            self.cloud_only = True
            self.emit("status", f"Le {LANG_NAMES[self.target]} n'est pas installé sur ce PC : traduction par l'IA en ligne (expérimental).")
            return
        if self.target == "bci":
            raise ValueError("Le baoulé demande un modèle spécialisé qui n'est pas encore installé (le dioula et le wolof, eux, "
                             "fonctionnent). Autre possibilité : activer l'IA en ligne (bouton « 🤖 IA »).")
        raise ValueError(f"Le modèle de traduction NLLB-200 (nécessaire pour le {LANG_NAMES.get(self.target, self.target)}) "
                         "n'est pas installé dans moteur-local\\models\\african\\nllb. Autre possibilité : activer l'IA en ligne.")

    def translate_together(self, texts):
        """IA en ligne : toutes les phrases de la tranche en une fois, avec les precedentes comme contexte,
        pour que la traduction garde les liens logiques d'une ligne a l'autre. None = traduire ligne par ligne."""
        try:
            import cloud_ai
            if not cloud_ai.translation_enabled() or getattr(self, "batch_failed", False):
                return None
            return cloud_ai.translate_batch(texts, self.language, self.target, context=self.recent)
        except Exception as error:
            log(f"Traduction groupee impossible : {error}")
            if "crédit" in str(error) or "refusée" in str(error):
                self.batch_failed = True
            self.emit("status", f"IA en ligne : {error} Traduction locale utilisée.")
            return None

    # Envoie un evenement (ligne, progression, erreur...) a l'interface graphique.
    def emit(self, kind, data):
        if not self.stopped:
            self.events.put((kind, data, self))

    # Prochain endroit non encore traduit a partir de 'at'.
    def next_start(self, at):
        at = max(0.0, at)
        for a, b in self.covered:
            if a <= at + 0.01 < b:
                at = b
        return at if at < self.duration - 0.3 else None

    # Fin de la fenetre de travail (30 s, sans depasser la partie deja traduite).
    def window_end(self, start):
        end = min(start + self.WINDOW, self.duration)
        for a, _ in self.covered:
            if start < a < end:
                end = a
        return end

    # Note qu'une partie de la video est traduite (barre de progression).
    def cover(self, a, b):
        spans = sorted(self.covered + [(a, b)])
        merged = []
        for x, y in spans:
            if merged and x <= merged[-1][1] + 0.05:
                merged[-1] = (merged[-1][0], max(merged[-1][1], y))
            else:
                merged.append((x, y))
        self.covered = merged

    def detect_language_online(self, speech, container, stream):
        """Avec la reconnaissance en ligne : la langue renvoyee par Whisper large sur deux passages."""
        votes = {}
        spots = [0.0] if self.duration <= 60 else [self.duration * 0.2, self.duration * 0.5]
        for at in spots:
            audio = read_audio(container, stream, at, min(self.duration, at + 30.0), 16000, "mono", "flt")
            segments, info = speech.transcribe(audio, timeout=60)
            text = " ".join(s.text for s in segments).strip()
            if text and info.language in AUDIO_CODES:
                votes[info.language] = votes.get(info.language, 0) + len(text)
        log(f"Langue detectee en ligne : {votes}")
        if not votes:
            raise ValueError("Langue de la vidéo non reconnue. Choisissez-la dans « Langue de la vidéo ».")
        return max(votes, key=votes.get)

    def detect_language(self, model, container, stream):
        """Ecoute plusieurs passages repartis dans la video et choisit parmi les langues prises en charge."""
        if self.duration <= 90:
            spots = [0.0, max(0.0, self.duration / 2 - 15)]
        else:
            spots = [self.duration * f for f in (0.05, 0.25, 0.45, 0.65, 0.85)]
        scores = {code: 0.0 for code in AUDIO_CODES}
        for at in spots:
            if self.stopped:
                break
            audio = read_audio(container, stream, at, min(self.duration, at + 30.0), 16000, "mono", "flt")
            if len(audio) < 16000:
                continue
            try:
                _, _, probabilities = model.detect_language(audio, vad_filter=True)
            except Exception:
                continue  # passage sans parole
            for code, probability in probabilities:
                if code in scores:
                    scores[code] += probability
        best = max(scores, key=scores.get)
        total = sum(scores.values()) or 1.0
        log(f"Langue detectee : {best} ({scores[best] / total:.0%}) ; scores {scores}")
        if scores[best] == 0:
            raise ValueError("Aucune parole n'a été trouvée pour reconnaître la langue. Choisissez la langue de la vidéo dans la liste.")
        return best

    # Boucle principale : choisit la prochaine fenetre de 30 s, reconnait la parole (Whisper
    # ou en ligne), coupe/recolle les lignes, traduit, puis envoie le resultat a l'interface.
    def run(self):
        import av
        try:
            self.emit("status", "Chargement des modèles de traduction… (quelques secondes)")
            speech = cloud_speech()
            model, used, engine = load_tools(self.model_name, self.beam, need_whisper=speech is None)
            if speech is not None:
                used = "en ligne"
            self.model_used = used
            container = av.open(str(self.path))
            if not container.streams.audio:
                self.emit("error", "Ce fichier ne contient pas de son : rien à traduire.")
                return
            stream = container.streams.audio[0]
            if self.language is None and self.source == "auto":
                self.emit("status", "Détection de la langue de la vidéo…")
                try:
                    self.language = (self.detect_language_online(speech, container, stream) if speech is not None
                                     else self.detect_language(model, container, stream))
                except Exception as error:
                    if speech is None or "Choisissez" in str(error):
                        raise
                    log(f"Reconnaissance en ligne indisponible : {error}")
                    self.emit("status", f"Reconnaissance en ligne indisponible ({error}). Retour au modèle local.")
                    speech = None
                    model, used, engine = load_tools(self.model_name, self.beam)
                    self.language = self.detect_language(model, container, stream)
                if self.language != self.target:
                    self.check_pair(engine, self.language)
                self.emit("language", self.language)
            elif self.language is None:
                self.language = self.source
                if self.language != self.target:
                    self.check_pair(engine, self.language)
                self.emit("language", self.language)
            self.emit("ready", used)
            previous_text, previous_end = "", -1.0
            while not self.stopped:
                start = self.next_start(self.playhead)
                if start is None:
                    start = self.next_start(0.0)
                if start is None:
                    self.emit("complete", None)
                    break
                end = self.window_end(start)
                if end - start < 0.3:
                    self.cover(start, end)
                    continue
                audio = read_audio(container, stream, start, end, 16000, "mono", "flt")
                prompt = previous_text[-200:] if previous_text and abs(previous_end - start) < 0.5 else None
                language = self.language or (None if self.source == "auto" else self.source)
                segments = info = None
                if speech is not None:
                    try:
                        segments, info = speech.transcribe(audio, language=language, initial_prompt=prompt, timeout=60)
                    except Exception as error:
                        log(f"Reconnaissance en ligne indisponible : {error}")
                        self.emit("status", f"Reconnaissance en ligne indisponible ({error}). Retour au modèle local.")
                        speech = None
                        model, used, engine = load_tools(self.model_name, self.beam)
                if speech is None:
                    segments, info = model.transcribe(audio, language=language, beam_size=self.beam, vad_filter=True,
                                                      condition_on_previous_text=False, initial_prompt=prompt,
                                                      word_timestamps=True)
                    segments = list(segments)
                    words = sum(len(seg.text.split()) for seg in segments)
                    # Chant ou parole sur de la musique : le detecteur de voix les prend pour du bruit.
                    # Si presque rien n'est reconnu alors que le son est fort, relire sans ce detecteur.
                    if words < 4 * (end - start) / 30 and loudness(audio) > 0.02:
                        sung, sung_info = model.transcribe(audio, language=language, beam_size=self.beam, vad_filter=False,
                                                           condition_on_previous_text=False, initial_prompt=prompt,
                                                           word_timestamps=True)
                        sung = [seg for seg in sung if not noise_text(seg.text)]
                        if sum(len(seg.text.split()) for seg in sung) > words:
                            segments, info = sung, sung_info
                found = []
                for s in segments:
                    # Phrases inventees par Whisper sur du silence, de la musique ou du bruit.
                    if suspicious_segment(s):
                        continue
                    for a, b, piece in split_segment(s):
                        text, _ = collapse_repetitions(piece)
                        if not text or (found and text == found[-1][2] and a - found[-1][1] < 0.5):
                            continue
                        found.append((a, b, text))
                if self.stopped:
                    break
                if found and self.language is None:
                    detected = info.language if self.source == "auto" else self.source
                    if detected not in AUDIO_CODES:
                        raise ValueError(f"Langue détectée : « {detected} ». Polyglot reconnaît l'anglais, le français, l'espagnol "
                                         "et le chinois. Choisissez la langue de la vidéo si la détection s'est trompée.")
                    if detected != self.target:
                        self.check_pair(engine, detected)
                    self.language = detected
                    self.emit("language", detected)
                # Ne pas couper une phrase au bord de la fenetre : la fin est refaite avec la suivante.
                last_window = end >= self.duration - 0.3 or end - start < self.WINDOW - 0.5
                accepted, covered_to = found, end
                if not last_window and found:
                    early = [f for f in found if f[1] <= (end - start) - 1.5]
                    if early and early[-1][1] >= 8:
                        accepted, covered_to = early, start + early[-1][1]
                # Regrouper les morceaux d'une meme phrase : la traduction garde tout le sens.
                sentences = merge_lines(accepted)
                translations = None
                if self.language not in (None, self.target) and sentences:
                    translations = self.translate_together([t for _, _, t in sentences])
                for number, (a, b, text) in enumerate(sentences):
                    if self.stopped:
                        break
                    if self.language in (None, self.target):
                        translation = text
                    elif translations is not None:
                        translation = translations[number]
                    elif getattr(self, "cloud_only", False):
                        import cloud_ai
                        translation = cloud_ai.translate(text, self.language, self.target, history=self.recent)
                    else:
                        translation = engine.translate_text(text, self.language, self.target, final=True) or text
                        engine.remember_translation(text, translation, self.language, self.target, False)
                        for notice in engine.take_notices() if hasattr(engine, "take_notices") else []:
                            self.emit("status", notice)
                    self.recent = (self.recent + [translation])[-4:]
                    self.emit("item", {"start": round(start + a, 3), "end": round(start + b, 3),
                                              "original": text, "translation": translation})
                if self.stopped:
                    break
                self.cover(start, covered_to)
                self.emit("covered", list(self.covered))
                previous_text = " ".join(t for _, _, t in accepted)
                previous_end = covered_to
            container.close()
        except Exception as error:
            log("Traduction : " + traceback.format_exc())
            message = str(error) or error.__class__.__name__
            if isinstance(error, MemoryError) or "memory" in message.lower():
                message = "Mémoire insuffisante. Fermez les programmes inutilisés (QGIS, navigateur…) ou choisissez la qualité « Rapide »."
            self.emit("error", message)


# ------------------------------------------------------------------------ exports

# Fichier <video>.polyglot.json ou les traductions sont gardees pour rouvrir la video sans tout refaire.
def cache_path(video):
    return Path(f"{video}.polyglot.json")


# Ecrit les fichiers .srt (traduit et original) et .txt a cote de la video.
def export_files(video, items, language, target):
    base = Path(video).with_suffix("")
    outputs = [Path(f"{base}.srt"), Path(f"{base}.original-{language or 'src'}.srt"), Path(f"{base}.traduction-{target}.txt")]
    for path, key in ((outputs[0], "translation"), (outputs[1], "original")):
        with open(path, "w", encoding="utf-8-sig") as handle:
            for number, item in enumerate(items, 1):
                handle.write(f"{number}\n{srt_time(item['start'])} --> {srt_time(item['end'])}\n{item[key]}\n\n")
    with open(outputs[2], "w", encoding="utf-8-sig") as handle:
        for item in items:
            handle.write(f"[{clock(item['start'])}] {item['translation']}\n")
            if item["original"] != item["translation"]:
                handle.write(f"        ({item['original']})\n")
            handle.write("\n")
    return outputs


# ---------------------------------------------------------------------- interface

# Fenetre principale de Polyglot Video (Tkinter).
# build_toolbar = barre du haut, build_player = ecran, build_side = texte a droite, build_controls = barre du bas.
class App:
    def __init__(self, root, initial=None):
        self.root = root
        self.events = queue.Queue()
        self.video = None
        self.audio = self.decoder = self.transcriber = None
        self.items, self.starts = [], []
        self.covered = []
        self.language = None
        self.duration = 0.0
        self.size = None
        self.photo = None
        self.need_frame = False
        self.dragging = False
        self.auto_paused = False
        self.complete = False
        self.current_item = None
        self.highlight_item = None
        self.follow_after = 0.0
        self.voice = None
        self.spoken = None
        self.sync_offset = 0.0
        self.last_prepare = 0.0
        self.tmpdir = tempfile.mkdtemp(prefix="polyglot-video-")
        self.last_save = 0.0
        self.dirty = False
        self.sub_size = 20

        root.title(APP_TITLE)
        root.geometry("1200x760")
        root.minsize(860, 560)
        try:
            root.state("zoomed")
        except tk.TclError:
            pass
        if ICON.exists():
            try:
                root.iconbitmap(default=str(ICON))
            except tk.TclError:
                pass
        # Apparence GLOU : palette et mode choisis par l'utilisateur (bouton « Apparence »).
        self.T = theme.apply(root)
        theme.on_change(self.theme_changed)

        self.build_toolbar()
        # Barre de lecture et barre d'etat placees en premier en bas : toujours visibles,
        # meme sur un petit ecran (la video prend seulement la place restante).
        self.build_controls()
        body = theme.paint(tk.PanedWindow(root, orient="horizontal", sashwidth=6, bd=0), bg="bg")
        body.pack(fill="both", expand=True)
        self.build_player(body)
        self.build_side(body)

        root.bind("<space>", self.key_toggle)
        root.bind("<Left>", lambda e: self.jump(-5))
        root.bind("<Right>", lambda e: self.jump(5))
        root.bind("<F11>", lambda e: self.toggle_fullscreen())
        root.bind("<Escape>", lambda e: self.toggle_fullscreen(False))
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(15, self.tick)
        root.after(150, self.poll)
        root.after(400, self.show_ai_state)
        if initial:
            root.after(300, lambda: self.open(Path(initial)))

    # ---- construction
    def build_toolbar(self):
        bar = ttk.Frame(self.root, style="Tool.TFrame", padding=(12, 10))
        bar.pack(fill="x")
        self.toolbar = bar
        # Logo et nom GLOU (le logo est redessine aux couleurs de la palette choisie).
        self.logo = theme.logo_image(30, self.T)
        self.logo_label = ttk.Label(bar, image=self.logo, style="Tool.TLabel")
        self.logo_label.pack(side="left")
        ttk.Label(bar, text=APP_TITLE, style="Brand.TLabel").pack(side="left", padx=(8, 16))
        # Boutons de droite places AVANT les listes : dans une fenetre etroite, ce sont les listes
        # qui se reduisent, jamais ces boutons (Tkinter retrecit d'abord les derniers places).
        ttk.Button(bar, text="💾  Exporter", command=self.export, takefocus=False).pack(side="right")
        ttk.Button(bar, text="🎨", width=3, command=lambda: theme.ThemeDialog(self.root), takefocus=False).pack(side="right", padx=(8, 0))
        # Phase 5 : enregistrer une nouvelle video avec les sous-titres incrustes (fenetre_export.py).
        ttk.Button(bar, text="🎬  Vidéo traduite", style="Accent.TButton", command=self.open_export, takefocus=False).pack(side="right", padx=(0, 8))
        ttk.Button(bar, text="🤖  IA", command=self.configure_ai, takefocus=False).pack(side="right", padx=(0, 8))
        self.wait_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="Attendre", variable=self.wait_var, style="Tool.TCheckbutton",
                        takefocus=False).pack(side="right", padx=10)
        ttk.Button(bar, text="📂  Ouvrir", command=self.choose, takefocus=False).pack(side="left")
        self.source = self.combo(bar, "Langue", [n for n, _ in SOURCES], 15)
        self.target = self.combo(bar, "→", [n for n, _ in TARGETS], 14)
        self.quality = self.combo(bar, "Qualité", [n for n, *_ in QUALITIES], 16)
        for widget in (self.source, self.target, self.quality):
            widget.bind("<<ComboboxSelected>>", lambda e: self.settings_changed())

    # Cree une liste deroulante avec son etiquette.
    def combo(self, parent, label, values, width):
        ttk.Label(parent, text=label, style="Tool.TLabel").pack(side="left", padx=(12, 4))
        widget = ttk.Combobox(parent, values=values, state="readonly", width=width)
        widget.current(0)
        widget.pack(side="left")
        return widget

    # Zone noire de la video et sous-titres superposes.
    def build_player(self, body):
        player = theme.paint(tk.Frame(body), bg="bg")
        body.add(player, stretch="always", minsize=480)
        self.screen = theme.paint(tk.Frame(player), bg="video")
        self.screen.pack(fill="both", expand=True)
        self.picture = theme.paint(tk.Label(self.screen, font=("Segoe UI", 15), cursor="hand2",
                                            text="Ouvrez une vidéo pour commencer\n\n📂  Cliquez ici"),
                                   bg="video", fg="video_text")
        self.picture.place(relx=0.5, rely=0.5, anchor="center")
        self.picture.bind("<Button-1>", lambda e: self.choose() if self.video is None else self.toggle())
        self.picture.bind("<Double-Button-1>", lambda e: self.toggle_fullscreen())
        self.screen.bind("<Configure>", self.resized)
        self.subtitle = theme.paint(tk.Label(player, font=("Segoe UI", self.sub_size, "bold"),
                                             wraplength=900, justify="center", text="", height=2), bg="bg", fg="text")
        self.subtitle.pack(fill="x", pady=(6, 0))
        self.original = theme.paint(tk.Label(player, font=("Segoe UI", 12, "italic"),
                                             wraplength=900, justify="center", text=""), bg="bg", fg="muted")
        self.original.pack(fill="x", pady=(0, 6))

    # Panneau de droite : texte complet qui defile avec la phrase en cours surlignee.
    def build_side(self, body):
        side = theme.paint(tk.Frame(body), bg="surface")
        body.add(side, minsize=280, width=440)
        self.side = side
        theme.paint(tk.Label(side, text="Transcription traduite", font=("Segoe UI Semibold", 13)),
                    bg="surface", fg="text").pack(anchor="w", padx=12, pady=(12, 2))
        theme.paint(tk.Label(side, text="Cliquez une phrase pour y aller.", font=("Segoe UI", 9)),
                    bg="surface", fg="muted").pack(anchor="w", padx=12)
        frame = theme.paint(tk.Frame(side), bg="surface")
        frame.pack(fill="both", expand=True, padx=8, pady=8)
        self.show_source = tk.BooleanVar(value=True)
        theme.paint(tk.Checkbutton(side, text="Afficher aussi le texte original", variable=self.show_source,
                                   command=self.rebuild_transcript, font=("Segoe UI", 9), takefocus=0, bd=0),
                    bg="surface", fg="text", selectcolor="surface2", activebackground="surface",
                    activeforeground="text").pack(anchor="w", padx=10, before=frame)
        self.transcript = theme.paint(tk.Text(frame, wrap="word", font=("Segoe UI", 11), relief="flat", bd=0,
                                              padx=10, pady=8, cursor="arrow", spacing1=3, spacing3=8, takefocus=0,
                                              highlightthickness=0),
                                      bg="surface", fg="text", insertbackground="text")
        scroll = ttk.Scrollbar(frame, command=self.transcript.yview)
        self.transcript.configure(yscrollcommand=scroll.set, state="disabled")
        self.transcript.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.style_transcript(self.T)
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.transcript.bind(sequence, self.manual_scroll, add="+")
        scroll.bind("<ButtonPress-1>", self.manual_scroll, add="+")
        self.follow_button = theme.paint(tk.Button(frame, text="⤓  Suivre la lecture", command=self.resume_follow,
                                                   relief="flat", font=("Segoe UI", 9, "bold"), padx=10, pady=4,
                                                   cursor="hand2", takefocus=0, bd=0),
                                         bg="accent", fg="accent_text", activebackground="accent_hover",
                                         activeforeground="accent_text")
        self.progress_label = theme.paint(tk.Label(side, text="", font=("Segoe UI", 10), wraplength=400, justify="left"),
                                          bg="surface", fg="accent2")
        self.progress_label.pack(anchor="w", padx=10, pady=(0, 10))

    # Couleurs des lignes du texte (heure, original, phrase en cours) selon le theme.
    def style_transcript(self, t):
        self.transcript.tag_configure("time", foreground=t["accent2"], font=("Segoe UI", 9, "bold"))
        self.transcript.tag_configure("source", foreground=t["muted"], font=("Segoe UI", 9, "italic"))
        self.transcript.tag_configure("past", foreground=t["muted"])
        self.transcript.tag_configure("current", background=t["current"], foreground=t["current_text"],
                                      lmargin1=4, lmargin2=4, rmargin=4)

    # Palette ou mode change (fenetre Apparence) : on repeint ce qui n'est pas automatique.
    def theme_changed(self, t):
        self.T = t
        self.style_transcript(t)
        self.logo = theme.logo_image(30, t)
        self.logo_label.configure(image=self.logo)
        if self.subtitle.cget("fg") not in (t["muted"],):
            self.subtitle.configure(fg=t["text"])
        self.draw_coverage()

    # Barre du bas : retour/avance 10 s, lecture, volume, mode sous-titres, taille, voix, synchro, plein ecran.
    def build_controls(self):
        self.status = tk.StringVar(value="Prêt. Ouvrez une vidéo de votre ordinateur.")
        theme.paint(tk.Label(self.root, textvariable=self.status, anchor="w", font=("Segoe UI", 9), padx=12, pady=3),
                    bg="status", fg="muted").pack(side="bottom", fill="x")
        bar = theme.paint(tk.Frame(self.root), bg="toolbar")
        bar.pack(side="bottom", fill="x")
        self.controls = bar
        top = theme.paint(tk.Frame(bar), bg="toolbar")
        top.pack(fill="x", padx=10, pady=(6, 0))
        self.position_var = tk.DoubleVar(value=0)
        self.seekbar = ttk.Scale(top, from_=0, to=1, variable=self.position_var, orient="horizontal")
        self.seekbar.pack(fill="x")
        self.seekbar.bind("<ButtonPress-1>", self.seek_press)
        self.seekbar.bind("<ButtonRelease-1>", self.seek_release)
        self.coverage = theme.paint(tk.Canvas(top, height=4, highlightthickness=0), bg="surface2")
        self.coverage.pack(fill="x", pady=(2, 0))
        row = theme.paint(tk.Frame(bar), bg="toolbar")
        row.pack(fill="x", padx=10, pady=6)
        button = dict(relief="flat", font=("Segoe UI", 11), padx=12, pady=4, bd=0, cursor="hand2", takefocus=0)
        roles = dict(bg="surface2", fg="text", activebackground="border", activeforeground="text")

        def make(parent, accent=False, **options):
            """Bouton de la barre du bas, aux couleurs du theme (accent = bouton principal)."""
            colors = dict(bg="accent", fg="accent_text", activebackground="accent_hover",
                          activeforeground="accent_text") if accent else roles
            return theme.paint(tk.Button(parent, **button, **options), **colors)
        make(row, text="⏪ 10 s", command=lambda: self.jump(-10)).pack(side="left")
        self.play_button = make(row, accent=True, text="▶  Lecture", width=10, command=self.toggle)
        self.play_button.pack(side="left", padx=6)
        make(row, text="10 s ⏩", command=lambda: self.jump(10)).pack(side="left")
        self.time_label = theme.paint(tk.Label(row, text="00:00 / 00:00", font=("Segoe UI", 11)), bg="toolbar", fg="text")
        self.time_label.pack(side="left", padx=14)
        make(row, text="⛶", command=self.toggle_fullscreen).pack(side="right")
        make(row, text="+", command=lambda: self.shift_sync(0.25)).pack(side="right")
        self.sync_label = theme.paint(tk.Label(row, text="+0.00 s", font=("Segoe UI", 10), width=7), bg="toolbar", fg="text")
        self.sync_label.pack(side="right")
        make(row, text="−", command=lambda: self.shift_sync(-0.25)).pack(side="right")
        theme.paint(tk.Label(row, text="Synchro", font=("Segoe UI", 10)), bg="toolbar", fg="muted").pack(side="right", padx=(10, 4))
        self.voice_mode = ttk.Combobox(row, values=VOICE_MODES, state="readonly", width=24)
        self.voice_mode.current(0)
        self.voice_mode.pack(side="right", padx=(8, 12))
        self.voice_mode.bind("<<ComboboxSelected>>", lambda e: self.voice_changed())
        theme.paint(tk.Label(row, text="🗣", font=("Segoe UI", 12)), bg="toolbar", fg="text").pack(side="right")
        make(row, text="A+", command=lambda: self.font_step(2)).pack(side="right", padx=(4, 6))
        make(row, text="A−", command=lambda: self.font_step(-2)).pack(side="right")
        self.display = ttk.Combobox(row, values=DISPLAY, state="readonly", width=18)
        self.display.current(0)
        self.display.pack(side="right", padx=8)
        self.display.bind("<<ComboboxSelected>>", lambda e: self.show_subtitle(force=True))
        theme.paint(tk.Label(row, text="Sous-titres", font=("Segoe UI", 10)), bg="toolbar", fg="muted").pack(side="right")
        self.volume = ttk.Scale(row, from_=0, to=1000, orient="horizontal", length=110,
                                command=lambda v: self.apply_volume())
        self.volume.set(800)
        self.volume.pack(side="right", padx=(4, 16))
        theme.paint(tk.Label(row, text="🔊", font=("Segoe UI", 11)), bg="toolbar", fg="text").pack(side="right")

    # ---- voix
    def apply_volume(self):
        if not self.audio:
            return
        mode = self.voice_mode.current() if hasattr(self, "voice_mode") else 0
        self.audio.set_volume(float(self.volume.get()) * VOICE_DUCK.get(mode, 1.0))

    # Reaction au choix d'une voix dans la liste.
    def voice_changed(self):
        mode = self.voice_mode.current()
        self.apply_volume()
        if mode == 0:
            if self.voice:
                self.voice.stop()
            self.status.set("Voix désactivée.")
            return
        if self.voice is None:
            self.voice = VoicePlayer(self.tmpdir)
            self.root.after(2500, self.voice_changed)  # la liste des voix Windows arrive en arriere-plan
        target = TARGETS[self.target.current()][1]
        kind = self.voice.describe(target)
        if kind:
            self.status.set(f"Voix activée : {kind}. Elle lit chaque phrase traduite au bon moment.")
        else:
            self.status.set(f"Aucune voix {LANG_NAMES.get(target, target)} installée sur ce PC. Ajoutez-en une dans "
                            "Paramètres Windows > Heure et langue > Voix, ou installez une voix Piper (INSTALLER_VOIX.cmd).")
        self.spoken = None

    def voice_line(self, index):
        """(cle stable, texte a dire, temps disponible) pour une phrase."""
        item = self.items[index]
        target = TARGETS[self.target.current()][1]
        text = item["original"] if self.language == target else item["translation"]
        following = self.items[index + 1]["start"] if index + 1 < len(self.items) else item["end"] + 3
        return f"{item['start']:.2f}:{text}", text, max(1.0, following - item["start"])

    # Vrai si la lecture a voix haute est activee.
    def voice_on(self):
        return self.voice is not None and self.voice_mode.current() != 0

    def prepare_voices(self, position):
        """Prepare la voix des phrases des 40 prochaines secondes, la plus proche d'abord."""
        if not self.voice_on() or not self.items:
            return
        target = TARGETS[self.target.current()][1]
        first = max(0, bisect.bisect_right(self.starts, position) - 1)
        for index in range(first, len(self.items)):
            if self.items[index]["start"] > position + 40:
                break
            key, text, budget = self.voice_line(index)
            self.voice.prepare(key, text, target, budget)

    def voice_waiting(self, position):
        """La prochaine phrase commence bientot mais sa voix n'est pas encore prete."""
        if not self.voice_on():
            return False
        index = bisect.bisect_right(self.starts, position)
        if index >= len(self.items) or self.items[index]["start"] - position > 0.4:
            return False
        key, _, _ = self.voice_line(index)
        return not self.voice.ready(key, TARGETS[self.target.current()][1])

    def speak_item(self, index):
        """Lit la phrase qui commence, avec une vitesse adaptee au temps disponible."""
        if not self.voice_on() or index is None or index == self.spoken:
            return
        if not (self.audio and self.audio.playing):
            return
        self.spoken = index
        key, text, budget = self.voice_line(index)
        late = self.audio.position() + self.sync_offset - self.items[index]["start"]
        self.voice.speak(key, text, TARGETS[self.target.current()][1], max(1.0, budget - max(0.0, late)))
        self.prepare_voices(self.audio.position() + self.sync_offset)

    # Decale les sous-titres et la voix de +/- 0,25 s (boutons Synchro).
    def shift_sync(self, delta):
        self.sync_offset = round(max(-5.0, min(5.0, self.sync_offset + delta)), 2)
        self.sync_label.configure(text=f"{self.sync_offset:+.2f} s")
        self.status.set("Sous-titres et voix " + ("en avance" if self.sync_offset > 0 else "retardés" if self.sync_offset < 0 else "au réglage d'origine")
                        + f" de {abs(self.sync_offset):.2f} s." if self.sync_offset else "Synchronisation d'origine.")
        self.show_subtitle(force=True)

    # ---- IA en ligne
    def configure_ai(self):
        import configurer_ia

        def saved():
            reset_tools()
            self.show_ai_state()
            if self.video:
                self.settings_changed()
        configurer_ia.open_dialog(self.root, saved)

    # Met a jour le bouton 'IA en ligne' selon le reglage actif.
    def show_ai_state(self):
        state = cloud_status()
        self.status.set("IA en ligne active : " + state if state else "Mode 100 % local (gratuit). Bouton « 🤖 IA » pour une traduction plus fluide.")

    # ---- fichiers
    def choose(self):
        start = Path(self.video).parent if self.video else Path.home() / "Videos"
        path = filedialog.askopenfilename(title="Ouvrir une vidéo", initialdir=str(start), filetypes=MEDIA_TYPES)
        if path:
            self.open(Path(path))

    # Arrete le son, l'image et la traduction de la video en cours.
    def stop_media(self):
        self.save_cache()
        if self.transcriber:
            self.transcriber.stopped = True
        if self.decoder:
            self.decoder.stopped = True
            self.decoder.wake.set()
        if self.audio:
            self.audio.close()
        self.audio = self.decoder = self.transcriber = None
        while not self.events.empty():
            try:
                self.events.get_nowait()
            except queue.Empty:
                break

    # Ouvre une video : lecture, cache des traductions, demarrage de la traduction.
    def open(self, path):
        if not path.is_file():
            messagebox.showwarning(APP_TITLE, f"Fichier introuvable :\n{path}")
            return
        try:
            duration, size, has_audio = probe(path)
        except Exception as error:
            log(traceback.format_exc())
            messagebox.showerror(APP_TITLE, f"Ce fichier ne peut pas être lu.\n\n{error}")
            return
        if duration <= 0:
            messagebox.showerror(APP_TITLE, "Durée de la vidéo inconnue : ce fichier ne peut pas être lu.")
            return
        self.stop_media()
        self.video, self.duration, self.size = path, duration, size
        self.root.title(f"{APP_TITLE} — {path.name}")
        self.items, self.starts, self.covered = [], [], []
        self.language, self.complete, self.current_item = None, False, None
        self.auto_paused = False
        self.rebuild_transcript()
        self.subtitle.configure(text="")
        self.original.configure(text="")
        self.seekbar.configure(to=duration)
        self.position_var.set(0)
        self.load_cache()
        self.audio = AudioPlayer(path, duration, has_audio, self.tmpdir)
        self.apply_volume()
        self.audio.prepare(0)
        if size:
            self.picture.configure(text="", image="", cursor="")
            self.picture.place(relx=0.5, rely=0.5, anchor="center")
            self.decoder = VideoDecoder(path)
            self.fit_picture()
            self.decoder.start()
            self.decoder.seek(0.0)
            self.need_frame = True
        else:
            self.photo = None
            self.picture.configure(image="", text="🎵\n" + path.name, font=("Segoe UI", 18), cursor="")
        self.start_transcriber()
        self.update_play_button()

    # Demarre la reconnaissance + traduction avec les reglages choisis.
    def start_transcriber(self):
        if self.transcriber:
            self.transcriber.stopped = True
        if not self.video:
            return
        quality = QUALITIES[self.quality.current()]
        self.transcriber = Transcriber(self.video, self.duration, SOURCES[self.source.current()][1],
                                       TARGETS[self.target.current()][1], quality, self.events,
                                       covered=self.covered, language=self.language)
        self.transcriber.playhead = self.audio.position() if self.audio else 0.0
        self.transcriber.start()
        self.draw_coverage()

    # Un reglage a change (langue, qualite) : on relance la traduction.
    def settings_changed(self):
        if not self.video:
            return
        self.stop_transcriber_only()
        self.items, self.starts, self.covered = [], [], []
        self.language, self.complete, self.current_item = None, False, None
        self.rebuild_transcript()
        self.show_subtitle(force=True)
        self.start_transcriber()
        if self.voice_on():
            self.voice_changed()

    # Arrete seulement la traduction, sans couper la video.
    def stop_transcriber_only(self):
        if self.transcriber:
            self.transcriber.stopped = True
            self.transcriber = None
        while not self.events.empty():
            try:
                self.events.get_nowait()
            except queue.Empty:
                break

    # Recharge les traductions deja faites pour cette video.
    def load_cache(self):
        try:
            data = json.loads(cache_path(self.video).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        source = SOURCES[self.source.current()][1]
        if (data.get("version") != 3 or data.get("target") != TARGETS[self.target.current()][1]
                or data.get("quality") != QUALITIES[self.quality.current()][0]
                or data.get("online", "") != cloud_status()
                or (source != "auto" and data.get("language") != source)):
            return
        self.language = data.get("language")
        self.covered = [tuple(span) for span in data.get("covered", [])]
        for item in data.get("items", []):
            self.add_item(item, save=False)
        self.complete = bool(data.get("complete"))
        self.status.set("Traduction déjà préparée retrouvée pour cette vidéo.")

    # Sauvegarde les traductions (au plus toutes les quelques secondes, sauf force=True).
    def save_cache(self, force=False):
        if not self.video or not self.items or not (self.dirty or force):
            return
        data = {"version": 3, "target": TARGETS[self.target.current()][1], "quality": QUALITIES[self.quality.current()][0],
                "online": cloud_status(),
                "language": self.language, "covered": self.covered, "complete": self.complete, "items": self.items}
        try:
            cache_path(self.video).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            self.dirty = False
        except OSError:
            pass
        self.last_save = time.monotonic()

    # Ouvre la fenetre « Enregistrer la video traduite » (styles, apercu, correction, MP4 incruste).
    def open_export(self):
        if not self.video or not self.items:
            messagebox.showinfo(APP_TITLE, "Ouvrez d'abord une vidéo et attendez que des phrases soient traduites.")
            return
        if not self.size:
            messagebox.showinfo(APP_TITLE, "Ce fichier est un son sans image : utilisez « Exporter » pour les sous-titres (.srt) et le texte.")
            return
        if not self.complete and not messagebox.askyesno(
                APP_TITLE, "La traduction de toute la vidéo n'est pas encore terminée.\n\n"
                          "Ouvrir quand même ? Seules les phrases déjà traduites seront incrustées."):
            return
        if self.audio and self.audio.playing:
            self.toggle()
        try:
            import fenetre_export
            position = self.audio.position() if self.audio else 0.0
            fenetre_export.ExportWindow(self.root, self, self.video, self.items, self.language,
                                        TARGETS[self.target.current()][1], self.duration, position)
        except ImportError as error:
            messagebox.showerror(APP_TITLE, f"Module manquant : {error}.\nRelancez INSTALLER_POLYGLOT_VIDEO.vbs (installe Pillow).")

    # Exporte les sous-titres (.srt) et le texte (.txt).
    def export(self, silent=False):
        if not self.items:
            if not silent:
                messagebox.showinfo(APP_TITLE, "Aucun sous-titre à exporter pour l'instant.")
            return
        try:
            outputs = export_files(self.video, self.items, self.language, TARGETS[self.target.current()][1])
        except OSError as error:
            log(f"Export impossible : {error}")
            if not silent:
                messagebox.showerror(APP_TITLE, f"Écriture impossible : {error}")
            return
        if silent:
            return
        partial = "" if self.complete else "\n\nLa traduction n'est pas encore terminée : seules les parties prêtes sont exportées."
        if messagebox.askyesno(APP_TITLE, "Sous-titres enregistrés à côté de la vidéo :\n\n" +
                               "\n".join(p.name for p in outputs) + partial + "\n\nOuvrir le dossier ?"):
            subprocess.Popen(["explorer", "/select,", str(outputs[0])])

    # ---- lecture
    def toggle(self):
        if not self.audio:
            return
        if self.audio.playing or self.auto_paused:
            self.auto_paused = False
            self.audio.pause()
            if self.voice:
                self.voice.stop()
        else:
            if self.audio.position() >= self.duration - 0.1:
                self.seek(0.0)
            self.audio.play()
        self.update_play_button()

    # Barre espace = lecture / pause.
    def key_toggle(self, event):
        if isinstance(event.widget, (ttk.Combobox, tk.Entry, ttk.Entry)):
            return
        self.toggle()
        return "break"

    def update_play_button(self):
        playing = bool(self.audio and (self.audio.playing or self.auto_paused))
        self.play_button.configure(text="⏸  Pause" if playing else "▶  Lecture")

    # Saute a la position 'at' (secondes) : son, image et traduction suivent.
    def seek(self, at):
        if not self.audio:
            return
        at = max(0.0, min(at, self.duration))
        self.audio.seek(at)
        if self.voice:
            self.voice.stop()
            self.spoken = None
        if self.decoder:
            self.decoder.frames.clear()
            self.decoder.seek(at)
            self.need_frame = True
        if self.transcriber:
            self.transcriber.playhead = at
        self.position_var.set(at)
        self.show_subtitle(force=True)

    # Avance ou recule de 'delta' secondes.
    def jump(self, delta):
        if self.audio:
            self.seek(self.audio.position() + delta)

    def seek_press(self, event):
        self.dragging = True

    def seek_release(self, event):
        self.dragging = False
        width = max(1, self.seekbar.winfo_width())
        self.seek(max(0.0, min(1.0, event.x / width)) * self.duration)

    # Clic sur une phrase du texte : la video va a cet endroit.
    def transcript_click(self, index):
        if 0 <= index < len(self.items):
            self.seek(self.items[index]["start"])

    # Affiche une ligne dans le panneau de texte.
    def render_item(self, index):
        item, tag = self.items[index], f"i{index}"
        text = self.transcript
        text.insert("end", clock(item["start"]) + "  ", ("time", tag))
        text.insert("end", item["translation"] + "\n", (tag,))
        if self.show_source.get() and item["original"] != item["translation"]:
            text.insert("end", item["original"] + "\n", ("source", tag))
        text.tag_bind(tag, "<Button-1>", lambda e, i=index: self.transcript_click(i))

    # Redessine tout le panneau de texte (apres changement de mode ou de taille).
    def rebuild_transcript(self):
        text = self.transcript
        position = text.yview()[0]
        text.configure(state="normal")
        text.delete("1.0", "end")
        for index in range(len(self.items)):
            self.render_item(index)
        text.configure(state="disabled")
        text.yview_moveto(position)
        self.current_item = -1
        self.highlight_item = -1

    # La fenetre a change de taille : on adapte l'image.
    def resized(self, event=None):
        self.fit_picture()
        self.subtitle.configure(wraplength=max(300, self.screen.winfo_width() - 60))
        self.original.configure(wraplength=max(300, self.screen.winfo_width() - 60))

    # Calcule la taille de l'image pour remplir l'ecran sans deformer.
    def fit_picture(self):
        if not (self.decoder and self.size):
            return
        width = max(160, self.screen.winfo_width())
        height = max(90, self.screen.winfo_height())
        vw, vh = self.size
        scale = min(width / vw, height / vh, 1.0 if vw >= 960 else 2.0)
        w = max(2, int(vw * scale) // 2 * 2)
        h = max(2, int(vh * scale) // 2 * 2)
        w, h = min(w, 1280), min(h, 720)
        if (w, h) != self.decoder.size:
            self.decoder.size = (w, h)
            if self.audio and not self.audio.playing:
                self.decoder.frames.clear()
                self.decoder.seek(self.audio.position())
                self.need_frame = True

    # Agrandit / reduit les sous-titres (A- / A+).
    def font_step(self, delta):
        self.sub_size = max(12, min(40, self.sub_size + delta))
        self.subtitle.configure(font=("Segoe UI", self.sub_size, "bold"))

    # Plein ecran (touche F11 ou bouton).
    def toggle_fullscreen(self, state=None):
        state = not bool(int(self.root.attributes("-fullscreen"))) if state is None else state
        self.root.attributes("-fullscreen", state)
        if state:
            self.toolbar.pack_forget()
            self.side.master.forget(self.side)
        else:
            self.toolbar.pack(fill="x", before=self.side.master)
            self.side.master.add(self.side, minsize=280, width=440)

    # ---- boucle d'affichage
    def tick(self):
        try:
            self.tick_inner()
        except Exception:
            log("Affichage : " + traceback.format_exc())
        self.root.after(15, self.tick)

    def tick_inner(self):
        if not self.audio:
            return
        if self.audio.tick() == "ended":
            self.update_play_button()
        if self.voice is not None:
            self.voice.tick()
        position = self.audio.position()
        if self.transcriber:
            self.transcriber.playhead = position
        if self.decoder:
            latest = None
            frames = self.decoder.frames
            while frames:
                generation, when, ppm = frames[0]
                if generation != self.decoder.generation:
                    frames.popleft()
                    continue
                if self.need_frame or when <= position + 0.02:
                    latest = frames.popleft()
                    if self.need_frame:
                        self.need_frame = False
                        if not self.audio.playing:
                            break
                else:
                    break
            if latest:
                width, height = self.decoder.size
                try:
                    self.photo = tk.PhotoImage(width=width, height=height, data=latest[2], format="PPM")
                    self.picture.configure(image=self.photo)
                except tk.TclError:
                    log("Image non affichable : " + traceback.format_exc())
        # Attendre la traduction quand la lecture la rattrape.
        shifted = position + self.sync_offset
        if self.voice_on() and time.monotonic() - self.last_prepare > 1.0:
            self.last_prepare = time.monotonic()
            self.prepare_voices(shifted)
        translating = self.transcriber and self.transcriber.is_alive() and not self.complete
        if self.wait_var.get() and self.audio.playing:
            if (translating and not self.is_covered(shifted + 1.0)) or self.voice_waiting(shifted):
                self.audio.pause()
                self.auto_paused = True
                self.update_play_button()
        if self.auto_paused:
            text_ready = self.is_covered(shifted + 5.0) or not translating
            if text_ready and not self.voice_waiting(shifted):
                self.auto_paused = False
                self.audio.play()
                self.update_play_button()
        if not self.dragging:
            self.position_var.set(position)
        self.time_label.configure(text=f"{clock(position)} / {clock(self.duration)}")
        self.show_subtitle()

    # Vrai si la position est deja traduite.
    def is_covered(self, at):
        if at >= self.duration - 0.3:
            return True
        return any(a <= at < b for a, b in self.covered)

    # Affiche le sous-titre correspondant a la position de lecture (+ decalage de synchro).
    def show_subtitle(self, force=False):
        if not self.audio:
            return
        position = self.audio.position() + self.sync_offset
        # Phrase en cours dans la liste : la derniere commencee (meme pendant la musique qui suit).
        index = bisect.bisect_right(self.starts, position) - 1
        active = index if index >= 0 else None
        if active != self.highlight_item or force:
            self.highlight_item = active
            self.highlight(active)
        # La voix demarre 0,2 s avant la phrase : c'est le temps que met Windows a lancer le son.
        spoken = bisect.bisect_right(self.starts, position + 0.2) - 1
        if spoken >= 0 and self.voice is not None and spoken != self.spoken:
            # Ne pas lire une phrase deja passee (apres un saut dans la video).
            if position - self.items[spoken]["start"] < 1.5:
                self.speak_item(spoken)
            else:
                self.spoken = spoken
        # Sous-titre sous la video : affiche pendant la phrase et un peu apres.
        item = None
        if active is not None:
            candidate = self.items[active]
            end = max(candidate["end"], candidate["start"] + 1.5) + 2.0
            if active + 1 < len(self.items):
                end = min(end, self.items[active + 1]["start"])
            if position <= end:
                item = active
        if item == self.current_item and not force:
            if item is None:
                self.show_waiting(position)
            return
        self.current_item = item
        if item is None:
            self.subtitle.configure(text="")
            self.original.configure(text="")
            self.show_waiting(position)
            return
        data = self.items[item]
        mode = self.display.current()
        main = data["original"] if mode == 2 else data["translation"]
        self.subtitle.configure(text=main, fg=self.T["text"], font=("Segoe UI", self.sub_size, "bold"))
        self.original.configure(text=data["original"] if mode == 1 and data["original"] != data["translation"] else "")

    def highlight(self, index):
        """Surligne la phrase en cours, grise les phrases deja entendues et fait defiler la liste."""
        text = self.transcript
        for tag in ("current", "past", "marker"):
            text.tag_remove(tag, "1.0", "end")
        if index is None:
            return
        ranges = text.tag_ranges(f"i{index}")
        if not ranges:
            return
        text.tag_add("past", "1.0", ranges[0])
        text.tag_add("current", ranges[0], ranges[-1])
        text.tag_raise("current")
        if time.monotonic() >= self.follow_after:
            self.scroll_to(ranges[0])

    def scroll_to(self, index):
        """Garde la phrase en cours vers le tiers haut de la liste."""
        text = self.transcript
        text.update_idletasks()
        line = int(str(index).split(".")[0])
        total = max(1, int(text.index("end-1c").split(".")[0]))
        first, last = text.yview()
        visible = max(0.05, last - first)
        text.yview_moveto(max(0.0, (line - 1) / total - visible / 3))
        if text.bbox(index) is None:
            text.see(index)

    # L'utilisateur fait defiler lui-meme : on arrete de suivre et on montre le bouton 'Suivre la lecture'.
    def manual_scroll(self, event=None):
        # L'utilisateur fait defiler la liste lui-meme : suspendre le suivi quelques secondes.
        self.follow_after = time.monotonic() + 6.0
        self.follow_button.place(relx=1.0, rely=1.0, x=-18, y=-12, anchor="se")

    # Bouton 'Suivre la lecture' : le texte suit a nouveau la video.
    def resume_follow(self):
        self.follow_after = 0.0
        self.follow_button.place_forget()
        if self.highlight_item is not None:
            ranges = self.transcript.tag_ranges(f"i{self.highlight_item}")
            if ranges:
                self.scroll_to(ranges[0])

    # Message 'traduction en cours' quand la video attend la traduction.
    def show_waiting(self, position):
        if self.auto_paused or (self.audio.playing and not self.is_covered(position) and self.transcriber and self.transcriber.is_alive()):
            self.subtitle.configure(text="… traduction en préparation …", fg=self.T["muted"], font=("Segoe UI", 13, "italic"))
        elif self.subtitle.cget("text").startswith("…"):
            self.subtitle.configure(text="", fg=self.T["text"], font=("Segoe UI", self.sub_size, "bold"))

    # ---- messages du traducteur
    def add_item(self, item, save=True):
        index = bisect.bisect_left(self.starts, item["start"])
        if index < len(self.starts) and abs(self.starts[index] - item["start"]) < 0.01:
            return
        self.starts.insert(index, item["start"])
        self.items.insert(index, item)
        # Les identifiants suivent l'ordre : reconstruire la liste si on insere au milieu.
        if index == len(self.items) - 1:
            self.transcript.configure(state="normal")
            self.render_item(index)
            self.transcript.configure(state="disabled")
        else:
            self.rebuild_transcript()
        self.current_item = -1
        self.highlight_item = -1
        if save:
            self.dirty = True

    # Lit regulierement les evenements envoyes par le Transcriber.
    def poll(self):
        try:
            for _ in range(200):
                kind, data, token = self.events.get_nowait()
                if token is self.transcriber:
                    self.handle(kind, data)
        except queue.Empty:
            pass
        if self.dirty and time.monotonic() - self.last_save > 15:
            self.save_cache()
        self.root.after(150, self.poll)

    # Traite un evenement (ligne, progression, langue detectee, erreur).
    def handle(self, kind, data):
        if kind == "status":
            self.status.set(data)
        elif kind == "ready":
            language = LANG_NAMES.get(self.language, self.language or "?")
            hint = " Si c'est faux, choisissez la bonne langue dans « Langue de la vidéo »." if SOURCES[self.source.current()][1] == "auto" else ""
            self.status.set(f"Prêt — langue de la vidéo : {language}.{hint} Lancez la lecture : la traduction avance devant la vidéo.")
        elif kind == "language":
            self.language = data
            self.draw_coverage()
            if SOURCES[self.source.current()][1] == "auto":
                self.status.set(f"Langue détectée : {LANG_NAMES.get(data, data)}. Si c'est faux, choisissez la bonne langue dans « Langue de la vidéo ».")
            else:
                self.status.set(f"Langue de la vidéo : {LANG_NAMES.get(data, data)}.")
        elif kind == "item":
            self.add_item(data)
        elif kind == "covered":
            self.covered = data
            self.draw_coverage()
        elif kind == "complete":
            self.complete = True
            self.draw_coverage()
            self.save_cache(force=True)
            if self.items:
                self.export(silent=True)
                self.status.set(f"Traduction terminée : {len(self.items)} phrases. Sous-titres enregistrés à côté de la vidéo.")
            else:
                self.status.set("Traduction terminée : aucune parole reconnue dans ce fichier.")
        elif kind == "error":
            self.status.set("Erreur : " + data)
            self.auto_paused = False
            self.update_play_button()
            messagebox.showerror(APP_TITLE, data)

    # Dessine la barre qui montre la partie de la video deja traduite.
    def draw_coverage(self):
        canvas = self.coverage
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        if self.duration:
            for a, b in self.covered:
                canvas.create_rectangle(a / self.duration * width, 0, b / self.duration * width, 4, fill=self.T["accent"], width=0)
        ready = sum(b - a for a, b in self.covered)
        percent = 100 if self.complete else min(100, ready / self.duration * 100) if self.duration else 0
        text = "Traduction de toute la vidéo terminée." if self.complete else f"Traduction préparée : {percent:.0f} % de la vidéo."
        if self.language:
            text = f"Langue de la vidéo : {LANG_NAMES.get(self.language, self.language)}\n" + text
        if not self.complete and self.audio:
            position = self.audio.position()
            for a, b in self.covered:
                if a <= position < b:
                    text += f"\nPrête jusqu'à {clock(b)} (lecture à {clock(position)})."
                    break
        self.progress_label.configure(text=text)

    # Ferme proprement (arrete les fils, sauvegarde, supprime les fichiers temporaires).
    def close(self):
        if self.voice:
            self.voice.close()
        self.stop_media()
        try:
            mci("close all")
        except Exception:
            pass
        shutil.rmtree(self.tmpdir, ignore_errors=True)
        self.root.destroy()


# Point d'entree : Polyglot Video.exe lance ce fichier (eventuellement avec une video en argument).
def main():
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("GLOU.Video")
        except Exception:
            pass
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    initial = sys.argv[1].strip('"') if len(sys.argv) > 1 else None
    root = tk.Tk()
    App(root, initial)
    root.mainloop()


if __name__ == "__main__":
    main()
